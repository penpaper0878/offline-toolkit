#!/usr/bin/env python3
"""Independent hand check of the estimation arithmetic (measurements, analysis of rates, abstract of cost).

By exact fractions and a rounding of their own (half up, to the paisa), against the engine's decimals:

  * measurements: the product of the count and the dimensions given, each line to 0.01, deductions subtracted;
  * analysis of rates: the lines' amounts to the paisa, water on their cost, overheads and profit on the cost with water, the rate
    per unit of output to the paisa;
  * abstract: each amount to the paisa, the additions on the sub-total, the total rounded to the rupee;
  * bills: a chain of running account bills, each item's amount up to date to the paisa, the tender premium on the value
    (below the estimate negative, half away from zero), this bill as the total up to date less the last bill's, deductions
    on this bill to the paisa and the net to the rupee; a change of rate between bills;
  * comparative statement of two revisions: items matched by identifier (kept, added, omitted, changed), each item's excess or
    saving as the rise or fall of its amount, quantity and rate differences only where the units are one, additions matched
    by label, and the change of the figure carried as a percentage of the earlier, to 0.01, half away from zero;
  * the reasons against each deviation (EST-012): over chains of three to six revisions, each giving reasons for some of its
    items (deviating or not, some blank) and some not kept, every pair compared; the hand finds each line's deviation from the
    two revisions' own figures and gathers the reasons the revisions between gave, in order (engine: from the comparison's
    lines).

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
from app.modules.estimation.domain.compare import RevFigures, RevItem, compare, reasons_for  # noqa: E402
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


def exact(x: F) -> Decimal:
    """A fraction of whole paise (or finer) as the exact decimal the engine takes."""
    return Decimal(x.numerator) / Decimal(x.denominator)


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
    # comparative statements of two revisions: each side's amounts and abstract worked by the hand, the differences by the hand
    same_unit = {"cum": "m3", "m3": "m3", "sqm": "m2", "m2": "m2", "kg": "kg", "t": "t", "nos": "no"}
    labels = ["Contingencies", "Work-charged establishment", "Cost index", "GST", "Labour cess"]
    for case in range(40):
        ids = [f"i{k}" for k in range(rng.randint(1, 12))]
        a_ids = [i for i in ids if rng.random() < 0.8] or ids[:1]
        b_ids = [i for i in ids if (i in a_ids and rng.random() < 0.85) or (i not in a_ids)]
        rng.shuffle(b_ids)
        base = {i: (rng.choice(list(same_unit)), round(rng.uniform(0.01, 400), 3), round(rng.uniform(1, 15000), 2)) for i in ids}

        def side(chosen: list[str], later: bool, base: dict[str, tuple[str, float, float]]) -> tuple[RevFigures, dict[str, tuple[str, F, F, F]], F, list[tuple[str, F, F]], F]:
            items, hand = [], {}
            for k, i in enumerate(chosen):
                unit, q, r = base[i]
                if later and rng.random() < 0.5:  # a revision changes the quantity, the rate, or the unit (a tonne for a kg, say)
                    q = round(q * rng.uniform(0.5, 1.6), 3) if rng.random() < 0.6 else q
                    r = round(r * rng.uniform(0.8, 1.3), 2) if rng.random() < 0.5 else r
                    unit = rng.choice(list(same_unit)) if rng.random() < 0.15 else unit
                amt = half_up(f(q) * f(r))
                hand[i] = (unit, f(q), f(r), amt)
                items.append(RevItem(i, str(k + 1), f"Item {i}", unit, Decimal(repr(q)), Decimal(repr(r)), exact(amt)))
            sub = sum((h[3] for h in hand.values()), F(0))
            adds = [(lb, rng.choice([1.0, 2.0, 3.0, 5.0, 18.0])) for lb in rng.sample(labels, rng.randint(0, 3))]
            hand_adds = [(lb, f(p), half_up(sub * f(p) / 100)) for lb, p in adds]
            total = sub + sum((x[2] for x in hand_adds), F(0))
            fig = RevFigures(items, [(lb.upper() if later and rng.random() < 0.3 else lb, float(p), exact(v)) for lb, p, v in hand_adds],
                             exact(sub), exact(total), exact(half_up(total, 0)))
            return fig, hand, sub, hand_adds, half_up(total, 0)

        fa, ha, sub_a, adds_a, ra = side(a_ids, False, base)
        fb, hb, sub_b, adds_b, rb = side(b_ids, True, base)
        c = compare(fa, fb)
        order = b_ids + [i for i in a_ids if i not in hb]
        if [ln.item_id for ln in c.lines] != order:
            bad.append(f"compare {case}: order {[ln.item_id for ln in c.lines]} hand {order}")
            continue
        tag = f"compare {case}"
        exc_sum = sav_sum = F(0)
        for ln in c.lines:
            x, y = ha.get(ln.item_id), hb.get(ln.item_id)
            change = (y[3] if y else F(0)) - (x[3] if x else F(0))
            exc, sav = (change, F(0)) if change > 0 else (F(0), -change)
            exc_sum, sav_sum = exc_sum + exc, sav_sum + sav
            kind = "added" if x is None else "omitted" if y is None else "unchanged" if x == y else "changed"
            if ln.kind != kind:
                bad.append(f"{tag} {ln.item_id}: kind {ln.kind} hand {kind}")
            same(f"{tag} {ln.item_id} excess", ln.excess, exc)
            same(f"{tag} {ln.item_id} saving", ln.saving, sav)
            one_unit = x is not None and y is not None and same_unit[x[0]] == same_unit[y[0]]
            if one_unit:
                same(f"{tag} {ln.item_id} quantity change", ln.quantity_change, y[1] - x[1])
                same(f"{tag} {ln.item_id} rate change", ln.rate_change, y[2] - x[2])
            elif ln.quantity_change is not None or ln.rate_change is not None:
                bad.append(f"{tag} {ln.item_id}: a difference across units or sides")
        same(f"{tag} items' excess", c.excess, exc_sum)
        same(f"{tag} items' saving", c.saving, sav_sum)
        same(f"{tag} excess less saving is the change of the sub-total", c.excess - c.saving, sub_b - sub_a)
        by_a = {lb.lower(): v for lb, _p, v in adds_a}
        by_b = {lb.lower(): v for lb, _p, v in adds_b}
        for row in c.abstract[1:-2]:
            k = row.label.lower()
            if (row.a is None) != (k not in by_a) or (row.b is None) != (k not in by_b):
                bad.append(f"{tag}: addition {row.label} matched wrongly")
                continue
            same(f"{tag} {row.label} change", row.change, by_b.get(k, F(0)) - by_a.get(k, F(0)))
        if len(c.abstract) - 3 != len(set(by_a) | set(by_b)):
            bad.append(f"{tag}: {len(c.abstract) - 3} additions, hand {len(set(by_a) | set(by_b))}")
        same(f"{tag} change carried", c.change, rb - ra)
        if ra:
            same(f"{tag} change percent", c.change_pct, half_away((rb - ra) * 100 / ra))
        elif c.change_pct is not None:
            bad.append(f"{tag}: a percentage of a change from nothing")
    # by hand (tests/api/test_estimate_history.py): items' excess 21,415.04, saving 820.82; Rs 96,927 to Rs 120,434, 24.25 percent
    wa = RevFigures([RevItem("a", "1", "", "cum", Decimal("5.83"), Decimal("7240"), Decimal("42209.20")),
                     RevItem("b", "2", "", "kg", Decimal("527.9"), Decimal("96.75"), Decimal("51074.33")),
                     RevItem("c", "3", "", "sqm", Decimal("18.04"), Decimal("45.5"), Decimal("820.82"))],
                    [("Contingencies", 3.0, Decimal("2823.13"))], Decimal("94104.35"), Decimal("96927.48"), Decimal("96927"))
    wb = RevFigures([RevItem("a", "1", "", "cum", Decimal("7.29"), Decimal("7240"), Decimal("52779.60")),
                     RevItem("b", "2", "", "kg", Decimal("527.9"), Decimal("98.35"), Decimal("51918.97")),
                     RevItem("d", "3", "", "m3", Decimal("40"), Decimal("250"), Decimal("10000.00"))],
                    [("Contingencies", 3.0, Decimal("3440.96")), ("Work-charged establishment", 2.0, Decimal("2293.97"))],
                    Decimal("114698.57"), Decimal("120433.50"), Decimal("120434"))
    wc = compare(wa, wb)
    same("worked comparison excess", wc.excess, F("21415.04"))
    same("worked comparison saving", wc.saving, F("820.82"))
    same("worked comparison change", wc.change, F(23507))
    same("worked comparison percent", wc.change_pct, F("24.25"))
    # exactly half a hundredth of a percent: a rupee on 800 is 0.125 percent, half up (and a fall, half away from zero)
    for later, want in ((801, "0.13"), (799, "-0.13"), (803, "0.38")):
        one = compare(RevFigures([RevItem("a", "1", "", "no", Decimal(1), Decimal(800), Decimal(800))], [], Decimal(800), Decimal(800), Decimal(800)),
                      RevFigures([RevItem("a", "1", "", "no", Decimal(1), Decimal(later), Decimal(later))], [], Decimal(later), Decimal(later),
                                 Decimal(later)))
        same(f"percent of {later} on 800", one.change_pct, F(want))
    # the reasons against each deviation (EST-012, interpretation 215): chains of revisions, every pair compared
    n_reasons = 0
    words = ["A fifth footing.", "Rate of the new schedule.", "Site instruction 4.", "Owner's change.", "  ", "Deeper strata."]
    for chain in range(30):
        ids = [f"i{k}" for k in range(rng.randint(1, 8))]
        revs: list[dict[str, tuple[str, str, str, str]]] = []  # each revision's items: description, unit, quantity, rate (as text)
        for r in range(rng.randint(3, 6)):
            prev = revs[-1] if revs else {}
            items = {}
            for i in ids:
                if (i in prev and rng.random() < 0.85) or (i not in prev and rng.random() < 0.5):
                    d, u, q, rt = prev.get(i, (f"Item {i}", rng.choice(["cum", "kg", "sqm"]), str(rng.randint(1, 90)), str(rng.randint(10, 900))))
                    if r and rng.random() < 0.35:
                        q = str(int(q) + rng.choice([-1, 1, 5]))
                    if r and rng.random() < 0.15:
                        rt = str(int(rt) + 7)
                    items[i] = (d, u, q, rt)
            revs.append(items)
        figs = []
        for items in revs:
            its = [RevItem(i, str(k + 1), d, u, Decimal(q), Decimal(rt), Decimal(q) * Decimal(rt)) for k, (i, (d, u, q, rt)) in enumerate(items.items())]
            tot = sum((it.amount for it in its), Decimal(0))
            figs.append(RevFigures(its, [], tot, tot, tot))
        given = {r: {i: rng.choice(words) for i in ids if rng.random() < 0.6} for r in range(1, len(revs)) if rng.random() < 0.85}
        for lo in range(len(revs)):
            for hi in range(lo + 1, len(revs)):
                c = compare(figs[lo], figs[hi])
                got = reasons_for(c.lines, lo, hi, given)
                want = {}
                for i in set(revs[lo]) | set(revs[hi]):
                    x, y = revs[lo].get(i), revs[hi].get(i)
                    if x is not None and y is not None and x == y:
                        continue  # no deviation, no reason shown
                    said = [(r, given[r][i].strip()) for r in range(lo + 1, hi + 1) if r in given and i in given[r] and given[r][i].strip()]
                    if said:
                        want[i] = said[0][1] if hi - lo == 1 else "; ".join(f"R{r}: {t}" for r, t in said)
                n_reasons += 1
                n += 1
                if got != want:
                    bad.append(f"reasons chain {chain} R{lo}-R{hi}: engine {got} hand {want}")
    # by hand (tests/api/test_estimate_history.py): R1's reasons for a and c, R2's for d; R0 against R2 names each by its revision
    ln = compare(RevFigures([RevItem("a", "1", "", "cum", Decimal(1), Decimal(1), Decimal(1))], [], Decimal(1), Decimal(1), Decimal(1)),
                 RevFigures([RevItem("a", "1", "", "cum", Decimal(2), Decimal(1), Decimal(2))], [], Decimal(2), Decimal(2), Decimal(2))).lines
    for lo, hi, want in ((0, 1, {"a": "A fifth footing."}), (0, 2, {"a": "R1: A fifth footing.; R2: Deeper."}), (1, 2, {"a": "Deeper."})):
        n += 1
        if reasons_for(ln, lo, hi, {1: {"a": "A fifth footing."}, 2: {"a": " Deeper. "}}) != want:
            bad.append(f"worked reasons R{lo}-R{hi}")
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n} values of measurements, analyses of rates, abstracts, progress, bills and comparisons of revisions agree with the "
          f"independent hand check, {n_reasons} of them the reasons shown against deviations over 30 chains of revisions.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
