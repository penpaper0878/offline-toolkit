"""Standards library: the register, the clause index, notes, bookmarks, search and the designs citing a clause (STD-001 to 003).

Everything is the organisation's: another organisation's standard, note or bookmark reads as not found. The clauses the engines cite
come from ``domain/cited.py`` and follow the installed engines; the designs citing a clause are read from the designs' calculation
sheets as they were last saved.
"""

from __future__ import annotations

import re
import uuid
from datetime import date
from functools import lru_cache
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.database import like_escape, utcnow
from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.core.tabular import csv_text, read_rows
from app.modules.identity.models import User
from app.modules.identity.permissions import P, has_permission
from app.modules.identity.service import audit
from app.modules.projects.service import get_project
from app.modules.standards.domain.catalogue import BUILT_IN, KIND_LABELS, KINDS, STATUS_LABELS, STATUSES, status_check_due
from app.modules.standards.domain.citation import (
    Citation,
    amendment_no,
    clause_list,
    clause_sort_key,
    normalise_clause,
    normalise_designation,
    parse_ref,
    split_standard,
    standard_key,
)
from app.modules.standards.domain.cited import CITED
from app.modules.standards.models import Standard, StandardBookmark, StandardClause, StandardNote
from app.modules.standards.schemas import (
    AmendmentOut,
    BookmarkOut,
    BuiltInResult,
    CitedBy,
    ClauseDetail,
    ClauseIn,
    ClauseRow,
    DesignCitation,
    FileIn,
    ImportResult,
    NoteIn,
    NoteOut,
    NoteUpdate,
    ResolvedCitation,
    ResolveResult,
    SearchHit,
    SearchResult,
    StandardDetail,
    StandardIn,
    StandardOut,
    StandardRef,
    StandardUpdate,
)
from app.modules.structural import service as structural
from app.modules.structural.domain.registry import element_title

MAX_REGISTER_ROWS = 2000
MAX_CLAUSE_ROWS = 10_000
MAX_DESIGNS_SCANNED = 300  # the most recently saved designs read for "your designs citing it"; the count of all that may cite it is given
MAX_HITS = 100


# ----------------------------------------------------------------------------- the register


def key_of(s: Standard) -> str:
    return standard_key(s.designation, s.year)


def _natural(text: str) -> tuple[Any, ...]:
    return tuple(int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", text))


def get_standard(db: Session, org_id: uuid.UUID, standard_id: uuid.UUID) -> Standard:
    """A standard of this organisation's register. Another tenant's reads as not found."""
    s = db.get(Standard, standard_id)
    if s is None or s.org_id != org_id:
        raise NotFound("Standard not found.")
    return s


def find_standard(db: Session, org_id: uuid.UUID, designation: str, year: int | None) -> Standard | None:
    stmt = select(Standard).where(Standard.org_id == org_id, func.lower(Standard.designation) == designation.lower())
    stmt = stmt.where(Standard.year == year) if year is not None else stmt.where(Standard.year.is_(None))
    return db.scalars(stmt).first()


def _cited_clauses(key: str) -> int:
    return sum(1 for c in CITED.get(key, {}) if c)


def standard_out(db: Session, standards: list[Standard]) -> list[StandardOut]:
    ids = [s.id for s in standards]
    entries: dict[uuid.UUID, int] = {}
    notes: dict[uuid.UUID, int] = {}
    if ids:
        entries = dict(db.execute(select(StandardClause.standard_id, func.count()).where(StandardClause.standard_id.in_(ids))
                                  .group_by(StandardClause.standard_id)).all())
        notes = dict(db.execute(select(StandardNote.standard_id, func.count()).where(StandardNote.standard_id.in_(ids))
                                .group_by(StandardNote.standard_id)).all())
    today = utcnow().date()
    return [StandardOut.model_validate(s).model_copy(update={"key": key_of(s), "cited_clauses": _cited_clauses(key_of(s)),
                                                             "clause_entries": entries.get(s.id, 0), "note_count": notes.get(s.id, 0),
                                                             "check_due": status_check_due(s.status, s.checked_on, today)})
            for s in standards]


def list_standards(db: Session, org_id: uuid.UUID) -> list[Standard]:
    rows = list(db.scalars(select(Standard).where(Standard.org_id == org_id)))
    return sorted(rows, key=lambda s: (_natural(s.designation), -(s.year or 0)))


def _check_free(db: Session, org_id: uuid.UUID, designation: str, year: int | None, own: uuid.UUID | None = None) -> None:
    other = find_standard(db, org_id, designation, year)
    if other is not None and other.id != own:
        raise Conflict(f"{standard_key(designation, year)} is already in the register.")


def create_standard(db: Session, actor: User, data: StandardIn) -> Standard:
    designation = normalise_designation(data.designation)
    _check_free(db, actor.org_id, designation, data.year)
    s = Standard(org_id=actor.org_id, created_by=actor.id, **{**data.model_dump(), "designation": designation,
                                                               "title": data.title.strip()})
    db.add(s)
    db.flush()
    audit(db, actor, "standard.created", "standard", s.id, f"{key_of(s)} added to the register of standards")
    return s


def update_standard(db: Session, actor: User, standard_id: uuid.UUID, data: StandardUpdate) -> Standard:
    s = get_standard(db, actor.org_id, standard_id)
    changes = data.model_dump(exclude_unset=True)
    for required in ("designation", "title", "kind", "status", "body", "committee", "superseded_by", "notes", "amendments"):
        if required in changes and changes[required] is None:
            raise Invalid(f"The {required.replace('_', ' ')} cannot be removed; leave it out to keep it.")
    if "designation" in changes:
        changes["designation"] = normalise_designation(changes["designation"])
    if "designation" in changes or "year" in changes:
        _check_free(db, actor.org_id, changes.get("designation", s.designation), changes.get("year", s.year), s.id)
    before = key_of(s)
    for k, v in changes.items():
        setattr(s, k, v)
    audit(db, actor, "standard.updated", "standard", s.id, f"{before} updated in the register of standards",
          {k: str(v)[:200] for k, v in changes.items()})
    return s


def delete_standard(db: Session, actor: User, standard_id: uuid.UUID) -> None:
    s = get_standard(db, actor.org_id, standard_id)
    n = db.scalar(select(func.count()).where(StandardNote.standard_id == s.id)) or 0
    audit(db, actor, "standard.deleted", "standard", s.id, f"{key_of(s)} removed from the register of standards with its {n} notes")
    db.delete(s)


def load_built_in(db: Session, actor: User) -> BuiltInResult:
    """Adds the built-in register's standards the organisation does not have; an edition it has is left as it is."""
    added, present = [], []
    for b in BUILT_IN:
        if find_standard(db, actor.org_id, b.designation, b.year) is not None:
            present.append(b.key)
            continue
        db.add(Standard(org_id=actor.org_id, created_by=actor.id, designation=b.designation, year=b.year, title=b.title, kind=b.kind,
                        body=b.body, committee=b.committee, status=b.status, reaffirmed=b.reaffirmed, superseded_by="",
                        amendments=[a.as_dict() for a in b.amendments], notes=b.notes, used_for=b.used_for, checked_on=b.checked_on,
                        built_in=True))
        added.append(b.key)
    db.flush()
    if added:
        audit(db, actor, "standard.built_in_loaded", "standard", None, f"Built-in register loaded: {len(added)} standards added",
              {"added": added})
    return BuiltInResult(added=added, present=present)


# ----------------------------------------------------------------------------- imports and exports

_REGISTER_HEADERS = {
    "standard": {"standard", "code", "standard no", "is no", "reference"},
    "designation": {"designation", "number", "is number", "no"},
    "year": {"year", "edition", "year of publication"},
    "title": {"title", "name"},
    "kind": {"kind", "type"},
    "status": {"status"},
    "reaffirmed": {"reaffirmed", "reaffirmed in", "year reaffirmed"},
    "superseded_by": {"superseded by", "replaced by"},
    "body": {"publisher", "body", "issued by"},
    "committee": {"committee", "sectional committee"},
    "checked_on": {"checked on", "status checked on", "checked"},
    "notes": {"notes", "note", "remarks"},
}
# An amendments file (STD-006): one row per amendment, the standard as cited and the amendment's number at least.
_AMENDMENT_HEADERS = {
    "standard": _REGISTER_HEADERS["standard"],
    "amendment": {"amendment", "amendment no", "amendment number", "amd", "amd no", "amdt", "amdt no"},
    "date": {"date", "dated", "issued", "date of issue", "issued on", "amendment date"},
    "note": {"changes", "what it changes", "note", "notes", "description", "remarks"},
    "clauses": {"clauses", "clauses touched", "clauses affected", "affects", "clause"},
}
MAX_AMENDMENTS = 100  # on one standard, as the form allows
_CLAUSE_HEADERS = {"clause": {"clause", "clause no", "reference", "ref"}, "title": {"title", "heading"},
                   "summary": {"summary", "text", "notes", "description"}}


def _norm_header(c: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", c.lower()).split())


def _header(rows: list[list[str]], headers: dict[str, set[str]], need: list[set[str]], what: str) -> tuple[int, dict[str, int]]:
    for i, row in enumerate(rows[:15]):
        found: dict[str, int] = {}
        for j, c in enumerate(row):
            n = _norm_header(c)
            for key, names in headers.items():
                if n in names and key not in found:
                    found[key] = j
        if any(alt <= set(found) for alt in need):
            return i, found
    raise Invalid(f"No header row naming {what} was found in the first 15 rows.")


def _choice(value: str, keys: tuple[str, ...], labels: dict[str, str]) -> str | None:
    v = _norm_header(value)
    for k in keys:
        if v in (k.replace("_", " "), _norm_header(labels[k])):
            return k
    return None


def _year(value: str) -> int | None:
    if not re.fullmatch(r"(19|20)\d\d", value.strip()):
        raise ValueError(value)
    return int(value)


def _date(value: str) -> date:
    v = value.strip()
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", v)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", v)  # the Indian order, day first
    if m:
        return date(int(m[3]), int(m[2]), int(m[1]))
    raise ValueError(v)


def import_register(db: Session, actor: User, data: FileIn) -> ImportResult:
    """Adds the standards of a register file and updates those the register has (by designation and edition): a cell left empty
    keeps what is there. Columns: standard (as cited, "IS 456:2000") or designation and year; title; and optionally kind,
    status, reaffirmed, superseded by, publisher, committee, checked on (a date), notes. A file whose header names a standard and an
    amendment lists amendments instead (`_import_amendments`)."""
    rows = read_rows(data.filename, data.content, data.content_base64)
    try:  # a file naming a standard and an amendment in its header lists amendments, one a row
        head, cols = _header(rows, _AMENDMENT_HEADERS, [{"standard", "amendment"}], "")
    except Invalid:
        pass
    else:
        return _import_amendments(db, actor, data.filename, rows[head + 1:], head, cols)
    head, cols = _header(rows, _REGISTER_HEADERS, [{"standard"}, {"designation"}], "the standard (or its designation) and its title")
    body = rows[head + 1:]
    if len(body) > MAX_REGISTER_ROWS:
        raise Invalid(f"A register file may hold at most {MAX_REGISTER_ROWS} rows.")
    added: list[str] = []
    updated: list[str] = []
    skipped: list[str] = []
    seen: set[str] = set()

    def get(row: list[str], key: str) -> str:
        j = cols.get(key)
        return row[j].strip() if j is not None and j < len(row) else ""

    for i, row in enumerate(body, start=head + 2):
        if not any(c.strip() for c in row):
            continue
        if "designation" in cols and get(row, "designation"):
            designation, year = normalise_designation(get(row, "designation")), None
            if get(row, "year"):
                try:
                    year = _year(get(row, "year"))
                except ValueError:
                    skipped.append(f"row {i}: the year {get(row, 'year')!r} is not a year")
                    continue
        elif get(row, "standard"):
            designation, year = split_standard(get(row, "standard"))
        else:
            skipped.append(f"row {i}: no standard")
            continue
        if len(designation) > 60:
            skipped.append(f"row {i}: the designation is longer than 60 characters")
            continue
        key = standard_key(designation, year)
        if key.lower() in seen:
            skipped.append(f"row {i}: {key} repeated")
            continue
        fields: dict[str, Any] = {}
        problem = ""
        for name, limit in (("title", 300), ("superseded_by", 80), ("body", 120), ("committee", 40), ("notes", 20_000)):
            v = get(row, name)
            if v:
                fields[name] = v[:limit]
        for name, keys, labels in (("kind", KINDS, KIND_LABELS), ("status", STATUSES, STATUS_LABELS)):
            v = get(row, name)
            if v:
                choice = _choice(v, keys, labels)
                if choice is None:
                    problem = f"the {name} {v!r} is not one of {', '.join(labels.values())}"
                fields[name] = choice
        if get(row, "reaffirmed"):
            try:
                fields["reaffirmed"] = _year(get(row, "reaffirmed"))
            except ValueError:
                problem = f"reaffirmed {get(row, 'reaffirmed')!r} is not a year"
        if get(row, "checked_on"):
            try:
                fields["checked_on"] = _date(get(row, "checked_on"))
            except ValueError:
                problem = f"checked on {get(row, 'checked_on')!r} is not a date (2026-12-06 or 06-12-2026)"
        if problem:
            skipped.append(f"row {i}: {problem}")
            continue
        seen.add(key.lower())
        s = find_standard(db, actor.org_id, designation, year)
        if s is None:
            if not fields.get("title"):
                skipped.append(f"row {i}: {key} has no title")
                continue
            db.add(Standard(org_id=actor.org_id, created_by=actor.id, designation=designation, year=year,
                            **{"body": "", "kind": "code_of_practice", "status": "not_checked", **fields}))
            added.append(key)
        else:
            for k, v in fields.items():
                setattr(s, k, v)
            updated.append(key)
    if not added and not updated:
        raise Invalid("No standard was read from the file" + (f" ({'; '.join(skipped[:3])})" if skipped else "") + ".")
    db.flush()
    audit(db, actor, "standard.register_imported", "standard", None,
          f"Register of standards imported from {data.filename}: {len(added)} added, {len(updated)} updated",
          {"file": data.filename, "skipped": len(skipped)})
    return ImportResult(added=added, updated=updated, skipped=skipped[:200])


def _import_amendments(db: Session, actor: User, filename: str, body: list[list[str]], head: int, cols: dict[str, int]) -> ImportResult:
    """The amendments of standards the register holds, one a row (STD-006): the standard as cited and the amendment's number, and as
    the file has them its date (as printed: "April 2024"), what it changes and the clauses it touches ("Cl. 5.1; Cl. 17.5"). An
    amendment the standard lists is updated, an empty cell keeping what is there; the rest are added, in the order of their
    numbers."""
    if len(body) > MAX_REGISTER_ROWS:
        raise Invalid(f"An amendments file may hold at most {MAX_REGISTER_ROWS} rows.")
    added: list[str] = []
    updated: list[str] = []
    skipped: list[str] = []
    seen: set[tuple[uuid.UUID, str]] = set()
    touched: dict[uuid.UUID, Standard] = {}

    def get(row: list[str], key: str) -> str:
        j = cols.get(key)
        return row[j].strip() if j is not None and j < len(row) else ""

    for i, row in enumerate(body, start=head + 2):
        if not any(c.strip() for c in row):
            continue
        if not get(row, "standard"):
            skipped.append(f"row {i}: no standard")
            continue
        designation, year = split_standard(get(row, "standard"))
        s = find_standard(db, actor.org_id, designation, year)
        if s is None:
            skipped.append(f"row {i}: {standard_key(designation, year)} is not in the register; import or add it first")
            continue
        no = amendment_no(get(row, "amendment"))
        if no is None:
            skipped.append(f"row {i}: the amendment {get(row, 'amendment')!r} is not a number (6, No. 6, Amd 6)")
            continue
        label = f"{key_of(s)} Amendment {no}"
        if (s.id, no) in seen:
            skipped.append(f"row {i}: {label} repeated")
            continue
        try:
            clauses = clause_list(get(row, "clauses"))[:200]
        except ValueError as e:
            skipped.append(f"row {i}: {e.args[0]!r} is not a clause (Cl. 17.5, Table 19, Annex D)")
            continue
        amendments = [dict(a) for a in s.amendments or []]
        current = next((a for a in amendments if a.get("no") == no), None)
        if current is None:
            if len(amendments) >= MAX_AMENDMENTS:
                skipped.append(f"row {i}: {key_of(s)} already lists {MAX_AMENDMENTS} amendments")
                continue
            amendments.append({"no": no, "date": get(row, "date")[:60], "note": get(row, "note")[:2000], "clauses": clauses})
            added.append(label)
        else:
            for key, value in (("date", get(row, "date")[:60]), ("note", get(row, "note")[:2000]), ("clauses", clauses)):
                if value:
                    current[key] = value
            updated.append(label)
        seen.add((s.id, no))
        s.amendments = sorted(amendments, key=lambda a: _natural(str(a.get("no", ""))))
        touched[s.id] = s
    if not added and not updated:
        raise Invalid("No amendment was read from the file" + (f" ({'; '.join(skipped[:3])})" if skipped else "") + ".")
    db.flush()
    audit(db, actor, "standard.amendments_imported", "standard", None,
          f"Amendments imported from {filename}: {len(added)} added, {len(updated)} updated",
          {"file": filename, "skipped": len(skipped), "standards": sorted(key_of(s) for s in touched.values())})
    return ImportResult(added=added, updated=updated, skipped=skipped[:200])


def export_amendments(db: Session, org_id: uuid.UUID) -> str:
    """Every standard's amendments, one a row, in the register's order: the form the import reads (STD-006)."""
    rows: list[list[Any]] = [["Standard", "Amendment", "Date", "Changes", "Clauses"]]
    for s in list_standards(db, org_id):
        for a in s.amendments or []:
            rows.append([key_of(s), a.get("no", ""), a.get("date", ""), a.get("note", ""), "; ".join(a.get("clauses", []))])
    return csv_text(rows)


def export_register(db: Session, org_id: uuid.UUID) -> str:
    rows: list[list[Any]] = [["Standard", "Designation", "Year", "Title", "Kind", "Status", "Reaffirmed", "Superseded by", "Publisher",
                              "Committee", "Checked on", "Notes"]]
    for s in list_standards(db, org_id):
        rows.append([key_of(s), s.designation, s.year, s.title, KIND_LABELS.get(s.kind, s.kind), STATUS_LABELS.get(s.status, s.status),
                     s.reaffirmed, s.superseded_by, s.body, s.committee, s.checked_on.isoformat() if s.checked_on else "", s.notes])
    return csv_text(rows)


def import_clauses(db: Session, actor: User, standard_id: uuid.UUID, data: FileIn) -> ImportResult:
    """The organisation's clause entries from a file: clause, title, and optionally a summary. An entry the standard has is updated;
    a cell left empty keeps what is there."""
    s = get_standard(db, actor.org_id, standard_id)
    rows = read_rows(data.filename, data.content, data.content_base64)
    head, cols = _header(rows, _CLAUSE_HEADERS, [{"clause", "title"}, {"clause", "summary"}], "the clause and its title")
    body = rows[head + 1:]
    if len(body) > MAX_CLAUSE_ROWS:
        raise Invalid(f"A clause file may hold at most {MAX_CLAUSE_ROWS} rows.")
    existing = {c.clause: c for c in db.scalars(select(StandardClause).where(StandardClause.standard_id == s.id))}
    added: list[str] = []
    updated: list[str] = []
    skipped: list[str] = []
    seen: set[str] = set()

    def get(row: list[str], key: str) -> str:
        j = cols.get(key)
        return row[j].strip() if j is not None and j < len(row) else ""

    for i, row in enumerate(body, start=head + 2):
        raw, title, summary = get(row, "clause"), get(row, "title"), get(row, "summary")
        if not (raw or title or summary):
            continue
        key = normalise_clause(raw) if raw else None
        if key is None:
            skipped.append(f"row {i}: {raw!r} is not a clause" if raw else f"row {i}: no clause")
            continue
        if key in seen:
            skipped.append(f"row {i}: {key} repeated")
            continue
        if not (title or summary):
            skipped.append(f"row {i}: {key} has no title or summary")
            continue
        seen.add(key)
        entry = existing.get(key)
        if entry is None:
            db.add(StandardClause(standard_id=s.id, clause=key, title=title[:300], summary=summary[:50_000], updated_by_name=actor.full_name))
            added.append(key)
        else:
            if title:
                entry.title = title[:300]
            if summary:
                entry.summary = summary[:50_000]
            entry.updated_by_name = actor.full_name
            updated.append(key)
    if not added and not updated:
        raise Invalid("No clause was read from the file" + (f" ({'; '.join(skipped[:3])})" if skipped else "") + ".")
    db.flush()
    audit(db, actor, "standard.clauses_imported", "standard", s.id,
          f"Clause index of {key_of(s)} imported from {data.filename}: {len(added)} added, {len(updated)} updated",
          {"file": data.filename, "skipped": len(skipped)})
    return ImportResult(added=added, updated=updated, skipped=skipped[:200])


def export_clauses(db: Session, org_id: uuid.UUID, standard_id: uuid.UUID) -> tuple[Standard, str]:
    s = get_standard(db, org_id, standard_id)
    entries = sorted(db.scalars(select(StandardClause).where(StandardClause.standard_id == s.id)), key=lambda c: clause_sort_key(c.clause))
    return s, csv_text([["Clause", "Title", "Summary"], *[[c.clause, c.title, c.summary] for c in entries]])


# ----------------------------------------------------------------------------- clauses


def _clause_key(key: str) -> str:
    k = key.strip()
    if not k:
        return ""
    norm = normalise_clause(k)
    if norm is None:
        raise Invalid(f"{k!r} is not a clause: write it as Cl. 26.5.1.1, Table 19, Fig. 4, Annex D or Annex D-1.2.")
    return norm


def standard_detail(db: Session, user: User, standard_id: uuid.UUID) -> StandardDetail:
    s = get_standard(db, user.org_id, standard_id)
    out = standard_out(db, [s])[0]
    entries = {c.clause: c for c in db.scalars(select(StandardClause).where(StandardClause.standard_id == s.id))}
    noted = dict(db.execute(select(StandardNote.clause, func.count()).where(StandardNote.standard_id == s.id)
                            .group_by(StandardNote.clause)).all())
    marked = set(db.scalars(select(StandardBookmark.clause).where(StandardBookmark.user_id == user.id, StandardBookmark.standard_id == s.id)))
    cited = CITED.get(key_of(s), {})
    amended: dict[str, list[str]] = {}
    for a in s.amendments:
        for c in a.get("clauses", []):
            amended.setdefault(c, []).append(a["no"])
    keys = (set(entries) | set(cited) | set(noted) | set(amended) | marked) - {""}
    rows = []
    for k in sorted(keys, key=clause_sort_key):
        e = entries.get(k)
        rows.append(ClauseRow(clause=k, title=e.title if e else "", has_summary=bool(e and e.summary), elements=list(cited.get(k, ((), ()))[0]),
                              note_count=noted.get(k, 0), amended_by=amended.get(k, []), bookmarked=k in marked))
    return StandardDetail(**out.model_dump(), clauses=rows, bookmarked="" in marked)


@lru_cache(maxsize=8192)
def _citations(ref: str) -> tuple[Citation, ...]:
    return tuple(parse_ref(ref) or ())


def _clause_phrase(clause: str) -> tuple[str, ...]:
    """Fragments every reference to the clause holds in this order ("Cl. 26.2.3.1, 26.2.1" cites Cl. 26.2.1 without its "Cl.";
    "Annex D-1.2, D-1.7" cites Annex D-1.7)."""
    kind, _, rest = clause.partition(" ")
    if kind == "Cl.":
        return (rest,)
    if kind == "Annex" and "-" in rest:
        letter, num = rest.split("-", 1)
        return ("Annex", letter, num)
    return (kind.rstrip("."), rest)


def _sheet_refs(node: Any, out: list[tuple[str, str]]) -> None:
    """(reference, title) of every step, check and flag in a calculation sheet."""
    if isinstance(node, dict):
        ref = node.get("ref")
        if isinstance(ref, str) and ref:
            out.append((ref, str(node.get("title") or node.get("message") or "")))
        for v in node.values():
            if isinstance(v, (dict, list)):
                _sheet_refs(v, out)
    elif isinstance(node, list):
        for v in node:
            _sheet_refs(v, out)


def designs_citing(db: Session, viewer: User, s: Standard, clause: str) -> tuple[list[DesignCitation], int, int]:
    """The designs (of the projects the user may open) whose last saved calculation cites the clause (or the standard), by project and name; the number of
    designs that may, and the number read (the most recently saved). Read from the sheets through the structural service; a design
    saved by an earlier engine cites what that engine cited."""
    phrases = [(key_of(s),)] + ([_clause_phrase(clause)] if clause else [])
    found, total = structural.designs_mentioning(db, viewer, phrases, MAX_DESIGNS_SCANNED)
    projects: dict[uuid.UUID, Any] = {}
    out = []

    def cites(c: Citation) -> bool:
        return c.designation == s.designation and c.year == s.year and (not clause or c.clause == clause)

    for d in found:
        refs: list[tuple[str, str]] = []
        _sheet_refs(d.result.get("sheet", {}), refs)
        details: list[str] = []
        titles: list[str] = []
        hit = False
        for ref, title in refs:
            mine = [c for c in _citations(ref) if cites(c)]
            if not mine:
                continue
            hit = True
            details += [c.detail for c in mine if c.detail and c.detail not in details]
            if title and title not in titles:
                titles.append(title)
        if hit:
            if d.project_id not in projects:
                projects[d.project_id] = get_project(db, viewer, d.project_id)
            p = projects[d.project_id]
            out.append(DesignCitation(design_id=d.id, name=d.name, element_type=d.element_type, element_title=element_title(d.element_type),
                                      project_id=p.id, project_code=p.code, project_name=p.name, status=d.status,
                                      review_status=d.review_status, details=details, titles=titles[:6]))
    out.sort(key=lambda g: (g.project_code, g.name))
    return out, total, len(found)


def _bookmark_out(b: StandardBookmark, s: Standard, clause_title: str = "") -> BookmarkOut:
    return BookmarkOut(id=b.id, standard_id=s.id, standard=key_of(s), standard_title=s.title, clause=b.clause, clause_title=clause_title,
                       note=b.note, created_at=b.created_at)


def _note_out(n: StandardNote, user: User) -> NoteOut:
    return NoteOut.model_validate(n).model_copy(update={"mine": n.author_id == user.id})


def clause_detail(db: Session, user: User, standard_id: uuid.UUID, key: str) -> ClauseDetail:
    s = get_standard(db, user.org_id, standard_id)
    clause = _clause_key(key)
    entry = db.scalars(select(StandardClause).where(StandardClause.standard_id == s.id, StandardClause.clause == clause)).first()
    elements, uses = CITED.get(key_of(s), {}).get(clause, ((), ()))
    notes = db.scalars(select(StandardNote).where(StandardNote.standard_id == s.id, StandardNote.clause == clause)
                       .order_by(StandardNote.created_at))
    mark = db.scalars(select(StandardBookmark).where(StandardBookmark.user_id == user.id, StandardBookmark.standard_id == s.id,
                                                     StandardBookmark.clause == clause)).first()
    designs, total, scanned = designs_citing(db, user, s, clause)
    return ClauseDetail(
        standard=StandardRef(id=s.id, key=key_of(s), title=s.title, status=s.status, superseded_by=s.superseded_by),
        clause=clause, title=entry.title if entry else "", summary=entry.summary if entry else "",
        updated_by_name=entry.updated_by_name if entry else "", updated_at=entry.updated_at if entry else None,
        cited_by=[CitedBy(element_type=e, element_title=element_title(e)) for e in elements], uses=list(uses),
        amended_by=[AmendmentOut(**a) for a in s.amendments if clause and clause in a.get("clauses", [])],
        notes=[_note_out(n, user) for n in notes], bookmark=_bookmark_out(mark, s, entry.title if entry else "") if mark else None,
        designs=designs, designs_total=total, designs_scanned=scanned,
    )


def save_clause(db: Session, actor: User, standard_id: uuid.UUID, key: str, data: ClauseIn) -> None:
    """The organisation's title and summary of a clause; both empty removes its entry."""
    s = get_standard(db, actor.org_id, standard_id)
    clause = _clause_key(key)
    if not clause:
        raise Invalid("Name a clause: the standard's own fields are edited with the standard.")
    entry = db.scalars(select(StandardClause).where(StandardClause.standard_id == s.id, StandardClause.clause == clause)).first()
    title, summary = data.title.strip(), data.summary.strip()
    if not (title or summary):
        if entry is not None:
            db.delete(entry)
            audit(db, actor, "standard.clause_removed", "standard", s.id, f"Entry for {key_of(s)} {clause} removed")
        return
    if entry is None:
        db.add(StandardClause(standard_id=s.id, clause=clause, title=title, summary=summary, updated_by_name=actor.full_name))
    else:
        entry.title, entry.summary, entry.updated_by_name = title, summary, actor.full_name
    audit(db, actor, "standard.clause_saved", "standard", s.id, f"Entry for {key_of(s)} {clause} saved")


# ----------------------------------------------------------------------------- notes


def _get_note(db: Session, org_id: uuid.UUID, note_id: uuid.UUID) -> StandardNote:
    n = db.get(StandardNote, note_id)
    if n is None:
        raise NotFound("Note not found.")
    s = db.get(Standard, n.standard_id)
    if s is None or s.org_id != org_id:
        raise NotFound("Note not found.")
    return n


def add_note(db: Session, actor: User, standard_id: uuid.UUID, data: NoteIn) -> NoteOut:
    s = get_standard(db, actor.org_id, standard_id)
    n = StandardNote(standard_id=s.id, clause=data.clause, body=data.body.strip(), author_id=actor.id, author_name=actor.full_name)
    db.add(n)
    db.flush()
    audit(db, actor, "standard.note_added", "standard", s.id, f"Note on {key_of(s)} {data.clause or '(the standard)'} added")
    return _note_out(n, actor)


def update_note(db: Session, actor: User, note_id: uuid.UUID, data: NoteUpdate) -> NoteOut:
    n = _get_note(db, actor.org_id, note_id)
    if n.author_id != actor.id:
        raise Forbidden("Only its author can edit a note.")
    n.body = data.body.strip()
    db.flush()
    return _note_out(n, actor)


def delete_note(db: Session, actor: User, note_id: uuid.UUID) -> None:
    n = _get_note(db, actor.org_id, note_id)
    if n.author_id != actor.id and not has_permission(actor.role, P.STANDARDS_MANAGE):
        raise Forbidden("Only its author, or one who keeps the register, can delete a note.")
    s = db.get(Standard, n.standard_id)
    audit(db, actor, "standard.note_deleted", "standard", n.standard_id,
          f"Note by {n.author_name} on {key_of(s) if s else 'a standard'} {n.clause or '(the standard)'} deleted")
    db.delete(n)


# ----------------------------------------------------------------------------- bookmarks


def list_bookmarks(db: Session, user: User) -> list[BookmarkOut]:
    rows = db.execute(select(StandardBookmark, Standard).join(Standard, Standard.id == StandardBookmark.standard_id)
                      .where(StandardBookmark.user_id == user.id, Standard.org_id == user.org_id)).all()
    titles = {(c.standard_id, c.clause): c.title for c in db.scalars(
        select(StandardClause).where(StandardClause.standard_id.in_({s.id for _, s in rows})))} if rows else {}
    out = [_bookmark_out(b, s, titles.get((s.id, b.clause), "")) for b, s in rows]
    return sorted(out, key=lambda b: (_natural(b.standard), clause_sort_key(b.clause) if b.clause else (-1, ())))


def put_bookmark(db: Session, user: User, standard_id: uuid.UUID, key: str, note: str) -> BookmarkOut:
    s = get_standard(db, user.org_id, standard_id)
    clause = _clause_key(key)
    b = db.scalars(select(StandardBookmark).where(StandardBookmark.user_id == user.id, StandardBookmark.standard_id == s.id,
                                                  StandardBookmark.clause == clause)).first()
    if b is None:
        b = StandardBookmark(user_id=user.id, standard_id=s.id, clause=clause, note=note.strip())
        db.add(b)
    else:
        b.note = note.strip()
    db.flush()
    entry = db.scalars(select(StandardClause.title).where(StandardClause.standard_id == s.id, StandardClause.clause == clause)).first()
    return _bookmark_out(b, s, entry or "")


def delete_bookmark(db: Session, user: User, standard_id: uuid.UUID, key: str) -> None:
    s = get_standard(db, user.org_id, standard_id)
    clause = _clause_key(key)
    b = db.scalars(select(StandardBookmark).where(StandardBookmark.user_id == user.id, StandardBookmark.standard_id == s.id,
                                                  StandardBookmark.clause == clause)).first()
    if b is not None:
        db.delete(b)


# ----------------------------------------------------------------------------- search and resolve


def _snippet(text: str, words: list[str], width: int = 160) -> str:
    flat = " ".join(text.split())
    low = flat.lower()
    at = min((low.find(w) for w in words if low.find(w) >= 0), default=0)
    start = max(0, at - width // 3)
    piece = flat[start:start + width]
    return ("..." if start else "") + piece + ("..." if start + width < len(flat) else "")


def search(db: Session, org_id: uuid.UUID, q: str) -> SearchResult:
    """Standards, clause entries, notes and the engines' uses of clauses matching every word of the query; a clause written out
    ("Cl. 26.5.1.1", "26.5.1.1", "Table 19") first, in every standard of the register that has it."""
    words = [w for w in q.lower().split() if w][:8]
    if not words:
        return SearchResult(hits=[], total=0)
    register = list_standards(db, org_id)
    by_id = {s.id: s for s in register}
    hits: list[SearchHit] = []
    seen: set[tuple[uuid.UUID, str, str]] = set()

    def add(s: Standard, clause: str, title: str, snippet: str, found_in: str) -> None:
        if (s.id, clause, found_in) not in seen:
            seen.add((s.id, clause, found_in))
            hits.append(SearchHit(standard_id=s.id, standard=key_of(s), clause=clause, title=title, snippet=snippet, found_in=found_in))

    entries = {(c.standard_id, c.clause): c for c in db.scalars(select(StandardClause).join(Standard).where(Standard.org_id == org_id))}
    # a clause written out, alone or after its standard
    exact = parse_ref(q.strip())
    wanted: list[tuple[str | None, str]] = []
    if exact:
        wanted = [(c.standard, c.clause) for c in exact if c.clause]
    elif normalise_clause(q):
        wanted = [(None, normalise_clause(q) or "")]
    for std, clause in wanted:
        for s in register:
            if std is not None and std.lower() not in (key_of(s).lower(), s.designation.lower()):
                continue
            e = entries.get((s.id, clause))
            if e or clause in CITED.get(key_of(s), {}) or std is not None:
                add(s, clause, e.title if e else "", (e.summary[:160] if e else ""), "clause")
    for s in register:
        text = " ".join([key_of(s), s.title, s.committee, s.notes, s.used_for, STATUS_LABELS.get(s.status, "")])
        if all(w in text.lower() for w in words):
            add(s, "", s.title, _snippet(text, words), "standard")
    stmt = select(StandardClause).join(Standard).where(Standard.org_id == org_id)
    for w in words:
        like = f"%{like_escape(w)}%"
        stmt = stmt.where(or_(func.lower(StandardClause.clause).like(like, escape="\\"), func.lower(StandardClause.title).like(like, escape="\\"),
                              func.lower(StandardClause.summary).like(like, escape="\\")))
    for c in db.scalars(stmt.limit(MAX_HITS)):
        add(by_id[c.standard_id], c.clause, c.title, _snippet(f"{c.title} {c.summary}", words), "clause")
    nstmt = select(StandardNote).join(Standard).where(Standard.org_id == org_id)
    for w in words:
        like = f"%{like_escape(w)}%"
        nstmt = nstmt.where(or_(func.lower(StandardNote.body).like(like, escape="\\"), func.lower(StandardNote.clause).like(like, escape="\\")))
    for n in db.scalars(nstmt.order_by(StandardNote.created_at.desc()).limit(MAX_HITS)):
        e = entries.get((n.standard_id, n.clause))
        add(by_id[n.standard_id], n.clause, e.title if e else "", f"{n.author_name}: {_snippet(n.body, words)}", "note")
    for s in register:
        for clause, (els, uses) in CITED.get(key_of(s), {}).items():
            text = " ".join([clause, *uses, *(element_title(e) for e in els)])
            if clause and all(w in text.lower() for w in words):
                e = entries.get((s.id, clause))
                add(s, clause, e.title if e else "", _snippet(" | ".join(uses) or ", ".join(element_title(x) for x in els), words), "engines")
    return SearchResult(hits=hits[:MAX_HITS], total=len(hits))


def resolve(db: Session, org_id: uuid.UUID, ref: str) -> ResolveResult:
    """The clauses a reference cites, each with the edition in the register (if it has it)."""
    out = []
    built = {(b.designation.lower(), b.year) for b in BUILT_IN}
    for c in parse_ref(ref) or []:
        s = find_standard(db, org_id, c.designation, c.year)
        title = ""
        if s is not None and c.clause:
            title = db.scalars(select(StandardClause.title).where(StandardClause.standard_id == s.id, StandardClause.clause == c.clause)).first() or ""
        out.append(ResolvedCitation(standard=c.standard, clause=c.clause, detail=c.detail, standard_id=s.id if s else None, title=title,
                                    built_in=(c.designation.lower(), c.year) in built))
    return ResolveResult(ref=ref, citations=out)
