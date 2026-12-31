"""Structural design use cases: calculate, save, revise, approve."""

from __future__ import annotations

import uuid
from dataclasses import asdict
from datetime import datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import Text, cast, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import like_escape, utcnow
from app.core.errors import Conflict, Invalid, NotFound, from_pydantic
from app.modules.identity.models import User
from app.modules.identity.service import audit
from app.modules.projects import access
from app.modules.projects.service import get_project
from app.modules.structural.domain.compare import Revision, compare
from app.modules.structural.domain.registry import ElementSpec, element_title, get_element
from app.modules.structural.models import StructuralDesign, StructuralDesignRevision
from app.modules.structural.schemas import DesignSave, DesignUpdate


def element_or_404(element_type: str) -> ElementSpec:
    spec = get_element(element_type)
    if spec is None:
        raise NotFound(f"Unknown element type '{element_type}'.")
    return spec


def read_file(element_type: str, fmt: str, name: str, text: str) -> dict[str, Any]:
    """An element's inputs read from a file of another program (D96): what it holds, what was read and what was left out. Nothing is
    saved. A format the element does not read is not found; a file it cannot take is invalid, each message naming what."""
    spec = element_or_404(element_type)
    reader = spec.importer(fmt)
    if reader is None:
        raise NotFound(f"{spec.title} reads no '{fmt}' file.")
    try:
        return reader.read(text, name)
    except ValueError as exc:
        messages = list(getattr(exc, "messages", None) or [str(exc)])
        raise Invalid(messages[0], [{"field": "file", "message": m} for m in messages]) from exc


def write_file(design: StructuralDesign, fmt: str, inputs: dict[str, Any], result: dict[str, Any], title: str) -> tuple[str, str, str]:
    """A design written as a file of another program (D96): (text, media type, the end of its name). A format the element does not
    write is not found."""
    spec = element_or_404(design.element_type)
    writer = spec.exporter(fmt)
    if writer is None:
        raise NotFound(f"{spec.title} writes no '{fmt}' file.")
    try:
        model, _, _ = spec.run(inputs)
    except ValidationError as exc:
        raise from_pydantic(exc) from exc
    return writer.write(model, result, title), writer.media_type, writer.suffix


def calculate(element_type: str, inputs: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Validate the inputs and run the engine, a member's result written for the members the design is for (STR-028). Returns
    (normalised inputs, result)."""
    spec = element_or_404(element_type)
    try:
        model, group, result = spec.run(inputs)
    except ValidationError as exc:
        raise from_pydantic(exc) from exc
    return {**model.model_dump(mode="json"), **(group.model_dump(mode="json") if spec.member else {})}, result


def get_design(db: Session, viewer: User, design_id: uuid.UUID) -> StructuralDesign:
    """A design in a project the user may open; any other reads as not found."""
    design = db.get(StructuralDesign, design_id)
    if design is None or design.org_id != viewer.org_id or not access.can_open_id(db, viewer, design.project_id):
        raise NotFound("Design not found.")
    return design


def design_in_project(db: Session, org_id: uuid.UUID, project_id: uuid.UUID, design_id: uuid.UUID) -> StructuralDesign | None:
    """A design of a project whose record the caller already holds (an estimate's quantities), or None."""
    design = db.get(StructuralDesign, design_id)
    return design if design is not None and design.org_id == org_id and design.project_id == project_id else None


def list_designs(db: Session, viewer: User, project_id: uuid.UUID) -> list[StructuralDesign]:
    get_project(db, viewer, project_id)
    stmt = select(StructuralDesign).where(StructuralDesign.project_id == project_id).order_by(StructuralDesign.updated_at.desc())
    return list(db.scalars(stmt))


def designs_mentioning(db: Session, viewer: User, phrases: list[tuple[str, ...]], limit: int) -> tuple[list[StructuralDesign], int]:
    """The organisation's designs whose saved result holds every phrase, the most recently saved first, at most `limit`, and how many
    there are. A phrase is a run of fragments found in that order with anything between them ("Annex", "D", "1.7" finds
    "Annex D-1.2, D-1.7"). A prefilter on the stored text for readers of the calculation sheets (the standards library), who read
    each sheet to be sure."""
    text = cast(StructuralDesign.result, Text)
    stmt = select(StructuralDesign).where(StructuralDesign.org_id == viewer.org_id, access.visible(viewer, StructuralDesign.project_id))
    for fragments in phrases:
        stmt = stmt.where(text.like("%" + "%".join(like_escape(f) for f in fragments) + "%", escape="\\"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    return list(db.scalars(stmt.order_by(StructuralDesign.updated_at.desc(), StructuralDesign.id).limit(limit))), total


def save_design(db: Session, actor: User, project_id: uuid.UUID, data: DesignSave) -> StructuralDesign:
    project = get_project(db, actor, project_id)
    inputs, result = calculate(data.element_type, data.inputs)
    design = StructuralDesign(
        org_id=actor.org_id, project_id=project.id, element_type=data.element_type, name=data.name.strip(), status=result["status"],
        engine_version=result["engine_version"], max_utilisation=result["max_utilisation"], inputs=inputs, result=result,
        designed_by=actor.id, designed_by_name=actor.full_name,
    )
    db.add(design)
    db.flush()
    audit(db, actor, "design.created", "structural_design", design.id, f"{element_title(data.element_type)} {design.name} saved in {project.code}",
          {"status": design.status}, project_id=design.project_id)
    return design


def update_design(db: Session, actor: User, design_id: uuid.UUID, data: DesignUpdate) -> StructuralDesign:
    """Saving new inputs supersedes the current state: it is archived as a revision and any approval lapses."""
    design = get_design(db, actor, design_id)
    now = utcnow()  # the superseded revision's archive time is the new revision's save time
    if data.inputs is not None:
        inputs, result = calculate(design.element_type, data.inputs)
        db.add(StructuralDesignRevision(
            design_id=design.id, revision=design.revision, status=design.status, review_status=design.review_status,
            engine_version=design.engine_version, inputs=design.inputs, result=design.result, saved_by_name=design.designed_by_name,
            approved_by_name=design.approved_by_name, approved_at=design.approved_at, created_at=now,
        ))
        design.inputs, design.result = inputs, result
        design.status, design.engine_version, design.max_utilisation = result["status"], result["engine_version"], result["max_utilisation"]
        design.revision += 1
        design.review_status, design.approved_by, design.approved_by_name, design.approved_at = "draft", None, "", None
        design.designed_by, design.designed_by_name = actor.id, actor.full_name
    if data.name is not None:
        design.name = data.name.strip()
    design.updated_at = now
    audit(db, actor, "design.updated", "structural_design", design.id, f"{element_title(design.element_type)} {design.name} revised to R{design.revision}",
          {"status": design.status}, project_id=design.project_id)
    return design


def approve_design(db: Session, actor: User, design_id: uuid.UUID) -> StructuralDesign:
    design = get_design(db, actor, design_id)
    if design.status != "ok":
        raise Conflict("Only a design with every check OK can be approved.")
    if design.designed_by == actor.id and not get_settings().allow_self_approval:
        raise Conflict("A design is checked by someone other than its designer.")
    design.review_status, design.approved_by, design.approved_by_name, design.approved_at = "approved", actor.id, actor.full_name, utcnow()
    audit(db, actor, "design.approved", "structural_design", design.id, f"{element_title(design.element_type)} {design.name} R{design.revision} approved",
          project_id=design.project_id)
    return design


def delete_design(db: Session, actor: User, design_id: uuid.UUID) -> None:
    design = get_design(db, actor, design_id)
    audit(db, actor, "design.deleted", "structural_design", design.id, f"{element_title(design.element_type)} {design.name} deleted",
          project_id=design.project_id)
    db.delete(design)


def list_revisions(db: Session, viewer: User, design_id: uuid.UUID) -> list[StructuralDesignRevision]:
    design = get_design(db, viewer, design_id)
    return _archived(db, design)


def _archived(db: Session, design: StructuralDesign) -> list[StructuralDesignRevision]:
    stmt = select(StructuralDesignRevision).where(StructuralDesignRevision.design_id == design.id).order_by(StructuralDesignRevision.revision.desc())
    return list(db.scalars(stmt))


def _snapshot(design: StructuralDesign, row: StructuralDesignRevision | None, superseded: dict[int, datetime]) -> dict[str, Any]:
    """A revision as recorded: the design's current state (row None) or a superseded row. A revision was saved when the one
    before it was superseded, and revision 0 when the design was created."""
    src: StructuralDesign | StructuralDesignRevision = design if row is None else row
    rev = design.revision if row is None else row.revision
    result = src.result or {}
    return {
        "revision": rev, "current": row is None, "status": src.status, "review_status": src.review_status, "engine_version": src.engine_version,
        "saved_by_name": design.designed_by_name if row is None else row.saved_by_name,
        "saved_at": superseded[rev - 1] if rev - 1 in superseded else (design.created_at if rev == 0 else None),
        "approved_by_name": src.approved_by_name, "approved_at": src.approved_at,
        "superseded_at": None if row is None else row.created_at,
        "max_utilisation": result.get("max_utilisation"), "checks_passed": result.get("checks_passed"), "checks_total": result.get("checks_total"),
        "inputs": src.inputs, "result": result,
    }


def design_history(db: Session, viewer: User, design_id: uuid.UUID) -> dict[str, Any]:
    """Every revision of a design, newest first: the current one, then the superseded ones as archived."""
    design = get_design(db, viewer, design_id)
    rows = _archived(db, design)
    superseded = {r.revision: r.created_at for r in rows}
    return {"design_id": design.id, "element_type": design.element_type, "name": design.name,
            "revisions": [_snapshot(design, None, superseded)] + [_snapshot(design, r, superseded) for r in rows]}


def get_revision(db: Session, viewer: User, design_id: uuid.UUID, rev: int) -> dict[str, Any]:
    """One revision with its inputs and its result as worked then. Another tenant's design, or a revision not recorded, is not found."""
    design = get_design(db, viewer, design_id)
    rows = _archived(db, design)
    superseded = {r.revision: r.created_at for r in rows}
    if rev == design.revision:
        return _snapshot(design, None, superseded)
    for r in rows:
        if r.revision == rev:
            return _snapshot(design, r, superseded)
    raise NotFound(f"Revision R{rev} of this design is not recorded.")


def compare_revisions(db: Session, viewer: User, design_id: uuid.UUID, a: int, b: int) -> dict[str, Any]:
    """Two revisions side by side, each as worked then (STR-027): the inputs that differ, the results, every check, the quantities
    and the steel. Another tenant's design, or a revision not recorded, is not found."""
    if a == b:
        raise Invalid("Choose two different revisions to compare.")
    design = get_design(db, viewer, design_id)
    snap_a, snap_b = get_revision(db, viewer, design_id, a), get_revision(db, viewer, design_id, b)
    schema = element_or_404(design.element_type).input_schema()
    cmp = compare(schema, *(Revision(s["revision"], s["engine_version"], s["inputs"] or {}, s["result"]) for s in (snap_a, snap_b)))
    body = asdict(cmp)
    for k in ("rev_a", "rev_b", "engine_a", "engine_b"):
        body.pop(k)
    summary = {k: v for k, v in snap_a.items() if k not in ("inputs", "result")}, {k: v for k, v in snap_b.items() if k not in ("inputs", "result")}
    return {"design_id": design.id, "element_type": design.element_type, "name": design.name, "a": summary[0], "b": summary[1], **body}
