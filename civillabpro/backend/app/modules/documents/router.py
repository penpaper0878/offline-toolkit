"""Document control (PLAT-013): the project's document register, its transmittals, and their papers."""

from __future__ import annotations

import re
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Response, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.core.database import get_db, utcnow
from app.core.deps import require
from app.modules.documents import exports, service
from app.modules.documents.schemas import (
    DocumentIn,
    DocumentList,
    DocumentOut,
    DocumentUpdate,
    ReceiptIn,
    RevisionIn,
    RevisionUpdate,
    TransmittalIn,
    TransmittalOut,
    TransmittalSummary,
    TransmittalUpdate,
)
from app.modules.identity.models import User
from app.modules.identity.permissions import P
from app.modules.identity.service import letterhead

router = APIRouter(tags=["documents"])
DB = Depends(get_db, scope="function")


def _attachment(stem: str, suffix: str) -> dict[str, str]:
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_") or "document"
    return {"Content-Disposition": f'attachment; filename="{safe}{suffix}"'}


@router.get("/projects/{project_id}/documents", response_model=DocumentList, summary="The project's document register, in number order")
def list_documents(project_id: uuid.UUID, user: User = Depends(require(P.PROJECT_READ)), db: Session = DB) -> dict[str, Any]:
    return service.list_documents(db, user, project_id)


@router.post("/projects/{project_id}/documents", response_model=DocumentOut, status_code=status.HTTP_201_CREATED,
             summary="Register a document with its first revision: a project file, or a design's calculation report")
async def register_document(project_id: uuid.UUID, data: DocumentIn, user: User = Depends(require(P.DOCUMENT_WRITE)), db: Session = DB) -> dict[str, Any]:
    # A design's report is rendered and written to the file store: not for the event loop.
    return await run_in_threadpool(service.register_document, db, user, project_id, data)


@router.get("/projects/{project_id}/documents/register.pdf", response_class=Response, summary="The document register (PDF, A4)")
def register_pdf(project_id: uuid.UUID, user: User = Depends(require(P.PROJECT_READ)), db: Session = DB) -> Response:
    project, docs, ts = service.register_rows(db, user, project_id)
    data = exports.build_register_pdf(_register_meta(user, project, docs), docs, ts)
    return Response(data, media_type="application/pdf", headers=_attachment(f"{project.code}_document_register", ".pdf"))


@router.get("/projects/{project_id}/documents/register.xlsx", response_class=Response, summary="The document register (Excel)")
def register_xlsx(project_id: uuid.UUID, user: User = Depends(require(P.PROJECT_READ)), db: Session = DB) -> Response:
    project, docs, ts = service.register_rows(db, user, project_id)
    data = exports.build_register_xlsx(_register_meta(user, project, docs), docs, ts)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers=_attachment(f"{project.code}_document_register", ".xlsx"))


def _register_meta(user: User, project: Any, docs: list[dict[str, Any]]) -> dict[str, Any]:
    return {**letterhead(user.organization), "project": project.name, "job": project.code, "client": project.client or "-",
            "calculation": "Document register", "revision": str(len(docs)), "designed": user.full_name, "checked": "-",
            "date": utcnow().strftime("%d %b %Y"), "footer": f"CivilLabPro OS  |  document register of {project.code}, as it stood when printed"}


@router.get("/documents/{document_id}", response_model=DocumentOut, summary="A document with its revisions, newest first")
def get_document(document_id: uuid.UUID, user: User = Depends(require(P.PROJECT_READ)), db: Session = DB) -> dict[str, Any]:
    return service.document_detail(db, user, document_id)


@router.patch("/documents/{document_id}", response_model=DocumentOut, summary="Change a document's number, title or kind")
def update_document(document_id: uuid.UUID, data: DocumentUpdate, user: User = Depends(require(P.DOCUMENT_WRITE)), db: Session = DB) -> dict[str, Any]:
    return service.update_document(db, user, document_id, data)


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a document that never went out; its files stay")
def delete_document(document_id: uuid.UUID, user: User = Depends(require(P.DOCUMENT_WRITE)), db: Session = DB) -> None:
    service.delete_document(db, user, document_id)


@router.post("/documents/{document_id}/revisions", response_model=DocumentOut, status_code=status.HTTP_201_CREATED, summary="Add the next revision")
async def add_revision(document_id: uuid.UUID, data: RevisionIn, user: User = Depends(require(P.DOCUMENT_WRITE)), db: Session = DB) -> dict[str, Any]:
    return await run_in_threadpool(service.add_revision, db, user, document_id, data)


@router.patch("/document-revisions/{revision_id}", response_model=DocumentOut, summary="Change a revision's status, date or note until it is sent")
def update_revision(revision_id: uuid.UUID, data: RevisionUpdate, user: User = Depends(require(P.DOCUMENT_WRITE)), db: Session = DB) -> dict[str, Any]:
    return service.update_revision(db, user, revision_id, data)


@router.delete("/document-revisions/{revision_id}", response_model=DocumentOut, summary="Delete a document's latest revision that never went out")
def delete_revision(revision_id: uuid.UUID, user: User = Depends(require(P.DOCUMENT_WRITE)), db: Session = DB) -> dict[str, Any]:
    return service.delete_revision(db, user, revision_id)


@router.get("/projects/{project_id}/transmittals", response_model=list[TransmittalSummary], summary="The project's transmittals, newest first")
def list_transmittals(project_id: uuid.UUID, user: User = Depends(require(P.PROJECT_READ)), db: Session = DB) -> list[dict[str, Any]]:
    return service.list_transmittals(db, user, project_id)


@router.post("/projects/{project_id}/transmittals", response_model=TransmittalOut, status_code=status.HTTP_201_CREATED, summary="Prepare a transmittal")
def create_transmittal(project_id: uuid.UUID, data: TransmittalIn, user: User = Depends(require(P.DOCUMENT_WRITE)), db: Session = DB) -> dict[str, Any]:
    return service.create_transmittal(db, user, project_id, data)


@router.get("/transmittals/{transmittal_id}", response_model=TransmittalOut, summary="A transmittal: a draft as it stands, an issued one as it went out")
def get_transmittal(transmittal_id: uuid.UUID, user: User = Depends(require(P.PROJECT_READ)), db: Session = DB) -> dict[str, Any]:
    return service.transmittal_detail(db, user, transmittal_id)


@router.patch("/transmittals/{transmittal_id}", response_model=TransmittalOut, summary="Change a draft; items, when given, replace its list")
def update_transmittal(transmittal_id: uuid.UUID, data: TransmittalUpdate, user: User = Depends(require(P.DOCUMENT_WRITE)), db: Session = DB) -> dict[str, Any]:
    return service.update_transmittal(db, user, transmittal_id, data)


@router.delete("/transmittals/{transmittal_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a draft transmittal")
def delete_transmittal(transmittal_id: uuid.UUID, user: User = Depends(require(P.DOCUMENT_WRITE)), db: Session = DB) -> None:
    service.delete_transmittal(db, user, transmittal_id)


@router.post("/transmittals/{transmittal_id}/issue", response_model=TransmittalOut, summary="Issue a draft: each document's current revision goes")
def issue_transmittal(transmittal_id: uuid.UUID, user: User = Depends(require(P.DOCUMENT_ISSUE)), db: Session = DB) -> dict[str, Any]:
    return service.issue_transmittal(db, user, transmittal_id)


@router.post("/transmittals/{transmittal_id}/receipt", response_model=TransmittalOut, summary="Record who received an issued transmittal, and when")
def record_receipt(transmittal_id: uuid.UUID, data: ReceiptIn, user: User = Depends(require(P.DOCUMENT_ISSUE)), db: Session = DB) -> dict[str, Any]:
    return service.record_receipt(db, user, transmittal_id, data)


@router.get("/transmittals/{transmittal_id}/transmittal.pdf", response_class=Response, summary="The transmittal with its receipt (PDF, A4)")
def transmittal_pdf(transmittal_id: uuid.UUID, user: User = Depends(require(P.PROJECT_READ)), db: Session = DB) -> Response:
    project, t = service.transmittal_paper(db, user, transmittal_id)
    issued = t["status"] == "issued"
    meta = {**letterhead(user.organization), "project": project["name"], "job": project["code"], "client": project["client"] or "-",
            "calculation": t["reference"], "revision": "Issued" if issued else "Draft", "designed": t["prepared_by_name"] or "-",
            "checked": t["issued_by_name"] or "-", "date": (t["issued_at"] or utcnow()).strftime("%d %b %Y"),
            "footer": f"CivilLabPro OS  |  transmittal {t['reference']}" + ("" if issued else "  |  DRAFT, not issued")}
    return Response(exports.build_transmittal_pdf(meta, t), media_type="application/pdf", headers=_attachment(t["reference"], ".pdf"))
