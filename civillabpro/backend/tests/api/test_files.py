"""A project's files (PLAT-012): upload, list, download, rename, delete; the store kept in step with the database; files in the
project archive and in the backup."""

import base64
import hashlib
import json
import sqlite3
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.core.storage import LocalFolderStore
from app.modules.files import backup, service
from app.modules.files.models import StoredFile
from app.modules.identity.models import AuditLog
from app.modules.projects.models import Project
from tests.conftest import register

PDF = b"%PDF-1.7\n% soil investigation, bore holes BH1 to BH4\n" * 20


def _upload(client, headers, project, name="Soil report.pdf", data=PDF, **params):
    return client.post(f"/api/v1/projects/{project['id']}/files", headers=headers, params={"name": name, **params}, content=data)


def _objects(store: LocalFolderStore) -> list[str]:
    return sorted(str(p.relative_to(store.root)) for p in store.root.rglob("*") if p.is_file()) if store.root.exists() else []


def _actions() -> list[str]:
    with Session(get_engine()) as s:
        return list(s.scalars(select(AuditLog.action).order_by(AuditLog.created_at)))


def test_a_file_is_added_listed_and_downloaded_as_it_was(client, team, project, file_store):
    r = _upload(client, team["engineer"], project, name="C:\\fakepath\\Soil report.pdf", description="  Geotechnical report, March  ")
    assert r.status_code == 201, r.text
    f = r.json()
    assert (f["name"], f["description"], f["media_type"], f["size"]) == ("Soil report.pdf", "Geotechnical report, March", "application/pdf", len(PDF))
    assert f["sha256"] == hashlib.sha256(PDF).hexdigest() and f["uploaded_by_name"] == "Engineer User"
    assert f["project_id"] == project["id"]
    # the contents are in the store under the organisation and the file's id, not under the name given
    assert len(_objects(file_store)) == 1 and _objects(file_store)[0].endswith(f["id"]) and "Soil" not in _objects(file_store)[0]

    listed = client.get(f"/api/v1/projects/{project['id']}/files", headers=team["viewer"]).json()
    assert [x["id"] for x in listed["items"]] == [f["id"]]
    assert listed["total_size"] == len(PDF) and listed["max_size"] == 25 * 1024 * 1024

    r = client.get(f"/api/v1/files/{f['id']}/content", headers=team["viewer"])
    assert r.status_code == 200 and r.content == PDF
    assert r.headers["content-type"] == "application/pdf" and r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["content-disposition"] == "attachment; filename=\"Soil report.pdf\"; filename*=UTF-8''Soil%20report.pdf"
    assert client.get(f"/api/v1/files/{f['id']}", headers=team["reviewer"]).json() == f
    assert "file.uploaded" in _actions()


def test_who_may_add_rename_and_delete(client, team, project):
    for who in ("viewer", "reviewer"):
        r = _upload(client, team[who], project)
        assert r.status_code == 403 and "file:write" in r.json()["error"]["message"]
    fid = _upload(client, team["admin"], project).json()["id"]
    assert client.patch(f"/api/v1/files/{fid}", headers=team["viewer"], json={"name": "x.pdf"}).status_code == 403
    assert client.delete(f"/api/v1/files/{fid}", headers=team["reviewer"]).status_code == 403
    assert client.delete(f"/api/v1/files/{fid}", headers=team["engineer"]).status_code == 204


def test_names_types_and_limits(client, team, project, monkeypatch):
    eng = team["engineer"]
    f = _upload(client, eng, project, name="  GA   drawing\tRev B.DWG. ", data=b"AC1032 drawing").json()
    assert (f["name"], f["media_type"]) == ("GA drawing Rev B.DWG", "image/vnd.dwg")
    unknown = _upload(client, eng, project, name="notes.xyz123", data=b"<script>alert(1)</script>").json()
    assert unknown["media_type"] == "application/octet-stream"  # what the client said is not taken
    spoof = _upload(client, eng, project, name="photo\u202egpj.exe", data=b"MZ").json()["name"]
    assert spoof == "photogpj.exe"
    assert _upload(client, eng, project, name="क्\u200dष.pdf", data=b"%PDF").json()["name"] == "क्\u200dष.pdf"  # a joiner stays
    page = _upload(client, eng, project, name="page.html", data=b"<script>alert(1)</script>").json()
    r = client.get(f"/api/v1/files/{page['id']}/content", headers=eng)
    assert r.headers["content-disposition"].startswith("attachment;") and r.headers["x-content-type-options"] == "nosniff"
    long = _upload(client, eng, project, name="x" * 300 + ".pdf", data=b"%PDF").json()["name"]
    assert len(long) == 255 and long.endswith(".pdf")
    unicode = _upload(client, eng, project, name="नक्शा \"A\".pdf", data=b"%PDF").json()["id"]
    cd = client.get(f"/api/v1/files/{unicode}/content", headers=eng).headers["content-disposition"]
    assert cd == "attachment; filename=\"_____ _A_.pdf\"; filename*=UTF-8''%E0%A4%A8%E0%A4%95%E0%A5%8D%E0%A4%B6%E0%A4%BE%20%22A%22.pdf"

    r = _upload(client, eng, project, data=b"")
    assert r.status_code == 422 and "empty" in r.json()["error"]["message"]
    r = _upload(client, eng, project, name=" ../ ", data=b"x")
    assert r.status_code == 422 and "name" in r.json()["error"]["message"]
    monkeypatch.setattr(service, "max_bytes", lambda: 10)
    r = _upload(client, eng, project, data=b"x" * 11)
    assert r.status_code == 422 and "limit" in r.json()["error"]["message"]
    assert _upload(client, eng, project, data=b"x" * 10).status_code == 201


def test_another_organisation_finds_nothing(client, team, project):
    fid = _upload(client, team["engineer"], project).json()["id"]
    other = register(client, "owner@other.example", "Other Consultants", "Ravi Other")
    for method, url in (("get", f"/api/v1/files/{fid}"), ("get", f"/api/v1/files/{fid}/content"), ("patch", f"/api/v1/files/{fid}"),
                        ("delete", f"/api/v1/files/{fid}"), ("get", f"/api/v1/projects/{project['id']}/files")):
        r = client.request(method.upper(), url, headers=other, json={"name": "mine.pdf"} if method == "patch" else None)
        assert r.status_code == 404, (method, url, r.status_code)
    r = _upload(client, other, project)
    assert r.status_code == 404 and r.json()["error"]["message"] == "Project not found."
    assert client.get(f"/api/v1/files/{fid}", headers=team["viewer"]).json()["name"] == "Soil report.pdf"


def test_rename_and_describe(client, team, project):
    fid = _upload(client, team["engineer"], project, name="scan.pdf").json()["id"]
    r = client.patch(f"/api/v1/files/{fid}", headers=team["engineer"], json={"name": "Site photo 1.jpg", "description": "North face"})
    assert r.status_code == 200
    assert (r.json()["name"], r.json()["media_type"], r.json()["description"]) == ("Site photo 1.jpg", "image/jpeg", "North face")
    assert client.patch(f"/api/v1/files/{fid}", headers=team["engineer"], json={"name": ""}).status_code == 422
    assert client.patch(f"/api/v1/files/{fid}", headers=team["engineer"], json={"size": 5}).status_code == 422
    assert client.get(f"/api/v1/files/{fid}/content", headers=team["engineer"]).content == PDF  # the contents are not touched
    assert _actions().count("file.updated") == 1


def test_contents_changed_or_lost_in_the_store_are_not_served(client, team, project, file_store):
    fid = _upload(client, team["engineer"], project).json()["id"]
    key = _objects(file_store)[0]
    (file_store.root / key).write_bytes(PDF.replace(b"BH4", b"BH5"))  # same size, other contents
    r = client.get(f"/api/v1/files/{fid}/content", headers=team["engineer"])
    assert r.status_code == 503 and "not what was uploaded" in r.json()["error"]["message"]
    (file_store.root / key).unlink()
    r = client.get(f"/api/v1/files/{fid}/content", headers=team["engineer"])
    assert r.status_code == 503 and "missing from the file storage" in r.json()["error"]["message"]
    assert client.delete(f"/api/v1/files/{fid}", headers=team["engineer"]).status_code == 204  # a lost file can still be deleted


def test_deleting_a_file_or_its_project_removes_the_contents(client, team, project, file_store):
    a = _upload(client, team["engineer"], project, name="a.pdf").json()["id"]
    _upload(client, team["engineer"], project, name="b.pdf")
    assert len(_objects(file_store)) == 2
    assert client.delete(f"/api/v1/files/{a}", headers=team["engineer"]).status_code == 204
    assert len(_objects(file_store)) == 1 and client.get(f"/api/v1/files/{a}", headers=team["engineer"]).status_code == 404
    assert "file.deleted" in _actions()
    assert client.delete(f"/api/v1/projects/{project['id']}", headers=team["owner"]).status_code == 204
    assert _objects(file_store) == []


def test_contents_written_by_a_failed_request_are_removed(client, team, project, file_store, monkeypatch):
    def fail(*_args, **_kwargs):
        raise RuntimeError("the audit could not be written")

    monkeypatch.setattr(service, "audit", fail)
    assert _upload(client, team["engineer"], project).status_code == 500
    assert _objects(file_store) == []
    monkeypatch.undo()
    assert client.get(f"/api/v1/projects/{project['id']}/files", headers=team["engineer"]).json()["items"] == []


def test_a_deletion_rolled_back_keeps_the_contents(client, team, project, file_store):
    fid = _upload(client, team["engineer"], project).json()["id"]
    with Session(get_engine()) as s:
        f = s.get(StoredFile, uuid.UUID(fid))
        key = f.storage_key
        s.delete(f)
        s.flush()
        assert s.info[service.DOOMED] == [key]
        s.rollback()
        s.delete(s.get(Project, uuid.UUID(project["id"])))  # the project's files too
        s.flush()
        assert s.info[service.DOOMED] == [key]
        s.rollback()
        assert service.DOOMED not in s.info
    assert client.get(f"/api/v1/files/{fid}/content", headers=team["engineer"]).content == PDF


def test_files_travel_in_the_project_archive(client, team, project, file_store):
    fid = _upload(client, team["engineer"], project, description="Bore logs").json()["id"]
    archive = client.get(f"/api/v1/projects/{project['id']}/export", headers=team["viewer"]).json()
    assert archive["format_version"] == 5
    (rec,) = archive["files"]
    assert (rec["name"], rec["description"], rec["size"], rec["uploaded_by_name"]) == ("Soil report.pdf", "Bore logs", len(PDF), "Engineer User")
    assert base64.b64decode(rec["data"]) == PDF
    lean = client.get(f"/api/v1/projects/{project['id']}/export", headers=team["viewer"], params={"files": "false"}).json()
    assert lean["files"] == []

    other = register(client, "owner@other.example", "Other Consultants", "Ravi Other")
    for change, message in (({"data": base64.b64encode(PDF[:-1] + b"!").decode()}, "do not match"), ({"data": "not base64!"}, "not readable")):
        bad = json.loads(json.dumps(archive))
        bad["files"][0].update(change)
        r = client.post("/api/v1/projects/import", headers=other, json=bad)
        assert r.status_code == 422 and message in r.json()["error"]["message"], r.text
    assert len(_objects(file_store)) == 1  # the refusals stored nothing

    r = client.post("/api/v1/projects/import", headers=other, json=archive)
    assert r.status_code == 201, r.text
    assert r.json()["files"] == 1
    new_project = r.json()["project"]["id"]
    (copy,) = client.get(f"/api/v1/projects/{new_project}/files", headers=other).json()["items"]
    assert copy["id"] != fid and copy["sha256"] == rec["sha256"] and copy["uploaded_by_name"] == "Engineer User"
    assert client.get(f"/api/v1/files/{copy['id']}/content", headers=other).content == PDF
    assert len(_objects(file_store)) == 2  # its own contents, under the other organisation

    # an archive of an earlier version has no files and still imports
    v3 = json.loads(json.dumps(lean))
    v3["format_version"] = 3
    del v3["files"]
    assert client.post("/api/v1/projects/import", headers=other, json=v3).json()["files"] == 0


def test_the_backup_carries_the_files_and_a_restore_puts_them_back(client, team, project, file_store, tmp_path):
    if get_engine().dialect.name != "sqlite":
        pytest.skip("the backup is of a SQLite database")
    fid = _upload(client, team["engineer"], project).json()["id"]
    _upload(client, team["engineer"], project, name="photo.jpg", data=b"\xff\xd8\xff photo")
    lost = _objects(file_store)[0]
    (file_store.root / lost).unlink()  # one file's contents lost before the backup
    r = client.get("/api/v1/admin/backup", headers=team["owner"])
    assert r.status_code == 200
    db = tmp_path / "restored.db"
    db.write_bytes(r.content)
    con = sqlite3.connect(db)
    assert con.execute(f"select count(*) from {backup.TABLE}").fetchone()[0] == 1
    con.close()
    with Session(get_engine()) as s:
        note = s.scalars(select(AuditLog.summary).where(AuditLog.action == "data.backup")).one()
    assert note == "Database backed up with 2 files, 1 of them missing or damaged in the file storage and left out"

    elsewhere = LocalFolderStore(tmp_path / "restored-files")
    assert backup.unpack(db, elsewhere) == 1
    assert backup.unpack(db, elsewhere) == 0  # the table is gone: a second start writes nothing
    con = sqlite3.connect(db)
    assert con.execute("select count(*) from sqlite_master where name = ?", (backup.TABLE,)).fetchone()[0] == 0
    kept = {k: h for k, h in con.execute("select storage_key, sha256 from files")}
    con.close()
    (restored,) = _objects(elsewhere)
    assert restored != lost and hashlib.sha256((elsewhere.root / restored).read_bytes()).hexdigest() == kept[restored]
    assert len(kept) == 2 and fid in "".join(kept)
