"""Two revisions of a design compared side by side (STR-027).

Each side is the revision as its engine worked it then: nothing is re-run, so two revisions worked by different engine versions are
compared as issued, and the comparison says so. Four parts:

* **Inputs** that differ, in the element's own order and words (the calculation report's), a field compared where it shows for
  either revision. A field shown for one revision only reads "not used" for the other. A field every element shares (the members a
  design is for) reads as its default where a revision saved before it lacks it, and the report prints it only away from that.
* **Results**: the outcome, the checks met, the highest utilisation and each key result, by its label.
* **Checks**, matched by their identifier (the n-th of an identifier with the n-th): each check's verdict and utilisation in both,
  marked changed, added or removed. A utilisation is changed when it differs as printed, to two decimals; a check without one is
  changed when its demand or capacity differs as printed.
* **Quantities** and **steel by diameter**, with the change from the first revision to the second.

Pure Python: no framework imports.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Literal

STATUS = {"ok": "All checks OK", "not_ok": "Checks not met", "stopped": "Stopped"}
NOT_USED = "not used"

QUANTITIES = (  # key, label, unit, decimals
    ("concrete_m3", "Concrete", "m3", 3),
    ("formwork_m2", "Formwork", "m2", 2),
    ("steel_kg", "Reinforcement", "kg", 1),
    ("steel_kg_per_m3", "Steel per volume of concrete", "kg/m3", 1),
    ("pcc_m3", "Levelling course", "m3", 3),
    ("excavation_m3", "Excavation", "m3", 3),
    ("backfill_m3", "Backfill", "m3", 3),
)


def fmt(value: Any, dp: int = 2) -> str:
    """A value as the reports print it: thousands separated, to `dp` decimals; Yes or No; a dash for nothing."""
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, int | float):
        return f"{value:,.{dp}f}" if dp > 0 else f"{value:,.0f}"
    return str(value)


def plain(value: Any, year: bool = False) -> str:
    """An input as entered: a decimal to three places without trailing zeros, a whole number as it is; a year without a separator."""
    if year and isinstance(value, int | float) and not isinstance(value, bool):
        return f"{value:.0f}"
    return fmt(value, 3).rstrip("0").rstrip(".") if isinstance(value, float) else fmt(value, 0)


def shows(prop: dict[str, Any], inputs: dict[str, Any]) -> bool:
    """Whether a field shows for these inputs (its `show_if`: each named field equal to the value, or one of the list)."""
    show_if = prop.get("show_if") or {}
    return not any((inputs.get(k) not in v) if isinstance(v, list) else inputs.get(k) != v for k, v in show_if.items())


@dataclass(frozen=True)
class InputRow:
    key: str
    group: str
    title: str
    lines: list[str]
    unit: str


def input_value(prop: dict[str, Any], inputs: dict[str, Any], key: str) -> Any:
    """The field's value; a quiet field (one every element shares) left out reads as its default."""
    return inputs.get(key, prop.get("default")) if prop.get("quiet_default") else inputs.get(key)


def input_rows(schema: dict[str, Any], inputs: dict[str, Any]) -> list[InputRow]:
    """The inputs as the report prints them, in the schema's order, hidden fields, quiet fields at their default and fields kept for
    another use (``report`` false: a network's map, for its EPANET file) left out. A table of records is a line per row, each value
    with its column's title and unit; an empty value reads "-", with the field's description where it has one."""
    rows = []
    for key, prop in schema.get("properties", {}).items():
        if prop.get("report") is False:
            continue
        v = input_value(prop, inputs, key)
        if shows(prop, inputs) and not (prop.get("quiet_default") and v == prop.get("default")):
            rows.append(_row(key, prop, v))
    return rows


def _text(col: dict[str, Any]) -> bool:
    """Whether a column holds text (a node's ID, say), blank or not."""
    return col.get("type") == "string" or any(o.get("type") == "string" for o in col.get("anyOf", []))


def _cell(col: dict[str, Any], value: Any) -> str:
    """A cell of a table as entered: a choice by its label, a blank by what it means (its placeholder), a number with its unit; a
    number in a column of text (a node of a network entered under engine 1.0.0, which numbered them) as its digits."""
    if value is None or value == "":
        return str(col.get("blank") or "-")
    if _text(col) and isinstance(value, int | float) and not isinstance(value, bool):
        return str(int(value)) if float(value).is_integer() else str(value)
    label = (col.get("labels") or {}).get(str(value))
    if label is not None:
        return str(label)
    return plain(value, bool(col.get("year"))) + (f" {col['unit']}" if col.get("unit") else "")


def _row(key: str, prop: dict[str, Any], value: Any) -> InputRow:
    group, title = prop.get("group", "Input"), prop.get("title", key)
    if isinstance(value, list):
        cols = (prop.get("items") or {}).get("properties", {})
        lines = [f"{i}. " + ", ".join(f"{c.get('title', k).lower()} {i if c.get('row_label') and row.get(k) in (None, '') else _cell(c, row.get(k))}"
                                      for k, c in cols.items()) for i, row in enumerate(value, 1)]  # a row's label left blank: its number
        return InputRow(key, group, title, lines or ["none"], "")
    shown = "-" if value is None else (prop.get("labels") or {}).get(str(value), plain(value, bool(prop.get("year"))))
    if value is None and prop.get("quiet_default") and prop.get("blank"):
        shown = prop["blank"]
    elif value is None and prop.get("description"):
        shown = f"- ({prop['description']})"
    return InputRow(key, group, title, [shown], prop.get("unit", ""))


@dataclass(frozen=True)
class Revision:
    """One revision as recorded: its number, the engine that worked it, its inputs and its result."""

    revision: int
    engine_version: str
    inputs: dict[str, Any]
    result: dict[str, Any]


@dataclass(frozen=True)
class InputChange:
    key: str
    group: str
    title: str
    unit: str
    a: list[str]
    b: list[str]


@dataclass(frozen=True)
class ResultRow:
    label: str
    unit: str
    a: str
    b: str
    changed: bool


@dataclass(frozen=True)
class CheckSide:
    ok: bool
    util: float | None
    lhs: float
    rhs: float
    shown: str  # "0.65", or the demand and capacity where there is no utilisation


@dataclass(frozen=True)
class CheckRow:
    id: str
    ref: str
    title: str
    unit: str
    state: Literal["changed", "added", "removed", "same"]
    a: CheckSide | None
    b: CheckSide | None


@dataclass(frozen=True)
class AmountRow:
    label: str
    unit: str
    a: float | None
    b: float | None
    change: float | None  # b - a, where both have it
    dp: int


@dataclass
class Comparison:
    rev_a: int
    rev_b: int
    engine_a: str
    engine_b: str
    inputs: list[InputChange]
    results: list[ResultRow]
    checks: list[CheckRow]
    quantities: list[AmountRow]
    steel: list[AmountRow]
    counts: dict[str, int] = field(default_factory=dict)


def _same(x: Any, y: Any) -> bool:
    return json.dumps(x, sort_keys=True) == json.dumps(y, sort_keys=True)


def compare_inputs(schema: dict[str, Any], a: dict[str, Any], b: dict[str, Any]) -> list[InputChange]:
    """The fields whose values differ, in the schema's order; a field the schema no longer has is left out, as the report leaves it.
    A value whose printed lines agree although it differs (a fourth decimal, or a table edited to the same print) reads "edited"."""
    out = []
    for key, prop in schema.get("properties", {}).items():
        on_a, on_b = shows(prop, a), shows(prop, b)
        va, vb = input_value(prop, a, key), input_value(prop, b, key)
        if not (on_a or on_b) or (on_a and on_b and _same(va, vb)):
            continue
        ra, rb = _row(key, prop, va), _row(key, prop, vb)
        la, lb = (ra.lines if on_a else [NOT_USED]), (rb.lines if on_b else [NOT_USED])
        if la == lb:
            if on_a and on_b:
                lb = [*lb[:-1], f"{lb[-1]}, edited"]
            else:
                continue
        out.append(InputChange(key, ra.group, ra.title, ra.unit if on_a else rb.unit, la, lb))
    return out


def compare_results(a: dict[str, Any], b: dict[str, Any]) -> list[ResultRow]:
    """The outcome, the checks met, the highest utilisation, then each key result by its label (b's order, then a's alone)."""

    def row(label: str, unit: str, x: str, y: str) -> ResultRow:
        return ResultRow(label, unit, x, y, x != y)

    def util(r: dict[str, Any]) -> str:
        u = r.get("max_utilisation")
        return "-" if u is None else f"{u:.2f}"

    rows = [
        row("Result", "", STATUS.get(a.get("status", ""), "-"), STATUS.get(b.get("status", ""), "-")),
        row("Checks met", "", f"{a.get('checks_passed', 0)} of {a.get('checks_total', 0)}", f"{b.get('checks_passed', 0)} of {b.get('checks_total', 0)}"),
        row("Highest utilisation", "", util(a), util(b)),
    ]
    ka = {k["label"]: k for k in a.get("key_results") or []}
    kb = {k["label"]: k for k in b.get("key_results") or []}
    for label in [*kb, *(x for x in ka if x not in kb)]:
        x, y = ka.get(label), kb.get(label)
        unit = (y or x or {}).get("unit", "")
        rows.append(row(label, unit, fmt(x["value"], x.get("dp", 2)) if x else "-", fmt(y["value"], y.get("dp", 2)) if y else "-"))
    return rows


def _checks(result: dict[str, Any]) -> list[tuple[tuple[str, int], dict[str, Any]]]:
    """The sheet's checks in order, each keyed by its identifier and which occurrence of it this is."""
    seen: dict[str, int] = {}
    out = []
    for section in (result.get("sheet") or {}).get("sections", []):
        for it in section.get("items", []):
            if it.get("kind") == "check":
                seen[it["id"]] = seen.get(it["id"], 0) + 1
                out.append(((it["id"], seen[it["id"]]), it))
    return out


def _side(it: dict[str, Any]) -> CheckSide:
    dp = it.get("dp", 2)
    shown = f"{it['util']:.2f}" if it.get("util") is not None else f"{fmt(it['lhs'], dp)} {'<=' if it['op'] == '<=' else '>='} {fmt(it['rhs'], dp)}"
    return CheckSide(bool(it["ok"]), it.get("util"), it["lhs"], it["rhs"], shown)


def compare_checks(a: dict[str, Any], b: dict[str, Any]) -> list[CheckRow]:
    """Every check of either revision: b's in b's order, then those only a has, in a's order."""
    ca, cb = _checks(a), _checks(b)
    in_a = dict(ca)
    in_b = {k for k, _ in cb}
    rows = []
    for k, it in cb:
        y = _side(it)
        if k not in in_a:
            rows.append(CheckRow(k[0], it["ref"], it["title"], it.get("unit", ""), "added", None, y))
            continue
        x = _side(in_a[k])
        rows.append(CheckRow(k[0], it["ref"], it["title"], it.get("unit", ""), "same" if (x.ok, x.shown) == (y.ok, y.shown) else "changed", x, y))
    rows += [CheckRow(k[0], it["ref"], it["title"], it.get("unit", ""), "removed", _side(it), None) for k, it in ca if k not in in_b]
    return rows


def _amount(label: str, unit: str, x: float | None, y: float | None, dp: int) -> AmountRow:
    change = None if x is None or y is None else round(y - x, dp)
    return AmountRow(label, unit, x, y, change, dp)


LINE_DP = {"m3": 3, "m2": 2, "kg": 1, "m": 2, "no": 0}  # the decimals a design's own line is shown to, by its unit
LINE_UNIT_SHOWN = {"no": "Nos"}  # a count is kept as "no", the estimate's name for it, and shown as schedules write it


def line_unit(unit: str) -> str:
    """A design's line's unit as the reports show it."""
    return LINE_UNIT_SHOWN.get(unit, unit)


def _lines(q: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {ln["key"]: ln for ln in q.get("lines") or [] if isinstance(ln, dict) and isinstance(ln.get("key"), str)}


def compare_quantities(a: dict[str, Any], b: dict[str, Any]) -> list[AmountRow]:
    """The quantities either revision has, with the change; none where neither stopped short of them. A design's own lines (D104)
    follow, matched by their keys: the later revision's in its order, then any only the earlier had."""
    qa, qb = a.get("quantities") or {}, b.get("quantities") or {}
    rows = [_amount(label, unit, qa.get(key), qb.get(key), dp) for key, label, unit, dp in QUANTITIES
            if qa.get(key) is not None or qb.get(key) is not None]
    la, lb = _lines(qa), _lines(qb)
    for key in list(lb) + [k for k in la if k not in lb]:
        ln = lb.get(key) or la[key]
        x, y = la.get(key, {}).get("value"), lb.get(key, {}).get("value")
        rows.append(_amount(ln.get("label", key), line_unit(ln.get("unit", "")), x, y, LINE_DP.get(ln.get("unit", ""), 3)))
    return rows


def steel_by_diameter(result: dict[str, Any]) -> dict[int, float]:
    """The bar schedule's mass for each diameter, in kg."""
    out: dict[int, float] = {}
    for it in (result.get("bbs") or {}).get("items", []):
        out[int(it["dia"])] = out.get(int(it["dia"]), 0.0) + float(it["weight_kg"])
    return out


def compare_steel(a: dict[str, Any], b: dict[str, Any]) -> list[AmountRow]:
    """The schedule's steel by diameter in both, then the total; a diameter one revision does not use reads nought there."""
    sa, sb = steel_by_diameter(a), steel_by_diameter(b)
    if not sa and not sb:
        return []
    rows = [_amount(f"T{d}", "kg", round(sa.get(d, 0.0), 2), round(sb.get(d, 0.0), 2), 2) for d in sorted(set(sa) | set(sb))]
    ta = (a.get("bbs") or {}).get("total_weight_kg")
    tb = (b.get("bbs") or {}).get("total_weight_kg")
    rows.append(_amount("Total", "kg", ta, tb, 2))
    return rows


def compare(schema: dict[str, Any], a: Revision, b: Revision) -> Comparison:
    """Revision a (usually the earlier) against revision b."""
    checks = compare_checks(a.result, b.result)
    inputs = compare_inputs(schema, a.inputs, b.inputs)
    counts = {state: sum(1 for c in checks if c.state == state) for state in ("changed", "added", "removed", "same")}
    counts["inputs"] = len(inputs)
    counts["worse"] = sum(1 for c in checks if c.state == "changed" and c.a and c.b
                          and ((c.a.ok and not c.b.ok) or (c.a.util is not None and c.b.util is not None and c.b.util > c.a.util)))
    return Comparison(a.revision, b.revision, a.engine_version, b.engine_version, inputs, compare_results(a.result, b.result), checks,
                      compare_quantities(a.result, b.result), compare_steel(a.result, b.result), counts)
