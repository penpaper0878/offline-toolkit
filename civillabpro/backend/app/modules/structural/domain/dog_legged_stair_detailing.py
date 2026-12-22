"""Dog-legged stair detailing: the flights' bars as the staircase details them, the landing's bars across its whole breadth and along
over the well (interpretation 182), the quantities, a plan of the stair, a section along each flight and one across the landing.

On plan x runs along flight 1 from the centre of the beam at the lower floor (flight 1's own x) and y across from the face of the
wall at flight 1's outer side. Flight 2's x runs back from the centre of the wall or beam at the landing's end, so its point x is
at L_1 - x on plan.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from app.engineering.drawing import DrawingModel, View
from app.engineering.rebar import bar_area
from app.modules.structural.domain import staircase_detailing as sd
from app.modules.structural.domain.dog_legged_stair import flight_input
from app.modules.structural.domain.staircase import BUILT_IN_DEPTH, Geometry, developed, section_area

if TYPE_CHECKING:
    from app.modules.structural.domain.dog_legged_stair import DogLeggedStairInput

WALL = 230.0  # drawn thickness of the walls the sides are built into


def breadth(inp: DogLeggedStairInput, rf: dict[str, Any]) -> float:
    """A flight's concrete breadth, the part built into the wall included."""
    return inp.width_mm + BUILT_IN_DEPTH * rf["flights"][0]["sides"]


def geometries(rf: dict[str, Any]) -> tuple[Geometry, Geometry]:
    return sd.geometry_of(rf["flights"][0]), sd.geometry_of(rf["flights"][1])


def _positions(B: float, c: float, dia: float, s: float) -> list[float]:
    """The bars across a flight from its outer edge, the first at the cover."""
    return [c + dia / 2.0 + i * s for i in range(sd.count(B, c, dia, s))]


def well_bars(inp: DogLeggedStairInput, rf: dict[str, Any]) -> dict[str, Any]:
    """The bars along the landing over the well, bottom and top: the denser flight's, as many as keep the gap between the flights'
    bars nearest the well within their spacing (interpretation 182)."""
    f1, f2 = rf["flights"]
    B, c, gap = breadth(inp, rf), f1["cover"], rf["gap"]

    def clear(key: str) -> float:
        """From flight 1's bar nearest the well to flight 2's."""
        return sum(B - _positions(B, c, f["dia"], f[key])[-1] for f in (f1, f2)) + gap

    main = max((f1, f2), key=lambda f: bar_area(f["dia"]) / f["spacing"])
    top = max((f1, f2), key=lambda f: bar_area(f["dia"]) / f["top_spacing"])
    out: dict[str, Any] = {"dia": main["dia"], "spacing": main["spacing"], "bend": main["bend"], "top_dia": top["dia"], "top_spacing": top["top_spacing"]}
    for key, s, what in (("spacing", main["spacing"], "count"), ("top_spacing", top["top_spacing"], "top_count")):
        out[what] = max(0, math.ceil(clear(key) / s - 1e-9) - 1)
    return out


def _landing_items(inp: DogLeggedStairInput, rf: dict[str, Any]) -> list[dict[str, Any]]:
    f1 = rf["flights"][0]
    g1, g2 = geometries(rf)
    c, gap, D = f1["cover"], rf["gap"], rf["shared"]
    whole = 2.0 * breadth(inp, rf) + gap - 2.0 * c
    leg = g1.t - 2.0 * c
    wb = well_bars(inp, rf)
    where = "over the well" if gap > 0 else "between the flights"
    items: list[dict[str, Any]] = []
    if wb["count"]:
        dia, bend = wb["dia"], wb["bend"]
        a = rf["landing"] + g1.w - 2.0 * c
        items.append(sd.item(f"Landing {where}, bottom bars along, T{dia} at {wb['spacing']:.0f}", "straight" + (", bent up into the support" if bend else ""),
                             dia, wb["count"], {"A": a} | ({"B": leg} if bend else {}), a + (leg - 2 * dia if bend else 0.0),
                             "A = from the landing's edge to its end, less the covers" + ("; B = t - 2 cover, one 90 deg bend" if bend else "")))
    if wb["top_count"]:
        dia = wb["top_dia"]
        t1, t2 = sd.top_bar_lengths(g1, c), sd.top_bar_lengths(g2, c)
        assert t1 is not None and t2 is not None
        a = max(t1[1], t2[0])
        items.append(sd.item(f"Landing {where}, top bars at its end, T{dia} at {wb['top_spacing']:.0f}", "L-bar, leg down into the support", dia,
                             wb["top_count"], {"A": a, "B": leg}, a + leg - 2 * dia,
                             "A + B - 2d; A = as the longer of the flights' at the landing's end, B = t - 2 cover"))
    dd, s = rf["dist_dia"], rf["dist_spacing"]
    reach = max(g.w + sd.TOP_EXTENT * g.span for g in (g1, g2))  # from the landing's end to the far ends of the top bars there
    for desc, run in (("bottom", D), ("under the top bars at its end", min(reach, D))):
        items.append(sd.item(f"Landing, distribution bars, {desc}, across its whole breadth, T{dd} at {s:.0f}", "straight", dd, sd.along(run - c, s),
                             {"A": whole}, whole, "A = 2 B + g - 2 cover"))
    return items


def bar_schedule(inp: DogLeggedStairInput, rf: dict[str, Any]) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    for k, frf in enumerate(rf["flights"], 1):
        own = sd.bar_schedule(flight_input(inp, k), frf, shared=("top" if k == 1 else "bottom", rf["shared"]))
        for it in own["items"]:
            desc = it["description"][0].lower() + it["description"][1:]
            desc = desc.replace("top landing" if k == 1 else "bottom landing", "mid landing")
            items.append(it | {"description": f"Flight {k}: {desc}"})
    items = sd.lettered(items + _landing_items(inp, rf))
    rows, total = sd.summary(items)
    B, gap = breadth(inp, rf), rf["gap"]
    ns = rf["flights"][0]["sides"]
    return {
        "member": inp.mark, "members": 1, "items": items, "summary": rows, "total_weight_kg": total, "stirrup_count": 0,
        "notes": [
            f"Two flights, each {B:.0f} mm broad" + (f" with its outer side built {BUILT_IN_DEPTH:.0f} mm into the wall" if ns else "")
            + f", and the mid landing {2 * B + gap:.0f} mm across" + (f" over a well of {gap:.0f} mm." if gap > 0 else "."),
            "The main bars are outermost at the soffit; the distribution bars lie on them, and under the top bars.",
            f"The landing's distribution bars run across its whole breadth over {rf['shared']:.0f} mm from its end; nearer the risers each "
            "flight has its own. Between the flights the landing has bars along at the flights' spacing (interpretation 182).",
            "Below the mid landing flight 1's bars and the landing's cross, each running L_d past the kink of the soffit.",
            "Lengths along the faces, the shallow cranks at the kinks not deducted. Cutting lengths to IS 2502:1963 practice, rounded up to 5 mm. "
            "Unit mass from 7850 kg/m3; no wastage.",
        ],
    }


def quantities(inp: DogLeggedStairInput, rf: dict[str, Any], bbs: dict[str, Any]) -> dict[str, Any]:
    """The stair's take-off: each flight's waist, steps and part of the landing between the faces of its supports, and the landing
    over the well; the soffits, the risers, the open sides of the flights and the landing's edge at the well formed; the steel from
    the schedule."""
    W, gap, Lm = inp.width_mm, rf["gap"], rf["landing"]
    B = breadth(inp, rf)
    ns = rf["flights"][0]["sides"]
    concrete = formwork = 0.0
    g1, g2 = geometries(rf)
    for k, g in enumerate((g1, g2), 1):
        assert g.faces is not None
        lo, hi = g.faces
        area = section_area(g, lo, hi)
        inner = section_area(g, lo, g.xk2) if k == 1 else section_area(g, g.xk1, hi)  # the side at the well, to the line of the risers
        concrete += area * B
        formwork += developed(g, lo, hi, g.sk1, g.sk2) * W + g.n * g.R * W + (1 - ns) * area + inner
    concrete += Lm * gap * g1.t
    formwork += Lm * gap + gap * g1.t
    concrete *= 1e-9
    formwork *= 1e-6
    steel = bbs["total_weight_kg"]
    assert g1.faces is not None
    return {
        "length_m": round((g1.faces[1] - g1.faces[0]) / 1000.0, 3),
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round(formwork, 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / concrete, 1) if concrete > 0 else None,
        "basis": [
            "Each flight's waist, steps and part of the landing between the faces of its supports, and the landing over the well; the slab "
            "over the beams and the wall is measured with them.",
            "Formwork to the soffits, the risers, the open sides of the flights (at the well, up to the line of the risers) and the landing's "
            "edge at the well.",
            "Steel from the bar bending schedule.",
        ],
    }


def _plan(view: View, inp: DogLeggedStairInput, rf: dict[str, Any]) -> None:
    g1, g2 = geometries(rf)
    assert g1.faces is not None and g2.faces is not None
    W, gap, T = inp.width_mm, rf["gap"], inp.tread_mm
    e = BUILT_IN_DEPTH * rf["flights"][0]["sides"]
    y2, top = W + gap, 2.0 * W + gap  # flight 2's inner edge, its outer face
    xr, xw, xe = g1.xk2, g1.faces[1], g1.x_end  # the line of the risers at the landing, the face of its support, the support's far edge
    x2 = g1.span - g2.xk2  # flight 2's last riser, at the face of the beam at the upper floor
    th = max(xe, top) / 45.0
    # the concrete: the flights to the line of the risers, the landing to the face of its support
    view.rect(g1.faces[0], -e, xr - g1.faces[0], W + e, "concrete")
    view.rect(x2, y2, xr - x2, W + e, "concrete")
    view.rect(xr, -e, xw - xr, top + 2 * e, "concrete")
    for i in range(1, g1.n - 1):
        view.line(g1.xk1 + i * T, 0.0, g1.xk1 + i * T, W, "concrete")
    for i in range(1, g2.n - 1):
        x = g1.span - (g2.xk1 + i * T)
        view.line(x, y2, x, top, "concrete")
    # the supports: the beams at the floors, the wall or beam at the landing's end, the walls the sides are built into
    view.rect(g1.x_start, -e, g1.w, W + e, "support")
    view.rect(x2 - g2.w, y2, g2.w, W + e, "support")
    view.rect(xw, -e, xe - xw, top + 2 * e, "support")
    if e:
        view.rect(g1.x_start, -WALL, xe - g1.x_start, WALL, "support")
        view.rect(g1.x_start, top, xe - g1.x_start, WALL, "support")
    # the way up, from flight 1 round the landing to flight 2
    xm = xr + 0.3 * (xw - xr)
    path = [(g1.xk1 + 0.5 * T, 0.5 * W), (xm, 0.5 * W), (xm, y2 + 0.5 * W), (x2 + 0.5 * T, y2 + 0.5 * W)]
    view.polyline(path, closed=False, layer="centerline")
    ax, ay = path[-1]
    view.polyline([(ax + 0.6 * T, ay + 0.25 * T), (ax, ay), (ax + 0.6 * T, ay - 0.25 * T)], closed=False, layer="centerline")
    view.text(g1.xk1 + 0.5 * T, 0.5 * W + 0.8 * th, "UP", th)
    view.text(0.5 * (g1.xk1 + xr), 0.25 * W, f"flight 1, {g1.n} risers", th, anchor="middle")
    view.text(0.5 * (x2 + xr), y2 + 0.75 * W, f"flight 2, {g2.n} risers", th, anchor="middle")
    view.text(xr + 0.65 * (xw - xr), 0.5 * top - 0.5 * th, "landing", th, anchor="middle")
    # dimensions
    view.dim(xe, 0.0, xe, W, 2.0 * th, f"W = {W:.0f}", th)
    if gap > 0:
        view.dim(xe, W, xe, y2, 2.0 * th, f"g = {gap:.0f}", th)
    view.dim(xe, y2, xe, top, 2.0 * th, f"W = {W:.0f}", th)
    low = -WALL if e else 0.0
    view.dim(g1.xk1, low, xr, low, -1.6 * th, f"G1 = {g1.n - 1} x {T:.0f} = {g1.going:.0f}", th)
    view.dim(xr, low, xw, low, -1.6 * th, f"Lm = {rf['landing']:.0f}", th)
    high = top + (WALL if e else 0.0)
    view.dim(x2, high, xr, high, 1.6 * th, f"G2 = {g2.n - 1} x {T:.0f} = {g2.going:.0f}", th)


def _across(view: View, inp: DogLeggedStairInput, rf: dict[str, Any]) -> None:
    """Across the landing, clear of the top bars at its end: the flights' bars end on, the bars over the well, the distribution bar
    across the whole breadth, the walls the sides are built into."""
    f1, f2 = rf["flights"]
    g1, _ = geometries(rf)
    B, gap, t, c = breadth(inp, rf), rf["gap"], g1.t, f1["cover"]
    whole = 2.0 * B + gap
    e = BUILT_IN_DEPTH * f1["sides"]
    th = max(whole, 4 * t) / 40.0
    view.rect(0.0, 0.0, whole, t, "concrete")
    if e:
        view.rect(-(WALL - e), -0.5 * sd.SUPPORT_DEPTH, WALL, t + sd.SUPPORT_DEPTH, "support")
        view.rect(whole - e, -0.5 * sd.SUPPORT_DEPTH, WALL, t + sd.SUPPORT_DEPTH, "support")
    ys1 = _positions(B, c, f1["dia"], f1["spacing"])
    ys2 = [whole - y for y in _positions(B, c, f2["dia"], f2["spacing"])]
    for y in ys1:
        view.circle(y, c + f1["dia"] / 2.0, f1["dia"] / 2.0, "rebar")
    for y in ys2:
        view.circle(y, c + f2["dia"] / 2.0, f2["dia"] / 2.0, "rebar")
    wb = well_bars(inp, rf)
    m = wb["count"]
    for j in range(1, m + 1):
        y = ys1[-1] + j * (ys2[-1] - ys1[-1]) / (m + 1)
        view.circle(y, c + wb["dia"] / 2.0, wb["dia"] / 2.0, "rebar")
    dd = rf["dist_dia"]
    z = c + max(f1["dia"], f2["dia"]) + dd / 2.0
    view.line(c, z, whole - c, z, "stirrup")
    view.dim(e, t, e + inp.width_mm, t, 1.6 * th, f"W = {inp.width_mm:.0f}", th)
    if gap > 0:
        view.dim(B, t, B + gap, t, 1.6 * th, f"g = {gap:.0f}", th)
    view.dim(B + gap, t, whole - e, t, 1.6 * th, f"W = {inp.width_mm:.0f}", th)
    view.dim(whole, 0.0, whole, t, 1.4 * th, f"t = {t:.0f}", th)
    view.leader(ys1[1] if len(ys1) > 1 else ys1[0], c + f1["dia"] / 2.0, 0.15 * whole, -2.4 * th, f"T{f1['dia']} @ {f1['spacing']:.0f} (flight 1's)", th)
    view.leader(ys2[1] if len(ys2) > 1 else ys2[0], c + f2["dia"] / 2.0, 0.75 * whole, -2.4 * th, f"T{f2['dia']} @ {f2['spacing']:.0f} (flight 2's)", th)
    view.leader(0.3 * whole, z, 0.4 * whole, -4.6 * th, f"T{dd} @ {rf['dist_spacing']:.0f} across the landing", th)


def drawing(inp: DogLeggedStairInput, rf: dict[str, Any]) -> dict[str, Any]:
    g1, g2 = geometries(rf)
    f1, f2 = rf["flights"]
    n1, n2 = inp.flights
    model = DrawingModel(f"Dog-legged stair {inp.mark}: reinforcement details")
    _plan(model.view("plan", "Plan of the stair", "to scale"), inp, rf)
    sd.section_view(model.view("section_1", "Section along flight 1, up to the mid landing", "to scale"), g1, f1)
    sd.section_view(model.view("section_2", "Section along flight 2, from the mid landing", "to scale"), g2, f2)
    _across(model.view("across", "Section across the landing", "to scale"), inp, rf)
    model.notes = [
        f"Concrete M{inp.fck}; bars Fe {inp.fy}. Clear cover {f1['cover']:.0f} mm.",
        f"{inp.risers} risers of {inp.riser:.1f} mm: {n1} up to the mid landing at {n1 * inp.riser:.0f} mm and {n2} on to the floor; treads of "
        f"{inp.tread_mm:.0f} mm, the steps cast on the waist.",
        "Each flight spans with its part of the landing from the beam at its floor to the wall or beam at the landing's end.",
        f"The landing's distribution bars run across its whole breadth over {rf['shared']:.0f} mm from its end; nearer the risers each flight "
        "has its own.",
        "Below the mid landing flight 1's bars and the landing's cross, each running L_d past the kink of the soffit.",
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()
