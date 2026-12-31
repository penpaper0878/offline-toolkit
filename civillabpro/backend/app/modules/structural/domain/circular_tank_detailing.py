"""Circular water tank detailing: bar bending schedule, quantities, a plan, a section through the tank, the bars at the wall's foot
and in the ring beam.

The schedule is for the whole tank: the wall, the floor, and a dome with its ring beam (a roof slab is scheduled with its own
element). The detail (interpretation 311):

* the hoop bars outermost on each face of the wall, rings in the bands designed, at the band's spacing or closer, the first half a
  spacing above the band's foot; a ring in as many lengths of the 12 m stock as it needs, each joint lapped by 2 L_d and not less
  than 30 phi, the bars in direct tension (IS 456 Cl. 26.2.5.1(c)), the laps of neighbouring rings staggered round the wall;
* the vertical bars inside the hoops, spaced round each face at their spacing or closer. With the wall fixed at the floor they
  stand on its bottom mesh, those of the inner face with their feet outward to the floor's edge and those of the outer face with
  their feet inward along its bottom by L_d, as at a rectangular tank's outer wall, any extra bars at the foot between them alike;
  hinged on the floor or free to slide on it, they stop at the joint, whose detail is not designed here. Under a dome they run on
  into the ring beam;
* the floor's mesh top and bottom both ways, straight chords with the cover at the floor's edge, scheduled at their mean; at the
  wall's foot radial extra bars spaced along its inner face at the mesh's spacing where the design needs them, the top ones turned
  up the wall's outer face by L_d, the bottom ones to the floor's edge;
* the dome's mesh both ways at mid-thickness, each bar an arc across the dome at its offset, its ends run into the ring beam by
  L_d, lapped by L_d and not less than 30 phi where longer than the stock (the bars carry no tension worked), scheduled at their
  mean; the ring beam's bars round its section as rings at its mean radius, lapped as the hoops, with closed links.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from app.engineering import is456
from app.engineering.drawing import DrawingModel, View
from app.modules.structural.domain.earthwork import Earthwork, basis, dig_of
from app.modules.structural.domain.rectangular_tank_detailing import STOCK, _adder, _run, _summary, count, lap, lapped

if TYPE_CHECKING:
    from app.modules.structural.domain.circular_tank import CircularTankInput

ARC_POINTS = 48  # the polylines drawing the dome


def lap_nominal(dia: float, fck: float, fy: float) -> float:
    """IS 456 Cl. 26.2.5.1(c): a lap of bars not in direct tension, L_d and not less than 30 phi."""
    return max(is456.development_length(dia, fck, fy), 30.0 * dia)


def ring(radius: float, lap_mm: float) -> tuple[float, int]:
    """A ring of bars at a radius, in as many lengths of the stock as it needs, each joint lapped: its length with the laps, and
    the number of lengths (and of laps)."""
    around = 2.0 * math.pi * radius
    pieces = max(1, math.ceil(around / (STOCK - lap_mm) - 1e-9))
    return around + pieces * lap_mm, pieces


def round_count(radius: float, spacing: float) -> int:
    """Bars round a circle of the radius at the spacing or closer."""
    return max(math.ceil(2.0 * math.pi * radius / spacing - 1e-9), 4)


def rings_in(lo: float, hi: float, spacing: float) -> int:
    """Rings up a band of the wall from lo to hi at the spacing or closer."""
    return max(math.ceil((hi - lo) / spacing - 1e-9), 1)


def ring_heights(lo: float, hi: float, spacing: float) -> list[float]:
    """The rings' heights in a band, evenly spaced, the first half a spacing above its foot."""
    n = rings_in(lo, hi, spacing)
    return [lo + (i + 0.5) * (hi - lo) / n for i in range(n)]


def offsets(across: float, spacing: float, n: int) -> list[float]:
    """n bars at the spacing, centred on the middle of a width: their offsets from it."""
    return [(i - (n - 1) / 2.0) * spacing for i in range(n)]


def chords(radius: float, cover: float, dia: float, spacing: float) -> list[float]:
    """Straight bars at the spacing across a disc of the radius, centred, their ends at the cover from its edge: their lengths."""
    r = radius - cover
    n = count(2.0 * radius, cover, dia, spacing)
    return [2.0 * math.sqrt(max(r * r - y * y, 0.0)) for y in offsets(2.0 * radius, spacing, n)]


def arcs(foot: float, a: float, spacing: float) -> list[float]:
    """Bars at the spacing across a dome of radius a whose foot is a circle of plan radius ``foot``, each in the vertical plane at
    its offset y: the arc of the sphere's section there, of radius sqrt(a^2 - y^2), between the foot on each side."""
    n = max(int(2.0 * foot / spacing + 1e-9), 1)
    out = []
    for y in offsets(2.0 * foot, spacing, n):
        rho = math.sqrt(a * a - y * y)
        half = math.sqrt(max(foot * foot - y * y, 0.0))
        out.append(2.0 * rho * math.asin(min(half / rho, 1.0)))
    return out


def hoops_dia(r: dict[str, Any]) -> dict[str, float]:
    """The largest hoop bar on each face: the vertical bars lie inside it."""
    return {f: max(b[f]["dia"] for b in r["bands"]) for f in ("inner", "outer")}


def vertical_radius(r: dict[str, Any], face: str) -> float:
    """The radius of the centres of a face's vertical bars, inside its hoops."""
    c, dh, v = r["cover"], hoops_dia(r), r["vertical"][face]
    return r["r_in"] + c + dh["inner"] + v["dia"] / 2.0 if face == "inner" else r["r_out"] - c - dh["outer"] - v["dia"] / 2.0


def hoop_radius(r: dict[str, Any], face: str, dia: float) -> float:
    return r["r_in"] + r["cover"] + dia / 2.0 if face == "inner" else r["r_out"] - r["cover"] - dia / 2.0


def _set(add: Any, desc: str, shape: str, dia: int, runs: list[float], formula: str, lap_mm: float, lap_words: str) -> None:
    """A set of bars of varying length, each with its laps where longer than the stock, scheduled at their mean length A, from
    A1 to A2."""
    cut = [lapped(x, lap_mm)[0] for x in runs]
    mean = sum(cut) / len(cut)
    if any(x > STOCK + 1e-9 for x in runs):
        formula += f"; those longer than 12 m with their laps of {lap_mm:.0f} ({lap_words})"
    add(desc, shape, dia, len(cut), {"A": mean, "A1": min(cut), "A2": max(cut)}, mean, formula + "; the set's mean")


def bar_schedule(inp: CircularTankInput, r: dict[str, Any]) -> dict[str, Any]:
    c, t, tf, proj, H = r["cover"], r["t"], r["tf"], r["proj"], r["H"]
    fck, fy = float(r["fck"]), float(r["fy"])
    items: list[dict[str, Any]] = []
    add = _adder(items)
    fl, vert, bands = r["floor"], r["vertical"], r["bands"]
    db = fl["bottom"]["dia"]
    dh = hoops_dia(r)
    rg, dm = r["ring"], r["dome"]
    ring_h = rg["h"] if rg else 0.0
    fixed = r["base"] == "fixed"
    up_words = "t_f + H" + (" + ring beam" if rg else "") + " - 2 cover - 2 bottom bars"
    into = ", on into the ring beam" if rg else ""

    # the wall's vertical bars, inside the hoops
    for f in ("inner", "outer"):
        v = vert[f]
        n = round_count(vertical_radius(r, f), v["spacing"])
        lp = lap_nominal(v["dia"], fck, fy)
        if fixed:
            up = tf + H + ring_h - 2.0 * c - 2.0 * db
            foot, where, foot_words = ((t + proj - 2.0 * c, "feet outward to the floor's edge", "wall + projection - 2 cover") if f == "inner"
                                       else (v["ld"], "feet inward", "L_d"))
            _run(add, f"Wall, {f} face, vertical, {v['label']}, {where}{into}", "L, foot along the floor's bottom", v["dia"], n,
                 {"A": up, "B": foot}, up + foot - 2 * v["dia"], f"A + B - 2d (one 90 deg bend); A = {up_words}, B = {foot_words}", lp)
        else:
            up = H + ring_h - 2.0 * c
            _run(add, f"Wall, {f} face, vertical, {v['label']}, from the joint at the floor{into}", "straight", v["dia"], n, {"A": up}, up,
                 "A = H" + (" + ring beam" if rg else "") + " - 2 cover", lp)
        e = v["extra"]
        if e:
            if fixed:
                a = tf - c - 2.0 * db + e["reach"]
                foot, foot_words = (t + proj - 2.0 * c, "wall + projection - 2 cover") if f == "inner" else (e["ld"], "L_d")
                add(f"Wall, {f} face, at the foot, T{e['dia']} between the vertical bars, to {e['reach']:.0f} above the floor",
                    "L, foot along the floor's bottom", e["dia"], n, {"A": a, "B": foot}, a + foot - 2 * e["dia"],
                    f"A + B - 2d (one 90 deg bend); A = t_f - cover - 2 bottom bars + reach above the floor, B = {foot_words}")
            else:
                add(f"Wall, {f} face, at the foot, T{e['dia']} between the vertical bars, to {e['reach']:.0f} above the joint", "straight",
                    e["dia"], n, {"A": e["reach"]}, e["reach"], "A = reach above the joint")

    # the hoops, outermost on each face, band by band
    for k, b in enumerate(bands):
        for f in ("inner", "outer"):
            h = b[f]
            rr = hoop_radius(r, f, h["dia"])
            lp = lap(h["dia"], fck, fy)
            length, pieces = ring(rr, lp)
            add(f"Wall, band {k + 1} ({b['lo']:.0f} to {b['hi']:.0f} above the floor), {f} face, hoops, {h['label']}: rings, each in "
                f"{pieces} length{'s' if pieces > 1 else ''}", "ring, lapped", h["dia"], rings_in(b["lo"], b["hi"], h["spacing"]),
                {"R": rr, "lap": lp}, length,
                f"2 pi R + {pieces} lap{'s' if pieces > 1 else ''} of {lp:.0f} (2 L_d, not less than 30 phi); R to the bars' centres")

    # the floor: its mesh, and the radial bars at the wall's foot
    for face in ("bottom", "top"):
        m = fl[face]
        lp = lap(m["dia"], fck, fy)
        cs = chords(r["r_floor"], c, m["dia"], m["spacing"])
        _set(add, f"Floor, {face} mesh, both ways, {m['label']}, chords across the floor", "straight, varying length", m["dia"], cs + cs,
             "A = the mean of the chords 2 sqrt(R'^2 - y^2) at their offsets y, R' = the floor's radius - cover", lp,
             "2 L_d, not less than 30 phi")
    for face in ("top", "bottom"):
        e = fl["extra"].get(face)
        if not e:
            continue
        n = round_count(r["r_in"], e["spacing"])
        if face == "top":
            a = e["reach"] + t - c - dh["outer"] - vert["outer"]["dia"]
            add(f"Floor, top, at the wall's foot, radial T{e['dia']} at {e['spacing']:.0f} along its inner face, turned up its outer face",
                "L, leg up the wall", e["dia"], n, {"A": a, "B": e["ld"]}, a + e["ld"] - 2 * e["dia"],
                "A + B - 2d (one 90 deg bend); A = reach from the wall's inner face + wall - cover - its outer hoop and vertical bars, B = L_d")
        else:
            a = e["reach"] + t + proj - c
            add(f"Floor, bottom, at the wall's foot, radial T{e['dia']} at {e['spacing']:.0f} along its inner face, to the floor's edge",
                "straight", e["dia"], n, {"A": a}, a, "A = reach from the wall's inner face + wall + projection - cover")

    # the dome and its ring beam
    links = 0
    if dm and rg:
        lp = lap_nominal(dm["dia"], fck, fy)
        runs = [x + 2.0 * dm["ld"] for x in arcs(dm["span"] / 2.0, dm["radius"], dm["spacing"])]
        _set(add, f"Dome, mesh both ways at mid-thickness, {dm['label']}, arcs across the dome", "curved to the dome, varying length",
             dm["dia"], runs + runs, "A = the mean of the arcs across the dome at their offsets, each with L_d into the ring beam at both ends",
             lp, "L_d, not less than 30 phi")
        lp = lap(rg["dia"], fck, fy)
        length, pieces = ring(r["r_mid"], lp)
        add(f"Ring beam, {rg['count']} T{rg['dia']} round its section: rings at its mean radius, each in {pieces} length"
            f"{'s' if pieces > 1 else ''}", "ring, lapped", rg["dia"], rg["count"], {"R": r["r_mid"], "lap": lp}, length,
            f"2 pi R + {pieces} lap{'s' if pieces > 1 else ''} of {lp:.0f} (2 L_d, not less than 30 phi); R the ring beam's centre line")
        lk = rg["link"]
        a, hh = rg["b"] - 2.0 * c, rg["h"] - 2.0 * c
        hook = max(10.0 * lk["dia"], 75.0)
        links = round_count(r["r_mid"], lk["spacing"])
        add(f"Ring beam, links T{lk['dia']} at {lk['spacing']:.0f} along its centre line", "closed link, 135 deg hooks", lk["dia"], links,
            {"A": a, "B": hh, "hook": hook}, 2.0 * (a + hh) + 2.0 * hook - 12.0 * lk["dia"],
            "2(A + B) + 2 x hook - 3 x 2d - 2 x 3d (three 90 deg and two 135 deg bends)")
    return {
        "member": inp.mark, "members": 1, "items": items, "summary": _summary(items),
        "total_weight_kg": round(sum(i["weight_kg"] for i in items), 2), "stirrup_count": links,
        "notes": [
            "The whole tank: its wall and floor" + (", the dome and its ring beam." if dm else "; the roof slab, if any, is scheduled with its own element."),
            "The hoop bars are outermost on each face of the wall, rings in the bands designed, the first half a spacing above each band's "
            "foot; the vertical bars lie inside them" + (", standing on the floor's bottom mesh." if fixed else ", stopping at the joint at the floor."),
            "Rings and runs longer than 12 m are cut from the stock and lapped, by 2 L_d and not less than 30 phi where the bars carry "
            "direct tension, by L_d and not less than 30 phi in the dome; the laps of neighbouring rings staggered round the tank. The "
            "cutting length given is the whole ring or run with its laps.",
            "The floor's chords" + (" and the dome's arcs are" if dm else " are") + " scheduled at their mean length, from the shortest to the longest.",
            "Cutting lengths to IS 2502:1963 practice, rounded up to 5 mm. Unit mass from 7850 kg/m3; no wastage.",
        ],
    }


def concrete(r: dict[str, Any]) -> dict[str, float]:
    """The concrete of each part, m3: the wall, the floor, the dome (its shell between the spheres a -/+ t/2 over its cap) and the
    ring beam (its section round its centre line)."""
    out = {"wall": math.pi * (r["r_out"] ** 2 - r["r_in"] ** 2) * r["H"] * 1e-9, "floor": math.pi * r["r_floor"] ** 2 * r["tf"] * 1e-9}
    dm, rg = r["dome"], r["ring"]
    if dm and rg:
        a, td = dm["radius"], dm["t"]
        out["dome"] = 2.0 * math.pi / 3.0 * (1.0 - math.cos(dm["angle"])) * ((a + td / 2.0) ** 3 - (a - td / 2.0) ** 3) * 1e-9
        out["ring"] = 2.0 * math.pi * r["r_mid"] * rg["b"] * rg["h"] * 1e-9
    return out


def formwork(r: dict[str, Any]) -> float:
    """m2: both faces of the wall, the floor's edge, the dome's soffit, the ring beam's sides and its soffit beyond the wall."""
    area = 2.0 * math.pi * (r["r_in"] + r["r_out"]) * r["H"] + 2.0 * math.pi * r["r_floor"] * r["tf"]
    dm, rg = r["dome"], r["ring"]
    if dm and rg:
        a, td, rm, b, h, t = dm["radius"], dm["t"], r["r_mid"], rg["b"], rg["h"], r["t"]
        area += 2.0 * math.pi * (a - td / 2.0) ** 2 * (1.0 - math.cos(dm["angle"]))
        area += 2.0 * math.pi * (rm - b / 2.0) * h + 2.0 * math.pi * (rm + b / 2.0) * h
        area += math.pi * ((rm - t / 2.0) ** 2 - (rm - b / 2.0) ** 2) + math.pi * ((rm + b / 2.0) ** 2 - (rm + t / 2.0) ** 2)
    return area * 1e-6


def earthwork_round(inp: CircularTankInput, r: dict[str, Any], floor_m3: float) -> tuple[Earthwork, float]:
    """The levelling course under the floor, a disc dig.pcc_margin wider all round; the pit from the ground to its underside, its
    plan there that disc widened by the working space, its sides vertical or sloping: a frustum of a cone, exactly; the backfill the
    pit less the levelling course, the floor, and the wall with the space it encloses from the floor's top to the ground
    (interpretation 121). Returns the earthwork and the founding depth, mm."""
    dig = dig_of(inp)
    t, w, s = dig.pcc_thickness, dig.working_space, dig.side_slope
    bed = r["r_floor"] + (dig.pcc_margin if t > 0 else 0.0)
    pcc = math.pi * bed * bed * t * 1e-9
    lv = r["levels"]
    founding = (lv["ground"] - (lv["floor"] - r["tf"] / 1000.0)) * 1000.0
    depth = founding + t
    excavation = 0.0
    if depth > 0:
        rb = bed + w
        rt = rb + s * depth
        excavation = math.pi * depth / 3.0 * (rb * rb + rb * rt + rt * rt) * 1e-9
    stub = math.pi * r["r_out"] ** 2 * max(founding - r["tf"], 0.0) * 1e-9
    return Earthwork(pcc, excavation, excavation - pcc - floor_m3 - stub), founding


def quantities(inp: CircularTankInput, r: dict[str, Any], bbs: dict[str, Any]) -> dict[str, Any]:
    """The take-off of the tank: its concrete, the formwork, the steel from the schedule, the levelling course, and the excavation
    with its backfill round the tank (interpretation 121)."""
    parts = concrete(r)
    total = sum(parts.values())
    steel = bbs["total_weight_kg"]
    ew, founding = earthwork_round(inp, r, parts["floor"])
    dig = dig_of(inp)
    roofed = "dome" in parts
    words = f"the wall ({parts['wall']:.3f} m3) and the floor ({parts['floor']:.3f} m3)"
    if roofed:
        words = f"the wall ({parts['wall']:.3f} m3), the floor ({parts['floor']:.3f} m3), the dome ({parts['dome']:.3f} m3) and its ring beam ({parts['ring']:.3f} m3)"
    return {
        "length_m": round(2.0 * r["r_out"] / 1000.0, 3),  # the member's length: the tank's diameter outside
        "concrete_m3": round(total, 3),
        "formwork_m2": round(formwork(r), 3),
        "steel_kg": round(steel, 1),
        "steel_kg_per_m3": round(steel / total, 1) if total > 0 else None,
        **{f"{k}_concrete_m3": round(v, 3) for k, v in parts.items()},
        **ew.quantities(),
        "basis": [f"Reinforced concrete of {words}; formwork to both faces of the wall and the floor's edge"
                  + (", the dome's soffit and the ring beam's sides and soffit." if roofed else ". The roof slab, if any, is measured with its own element."),
                  *basis(ew, founding, "the floor", "the wall with the space it encloses", "the floor", dig)],
    }


# ---------------------------------------------------------------------------------------------------------------- the drawing


def _plan(view: View, r: dict[str, Any]) -> None:
    R, r_in, r_out, t, proj = r["r_floor"], r["r_in"], r["r_out"], r["t"], r["proj"]
    th = 2.0 * R / 45.0
    cx = cy = R
    view.circle(cx, cy, R, "support", filled=False)  # the floor beyond the wall
    view.circle(cx, cy, r_out, "concrete", filled=False)
    view.circle(cx, cy, r_in, "concrete", filled=False)
    view.line(-1.5 * th, cy, 2.0 * R + 1.5 * th, cy, "centerline")
    view.text(-1.8 * th, cy + 0.4 * th, "A", th, "end")
    view.text(2.0 * R + 1.8 * th, cy + 0.4 * th, "A", th)
    # the inside diameter across the centre, square to the section line; the wall and the floor's edge named by leaders
    view.dim(cx, cy - r_in, cx, cy + r_in, 0.0, f"D = {2.0 * r_in:.0f} inside", th)
    s = math.sqrt(0.5)
    tx = 2.0 * R + 1.5 * th
    view.leader(cx + r["r_mid"] * s, cy + r["r_mid"] * s, tx, cy + R * s + th, f"wall {t:.0f} thick, {2.0 * r_out:.0f} outside", th)
    view.leader(cx + R * s, cy - R * s, tx, cy - R * s - th, f"floor {2.0 * R:.0f} across, {proj:.0f} beyond the wall", th)


def _dome_points(r: dict[str, Any], top: float, rho_off: float, cx: float) -> list[tuple[float, float]]:
    """A surface of the dome, rho_off from its mid-surface, springing from the ring beam's top."""
    dm, rg = r["dome"], r["ring"]
    a, phi0 = dm["radius"], dm["angle"]
    springing = top + rg["h"] - dm["t"] / 2.0
    yc = springing - a * math.cos(phi0)
    rho = a + rho_off
    return [(cx + rho * math.sin(th), yc + rho * math.cos(th)) for th in (-phi0 + 2.0 * phi0 * i / ARC_POINTS for i in range(ARC_POINTS + 1))]


def _section(view: View, r: dict[str, Any]) -> None:
    R, r_in, r_out, t, tf, H, he, lv = r["r_floor"], r["r_in"], r["r_out"], r["t"], r["tf"], r["H"], r["he"], r["levels"]
    dm, rg = r["dome"], r["ring"]
    rise = dm["rise"] + rg["h"] if dm and rg else (r["roof_mm"] if r["roof"] in ("tied", "resting") else 0.0)
    th = max(2.0 * R, H + tf + rise) / 45.0
    cx = R
    top = tf + H
    view.rect(0, 0, 2.0 * R, tf, "concrete")
    view.rect(cx - r_out, tf, t, H, "concrete")
    view.rect(cx + r_in, tf, t, H, "concrete")
    if dm and rg:
        for x in (cx - r["r_mid"] - rg["b"] / 2.0, cx + r["r_mid"] - rg["b"] / 2.0):
            view.rect(x, top, rg["b"], rg["h"], "concrete")
        view.polyline(_dome_points(r, top, dm["t"] / 2.0, cx), closed=False, layer="concrete")
        view.polyline(_dome_points(r, top, -dm["t"] / 2.0, cx), closed=False, layer="concrete")
        crown = top + rg["h"] - dm["t"] / 2.0 + dm["rise"]
        view.dim(cx, top + rg["h"], cx, crown, 1.2 * th, f"rise {dm['rise']:.0f}", th)
    elif r["roof"] in ("tied", "resting"):
        view.rect(cx - r_out, top, 2.0 * r_out, r["roof_mm"], "support")
        view.text(cx, top + r["roof_mm"] + 0.5 * th, "roof slab, designed with its own element", 0.8 * th, "middle")
    yw = tf + r["hw"]
    view.line(cx - r_in, yw, cx + r_in, yw, "centerline")
    view.text(cx + r_in - 0.5 * th, yw - 1.1 * th, f"FSL {lv['fsl']:.3f}", 0.8 * th, "end")  # below: the roof is above

    def width(text: str) -> float:
        return 0.6 * 0.8 * th * len(text)

    # the levels outside the tank: the ground's and the groundwater's named on the right beyond the wall's height dimension, the
    # ground's above its line and the groundwater's below its own, so that the two never meet; the wall's top on the left
    beyond = 2.0 * R + 2.0 * th
    if he > 0:
        words = f"ground {lv['ground']:.3f}"
        view.line(-0.16 * R, tf + he, 0, tf + he, "support")
        view.line(2.0 * R, tf + he, beyond + width(words) + 0.3 * th, tf + he, "support")
        view.text(beyond, tf + he + 0.3 * th, words, 0.8 * th)
    gw = lv.get("groundwater")
    if gw is not None and gw > lv["floor"] - tf / 1000.0:
        yg = (gw - lv["floor"]) * 1000.0 + tf
        words = f"groundwater {gw:.3f}"
        view.line(-0.16 * R, yg, 0, yg, "centerline")
        view.line(2.0 * R, yg, beyond + width(words) + 0.3 * th, yg, "centerline")
        view.text(beyond, yg - 1.1 * th, words, 0.8 * th)
    view.dim(cx + r_out, tf, cx + r_out, top, 1.4 * th + r["proj"], f"H = {H:.0f}", th)
    view.dim(cx - r_in, 0, cx + r_in, 0, -1.6 * th, f"D = {2.0 * r_in:.0f}", th)
    view.text(cx - r_in + 0.5 * th, tf + 0.5 * th, f"floor {lv['floor']:.3f}", 0.8 * th)
    words = f"wall's top {lv['top']:.3f}"
    run = max(0.16 * R, width(words) + 0.6 * th)
    view.line(cx - r_out - run, top, cx - r_out, top, "support")
    view.text(cx - r_out - run, top + 0.3 * th, words, 0.8 * th)


def _foot(view: View, r: dict[str, Any]) -> None:
    """A radial section through the wall's foot and the floor's edge, to scale: the hoops end on, the vertical bars, the floor's
    mesh and the extra bars at the foot."""
    c, t, tf, proj = r["cover"], r["t"], r["tf"], r["proj"]
    vi, vo = r["vertical"]["inner"], r["vertical"]["outer"]
    dh = hoops_dia(r)
    fl = r["floor"]
    top, bot = fl["top"], fl["bottom"]
    et, eb = fl["extra"].get("top"), fl["extra"].get("bottom")
    ei, eo = vi["extra"], vo["extra"]
    fixed = r["base"] == "fixed"
    reach = max(et["reach"] if et else 0.0, eb["reach"] if eb else 0.0, vo["ld"] if fixed else 0.0, 1500.0)
    tallest = max([vo["ld"]] + [e["ld"] for e in (et,) if e] + [e["reach"] for e in (ei, eo) if e])
    shown_h = min(r["H"], max(2500.0, 1.2 * tallest))
    inner = proj + t + reach + 300.0  # the floor shown inward of the wall
    th = max(inner, shown_h + tf) / 32.0
    view.polyline([(inner, 0), (0, 0), (0, tf), (proj, tf), (proj, tf + shown_h)], closed=False, layer="concrete")
    view.polyline([(proj + t, tf + shown_h), (proj + t, tf), (inner, tf)], closed=False, layer="concrete")
    view.line(inner, 0, inner, tf, "centerline")
    view.line(proj, tf + shown_h, proj + t, tf + shown_h, "centerline")
    if not fixed:
        view.line(proj, tf, proj + t, tf, "concrete")  # the joint
        view.text(proj + t / 2.0, tf + 0.3 * th, "hinged joint" if r["base"] == "hinged" else "sliding joint", 0.7 * th, "middle")
    # the hoops end on, outermost, of every band within the height shown: face -> label -> (bands, the heights drawn)
    hoops: dict[str, dict[str, tuple[list[int], list[float]]]] = {"inner": {}, "outer": {}}
    for k, band in enumerate(r["bands"], start=1):
        for face in ("inner", "outer"):
            h = band[face]
            x = proj + t - c - h["dia"] / 2.0 if face == "inner" else proj + c + h["dia"] / 2.0
            ys = [y for y in ring_heights(band["lo"], band["hi"], h["spacing"]) if y <= shown_h - c]
            for y in ys:
                view.circle(x, tf + y, h["dia"] / 2.0, "rebar")
            if ys:
                bands, drawn = hoops[face].setdefault(h["label"], ([], []))
                bands.append(k)
                drawn += ys
    # the vertical bars inside them
    xvi = proj + t - c - dh["inner"] - vi["dia"] / 2.0
    xvo = proj + c + dh["outer"] + vo["dia"] / 2.0
    yb = c + 2.0 * bot["dia"] + vi["dia"] / 2.0
    if fixed:
        view.polyline([(xvi, tf + shown_h), (xvi, yb), (c, yb)], closed=False, layer="rebar")
        view.polyline([(xvo, tf + shown_h), (xvo, yb + vo["dia"]), (xvo + vo["ld"], yb + vo["dia"])], closed=False, layer="rebar")
        if ei:
            x = xvi - vi["dia"]
            view.polyline([(x, tf + min(ei["reach"], shown_h)), (x, yb + 2.0 * vi["dia"]), (c, yb + 2.0 * vi["dia"])], closed=False, layer="rebar")
        if eo:
            x = xvo + vo["dia"]
            view.polyline([(x, tf + min(eo["reach"], shown_h)), (x, yb + 2.0 * vo["dia"]), (x + eo["ld"], yb + 2.0 * vo["dia"])], closed=False,
                          layer="rebar")
    else:
        view.line(xvi, tf + c, xvi, tf + shown_h, "rebar")
        view.line(xvo, tf + c, xvo, tf + shown_h, "rebar")
    # the floor's mesh: the bars across the wall drawn along, those along it end on
    yt = tf - c - top["dia"] / 2.0
    yl = c + bot["dia"] / 2.0
    view.line(c, yt, inner, yt, "rebar")
    view.line(c, yl, inner, yl, "rebar")
    for i in range(int(math.floor((inner - 2.0 * c) / top["spacing"])) + 1):
        view.circle(c + top["dia"] / 2.0 + i * top["spacing"], yt - top["dia"], top["dia"] / 2.0, "rebar")
    for i in range(int(math.floor((inner - 2.0 * c) / bot["spacing"])) + 1):
        view.circle(c + bot["dia"] / 2.0 + i * bot["spacing"], yl + bot["dia"], bot["dia"] / 2.0, "rebar")
    if et:
        x_leg = xvo + vo["dia"] / 2.0 + et["dia"] / 2.0
        view.polyline([(proj + t + et["reach"], yt - 0.5 * top["dia"]), (x_leg, yt - 0.5 * top["dia"]), (x_leg, min(yt + et["ld"], tf + shown_h))],
                      closed=False, layer="rebar")
    if eb:
        view.line(c, yl + 0.5 * bot["dia"], proj + t + eb["reach"], yl + 0.5 * bot["dia"], "rebar")
    # dimensions and the labels, each with a leader to its bars
    view.dim(0, 0, proj, 0, -1.6 * th, f"{proj:.0f}", th)
    view.dim(proj, 0, proj + t, 0, -1.6 * th, f"{t:.0f}", th)
    if et:
        view.dim(proj + t, 0, proj + t + et["reach"], 0, -3.0 * th, f"{et['reach']:.0f}", th)
    if eb and (not et or abs(eb["reach"] - et["reach"]) > 1):
        view.dim(proj + t, 0, proj + t + eb["reach"], 0, -4.4 * th, f"{eb['reach']:.0f}", th)
    view.dim(0, 0, 0, tf, -1.4 * th, f"{tf:.0f}", th)
    tx = inner + 1.0 * th

    def bands_words(bands: list[int]) -> str:
        return f"band {bands[0]}" if len(bands) == 1 else "bands " + ", ".join(str(k) for k in bands)

    def nearest(ys: list[float], y: float) -> float:
        return min(ys, key=lambda v: abs(v - y))

    labels = [((xvi, tf + 0.85 * shown_h), f"{vi['label']} inner face, vertical")]
    for face, aim in (("inner", 0.7), ("outer", 0.55)):
        for j, (label, (bands, drawn)) in enumerate(hoops[face].items()):
            dia = r["bands"][bands[0] - 1][face]["dia"]
            x = proj + t - c - dia / 2.0 if face == "inner" else proj + c + dia / 2.0
            labels.append(((x, tf + nearest(drawn, (aim - 0.1 * j) * shown_h)), f"{label} {face} face, hoops ({bands_words(bands)})"))
    labels.append(((xvo, tf + 0.4 * shown_h), f"{vo['label']} outer face, vertical"))
    for e, x, face in ((ei, xvi - vi["dia"], "inner"), (eo, xvo + vo["dia"], "outer")):
        if e and fixed:
            labels.append(((x, tf + 0.5 * min(e["reach"], shown_h)), f"T{e['dia']} extra, {face} face, between, to {e['reach']:.0f}"))
    for k, ((px, py), text) in enumerate(labels):
        view.leader(px, py, tx, tf + shown_h - (0.6 + 1.9 * k) * th, text, th)
    below = [((inner - 0.3 * reach, yt), f"{top['label']} top, both ways"), ((inner - 0.4 * reach, yl), f"{bot['label']} bottom, both ways")]
    if et:
        below.append(((proj + t + 0.5 * et["reach"], yt - 0.5 * top["dia"]), f"T{et['dia']} radial, top, up the outer face"))
    if eb:
        below.append(((proj + t + 0.5 * eb["reach"], yl + 0.5 * bot["dia"]), f"T{eb['dia']} radial, bottom"))
    for k, ((px, py), text) in enumerate(below):
        view.leader(px, py, tx, tf + 1.2 * th + (len(below) - 1 - k) * 1.9 * th, text, th)


def _ring_beam(view: View, r: dict[str, Any]) -> None:
    """A radial section through the ring beam on the wall's top, to scale: its bars round the section, its links, the dome
    springing from it and the wall's vertical bars running up into it. The tank's inside to the right."""
    from app.modules.structural.domain.circular_tank import LINK, ring_layout

    rg, dm = r["ring"], r["dome"]
    c, t = r["cover"], r["t"]
    b, h = rg["b"], rg["h"]
    vi, vo = r["vertical"]["inner"], r["vertical"]["outer"]
    dh = hoops_dia(r)
    shown = 900.0  # the wall shown below the ring beam
    run = 1200.0  # the dome shown beyond it
    th = max(b + run, shown + h + run * math.sin(dm["angle"])) / 30.0
    x0 = (b - t) / 2.0  # the wall's outer face
    view.polyline([(x0, 0), (x0, shown)], closed=False, layer="concrete")
    view.polyline([(x0 + t, shown), (x0 + t, 0)], closed=False, layer="concrete")
    view.line(x0, 0, x0 + t, 0, "centerline")
    view.rect(0, shown, b, h, "concrete")
    # the dome springing from the ring beam's top, its mid-surface through the beam's centre line
    phi0 = dm["angle"]
    td = dm["t"]

    def mid(x: float) -> float:
        return shown + h - td / 2.0 + (x - b / 2.0) * math.tan(phi0)

    off = td / (2.0 * math.cos(phi0))
    xe = b + run * math.cos(phi0)
    # each face of the dome from where it leaves the beam: the top face from the beam's top, the soffit from its top or inner face
    x_top = b / 2.0 + (td / 2.0 - off) / math.tan(phi0)
    x_soffit = min(b / 2.0 + (td / 2.0 + off) / math.tan(phi0), b)
    view.line(x_top, mid(x_top) + off, xe, mid(xe) + off, "concrete")
    view.line(x_soffit, mid(x_soffit) - off, xe, mid(xe) - off, "concrete")
    view.line(xe, mid(xe) - off, xe, mid(xe) + off, "centerline")
    down = max(dm["ld"] - (b / 2.0) / math.cos(phi0), 0.0)
    view.polyline([(xe, mid(xe)), (b / 2.0, mid(b / 2.0)), (b / 2.0, max(mid(b / 2.0) - down, shown + c + LINK))], closed=False, layer="rebar")
    # the links and the bars round them
    view.polyline([(c, shown + c), (b - c, shown + c), (b - c, shown + h - c), (c, shown + h - c)], closed=True, layer="stirrup")
    pts, _, _ = ring_layout(b, h, c + LINK, rg["dia"], rg["count"])
    for x, y in pts:
        view.circle(x, shown + y, rg["dia"] / 2.0, "rebar")
    # the wall's vertical bars, up into the ring beam
    xo = x0 + c + dh["outer"] + vo["dia"] / 2.0
    xi = x0 + t - c - dh["inner"] - vi["dia"] / 2.0
    for x in (xo, xi):
        view.line(x, 0, x, shown + h - c - LINK - rg["dia"], "rebar")
    view.dim(0, shown + h, b, shown + h, 2.0 * th, f"{b:.0f}", th)
    view.dim(0, shown, 0, shown + h, -1.4 * th, f"{h:.0f}", th)
    view.dim(x0, 0, x0 + t, 0, -1.6 * th, f"{t:.0f}", th)
    tx = xe + 1.0 * th
    labels = [((xe - 0.4 * run * math.cos(phi0), mid(xe - 0.4 * run * math.cos(phi0))), f"{dm['label']} both ways, mid-thickness"),
              ((b - c, shown + h / 2.0), f"links T{rg['link']['dia']} @ {rg['link']['spacing']:.0f}"),
              ((pts[1][0], shown + pts[1][1]), f"{rg['count']} T{rg['dia']} round the section"),
              ((xi, shown * 0.5), "the wall's vertical bars, into the ring beam")]
    for k, ((px, py), text) in enumerate(labels):
        view.leader(px, py, tx, shown + h + run * math.sin(phi0) - (0.6 + 1.9 * k) * th, text, th)


def drawing(inp: CircularTankInput, r: dict[str, Any]) -> dict[str, Any]:
    model = DrawingModel(f"Water tank {inp.mark}: general arrangement and reinforcement details")
    _plan(model.view("plan", "Plan", "to scale"), r)
    # not "section": a report gives a member's cross-section a narrow box, and this one is the tank's diameter
    _section(model.view("section_aa", "Section A-A through the tank", "to scale"), r)
    _foot(model.view("wall_foot", "Detail at the foot of the wall", "to scale"), r)
    if r["ring"] and r["dome"]:
        _ring_beam(model.view("ring_beam", "Detail of the ring beam", "to scale"), r)
    lv = r["levels"]
    model.notes = [
        f"Concrete M{inp.fck}, for retaining a liquid; bars Fe {inp.fy}. Clear cover {r['cover']:.0f} mm on every face.",
        f"Floor at {lv['floor']:.3f}, full supply level {lv['fsl']:.3f}, the wall's top at {lv['top']:.3f}, the ground at {lv['ground']:.3f}.",
        {"dome": "The dome springs from the ring beam cast on the wall's top, the wall's vertical bars run up into the ring beam.",
         "tied": "The roof slab is tied to the wall's top, holding it: cast it with the wall's bars run into it (designed with the slab "
                 "elements).",
         "resting": "The roof slab rests on the wall's top, on a sliding bearing: it does not hold it.",
         "none": "The tank is open: the wall's top is free."}[inp.roof],
        {"fixed": "The wall is cast with the floor, its vertical bars standing on the floor's bottom mesh.",
         "hinged": "The wall stands on the floor at a hinged joint, free to turn and held from sliding: its water bars and the dowels or "
                   "key carrying the shear at the foot are to be detailed; they are not designed here.",
         "free": "The wall stands on the floor at a sliding joint, free to move: its bearing strip and water bars are to be detailed; "
                 "they are not designed here."}[inp.base],
        "The hoop bars are outermost on each face of the wall, the vertical bars inside them; stagger the hoops' laps round the wall.",
        "Construction joints with water bars, the floor cast in bays: their places are not shown here and are the site's to agree.",
        "Test the tank for watertightness to IS 3370 (Part 1) before it is backfilled or put to use.",
        *([f"Cast the floor on a {inp.pcc_thickness_mm:.0f} mm levelling course."] if inp.pcc_thickness_mm > 0 else []),
        "All dimensions in millimetres. Do not scale from the drawing.",
    ]
    return model.to_dict()
