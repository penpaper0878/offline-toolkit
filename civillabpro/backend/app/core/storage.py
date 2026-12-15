"""File storage (PLAT-012): the port the application keeps file contents through, and its two adapters.

* ``LocalFolderStore``: a folder on this machine (the desktop app and small servers). Each object is a file named by its key, written
  to a temporary name and moved into place, so a reader never sees half a file.
* ``S3Store``: any S3-compatible object store (Amazon S3, MinIO, Cloudflare R2 and the like), path-style addressing, requests signed
  with AWS Signature Version 4, through the standard library only.

The database keeps each file's key, size and SHA-256 digest (``app/modules/files``), never its bytes; a key is made by the
application (``<organisation id>/<file id>``), never from a name a user gave. Chosen by ``CLP_STORAGE`` ("local" or "s3").
A failure to reach the store is a ``StorageError`` for the caller to turn into a message.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import logging
import os
import re
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Protocol

from app.core.config import Settings, get_settings

log = logging.getLogger("clp.storage")
TIMEOUT = 60  # seconds, for one request to an object store
_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*(/[A-Za-z0-9][A-Za-z0-9._-]*)*$")


class StorageError(Exception):
    """The store could not be read or written."""


class ObjectMissing(StorageError):
    """No object has this key."""


def check_key(key: str) -> str:
    """A key is segments of letters, digits, dot, dash and underscore joined by "/", none starting with a dot: it cannot climb out
    of a folder or carry anything a URL or file system would read differently."""
    if len(key) > 512 or not _KEY.match(key):
        raise ValueError(f"Not a storage key: {key[:80]!r}")
    return key


class FileStore(Protocol):
    """Where file contents are kept, by key."""

    name: str

    def put(self, key: str, data: bytes) -> None: ...

    def get(self, key: str) -> bytes: ...

    def delete(self, key: str) -> None:
        """Remove the object; a key with no object is not an error."""
        ...


class LocalFolderStore:
    name = "local"

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, key: str) -> Path:
        return self.root.joinpath(*check_key(key).split("/"))

    def put(self, key: str, data: bytes) -> None:
        path = self._path(key)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".upload-")
            try:
                with os.fdopen(fd, "wb") as f:
                    f.write(data)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, path)
            except BaseException:
                Path(tmp).unlink(missing_ok=True)
                raise
        except OSError as e:
            log.warning("file not stored: %s: %s", type(e).__name__, e.strerror or "")
            raise StorageError(f"The file could not be written to the storage folder ({e.strerror or type(e).__name__}).") from e

    def get(self, key: str) -> bytes:
        try:
            return self._path(key).read_bytes()
        except FileNotFoundError as e:
            raise ObjectMissing(key) from e
        except OSError as e:
            raise StorageError(f"The file could not be read from the storage folder ({e.strerror or type(e).__name__}).") from e

    def delete(self, key: str) -> None:
        try:
            self._path(key).unlink(missing_ok=True)
        except OSError as e:
            raise StorageError(f"The file could not be removed from the storage folder ({e.strerror or type(e).__name__}).") from e


# ----------------------------------------------------------------------------- AWS Signature Version 4


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _hmac(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def signing_key(secret: str, date: str, region: str, service: str) -> bytes:
    """kSigning = HMAC(HMAC(HMAC(HMAC("AWS4" + secret, date), region), service), "aws4_request")."""
    return _hmac(_hmac(_hmac(_hmac(("AWS4" + secret).encode(), date), region), service), "aws4_request")


def sign(method: str, url: str, headers: dict[str, str], payload_hash: str, *, access_key: str, secret_key: str, region: str,
         service: str, now: dt.datetime) -> dict[str, str]:
    """The request's headers with ``x-amz-date``, ``x-amz-content-sha256`` and ``Authorization`` added. Every header given is
    signed; the path is taken as already encoded, as S3 wants it (each segment encoded once); the query is sorted and encoded."""
    parts = urllib.parse.urlsplit(url)
    stamp, day = now.strftime("%Y%m%dT%H%M%SZ"), now.strftime("%Y%m%d")
    signed = {k.lower(): " ".join(str(v).split()) for k, v in headers.items()}
    signed.setdefault("host", parts.netloc)
    signed["x-amz-date"] = stamp
    if service == "s3":
        signed["x-amz-content-sha256"] = payload_hash
    query = sorted(urllib.parse.parse_qsl(parts.query, keep_blank_values=True))
    canonical_query = "&".join(f"{urllib.parse.quote(k, safe='-_.~')}={urllib.parse.quote(v, safe='-_.~')}" for k, v in query)
    names = sorted(signed)
    canonical = "\n".join([method, parts.path or "/", canonical_query, *(f"{n}:{signed[n]}" for n in names), "", ";".join(names), payload_hash])
    scope = f"{day}/{region}/{service}/aws4_request"
    to_sign = "\n".join(["AWS4-HMAC-SHA256", stamp, scope, _sha256(canonical.encode())])
    signature = hmac.new(signing_key(secret_key, day, region, service), to_sign.encode(), hashlib.sha256).hexdigest()
    out = dict(headers)
    out["x-amz-date"] = stamp
    if service == "s3":
        out["x-amz-content-sha256"] = payload_hash
    out["Authorization"] = f"AWS4-HMAC-SHA256 Credential={access_key}/{scope}, SignedHeaders={';'.join(names)}, Signature={signature}"
    return out


class S3Store:
    name = "s3"

    def __init__(self, endpoint: str, bucket: str, region: str, access_key: str, secret_key: str, prefix: str = "") -> None:
        self.endpoint, self.bucket, self.region = endpoint.rstrip("/"), bucket, region
        self.access_key, self.secret_key = access_key, secret_key
        self.prefix = prefix.strip("/")

    def url(self, key: str) -> str:
        full = f"{self.prefix}/{check_key(key)}" if self.prefix else check_key(key)
        return f"{self.endpoint}/{urllib.parse.quote(self.bucket)}/{urllib.parse.quote(full, safe='/-_.~')}"

    def _request(self, method: str, key: str, data: bytes = b"") -> bytes:
        url = self.url(key)
        headers = {"host": urllib.parse.urlsplit(url).netloc}
        if method == "PUT":
            headers["content-type"] = "application/octet-stream"
            headers["content-length"] = str(len(data))
        headers = sign(method, url, headers, _sha256(data), access_key=self.access_key, secret_key=self.secret_key, region=self.region,
                       service="s3", now=dt.datetime.now(dt.UTC))
        req = urllib.request.Request(url, data=data if method == "PUT" else None, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - the URL is the configured endpoint, http or https only
                return r.read()  # type: ignore[no-any-return]
        except urllib.error.HTTPError as e:
            if e.code == 404 and method == "GET":
                raise ObjectMissing(key) from e
            body = e.read()[:300].decode(errors="replace")
            code = re.search(r"<Code>([^<]+)</Code>", body)
            log.warning("object store refused %s: %s %s", method, e.code, code.group(1) if code else "")
            raise StorageError(f"The object store refused the request ({e.code}{', ' + code.group(1) if code else ''}).") from e
        except (urllib.error.URLError, OSError) as e:
            log.warning("object store not reached: %s", type(e).__name__)
            raise StorageError("The object store could not be reached.") from e

    def put(self, key: str, data: bytes) -> None:
        self._request("PUT", key, data)

    def get(self, key: str) -> bytes:
        return self._request("GET", key)

    def delete(self, key: str) -> None:
        self._request("DELETE", key)  # S3 answers 204 whether or not the object was there


def sqlite_file(database_url: str) -> Path | None:
    """The database file of a SQLite URL ("sqlite:////home/..." or "sqlite:///C:/Users/..."), or None for any other database."""
    if not database_url.startswith("sqlite:///") or ":memory:" in database_url:
        return None
    name = database_url.removeprefix("sqlite:///").split("?", 1)[0]
    return Path(name) if name else None


def default_folder(settings: Settings) -> Path:
    """The storage folder: CLP_STORAGE_DIR, or beside a SQLite database file ("civillabpro.db" keeps "civillabpro-files"), or
    "./files"."""
    if settings.storage_dir is not None:
        return settings.storage_dir
    db = sqlite_file(settings.database_url)
    return db.with_name(f"{db.stem}-files") if db is not None else Path("files")


def make_store(settings: Settings) -> FileStore:
    if settings.storage == "s3":
        return S3Store(settings.s3_endpoint or "", settings.s3_bucket or "", settings.s3_region, settings.s3_access_key or "",
                       settings.s3_secret_key or "", settings.s3_prefix)
    return LocalFolderStore(default_folder(settings))


_store: FileStore | None = None


def store() -> FileStore:
    """The configured store (made on first use); tests replace it with ``use_store``."""
    global _store
    if _store is None:
        _store = make_store(get_settings())
    return _store


def use_store(s: FileStore | None) -> None:
    """Replace the store (tests), or forget it so the next use reads the settings again."""
    global _store
    _store = s
