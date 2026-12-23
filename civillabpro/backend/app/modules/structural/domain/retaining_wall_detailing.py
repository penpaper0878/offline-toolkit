"""Retaining wall detailing: bar bending schedule, quantities, a section through the wall and an elevation of its earth face.

The schedule and the take-off are for one panel of the wall, its length between contraction joints. A shear key below the stem
has U-bars, a leg on each face rising into the base to below its top bars, and bars along the wall inside them (interpretation 195).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from app.engineering.drawing import DrawingModel, View
from app.engineering.rebar import bar_unit_weight, bend_radius
from app.modules.structural.domain.earthwork import Earthwork, basis, box, dig_of, earthwork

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


def _adder(items: list[dict[str, Any]]) -> Callable[[str, str, int, int, dict[str, float], float, str], None]:
    """A function adding a row to the schedule: its mark, cutting length rounded up to 5 mm, and weight."""

    def add(desc: str, shape: str, dia: int, n: int, dims: dict[str, float], length: float, formula: str) -> None:
        uw = bar_unit_weight(dia)
        length = _ceil5(length)
        mark = chr(ord("a") + len(items)) if len(items) < 26 else "a" + chr(ord("a") + len(items) - 26)
        items.append({"mark": mark, "description": desc, "shape": shape, "dia": dia, "count": n,
                      "dims": {k: round(v, 0) for k, v in dims.items()}, "cutting_length_mm": length,
                      "total_length_m": round(n * length / 1000.0, 3), "unit_weight_kg_m": round(uw, 4),
                      "weight_kg": round(n * length / 1000.0 * uw, 2), "formula": formula})

    return add


def _schedule(inp: RetainingWallInput, items: list[dict[str, Any]], stirrups: int, notes: list[str]) -> dict[str, Any]:
    by_dia: dict[int, list[float]] = {}
    for it in items:
        row = by_dia.setdefault(it["dia"], [0.0, 0.0])
        row[0] += it["total_length_m"]
        row[1] += it["weight_kg"]
    return {
        "member": inp.mark, "members": 1, "items": items,
        "summary": [{"dia": d, "length_m": round(v[0], 2), "weight_kg": round(v[1], 2)} for d, v in sorted(by_dia.items())],
        "total_weight_kg": round(sum(i["weight_kg"] for i in items), 2), "stirrup_count": stirrups, "notes": notes,
    }


def _key_items(r: dict[str, Any], add: Callable[[str, str, int, int, dict[str, float], float, str], None]) -> None:
    c, Lw, ky = r["cover"], r["length"], r["key"]
    up, across = key_legs(r)
    d = ky["dia"]
    add(f"Shear key, U-bars T{d} at {ky['spacing']:.0f}, into the base", "U, legs up into the base", d, count(Lw, c, d, ky["spacing"]),
        {"A": up, "B": across}, 2 * up + across - 4 * d,
        "2A + B - 2 x 2d (two 90 deg bends); A = key depth + D_b - 2 cover - top bar, B = key width - 2 cover")
    al = ky["along"]
    add(f"Shear key, along the wall, both faces, T{al['dia']} at {al['spacing']:.0f}", "straight", al["dia"], 2 * key_along_count(r),
        {"A": Lw - 2 * c}, Lw - 2 * c, "A = panel length - 2 cover")


def bar_schedule(inp: RetainingWallInput, r: dict[str, Any]) -> dict[str, Any]:
    c, Lw, h, Db, B = r["cover"], r["length"], r["h"], r["db"], r["B"]
    st, top, bot = r["stem"], r["top"], r["bottom"]
    items: list[dict[str, Any]] = []
    add = _adder(items)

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
        _key_items(r, add)
    return _schedule(inp, items, 0, [
            f"One panel of the wall, {Lw:.0f} mm long between contraction joints; the bars along the wall stop at the joints.",
            "The stem's bars on the earth face are outermost, standing in the base with their legs along the bottom towards the toe; the "
            "horizontal bars lie inside them.",
            "The base's bars across it are outermost, top and bottom, bent at both ends to the other face; the bars along the wall lie on them.",
            *(["The shear key's U-bars stand in the base between its bottom bars, their legs up to below the top bars; the bars along the "
               "wall lie inside them."] if ky is not None else []),
            "Cutting lengths to IS 2502:1963 practice, rounded up to 5 mm. Unit mass from 7850 kg/m3; no wastage.",
        ])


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
    dig = dig_of(inp)
    ew = earthwork([box(0, B, 0, Lw)], [], base_concrete, [((tb + tg) / 2.0, Lw, Db)], df, dig)
    if ky is not None:  # the key passes through the levelling course into a trench below it, which its concrete fills
        trench = ky["w"] * Lw * 1e-9
        pcc = dig.pcc_thickness
        ew = Earthwork(ew.pcc_m3 - trench * min(ky["a"], pcc),
                       None if ew.excavation_m3 is None else ew.excavation_m3 + trench * max(ky["a"] - pcc, 0.0), ew.backfill_m3)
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
                  *basis(ew, df, "the base", "the stem", "the base", dig),
                  *([_key_basis(ky, dig.pcc_thickness)] if ky is not None else []),
                  "The fill retained behind the wall above the ground in front, the filter and the weep holes are measured with the site's earthwork."],
    }


def _key_basis(ky: dict[str, Any], pcc: float) -> str:
    """How the shear key meets the levelling course and the excavation (interpretation 214)."""
    w, a = ky["w"], ky["a"]
    within = ("; the levelling course is left out where the key passes" + (f", {a:.0f} of its {pcc:.0f} mm" if a < pcc else "")) if pcc > 0 else ""
    if a > pcc:
        below = "levelling course" if pcc > 0 else "base"
        return (f"The shear key's trench, {w:.0f} mm wide and {a - pcc:.0f} mm deep below the {below}, the length of the panel, is in the "
                f"excavation; the key's concrete fills it{within}.")
    return f"The shear key, {a:.0f} mm deep, lies within the levelling course, no trench below it{within}."


def _section(view: View, r: dict[str, Any], inp: RetainingWallInput) -> None:
    c, h, Db, B, tt, tb, T, heel, df, H = r["cover"], r["h"], r["db"], r["B"], r["tt"], r["tb"], r["toe"], r["heel"], r["df"], r["H"]
    st, top, bot, fr, hz, bs = r["stem"], r["top"], r["bottom"], r["front"], r["horizontal"], r["base"]
    th = max(B, H) / 40.0
    xb = T + tb  # the earth face
    rise = heel * math.tan(math.radians(r["beta"]))
    ky = r.get("key")
    dig = dig_of(inp)
    pcc, m = dig.pcc_thickness, dig.pcc_margin
    if pcc > 0 and ky is None:
        view.rect(-m, -pcc, B + 2 * m, pcc, "support")
    elif pcc > 0:
        view.rect(-m, -pcc, T + m, pcc, "support")
        view.rect(T + ky["w"], -pcc, B + m - T - ky["w"], pcc, "support")
    if ky is not None:
        _key(view, r, th)
    view.polyline([(0, 0), (B, 0), (B, Db), (xb, Db), (xb, Db + h), (xb - tt, Db + h), (T, Db), (0, Db)], closed=True, layer="concrete")
    view.line(-0.25 * B, df, T, df, "support")  # the ground in front
    view.line(xb, Db + h, B + 0.25 * B, Db + h + rise * 1.25, "support")  # the backfill's surface
    if r.get("water") is not None:
        _water(view, r, th, pcc)
    if r.get("layers"):
        _layers(view, r, th, pcc)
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
    below = -pcc if ky is None else -ky["a"]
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


def _water(view: View, r: dict[str, Any], th: float, pcc: float) -> None:
    """The water table: level behind the wall, and in front where it lies below the ground there; a triangle marks it."""
    B, T, tb, df, H = r["B"], r["toe"], r["tb"], r["df"], r["H"]
    y = H - r["water"]
    if y <= -pcc:
        return
    xb, x1 = T + tb, B + 0.25 * B
    view.line(xb, y, x1, y, "centerline")
    if y < df:
        view.line(-0.25 * B, y, T, y, "centerline")
    xm = x1 - 0.6 * th  # the marker at the line's end and the words beyond it, clear of the bars' labels over the backfill
    view.polyline([(xm - 0.5 * th, y + 0.9 * th), (xm + 0.5 * th, y + 0.9 * th), (xm, y)], closed=True, layer="support")
    view.text(x1 + 0.3 * th, y - 0.3 * th, f"water table, {r['water']:.0f} below the top", 0.8 * th)


def _layers(view: View, r: dict[str, Any], th: float, pcc: float) -> None:
    """The boundaries between the soil's layers, drawn behind the wall (and in front where below the ground there), each layer's
    properties written over the backfill (interpretation 204)."""
    B, T, tb, df, H = r["B"], r["toe"], r["tb"], r["df"], r["H"]
    xb, x1 = T + tb, B + 0.25 * B
    up = (x1 - xb) * math.tan(math.radians(r.get("beta") or 0.0))  # behind the wall the layers run parallel to the backfill (interpretation 212)
    for i, ly in enumerate(r["layers"]):
        y = H - ly["top"]
        if i > 0 and y > -pcc:
            view.line(xb, y, x1, y + up, "support")
            if y < df:
                view.line(-0.25 * B, y, T, y, "support")
        words = f"gamma {ly['gamma']:g}, phi {ly['phi']:g}" + (f", c' {ly['c']:g}" if ly["c"] else "")
        view.text(x1 + 0.3 * th, (y if i > 0 else H) + up - 1.2 * th, words if len(r["layers"]) == 1 else f"layer {i + 1}: {words}", 0.7 * th)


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
        *([("The design takes the soil in " + {2: "two", 3: "three"}[len(r["layers"])] + (" layers parallel to the backfill" if r.get("beta") else
            " level layers") + " as drawn, the deepest under the base and in front" if len(r["layers"]) > 1 else "The design takes a cohesive soil")
           + (", its cohesion lowering the pressure; check "
            + ("the layers and " if len(r["layers"]) > 1 else "") + "the soil's strength on site before backfilling."
            if any(ly["c"] for ly in r["layers"]) else "; check the layers on site before backfilling.")]
          if r.get("layers") else []),
        *({"passive": ["The design counts the passive pressure of the soil in front of the base: that soil must never be dug away."],
           "key": ["Cast the shear key against the undisturbed soil of its trench; the design counts the passive pressure in front of it, so the "
                   "soil in front must never be dug away."] if r.get("key") else []}.get(inp.sliding_resistance, [])),
        *([f"Cast the base on a {inp.pcc_thickness_mm:.0f} mm levelling course."] if inp.pcc_thickness_mm > 0 else []),
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()


# ---------------------------------------------------------------------------------------------------------------- counterfort walls

def band_rows(z1: float, z2: float, spacing: float) -> int:
    """Rows of horizontal bars or ties in a band of the stem's height at a spacing: one a spacing, at least one."""
    return max(1, int(math.ceil((z2 - z1) / spacing - 1e-9)))


def counterfort_bar(r: dict[str, Any], fy: float) -> tuple[float, float, float, float]:
    """A counterfort's bars, outside dimensions: (A along the back edge from the stem's top cover to the base's top, B down through the
    base, C the leg along the bottom, the deduction for the bends: 1d for the bend at the base's top while it is not more than 45
    degrees, 2d beyond, and 2d for the 90-degree bend)."""
    c, h, Db, cf = r["cover"], r["h"], r["db"], r["counterfort"]
    d = cf["dia"]
    theta = math.atan2(r["heel"], h)
    return ((h - c) / math.cos(theta), Db - 2.0 * c, cf["leg"] + bend_radius(d, fy) + d,
            (1.0 if theta <= math.radians(45.0) + 1e-9 else 2.0) * d + 2.0 * d)


def counterfort_bar_schedule(inp: RetainingWallInput, r: dict[str, Any]) -> dict[str, Any]:
    c, Lw, h, Db, B, heel, t = r["cover"], r["length"], r["h"], r["db"], r["B"], r["heel"], r["tb"]
    st, vb, fr, top, bot, al, cf, vt = r["stem"], r["vertical"], r["front"], r["top"], r["bottom"], r["along"], r["counterfort"], r["vties"]
    n_cf = r["panel"]["n"]
    items: list[dict[str, Any]] = []
    add = _adder(items)
    for face, key in (("earth face", "back"), ("front face", "front")):
        for i, b in enumerate(st["bands"], start=1):
            dia = b["dia"]
            add(f"Stem, horizontal, {face}, band {i}, T{dia} at {b[key]:.0f}", "straight, through the counterforts", dia,
                band_rows(b["z1"], b["z2"], b[key]), {"A": Lw - 2 * c}, Lw - 2 * c, "A = panel length - 2 cover; one row a spacing of the band")
    d = vb["dia"]
    leg_out = vb["leg"] + bend_radius(d, float(inp.fy)) + d
    full = Db + h - 2.0 * c
    add(f"Stem, vertical, earth face, T{d} at {vb['spacing']:.0f}, into the base", "L, leg towards the toe", d, count(Lw, c, d, vb["spacing"]),
        {"A": full, "B": leg_out}, full + leg_out - 2 * d, "A + B - 2d (one 90 deg bend); A = D_b + h - 2 cover, B = leg + r + d")
    up = Db - 2.0 * c - bot["dia"] + h
    add(f"Stem, vertical, front face, T{fr['dia']} at {fr['spacing']:.0f}", "straight", fr["dia"], count(Lw, c, fr["dia"], fr["spacing"]), {"A": up}, up,
        "A = from the bottom bars to the top cover")
    leg = Db - 2.0 * c
    for lay, what, shape in ((bot, "bottom, the toe's", "bent up 90 deg both ends"), (top, "top", "bent down 90 deg both ends")):
        d = lay["dia"]
        add(f"Base, {what} bars across, T{d} at {lay['spacing']:.0f}", shape, d, count(Lw, c, d, lay["spacing"]), {"A": B - 2 * c, "B": leg},
            B - 2 * c + 2 * leg - 4 * d, "A + 2B - 2 x 2d (two 90 deg bends); A = base - 2 cover, B = D_b - 2 cover")
    for face in ("top", "bottom"):
        x = al[face]
        add(f"Base, along the wall, {face}, the heel's, T{x['dia']} at {x['spacing']:.0f}", "straight, through the counterforts", x["dia"],
            count(B, c, x["dia"], x["spacing"]), {"A": Lw - 2 * c}, Lw - 2 * c, "A = panel length - 2 cover")
    A, Bv, C, ded = counterfort_bar(r, float(inp.fy))
    d = cf["dia"]
    add(f"Counterforts, along the back edge, {cf['count']}-T{d} each, into the base", "bent down at the heel's end, leg towards the toe", d,
        n_cf * cf["count"], {"A": A, "B": Bv, "C": C}, A + Bv + C - ded,
        "A + B + C - bends (1d up to 45 deg, 2d beyond; 2d at 90 deg); A = (h - cover) / cos theta, B = D_b - 2 cover, C = leg + r + d")
    lk = cf["link"]
    for i, (b, tie) in enumerate(zip(st["bands"], cf["ties"], strict=True), start=1):
        legs = t + heel * (b["z1"] + b["z2"]) / (2.0 * h) - 2.0 * c
        across = cf["bw"] - 2.0 * c
        add(f"Counterforts, horizontal ties, band {i}, two-legged T{lk} at {tie['spacing']:.0f}", "U, legs from the stem's front face round the "
            "bars at the back edge", lk, n_cf * band_rows(b["z1"], b["z2"], tie["spacing"]), {"A": legs, "B": across}, 2 * legs + across - 4 * lk,
            "2A + B - 2 x 2d (two 90 deg bends); A = t + heel x (mid-depth of the band / h) - 2 cover, B = b_w - 2 cover")
    d = vt["dia"]
    across = cf["bw"] - 2.0 * c
    add(f"Counterforts, vertical ties, two-legged T{d} at {vt['spacing']:.0f}", "U, legs up from the heel's bottom into the counterfort", d,
        n_cf * count(heel, c, d, vt["spacing"]), {"A": vt["height"], "B": across}, 2 * vt["height"] + across - 4 * d,
        "2A + B - 2 x 2d (two 90 deg bends); A = D_b - 2 cover + L_d, B = b_w - 2 cover")
    ky = r.get("key")
    if ky is not None:
        _key_items(r, add)
    ties = sum(it["count"] for it in items if "ties" in it["description"])
    return _schedule(inp, items, ties, [
        f"One panel of the wall, {Lw:.0f} mm long between contraction joints, with {n_cf} counterforts; the bars along the wall run through the "
        "counterforts and stop at the joints.",
        "The stem's horizontal bars are outermost on both faces, in three bands of its height, each band's bars at their own spacing; the vertical "
        "bars lie inside them, those on the earth face standing in the base with their legs along the bottom towards the toe.",
        "The base's bars across it are outermost, top and bottom, bent at both ends to the other face; the heel's bars along the wall lie on them "
        "for the full width of the base.",
        "Each counterfort's bars lie in one layer along its back edge, inside the horizontal ties, bent down at the heel's end and along the "
        "bottom towards the toe. The horizontal ties hold the stem to the counterfort, their legs from the stem's front face round those bars; "
        "the vertical ties hold the heel, their legs from its bottom up into the counterfort, cut short where it is lower.",
        *(["The shear key's U-bars stand in the base between its bottom bars, their legs up to below the top bars; the bars along the "
           "wall lie inside them."] if ky is not None else []),
        "Cutting lengths to IS 2502:1963 practice, rounded up to 5 mm. Unit mass from 7850 kg/m3; no wastage.",
    ])


def counterfort_quantities(inp: RetainingWallInput, r: dict[str, Any], bbs: dict[str, Any]) -> dict[str, Any]:
    """The take-off of one panel of a counterfort wall: the stem, the base and the counterforts (interpretation 207)."""
    Lw, h, Db, B, t, df, heel = r["length"], r["h"], r["db"], r["B"], r["tb"], r["df"], r["heel"]
    n_cf, bw = r["panel"]["n"], r["counterfort"]["bw"]
    ky = r.get("key")
    key_area = ky["w"] * ky["a"] if ky is not None else 0.0
    section = t * h + B * Db + key_area
    ribs = n_cf * bw * heel * h / 2.0
    concrete = (section * Lw + ribs) * 1e-9
    formwork = ((2.0 * h + 2.0 * Db) * Lw - n_cf * bw * h + 2.0 * section + n_cf * (heel * h + bw * math.hypot(h, heel))) * 1e-6
    steel = bbs["total_weight_kg"]
    g = min(max(df - Db, 0.0), h)  # the counterforts below the ground in front, from the base's top
    dig = dig_of(inp)
    ew = earthwork([box(0, B, 0, Lw)], [], B * Db * Lw * 1e-9, [(t, Lw, Db), (n_cf * bw, heel * (1.0 - g / (2.0 * h)), Db)], df, dig)
    if ky is not None:
        trench = ky["w"] * Lw * 1e-9
        pcc = dig.pcc_thickness
        ew = Earthwork(ew.pcc_m3 - trench * min(ky["a"], pcc),
                       None if ew.excavation_m3 is None else ew.excavation_m3 + trench * max(ky["a"] - pcc, 0.0), ew.backfill_m3)
    return {
        "length_m": round(Lw / 1000.0, 3),
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round(formwork, 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / concrete, 1) if concrete > 0 else None,
        **ew.quantities(),
        "basis": [f"Reinforced concrete of the stem, the base and the {n_cf} counterforts of one panel" + (", and of the shear key" if ky is not None
                  else "") + "; formwork to both faces of the stem less the counterforts' joints, the base's two edges, the panel's two ends, and each "
                  "counterfort's two sides and back edge" + (", the key cast against the earth." if ky is not None else "."),
                  *basis(ew, df, "the base", "the stem and the counterforts", "the base", dig),
                  *([_key_basis(ky, dig.pcc_thickness)] if ky is not None else []),
                  "The fill retained behind the wall above the ground in front, the filter and the weep holes are measured with the site's earthwork."],
    }


def _counterfort_section(view: View, r: dict[str, Any], inp: RetainingWallInput) -> None:
    """A section through a counterfort: its outline, its bars along the back edge, the ties, the stem's and the base's bars."""
    c, h, Db, B, t, T, heel, df, H = r["cover"], r["h"], r["db"], r["B"], r["tb"], r["toe"], r["heel"], r["df"], r["H"]
    st, vb, fr, top, bot, al, cf, vt = r["stem"], r["vertical"], r["front"], r["top"], r["bottom"], r["along"], r["counterfort"], r["vties"]
    th = max(B, H) / 40.0
    xb = T + t  # the stem's earth face
    rise = heel * math.tan(math.radians(r["beta"]))
    ky = r.get("key")
    dig = dig_of(inp)
    pcc, m = dig.pcc_thickness, dig.pcc_margin
    if pcc > 0 and ky is None:
        view.rect(-m, -pcc, B + 2 * m, pcc, "support")
    elif pcc > 0:
        view.rect(-m, -pcc, T + m, pcc, "support")
        view.rect(T + ky["w"], -pcc, B + m - T - ky["w"], pcc, "support")
    if ky is not None:
        _key(view, r, th)
    view.polyline([(0, 0), (B, 0), (B, Db), (xb, Db + h), (xb - t, Db + h), (T, Db), (0, Db)], closed=True, layer="concrete")
    view.line(xb, Db, xb, Db + h, "centerline")  # the stem's earth face, beyond the counterfort
    view.line(-0.25 * B, df, T, df, "support")
    view.line(xb, Db + h, B + 0.25 * B, Db + h + rise * 1.25, "support")
    if r.get("water") is not None:
        _water(view, r, th, pcc)
    if r.get("layers"):
        _layers(view, r, th, pcc)
    # the counterfort's bars, parallel to the back edge inside the ties, bent down at the heel's end and along the bottom towards the toe
    L = math.hypot(heel, h)
    e = c + cf["link"] + cf["dia"] / 2.0
    ux, uy = heel / L, -h / L  # down the back edge
    qx, qy = xb - e * h / L, Db + h - e * heel / L  # the edge's top moved in by e along its inward normal
    xr = B - c - cf["dia"] / 2.0
    y_top = Db + h - c
    x_top = qx + (y_top - qy) / uy * ux
    y_r = qy + (xr - qx) / ux * uy if ux > 0 else Db
    yb = c + cf["dia"] / 2.0
    leg_end = xr - (cf["leg"] + bend_radius(cf["dia"], float(inp.fy)) + cf["dia"] / 2.0)
    view.polyline([(x_top, y_top), (xr, y_r), (xr, yb), (leg_end, yb)], closed=False, layer="rebar")
    # the horizontal ties, a line each, from the stem's front face to the back edge's bars
    for b, tie in zip(st["bands"], cf["ties"], strict=True):
        for j in range(band_rows(b["z1"], b["z2"], tie["spacing"])):
            z = b["z1"] + (j + 0.5) * (b["z2"] - b["z1"]) / band_rows(b["z1"], b["z2"], tie["spacing"])
            y = Db + h - z
            view.line(xb - t + c, y, xb + heel * z / h - e + cf["dia"] / 2.0, y, "stirrup")
    # the vertical ties, from the heel's bottom up into the counterfort
    n_v = count(heel, c, vt["dia"], vt["spacing"])
    for j in range(n_v):
        x = xb + c + vt["dia"] / 2.0 + j * vt["spacing"]
        y_edge = Db + h * (B - x) / heel - c if heel > 0 else Db
        view.line(x, c, x, min(c + vt["height"], y_edge), "stirrup")
    # the stem's vertical bars, inside the horizontal ones, and the horizontal bars seen end on
    xv = xb - c - st["dia"] - vb["dia"] / 2.0
    leg_v = xv - (vb["leg"] + bend_radius(vb["dia"], float(inp.fy)) + vb["dia"] / 2.0)
    view.polyline([(xv, Db + h - c), (xv, c + vb["dia"] / 2.0), (leg_v, c + vb["dia"] / 2.0)], closed=False, layer="rebar")
    xf = xb - t + c + st["dia"] + fr["dia"] / 2.0
    view.line(xf, c + bot["dia"], xf, Db + h - c, "rebar")
    for face in ("back", "front"):
        for b in st["bands"]:
            x0 = xb - c - b["dia"] / 2.0 if face == "back" else xb - t + c + b["dia"] / 2.0
            n = band_rows(b["z1"], b["z2"], b[face])
            for j in range(n):
                view.circle(x0, Db + h - (b["z1"] + (j + 0.5) * (b["z2"] - b["z1"]) / n), b["dia"] / 2.0, "rebar")
    # the base's bars across it, bent at both ends, and the bars along the wall seen end on
    yt, yl = Db - c - top["dia"] / 2, c + bot["dia"] / 2
    view.polyline([(c + bot["dia"] / 2, Db - c), (c + bot["dia"] / 2, yl), (B - c - bot["dia"] / 2, yl), (B - c - bot["dia"] / 2, Db - c)],
                  closed=False, layer="rebar")
    view.polyline([(c + top["dia"] / 2 + 2 * bot["dia"], c), (c + top["dia"] / 2 + 2 * bot["dia"], yt), (B - c - top["dia"] / 2 - 2 * bot["dia"], yt),
                   (B - c - top["dia"] / 2 - 2 * bot["dia"], c)], closed=False, layer="rebar")
    for face, y in (("top", yt - top["dia"] / 2 - al["top"]["dia"] / 2), ("bottom", yl + bot["dia"] / 2 + al["bottom"]["dia"] / 2)):
        x = al[face]
        for i in range(max(2, count(B, c, x["dia"], x["spacing"]))):
            view.circle(c + x["dia"] / 2 + i * x["spacing"], y, x["dia"] / 2, "rebar")
    below = -pcc if ky is None else -ky["a"]
    view.dim(0, below, T, below, -1.6 * th, f"{T:.0f}", th)
    view.dim(T, below, xb, below, -2.8 * th, f"{t:.0f}", th)
    view.dim(xb, below, B, below, -1.6 * th, f"{heel:.0f}", th)
    view.dim(0, below, B, below, -4.2 * th, f"B = {B:.0f}", th)
    view.dim(B, 0, B, Db, 1.6 * th, f"{Db:.0f}", th)
    view.dim(-0.25 * B, 0, -0.25 * B, df, -1.2 * th, f"D_f = {df:.0f}", th)
    view.dim(-0.25 * B, df, -0.25 * B, H, -1.2 * th, f"h_r = {r['hr']:.0f}", th)
    view.dim(xb - t, Db + h, xb, Db + h, 1.4 * th, f"{t:.0f}", th)
    view.dim(xb - t - 2.0 * th, Db, xb - t - 2.0 * th, Db + h, -1.0 * th, f"h = {h:.0f}", th)
    tx = B + max(0.15 * heel, 2.0 * th)
    for k, ((px, py), text) in enumerate((
            (((x_top + xr) / 2, (y_top + y_r) / 2), f"{cf['label']} along the back edge"),
            ((xb + heel * 0.3, Db + 0.7 * h), f"ties T{cf['link']} @ " + " / ".join(f"{x['spacing']:.0f}" for x in cf["ties"])),
            ((xb - c - st["dia"] / 2, Db + 0.85 * h), f"{st['label']} earth face"),
            ((xf, Db + 0.55 * h), f"{st['front_label']} front face"),
            ((xv, Db + 0.25 * h), f"{vb['label']} vertical, earth face; {fr['label']} front"))):
        view.leader(px, py, tx, Db + h - (0.6 + 1.9 * k) * th, text, th)
    tb_x = B + max(0.35 * heel, 3.0 * th)
    y0 = Db + 2.8 * th
    for k, ((px, py), text) in enumerate((
            ((xb + c + vt["dia"], c + 0.5 * vt["height"]), f"vertical ties {vt['label']}"),
            ((B - 0.1 * heel, yt), f"{top['label']} top across; {al['top']['label']} along"),
            ((B - 0.2 * heel, yl), f"{bot['label']} bottom across; {al['bottom']['label']} along"))):
        view.leader(px, py, tb_x, y0 + (3.8 - 1.9 * k) * th, text, th)


def _counterfort_plan(view: View, r: dict[str, Any]) -> None:
    """The panel in plan: the base, the stem and the counterforts, their spacing and the panel's ends."""
    Lw, B, T, t, heel = r["length"], r["B"], r["toe"], r["tb"], r["heel"]
    pn, cf = r["panel"], r["counterfort"]
    bw = cf["bw"]
    th = max(Lw, B) / 70.0
    view.rect(0, 0, Lw, B, "concrete")
    view.rect(0, T, Lw, t, "concrete")
    for x in pn["positions"]:
        view.rect(x - bw / 2, T + t, bw, heel, "concrete")
        view.line(x, -0.5 * th, x, B + 0.5 * th, "centerline")
    p0 = pn["positions"][0]
    view.dim(0, B, p0, B, 1.6 * th, f"a = {pn['a']:.0f}", th)
    if len(pn["positions"]) > 1:
        view.dim(p0, B, pn["positions"][1], B, 1.6 * th, f"s = {pn['s']:.0f}", th)
    view.dim(0, B, Lw, B, 3.2 * th, f"panel {Lw:.0f}", th)
    view.dim(p0 - bw / 2, T + t + 0.8 * heel, p0 + bw / 2, T + t + 0.8 * heel, 1.2 * th, f"{bw:.0f}", th)
    view.dim(Lw, 0, Lw, T, 1.4 * th, f"{T:.0f}", th)
    view.dim(Lw, T, Lw, T + t, 2.8 * th, f"{t:.0f}", th)
    view.dim(Lw, T + t, Lw, B, 1.4 * th, f"{heel:.0f}", th)
    view.text(0.02 * Lw, -2.0 * th, f"front (toe); {pn['n']} counterforts {bw:.0f} thick at {pn['s']:.0f} centres behind the stem", th)


def counterfort_drawing(inp: RetainingWallInput, r: dict[str, Any]) -> dict[str, Any]:
    model = DrawingModel(f"Retaining wall {inp.mark}: reinforcement details")
    _counterfort_section(model.view("section", "Section through a counterfort", "to scale"), r, inp)
    _counterfort_plan(model.view("plan", "Plan of a panel", "to scale"), r)
    model.notes = [
        f"Concrete M{inp.fck}; bars Fe {inp.fy}. Clear cover {r['cover']:.0f} mm on every face.",
        f"Panels {r['length']:.0f} mm long between contraction joints, each with {r['panel']['n']} counterforts at {r['panel']['s']:.0f} centres; "
        "the bars along the wall run through the counterforts and stop at the joints.",
        "Cast each counterfort with the stem and the base; its ties hold the stem and the heel to it.",
        *(["Backfill with free-draining material behind the stem, with weep holes through it between the counterforts and a filter; the design "
           "assumes no water pressure."] if r.get("water") is None else
          [f"The design takes a water table {r['water']:.0f} mm below the top of the backfill, with its pressure on the wall and the uplift "
           "under the base; weep holes and a filter would lower it."]),
        *([f"The design takes the earthquake, alpha_h {r['quake']['ah']:g} and alpha_v {r['quake']['av']:g}: Mononobe and Okabe's pressure and "
           "the inertia of the wall, the counterforts and the soil over the heel (IS 1893 (Part 3))."] if r.get("quake") else []),
        *([("The design takes the soil in " + {2: "two", 3: "three"}[len(r["layers"])] + (" layers parallel to the backfill" if r.get("beta") else
            " level layers") + " as drawn, the deepest under the base and in front" if len(r["layers"]) > 1 else "The design takes a cohesive soil")
           + "; check the soil on site before backfilling."]
          if r.get("layers") else []),
        *({"passive": ["The design counts the passive pressure of the soil in front of the base: that soil must never be dug away."],
           "key": ["Cast the shear key against the undisturbed soil of its trench; the design counts the passive pressure in front of it, so the "
                   "soil in front must never be dug away."] if r.get("key") else []}.get(inp.sliding_resistance, [])),
        *([f"Cast the base on a {inp.pcc_thickness_mm:.0f} mm levelling course."] if inp.pcc_thickness_mm > 0 else []),
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()
