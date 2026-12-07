from __future__ import annotations

import re
import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require
from app.modules.identity.models import User
from app.modules.identity.permissions import P
from app.modules.standards import service
from app.modules.standards.schemas import (
    BookmarkIn,
    BookmarkOut,
    BuiltInResult,
    ClauseDetail,
    ClauseIn,
    FileIn,
    ImportResult,
    NoteIn,
    NoteOut,
    NoteUpdate,
    ResolveResult,
    SearchResult,
    StandardDetail,
    StandardIn,
    StandardOut,
    StandardUpdate,
)

router = APIRouter(prefix="/standards", tags=["standards"])
DB = Depends(get_db, scope="function")
CLAUSE = Query("", max_length=60, description='The clause as the library files it, "Cl. 26.5.1.1", "Table 19"; empty for the standard')


def _csv(body: str, stem: str) -> Response:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("-") or "standards"
    return Response(body.encode("utf-8"), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{safe}.csv"'})


@router.get("", response_model=list[StandardOut], summary="The organisation's register of standards")
def list_standards(user: User = Depends(require(P.STANDARDS_READ)), db: Session = DB) -> list[StandardOut]:
    return service.standard_out(db, service.list_standards(db, user.org_id))


@router.post("", response_model=StandardOut, status_code=status.HTTP_201_CREATED)
def create_standard(data: StandardIn, user: User = Depends(require(P.STANDARDS_MANAGE)), db: Session = DB) -> StandardOut:
    return service.standard_out(db, [service.create_standard(db, user, data)])[0]


@router.post("/load-built-in", response_model=BuiltInResult, summary="Add the built-in register's standards the organisation lacks")
def load_built_in(user: User = Depends(require(P.STANDARDS_MANAGE)), db: Session = DB) -> BuiltInResult:
    return service.load_built_in(db, user)


@router.post("/import", response_model=ImportResult, summary="Add and update standards, or their amendments, from a CSV or Excel file")
def import_register(data: FileIn, user: User = Depends(require(P.STANDARDS_MANAGE)), db: Session = DB) -> ImportResult:
    return service.import_register(db, user, data)


@router.get("/export.csv", summary="The register as CSV, in the form the import reads")
def export_register(user: User = Depends(require(P.STANDARDS_READ)), db: Session = DB) -> Response:
    return _csv(service.export_register(db, user.org_id), "register-of-standards")


@router.get("/amendments/export.csv", summary="Every standard's amendments as CSV, one a row, in the form the import reads")
def export_amendments(user: User = Depends(require(P.STANDARDS_READ)), db: Session = DB) -> Response:
    return _csv(service.export_amendments(db, user.org_id), "amendments-of-standards")


@router.get("/search", response_model=SearchResult)
def search(q: str = Query(min_length=1, max_length=200), user: User = Depends(require(P.STANDARDS_READ)), db: Session = DB) -> SearchResult:
    return service.search(db, user.org_id, q)


@router.get("/resolve", response_model=ResolveResult, summary="The clauses a calculation's reference cites, found in the register")
def resolve(ref: str = Query(min_length=1, max_length=300), user: User = Depends(require(P.STANDARDS_READ)), db: Session = DB) -> ResolveResult:
    return service.resolve(db, user.org_id, ref)


@router.get("/bookmarks", response_model=list[BookmarkOut], summary="The reader's own bookmarks")
def list_bookmarks(user: User = Depends(require(P.STANDARDS_READ)), db: Session = DB) -> list[BookmarkOut]:
    return service.list_bookmarks(db, user)


@router.patch("/notes/{note_id}", response_model=NoteOut)
def update_note(note_id: uuid.UUID, data: NoteUpdate, user: User = Depends(require(P.STANDARDS_NOTE)), db: Session = DB) -> NoteOut:
    return service.update_note(db, user, note_id, data)


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: uuid.UUID, user: User = Depends(require(P.STANDARDS_NOTE)), db: Session = DB) -> None:
    service.delete_note(db, user, note_id)


@router.get("/{standard_id}", response_model=StandardDetail)
def get_standard(standard_id: uuid.UUID, user: User = Depends(require(P.STANDARDS_READ)), db: Session = DB) -> StandardDetail:
    return service.standard_detail(db, user, standard_id)


@router.patch("/{standard_id}", response_model=StandardOut)
def update_standard(standard_id: uuid.UUID, data: StandardUpdate, user: User = Depends(require(P.STANDARDS_MANAGE)), db: Session = DB) -> StandardOut:
    return service.standard_out(db, [service.update_standard(db, user, standard_id, data)])[0]


@router.delete("/{standard_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_standard(standard_id: uuid.UUID, user: User = Depends(require(P.STANDARDS_MANAGE)), db: Session = DB) -> None:
    service.delete_standard(db, user, standard_id)


@router.post("/{standard_id}/clauses/import", response_model=ImportResult, summary="Add and update clause entries from a file")
def import_clauses(standard_id: uuid.UUID, data: FileIn, user: User = Depends(require(P.STANDARDS_MANAGE)), db: Session = DB) -> ImportResult:
    return service.import_clauses(db, user, standard_id, data)


@router.get("/{standard_id}/clauses/export.csv", summary="The organisation's clause entries as CSV, in the form the import reads")
def export_clauses(standard_id: uuid.UUID, user: User = Depends(require(P.STANDARDS_READ)), db: Session = DB) -> Response:
    s, body = service.export_clauses(db, user.org_id, standard_id)
    return _csv(body, f"clauses-{service.key_of(s)}")


@router.get("/{standard_id}/clause", response_model=ClauseDetail, summary="A clause: the entry, notes, the engines and designs citing it")
def get_clause(standard_id: uuid.UUID, key: str = CLAUSE, user: User = Depends(require(P.STANDARDS_READ)), db: Session = DB) -> ClauseDetail:
    return service.clause_detail(db, user, standard_id, key)


@router.put("/{standard_id}/clause", response_model=ClauseDetail, summary="The organisation's title and summary of a clause")
def save_clause(standard_id: uuid.UUID, data: ClauseIn, key: str = CLAUSE, user: User = Depends(require(P.STANDARDS_MANAGE)),
                db: Session = DB) -> ClauseDetail:
    service.save_clause(db, user, standard_id, key, data)
    db.flush()
    return service.clause_detail(db, user, standard_id, key)


@router.post("/{standard_id}/notes", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def add_note(standard_id: uuid.UUID, data: NoteIn, user: User = Depends(require(P.STANDARDS_NOTE)), db: Session = DB) -> NoteOut:
    return service.add_note(db, user, standard_id, data)


@router.put("/{standard_id}/bookmark", response_model=BookmarkOut, summary="Bookmark a clause (or the standard) for oneself")
def put_bookmark(standard_id: uuid.UUID, data: BookmarkIn, key: str = CLAUSE, user: User = Depends(require(P.STANDARDS_READ)),
                 db: Session = DB) -> BookmarkOut:
    return service.put_bookmark(db, user, standard_id, key, data.note)


@router.delete("/{standard_id}/bookmark", status_code=status.HTTP_204_NO_CONTENT)
def delete_bookmark(standard_id: uuid.UUID, key: str = CLAUSE, user: User = Depends(require(P.STANDARDS_READ)), db: Session = DB) -> None:
    service.delete_bookmark(db, user, standard_id, key)
