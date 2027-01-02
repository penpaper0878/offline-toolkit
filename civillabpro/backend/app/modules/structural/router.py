from __future__ import annotations

import re
import uuid
from typing import Any

from fastapi import APIRouter, Body, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db, utcnow
from app.core.deps import require
from app.core.errors import Conflict
from app.modules.identity.models import User
from app.modules.identity.permissions import P
from app.modules.structural import service
from app.modules.structural.domain.registry import ELEMENTS
from app.modules.structural.exports.bbs_xlsx import build_bbs_xlsx
from app.modules.structural.exports.docx_report import build_docx
from app.modules.structural.exports.dxf import build_dxf
from app.modules.structural.exports.pdf_report import build_comparison_pdf, build_pdf
from app.modules.structural.models import StructuralDesign
from app.modules.structural.reports import title_block
from app.modules.structural.schemas import (
    DesignComparison,
    DesignHistory,
    DesignOut,
    DesignResult,
    DesignRevisionOut,
    DesignSave,
    DesignSummary,
    DesignUpdate,
    ElementOut,
    FileFormatOut,
    ImportIn,
    ImportOut,
    RevisionOut,
)

router = APIRouter(tags=["structural"])


@router.get("/structural/elements", response_model=list[ElementOut], summary="Element types this server can design")
def elements(_: User = Depends(require(P.DESIGN_READ))) -> list[ElementOut]:
    return [
        ElementOut(type=e.type, title=e.title, description=e.description, engine_version=e.engine_version, code_basis=list(e.code_basis),
                   limitations=list(e.limitations), defaults=e.defaults(), input_schema=e.input_schema(), discipline=e.discipline, member=e.member,
                   takeoff=e.takeoff,
                   imports=[FileFormatOut(format=f.format, title=f.title, extensions=list(f.extensions)) for f in e.imports],
                   exports=[FileFormatOut(format=f.format, title=f.title, suffix=f.suffix) for f in e.exports])
        for e in ELEMENTS.values()
    ]


@router.post("/structural/{element_type}/import/{fmt}", response_model=ImportOut, summary="Read an element's inputs from another program's file")
def import_file(element_type: str, fmt: str, data: ImportIn, _: User = Depends(require(P.DESIGN_READ))) -> dict[str, Any]:
    return service.read_file(element_type, fmt, data.name, data.text)


@router.post("/structural/{element_type}/calculate", response_model=DesignResult, summary="Run a design without saving it")
def calculate(element_type: str, inputs: dict[str, Any] = Body(...), _: User = Depends(require(P.DESIGN_READ))) -> dict[str, Any]:
    return service.calculate(element_type, inputs)[1]


@router.get("/projects/{project_id}/designs", response_model=list[DesignSummary])
def list_designs(project_id: uuid.UUID, user: User = Depends(require(P.DESIGN_READ)), db: Session = Depends(get_db, scope="function")) -> list[StructuralDesign]:
    return service.list_designs(db, user, project_id)


@router.post("/projects/{project_id}/designs", response_model=DesignOut, status_code=status.HTTP_201_CREATED)
def save_design(project_id: uuid.UUID, data: DesignSave, user: User = Depends(require(P.DESIGN_WRITE)), db: Session = Depends(get_db, scope="function")) -> StructuralDesign:
    return service.save_design(db, user, project_id, data)


@router.get("/designs/{design_id}", response_model=DesignOut)
def get_design(design_id: uuid.UUID, user: User = Depends(require(P.DESIGN_READ)), db: Session = Depends(get_db, scope="function")) -> StructuralDesign:
    return service.get_design(db, user, design_id)


@router.put("/designs/{design_id}", response_model=DesignOut, summary="Save new inputs as the next revision")
def update_design(design_id: uuid.UUID, data: DesignUpdate, user: User = Depends(require(P.DESIGN_WRITE)), db: Session = Depends(get_db, scope="function")) -> StructuralDesign:
    return service.update_design(db, user, design_id, data)


@router.post("/designs/{design_id}/approve", response_model=DesignOut)
def approve_design(design_id: uuid.UUID, user: User = Depends(require(P.DESIGN_APPROVE)), db: Session = Depends(get_db, scope="function")) -> StructuralDesign:
    return service.approve_design(db, user, design_id)


@router.delete("/designs/{design_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_design(design_id: uuid.UUID, user: User = Depends(require(P.DESIGN_DELETE)), db: Session = Depends(get_db, scope="function")) -> None:
    service.delete_design(db, user, design_id)


@router.get("/designs/{design_id}/revisions", response_model=list[RevisionOut])
def revisions(design_id: uuid.UUID, user: User = Depends(require(P.DESIGN_READ)), db: Session = Depends(get_db, scope="function")) -> list[Any]:
    return list(service.list_revisions(db, user, design_id))


@router.get("/designs/{design_id}/history", response_model=DesignHistory, summary="Every revision of the design, newest first (UI-011)")
def history(design_id: uuid.UUID, user: User = Depends(require(P.DESIGN_READ)), db: Session = Depends(get_db, scope="function")) -> dict[str, Any]:
    return service.design_history(db, user, design_id)


@router.get("/designs/{design_id}/revisions/{rev}", response_model=DesignRevisionOut, summary="One revision with its inputs and its result as worked then")
def revision(design_id: uuid.UUID, rev: int, user: User = Depends(require(P.DESIGN_READ)), db: Session = Depends(get_db, scope="function")) -> dict[str, Any]:
    return service.get_revision(db, user, design_id, rev)


def _filename(design: StructuralDesign, suffix: str, rev: int | None = None) -> str:
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", f"{design.element_type}_{design.name}_R{design.revision if rev is None else rev}").strip("_")
    return f'attachment; filename="{stem}{suffix}"'


def _pdf(db: Session, user: User, design: StructuralDesign, snap: dict[str, Any] | None) -> Response:
    inputs, result = (design.inputs, design.result) if snap is None else (snap["inputs"], snap["result"])
    schema = service.element_or_404(design.element_type).input_schema()
    pdf = build_pdf(title_block(db, user, design, snap), inputs, schema, result)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": _filename(design, "_report.pdf", None if snap is None else snap["revision"])})


def _docx(db: Session, user: User, design: StructuralDesign, snap: dict[str, Any] | None) -> Response:
    inputs, result = (design.inputs, design.result) if snap is None else (snap["inputs"], snap["result"])
    schema = service.element_or_404(design.element_type).input_schema()
    data = build_docx(title_block(db, user, design, snap), inputs, schema, result)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": _filename(design, "_report.docx", None if snap is None else snap["revision"])})


def _none(design: StructuralDesign, what: str) -> str:
    """Why a design has no bar schedule or drawing: a calculation that is not a member has none (D93), a member stopped before detailing."""
    spec = ELEMENTS.get(design.element_type)
    if spec is not None and not spec.member:
        name = spec.title.lower()
        return f"{'An' if name[0] in 'aeiou' else 'A'} {name} has no {what}: it is a calculation, not a member."
    return f"This design has no {what}: the calculation stopped before detailing."


def _bbs(db: Session, user: User, design: StructuralDesign, snap: dict[str, Any] | None) -> Response:
    result = design.result if snap is None else snap["result"]
    if not result.get("bbs"):
        raise Conflict(_none(design, "bar schedule"))
    data = build_bbs_xlsx(title_block(db, user, design, snap), result["bbs"])
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": _filename(design, "_bbs.xlsx", None if snap is None else snap["revision"])})


def _dxf(design: StructuralDesign, snap: dict[str, Any] | None) -> Response:
    result = design.result if snap is None else snap["result"]
    if not result.get("drawing"):
        raise Conflict(_none(design, "drawing"))
    return Response(build_dxf(result["drawing"]), media_type="application/dxf", headers={"Content-Disposition": _filename(design, ".dxf", None if snap is None else snap["revision"])})


def _export(db: Session, user: User, design: StructuralDesign, snap: dict[str, Any] | None, fmt: str) -> Response:
    inputs, result = (design.inputs, design.result) if snap is None else (snap["inputs"], snap["result"])
    rev = design.revision if snap is None else snap["revision"]
    text, media_type, suffix = service.write_file(design, fmt, inputs, result, f"{design.name}, revision R{rev}")
    return Response(text, media_type=media_type, headers={"Content-Disposition": _filename(design, suffix, None if snap is None else rev)})


@router.get("/designs/{design_id}/export/{fmt}", summary="The design as another program's file (D96)", response_class=Response)
def export_file(design_id: uuid.UUID, fmt: str, user: User = Depends(require(P.DESIGN_READ)), db: Session = Depends(get_db, scope="function")) -> Response:
    return _export(db, user, service.get_design(db, user, design_id), None, fmt)


@router.get("/designs/{design_id}/revisions/{rev}/export/{fmt}", summary="A revision as another program's file, as worked then", response_class=Response)
def revision_export(design_id: uuid.UUID, rev: int, fmt: str, user: User = Depends(require(P.DESIGN_READ)),
                    db: Session = Depends(get_db, scope="function")) -> Response:
    snap = service.get_revision(db, user, design_id, rev)
    return _export(db, user, service.get_design(db, user, design_id), snap, fmt)


@router.get("/designs/{design_id}/report.pdf", summary="Calculation report (PDF, A4)", response_class=Response)
def report_pdf(design_id: uuid.UUID, user: User = Depends(require(P.DESIGN_READ)), db: Session = Depends(get_db, scope="function")) -> Response:
    return _pdf(db, user, service.get_design(db, user, design_id), None)


@router.get("/designs/{design_id}/report.docx", summary="Calculation report (Word, A4), to edit or annotate", response_class=Response)
def report_docx(design_id: uuid.UUID, user: User = Depends(require(P.DESIGN_READ)), db: Session = Depends(get_db, scope="function")) -> Response:
    return _docx(db, user, service.get_design(db, user, design_id), None)


@router.get("/designs/{design_id}/bbs.xlsx", summary="Bar bending schedule (Excel)", response_class=Response)
def bbs_xlsx(design_id: uuid.UUID, user: User = Depends(require(P.DESIGN_READ)), db: Session = Depends(get_db, scope="function")) -> Response:
    return _bbs(db, user, service.get_design(db, user, design_id), None)


@router.get("/designs/{design_id}/drawing.dxf", summary="Reinforcement drawing (DXF, mm)", response_class=Response)
def drawing_dxf(design_id: uuid.UUID, user: User = Depends(require(P.DESIGN_READ)), db: Session = Depends(get_db, scope="function")) -> Response:
    return _dxf(service.get_design(db, user, design_id), None)


@router.get("/designs/{design_id}/revisions/{rev}/report.pdf", summary="A revision's calculation report as worked then (PDF, A4)", response_class=Response)
def revision_pdf(design_id: uuid.UUID, rev: int, user: User = Depends(require(P.DESIGN_READ)), db: Session = Depends(get_db, scope="function")) -> Response:
    snap = service.get_revision(db, user, design_id, rev)
    return _pdf(db, user, service.get_design(db, user, design_id), snap)


@router.get("/designs/{design_id}/revisions/{rev}/report.docx", summary="A revision's calculation report as worked then (Word, A4)", response_class=Response)
def revision_docx(design_id: uuid.UUID, rev: int, user: User = Depends(require(P.DESIGN_READ)), db: Session = Depends(get_db, scope="function")) -> Response:
    snap = service.get_revision(db, user, design_id, rev)
    return _docx(db, user, service.get_design(db, user, design_id), snap)


@router.get("/designs/{design_id}/revisions/{rev}/bbs.xlsx", summary="A revision's bar bending schedule (Excel)", response_class=Response)
def revision_bbs(design_id: uuid.UUID, rev: int, user: User = Depends(require(P.DESIGN_READ)), db: Session = Depends(get_db, scope="function")) -> Response:
    snap = service.get_revision(db, user, design_id, rev)
    return _bbs(db, user, service.get_design(db, user, design_id), snap)


@router.get("/designs/{design_id}/revisions/{rev}/drawing.dxf", summary="A revision's reinforcement drawing (DXF, mm)", response_class=Response)
def revision_dxf(design_id: uuid.UUID, rev: int, user: User = Depends(require(P.DESIGN_READ)), db: Session = Depends(get_db, scope="function")) -> Response:
    snap = service.get_revision(db, user, design_id, rev)
    return _dxf(service.get_design(db, user, design_id), snap)


@router.get("/designs/{design_id}/compare", response_model=DesignComparison, summary="Two revisions side by side, each as worked then (STR-027)")
def compare_revisions(design_id: uuid.UUID, a: int = Query(ge=0), b: int = Query(ge=0), user: User = Depends(require(P.DESIGN_READ)),
                      db: Session = Depends(get_db, scope="function")) -> dict[str, Any]:
    return service.compare_revisions(db, user, design_id, a, b)


@router.get("/designs/{design_id}/compare.pdf", summary="Two revisions side by side (PDF, A4)", response_class=Response)
def compare_pdf(design_id: uuid.UUID, a: int = Query(ge=0), b: int = Query(ge=0), user: User = Depends(require(P.DESIGN_READ)),
                db: Session = Depends(get_db, scope="function")) -> Response:
    cmp = service.compare_revisions(db, user, design_id, a, b)
    design = service.get_design(db, user, design_id)
    meta = {**title_block(db, user, design), "revision": f"R{a} and R{b}", "designed": user.full_name, "checked": "-", "date": utcnow().strftime("%d %b %Y"),
            "footer": f"CivilLabPro OS  |  {design.element_type}  |  design {str(design.id)[:8]}  |  R{a} against R{b}, each as worked then"}
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", f"{design.element_type}_{design.name}_R{a}_R{b}").strip("_")
    return Response(build_comparison_pdf(meta, cmp), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{stem}_comparison.pdf"'})
