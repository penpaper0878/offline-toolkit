"""Pile cap detailing: bar bending schedule, quantities, plan and two sections."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from app.engineering.drawing import DrawingModel, View
from app.engineering.rebar import bar_unit_weight
from app.modules.structural.domain.earthwork import PCC_THICKNESS_MM, basis, earthwork

if TYPE_CHECKING:
    from app.modules.structural.domain.pile_cap import PileCapInput


def _ceil5(x: float) -> float:
    return math.ceil(x / 5.0 - 1e-9) * 5.0


def legs(reinf: dict[str, Any]) -> tuple[float, float]:
    """The outside heights of the bent-up legs: bars along L from the bottom cover to the top cover; bars along B sit on them."""
    D, c, dia = reinf["D"], reinf["cover"], reinf["dia"]
    return D - 2.0 * c, D - 2.0 * c - dia


def bar_schedule(inp: PileCapInput, reinf: dict[str, Any]) -> dict[str, Any]:
    L, B, c, dia = reinf["L"], reinf["B"], reinf["cover"], reinf["dia"]
    leg_l, leg_b = legs(reinf)
    items: list[dict[str, Any]] = []
    uw = bar_unit_weight(dia)
    for desc, bars, run, leg in ((f"Bars along L, bottom layer, T{dia} at {reinf['along_l']['spacing']:.0f}", reinf["along_l"], L - 2 * c, leg_l),
                                 (f"Bars along B, on the bars along L, T{dia} at {reinf['along_b']['spacing']:.0f}", reinf["along_b"], B - 2 * c, leg_b)):
        length = _ceil5(run + 2 * leg - 4 * dia)
        items.append({"mark": chr(ord("a") + len(items)), "description": desc, "shape": "bent up 90 deg both ends", "dia": dia, "count": bars["count"],
                      "dims": {"A": round(run, 0), "B": round(leg, 0)}, "cutting_length_mm": length,
                      "total_length_m": round(bars["count"] * length / 1000.0, 3), "unit_weight_kg_m": round(uw, 4),
                      "weight_kg": round(bars["count"] * length / 1000.0 * uw, 2),
                      "formula": "A + 2B - 2 x 2d (two 90 deg bends); A = side - 2 cover, B = leg to the top cover"})
    total = round(sum(i["weight_kg"] for i in items), 2)
    return {
        "member": inp.mark, "members": 1, "items": items,
        "summary": [{"dia": dia, "length_m": round(sum(i["total_length_m"] for i in items), 2), "weight_kg": total}],
        "total_weight_kg": total, "stirrup_count": 0,
        "notes": [
            "Bars along L are the lower layer, resting on the pile heads; bars along B lie on them. Both are bent up at the ends to the top cover.",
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
    ew = earthwork([(L, B)], [], concrete, [(inp.column_width_mm, inp.column_depth_mm, D)], founding_mm)
    return {
        "length_m": round(L / 1000.0, 3),
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round(2.0 * (L + B) * D * 1e-6, 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / concrete, 1) if concrete > 0 else None,
        **ew.quantities(),
        "basis": ["Reinforced concrete of the cap, the pile heads within it not deducted; formwork to its four sides.",
                  *basis(ew, founding_mm, "the cap"),
                  "The piles, cutting their heads to level and their bars are measured with the piles."],
    }


def _section(view: View, span: float, D: float, c: float, dia: float, col: float, piles: list[float], dp: float, emb: float, leg: float,
             across_n: int, across_s: float) -> None:
    """A section through the cap: the levelling course, the piles' heads, the bars along the section bent up at both ends, the bars
    across seen end on, and the column with its bars."""
    th = max(span / 32.0, 0.12 * D)
    view.rect(-150, -PCC_THICKNESS_MM, span + 300, PCC_THICKNESS_MM, "support")
    view.rect(0, 0, span, D, "concrete")
    below = max(1.2 * dp, 600.0)
    for x in piles:  # the pile heads, embedded in the cap
        x0 = span / 2 + x - dp / 2
        view.polyline([(x0, -PCC_THICKNESS_MM - below), (x0, emb), (x0 + dp, emb), (x0 + dp, -PCC_THICKNESS_MM - below)], closed=False, layer="support")
        view.line(span / 2 + x, -PCC_THICKNESS_MM - below, span / 2 + x, D + 0.3 * th, "centerline")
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
    view.dim(0, -PCC_THICKNESS_MM, span, -PCC_THICKNESS_MM, -1.6 * th - below, f"{span:.0f}", th)
    view.dim(span, 0, span, D, 1.6 * th, f"D = {D:.0f}", th)
    if len(piles) > 1:
        xs = sorted(set(round(x, 3) for x in piles))
        for a, b in zip(xs, xs[1:], strict=False):
            view.dim(span / 2 + a, -PCC_THICKNESS_MM - below, span / 2 + b, -PCC_THICKNESS_MM - below, -0.6 * th, f"{b - a:.0f}", th)
    view.leader(x1 - 50, D + 0.6 * stub, x1 + 0.15 * span, D + 0.75 * stub, "column bars (with the column)", th)
    view.leader(span / 2 + piles[-1] + dp / 2, emb / 2, span / 2 + piles[-1] + dp / 2 + 0.12 * span, -0.6 * below, f"pile {dp:.0f} dia, {emb:.0f} into the cap",
                th)


def drawing(inp: PileCapInput, reinf: dict[str, Any]) -> dict[str, Any]:
    L, B, D, c, dia = reinf["L"], reinf["B"], reinf["D"], reinf["cover"], reinf["dia"]
    bc, dc, dp = inp.column_width_mm, inp.column_depth_mm, reinf["pile_dia"]
    al, ab = reinf["along_l"], reinf["along_b"]
    piles = reinf["piles"]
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
    _section(sec_l, L, D, c, dia, dc, sorted(set(round(x, 3) for x, _ in piles)), dp, reinf["embedment"], leg_l, ab["count"], ab["spacing"])
    sec_b = model.view("section_b", "Section along B", "to scale")
    _section(sec_b, B, D, c + dia, dia, bc, sorted(set(round(y, 3) for _, y in piles)), dp, reinf["embedment"], leg_b, al["count"], al["spacing"])
    model.notes = [
        f"Concrete M{inp.fck}; bars Fe {inp.fy}. Clear cover {c:.0f} mm.",
        f"Piles {dp:.0f} mm in diameter, embedded {reinf['embedment']:.0f} mm in the cap; cut their heads to level and clean them before casting.",
        "Bars along L in the bottom layer, above the pile heads; bars along B on them. All bent up at the ends to the top cover.",
        f"Cast the cap on a {PCC_THICKNESS_MM:.0f} mm levelling course.",
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()
