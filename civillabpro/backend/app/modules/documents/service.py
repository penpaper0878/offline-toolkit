"""Document control (PLAT-013): a project's document register and its transmittals.

* Reading needs the project's access (``project:read``). Registering documents, adding revisions and preparing transmittals need
  ``document:write``; issuing a transmittal and recording its receipt need ``document:issue``.
* Each revision is a file of the project (PLAT-012). While a revision keeps a file, the file is not deleted (a guard on the files
  service). A design's calculation is rendered as its PDF report when the revision is recorded and kept as a file, so what was
  issued stays as it was when the design is revised.
* What went out stays as it went out. A revision sent on an issued transmittal is not changed or deleted; its document is not
  renumbered or deleted; and the issued transmittal keeps its own record of what it sent (``sent``), so its PDF prints the same.
"""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.core.errors import Conflict, Invalid, NotFound
from app.modules.documents.domain import register as rules
from app.modules.documents.models import Document, DocumentRevision, Transmittal, TransmittalItem
from app.modules.documents.schemas import (
    DocumentIn,
    DocumentUpdate,
    ItemIn,
    ReceiptIn,
    RevisionIn,
    RevisionUpdate,
    TransmittalIn,
    TransmittalUpdate,
)
from app.modules.files import service as files
from app.modules.identity.models import User
from app.modules.identity.service import audit
from app.modules.projects import access
from app.modules.projects.service import get_project
from app.modules.structural import reports as structural_reports
from app.modules.structural import service as structural


def _valid(fn: Any, *args: Any) -> Any:
    try:
        return fn(*args)
    except ValueError as e:
        raise Invalid(str(e)) from e


def _kind(kind: str) -> str:
    if kind not in rules.KINDS:
        raise Invalid(f"Choose the kind of document from: {', '.join(label.lower() for label, _ in rules.KINDS.values())}.")
    return kind


def _purpose(purpose: str) -> str:
    if purpose not in rules.PURPOSES:
        raise Invalid(f"Choose the purpose from: {', '.join(rules.PURPOSES.values())}.")
    return purpose


def _brief(f: Any) -> dict[str, Any]:
    return {"id": f.id, "name": f.name, "media_type": f.media_type, "size": f.size, "sha256": f.sha256}


def _to(t: Transmittal) -> str:
    return ", ".join(x for x in (t.to_name.strip(), t.to_organisation.strip()) if x)


# ----------------------------------------------------------------------------------------------------------------- reading


def get_document(db: Session, viewer: User, document_id: uuid.UUID) -> Document:
    """A document of a project the viewer may open; another organisation's, or one in a project closed to them, is not found."""
    d = db.get(Document, document_id)
    if d is None or d.org_id != viewer.org_id or not access.can_open_id(db, viewer, d.project_id):
        raise NotFound("Document not found.")
    return d


def _project_documents(db: Session, project: Any) -> list[Document]:
    return sorted(db.scalars(select(Document).where(Document.project_id == project.id)), key=lambda d: rules.natural_key(d.number))


def _revisions(db: Session, docs: list[Document]) -> dict[uuid.UUID, list[DocumentRevision]]:
    """Each document's revisions, newest first."""
    out: dict[uuid.UUID, list[DocumentRevision]] = {d.id: [] for d in docs}
    if docs:
        for r in db.scalars(select(DocumentRevision).where(DocumentRevision.document_id.in_(list(out))).order_by(DocumentRevision.seq.desc())):
            out[r.document_id].append(r)
    return out


def _sent_on(db: Session, revision_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[dict[str, Any]]]:
    """The issued transmittals each revision went out on, oldest first."""
    out: dict[uuid.UUID, list[dict[str, Any]]] = {}
    if revision_ids:
        rows = db.execute(select(TransmittalItem.revision_id, Transmittal).join(Transmittal, Transmittal.id == TransmittalItem.transmittal_id)
                          .where(TransmittalItem.revision_id.in_(revision_ids), Transmittal.status == "issued").order_by(Transmittal.number))
        for rid, t in rows:
            out.setdefault(rid, []).append({"transmittal_id": t.id, "reference": t.reference, "issued_at": t.issued_at, "to": _to(t)})
    return out


def _files_of(db: Session, project: Any) -> dict[uuid.UUID, Any]:
    return {f.id: f for f in files.project_files(db, project)}


def _revision_out(r: DocumentRevision, f: Any, current: bool, sent: list[dict[str, Any]]) -> dict[str, Any]:
    return {"id": r.id, "document_id": r.document_id, "seq": r.seq, "code": r.code, "status": r.status, "revised_on": r.revised_on, "note": r.note,
            "file": _brief(f), "source": r.source, "created_by_name": r.created_by_name, "created_at": r.created_at, "current": current, "sent": sent}


def _document_out(d: Document, revs: list[DocumentRevision], files_by_id: dict[uuid.UUID, Any], sent: dict[uuid.UUID, list[dict[str, Any]]]) -> dict[str, Any]:
    out = [_revision_out(r, files_by_id[r.file_id], i == 0, sent.get(r.id, [])) for i, r in enumerate(revs)]
    return {"id": d.id, "project_id": d.project_id, "number": d.number, "title": d.title, "kind": d.kind, "created_by_name": d.created_by_name,
            "created_at": d.created_at, "updated_at": d.updated_at, "current": out[0], "revisions": out, "next_code": rules.next_code(revs[0].code),
            "sent": any(r["sent"] for r in out)}


def _outs(db: Session, project: Any, docs: list[Document]) -> list[dict[str, Any]]:
    revs = _revisions(db, docs)
    sent = _sent_on(db, [r.id for rs in revs.values() for r in rs])
    files_by_id = _files_of(db, project)
    return [_document_out(d, revs[d.id], files_by_id, sent) for d in docs]


def suggestions(project: Any, docs: list[Document]) -> dict[str, str]:
    return {kind: rules.suggest_number(project.code, kind, [d.number for d in docs]) for kind in rules.KINDS}


def list_documents(db: Session, viewer: User, project_id: uuid.UUID) -> dict[str, Any]:
    """The project's register in number order, each document with its revisions, and the next free number of each kind."""
    project = get_project(db, viewer, project_id)
    docs = _project_documents(db, project)
    return {"items": _outs(db, project, docs), "suggested": suggestions(project, docs)}


def document_detail(db: Session, viewer: User, document_id: uuid.UUID) -> dict[str, Any]:
    d = get_document(db, viewer, document_id)
    return _outs(db, get_project(db, viewer, d.project_id), [d])[0]


def _sent_reference(db: Session, revision_ids: list[uuid.UUID]) -> str | None:
    """The first issued transmittal that sent any of these revisions, or None."""
    sent = _sent_on(db, revision_ids)
    firsts = sorted((s[0] for s in sent.values()), key=lambda x: x["reference"])
    return firsts[0]["reference"] if firsts else None


# ----------------------------------------------------------------------------------------------------------------- documents


def _unique(db: Session, project: Any, number: str, other_than: uuid.UUID | None = None) -> None:
    for d in db.scalars(select(Document).where(Document.project_id == project.id)):
        if d.id != other_than and d.number.casefold() == number.casefold():
            raise Conflict(f"The register has {d.number} already: give the document another number.")


def _new_revision(db: Session, actor: User, project: Any, doc: Document, data: RevisionIn, previous: list[DocumentRevision]) -> DocumentRevision:
    """Record a revision after ``previous`` (newest first): its file checked, or the design's report rendered and kept as one."""
    last = previous[0].code if previous else None
    code = _valid(rules.clean_code, data.code) if data.code and data.code.strip() else rules.next_code(last)
    if not code:
        raise Invalid(f"The codes so far ({last}) follow no habit to count on: enter the new revision's code.")
    if any(r.code == code for r in previous):
        raise Conflict(f"{doc.number} has a revision {code} already: give the new one the next code.")
    if data.file_id is not None:
        f = files.get_file(db, actor, data.file_id)
        if f.project_id != project.id:
            raise Invalid(f"{f.name} is a file of another project: add it to this project's files first.")
        held = db.scalars(select(DocumentRevision).where(DocumentRevision.file_id == f.id).limit(1)).first()
        if held is not None:
            other = db.get(Document, held.document_id)
            raise Conflict(f"{f.name} is revision {held.code} of {other.number if other else 'another document'} already: a file is one revision of one document.")
        problems = rules.revision_problems(data.status, False)
        source: dict[str, Any] = {"kind": "file"}
    else:
        assert data.design_id is not None
        design = structural.get_design(db, actor, data.design_id)
        if design.project_id != project.id:
            raise Invalid("The design is one of another project's: a document holds a calculation of its own project.")
        problems = rules.revision_problems(data.status, design.review_status != "approved")
        if problems:
            raise Invalid(problems[0])
        info, pdf = structural_reports.report_pdf(db, actor, design.id)
        f = files.upload(db, actor, project.id, f"{doc.number} {code} {info['label']}.pdf", pdf,
                         f"The calculation of {info['label']}, revision R{info['revision']}, kept as revision {code} of {doc.number}.")
        source = {"kind": "design", **{k: info[k] for k in ("design_id", "label", "revision", "review_status", "approved_by_name")}}
    if problems:
        raise Invalid(problems[0])
    rev = DocumentRevision(document_id=doc.id, seq=previous[0].seq + 1 if previous else 0, code=code, status=data.status,
                           revised_on=data.revised_on or utcnow().date(), note=data.note.strip(), file_id=f.id, source=source,
                           created_by=actor.id, created_by_name=actor.full_name)
    db.add(rev)
    db.flush()
    return rev


def register_document(db: Session, actor: User, project_id: uuid.UUID, data: DocumentIn) -> dict[str, Any]:
    project = get_project(db, actor, project_id)
    kind = _kind(data.kind)
    title = " ".join(data.title.split())
    if not title:
        raise Invalid("Give the document a title.")
    docs = _project_documents(db, project)
    number = _valid(rules.clean_number, data.number) if data.number and data.number.strip() else rules.suggest_number(project.code, kind, [d.number for d in docs])
    _unique(db, project, number)
    doc = Document(org_id=project.org_id, project_id=project.id, number=number, title=title, kind=kind, created_by=actor.id, created_by_name=actor.full_name)
    db.add(doc)
    db.flush()
    rev = _new_revision(db, actor, project, doc, data.revision, [])
    audit(db, actor, "document.registered", "document", doc.id, f"Document {doc.number} {rev.code} registered in project {project.code}",
          {"kind": kind, "code": rev.code, "status": rev.status}, project_id=project.id)
    return document_detail(db, actor, doc.id)


def update_document(db: Session, actor: User, document_id: uuid.UUID, data: DocumentUpdate) -> dict[str, Any]:
    doc = get_document(db, actor, document_id)
    project = get_project(db, actor, doc.project_id)
    changes: dict[str, Any] = {}
    if data.number is not None:
        number = _valid(rules.clean_number, data.number)
        if number != doc.number:
            ref = _sent_reference(db, [r.id for r in _revisions(db, [doc])[doc.id]])
            if ref is not None:
                raise Conflict(f"{doc.number} went out on {ref}: its number stays as it was sent.")
            _unique(db, project, number, other_than=doc.id)
            changes["number"] = {"from": doc.number, "to": number}
            doc.number = number
    if data.title is not None:
        title = " ".join(data.title.split())
        if not title:
            raise Invalid("Give the document a title.")
        if title != doc.title:
            changes["title"] = {"from": doc.title, "to": title}
            doc.title = title
    if data.kind is not None and _kind(data.kind) != doc.kind:
        changes["kind"] = {"from": doc.kind, "to": data.kind}
        doc.kind = data.kind
    if changes:
        db.flush()
        audit(db, actor, "document.updated", "document", doc.id, f"Document {doc.number}: {', '.join(changes)} changed", changes, project_id=project.id)
    return document_detail(db, actor, doc.id)


def delete_document(db: Session, actor: User, document_id: uuid.UUID) -> None:
    """Remove a document that never went out, with its revisions; their files stay among the project's files, and a draft
    transmittal listing it no longer does."""
    doc = get_document(db, actor, document_id)
    revs = _revisions(db, [doc])[doc.id]
    ref = _sent_reference(db, [r.id for r in revs])
    if ref is not None:
        raise Conflict(f"{doc.number} went out on {ref}: a document that was sent stays in the register. Withdraw it with a new revision instead.")
    audit(db, actor, "document.deleted", "document", doc.id, f"Document {doc.number} deleted with {len(revs)} revision(s); its files are kept",
          project_id=doc.project_id)
    db.delete(doc)


def add_revision(db: Session, actor: User, document_id: uuid.UUID, data: RevisionIn) -> dict[str, Any]:
    doc = get_document(db, actor, document_id)
    project = get_project(db, actor, doc.project_id)
    rev = _new_revision(db, actor, project, doc, data, _revisions(db, [doc])[doc.id])
    doc.updated_at = utcnow()
    audit(db, actor, "document.revised", "document", doc.id, f"Document {doc.number} revised to {rev.code}, {rules.STATUSES[rev.status].lower()}",
          {"code": rev.code, "status": rev.status, "source": rev.source["kind"]}, project_id=project.id)
    return document_detail(db, actor, doc.id)


def _get_revision(db: Session, viewer: User, revision_id: uuid.UUID) -> tuple[Document, DocumentRevision]:
    rev = db.get(DocumentRevision, revision_id)
    if rev is None:
        raise NotFound("Revision not found.")
    try:
        return get_document(db, viewer, rev.document_id), rev
    except NotFound as e:
        raise NotFound("Revision not found.") from e


def update_revision(db: Session, actor: User, revision_id: uuid.UUID, data: RevisionUpdate) -> dict[str, Any]:
    doc, rev = _get_revision(db, actor, revision_id)
    ref = _sent_reference(db, [rev.id])
    if ref is not None:
        raise Conflict(f"{doc.number} {rev.code} went out on {ref}: it stays as it was sent. Add a new revision instead.")
    changes: dict[str, Any] = {}
    if data.status is not None and data.status != rev.status:
        unapproved = rev.source.get("kind") == "design" and rev.source.get("review_status") != "approved"
        problems = rules.revision_problems(data.status, unapproved)
        if problems:
            raise Invalid(problems[0])
        changes["status"] = {"from": rev.status, "to": data.status}
        rev.status = data.status
    if data.revised_on is not None and data.revised_on != rev.revised_on:
        changes["revised_on"] = {"from": rev.revised_on.isoformat(), "to": data.revised_on.isoformat()}
        rev.revised_on = data.revised_on
    if data.note is not None and data.note.strip() != rev.note:
        changes["note"] = True
        rev.note = data.note.strip()
    if changes:
        doc.updated_at = utcnow()
        db.flush()
        audit(db, actor, "document.revision_updated", "document", doc.id, f"Document {doc.number} {rev.code}: {', '.join(changes)} changed".replace("revised_on", "date"),
              changes, project_id=doc.project_id)
    return document_detail(db, actor, doc.id)


def delete_revision(db: Session, actor: User, revision_id: uuid.UUID) -> dict[str, Any]:
    """Remove a document's latest revision that never went out; its file stays among the project's files."""
    doc, rev = _get_revision(db, actor, revision_id)
    revs = _revisions(db, [doc])[doc.id]
    if revs[0].id != rev.id:
        raise Conflict(f"Only the latest revision is deleted, so the codes stay in order: {doc.number} is at {revs[0].code}.")
    if len(revs) == 1:
        raise Conflict(f"A document keeps at least one revision: delete {doc.number} itself instead.")
    ref = _sent_reference(db, [rev.id])
    if ref is not None:
        raise Conflict(f"{doc.number} {rev.code} went out on {ref}: it stays in the register.")
    audit(db, actor, "document.revision_deleted", "document", doc.id, f"Document {doc.number}: revision {rev.code} deleted; its file is kept",
          project_id=doc.project_id)
    db.delete(rev)
    doc.updated_at = utcnow()
    db.flush()
    return document_detail(db, actor, doc.id)


def _keep_revision_files(db: Session, f: Any) -> None:
    """A file a revision keeps is not deleted (the guard the files service calls)."""
    rev = db.scalars(select(DocumentRevision).where(DocumentRevision.file_id == f.id).limit(1)).first()
    if rev is not None:
        doc = db.get(Document, rev.document_id)
        raise Conflict(f"{f.name} is revision {rev.code} of {doc.number if doc else 'a document'} in the document register, so it is kept. "
                       "Delete that revision first, if it never went out.")


files.DELETION_GUARDS.append(_keep_revision_files)


# ----------------------------------------------------------------------------------------------------------------- transmittals


def get_transmittal(db: Session, viewer: User, transmittal_id: uuid.UUID) -> Transmittal:
    t = db.get(Transmittal, transmittal_id)
    if t is None or t.org_id != viewer.org_id or not access.can_open_id(db, viewer, t.project_id):
        raise NotFound("Transmittal not found.")
    return t


def _items(db: Session, t: Transmittal) -> list[TransmittalItem]:
    return list(db.scalars(select(TransmittalItem).where(TransmittalItem.transmittal_id == t.id).order_by(TransmittalItem.position)))


def _draft_rows(db: Session, viewer: User, t: Transmittal) -> list[tuple[TransmittalItem, Document, DocumentRevision, Any]]:
    """A draft's documents as they stand: each with its current revision and that revision's file."""
    items = _items(db, t)
    docs = {d.id: d for d in db.scalars(select(Document).where(Document.id.in_([i.document_id for i in items])))} if items else {}
    revs = _revisions(db, list(docs.values()))
    files_by_id = _files_of(db, get_project(db, viewer, t.project_id)) if items else {}
    return [(i, docs[i.document_id], revs[i.document_id][0], files_by_id[revs[i.document_id][0].file_id]) for i in items]


def _problems(t: Transmittal, rows: list[tuple[TransmittalItem, Document, DocumentRevision, Any]]) -> list[str]:
    items = [rules.Item(d.number, r.code, r.status, r.source.get("kind") == "design" and r.source.get("review_status") != "approved")
             for _, d, r, _ in rows]
    return rules.issue_problems(t.purpose, items, t.to_name, t.to_organisation)


def transmittal_out(db: Session, viewer: User, t: Transmittal) -> dict[str, Any]:
    if t.status == "issued":
        items = list(t.sent.get("items", []))
        problems: list[str] = []
    else:
        rows = _draft_rows(db, viewer, t)
        items = [{"document_id": d.id, "number": d.number, "title": d.title, "kind": d.kind, "copies": i.copies, "revision_id": r.id, "code": r.code,
                  "status": r.status, "revised_on": r.revised_on, "file": _brief(f)} for i, d, r, f in rows]
        problems = _problems(t, rows)
    return {"id": t.id, "project_id": t.project_id, "number": t.number, "reference": t.reference, "to_name": t.to_name, "to_organisation": t.to_organisation,
            "address": t.address, "purpose": t.purpose, "remarks": t.remarks, "status": t.status, "items": items, "problems": problems,
            "prepared_by_name": t.prepared_by_name, "issued_by_name": t.issued_by_name, "issued_at": t.issued_at, "received_by": t.received_by,
            "received_on": t.received_on, "receipt_recorded_by_name": t.receipt_recorded_by_name, "created_at": t.created_at, "updated_at": t.updated_at}


def transmittal_detail(db: Session, viewer: User, transmittal_id: uuid.UUID) -> dict[str, Any]:
    return transmittal_out(db, viewer, get_transmittal(db, viewer, transmittal_id))


def transmittal_paper(db: Session, viewer: User, transmittal_id: uuid.UUID) -> tuple[dict[str, str], dict[str, Any]]:
    """What a transmittal's PDF prints: the project as it was when the transmittal was issued (as it is now, for a draft), and the
    transmittal."""
    t = get_transmittal(db, viewer, transmittal_id)
    project = t.sent.get("project") if t.status == "issued" else None
    if not project:
        p = get_project(db, viewer, t.project_id)
        project = {"code": p.code, "name": p.name, "client": p.client}
    return project, transmittal_out(db, viewer, t)


def list_transmittals(db: Session, viewer: User, project_id: uuid.UUID) -> list[dict[str, Any]]:
    """The project's transmittals, newest first."""
    project = get_project(db, viewer, project_id)
    ts = list(db.scalars(select(Transmittal).where(Transmittal.project_id == project.id).order_by(Transmittal.number.desc())))
    counts = dict(db.execute(select(TransmittalItem.transmittal_id, func.count()).where(TransmittalItem.transmittal_id.in_([t.id for t in ts]))
                             .group_by(TransmittalItem.transmittal_id)).all()) if ts else {}
    return [{"id": t.id, "number": t.number, "reference": t.reference, "to": _to(t), "purpose": t.purpose, "status": t.status,
             "documents": counts.get(t.id, 0), "issued_at": t.issued_at, "received_on": t.received_on, "updated_at": t.updated_at} for t in ts]


def _set_items(db: Session, t: Transmittal, wanted: list[ItemIn]) -> None:
    ids = [w.document_id for w in wanted]
    if len(set(ids)) != len(ids):
        raise Invalid("A document is listed twice: send it once.")
    found = set(db.scalars(select(Document.id).where(Document.id.in_(ids), Document.project_id == t.project_id))) if ids else set()
    if len(found) != len(ids):
        raise Invalid("A document listed is not in this project's register.")
    have = {i.document_id: i for i in _items(db, t)}
    for i in have.values():
        if i.document_id not in found:
            db.delete(i)
    for pos, w in enumerate(wanted):
        item = have.get(w.document_id)
        if item is None:
            db.add(TransmittalItem(transmittal_id=t.id, document_id=w.document_id, position=pos, copies=w.copies))
        else:
            item.position, item.copies = pos, w.copies
    db.flush()


def create_transmittal(db: Session, actor: User, project_id: uuid.UUID, data: TransmittalIn) -> dict[str, Any]:
    project = get_project(db, actor, project_id)
    n = (db.scalar(select(func.max(Transmittal.number)).where(Transmittal.project_id == project.id)) or 0) + 1
    t = Transmittal(org_id=project.org_id, project_id=project.id, number=n, reference=rules.reference(project.code, n), to_name=data.to_name.strip(),
                    to_organisation=data.to_organisation.strip(), address=data.address.strip(), purpose=_purpose(data.purpose),
                    remarks=data.remarks.strip(), status="draft", sent={}, created_by=actor.id, prepared_by_name=actor.full_name)
    db.add(t)
    db.flush()
    _set_items(db, t, data.items)
    audit(db, actor, "transmittal.created", "transmittal", t.id, f"Transmittal {t.reference} prepared with {len(data.items)} document(s)",
          project_id=project.id)
    return transmittal_out(db, actor, t)


def _draft(db: Session, actor: User, transmittal_id: uuid.UUID) -> Transmittal:
    t = get_transmittal(db, actor, transmittal_id)
    if t.status != "draft":
        raise Conflict(f"{t.reference} is issued: it stays as it went out. Prepare a new transmittal instead.")
    return t


def update_transmittal(db: Session, actor: User, transmittal_id: uuid.UUID, data: TransmittalUpdate) -> dict[str, Any]:
    t = _draft(db, actor, transmittal_id)
    for field in ("to_name", "to_organisation", "address", "remarks"):
        value = getattr(data, field)
        if value is not None:
            setattr(t, field, value.strip())
    if data.purpose is not None:
        t.purpose = _purpose(data.purpose)
    if data.items is not None:
        _set_items(db, t, data.items)
    t.updated_at = utcnow()
    db.flush()
    return transmittal_out(db, actor, t)


def delete_transmittal(db: Session, actor: User, transmittal_id: uuid.UUID) -> None:
    t = _draft(db, actor, transmittal_id)
    audit(db, actor, "transmittal.deleted", "transmittal", t.id, f"Draft transmittal {t.reference} deleted", project_id=t.project_id)
    db.delete(t)


def issue_transmittal(db: Session, actor: User, transmittal_id: uuid.UUID) -> dict[str, Any]:
    """Send the draft: each document's current revision is what goes, and the transmittal is recorded as it went out."""
    t = _draft(db, actor, transmittal_id)
    project = get_project(db, actor, t.project_id)
    rows = _draft_rows(db, actor, t)
    problems = _problems(t, rows)
    if problems:
        raise Conflict(" ".join(problems))
    sent_items = []
    for i, d, r, f in rows:
        i.revision_id = r.id
        sent_items.append({"document_id": str(d.id), "number": d.number, "title": d.title, "kind": d.kind, "copies": i.copies, "revision_id": str(r.id),
                           "code": r.code, "status": r.status, "revised_on": r.revised_on.isoformat(),
                           "file": {"id": str(f.id), "name": f.name, "media_type": f.media_type, "size": f.size, "sha256": f.sha256}})
    t.sent = {"project": {"code": project.code, "name": project.name, "client": project.client}, "items": sent_items}
    t.status, t.issued_by_name, t.issued_at = "issued", actor.full_name, utcnow()
    db.flush()
    audit(db, actor, "transmittal.issued", "transmittal", t.id,
          f"Transmittal {t.reference} issued {rules.PURPOSES[t.purpose].lower()} with {len(rows)} document(s)",
          {"documents": [f"{x['number']} {x['code']}" for x in sent_items]}, project_id=t.project_id)
    return transmittal_out(db, actor, t)


def record_receipt(db: Session, actor: User, transmittal_id: uuid.UUID, data: ReceiptIn) -> dict[str, Any]:
    """Who signed for an issued transmittal, and when; recorded again to correct it."""
    t = get_transmittal(db, actor, transmittal_id)
    if t.status != "issued" or t.issued_at is None:
        raise Conflict("A draft has not gone out: issue it before recording its receipt.")
    if data.received_on < (t.issued_at - timedelta(days=1)).date():  # a day's grace for the office's time zone
        raise Invalid(f"{t.reference} was issued on {t.issued_at:%d %b %Y}: it cannot have been received before.")
    name = " ".join(data.received_by.split())
    if not name:
        raise Invalid("Say who received it.")
    t.received_by, t.received_on, t.receipt_recorded_by_name = name, data.received_on, actor.full_name
    db.flush()
    audit(db, actor, "transmittal.received", "transmittal", t.id, f"Transmittal {t.reference}: receipt recorded, {data.received_on:%d %b %Y}",
          project_id=t.project_id)
    return transmittal_out(db, actor, t)


# ----------------------------------------------------------------------------------------------------------------- documents out


def register_rows(db: Session, viewer: User, project_id: uuid.UUID) -> tuple[Any, list[dict[str, Any]], list[dict[str, Any]]]:
    """What the register's PDF and workbook print: the project, its documents with their revisions, and its issued transmittals."""
    project = get_project(db, viewer, project_id)
    docs = _outs(db, project, _project_documents(db, project))
    ts = [transmittal_out(db, viewer, t) for t in db.scalars(select(Transmittal).where(Transmittal.project_id == project.id, Transmittal.status == "issued")
                                                              .order_by(Transmittal.number))]
    return project, docs, ts
