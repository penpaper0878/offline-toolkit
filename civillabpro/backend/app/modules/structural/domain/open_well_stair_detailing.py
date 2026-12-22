"""Quarter-turn and open-well stair detailing: the flights' bars as the staircase details them, their distribution bars left out over
the quarter landings' level soffits where the other flight's main bars stand in (interpretation 188), the quantities with each landing
once, a plan of the stair and a section along each flight.

On plan x runs along flight 1 from the centre of the beam at the lower floor (flight 1's own x) and y across from the face of the
wall or beam at flight 1's outer side. Flight 2's x runs up the stair hall from the centre of that wall or beam, so its point x is at
y = x - w / 2 on plan; flight 3's x runs back from the centre of the wall or beam beyond landing 1, so its point x is at L_1 - x on
plan; flight 4's x runs back down the hall from the centre of the wall or beam beyond landing 2, so its point x is at y = B + w / 2 - x,
B the hall's breadth.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.engineering.drawing import DrawingModel, View
from app.modules.structural.domain import staircase_detailing as sd
from app.modules.structural.domain.open_well_stair import WORDS, flight_input
from app.modules.structural.domain.staircase import BUILT_IN_DEPTH, Geometry, developed, section_area

if TYPE_CHECKING:
    from app.modules.structural.domain.open_well_stair import OpenWellStairInput


def listing(items: list[str]) -> str:
    """"a", "a and b", "a, b and c"."""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def names(k: int, n: int) -> dict[str, str]:
    """Flight k's landings, of n flights: the one at its bottom and the one at its top."""
    return ({"bottom": f"landing {k - 1}"} if k > 1 else {}) | ({"top": f"landing {k}"} if k < n else {})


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
    N = len(rf["flights"])
    for k, (frf, g) in enumerate(zip(rf["flights"], geometries(rf), strict=True), 1):
        own = sd.bar_schedule(flight_input(inp, k), frf, shared=level_soffits(g), shared_top=False)
        for it in own["items"]:
            desc = it["description"][0].lower() + it["description"][1:]
            for end, name in names(k, N).items():
                desc = desc.replace(f"the {end} landing", name).replace(f"{end} landing", name)
            items.append(it | {"description": f"Flight {k}: {desc}"})
    items = sd.lettered(items)
    rows, total = sd.summary(items)
    e = built_in(rf)
    outer = {x["landing"]: x["outer"] for x in rf["landings"]}
    in_each = listing([f"flight {o}'s in landing {j}" for j, o in outer.items()])
    each = "the quarter landing" if N == 2 else "each quarter landing"
    return {
        "member": inp.mark, "members": 1, "items": items, "summary": rows, "total_weight_kg": total, "stirrup_count": 0,
        "notes": [
            f"{WORDS[N].capitalize()} flights, each {inp.width_mm + e:.0f} mm broad" + (f" with its outer side built {BUILT_IN_DEPTH:.0f} mm into the "
            "wall" if e else "") + (", at right angles; the quarter landing" if N == 2 else ", round a well; the quarter landings")
            + f" {inp.width_mm:.0f} mm square.",
            "The main bars are outermost at the soffit; the distribution bars lie on them, and under the top bars.",
            f"In {each} the two flights' main bars cross: outermost {in_each}, the other flight's on them. The flights' distribution bars "
            "stop at the " + ("landing's level soffit" if N == 2 else "landings' level soffits") + ", where the other flight's main bars "
            "stand in (interpretation 188).",
            f"Below {each.replace('quarter ', '')} the bars of the flight spanning on to it and the landing's cross, each running L_d past the kink of the soffit.",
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
    N = len(gs)
    concrete = formwork = 0.0
    for k, g in enumerate(gs, 1):
        assert g.faces is not None
        lo, hi = g.faces
        concrete += section_area(g, lo, hi) * B
        formwork += developed(g, lo, hi, g.sk1, g.sk2) * W + g.n * g.R * W
        a, b = (lo if k == 1 else g.xk1), (hi if k == N else g.xk2)  # the flight between the lines of its landings' risers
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


def _arrow(view: View, path: list[tuple[float, float]], size: float) -> None:
    """The way up and its arrowhead, pointing along the last leg."""
    view.polyline(path, closed=False, layer="centerline")
    (bx, by), (ax, ay) = path[-2], path[-1]
    length = ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5
    ux, uy = (ax - bx) / length, (ay - by) / length
    view.polyline([(ax - 0.6 * size * ux - 0.25 * size * uy, ay - 0.6 * size * uy + 0.25 * size * ux), (ax, ay),
                   (ax - 0.6 * size * ux + 0.25 * size * uy, ay - 0.6 * size * uy - 0.25 * size * ux)], closed=False, layer="centerline")


def _plan(view: View, inp: OpenWellStairInput, rf: dict[str, Any]) -> None:
    """Flight 1 runs along x; each flight after it turns left at a quarter landing: flight 2 along y, flight 3 back along x, flight 4
    back along y over the floor at flight 1's foot."""
    gs = geometries(rf)
    N = len(gs)
    g1, g2 = gs[0], gs[1]
    assert g1.faces is not None
    W, T, w = inp.width_mm, inp.tread_mm, inp.support_width_mm
    e = built_in(rf)
    G2 = g2.going
    xk1, xr, xw, xe = g1.xk1, g1.xk2, g1.faces[1], g1.x_end  # flight 1's first riser, landing 1's inner edge, the wall's faces
    y3, top = W + G2, 2.0 * W + G2  # with three or four flights: landing 2's inner edge, its outer face
    end2 = W + G2  # with two flights: flight 2's last riser, at the face of the beam at the upper floor
    x3 = g1.span - gs[2].xk2 if N >= 3 else 0.0  # flight 3's last riser
    xwest = g1.span - gs[2].faces[1] if N == 4 else 0.0  # with four flights: the face of the wall or beam beyond landing 3
    y4 = top + w / 2.0 - gs[3].xk2 if N == 4 else 0.0  # flight 4's last riser
    th = max(xe - min(0.0, xwest), top if N >= 3 else end2) / 45.0
    # the concrete: the flights between their landings' risers, the landings with the flights across the hall between them
    view.rect(xk1, -e, xr - xk1, W + e, "concrete")
    view.rect(xr, -e, xw - xr + e, (end2 + e) if N == 2 else (top + 2 * e), "concrete")
    if N >= 3:
        view.rect(x3, y3, xr - x3, W + e, "concrete")
    if N == 4:
        view.rect(xwest - e, y4, x3 - xwest + e, top + e - y4, "concrete")
    for i in range(1, g1.n - 1):
        view.line(xk1 + i * T, 0.0, xk1 + i * T, W, "concrete")
    for i in range(g2.n):
        y = g2.xk1 + i * T - w / 2.0
        view.line(xr, y, xw, y, "concrete")
    if N >= 3:
        for i in range(1, gs[2].n - 1):
            x = g1.span - (gs[2].xk1 + i * T)
            view.line(x, y3, x, top, "concrete")
    if N == 4:
        for i in range(gs[3].n):
            y = top + w / 2.0 - (gs[3].xk1 + i * T)
            view.line(xwest, y, x3, y, "concrete")
    # the supports: the beams at the floors, the walls or beams beyond the landings (along the flights where their sides are built in)
    view.rect(g1.x_start, -e, w, W + e, "support")
    view.rect(g1.x_start if e else xr, -w, xw - (g1.x_start if e else xr), w, "support")
    if N == 2:
        view.rect(xw, -w, xe - xw, ((end2 + w) if e else W) + w, "support")
        view.rect(xr, end2, xw - xr + e, w, "support")
    else:
        view.rect(xw, -w, xe - xw, top + 2 * w, "support")
    if N == 3:
        x_up = g1.span - gs[2].x_end
        view.rect(x_up, y3, w, W + e, "support")
        view.rect(x_up if e else xr, top, xw - (x_up if e else xr), w, "support")
    if N == 4:
        view.rect(xwest - e, top - gs[3].span, x3 - xwest + e, w, "support")
        if e:
            view.rect(xwest - w, top, xw - xwest + w, w, "support")
        else:
            view.rect(xr, top, xw - xr, w, "support")
            view.rect(xwest - w, top, x3 - xwest + w, w, "support")
        y_w = (top - gs[3].span + w) if e else y3
        view.rect(xwest - w, y_w, w, top - y_w, "support")
    # the way up, from flight 1 round the landings
    xm = xr + 0.2 * (xw - xr)
    path = [(xk1 + 0.5 * T, 0.5 * W), (xm, 0.5 * W)]
    if N == 2:
        path.append((xm, end2 - 0.5 * T))
    else:
        path.append((xm, y3 + 0.5 * W))
        if N == 3:
            path.append((x3 + 0.5 * T, y3 + 0.5 * W))
        else:
            xm4 = x3 - 0.2 * W
            path += [(xm4, y3 + 0.5 * W), (xm4, y4 + 0.5 * T)]
    _arrow(view, path, T)
    view.text(xk1 + 0.5 * T, 0.5 * W + 0.8 * th, "UP", th)
    view.text(0.5 * (xk1 + xr), 0.25 * W, f"flight 1, {g1.n} risers", th, anchor="middle")
    xl = xr + 0.62 * (xw - xr)
    view.text(xl, W + 0.5 * G2 + 0.2 * th, "flight 2", th, anchor="middle")
    view.text(xl, W + 0.5 * G2 - 1.2 * th, f"{g2.n} risers", th, anchor="middle")
    view.text(xl, 0.5 * W - 0.5 * th, "landing 1", th, anchor="middle")
    if N >= 3:
        view.text(0.5 * (x3 + xr), y3 + 0.75 * W, f"flight 3, {gs[2].n} risers", th, anchor="middle")
        view.text(xl, y3 + 0.5 * W - 0.5 * th, "landing 2", th, anchor="middle")
    if N == 3:
        view.text(xr - 0.3 * min(g1.going, gs[2].going), W + 0.5 * G2 - 0.5 * th, "well", th, anchor="middle")
    if N == 4:
        xl4 = x3 - 0.62 * W
        view.text(xl4, 0.5 * (y4 + y3) + 0.2 * th, "flight 4", th, anchor="middle")
        view.text(xl4, 0.5 * (y4 + y3) - 1.2 * th, f"{gs[3].n} risers", th, anchor="middle")
        view.text(xl4, y3 + 0.5 * W - 0.5 * th, "landing 3", th, anchor="middle")
        view.text(0.5 * (x3 + xr), W + 0.5 * G2 - 0.5 * th, "well", th, anchor="middle")
    # dimensions
    view.dim(xe, 0.0, xe, W, 2.0 * th, f"W = {W:.0f}", th)
    if N == 2:
        view.dim(xe, W, xe, end2, 2.0 * th, f"G2 = {g2.n - 1} x {T:.0f} = {G2:.0f}", th)
    else:
        view.dim(xe, W, xe, y3, 2.0 * th, f"g = {G2:.0f}", th)
        view.dim(xe, y3, xe, top, 2.0 * th, f"W = {W:.0f}", th)
    if N == 4:
        view.dim(xwest, -w, xk1, -w, -1.6 * th, f"{W:.0f}", th)
    view.dim(xk1, -w, xr, -w, -1.6 * th, f"G1 = {g1.n - 1} x {T:.0f} = {g1.going:.0f}", th)
    view.dim(xr, -w, xw, -w, -1.6 * th, f"{W:.0f}", th)
    if N >= 3:
        view.dim(x3, top + w, xr, top + w, 1.6 * th, f"G3 = {gs[2].n - 1} x {T:.0f} = {gs[2].going:.0f}", th)
        view.dim(xr, top + w, xw, top + w, 1.6 * th, f"{W:.0f}", th)
    if N == 4:
        view.dim(xwest, top + w, x3, top + w, 1.6 * th, f"{W:.0f}", th)
        view.dim(xwest - w, y4, xwest - w, y3, -2.0 * th, f"G4 = {gs[3].n - 1} x {T:.0f} = {gs[3].going:.0f}", th)


def section_title(k: int, n: int) -> str:
    if k == 1:
        return "Section along flight 1, up to landing 1"
    if k == n:
        return f"Section along flight {k}, from landing {k - 1}"
    return f"Section along flight {k}, " + ("between the landings" if n == 3 else f"between landings {k - 1} and {k}")


def drawing(inp: OpenWellStairInput, rf: dict[str, Any]) -> dict[str, Any]:
    gs = geometries(rf)
    ns = inp.risers_of_flights
    N = len(ns)
    R = inp.riser
    kind = "Quarter-turn" if N == 2 else "Open-well"
    model = DrawingModel(f"{kind} stair {inp.mark}: reinforcement details")
    _plan(model.view("plan", "Plan of the stair", "to scale"), inp, rf)
    for k, (g, frf) in enumerate(zip(gs, rf["flights"], strict=True), 1):
        sd.section_view(model.view(f"section_{k}", section_title(k, N), "to scale"), g, frf, crossing_bars(inp, rf, k))
    outer = {x["landing"]: x["outer"] for x in rf["landings"]}
    climbs = [f"{ns[0]} up to landing 1 at {ns[0] * R:.0f} mm"] + [
        f"{ns[j]} up to landing {j + 1} at {sum(ns[:j + 1]) * R:.0f} mm" for j in range(1, N - 1)]
    model.notes = [
        f"Concrete M{inp.fck}; bars Fe {inp.fy}. Clear cover {rf['flights'][0]['cover']:.0f} mm.",
        f"{inp.risers} risers of {R:.1f} mm: {', '.join(climbs)} and {ns[-1]} on to the floor; treads of {inp.tread_mm:.0f} mm, the steps cast "
        "on the waist.",
        f"Flight 1 spans with landing 1 from the beam at the lower floor to the wall or beam beyond the landing; flight {N} with landing {N - 1} "
        "from the wall or beam beyond it to the beam at the upper floor" + ("" if N == 2 else
        "; each flight between, with the landings at its ends, between the walls or beams beyond them") + ".",
        f"In landing 1 flight {outer[1]}'s main bars are outermost" + "".join(f", in landing {j} flight {o}'s" for j, o in outer.items() if j > 1)
        + "; the other flight's lie on them and stand in for the distribution bars.",
        ("Below the landing" if N == 2 else "Below each landing") + " the bars of the flight spanning on to it and the landing's cross, each running L_d past the kink of the soffit.",
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()
