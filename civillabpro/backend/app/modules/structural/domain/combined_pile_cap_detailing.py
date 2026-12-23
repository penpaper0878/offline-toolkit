"""Pile cap for columns in a line, detailing: the bar layout, the bar bending schedule, the quantities, the plan and two sections.

The bars along are the bottom layer, on the pile heads, bent up at both ends to the top cover; the bars across lie on them, in a band
under each column and at the minimum spacing outside the bands, also bent up at both ends. Top bars along, where the cap hogs, lie
inside the bottom bars' legs and are bent down at both ends to the bottom mats; side-face bars run straight along each face of a
cap deeper than 750 mm (interpretations 192, 237)."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from app.engineering.drawing import DrawingModel, View
from app.engineering.rebar import bar_unit_weight
from app.modules.structural.domain.combined_footing_detailing import distribution_counts
from app.modules.structural.domain.earthwork import basis, box, dig_of, earthwork

if TYPE_CHECKING:
    from app.modules.structural.domain.combined_pile_cap import CombinedPileCapInput, Layout, Trial
    from app.modules.structural.domain.pile_cap import Side


def _ceil5(x: float) -> float:
    return math.ceil(x / 5.0 - 1e-9) * 5.0


def reinforcement(inp: CombinedPileCapInput, lay: Layout, t: Trial, cover: float, side: Side | None) -> dict[str, Any]:
    """The bars as built: positions along from the cap's left end."""
    L, half = lay.L, lay.L / 2.0
    bands = [{"column": b.k, "lo": round(b.lo + half, 1), "hi": round(b.hi + half, 1), "dia": t.dia, "count": b.n, "spacing": b.s,
              "area": round(b.area, 1), "label": f"{b.n}-T{t.dia} @ {b.s:.0f}"} for b in t.bands]
    segs = distribution_counts(L, cover, bands, t.dist_s)
    n_dist = sum(s["count"] for s in segs)
    bt, tp = t.bottom, t.top
    return {
        "L": L, "B": lay.B, "D": t.D, "cover": cover, "dia": t.dia, "layout": lay.key, "spacing": lay.s, "pile_dia": inp.pile_dia_mm,
        "embedment": inp.embedment_mm,
        "piles": [[round(x + half, 3), round(y + lay.B / 2.0, 3)] for x, y in zip(lay.xs, lay.ys, strict=True)],
        "columns": [{"column": c.k, "x": round(c.x + half, 3), "b": c.b, "D": c.D} for c in lay.cols],
        "bottom": {"dia": bt.dia, "count": bt.n, "spacing": bt.s, "area": round(bt.area, 1), "label": f"{bt.n}-T{bt.dia} @ {bt.s:.0f}"},
        "top": ({"dia": tp.dia, "count": tp.n, "spacing": tp.s, "area": round(tp.area, 1), "label": f"{tp.n}-T{tp.dia} @ {tp.s:.0f}"}
                if tp is not None else None),
        "bands": bands,
        "dist": {"dia": t.dia, "spacing": t.dist_s, "segments": segs, "count": n_dist, "label": f"{n_dist}-T{t.dia} @ {t.dist_s:.0f}"},
        "side": ({"dia": side.dia, "per_face": side.per_face, "spacing": round(side.s, 1), "low": round(side.low, 1), "high": round(side.high, 1),
                  "label": f"{side.per_face}-T{side.dia} each face"} if side is not None else None),
    }


def legs(reinf: dict[str, Any]) -> tuple[float, float, float]:
    """The outside heights of the legs: the bars along from the bottom cover to the top cover; the bars across, on them, to the top
    cover; the top bars along from the top cover down to the bottom mats."""
    D, c, dia = reinf["D"], reinf["cover"], reinf["dia"]
    return D - 2.0 * c, D - 2.0 * c - dia, D - 2.0 * c - 2.0 * dia


def bar_schedule(inp: CombinedPileCapInput, reinf: dict[str, Any]) -> dict[str, Any]:
    L, B, c, dia = reinf["L"], reinf["B"], reinf["cover"], reinf["dia"]
    leg_l, leg_b, leg_t = legs(reinf)
    items: list[dict[str, Any]] = []

    def add(desc: str, shape: str, d: int, count: int, run: float, leg: float | None, formula: str) -> None:
        if count <= 0:
            return
        length = _ceil5(run + 2 * leg - 4 * d) if leg is not None else _ceil5(run)
        uw = bar_unit_weight(d)
        items.append({"mark": chr(ord("a") + len(items)), "description": desc, "shape": shape, "dia": d, "count": count,
                      "dims": {"A": round(run, 0), **({"B": round(leg, 0)} if leg is not None else {})}, "cutting_length_mm": length,
                      "total_length_m": round(count * length / 1000.0, 3), "unit_weight_kg_m": round(uw, 4),
                      "weight_kg": round(count * length / 1000.0 * uw, 2), "formula": formula})

    bot, top, dist = reinf["bottom"], reinf["top"], reinf["dist"]
    up = "A + 2B - 2 x 2d (two 90 deg bends); A = side - 2 cover, B = leg to the top cover"
    add(f"Bars along, bottom layer, T{dia} at {bot['spacing']:.0f}", "bent up 90 deg both ends", dia, bot["count"], L - 2 * c, leg_l, up)
    for b in reinf["bands"]:
        add(f"Bars across under column {b['column']}, on the bars along, T{dia} at {b['spacing']:.0f}", "bent up 90 deg both ends", dia, b["count"],
            B - 2 * c, leg_b, up)
    add(f"Bars across outside the bands, T{dia} at {dist['spacing']:.0f}", "bent up 90 deg both ends", dia, dist["count"], B - 2 * c, leg_b, up)
    if top:
        add(f"Bars along, top layer, T{top['dia']} at {top['spacing']:.0f}", "bent down 90 deg both ends", top["dia"], top["count"], L - 2 * (c + dia),
            leg_t, "A + 2B - 2 x 2d (two 90 deg bends); A = L - 2 (cover + phi), inside the bottom bars' legs; B = leg to the bottom mats")
    sf = reinf.get("side")
    if sf:
        for name, run, faces in (("L", L, "the two long faces"), ("B", B, "the two ends")):
            add(f"Side-face bars along {name}, {sf['per_face']} on each of {faces}, T{sf['dia']}", "straight", sf["dia"], 2 * sf["per_face"],
                run - 2 * (c + dia), None, "A = side - 2 (cover + phi), between the bottom bars' legs")
    total = round(sum(i["weight_kg"] for i in items), 2)
    dias = sorted({i["dia"] for i in items})
    summary = [{"dia": d, "length_m": round(sum(i["total_length_m"] for i in items if i["dia"] == d), 2),
                "weight_kg": round(sum(i["weight_kg"] for i in items if i["dia"] == d), 2)} for d in dias]
    return {
        "member": inp.mark, "members": 1, "items": items, "summary": summary, "total_weight_kg": total, "stirrup_count": 0,
        "notes": [
            "Bars along are the lower layer, resting on the pile heads; bars across lie on them, in a band under each column and at the minimum "
            "spacing between and beyond the bands. All are bent up at the ends to the top cover.",
            *(["Top bars along run the full length inside the bottom bars' legs, bent down at both ends to the bottom mats; chairs to hold them are "
               "not scheduled."] if top else []),
            *([f"Side-face bars: {sf['per_face']} T{sf['dia']} on each face, spaced {sf['spacing']:.0f} up it, tied inside the bottom bars' legs "
               "(IS 456 Cl. 26.5.1.3)."] if sf else []),
            "Column bars or dowels into the cap are scheduled with the columns; at least 0.5 percent of each column's area (IS 456 Cl. 34.4.3).",
            "The piles' bars, continued into the cap, are scheduled with the piles.",
            "Cutting lengths to IS 2502:1963 practice, rounded up to 5 mm. Unit mass from 7850 kg/m3; no wastage.",
        ],
    }


def quantities(inp: CombinedPileCapInput, reinf: dict[str, Any], bbs: dict[str, Any], founding_mm: float | None = None) -> dict[str, Any]:
    """The take-off of the cap; with a founding depth no shallower than the cap, its earthwork too. The piles are not measured."""
    L, B, D = reinf["L"], reinf["B"], reinf["D"]
    concrete = L * B * D * 1e-9
    steel = bbs["total_weight_kg"]
    dig = dig_of(inp)
    ew = earthwork([box(0, L, 0, B)], [], concrete, [(c["b"], c["D"], D) for c in reinf["columns"]], founding_mm, dig)
    return {
        "length_m": round(L / 1000.0, 3),
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round(2.0 * (L + B) * D * 1e-6, 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / concrete, 1) if concrete > 0 else None,
        **ew.quantities(),
        "basis": ["Reinforced concrete of the cap, the pile heads within it not deducted; formwork to its four sides.",
                  *basis(ew, founding_mm, "the cap", columns="the columns", dig=dig),
                  "The piles, cutting their heads to level and their bars are measured with the piles."],
    }


def band_positions(band: dict[str, Any], L: float, c: float) -> list[float]:
    """The bars of a band along the cap, centred on it, kept within the cover."""
    n, s, dia = band["count"], band["spacing"], band["dia"]
    mid = (band["lo"] + band["hi"]) / 2.0
    return [min(max(mid + (i - (n - 1) / 2.0) * s, c + dia / 2.0), L - c - dia / 2.0) for i in range(n)]


def dist_positions(reinf: dict[str, Any]) -> list[float]:
    """The bars across outside the bands: from the end bands' outer edges outwards at the spacing, and evenly between neighbouring
    bands."""
    s = reinf["dist"]["spacing"]
    e1, *mids, e2 = reinf["dist"]["segments"]
    xs = [e1["hi"] - (i + 1) * s for i in range(e1["count"])]
    for mid in mids:
        step = (mid["hi"] - mid["lo"]) / (mid["count"] + 1)
        xs += [mid["lo"] + (i + 1) * step for i in range(mid["count"])]
    return xs + [e2["lo"] + (i + 1) * s for i in range(e2["count"])]


def _piles_below(view: View, at: list[float], dp: float, emb: float, pcc: float, D: float, th: float) -> float:
    below = max(1.2 * dp, 600.0)
    for x in at:
        x0 = x - dp / 2
        view.polyline([(x0, -pcc - below), (x0, emb), (x0 + dp, emb), (x0 + dp, -pcc - below)], closed=False, layer="support")
        view.line(x, -pcc - below, x, D + 0.3 * th, "centerline")
    return below


def drawing(inp: CombinedPileCapInput, reinf: dict[str, Any]) -> dict[str, Any]:
    L, B, D, c, dia = reinf["L"], reinf["B"], reinf["D"], reinf["cover"], reinf["dia"]
    dp, emb = reinf["pile_dia"], reinf["embedment"]
    bot, top, bands, dist, sf = reinf["bottom"], reinf["top"], reinf["bands"], reinf["dist"], reinf.get("side")
    piles, cols = reinf["piles"], reinf["columns"]
    dig = dig_of(inp)
    pcc, margin = dig.pcc_thickness, dig.pcc_margin
    leg_l, leg_b, leg_t = legs(reinf)
    model = DrawingModel(f"Pile cap {inp.mark} for {('two', 'three', 'four')[len(cols) - 2]} columns: reinforcement details")

    # ------------------------------------------------------------------ plan, the origin at the cap's lower left corner
    plan = model.view("plan", "Plan", "to scale")
    th = max(L, B) / 30.0
    plan.rect(0, 0, L, B, "concrete")
    for k, (x, y) in enumerate(piles):
        plan.circle(x, y, dp / 2, "support", filled=False)
        plan.text(x, y - 0.3 * th, f"P{k + 1}", 0.8 * th, "middle")
    for col in cols:  # named inside their outlines, or above them over a pile's label; their sizes in the notes
        plan.rect(col["x"] - col["D"] / 2, B / 2 - col["b"] / 2, col["D"], col["b"], "support")
        over = any(abs(x - col["x"]) < col["D"] / 2 + 0.6 * th and abs(y - B / 2) < col["b"] / 2 + 0.6 * th for x, y in piles)
        plan.text(col["x"], B / 2 + (col["b"] / 2 + 0.2 * th if over else 0.15 * th), f"C{col['column']}", 0.8 * th, "middle")
    plan.line(-0.3 * th, B / 2, L + 0.3 * th, B / 2, "centerline")
    callouts = []  # (x pointed at, y pointed at, text): below the plan, the rightmost the nearest, so that no leader crosses a label
    for b in bands:  # the band's extent, and one of its bars
        plan.line(b["lo"], 0.15 * th, b["lo"], B - 0.15 * th, "centerline")
        plan.line(b["hi"], 0.15 * th, b["hi"], B - 0.15 * th, "centerline")
        xm = band_positions(b, L, c)[0]
        plan.line(xm, c, xm, B - c, "rebar")
        callouts.append((xm, 0.25 * B, f"{b['label']} across under column {b['column']}"))
    yb = min(y for _, y in piles)
    plan.line(c, yb, L - c, yb, "rebar")
    callouts.append((0.5 * L, yb, f"{bot['label']} along, bottom, bent up at the ends"))
    for i, (x, y, text) in enumerate(sorted(callouts, key=lambda t: -t[0])):
        plan.leader(x, y, x + 0.04 * L, -(1.3 + 1.2 * i) * th, text, th)
    low = -(1.3 + 1.2 * len(callouts)) * th
    if top:
        plan.line(c + dia, B - 1.5 * c, L - c - dia, B - 1.5 * c, "stirrup")
        xg = (cols[0]["x"] + cols[0]["D"] / 2 + cols[1]["x"] - cols[1]["D"] / 2) / 2
        plan.leader(xg, B - 1.5 * c, xg + 0.04 * L, B + 4.2 * th, f"{top['label']} along, top, bent down at the ends", th)
    plan.text(0, low, f"Bars across outside the bands: {dist['label']}, bent up at the ends." if dist["count"]
              else "The bands cover the cap's length: no bars across outside them.", 0.7 * th, "start")
    plan.dim(0, 0, L, 0, low - 1.2 * th, f"L = {L:.0f}", th)
    plan.dim(0, 0, 0, B, -2.6 * th, f"B = {B:.0f}", th)
    xs = sorted({round(x, 3) for x, _ in piles})
    for a, b2 in zip(xs, xs[1:], strict=False):
        plan.dim(a, B, b2, B, 1.4 * th, f"{b2 - a:.0f}", th)
    for c0, c1 in zip(cols, cols[1:], strict=False):  # the columns' spacings
        plan.dim(c0["x"], B, c1["x"], B, 2.8 * th, f"{c1['x'] - c0['x']:.0f}", th)
    ys = sorted({round(y, 3) for _, y in piles})
    for a, b2 in zip(ys, ys[1:], strict=False):
        plan.dim(L, a, L, b2, 2.2 * th, f"{b2 - a:.0f}", th)

    # ------------------------------------------------------------------ section along the cap's axis
    sec = model.view("section_l", "Section along L, on the line of the columns", "to scale")
    ts = max(L / 32.0, 0.12 * D)
    if pcc > 0:
        sec.rect(-margin, -pcc, L + 2 * margin, pcc, "support")
    sec.rect(0, 0, L, D, "concrete")
    row = min(ys, key=lambda y: abs(y - B / 2))
    below = _piles_below(sec, [x for x, y in piles if abs(y - row) < 1e-6], dp, emb, pcc, D, ts)
    y_b = c + dia / 2
    sec.polyline([(c + dia / 2, c + leg_l - dia / 2), (c + dia / 2, y_b), (L - c - dia / 2, y_b), (L - c - dia / 2, c + leg_l - dia / 2)], closed=False,
                 layer="rebar")
    for x in [x for b in bands for x in band_positions(b, L, c)] + dist_positions(reinf):
        sec.circle(x, y_b + dia, dia / 2, "rebar")
    if top:
        td = top["dia"]
        x0, y_t = c + dia + td / 2, D - c - td / 2
        sec.polyline([(x0, D - c - leg_t + td / 2), (x0, y_t), (L - x0, y_t), (L - x0, D - c - leg_t + td / 2)], closed=False, layer="rebar")
        xg = (cols[0]["x"] + cols[0]["D"] / 2 + cols[1]["x"] - cols[1]["D"] / 2) / 2  # between the columns, above their spacing
        sec.leader(xg, y_t, xg + 0.03 * L, D + max(D, 600.0) + 2.6 * ts, f"top {top['label']}, bent down", ts)
    if sf:
        for i in range(sf["per_face"]):
            y = sf["low"] + (i + 1) * sf["spacing"]
            sec.line(c + dia, y, L - c - dia, y, "stirrup")
    stub = max(1.0 * D, 600.0)
    for col in cols:
        x0, x1 = col["x"] - col["D"] / 2, col["x"] + col["D"] / 2
        sec.polyline([(x0, D), (x0, D + stub), (x1, D + stub), (x1, D)], closed=False, layer="concrete")
        for x in (x0 + 50, x1 - 50):  # the column's bars into the cap, on the bottom mats
            sec.polyline([(x, D + stub), (x, y_b + 1.5 * dia), (x + (-1 if x < col["x"] else 1) * 250, y_b + 1.5 * dia)], closed=False, layer="stirrup")
        sec.text(col["x"], D + stub + 0.4 * ts, f"column {col['column']}", 0.8 * ts, "middle")
    sec.leader(0.2 * L, y_b, 0.12 * L, -pcc - below - 0.8 * ts, f"{bot['label']} along, bent up", ts)
    sec.dim(0, -pcc, L, -pcc, -1.6 * ts - below, f"{L:.0f}", ts)
    sec.dim(L, 0, L, D, 1.6 * ts, f"D = {D:.0f}", ts)
    for c0, c1 in zip(cols, cols[1:], strict=False):
        sec.dim(c0["x"], D + stub, c1["x"], D + stub, 1.2 * ts, f"{c1['x'] - c0['x']:.0f}", ts)

    # ------------------------------------------------------------------ section across, through the largest column
    heavy = max(cols, key=lambda col: col["b"] * col["D"])
    band = next(b for b in bands if b["column"] == heavy["column"])
    acr = model.view("section_b", f"Section across, through column {heavy['column']}", "to scale")
    tb = max(B / 24.0, 0.12 * D)
    if pcc > 0:
        acr.rect(-margin, -pcc, B + 2 * margin, pcc, "support")
    acr.rect(0, 0, B, D, "concrete")
    below_b = _piles_below(acr, ys, dp, emb, pcc, D, tb)
    y_a = c + 1.5 * dia
    acr.polyline([(c + dia / 2, c + dia + leg_b - dia / 2), (c + dia / 2, y_a), (B - c - dia / 2, y_a), (B - c - dia / 2, c + dia + leg_b - dia / 2)],
                 closed=False, layer="rebar")
    usable = B - 2 * c - dia
    for i in range(bot["count"]):  # the bars along, end on
        acr.circle(c + dia / 2 + (i * bot["spacing"] if bot["count"] > 1 else usable / 2), c + dia / 2, dia / 2, "rebar")
    if top:
        for i in range(top["count"]):
            acr.circle(c + dia + top["dia"] / 2 + i * top["spacing"], D - c - top["dia"] / 2, top["dia"] / 2, "rebar")
    if sf:  # the side-face bars along L, end on, inside the bars across' legs
        for i in range(sf["per_face"]):
            y = sf["low"] + (i + 1) * sf["spacing"]
            for x in (c + dia + sf["dia"] / 2, B - c - dia - sf["dia"] / 2):
                acr.circle(x, y, sf["dia"] / 2, "rebar")
    x0, x1 = B / 2 - heavy["b"] / 2, B / 2 + heavy["b"] / 2
    stub_b = max(1.0 * D, 600.0)
    acr.polyline([(x0, D), (x0, D + stub_b), (x1, D + stub_b), (x1, D)], closed=False, layer="concrete")
    acr.leader(0.25 * B, y_a, 0.1 * B, -pcc - below_b - 0.8 * tb, f"{band['label']} across, bent up", tb)
    acr.dim(0, -pcc, B, -pcc, -1.6 * tb - below_b, f"{B:.0f}", tb)
    acr.dim(B, 0, B, D, 1.6 * tb, f"D = {D:.0f}", tb)
    model.notes = [
        f"Concrete M{inp.fck}; bars Fe {inp.fy}. Clear cover {c:.0f} mm.",
        "Columns: " + ", ".join(f"C{col['column']} {col['b']:.0f} x {col['D']:.0f} (across x along)" for col in cols) + ".",
        f"Piles {dp:.0f} mm in diameter at {reinf['spacing']:.0f} centres, embedded {emb:.0f} mm in the cap; cut their heads to level and clean them "
        "before casting.",
        "Bars along in the bottom layer, above the pile heads; bars across on them, in a band under each column and at the minimum spacing "
        "elsewhere. All bent up at the ends to the top cover.",
        *(["Top bars along inside the bottom bars' legs, bent down at both ends to the bottom mats."] if top else []),
        *([f"Side-face bars {sf['label']}, straight along each face between the bottom bars' legs."] if sf else []),
        *([f"Cast the cap on a {pcc:.0f} mm levelling course."] if pcc > 0 else []),
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()
