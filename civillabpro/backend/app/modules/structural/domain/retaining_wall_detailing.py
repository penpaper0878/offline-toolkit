"""Retaining wall detailing: bar bending schedule, quantities, a section through the wall and an elevation of its earth face.

The schedule and the take-off are for one panel of the wall, its length between contraction joints. A shear key below the stem
has U-bars, a leg on each face rising into the base to below its top bars, and bars along the wall inside them (interpretation 195).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from app.engineering.drawing import DrawingModel, View
from app.engineering.rebar import bar_unit_weight, bend_radius
from app.modules.structural.domain.earthwork import PCC_THICKNESS_MM, Earthwork, basis, earthwork

if TYPE_CHECKING:
    from app.modules.structural.domain.retaining_wall import RetainingWallInput


def _ceil5(x: float) -> float:
    return math.ceil(x / 5.0 - 1e-9) * 5.0


def count(length: float, cover: float, dia: float, spacing: float) -> int:
    """Bars at a spacing across a length, the first and last at the cover."""
    return int(math.floor((length - 2.0 * cover - dia) / spacing + 1e-9)) + 1


def front_length(r: dict[str, Any]) -> float:
    """The battered front face of the stem, along its slope."""
    return math.hypot(r["h"], r["tb"] - r["tt"])


def key_legs(r: dict[str, Any]) -> tuple[float, float]:
    """The key's U-bars, outside dimensions: each leg from the key's bottom cover up into the base to below its top bars, and across."""
    c, Db, ky = r["cover"], r["db"], r["key"]
    return ky["a"] + Db - 2.0 * c - r["top"]["dia"], ky["w"] - 2.0 * c


def key_along_count(r: dict[str, Any]) -> int:
    """Bars along the wall on each face of the key, at least two."""
    ky = r["key"]
    return max(2, int(math.floor((ky["a"] - r["cover"]) / ky["along"]["spacing"] + 1e-9)) + 1)


def bar_schedule(inp: RetainingWallInput, r: dict[str, Any]) -> dict[str, Any]:
    c, Lw, h, Db, B = r["cover"], r["length"], r["h"], r["db"], r["B"]
    st, top, bot = r["stem"], r["top"], r["bottom"]
    items: list[dict[str, Any]] = []

    def add(desc: str, shape: str, dia: int, n: int, dims: dict[str, float], length: float, formula: str) -> None:
        uw = bar_unit_weight(dia)
        length = _ceil5(length)
        items.append({"mark": chr(ord("a") + len(items)), "description": desc, "shape": shape, "dia": dia, "count": n,
                      "dims": {k: round(v, 0) for k, v in dims.items()}, "cutting_length_mm": length,
                      "total_length_m": round(n * length / 1000.0, 3), "unit_weight_kg_m": round(uw, 4),
                      "weight_kg": round(n * length / 1000.0 * uw, 2), "formula": formula})

    # the stem's earth face: L-bars down into the base, the leg along the bottom towards the toe
    dia = st["dia"]
    leg_out = st["leg"] + bend_radius(dia, float(inp.fy)) + dia
    n_stem = count(Lw, c, dia, st["spacing"])
    full = Db + h - 2.0 * c
    if st["cut"] is None:
        add(f"Stem, earth face, T{dia} at {st['spacing']:.0f}, into the base", "L, leg towards the toe", dia, n_stem, {"A": full, "B": leg_out},
            full + leg_out - 2 * dia, "A + B - 2d (one 90 deg bend); A = D_b + h - 2 cover, B = leg + r + d")
    else:
        n_long = (n_stem + 1) // 2
        add(f"Stem, earth face, T{dia} at {2 * st['spacing']:.0f}, to the top", "L, leg towards the toe", dia, n_long, {"A": full, "B": leg_out},
            full + leg_out - 2 * dia, "A + B - 2d (one 90 deg bend); A = D_b + h - 2 cover, B = leg + r + d")
        cut = Db - c + st["cut"]
        add(f"Stem, earth face, T{dia} at {2 * st['spacing']:.0f} between them, stopped {st['cut']:.0f} above the base", "L, leg towards the toe", dia,
            n_stem - n_long, {"A": cut, "B": leg_out}, cut + leg_out - 2 * dia, "A + B - 2d; A = D_b - cover + height above the base")
    fr = r["front"]
    up = Db - 2.0 * c - bot["dia"] + front_length(r)
    add(f"Stem, front face, vertical, T{fr['dia']} at {fr['spacing']:.0f}", "straight, cranked at the top of the base to the batter", fr["dia"],
        count(Lw, c, fr["dia"], fr["spacing"]), {"A": up}, up, "A = from the bottom bars to the top cover, along the front face")
    hz = r["horizontal"]
    n_h = int(math.floor((h - c) / hz["spacing"] + 1e-9)) + 1
    for face in ("earth face", "front face"):
        add(f"Stem, horizontal, {face}, T{hz['dia']} at {hz['spacing']:.0f}", "straight", hz["dia"], n_h, {"A": Lw - 2 * c}, Lw - 2 * c,
            "A = panel length - 2 cover")
    # the base: bars across it from end to end, bent at both ends to the other face
    leg = Db - 2.0 * c
    for lay, what, shape in ((bot, "bottom, the toe's", "bent up 90 deg both ends"), (top, "top, the heel's", "bent down 90 deg both ends")):
        d = lay["dia"]
        add(f"Base, {what} bars across, T{d} at {lay['spacing']:.0f}", shape, d, count(Lw, c, d, lay["spacing"]), {"A": B - 2 * c, "B": leg},
            B - 2 * c + 2 * leg - 4 * d, "A + 2B - 2 x 2d (two 90 deg bends); A = base - 2 cover, B = D_b - 2 cover")
    bs = r["base"]
    n_l = count(B, c, bs["dia"], bs["spacing"])
    for face in ("top", "bottom"):
        add(f"Base, along the wall, {face}, T{bs['dia']} at {bs['spacing']:.0f}", "straight", bs["dia"], n_l, {"A": Lw - 2 * c}, Lw - 2 * c,
            "A = panel length - 2 cover")
    ky = r.get("key")
    if ky is not None:
        up, across = key_legs(r)
        d = ky["dia"]
        add(f"Shear key, U-bars T{d} at {ky['spacing']:.0f}, into the base", "U, legs up into the base", d, count(Lw, c, d, ky["spacing"]),
            {"A": up, "B": across}, 2 * up + across - 4 * d,
            "2A + B - 2 x 2d (two 90 deg bends); A = key depth + D_b - 2 cover - top bar, B = key width - 2 cover")
        al = ky["along"]
        add(f"Shear key, along the wall, both faces, T{al['dia']} at {al['spacing']:.0f}", "straight", al["dia"], 2 * key_along_count(r),
            {"A": Lw - 2 * c}, Lw - 2 * c, "A = panel length - 2 cover")
    by_dia: dict[int, list[float]] = {}
    for it in items:
        row = by_dia.setdefault(it["dia"], [0.0, 0.0])
        row[0] += it["total_length_m"]
        row[1] += it["weight_kg"]
    total = round(sum(i["weight_kg"] for i in items), 2)
    return {
        "member": inp.mark, "members": 1, "items": items,
        "summary": [{"dia": d, "length_m": round(v[0], 2), "weight_kg": round(v[1], 2)} for d, v in sorted(by_dia.items())],
        "total_weight_kg": total, "stirrup_count": 0,
        "notes": [
            f"One panel of the wall, {Lw:.0f} mm long between contraction joints; the bars along the wall stop at the joints.",
            "The stem's bars on the earth face are outermost, standing in the base with their legs along the bottom towards the toe; the "
            "horizontal bars lie inside them.",
            "The base's bars across it are outermost, top and bottom, bent at both ends to the other face; the bars along the wall lie on them.",
            *(["The shear key's U-bars stand in the base between its bottom bars, their legs up to below the top bars; the bars along the "
               "wall lie inside them."] if ky is not None else []),
            "Cutting lengths to IS 2502:1963 practice, rounded up to 5 mm. Unit mass from 7850 kg/m3; no wastage.",
        ],
    }


def quantities(inp: RetainingWallInput, r: dict[str, Any], bbs: dict[str, Any]) -> dict[str, Any]:
    """The take-off of one panel: the concrete of the stem and the base, the formwork to their faces and ends, the steel from the
    schedule, the levelling course, and the excavation from the ground in front with its backfill (interpretation 121)."""
    Lw, h, Db, B, tt, tb, hr, df = r["length"], r["h"], r["db"], r["B"], r["tt"], r["tb"], r["hr"], r["df"]
    ky = r.get("key")
    key_area = ky["w"] * ky["a"] if ky is not None else 0.0
    section = (tt + tb) / 2.0 * h + B * Db + key_area
    concrete = section * Lw * 1e-9
    base_concrete = B * Db * Lw * 1e-9
    formwork = (front_length(r) + h + 2.0 * Db) * Lw * 1e-6 + 2.0 * section * 1e-6
    steel = bbs["total_weight_kg"]
    tg = tt + (tb - tt) * hr / h  # the stem's thickness at the ground in front
    ew = earthwork([(B, Lw)], [], base_concrete, [((tb + tg) / 2.0, Lw, Db)], df)
    if ky is not None:  # the key passes through the levelling course into a trench below it, which its concrete fills
        trench = ky["w"] * Lw * 1e-9
        ew = Earthwork(ew.pcc_m3 - trench * PCC_THICKNESS_MM,
                       None if ew.excavation_m3 is None else ew.excavation_m3 + trench * (ky["a"] - PCC_THICKNESS_MM), ew.backfill_m3)
    return {
        "length_m": round(Lw / 1000.0, 3),
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round(formwork, 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / concrete, 1) if concrete > 0 else None,
        **ew.quantities(),
        "basis": ["Reinforced concrete of the stem and the base of one panel" + (", and of the shear key" if ky is not None else "") +
                  "; formwork to both faces of the stem, the base's two edges and the panel's two ends" +
                  (", the key cast against the earth." if ky is not None else "."),
                  *basis(ew, df, "the base", "the stem", "the base"),
                  *([f"The shear key's trench, {ky['w']:.0f} mm wide and {ky['a'] - PCC_THICKNESS_MM:.0f} mm deep below the levelling course, "
                     "the length of the panel, is in the excavation; the key's concrete fills it."] if ky is not None else []),
                  "The fill retained behind the wall above the ground in front, the filter and the weep holes are measured with the site's earthwork."],
    }


def _section(view: View, r: dict[str, Any], inp: RetainingWallInput) -> None:
    c, h, Db, B, tt, tb, T, heel, df, H = r["cover"], r["h"], r["db"], r["B"], r["tt"], r["tb"], r["toe"], r["heel"], r["df"], r["H"]
    st, top, bot, fr, hz, bs = r["stem"], r["top"], r["bottom"], r["front"], r["horizontal"], r["base"]
    th = max(B, H) / 40.0
    xb = T + tb  # the earth face
    rise = heel * math.tan(math.radians(r["beta"]))
    ky = r.get("key")
    if ky is None:
        view.rect(-150, -PCC_THICKNESS_MM, B + 300, PCC_THICKNESS_MM, "support")
    else:
        view.rect(-150, -PCC_THICKNESS_MM, T + 150, PCC_THICKNESS_MM, "support")
        view.rect(T + ky["w"], -PCC_THICKNESS_MM, B + 150 - T - ky["w"], PCC_THICKNESS_MM, "support")
        _key(view, r, th)
    view.polyline([(0, 0), (B, 0), (B, Db), (xb, Db), (xb, Db + h), (xb - tt, Db + h), (T, Db), (0, Db)], closed=True, layer="concrete")
    view.line(-0.25 * B, df, T, df, "support")  # the ground in front
    view.line(xb, Db + h, B + 0.25 * B, Db + h + rise * 1.25, "support")  # the backfill's surface
    if r.get("water") is not None:
        _water(view, r, th)
    if r.get("layers"):
        _layers(view, r, th)
    # the stem's earth face bars: to the top, and the alternate bars stopped; the leg along the bottom towards the toe
    x = xb - c - st["dia"] / 2
    yb = c + st["dia"] / 2
    leg_end = x - (st["leg"] + bend_radius(st["dia"], float(inp.fy)) + st["dia"] / 2)
    view.polyline([(x, Db + h - c), (x, yb), (leg_end, yb)], closed=False, layer="rebar")
    if st["cut"] is not None:
        view.polyline([(x - 1.5 * st["dia"], Db + st["cut"]), (x - 1.5 * st["dia"], yb + st["dia"]), (leg_end, yb + st["dia"])], closed=False, layer="rebar")
    # the front face's vertical bars along the batter, and the horizontal bars seen end on
    xf = T + c + fr["dia"] / 2
    view.polyline([(xf, c + bot["dia"]), (xf, Db), (xb - tt + c + fr["dia"] / 2, Db + h - c)], closed=False, layer="rebar")
    n_h = int(math.floor((h - c) / hz["spacing"] + 1e-9)) + 1
    for i in range(n_h):
        y = Db + h - c - i * hz["spacing"]
        z = Db + h - y
        front = xb - (tt + (tb - tt) * z / h)
        view.circle(x - st["dia"] / 2 - hz["dia"] / 2 - 1.0, y, hz["dia"] / 2, "rebar")
        view.circle(front + c + fr["dia"] + hz["dia"] / 2, y, hz["dia"] / 2, "rebar")
    # the base's bars across it, bent at both ends, and the bars along the wall seen end on
    yt, yl = Db - c - top["dia"] / 2, c + bot["dia"] / 2
    view.polyline([(c + bot["dia"] / 2, Db - c), (c + bot["dia"] / 2, yl), (B - c - bot["dia"] / 2, yl), (B - c - bot["dia"] / 2, Db - c)],
                  closed=False, layer="rebar")
    view.polyline([(c + top["dia"] / 2 + 2 * bot["dia"], c), (c + top["dia"] / 2 + 2 * bot["dia"], yt), (B - c - top["dia"] / 2 - 2 * bot["dia"], yt),
                   (B - c - top["dia"] / 2 - 2 * bot["dia"], c)], closed=False, layer="rebar")
    n_l = max(2, int(math.floor((B - 2 * c - bs["dia"]) / bs["spacing"] + 1e-9)) + 1)
    for i in range(n_l):
        xl = c + bs["dia"] / 2 + i * bs["spacing"]
        view.circle(xl, yl + bot["dia"] / 2 + bs["dia"] / 2, bs["dia"] / 2, "rebar")
        view.circle(xl, yt - top["dia"] / 2 - bs["dia"] / 2, bs["dia"] / 2, "rebar")
    # dimensions; the labels stacked over the backfill, each with a leader to its bars
    below = -PCC_THICKNESS_MM if ky is None else -ky["a"]
    view.dim(0, below, T, below, -1.6 * th, f"{T:.0f}", th)
    view.dim(T, below, xb, below, -2.8 * th, f"{tb:.0f}", th)
    view.dim(xb, below, B, below, -1.6 * th, f"{heel:.0f}", th)
    view.dim(0, below, B, below, -4.2 * th, f"B = {B:.0f}", th)
    view.dim(B, 0, B, Db, 1.6 * th, f"{Db:.0f}", th)
    view.dim(B, Db, B, Db + h, 1.6 * th, f"h = {h:.0f}", th)
    view.dim(-0.25 * B, 0, -0.25 * B, df, -1.2 * th, f"D_f = {df:.0f}", th)
    view.dim(-0.25 * B, df, -0.25 * B, H, -1.2 * th, f"h_r = {r['hr']:.0f}", th)
    view.dim(xb - tt, Db + h, xb, Db + h, 1.4 * th, f"{tt:.0f}", th)
    tx = xb + max(0.25 * heel, 2.0 * th)
    for k, ((px, py), text) in enumerate((
            ((x, Db + 0.85 * h), f"T{st['dia']} @ {st['spacing']:.0f} earth face"),
            ((x - st["dia"] / 2 - hz["dia"], Db + 0.62 * h), f"{hz['label']} horizontal, both faces"),
            ((xf + (tb - tt) * 0.3, Db + 0.4 * h), f"{fr['label']} front face"))):
        view.leader(px, py, tx, Db + h - (0.6 + 1.9 * k) * th, text, th)
    tb_x = xb + max(0.45 * heel, 3.0 * th)
    y0 = Db + 2.8 * th  # the lowest of the base's labels; lifted above the water table where that would cross them
    if r.get("water") is not None and y0 - 0.6 * th <= H - r["water"] <= y0 + 4.8 * th:
        y0 = H - r["water"] + 0.9 * th
    for k, ((px, py), text) in enumerate((
            ((xb + 0.1 * heel, yt), f"{top['label']} top"),
            ((xb + 0.2 * heel, yl), f"{bot['label']} bottom"),
            ((xb + 0.3 * heel, yl + bot["dia"] + bs["dia"]), f"{bs['label']} along, top and bottom"))):
        view.leader(px, py, tb_x, y0 + (3.8 - 1.9 * k) * th, text, th)


def _water(view: View, r: dict[str, Any], th: float) -> None:
    """The water table: level behind the wall, and in front where it lies below the ground there; a triangle marks it."""
    B, T, tb, df, H = r["B"], r["toe"], r["tb"], r["df"], r["H"]
    y = H - r["water"]
    if y <= -PCC_THICKNESS_MM:
        return
    xb, x1 = T + tb, B + 0.25 * B
    view.line(xb, y, x1, y, "centerline")
    if y < df:
        view.line(-0.25 * B, y, T, y, "centerline")
    xm = x1 - 0.6 * th  # the marker at the line's end and the words beyond it, clear of the bars' labels over the backfill
    view.polyline([(xm - 0.5 * th, y + 0.9 * th), (xm + 0.5 * th, y + 0.9 * th), (xm, y)], closed=True, layer="support")
    view.text(x1 + 0.3 * th, y - 0.3 * th, f"water table, {r['water']:.0f} below the top", 0.8 * th)


def _layers(view: View, r: dict[str, Any], th: float) -> None:
    """The boundaries between the soil's layers, drawn behind the wall (and in front where below the ground there), each layer's
    properties written over the backfill (interpretation 204)."""
    B, T, tb, df, H = r["B"], r["toe"], r["tb"], r["df"], r["H"]
    xb, x1 = T + tb, B + 0.25 * B
    for i, ly in enumerate(r["layers"]):
        y = H - ly["top"]
        if i > 0 and y > -PCC_THICKNESS_MM:
            view.line(xb, y, x1, y, "support")
            if y < df:
                view.line(-0.25 * B, y, T, y, "support")
        words = f"gamma {ly['gamma']:g}, phi {ly['phi']:g}" + (f", c' {ly['c']:g}" if ly["c"] else "")
        view.text(x1 + 0.3 * th, y - 1.2 * th if i > 0 else H - 1.2 * th, words if len(r["layers"]) == 1 else f"layer {i + 1}: {words}", 0.7 * th)


def _key(view: View, r: dict[str, Any], th: float) -> None:
    """The shear key below the stem: its outline, the U-bar rising into the base, the bars along the wall, its size and a leader."""
    c, Db, T, ky = r["cover"], r["db"], r["toe"], r["key"]
    w, a, d, al = ky["w"], ky["a"], ky["dia"], ky["along"]
    view.polyline([(T, 0), (T, -a), (T + w, -a), (T + w, 0)], closed=False, layer="concrete")
    top = Db - c - r["top"]["dia"]
    x0, x1, y0 = T + c + d / 2, T + w - c - d / 2, -a + c + d / 2
    view.polyline([(x0, top), (x0, y0), (x1, y0), (x1, top)], closed=False, layer="rebar")
    n = key_along_count(r)
    lo, hi = y0 + d / 2 + al["dia"] / 2, -al["dia"] / 2
    for i in range(n):
        y = lo + (hi - lo) * i / (n - 1)
        view.circle(x0 + d / 2 + al["dia"] / 2, y, al["dia"] / 2, "rebar")
        view.circle(x1 - d / 2 - al["dia"] / 2, y, al["dia"] / 2, "rebar")
    view.dim(T + w, 0, T + w, -a, 1.4 * th, f"{a:.0f}", th)
    view.leader(x0, -0.5 * a, T - max(0.6 * T, 3.0 * th), -0.5 * a - 1.2 * th, f"key {w:.0f} wide, {ky['label']}, {al['label']} along", th)


def _elevation(view: View, r: dict[str, Any]) -> None:
    """The earth face over the first 3 m of the panel: the vertical bars, those stopped, and the horizontal bars."""
    c, h, Db, Lw = r["cover"], r["h"], r["db"], r["length"]
    st, hz = r["stem"], r["horizontal"]
    shown = min(Lw, 3000.0)
    th = max(shown, h) / 30.0
    view.rect(0, 0, shown, Db, "concrete")
    view.rect(0, Db, shown, h, "concrete")
    n = int(math.floor((shown - 2 * c - st["dia"]) / st["spacing"] + 1e-9)) + 1
    for i in range(n):
        x = c + st["dia"] / 2 + i * st["spacing"]
        top = Db + (h - c if st["cut"] is None or i % 2 == 0 else st["cut"])
        view.line(x, c, x, top, "rebar")
    n_h = int(math.floor((h - c) / hz["spacing"] + 1e-9)) + 1
    for i in range(n_h):
        y = Db + h - c - i * hz["spacing"]
        view.line(c, y, shown - c, y, "stirrup")
    view.dim(0, 0, 0, Db, -1.4 * th, f"{Db:.0f}", th)
    view.dim(0, Db, 0, Db + h, -1.4 * th, f"h = {h:.0f}", th)
    if st["cut"] is not None:
        view.dim(shown, Db, shown, Db + st["cut"], 1.4 * th, f"{st['cut']:.0f}", th)
        view.leader(c + st["dia"] / 2 + st["spacing"], Db + 0.9 * st["cut"], shown + 0.08 * shown, Db + st["cut"] + 1.5 * th,
                    "alternate bars stopped", th)
    view.leader(c + st["dia"] / 2, Db + h - 2 * c, 0.1 * shown, Db + h + 1.6 * th, f"{st['label']}", th)
    view.leader(shown - c, Db + h - c - hz["spacing"], shown + 0.08 * shown, Db + 0.75 * h, f"{hz['label']} horizontal", th)
    view.dim(0, Db + h, shown, Db + h, 3.2 * th, f"{shown:.0f} of {Lw:.0f}", th)


def drawing(inp: RetainingWallInput, r: dict[str, Any]) -> dict[str, Any]:
    model = DrawingModel(f"Retaining wall {inp.mark}: reinforcement details")
    _section(model.view("section", "Section through the wall", "to scale"), r, inp)
    _elevation(model.view("elevation", "Elevation of the earth face", "to scale"), r)
    model.notes = [
        f"Concrete M{inp.fck}; bars Fe {inp.fy}. Clear cover {r['cover']:.0f} mm on every face.",
        f"Panels {r['length']:.0f} mm long between contraction joints; the bars along the wall stop at the joints.",
        *(["Backfill with free-draining material behind the stem, with weep holes through it and a filter; the design assumes no water pressure."]
          if r.get("water") is None else
          [f"The design takes a water table {r['water']:.0f} mm below the top of the backfill, with its pressure on the wall and the uplift "
           "under the base; weep holes and a filter would lower it."]),
        *([f"The design takes the earthquake, alpha_h {r['quake']['ah']:g} and alpha_v {r['quake']['av']:g}: Mononobe and Okabe's pressure and "
           "the inertia of the wall and the soil over the heel (IS 1893 (Part 3))."] if r.get("quake") else []),
        *([("The design takes the soil in " + {2: "two", 3: "three"}[len(r["layers"])] + " level layers as drawn, the deepest under the base and in "
            "front" if len(r["layers"]) > 1 else "The design takes a cohesive soil") + (", its cohesion lowering the pressure; check "
            + ("the layers and " if len(r["layers"]) > 1 else "") + "the soil's strength on site before backfilling."
            if any(ly["c"] for ly in r["layers"]) else "; check the layers on site before backfilling.")]
          if r.get("layers") else []),
        *({"passive": ["The design counts the passive pressure of the soil in front of the base: that soil must never be dug away."],
           "key": ["Cast the shear key against the undisturbed soil of its trench; the design counts the passive pressure in front of it, so the "
                   "soil in front must never be dug away."] if r.get("key") else []}.get(inp.sliding_resistance, [])),
        f"Cast the base on a {PCC_THICKNESS_MM:.0f} mm levelling course.",
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()
