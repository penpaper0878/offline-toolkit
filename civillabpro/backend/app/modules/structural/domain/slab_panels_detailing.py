"""Slab panels detailing: bar bending schedule, quantities, plan of the floor and two sections.

Each panel's bars follow Annex D-1.4 to D-1.10, as for one panel (slab_detailing.py): bottom bars run into the beams on both
sides; top bars at a discontinuous edge extend 0.1 of the span and turn down into the beam; torsion mats at corners with a
discontinuous edge extend one-fifth of the short span. The top bars over a common edge are one set across the beam, scheduled
once, extending into each panel by 0.3 of its span (D-1.5) or beyond the point of contraflexure where Cl. 24.4.1 raised the
panel's support moment. Over a continuous side of the floor they extend 0.3 of the panel's span into it and as far beyond the
beam, scheduled with the panel (interpretation 233). Bending deductions as IS 2502 practice.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.engineering import is456_slabs as sl
from app.engineering.drawing import DrawingModel, View
from app.engineering.rebar import bar_unit_weight
from app.modules.structural.domain.slab_detailing import _ceil5, count_over

if TYPE_CHECKING:
    from app.modules.structural.domain.slab_panels import SlabPanelsInput


def origins(bays: list[float], sw: float) -> list[float]:
    """Where each bay's clear span starts, the first at 0, beams of width sw between them."""
    out, x = [], 0.0
    for span in bays:
        out.append(x)
        x += span + sw
    return out


def bar_schedule(inp: SlabPanelsInput, reinf: dict[str, Any]) -> dict[str, Any]:
    sw, D = inp.support_width_mm, inp.thickness_mm
    dia, c = reinf["dia"], reinf["cover"]
    into = sw - c  # bottom bars run to the far face of the beam, less cover
    leg = D - 2 * c
    uw = bar_unit_weight(dia)
    items: list[dict[str, Any]] = []
    lettered: dict[str, int] = {}

    def add(mark: str, desc: str, shape: str, count: int, dims: dict[str, float], length: float, formula: str, letter: bool = True) -> None:
        """One line of the schedule; a panel's marks are its own, lettered a, b, ... as its bars are added."""
        if count <= 0:
            return
        if letter:
            n = lettered.get(mark, 0)
            lettered[mark] = n + 1
            mark = f"{mark}{chr(ord('a') + n)}"
        length = _ceil5(length)
        items.append({
            "mark": mark, "description": desc, "shape": shape, "dia": dia, "count": count,
            "dims": {k: round(v, 0) for k, v in dims.items()}, "cutting_length_mm": length,
            "total_length_m": round(count * length / 1000.0, 3), "unit_weight_kg_m": round(uw, 4),
            "weight_kg": round(count * length / 1000.0 * uw, 2), "formula": formula,
        })

    sd = max(max(p["spacing"]["bottom_x_edge"], p["spacing"]["bottom_y_edge"]) for p in reinf["panels"])
    for p in reinf["panels"]:
        m, sp, lxc, lyc = p["mark"], p["spacing"], min(p["a"], p["b"]), max(p["a"], p["b"])
        run_x, run_y = lxc + 2 * into, lyc + 2 * into
        s = sp["bottom_x"]
        add(m, f"{m}: short span bottom, middle strip, T{dia} at {s:.0f}", "straight", count_over(sl.MIDDLE_STRIP * lyc, s), {"A": run_x}, run_x,
            "A = l_xc + 2 (beam - cover)")
        s = sp["bottom_x_edge"]
        add(m, f"{m}: short span bottom, edge strips, T{dia} at {s:.0f}", "straight", 2 * count_over(sl.EDGE_STRIP * lyc, s) - 2, {"A": run_x}, run_x,
            "A = l_xc + 2 (beam - cover); two strips, outer bars shared with the middle strip")
        s = sp["bottom_y"]
        add(m, f"{m}: long span bottom, middle strip, T{dia} at {s:.0f}", "straight", count_over(sl.MIDDLE_STRIP * lxc, s), {"A": run_y}, run_y,
            "A = l_yc + 2 (beam - cover)")
        s = sp["bottom_y_edge"]
        add(m, f"{m}: long span bottom, edge strips, T{dia} at {s:.0f}", "straight", 2 * count_over(sl.EDGE_STRIP * lxc, s) - 2, {"A": run_y}, run_y,
            "A = l_yc + 2 (beam - cover); two strips, outer bars shared with the middle strip")
        long_sides = ("W", "E") if p["short"] == "x" else ("S", "N")
        short_sides = ("S", "N") if p["short"] == "x" else ("W", "E")
        zones: list[tuple[float, float]] = []  # (zone width across the edge, edge length) for distribution bars
        for key, sides, span, edge_len, name in (("top_x_disc", long_sides, p["lx"], lyc, "long"), ("top_y_disc", short_sides, p["ly"], lxc, "short")):
            n_disc = [p["edges"][x] for x in sides].count("discontinuous")
            if key in sp and n_disc:
                s = sp[key]
                a = sl.DISCONTINUOUS_TOP_EXTENT * span + into
                add(m, f"{m}: top bars at discontinuous {name} edges, T{dia} at {s:.0f}", "L-bar, leg down into the beam",
                    n_disc * count_over(edge_len, s), {"A": a, "B": leg}, a + leg - 2 * dia, "A + B - 2d; A = 0.1 l + beam - cover, B = D - 2 cover")
                zones += [(a, edge_len)] * n_disc
        cont_zones: list[tuple[float, float]] = []
        for key, which, span, edge_len in (("top_x_cont", "long", p["lx"], lyc), ("top_y_cont", "short", p["ly"], lxc)):
            n_out = len(p["outer_continuous"][which])
            if key in sp and n_out:
                s = sp[key]
                a = 2 * sl.TOP_EXTENT_FULL * span + sw
                add(m, f"{m}: top bars over continuous {which} edges of the floor, T{dia} at {s:.0f}", "straight", n_out * count_over(edge_len, s),
                    {"A": a}, a, "A = 0.3 l into the panel + beam + 0.3 l into the slab beyond")
                cont_zones += [(a, edge_len)] * n_out
        for edge_len in sorted({length for _, length in cont_zones}):
            n = sum(count_over(width, sd) for width, length in cont_zones if length == edge_len)
            add(m, f"{m}: distribution bars under the top bars over continuous edges of the floor, T{dia} at {sd:.0f}", "straight", n,
                {"A": edge_len}, edge_len, "A = clear length of the edge")
        tor = p["torsion"]
        if tor.get("corners") and "spacing" in tor:
            s = tor["spacing"]
            ext = tor["extent"]
            a = ext + into
            per_layer = count_over(ext, s)
            full = sum(1 for k in tor["corners"] if k["factor"] == 1.0)
            half = len(tor["corners"]) - full
            n = full * 4 * per_layer + half * 4 * count_over(ext, 2 * s)  # half-area corners: the same bars at twice the spacing
            add(m, f"{m}: torsion mats at corners, top and bottom, both ways ({full} full, {half} half)", "straight", n, {"A": a}, a,
                "A = l_x/5 + beam - cover; four layers per corner")
        for edge_len in sorted({length for _, length in zones}):
            n = sum(count_over(width, sd) for width, length in zones if length == edge_len)
            add(m, f"{m}: distribution bars under the top bars at discontinuous edges, T{dia} at {sd:.0f}", "straight", n, {"A": edge_len},
                edge_len, "A = clear length of the edge")

    for n, e in enumerate(reinf["edges"], start=1):
        s = e["spacing"]
        a = e["extent_a"] + sw + e["extent_b"]
        add(f"T{n}", f"Top bars over the edge {e['a']}-{e['b']}, T{dia} at {s:.0f}", "straight", count_over(e["length"], s), {"A": a}, a,
            f"A = {e['extent_a']:.0f} into {e['a']} + beam + {e['extent_b']:.0f} into {e['b']}", letter=False)
        add(f"T{n}d", f"Distribution bars under the top bars over {e['a']}-{e['b']}, T{dia} at {sd:.0f}", "straight", count_over(a, sd),
            {"A": e["length"]}, e["length"], "A = clear length of the edge", letter=False)

    by_dia: dict[int, dict[str, float]] = {}
    for it in items:
        x = by_dia.setdefault(it["dia"], {"length_m": 0.0, "weight_kg": 0.0})
        x["length_m"] += it["total_length_m"]
        x["weight_kg"] += it["weight_kg"]
    summary = [{"dia": k, "length_m": round(v["length_m"], 2), "weight_kg": round(v["weight_kg"], 2)} for k, v in sorted(by_dia.items())]
    return {
        "member": inp.mark,
        "members": 1,
        "items": items,
        "summary": summary,
        "total_weight_kg": round(sum(x["weight_kg"] for x in summary), 2),
        "stirrup_count": 0,
        "notes": [
            "Marks P1a, P1b, ... are each panel's bars; T1, T2, ... the top bars over the common edges, scheduled once for both panels, "
            "and T1d, T2d, ... the distribution bars under them.",
            "Bottom bars run to the far face of the beams less cover. Top bars over a common edge extend 0.3 of each panel's span (IS 456 "
            "Annex D-1.5), further where Cl. 24.4.1 raised a panel's support moment; at discontinuous edges half the mid-span steel "
            "extends 0.1 of the span (D-1.6).",
            "Top bars over a continuous side of the floor are scheduled here, 0.3 of the panel's span each side of the beam: leave them "
            "out of the schedule of the slab beyond.",
            "Edge strips one-eighth of each side carry the minimum steel (D-1.2, D-1.7).",
            "Cutting lengths to IS 2502:1963 practice, rounded up to 5 mm. Unit mass from 7850 kg/m3; no wastage or laps.",
        ],
    }


def quantities(inp: SlabPanelsInput, bbs: dict[str, Any]) -> dict[str, Any]:
    xs = [r.clear_span_mm for r in inp.bays_x]
    ys = [r.clear_span_mm for r in inp.bays_y]
    area = sum(a for a in xs) * sum(b for b in ys)  # the clear panels: every product a_i b_j
    concrete = area * inp.thickness_mm * 1e-9
    steel = bbs["total_weight_kg"]
    return {
        "length_m": round((sum(xs) + (len(xs) - 1) * inp.support_width_mm) / 1000.0, 3),
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round(area * 1e-6, 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / concrete, 1) if concrete > 0 else None,
        "basis": [
            "Concrete and soffit formwork over the clear panels; the slab over the beams is measured with the beams.",
            "Steel from the bar bending schedule, the top bars over each common edge once.",
        ],
    }


def drawing(inp: SlabPanelsInput, reinf: dict[str, Any]) -> dict[str, Any]:
    sw = inp.support_width_mm
    dia, c = reinf["dia"], reinf["cover"]
    xs, ys = reinf["bays_x"], reinf["bays_y"]
    x0s, y0s = origins(xs, sw), origins(ys, sw)
    width = x0s[-1] + xs[-1]
    height = y0s[-1] + ys[-1]
    panels = {p["mark"]: p for p in reinf["panels"]}
    model = DrawingModel(f"Slab panels {inp.mark}: reinforcement plan")
    th = max(width, height) / 60.0

    def tag(s: float, layer: str) -> str:
        return f"T{dia} @ {s:.0f} {layer}"

    # ------------------------------------------------------------------ plan
    plan = model.view("plan", "Plan", "to scale")
    for x in [x0 - sw for x0 in x0s] + [width]:
        plan.rect(x, -sw, sw, height + 2 * sw, "support")
    for y in [y0 - sw for y0 in y0s] + [height]:
        plan.rect(-sw, y, width + 2 * sw, sw, "support")
    sides = {"W": inp.west_edge, "E": inp.east_edge, "S": inp.south_edge, "N": inp.north_edge}
    plan.text(width / 2, -sw - 4.2 * th, f"South: {sides['S']}", 0.8 * th, "middle")
    plan.text(width / 2, height + sw + 0.6 * th, f"North: {sides['N']}", 0.8 * th, "middle")
    plan.text(-sw - 4.2 * th, height / 2, f"West: {sides['W']}", 0.8 * th, "middle", vertical=True)
    plan.text(width + sw + 1.4 * th, height / 2, f"East: {sides['E']}", 0.8 * th, "middle", vertical=True)
    for p in reinf["panels"]:
        x0, y0, a, b = x0s[p["i"]], y0s[p["j"]], p["a"], p["b"]
        plan.rect(x0, y0, a, b, "concrete")
        plan.text(x0 + a / 2, y0 + b / 2, p["mark"], 1.6 * th, "middle")
        sp = p["spacing"]
        # a bottom bar each way, labelled: the short span's and the long span's
        sx, sy = (sp["bottom_x"], sp["bottom_y"]) if p["short"] == "x" else (sp["bottom_y"], sp["bottom_x"])
        yb = y0 + 0.3 * b
        plan.line(x0 - (sw - c), yb, x0 + a + (sw - c), yb, "rebar")
        plan.text(x0 + 0.55 * a, yb + 0.3 * th, tag(sx, "B"), 0.75 * th)
        xb = x0 + 0.28 * a
        plan.line(xb, y0 - (sw - c), xb, y0 + b + (sw - c), "rebar")
        plan.text(xb - 0.3 * th, y0 + 0.36 * b, tag(sy, "B"), 0.75 * th, "start", vertical=True)
        tor = p["torsion"]
        if tor.get("corners") and "spacing" in tor:
            ext = tor["extent"]
            for corner in tor["corners"]:
                cx = x0 if corner["x"] == "W" else x0 + a - ext
                cy = y0 if corner["y"] == "S" else y0 + b - ext
                for k in range(5):
                    plan.line(cx + k * ext / 4, cy, cx + k * ext / 4, cy + ext, "stirrup")
                    plan.line(cx, cy + k * ext / 4, cx + ext, cy + k * ext / 4, "stirrup")
    for p in reinf["panels"]:
        x0, y0, a, b = x0s[p["i"]], y0s[p["j"]], p["a"], p["b"]
        for which, key, span in (("long", "top_x_cont", p["lx"]), ("short", "top_y_cont", p["ly"])):
            if key not in p["spacing"]:
                continue
            ext = sl.TOP_EXTENT_FULL * span
            for side in p["outer_continuous"][which]:
                if side in ("W", "E"):
                    xf = x0 if side == "W" else x0 + a
                    sign = 1 if side == "W" else -1
                    y = y0 + 0.62 * b
                    plan.line(xf + sign * ext, y, xf - sign * (sw + ext), y, "stirrup")
                    plan.text(xf - sign * sw / 2, y + 0.3 * th, tag(p["spacing"][key], "T"), 0.75 * th, "middle")
                else:
                    yf = y0 if side == "S" else y0 + b
                    sign = 1 if side == "S" else -1
                    x = x0 + 0.45 * a
                    plan.line(x, yf + sign * ext, x, yf - sign * (sw + ext), "stirrup")
                    plan.text(x - 0.3 * th, yf - sign * sw / 2, tag(p["spacing"][key], "T"), 0.75 * th, "middle", vertical=True)
    for e in reinf["edges"]:
        pa = panels[e["a"]]
        if e["along"] == "x":  # a beam between bays along x: the bars cross it along x
            xf = x0s[pa["i"]] + pa["a"]
            y = y0s[pa["j"]] + 0.62 * pa["b"]
            plan.line(xf - e["extent_a"], y, xf + sw + e["extent_b"], y, "stirrup")
            plan.text(xf + sw / 2, y + 0.3 * th, tag(e["spacing"], "T"), 0.75 * th, "middle")  # over the beam it crosses
        else:
            yf = y0s[pa["j"]] + pa["b"]
            x = x0s[pa["i"]] + 0.45 * pa["a"]
            plan.line(x, yf - e["extent_a"], x, yf + sw + e["extent_b"], "stirrup")
            plan.text(x - 0.3 * th, yf + sw / 2, tag(e["spacing"], "T"), 0.75 * th, "middle", vertical=True)
    for x0, a in zip(x0s, xs, strict=True):
        plan.dim(x0, -sw, x0 + a, -sw, -2.2 * th, f"{a:.0f}", 0.8 * th)
    for y0, b in zip(y0s, ys, strict=True):
        plan.dim(-sw, y0, -sw, y0 + b, -2.2 * th, f"{b:.0f}", 0.8 * th)

    # ------------------------------------------------------------------ sections through the first row and the first column
    _section(model.view("section_x", "Section along x, through the first row", "to scale"), "x", reinf, inp, x0s, xs, panels)
    _section(model.view("section_y", "Section along y, through the first column", "to scale"), "y", reinf, inp, y0s, ys, panels)

    model.notes = [
        f"Concrete M{inp.fck}; bars Fe {inp.fy}. Cover {c:.0f} mm.",
        "Panels P1, P2, ... numbered along x from the south-west corner, row by row. Red: bottom bars (B). Blue: top bars (T) and torsion mats.",
        "Bottom: each panel's short span bars in the outer layer. Top bars over a common edge: one set across the beam (schedule marks T1, T2, ...).",
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()


def _section(view: View, along: str, reinf: dict[str, Any], inp: SlabPanelsInput, starts: list[float], spans: list[float],
             panels: dict[str, dict[str, Any]]) -> None:
    sw, D = inp.support_width_mm, inp.thickness_mm
    dia, c = reinf["dia"], reinf["cover"]
    length = starts[-1] + spans[-1]
    ts = max(length / 70.0, 0.35 * D)
    view.rect(-sw, 0, length + 2 * sw, D, "concrete")
    for x in [x0 - sw for x0 in starts] + [length]:
        view.rect(x, -1.5 * D, sw, 1.5 * D, "support")
    row = [p for p in reinf["panels"] if (p["j"] == 0 if along == "x" else p["i"] == 0)]
    row.sort(key=lambda p: p["i"] if along == "x" else p["j"])
    yt = D - c - dia / 2
    first, last = ("W", "E") if along == "x" else ("S", "N")
    for p, x0, span in zip(row, starts, spans, strict=True):
        outer = p["short"] == along  # this panel's bars along the section are its short span's, in the outer layer
        yb = c + dia / 2 if outer else c + 1.5 * dia
        view.line(x0 - (sw - c), yb, x0 + span + (sw - c), yb, "rebar")
        key = "bottom_x" if outer else "bottom_y"
        view.text(x0 + span / 2, -0.9 * ts, f"{p['mark']}: T{dia} @ {p['spacing'][key]:.0f} B", 0.8 * ts, "middle")
        l_eff = p["lx"] if outer else p["ly"]
        for side, x_edge, sign in ((first, x0, 1), (last, x0 + span, -1)):
            cont_key = "top_x_cont" if outer else "top_y_cont"
            if side in p["outer_continuous"]["long" if outer else "short"] and cont_key in p["spacing"]:
                ext = sl.TOP_EXTENT_FULL * l_eff
                view.line(x_edge + sign * ext, yt, x_edge - sign * (sw + ext), yt, "stirrup")
                view.text(x_edge - sign * sw / 2, D + 0.6 * ts, f"T{dia} @ {p['spacing'][cont_key]:.0f} T", 0.8 * ts, "middle")
            if p["edges"][side] == "discontinuous":
                disc_key = "top_x_disc" if outer else "top_y_disc"
                if disc_key in p["spacing"]:
                    xa = x_edge - sign * (sw - c)
                    view.line(xa, yt, x_edge + sign * sl.DISCONTINUOUS_TOP_EXTENT * l_eff, yt, "stirrup")
                    view.line(xa, yt, xa, c, "stirrup")
        view.dim(x0, -1.5 * D, x0 + span, -1.5 * D, -1.6 * ts, f"{span:.0f}", 0.8 * ts)
    marks = {p["mark"] for p in row}
    for e in reinf["edges"]:
        if e["along"] == along and e["a"] in marks:
            pa = panels[e["a"]]
            face = starts[pa["i"] if along == "x" else pa["j"]] + (pa["a"] if along == "x" else pa["b"])
            view.line(face - e["extent_a"], yt, face + sw + e["extent_b"], yt, "stirrup")
            view.text(face + sw / 2, D + 0.6 * ts, f"T{dia} @ {e['spacing']:.0f} T", 0.8 * ts, "middle")
            view.dim(face - e["extent_a"], D, face, D, 2.0 * ts, f"{e['extent_a']:.0f}", 0.7 * ts)
            view.dim(face + sw, D, face + sw + e["extent_b"], D, 2.0 * ts, f"{e['extent_b']:.0f}", 0.7 * ts)
    view.dim(length + sw, 0, length + sw, D, 1.4 * ts, f"D = {D:.0f}", 0.8 * ts)
