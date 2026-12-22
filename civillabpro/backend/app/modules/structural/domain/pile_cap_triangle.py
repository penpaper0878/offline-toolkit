"""Pile cap on three piles in a triangle (STR-050; interpretation 206), a layout of the pile cap engine.

The piles stand at the corners of an equilateral triangle of side s, its centroid under the column: P1 and P2 on a side along L
at y = -h/3, P3 on the B axis at y = 2h/3, h = s sqrt(3)/2. The cap's plan is that triangle with each side moved out
t = D_p/2 + e beyond the piles' centres and each corner cut square to its median t beyond the pile's centre, so that the cap
stands e beyond every pile's face; t grows where it must to hold the column with 100 mm beyond each face (interpretation 160).

The bottom bars are three bands, one over each pair of piles, alike, and a light mesh each way above them:

* the truss (interpretation 161, carried over): a strut from a quarter of the column to each pile at a lever arm d; its thrust at
  the pile resolved onto the two sides that meet there; each side's tie the larger found at its two ends;
* bending at the column (Cl. 34.2.3.1, 34.2.3.2): on sections square to every 30 degrees (to each side, each median and each
  column face) at the column's outline, the moment of the piles beyond, the compression across the section's chord; the steel
  is the bands that cross the section between their piles, each counted at the cosine of its angle to the section's normal, as
  a yield line's work counts it;
* the mesh at the least steel for slabs (Cl. 26.5.2.1) each way across the whole cap;
* one-way shear at d from the column's outline and at it on the same sections (Cl. 34.2.4.1(a), 34.2.4.2), tau_c of the bands
  whose bars cross the section, anchored beyond the piles that support the cap (Cl. 40.2.1); punching round the column and round each pile on the cap's own outline (interpretation 163);
* the bands bent up at both ends and developed beyond the piles' centres for their stress; the column's and piles' bars within
  the depth (interpretation 164).

A pile in tension would bend the cap upward; top bars are not designed on three piles, so such a load is refused.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from app.engineering import is456, punching
from app.engineering import is456_slabs as sl
from app.engineering import polygon as pg
from app.engineering.rebar import bar_area, bend_radius
from app.engineering.trace import CalcSheet
from app.modules.structural.domain import pile_cap as pc
from app.modules.structural.domain.footing import BEND_90_VALUE, PRACTICAL_MIN_SPACING

_n = pc._n
SQ3 = math.sqrt(3.0)
KEY = "triangle"
DIRECTIONS = tuple(float(a) for a in range(0, 360, 30))  # the sections' normals, degrees (interpretation 206)
SIDES = ((0, 1), (1, 2), (2, 0))  # the bands over P1-P2 (along L, the lowest layer), P2-P3 and P3-P1 (the highest)
SIDE_NAMES = ("P1-P2", "P2-P3", "P3-P1")
OUTLINE_ANGLES = (30.0, 90.0, 150.0, 210.0, 270.0, 330.0)  # side P2-P3, the corner at P3, side P3-P1, at P1, side P1-P2, at P2
TENSION = "Three piles in a triangle with a pile in tension: the top bars such a cap needs are not designed on three piles; choose a rectangular layout."


def piles(s: float) -> list[tuple[float, float]]:
    """P1, P2 and P3 at the corners of the triangle of side s, its centroid at the origin."""
    h = s * SQ3 / 2.0
    return [(-s / 2.0, -h / 3.0), (s / 2.0, -h / 3.0), (0.0, 2.0 * h / 3.0)]


def outline(s: float, t: float) -> pg.Polygon:
    """The cap: the piles' triangle (its sides s/(2 sqrt 3) from the centroid, its corners s/sqrt 3) with the sides and the cut
    corners t beyond."""
    r_in, r_c = s / (2.0 * SQ3), s / SQ3
    return pg.regular(OUTLINE_ANGLES, (r_in + t, r_c + t) * 3)


def offset(s: float, dp: float, e: float, bc: float, dc: float) -> float:
    """t: D_p/2 + e, or more where the column with its margin beyond each face would not lie within the cap."""
    hx, hy = dc / 2.0 + pc.COLUMN_MARGIN, bc / 2.0 + pc.COLUMN_MARGIN
    need = max(abs(nx) * hx + abs(ny) * hy - d for nx, ny, d in outline(s, 0.0))
    return max(dp / 2.0 + e, need)


def frame(ps: list[tuple[float, float]], k: int) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
    """Side k: its first pile, the unit vector along it to the second, and its outward normal."""
    a, b = ps[SIDES[k][0]], ps[SIDES[k][1]]
    ln = math.dist(a, b)
    ex, ey = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
    return a, (ex, ey), (ey, -ex)


def offsets(n: int, s: float) -> list[float]:
    """The bars of a band either side of its piles' centres, mm."""
    return [(j - (n - 1) / 2.0) * s for j in range(n)]


def band_runs(poly: pg.Polygon, ps: list[tuple[float, float]], k: int, n: int, s: float, cover: float) -> list[tuple[float, float]]:
    """(lambda_lo, lambda_hi) of each bar of band k to the cover, lambda along the side from its first pile."""
    inner = pg.inset(poly, cover)
    a, e, nrm = frame(ps, k)
    out = []
    for o in offsets(n, s):
        got = pg.span(inner, a[0] + o * nrm[0], a[1] + o * nrm[1], e[0], e[1])
        if got is not None:
            out.append(got)
    return out


def thrust(x: float, y: float, r: float, bc: float, dc: float, d: float) -> tuple[float, float]:
    """The strut's horizontal thrust at a pile, N, outward: R_u times the arm from a quarter of the column, over d."""
    if r <= 0:
        return 0.0, 0.0
    ax = math.copysign(max(abs(x) - dc / 4.0, 0.0), x)
    ay = math.copysign(max(abs(y) - bc / 4.0, 0.0), y)
    return r * 1e3 * ax / d, r * 1e3 * ay / d


def node_ties(ps: list[tuple[float, float]], i: int, h: tuple[float, float]) -> dict[int, float]:
    """At pile i: the tensions in its two sides that balance the strut's thrust, T_1 g_1 + T_2 g_2 = -H, by Cramer's rule."""
    ks = [k for k in range(3) if i in SIDES[k]]
    gs = []
    for k in ks:
        j = SIDES[k][1] if SIDES[k][0] == i else SIDES[k][0]
        ln = math.dist(ps[i], ps[j])
        gs.append(((ps[j][0] - ps[i][0]) / ln, (ps[j][1] - ps[i][1]) / ln))
    (g1x, g1y), (g2x, g2y) = gs
    det = g1x * g2y - g1y * g2x
    return {ks[0]: (-h[0] * g2y + h[1] * g2x) / det, ks[1]: (-g1x * h[1] + g1y * h[0]) / det}


def column_outline(theta: float, bc: float, dc: float) -> float:
    """How far the column reaches along the direction theta from its centre, mm."""
    t = math.radians(theta)
    return abs(math.cos(t)) * dc / 2.0 + abs(math.sin(t)) * bc / 2.0


def crossing(ps: list[tuple[float, float]], theta: float, at: float) -> float:
    """The sum of |cos| of the angles to the section's normal of the bands whose piles lie either side of the section u . p = at."""
    u = (math.cos(math.radians(theta)), math.sin(math.radians(theta)))
    total = 0.0
    for k, (i, j) in enumerate(SIDES):
        if (ps[i][0] * u[0] + ps[i][1] * u[1] > at) != (ps[j][0] * u[0] + ps[j][1] * u[1] > at):
            _, e, _ = frame(ps, k)
            total += abs(e[0] * u[0] + e[1] * u[1])
    return total


def band_ends(poly: pg.Polygon, ps: list[tuple[float, float]], k: int, cover: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """The two ends of band k's middle bar, at the cover."""
    a, e, _ = frame(ps, k)
    got = pg.span(pg.inset(poly, cover), a[0], a[1], e[0], e[1])
    lo, hi = got if got is not None else (0.0, 0.0)
    return (a[0] + lo * e[0], a[1] + lo * e[1]), (a[0] + hi * e[0], a[1] + hi * e[1])


def bands_across(ends: list[tuple[tuple[float, float], tuple[float, float]]], ps: list[tuple[float, float]], theta: float, at: float) -> float:
    """For shear: the sum of |cos| of the bands whose bars cross the section u . p = at, passing over a pile and anchored beyond it
    (Cl. 40.2.1, at a support; interpretation 206)."""
    u = (math.cos(math.radians(theta)), math.sin(math.radians(theta)))
    total = 0.0
    for k, (p0, p1) in enumerate(ends):
        if (p0[0] * u[0] + p0[1] * u[1] - at) * (p1[0] * u[0] + p1[1] * u[1] - at) < 0:
            _, e, _ = frame(ps, k)
            total += abs(e[0] * u[0] + e[1] * u[1])
    return total


@dataclass(frozen=True)
class Cut:
    """Bending on a section square to theta at the column's outline."""

    theta: float
    c: float
    m: float  # kN m
    chord: float
    mu_lim: float  # kN m
    as_flex: float  # mm2, inf where the section would need compression steel
    factor: float  # sum |cos| of the bands crossing it
    need: float  # mm2 a band must have


@dataclass(frozen=True)
class ShearCut:
    """One-way shear on a section square to theta, at d from the column's outline and at it."""

    theta: float
    at: float
    v: float  # kN
    chord: float
    factor: float
    tau: float
    tc: float
    v_face: float
    chord_face: float
    tau_face: float


@dataclass(frozen=True)
class TriTrial:
    D: float
    dia: int
    d: float
    w: float  # the bands' half-width
    thrusts: tuple[tuple[float, float], ...]  # N
    nodes: tuple[dict[int, float], ...]  # N, at each pile, by side
    ties: tuple[float, float, float]  # N, each side's
    as_tie: float
    cuts: tuple[Cut, ...]
    as_req: float
    n: int
    s: float
    area: float  # of a band
    mesh_dia: int
    mesh_s: float
    mesh_min: float  # mm2 per mm of width
    mesh_s_max: float
    shear: tuple[ShearCut, ...]
    d_p: float
    col_section: punching.Section | None
    col_inside: bool
    vp: float
    tau_p_direct: float
    tau_p: float
    tau_p_allow: float
    ks: float
    tr_l: punching.Transfer | None
    tr_b: punching.Transfer | None
    pile: int
    pile_r: float
    pile_b0: float
    pile_tau: float
    pile_allow: float
    ld: float
    need: float
    room: float
    legs: tuple[float, float, float]  # straight lengths of the bands' legs beyond the bend, by layer
    ld_col: float
    room_col: float
    ld_pile: float
    room_pile: float
    ok_edge: bool
    ok_flexure: bool
    ok_spacing: bool
    ok_shear: bool
    ok_anchorage: bool

    @property
    def passes(self) -> bool:
        return self.ok_edge and self.ok_flexure and self.ok_spacing and self.ok_shear and self.ok_anchorage

    @property
    def tie_max(self) -> float:
        return max(self.ties)


def _spaced(s: float, d: float, bar: int, agg: float) -> bool:
    return s >= PRACTICAL_MIN_SPACING - 1e-9 and s - bar >= is456.min_clear_bar_spacing_horizontal(bar, agg) - 1e-9 and s <= sl.max_spacing_main(d) + 1e-9


def trial(inp: Any, lay: Any, D: float, dia: int, cover: float, ru: list[float]) -> TriTrial:
    fck, fy = float(inp.fck), float(inp.fy)
    bc, dc, dp = inp.column_width_mm, inp.column_depth_mm, inp.pile_dia_mm
    poly = lay.outline
    ps = list(zip(lay.xs, lay.ys, strict=True))
    a1 = bar_area(dia)
    d = D - cover - 2.5 * dia  # the bands in three layers; the highest taken for all
    w = min(pc.TIE_REACH * dp, lay.offset - cover - dia / 2.0)

    # the truss: each pile's thrust resolved onto its two sides; each side's tie the larger of its ends'
    hs = tuple(thrust(x, y, r, bc, dc, d) for (x, y), r in zip(ps, ru, strict=True))
    nodes = tuple(node_ties(ps, i, hs[i]) for i in range(3))
    ties = tuple(max(0.0, *(nd[k] for nd in nodes if k in nd)) for k in range(3))
    as_tie = max(ties) / (0.87 * fy)

    # bending at the column's outline on sections square to every 30 degrees
    cuts = []
    for theta in DIRECTIONS:
        ux, uy = math.cos(math.radians(theta)), math.sin(math.radians(theta))
        c = column_outline(theta, bc, dc)
        m = sum(r * (x * ux + y * uy - c) for (x, y), r in zip(ps, ru, strict=True) if x * ux + y * uy > c) / 1e3
        if m <= 1e-9:
            continue
        chord = pg.chord(poly, ux, uy, c)
        mu_lim = is456.limiting_moment(fck, fy, chord, d) / 1e6
        as_flex = math.inf if m > mu_lim else is456.design_rectangular(m * 1e6, fck, fy, chord, d, 0).ast_req
        factor = crossing(ps, theta, c)
        cuts.append(Cut(theta, c, m, chord, mu_lim, as_flex, factor, as_flex / factor if factor > 1e-9 else math.inf))
    as_req = max([as_tie] + [ct.need for ct in cuts])

    # the band: at least two bars, at most s_max apart, within w either side of its piles' centres
    s_max = sl.max_spacing_main(d)
    if math.isfinite(as_req) and w > 0:
        n = max(math.ceil(as_req / a1 - 1e-9), 2)
        if 2.0 * w / (n - 1) > s_max:
            n = math.ceil(2.0 * w / s_max - 1e-9) + 1
        s = math.floor(2.0 * w / (n - 1) / 10.0 + 1e-9) * 10.0
        area = n * a1
    else:
        n, s, area = 0, math.nan, math.nan

    # the mesh each way above the bands: the least steel for slabs, the smallest bar that fits
    p_min = 0.0015 if fy <= 250 else 0.0012
    mesh = (pc.CAP_BAR_DIAMETERS[-1], math.nan, math.nan)
    for md in pc.CAP_BAR_DIAMETERS:
        s_mx = sl.max_spacing_main(D - cover - 3.0 * dia - md / 2.0)
        s_m = min(math.floor(bar_area(md) / (p_min * D) / 10.0 + 1e-9) * 10.0, s_mx)
        mesh = (md, s_m, s_mx)
        if _spaced(s_m, D - cover - 3.0 * dia - md / 2.0, md, inp.max_aggregate_mm):
            break
    md, s_m, s_mx = mesh

    # one-way shear at d from the column's outline, and at it; tau_c of the bands crossing the section
    ends = [band_ends(poly, ps, k, cover) for k in range(3)]
    shear = []
    for theta in DIRECTIONS:
        ux, uy = math.cos(math.radians(theta)), math.sin(math.radians(theta))
        c = column_outline(theta, bc, dc)
        proj = [x * ux + y * uy for x, y in ps]
        at = c + d
        v = max(sum(r * pc.share(p - at, dp) for p, r in zip(proj, ru, strict=True)), 0.0)
        v_face = max(sum(r * pc.share(p - c, dp) for p, r in zip(proj, ru, strict=True)), 0.0)
        chord, chord_face = pg.chord(poly, ux, uy, at), pg.chord(poly, ux, uy, c)
        factor = bands_across(ends, ps, theta, at)
        tau = v * 1e3 / (chord * d) if chord > 0 else 0.0
        tc = is456.tau_c(fck, 100.0 * area * factor / (chord * d)) if chord > 0 and math.isfinite(area) else math.nan
        tau_face = v_face * 1e3 / (chord_face * d) if chord_face > 0 else 0.0
        shear.append(ShearCut(theta, at, v, chord, factor, tau, tc, v_face, chord_face, tau_face))

    # punching round the column at d/2, cut at the cap's edges; round each pile on the arc within the cap
    hx, hy = (dc + d) / 2.0, (bc + d) / 2.0
    corners = [(hx, -hy), (hx, hy), (-hx, hy), (-hx, -hy)]
    inside = all(pg.contains(poly, x, y, -1e-9) for x, y in corners)
    pieces = []
    for p0, p1 in zip(corners, corners[1:] + corners[:1], strict=True):
        got = pg.clip(poly, p0, p1)
        if got is not None:
            (x0, y0), (x1, y1) = got
            pieces.append(punching.Piece(x0, y0, x1, y1))
    ks = min(0.5 + min(bc, dc) / max(bc, dc), 1.0)
    allow = ks * 0.25 * math.sqrt(fck)
    vp = max(sum(r * pc.share(pc.beyond_rectangle(x, y, hx, hy), dp) for (x, y), r in zip(ps, ru, strict=True)), 0.0)
    section = punching.Section(tuple(pieces), d) if pieces else None
    tr_l = tr_b = None
    tau_direct = tau_p = 0.0
    if section is not None:
        m_ul = inp.load_factor * inp.m_l_service_knm * 1e6 if inside else 0.0
        m_ub = inp.load_factor * inp.m_b_service_knm * 1e6 if inside else 0.0
        tau_p, tr_l, tr_b = punching.stress(section, vp * 1e3, m_ul, m_ub)
        tau_direct = vp * 1e3 / section.area
    r_p = (dp + d) / 2.0
    best = (0, 0.0, -math.inf)
    for i, ((x, y), r) in enumerate(zip(ps, ru, strict=True)):
        b0 = pg.arc_within(poly, x, y, r_p)
        tau = r * 1e3 / (b0 * d) if b0 > 0 else math.inf
        if tau > best[2]:
            best = (i, b0, tau)

    # the bands bent up at both ends, developed beyond the piles' centres for their stress; the least room of any bar
    r_b = bend_radius(dia, fy)
    ld = is456.development_length(dia, fck, fy)
    legs = tuple(D - 2.0 * cover - k * dia - (r_b + dia) for k in range(3))
    room = math.inf
    if n:
        for k in range(3):
            for lo, hi in band_runs(poly, ps, k, n, s, cover):
                for beyond in (-lo, hi - lay.s):
                    room = min(room, beyond - (r_b + dia) + BEND_90_VALUE * dia + legs[k])
    need = ld * min(as_req / area, 1.0) if n and math.isfinite(as_req) else ld
    ld_col = is456.development_length(inp.column_bar_dia_mm, fck, fy, compression=True)
    room_col = D - cover - 3.0 * dia - 2.0 * md
    ld_pile = is456.development_length(inp.pile_bar_dia_mm, fck, fy)
    room_pile = D - inp.embedment_mm - cover

    tc_max = is456.tau_c_max(fck)
    ok_flexure = all(math.isfinite(ct.as_flex) for ct in cuts) and math.isfinite(as_req)
    ok_spacing = ok_flexure and n > 0 and _spaced(s, d, dia, inp.max_aggregate_mm) and _spaced(s_m, D - cover - 3.0 * dia - md / 2.0, md, inp.max_aggregate_mm)
    ok_shear = ok_spacing and all(sc.tau <= sc.tc + 1e-12 for sc in shear if sc.v > 0) and all(sc.tau_face <= tc_max + 1e-12 for sc in shear) and \
        tau_p <= allow + 1e-12 and best[2] <= 0.25 * math.sqrt(fck) + 1e-12
    ok_anchorage = ok_spacing and need <= room + 1e-9 and ld_col <= room_col + 1e-9 and ld_pile <= room_pile + 1e-9
    return TriTrial(D, dia, d, w, hs, nodes, ties, as_tie, tuple(cuts), as_req, n, s, area, md, s_m, p_min, s_mx, tuple(shear), d, section, inside, vp,
                    tau_direct, tau_p, allow, ks, tr_l, tr_b, best[0], r_p, best[1], best[2], 0.25 * math.sqrt(fck), ld, need, room, legs, ld_col,
                    room_col, ld_pile, room_pile, D - inp.embedment_mm >= pc.EDGE_ABOVE_PILES - 1e-9, ok_flexure, ok_spacing, ok_shear, ok_anchorage)


def least_width(poly: pg.Polygon) -> float:
    """The cap's least width across, mm: across each edge to the far side."""
    vs = pg.vertices(poly)
    return min(d - min(nx * x + ny * y for x, y in vs) for nx, ny, d in poly)


def _toward(theta: float) -> str:
    return {0.0: "along L", 90.0: "toward P3", 180.0: "along L, the other way", 270.0: "toward P1 and P2", 330.0: "toward P2", 210.0: "toward P1",
            30.0: "toward P2 and P3", 150.0: "toward P3 and P1", 60.0: "along P1-P3", 120.0: "along P2-P3", 240.0: "along P3-P1", 300.0: "along P3-P2"}[theta]


def plan_step(sheet: CalcSheet, inp: Any, lay: Any) -> None:
    long_side, cut = pg.edge_lengths(lay.outline)[0], pg.edge_lengths(lay.outline)[1]
    r_in = lay.s / (2.0 * SQ3)
    sheet.step("Geometry", f"Plan (interpretation 206): the piles' triangle, its sides t beyond the piles' centres and its corners cut square to the "
               f"medians t beyond them, t = D_p/2 + e, or more to hold the column with {pc.COLUMN_MARGIN:.0f} mm each side; its sides "
               f"{_n(long_side, 0)} and, at the corners, {_n(cut, 0)}; over all {_n(lay.L, 0)} x {_n(lay.B, 0)}",
               "A = 3 sqrt(3) (r + t)^2 - sqrt(3) t^2, r = s / (2 sqrt 3)",
               f"3 sqrt(3) ({_n(r_in, 1)} + {_n(lay.offset, 1)})^2 - sqrt(3) x {_n(lay.offset, 1)}^2", lay.area / 1e6, "m2", 3)


def finish(sheet: CalcSheet, inp: Any, lay: Any, t: TriTrial, ru: list[float], rs: list[float], w: float, cover: float, t_ok: Any) -> dict[str, Any]:
    from app.modules.structural.domain import pile_cap_detailing

    fck, fy = float(inp.fck), float(inp.fy)
    bc, dc, dp = inp.column_width_mm, inp.column_depth_mm, inp.pile_dia_mm
    gf = inp.load_factor
    D, dia = t.D, t.dia
    poly = lay.outline
    ps = list(zip(lay.xs, lay.ys, strict=True))

    sheet.section("4. Bending on the cap's own axes and the truss")
    sheet.step("Selected" if not inp.depth_mm else "Input",
               "Depth: the least in 50 mm steps from 300 mm above the pile tops that passes every check, then the smallest bar (interpretation 164)"
               if not inp.depth_mm else "Depth", "D", "", D, "mm", 0)
    sheet.check("edge", f"{pc.REF}, Cl. 34.1.2", "Thickness above the tops of the piles", "D - e_p", D - inp.embedment_mm, ">=", "300", pc.EDGE_ABOVE_PILES,
                "mm", 0, ratio=False)
    sheet.step("Geometry", f"Effective depth with T{dia}: the bands in three layers, over P1-P2 the lowest and over P3-P1 the highest, the highest taken "
               "for all (interpretation 206)", "d = D - c - 2.5 phi", f"{_n(D, 0)} - {_n(cover, 0)} - 2.5 x {dia}", t.d, "mm", 1)
    sheet.step("Interpretation 206", f"Half-width of a band either side of its piles' centres: {pc.TIE_REACH:g} D_p, and within the cover at the cap's "
               "sides", "w = min(1.5 D_p, t - c - phi/2)", f"min({_n(pc.TIE_REACH * dp, 0)}, {_n(lay.offset, 1)} - {_n(cover, 0)} - {dia}/2)", t.w, "mm", 1)
    for i, ((x, y), r) in enumerate(zip(ps, ru, strict=True)):
        nd = t.nodes[i]
        ks = sorted(nd)
        sheet.step("Interpretation 161, 206", f"Pile P{i + 1}: the strut from a quarter of the column at a lever arm d, its arm a from there to the "
                   f"pile; its thrust H resolved onto the sides {SIDE_NAMES[ks[0]]} and {SIDE_NAMES[ks[1]]}, T_1 g_1 + T_2 g_2 = -H",
                   "H = R_u a / d", f"{_n(r, 1)} x ({_n(math.copysign(max(abs(x) - dc / 4, 0.0), x), 1)}, "
                   f"{_n(math.copysign(max(abs(y) - bc / 4, 0.0), y), 1)}) / {_n(t.d, 1)}", f"{_n(nd[ks[0]] / 1e3, 1)}, {_n(nd[ks[1]] / 1e3, 1)}", "kN")
    sheet.step("Interpretation 206", "Each side's tie, the larger of its ends'", "T = max(T_ends)",
               ", ".join(f"{SIDE_NAMES[k]} {_n(t.ties[k] / 1e3, 1)}" for k in range(3)), t.tie_max / 1e3, "kN", 1)
    sheet.step("Interpretation 161", "A band's steel for the largest tie", "A_s,tie = T_max / (0.87 f_y)", "", t.as_tie, "mm2", 0)
    if t.cuts:
        gov = max(t.cuts, key=lambda ct: ct.need)
        crit = max(t.cuts, key=lambda ct: ct.m / ct.mu_lim)
        sheet.step(f"{pc.REF}, Cl. 34.2.3.1, 34.2.3.2(a)", "Moment at the column on the sections square to every 30 degrees (to each side, each median "
                   f"and each column face), of the piles beyond at their centres; the governing section square to {gov.theta:.0f} deg, "
                   f"{_toward(gov.theta)} (interpretation 206)", "M = sum R_u,i (u . p_i - c_u), c_u = |u_x| D_c/2 + |u_y| b_c/2",
                   f"{_n(gov.c, 1)} mm; chord {_n(gov.chord, 0)}", gov.m, "kN m", 2)
        sheet.check("mulim", f"{pc.REF}, Annex G-1.1(c)", f"No compression steel needed, the section square to {crit.theta:.0f} deg the nearest", "M",
                    crit.m, "<=", "M_u,lim", crit.mu_lim, "kN m", 2)
        sheet.step(f"{pc.REF}, Annex G-1.1(b)", f"Steel for that moment, the compression across the chord {_n(gov.chord, 0)}", "A_s", f"d = {_n(t.d, 1)}",
                   gov.as_flex, "mm2", 0)
        sheet.step("Interpretation 206", "A band's steel for it: the bands that cross the section between their piles, each counted at the cosine of "
                   "its angle to the section's normal", "A_s,band = A_s / sum |cos alpha|", f"sum |cos alpha| = {_n(gov.factor, 3)}", gov.need, "mm2", 0)
    sheet.step("Interpretation 206", "A band's steel required, the larger of the ties and bending", "A_s,req", "", t.as_req, "mm2", 0)
    pct = "0.15" if fy <= 250 else "0.12"
    sheet.step(f"{pc.REF}, Cl. 26.5.2.1", f"Mesh each way across the cap, above the bands: {pct} percent of the gross section", "A_s,min = p D per metre",
               f"{pct} % of {_n(D, 0)}", t.mesh_min * D * 1e3, "mm2/m", 0)

    sheet.section("5. Reinforcement")
    sheet.step("Selected", f"Bands over each pair of piles, alike: {t.n} T{dia} at {t.s:.0f}, within {_n(t.w, 0)} of the piles' centres, bent up at "
               "both ends to the top", "A_s,band", "", t.area, "mm2", 0)
    sheet.check("as_bands", "Interpretation 206", "A band's steel provided", "A_s,req", t.as_req, "<=", "A_s,band", t.area, "mm2", 0)
    sheet.check("tie", "Interpretation 161, 206", "The largest tie on its band", "T", t.tie_max / 1e3, "<=", "0.87 f_y A_s,band", 0.87 * fy * t.area / 1e3,
                "kN", 1)
    sheet.check("spacing", f"{pc.REF}, Cl. 26.3.3(b)", "Spacing of the bands' bars", "s", t.s, "<=", "s_max", sl.max_spacing_main(t.d), "mm", 0)
    sheet.step("Selected", f"Mesh each way above the bands: T{t.mesh_dia} at {t.mesh_s:.0f}, straight, cut to the cap's outline", "A_s,mesh",
               f"{_n(bar_area(t.mesh_dia), 1)} x 1000 / {t.mesh_s:.0f}", bar_area(t.mesh_dia) * 1e3 / t.mesh_s, "mm2/m", 0)
    sheet.check("as_mesh", f"{pc.REF}, Cl. 26.5.2.1", "Mesh: the least steel for slabs each way", "A_s,min", t.mesh_min * D * 1e3, "<=", "A_s,mesh",
                bar_area(t.mesh_dia) * 1e3 / t.mesh_s, "mm2/m", 0)
    sheet.check("spacing_mesh", f"{pc.REF}, Cl. 26.3.3(b)", "Spacing of the mesh", "s_mesh", t.mesh_s, "<=", "s_max", t.mesh_s_max, "mm", 0)
    width = least_width(poly)
    side = pc.side_face_bars(width, width, D, cover, dia, 0.0, mats=3.0 * dia + 2.0 * t.mesh_dia)
    if side is None:
        sheet.step(f"{pc.REF}, Cl. 26.5.1.3", f"Side-face bars: none, the cap being not more than {pc.SIDE_DEPTH:.0f} mm deep", "D", "", D, "mm", 0)
    else:
        sheet.step(f"{pc.REF}, Cl. 26.5.1.3", f"Side-face bars, the cap being deeper than {pc.SIDE_DEPTH:.0f} mm: 0.1 percent of the web's area, half on "
                   f"each face, the web's thickness taken as the cap's least width up to {pc.SIDE_STRIP:.0f} mm (interpretation 192)",
                   "A_s,side = 0.0005 t D", f"t = min({pc.SIDE_STRIP:.0f}, {_n(width, 0)}) = {_n(side.t, 0)}", side.need, "mm2", 0)
        sheet.step("Selected", f"Side-face bars: {side.per_face} T{side.dia} on each of the six faces, spaced {side.s:.0f} up the face from the mesh to the "
                   "top cover", "A_s,side,prov", "", side.area, "mm2", 0)
        sheet.check("side_area", f"{pc.REF}, Cl. 26.5.1.3", "Side-face bars on each face", "A_s,side", side.need, "<=", "A_s,side,prov", side.area, "mm2", 0)
        sheet.check("side_spacing", f"{pc.REF}, Cl. 26.5.1.3", "Spacing of the side-face bars, not more than 300 mm or the web's thickness", "s_side",
                    side.s, "<=", "300", pc.SIDE_SPACING, "mm", 0)

    sheet.section("6. Shear")
    tc_max = is456.tau_c_max(fck)
    loaded = [sc for sc in t.shear if sc.v > 0]
    if loaded:
        sv = max(loaded, key=lambda sc: sc.tau / sc.tc)
        sheet.step(f"{pc.REF}, Cl. 34.2.4.1(a), 34.2.4.2", "One-way shear at d from the column on the sections square to every 30 degrees, the piles' "
                   "reactions shared by their centres' distance beyond the section; the governing section square to "
                   f"{sv.theta:.0f} deg, {_toward(sv.theta)}", "V = sum R_u,i k_i", f"section at {_n(sv.at, 0)}, chord {_n(sv.chord, 0)}", sv.v, "kN", 1)
        sheet.check("shear", f"{pc.REF}, Cl. 34.2.4.1(a), 40.2.1, Table 19", "One-way shear, tau_c of the bands crossing the section, anchored beyond "
                    f"the piles that support the cap, each at the cosine of its angle: sum |cos alpha| = {_n(sv.factor, 3)} (interpretation 206)", "tau_v",
                    sv.tau, "<=", "tau_c", sv.tc, "N/mm2", 3)
    sf = max(t.shear, key=lambda sc: sc.tau_face)
    sheet.step(f"{pc.REF}, Cl. 34.2.4.2", f"Shear at the column, the piles shared the same way; the most stressed section square to {sf.theta:.0f} deg",
               "V_face = sum R_u,i k_i", f"section at {_n(column_outline(sf.theta, bc, dc), 0)}, chord {_n(sf.chord_face, 0)}", sf.v_face, "kN", 1)
    sheet.check("shear_face", f"{pc.REF}, Cl. 40.2.3, Table 20", "Shear at the column within the most any section may carry (interpretation 162)",
                "tau_v,face", sf.tau_face, "<=", "tau_c,max", tc_max, "N/mm2", 3)
    if t.col_section is not None:
        sheet.step(f"{pc.REF}, Cl. 31.6.1", "Punching: perimeter at d/2 from the column faces" + ("" if t.col_inside else ", cut at the cap's edges"),
                   "b_0", f"d = {_n(t.d_p, 1)}", t.col_section.length, "mm", 0)
        sheet.step(f"{pc.REF}, Cl. 31.6.1, 34.2.4.2", "Punching load: the reactions of the piles beyond the perimeter, shared on their distance beyond "
                   "it (interpretation 163)", "V_p = sum R_u,i k_i", "", t.vp, "kN", 1)
        moments = [(name, tr) for name, tr in (("L", t.tr_l), ("B", t.tr_b)) if tr is not None and tr.m]
        if moments:
            sheet.step(f"{pc.REF}, Cl. 31.6.2.2", "Punching stress of the load", "tau_V = V_p / (b_0 d)", "", t.tau_p_direct, "N/mm2", 3)
            for name, tr in moments:
                sheet.step(f"{pc.REF}, Cl. 31.3.3, 31.6.2.2", f"Column moment in the plane of {name}: the share carried by shear on the perimeter, "
                           "varying linearly (interpretation 133)", f"tau_M,{name} = gamma_v M_u (a_1/2) / J_c",
                           f"gamma_v = {_n(tr.gamma, 3)}, J_c = {_n(tr.j / 1e9, 3)} x 10^9 mm4", tr.tau, "N/mm2", 3)
        sheet.step(f"{pc.REF}, Cl. 31.6.3.1", "Allowable punching stress", "k_s 0.25 sqrt(f_ck), k_s = 0.5 + beta_c <= 1",
                   f"beta_c = {_n(min(bc, dc) / max(bc, dc), 3)}", t.tau_p_allow, "N/mm2", 3)
        sheet.check("punching", f"{pc.REF}, Cl. 31.6.2.2, 31.6.3" if moments else f"{pc.REF}, Cl. 31.6.3", "Punching shear round the column", "tau_v",
                    t.tau_p, "<=", "k_s tau_c", t.tau_p_allow, "N/mm2", 3)
    else:
        sheet.flag("info", "The punching perimeter round the column lies beyond the cap's edges: one-way shear governs.", f"{pc.REF}, Cl. 31.6.1")
    px, py = lay.xs[t.pile], lay.ys[t.pile]
    sheet.step(f"{pc.REF}, Cl. 31.6.1", f"Punching round pile P{t.pile + 1} at ({_n(px, 0)}, {_n(py, 0)}), the most heavily stressed: the circle at d/2 "
               "from its face, the arc within the cap (interpretation 163)", "b_0", f"radius (D_p + d)/2 = {_n(t.pile_r, 1)}", t.pile_b0, "mm", 0)
    sheet.check("punching_pile", f"{pc.REF}, Cl. 31.6.3.1", f"Punching shear round pile P{t.pile + 1}, k_s = 1 for a round pile", "tau_v = R_u / (b_0 d)",
                t.pile_tau, "<=", "0.25 sqrt(f_ck)", t.pile_allow, "N/mm2", 3)

    sheet.section("7. Development of the bars")
    sheet.step(f"{pc.REF}, Cl. 26.2.1", f"Development length of T{dia}", "L_d", "", t.ld, "mm", 0)
    sheet.check("anchorage_bands", f"{pc.REF}, Cl. 26.2.1, 26.2.2.1(b)", "The bands developed beyond the piles' centres for their stress, the larger of "
                "the ties and bending: the straight run, the bend's 8 diameters and the leg, the least of any bar (interpretation 206)",
                "L_d A_s,req / A_s,band", t.need, "<=", "run - (r + phi) + 8 phi + leg", t.room, "mm", 0)
    sheet.step("IS 2502:1963", f"Bend radius of T{dia}, and the straight leg beyond the bend of the lowest band, up to the top cover", "r, D - 2 c - (r + phi)",
               "", f"{_n(bend_radius(dia, fy), 0)}, {_n(t.legs[0], 0)}", "mm")
    sheet.step(f"{pc.REF}, Cl. 26.2.1, 26.2.1.1", f"Development length of the column's T{inp.column_bar_dia_mm} in compression", "L_d,c", "", t.ld_col,
               "mm", 0)
    sheet.step(f"{pc.REF}, Cl. 26.2.1", f"Development length of the piles' T{inp.pile_bar_dia_mm} in tension", "L_d,p", "", t.ld_pile, "mm", 0)
    sheet.check("anchorage_column", f"{pc.REF}, Cl. 26.2.1", "Column bars developed straight within the cap, standing on the bands and the mesh",
                "L_d,c", t.ld_col, "<=", "D - c - 3 phi - 2 phi_m", t.room_col, "mm", 0)
    sheet.check("anchorage_pile", f"{pc.REF}, Cl. 26.2.1", "Pile bars developed straight within the cap, above the pile heads and below the top cover",
                "L_d,p", t.ld_pile, "<=", "D - e_p - c", t.room_pile, "mm", 0)

    sheet.section("8. Transfer of load at the base of the column")
    pu = gf * inp.p_service_kn
    k_fit = pg.fit(poly, dc / 2.0, bc / 2.0)
    ratio = min(k_fit, 1.0 + 4.0 * D / max(bc, dc), 2.0)
    bearing_allow = 0.45 * fck * ratio
    sigma = pu * 1e3 / (bc * dc)
    sheet.step(f"{pc.REF}, Cl. 34.4", "Bearing stress on the cap under the column", "sigma = P_u / (b_c D_c)",
               f"{_n(pu, 1)} x 10^3 / ({_n(bc, 0)} x {_n(dc, 0)})", sigma, "N/mm2", 2)
    sheet.step(f"{pc.REF}, Cl. 34.4", "Allowable bearing stress; A_1 the largest area like the column's within the cap, sqrt(A_1/A_2) not more than 2",
               "0.45 f_ck sqrt(A_1/A_2)", f"sqrt(A_1/A_2) = min(k, 1 + 4 D/max(b_c, D_c), 2) = {_n(ratio, 3)}, k = {_n(k_fit, 3)}", bearing_allow,
               "N/mm2", 2)
    sheet.check("bearing", f"{pc.REF}, Cl. 34.4", "Bearing at the base of the column", "sigma", sigma, "<=", "sigma_allow", bearing_allow, "N/mm2", 2)
    if sigma > bearing_allow:
        sheet.flag("warning", f"Bearing under the column exceeds the allowable by {(sigma - bearing_allow) * bc * dc / 1e3:.0f} kN: carry the excess on "
                              "column bars or dowels continued into the cap, or raise the concrete grade.", f"{pc.REF}, Cl. 34.4")
    dowels = 0.005 * bc * dc
    sheet.step(f"{pc.REF}, Cl. 34.4.3", "Column bars or dowels continued into the cap, at least 0.5 percent of the column", "A_s,dowel,min", "", dowels, "mm2", 0)

    sheet.flag("info", "The cap is rigid: each pile takes P/n and its share of the moments, M x_i / sum x^2 (interpretation 160). The factored "
                       "reactions are of the column's load and moments only; lateral loads on the piles are not covered.")
    sheet.flag("info", "On three piles the bottom bars are a band over each pair of piles, designed as the ties of a truss and for bending on "
                       "sections square to every 30 degrees, with a mesh of the least steel each way above them (interpretation 206).")
    sheet.flag("info", "One-way shear uses tau_c of Table 19 without the enhancement for slabs or near supports, which is on the safe side; the shear "
                       "at the column is held within tau_c,max (interpretation 162).")
    if inp.depth_mm and not t.passes:
        sheet.flag("warning", "The depth entered fails a check: increase it, or leave it blank for the engine to choose.")
    if inp.layout == "auto" and t_ok is None:
        sheet.flag("warning", "No layout carries the load with a cap that passes at the depth entered: the first whose piles carry the load is reported.")
    founding = inp.founding_depth_mm
    if founding is not None and founding < D:
        sheet.flag("warning", f"The founding depth {founding:.0f} mm is less than the cap's depth {D:.0f} mm: the cap would stand above the ground, so the "
                              "excavation and backfill are not measured.")
        founding = None

    reinforcement = {
        "dia": dia, "cover": cover, "L": lay.L, "B": lay.B, "D": D, "layout": KEY, "piles": [[round(x, 3), round(y, 3)] for x, y in ps], "pile_dia": dp,
        "embedment": inp.embedment_mm, "spacing": lay.s, "offset": round(lay.offset, 3), "outline": [list(e) for e in poly],
        "corners": [[round(x, 3), round(y, 3)] for x, y in pg.vertices(poly)],
        "bands": {"count": t.n, "spacing": t.s, "area": round(t.area, 1), "label": f"{t.n}-T{dia} @ {t.s:.0f}"},
        "mesh": {"dia": t.mesh_dia, "spacing": t.mesh_s, "label": f"T{t.mesh_dia} @ {t.mesh_s:.0f}"},
        "side": ({"dia": side.dia, "per_face": side.per_face, "spacing": round(side.s, 1), "low": round(side.low, 1), "high": round(side.high, 1),
                  "label": f"{side.per_face}-T{side.dia} each face"} if side is not None else None),
    }
    bbs = pile_cap_detailing.triangle_bar_schedule(inp, reinforcement)
    quantities = pile_cap_detailing.triangle_quantities(inp, reinforcement, bbs, founding)
    drawing = pile_cap_detailing.triangle_drawing(inp, reinforcement)

    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    lengths = pg.edge_lengths(poly)
    key_results = [
        {"label": "Piles", "sym": "n", "value": f"3 (triangle) at {lay.s:.0f}", "unit": "", "dp": 0},
        {"label": "Size L x B x D", "sym": "", "value": f"{lay.L:.0f} x {lay.B:.0f} x {D:.0f}", "unit": "mm", "dp": 0},
        {"label": "Sides of the cap", "sym": "", "value": f"{lengths[0]:.0f}, cut {lengths[1]:.0f} at the corners", "unit": "mm", "dp": 0},
        {"label": "Largest pile load", "sym": "R_max", "value": round(max(rs), 1), "unit": "kN", "dp": 1},
        {"label": "Bands over the piles", "sym": "", "value": f"{reinforcement['bands']['label']} in each of three", "unit": "", "dp": 0},
        {"label": "Mesh", "sym": "", "value": f"{reinforcement['mesh']['label']} each way", "unit": "", "dp": 0},
        {"label": "Punching ratio", "sym": "", "value": round(max(t.tau_p / t.tau_p_allow, t.pile_tau / t.pile_allow), 3), "unit": "", "dp": 3},
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
        {"label": "Concrete", "sym": "", "value": quantities["concrete_m3"], "unit": "m3", "dp": 3},
        *([{"label": "Side-face bars", "sym": "", "value": reinforcement["side"]["label"], "unit": "", "dp": 0}] if side is not None else []),
    ]
    sv_all = [sc for sc in t.shear if sc.v > 0]
    return {
        "element_type": pc.ELEMENT_TYPE, "engine_version": pc.ENGINE_VERSION, "code_basis": list(pc.CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok), "checks_total": len(checks), "max_utilisation": max(utils) if utils else None,
        "key_results": key_results,
        "data": {
            "layout": KEY, "n": 3, "spacing": lay.s, "least_spacing": round(lay.least_spacing, 3), "L": round(lay.L, 3), "B": round(lay.B, 3), "D": D,
            "dia": dia, "cover": cover, "offset": round(lay.offset, 6), "area": round(lay.area, 3), "perimeter": round(pg.perimeter(poly), 3),
            "own_weight": round(w, 6), "d": round(t.d, 3), "w": round(t.w, 3),
            "piles": [{"x": round(x, 3), "y": round(y, 3), "r": round(r, 6), "r_u": round(q, 6)} for (x, y), r, q in zip(ps, rs, ru, strict=True)],
            "r_max": round(max(rs), 6), "r_min": round(min(rs), 6), "r_u_max": round(max(ru), 6),
            "directions": None,
            "triangle": {
                "thrusts": [[round(hx / 1e3, 6), round(hy / 1e3, 6)] for hx, hy in t.thrusts],
                "nodes": [{SIDE_NAMES[k]: round(v / 1e3, 6) for k, v in sorted(nd.items())} for nd in t.nodes],
                "ties": [round(v / 1e3, 6) for v in t.ties], "as_tie": round(t.as_tie, 4),
                "cuts": [{"theta": ct.theta, "c": round(ct.c, 4), "m": round(ct.m, 6), "chord": round(ct.chord, 4), "mu_lim": round(ct.mu_lim, 6),
                          "as_flex": round(ct.as_flex, 4), "factor": round(ct.factor, 6), "need": round(ct.need, 4)} for ct in t.cuts],
                "as_req": round(t.as_req, 4), "n": t.n, "s": t.s, "area": round(t.area, 4),
                "mesh": {"dia": t.mesh_dia, "s": t.mesh_s, "min": round(t.mesh_min * D * 1e3, 4), "s_max": t.mesh_s_max},
                "shear": [{"theta": sc.theta, "at": round(sc.at, 4), "v": round(sc.v, 6), "chord": round(sc.chord, 4), "factor": round(sc.factor, 6),
                           "tau": round(sc.tau, 6), "tc": round(sc.tc, 6) if math.isfinite(sc.tc) else None, "v_face": round(sc.v_face, 6),
                           "chord_face": round(sc.chord_face, 4), "tau_face": round(sc.tau_face, 6)} for sc in t.shear],
                "shear_ratio": round(max((sc.tau / sc.tc for sc in sv_all), default=0.0), 6),
                "need": round(t.need, 3), "room": round(t.room, 3), "legs": [round(v, 3) for v in t.legs],
            },
            "side": ({"t": side.t, "need": round(side.need, 4), "dia": side.dia, "per_face": side.per_face, "area": round(side.area, 4),
                      "s": round(side.s, 4), "low": round(side.low, 3), "high": round(side.high, 3)} if side is not None else None),
            "tau_c_max": tc_max, "d_p": round(t.d_p, 3), "punching_inside": t.col_inside,
            "b0": round(t.col_section.length, 3) if t.col_section is not None else None, "vp": round(t.vp, 6), "tau_p": round(t.tau_p, 6),
            "tau_p_direct": round(t.tau_p_direct, 6), "tau_p_allow": round(t.tau_p_allow, 6), "ks": round(t.ks, 6),
            "pile_punching": {"pile": t.pile + 1, "r": round(t.pile_r, 3), "b0": round(t.pile_b0, 3), "tau": round(t.pile_tau, 6),
                              "allow": round(t.pile_allow, 6)},
            "ld": round(t.ld, 3), "ld_col": round(t.ld_col, 3), "room_col": round(t.room_col, 3), "ld_pile": round(t.ld_pile, 3),
            "room_pile": round(t.room_pile, 3), "bearing": round(sigma, 6), "bearing_allow": round(bearing_allow, 6), "bearing_ratio": round(ratio, 6),
            "dowels_min": round(dowels, 3),
        },
        "reinforcement": reinforcement, "sheet": sheet.to_dict(), "bbs": bbs, "quantities": quantities, "drawing": drawing, "charts": [],
    }
