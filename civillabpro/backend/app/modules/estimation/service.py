"""Quantity estimation: schedules of rates, rate analyses and estimates, for the caller's organisation only."""

from __future__ import annotations

import copy
import re
import uuid
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import utcnow
from app.core.errors import Conflict, Invalid, NotFound
from app.core.tabular import read_rows
from app.modules.estimation.domain.abstract import (
    DESIGN_QUANTITIES,
    Addition,
    abstract,
    amount,
    canonical_unit,
    design_lines,
    design_quantity,
    lower_first,
    shown_unit,
    unit_factor,
)
from app.modules.estimation.domain.billing import BillItem, make_bill
from app.modules.estimation.domain.compare import Comparison, RevFigures, RevItem, compare, reasons_for
from app.modules.estimation.domain.measure import MeasureLine, item_quantity, line_quantity
from app.modules.estimation.domain.money import dec, rupees_in_words
from app.modules.estimation.domain.progress import item_progress
from app.modules.estimation.domain.rates import AnalysisLine, analyse
from app.modules.estimation.models import Bill, Estimate, EstimateRevision, MbEntry, RateAnalysis, SorBook, SorItem
from app.modules.estimation.schemas import (
    BillIn,
    DesignLink,
    EstimateDoc,
    EstimateItem,
    EstimateSave,
    MbEntryIn,
    Measurement,
    RateAnalysisIn,
    RepriceIn,
    SorBookImport,
)
from app.modules.identity.models import User
from app.modules.identity.service import audit
from app.modules.projects import access
from app.modules.projects.service import get_project
from app.modules.structural import service as structural
from app.modules.structural.domain.registry import element_title

MAX_SOR_ITEMS = 50_000
THREE = Decimal("0.001")


def paise(rupees: Decimal) -> int:
    return int((rupees * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def rupees(p: int) -> float:
    return p / 100.0


# ----------------------------------------------------------------------------- schedules of rates

_HEADERS = {
    "code": {"code", "item code", "item no", "item number", "itemno", "sr no", "s no", "sl no", "serial no", "no"},
    "description": {"description", "description of item", "item description", "particulars", "description of work", "item"},
    "unit": {"unit", "units", "uom", "unit of measurement"},
    "rate": {"rate", "rate rs", "rate in rs", "rate inr", "rate rupees", "rate in rupees", "rate per unit"},
    "chapter": {"chapter", "section", "sub head", "subhead", "head", "chapter name"},
}


def _norm(text: Any) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", str(text or "").lower())).strip()


def _rows(data: SorBookImport) -> list[list[str]]:
    return read_rows(data.filename, data.content, data.content_base64)


def parse_sor(rows: list[list[str]]) -> tuple[list[dict[str, Any]], int, list[str]]:
    """The items of a schedule from its rows: a header row naming the columns (code, description, unit, rate; chapter optional), then
    items. A row with a code and a description but no unit or rate is a heading, prefixed to the items whose codes start with its code
    and a dot; a row with only a description starts a chapter. Returns the items, the number of headings and the rows skipped."""
    head_i, cols = None, {}
    for i, row in enumerate(rows[:15]):
        found = {}
        for j, c in enumerate(row):
            n = _norm(c)
            for key, names in _HEADERS.items():
                if n in names and key not in found:
                    found[key] = j
        if {"code", "description", "unit", "rate"} <= set(found):
            head_i, cols = i, found
            break
    if head_i is None:
        raise Invalid("No header row naming the columns code, description, unit and rate was found in the first 15 rows.")
    items: list[dict[str, Any]] = []
    headings: dict[str, str] = {}
    chapter = ""
    skipped: list[str] = []
    seen: set[str] = set()

    def get(row: list[str], key: str) -> str:
        j = cols.get(key)
        return row[j].strip() if j is not None and j < len(row) else ""

    for i, row in enumerate(rows[head_i + 1:], start=head_i + 2):
        code, desc, unit, rate_s = get(row, "code"), get(row, "description"), get(row, "unit"), get(row, "rate")
        chapter = get(row, "chapter") or chapter
        if not (code or desc or unit or rate_s):
            continue
        if not code and desc and not unit and not rate_s:
            chapter = desc[:200]
            continue
        if code and desc and not unit and not rate_s:
            headings[code] = desc
            continue
        reason = ("no code" if not code else "no description" if not desc else "no unit" if not unit else "no rate" if not rate_s else "")
        if reason:
            skipped.append(f"row {i}: {reason}")
            continue
        try:
            rate = Decimal(re.sub(r"(?i)rs\.?|inr|₹|,|\s", "", rate_s))
            if rate < 0 or not rate.is_finite():
                raise InvalidOperation
        except InvalidOperation:
            skipped.append(f"row {i}: the rate {rate_s!r} is not a number")
            continue
        if code in seen:
            skipped.append(f"row {i}: code {code} repeated")
            continue
        seen.add(code)
        parent = max((h for h in headings if code.startswith(h + ".")), key=len, default=None)
        full = f"{headings[parent]}: {desc}" if parent else desc
        items.append({"item_code": code[:40], "chapter": chapter[:200], "description": full, "unit": unit[:20], "rate_paise": paise(rate),
                      "seq": len(items)})
        if len(items) > MAX_SOR_ITEMS:
            raise Invalid(f"A schedule may hold at most {MAX_SOR_ITEMS} items.")
    if not items:
        raise Invalid("No items were found below the header row" + (f" ({len(skipped)} rows skipped: {'; '.join(skipped[:3])})" if skipped else "") + ".")
    return items, len(headings), skipped


def import_sor(db: Session, actor: User, data: SorBookImport) -> tuple[SorBook, int, int, list[str]]:
    title = data.title.strip()
    if db.scalar(select(SorBook.id).where(SorBook.org_id == actor.org_id, func.lower(SorBook.title) == title.lower())):
        raise Conflict(f"A schedule called {title} is already imported: give this one another title, or delete that one first.")
    items, headings, skipped = parse_sor(_rows(data))
    book = SorBook(org_id=actor.org_id, title=title, authority=data.authority.strip(), state=data.state.strip(), year=data.year,
                   source_name=data.filename[:200], created_by=actor.id)
    db.add(book)
    db.flush()
    db.add_all(SorItem(book_id=book.id, **it) for it in items)
    db.flush()
    audit(db, actor, "sor_book.imported", "sor_book", book.id, f"Schedule of rates {title} imported with {len(items)} items",
          {"file": data.filename, "skipped": len(skipped)})
    return book, len(items), headings, skipped


def get_book(db: Session, org_id: uuid.UUID, book_id: uuid.UUID) -> SorBook:
    book = db.get(SorBook, book_id)
    if book is None or book.org_id != org_id:
        raise NotFound("Schedule of rates not found.")
    return book


def list_books(db: Session, org_id: uuid.UUID) -> list[tuple[SorBook, int]]:
    counts = dict(db.execute(select(SorItem.book_id, func.count()).join(SorBook, SorBook.id == SorItem.book_id)
                             .where(SorBook.org_id == org_id).group_by(SorItem.book_id)).all())
    books = db.scalars(select(SorBook).where(SorBook.org_id == org_id).order_by(SorBook.title))
    return [(b, counts.get(b.id, 0)) for b in books]


def search_items(db: Session, org_id: uuid.UUID, book_id: uuid.UUID, q: str, limit: int, offset: int) -> tuple[list[SorItem], int]:
    get_book(db, org_id, book_id)
    stmt = select(SorItem).where(SorItem.book_id == book_id)
    for word in q.lower().split()[:6]:
        like = f"%{word}%"
        stmt = stmt.where(or_(func.lower(SorItem.item_code).like(like), func.lower(SorItem.description).like(like), func.lower(SorItem.chapter).like(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    return list(db.scalars(stmt.order_by(SorItem.seq).limit(limit).offset(offset))), total


def delete_book(db: Session, actor: User, book_id: uuid.UUID) -> None:
    book = get_book(db, actor.org_id, book_id)
    audit(db, actor, "sor_book.deleted", "sor_book", book.id, f"Schedule of rates {book.title} deleted")
    db.delete(book)


# ----------------------------------------------------------------------------- rate analyses


def analysis_result(doc: dict[str, Any]) -> dict[str, Any]:
    lines = [AnalysisLine(ln["kind"], ln["description"], ln.get("unit", ""), ln["quantity"], ln["rate"]) for ln in doc.get("lines", [])]
    a = analyse(lines, doc["output_qty"], doc["water_pct"], doc["overheads_profit_pct"])
    return {**{k: float(v) for k, v in a.by_kind.items()}, "cost": float(a.cost), "water": float(a.water),
            "overheads_profit": float(a.overheads_profit), "total": float(a.total), "rate": float(a.rate), "lines": [float(x) for x in a.lines]}


def get_analysis(db: Session, org_id: uuid.UUID, analysis_id: uuid.UUID) -> RateAnalysis:
    a = db.get(RateAnalysis, analysis_id)
    if a is None or a.org_id != org_id:
        raise NotFound("Rate analysis not found.")
    return a


def list_analyses(db: Session, org_id: uuid.UUID) -> list[RateAnalysis]:
    return list(db.scalars(select(RateAnalysis).where(RateAnalysis.org_id == org_id).order_by(RateAnalysis.title)))


def save_analysis(db: Session, actor: User, data: RateAnalysisIn, analysis_id: uuid.UUID | None = None) -> RateAnalysis:
    doc = data.model_dump(exclude={"title", "unit"})
    res = analysis_result(doc)
    if analysis_id is None:
        a = RateAnalysis(org_id=actor.org_id, title=data.title.strip(), unit=data.unit.strip(), doc=doc, created_by=actor.id)
        db.add(a)
        db.flush()
    else:
        a = get_analysis(db, actor.org_id, analysis_id)
        a.title, a.unit, a.doc = data.title.strip(), data.unit.strip(), doc
    a.rate_paise = paise(Decimal(str(res["rate"])))
    audit(db, actor, "rate_analysis.saved", "rate_analysis", a.id, f"Rate analysis {a.title}: {res['rate']:.2f} per {a.unit}")
    return a


def _same_unit(a: str, b: str) -> bool:
    return not a.strip() or not b.strip() or canonical_unit(a) == canonical_unit(b)


def reprice_analyses(db: Session, actor: User, data: RepriceIn) -> dict[str, Any]:
    """Each analysis line with a schedule code takes the rate of the item of that code in the schedule chosen, where its unit
    agrees; a code the schedule does not hold, or of another unit, is reported and the line left as it is. Without `apply`
    nothing is saved (interpretation 120)."""
    book = get_book(db, actor.org_id, data.book_id)
    if data.analysis_ids is None:
        analyses = list_analyses(db, actor.org_id)
    else:
        analyses = sorted({get_analysis(db, actor.org_id, i) for i in data.analysis_ids}, key=lambda a: a.title)
    codes = {ln["item_code"].strip().lower() for a in analyses for ln in a.doc.get("lines", []) if ln.get("item_code", "").strip()}
    items: dict[str, SorItem] = {}
    if codes:
        for it in db.scalars(select(SorItem).where(SorItem.book_id == book.id, func.lower(func.trim(SorItem.item_code)).in_(codes))):
            items[it.item_code.strip().lower()] = it
    out, not_linked = [], 0
    for a in analyses:
        lines = a.doc.get("lines", [])
        if not any(ln.get("item_code", "").strip() for ln in lines):
            not_linked += 1
            continue
        new_lines, report, changed = [], [], False
        for ln in lines:
            code = ln.get("item_code", "").strip()
            if not code:
                new_lines.append(ln)
                continue
            it = items.get(code.lower())
            if it is None or not _same_unit(ln.get("unit", ""), it.unit):
                status = "missing" if it is None else "unit"
                report.append({"description": ln["description"], "item_code": code, "old_rate": ln["rate"], "new_rate": None,
                               "schedule_unit": it.unit if it else "", "status": status})
                new_lines.append(ln)
                continue
            rate = rupees(it.rate_paise)
            report.append({"description": ln["description"], "item_code": code, "old_rate": ln["rate"], "new_rate": rate, "schedule_unit": it.unit,
                           "status": "repriced" if rate != ln["rate"] else "same"})
            changed = changed or rate != ln["rate"] or ln.get("book_title", "") != book.title
            new_lines.append({**ln, "rate": rate, "book_title": book.title})
        doc = {**a.doc, "lines": new_lines}
        new_rate = analysis_result(doc)["rate"]
        out.append({"id": a.id, "title": a.title, "unit": a.unit, "old_rate": rupees(a.rate_paise), "new_rate": new_rate, "lines": report})
        if data.apply and changed:
            old = rupees(a.rate_paise)
            a.doc = doc
            a.rate_paise = paise(Decimal(str(new_rate)))
            audit(db, actor, "rate_analysis.repriced", "rate_analysis", a.id,
                  f"Rate analysis {a.title} repriced from {book.title}: {old:.2f} to {new_rate:.2f} per {a.unit}")
    return {"book_id": book.id, "book_title": book.title, "applied": data.apply, "analyses": out, "not_linked": not_linked}


def delete_analysis(db: Session, actor: User, analysis_id: uuid.UUID) -> None:
    a = get_analysis(db, actor.org_id, analysis_id)
    audit(db, actor, "rate_analysis.deleted", "rate_analysis", a.id, f"Rate analysis {a.title} deleted")
    db.delete(a)


# ----------------------------------------------------------------------------- estimates


def get_estimate(db: Session, viewer: User, estimate_id: uuid.UUID) -> Estimate:
    """An estimate in a project the user may open; any other reads as not found."""
    e = db.get(Estimate, estimate_id)
    if e is None or e.org_id != viewer.org_id or not access.can_open_id(db, viewer, e.project_id):
        raise NotFound("Estimate not found.")
    return e


def _estimate_of(db: Session, record: MbEntry | Bill) -> Estimate:
    """The estimate of an entry or a bill the caller has already been allowed to read."""
    e = db.get(Estimate, record.estimate_id)
    if e is None or e.org_id != record.org_id:
        raise NotFound("Estimate not found.")
    return e


def list_estimates(db: Session, viewer: User, project_id: uuid.UUID | None = None) -> list[Estimate]:
    stmt = select(Estimate).where(Estimate.org_id == viewer.org_id, access.visible(viewer, Estimate.project_id))
    if project_id is not None:
        get_project(db, viewer, project_id)
        stmt = stmt.where(Estimate.project_id == project_id)
    return list(db.scalars(stmt.order_by(Estimate.updated_at.desc())))


def create_estimate(db: Session, actor: User, project_id: uuid.UUID, title: str) -> Estimate:
    project = get_project(db, actor, project_id)
    e = Estimate(org_id=actor.org_id, project_id=project.id, title=title.strip(), doc=EstimateDoc().model_dump(mode="json"), created_by=actor.id,
                 prepared_by_name=actor.full_name)
    db.add(e)
    db.flush()
    audit(db, actor, "estimate.created", "estimate", e.id, f"Estimate {e.title} created in {project.code}", project_id=e.project_id)
    return e


def design_quantities(db: Session, viewer: User, project_id: uuid.UUID) -> list[dict[str, Any]]:
    """The quantities each design of the project reports, through the structural service: a member's fixed quantities and the
    design's own lines (D104)."""
    out = []
    for d in structural.list_designs(db, viewer, project_id):
        q = (d.result or {}).get("quantities") or {}
        vals = {k: float(q[k]) for k in DESIGN_QUANTITIES if isinstance(q.get(k), int | float) and not isinstance(q.get(k), bool)}
        lines = [{"key": ln["key"], "label": ln["label"], "unit": ln["unit"], "value": float(ln["value"])} for ln in design_lines(q)]
        if vals or lines:
            out.append({"design_id": d.id, "name": d.name, "element_type": d.element_type, "title": element_title(d.element_type),
                        "revision": d.revision, "status": d.status, "members": _members(q), "quantities": vals, "lines": lines})
    return out


def _members(q: dict[str, Any]) -> int:
    """How many members a design's quantities are for (STR-028): one where it does not say."""
    n = q.get("members")
    return n if isinstance(n, int) and not isinstance(n, bool) and n >= 1 else 1


def _design_now(db: Session, org_id: uuid.UUID, project_id: uuid.UUID, design_id: uuid.UUID,
                key: str) -> tuple[int, float, str, str, str] | None:
    """The design's current revision and its quantity under the key, with the design's name and the quantity's description and
    unit; None where the design is gone from the project or reports no such quantity."""
    d = structural.design_in_project(db, org_id, project_id, design_id)
    if d is None:
        return None
    q = (d.result or {}).get("quantities") or {}
    got = design_quantity(q, key)
    if got is None:
        return None
    what, unit, value = got
    n = _members(q)
    return d.revision, value, f"{element_title(d.element_type)} {d.name}" + (f" ({n} Nos)" if n > 1 else ""), what, unit


def _link_unit(link: DesignLink) -> str:
    """The design's unit for a linked quantity as recorded, or a member's fixed unit for a link recorded before lines were."""
    return link.unit or (DESIGN_QUANTITIES[link.key][1] if link.key in DESIGN_QUANTITIES else "")


def _check_links(db: Session, e: Estimate, doc: EstimateDoc, refresh: bool, old: dict[str, Any] | None) -> EstimateDoc:
    """Every design link points at a design of this project with that quantity, in a unit the item can take; a new or changed link,
    or every link when refreshing, takes the design's current revision and value."""
    before = {it["id"]: it.get("design") for it in (old or {}).get("items", [])}
    for it in doc.items:
        if it.quantity_mode != "design":
            continue
        if it.design is None:
            raise Invalid(f"Item {it.item_no or it.description[:40]}: choose the design its quantity comes from.")
        prev = before.get(it.id)
        same = prev is not None and str(prev.get("design_id")) == str(it.design.design_id) and prev.get("key") == it.design.key
        if refresh or not same or it.design.revision is None:
            now = _design_now(db, e.org_id, e.project_id, it.design.design_id, it.design.key)
            if now is None:
                raise Invalid(f"Item {it.item_no or it.description[:40]}: the design is not in this project, or reports no such quantity.")
            it.design.revision, it.design.value, it.design.label, it.design.what, it.design.unit = now
        elif prev is not None:  # unchanged link: keep what was taken, whatever the client sent
            it.design.revision, it.design.value, it.design.label = prev.get("revision"), prev.get("value"), prev.get("label", "")
            it.design.what, it.design.unit = prev.get("what", ""), prev.get("unit", "")
        unit = _link_unit(it.design)
        if unit_factor(unit, it.unit) is None:
            what = lower_first(it.design.what or DESIGN_QUANTITIES.get(it.design.key, ("quantity", ""))[0])
            raise Invalid(f"Item {it.item_no or it.description[:40]}: the design's {what} is in {shown_unit(unit)}; "
                          f"the item's unit {it.unit} does not convert from it.")
    return doc


def _analyses_now(db: Session, org_id: uuid.UUID, doc: EstimateDoc) -> dict[uuid.UUID, RateAnalysis]:
    """The organisation's rate analyses that the document's items are priced from; another organisation's are not looked at."""
    ids = {it.rate_source.analysis_id for it in doc.items if it.rate_source.kind == "analysis" and it.rate_source.analysis_id}
    if not ids:
        return {}
    return {a.id: a for a in db.scalars(select(RateAnalysis).where(RateAnalysis.org_id == org_id, RateAnalysis.id.in_(ids)))}


def rate_offer(it: EstimateItem, a: RateAnalysis | None) -> dict[str, Any] | None:
    """What an item priced from a rate analysis is offered now (interpretation 213): the analysis's title, unit and rate, and whether
    the rate differs from the item's to the paisa where the units agree. None for another source, or an analysis since deleted
    (the item keeps its rate, as it does when a schedule is deleted)."""
    if it.rate_source.kind != "analysis" or a is None:
        return None
    same_unit = _same_unit(a.unit, it.unit)
    return {"title": a.title, "unit": a.unit, "rate": rupees(a.rate_paise), "same_unit": same_unit,
            "changed": same_unit and a.rate_paise != paise(dec(it.rate))}


def compute(db: Session, e: Estimate) -> dict[str, Any]:
    """Each item's quantity and amount, the measurement lines, design links whose design has since changed, rates whose analysis
    has since changed, and the abstract."""
    doc = EstimateDoc.model_validate(e.doc)
    analyses = _analyses_now(db, e.org_id, doc)
    out_items, amounts, stale, stale_rates = [], [], 0, 0
    for k, it in enumerate(doc.items, start=1):
        entry: dict[str, Any] = {"id": it.id, "no": it.item_no or str(k), "stale": False, "rate_stale": False}
        offer = rate_offer(it, analyses.get(it.rate_source.analysis_id) if it.rate_source.analysis_id else None)
        if offer is not None:
            entry["analysis_now"] = offer
            if offer["changed"]:
                entry["rate_stale"] = True
                stale_rates += 1
        if it.quantity_mode == "measured":
            lines = [MeasureLine(m.description, m.nos, m.length, m.breadth, m.depth, m.deduct) for m in it.measurements]
            entry["lines"] = [float(line_quantity(ln)) for ln in lines]
            q = item_quantity(lines)
        elif it.quantity_mode == "design" and it.design is not None and it.design.value is not None:
            factor = unit_factor(_link_unit(it.design), it.unit) or Decimal(1)
            q = (dec(it.design.value) * factor).quantize(THREE, rounding=ROUND_HALF_UP)
            now = _design_now(db, e.org_id, e.project_id, it.design.design_id, it.design.key)
            if now is None or now[0] != it.design.revision or abs(now[1] - it.design.value) > 1e-9:
                entry["stale"] = True
                entry["design_now"] = None if now is None else {"revision": now[0], "value": now[1]}
                stale += 1
        else:
            q = dec(it.quantity).quantize(THREE, rounding=ROUND_HALF_UP)
        a = amount(q, it.rate)
        entry["quantity"], entry["amount"] = float(q), float(a)
        amounts.append(a)
        out_items.append(entry)
    ab = abstract(amounts, [Addition(a.label, a.pct) for a in doc.additions])
    out = {"items": out_items, "stale": stale, "stale_rates": stale_rates,
           "abstract": {"subtotal": float(ab.subtotal), "additions": [{"label": lb, "pct": p, "amount": float(v)} for lb, p, v in ab.additions],
                        "total": float(ab.total), "rounded": float(ab.rounded)}}
    dev = _deviations(db, e, doc, out)
    if dev is not None:
        out["deviations"] = dev
    return out


def _previous(db: Session, e: Estimate) -> EstimateRevision | None:
    """The revision before the estimate's current one, as recorded when issued; none for R0 or where it was not kept."""
    if not e.revision or e.id is None:
        return None
    return db.scalar(select(EstimateRevision).where(EstimateRevision.estimate_id == e.id, EstimateRevision.revision == e.revision - 1))


def _deviations(db: Session, e: Estimate, doc: EstimateDoc, res: dict[str, Any]) -> dict[str, Any] | None:
    """A revision's deviations from the revision before it, as recorded when issued: each item added, changed or omitted, with
    the reason this revision gives for it, and how many have none (interpretation 215). None for R0, or where the revision
    before was issued before the history was kept."""
    prev = _previous(db, e)
    if prev is None:
        return None
    c = compare(_figures(prev.doc, prev.result), _figures(doc.model_dump(mode="json"), res))
    lines = []
    for ln in c.lines:
        if ln.kind == "unchanged":
            continue
        it = ln.b or ln.a
        assert it is not None
        lines.append({"item_id": ln.item_id, "kind": ln.kind, "no": it.no, "description": it.description, "change": float(ln.change),
                      "reason": doc.reasons.get(ln.item_id, "").strip() or None})
    return {"against": e.revision - 1, "lines": lines, "without_reason": sum(1 for x in lines if x["reason"] is None)}


def save_estimate(db: Session, actor: User, estimate_id: uuid.UUID, data: EstimateSave, refresh: bool = False) -> Estimate:
    e = get_estimate(db, actor, estimate_id)
    if e.status == "issued":
        raise Conflict("An issued estimate is not changed: revise it first.")
    ids = [it.id for it in data.doc.items]
    if len(ids) != len(set(ids)):
        raise Invalid("Two items share an identifier.")
    doc = _check_links(db, e, data.doc, refresh, e.doc)
    prev = _previous(db, e)
    known = {it.id for it in doc.items} | ({it["id"] for it in prev.doc.get("items", [])} if prev is not None else set())
    # a reason left blank is no reason; one for an item neither this revision nor the one before has is dropped
    doc.reasons = {k: v.strip() for k, v in doc.reasons.items() if v.strip() and k in known}
    e.title, e.notes, e.doc = data.title.strip(), data.notes, doc.model_dump(mode="json")
    e.total_paise = paise(Decimal(str(compute(db, e)["abstract"]["rounded"])))
    audit(db, actor, "estimate.saved", "estimate", e.id, f"Estimate {e.title} R{e.revision} saved: {len(doc.items)} items", project_id=e.project_id)
    return e


def preview(db: Session, viewer: User, estimate_id: uuid.UUID, doc: EstimateDoc) -> dict[str, Any]:
    """What a document would give, without saving it: the links checked and taken as a save would, on a copy."""
    e = get_estimate(db, viewer, estimate_id)
    draft = Estimate(id=e.id, org_id=e.org_id, project_id=e.project_id, title=e.title, revision=e.revision, doc={})  # not added to the session
    draft.doc = _check_links(db, draft, doc.model_copy(deep=True), False, e.doc).model_dump(mode="json")
    return compute(db, draft)


def refresh_estimate(db: Session, actor: User, estimate_id: uuid.UUID) -> Estimate:
    e = get_estimate(db, actor, estimate_id)
    doc = EstimateDoc.model_validate(e.doc)
    return save_estimate(db, actor, estimate_id, EstimateSave(title=e.title, notes=e.notes, doc=doc), refresh=True)


def issue_estimate(db: Session, actor: User, estimate_id: uuid.UUID) -> Estimate:
    e = get_estimate(db, actor, estimate_id)
    if e.status == "issued":
        raise Conflict("The estimate is issued already.")
    res = compute(db, e)
    if not res["items"]:
        raise Conflict("An estimate without items is not issued.")
    if res["stale"]:
        raise Conflict(f"{res['stale']} item(s) take quantities from designs revised since: refresh them before issuing.")
    if res["stale_rates"]:
        raise Conflict(f"{res['stale_rates']} item(s) take rates from rate analyses changed since: take their new rates, or enter the rates "
                       "to keep, before issuing.")
    if e.created_by == actor.id and not get_settings().allow_self_approval:
        raise Conflict("An estimate is checked and issued by someone other than the one who prepared it.")
    e.status, e.issued_by_name, e.issued_at = "issued", actor.full_name, utcnow()
    _record_revision(db, e, res)
    audit(db, actor, "estimate.issued", "estimate", e.id, f"Estimate {e.title} R{e.revision} issued: Rs {res['abstract']['rounded']:,.0f}", project_id=e.project_id)
    return e


def revise_estimate(db: Session, actor: User, estimate_id: uuid.UUID) -> Estimate:
    e = get_estimate(db, actor, estimate_id)
    if e.status != "issued":
        raise Conflict("Only an issued estimate is revised; a draft is simply edited.")
    if _recorded(db, e).get(e.revision) is None:  # issued before the history was kept: recorded now, as it stands
        _record_revision(db, e, compute(db, e))
    e.status, e.revision, e.issued_by_name, e.issued_at = "draft", e.revision + 1, "", None
    e.doc = {**e.doc, "reasons": {}}  # the reasons explained the revision issued; the new one gives its own (interpretation 215)
    audit(db, actor, "estimate.revised", "estimate", e.id, f"Estimate {e.title} reopened as R{e.revision}", project_id=e.project_id)
    return e


def delete_estimate(db: Session, actor: User, estimate_id: uuid.UUID) -> None:
    e = get_estimate(db, actor, estimate_id)
    if e.status == "issued":
        raise Conflict("An issued estimate is kept: revise it, or keep it as the record.")
    if e.revision > 0 or _recorded(db, e):
        raise Conflict("The estimate has been issued before: its issued revisions are kept as the record.")
    if db.scalar(select(func.count()).select_from(MbEntry).where(MbEntry.estimate_id == e.id)):
        raise Conflict("The estimate has entries in its measurement book: it is kept as their record.")
    if db.scalar(select(func.count()).select_from(Bill).where(Bill.estimate_id == e.id)):
        raise Conflict("The estimate has bills: it is kept as their record.")
    audit(db, actor, "estimate.deleted", "estimate", e.id, f"Estimate {e.title} deleted", project_id=e.project_id)
    db.delete(e)


# ----------------------------------------------------------------------------- revision history (EST-008)


def _record_revision(db: Session, e: Estimate, res: dict[str, Any]) -> None:
    """Record the estimate's current revision as issued: its document and figures, without the marks of designs and analyses changed
    since."""
    items = [{k: v for k, v in it.items() if k not in ("design_now", "analysis_now")} | {"stale": False, "rate_stale": False} for it in res["items"]]
    # the deviations are worked out again from the revisions' documents when compared, not kept with the figures
    db.add(EstimateRevision(estimate_id=e.id, revision=e.revision, title=e.title, doc=copy.deepcopy(e.doc),
                            result={"items": items, "stale": 0, "stale_rates": 0, "abstract": res["abstract"]},
                            total_paise=paise(Decimal(str(res["abstract"]["rounded"]))), notes=e.notes, prepared_by_name=e.prepared_by_name,
                            issued_by_name=e.issued_by_name, issued_at=e.issued_at))
    db.flush()


def _recorded(db: Session, e: Estimate) -> dict[int, EstimateRevision]:
    return {r.revision: r for r in db.scalars(select(EstimateRevision).where(EstimateRevision.estimate_id == e.id))}


def estimate_history(db: Session, viewer: User, estimate_id: uuid.UUID) -> dict[str, Any]:
    """Every revision recorded, newest first, with the current one where it is not recorded (a draft, or issued before the
    history was kept); and the earlier revisions that were not recorded."""
    e = get_estimate(db, viewer, estimate_id)
    rec = _recorded(db, e)
    revs = []
    if e.revision not in rec:
        revs.append({"revision": e.revision, "title": e.title, "status": e.status, "current": True, "total": rupees(e.total_paise),
                     "item_count": len(e.doc.get("items", [])), "prepared_by_name": e.prepared_by_name, "issued_by_name": e.issued_by_name,
                     "issued_at": e.issued_at, "notes": e.notes})
    for r in sorted(rec.values(), key=lambda r: -r.revision):
        revs.append({"revision": r.revision, "title": r.title, "status": "issued", "current": r.revision == e.revision, "total": rupees(r.total_paise),
                     "item_count": len(r.doc.get("items", [])), "prepared_by_name": r.prepared_by_name, "issued_by_name": r.issued_by_name,
                     "issued_at": r.issued_at, "notes": r.notes})
    return {"estimate_id": e.id, "title": e.title, "revisions": revs, "not_kept": [k for k in range(e.revision) if k not in rec]}


def estimate_revision(db: Session, viewer: User, estimate_id: uuid.UUID, rev: int) -> tuple[Estimate, dict[str, Any]]:
    """A revision's document, figures and record: as recorded when issued, or the current one as it stands."""
    e = get_estimate(db, viewer, estimate_id)
    r = _recorded(db, e).get(rev)
    if r is not None:
        return e, {"revision": rev, "status": "issued", "title": r.title, "doc": r.doc, "result": r.result, "notes": r.notes,
                   "prepared_by_name": r.prepared_by_name, "issued_by_name": r.issued_by_name, "issued_at": r.issued_at}
    if rev == e.revision:
        return e, {"revision": rev, "status": e.status, "title": e.title, "doc": e.doc, "result": compute(db, e), "notes": e.notes,
                   "prepared_by_name": e.prepared_by_name, "issued_by_name": e.issued_by_name, "issued_at": e.issued_at}
    if 0 <= rev < e.revision:
        raise NotFound(f"R{rev} of this estimate was issued before its history was kept, and is not recorded.")
    raise NotFound(f"The estimate has no revision R{rev}.")


def _figures(doc: dict[str, Any], result: dict[str, Any]) -> RevFigures:
    items = [RevItem(it["id"], res["no"], it["description"], it["unit"], dec(res["quantity"]), dec(it["rate"]), dec(res["amount"]))
             for it, res in zip(doc["items"], result["items"], strict=True)]
    ab = result["abstract"]
    return RevFigures(items, [(x["label"], x["pct"], dec(x["amount"])) for x in ab["additions"]], dec(ab["subtotal"]), dec(ab["total"]),
                      dec(ab["rounded"]))


def _comparison_out(e: Estimate, ra: dict[str, Any], rb: dict[str, Any], c: Comparison, reasons: dict[str, str] | None = None) -> dict[str, Any]:
    def side(it: RevItem | None) -> dict[str, Any] | None:
        return None if it is None else {"no": it.no, "quantity": float(it.quantity), "rate": float(it.rate), "amount": float(it.amount)}

    def f(x: Decimal | None) -> float | None:
        return None if x is None else float(x)

    lines = []
    for ln in c.lines:
        it = ln.b or ln.a
        assert it is not None
        lines.append({"item_id": ln.item_id, "kind": ln.kind, "no": it.no, "description": it.description, "unit": it.unit,
                      "unit_a": ln.a.unit if ln.a else None, "a": side(ln.a), "b": side(ln.b), "quantity_change": f(ln.quantity_change),
                      "rate_change": f(ln.rate_change), "change": float(ln.change), "excess": float(ln.excess), "saving": float(ln.saving),
                      "reason": (reasons or {}).get(ln.item_id)})
    return {"estimate_id": e.id, "title": e.title, "rev_a": ra["revision"], "rev_b": rb["revision"], "status_a": ra["status"], "status_b": rb["status"],
            "lines": lines,
            "abstract": [{"label": x.label, "pct_a": x.pct_a, "pct_b": x.pct_b, "a": f(x.a), "b": f(x.b), "excess": float(x.excess),
                          "saving": float(x.saving)} for x in c.abstract],
            "excess": float(c.excess), "saving": float(c.saving), "change": float(c.change), "change_pct": f(c.change_pct), "counts": c.counts}


def compare_revisions(db: Session, viewer: User, estimate_id: uuid.UUID, a: int, b: int) -> dict[str, Any]:
    """The comparative statement of revision a against revision b (interpretation 122)."""
    if a == b:
        raise Invalid("Choose two different revisions to compare.")
    e, ra = estimate_revision(db, viewer, estimate_id, a)
    _, rb = estimate_revision(db, viewer, estimate_id, b)
    c = compare(_figures(ra["doc"], ra["result"]), _figures(rb["doc"], rb["result"]))
    # each revision's reasons for its deviations from the one before (interpretation 215): those recorded, and the current one's
    given = {n: r.doc.get("reasons") or {} for n, r in _recorded(db, e).items()}
    given.setdefault(e.revision, e.doc.get("reasons") or {})
    return _comparison_out(e, ra, rb, c, reasons_for(c.lines, min(a, b), max(a, b), given))


# ----------------------------------------------------------------------------- measurement book


def mb_open(db: Session, e: Estimate) -> bool:
    """Work is measured against an estimate once it has been issued (issued now, or a revision of an issued one), until its
    final bill is passed."""
    return (e.status == "issued" or e.revision > 0) and not _final_passed(db, e)


def _final_passed(db: Session, e: Estimate) -> bool:
    return bool(db.scalar(select(func.count()).select_from(Bill).where(Bill.estimate_id == e.id, Bill.kind == "final", Bill.status == "passed")))


def mb_quantities(lines: list[Measurement]) -> tuple[list[Decimal], Decimal]:
    """Each line's quantity and the entry's, by the estimate's rules of measurement (interpretation 111)."""
    qs = [line_quantity(MeasureLine(m.description, m.nos, m.length, m.breadth, m.depth, m.deduct)) for m in lines]
    return qs, sum(qs, Decimal(0))


def entry_out(m: MbEntry, bill_numbers: dict[uuid.UUID, int] | None = None) -> dict[str, Any]:
    lines = [Measurement.model_validate(x) for x in m.lines]
    qs, total = mb_quantities(lines)
    return {"id": m.id, "entry_no": m.entry_no, "item_id": m.item_id, "measured_on": m.measured_on, "location": m.location, "lines": lines,
            "line_quantities": [float(q) for q in qs], "quantity": float(total), "status": m.status, "measured_by_name": m.measured_by_name,
            "checked_by_name": m.checked_by_name, "checked_at": m.checked_at, "updated_at": m.updated_at, "billed": m.bill_id is not None,
            "bill_no": (bill_numbers or {}).get(m.bill_id) if m.bill_id else None}


def list_entries(db: Session, e: Estimate) -> list[MbEntry]:
    return list(db.scalars(select(MbEntry).where(MbEntry.estimate_id == e.id, MbEntry.org_id == e.org_id).order_by(MbEntry.entry_no)))


def get_entry(db: Session, viewer: User, entry_id: uuid.UUID) -> MbEntry:
    m = db.get(MbEntry, entry_id)
    if m is None or m.org_id != viewer.org_id or not access.can_open_id(db, viewer, _estimate_of(db, m).project_id):
        raise NotFound("Measurement book entry not found.")
    return m


def measurement_book(db: Session, viewer: User, estimate_id: uuid.UUID) -> dict[str, Any]:
    """The entries in order, and each item's progress against the estimate (interpretation 117)."""
    e = get_estimate(db, viewer, estimate_id)
    res = {r["id"]: r for r in compute(db, e)["items"]}
    entries = list_entries(db, e)
    numbers = {b.id: b.number for b in db.scalars(select(Bill).where(Bill.estimate_id == e.id))}
    outs = [entry_out(m, numbers) for m in entries]
    per_item: dict[str, list[tuple[Decimal, bool]]] = {}
    for m, o in zip(entries, outs, strict=True):
        per_item.setdefault(m.item_id, []).append((dec(o["quantity"]), m.status == "checked"))
    items: list[dict[str, Any]] = []
    for it in e.doc.get("items", []):
        r = res[it["id"]]
        items.append(_progress_row(it["id"], r["no"], it["description"], it["unit"], it["rate"], True, r["quantity"], per_item.get(it["id"], [])))
    known = {it["id"] for it in e.doc.get("items", [])}
    for item_id, got in per_item.items():
        if item_id not in known:
            items.append(_progress_row(item_id, "-", "An item no longer in the estimate", "", 0.0, False, 0.0, got))
    return {"estimate_id": e.id, "open": mb_open(db, e), "closed": _final_passed(db, e), "entries": outs, "items": items,
            "value_measured": float(sum((dec(i["value_measured"]) for i in items), Decimal(0))),
            "value_checked": float(sum((dec(i["value_checked"]) for i in items), Decimal(0))),
            "value_excess": float(sum((dec(i["value_excess"]) for i in items), Decimal(0)))}


def _progress_row(item_id: str, no: str, description: str, unit: str, rate: float, in_estimate: bool, estimated: float,
                  got: list[tuple[Decimal, bool]]) -> dict[str, Any]:
    p = item_progress(estimated, got, rate)
    return {"item_id": item_id, "no": no, "description": description, "unit": unit, "rate": rate, "in_estimate": in_estimate,
            "estimated": float(p.estimated), "measured": float(p.measured), "checked": float(p.checked), "balance": float(p.balance),
            "excess": float(p.excess), "percent": None if p.percent is None else float(p.percent), "value_measured": float(p.value_measured),
            "value_checked": float(p.value_checked), "value_excess": float(p.value_excess), "entries": len(got)}


def _check_entry_input(e: Estimate, data: MbEntryIn) -> None:
    if data.item_id not in {it["id"] for it in e.doc.get("items", [])}:
        raise Invalid("The item is not in the estimate.")
    if data.measured_on > (utcnow() + timedelta(days=1)).date():
        raise Invalid("The date of measurement is in the future.")


def record_entry(db: Session, actor: User, estimate_id: uuid.UUID, data: MbEntryIn) -> MbEntry:
    e = get_estimate(db, actor, estimate_id)
    if not mb_open(db, e):
        raise Conflict("The final bill is passed: the measurement book is closed." if _final_passed(db, e)
                       else "Work is measured against an issued estimate: issue this one first.")
    _check_entry_input(e, data)
    last = db.scalar(select(func.max(MbEntry.entry_no)).where(MbEntry.estimate_id == e.id)) or 0
    m = MbEntry(org_id=e.org_id, estimate_id=e.id, entry_no=last + 1, item_id=data.item_id, measured_on=data.measured_on,
                location=data.location.strip(), lines=[x.model_dump(mode="json") for x in data.lines], status="recorded",
                created_by=actor.id, measured_by_name=actor.full_name)
    db.add(m)
    db.flush()
    audit(db, actor, "mb.recorded", "estimate", e.id, f"Measurement book of {e.title}: entry {m.entry_no} recorded", project_id=e.project_id)
    return m


def update_entry(db: Session, actor: User, entry_id: uuid.UUID, data: MbEntryIn) -> MbEntry:
    m = get_entry(db, actor, entry_id)
    if m.status == "checked":
        raise Conflict("A checked entry is not changed: record a correcting entry instead.")
    e = get_estimate(db, actor, m.estimate_id)
    if _final_passed(db, e):
        raise Conflict("The final bill is passed: the measurement book is closed.")
    _check_entry_input(e, data)
    m.item_id, m.measured_on, m.location = data.item_id, data.measured_on, data.location.strip()
    m.lines = [x.model_dump(mode="json") for x in data.lines]
    audit(db, actor, "mb.changed", "estimate", e.id, f"Measurement book of {e.title}: entry {m.entry_no} changed", project_id=e.project_id)
    return m


def check_entry(db: Session, actor: User, entry_id: uuid.UUID) -> MbEntry:
    m = get_entry(db, actor, entry_id)
    if m.status == "checked":
        raise Conflict("The entry is checked already.")
    if m.created_by == actor.id and not get_settings().allow_self_approval:
        raise Conflict("An entry is checked by someone other than the one who measured it.")
    m.status, m.checked_by_name, m.checked_at = "checked", actor.full_name, utcnow()
    e = get_estimate(db, actor, m.estimate_id)
    audit(db, actor, "mb.checked", "estimate", e.id, f"Measurement book of {e.title}: entry {m.entry_no} checked", project_id=e.project_id)
    return m


def delete_entry(db: Session, actor: User, entry_id: uuid.UUID) -> None:
    m = get_entry(db, actor, entry_id)
    if m.status == "checked":
        raise Conflict("A checked entry is kept: record a correcting entry instead.")
    e = get_estimate(db, actor, m.estimate_id)
    audit(db, actor, "mb.deleted", "estimate", e.id, f"Measurement book of {e.title}: entry {m.entry_no} deleted", project_id=e.project_id)
    db.delete(m)


# ----------------------------------------------------------------------------- bills


def get_bill(db: Session, viewer: User, bill_id: uuid.UUID) -> Bill:
    b = db.get(Bill, bill_id)
    if b is None or b.org_id != viewer.org_id or not access.can_open_id(db, viewer, _estimate_of(db, b).project_id):
        raise NotFound("Bill not found.")
    return b


def list_bills(db: Session, viewer: User, estimate_id: uuid.UUID) -> list[Bill]:
    e = get_estimate(db, viewer, estimate_id)
    return list(db.scalars(select(Bill).where(Bill.estimate_id == e.id, Bill.org_id == viewer.org_id).order_by(Bill.number)))


def _last_passed(db: Session, e: Estimate, before: int | None = None) -> Bill | None:
    stmt = select(Bill).where(Bill.estimate_id == e.id, Bill.status == "passed")
    if before is not None:
        stmt = stmt.where(Bill.number < before)
    return db.scalars(stmt.order_by(Bill.number.desc()).limit(1)).first()


def _entry_quantity(m: MbEntry) -> Decimal:
    return mb_quantities([Measurement.model_validate(x) for x in m.lines])[1]


def bill_figures(db: Session, e: Estimate, b: Bill) -> tuple[dict[str, Any], list[int], int]:
    """The bill's figures, the entries it pays and the entries it leaves unpaid that it might have paid: for a running bill,
    those up to its date not yet checked; for a final bill, every entry not paid by it or an earlier bill. A passed bill's
    figures are as passed; a draft's are worked out from the book now (interpretation 119)."""
    if b.status == "passed":
        return b.doc["figures"], b.doc["entries"], 0
    entries = list_entries(db, e)
    paying = [m for m in entries if m.bill_id is None and m.status == "checked" and m.measured_on <= b.upto]
    unpaid = [m for m in entries if m.bill_id is None and m not in paying]
    left_out = len(unpaid) if b.kind == "final" else sum(1 for m in unpaid if m.measured_on <= b.upto)
    billed = [m for m in entries if m.bill_id is not None] + paying
    qty: dict[str, Decimal] = {}
    for m in billed:
        qty[m.item_id] = qty.get(m.item_id, Decimal(0)) + _entry_quantity(m)
    prev = _last_passed(db, e, b.number)
    prev_lines = {ln["item_id"]: ln for ln in (prev.doc["figures"]["lines"] if prev else [])}
    items = {it["id"]: (k, it) for k, it in enumerate(e.doc.get("items", []))}
    numbers = {r["id"]: r["no"] for r in compute(db, e)["items"]}
    order = sorted(set(qty) | set(prev_lines), key=lambda i: (items[i][0] if i in items else 10**6, i))
    rows, info = [], []
    for item_id in order:
        pl = prev_lines.get(item_id)
        if item_id in items:
            it = items[item_id][1]
            rate, meta = it["rate"], {"no": numbers[item_id], "description": it["description"], "unit": it["unit"], "in_estimate": True}
        else:  # taken out of the estimate since: at the rate it was last billed at
            rate = pl["rate"] if pl else 0.0
            meta = {"no": pl["no"] if pl else "-", "description": pl["description"] if pl else "An item no longer in the estimate",
                    "unit": pl["unit"] if pl else "", "in_estimate": False}
        rows.append(BillItem(item_id, qty.get(item_id, Decimal(0)), rate, dec(pl["qty_upto"]) if pl else Decimal(0),
                             dec(pl["amount_upto"]) if pl else Decimal(0)))
        info.append(meta)
    doc = b.doc
    res = make_bill(rows, doc.get("premium_pct", 0.0), dec(prev.doc["figures"]["total_upto"]) if prev else Decimal(0),
                    [(d["label"], d["pct"]) for d in doc.get("deductions", [])])
    figures = {
        "lines": [{"item_id": ln.item_id, **meta, "qty_upto": float(ln.qty_upto), "qty_prev": float(ln.qty_prev), "qty_this": float(ln.qty_this),
                   "rate": float(ln.rate), "amount_upto": float(ln.amount_upto), "amount_prev": float(ln.amount_prev),
                   "amount_this": float(ln.amount_this)} for ln, meta in zip(res.lines, info, strict=True)],
        "value_upto": float(res.value_upto), "premium_pct": float(res.premium_pct), "premium_upto": float(res.premium_upto),
        "total_upto": float(res.total_upto), "total_prev": float(res.total_prev), "previous_bill": prev.number if prev else None,
        "this_bill": float(res.this_bill), "deductions": [{"label": lb, "pct": float(p), "amount": float(a)} for lb, p, a in res.deductions],
        "deducted": float(res.deducted), "net": float(res.net), "net_rounded": float(res.net_rounded), "words": rupees_in_words(int(res.net_rounded)),
    }
    return figures, [m.entry_no for m in paying], left_out


def bill_out(db: Session, b: Bill) -> dict[str, Any]:
    e = _estimate_of(db, b)
    figures, entries, left_out = bill_figures(db, e, b)
    return {"id": b.id, "estimate_id": b.estimate_id, "number": b.number, "kind": b.kind, "upto": b.upto, "status": b.status,
            "net": figures["net_rounded"], "prepared_by_name": b.prepared_by_name, "passed_by_name": b.passed_by_name, "passed_at": b.passed_at,
            "updated_at": b.updated_at, "premium_pct": b.doc.get("premium_pct", 0.0), "deductions": b.doc.get("deductions", []), "notes": b.notes,
            "figures": figures, "entries": entries, "left_out": left_out}


def _check_bill_input(db: Session, e: Estimate, data: BillIn, number: int) -> None:
    if data.upto > (utcnow() + timedelta(days=1)).date():
        raise Invalid("The bill's date is in the future.")
    prev = _last_passed(db, e, number)
    if prev is not None and data.upto < prev.upto:
        raise Invalid(f"The bill is for the work up to a date before that of bill {prev.number} ({prev.upto:%d %b %Y}).")


def _bill_doc(data: BillIn) -> dict[str, Any]:
    return {"premium_pct": data.premium_pct, "deductions": [d.model_dump() for d in data.deductions]}


def create_bill(db: Session, actor: User, estimate_id: uuid.UUID, data: BillIn) -> Bill:
    e = get_estimate(db, actor, estimate_id)
    if e.status != "issued":
        raise Conflict("A bill is prepared on an issued estimate, at its rates: issue the revision first.")
    if _final_passed(db, e):
        raise Conflict("The final bill is passed: no further bill is prepared.")
    draft = db.scalars(select(Bill).where(Bill.estimate_id == e.id, Bill.status == "draft")).first()
    if draft is not None:
        raise Conflict(f"Bill {draft.number} is a draft: pass it or delete it first.")
    number = (db.scalar(select(func.max(Bill.number)).where(Bill.estimate_id == e.id)) or 0) + 1
    _check_bill_input(db, e, data, number)
    b = Bill(org_id=e.org_id, estimate_id=e.id, number=number, kind=data.kind, upto=data.upto, status="draft", doc=_bill_doc(data),
             notes=data.notes, created_by=actor.id, prepared_by_name=actor.full_name)
    db.add(b)
    db.flush()
    b.net_paise = paise(dec(bill_figures(db, e, b)[0]["net_rounded"]))
    audit(db, actor, "bill.prepared", "estimate", e.id, f"{e.title}: bill {b.number} prepared", project_id=e.project_id)
    return b


def update_bill(db: Session, actor: User, bill_id: uuid.UUID, data: BillIn) -> Bill:
    b = get_bill(db, actor, bill_id)
    if b.status == "passed":
        raise Conflict("A passed bill is not changed.")
    e = get_estimate(db, actor, b.estimate_id)
    _check_bill_input(db, e, data, b.number)
    b.kind, b.upto, b.doc, b.notes = data.kind, data.upto, _bill_doc(data), data.notes
    b.net_paise = paise(dec(bill_figures(db, e, b)[0]["net_rounded"]))
    audit(db, actor, "bill.changed", "estimate", e.id, f"{e.title}: bill {b.number} changed", project_id=e.project_id)
    return b


def pass_bill(db: Session, actor: User, bill_id: uuid.UUID) -> Bill:
    b = get_bill(db, actor, bill_id)
    if b.status == "passed":
        raise Conflict("The bill is passed already.")
    e = get_estimate(db, actor, b.estimate_id)
    if e.status != "issued":
        raise Conflict("The estimate is being revised: a bill is passed at the rates of an issued estimate.")
    if b.created_by == actor.id and not get_settings().allow_self_approval:
        raise Conflict("A bill is passed by someone other than the one who prepared it.")
    figures, numbers, left_out = bill_figures(db, e, b)
    if not numbers and figures["this_bill"] == 0:
        raise Conflict("Nothing to pay: no work checked since the last bill.")
    if b.kind == "final" and left_out:
        raise Conflict(f"{left_out} entr{'y is' if left_out == 1 else 'ies are'} not paid by this bill: check them, delete them, or date "
                       "the final bill after them.")
    for m in list_entries(db, e):
        if m.entry_no in numbers:
            m.bill_id = b.id
    b.doc = {**b.doc, "figures": figures, "entries": numbers}
    b.status, b.passed_by_name, b.passed_at = "passed", actor.full_name, utcnow()
    b.net_paise = paise(dec(figures["net_rounded"]))
    audit(db, actor, "bill.passed", "estimate", e.id, f"{e.title}: bill {b.number} passed, Rs {figures['net_rounded']:,.0f} payable", project_id=e.project_id)
    return b


def delete_bill(db: Session, actor: User, bill_id: uuid.UUID) -> None:
    b = get_bill(db, actor, bill_id)
    if b.status == "passed":
        raise Conflict("A passed bill is kept.")
    e = get_estimate(db, actor, b.estimate_id)
    audit(db, actor, "bill.deleted", "estimate", e.id, f"{e.title}: draft bill {b.number} deleted", project_id=e.project_id)
    db.delete(b)
