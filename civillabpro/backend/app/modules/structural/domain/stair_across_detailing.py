"""Detailing of a stair spanning across: bar bending schedule, quantities, a section along the flight and one across a step.

Between walls the main bars lie across the flight at the waist's soffit, into both supports, and the distribution bars on them along
the slope. For a cantilever the main bars lie under each tread, from the free end into the support and bent down there, and the
distribution bars are bent to the steps' profile under them (interpretation 198). Lengths of bars along the faces they follow; the
90 degree bends deducted, 2 diameters each (IS 2502 practice).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from app.engineering.drawing import DrawingModel, View
from app.modules.structural.domain.staircase_detailing import count, item, lettered, summary

if TYPE_CHECKING:
    from app.modules.structural.domain.stair_across import StairAcrossInput

SUPPORT_DEPTH = 300.0  # drawn depth of a wall or beam below the step


def steps(rf: dict[str, Any]) -> int:
    """The steps designed: one fewer than the risers, the last riser being the edge of the landing or floor above."""
    return int(rf["risers"]) - 1


def bar_schedule(inp: StairAcrossInput, rf: dict[str, Any]) -> dict[str, Any]:
    c, W, w, t, R, T, s = rf["cover"], rf["W"], rf["w"], rf["t"], rf["R"], rf["T"], rf["s"]
    m, ds = rf["main"], rf["distribution"]
    dia, n, dd, sd = m["dia"], m["n"], ds["dia"], ds["spacing"]
    k = steps(rf)
    walls = rf["support"] == "walls"
    items: list[dict[str, Any]] = []
    n_dist = count(W, c, dd, sd)
    if walls:
        a = W + 2.0 * (w - c)
        leg = t - 2.0 * c
        items.append(item(f"Main bars, {n}-T{dia} a step, at the soffit across the flight, into both supports" + (", bent up" if m["bend"] else ""),
                          "straight" + (", bent up at both ends" if m["bend"] else ""), dia, n * k, {"A": a} | ({"B": leg} if m["bend"] else {}),
                          a + (2.0 * (leg - 2.0 * dia) if m["bend"] else 0.0),
                          "A = W + 2 (w - cover)" + ("; B = t - 2 cover, two 90 deg bends (- 4d)" if m["bend"] else "")))
        a_d = k * s - 2.0 * c
        items.append(item(f"Distribution bars, T{dd} at {sd:.0f}, along the slope on the main bars", "straight", dd, n_dist, {"A": a_d}, a_d,
                          "A = (n - 1) s - 2 cover, s the step's length along the slope"))
    else:
        a = W + w - 2.0 * c
        leg = m["leg"]
        items.append(item(f"Main bars, {n}-T{dia} a step, under the tread, from the free end into the support, bent down there", "L, leg down",
                          dia, n * k, {"A": a, "B": leg}, a + leg - 2.0 * dia, "A = W + w - 2 cover; B = the leg; one 90 deg bend (- 2d)"))
        bends = 2 * k - 1
        e, x0 = c + dia + dd / 2.0, c + dd / 2.0  # under the main bars; behind the risers
        items.append(item(f"Distribution bars, T{dd} at {sd:.0f}, bent to the steps' profile under the main bars", "bent to the steps", dd, n_dist,
                          {"T": T, "R": R}, k * (T + R) - e - x0 - c - 2.0 * dd * bends,
                          f"(n - 1)(T + R) along the profile, from the floor to the cover at the top, under the main bars and behind the risers; "
                          f"{bends} bends of 90 deg (- 2d each)"))
    items = lettered(items)
    rows, total = summary(items)
    return {
        "member": inp.mark, "members": 1, "items": items, "summary": rows, "total_weight_kg": total, "stirrup_count": 0,
        "notes": [
            f"One flight of {k} steps, each spanning across, {W:.0f} mm " + ("between the walls or beams." if walls else "from the support's face."),
            "The main bars are outermost at the soffit; the distribution bars lie on them." if walls else
            "The main bars are outermost under the treads; the distribution bars, bent to the steps, lie under them.",
            "Cutting lengths to IS 2502:1963 practice, rounded up to 5 mm. Unit mass from 7850 kg/m3; no wastage.",
        ],
    }


def quantities(inp: StairAcrossInput, rf: dict[str, Any], bbs: dict[str, Any]) -> dict[str, Any]:
    """The steps and the waist between the faces of the supports, or from the support's face to the free end; the soffit, the risers and
    a cantilever's free end formed; the steel from the schedule."""
    W, R, T, t, s = rf["W"], rf["R"], rf["T"], rf["t"], rf["s"]
    k = steps(rf)
    walls = rf["support"] == "walls"
    area = R * T / 2.0 + t * s
    concrete = k * area * W * 1e-9
    formwork = (k * s * W + k * R * W + (0.0 if walls else k * area)) * 1e-6
    steel = bbs["total_weight_kg"]
    return {
        "length_m": round(k * T / 1000.0, 3),
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round(formwork, 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / concrete, 1) if concrete > 0 else None,
        "basis": [
            f"The {k} steps and their waist, " + ("between the faces of the walls or beams; their bearing is measured with the supports."
                                                   if walls else "from the face of the support to the free end; the part built in is measured with it."),
            "Formwork to the soffit and the risers" + ("." if walls else ", and to the free end of the steps."),
            "Steel from the bar bending schedule.",
        ],
    }


def _along(view: View, rf: dict[str, Any]) -> None:
    """The section along the flight: the steps and the waist, the main bars end on, the distribution bars, the dimensions."""
    c, R, T, t, s, cos = rf["cover"], rf["R"], rf["T"], rf["t"], rf["s"], rf["cos"]
    m, ds = rf["main"], rf["distribution"]
    dia, n, dd = m["dia"], m["n"], ds["dia"]
    k = steps(rf)
    sin = R / s
    wv = t / cos
    th = max(k * T, k * R) / 40.0
    pts: list[tuple[float, float]] = [(0.0, 0.0)]
    for i in range(k):
        pts += [(i * T, (i + 1) * R), ((i + 1) * T, (i + 1) * R)]
    pts += [(k * T, k * R - wv), (0.0, -wv)]
    view.polyline(pts, closed=True, layer="concrete")
    view.line(-0.6 * T, 0.0, 0.0, 0.0, "support")

    def on_soffit(u: float, e: float) -> tuple[float, float]:  # a point u along the soffit from its foot, e above it
        return u * cos - e * sin, -wv + u * sin + e * cos

    if rf["support"] == "walls":
        for i in range(k):
            for j in range(n):
                x, y = on_soffit(i * s + (j + 0.5) * s / n, c + dia / 2.0)
                view.circle(x, y, dia / 2.0, "rebar")
        e = c + dia + dd / 2.0
        a, b = on_soffit(c, e), on_soffit(k * s - c, e)
        view.line(a[0], a[1], b[0], b[1], "stirrup")
        bar_at = on_soffit(0.5 * s / n, c + dia / 2.0)
        dist_at = on_soffit(1.5 * s, e)
    else:
        for i in range(k):
            for j in range(n):
                view.circle(i * T + (2 * j + 1) * T / (2.0 * n), (i + 1) * R - c - dia / 2.0, dia / 2.0, "rebar")
        e = c + dia + dd / 2.0
        x0 = c + dd / 2.0
        path: list[tuple[float, float]] = [(x0, 0.0)]
        for i in range(k):
            path += [(i * T + x0, (i + 1) * R - e), ((i + 1) * T + x0 if i < k - 1 else k * T - c, (i + 1) * R - e)]
        view.polyline(path, closed=False, layer="stirrup")
        bar_at = (T / (2.0 * n), R - c - dia / 2.0)
        dist_at = (T + 0.5 * T, 2 * R - e)
    view.dim(0.0, R, T, R, 1.2 * th + R, f"T = {T:.0f}", th)
    view.dim(0.0, 0.0, 0.0, R, -1.4 * th, f"R = {R:.0f}", th)
    foot = on_soffit(0.6 * k * s, 0.0)
    view.leader(foot[0], foot[1], foot[0] + 0.15 * k * T, foot[1] - 4.0 * th, f"waist t = {t:.0f}", th)
    if rf["support"] == "walls":
        view.leader(bar_at[0], bar_at[1], 0.1 * k * T, -wv - 6.0 * th, f"{m['label']} (across, at the soffit)", th)
        view.leader(dist_at[0], dist_at[1], 0.45 * k * T, -wv - 2.0 * th, f"{ds['label']} distribution", th)
    else:
        view.leader(bar_at[0], bar_at[1], 0.1 * k * T + bar_at[0], k * R + 5.0 * th, f"{m['label']} (across, under the tread)", th)
        view.leader(dist_at[0], dist_at[1], 0.1 * k * T + dist_at[0], k * R + 2.5 * th, f"{ds['label']} distribution, bent to the steps", th)


def _across(view: View, rf: dict[str, Any]) -> None:
    """Across a step at mid-tread: the step on its supports, the main bar, the distribution bars end on."""
    c, W, w, R, t, cos = rf["cover"], rf["W"], rf["w"], rf["R"], rf["t"], rf["cos"]
    m, ds = rf["main"], rf["distribution"]
    dia, dd, sd = m["dia"], ds["dia"], ds["spacing"]
    walls = rf["support"] == "walls"
    depth = R / 2.0 + t / cos  # vertical, soffit to tread at mid-tread
    th = max(min(W + 2.0 * w, 1600.0), 4.0 * depth) / 34.0
    view.rect(0.0, 0.0, W, depth, "concrete")
    below = SUPPORT_DEPTH if walls else max(SUPPORT_DEPTH, m["leg"] + 100.0)
    for x0 in ((-w, W) if walls else (-w,)):
        view.rect(x0, -below, w, below + depth + 0.5 * SUPPORT_DEPTH, "support")
    xs = [c + dd / 2.0 + i * sd for i in range(count(W, c, dd, sd))]
    if walls:
        yb = (c + dia / 2.0) / cos
        path = [(-w + c, yb), (W + w - c, yb)]
        if m["bend"]:
            leg = t - 2.0 * c
            path = [(-w + c, yb + leg)] + path + [(W + w - c, yb + leg)]
        view.polyline(path, closed=False, layer="rebar")
        yd = yb + dia / 2.0 + dd / 2.0
    else:
        yb = depth - c - dia / 2.0
        view.polyline([(W - c, yb), (-w + c, yb), (-w + c, yb - m["leg"])], closed=False, layer="rebar")
        yd = yb - dia / 2.0 - dd / 2.0
    for x in xs:
        view.circle(x, yd, dd / 2.0, "stirrup")
    view.dim(0.0, depth, W, depth, 0.9 * SUPPORT_DEPTH, f"W = {W:.0f}", th)
    view.dim(-w, -below, 0.0, -below, -1.4 * th, f"w = {w:.0f}", th)
    view.dim(W, 0.0, W, depth, (w + 1.5 * th) if walls else 2.0 * th, f"{depth:.0f} at mid-tread", th)
    if walls:
        view.leader(0.5 * W, yb, 0.55 * W, -2.4 * th, m["label"], th)
    else:
        view.leader(0.2 * W, yb, 0.25 * W, depth + 2.2 * th, f"{m['label']}, leg {m['leg']:.0f} down", th)
    xm = xs[1] if len(xs) > 1 else xs[0]
    view.leader(xm, yd, xm + 0.1 * W, depth + 2.2 * th if walls else -2.4 * th, f"{ds['label']} distribution", th)


def drawing(inp: StairAcrossInput, rf: dict[str, Any]) -> dict[str, Any]:
    walls = rf["support"] == "walls"
    model = DrawingModel(f"Stair {inp.mark}: reinforcement details")
    _along(model.view("along", "Section along the flight", "to scale"), rf)
    _across(model.view("across", "Section across a step at mid-tread", "to scale"), rf)
    model.notes = [
        f"Concrete M{inp.fck}; bars Fe {inp.fy}. Clear cover {rf['cover']:.0f} mm.",
        f"{steps(rf)} steps of {rf['R']:.0f} mm risers and {rf['T']:.0f} mm treads, cast with the waist; the last riser is the edge of the "
        "landing or floor above.",
        "Each step spans across between the walls or beams; the main bars run into both." if walls else
        f"Each step cantilevers from the wall or beam; the main bars run to its far face and are bent down {math.ceil(rf['main']['leg']):.0f} mm. "
        "Do not strike the soffit's props until the support is built up over the steps' ends.",
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()
