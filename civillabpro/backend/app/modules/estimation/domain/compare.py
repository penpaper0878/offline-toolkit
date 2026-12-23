"""Comparative statement of two revisions of an estimate (EST-008, interpretation 122; EST-012, interpretation 215).

Items are matched by their identifier in the estimate's document, which an item keeps from revision to revision. Each item's
amount in each revision is as that revision worked it out; the comparison only subtracts. An item's excess is the rise in its
amount, its saving the fall. Quantities and rates are compared where the units agree (by their common spellings); an item whose
unit changed shows both without a difference. Additions are matched by label. Money in exact decimals, as the abstract.

Each revision records the reasons for its own deviations from the revision before it, by item. A line of the statement that
deviates carries the reasons the revisions after the earlier one, up to the later, gave for that item, each named by its
revision when the statement spans more than one.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from app.modules.estimation.domain.abstract import canonical_unit
from app.modules.estimation.domain.money import TWO

ZERO = Decimal(0)


@dataclass(frozen=True)
class RevItem:
    """An item as one revision has it."""

    item_id: str
    no: str
    description: str
    unit: str
    quantity: Decimal
    rate: Decimal
    amount: Decimal


@dataclass(frozen=True)
class RevFigures:
    """One revision's items and abstract, as it worked them out."""

    items: list[RevItem]
    additions: list[tuple[str, float, Decimal]]  # label, percentage, amount
    subtotal: Decimal
    total: Decimal
    rounded: Decimal


def _excess(change: Decimal) -> Decimal:
    return change if change > 0 else ZERO


def _saving(change: Decimal) -> Decimal:
    return -change if change < 0 else ZERO


@dataclass(frozen=True)
class CompareLine:
    item_id: str
    a: RevItem | None
    b: RevItem | None

    @property
    def kind(self) -> str:
        if self.a is None:
            return "added"
        if self.b is None:
            return "omitted"
        same = (self.a.description.strip() == self.b.description.strip() and self.a.unit.strip() == self.b.unit.strip()
                and self.a.quantity == self.b.quantity and self.a.rate == self.b.rate and self.a.amount == self.b.amount)
        return "unchanged" if same else "changed"

    @property
    def same_unit(self) -> bool:
        return self.a is not None and self.b is not None and canonical_unit(self.a.unit) == canonical_unit(self.b.unit)

    @property
    def quantity_change(self) -> Decimal | None:
        return self.b.quantity - self.a.quantity if self.same_unit and self.a and self.b else None

    @property
    def rate_change(self) -> Decimal | None:
        return self.b.rate - self.a.rate if self.same_unit and self.a and self.b else None

    @property
    def change(self) -> Decimal:
        return (self.b.amount if self.b else ZERO) - (self.a.amount if self.a else ZERO)

    @property
    def excess(self) -> Decimal:
        return _excess(self.change)

    @property
    def saving(self) -> Decimal:
        return _saving(self.change)


@dataclass(frozen=True)
class AbstractLine:
    label: str
    a: Decimal | None
    b: Decimal | None
    pct_a: float | None = None
    pct_b: float | None = None

    @property
    def change(self) -> Decimal:
        return (self.b or ZERO) - (self.a or ZERO)

    @property
    def excess(self) -> Decimal:
        return _excess(self.change)

    @property
    def saving(self) -> Decimal:
        return _saving(self.change)


@dataclass(frozen=True)
class Comparison:
    lines: list[CompareLine]
    abstract: list[AbstractLine]  # sub-total, each addition, total, figure carried
    rounded_a: Decimal
    rounded_b: Decimal
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def excess(self) -> Decimal:
        """The items' excesses together."""
        return sum((ln.excess for ln in self.lines), ZERO)

    @property
    def saving(self) -> Decimal:
        return sum((ln.saving for ln in self.lines), ZERO)

    @property
    def change(self) -> Decimal:
        """The change of the figure carried (rounded to the rupee)."""
        return self.rounded_b - self.rounded_a

    @property
    def change_pct(self) -> Decimal | None:
        """The change of the figure carried as a percentage of the earlier one, to 0.01; none from nothing."""
        if self.rounded_a == 0:
            return None
        return (self.change * 100 / self.rounded_a).quantize(TWO, rounding=ROUND_HALF_UP)


def _key(label: str) -> str:
    return " ".join(label.lower().split())


def compare(a: RevFigures, b: RevFigures) -> Comparison:
    """The comparative statement of revision a (the earlier) and revision b: b's items in b's order, then those a had and b omits,
    in a's order; the abstract's lines, additions matched by label (the n-th of a label with the n-th), b's order first."""
    in_a = {it.item_id: it for it in a.items}
    in_b = {it.item_id for it in b.items}
    lines = [CompareLine(it.item_id, in_a.get(it.item_id), it) for it in b.items]
    lines += [CompareLine(it.item_id, it, None) for it in a.items if it.item_id not in in_b]

    def keyed(adds: list[tuple[str, float, Decimal]]) -> list[tuple[tuple[str, int], tuple[str, float, Decimal]]]:
        seen: dict[str, int] = {}
        out = []
        for ad in adds:
            k = _key(ad[0])
            seen[k] = seen.get(k, 0) + 1
            out.append(((k, seen[k]), ad))
        return out

    ka, kb = keyed(a.additions), keyed(b.additions)
    a_by = dict(ka)
    b_keys = {k for k, _ in kb}
    adds = [AbstractLine(ad[0], a_by[k][2] if k in a_by else None, ad[2], a_by[k][1] if k in a_by else None, ad[1]) for k, ad in kb]
    adds += [AbstractLine(ad[0], ad[2], None, ad[1], None) for k, ad in ka if k not in b_keys]
    rows = [AbstractLine("Sub-total", a.subtotal, b.subtotal), *adds, AbstractLine("Total", a.total, b.total),
            AbstractLine("Say (rounded to the rupee)", a.rounded, b.rounded)]
    counts = {k: sum(1 for ln in lines if ln.kind == k) for k in ("added", "omitted", "changed", "unchanged")}
    return Comparison(lines, rows, a.rounded, b.rounded, counts)


def reasons_for(lines: list[CompareLine], lo: int, hi: int, given: dict[int, dict[str, str]]) -> dict[str, str]:
    """The reason shown against each line that deviates between revisions lo and hi (lo < hi): the reasons recorded against the
    item by each revision lo + 1 to hi that ``given`` holds (a revision's reasons for its deviations from the one before), in
    order. Over one revision the reason alone; over more, each after its revision, "R2: ...; R3: ...". A line that does not
    deviate, or whose item no revision gave a reason for, has none."""
    out: dict[str, str] = {}
    for ln in lines:
        if ln.kind == "unchanged":
            continue
        said = [(r, given[r][ln.item_id].strip()) for r in range(lo + 1, hi + 1) if r in given and given[r].get(ln.item_id, "").strip()]
        if not said:
            continue
        out[ln.item_id] = said[0][1] if hi == lo + 1 else "; ".join(f"R{r}: {text}" for r, text in said)
    return out
