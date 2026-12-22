"""Open-well stair detailing: the flights' bars as the staircase details them, their distribution bars left out over the quarter
landings' level soffits where the other flight's main bars stand in (interpretation 188), the quantities with each landing once, a
plan of the stair and a section along each flight.

On plan x runs along flight 1 from the centre of the beam at the lower floor (flight 1's own x) and y across from the face of the
wall or beam at flight 1's outer side. Flight 2's x runs up the stair hall from the centre of that wall or beam, so its point x is at
y = x - w / 2 on plan; flight 3's x runs back from the centre of the wall or beam at the landings' end, so its point x is at
L_1 - x on plan.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.engineering.drawing import DrawingModel, View
from app.modules.structural.domain import staircase_detailing as sd
from app.modules.structural.domain.open_well_stair import flight_input
from app.modules.structural.domain.staircase import BUILT_IN_DEPTH, Geometry, developed, section_area

if TYPE_CHECKING:
    from app.modules.structural.domain.open_well_stair import OpenWellStairInput

NAMES = {1: {"top": "landing 1"}, 2: {"bottom": "landing 1", "top": "landing 2"}, 3: {"bottom": "landing 2"}}


def geometries(rf: dict[str, Any]) -> list[Geometry]:
    return [sd.geometry_of(f) for f in rf["flights"]]


def built_in(rf: dict[str, Any]) -> float:
    """How far each flight's outer side runs into the wall."""
    return BUILT_IN_DEPTH * rf["flights"][0]["sides"]


def level_soffits(g: Geometry) -> dict[str, float]:
    """The lengths of the quarter landings' level soffits from the slab's ends to the soffit's kinks, where the other flight's main
    bars run across."""
    out: dict[str, float] = {}
    if g.sk1 is not None:
        out["bottom"] = g.sk1 - g.x_start
    if g.sk2 is not None:
        out["top"] = g.x_end - g.sk2
    return out


def bar_schedule(inp: OpenWellStairInput, rf: dict[str, Any]) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    for k, (frf, g) in enumerate(zip(rf["flights"], geometries(rf), strict=True), 1):
        own = sd.bar_schedule(flight_input(inp, k), frf, shared=level_soffits(g), shared_top=False)
        for it in own["items"]:
            desc = it["description"][0].lower() + it["description"][1:]
            for end, name in NAMES[k].items():
                desc = desc.replace(f"the {end} landing", name).replace(f"{end} landing", name)
            items.append(it | {"description": f"Flight {k}: {desc}"})
    items = sd.lettered(items)
    rows, total = sd.summary(items)
    e = built_in(rf)
    outer = {x["landing"]: x["outer"] for x in rf["landings"]}
    return {
        "member": inp.mark, "members": 1, "items": items, "summary": rows, "total_weight_kg": total, "stirrup_count": 0,
        "notes": [
            f"Three flights, each {inp.width_mm + e:.0f} mm broad" + (f" with its outer side built {BUILT_IN_DEPTH:.0f} mm into the wall" if e else "")
            + f", round a well; the quarter landings {inp.width_mm:.0f} mm square.",
            "The main bars are outermost at the soffit; the distribution bars lie on them, and under the top bars.",
            f"In each quarter landing the two flights' main bars cross: outermost flight {outer[1]}'s in landing 1 and flight {outer[2]}'s in "
            "landing 2, the other flight's on them. The flights' distribution bars stop at the landings' level soffits, where the other "
            "flight's main bars stand in (interpretation 188).",
            "Below each landing the bars of the flight spanning on to it and the landing's cross, each running L_d past the kink of the soffit.",
            "Lengths along the faces, the shallow cranks at the kinks not deducted. Cutting lengths to IS 2502:1963 practice, rounded up to 5 mm. "
            "Unit mass from 7850 kg/m3; no wastage.",
        ],
    }


def quantities(inp: OpenWellStairInput, rf: dict[str, Any], bbs: dict[str, Any]) -> dict[str, Any]:
    """The stair's take-off (interpretation 189): each flight's waist, steps and landings between the faces of its supports, each
    quarter landing once (with the flight spanning on to it: the other's part over it left out); a built-in side's strip beside a
    landing lies over the wall carrying the other flight's end and is measured with it, as are the ends; the soffits and the risers
    formed, and the flights' sides between the landings and the floors' beams; the steel from the schedule."""
    W = inp.width_mm
    B = W + built_in(rf)
    ns = rf["flights"][0]["sides"]
    gs = geometries(rf)
    concrete = formwork = 0.0
    for k, g in enumerate(gs, 1):
        assert g.faces is not None
        lo, hi = g.faces
        concrete += section_area(g, lo, hi) * B
        formwork += developed(g, lo, hi, g.sk1, g.sk2) * W + g.n * g.R * W
        a, b = (lo if k == 1 else g.xk1), (hi if k == 3 else g.xk2)  # the flight between the lines of its landings' risers
        formwork += (2 - ns) * section_area(g, a, b)
        if g.lb > 0:  # its part over the landing at its bottom, which the flight spanning on to it measures, its built-in strip with it
            concrete -= section_area(g, lo, g.xk1) * B
            formwork -= (g.xk1 - lo) * W
        if g.lt > 0:  # its built-in strip beside the landing at its top, over the next flight's end support
            concrete -= section_area(g, g.xk2, hi) * (B - W)
    concrete *= 1e-9
    formwork *= 1e-6
    steel = bbs["total_weight_kg"]
    g1 = gs[0]
    assert g1.faces is not None
    return {
        "length_m": round((g1.faces[1] - g1.faces[0]) / 1000.0, 3),
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round(formwork, 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / concrete, 1) if concrete > 0 else None,
        "basis": [
            "Each flight's waist, steps and landings between the faces of its supports, each quarter landing once; the slab over the beams "
            "and walls is measured with them" + (", the built-in strips beside the landings too." if ns else "."),
            "Formwork to the soffits, the risers and the flights' sides between the landings and the floors' beams" + (", the outer sides "
            "built into the walls." if ns else ", both sides."),
            "Steel from the bar bending schedule.",
        ],
    }


def crossing_bars(inp: OpenWellStairInput, rf: dict[str, Any], k: int) -> dict[str, dict[str, Any]]:
    """For flight k's section: at each of its quarter landings, the other flight's main bars running across it."""
    out: dict[str, dict[str, Any]] = {}
    e = built_in(rf)
    for x in rf["landings"]:
        j = x["landing"]
        if k not in (j, j + 1):
            continue
        end, other = ("top", j + 1) if k == j else ("bottom", j)
        f = rf["flights"][other - 1]
        out[end] = {"dia": f["dia"], "spacing": f["spacing"], "breadth": inp.width_mm + e, "edge": e, "outer": x["outer"] == other,
                    "label": f"T{f['dia']} @ {f['spacing']:.0f} across, flight {other}'s"}
    return out


def _plan(view: View, inp: OpenWellStairInput, rf: dict[str, Any]) -> None:
    g1, g2, g3 = geometries(rf)
    assert g1.faces is not None and g3.faces is not None
    W, T, w = inp.width_mm, inp.tread_mm, inp.support_width_mm
    e = built_in(rf)
    G2 = g2.going
    y3, top = W + G2, 2.0 * W + G2  # flight 3's inner edge, its outer face
    xr, xw, xe = g1.xk2, g1.faces[1], g1.x_end  # the landings' inner edge, the face of the wall or beam at their end, its far face
    x3 = g1.span - g3.xk2  # flight 3's last riser, at the face of the beam at the upper floor
    th = max(xe, top) / 45.0
    # the concrete: flights 1 and 3 to the line of the risers, the landings and flight 2 between the walls or beams
    view.rect(g1.faces[0], -e, xr - g1.faces[0], W + e, "concrete")
    view.rect(x3, y3, xr - x3, W + e, "concrete")
    view.rect(xr, -e, xw - xr + e, top + 2 * e, "concrete")
    for i in range(1, g1.n - 1):
        view.line(g1.xk1 + i * T, 0.0, g1.xk1 + i * T, W, "concrete")
    for i in range(g2.n):
        y = g2.xk1 + i * T - w / 2.0
        view.line(xr, y, xw, y, "concrete")
    for i in range(1, g3.n - 1):
        x = g1.span - (g3.xk1 + i * T)
        view.line(x, y3, x, top, "concrete")
    # the supports: the beams at the floors, the walls or beams round the stair hall (along the whole hall where the sides are built in)
    view.rect(g1.x_start, -e, w, W + e, "support")
    view.rect(g1.span - g3.x_end, y3, w, W + e, "support")
    view.rect(xw, -w, xe - xw, top + 2 * w, "support")
    view.rect(g1.x_start if e else xr, -w, xw - (g1.x_start if e else xr), w, "support")
    view.rect(g1.span - g3.x_end if e else xr, top, xw - (g1.span - g3.x_end if e else xr), w, "support")
    # the way up, from flight 1 round the landings and flight 2 to flight 3
    xm = xr + 0.2 * (xw - xr)
    path = [(g1.xk1 + 0.5 * T, 0.5 * W), (xm, 0.5 * W), (xm, y3 + 0.5 * W), (x3 + 0.5 * T, y3 + 0.5 * W)]
    view.polyline(path, closed=False, layer="centerline")
    ax, ay = path[-1]
    view.polyline([(ax + 0.6 * T, ay + 0.25 * T), (ax, ay), (ax + 0.6 * T, ay - 0.25 * T)], closed=False, layer="centerline")
    view.text(g1.xk1 + 0.5 * T, 0.5 * W + 0.8 * th, "UP", th)
    view.text(0.5 * (g1.xk1 + xr), 0.25 * W, f"flight 1, {g1.n} risers", th, anchor="middle")
    view.text(0.5 * (x3 + xr), y3 + 0.75 * W, f"flight 3, {g3.n} risers", th, anchor="middle")
    xl = xr + 0.62 * (xw - xr)
    view.text(xl, W + 0.5 * G2 + 0.2 * th, "flight 2", th, anchor="middle")
    view.text(xl, W + 0.5 * G2 - 1.2 * th, f"{g2.n} risers", th, anchor="middle")
    view.text(xl, 0.5 * W - 0.5 * th, "landing 1", th, anchor="middle")
    view.text(xl, y3 + 0.5 * W - 0.5 * th, "landing 2", th, anchor="middle")
    view.text(xr - 0.3 * min(g1.going, g3.going), W + 0.5 * G2 - 0.5 * th, "well", th, anchor="middle")
    # dimensions
    view.dim(xe, 0.0, xe, W, 2.0 * th, f"W = {W:.0f}", th)
    view.dim(xe, W, xe, y3, 2.0 * th, f"g = {G2:.0f}", th)
    view.dim(xe, y3, xe, top, 2.0 * th, f"W = {W:.0f}", th)
    view.dim(g1.xk1, -w, xr, -w, -1.6 * th, f"G1 = {g1.n - 1} x {T:.0f} = {g1.going:.0f}", th)
    view.dim(xr, -w, xw, -w, -1.6 * th, f"{W:.0f}", th)
    view.dim(x3, top + w, xr, top + w, 1.6 * th, f"G3 = {g3.n - 1} x {T:.0f} = {g3.going:.0f}", th)
    view.dim(xr, top + w, xw, top + w, 1.6 * th, f"{W:.0f}", th)


def drawing(inp: OpenWellStairInput, rf: dict[str, Any]) -> dict[str, Any]:
    gs = geometries(rf)
    n1, n2, n3 = inp.flights
    R = inp.riser
    model = DrawingModel(f"Open-well stair {inp.mark}: reinforcement details")
    _plan(model.view("plan", "Plan of the stair", "to scale"), inp, rf)
    titles = ("Section along flight 1, up to landing 1", "Section along flight 2, between the landings", "Section along flight 3, from landing 2")
    for k, (g, frf, title) in enumerate(zip(gs, rf["flights"], titles, strict=True), 1):
        sd.section_view(model.view(f"section_{k}", title, "to scale"), g, frf, crossing_bars(inp, rf, k))
    outer = {x["landing"]: x["outer"] for x in rf["landings"]}
    model.notes = [
        f"Concrete M{inp.fck}; bars Fe {inp.fy}. Clear cover {rf['flights'][0]['cover']:.0f} mm.",
        f"{inp.risers} risers of {R:.1f} mm: {n1} up to landing 1 at {n1 * R:.0f} mm, {n2} up to landing 2 at {(n1 + n2) * R:.0f} mm and {n3} on "
        f"to the floor; treads of {inp.tread_mm:.0f} mm, the steps cast on the waist.",
        "Flights 1 and 3 span with their landings between the beams at the floors and the wall or beam at the landings' end; flight 2 with "
        "both landings between the walls or beams at their sides.",
        f"In landing 1 flight {outer[1]}'s main bars are outermost, in landing 2 flight {outer[2]}'s; the other flight's lie on them and stand "
        "in for the distribution bars.",
        "Below each landing the bars of the flight spanning on to it and the landing's cross, each running L_d past the kink of the soffit.",
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()
