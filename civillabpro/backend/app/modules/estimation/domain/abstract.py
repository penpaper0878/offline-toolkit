"""The abstract of cost of an estimate: each item's amount, the sub-total, the additions on it, and the total.

An item's amount is its quantity times its rate, to the paisa. The additions (a cost index over the schedule's base year,
contingencies, work-charged establishment, and so on) are percentages of the sub-total, each worked to the paisa; the total
is rounded to the whole rupee (interpretation 113).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.modules.estimation.domain.money import dec, r0, r2


def amount(quantity: Decimal | float, rate: Decimal | float) -> Decimal:
    return r2(dec(quantity) * dec(rate))


@dataclass(frozen=True)
class Addition:
    label: str
    pct: float


@dataclass(frozen=True)
class Abstract:
    subtotal: Decimal
    additions: list[tuple[str, float, Decimal]]
    total: Decimal
    rounded: Decimal


def abstract(amounts: list[Decimal], additions: list[Addition]) -> Abstract:
    subtotal = sum(amounts, Decimal(0))
    adds = [(a.label, a.pct, r2(subtotal * dec(a.pct) / 100)) for a in additions]
    total = subtotal + sum((x for _, _, x in adds), Decimal(0))
    return Abstract(subtotal, adds, total, r0(total))


# a member's quantities (as its result reports them), and the units an item may take them in; a design may also report lines of
# its own (D104), each with its description and unit
DESIGN_QUANTITIES: dict[str, tuple[str, str]] = {
    "concrete_m3": ("Concrete", "m3"),
    "formwork_m2": ("Formwork", "m2"),
    "steel_kg": ("Reinforcement steel", "kg"),
    # a footing's earthwork (interpretation 121); excavation and backfill only when its founding depth is given
    "pcc_m3": ("Levelling course", "m3"),
    "excavation_m3": ("Excavation", "m3"),
    "backfill_m3": ("Backfill", "m3"),
}
UNIT_FACTORS: dict[tuple[str, str], Decimal] = {
    ("m3", "m3"): Decimal(1), ("m2", "m2"): Decimal(1), ("kg", "kg"): Decimal(1),
    ("kg", "t"): Decimal("0.001"), ("kg", "q"): Decimal("0.01"),
    ("m", "m"): Decimal(1), ("no", "no"): Decimal(1),  # a design's lines by length (pipes laid) or by number (manholes, covers)
}
# the units a design's own lines may be in: those an item can take them in
LINE_UNITS = ("m3", "m2", "kg", "m", "no")
# the spellings schedules of rates use, to the units above
UNIT_NAMES: dict[str, str] = {
    "m3": "m3", "cum": "m3", "cumt": "m3", "cubm": "m3", "m³": "m3", "cubicmetre": "m3", "cubicmeter": "m3",
    "m2": "m2", "sqm": "m2", "sqmt": "m2", "m²": "m2", "squaremetre": "m2", "squaremeter": "m2",
    "kg": "kg", "kgs": "kg", "kilogram": "kg",
    "t": "t", "mt": "t", "tonne": "t", "tonnes": "t", "ton": "t", "tons": "t",
    "q": "q", "qtl": "q", "quintal": "q", "quintals": "q",
    # units of basic rates (labour, carriage, materials by count, length or volume of liquid), compared but never converted
    "m": "m", "rm": "m", "rmt": "m", "metre": "m", "meter": "m", "runningmetre": "m", "runningmeter": "m",
    "no": "no", "nos": "no", "number": "no", "numbers": "no", "each": "no",
    "day": "day", "days": "day",
    "hour": "hour", "hours": "hour", "hr": "hour", "hrs": "hour",
    "l": "l", "litre": "l", "litres": "l", "liter": "l", "liters": "l", "ltr": "l",
}


# a unit as an estimate shows it: a count as schedules of rates write it
SHOWN_UNITS = {"no": "Nos"}


def shown_unit(unit: str) -> str:
    return SHOWN_UNITS.get(unit, unit)


def lower_first(text: str) -> str:
    """A description read on within a sentence: "Pipes of 200 mm" as "pipes of 200 mm"; a name in capitals ("RCC pipes") is kept."""
    return text[:1].lower() + text[1:] if text[1:2].islower() else text


def canonical_unit(unit: str) -> str:
    """A unit as the factors know it: lower case, without spaces, dots or hyphens ('cu. m', 'Cum', 'm3' all to m3)."""
    key = "".join(ch for ch in unit.strip().lower() if ch not in " .-_")
    return UNIT_NAMES.get(key, key)


def unit_factor(design_unit: str, item_unit: str) -> Decimal | None:
    """The factor from a design's unit to an item's, or None where they do not convert."""
    return UNIT_FACTORS.get((canonical_unit(design_unit), canonical_unit(item_unit)))


def design_lines(q: dict[str, Any]) -> list[dict[str, Any]]:
    """The lines of its own a design's quantities report (D104), as they are kept: each with a key, a description, a unit an item
    can take and a number; anything else is passed over."""
    out = []
    for ln in q.get("lines") or []:
        if (isinstance(ln, dict) and isinstance(ln.get("key"), str) and isinstance(ln.get("label"), str) and ln.get("unit") in LINE_UNITS
                and isinstance(ln.get("value"), int | float) and not isinstance(ln.get("value"), bool)):
            out.append(ln)
    return out


def design_quantity(q: dict[str, Any], key: str) -> tuple[str, str, float] | None:
    """What a design's quantities report under a key, its description, unit and number: a member's fixed quantity, or one of the
    design's own lines; None where it reports none."""
    if key in DESIGN_QUANTITIES:
        v = q.get(key)
        if isinstance(v, int | float) and not isinstance(v, bool):
            return DESIGN_QUANTITIES[key][0], DESIGN_QUANTITIES[key][1], float(v)
        return None
    ln = next((ln for ln in design_lines(q) if ln["key"] == key), None)
    return None if ln is None else (ln["label"], ln["unit"], float(ln["value"]))
