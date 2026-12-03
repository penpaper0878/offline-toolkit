"""Running account and final bills from the measurement book.

A bill pays the work measured and checked up to its date. For each item, the quantity up to date is the sum of the entries
billed so far, this bill's included; the amount up to date is that quantity at the item's rate, to the paisa. What earlier
bills paid is taken from the last bill passed, as it was passed, so a later change of rate is settled in the bill that
follows it rather than rewriting a bill already paid. On the value of the work up to date the contract's tender premium is
added (a negative premium for a tender below the estimate); this bill is the total up to date less the total of the last bill
passed. Deductions (security deposit, taxes deducted at source, cess) are percentages of this bill, each to the paisa, and the
net payable is rounded to the rupee (interpretation 119).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.modules.estimation.domain.abstract import amount
from app.modules.estimation.domain.money import dec, r0, r2

ZERO = Decimal(0)


@dataclass(frozen=True)
class BillItem:
    """One item as the bill sees it: the quantity up to date, its rate, and what the last bill passed recorded for it."""

    item_id: str
    qty_upto: Decimal
    rate: Decimal | float
    qty_prev: Decimal = ZERO
    amount_prev: Decimal = ZERO


@dataclass(frozen=True)
class BillLine:
    item_id: str
    qty_upto: Decimal
    qty_prev: Decimal
    qty_this: Decimal
    rate: Decimal
    amount_upto: Decimal
    amount_prev: Decimal
    amount_this: Decimal


@dataclass(frozen=True)
class Bill:
    lines: list[BillLine]
    value_upto: Decimal  # the work up to date at the rates
    premium_pct: Decimal
    premium_upto: Decimal
    total_upto: Decimal  # value + premium
    total_prev: Decimal  # the last bill passed
    this_bill: Decimal  # total up to date - total of the last bill
    deductions: list[tuple[str, Decimal, Decimal]]  # label, percentage, amount
    deducted: Decimal
    net: Decimal  # this bill - deductions
    net_rounded: Decimal  # to the rupee


def make_bill(items: list[BillItem], premium_pct: float, total_prev: Decimal | float, deductions: list[tuple[str, float]]) -> Bill:
    lines = []
    for it in items:
        upto = amount(it.qty_upto, it.rate)
        lines.append(BillLine(it.item_id, dec(it.qty_upto), dec(it.qty_prev), dec(it.qty_upto) - dec(it.qty_prev), dec(it.rate), upto,
                              dec(it.amount_prev), upto - dec(it.amount_prev)))
    value = sum((ln.amount_upto for ln in lines), ZERO)
    pct = dec(premium_pct)
    premium = r2(value * pct / 100)
    total = value + premium
    prev = dec(total_prev)
    this = total - prev
    deds = [(label, dec(p), r2(this * dec(p) / 100)) for label, p in deductions]
    deducted = sum((d for _, _, d in deds), ZERO)
    net = this - deducted
    return Bill(lines, value, pct, premium, total, prev, this, deds, deducted, net, r0(net))
