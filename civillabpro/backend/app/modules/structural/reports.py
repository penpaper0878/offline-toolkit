"""A design's calculation report outside a request: its title block, and the report itself for another context to keep (the
document register records a design's calculation as a file, PLAT-013)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.modules.identity.models import User
from app.modules.identity.service import letterhead
from app.modules.projects.service import get_project
from app.modules.structural import service
from app.modules.structural.domain.registry import ELEMENTS
from app.modules.structural.exports.pdf_report import build_pdf
from app.modules.structural.models import StructuralDesign


def title_block(db: Session, user: User, design: StructuralDesign, snap: dict[str, Any] | None = None) -> dict[str, Any]:
    """The title block. With `snap`, that revision's: its designer, checker and date, and the engine that worked it; a superseded
    revision says so in the footer of every page and in the schedule's header (`superseded`)."""
    project = get_project(db, user, design.project_id)
    title = ELEMENTS[design.element_type].title if design.element_type in ELEMENTS else design.element_type
    meta = {
        **letterhead(user.organization),
        "project": project.name,
        "job": project.code,
        "client": project.client or "-",
        "calculation": f"{title} {design.name}",
        "revision": f"R{design.revision}" + ("" if design.review_status == "approved" else " (draft)"),
        "designed": design.designed_by_name or "-",
        "checked": design.approved_by_name or "-",
        "date": design.updated_at.strftime("%d %b %Y"),
        "footer": f"CivilLabPro OS  |  {design.element_type} engine {design.engine_version}  |  design {str(design.id)[:8]}",
    }
    if snap is not None and not snap["current"]:
        approved = snap["review_status"] == "approved"
        saved = snap["saved_at"] or snap["superseded_at"]
        superseded = f"superseded by R{design.revision}" + (f" on {snap['superseded_at']:%d %b %Y}" if snap["superseded_at"] else "")
        meta.update({
            "revision": f"R{snap['revision']}" + ("" if approved else " (draft)"),
            "designed": snap["saved_by_name"] or "-",
            "checked": snap["approved_by_name"] or ("not recorded" if approved else "-"),
            "date": saved.strftime("%d %b %Y"),
            "superseded": f"R{snap['revision']} {superseded}",
            "footer": f"CivilLabPro OS  |  {design.element_type} engine {snap['engine_version']}  |  design {str(design.id)[:8]}  |  R{snap['revision']} {superseded}",
        })
    return meta


def report_pdf(db: Session, viewer: User, design_id: uuid.UUID) -> tuple[dict[str, Any], bytes]:
    """The calculation report (PDF) of a design's current revision, and what it is: ``project_id``, ``label`` ("RCC beam B1"),
    ``revision``, ``review_status``, ``approved_by_name``. A design the viewer may not open is not found."""
    design = service.get_design(db, viewer, design_id)
    schema = service.element_or_404(design.element_type).input_schema()
    pdf = build_pdf(title_block(db, viewer, design), design.inputs, schema, design.result)
    title = ELEMENTS[design.element_type].title if design.element_type in ELEMENTS else design.element_type
    return {"design_id": str(design.id), "project_id": design.project_id, "label": f"{title} {design.name}", "revision": design.revision,
            "review_status": design.review_status, "approved_by_name": design.approved_by_name}, pdf
