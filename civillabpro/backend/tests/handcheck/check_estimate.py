#!/usr/bin/env python3
"""Independent hand check of the estimation arithmetic (measurements, analysis of rates, abstract of cost).

By exact fractions and a rounding of their own (half up, to the paisa), against the engine's decimals:

  * measurements: the product of the count and the dimensions given, each line to 0.01, deductions subtracted;
  * analysis of rates: the lines' amounts to the paisa, water on their cost, overheads and profit on the cost with water, the rate
    per unit of output to the paisa;
  * abstract: each amount to the paisa, the additions on the sub-total, the total rounded to the rupee;
  * bills: a chain of running account bills, each item's amount up to date to the paisa, the tender premium on the value
    (below the estimate negative, half away from zero), this bill as the total up to date less the last bill's, deductions
    on this bill to the paisa and the net to the rupee; a change of rate between bills.

The figures of the worked examples are illustrative, not taken from any published schedule.

Run:  python tests/handcheck/check_estimate.py
"""

from __future__ import annotations

import pathlib
import random
import sys
from decimal import Decimal
from fractions import Fraction as F

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from app.modules.estimation.domain.abstract import Addition, abstract, amount  # noqa: E402
from app.modules.estimation.domain.billing import BillItem, make_bill  # noqa: E402
from app.modules.estimation.domain.measure import MeasureLine, item_quantity, line_quantity  # noqa: E402
from app.modules.estimation.domain.progress import item_progress  # noqa: E402
from app.modules.estimation.domain.rates import AnalysisLine, analyse  # noqa: E402


def half_up(x: F, places: int = 2) -> F:
    q = F(10) ** places
    n = x * q
    whole = n.numerator // n.denominator  # floor
    frac = n - whole
    if frac >= F(1, 2):
        whole += 1
    return F(whole) / q


def half_away(x: F, places: int = 2) -> F:
    """Half up by size: a negative amount rounds as its positive would, with the sign put back."""
    return half_up(x, places) if x >= 0 else -half_up(-x, places)


def f(x: float) -> F:
    return F(repr(x))


# a rate analysis of 1 m3 of reinforced concrete work, constituents and rates illustrative
LINES = [
    ("material", "Stone aggregate 20 mm", "m3", 0.67, 1860.0), ("material", "Stone aggregate 10 mm", "m3", 0.22, 1910.0),
    ("material", "Coarse sand", "m3", 0.445, 2150.0), ("material", "Cement", "t", 0.384, 7100.0),
    ("labour", "Mason", "day", 0.17, 941.0), ("labour", "Beldar", "day", 2.0, 707.0), ("labour", "Bhisti", "day", 0.7, 765.0),
    ("plant", "Concrete mixer with hopper", "day", 0.07, 1350.0), ("plant", "Vibrator", "day", 0.07, 520.0),
    ("sundries", "Sundries", "LS", 1.0, 112.5),
]


def hand_analysis(lines: list[tuple[str, str, str, float, float]], out: float, water: float, op: float) -> dict[str, F]:
    amounts = [half_up(f(q) * f(r)) for _, _, _, q, r in lines]
    cost = sum(amounts, F(0))
    w = half_up(cost * f(water) / 100)
    o = half_up((cost + w) * f(op) / 100)
    return {"cost": cost, "water": w, "op": o, "total": cost + w + o, "rate": half_up((cost + w + o) / f(out))}


def main() -> int:
    bad: list[str] = []
    n = 0

    def same(name: str, engine: object, hand: F) -> None:
        nonlocal n
        n += 1
        if F(str(engine)) != hand:
            bad.append(f"{name}: engine {engine} hand {float(hand)}")

    # analysis of rates: the worked example and random ones
    cases = [(LINES, 1.0, 1.0, 15.0), (LINES, 2.5, 1.0, 15.0), (LINES[:4], 1.0, 0.0, 10.0)]
    rng = random.Random(456)
    for _ in range(60):
        k = rng.randint(1, 8)
        lines = [(rng.choice(["material", "labour", "plant", "sundries"]), f"line {i}", "u", round(rng.uniform(0.01, 50), 3), round(rng.uniform(1, 9000), 2))
                 for i in range(k)]
        cases.append((lines, round(rng.uniform(0.1, 20), 2), rng.choice([0.0, 1.0, 1.5]), rng.choice([10.0, 15.0, 17.5])))
    for i, (lines, out, w, op) in enumerate(cases):
        e = analyse([AnalysisLine(k, d, u, q, r) for k, d, u, q, r in lines], out, w, op)  # type: ignore[arg-type]
        h = hand_analysis(lines, out, w, op)
        for key, val in (("cost", e.cost), ("water", e.water), ("op", e.overheads_profit), ("total", e.total), ("rate", e.rate)):
            same(f"analysis {i} {key}", val, h[key])
    base = analyse([AnalysisLine(k, d, u, q, r) for k, d, u, q, r in LINES], 1.0)  # type: ignore[arg-type]
    # by hand, line by line: 1246.20 + 420.20 + 956.75 + 2726.40 + 159.97 + 1414.00 + 535.50 + 94.50 + 36.40 + 112.50 = 7702.42;
    # water 1 % = 77.02; overheads and profit 15 % of 7779.44 = 1166.92; rate 8946.36
    same("worked example cost", base.cost, F("7702.42"))
    same("worked example water (1 %)", base.water, F("77.02"))
    same("worked example overheads and profit (15 % of 7779.44)", base.overheads_profit, F("1166.92"))
    same("worked example rate", base.rate, F("8946.36"))

    # measurements
    rng = random.Random(1200)
    for i in range(200):
        dims = [None if rng.random() < 0.3 else round(rng.uniform(0.05, 30), 2) for _ in range(3)]
        nos = rng.choice([1, 2, 3, 4, 6, 12, 0.5])
        deduct = rng.random() < 0.2
        ln = MeasureLine("", nos, *dims, deduct)  # type: ignore[arg-type]
        prod = f(float(nos))
        for d in dims:
            if d is not None:
                prod *= f(d)
        want = half_up(prod)
        same(f"measurement line {i}", line_quantity(ln), -want if deduct else want)
    lines = [MeasureLine("footing", 4, 2.2, 2.05, 0.45), MeasureLine("column stub", 4, 0.3, 0.45, 1.2), MeasureLine("pipe sleeve", 2, 0.5, 0.5, 0.45, True)]
    # by hand: 4 x 2.2 x 2.05 x 0.45 = 8.118 -> 8.12; 4 x 0.3 x 0.45 x 1.2 = 0.648 -> 0.65; less 2 x 0.5 x 0.5 x 0.45 = 0.225 -> 0.23; 8.54
    same("worked measurement", item_quantity(lines), F("8.54"))

    # abstract
    rng = random.Random(2024)
    for i in range(40):
        rows = [(round(rng.uniform(0.01, 500), 2), round(rng.uniform(1, 20000), 2)) for _ in range(rng.randint(1, 15))]
        adds = [Addition(f"add {k}", rng.choice([1.0, 2.0, 3.0, 12.5, 18.0])) for k in range(rng.randint(0, 3))]
        amts = [amount(q, r) for q, r in rows]
        res = abstract(amts, adds)
        hand_amts = [half_up(f(q) * f(r)) for q, r in rows]
        sub = sum(hand_amts, F(0))
        same(f"abstract {i} subtotal", res.subtotal, sub)
        tot = sub
        for (label, _pct, val), a in zip(res.additions, adds, strict=True):
            want = half_up(sub * f(a.pct) / 100)
            same(f"abstract {i} {label}", val, want)
            tot += want
        same(f"abstract {i} total", res.total, tot)
        same(f"abstract {i} rounded", res.rounded, half_up(tot, 0))

    # progress against the estimate: entries of the measurement book summed, balance, excess, values at the rate
    for i in range(60):
        est = round(rng.uniform(0, 300), 2) if i % 10 else 0.0
        entries = [(round(rng.uniform(-5, 120), 2), rng.random() < 0.6) for _ in range(rng.randint(0, 6))]
        rate = round(rng.uniform(1, 15000), 2)
        p = item_progress(est, [(line_quantity(MeasureLine("", 1.0, q)) if q >= 0 else -line_quantity(MeasureLine("", 1.0, -q)), ok)
                                for q, ok in entries], rate)
        measured = sum((f(q) for q, _ in entries), F(0))
        checked = sum((f(q) for q, ok in entries if ok), F(0))
        e = f(est)
        same(f"progress {i} measured", p.measured, measured)
        same(f"progress {i} checked", p.checked, checked)
        same(f"progress {i} balance", p.balance, e - measured if e > measured else F(0))
        same(f"progress {i} excess", p.excess, measured - e if measured > e else F(0))
        same(f"progress {i} value measured", p.value_measured, half_up(measured * f(rate)))
        same(f"progress {i} value checked", p.value_checked, half_up(checked * f(rate)))
        same(f"progress {i} value excess", p.value_excess, half_up((measured - e if measured > e else F(0)) * f(rate)))
        if e > 0:
            same(f"progress {i} percent", p.percent, half_up(measured * 100 / e, 1))
        elif p.percent is not None:
            bad.append(f"progress {i}: a percentage of an item estimated at nothing")
    # by hand: 5.83 + 9.14 = 14.97 of 10 cum; excess 4.97 x 6544.15 = 32524.4255 -> 32524.43; 149.7 percent
    w = item_progress(10.0, [(line_quantity(MeasureLine("", 1.0, 5.83)), True), (line_quantity(MeasureLine("", 1.0, 9.14)), False)], 6544.15)
    same("worked progress excess", w.value_excess, F("32524.43"))
    same("worked progress percent", w.percent, F("149.7"))
    # bills: chains of running account bills on the same items, the rates changed now and then by a revision
    for chain in range(25):
        n_items = rng.randint(1, 6)
        rates = [round(rng.uniform(5, 12000), 2) for _ in range(n_items)]
        pct = round(rng.uniform(-25, 25), 2) if chain % 5 else 0.0
        deds = [(f"D{k}", round(rng.uniform(0, 10), 2)) for k in range(rng.randint(0, 3))]
        qty = [F(0)] * n_items  # quantities up to date, as the hand keeps them
        prev_q, prev_amt, prev_total = [F(0)] * n_items, [F(0)] * n_items, F(0)
        e_prev = [(Decimal(0), Decimal(0))] * n_items
        e_total = Decimal(0)
        for k in range(rng.randint(1, 4)):
            if k and rng.random() < 0.3:
                j = rng.randrange(n_items)
                rates[j] = round(rates[j] * rng.uniform(0.9, 1.2), 2)
            for j in range(n_items):
                qty[j] += f(round(rng.uniform(-2, 80), 2)) if rng.random() < 0.7 else F(0)
            res = make_bill([BillItem(str(j), Decimal(str(float(qty[j]))), rates[j], e_prev[j][0], e_prev[j][1]) for j in range(n_items)],
                            pct, e_total, deds)
            upto = [half_away(qty[j] * f(rates[j])) for j in range(n_items)]
            value = sum(upto, F(0))
            premium = half_away(value * f(pct) / 100)
            total = value + premium
            this = total - prev_total
            ded = [half_away(this * f(p) / 100) for _, p in deds]
            net = this - sum(ded, F(0))
            tag = f"bill {chain}.{k + 1}"
            for j, ln in enumerate(res.lines):
                same(f"{tag} item {j} quantity this bill", ln.qty_this, qty[j] - prev_q[j])
                same(f"{tag} item {j} amount up to date", ln.amount_upto, upto[j])
                same(f"{tag} item {j} amount this bill", ln.amount_this, upto[j] - prev_amt[j])
            same(f"{tag} value", res.value_upto, value)
            same(f"{tag} premium", res.premium_upto, premium)
            same(f"{tag} total up to date", res.total_upto, total)
            same(f"{tag} this bill", res.this_bill, this)
            for (label, _p, amt), want in zip(res.deductions, ded, strict=True):
                same(f"{tag} {label}", amt, want)
            same(f"{tag} net", res.net, net)
            same(f"{tag} net to the rupee", res.net_rounded, half_away(net, 0))
            # what the engine passed is what the next bill starts from, as the service does
            e_prev = [(ln.qty_upto, ln.amount_upto) for ln in res.lines]
            e_total = res.total_upto
            prev_q, prev_amt, prev_total = list(qty), upto, total
    # by hand (tests/api/test_bills.py): 5.83 x 6544.15 and 2.48 x 5210.4 at 5 % above, less 5 % and 2 %: Rs 49,874; then
    # 9.14 of the first and the second at 5300: Rs 21,369
    b1 = make_bill([BillItem("a", Decimal("5.83"), 6544.15), BillItem("b", Decimal("2.48"), 5210.4)], 5.0, 0, [("SD", 5.0), ("IT", 2.0)])
    same("worked bill 1 net", b1.net_rounded, F(49874))
    b2 = make_bill([BillItem("a", Decimal("9.14"), 6544.15, Decimal("5.83"), b1.lines[0].amount_upto),
                    BillItem("b", Decimal("2.48"), 5300.0, Decimal("2.48"), b1.lines[1].amount_upto)], 5.0, b1.total_upto, [("SD", 5.0), ("IT", 2.0)])
    same("worked bill 2 this bill", b2.this_bill, F("22977.52"))
    same("worked bill 2 net", b2.net_rounded, F(21369))
    # half a rupee is paid as a rupee; a recovery of half a rupee as a rupee recovered
    same("half a rupee", make_bill([BillItem("a", Decimal("1.00"), 100.5)], 0.0, 0, []).net_rounded, F(101))
    same("half a rupee back", make_bill([BillItem("a", Decimal("-1.00"), 100.5)], 0.0, 0, []).net_rounded, F(-101))
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n} values of measurements, analyses of rates, abstracts, progress and bills agree with the independent hand check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
