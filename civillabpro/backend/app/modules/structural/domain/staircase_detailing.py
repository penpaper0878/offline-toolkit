"""Staircase detailing: bar bending schedule, quantities, a section along the flight and one across it, and one across each landing
where the landings span across the flight.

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
TEXT_WIDTH = 0.6  # a character's width in text heights, as the drawing estimates it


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


def bar_schedule(inp: StaircaseInput, rf: dict[str, Any], shared: dict[str, float] | None = None, shared_top: bool = True) -> dict[str, Any]:
    """The flight's bars. ``shared``: {end: length}, a landing ("bottom" or "top") shared with another flight; over the length from the
    slab's end there the flight's distribution bars are left to the stair (a dog-legged stair's across the whole landing,
    interpretation 182; an open-well stair's other flight's main bars, interpretation 188), its own stopping a spacing short of them.
    ``shared_top``: the distribution bars under the top bars left to the stair too (else the flight keeps its own)."""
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
    shared = shared or {}
    cut_lo = lo + shared["bottom"] if "bottom" in shared else None
    cut_hi = hi - shared["top"] if "top" in shared else None

    def own(a: float, b: float, k1: float | None, k2: float | None, cuts: bool = True) -> int:
        """Distribution bars along [a, b] at sd, less those the shared landings' bars stand in for: one a spacing short of each cut."""
        drop = 0
        if cuts and cut_hi is not None and b > cut_hi:
            b, drop = cut_hi, drop + 1
        if cuts and cut_lo is not None and a < cut_lo:
            a, drop = cut_lo, drop + 1
        if b <= a:
            return 0
        return max(along(developed(g, a, b, k1, k2), sd) - drop, 0)

    landings = rf.get("landings")
    if landings:  # the landings' bars across stand in for the flight's distribution bars over their level soffits (interpretation 185)
        assert g.sk1 is not None and g.sk2 is not None
        n_dist = max(along(developed(g, g.sk1, g.sk2, g.sk1, g.sk2), sd) - 2, 0)
    else:
        n_dist = own(lo + c, hi - c, g.sk1, g.sk2)
    add(f"Distribution bars, bottom, across the flight, T{dd} at {sd:.0f}", "straight", dd, n_dist, {"A": width - 2 * c}, width - 2 * c,
        "A = breadth - 2 cover" + ("; between the soffit's kinks" if landings else ""))
    if tops is not None:
        assert g.faces is not None
        ext = TOP_EXTENT * g.span
        n_td = own(lo + c, g.faces[0] + ext, g.tk1, g.tk2, shared_top) + own(g.faces[1] - ext, hi - c, g.tk1, g.tk2, shared_top)
        if n_td:
            add(f"Distribution bars under the top bars, T{dd} at {sd:.0f}", "straight", dd, n_td, {"A": width - 2 * c}, width - 2 * c,
                "A = breadth - 2 cover")
    if landings:
        for row in landing_items(inp, rf, g, n_main):
            add(*row)

    items = lettered(items)
    rows, total = summary(items)
    return {
        "member": inp.mark, "members": 1, "items": items, "summary": rows, "total_weight_kg": total, "stirrup_count": 0,
        "notes": [
            f"One flight, {width:.0f} mm broad" + (f", {BUILT_IN_DEPTH:.0f} mm built into each wall at its sides." if rf["sides"] else "."),
            "The main bars are outermost at the soffit; the distribution bars lie on them, and under the top bars.",
            "Below the top landing the flight's bars and the landing's cross, each running L_d past the kink of the soffit." if kink else
            "The main bars run the length of the flight into its supports.",
            *(["Each landing spans across the flight: its bars across lie on the flight's bars along, which are its distribution bars; the "
               "flight's distribution bars stop at the soffit's kinks."] if landings else []),
            "Lengths along the faces, the shallow cranks at the kinks not deducted. Cutting lengths to IS 2502:1963 practice, rounded up to 5 mm. "
            "Unit mass from 7850 kg/m3; no wastage.",
        ],
    }


def landing_extents(g: Geometry, end: str) -> tuple[tuple[float, float], tuple[float, float]]:
    """A landing's level soffit (its far edge to the soffit's kink) and its level top (its far edge to the riser), as x ranges."""
    assert g.sk1 is not None and g.sk2 is not None
    if end == "bottom":
        return (g.x_start, g.sk1), (g.x_start, g.xk1)
    return (g.sk2, g.x_end), (g.xk2, g.x_end)


def landing_items(inp: StaircaseInput, rf: dict[str, Any], g: Geometry, n_main: int) -> list[tuple[Any, ...]]:
    """The bars of the landings spanning across (interpretation 185), as the schedule's rows: across at the bottom over the landing's
    level soffit, into the supports at its sides; along over the supports, beyond the flight's bars; the top L-bars at each side, and
    the distribution bars along under them."""
    c, dia, s, dd, sd = rf["cover"], rf["dia"], rf["spacing"], rf["dist_dia"], rf["dist_spacing"]
    width = inp.width_mm + BUILT_IN_DEPTH * rf["sides"]
    leg = g.t - 2.0 * c
    rows: list[tuple[Any, ...]] = []
    for end, x in rf["landings"].items():
        label = end.capitalize()
        dx, sx, w = x["dia"], x["spacing"], x["support"]
        across = inp.width_mm + 2.0 * w  # over the supports at its sides
        (s0, s1), (t0, t1) = landing_extents(g, end)
        level = s1 - s0 - c
        a = across - 2.0 * c
        rows.append((f"{label} landing, bars across, bottom, T{dx} at {sx:.0f}: into the supports at its sides",
                     "straight" + (", bent up into both supports" if x["bend"] else ""), dx, along(level, sx), {"A": a} | ({"B": leg} if x["bend"] else {}),
                     a + (2.0 * (leg - 2 * dx) if x["bend"] else 0.0),
                     "A = W + 2 w - 2 cover" + ("; B = t - 2 cover, two 90 deg bends (- 4d)" if x["bend"] else "")))
        extra = count(across, c, dia, s) - count(width, c, dia, s) if across > width else 0
        if extra > 0:
            rows.append((f"{label} landing, bars along over its supports, T{dia} at {s:.0f}", "straight", dia, extra, {"A": level}, level,
                         "A = the landing's level soffit, from the far edge's cover to the kink"))
        a_top = (w - c) + TOP_EXTENT * x["span"]
        st = x["top_spacing"]
        rows.append((f"{label} landing, top bars at its supports, T{dx} at {st:.0f}", "L-bar, leg down into the support", dx,
                     2 * along(t1 - t0 - 2.0 * c, st), {"A": a_top, "B": leg}, a_top + leg - 2 * dx,
                     "A + B - 2d; A = from the far face's cover to 0.1 l_x past the face, B = t - 2 cover; at each side"))
        rows.append((f"{label} landing, distribution bars along under the top bars, T{dd} at {sd:.0f}", "straight", dd, 2 * along(a_top, sd),
                     {"A": t1 - t0 - 2.0 * c}, t1 - t0 - 2.0 * c, "A = the landing's level top - 2 cover; at each side"))
    return rows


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
    landings = rf.get("landings")
    if landings:  # each landing between the far edge and the riser, across its supports; its soffit between them and its far edge formed
        for end, x in landings.items():
            across = inp.width_mm + 2.0 * x["support"]
            a0, a1 = (g.x_start, g.xk1) if end == "bottom" else (g.xk2, g.x_end)
            concrete += section_area(g, a0, a1) * across * 1e-9
            formwork += (developed(g, a0, a1, g.sk1, g.sk2) * inp.width_mm + g.t * across) * 1e-6
        lo, hi = g.x_start, g.x_end
    steel = bbs["total_weight_kg"]
    return {
        "length_m": round((hi - lo) / 1000.0, 3),
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round(formwork, 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / concrete, 1) if concrete > 0 else None,
        "basis": [
            ("The waist, the steps and the landings between the faces of the supports; the slab over the beams or walls is measured with them."
             if g.faces is not None else "The waist and the steps between the first and last risers; each landing from its far edge to the riser, "
                                         "across the supports at its sides."),
            "Formwork to the soffit, the risers and the open sides of the flight" + (
                "; to the landings' soffits between their supports and their far edges." if landings else "."),
            "Steel from the bar bending schedule.",
        ],
    }


def section_view(view: View, g: Geometry, rf: dict[str, Any], crossing: dict[str, dict[str, Any]] | None = None) -> None:
    """The section along the flight: the concrete, the supports, the bars, the dimensions and the labels. ``crossing``: {end: bars},
    a quarter landing of an open-well stair at that end, across which another flight's main bars run (interpretation 188): those bars
    end on over the breadth of their flight ("dia", "spacing", "breadth", its outer edge "edge" beyond the face of this flight's
    support there), below this flight's where "outer" and on them otherwise, labelled "label"; this flight's distribution bars stop at
    the soffit's kink."""
    crossing = crossing or {}
    c, dia, ld = rf["cover"], rf["dia"], rf["ld"]
    lift = {end: (x["dia"] if x["outer"] else 0.0) for end, x in crossing.items()}  # this flight's bars raised on the other's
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
    up = lift.get("bottom", 0.0)
    path = [(xa, soffit(gb, xa) + up)]
    if rf["bend"]:
        path.insert(0, (xa, soffit(gb, xa) + g.t - 2 * c))
    if gb.sk1 is not None:
        path.append((gb.sk1, soffit(gb, gb.sk1) + up))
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
        y = g.rise - g.t + c + dia / 2.0 + lift.get("top", 0.0)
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
    # distribution bars, end on, on the main bars; where the landings span across, their bars across in them
    dd, sd = rf["dist_dia"], rf["dist_spacing"]
    gd = offset(g, g.t - c - dia - dd / 2.0)
    landings = rf.get("landings")
    if landings:
        assert g.sk1 is not None and g.sk2 is not None
        n = along(developed(g, g.sk1, g.sk2, g.sk1, g.sk2), sd)
        for i in range(1, n - 1):
            x = x_along(gd, g.sk1, i * sd)
            view.circle(x, soffit(gd, x), dd / 2.0, "stirrup")
        for end, xl in landings.items():
            (s0, s1), _ = landing_extents(g, end)
            dx, sx = xl["dia"], xl["spacing"]
            y = (0.0 if end == "bottom" else g.rise) - g.t + c + dia + dx / 2.0
            for i in range(along(s1 - s0 - c, sx)):
                xs = s0 + c + i * sx if end == "bottom" else s1 - c - i * sx
                view.circle(min(max(xs, s0 + c), s1), y, dx / 2.0, "rebar")
    else:
        a = g.sk1 if "bottom" in crossing and g.sk1 is not None else lo + c
        b = g.sk2 if "top" in crossing and g.sk2 is not None else hi - c
        n = along(developed(g, a, b, g.sk1, g.sk2), sd)
        for i in range(1 if "bottom" in crossing else 0, n - 1 if "top" in crossing else n):
            x = min(x_along(gd, a, i * sd), b)
            view.circle(x, soffit(gd, x), dd / 2.0, "stirrup")
    for end, xo in crossing.items():  # the other flight's main bars across the quarter landing, end on
        do, so = xo["dia"], xo["spacing"]
        assert g.faces is not None
        y = (0.0 if end == "bottom" else g.rise) - g.t + c + (do / 2.0 if xo["outer"] else dia + do / 2.0)
        for i in range(count(xo["breadth"], c, do, so)):
            x = g.faces[0] - xo["edge"] + c + do / 2.0 + i * so if end == "bottom" else g.faces[1] + xo["edge"] - c - do / 2.0 - i * so
            view.circle(x, y, do / 2.0, "rebar")

    # dimensions and labels; the stacked labels below a crossing label under the top landing, the span's dimension below them
    labels = ((gd, f"T{dd} @ {sd:.0f} distribution"), (gb, f"T{dia} @ {rf['spacing']:.0f} main"), (g, f"waist t = {g.t:.0f}"))
    points = (0.5, 0.35, 0.2)  # along the going, each label's further down the flight than the one above it's
    y0 = 0.3 * g.rise if "top" not in crossing else min(0.3 * g.rise, g.rise - g.t - 4.4 * th)
    # the labels stacked below the flight, to the right of their points, the first line under the soffit
    tx = g.xk1 + 0.6 * g.going
    if soffit(g, tx) < y0 + 1.2 * th:  # further up the slope, within the going
        tx = min(tx + (y0 + 1.2 * th - soffit(g, tx)) * g.going / g.rise, g.xk2)
    width = TEXT_WIDTH * th * max(len(text) for _, text in labels)
    right = g.x_end - 0.4 * th
    if g.faces is not None:  # short of the top support where they would run into it
        box_left, box_bottom = (g.x_end - g.w, g.rise - g.t - SUPPORT_DEPTH) if g.lt > 0 else (g.xk2, g.rise - g.R - g.t / g.cos - SUPPORT_DEPTH)
        if y0 + th > box_bottom - 0.3 * th:
            right = box_left - 0.4 * th
    if tx + width > right and g.lb > 0 and g.faces is not None:
        # a short flight on to a beam: to the left of their points instead, under the bottom landing, reading towards them
        tx = g.xk1 - 0.4 * th
        points = points[::-1]
        y0 = min(y0, soffit(g, tx - width) - 1.2 * th)
        if "bottom" in crossing:  # below the crossing label there where they would overlap
            first = crossing["bottom"]["label"].split(", ", 1)[0]
            if tx - width < g.faces[0] + 0.4 * th + TEXT_WIDTH * th * len(first) + th:
                y0 = min(y0, -g.t - 4.4 * th)
    ybase = min(min(-g.t, soffit(g, lo)) - SUPPORT_DEPTH, y0 - 4.4 * th - 1.2 * th)
    view.dim(0.0, ybase, g.span, ybase, -1.6 * th, f"L = {g.span:.0f}", th)
    view.dim(g.xk1, g.rise, g.xk2, g.rise, 2.6 * th, f"G = {g.n - 1} x {g.T:.0f} = {g.going:.0f}", th)
    if g.lb > 0:
        view.dim(g.xk1 - g.lb, 0.0, g.xk1, 0.0, 1.4 * th, f"{g.lb:.0f}", th)
    if g.lt > 0:
        view.dim(g.xk2, g.rise, g.xk2 + g.lt, g.rise, 1.4 * th, f"{g.lt:.0f}", th)
    view.dim(g.x_end, 0.0, g.x_end, g.rise, 2.0 * th, f"H = {g.n} x {g.R:.0f} = {g.rise:.0f}", th)
    for k, (frac, (line, text)) in enumerate(zip(points, labels, strict=True)):
        x = g.xk1 + frac * g.going
        view.leader(x, soffit(line, x), tx, y0 - 2.2 * k * th, text, th)
    if g.faces is not None and rf["top_spacing"]:
        xt = g.faces[0] + 0.5 * TOP_EXTENT * g.span
        view.leader(xt, soffit(gt, xt), lo - 0.05 * (hi - lo), 0.45 * g.rise, f"T{dia} @ {rf['top_spacing']:.0f} top, both ends", th)
    for end, xo in crossing.items():  # under the landing, beside its support, on two lines
        assert g.faces is not None
        first, second = xo["label"].split(", ", 1)
        x, y, anchor = (g.faces[0] + 0.4 * th, -g.t, "start") if end == "bottom" else (g.faces[1] - 0.4 * th, g.rise - g.t, "end")
        view.text(x, y - 1.3 * th, first + ",", th, anchor=anchor)
        view.text(x, y - 2.6 * th, second, th, anchor=anchor)
    if landings:  # each landing's bars across, under its "landing spans across"
        xb, xt_ = landings["bottom"], landings["top"]
        view.text(g.x_start + 0.5 * g.lb, -g.t - 3.0 * th, f"T{xb['dia']} @ {xb['spacing']:.0f} across", th, anchor="middle")
        view.text(g.x_end - 0.5 * g.lt, g.rise - g.t - 3.0 * th, f"T{xt_['dia']} @ {xt_['spacing']:.0f} across", th, anchor="middle")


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


def _landing_across(view: View, g: Geometry, rf: dict[str, Any], inp: StaircaseInput, end: str) -> None:
    """Across a landing spanning across the flight: the slab on its supports, its bars across with the flight's bars along under them
    end on, the top L-bars at each side with the distribution bars under them."""
    x = rf["landings"][end]
    c, dia, s, dd, sd = rf["cover"], rf["dia"], rf["spacing"], rf["dist_dia"], rf["dist_spacing"]
    dx, sx, w, t = x["dia"], x["spacing"], x["support"], g.t
    W = inp.width_mm
    across = W + 2.0 * w
    th = max(min(across, 2000.0), 4 * t) / 32.0
    view.rect(0.0, 0.0, across, t, "concrete")
    for x0 in (0.0, across - w):
        view.rect(x0, -SUPPORT_DEPTH, w, SUPPORT_DEPTH, "support")
    for i in range(count(across, c, dia, s)):
        view.circle(c + dia / 2.0 + i * s, c + dia / 2.0, dia / 2.0, "rebar")
    yb = c + dia + dx / 2.0
    path = [(c, yb), (across - c, yb)]
    if x["bend"]:
        path = [(c, t - c)] + path + [(across - c, t - c)]
    view.polyline(path, closed=False, layer="rebar")
    yt = t - c - dx / 2.0
    a_top = (w - c) + TOP_EXTENT * x["span"]
    for x0, x1, leg_x in ((c, c + a_top, c), (across - c - a_top, across - c, across - c)):
        line = [(x0, yt), (x1, yt)]
        view.polyline([(leg_x, c + dia + dx)] + line if leg_x == x0 else line + [(leg_x, c + dia + dx)], closed=False, layer="rebar")
        for i in range(along(a_top, sd)):
            xc = x0 + i * sd if leg_x == x0 else x1 - i * sd
            view.circle(min(max(xc, x0), x1), yt - dx / 2.0 - dd / 2.0, dd / 2.0, "stirrup")
    view.dim(w, t, w + W, t, 1.8 * th, f"W = {W:.0f}", th)
    view.dim(0.0, -SUPPORT_DEPTH, w, -SUPPORT_DEPTH, -1.4 * th, f"w = {w:.0f}", th)
    view.dim(across, 0.0, across, t, 1.4 * th, f"t = {t:.0f}", th)
    view.dim(w / 2.0, -SUPPORT_DEPTH, across - w / 2.0, -SUPPORT_DEPTH, -3.2 * th, f"l_x = {x['span']:.0f} (effective)", th)
    view.leader(0.55 * across, yb, 0.4 * across, -1.8 * th, f"T{dx} @ {sx:.0f} across", th)
    view.leader(c + dia / 2.0 + 3 * s if 3 * s < W else 0.3 * across, c + dia / 2.0, 0.3 * across, -3.8 * th,
                f"T{dia} @ {s:.0f} along (the flight's)", th)
    view.leader(c + 0.5 * a_top, yt, 0.02 * across, t + 3.6 * th, f"T{dx} @ {x['top_spacing']:.0f} top, each side", th)


def drawing(inp: StaircaseInput, rf: dict[str, Any]) -> dict[str, Any]:
    g = geometry_of(rf)
    model = DrawingModel(f"Staircase {inp.mark}: reinforcement details")
    section_view(model.view("section", "Section along the flight", "to scale"), g, rf)
    _across(model.view("across", "Section across the waist", "to scale"), g, rf, inp)
    for end in (rf.get("landings") or {}):
        _landing_across(model.view(f"landing_{end}", f"Section across the {end} landing", "to scale"), g, rf, inp, end)
    model.notes = [
        f"Concrete M{inp.fck}; bars Fe {inp.fy}. Clear cover {rf['cover']:.0f} mm.",
        f"{g.n} risers of {g.R:.0f} mm and {g.n - 1} treads of {g.T:.0f} mm; the steps are cast on the waist.",
        "Below the top landing the flight's bars and the landing's cross, each running L_d past the kink of the soffit." if g.sk2 is not None
        else "The main bars run into the beams at the ends of the flight.",
        *(["Each landing spans across the flight between the walls or beams at its sides; its bars across lie on the flight's bars along."]
          if rf.get("landings") else []),
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()
