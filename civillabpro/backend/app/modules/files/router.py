"""A project's files (PLAT-012). An upload is the file itself as the request body, its name in the query."""

from __future__ import annotations

import urllib.parse
import uuid

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require
from app.core.errors import Invalid
from app.modules.files import service
from app.modules.files.models import StoredFile
from app.modules.files.schemas import FileList, FileOut, FileUpdate
from app.modules.identity.models import User
from app.modules.identity.permissions import P

router = APIRouter(tags=["files"])
DB = Depends(get_db, scope="function")


@router.get("/projects/{project_id}/files", response_model=FileList, summary="The project's files, newest first")
def list_files(project_id: uuid.UUID, user: User = Depends(require(P.PROJECT_READ)), db: Session = DB) -> dict[str, object]:
    return service.list_files(db, user, project_id)


@router.post("/projects/{project_id}/files", response_model=FileOut, status_code=status.HTTP_201_CREATED,
             summary="Add a file: the request body is the file, its name in the query")
async def upload(request: Request, project_id: uuid.UUID, name: str = Query(min_length=1, max_length=1000),
                 description: str = Query("", max_length=service.MAX_DESCRIPTION), user: User = Depends(require(P.FILE_WRITE)),
                 db: Session = DB) -> StoredFile:
    limit = service.max_bytes()
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit:
        raise Invalid(f"The file is {int(declared) / 1048576:.1f} MB; the limit is {limit // 1048576} MB.")
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > limit:
            raise Invalid(f"The file is larger than {limit // 1048576} MB, the limit for one file.")
    # Hashing and writing to the store (a disk or a network) are not for the event loop.
    return await run_in_threadpool(service.upload, db, user, project_id, name, bytes(raw), description)


@router.get("/files/{file_id}", response_model=FileOut, summary="What is recorded of a file")
def get_file(file_id: uuid.UUID, user: User = Depends(require(P.PROJECT_READ)), db: Session = DB) -> StoredFile:
    return service.get_file(db, user, file_id)


def disposition(name: str) -> str:
    """``attachment`` with the name twice: plain ASCII for old clients, and RFC 5987 UTF-8 for the rest."""
    ascii_name = "".join(ch if 32 <= ord(ch) < 127 and ch not in '"\\' else "_" for ch in name)
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{urllib.parse.quote(name, safe='')}"


@router.get("/files/{file_id}/content", response_class=Response, summary="The file, as it was uploaded (checked against its digest)")
def download(file_id: uuid.UUID, user: User = Depends(require(P.PROJECT_READ)), db: Session = DB) -> Response:
    f, data = service.read(db, user, file_id)
    # Always a download, never shown in the API's own origin, and the browser may not guess another type from the contents.
    return Response(data, media_type=f.media_type, headers={"Content-Disposition": disposition(f.name), "X-Content-Type-Options": "nosniff",
                                                            "Cache-Control": "private, no-store"})


@router.patch("/files/{file_id}", response_model=FileOut, summary="Rename a file or change its description")
def update(file_id: uuid.UUID, data: FileUpdate, user: User = Depends(require(P.FILE_WRITE)), db: Session = DB) -> StoredFile:
    return service.update(db, user, file_id, data)


@router.delete("/files/{file_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a file; its contents go once that is committed")
def delete(file_id: uuid.UUID, user: User = Depends(require(P.FILE_WRITE)), db: Session = DB) -> None:
    service.delete(db, user, file_id)
