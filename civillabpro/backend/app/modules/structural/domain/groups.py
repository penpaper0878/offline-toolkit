"""Design groups (STR-028): one design used for several members of the same size and reinforcement.

Every element takes two more inputs that its engine never sees: the number of members the design is for, and their marks if wanted
(grid positions such as A1, B3). The engine designs one member; `apply` then writes the schedule and the quantities for all of them:

* the bar schedule keeps the number of each bar in one member and adds the number of members and the total number of the bar; its
  lengths, masses, summary by diameter and total mass are for all the members;
* the quantities that add up (concrete, formwork, reinforcement, levelling course, excavation, backfill) are for all the members,
  one member's kept beside them; the reinforcement is the schedule's total mass, as for one member. The steel per volume of concrete
  is a ratio and the length is the member's own, the same for any number of members;
* a key result gives the number of members; the steel and concrete among the key results are the group's, one member's beside
  them, and the calculation sheet says the calculation is for each member.

The calculation, its checks and the drawing stay one member's. The result is stored with the totals, so the estimate, the comparison
of revisions and the exports read them without knowing about groups.

Pure Python: no framework imports.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, ValidationInfo, field_validator

GROUP_FIELDS = ("members", "member_marks")
MAX_MEMBERS = 500
MAX_MARK = 20
ADDITIVE = ("concrete_m3", "formwork_m2", "steel_kg", "pcc_m3", "excavation_m3", "backfill_m3")
_LISTED = 12  # marks named in the sheet's note before "and n more"
TOTALS = {"Steel": "steel_kg", "Concrete": "concrete_m3"}  # key results that are quantities, by label: the group's total in place

# Fields every element shares. "quiet_default": a value left out reads as the default, and the report prints the field only away from it.
_EXTRA = {"group": "Member", "quiet_default": True}


def _marks(text: str | None) -> list[str]:
    return [m.strip() for m in (text or "").split(",") if m.strip()]


class GroupInput(BaseModel):
    """How many members the design is for, and their marks."""

    members: int = Field(1, ge=1, le=MAX_MEMBERS, title="Number of members",
                         description="Members of this size and reinforcement: the schedule and quantities are for all of them.",
                         json_schema_extra={**_EXTRA, "unit": "Nos"})
    member_marks: str | None = Field(None, max_length=2000, title="Marks of the members",
                                     description="One for each member, separated by commas, such as grid positions A1, A2, B1.",
                                     json_schema_extra={**_EXTRA, "unit": "", "blank": "none"})

    @field_validator("member_marks")
    @classmethod
    def _one_mark_each(cls, value: str | None, info: ValidationInfo) -> str | None:
        marks = _marks(value)
        if not marks:
            return None
        long = next((m for m in marks if len(m) > MAX_MARK), None)
        if long is not None:
            raise ValueError(f"Mark {long[:MAX_MARK]}... is longer than {MAX_MARK} characters.")
        seen: set[str] = set()
        for m in marks:
            if m.casefold() in seen:
                raise ValueError(f"Mark {m} is given twice.")
            seen.add(m.casefold())
        n = info.data.get("members")
        if n is not None and len(marks) != n:
            raise ValueError(f"{len(marks)} marks for {n} members: give one mark for each member, or none.")
        return ", ".join(marks)

    def marks(self) -> list[str]:
        return _marks(self.member_marks)


def split(inputs: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """The inputs as (the engine's, the group's)."""
    return ({k: v for k, v in inputs.items() if k not in GROUP_FIELDS}, {k: v for k, v in inputs.items() if k in GROUP_FIELDS})


def schema_properties() -> dict[str, Any]:
    """The group fields' schema properties, for the element's input schema."""
    return GroupInput.model_json_schema()["properties"]  # type: ignore[no-any-return]


def _named(marks: list[str]) -> str:
    if len(marks) <= _LISTED:
        return ", ".join(marks)
    return f"{', '.join(marks[:_LISTED - 2])} and {len(marks) - _LISTED + 2} more"


def apply(result: dict[str, Any], group: GroupInput) -> dict[str, Any]:
    """The engine's result for one member, with the schedule and quantities for the group (a new dict; the argument is unchanged)."""
    n, marks = group.members, group.marks()
    if n == 1 and not marks:
        return result
    out = dict(result)
    bbs = result.get("bbs")
    if bbs:
        out["bbs"] = _schedule(bbs, n, marks)
    q = result.get("quantities")
    if q:
        out["quantities"] = _quantities(q, n, bbs, out.get("bbs"))
    if n >= 2:
        out["key_results"] = _key_results(result.get("key_results") or [], n, out.get("quantities") or {})
        sheet = result.get("sheet") or {}
        which = f" ({_named(marks)})" if marks else ""
        note = {"level": "info", "ref": "",
                "message": f"The design is for {n} members{which}: the calculation is for each of them, the bar schedule and the quantities "
                           "for all of them."}
        out["sheet"] = {**sheet, "flags": [*(sheet.get("flags") or []), note]}
    return out


def _key_results(keys: list[dict[str, Any]], n: int, q: dict[str, Any]) -> list[dict[str, Any]]:
    """The number of members first; the steel and the concrete for the group, each followed by one member's."""
    out = [{"label": "Members", "sym": "", "value": n, "unit": "Nos", "dp": 0}]
    for k in keys:
        key = TOTALS.get(k["label"])
        if key and isinstance(q.get(key), int | float) and isinstance(k.get("value"), int | float):
            out += [{**k, "value": q[key]}, {**k, "label": f"{k['label']}, one member"}]
        else:
            out.append(k)
    return out


def _schedule(bbs: dict[str, Any], n: int, marks: list[str]) -> dict[str, Any]:
    """Each bar's number in one member kept, its total number, length and mass for all members; the summary and total likewise."""
    items = [{**it, "total_count": it["count"] * n, "total_length_m": round(it["total_length_m"] * n, 3), "weight_kg": round(it["weight_kg"] * n, 2)}
             for it in bbs["items"]]
    summary = [{**row, "length_m": round(row["length_m"] * n, 2), "weight_kg": round(row["weight_kg"] * n, 2)} for row in bbs["summary"]]
    notes = list(bbs.get("notes") or [])
    if n >= 2:
        notes.insert(0, f"For {n} members: the number of each bar is for one member; the total number, the lengths and the masses are "
                        f"for all {n}.")
    return {**bbs, "members": n, "member_marks": marks, "items": items, "summary": summary, "notes": notes,
            "total_weight_kg": round(sum(it["weight_kg"] for it in items), 2), "member_weight_kg": bbs["total_weight_kg"]}


def _quantities(q: dict[str, Any], n: int, bbs: dict[str, Any] | None, total_bbs: dict[str, Any] | None) -> dict[str, Any]:
    one = {k: q[k] for k in ADDITIVE if isinstance(q.get(k), int | float) and not isinstance(q.get(k), bool)}
    out = {**q, **{k: round(v * n, 3) for k, v in one.items()}, "members": n, "per_member": one}
    # The reinforcement is the schedule's mass, as the engine gives it for one member, so the two agree for the group.
    if bbs and total_bbs and "steel_kg" in one and one["steel_kg"] == round(bbs["total_weight_kg"], 1):
        out["steel_kg"] = round(total_bbs["total_weight_kg"], 1)
    if n >= 2:
        out["basis"] = [f"For {n} members: each quantity is for all of them, the reinforcement from the bar schedule; the member's length "
                        "and the steel per volume of concrete are one member's.", *(q.get("basis") or [])]
    return out
