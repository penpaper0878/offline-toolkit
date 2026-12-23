"""Pile cap detailing: bar bending schedule, quantities, plan and two sections. Top bars, where piles in tension bend the cap
upward, lie inside the bottom bars' legs and are bent down at both ends to the bottom mats; side-face bars run straight along each
face between the legs (interpretations 191 and 192). On three piles in a triangle: three bands of bars over the pairs of piles and
a mesh above them, cut to the cap's outline (interpretation 206)."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from app.engineering import polygon as pg
from app.engineering.drawing import DrawingModel, View
from app.engineering.rebar import bar_unit_weight
from app.modules.structural.domain.earthwork import basis, box, dig_of, earthwork

if TYPE_CHECKING:
    from app.modules.structural.domain.pile_cap import PileCapInput


def _ceil5(x: float) -> float:
    return math.ceil(x / 5.0 - 1e-9) * 5.0


def legs(reinf: dict[str, Any]) -> tuple[float, float]:
    """The outside heights of the bent-up legs: bars along L from the bottom cover to the top cover; bars along B sit on them."""
    D, c, dia = reinf["D"], reinf["cover"], reinf["dia"]
    return D - 2.0 * c, D - 2.0 * c - dia


def top_legs(reinf: dict[str, Any]) -> tuple[float, float]:
    """The outside heights of the top bars' legs, down to the bottom mats: top bars along L from the top cover, top bars along B
    from under them."""
    D, c, dia = reinf["D"], reinf["cover"], reinf["dia"]
    td = (reinf.get("top_l") or reinf.get("top_b") or {}).get("dia", dia)
    return D - 2.0 * c - 2.0 * dia, D - 2.0 * c - 2.0 * dia - td


def bar_schedule(inp: PileCapInput, reinf: dict[str, Any]) -> dict[str, Any]:
    L, B, c, dia = reinf["L"], reinf["B"], reinf["cover"], reinf["dia"]
    leg_l, leg_b = legs(reinf)
    top_l, top_b = top_legs(reinf)
    items: list[dict[str, Any]] = []

    def add(desc: str, shape: str, d: int, count: int, run: float, leg: float | None, formula: str) -> None:
        length = _ceil5(run + 2 * leg - 4 * d) if leg is not None else _ceil5(run)
        uw = bar_unit_weight(d)
        items.append({"mark": chr(ord("a") + len(items)), "description": desc, "shape": shape, "dia": d, "count": count,
                      "dims": {"A": round(run, 0), **({"B": round(leg, 0)} if leg is not None else {})}, "cutting_length_mm": length,
                      "total_length_m": round(count * length / 1000.0, 3), "unit_weight_kg_m": round(uw, 4),
                      "weight_kg": round(count * length / 1000.0 * uw, 2), "formula": formula})

    for desc, bars, run, leg in ((f"Bars along L, bottom layer, T{dia} at {reinf['along_l']['spacing']:.0f}", reinf["along_l"], L - 2 * c, leg_l),
                                 (f"Bars along B, on the bars along L, T{dia} at {reinf['along_b']['spacing']:.0f}", reinf["along_b"], B - 2 * c, leg_b)):
        add(desc, "bent up 90 deg both ends", dia, bars["count"], run, leg, "A + 2B - 2 x 2d (two 90 deg bends); A = side - 2 cover, B = leg to the top cover")
    for name, side, leg, where in (("L", L, top_l, "top layer"), ("B", B, top_b, "under the top bars along L")):
        top = reinf.get(f"top_{name.lower()}")
        if top:
            add(f"Top bars along {name}, {where}, T{top['dia']} at {top['spacing']:.0f}", "bent down 90 deg both ends", top["dia"], top["count"],
                side - 2 * (c + dia), leg, "A + 2B - 2 x 2d (two 90 deg bends); A = side - 2 (cover + phi), inside the bottom bars' legs; B = leg to "
                "the bottom mats")
    sf = reinf.get("side")
    if sf:
        for name, side, faces in (("L", L, "the two faces along L"), ("B", B, "the two faces along B")):
            add(f"Side-face bars along {name}, {sf['per_face']} on each of {faces}, T{sf['dia']}", "straight", sf["dia"], 2 * sf["per_face"],
                side - 2 * (c + dia), None, "A = side - 2 (cover + phi), between the bottom bars' legs")
    total = round(sum(i["weight_kg"] for i in items), 2)
    dias = sorted({i["dia"] for i in items})
    summary = [{"dia": d, "length_m": round(sum(i["total_length_m"] for i in items if i["dia"] == d), 2),
                "weight_kg": round(sum(i["weight_kg"] for i in items if i["dia"] == d), 2)} for d in dias]
    return {
        "member": inp.mark, "members": 1, "items": items, "summary": summary, "total_weight_kg": total, "stirrup_count": 0,
        "notes": [
            "Bars along L are the lower layer, resting on the pile heads; bars along B lie on them. Both are bent up at the ends to the top cover.",
            *(["Top bars along L are the top layer, those along B under them; inside the bottom bars' legs, bent down at both ends to the bottom "
               "mats."] if reinf.get("top_l") or reinf.get("top_b") else []),
            *([f"Side-face bars: {sf['per_face']} T{sf['dia']} on each face, spaced {sf['spacing']:.0f} up it, tied inside the bottom bars' legs "
               "(IS 456 Cl. 26.5.1.3)."] if sf else []),
            "Column bars or dowels into the cap are scheduled with the column; at least 0.5 percent of the column area (IS 456 Cl. 34.4.3).",
            "The piles' bars, continued into the cap, are scheduled with the piles.",
            "Cutting lengths to IS 2502:1963 practice, rounded up to 5 mm. Unit mass from 7850 kg/m3; no wastage.",
        ],
    }


def quantities(inp: PileCapInput, reinf: dict[str, Any], bbs: dict[str, Any], founding_mm: float | None = None) -> dict[str, Any]:
    """The take-off of the cap; with a founding depth no shallower than the cap, its earthwork too. The piles are not measured."""
    L, B, D = reinf["L"], reinf["B"], reinf["D"]
    concrete = L * B * D * 1e-9
    steel = bbs["total_weight_kg"]
    dig = dig_of(inp)
    ew = earthwork([box(0, L, 0, B)], [], concrete, [(inp.column_width_mm, inp.column_depth_mm, D)], founding_mm, dig)
    return {
        "length_m": round(L / 1000.0, 3),
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round(2.0 * (L + B) * D * 1e-6, 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / concrete, 1) if concrete > 0 else None,
        **ew.quantities(),
        "basis": ["Reinforced concrete of the cap, the pile heads within it not deducted; formwork to its four sides.",
                  *basis(ew, founding_mm, "the cap", dig=dig),
                  "The piles, cutting their heads to level and their bars are measured with the piles."],
    }


def _section(view: View, span: float, D: float, c: float, dia: float, col: float, piles: list[float], dp: float, emb: float, leg: float,
             across_n: int, across_s: float, pcc: float, margin: float) -> None:
    """A section through the cap: the levelling course, the piles' heads, the bars along the section bent up at both ends, the bars
    across seen end on, and the column with its bars."""
    th = max(span / 32.0, 0.12 * D)
    if pcc > 0:
        view.rect(-margin, -pcc, span + 2 * margin, pcc, "support")
    view.rect(0, 0, span, D, "concrete")
    below = max(1.2 * dp, 600.0)
    for x in piles:  # the pile heads, embedded in the cap
        x0 = span / 2 + x - dp / 2
        view.polyline([(x0, -pcc - below), (x0, emb), (x0 + dp, emb), (x0 + dp, -pcc - below)], closed=False, layer="support")
        view.line(span / 2 + x, -pcc - below, span / 2 + x, D + 0.3 * th, "centerline")
    yb = c + dia / 2
    view.polyline([(c + dia / 2, c + leg - dia / 2), (c + dia / 2, yb), (span - c - dia / 2, yb), (span - c - dia / 2, c + leg - dia / 2)], closed=False,
                  layer="rebar")
    for i in range(across_n):  # the bars across, seen end on, centred on the cap
        xa = span / 2 + (i - (across_n - 1) / 2.0) * across_s
        if c < xa < span - c:
            view.circle(xa, yb + dia, dia / 2, "rebar")
    stub = max(1.0 * D, 600.0)
    x0, x1 = (span - col) / 2, (span + col) / 2
    view.polyline([(x0, D), (x0, D + stub), (x1, D + stub), (x1, D)], closed=False, layer="concrete")
    for x in (x0 + 50, x1 - 50):  # column bars into the cap, on the bottom mats
        view.polyline([(x, D + stub), (x, yb + 1.5 * dia), (x + (-1 if x < span / 2 else 1) * 250, yb + 1.5 * dia)], closed=False, layer="stirrup")
    view.dim(0, -pcc, span, -pcc, -1.6 * th - below, f"{span:.0f}", th)
    view.dim(span, 0, span, D, 1.6 * th, f"D = {D:.0f}", th)
    if len(piles) > 1:
        xs = sorted(set(round(x, 3) for x in piles))
        for a, b in zip(xs, xs[1:], strict=False):
            view.dim(span / 2 + a, -pcc - below, span / 2 + b, -pcc - below, -0.6 * th, f"{b - a:.0f}", th)
    view.leader(x1 - 50, D + 0.6 * stub, x1 + 0.15 * span, D + 0.75 * stub, "column bars (with the column)", th)
    view.leader(span / 2 + piles[-1] + dp / 2, emb / 2, span / 2 + piles[-1] + dp / 2 + 0.12 * span, -0.6 * below, f"pile {dp:.0f} dia, {emb:.0f} into the cap",
                th)


def _top_dia(reinf: dict[str, Any]) -> float:
    return float((reinf.get("top_l") or reinf.get("top_b") or {}).get("dia", reinf["dia"]))


def _upper(view: View, reinf: dict[str, Any], span: float, along: dict[str, Any] | None, across: dict[str, Any] | None, y_along: float,
           y_across: float) -> None:
    """The top bars along the section, inside the bottom bars' legs and bent down to the bottom mats; the top bars across, seen end
    on; and the side-face bars on the faces the section cuts, between the legs."""
    D, c, dia = reinf["D"], reinf["cover"], reinf["dia"]
    th = max(span / 32.0, 0.12 * D)
    stub = max(1.0 * D, 600.0)
    td = _top_dia(reinf)
    if along:
        x0, y0 = c + dia + td / 2, c + 2 * dia + td / 2
        view.polyline([(x0, y0), (x0, y_along), (span - x0, y_along), (span - x0, y0)], closed=False, layer="rebar")
        view.leader(0.3 * span, y_along, -0.06 * span, D + 0.3 * stub, f"{along['label']} top, bent down", th)
    if across:
        for i in range(across["count"]):
            xa = span / 2 + (i - (across["count"] - 1) / 2.0) * across["spacing"]
            if c < xa < span - c:
                view.circle(xa, y_across, td / 2, "rebar")
    sf = reinf.get("side")
    if sf:
        xs = c + dia + sf["dia"] / 2
        ys = [sf["low"] + (i + 1) * sf["spacing"] for i in range(sf["per_face"])]
        for y in ys:
            view.circle(xs, y, sf["dia"] / 2, "rebar")
            view.circle(span - xs, y, sf["dia"] / 2, "rebar")
        view.leader(xs, ys[0], -0.06 * span, ys[0] - 0.2 * D, f"side-face bars {sf['label']}", th)


def drawing(inp: PileCapInput, reinf: dict[str, Any]) -> dict[str, Any]:
    L, B, D, c, dia = reinf["L"], reinf["B"], reinf["D"], reinf["cover"], reinf["dia"]
    bc, dc, dp = inp.column_width_mm, inp.column_depth_mm, reinf["pile_dia"]
    al, ab = reinf["along_l"], reinf["along_b"]
    piles = reinf["piles"]
    dig = dig_of(inp)
    pcc, margin = dig.pcc_thickness, dig.pcc_margin
    model = DrawingModel(f"Pile cap {inp.mark}: reinforcement details")

    # ------------------------------------------------------------------ plan: L along x, B along y, origin at the cap's corner
    plan = model.view("plan", "Plan", "to scale")
    th = max(L, B) / 28.0
    plan.rect(0, 0, L, B, "concrete")
    for k, (x, y) in enumerate(piles):
        plan.circle(L / 2 + x, B / 2 + y, dp / 2, "support", filled=False)
        plan.text(L / 2 + x, B / 2 + y - 0.3 * th, f"P{k + 1}", 0.8 * th, "middle")
    plan.rect((L - dc) / 2, (B - bc) / 2, dc, bc, "support")
    plan.line(-0.3 * th, B / 2, L + 0.3 * th, B / 2, "centerline")
    plan.line(L / 2, -0.3 * th, L / 2, B + 0.3 * th, "centerline")
    yb, xb = B / 2 + min(y for _, y in piles), L / 2 + min(x for x, _ in piles)  # a bar of each layer over the first row of piles
    plan.line(c, yb, L - c, yb, "rebar")  # a bar along L
    plan.line(xb, c, xb, B - c, "rebar")  # a bar along B
    plan.leader(0.62 * L, yb, 0.72 * L, -1.2 * th, f"{al['label']} along L, bent up at the ends", th)
    plan.leader(xb, 0.8 * B, 0.08 * L, B + 1.2 * th, f"{ab['label']} along B, bent up at the ends", th)
    plan.leader(L / 2 + dc / 2, B / 2 + bc / 2, L / 2 + dc / 2 + 0.12 * L, B / 2 + bc / 2 + 0.12 * B, f"column {bc:.0f} x {dc:.0f}", th)
    plan.dim(0, 0, L, 0, -2.6 * th, f"L = {L:.0f}", th)
    plan.dim(0, 0, 0, B, -2.6 * th, f"B = {B:.0f}", th)
    xs = sorted(set(round(x, 3) for x, _ in piles))
    for a, b in zip(xs, xs[1:], strict=False):
        plan.dim(L / 2 + a, B, L / 2 + b, B, 2.2 * th, f"{b - a:.0f}", th)
    ys = sorted(set(round(y, 3) for _, y in piles))
    for a, b in zip(ys, ys[1:], strict=False):
        plan.dim(L, B / 2 + a, L, B / 2 + b, 2.2 * th, f"{b - a:.0f}", th)

    leg_l, leg_b = legs(reinf)
    sec_l = model.view("section_l", "Section along L", "to scale")
    _section(sec_l, L, D, c, dia, dc, sorted(set(round(x, 3) for x, _ in piles)), dp, reinf["embedment"], leg_l, ab["count"], ab["spacing"], pcc, margin)
    _upper(sec_l, reinf, L, reinf.get("top_l"), reinf.get("top_b"), D - c - 0.5 * _top_dia(reinf), D - c - 1.5 * _top_dia(reinf))
    sec_b = model.view("section_b", "Section along B", "to scale")
    _section(sec_b, B, D, c + dia, dia, bc, sorted(set(round(y, 3) for _, y in piles)), dp, reinf["embedment"], leg_b, al["count"], al["spacing"], pcc, margin)
    _upper(sec_b, reinf, B, reinf.get("top_b"), reinf.get("top_l"), D - c - 1.5 * _top_dia(reinf), D - c - 0.5 * _top_dia(reinf))
    model.notes = [
        f"Concrete M{inp.fck}; bars Fe {inp.fy}. Clear cover {c:.0f} mm.",
        f"Piles {dp:.0f} mm in diameter, embedded {reinf['embedment']:.0f} mm in the cap; cut their heads to level and clean them before casting.",
        "Bars along L in the bottom layer, above the pile heads; bars along B on them. All bent up at the ends to the top cover.",
        *(["Top bars inside the bottom bars' legs, along L the top layer and along B under them, bent down at both ends to the bottom mats."]
          if reinf.get("top_l") or reinf.get("top_b") else []),
        *([f"Side-face bars {reinf['side']['label']}, straight along each face between the bottom bars' legs."] if reinf.get("side") else []),
        *([f"Cast the cap on a {pcc:.0f} mm levelling course."] if pcc > 0 else []),
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()


# ---------------------------------------------------------------------- three piles in a triangle (interpretation 206)

def _poly(reinf: dict[str, Any]) -> pg.Polygon:
    return tuple((float(nx), float(ny), float(d)) for nx, ny, d in reinf["outline"])


def _piles(reinf: dict[str, Any]) -> list[tuple[float, float]]:
    return [(float(x), float(y)) for x, y in reinf["piles"]]


def band_leg(reinf: dict[str, Any], k: int) -> float:
    """The outside height of the legs of band k: the lowest band from the bottom cover to the top cover, each above it one bar
    less."""
    return reinf["D"] - 2.0 * reinf["cover"] - k * reinf["dia"]


def mesh_positions(lo: float, hi: float, cover: float, dia: float, s: float) -> list[float]:
    """The mesh bars across an extent lo to hi, at the spacing, centred within the cover."""
    usable = hi - lo - 2.0 * cover - dia
    if usable < 0:
        return []
    n = math.floor(usable / s + 1e-9) + 1
    first = lo + cover + dia / 2.0 + (usable - (n - 1) * s) / 2.0
    return [first + i * s for i in range(n)]


def mesh_runs(reinf: dict[str, Any], along: str) -> list[float]:
    """Straight lengths of the mesh bars along L (or B), each cut to the cap's outline less the cover; bars that would be shorter
    than 300 mm are left out."""
    poly, c, m = _poly(reinf), reinf["cover"], reinf["mesh"]
    inner = pg.inset(poly, c)
    x0, x1, y0, y1 = pg.extent(poly)
    lo, hi, (ux, uy) = (y0, y1, (0.0, 1.0)) if along == "L" else (x0, x1, (1.0, 0.0))
    runs = [pg.chord(inner, ux, uy, at) for at in mesh_positions(lo, hi, c, m["dia"], m["spacing"])]
    return [r for r in runs if r >= 300.0]


def _rows(items: list[dict[str, Any]], desc: str, dia: int, runs: list[float], leg: float | None, rule: str, which: str = "up") -> None:
    """A row of the schedule for a set of bars, of varying length scheduled at its mean (as the trapezoidal footing's)."""
    if not runs:
        return
    count = len(runs)
    lengths = [r + 2 * leg - 4 * dia if leg is not None else r for r in runs]
    length = _ceil5(sum(lengths) / count)
    lo, hi = min(runs), max(runs)
    varying = hi - lo > 0.5
    dims: dict[str, float] = {"A": round(sum(runs) / count, 0)}
    if varying:
        dims |= {"A1": round(lo, 0), "A2": round(hi, 0)}
    if leg is not None:
        dims["B"] = round(leg, 0)
    uw = bar_unit_weight(dia)
    shape = (f"bent {which} 90 deg both ends" if leg is not None else "straight") + (", varying length" if varying else "")
    items.append({"mark": chr(ord("a") + len(items)), "description": desc, "shape": shape, "dia": dia, "count": count, "dims": dims,
                  "cutting_length_mm": length, "total_length_m": round(count * length / 1000.0, 3), "unit_weight_kg_m": round(uw, 4),
                  "weight_kg": round(count * length / 1000.0 * uw, 2),
                  "formula": rule + ("; the set's mean" if varying else "") + ("; cutting length A + 2B - 2 x 2d (two 90 deg bends)" if leg is not None else "")})


def triangle_bar_schedule(inp: PileCapInput, reinf: dict[str, Any]) -> dict[str, Any]:
    from app.modules.structural.domain import pile_cap_triangle as tri

    poly, ps, c, dia = _poly(reinf), _piles(reinf), reinf["cover"], reinf["dia"]
    bands, mesh, sf = reinf["bands"], reinf["mesh"], reinf.get("side")
    items: list[dict[str, Any]] = []
    layers = ("the lowest layer", "on it", "the highest")
    for k in range(3):
        runs = [hi - lo for lo, hi in tri.band_runs(poly, ps, k, bands["count"], bands["spacing"], c)]
        _rows(items, f"Band over {tri.SIDE_NAMES[k]}, {layers[k]}, T{dia} at {bands['spacing']:.0f}", dia, runs, band_leg(reinf, k),
              "A = the bar's length within the cap's outline less the cover; B = leg to the top cover")
    for along in ("L", "B"):
        _rows(items, f"Mesh along {along}, above the bands, T{mesh['dia']} at {mesh['spacing']:.0f}", mesh["dia"], mesh_runs(reinf, along), None,
              "A = the cap's width at the bar less the cover each end")
    if sf:
        lengths = pg.edge_lengths(pg.inset(poly, c + dia))
        _rows(items, f"Side-face bars, {sf['per_face']} on each of the three long faces, T{sf['dia']}", sf["dia"], [lengths[i] for i in (0, 2, 4)
              for _ in range(sf["per_face"])], None, "A = the face less (cover + phi) at each end")
        _rows(items, f"Side-face bars, {sf['per_face']} on each of the three cut corners, T{sf['dia']}", sf["dia"], [lengths[i] for i in (1, 3, 5)
              for _ in range(sf["per_face"])], None, "A = the face less (cover + phi) at each end")
    total = round(sum(i["weight_kg"] for i in items), 2)
    dias = sorted({i["dia"] for i in items})
    summary = [{"dia": d, "length_m": round(sum(i["total_length_m"] for i in items if i["dia"] == d), 2),
                "weight_kg": round(sum(i["weight_kg"] for i in items if i["dia"] == d), 2)} for d in dias]
    return {
        "member": inp.mark, "members": 1, "items": items, "summary": summary, "total_weight_kg": total, "stirrup_count": 0,
        "notes": [
            "Three bands of bars, one over each pair of piles and alike: over P1-P2 the lowest layer, on the pile heads; over P2-P3 on it; over "
            "P3-P1 the highest. Each bar is parallel to its side, bent up at the ends to the top cover, and cut to the cap's outline.",
            "The mesh lies above the bands, the bars along L under those along B, straight and cut to the outline. A set of varying length is "
            "scheduled at its mean length A, from A1 to A2.",
            *([f"Side-face bars: {sf['per_face']} T{sf['dia']} on each of the six faces, spaced {sf['spacing']:.0f} up it (IS 456 Cl. 26.5.1.3)."]
              if sf else []),
            "Column bars or dowels into the cap are scheduled with the column; at least 0.5 percent of the column area (IS 456 Cl. 34.4.3).",
            "The piles' bars, continued into the cap, are scheduled with the piles.",
            "Cutting lengths to IS 2502:1963 practice, rounded up to 5 mm. Unit mass from 7850 kg/m3; no wastage.",
        ],
    }


def triangle_quantities(inp: PileCapInput, reinf: dict[str, Any], bbs: dict[str, Any], founding_mm: float | None = None) -> dict[str, Any]:
    """The take-off of the cap on three piles: its plan's area and perimeter; the levelling course beyond its six sides."""
    poly, D = _poly(reinf), reinf["D"]
    concrete = pg.area(poly) * D * 1e-9
    steel = bbs["total_weight_kg"]
    dig = dig_of(inp)
    ew = earthwork([poly], [], concrete, [(inp.column_width_mm, inp.column_depth_mm, D)], founding_mm, dig)
    return {
        "length_m": round(reinf["L"] / 1000.0, 3),
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round(pg.perimeter(poly) * D * 1e-6, 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / concrete, 1) if concrete > 0 else None,
        **ew.quantities(),
        "basis": ["Reinforced concrete of the cap, a triangle with its corners cut, the pile heads within it not deducted; formwork to its six sides.",
                  *basis(ew, founding_mm, "the cap", dig=dig),
                  "The piles, cutting their heads to level and their bars are measured with the piles."],
    }


def triangle_drawing(inp: PileCapInput, reinf: dict[str, Any]) -> dict[str, Any]:
    from app.modules.structural.domain import pile_cap_triangle as tri

    poly, ps = _poly(reinf), _piles(reinf)
    D, c, dia, dp = reinf["D"], reinf["cover"], reinf["dia"], reinf["pile_dia"]
    bc, dc = inp.column_width_mm, inp.column_depth_mm
    dig = dig_of(inp)
    pcc, margin = dig.pcc_thickness, dig.pcc_margin
    bands, mesh = reinf["bands"], reinf["mesh"]
    md = mesh["dia"]
    x0, x1, y0, y1 = pg.extent(poly)
    L, B = x1 - x0, y1 - y0
    ox, oy = -x0, -y0  # the column's centre in the plan's frame, its origin at the outline's lower left
    inner = pg.inset(poly, c)
    model = DrawingModel(f"Pile cap {inp.mark}: reinforcement details")

    plan = model.view("plan", "Plan", "to scale")
    th = max(L, B) / 28.0
    plan.polyline([(x + ox, y + oy) for x, y in pg.vertices(poly)], closed=True, layer="concrete")
    for k, (x, y) in enumerate(ps):
        plan.circle(x + ox, y + oy, dp / 2, "support", filled=False)
        plan.text(x + ox, y + oy - 0.3 * th, f"P{k + 1}", 0.8 * th, "middle")
    plan.rect(ox - dc / 2, oy - bc / 2, dc, bc, "support")
    plan.line(-0.3 * th, oy, L + 0.3 * th, oy, "centerline")
    plan.line(ox, -0.3 * th, ox, B + 0.3 * th, "centerline")
    for k in range(3):  # the outer bars and the middle of each band
        a, e, nrm = tri.frame(ps, k)
        offs = tri.offsets(bands["count"], bands["spacing"])
        for o in (offs[0], 0.0, offs[-1]):
            got = pg.span(inner, a[0] + o * nrm[0], a[1] + o * nrm[1], e[0], e[1])
            if got is not None:
                qx, qy = a[0] + o * nrm[0] + ox, a[1] + o * nrm[1] + oy
                plan.line(qx + got[0] * e[0], qy + got[0] * e[1], qx + got[1] * e[0], qy + got[1] * e[1], "rebar")
    mid = ((ps[0][0] + ps[1][0]) / 2 + ox, ps[0][1] + oy)
    plan.leader(mid[0] + 0.15 * L, mid[1], mid[0] + 0.3 * L, -1.4 * th, f"{bands['label']} in each of three bands, bent up at the ends", th)
    for along in ("L", "B"):  # a bar of the mesh each way, through the column
        got = pg.span(inner, 0.0, 0.0, 1.0, 0.0) if along == "L" else pg.span(inner, 0.0, 0.0, 0.0, 1.0)
        if got is not None:
            if along == "L":
                plan.line(ox + got[0], oy, ox + got[1], oy, "stirrup")
            else:
                plan.line(ox, oy + got[0], ox, oy + got[1], "stirrup")
    plan.leader(ox - 0.3 * L, oy, -0.05 * L, B + 1.0 * th, f"mesh {mesh['label']} each way, above the bands", th)
    plan.leader(ox + dc / 2, oy + bc / 2, ox + dc / 2 + 0.15 * L, oy + bc / 2 + 0.12 * B, f"column {bc:.0f} x {dc:.0f}", th)
    plan.dim(0, 0, L, 0, -2.6 * th, f"{L:.0f}", th)
    plan.dim(0, 0, 0, B, -2.6 * th, f"{B:.0f}", th)
    plan.dim(ps[0][0] + ox, ps[0][1] + oy, ps[1][0] + ox, ps[1][1] + oy, -(ps[0][1] - y0) - 1.2 * th, f"{reinf['spacing']:.0f}", th)

    def section(view: View, lo: float, hi: float, piles: list[float], k_along: int | None, ends: list[float], mesh_along: list[float],
                y_mesh_along: float, y_mesh_ends: float, col: float | None) -> None:
        span = hi - lo
        ths = max(span / 32.0, 0.12 * D)
        if pcc > 0:
            view.rect(-margin, -pcc, span + 2 * margin, pcc, "support")
        view.rect(0, 0, span, D, "concrete")
        below = max(1.2 * dp, 600.0)
        for p in piles:
            xp = p - lo - dp / 2
            view.polyline([(xp, -pcc - below), (xp, reinf["embedment"]), (xp + dp, reinf["embedment"]), (xp + dp, -pcc - below)],
                          closed=False, layer="support")
            view.line(p - lo, -pcc - below, p - lo, D + 0.3 * ths, "centerline")
        if k_along is not None:  # the middle bar of the band along the section, bent up at both ends
            a, e, _ = tri.frame(ps, k_along)
            got = pg.span(inner, a[0], a[1], e[0], e[1])
            if got is not None:
                s0, s1 = a[0] + got[0] * e[0] - lo + dia / 2, a[0] + got[1] * e[0] - lo - dia / 2
                yb, top = c + dia / 2, c + band_leg(reinf, k_along) - dia / 2
                view.polyline([(s0, top), (s0, yb), (s1, yb), (s1, top)], closed=False, layer="rebar")
        for p in ends:  # bars of a band seen end on
            if c < p - lo < span - c:
                view.circle(p - lo, c + dia / 2, dia / 2, "rebar")
        if mesh_along:
            view.line(mesh_along[0] - lo, y_mesh_along, mesh_along[1] - lo, y_mesh_along, "rebar")
        for p in mesh_positions(lo, hi, c, md, mesh["spacing"]):
            view.circle(p - lo, y_mesh_ends, md / 2, "rebar")
        if col is not None:
            stub = max(1.0 * D, 600.0)
            xa, xb = col - lo - (dc if k_along is not None else bc) / 2, col - lo + (dc if k_along is not None else bc) / 2
            view.polyline([(xa, D), (xa, D + stub), (xb, D + stub), (xb, D)], closed=False, layer="concrete")
            for x in (xa + 50, xb - 50):
                view.polyline([(x, D + stub), (x, c + 3 * dia + 2 * md), (x + (-1 if x < col - lo else 1) * 250, c + 3 * dia + 2 * md)], closed=False,
                              layer="stirrup")
            view.leader(xb - 50, D + 0.6 * stub, xb + 0.15 * span, D + 0.75 * stub, "column bars (with the column)", ths)
        view.dim(0, -pcc, span, -pcc, -1.6 * ths - below, f"{span:.0f}", ths)
        view.dim(span, 0, span, D, 1.6 * ths, f"D = {D:.0f}", ths)
        view.leader(piles[-1] - lo + dp / 2, reinf["embedment"] / 2, piles[-1] - lo + dp / 2 + 0.12 * span, -0.6 * below,
                    f"pile {dp:.0f} dia, {reinf['embedment']:.0f} into the cap", ths)

    y12 = ps[0][1]
    got_a = pg.span(poly, 0.0, y12, 1.0, 0.0)
    m_a = pg.span(inner, 0.0, y12, 1.0, 0.0)
    if got_a is not None:
        sec_a = model.view("section_a", "Section A-A, through P1 and P2", "to scale")
        section(sec_a, got_a[0], got_a[1], [ps[0][0], ps[1][0]], 0, [], list(m_a) if m_a else [], c + 3 * dia + md / 2, c + 3 * dia + 1.5 * md, None)
    got_b = pg.span(poly, 0.0, 0.0, 0.0, 1.0)
    m_b = pg.span(inner, 0.0, 0.0, 0.0, 1.0)
    if got_b is not None:
        sec_b = model.view("section_b", "Section B-B, through the column and P3", "to scale")
        ends = [y12 + o for o in tri.offsets(bands["count"], bands["spacing"])]
        section(sec_b, got_b[0], got_b[1], [ps[2][1]], None, ends, list(m_b) if m_b else [], c + 3 * dia + 1.5 * md, c + 3 * dia + md / 2, 0.0)
    model.notes = [
        f"Concrete M{inp.fck}; bars Fe {inp.fy}. Clear cover {c:.0f} mm.",
        f"Piles {dp:.0f} mm in diameter at {reinf['spacing']:.0f} centres in a triangle, embedded {reinf['embedment']:.0f} mm in the cap; cut their "
        "heads to level and clean them before casting.",
        f"Bands of {bands['label']} over each pair of piles: over P1-P2 the lowest, over P2-P3 on it, over P3-P1 the highest; bent up at the ends to "
        "the top cover.",
        f"Mesh {mesh['label']} each way above the bands, straight, cut to the outline.",
        *([f"Side-face bars {reinf['side']['label']}, straight along each of the six faces."] if reinf.get("side") else []),
        *([f"Cast the cap on a {pcc:.0f} mm levelling course."] if pcc > 0 else []),
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()
