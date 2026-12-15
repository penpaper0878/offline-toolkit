"""Project archives (export, import) and the snapshot of a single-organisation SQLite database."""

from __future__ import annotations

import base64
import binascii
import hashlib
import os
import tempfile
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import __version__
from app.core import storage
from app.core.database import get_engine
from app.core.errors import Conflict, Forbidden, Invalid, Unavailable
from app.modules.estimation.models import Bill, Estimate, EstimateRevision, MbEntry
from app.modules.estimation.schemas import BillIn, EstimateDoc, Measurement
from app.modules.estimation.service import bill_out, paise
from app.modules.estimation.service import compute as compute_estimate
from app.modules.files import backup as file_backup
from app.modules.files import service as files
from app.modules.identity.models import Organization, User
from app.modules.identity.permissions import P, has_permission
from app.modules.identity.service import audit
from app.modules.projects.models import Project
from app.modules.projects.service import get_project
from app.modules.structural.domain.registry import ELEMENTS
from app.modules.structural.models import StructuralDesign, StructuralDesignRevision
from app.modules.transfer.schemas import (
    FORMAT,
    FORMAT_VERSION,
    BillRecord,
    DesignRecord,
    EstimateRecord,
    EstimateRevisionRecord,
    FileRecord,
    MbEntryRecord,
    ProjectArchive,
    ProjectRecord,
    RevisionRecord,
)

_PROJECT_FIELDS = ("code", "name", "client", "location", "state", "project_type", "status", "description", "start_date", "end_date")


def export_project(db: Session, actor: User, project_id: uuid.UUID, with_files: bool = True) -> ProjectArchive:
    project = get_project(db, actor, project_id)
    designs = list(db.scalars(select(StructuralDesign).where(StructuralDesign.project_id == project.id).order_by(StructuralDesign.created_at)))
    revs: dict[uuid.UUID, list[StructuralDesignRevision]] = {}
    if designs:
        for r in db.scalars(select(StructuralDesignRevision).where(StructuralDesignRevision.design_id.in_([d.id for d in designs]))
                            .order_by(StructuralDesignRevision.revision)):
            revs.setdefault(r.design_id, []).append(r)
    org = db.get(Organization, actor.org_id)
    archive = ProjectArchive(
        format=FORMAT, format_version=FORMAT_VERSION, app_version=__version__, exported_at=datetime.now(UTC),
        organization=org.name if org else "", exported_by=actor.full_name,
        project=ProjectRecord(**{k: getattr(project, k) for k in _PROJECT_FIELDS}),
        designs=[DesignRecord(
            ref=str(d.id), element_type=d.element_type, name=d.name, status=d.status, review_status=d.review_status, revision=d.revision,  # type: ignore[arg-type]
            engine_version=d.engine_version, max_utilisation=d.max_utilisation, inputs=d.inputs, result=d.result,
            designed_by_name=d.designed_by_name, approved_by_name=d.approved_by_name, approved_at=d.approved_at,
            created_at=d.created_at, updated_at=d.updated_at,
            revisions=[RevisionRecord(revision=r.revision, status=r.status, review_status=r.review_status, engine_version=r.engine_version,  # type: ignore[arg-type]
                                      inputs=r.inputs, result=r.result, saved_by_name=r.saved_by_name,
                                      approved_by_name=r.approved_by_name, approved_at=r.approved_at, created_at=r.created_at)
                       for r in revs.get(d.id, [])],
        ) for d in designs],
        estimates=[_estimate_record(db, e) for e in db.scalars(select(Estimate).where(Estimate.project_id == project.id).order_by(Estimate.created_at))],
        files=[FileRecord(name=f.name, description=f.description, size=f.size, sha256=f.sha256, data=base64.b64encode(files.contents(f)).decode(),
                          uploaded_by_name=f.uploaded_by_name, created_at=f.created_at)
               for f in (files.project_files(db, project) if with_files else [])],
    )
    audit(db, actor, "project.exported", "project", project.id,
          f"Project {project.code} exported with {len(designs)} designs, {len(archive.estimates)} estimates and {len(archive.files)} files",
          project_id=project.id)
    return archive


def _file_contents(f: FileRecord) -> bytes:
    try:
        data = base64.b64decode(f.data, validate=True)
    except (binascii.Error, ValueError) as err:
        raise Invalid(f"File {f.name}: its contents are not readable; the archive has been altered or damaged.") from err
    if len(data) != f.size or hashlib.sha256(data).hexdigest() != f.sha256:
        raise Invalid(f"File {f.name}: its contents do not match its digest; the archive has been altered or damaged.")
    if len(data) > files.max_bytes():
        raise Invalid(f"File {f.name} is {len(data) / 1048576:.1f} MB, more than this installation accepts for one file "
                      f"({files.max_bytes() // 1048576} MB, CLP_FILE_MAX_MB).")
    return data


def _estimate_record(db: Session, e: Estimate) -> EstimateRecord:
    bills = list(db.scalars(select(Bill).where(Bill.estimate_id == e.id).order_by(Bill.number)))
    numbers = {b.id: b.number for b in bills}
    return EstimateRecord(
        title=e.title, status=e.status, revision=e.revision, doc=e.doc, notes=e.notes,  # type: ignore[arg-type]
        prepared_by_name=e.prepared_by_name, issued_by_name=e.issued_by_name, issued_at=e.issued_at, created_at=e.created_at, updated_at=e.updated_at,
        measurements=[MbEntryRecord(entry_no=m.entry_no, item_id=m.item_id, measured_on=m.measured_on, location=m.location, lines=m.lines,
                                    status=m.status, measured_by_name=m.measured_by_name, checked_by_name=m.checked_by_name,  # type: ignore[arg-type]
                                    checked_at=m.checked_at, created_at=m.created_at, updated_at=m.updated_at,
                                    bill_no=numbers.get(m.bill_id) if m.bill_id else None)
                      for m in db.scalars(select(MbEntry).where(MbEntry.estimate_id == e.id).order_by(MbEntry.entry_no))],
        bills=[BillRecord(number=b.number, kind=b.kind, upto=b.upto, status=b.status, doc=b.doc, notes=b.notes,  # type: ignore[arg-type]
                          prepared_by_name=b.prepared_by_name, passed_by_name=b.passed_by_name, passed_at=b.passed_at,
                          created_at=b.created_at, updated_at=b.updated_at) for b in bills],
        revisions=[EstimateRevisionRecord(revision=r.revision, title=r.title, doc=r.doc, result=r.result, notes=r.notes, prepared_by_name=r.prepared_by_name,
                                          issued_by_name=r.issued_by_name, issued_at=r.issued_at, created_at=r.created_at)
                   for r in db.scalars(select(EstimateRevision).where(EstimateRevision.estimate_id == e.id).order_by(EstimateRevision.revision))],
    )


def _check_bills(e: EstimateRecord) -> None:
    """The bills of an estimate in the file hang together: numbered once each, one draft at most, each readable, a passed
    bill's figures present and paying exactly the entries that name it."""
    bad = Invalid(f"Estimate {e.title}: its bills do not hang together; the file has been altered or damaged.")
    numbers = [b.number for b in e.bills]
    if len(set(numbers)) != len(numbers) or sum(1 for b in e.bills if b.status == "draft") > 1:
        raise bad
    passed = {b.number: b for b in e.bills if b.status == "passed"}
    for b in e.bills:
        try:
            BillIn(kind=b.kind, upto=b.upto, premium_pct=b.doc.get("premium_pct", 0.0), deductions=b.doc.get("deductions", []), notes=b.notes)
            if b.status == "passed":
                figures, paid = b.doc["figures"], b.doc["entries"]
                if (not isinstance(figures["lines"], list) or not all(isinstance(figures[k], int | float) for k in ("net_rounded", "total_upto"))
                        or sorted(paid) != sorted(m.entry_no for m in e.measurements if m.bill_no == b.number)):
                    raise bad
        except (ValueError, KeyError, TypeError) as err:
            raise bad from err
    if any(m.bill_no is not None and (m.bill_no not in passed or m.status != "checked") for m in e.measurements):
        raise bad


def _check_revisions(e: EstimateRecord) -> list[EstimateDoc]:
    """The recorded revisions of an estimate in the file hang together: each once, earlier than the current revision (or the
    current one if it is issued), each readable, with figures for each of its items. Returns their documents."""
    bad = Invalid(f"Estimate {e.title}: its revisions do not hang together; the file has been altered or damaged.")
    numbers = [r.revision for r in e.revisions]
    if len(set(numbers)) != len(numbers) or any(n > e.revision or (n == e.revision and e.status != "issued") for n in numbers):
        raise bad
    docs = []
    for r in e.revisions:
        try:
            doc = EstimateDoc.model_validate(r.doc)
            items, ab = r.result["items"], r.result["abstract"]
            if (len(items) != len(doc.items) or not all(isinstance(x[k], int | float) for x in items for k in ("quantity", "amount"))
                    or not all(isinstance(x["no"], str) for x in items) or len(ab["additions"]) != len(doc.additions)
                    or not all(isinstance(ab[k], int | float) for k in ("subtotal", "total", "rounded"))):
                raise bad
        except (ValueError, KeyError, TypeError) as err:
            raise bad from err
        docs.append(doc)
    return docs


def _free_code(db: Session, org_id: uuid.UUID, code: str) -> str:
    def taken(c: str) -> bool:
        return db.scalar(select(Project.id).where(Project.org_id == org_id, func.lower(Project.code) == c.lower())) is not None

    if not taken(code):
        return code
    for k in range(2, 1000):
        candidate = f"{code[:36]}-{k}"
        if not taken(candidate):
            return candidate
    raise Conflict(f"Job number {code} and its numbered variants are all in use.")


def import_project(db: Session, actor: User, archive: ProjectArchive) -> tuple[Project, int, int, int, int, bool]:
    """A new project in the actor's organisation, with every design, revision, estimate and file as recorded. Nothing is recalculated;
    an estimate's links to designs follow the designs to their new identifiers."""
    if archive.files and not has_permission(actor.role, P.FILE_WRITE):
        raise Forbidden(f"This archive holds files, and adding files needs the '{P.FILE_WRITE.value}' permission.")
    contents = [_file_contents(f) for f in archive.files]
    unknown = sorted({d.element_type for d in archive.designs} - set(ELEMENTS))
    if unknown:
        raise Invalid(f"This installation has no designer for {', '.join(unknown)}: update it before importing this project.")
    for d in archive.designs:
        if d.result.get("status") != d.status or d.result.get("engine_version") != d.engine_version:
            raise Invalid(f"Design {d.name}: its result does not match its record; the file has been altered or damaged.")
    docs = []
    refs = {d.ref for d in archive.designs if d.ref}
    for e in archive.estimates:
        try:
            doc = EstimateDoc.model_validate(e.doc)
        except ValueError as err:
            raise Invalid(f"Estimate {e.title}: its items are not readable; the file has been altered or damaged.") from err
        if any(it.design is not None and str(it.design.design_id) not in refs for it in doc.items):
            raise Invalid(f"Estimate {e.title}: an item takes its quantity from a design the file does not hold.")
        if len({m.entry_no for m in e.measurements}) != len(e.measurements):
            raise Invalid(f"Estimate {e.title}: two entries of its measurement book share a number; the file has been altered or damaged.")
        try:
            for m in e.measurements:
                [Measurement.model_validate(x) for x in m.lines]
        except ValueError as err:
            raise Invalid(f"Estimate {e.title}: its measurement book is not readable; the file has been altered or damaged.") from err
        _check_bills(e)
        docs.append((doc, _check_revisions(e)))
    data = archive.project.model_dump()
    code = _free_code(db, actor.org_id, data["code"].strip())
    project = Project(org_id=actor.org_id, created_by=actor.id, **{**data, "code": code})
    db.add(project)
    db.flush()
    n_rev = 0
    new_ids: dict[str, uuid.UUID] = {}
    for d in archive.designs:
        design = StructuralDesign(
            org_id=actor.org_id, project_id=project.id, element_type=d.element_type, name=d.name, status=d.status, review_status=d.review_status,
            revision=d.revision, engine_version=d.engine_version, max_utilisation=d.max_utilisation, inputs=d.inputs, result=d.result,
            designed_by=None, designed_by_name=d.designed_by_name, approved_by=None, approved_by_name=d.approved_by_name, approved_at=d.approved_at,
            created_at=d.created_at, updated_at=d.updated_at,
        )
        db.add(design)
        db.flush()
        if d.ref:
            new_ids[d.ref] = design.id
        for r in d.revisions:
            db.add(StructuralDesignRevision(design_id=design.id, revision=r.revision, status=r.status, review_status=r.review_status,
                                            engine_version=r.engine_version, inputs=r.inputs, result=r.result, saved_by_name=r.saved_by_name,
                                            approved_by_name=r.approved_by_name, approved_at=r.approved_at, created_at=r.created_at))
            n_rev += 1
    for e, (doc, rev_docs) in zip(archive.estimates, docs, strict=True):
        for it in doc.items:
            if it.design is not None:
                it.design.design_id = new_ids[str(it.design.design_id)]
        for rd in rev_docs:  # an earlier revision may name a design deleted since: its quantity is recorded, the link left as it was
            for it in rd.items:
                if it.design is not None and str(it.design.design_id) in new_ids:
                    it.design.design_id = new_ids[str(it.design.design_id)]
        est = Estimate(org_id=actor.org_id, project_id=project.id, title=e.title, status=e.status, revision=e.revision, doc=doc.model_dump(mode="json"),
                       notes=e.notes, created_by=None, prepared_by_name=e.prepared_by_name, issued_by_name=e.issued_by_name, issued_at=e.issued_at,
                       created_at=e.created_at, updated_at=e.updated_at)
        db.add(est)
        db.flush()
        for r, rd in zip(e.revisions, rev_docs, strict=True):
            db.add(EstimateRevision(estimate_id=est.id, revision=r.revision, title=r.title, doc=rd.model_dump(mode="json"), result=r.result,
                                    total_paise=paise(Decimal(str(r.result["abstract"]["rounded"]))), notes=r.notes,
                                    prepared_by_name=r.prepared_by_name, issued_by_name=r.issued_by_name, issued_at=r.issued_at, created_at=r.created_at))
        bills: dict[int, Bill] = {}
        for b in e.bills:
            bills[b.number] = Bill(org_id=actor.org_id, estimate_id=est.id, number=b.number, kind=b.kind, upto=b.upto, status=b.status, doc=b.doc,
                                   notes=b.notes, created_by=None, prepared_by_name=b.prepared_by_name, passed_by_name=b.passed_by_name,
                                   passed_at=b.passed_at, created_at=b.created_at, updated_at=b.updated_at)
            db.add(bills[b.number])
        db.flush()
        for m in e.measurements:
            db.add(MbEntry(org_id=actor.org_id, estimate_id=est.id, entry_no=m.entry_no, item_id=m.item_id, measured_on=m.measured_on, location=m.location,
                           lines=[Measurement.model_validate(x).model_dump(mode="json") for x in m.lines], status=m.status, created_by=None,
                           measured_by_name=m.measured_by_name, checked_by_name=m.checked_by_name, checked_at=m.checked_at,
                           created_at=m.created_at, updated_at=m.updated_at, bill_id=bills[m.bill_no].id if m.bill_no else None))
        db.flush()
        for bill in bills.values():
            bill.net_paise = paise(Decimal(str(bill_out(db, bill)["net"])))
        est.total_paise = paise(Decimal(str(compute_estimate(db, est)["abstract"]["rounded"])))
    for f, data in zip(archive.files, contents, strict=True):
        files.add_recorded(db, actor, project, f.name, f.description, data, f.uploaded_by_name, f.created_at)
    audit(db, actor, "project.imported", "project", project.id,
          f"Project {project.code} {project.name} imported with {len(archive.designs)} designs, {len(archive.estimates)} estimates "
          f"and {len(archive.files)} files",
          {"from_organization": archive.organization, "exported_by": archive.exported_by, "exported_at": archive.exported_at.isoformat(),
           "app_version": archive.app_version, "original_code": archive.project.code}, project_id=project.id)
    return project, len(archive.designs), n_rev, len(archive.estimates), len(archive.files), code != archive.project.code.strip()


def snapshot_database(db: Session, actor: User) -> Path:
    """A consistent copy of the SQLite database (VACUUM INTO), for an installation that holds only the actor's organisation, with
    the contents of its files embedded (``app/modules/files/backup.py``)."""
    engine = get_engine()
    if engine.dialect.name != "sqlite":
        raise Conflict("This server keeps its data in PostgreSQL: back it up with pg_dump (see the operations guide).")
    others = db.scalar(select(func.count()).select_from(Organization).where(Organization.id != actor.org_id)) or 0
    if others:
        raise Conflict("This database holds other organisations too: it is backed up at the server, not from here.")
    fd, name = tempfile.mkstemp(prefix="civillabpro-backup-", suffix=".db")
    os.close(fd)
    os.unlink(name)  # VACUUM INTO writes a new file
    raw = engine.raw_connection()
    try:
        raw.execute("VACUUM INTO ?", (name,))  # type: ignore[attr-defined]
    finally:
        raw.close()
    try:
        n, lost = file_backup.embed(Path(name), storage.store())
    except storage.StorageError as e:
        Path(name).unlink(missing_ok=True)
        raise Unavailable(f"No backup was made: {e}") from e
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise
    note = f", {lost} of them missing or damaged in the file storage and left out" if lost else ""
    audit(db, actor, "data.backup", "organization", actor.org_id, f"Database backed up with {n + lost} files{note}", {"files": n, "files_left_out": lost})
    return Path(name)
