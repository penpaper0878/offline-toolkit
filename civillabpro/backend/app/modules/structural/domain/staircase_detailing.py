"""Staircase detailing: bar bending schedule, quantities, a section along the flight and one across it.

Bar lengths are measured along the faces the bars follow, level over the landings and along the slope over the flight; the shallow
cranks at the soffit's kinks are not deducted, the 90 degree bends at the ends are (2 diameters each, IS 2502 practice).
"""

from __future__ import annotations

import dataclasses
import math
from typing import TYPE_CHECKING, Any

from app.engineering.drawing import DrawingModel, View
from app.engineering.rebar import bar_unit_weight
from app.modules.structural.domain.staircase import (
    BUILT_IN_DEPTH,
    Geometry,
    crossing,
    developed,
    section_area,
    soffit,
)

if TYPE_CHECKING:
    from app.modules.structural.domain.staircase import StaircaseInput

TOP_EXTENT = 0.1  # top bars run 0.1 of the span from the face of the support (Annex D-1.6 applied as practice)
SUPPORT_DEPTH = 300.0  # drawn depth of a wall or beam below the slab


def _ceil5(x: float) -> float:
    return math.ceil(x / 5.0 - 1e-9) * 5.0


def count(length: float, cover: float, dia: float, spacing: float) -> int:
    """Bars at a spacing across a length, the first and last at the cover."""
    return int(math.floor((length - 2.0 * cover - dia) / spacing + 1e-9)) + 1


def along(length: float, spacing: float) -> int:
    """Bars at a spacing along a length, one at each end."""
    return int(math.floor(length / spacing + 1e-9)) + 1


def item(desc: str, shape: str, d: int, n: int, dims: dict[str, float], length: float, formula: str) -> dict[str, Any]:
    """A row of the schedule, its mark given by the schedule: the cutting length rounded up to 5 mm, the weight from it."""
    uw = bar_unit_weight(d)
    length = _ceil5(length)
    return {"mark": "", "description": desc, "shape": shape, "dia": d, "count": n, "dims": {k: round(v, 0) for k, v in dims.items()},
            "cutting_length_mm": length, "total_length_m": round(n * length / 1000.0, 3), "unit_weight_kg_m": round(uw, 4),
            "weight_kg": round(n * length / 1000.0 * uw, 2), "formula": formula}


def lettered(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The rows marked a, b, c, ... in order."""
    return [it | {"mark": chr(ord("a") + i)} for i, it in enumerate(items)]


def summary(items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], float]:
    """Length and weight of each bar size, and the total weight."""
    by_dia: dict[int, list[float]] = {}
    for it in items:
        row = by_dia.setdefault(it["dia"], [0.0, 0.0])
        row[0] += it["total_length_m"]
        row[1] += it["weight_kg"]
    return ([{"dia": d, "length_m": round(v[0], 2), "weight_kg": round(v[1], 2)} for d, v in sorted(by_dia.items())],
            round(sum(i["weight_kg"] for i in items), 2))


def geometry_of(rf: dict[str, Any]) -> Geometry:
    gd = dict(rf["geometry"])
    gd["segments"] = tuple(tuple(s) for s in gd["segments"])
    gd["faces"] = tuple(gd["faces"]) if gd["faces"] is not None else None
    return Geometry(**gd)


def offset(g: Geometry, depth: float) -> Geometry:
    """The line ``depth`` below the top face (the waist's line through the steps' internal corners and the landings' tops), as the soffit
    of a slab that thick: a bar's line, or the soffit itself at the waist."""
    shift = depth * math.tan(g.theta / 2.0)
    return dataclasses.replace(g, t=depth, sk1=g.xk1 + shift if g.lb > 0 else None, sk2=g.xk2 + g.T + shift if g.lt > 0 else None)


def x_along(g: Geometry, x0: float, dist: float) -> float:
    """The x reached ``dist`` along the line ``g`` describes (its soffit) from x0: level outside its kinks, sloped between them."""
    lo = g.sk1 if g.sk1 is not None else -math.inf
    hi = g.sk2 if g.sk2 is not None else math.inf
    x = x0
    if x < lo:
        step = min(dist, lo - x)
        x, dist = x + step, dist - step
    if dist > 0 and x < hi:
        step = min(dist * g.cos, hi - x)
        x, dist = x + step, dist - step / g.cos
    return x + max(dist, 0.0)


def top_bar_lengths(g: Geometry, cover: float) -> tuple[float, float] | None:
    """Along the top face: the top bars at the bottom and top supports, from the far face's cover to 0.1 L beyond the face."""
    if g.faces is None:
        return None
    ext = TOP_EXTENT * g.span
    return (developed(g, g.x_start + cover, g.faces[0] + ext, g.tk1, g.tk2), developed(g, g.faces[1] - ext, g.x_end - cover, g.tk1, g.tk2))


def bar_schedule(inp: StaircaseInput, rf: dict[str, Any], shared: tuple[str, float] | None = None) -> dict[str, Any]:
    """The flight's bars. ``shared``: (end, length), the landing at that end ("bottom" or "top") shared with another flight; over the
    length from the slab's end there its distribution bars, bottom and top, are scheduled with the stair, across the whole landing
    (interpretation 182), and the flight's own stop a spacing short of them."""
    g = geometry_of(rf)
    c, dia, s, ld, bend = rf["cover"], rf["dia"], rf["spacing"], rf["ld"], rf["bend"]
    width = inp.width_mm + BUILT_IN_DEPTH * rf["sides"]  # the concrete's breadth, the built-in sides included
    leg = g.t - 2.0 * c
    n_main = count(width, c, dia, s)
    items: list[dict[str, Any]] = []

    def add(desc: str, shape: str, d: int, n: int, dims: dict[str, float], length: float, formula: str) -> None:
        items.append(item(desc, shape, d, n, dims, length, formula))

    # the main bars: from the bottom end along the soffit, round the convex kink, to the crossing below the re-entrant kink and L_d past it
    kink = g.sk2 is not None
    cross = crossing(g, c) if kink else g.x_end - c
    a_len = developed(g, g.x_start + c, cross, g.sk1, None)
    legs_a = (1 if bend else 0) + (1 if bend and not kink else 0)
    where = ("bottom landing and flight" if g.lb > 0 else "flight") + (", L_d past the kink into the top landing" if kink else "")
    dims = {"A": a_len + (ld if kink else 0.0)} | ({"B": leg} if legs_a else {})
    add(f"Main bars, bottom, T{dia} at {s:.0f}: {where}", "cranked at the soffit's kinks" + (", bent up into the support" if legs_a else ""), dia,
        n_main, dims, dims["A"] + legs_a * (leg - 2 * dia),
        ("A = along the soffit to the crossing below the kink + L_d" if kink else "A = along the soffit, end to end")
        + ("; B = t - 2 cover, " + ("one 90 deg bend (- 2d)" if legs_a == 1 else "two 90 deg bends (- 4d)") if legs_a else ""))
    if kink:
        b_len = g.x_end - c - cross + ld
        dims = {"A": b_len} | ({"B": leg} if bend else {})
        add(f"Top landing, bottom bars, T{dia} at {s:.0f}: L_d past the kink into the flight", "straight" + (", bent up into the support" if bend else ""),
            dia, n_main, dims, b_len + (leg - 2 * dia if bend else 0.0), "A = level from the end to the crossing below the kink + L_d" + ("; B = t - 2 cover, one 90 deg bend" if bend else ""))
    tops = top_bar_lengths(g, c)
    if tops is not None:
        st = rf["top_spacing"]
        n_top = count(width, c, dia, st)
        for (length, end) in zip(tops, ("bottom", "top"), strict=True):
            add(f"Top bars at the {end} support, T{dia} at {st:.0f}", "L-bar, leg down into the support", dia, n_top, {"A": length, "B": leg},
                length + leg - 2 * dia, "A + B - 2d; A = along the top from the far face's cover to 0.1 L past the face, B = t - 2 cover")
    dd, sd = rf["dist_dia"], rf["dist_spacing"]
    lo, hi = rf["extent"]
    end, cut = (None, 0.0) if shared is None else (shared[0], hi - shared[1] if shared[0] == "top" else lo + shared[1])

    def own(a: float, b: float, k1: float | None, k2: float | None) -> int:
        """Distribution bars along [a, b] at sd, less those the shared landing's bars stand in for."""
        if end == "top" and b > cut:
            return along(developed(g, a, cut, k1, k2), sd) - 1 if cut > a else 0
        if end == "bottom" and a < cut:
            return along(developed(g, cut, b, k1, k2), sd) - 1 if b > cut else 0
        return along(developed(g, a, b, k1, k2), sd)

    n_dist = own(lo + c, hi - c, g.sk1, g.sk2)
    add(f"Distribution bars, bottom, across the flight, T{dd} at {sd:.0f}", "straight", dd, n_dist, {"A": width - 2 * c}, width - 2 * c,
        "A = breadth - 2 cover")
    if tops is not None:
        assert g.faces is not None
        ext = TOP_EXTENT * g.span
        n_td = own(lo + c, g.faces[0] + ext, g.tk1, g.tk2) + own(g.faces[1] - ext, hi - c, g.tk1, g.tk2)
        if n_td:
            add(f"Distribution bars under the top bars, T{dd} at {sd:.0f}", "straight", dd, n_td, {"A": width - 2 * c}, width - 2 * c,
                "A = breadth - 2 cover")

    items = lettered(items)
    rows, total = summary(items)
    return {
        "member": inp.mark, "members": 1, "items": items, "summary": rows, "total_weight_kg": total, "stirrup_count": 0,
        "notes": [
            f"One flight, {width:.0f} mm broad" + (f", {BUILT_IN_DEPTH:.0f} mm built into each wall at its sides." if rf["sides"] else "."),
            "The main bars are outermost at the soffit; the distribution bars lie on them, and under the top bars.",
            "Below the top landing the flight's bars and the landing's cross, each running L_d past the kink of the soffit." if kink else
            "The main bars run the length of the flight into its supports.",
            "Lengths along the faces, the shallow cranks at the kinks not deducted. Cutting lengths to IS 2502:1963 practice, rounded up to 5 mm. "
            "Unit mass from 7850 kg/m3; no wastage.",
        ],
    }


def quantities(inp: StaircaseInput, rf: dict[str, Any], bbs: dict[str, Any]) -> dict[str, Any]:
    """The flight's take-off: the concrete of the waist, the steps and the landings between the faces of the supports (the flight alone
    between the landings where they span across), its soffit, risers and open sides formed, and the steel from the schedule."""
    g = geometry_of(rf)
    lo, hi = (g.faces[0], g.faces[1]) if g.faces is not None else (g.xk1, g.xk2)
    width = inp.width_mm + BUILT_IN_DEPTH * rf["sides"]
    area = section_area(g, lo, hi)
    concrete = area * width * 1e-9
    soffit_len = developed(g, lo, hi, g.sk1, g.sk2)
    formwork = (soffit_len * inp.width_mm + g.n * g.R * inp.width_mm + (2 - rf["sides"]) * area) * 1e-6
    steel = bbs["total_weight_kg"]
    return {
        "length_m": round((hi - lo) / 1000.0, 3),
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round(formwork, 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / concrete, 1) if concrete > 0 else None,
        "basis": [
            ("The waist, the steps and the landings between the faces of the supports; the slab over the beams or walls is measured with them."
             if g.faces is not None else "The waist and the steps between the first and last risers; the landings spanning across are measured "
                                         "with them as slabs."),
            "Formwork to the soffit, the risers and the open sides of the flight.",
            "Steel from the bar bending schedule.",
        ],
    }


def section_view(view: View, g: Geometry, rf: dict[str, Any]) -> None:
    """The section along the flight: the concrete, the supports, the bars, the dimensions and the labels."""
    c, dia, ld = rf["cover"], rf["dia"], rf["ld"]
    lo, hi = rf["extent"]
    th = max(hi - lo, g.rise) / 45.0
    # the concrete: the stepped top, then the soffit back
    pts: list[tuple[float, float]] = [(lo, 0.0)] if g.lb > 0 else []
    pts.append((g.xk1, 0.0))
    for i in range(1, g.n):
        x = g.xk1 + (i - 1) * g.T
        pts += [(x, i * g.R), (x + g.T, i * g.R)]
    if g.lt > 0:
        pts += [(g.xk2, g.rise), (hi, g.rise)]
    back = [hi] + [x for x in (g.sk2, g.sk1) if x is not None and lo < x < hi] + [lo]
    pts += [(x, soffit(g, x)) for x in back]
    view.polyline(pts, closed=True, layer="concrete")
    # the supports
    if g.faces is not None:
        if g.lb > 0:
            view.rect(g.x_start, -g.t - SUPPORT_DEPTH, g.w, SUPPORT_DEPTH, "support")
        else:
            depth = g.t / g.cos + SUPPORT_DEPTH
            view.rect(g.x_start, -depth, g.w, depth, "support")
        if g.lt > 0:
            view.rect(g.x_end - g.w, g.rise - g.t - SUPPORT_DEPTH, g.w, SUPPORT_DEPTH, "support")
        else:
            depth = g.R + g.t / g.cos + SUPPORT_DEPTH
            view.rect(g.xk2, g.rise - depth, g.w, depth, "support")
    else:
        view.text(g.x_start + 0.5 * g.lb, -g.t - 1.6 * th, "landing spans across", th, anchor="middle")
        view.text(g.x_end - 0.5 * g.lt, g.rise - g.t - 1.6 * th, "landing spans across", th, anchor="middle")

    # the main bars: along the soffit at the cover, past the re-entrant kink straight on to the top, then along it
    gb = offset(g, g.t - c - dia / 2.0)
    run = (g.t - 2.0 * c) / g.sin
    xa = g.x_start + c
    path = [(xa, soffit(gb, xa))]
    if rf["bend"]:
        path.insert(0, (xa, soffit(gb, xa) + g.t - 2 * c))
    if gb.sk1 is not None:
        path.append((gb.sk1, soffit(gb, gb.sk1)))
    if gb.sk2 is not None:
        k = (gb.sk2, soffit(gb, gb.sk2))
        path.append(k)
        straight = min(ld, run)
        p = (k[0] + straight * g.cos, k[1] + straight * g.sin)
        path.append(p)
        if ld > run:
            path.append((min(p[0] + ld - run, g.x_end - c), p[1]))
    else:
        xe = g.x_end - c
        path.append((xe, soffit(gb, xe)))
        if rf["bend"]:
            path.append((xe, soffit(gb, xe) + g.t - 2 * c))
    view.polyline(path, closed=False, layer="rebar")
    if gb.sk2 is not None:
        # the top landing's bars: level to the kink, straight on into the flight, then down along the waist's top
        y = g.rise - g.t + c + dia / 2.0
        xe = g.x_end - c
        lpath = ([(xe, y + g.t - 2 * c)] if rf["bend"] else []) + [(xe, y), (gb.sk2, y)]
        straight = min(ld, run)
        q = (gb.sk2 - straight, y)
        lpath.append(q)
        if ld > run:
            rest = ld - run
            lpath.append((q[0] - rest * g.cos, q[1] - rest * g.sin))
        view.polyline(lpath, closed=False, layer="rebar")
    # the top bars at the supports, with their legs down
    gt = offset(g, c + dia / 2.0)
    if g.faces is not None:
        ext = TOP_EXTENT * g.span
        for x0, x1, leg_at in ((g.x_start + c, g.faces[0] + ext, 0), (g.faces[1] - ext, g.x_end - c, 1)):
            xs = [x0] + [x for x in (gt.sk1, gt.sk2) if x is not None and x0 < x < x1] + [x1]
            line = [(x, soffit(gt, x)) for x in xs]
            leg_pt = line[0] if leg_at == 0 else line[-1]
            down = (leg_pt[0], leg_pt[1] - (g.t - 2 * c))
            view.polyline([down] + line if leg_at == 0 else line + [down], closed=False, layer="rebar")
    # distribution bars, end on, on the main bars
    dd, sd = rf["dist_dia"], rf["dist_spacing"]
    gd = offset(g, g.t - c - dia - dd / 2.0)
    n = along(developed(g, lo + c, hi - c, g.sk1, g.sk2), sd)
    for i in range(n):
        x = min(x_along(gd, lo + c, i * sd), hi - c)
        view.circle(x, soffit(gd, x), dd / 2.0, "stirrup")

    # dimensions and labels
    ybase = min(-g.t, soffit(g, lo)) - SUPPORT_DEPTH
    view.dim(0.0, ybase, g.span, ybase, -1.6 * th, f"L = {g.span:.0f}", th)
    view.dim(g.xk1, g.rise, g.xk2, g.rise, 2.6 * th, f"G = {g.n - 1} x {g.T:.0f} = {g.going:.0f}", th)
    if g.lb > 0:
        view.dim(g.xk1 - g.lb, 0.0, g.xk1, 0.0, 1.4 * th, f"{g.lb:.0f}", th)
    if g.lt > 0:
        view.dim(g.xk2, g.rise, g.xk2 + g.lt, g.rise, 1.4 * th, f"{g.lt:.0f}", th)
    view.dim(g.x_end, 0.0, g.x_end, g.rise, 2.0 * th, f"H = {g.n} x {g.R:.0f} = {g.rise:.0f}", th)
    # labels stacked below the flight, each leader from a point further down the flight than the one above it
    tx = g.xk1 + 0.6 * g.going
    for k, (frac, line, text) in enumerate(((0.5, gd, f"T{dd} @ {sd:.0f} distribution"), (0.35, gb, f"T{dia} @ {rf['spacing']:.0f} main"),
                                             (0.2, g, f"waist t = {g.t:.0f}"))):
        x = g.xk1 + frac * g.going
        view.leader(x, soffit(line, x), tx, 0.3 * g.rise - 2.2 * k * th, text, th)
    if g.faces is not None and rf["top_spacing"]:
        xt = g.faces[0] + 0.5 * TOP_EXTENT * g.span
        view.leader(xt, soffit(gt, xt), lo - 0.05 * (hi - lo), 0.45 * g.rise, f"T{dia} @ {rf['top_spacing']:.0f} top, both ends", th)


def _across(view: View, g: Geometry, rf: dict[str, Any], inp: StaircaseInput) -> None:
    """Across the waist: the main bars end on, the distribution bar on them, the walls the sides are built into."""
    c, dia, s, dd = rf["cover"], rf["dia"], rf["spacing"], rf["dist_dia"]
    ns = rf["sides"]
    width = inp.width_mm + BUILT_IN_DEPTH * ns
    t = g.t
    th = max(width, 4 * t) / 30.0
    view.rect(0.0, 0.0, width, t, "concrete")
    left = BUILT_IN_DEPTH if ns >= 1 else 0.0
    if ns >= 1:
        view.rect(-120.0, -0.5 * SUPPORT_DEPTH, 120.0 + BUILT_IN_DEPTH, t + SUPPORT_DEPTH, "support")
    if ns == 2:
        view.rect(width - BUILT_IN_DEPTH, -0.5 * SUPPORT_DEPTH, 120.0 + BUILT_IN_DEPTH, t + SUPPORT_DEPTH, "support")
    n = count(width, c, dia, s)
    for i in range(n):
        view.circle(c + dia / 2.0 + i * s, c + dia / 2.0, dia / 2.0, "rebar")
    view.line(c, c + dia + dd / 2.0, width - c, c + dia + dd / 2.0, "stirrup")
    view.dim(left, t, left + inp.width_mm, t, 1.6 * th, f"W = {inp.width_mm:.0f}", th)
    view.dim(width, 0.0, width, t, 1.4 * th, f"t = {t:.0f}", th)
    view.leader(c + dia / 2.0 + s, c + dia / 2.0, 0.35 * width, -2.4 * th, f"T{dia} @ {s:.0f} main", th)
    view.leader(0.6 * width, c + dia + dd / 2.0, 0.7 * width, -2.4 * th, f"T{dd} @ {rf['dist_spacing']:.0f} distribution", th)


def drawing(inp: StaircaseInput, rf: dict[str, Any]) -> dict[str, Any]:
    g = geometry_of(rf)
    model = DrawingModel(f"Staircase {inp.mark}: reinforcement details")
    section_view(model.view("section", "Section along the flight", "to scale"), g, rf)
    _across(model.view("across", "Section across the waist", "to scale"), g, rf, inp)
    model.notes = [
        f"Concrete M{inp.fck}; bars Fe {inp.fy}. Clear cover {rf['cover']:.0f} mm.",
        f"{g.n} risers of {g.R:.0f} mm and {g.n - 1} treads of {g.T:.0f} mm; the steps are cast on the waist.",
        "Below the top landing the flight's bars and the landing's cross, each running L_d past the kink of the soffit." if g.sk2 is not None
        else "The main bars run into the beams at the ends of the flight.",
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()
