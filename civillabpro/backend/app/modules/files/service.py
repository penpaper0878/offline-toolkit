"""A project's files (PLAT-012): drawings, soil reports, letters and photographs kept with the project.

The database holds what is known of each file (name, description, size, SHA-256 digest, who added it) and the key of its contents;
the contents are in the file store (``app/core/storage.py``). The two are kept in step with the transaction:

* contents written for a new record are removed again if the transaction is rolled back (``after_rollback``);
* contents of a deleted record, or of every file of a deleted project, are removed only once the deletion is committed
  (``before_flush`` notes the keys, ``after_commit`` removes them), so a failed request never loses a file.

A store that cannot be reached when contents are removed leaves them behind; they take space but no one can reach them.
Reading a file checks its size and digest, so contents changed or damaged in the store are not served as the file.
"""

from __future__ import annotations

import hashlib
import logging
import mimetypes
import os
import re
import unicodedata
import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.core import storage
from app.core.config import get_settings
from app.core.errors import Invalid, NotFound, Unavailable
from app.modules.files.models import StoredFile
from app.modules.files.schemas import FileUpdate
from app.modules.identity.models import User
from app.modules.identity.service import audit
from app.modules.projects import access
from app.modules.projects.models import Project
from app.modules.projects.service import get_project

log = logging.getLogger("clp.files")
WRITTEN = "clp_store_written"  # keys written in this transaction: removed if it is rolled back
DOOMED = "clp_store_delete"  # keys of records deleted in this transaction: removed once it is committed
MAX_DESCRIPTION = 2000
# A context that keeps a file as part of a record of its own (the document register, PLAT-013) refuses the file's deletion through a
# guard: it raises Conflict saying what holds the file. Files does not depend on those contexts; they add their guards themselves.
DELETION_GUARDS: list[Callable[[Session, StoredFile], None]] = []

_TYPES = mimetypes.MimeTypes()  # the standard library's own table, not this computer's: the same answer on every machine
for _ext, _kind in ((".dwg", "image/vnd.dwg"), (".dxf", "image/vnd.dxf"), (".ifc", "application/x-step"), (".csv", "text/csv"),
                    (".md", "text/markdown"), (".kml", "application/vnd.google-earth.kml+xml"), (".kmz", "application/vnd.google-earth.kmz"),
                    (".xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
                    (".docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
                    (".pptx", "application/vnd.openxmlformats-officedocument.presentationml.presentation")):
    _TYPES.add_type(_kind, _ext)


def max_bytes() -> int:
    """The largest file one upload may carry (CLP_FILE_MAX_MB)."""
    return get_settings().file_max_mb * 1024 * 1024


_BIDI = {chr(c) for c in (*range(0x202A, 0x202F), *range(0x2066, 0x206A))}  # direction overrides: "photo\u202egpj.exe" shows as "photoexe.jpg"


def clean_name(raw: str) -> str:
    """The name a file is listed and downloaded under: the last part of what was given (a browser may send a path), its white
    space collapsed, without control characters or direction overrides, no trailing dots or spaces, at most 255 characters with its
    extension kept. Joiners (U+200C, U+200D), which Indian scripts need, stay."""
    name = " ".join(unicodedata.normalize("NFC", re.split(r"[\\/]", raw)[-1]).split())
    name = "".join(ch for ch in name if unicodedata.category(ch) not in ("Cc", "Cs") and ch not in _BIDI).strip().rstrip(" .")
    if name in ("", ".", ".."):
        raise Invalid("Give the file a name.")
    if len(name) > 255:
        stem, ext = os.path.splitext(name)
        ext = ext if len(ext) <= 20 else ""
        name = stem[: 255 - len(ext)].rstrip(" .") + ext
    return name


def media_type(name: str) -> str:
    """The media type of a name's extension; what the client said is not taken, and anything unknown is plain bytes."""
    ext = os.path.splitext(name)[1].lower()
    return _TYPES.types_map[True].get(ext) or _TYPES.types_map[False].get(ext) or "application/octet-stream"


def put(db: Session, key: str, data: bytes) -> None:
    """Write the contents of a record this transaction adds; if the transaction is rolled back they are removed again."""
    db.info.setdefault(WRITTEN, []).append(key)  # noted first: contents half written by a failed put are cleaned up too
    try:
        storage.store().put(key, data)
    except storage.StorageError as e:
        raise Unavailable(str(e)) from e


def contents(f: StoredFile) -> bytes:
    """A file's contents, checked against its size and digest."""
    try:
        data = storage.store().get(f.storage_key)
    except storage.ObjectMissing as e:
        log.warning("file %s: no contents in the store", f.id)
        raise Unavailable(f"The contents of {f.name} are missing from the file storage. Restore them from a backup, or upload the file again.") from e
    except storage.StorageError as e:
        raise Unavailable(str(e)) from e
    if len(data) != f.size or hashlib.sha256(data).hexdigest() != f.sha256:
        log.warning("file %s: contents do not match the recorded digest", f.id)
        raise Unavailable(f"The contents of {f.name} in the file storage are not what was uploaded (the digest differs), so they are not "
                          "served. Restore the file from a backup, or upload it again.")
    return data


def _record(actor: User, project: Project, name: str, description: str, data: bytes) -> StoredFile:
    if not data:
        raise Invalid("The file is empty. Choose the file again.")
    if len(data) > max_bytes():
        raise Invalid(f"{name} is {len(data) / 1048576:.1f} MB; the limit is {get_settings().file_max_mb} MB.")
    if len(description) > MAX_DESCRIPTION:
        raise Invalid(f"description: at most {MAX_DESCRIPTION} characters.")
    clean = clean_name(name)
    f = StoredFile(id=uuid.uuid4(), org_id=project.org_id, project_id=project.id, name=clean, description=description.strip(),
                   media_type=media_type(clean), size=len(data), sha256=hashlib.sha256(data).hexdigest(), uploaded_by=actor.id,
                   uploaded_by_name=actor.full_name)
    f.storage_key = f"{project.org_id}/{f.id}"
    return f


def upload(db: Session, actor: User, project_id: uuid.UUID, name: str, data: bytes, description: str = "") -> StoredFile:
    project = get_project(db, actor, project_id)
    f = _record(actor, project, name, description, data)
    put(db, f.storage_key, data)
    db.add(f)
    db.flush()
    audit(db, actor, "file.uploaded", "file", f.id, f"File {f.name} added to project {project.code}", {"size": f.size, "sha256": f.sha256},
          project_id=project.id)
    return f


def add_recorded(db: Session, actor: User, project: Project, name: str, description: str, data: bytes, uploaded_by_name: str,
                 created_at: Any) -> StoredFile:
    """A file as another installation recorded it (a project archive): who added it and when are kept as they were."""
    f = _record(actor, project, name, description, data)
    f.uploaded_by, f.uploaded_by_name, f.created_at, f.updated_at = None, uploaded_by_name, created_at, created_at
    put(db, f.storage_key, data)
    db.add(f)
    return f


def list_files(db: Session, viewer: User, project_id: uuid.UUID) -> dict[str, Any]:
    project = get_project(db, viewer, project_id)
    items = list(db.scalars(select(StoredFile).where(StoredFile.org_id == viewer.org_id, StoredFile.project_id == project.id)
                            .order_by(StoredFile.created_at.desc(), StoredFile.name)))
    return {"items": items, "total_size": sum(f.size for f in items), "max_size": max_bytes()}


def project_files(db: Session, project: Project) -> list[StoredFile]:
    """Every file of a project its caller has already opened, oldest first."""
    return list(db.scalars(select(StoredFile).where(StoredFile.project_id == project.id).order_by(StoredFile.created_at, StoredFile.name)))


def get_file(db: Session, viewer: User, file_id: uuid.UUID) -> StoredFile:
    """A file of a project the viewer may open; another organisation's file, or one in a project closed to them, is not found."""
    f = db.get(StoredFile, file_id)
    if f is None or f.org_id != viewer.org_id or not access.can_open_id(db, viewer, f.project_id):
        raise NotFound("File not found.")
    return f


def read(db: Session, viewer: User, file_id: uuid.UUID) -> tuple[StoredFile, bytes]:
    f = get_file(db, viewer, file_id)
    return f, contents(f)


def update(db: Session, actor: User, file_id: uuid.UUID, data: FileUpdate) -> StoredFile:
    f = get_file(db, actor, file_id)
    changes: dict[str, Any] = {}
    if data.name is not None and clean_name(data.name) != f.name:
        changes["name"] = {"from": f.name, "to": clean_name(data.name)}
        f.name = clean_name(data.name)
        f.media_type = media_type(f.name)
    if data.description is not None and data.description.strip() != f.description:
        changes["description"] = True
        f.description = data.description.strip()
    if changes:
        db.flush()
        audit(db, actor, "file.updated", "file", f.id, f"File {f.name} renamed" if "name" in changes else f"File {f.name}: description changed",
              changes, project_id=f.project_id)
    return f


def delete(db: Session, actor: User, file_id: uuid.UUID) -> None:
    f = get_file(db, actor, file_id)
    for guard in DELETION_GUARDS:
        guard(db, f)
    audit(db, actor, "file.deleted", "file", f.id, f"File {f.name} deleted", {"size": f.size, "sha256": f.sha256}, project_id=f.project_id)
    db.delete(f)


# ----------------------------------------------------------------------------- keeping the store in step with the transaction


def _remove(key: str) -> None:
    try:
        storage.store().delete(key)
    except (storage.StorageError, ValueError) as e:
        log.warning("stored contents not removed (left behind, unreachable): %s", type(e).__name__)


@event.listens_for(Session, "before_flush")
def _note_deleted(session: Session, _context: Any, _instances: Any) -> None:
    keys = [o.storage_key for o in session.deleted if isinstance(o, StoredFile)]
    projects = [o.id for o in session.deleted if isinstance(o, Project)]
    if projects:  # the database removes their files' rows (ON DELETE CASCADE); their contents go once that is committed
        with session.no_autoflush:
            keys += session.scalars(select(StoredFile.storage_key).where(StoredFile.project_id.in_(projects)))
    if keys:
        session.info.setdefault(DOOMED, []).extend(keys)


@event.listens_for(Session, "after_commit")
def _after_commit(session: Session) -> None:
    session.info.pop(WRITTEN, None)
    for key in session.info.pop(DOOMED, []):
        _remove(key)


@event.listens_for(Session, "after_rollback")
def _after_rollback(session: Session) -> None:
    session.info.pop(DOOMED, None)
    for key in session.info.pop(WRITTEN, []):
        _remove(key)
