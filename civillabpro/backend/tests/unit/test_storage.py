"""The file store (PLAT-012): keys, the local folder, AWS Signature Version 4, the S3 adapter against a stand-in server, and the
choice of store from the settings."""

import datetime as dt
import hashlib
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.storage import (
    LocalFolderStore,
    ObjectMissing,
    S3Store,
    StorageError,
    check_key,
    default_folder,
    make_store,
    sign,
    sqlite_file,
)
from app.modules.files.service import clean_name, media_type

AKID, SECRET = "AKIDEXAMPLE", "wJalrXUtnFEMI/K7MDENG+bPxRfiCYEXAMPLEKEY"
AT = dt.datetime(2026, 12, 15, 6, 30, 5, tzinfo=dt.UTC)


@pytest.mark.parametrize("key", ["org/file", "0b6c3a10-8d6a-4c6a-9d0e-2f3c1b9e7a11/5f2d", "a.b_c-d/e", "x"])
def test_keys_the_application_makes_are_accepted(key):
    assert check_key(key) == key


@pytest.mark.parametrize("key", ["", "/org/file", "org//file", "../etc/passwd", "org/../x", "org/.hidden", "org/file/", "org\\file", "a b",
                                 "org/fïle", "x" * 513])
def test_keys_that_could_leave_the_folder_or_read_differently_are_refused(key):
    with pytest.raises(ValueError):
        check_key(key)


def test_local_folder_store(tmp_path):
    store = LocalFolderStore(tmp_path / "files")
    store.put("org/one", b"first")
    store.put("org/one", b"second")  # replaced whole
    assert store.get("org/one") == b"second"
    assert sorted(p.name for p in (tmp_path / "files" / "org").iterdir()) == ["one"]  # no temporary file left behind
    store.delete("org/one")
    store.delete("org/one")  # gone already: not an error
    with pytest.raises(ObjectMissing):
        store.get("org/one")
    with pytest.raises(ValueError):
        store.put("../outside", b"x")
    (tmp_path / "blocked").write_text("a file where a folder is wanted")
    with pytest.raises(StorageError):
        LocalFolderStore(tmp_path / "blocked").put("org/two", b"x")


# Signatures computed by botocore 1.45 (S3SigV4Auth) for the same requests: the signing here agrees with AWS's own library.
@pytest.mark.parametrize(("endpoint", "region", "prefix", "method", "key", "data", "signed", "signature"), [
    ("https://s3.ap-south-1.amazonaws.com", "ap-south-1", "", "PUT", "0b6c3a10-8d6a-4c6a-9d0e-2f3c1b9e7a11/5f2d.pdf", b"%PDF-1.7 soil report",
     "content-length;content-type;host;x-amz-content-sha256;x-amz-date", "1d0e74078576a5d2885db41fe3a26e5fb7b34e262833d64cbbdf5f71cb321da8"),
    ("https://s3.ap-south-1.amazonaws.com", "ap-south-1", "civillabpro", "GET", "org/file-1", b"",
     "host;x-amz-content-sha256;x-amz-date", "10e2630621fc53d38e4b096f240dfceac13deda5227c574fb64323a296088311"),
    ("http://127.0.0.1:9000", "us-east-1", "a/b", "DELETE", "org/file_2.dwg", b"",
     "host;x-amz-content-sha256;x-amz-date", "a3018238f0ee10aa471a0960ac87d5de79a2962ec3e52e6c396bc6406e4a6d03"),
])
def test_signature_version_4_matches_aws(endpoint, region, prefix, method, key, data, signed, signature):
    url = S3Store(endpoint, "clp-files", region, AKID, SECRET, prefix).url(key)
    headers = {"host": url.split("/")[2]}
    if method == "PUT":
        headers |= {"content-type": "application/octet-stream", "content-length": str(len(data))}
    out = sign(method, url, headers, hashlib.sha256(data).hexdigest(), access_key=AKID, secret_key=SECRET, region=region, service="s3", now=AT)
    assert out["Authorization"] == (f"AWS4-HMAC-SHA256 Credential={AKID}/20261215/{region}/s3/aws4_request, SignedHeaders={signed}, "
                                    f"Signature={signature}")
    assert out["x-amz-date"] == "20261215T063005Z" and out["x-amz-content-sha256"] == hashlib.sha256(data).hexdigest()


def test_object_urls_are_path_style_with_the_prefix():
    s = S3Store("https://minio.example:9000/", "clp files", "us-east-1", AKID, SECRET, "/civillabpro/")
    assert s.url("org/f.pdf") == "https://minio.example:9000/clp%20files/civillabpro/org/f.pdf"
    with pytest.raises(ValueError):
        s.url("org/../f")


class FakeS3(BaseHTTPRequestHandler):
    """Just enough of S3 for the adapter: objects by path, the signature's shape checked, a bucket that refuses one key."""

    objects: dict[str, bytes] = {}
    seen: list[tuple[str, str, str]] = []

    def _auth_ok(self, body: bytes) -> bool:
        auth = self.headers.get("Authorization", "")
        return (re.fullmatch(r"AWS4-HMAC-SHA256 Credential=AKIDEXAMPLE/\d{8}/ap-south-1/s3/aws4_request, SignedHeaders=[a-z0-9;-]+, "
                             r"Signature=[0-9a-f]{64}", auth) is not None
                and self.headers.get("x-amz-content-sha256") == hashlib.sha256(body).hexdigest())

    def _answer(self, status: int, body: bytes = b"") -> None:
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _handle(self) -> None:
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.seen.append((self.command, self.path, self.headers.get("Authorization", "")[:16]))
        if not self._auth_ok(body):
            return self._answer(403, b"<Error><Code>SignatureDoesNotMatch</Code></Error>")
        if self.path.endswith("/refused"):
            return self._answer(403, b"<?xml version=\"1.0\"?><Error><Code>AccessDenied</Code><Message>no</Message></Error>")
        if self.command == "PUT":
            self.objects[self.path] = body
            return self._answer(200)
        if self.command == "GET":
            if self.path not in self.objects:
                return self._answer(404, b"<Error><Code>NoSuchKey</Code></Error>")
            return self._answer(200, self.objects[self.path])
        self.objects.pop(self.path, None)
        return self._answer(204)

    do_PUT = do_GET = do_DELETE = _handle

    def log_message(self, *_args):  # quiet
        pass


@pytest.fixture()
def s3():
    FakeS3.objects, FakeS3.seen = {}, []
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeS3)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def test_s3_store_against_a_stand_in(s3):
    store = S3Store(s3, "clp-files", "ap-south-1", AKID, SECRET, "civillabpro")
    store.put("org/f1", b"%PDF soil report")
    assert FakeS3.objects == {"/clp-files/civillabpro/org/f1": b"%PDF soil report"}
    assert store.get("org/f1") == b"%PDF soil report"
    store.delete("org/f1")
    store.delete("org/f1")
    with pytest.raises(ObjectMissing):
        store.get("org/f1")
    with pytest.raises(StorageError, match=r"refused the request \(403, AccessDenied\)"):
        store.put("org/refused", b"x")
    assert [m for m, _, _ in FakeS3.seen] == ["PUT", "GET", "DELETE", "DELETE", "GET", "PUT"]
    assert all(a == "AWS4-HMAC-SHA256" for _, _, a in FakeS3.seen)
    wrong = S3Store(s3, "clp-files", "us-east-1", AKID, SECRET)  # signed for another region: the stand-in refuses, as S3 would
    with pytest.raises(StorageError, match="SignatureDoesNotMatch"):
        wrong.get("org/f1")


def test_an_unreachable_store_is_a_storage_error():
    store = S3Store("http://127.0.0.1:1", "clp-files", "ap-south-1", AKID, SECRET)
    with pytest.raises(StorageError, match="could not be reached"):
        store.put("org/f", b"x")


def test_the_store_and_its_folder_follow_the_settings(tmp_path):
    base = {"jwt_secret": "x" * 64}
    assert sqlite_file("sqlite:////data/civillabpro.db").as_posix() == "/data/civillabpro.db"
    assert sqlite_file("sqlite:///C:/Users/a/civillabpro.db?timeout=5").as_posix() == "C:/Users/a/civillabpro.db"
    assert sqlite_file("sqlite://") is None and sqlite_file("sqlite:///:memory:") is None
    assert sqlite_file("postgresql+psycopg://u:p@db/clp") is None
    s = Settings(**base, database_url=f"sqlite:///{tmp_path / 'civillabpro.db'}")
    assert default_folder(s) == tmp_path / "civillabpro-files"  # the desktop: beside its database
    assert default_folder(Settings(**base, database_url="sqlite://", storage_dir=tmp_path / "f")) == tmp_path / "f"
    assert default_folder(Settings(**base, database_url="postgresql+psycopg://u:p@db/clp")).as_posix() == "files"
    assert isinstance(make_store(s), LocalFolderStore)
    s3 = make_store(Settings(**base, storage="s3", s3_endpoint="https://s3.ap-south-1.amazonaws.com", s3_bucket="b", s3_region="ap-south-1",
                             s3_access_key=AKID, s3_secret_key=SECRET))
    assert isinstance(s3, S3Store) and s3.url("o/k") == "https://s3.ap-south-1.amazonaws.com/b/o/k"
    with pytest.raises(ValidationError, match="CLP_S3_BUCKET"):
        Settings(**base, storage="s3", s3_endpoint="https://s3.example", s3_access_key=AKID, s3_secret_key=SECRET)
    with pytest.raises(ValidationError):
        Settings(**base, storage="s3", s3_endpoint="ftp://s3.example", s3_bucket="b", s3_access_key=AKID, s3_secret_key=SECRET)
    with pytest.raises(ValidationError):
        Settings(**base, file_max_mb=0)


def test_names_and_media_types():
    assert clean_name("C:\\Users\\a\\Desktop\\GA Drawing.dwg") == "GA Drawing.dwg"
    assert clean_name("/home/a/Soil\nreport .pdf. ") == "Soil report .pdf"
    with pytest.raises(Exception, match="Give the file a name"):
        clean_name("...")
    assert media_type("A.PDF") == "application/pdf" and media_type("plan.dxf") == "image/vnd.dxf"
    assert media_type("rates.xlsx") == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert media_type("model.ifc") == "application/x-step" and media_type("README") == "application/octet-stream"
