"""Rectangular water tank detailing: bar bending schedule, quantities, a plan, a section across the compartments and the bars at
the walls' feet.

The schedule is for the whole tank, its walls and its floor (the roof slab is scheduled with its own element). The detail
(interpretation 305):

* the vertical bars outermost on each face of a wall, the horizontal bars inside them; the vertical bars stand on the floor's bottom
  mesh, those of an outer wall's inner face with their feet outward to the floor's edge, those of its outer face with their feet
  inward along the floor's bottom by L_d, those of a dividing wall with their feet away from it on each side by L_d;
* at a corner, where the liquid opens it, each wall's inner horizontal bars cross the meeting wall and turn along its outer face by
  L_d; the outer horizontal bars of the side walls turn round the corners and lap with the end walls' outer bars; a dividing wall's
  horizontal bars cross the side walls and turn along their outer faces by L_d;
* the floor's mesh top and bottom both ways, straight with the cover at its edges; at the walls' feet extra bars between the mesh's
  bars where the design needs them, the top ones under an outer wall turned up its outer face by L_d;
* runs longer than the 12 m stock lapped by 2 L_d and not less than 30 phi, the bars in direct tension (IS 456 Cl. 26.2.5.1(c)),
  the laps staggered.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from app.engineering import is456
from app.engineering.drawing import DrawingModel, View
from app.engineering.rebar import bar_unit_weight
from app.modules.structural.domain.earthwork import basis, box, dig_of, earthwork

if TYPE_CHECKING:
    from app.modules.structural.domain.rectangular_tank import RectangularTankInput

STOCK = 12000.0  # mm


def _ceil5(x: float) -> float:
    return math.ceil(x / 5.0 - 1e-9) * 5.0


def count(length: float, cover: float, dia: float, spacing: float) -> int:
    """Bars at a spacing across a length, the first and last at the cover."""
    return max(int(math.floor((length - 2.0 * cover - dia) / spacing + 1e-9)) + 1, 2)


def lap(dia: float, fck: float, fy: float) -> float:
    """IS 456 Cl. 26.2.5.1(c): a lap in direct tension, 2 L_d and not less than 30 phi."""
    return max(2.0 * is456.development_length(dia, fck, fy), 30.0 * dia)


def lapped(length: float, lap_mm: float) -> tuple[float, int]:
    """A run cut from the stock: its length with the laps, and the number of laps."""
    if length <= STOCK + 1e-9:
        return length, 0
    laps = math.ceil((length - STOCK) / (STOCK - lap_mm) - 1e-9)
    return length + laps * lap_mm, laps


Adder = Callable[[str, str, int, int, dict[str, float], float, str], None]


def _adder(items: list[dict[str, Any]]) -> Adder:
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


def _run(add: Adder, desc: str, shape: str, dia: int, n: int, dims: dict[str, float], length: float, formula: str, lap_mm: float) -> None:
    """A row whose run may be longer than the stock: its laps added to the length and named."""
    total, laps = lapped(length, lap_mm)
    if laps:
        desc += f", in {laps + 1} lengths"
        formula += f"; + {laps} lap{'s' if laps > 1 else ''} of {lap_mm:.0f} (2 L_d, not less than 30 phi)"
        dims = {**dims, "lap": lap_mm}
    add(desc, shape, dia, n, dims, total, formula)


def rows(h: float, cover: float, dia: float, spacing: float) -> int:
    """Rows of horizontal bars up a wall's height, the lowest and highest at the cover."""
    return count(h, cover, dia, spacing)


def foot_height(r: dict[str, Any]) -> float:
    """A wall's vertical bar from the floor's bottom mesh to the wall's top cover."""
    c, b = r["cover"], r["floor"]["bottom"]
    return r["tf"] + r["H"] - 2.0 * c - 2.0 * b["dia"]


def bar_schedule(inp: RectangularTankInput, r: dict[str, Any]) -> dict[str, Any]:
    c, n, B, L, to, td, proj, H = r["cover"], r["n"], r["B"], r["L"], r["to"], r["td"], r["proj"], r["H"]
    x_in, x_out, y_out, x_f, y_f = r["x_in"], r["x_out"], r["y_out"], r["x_f"], r["y_f"]
    fck, fy = float(r["fck"]), float(r["fy"])
    w = r["walls"]
    items: list[dict[str, Any]] = []
    add = _adder(items)
    up = foot_height(r)
    side, end = w["side"], w["end"]

    # the outer walls' vertical bars
    for gr, title, inner_len, inner_runs, outer_len in (("side", "Side walls (2)", B, 2 * n, x_out), ("end", "End walls (2)", L, 2, y_out)):
        v = w[gr]["vertical_inner"]
        out = to + proj - 2.0 * c
        add(f"{title}, inner face, vertical, {v['label']}, feet outward to the floor's edge", "L, foot along the floor's bottom", v["dia"],
            inner_runs * count(inner_len, c, v["dia"], v["spacing"]), {"A": up, "B": out}, up + out - 2 * v["dia"],
            "A + B - 2d (one 90 deg bend); A = t_f + H - 2 cover - 2 bottom bars, B = wall + projection - 2 cover")
        v = w[gr]["vertical_outer"]
        add(f"{title}, outer face, vertical, {v['label']}, feet inward", "L, foot along the floor's bottom", v["dia"],
            2 * count(outer_len, c, v["dia"], v["spacing"]), {"A": up, "B": v["ld"]}, up + v["ld"] - 2 * v["dia"],
            "A + B - 2d (one 90 deg bend); A = t_f + H - 2 cover - 2 bottom bars, B = L_d")
    if n > 1:
        v = w["dividing"]["vertical_each"]
        add(f"Dividing walls ({n - 1}), each face, vertical, {v['label']}, feet away from the wall", "L, foot along the floor's bottom",
            v["dia"], 2 * (n - 1) * count(L, c, v["dia"], v["spacing"]), {"A": up, "B": v["ld"]}, up + v["ld"] - 2 * v["dia"],
            "A + B - 2d (one 90 deg bend); A = t_f + H - 2 cover - 2 bottom bars, B = L_d")

    # the horizontal bars: the inner across the meeting walls and turned along their outer faces, the outer round the corners
    dv_s, dv_e = side["vertical_outer"]["dia"], end["vertical_outer"]["dia"]
    h = side["horizontal_inner"]
    a = x_in + 2.0 * (to - c - dv_e)
    _run(add, f"Side walls (2), inner face, horizontal, {h['label']}, turned along the end walls' outer faces", "U in plan, legs into the end walls",
         h["dia"], 2 * rows(H, c, h["dia"], h["spacing"]), {"A": a, "B": h["ld"]}, a + 2 * h["ld"] - 4 * h["dia"],
         "A + 2B - 2 x 2d (two 90 deg bends); A = inside length + 2 (wall - cover - outer vertical bar), B = L_d", lap(h["dia"], fck, fy))
    h = end["horizontal_inner"]
    a = L + 2.0 * (to - c - dv_s)
    _run(add, f"End walls (2), inner face, horizontal, {h['label']}, turned along the side walls' outer faces", "U in plan, legs into the side walls",
         h["dia"], 2 * rows(H, c, h["dia"], h["spacing"]), {"A": a, "B": h["ld"]}, a + 2 * h["ld"] - 4 * h["dia"],
         "A + 2B - 2 x 2d (two 90 deg bends); A = inside length + 2 (wall - cover - outer vertical bar), B = L_d", lap(h["dia"], fck, fy))
    if n > 1:
        h = w["dividing"]["horizontal_each"]
        a = L + 2.0 * (to - c - dv_s)
        _run(add, f"Dividing walls ({n - 1}), each face, horizontal, {h['label']}, turned along the side walls' outer faces", "U in plan, legs into the side walls",
             h["dia"], 2 * (n - 1) * rows(H, c, h["dia"], h["spacing"]), {"A": a, "B": h["ld"]}, a + 2 * h["ld"] - 4 * h["dia"],
             "A + 2B - 2 x 2d (two 90 deg bends); A = inside length + 2 (side wall - cover - outer vertical bar), B = L_d", lap(h["dia"], fck, fy))
    h = side["horizontal_outer"]
    lp = lap(h["dia"], fck, fy)
    a = x_out - 2.0 * (c + dv_s)
    _run(add, f"Side walls (2), outer face, horizontal, {h['label']}, round the corners", "U in plan, legs round the corners", h["dia"],
         2 * rows(H, c, h["dia"], h["spacing"]), {"A": a, "B": lp}, a + 2 * lp - 4 * h["dia"],
         "A + 2B - 2 x 2d (two 90 deg bends); A = outside length - 2 (cover + vertical bar), B = a lap (2 L_d, not less than 30 phi)", lp)
    h = end["horizontal_outer"]
    a = y_out - 2.0 * (c + dv_e)
    _run(add, f"End walls (2), outer face, horizontal, {h['label']}, lapped with the side walls' at the corners", "straight", h["dia"],
         2 * rows(H, c, h["dia"], h["spacing"]), {"A": a}, a, "A = outside length - 2 (cover + vertical bar)", lap(h["dia"], fck, fy))

    # the floor: its mesh, and the extra bars at the walls' feet
    fl = r["floor"]
    for face in ("bottom", "top"):
        m = fl[face]
        lp = lap(m["dia"], fck, fy)
        _run(add, f"Floor, {face} mesh, east-west, {m['label']}", "straight", m["dia"], count(y_f, c, m["dia"], m["spacing"]), {"A": x_f - 2 * c},
             x_f - 2 * c, "A = the floor's length - 2 cover", lp)
        _run(add, f"Floor, {face} mesh, north-south, {m['label']}", "straight", m["dia"], count(x_f, c, m["dia"], m["spacing"]), {"A": y_f - 2 * c},
             y_f - 2 * c, "A = the floor's width - 2 cover", lp)
    ex = fl["extra"]
    lengths = 2.0 * (x_in + L)  # along the outer walls' inner faces
    e = ex.get("outer_top")
    if e:
        a = e["reach"] + to - c - max(dv_s, dv_e)
        ld = is456.development_length(e["dia"], fck, fy)
        add(f"Floor, top, at the outer walls' feet, T{e['dia']} between the mesh's bars, turned up their outer faces", "L, leg up the wall",
            e["dia"], _between(lengths, c, e), {"A": a, "B": ld}, a + ld - 2 * e["dia"],
            "A + B - 2d (one 90 deg bend); A = reach from the wall's inner face + wall - cover - its outer vertical bar, B = L_d")
    e = ex.get("outer_bottom")
    if e:
        a = e["reach"] + to + proj - c
        add(f"Floor, bottom, at the outer walls' feet, T{e['dia']} between the mesh's bars, to the floor's edge", "straight", e["dia"],
            _between(lengths, c, e), {"A": a}, a, "A = reach from the wall's inner face + wall + projection - cover")
    for face in ("top", "bottom"):
        e = ex.get(f"dividing_{face}")
        if e and n > 1:
            a = 2.0 * e["reach"] + td
            add(f"Floor, {face}, under the dividing walls, T{e['dia']} between the mesh's bars", "straight", e["dia"],
                _between((n - 1) * L, c, e), {"A": a}, a, "A = 2 x reach from the wall's faces + wall")
    return {
        "member": inp.mark, "members": 1, "items": items, "summary": _summary(items),
        "total_weight_kg": round(sum(i["weight_kg"] for i in items), 2), "stirrup_count": 0,
        "notes": [
            "The whole tank's walls and floor; the roof slab is scheduled with its own element.",
            "The vertical bars are outermost on each face of a wall, standing on the floor's bottom mesh; the horizontal bars lie inside "
            "them. At the corners the inner horizontal bars cross the meeting wall and turn along its outer face; the side walls' outer "
            "bars turn round the corners and lap with the end walls'.",
            "Runs longer than 12 m are cut from the stock and lapped by 2 L_d, not less than 30 phi (the bars carry direct tension), the "
            "laps staggered: the cutting length given is the whole run with its laps.",
            "Cutting lengths to IS 2502:1963 practice, rounded up to 5 mm. Unit mass from 7850 kg/m3; no wastage.",
        ],
    }


def _between(length: float, cover: float, e: dict[str, Any]) -> int:
    """Extra bars between a mesh's bars along a length: one fewer than the mesh's."""
    return max(count(length, cover, e["dia"], e["spacing"]) - 1, 1)


def _summary(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_dia: dict[int, list[float]] = {}
    for it in items:
        row = by_dia.setdefault(it["dia"], [0.0, 0.0])
        row[0] += it["total_length_m"]
        row[1] += it["weight_kg"]
    return [{"dia": d, "length_m": round(v[0], 2), "weight_kg": round(v[1], 2)} for d, v in sorted(by_dia.items())]


def concrete(r: dict[str, Any]) -> tuple[float, float]:
    """The walls' and the floor's concrete, m3."""
    n, L, to, td, tf, H = r["n"], r["L"], r["to"], r["td"], r["tf"], r["H"]
    walls = ((2.0 * r["x_out"] + 2.0 * L) * to + (n - 1) * L * td) * H * 1e-9
    return walls, r["x_f"] * r["y_f"] * tf * 1e-9


def quantities(inp: RectangularTankInput, r: dict[str, Any], bbs: dict[str, Any]) -> dict[str, Any]:
    """The take-off of the walls and the floor: their concrete, the formwork to both faces of every wall and the floor's edges, the
    steel from the schedule, the levelling course, and the excavation with its backfill round the tank (interpretation 121)."""
    n, B, L, tf, H = r["n"], r["B"], r["L"], r["tf"], r["H"]
    walls, floor = concrete(r)
    total = walls + floor
    formwork = (n * 2.0 * (B + L) + 2.0 * (r["x_out"] + r["y_out"])) * H * 1e-6 + 2.0 * (r["x_f"] + r["y_f"]) * tf * 1e-6
    steel = bbs["total_weight_kg"]
    lv = r["levels"]
    founding = (lv["ground"] - (lv["floor"] - tf / 1000.0)) * 1000.0
    dig = dig_of(inp)
    ew = earthwork([box(0, r["x_f"], 0, r["y_f"])], [], floor, [(r["x_out"], r["y_out"], tf)], founding, dig)
    return {
        "length_m": round(r["x_out"] / 1000.0, 3),  # the member's length: the tank's outside, across its compartments
        "concrete_m3": round(total, 3),
        "formwork_m2": round(formwork, 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / total, 1) if total > 0 else None,
        "walls_concrete_m3": round(walls, 3),
        "floor_concrete_m3": round(floor, 3),
        **ew.quantities(),
        "basis": [f"Reinforced concrete of the walls ({walls:.3f} m3) and the floor ({floor:.3f} m3); formwork to both faces of every wall "
                  "and to the floor's edges. The roof slab is measured with its own element.",
                  *basis(ew, founding, "the floor", "the walls with the space they enclose", "the floor", dig)],
    }


# ---------------------------------------------------------------------------------------------------------------- the drawing


def _plan(view: View, r: dict[str, Any]) -> None:
    n, B, L, to, td, proj = r["n"], r["B"], r["L"], r["to"], r["td"], r["proj"]
    x_out, y_out, x_f, y_f = r["x_out"], r["y_out"], r["x_f"], r["y_f"]
    th = max(x_f, y_f) / 45.0
    view.rect(0, 0, x_f, y_f, "support")  # the floor beyond the walls
    x0, y0 = proj, proj
    view.rect(x0, y0, x_out, y_out, "concrete")
    for k in range(n):
        xi = x0 + to + k * (B + td)
        view.rect(xi, y0 + to, B, L, "concrete")
        view.text(xi + B / 2, y0 + to + L / 2, f"Compartment {k + 1}", th, "middle")
    ys = y0 + to + 0.3 * L  # off the middle, clear of the side dimensions' figures and the compartments' names
    view.line(-1.5 * th, ys, x_f + 1.5 * th, ys, "centerline")
    view.text(-1.8 * th, ys + 0.4 * th, "A", th, "end")
    view.text(x_f + 1.8 * th, ys + 0.4 * th, "A", th)
    view.dim(x0, y0 + y_out, x0 + x_out, y0 + y_out, 2.2 * th + proj, f"{x_out:.0f} outside", th)
    for k in range(n):
        xi = x0 + to + k * (B + td)
        view.dim(xi, y0, xi + B, y0, -1.4 * th - proj, f"{B:.0f}", th)
    view.dim(x0 + x_out, y0, x0 + x_out, y0 + y_out, 2.2 * th + proj, f"{y_out:.0f} outside", th)
    view.dim(x0, y0 + to, x0, y0 + to + L, -1.4 * th - proj, f"{L:.0f}", th)
    view.text(x0, -2.8 * th - proj, f"Walls {to:.0f}" + (f", dividing walls {td:.0f}" if n > 1 else "") + f"; the floor {proj:.0f} beyond them",
              0.8 * th)


def _section(view: View, r: dict[str, Any]) -> None:
    n, B, to, td, tf, proj, H, he = r["n"], r["B"], r["to"], r["td"], r["tf"], r["proj"], r["H"], r["he"]
    x_f, lv = r["x_f"], r["levels"]
    th = max(x_f, H + tf) / 45.0
    view.rect(0, 0, x_f, tf, "concrete")
    xs = [proj] + [proj + to + (k + 1) * B + k * td for k in range(n - 1)] + [x_f - proj - to]
    ts = [to] + [td] * (n - 1) + [to]
    for x, t in zip(xs, ts, strict=True):
        view.rect(x, tf, t, H, "concrete")
    yw = tf + r["hw"]
    view.line(proj + to, yw, x_f - proj - to, yw, "centerline")
    # at the far end of its line, clear of the walls' top marked at the near end
    view.text(x_f - proj - to - 0.5 * th, yw + 0.3 * th, f"FSL {lv['fsl']:.3f}", 0.8 * th, "end")
    if he > 0:
        view.line(-0.15 * x_f, tf + he, proj, tf + he, "support")
        view.line(x_f - proj, tf + he, 1.15 * x_f, tf + he, "support")
        view.text(-0.15 * x_f, tf + he + 0.3 * th, f"ground {lv['ground']:.3f}", 0.8 * th)
    gw = lv.get("groundwater")
    if gw is not None and gw > lv["floor"] - tf / 1000.0:
        yg = (gw - lv["floor"]) * 1000.0 + tf
        view.line(-0.15 * x_f, yg, 0, yg, "centerline")
        view.line(x_f, yg, 1.15 * x_f, yg, "centerline")
        view.text(1.15 * x_f, yg - 1.1 * th, f"groundwater {gw:.3f}", 0.8 * th, "end")
    view.dim(x_f, 0, x_f, tf, 3.2 * th, f"{tf:.0f}", th)  # outside the walls' height, whose figure would cover it
    view.dim(x_f - proj, tf, x_f - proj, tf + H, 1.4 * th + proj, f"H = {H:.0f}", th)
    view.text(proj + to + 0.5 * th, tf + 0.5 * th, f"floor {lv['floor']:.3f}", 0.8 * th)
    view.text(proj, tf + H + 0.4 * th, f"top {lv['top']:.3f}", 0.8 * th)


def _foot(view: View, r: dict[str, Any], gr: str) -> None:
    """A section through an outer wall's foot and the floor's edge, to scale: the bars of both faces, the floor's mesh and the extra
    bars at the edge."""
    c, to, tf, proj = r["cover"], r["to"], r["tf"], r["proj"]
    w, fl = r["walls"][gr], r["floor"]
    fck, fy = float(r["fck"]), float(r["fy"])
    vi, vo, hi, ho = w["vertical_inner"], w["vertical_outer"], w["horizontal_inner"], w["horizontal_outer"]
    top, bot = fl["top"], fl["bottom"]
    et, eb = fl["extra"].get("outer_top"), fl["extra"].get("outer_bottom")
    reach = max(et["reach"] if et else 0.0, eb["reach"] if eb else 0.0, vo["ld"], 1500.0)
    shown_h = min(r["H"], max(2500.0, 1.2 * max(vo["ld"], et and is456.development_length(et["dia"], fck, fy) or 0.0)))
    inner = proj + to + reach + 300.0  # the floor shown inward of the wall
    th = max(inner, shown_h + tf) / 32.0
    # the outlines: the floor to a break, the wall to a break
    view.polyline([(inner, 0), (0, 0), (0, tf), (proj, tf), (proj, tf + shown_h)], closed=False, layer="concrete")
    view.polyline([(proj + to, tf + shown_h), (proj + to, tf), (inner, tf)], closed=False, layer="concrete")
    view.line(inner, 0, inner, tf, "centerline")
    view.line(proj, tf + shown_h, proj + to, tf + shown_h, "centerline")
    xo, xi = proj + c + vo["dia"] / 2, proj + to - c - vi["dia"] / 2
    yb = c + 2 * bot["dia"] + vi["dia"] / 2
    # the vertical bars: the inner face's feet outward to the edge, the outer face's inward by L_d
    view.polyline([(xi, tf + shown_h), (xi, yb), (c, yb)], closed=False, layer="rebar")
    view.polyline([(xo, tf + shown_h), (xo, yb + vo["dia"]), (xo + vo["ld"], yb + vo["dia"])], closed=False, layer="rebar")
    # the horizontal bars end on
    for i in range(int(math.floor((shown_h - c) / hi["spacing"])) + 1):
        y = tf + c + hi["dia"] / 2 + i * hi["spacing"]
        view.circle(xi - vi["dia"] / 2 - hi["dia"] / 2, y, hi["dia"] / 2, "rebar")
    for i in range(int(math.floor((shown_h - c) / ho["spacing"])) + 1):
        y = tf + c + ho["dia"] / 2 + i * ho["spacing"]
        view.circle(xo + vo["dia"] / 2 + ho["dia"] / 2, y, ho["dia"] / 2, "rebar")
    # the floor's mesh: the bars across the wall drawn along, those along it end on
    yt = tf - c - top["dia"] / 2
    yl = c + bot["dia"] / 2
    view.line(c, yt, inner, yt, "rebar")
    view.line(c, yl, inner, yl, "rebar")
    for i in range(int(math.floor((inner - 2 * c) / top["spacing"])) + 1):
        view.circle(c + top["dia"] / 2 + i * top["spacing"], yt - top["dia"], top["dia"] / 2, "rebar")
    for i in range(int(math.floor((inner - 2 * c) / bot["spacing"])) + 1):
        view.circle(c + bot["dia"] / 2 + i * bot["spacing"], yl + bot["dia"], bot["dia"] / 2, "rebar")
    if et:
        ld = is456.development_length(et["dia"], fck, fy)
        x_end = proj + to + et["reach"]
        view.polyline([(x_end, yt - 0.5 * top["dia"]), (xo + vo["dia"] / 2 + et["dia"], yt - 0.5 * top["dia"]),
                       (xo + vo["dia"] / 2 + et["dia"], min(yt + ld, tf + shown_h))], closed=False, layer="rebar")
    if eb:
        x_end = proj + to + eb["reach"]
        view.line(c, yl + 0.5 * bot["dia"], x_end, yl + 0.5 * bot["dia"], "rebar")
    # dimensions and the labels, each with a leader to its bars
    view.dim(0, 0, proj, 0, -1.6 * th, f"{proj:.0f}", th)
    view.dim(proj, 0, proj + to, 0, -1.6 * th, f"{to:.0f}", th)
    if et:
        view.dim(proj + to, 0, proj + to + et["reach"], 0, -3.0 * th, f"{et['reach']:.0f}", th)
    if eb and (not et or abs(eb["reach"] - et["reach"]) > 1):
        view.dim(proj + to, 0, proj + to + eb["reach"], 0, -4.4 * th, f"{eb['reach']:.0f}", th)
    view.dim(0, 0, 0, tf, -1.4 * th, f"{tf:.0f}", th)
    tx = inner + 1.0 * th
    labels = [((xi, tf + 0.8 * shown_h), f"{vi['label']} inner face, vertical"),
              ((xi - vi["dia"], tf + 0.62 * shown_h), f"{hi['label']} inner face, horizontal"),
              ((xo + vo["dia"], tf + 0.45 * shown_h), f"{ho['label']} outer face, horizontal"),
              ((xo, tf + 0.3 * shown_h), f"{vo['label']} outer face, vertical")]
    for k, ((px, py), text) in enumerate(labels):
        view.leader(px, py, tx, tf + shown_h - (0.6 + 1.9 * k) * th, text, th)
    below = [((inner - 0.3 * reach, yt), f"{top['label']} top, both ways"), ((inner - 0.4 * reach, yl), f"{bot['label']} bottom, both ways")]
    if et:
        below.append(((proj + to + 0.5 * et["reach"], yt - 0.5 * top["dia"]), f"T{et['dia']} extra top, between, up the outer face"))
    if eb:
        below.append(((proj + to + 0.5 * eb["reach"], yl + 0.5 * bot["dia"]), f"T{eb['dia']} extra bottom, between"))
    for k, ((px, py), text) in enumerate(below):
        view.leader(px, py, tx, tf + 1.2 * th + (len(below) - 1 - k) * 1.9 * th, text, th)


def _dividing(view: View, r: dict[str, Any]) -> None:
    """A section through a dividing wall's foot: its bars on each face, the floor's mesh and the extra bars under it."""
    c, td, tf = r["cover"], r["td"], r["tf"]
    w, fl = r["walls"]["dividing"], r["floor"]
    v, h = w["vertical_each"], w["horizontal_each"]
    top, bot = fl["top"], fl["bottom"]
    et, eb = fl["extra"].get("dividing_top"), fl["extra"].get("dividing_bottom")
    reach = max(et["reach"] if et else 0.0, eb["reach"] if eb else 0.0, v["ld"], 1200.0) + 300.0
    shown_h = min(r["H"], 2500.0)
    th = max(2 * reach + td, shown_h + tf) / 34.0
    x0 = reach  # the wall's west face
    view.line(0, 0, 2 * reach + td, 0, "concrete")
    view.polyline([(0, tf), (x0, tf), (x0, tf + shown_h)], closed=False, layer="concrete")
    view.polyline([(x0 + td, tf + shown_h), (x0 + td, tf), (2 * reach + td, tf)], closed=False, layer="concrete")
    for x in (0, 2 * reach + td):
        view.line(x, 0, x, tf, "centerline")
    view.line(x0, tf + shown_h, x0 + td, tf + shown_h, "centerline")
    yb = c + 2 * bot["dia"] + v["dia"] / 2
    xw, xe = x0 + c + v["dia"] / 2, x0 + td - c - v["dia"] / 2
    view.polyline([(xw, tf + shown_h), (xw, yb), (xw - v["ld"], yb)], closed=False, layer="rebar")
    view.polyline([(xe, tf + shown_h), (xe, yb), (xe + v["ld"], yb)], closed=False, layer="rebar")
    for i in range(int(math.floor((shown_h - c) / h["spacing"])) + 1):
        y = tf + c + h["dia"] / 2 + i * h["spacing"]
        view.circle(xw + v["dia"] / 2 + h["dia"] / 2, y, h["dia"] / 2, "rebar")
        view.circle(xe - v["dia"] / 2 - h["dia"] / 2, y, h["dia"] / 2, "rebar")
    yt, yl = tf - c - top["dia"] / 2, c + bot["dia"] / 2
    view.line(0, yt, 2 * reach + td, yt, "rebar")
    view.line(0, yl, 2 * reach + td, yl, "rebar")
    mid = x0 + td / 2
    for e, y in ((et, yt - 0.5 * top["dia"]), (eb, yl + 0.5 * bot["dia"])):
        if e:
            view.line(mid - e["reach"] - td / 2, y, mid + e["reach"] + td / 2, y, "rebar")
    view.dim(x0, 0, x0 + td, 0, -1.6 * th, f"{td:.0f}", th)
    if et:
        view.dim(x0 + td, 0, x0 + td + et["reach"], 0, -3.0 * th, f"{et['reach']:.0f}", th)
    view.dim(2 * reach + td, 0, 2 * reach + td, tf, 1.4 * th, f"{tf:.0f}", th)
    tx = 2 * reach + td + 2.4 * th
    labels = [((xe, tf + 0.8 * shown_h), f"{v['label']} each face, vertical"), ((xe - v["dia"], tf + 0.6 * shown_h), f"{h['label']} each face, horizontal"),
              ((x0 + td + 0.6 * reach, yt), f"{top['label']} top"), ((x0 + td + 0.7 * reach, yl), f"{bot['label']} bottom")]
    for e, y, what in ((et, yt, "top"), (eb, yl, "bottom")):
        if e:
            labels.append(((x0 + td + 0.4 * e["reach"], y), f"T{e['dia']} extra {what}, between"))
    for k, ((px, py), text) in enumerate(labels):
        view.leader(px, py, tx, tf + shown_h - (0.6 + 1.9 * k) * th, text, th)


def drawing(inp: RectangularTankInput, r: dict[str, Any]) -> dict[str, Any]:
    model = DrawingModel(f"Water tank {inp.mark}: general arrangement and reinforcement details")
    _plan(model.view("plan", "Plan", "to scale"), r)
    # not "section": a report gives a member's cross-section a narrow box, and this one is the tank's length
    _section(model.view("section_aa", "Section A-A across the compartments", "to scale"), r)
    _foot(model.view("side_foot", "Detail at the foot of a side wall", "to scale"), r, "side")
    _foot(model.view("end_foot", "Detail at the foot of an end wall", "to scale"), r, "end")
    if r["n"] > 1:
        _dividing(model.view("dividing_foot", "Detail at the foot of a dividing wall", "to scale"), r)
    lv = r["levels"]
    model.notes = [
        f"Concrete M{inp.fck}, for retaining a liquid; bars Fe {inp.fy}. Clear cover {r['cover']:.0f} mm on every face.",
        f"Floor at {lv['floor']:.3f}, full supply level {lv['fsl']:.3f}, the walls' top at {lv['top']:.3f}, the ground at {lv['ground']:.3f}.",
        {"tied": "The roof slab is tied to the walls' tops, holding them: cast it with the walls' bars run into it (designed with the slab "
                 "elements).",
         "resting": "The roof slab rests on the walls' tops, on a sliding bearing: it does not hold them.",
         "none": "The tank is open: the walls' tops are free."}[inp.roof],
        "The horizontal bars are inside the vertical bars on each face; at the corners the inner horizontal bars cross the meeting "
        "wall and turn along its outer face; the side walls' outer bars turn round the corners.",
        "Construction joints with water bars, the floor cast in bays: their places are not shown here and are the site's to agree.",
        "Test the tank for watertightness to IS 3370 (Part 1) before it is backfilled or put to use.",
        *([f"Cast the floor on a {inp.pcc_thickness_mm:.0f} mm levelling course."] if inp.pcc_thickness_mm > 0 else []),
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()
