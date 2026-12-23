"""Trapezoidal combined footing detailing: the bar layout, bar bending schedule, quantities, plan and sections.

The bars along fan from end to end, evenly spread across every section, the outer ones parallel to the sloping sides at the cover
square to them. The bars across are square to the axis and cut to the width at their place, c/cos(phi) short of each sloping side.
A set whose bars vary in length is scheduled at its mean length (exact for a uniform taper: the lengths are in arithmetic
progression), with the shortest and the longest (interpretation 140).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from app.engineering.drawing import DrawingModel
from app.engineering.rebar import bar_unit_weight
from app.modules.structural.domain.combined_footing_detailing import _band_positions, _ceil5, _dist_positions, distribution_counts
from app.modules.structural.domain.earthwork import basis, box, dig_of, earthwork

if TYPE_CHECKING:
    from app.modules.structural.domain.trapezoidal_footing import Fan, Plan, TrapezoidalFootingInput, Trial

BEND_LEG_DIAMETERS = 12.0  # leg of an end bend: 90 degree bend plus a straight extension (IS 2502 practice)


def width(reinf: dict[str, Any], x: float) -> float:
    return reinf["B1"] + (reinf["B2"] - reinf["B1"]) * x / reinf["L"]


def reinforcement(inp: TrapezoidalFootingInput, plan: Plan, t: Trial, cover: float) -> dict[str, Any]:
    assert t.bottom is not None and t.top is not None and t.dist is not None
    bands = []
    for i, b in enumerate(t.bands, start=1):
        g = b.bars
        assert g is not None
        bands.append({"column": i, "lo": round(b.lo, 1), "hi": round(b.hi, 1), "w": round(b.w, 1), "dia": g.dia, "count": g.n, "spacing": g.s,
                      "area": round(g.area, 1), "bent": g.bent, "label": f"{g.n}-T{g.dia} @ {g.s:.0f}"})
    segs = distribution_counts(plan.L, cover, bands, t.dist.s)
    n_dist = sum(s["count"] for s in segs)

    def fan(g: Fan) -> dict[str, Any]:
        return {"dia": g.dia, "count": g.n, "s_wide": round(g.s_wide, 1), "s_narrow": round(g.s_narrow, 1), "area": round(g.area, 1),
                "bent": g.bent, "label": g.label}

    return {
        "L": plan.L, "B1": plan.B1, "B2": plan.B2, "D": t.D, "a": plan.a, "cover": cover, "cos": plan.cos,
        "columns": [{"x": c.x, "b": c.b, "D": c.D} for c in plan.cols],
        "layer_across": max(t.bands[0].bars.dia if t.bands[0].bars else 0, t.dist.dia),
        "bottom": fan(t.bottom), "top": fan(t.top),
        "bands": bands,
        "dist": {"dia": t.dist.dia, "spacing": t.dist.s, "segments": segs, "count": n_dist, "label": f"{n_dist}-T{t.dist.dia} @ {t.dist.s:.0f}"},
    }


def fan_runs(reinf: dict[str, Any], dia: int, n: int) -> list[float]:
    """Straight lengths of n fanned bars: from the cover at the left end to the cover at the right, each bar's offset from the axis
    moving from its place at one end to its place at the other."""
    L, c, cos = reinf["L"], reinf["cover"], reinf["cos"]
    k = 2.0 * (c + dia / 2.0) / cos
    u_left, u_right = width(reinf, c) - k, width(reinf, L - c) - k
    return [math.hypot(L - 2 * c, (u_left - u_right) * (i / (n - 1) - 0.5)) for i in range(n)]


def across_runs(reinf: dict[str, Any], xs: list[float]) -> list[float]:
    """Straight lengths of bars across at the places xs: the width there less c/cos(phi) at each sloping side."""
    return [width(reinf, x) - 2.0 * reinf["cover"] / reinf["cos"] for x in xs]


def bar_schedule(inp: TrapezoidalFootingInput, reinf: dict[str, Any]) -> dict[str, Any]:
    L, c = reinf["L"], reinf["cover"]
    items: list[dict[str, Any]] = []

    def add(desc: str, dia: int, runs: list[float], bent: bool, rule: str, which: str = "up") -> None:
        if not runs:
            return
        leg = BEND_LEG_DIAMETERS * dia
        lengths = [r + 2 * leg - 4 * dia if bent else r for r in runs]
        count = len(runs)
        length = _ceil5(sum(lengths) / count)
        lo, hi = min(runs), max(runs)
        varying = hi - lo > 0.5
        dims: dict[str, float] = {"A": round(sum(runs) / count, 0)}
        if varying:
            dims |= {"A1": round(lo, 0), "A2": round(hi, 0)}
        if bent:
            dims["B"] = round(leg, 0)
        uw = bar_unit_weight(dia)
        shape = (f"bent {which} 90 deg both ends" if bent else "straight") + (", varying length" if varying else "")
        items.append({"mark": chr(ord("a") + len(items)), "description": desc, "shape": shape, "dia": dia, "count": count, "dims": dims,
                      "cutting_length_mm": length, "total_length_m": round(count * length / 1000.0, 3), "unit_weight_kg_m": round(uw, 4),
                      "weight_kg": round(count * length / 1000.0 * uw, 2),
                      "formula": rule + ("; the set's mean" if varying else "") + ("; cutting length A + 2B - 2 x 2d (two 90 deg bends)" if bent else "")})

    bot, top, bands, dist = reinf["bottom"], reinf["top"], reinf["bands"], reinf["dist"]
    fan_rule = "A = sqrt((L - 2 cover)^2 + (change of the bar's offset from the axis)^2), fanned"
    add(f"Bars along, bottom, T{bot['dia']} fanned, {bot['s_wide']:.0f} to {bot['s_narrow']:.0f} apart", bot["dia"],
        fan_runs(reinf, bot["dia"], bot["count"]), bot["bent"], fan_rule)
    add(f"Bars along, top, T{top['dia']} fanned, {top['s_wide']:.0f} to {top['s_narrow']:.0f} apart", top["dia"],
        fan_runs(reinf, top["dia"], top["count"]), top["bent"], fan_rule, "down")
    across_rule = "A = width at the bar - 2 cover / cos phi"
    for b in bands:
        add(f"Bars across, band under column {b['column']}, T{b['dia']} at {b['spacing']:.0f}", b["dia"], across_runs(reinf, _band_positions(b, L, c)),
            b["bent"], across_rule)
    add(f"Bars across, outside the bands, T{dist['dia']} at {dist['spacing']:.0f}", dist["dia"], across_runs(reinf, _dist_positions(reinf)), False,
        across_rule)
    total = round(sum(i["weight_kg"] for i in items), 2)
    by_dia: dict[int, list[dict[str, Any]]] = {}
    for i in items:
        by_dia.setdefault(i["dia"], []).append(i)
    return {
        "member": inp.mark, "members": 1, "items": items,
        "summary": [{"dia": d, "length_m": round(sum(i["total_length_m"] for i in rows), 2), "weight_kg": round(sum(i["weight_kg"] for i in rows), 2)}
                    for d, rows in sorted(by_dia.items())],
        "total_weight_kg": total, "stirrup_count": 0,
        "notes": [
            "Bars across are the lowest layer, bars along the bottom rest on them; the top bars run the full length.",
            "The bars along fan from end to end, evenly spread across each section, the outer ones parallel to the sloping sides at the cover.",
            "The bars across are square to the axis, each cut to the width at its place less cover / cos phi at each sloping side. A set of "
            "varying length is scheduled at its mean length A, from A1 to A2.",
            "Under each column the bars across are in a band of the column's length plus 0.75 d each side; elsewhere at the minimum.",
            "Chairs to hold the top bars, and the column bars or dowels (at least 0.5 percent of each column, Cl. 34.4.3), are not scheduled here.",
            "Cutting lengths to IS 2502:1963 practice, rounded up to 5 mm. Unit mass from 7850 kg/m3; no wastage.",
        ],
    }


def quantities(inp: TrapezoidalFootingInput, reinf: dict[str, Any], bbs: dict[str, Any], founding_mm: float | None = None) -> dict[str, Any]:
    """The take-off; with a founding depth (one the engine has found no shallower than the footing), its earthwork too."""
    L, B1, B2, D = reinf["L"], reinf["B1"], reinf["B2"], reinf["D"]
    b_mean = (B1 + B2) / 2.0
    concrete = L * b_mean * D * 1e-9
    side = math.hypot(L, (B1 - B2) / 2.0)
    steel = bbs["total_weight_kg"]
    cols = [(inp.column1_width_mm, inp.column1_depth_mm, D), (inp.column2_width_mm, inp.column2_depth_mm, D)]
    dig = dig_of(inp)
    m = dig.pcc_margin
    ew = earthwork([box(0, L, 0, b_mean)], [], concrete, cols, founding_mm, dig)  # the levelling course: (L + 2 m)(mean width + 2 m)
    return {
        "length_m": round(L / 1000.0, 3),
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round((B1 + B2 + 2 * side) * D * 1e-6, 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / concrete, 1) if concrete > 0 else None,
        **ew.quantities(),
        "basis": ["Reinforced concrete of the footing, a trapezoid (B_1 + B_2) L / 2 in plan; formwork to its two ends and two sloping sides.",
                  *basis(ew, founding_mm, columns="the columns", dig=dig),
                  f"The levelling course reaches {m:.0f} mm beyond each end and each sloping side, measured across: "
                  f"(L + {2 * m:.0f}) ((B_1 + B_2)/2 + {2 * m:.0f}) in plan; the excavation is taken on that rectangle."],
    }


def drawing(inp: TrapezoidalFootingInput, reinf: dict[str, Any]) -> dict[str, Any]:
    L, B1, B2, D, c, a = reinf["L"], reinf["B1"], reinf["B2"], reinf["D"], reinf["cover"], reinf["a"]
    cols, bands, bot, top, dist = reinf["columns"], reinf["bands"], reinf["bottom"], reinf["top"], reinf["dist"]
    W = max(B1, B2)
    ym = W / 2.0  # the long axis
    model = DrawingModel(f"Trapezoidal footing {inp.mark}: reinforcement details")

    def lo_edge(x: float) -> float:
        return ym - width(reinf, x) / 2.0

    def hi_edge(x: float) -> float:
        return ym + width(reinf, x) / 2.0

    side = c / reinf["cos"]

    # ------------------------------------------------------------------ plan: L along x, the axis at y = W/2
    plan = model.view("plan", "Plan", "to scale")
    th = max(L, W) / 36.0

    def fit(text: str, room: float) -> float:
        return max(min(0.8 * th, room / (0.7 * len(text))), 0.25 * th)

    plan.polyline([(0, lo_edge(0)), (L, lo_edge(L)), (L, hi_edge(L)), (0, hi_edge(0))], closed=True, layer="concrete")
    for i, col in enumerate(cols, start=1):
        plan.rect(col["x"] - col["D"] / 2, ym - col["b"] / 2, col["D"], col["b"], "support")
        label = f"C{i} {col['b']:.0f} x {col['D']:.0f}"
        plan.text(col["x"], ym + col["b"] / 2 + 0.3 * fit(label, 1.6 * col["D"]), label, fit(label, 1.6 * col["D"]), "middle")
        plan.line(col["x"], lo_edge(col["x"]) - 0.6 * th, col["x"], hi_edge(col["x"]) + 0.6 * th, "centerline")

    def bar_label(x: float, label: str) -> None:
        room = width(reinf, x) - 2 * side - 0.4 * th
        if room > 0 and fit(label, room) > 0.4 * th:
            plan.text(x - 0.15 * th, lo_edge(x) + side + 0.2 * th, label, fit(label, room), "start", vertical=True)

    for b in bands:
        for x in (b["lo"], b["hi"]):
            if 0 < x < L:
                plan.line(x, lo_edge(x), x, hi_edge(x), "centerline")
        xb = b["hi"] - 0.12 * (b["hi"] - b["lo"]) if b["column"] == 1 else b["lo"] + 0.2 * (b["hi"] - b["lo"])
        plan.line(xb, lo_edge(xb) + side, xb, hi_edge(xb) - side, "rebar")
        bar_label(xb, f"band {b['column']}: {b['label']}")
    gap0, gap1 = bands[0]["hi"], bands[1]["lo"]
    if gap1 - gap0 > 0:
        xm = (gap0 + gap1) / 2
        plan.line(xm, lo_edge(xm) + side, xm, hi_edge(xm) - side, "rebar")
        bar_label(xm, f"{dist['label']} outside the bands")
    for f, layer in ((-0.2, "rebar"), (0.2, "stirrup")):  # one fanned bar along of each layer: bottom, top
        plan.line(c, ym + f * width(reinf, c), L - c, ym + f * width(reinf, L - c), layer)  # type: ignore[arg-type]
    yb = min(lo_edge(0), lo_edge(L))
    plan.dim(0, yb, L, yb, -2.0 * th, f"L = {L:.0f}", th)
    plan.dim(0, lo_edge(0), 0, hi_edge(0), -2.2 * th, f"B1 = {B1:.0f}", th)
    plan.dim(L, lo_edge(L), L, hi_edge(L), 2.2 * th, f"B2 = {B2:.0f}", th)
    yt = max(hi_edge(0), hi_edge(L))
    plan.dim(0, yt, cols[0]["x"], yt, 1.6 * th, f"{a:.0f}", th)
    plan.dim(cols[0]["x"], yt, cols[1]["x"], yt, 1.6 * th, f"{cols[1]['x'] - cols[0]['x']:.0f}", th)
    if L - cols[1]["x"] > 1.0:
        plan.dim(cols[1]["x"], yt, L, yt, 1.6 * th, f"{L - cols[1]['x']:.0f}", th)
    plan.text(0, yb - 3.6 * th, f"Bars along, fanned end to end: bottom {bot['label']} (red), top {top['label']} (blue).", 0.7 * th, "start")
    plan.text(0, yb - 4.6 * th, f"Bars across: band 1 {bands[0]['label']}, band 2 {bands[1]['label']} (between the thin lines across), elsewhere "
                                f"{dist['label']}; each cut to the width at its place.", 0.7 * th, "start")
    plan.text(0, yb - 5.6 * th, "The left end is the property line.", 0.7 * th, "start")

    # ------------------------------------------------------------------ section along L
    sec = model.view("elevation", "Section along the footing", "to scale")
    ts = max(L / 40.0, 0.12 * D)
    dig = dig_of(inp)
    pcc, m = dig.pcc_thickness, dig.pcc_margin
    if pcc > 0:
        sec.rect(0, -pcc, L + m, pcc, "support")  # no levelling course beyond the property line
    sec.rect(0, 0, L, D, "concrete")
    stub = max(1.0 * D, 600.0)
    for col in cols:
        x0, x1 = col["x"] - col["D"] / 2, col["x"] + col["D"] / 2
        sec.polyline([(x0, D), (x0, D + stub), (x1, D + stub), (x1, D)], closed=False, layer="concrete")
        for x in (x0 + 50, x1 - 50):
            sec.polyline([(x, D + stub), (x, c + 3 * bot["dia"]), (x + (300 if x < col["x"] else -300), c + 3 * bot["dia"])], closed=False, layer="stirrup")
    sec.line(0, -pcc - 1.2 * ts, 0, D + stub, "centerline")
    sec.text(0.4 * ts, D + stub - 0.8 * ts, "property line", 0.7 * ts, "start")
    y_across = c + reinf["layer_across"] / 2
    y_bot = c + reinf["layer_across"] + bot["dia"] / 2
    y_top = D - c - top["dia"] / 2
    leg_b, leg_t = 12 * bot["dia"], 12 * top["dia"]
    if bot["bent"]:
        sec.polyline([(c, y_bot + leg_b), (c, y_bot), (L - c, y_bot), (L - c, y_bot + leg_b)], closed=False, layer="rebar")
    else:
        sec.line(c, y_bot, L - c, y_bot, "rebar")
    if top["bent"]:
        sec.polyline([(c, y_top - leg_t), (c, y_top), (L - c, y_top), (L - c, y_top - leg_t)], closed=False, layer="rebar")
    else:
        sec.line(c, y_top, L - c, y_top, "rebar")
    xs = [x for b in bands for x in _band_positions(b, L, c)] + _dist_positions(reinf)
    for x in xs[:200]:
        sec.circle(x, y_across, max(bands[0]["dia"], dist["dia"]) / 2, "rebar")
    for b in bands:
        if 0 < b["lo"]:
            sec.line(b["lo"], -pcc - 0.4 * ts, b["lo"], 0, "centerline")
        if b["hi"] < L:
            sec.line(b["hi"], -pcc - 0.4 * ts, b["hi"], 0, "centerline")
    sec.leader(0.30 * L, y_top, 0.26 * L, D + 0.5 * stub, f"top: {top['label']}", ts)
    sec.leader(0.70 * L, y_bot, 0.74 * L, -pcc - 2.6 * ts, f"bottom: {bot['label']}", ts)
    sec.dim(0, -pcc, L, -pcc, -1.4 * ts, f"{L:.0f}", ts)
    sec.dim(L, 0, L, D, 1.6 * ts, f"D = {D:.0f}", ts)
    sec.text(L / 2, -pcc - 4.2 * ts, (f"{pcc:.0f} mm levelling course; the ticks" if pcc > 0 else "The ticks") + " below mark the bands of bars across under the columns", 0.8 * ts,
             "middle")

    # ------------------------------------------------------------------ section across, under column 1 (the wider end)
    x1v = model.view("section", "Section across, under column 1", "to scale")
    col, band = cols[0], bands[0]
    Bc = width(reinf, col["x"])
    tb = max(Bc / 24.0, 0.12 * D)
    if pcc > 0:
        x1v.rect(-m, -pcc, Bc + 2 * m, pcc, "support")
    x1v.rect(0, 0, Bc, D, "concrete")
    x1v.polyline([((Bc - col["b"]) / 2, D), ((Bc - col["b"]) / 2, D + stub), ((Bc + col["b"]) / 2, D + stub), ((Bc + col["b"]) / 2, D)], closed=False,
                 layer="concrete")
    leg = 12 * band["dia"]
    if band["bent"]:
        x1v.polyline([(side, y_across + leg), (side, y_across), (Bc - side, y_across), (Bc - side, y_across + leg)], closed=False, layer="rebar")
    else:
        x1v.line(side, y_across, Bc - side, y_across, "rebar")
    for g, y in ((bot, y_bot), (top, y_top)):  # the fanned bars where they cross this section, evenly spread
        k = 2.0 * (c + g["dia"] / 2.0) / reinf["cos"]
        u = width(reinf, col["x"]) - k
        for i in range(g["count"]):
            x1v.circle(k / 2 + i * u / (g["count"] - 1), y, g["dia"] / 2, "rebar")
    x1v.leader(0.25 * Bc, y_across, 0.12 * Bc, -pcc - 2.4 * tb, f"band: {band['label']}", 0.8 * tb)
    x1v.leader(0.8 * Bc, y_top, 0.86 * Bc, D + 0.5 * stub, f"top: {top['label']}", 0.8 * tb)
    x1v.dim(0, -pcc, Bc, -pcc, -1.2 * tb, f"B = {Bc:.0f} at column 1", tb)
    x1v.dim(Bc, 0, Bc, D, 1.6 * tb, f"D = {D:.0f}", tb)

    model.notes = [
        f"Concrete M{inp.fck}; bars Fe {inp.fy}. Cover {c:.0f} mm.",
        "Bars across in the lowest layer, bars along the bottom above them; top bars along the full length.",
        "Bars along fan from end to end, evenly spread across each section. Bars across are cut to the width at their place.",
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()
