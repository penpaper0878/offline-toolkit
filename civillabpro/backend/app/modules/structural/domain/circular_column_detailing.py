"""Circular column detailing outputs: bar bending schedule, quantities and drawing for one lift.

A lift runs from the floor to the top of the floor beam above. The main bars start at the floor
and continue through the beam to lap with the next lift. The helix rises over the clear height
at its pitch, with one and a half flat turns at each end (IS 456:2000, Cl. 26.5.3.2(d)(1));
circular ties are spaced over the clear height as in the rectangular column. Bending
deductions follow IS 2502:1963 practice, as in the other schedules.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from app.engineering.drawing import DrawingModel
from app.engineering.rebar import bar_unit_weight
from app.modules.structural.domain.column_detailing import FIRST_TIE_MM, _ceil5, tie_count

if TYPE_CHECKING:
    from app.modules.structural.domain.circular_column import CircularColumnInput

EXTRA_TURNS = 1.5  # IS 456:2000, Cl. 26.5.3.2(d)(1): one and a half extra turns at each end of the helix


def helix_length(centre_dia: float, pitch: float, rise: float) -> tuple[float, float]:
    """(turns over the rise, developed length in mm): the turns at the pitch plus the flat extra turns at both ends."""
    turns = rise / pitch
    per_turn = math.hypot(math.pi * centre_dia, pitch)
    return turns, turns * per_turn + 2.0 * EXTRA_TURNS * math.pi * centre_dia


def bar_positions(n: int, radius: float, cx: float, cy: float) -> list[tuple[float, float]]:
    """Bar centres, the first at the top of the section (on the y axis), going round anticlockwise."""
    return [(cx + radius * math.cos(math.pi / 2.0 + 2.0 * math.pi * i / n), cy + radius * math.sin(math.pi / 2.0 + 2.0 * math.pi * i / n))
            for i in range(n)]


def bar_schedule(inp: CircularColumnInput, reinf: dict[str, Any]) -> dict[str, Any]:
    lc, hb = inp.unsupported_length_mm, inp.beam_depth_mm
    main, lat = reinf["main"], reinf["lateral"]
    dl, pitch, dc = lat["dia"], lat["spacing"], lat["centre_dia"]
    lap = reinf["lap"]
    items: list[dict[str, Any]] = []

    def add(desc: str, shape: str, dia: int, count: int, dims: dict[str, float], length: float, formula: str) -> None:
        length = _ceil5(length)
        uw = bar_unit_weight(dia)
        items.append({
            "mark": chr(ord("a") + len(items)), "description": desc, "shape": shape, "dia": dia, "count": count,
            "dims": {k: round(v, 0) for k, v in dims.items()}, "cutting_length_mm": length,
            "total_length_m": round(count * length / 1000.0, 3), "unit_weight_kg_m": round(uw, 4),
            "weight_kg": round(count * length / 1000.0 * uw, 2), "formula": formula,
        })

    run = lc + hb + lap
    add(f"Main bars, {main['label']}", "straight", main["dia"], main["count"], {"A": run}, run, "A = clear height + beam depth + lap")
    hook = max(10.0 * dl, 75.0)
    if lat["kind"] == "helix":
        turns, length = helix_length(dc, pitch, lc)
        add(f"Helix, T{dl} at {pitch:.0f} pitch: {f'{turns:.1f}'.removesuffix('.0')} turns and {EXTRA_TURNS:g} extra at each end", "helix", dl, 1,
            {"D": dc, "p": pitch}, length,
            "turns x sqrt((pi D)^2 + p^2) + 2 x 1.5 x pi D, turns = clear height / p, D to the helix's centre line")
        n_lat = 1
    else:
        n_lat = tie_count(lc, pitch)
        add(f"Circular ties, T{dl} at {pitch:.0f} c/c", "circular tie, 135 deg hooks", dl, n_lat, {"D": dc, "hook": hook},
            math.pi * dc + 2.0 * hook - 6.0 * dl, "pi D + 2 x hook - 2 x 3d (two 135 deg bends), D to the tie's centre line")

    by_dia: dict[int, dict[str, float]] = {}
    for it in items:
        e = by_dia.setdefault(it["dia"], {"length_m": 0.0, "weight_kg": 0.0})
        e["length_m"] += it["total_length_m"]
        e["weight_kg"] += it["weight_kg"]
    summary = [{"dia": k, "length_m": round(v["length_m"], 2), "weight_kg": round(v["weight_kg"], 2)} for k, v in sorted(by_dia.items())]
    if lat["kind"] == "helix":
        lateral_notes = [
            f"The helix rises over the clear height at its pitch and ends in {EXTRA_TURNS:g} flat turns at the floor and at the beam soffit "
            "(IS 456:2000, Cl. 26.5.3.2(d)(1)). It is listed as one length, formed from coil; a splice, where one is needed, is lapped "
            "by the development length in tension or welded, and is not included.",
            "The helix is not carried through the beam-column joint (IS 13920 detailing is not applied).",
        ]
    else:
        lateral_notes = [
            f"Circular ties over the clear height, the first and last {FIRST_TIE_MM:.0f} mm from the floor and the beam soffit, each closed "
            f"round a main bar with 135 degree hooks of {hook:.0f} mm (10d, at least 75 mm). Ties through the beam-column joint are not "
            "included (IS 13920 detailing is not applied).",
        ]
    return {
        "member": inp.mark,
        "members": 1,
        "items": items,
        "summary": summary,
        "total_weight_kg": round(sum(s["weight_kg"] for s in summary), 2),
        "stirrup_count": n_lat,
        "notes": [
            "One lift: main bars from the floor through the floor beam to a compression lap with the next lift (IS 456:2000, Cl. 26.2.5.1).",
            *lateral_notes,
            "Cutting lengths to IS 2502:1963 practice: outside dimensions less 2d per 90 degree bend and 3d per 135 degree bend, rounded up to 5 mm. "
            "Unit mass from 7850 kg/m3; no wastage.",
        ],
    }


def quantities(inp: CircularColumnInput, bbs: dict[str, Any]) -> dict[str, Any]:
    D, lc = inp.diameter_mm, inp.unsupported_length_mm
    concrete = math.pi * D * D / 4.0 * lc * 1e-9
    steel = bbs["total_weight_kg"]
    return {
        "length_m": round(lc / 1000.0, 3),
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round(math.pi * D * lc * 1e-6, 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / concrete, 1) if concrete > 0 else None,
        "basis": [
            "Concrete and formwork over the clear height; the joint is measured with the floor beam.",
            "Formwork on the curved face, pi D per metre of height.",
            "Steel from the bar bending schedule, including the lap above.",
        ],
    }


def drawing(inp: CircularColumnInput, reinf: dict[str, Any]) -> dict[str, Any]:
    D, lc, hb = inp.diameter_mm, inp.unsupported_length_mm, inp.beam_depth_mm
    main, lat = reinf["main"], reinf["lateral"]
    cover = reinf["cover"]
    dl, dia, rs = lat["dia"], main["dia"], main["radius"]
    model = DrawingModel(f"Column {inp.mark}: reinforcement details")
    r = D / 2.0

    # ------------------------------------------------------------ cross-section, centred on (r, r)
    sec = model.view("section", "Section", "to scale")
    th = D / 20.0
    sec.circle(r, r, r, "concrete", filled=False)
    sec.circle(r, r, lat["centre_dia"] / 2.0, "stirrup", filled=False)
    bars = bar_positions(main["count"], rs, r, r)
    for x, y in bars:
        sec.circle(x, y, dia / 2.0, "rebar")
    # principal axes, outside the section on the right and at the top: the left and bottom carry the dimensions
    ext = 0.18 * D
    gap = 0.04 * D
    sec.line(D + gap, r, D + ext, r, "centerline")
    sec.line(r, D + gap, r, D + ext, "centerline")
    sec.text(D + ext + 0.3 * th, r - 0.35 * th, "x", th, "middle")
    sec.text(r, D + ext + 0.3 * th, "y", th, "middle")
    sec.dim(0, r, D, r, -(r + 2.4 * th), f"D = {D:.0f}", th)
    lx = D + ext + 2.0 * th
    top = bars[0]
    sec.leader(top[0], top[1], lx, D + 0.4 * th, main["label"], th)
    a = math.radians(-35.0)
    hx, hy = r + lat["centre_dia"] / 2.0 * math.cos(a), r + lat["centre_dia"] / 2.0 * math.sin(a)
    sec.leader(hx, hy, lx, D * 0.2, lat["label"], th)
    sec.text(r, -5.4 * th, f"Cover {cover:.0f} mm to the {'helix' if lat['kind'] == 'helix' else 'ties'}", 0.8 * th, "middle")

    # ------------------------------------------------------------ elevation
    elev = model.view("elevation", "Elevation of one lift", "to scale")
    lap = reinf["lap"]
    top_y = lc + hb
    te = min(max(top_y / 45.0, 0.12 * D), 0.35 * D)
    elev.line(-0.9 * D, 0, 1.9 * D, 0, "support")  # floor
    elev.polyline([(-0.9 * D, lc), (0, lc), (0, 0), (D, 0), (D, lc), (1.9 * D, lc)], closed=False, layer="concrete")
    elev.polyline([(-0.9 * D, top_y), (1.9 * D, top_y)], closed=False, layer="concrete")
    e1, e2 = r - rs, r + rs  # the bars at the extremes of the elevation's plane
    for x in (e1, e2):
        elev.line(x, 0, x, top_y + lap, "rebar")
    pitch = lat["spacing"]
    o = cover + dl / 2.0
    if lat["kind"] == "helix":
        # the front half of each turn as a sloping line, the flat end turns as horizontal lines
        pts: list[tuple[float, float]] = []
        turns = lc / pitch
        step = max(1, math.ceil(turns / 150))
        y = 0.0
        while y <= lc + 1e-6:
            pts.append((o, y))
            if y + pitch / 2.0 <= lc + 1e-6:
                pts.append((D - o, y + pitch / 2.0))
            y += pitch * step
        elev.polyline(pts, closed=False, layer="stirrup")
        for y in (dl, lc - dl):
            elev.line(o, y, D - o, y, "stirrup")
        label = f"{lat['label']}, 1.5 extra turns at each end"
    else:
        n_t = tie_count(lc, pitch)
        step = max(1, math.ceil(n_t / 200))
        for i in range(0, n_t, step):
            y = FIRST_TIE_MM + i * pitch
            elev.line(cover, y, D - cover, y, "stirrup")
        label = f"{n_t} nos. {lat['label']}"
    elev.dim(D, 0, D, lc, 1.2 * D, f"{lc:.0f} clear", te)
    elev.dim(D, lc, D, top_y, 1.2 * D, f"{hb:.0f}", te)
    elev.dim(e2, top_y, e2, top_y + lap, 0.6 * D, f"lap {lap:.0f}", te)
    elev.dim(0, 0, D, 0, -2.0 * te, f"{D:.0f} dia.", te)
    elev.leader(e1, top_y + 0.5 * lap, -0.9 * D, top_y + 0.75 * lap, main["label"], te)
    elev.leader(o, lc * 0.5, -0.9 * D, lc * 0.5, label, te)
    elev.text(1.45 * D, lc + 0.5 * hb - 0.3 * te, "beam", 0.8 * te, "middle")

    model.notes = [
        f"Concrete M{inp.fck}; main bars Fe {inp.fy}" + (f"; helix Fe {inp.helix_fy}." if lat["kind"] == "helix" else "."),
        f"Cover {cover:.0f} mm to the {'helix' if lat['kind'] == 'helix' else 'ties'}; {cover + dl:.0f} mm to main bars. "
        f"Main bars equally spaced round the inside of the {'helix' if lat['kind'] == 'helix' else 'ties'}, in contact with it.",
        f"Laps in compression {lap:.0f} mm; stagger them where the steel exceeds 4 percent at the lap.",
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()
