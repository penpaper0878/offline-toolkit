"""Counterfort retaining wall (STR-052): the stem and the heel spanning between counterforts, each counterfort a T-beam
cantilevered from the base, to IS 456:2000 (interpretations 207 to 210).

The wall shares the cantilever wall's earth pressure, stability, pressure under the base, toe and shear key (``retaining_wall``);
this module designs what differs:

* the panel (interpretation 207): the fewest counterforts at the greatest spacing entered or less, the panel's ends a = s/sqrt(6)
  beyond the end ones, so that the overhang's cantilever moment w a^2/2 equals an interior support's w s^2/12 and every span acts
  as an interior one; the counterforts' concrete counted in the stability in place of the soil they displace;
* the stem (interpretation 208): a slab of uniform thickness spanning along the wall, continuous over the counterforts, in three
  equal bands of its height, each designed for the greatest pressure in it with the coefficients of Table 12 and Table 13 (the
  earth's and the water's pressure as dead load, the surcharge's as imposed); its horizontal bars outermost. Its bottom, within
  half a spacing of the base (the 45-degree lines of Cl. 24.5), is a cantilever from the base with vertical bars on the earth face;
* the heel (interpretation 209): a slab spanning along the wall between the counterforts, for the net of the soil's, the
  surcharge's and its own weight down and the pressure under it and the uplift up, in both cases, with the dead load coefficients;
  its bars along the wall inside those across, top and bottom, the full width of the base;
* the counterforts (interpretation 210): T-beams cantilevered from the base, the stem their flange (Cl. 23.1.2), for the pressure
  on a spacing of the stem over its height; their bars in one layer along the sloping back edge, bent down at the heel's end and
  along the bottom; the shear at the base reduced for the varying depth (Cl. 40.1.1); horizontal two-legged links tying the stem to
  the counterfort for its reaction plus the shear reinforcement, and vertical ties holding the heel for its net load down;
* in the earthquake (interpretation 239): the stem's bands and its bottom take the soil's increment spread evenly over its height and
  the stem's own inertia as dead load, the surcharge's increment as a triangle from the top as imposed load, each case on its own; the
  counterforts the same on a spacing and their own inertia; the heel the earthquake's four cases with its static two.

Worked example: the defaults with counterforts and 6000 mm of earth retained; tests/handcheck/check_counterfort_wall.py reproduces
the results independently.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from app.engineering import is456
from app.engineering import is456_slabs as sl
from app.engineering.rebar import bar_area
from app.engineering.trace import CalcSheet
from app.modules.structural.domain import retaining_wall as rw
from app.modules.structural.domain.footing import PRACTICAL_MIN_SPACING
from app.modules.structural.domain.slab import Bars, spacing_for

if TYPE_CHECKING:
    from app.modules.structural.domain.retaining_wall import Design, Geometry, Layer, Mesh, RetainingWallInput, Stability

_n = rw._n
REF = rw.REF
ALPHA = 1.0 / math.sqrt(6.0)  # the panel's ends beyond the end counterforts, a fraction of the spacing (interpretation 207)
BANDS = 3  # the stem's height in equal bands (interpretation 208)
SHEAR_COEFFICIENT = 0.6  # Table 13: the largest coefficient at an interior support, dead and imposed
CANTILEVER_SPAN = 0.5  # the stem's bottom carried as a cantilever from the base: half a spacing, the 45-degree lines (interpretation 208)
RIB_BARS = (16, 20, 25, 32)  # the counterforts' bars
LINK_BARS = (8, 10, 12)  # the counterforts' ties, two-legged
RIB_MAX = 1000.0  # the thickest counterfort tried
TIE_MAX_SPACING = 300.0  # Cl. 26.5.1.5; and the vertical ties' (interpretation 210)


# ---------------------------------------------------------------------------------------------------------------- the panel

@dataclass(frozen=True)
class Panel:
    """The counterforts of one panel (interpretation 207), mm."""

    n: int  # how many
    s: float  # their spacing, centre to centre
    a: float  # the panel's ends beyond the end ones

    @property
    def positions(self) -> tuple[float, ...]:
        """The counterforts' centres from the panel's end."""
        return tuple(self.a + i * self.s for i in range(self.n))


def panel(inp: RetainingWallInput) -> Panel:
    """The fewest counterforts at the greatest spacing entered or less, L = (n - 1) s + 2 a with a = s / sqrt(6); the spacing in
    10 mm steps down, the ends taking the rest."""
    L, s_max = float(inp.length_mm), float(inp.counterfort_spacing_mm)
    n = max(2, math.ceil(L / s_max - 2.0 * ALPHA + 1.0 - 1e-9))
    s = math.floor(L / (n - 1 + 2.0 * ALPHA) / 10.0 + 1e-9) * 10.0
    return Panel(n, s, (L - (n - 1) * s) / 2.0)


def _sa(p: Panel) -> tuple[float, float]:
    return p.s / 1000.0, p.a / 1000.0


# ---------------------------------------------------------------------------------------------------------------- the stem

def pressure_at(inp: RetainingWallInput, ka: float, z: float, q: float, below: bool = True) -> float:
    """The horizontal service pressure on the stem's back face z mm below its top, kN/m2: the earth's with the surcharge q, and the
    water's below the water table; at a layer's boundary the layer below's (``below``) or the one above's (interpretation 204)."""
    zm, zw = z / 1000.0, rw.water_depth(inp)
    water = rw.WATER * max(zm - zw, 0.0)
    if rw.profiled(inp):
        lys = rw.soils(inp)
        ly = lys[0] if zm <= 1e-12 else next(x for x in reversed(lys) if x.top <= zm + (1e-12 if below else -1e-12))
        pieces = rw._pieces(inp, zw, zm)
        sv = pieces[-1][2] + pieces[-1][3] * (pieces[-1][1] - pieces[-1][0]) if pieces else 0.0
        return math.cos(math.radians(inp.backfill_slope_deg)) * rw.active_at(inp, ly, sv, zm, q) + water
    sv = inp.soil_unit_weight_kn_m3 * min(zm, zw) + rw.submerged(inp) * max(zm - zw, 0.0)
    return ka * math.cos(math.radians(inp.backfill_slope_deg)) * (sv + q) + water


def increments(inp: RetainingWallInput, ka: float, h: float) -> tuple[tuple[int, float, float], ...]:
    """(sign, dP_s, dP_q) of each of the earthquake's cases on the stem h mm high, kN per metre before cos beta (``rw.stem_increments``);
    none without the earthquake (interpretation 239)."""
    if inp.earthquake != "seismic":
        return ()
    return tuple((g, dp, dq) for g, (dp, dq) in zip(rw.QUAKE_SIGNS, rw.stem_increments(inp, ka, h / 1000.0), strict=True))


def quake_pressure(inp: RetainingWallInput, h: float, t: float, z: float, dp: float, dq: float) -> tuple[float, float]:
    """(as dead load, as imposed load) the earthquake's horizontal pressure on the stem z mm below its top in a case with the increments
    dP_s and dP_q, kN/m2 (interpretations 203, 239): the soil's increment spread evenly over the stem's height h and the stem's own inertia
    alpha_h gamma_c t, as dead load; the surcharge's a triangle from 2 dP_q / h at the top to nought at the base, as imposed load; the
    increments times cos beta."""
    cb, hm = math.cos(math.radians(inp.backfill_slope_deg)), h / 1000.0
    return (cb * dp / hm + inp.alpha_h * inp.concrete_unit_weight_kn_m3 * t / 1000.0, cb * 2.0 * dq / hm * max(1.0 - z / h, 0.0))


def pressures(inp: RetainingWallInput, ka: float, incs: tuple[tuple[int, float, float], ...], h: float, t: float, z: float, below: bool = True
              ) -> tuple[tuple[int, float, float], ...]:
    """(case, p_d, p_q) on the stem z mm below its top, kN/m2: the static case (0), the earth's and the water's pressure as p_d and the
    surcharge's as p_q; and each of the earthquake's (+1, -1), with its increments and the stem's inertia (interpretation 239)."""
    pd = pressure_at(inp, ka, z, 0.0, below)
    pq = pressure_at(inp, ka, z, inp.surcharge_kn_m2, below) - pd
    return ((0, pd, pq), *((g, pd + ed, pq + eq) for g, dp, dq in incs for ed, eq in (quake_pressure(inp, h, t, z, dp, dq),)))


def candidates(inp: RetainingWallInput, z1: float, z2: float) -> list[tuple[float, bool]]:
    """Where the pressure between z1 and z2 mm below the stem's top can be greatest: the pressure is linear between the layers'
    boundaries and the water table, so at the band's ends and on each side of each of those within it."""
    zw = rw.water_depth(inp) * 1000.0
    cuts = [ly.top * 1000.0 for ly in rw.soils(inp)[1:]] + ([zw] if math.isfinite(zw) else [])
    return [(z1, True), (z2, False), *((z, side) for z in sorted(cuts) if z1 + 1e-9 < z < z2 - 1e-9 for side in (False, True))]


def band_actions(inp: RetainingWallInput, ka: float, p: Panel, z1: float, z2: float, h: float, t: float
                 ) -> tuple[float, float, float, float, float, float, float, int]:
    """(z, p_d, p_q at the point and in the case that govern the support moment; the greatest total pressure; the factored support moment,
    span moment and shear per metre of height; that case) of a band of the stem from z1 to z2 mm below its top (interpretation 208), the
    static case and the earthquake's (interpretation 239) of a stem h mm high and t thick."""
    gf = inp.load_factor
    s, a = _sa(p)
    incs = increments(inp, ka, h)
    best: tuple[float, float, float, float, int] | None = None
    p_max = m_span = v = 0.0
    for z, below in candidates(inp, z1, z2):
        for case, pd, pq in pressures(inp, ka, incs, h, t, z, below):
            m_sup = gf * max(pd * s * s / 12.0 + pq * s * s / 9.0, (pd + pq) * a * a / 2.0)
            if best is None or m_sup > best[3] + 1e-12:
                best = (z, pd, pq, m_sup, case)
            p_max = max(p_max, pd + pq)
            m_span = max(m_span, gf * (pd * s * s / 16.0 + pq * s * s / 12.0))
            v = max(v, gf * (pd + pq) * max(SHEAR_COEFFICIENT * s, a))
    assert best is not None
    return best[0], best[1], best[2], p_max, best[3], m_span, v, best[4]


@dataclass(frozen=True)
class Band:
    """A band of the stem's height spanning between the counterforts, per metre of height (interpretation 208)."""

    dia: int  # its horizontal bars', both faces
    z1: float  # mm below the stem's top
    z2: float
    z: float  # where the support moment is greatest
    pd: float  # there: the earth's and the water's service pressure, with the soil's increment and the stem's inertia in the earthquake, kN/m2
    pq: float  # and the surcharge's, with its increment
    p_max: float  # the greatest total pressure in the band, for the ties
    m_sup: float  # factored, kN m: over the counterforts, tension on the earth face
    m_span: float  # at mid-span, tension on the front face
    v: float  # factored shear at the counterforts, kN
    d: float
    mu_lim: float
    as_sup: float
    as_span: float
    as_min: float  # on each face: half the least steel
    back: Bars  # on the earth face
    front: Bars
    k: float
    tau: float
    tc: float
    ok_flexure: bool
    ok_spacing: bool
    case: int = 0  # where the support moment is greatest: the static case (0) or the earthquake's (+1, -1)

    @property
    def ok_shear(self) -> bool:
        return self.ok_flexure and self.tau <= self.tc + 1e-12

    @property
    def passes(self) -> bool:
        return self.ok_flexure and self.ok_spacing and self.ok_shear


def _fits(inp: RetainingWallInput, bars: Bars, D: float) -> bool:
    return (bars.spacing >= PRACTICAL_MIN_SPACING - 1e-9 and bars.spacing - bars.dia >= is456.min_clear_bar_spacing_horizontal(bars.dia, inp.max_aggregate_mm) - 1e-9
            and bars.dia <= sl.max_bar_diameter(D) + 1e-9)


def _steel(mu: float, fck: float, fy: float, d: float) -> tuple[float, float]:
    """(M_u,lim kN m, A_s mm2) for a metre of slab: infinite steel above the limiting moment."""
    mu_lim = is456.limiting_moment(fck, fy, 1000.0, d) / 1e6
    if mu > mu_lim:
        return mu_lim, math.inf
    return mu_lim, is456.design_rectangular(mu * 1e6, fck, fy, 1000.0, d, 0).ast_req if mu > 0 else 0.0


def band_trial(inp: RetainingWallInput, geo: Geometry, ka: float, cover: float, p: Panel, i: int, t: float, dia: int) -> Band:
    fck, fy = float(inp.fck), float(inp.fy)
    z1, z2 = geo.h * i / BANDS, geo.h * (i + 1) / BANDS
    z, pd, pq, p_max, m_sup, m_span, v, case = band_actions(inp, ka, p, z1, z2, geo.h, t)
    d = t - cover - dia / 2.0
    mu_lim, as_sup = _steel(m_sup, fck, fy, d)
    _, as_span = _steel(m_span, fck, fy, d)
    as_min = sl.min_steel(1000.0, t, fy) / 2.0
    ok_flexure = math.isfinite(as_sup)
    s_max = sl.max_spacing_main(d)
    back = spacing_for(max(as_sup, as_min), dia, s_max) if ok_flexure else Bars(dia, math.nan, math.nan)
    front = spacing_for(max(as_span, as_min), dia, s_max) if ok_flexure else Bars(dia, math.nan, math.nan)
    ok_spacing = ok_flexure and _fits(inp, back, t) and _fits(inp, front, t)
    k = sl.shear_factor_k(t)
    tau = v * 1e3 / (1000.0 * d)
    tc = k * is456.tau_c(fck, 100.0 * back.area / (1000.0 * d)) if ok_flexure else math.nan
    return Band(dia, z1, z2, z, pd, pq, p_max, m_sup, m_span, v, d, mu_lim, as_sup, as_span, as_min, back, front, k, tau, tc, ok_flexure, ok_spacing,
                case)


@dataclass(frozen=True)
class Vertical:
    """The stem's bottom as a cantilever from the base: its vertical bars on the earth face, per metre (interpretation 208)."""

    av: float  # the height above the base it carries, mm
    dia: int
    d: float
    mu: float
    vu: float
    mu_lim: float
    as_flex: float
    as_min: float
    as_req: float
    bars: Bars
    k: float
    tau: float
    tc: float
    ld: float
    ok_flexure: bool
    ok_spacing: bool

    @property
    def ok_shear(self) -> bool:
        return self.ok_flexure and self.tau <= self.tc + 1e-12

    @property
    def passes(self) -> bool:
        return self.ok_flexure and self.ok_spacing and self.ok_shear


def static_moment(inp: RetainingWallInput, ka: float, z: float, geo: Geometry) -> tuple[float, float]:
    """(moment, shear) of the static pressure on the stem from its top down to z mm, kN m and kN per metre: ``rw.stem_moment`` and
    ``rw.stem_shear`` less the earthquake's part."""
    eq = rw._stem_quake(inp, ka, z, geo)
    return rw.stem_moment(inp, ka, z, geo) - eq[0], rw.stem_shear(inp, ka, z, geo) - eq[1]


def vertical_actions(inp: RetainingWallInput, geo: Geometry, ka: float, p: Panel) -> tuple[float, float, float]:
    """(a_v mm, M_v kN m, V_v kN): the pressure within a_v = min(s/2, h) of the base, factored, its moment and its sum at the base:
    with M(z) and V(z) the moment and the shear of the static pressure from the top down to z, M_v = M(h) - M(h - a_v) - a_v V(h - a_v);
    in the earthquake (interpretation 239) each case's increments and the stem's inertia within a_v added, p_e = cos beta dP_s / h +
    alpha_h gamma_c t uniform and the surcharge's triangle 2 cos beta dP_q u / h^2 at u above the base: p_e a_v^2/2 + 2 cos beta dP_q
    a_v^3 / (3 h^2) and p_e a_v + cos beta dP_q a_v^2 / h^2, the larger of the cases'."""
    gf, h = inp.load_factor, geo.h
    av = min(CANTILEVER_SPAN * p.s, h)
    z1 = h - av
    (m2, v2), (m1, v1) = static_moment(inp, ka, h, geo), static_moment(inp, ka, z1, geo)
    mu, vu = m2 - m1 - av / 1000.0 * v1, v2 - v1
    cb, hm, am = math.cos(math.radians(inp.backfill_slope_deg)), h / 1000.0, av / 1000.0
    me = ve = 0.0
    for _, dp, dq in increments(inp, ka, h):
        pe = quake_pressure(inp, h, geo.tb, h, dp, 0.0)[0]
        me = max(me, pe * am * am / 2.0 + 2.0 * cb * dq * am ** 3 / (3.0 * hm * hm))
        ve = max(ve, pe * am + cb * dq * am * am / (hm * hm))
    return av, gf * (mu + me), gf * (vu + ve)


def vertical_trial(inp: RetainingWallInput, geo: Geometry, ka: float, cover: float, p: Panel, t: float, dia_h: int, dia: int) -> Vertical:
    fck, fy = float(inp.fck), float(inp.fy)
    av, mu, vu = vertical_actions(inp, geo, ka, p)
    d = t - cover - dia_h - dia / 2.0
    mu_lim, as_flex = _steel(mu, fck, fy, d)
    as_min = sl.min_steel(1000.0, t, fy) / 2.0
    as_req = max(as_flex, as_min)
    ok_flexure = math.isfinite(as_flex)
    bars = spacing_for(as_req, dia, sl.max_spacing_main(d)) if ok_flexure else Bars(dia, math.nan, math.nan)
    ok_spacing = ok_flexure and _fits(inp, bars, t)
    k = sl.shear_factor_k(t)
    tau = vu * 1e3 / (1000.0 * d)
    tc = k * is456.tau_c(fck, 100.0 * bars.area / (1000.0 * d)) if ok_flexure else math.nan
    return Vertical(av, dia, d, mu, vu, mu_lim, as_flex, as_min, as_req, bars, k, tau, tc, is456.development_length(dia, fck, fy), ok_flexure, ok_spacing)


@dataclass(frozen=True)
class CfStem:
    """A counterfort wall's stem: uniform, its horizontal bars by band, its vertical bars (interpretation 208)."""

    tb: float  # the thickness, mm
    bands: tuple[Band, ...]  # from the top
    vertical: Vertical
    front: Mesh  # the front face's vertical bars

    @property
    def dia(self) -> int:
        """The largest of the horizontal bars."""
        return max(b.dia for b in self.bands)

    @property
    def passes(self) -> bool:
        return all(b.passes for b in self.bands) and self.vertical.passes

    @property
    def fits(self) -> bool:
        return all(b.ok_flexure and b.ok_spacing for b in self.bands) and self.vertical.ok_flexure and self.vertical.ok_spacing


def _first(trials: list[Any]) -> Any:
    """The first trial that passes, else the first that needs no compression steel and fits, else the first."""
    return next((x for x in trials if x.passes), None) or next((x for x in trials if x.ok_flexure and x.ok_spacing), trials[0])


def stem_trial(inp: RetainingWallInput, geo: Geometry, ka: float, cover: float, p: Panel, t: float, dias: list[int]) -> CfStem:
    """The stem at thickness t: each band's smallest horizontal bar that passes, and the smallest vertical bar inside the bottom band's."""
    geo = rw._with(geo, tt=t, tb=t)  # its inertia in the earthquake (interpretation 239)
    bands = tuple(_first([band_trial(inp, geo, ka, cover, p, i, t, dia) for dia in dias]) for i in range(BANDS))
    v = _first([vertical_trial(inp, geo, ka, cover, p, t, bands[-1].dia, dv) for dv in rw.WALL_BAR_DIAMETERS])
    dh = max(b.dia for b in bands)
    front = rw.mesh(rw.MESH_FRACTION * sl.min_steel(1000.0, t, float(inp.fy)), sl.max_spacing_distribution(t - cover - dh))
    return CfStem(t, bands, v, front)


def select_stem(inp: RetainingWallInput, geo: Geometry, ka: float, cover: float) -> tuple[CfStem | None, CfStem | None]:
    """The least uniform thickness in 50 mm steps from that entered at which every band, with its smallest bar that passes, and the
    vertical bars pass; an entered thickness (the base's equal to the top's) checked as it is, reported where it fits."""
    p = panel(inp)
    dias = [inp.stem_bar_dia_mm] if inp.stem_bar_dia_mm else list(rw.WALL_BAR_DIAMETERS)
    fixed = inp.stem_base_mm is not None
    t = float(inp.stem_top_mm) if fixed else rw.ceil_step(inp.stem_top_mm)
    while t <= rw.MAX_THICKNESS + 1e-9:
        s = stem_trial(inp, geo, ka, cover, p, t, dias)
        if s.passes:
            return s, None
        if fixed:
            return None, s if s.fits else None
        t += rw.STEP
    return None, None


# ---------------------------------------------------------------------------------------------------------------- the heel

@dataclass(frozen=True)
class HeelLoad:
    """The heel's net factored load at a line along the wall, kN/m2, down positive (interpretation 209)."""

    case: str
    x: float  # m from the toe's end
    w: float
    surcharge: bool = False  # with the surcharge's weight on the heel


def heel_cases(st: Stability, B: float) -> list[tuple[Stability, int, Any]]:
    """(the situation, the case's index, its pressure under the base) of every case the heel is designed for: the static two and, in
    the earthquake, the four of its two senses (interpretation 239)."""
    return [(sit, i, case) for sit in st.situations for i, case in enumerate(sit.cases(B))]


def heel_loads(inp: RetainingWallInput, geo: Geometry, st: Stability) -> tuple[HeelLoad, ...]:
    """w(x) = gamma_f (the soil's column over the heel with the slope's wedge, the surcharge in the case with its weight, the vertical
    component of the thrust on the heel's plane spread across the heel, the heel's own weight, less the pressure under it and the
    uplift), at the stem's back face, at the heel's end, where the pressure under the base meets nought between them and, for layers
    parallel to a slope, where a boundary meets the water table or the base's top: w is linear between those (interpretations 209,
    212). In the earthquake's cases the weights times (1 + sign alpha_v) and the thrust by C_a (interpretation 239)."""
    gf, gc, m = inp.load_factor, inp.concrete_unit_weight_kn_m3, 1e-3
    x0, B, Db, h, Lh = (geo.toe + geo.tb) * m, geo.B * m, geo.db * m, geo.h * m, geo.heel * m
    tb_ = math.tan(math.radians(inp.backfill_slope_deg))
    zw = rw.water_depth(inp)
    kinks: list[float] = []
    if rw.profiled(inp):  # the column x - x0 from the stem, its layers parallel to the slope (interpretation 212)
        def column(x: float) -> float:
            s = (x - x0) * tb_
            return rw.column(inp, h + s, zw + s)[0]
        if tb_ > 0:  # where a layer's boundary meets the water table or the base's top: the column's weight bends there
            kinks = [x0 + (t - d) / tb_ for t in (ly.top for ly in rw.soils(inp)[1:]) for d in (h, zw)]
    else:
        def column(x: float) -> float:
            return rw.soil_weight(inp, h) + inp.soil_unit_weight_kn_m3 * tb_ * (x - x0)
    out = []
    for sit, i, case in heel_cases(st, B):
        pv = {ld.key: ld.w for ld in sit.loads if ld.key in ("pv", "pv_q")}
        u0, ku = sit.uplift(B)
        q0, k = case.line()
        xs = {x0, B, *([-q0 / k] if abs(k) > 1e-15 and x0 + 1e-9 < -q0 / k < B - 1e-9 else []),
              *(x for x in kinks if math.isfinite(x) and x0 + 1e-9 < x < B - 1e-9)}
        thrust = (pv.get("pv", 0.0) + (pv.get("pv_q", 0.0) if i == 0 else 0.0)) / Lh
        for x in sorted(xs):
            w = gf * (sit.gv * (column(x) + (inp.surcharge_kn_m2 if i == 0 else 0.0) + gc * Db) + thrust - max(q0 + k * x, 0.0) - (u0 + ku * x))
            out.append(HeelLoad(case.name, x, w, i == 0))
    return tuple(out)


@dataclass(frozen=True)
class Along:
    """The base's bars along the wall at one face, designed by the heel spanning between the counterforts, per metre."""

    name: str  # "top" or "bottom"
    dia: int
    d: float  # inside the bars across
    m: float
    mu_lim: float
    as_flex: float
    as_min: float  # half the least steel
    as_req: float
    bars: Bars
    ld: float
    ok_flexure: bool
    ok_spacing: bool

    @property
    def passes(self) -> bool:
        return self.ok_flexure and self.ok_spacing


def along_trial(inp: RetainingWallInput, geo: Geometry, cover: float, name: str, m: float, across: int, dia: int) -> Along:
    fck, fy = float(inp.fck), float(inp.fy)
    d = geo.db - cover - across - dia / 2.0
    mu_lim, as_flex = _steel(m, fck, fy, d)
    as_min = sl.min_steel(1000.0, geo.db, fy) / 2.0
    as_req = max(as_flex, as_min)
    ok_flexure = math.isfinite(as_flex)
    bars = spacing_for(as_req, dia, sl.max_spacing_main(d)) if ok_flexure else Bars(dia, math.nan, math.nan)
    return Along(name, dia, d, m, mu_lim, as_flex, as_min, as_req, bars, is456.development_length(dia, fck, fy), ok_flexure,
                 ok_flexure and _fits(inp, bars, geo.db))


@dataclass(frozen=True)
class Heel:
    """The heel spanning along the wall between the counterforts (interpretation 209)."""

    loads: tuple[HeelLoad, ...]
    w_down: float  # kN/m2, factored
    w_up: float
    m_top: float  # kN m per metre: tension at the top, over the counterforts under the load down or at mid-span under the load up
    m_bottom: float
    v: float  # kN per metre, at the counterforts
    top: Along
    bottom: Along
    k: float
    tau: float
    tc: float

    @property
    def ok_shear(self) -> bool:
        return self.top.ok_flexure and self.bottom.ok_flexure and self.tau <= self.tc + 1e-12

    @property
    def passes(self) -> bool:
        return self.top.passes and self.bottom.passes and self.ok_shear


def heel_actions(loads: tuple[HeelLoad, ...], p: Panel) -> tuple[float, float, float, float, float]:
    """(w_down, w_up, M_top, M_bottom, V): the coefficients of Table 12 and Table 13 for dead load, the overhangs' a^2/2."""
    s, a = _sa(p)
    w_down, w_up = max(max(x.w for x in loads), 0.0), max(-min(x.w for x in loads), 0.0)
    sup = max(s * s / 12.0, a * a / 2.0)
    return (w_down, w_up, max(w_down * sup, w_up * s * s / 16.0), max(w_down * s * s / 16.0, w_up * sup),
            max(w_down, w_up) * max(SHEAR_COEFFICIENT * s, a))


def select_heel(inp: RetainingWallInput, geo: Geometry, st: Stability, cover: float, p: Panel, top_across: int, bottom_across: int) -> Heel:
    """Each face's bars along the wall: the smallest size that passes (else the first that needs no compression steel and fits, else
    the first); the shear at the counterforts on the face in tension there."""
    fck = float(inp.fck)
    loads = heel_loads(inp, geo, st)
    w_down, w_up, m_top, m_bottom, v = heel_actions(loads, p)
    dias = [inp.base_bar_dia_mm] if inp.base_bar_dia_mm else list(rw.WALL_BAR_DIAMETERS)

    def pick(name: str, m: float, across: int) -> Along:
        trials = [along_trial(inp, geo, cover, name, m, across, dia) for dia in dias]
        return next((x for x in trials if x.passes), None) or next((x for x in trials if x.ok_flexure), trials[0])

    top, bottom = pick("top", m_top, top_across), pick("bottom", m_bottom, bottom_across)
    at_support = top if w_down >= w_up else bottom
    k = sl.shear_factor_k(geo.db)
    tau = v * 1e3 / (1000.0 * at_support.d)
    tc = k * is456.tau_c(fck, 100.0 * at_support.bars.area / (1000.0 * at_support.d)) if at_support.ok_flexure else math.nan
    return Heel(loads, w_down, w_up, m_top, m_bottom, v, top, bottom, k, tau, tc)


# ---------------------------------------------------------------------------------------------------------------- the counterforts

@dataclass(frozen=True)
class Tie:
    """Two-legged ties for an area per metre (interpretation 210)."""

    req: float  # mm2 per metre
    dia: int
    spacing: float
    s_max: float

    @property
    def area(self) -> float:
        return 2.0 * bar_area(self.dia) * 1000.0 / self.spacing if self.spacing > 0 else 0.0

    @property
    def passes(self) -> bool:
        return self.spacing >= PRACTICAL_MIN_SPACING - 1e-9 and self.area >= self.req - 1e-6


def tie_spacing(req: float, dia: int, s_max: float) -> float:
    """The spacing of two-legged ties of one size, in 10 mm steps down, for the area and within the maximum."""
    s_cap = math.floor(s_max / 10.0 + 1e-9) * 10.0
    return min(math.floor(2.0 * bar_area(dia) * 1000.0 / req / 10.0 + 1e-9) * 10.0, s_cap) if req > 0 else s_cap


@dataclass(frozen=True)
class Rib:
    """A counterfort: a T-beam cantilevered from the base, the stem its flange (interpretation 210)."""

    bw: float
    mu: float  # factored at the base, kN m
    vu: float  # kN
    theta: float  # the back edge from the vertical, radians
    D: float  # the depth normal to the back edge at the base, mm
    d: float
    bf: float  # the flange's effective width
    mu_lim: float
    doubly: bool
    as_flex: float
    as_min: float
    as_max: float
    as_req: float
    dia: int
    count: int
    clear: float  # the bars' clear spacing in their one layer
    clear_min: float
    link: int  # the horizontal ties' diameter, two-legged
    vu_net: float  # V_u - (M_u / d) tan theta, not less than nought
    tau: float
    tc: float
    tc_max: float
    asv_need: float  # mm2 per metre of height: the shear reinforcement the shear needs, nought where the concrete suffices
    asv_min: float  # the least (Cl. 26.5.1.6)
    ld: float
    ties: tuple[Tie, ...]  # the horizontal ties by band, from the top
    m_e: float = 0.0  # its own inertia in the earthquake, at its base, service: kN m (interpretation 239)
    v_e: float = 0.0  # kN

    @property
    def as_prov(self) -> float:
        return self.count * bar_area(self.dia)

    @property
    def asv_shear(self) -> float:
        return max(self.asv_need, self.asv_min)

    @property
    def ok_flexure(self) -> bool:
        return not self.doubly and math.isfinite(self.as_req)

    @property
    def ok_fit(self) -> bool:
        return self.ok_flexure and self.clear >= self.clear_min - 1e-9 and self.as_prov <= self.as_max + 1e-9

    @property
    def ok_shear(self) -> bool:
        return self.ok_flexure and self.tau <= self.tc_max + 1e-12

    @property
    def passes(self) -> bool:
        return self.ok_fit and self.ok_shear and all(t.passes for t in self.ties)


def net_shear(vu: float, mu: float, d: float, theta: float) -> float:
    """Cl. 40.1.1: the shear on a section whose depth increases with the moment, less the share the inclined compression carries,
    V_u - (M_u / d) tan theta, not less than nought; kN, from kN m and d in mm."""
    return max(vu - mu / (d / 1000.0) * math.tan(theta), 0.0)


def rib_inertia(inp: RetainingWallInput, geo: Geometry, bw: float) -> tuple[float, float]:
    """(moment, shear) at a counterfort's base from its own inertia in the earthquake, service, kN m and kN (interpretation 239): alpha_h
    gamma_c b_w times its triangle heel x h / 2, horizontal at its centroid h/3 above the base; nought without the earthquake."""
    if inp.earthquake != "seismic":
        return 0.0, 0.0
    f = inp.alpha_h * inp.concrete_unit_weight_kn_m3 * bw / 1000.0 * geo.heel / 1000.0 * geo.h / 1000.0 / 2.0
    return f * geo.h / 3000.0, f


def rib_trial(inp: RetainingWallInput, geo: Geometry, ka: float, cover: float, p: Panel, stem: CfStem, bw: float, link: int) -> Rib:
    """The counterfort bw thick with two-legged ties of one size: the smallest bar whose count for the steel fits in one layer (the
    largest otherwise), its shear and its ties."""
    fck, fy, gf = float(inp.fck), float(inp.fy), inp.load_factor
    fys = is456.shear_fy(fy)
    t, Lh, h = stem.tb, geo.heel, geo.h
    s_m = p.s / 1000.0
    m_e, v_e = rib_inertia(inp, geo, bw)
    mu = gf * (s_m * rw.stem_moment(inp, ka, h, geo) + m_e)
    vu = gf * (s_m * rw.stem_shear(inp, ka, h, geo) + v_e)
    theta = math.atan2(Lh, h)
    D = (t + Lh) * math.cos(theta)
    bf = is456.effective_flange_width("T", h, bw, t, p.s, False)
    chosen: tuple[Any, ...] | None = None
    for dia in RIB_BARS:
        d = D - cover - link - dia / 2.0
        fl = is456.design_flanged(mu * 1e6, fck, fy, bf, bw, t, d, cover + link + dia / 2.0)
        as_min = 0.85 * bw * d / fy
        as_req = max(fl.ast_req, as_min)
        count = max(2, math.ceil(as_req / bar_area(dia) - 1e-9)) if math.isfinite(as_req) else 2
        clear = (bw - 2.0 * cover - 2.0 * link - count * dia) / (count - 1)
        clear_min = is456.min_clear_bar_spacing_horizontal(dia, inp.max_aggregate_mm)
        chosen = (dia, d, fl, as_min, as_req, count, clear, clear_min)
        if fl.doubly or clear >= clear_min - 1e-9:
            break
    assert chosen is not None
    dia, d, fl, as_min, as_req, count, clear, clear_min = chosen
    as_prov = count * bar_area(dia)
    vu_net = net_shear(vu, mu, d, theta)
    tau = vu_net * 1e3 / (bw * d)
    tc = is456.tau_c(fck, 100.0 * as_prov / (bw * d))
    asv_need = max(vu_net * 1e3 - tc * bw * d, 0.0) / (0.87 * fys * d) * 1000.0
    asv_min = 0.4 * bw / (0.87 * fys) * 1000.0
    ties = []
    for b in stem.bands:  # the stem's reaction on the counterfort, plus the shear reinforcement; the depth at the band's bottom
        req = gf * b.p_max * s_m * 1e3 / (0.87 * fy) + max(asv_need, asv_min)
        d_band = (t + Lh * b.z2 / h) * math.cos(theta) - cover - link - dia / 2.0
        s_max = min(0.75 * d_band, TIE_MAX_SPACING)
        ties.append(Tie(req, link, tie_spacing(req, link, s_max), s_max))
    return Rib(bw, mu, vu, theta, D, d, bf, fl.mu_lim / 1e6, fl.doubly, fl.ast_req, as_min, 0.04 * bw * D, as_req, dia, count, clear, clear_min,
               link, vu_net, tau, tc, is456.tau_c_max(fck), asv_need, asv_min, is456.development_length(dia, fck, fy), tuple(ties), m_e, v_e)


def rib_at(inp: RetainingWallInput, geo: Geometry, ka: float, cover: float, p: Panel, stem: CfStem, bw: float) -> Rib:
    """The counterfort bw thick with the smallest ties whose spacing is practical in every band (the largest otherwise)."""
    trials = [rib_trial(inp, geo, ka, cover, p, stem, bw, link) for link in LINK_BARS]
    return next((r for r in trials if all(t.passes for t in r.ties)), trials[-1])


def select_rib(inp: RetainingWallInput, geo: Geometry, ka: float, cover: float, p: Panel, stem: CfStem) -> tuple[Rib | None, Rib]:
    """The least thickness in 50 mm steps from that entered at which the counterfort passes; with the thickest's, to report, where none
    does."""
    bw = float(inp.counterfort_thickness_mm)
    last = rib_at(inp, geo, ka, cover, p, stem, bw)
    while True:
        if last.passes:
            return last, last
        if bw + rw.STEP > RIB_MAX + 1e-9:
            return None, last
        bw += rw.STEP
        last = rib_at(inp, geo, ka, cover, p, stem, bw)


def vertical_ties(inp: RetainingWallInput, heel: Heel, rib: Rib, p: Panel) -> Tie:
    """The ties holding the heel to the counterfort, per metre of heel: its greatest net load down over a spacing, not less than the
    least shear reinforcement; the smallest size at a practical spacing up to 300 mm (interpretation 210)."""
    fy = float(inp.fy)
    req = max(heel.w_down * p.s / 1000.0 * 1e3 / (0.87 * fy), rib.asv_min)
    trials = [Tie(req, dia, tie_spacing(req, dia, TIE_MAX_SPACING), TIE_MAX_SPACING) for dia in LINK_BARS]
    return next((x for x in trials if x.passes), trials[-1])


# ---------------------------------------------------------------------------------------------------------------- the wall

@dataclass(frozen=True)
class Parts:
    """What a counterfort wall adds to the cantilever wall's design (``Design.cf``)."""

    panel: Panel
    heel: Heel
    rib: Rib
    vties: Tie
    anchor_rib: tuple[float, float, float, float]  # the counterfort's bars into the base: need, down, leg, the leg that fits
    end_stem: tuple[float, float]  # the stem's earth-face bars beyond the end counterforts: need, room
    end_heel: tuple[float, float]  # the heel's bars along the wall


def ends(inp: RetainingWallInput, stem: CfStem, heel: Heel, rib: Rib, p: Panel, cover: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """The bars over the end counterforts run on to the panel's end: L_d A_s / A_s,prov needed beyond the counterfort's face, against
    a - b_w/2 - c straight (interpretation 207); for the stem the worst band's, for the heel the worse face's."""
    fck, fy = float(inp.fck), float(inp.fy)
    room = p.a - rib.bw / 2.0 - cover
    lds = [is456.development_length(b.dia, fck, fy) for b in stem.bands]
    need_s = max(ld * min(b.as_sup / b.back.area, 1.0) if b.ok_flexure else ld for b, ld in zip(stem.bands, lds, strict=True))
    need_h = max(f.ld * min(f.as_flex / f.bars.area, 1.0) if f.ok_flexure else f.ld for f in (heel.top, heel.bottom))
    return (need_s, room), (need_h, room)


def complete(inp: RetainingWallInput, ka: float, cover: float, geo: Geometry, stem_ok: CfStem | None, stem: CfStem, df_min: float
             ) -> tuple[Design, bool] | None:
    """The counterfort wall of this geometry, its stem set: the counterforts, then with their concrete the key's depth, the stability,
    the toe's and the top bars across the base, the heel, the ties and the bars' development; with whether its members all pass. None
    where the bars across the base need compression steel or do not fit."""
    p = panel(inp)
    rib_ok, rib = select_rib(inp, geo, ka, cover, p, stem)
    geo = rw._with(geo, cf_t=rib.bw)
    if inp.sliding_resistance == "key":
        geo = rw._with(geo, key=rw.key_depth(inp, geo, ka))
    st = rw.stability(inp, geo, ka)
    act = rw.heel_toe(inp, geo, st)
    toe_only = replace(act, heel_hog=0.0, heel_sag=0.0, heel_v=0.0)  # the heel spans between the counterforts (interpretation 209)
    top_ok, top_report = rw.select_layer(inp, geo, st, toe_only, cover, "top")
    bot_ok, bot_report = rw.select_layer(inp, geo, st, toe_only, cover, "bottom")
    top, bottom = top_ok or top_report, bot_ok or bot_report
    if top is None or bottom is None:
        return None
    heel = select_heel(inp, geo, st, cover, p, top.dia, bottom.dia)
    v = stem.vertical
    anchor = rw.l_anchorage(inp, geo.db, cover, v.dia, v.ld, v.as_flex, v.bars.area, geo.toe + geo.tb)
    anchor_rib = rw.l_anchorage(inp, geo.db, cover, rib.dia, rib.ld, rib.as_flex, rib.as_prov, geo.B)
    end_stem, end_heel = ends(inp, stem, heel, rib, p, cover)
    vties = vertical_ties(inp, heel, rib, p)
    key = rw.select_key(inp, geo, cover, top.dia) if geo.key > 0 else None
    structural = (stem_ok is not None and top_ok is not None and bot_ok is not None and heel.passes and rib_ok is not None and vties.passes
                  and anchor[0] <= anchor[1] + anchor[2] + 1e-9 and anchor_rib[0] <= anchor_rib[1] + anchor_rib[2] + 1e-9
                  and end_stem[0] <= end_stem[1] + 1e-9 and end_heel[0] <= end_heel[1] + 1e-9 and (key is None or key.passes))
    parts = Parts(p, heel, rib, vties, anchor_rib, end_stem, end_heel)
    dz = rw.Design(geo, df_min, st, stem, act, top, bottom, anchor, key, structural and rw.stable(inp, st, geo.B / 1000.0), cf=parts)  # type: ignore[arg-type]
    return dz, structural


def dimension_steps(sheet: CalcSheet, inp: RetainingWallInput, dz: Design) -> None:
    """The stem's thickness and the counterforts' layout and thickness, in the dimensions."""
    geo, p, rib = dz.geo, dz.cf.panel, dz.cf.rib
    fixed = inp.stem_base_mm is not None
    sheet.step("Input" if fixed else "Selected", "Stem thickness, uniform" + ("" if fixed else ": the least in 50 mm steps from that entered at which "
               "it spans between the counterforts, then the smallest bar (interpretation 208)"), "t", "", geo.tb, "mm", 0)
    sheet.step("Interpretation 207", "Counterforts in the panel: the fewest at the greatest spacing entered or less, the panel's ends a = s/sqrt(6) "
               "beyond the end ones", "n = ceil(L / s_max - 2/sqrt(6) + 1), at least 2",
               f"L = {_n(inp.length_mm, 0)}, s_max = {_n(inp.counterfort_spacing_mm, 0)}", p.n, "", 0)
    sheet.step("Interpretation 207", "Their spacing, centre to centre, in 10 mm steps down, and the panel's ends beyond the end ones",
               "s = L / (n - 1 + 2/sqrt(6)), a = (L - (n - 1) s) / 2", "", f"{_n(p.s, 0)}, {_n(p.a, 0)}", "mm")
    entered = float(inp.counterfort_thickness_mm)
    sheet.step("Selected", "Counterfort thickness: the least in 50 mm steps from that entered at which its bars fit in one layer, its shear "
               "passes and its ties are practical (interpretation 210)", "b_w", f"from {_n(entered, 0)}", rib.bw, "mm", 0)


# ---------------------------------------------------------------------------------------------------------------- the report

def finish(sheet: CalcSheet, inp: RetainingWallInput, dz: Design, ka: float, cover: float, n: int, worst_q: Any) -> dict[str, Any]:
    """The stem, the heel and the toe, the counterforts, their ties, the bars' development and the key of a counterfort wall, then the
    flags and the outputs (interpretations 207 to 210)."""
    from app.modules.structural.domain import retaining_wall_detailing as det

    geo, st, stem, act, top, bottom, key, cf = dz.geo, dz.st, dz.stem, dz.act, dz.top, dz.bottom, dz.key, dz.cf
    p, heel, rib, vt = cf.panel, cf.heel, cf.rib, cf.vties
    v = stem.vertical
    fy, gf, q = float(inp.fy), inp.load_factor, inp.surcharge_kn_m2
    s_m, a_m = _sa(p)
    B_m = geo.B / 1000.0
    pct = "0.15" if fy <= 250 else "0.12"
    wet = inp.water == "water_table"

    # ------------------------------------------------------------------ the stem
    sheet.section(f"{n}. Stem between the counterforts")
    n += 1
    sheet.step(f"{REF}, Cl. 40.2.1.1", "Factor for solid slabs on tau_c, by the stem's thickness", "k", f"t = {_n(stem.tb, 0)}", stem.bands[0].k, "", 2)
    incs = increments(inp, ka, geo.h)
    for g, dp, dq in incs:
        sit = next(x for x in st.quakes if x.sign == g)
        sheet.step(rw.QUAKE, f"Stem {sit.name}: the dynamic increments on its height, the soil's dP_s spread evenly over h with the stem's "
                   "inertia, as dead load, and the surcharge's dP_q as a triangle from the top, as imposed load (interpretations 203, 239)",
                   "dP_s, dP_q; p_e = cos beta dP_s / h + alpha_h gamma_c t", f"h = {_n(geo.h, 0)}, t = {_n(stem.tb, 0)}",
                   f"{_n(dp, 2)}, {_n(dq, 2)} kN; {_n(quake_pressure(inp, geo.h, stem.tb, geo.h, dp, 0.0)[0], 2)}", "kN/m2")
    for i, b in enumerate(stem.bands, start=1):
        how = ""
        if incs:
            how = (f", in the earthquake, (1 {'+' if b.case > 0 else '-'} alpha_v): p_d with p_e, p_q with the surcharge's increment "
                   f"2 cos beta dP_q (1 - z/h) / h (interpretation 239)" if b.case else ", the static case governing")
        sheet.step(rw.RANKINE if not b.case else rw.QUAKE, f"Band {i}, {_n(b.z1, 0)} to {_n(b.z2, 0)} mm below the top: the pressure where its "
                   f"moment is greatest, at {_n(b.z, 0)} mm, the earth's" + (" and the water's" if wet else "") + " p_d and the surcharge's p_q "
                   f"(interpretation 208){how}", "p_d, p_q", "", f"{_n(b.pd, 2)}, {_n(b.pq, 2)}", "kN/m2")
        sheet.step("Geometry", f"Band {i}: effective depth of its horizontal bars T{b.dia}, outermost on both faces", "d = t - c - phi/2",
                   f"{_n(stem.tb, 0)} - {_n(cover, 0)} - {b.dia}/2", b.d, "mm", 1)
        sheet.step(f"{REF}, Cl. 22.5.1, Table 12", f"Band {i}: factored moment over the counterforts, an interior support or the end's overhang, "
                   "tension on the earth face", "M_s = gamma_f max(p_d s^2/12 + p_q s^2/9, (p_d + p_q) a^2/2)", f"s = {_n(s_m, 3)}, a = {_n(a_m, 3)}",
                   b.m_sup, "kN m", 2)
        sheet.step(f"{REF}, Cl. 22.5.1, Table 12", f"Band {i}: factored moment at mid-span, tension on the front face",
                   "M_m = gamma_f (p_d s^2/16 + p_q s^2/12)", "", b.m_span, "kN m", 2)
        sheet.step(f"{REF}, Cl. 22.5.1, Table 13", f"Band {i}: factored shear at the counterforts", "V = gamma_f (p_d + p_q) max(0.6 s, a)", "",
                   b.v, "kN", 2)
        sheet.check(f"mulim_band{i}", f"{REF}, Annex G-1.1(c)", f"Band {i}: no compression steel needed", "M_s", b.m_sup, "<=", "M_u,lim", b.mu_lim,
                    "kN m", 2)
        sheet.step(f"{REF}, Annex G-1.1(b), Cl. 26.5.2.1", f"Band {i}: steel for the moments, on each face not less than half of {pct} percent of "
                   "the section (interpretation 208)", "A_s,s; A_s,m", f"A_s,min / 2 = {_n(b.as_min, 0)}",
                   f"{_n(max(b.as_sup, b.as_min), 0)}, {_n(max(b.as_span, b.as_min), 0)}", "mm2")
        sheet.step("Selected", f"Band {i}: T{b.dia} at {b.back.spacing:.0f} on the earth face and at {b.front.spacing:.0f} on the front face, the "
                   "smallest bar that passes",
                   "A_s,prov", "", f"{_n(b.back.area, 0)}, {_n(b.front.area, 0)}", "mm2")
        sheet.check(f"as_back{i}", f"{REF}, Cl. 26.5.2.1", f"Band {i}: steel on the earth face", "A_s,s", max(b.as_sup, b.as_min), "<=", "A_s,prov",
                    b.back.area, "mm2", 0)
        sheet.check(f"as_front{i}", f"{REF}, Cl. 26.5.2.1", f"Band {i}: steel on the front face", "A_s,m", max(b.as_span, b.as_min), "<=", "A_s,prov",
                    b.front.area, "mm2", 0)
        sheet.check(f"shear_band{i}", f"{REF}, Cl. 40.2.1.1, Table 19", f"Band {i}: shear at the counterforts, the slab without shear reinforcement",
                    "tau_v = V / (b d)", b.tau, "<=", "k tau_c", b.tc, "N/mm2", 3)
    worst = max(((bars.spacing, sl.max_spacing_main(b.d)) for b in stem.bands for bars in (b.back, b.front)), key=lambda x: x[0] / x[1])
    sheet.check("spacing_stem", f"{REF}, Cl. 26.3.3(b)", "Stem: spacing of the horizontal bars, the widest against its limit", "s", worst[0], "<=",
                "s_max", worst[1], "mm", 0)
    sheet.check("bar_size_stem", f"{REF}, Cl. 26.5.2.2", "Stem: bar diameter not more than one-eighth of its thickness", "phi", max(stem.dia, v.dia), "<=",
                "t / 8", sl.max_bar_diameter(stem.tb), "mm", 1)
    sheet.step(f"{REF}, Cl. 24.5", "Height of the stem above the base that it carries as a cantilever from the base: within the 45-degree lines "
               "from the counterforts' feet (interpretation 208)", "a_v = min(s/2, h)", f"min({_n(CANTILEVER_SPAN * p.s, 0)}, {_n(geo.h, 0)})", v.av,
               "mm", 0)
    eq_v = (" + p_e a_v^2/2 + 2 cos beta dP_q a_v^3 / (3 h^2)", " + p_e a_v + cos beta dP_q a_v^2 / h^2") if incs else ("", "")
    sheet.step(f"{REF}, Table 18", "Factored moment at the stem's base: the pressure within a_v of the base, M(z) and V(z) being the moment and the "
               "shear of the pressure from the top down to z" + (", with each case's increments and the stem's inertia within a_v, the larger "
               "(interpretation 239)" if incs else ""), f"M_v = gamma_f (M(h) - M(h - a_v) - a_v V(h - a_v){eq_v[0]})", "", v.mu, "kN m", 2)
    sheet.step(f"{REF}, Table 18", "Factored shear at the stem's base", f"V_v = gamma_f (V(h) - V(h - a_v){eq_v[1]})", "", v.vu, "kN", 2)
    sheet.step("Geometry", f"Effective depth of the vertical bars T{v.dia} on the earth face, inside the horizontal ones", "d_v = t - c - phi_h - phi_v/2",
               f"{_n(stem.tb, 0)} - {_n(cover, 0)} - {stem.bands[-1].dia} - {v.dia}/2", v.d, "mm", 1)
    sheet.check("mulim_vertical", f"{REF}, Annex G-1.1(c)", "Stem's base: no compression steel needed", "M_v", v.mu, "<=", "M_u,lim", v.mu_lim, "kN m", 2)
    sheet.step(f"{REF}, Annex G-1.1(b), Cl. 26.5.2.1", f"Stem's base: steel for the moment, and not less than half of {pct} percent of the section",
               "A_s,req", f"A_s = {_n(v.as_flex, 0)}, A_s,min / 2 = {_n(v.as_min, 0)}", v.as_req, "mm2", 0)
    sheet.step("Selected", f"Stem, earth face: vertical bars T{v.dia} at {v.bars.spacing:.0f}, the full height", "A_s,prov", "", v.bars.area, "mm2", 0)
    sheet.check("as_vertical", f"{REF}, Cl. 26.5.2.1", "Stem's base: steel provided", "A_s,req", v.as_req, "<=", "A_s,prov", v.bars.area, "mm2", 0)
    sheet.check("spacing_vertical", f"{REF}, Cl. 26.3.3(b)", "Stem: spacing of the vertical bars on the earth face", "s", v.bars.spacing, "<=", "s_max",
                sl.max_spacing_main(v.d), "mm", 0)
    sheet.check("shear_vertical", f"{REF}, Cl. 40.2.1.1, Table 19", "Stem's base: shear, the slab without shear reinforcement", "tau_v = V_v / (b d_v)",
                v.tau, "<=", "k tau_c", v.tc, "N/mm2", 3)
    sheet.step("Interpretation 170", f"Stem, front face: vertical bars, half the least steel, T{stem.front.bars.dia} at {stem.front.bars.spacing:.0f}",
               "A_s,front", "", stem.front.bars.area, "mm2", 0)

    # ------------------------------------------------------------------ the heel and the toe
    sheet.section(f"{n}. Heel and toe")
    n += 1
    up = " and the uplift" if st.u > 0 else ""
    for ld in heel.loads:
        eq_h = ld.case.startswith("in the earthquake")
        sheet.step(f"{REF}, Table 18", f"Heel, {ld.case}: net factored load {_n(ld.x * 1000, 0)} mm from the toe's end, the soil"
                   + (" and the surcharge" if q and ld.surcharge else "") + (" and the thrust's vertical component" if geo.beta else "")
                   + f" and the heel's weight down, the pressure under it{up} up (interpretation 209" + (", the weights times (1 +/- alpha_v), "
                   "interpretation 239)" if eq_h else ")"), "w = gamma_f (sum w - q_b - u)", "", ld.w, "kN/m2", 2)
    sheet.step("Statics", "Heel: the greatest net load down and up", "w_down, w_up", "", f"{_n(heel.w_down, 2)}, {_n(heel.w_up, 2)}", "kN/m2")
    sheet.step(f"{REF}, Cl. 22.5.1, Table 12", "Heel spanning between the counterforts: factored moment with tension at the top, over the counterforts "
               "under the load down or at mid-span under the load up (interpretation 209)", "M_top = max(w_down max(s^2/12, a^2/2), w_up s^2/16)", "",
               heel.m_top, "kN m", 2)
    sheet.step(f"{REF}, Cl. 22.5.1, Table 12", "Heel: factored moment with tension at the bottom", "M_bot = max(w_down s^2/16, w_up max(s^2/12, a^2/2))",
               "", heel.m_bottom, "kN m", 2)
    for lay, across in ((heel.top, top), (heel.bottom, bottom)):
        f = lay.name
        sheet.step("Geometry", f"Effective depth of the {f} bars along the wall T{lay.dia}, inside the bars across", "d = D_b - c - phi_across - phi/2",
                   f"{_n(geo.db, 0)} - {_n(cover, 0)} - {across.dia} - {lay.dia}/2", lay.d, "mm", 1)
        sheet.check(f"mulim_heel_{f}", f"{REF}, Annex G-1.1(c)", f"Heel, {f} bars: no compression steel needed", f"M_{'top' if f == 'top' else 'bot'}",
                    lay.m, "<=", "M_u,lim", lay.mu_lim, "kN m", 2)
        sheet.step(f"{REF}, Annex G-1.1(b), Cl. 26.5.2.1", f"Heel, {f} bars: steel for the moment, and not less than half of {pct} percent of the "
                   "base's section", "A_s,req", f"A_s = {_n(lay.as_flex, 0)}, A_s,min / 2 = {_n(lay.as_min, 0)}", lay.as_req, "mm2", 0)
        sheet.step("Selected", f"Base, {f}: bars along the wall T{lay.dia} at {lay.bars.spacing:.0f}, the full width of the base", "A_s,prov", "",
                   lay.bars.area, "mm2", 0)
        sheet.check(f"as_heel_{f}", f"{REF}, Cl. 26.5.2.1", f"Heel, {f} bars: steel provided", "A_s,req", lay.as_req, "<=", "A_s,prov", lay.bars.area,
                    "mm2", 0)
    worst = max(((x.bars.spacing, sl.max_spacing_main(x.d)) for x in (heel.top, heel.bottom)), key=lambda x: x[0] / x[1])
    sheet.check("spacing_heel", f"{REF}, Cl. 26.3.3(b)", "Heel: spacing of the bars along the wall", "s", worst[0], "<=", "s_max", worst[1], "mm", 0)
    sheet.step(f"{REF}, Cl. 22.5.1, Table 13", "Heel: factored shear at the counterforts", "V = max(w_down, w_up) max(0.6 s, a)", "", heel.v, "kN", 2)
    sheet.step(f"{REF}, Cl. 40.2.1.1", "Factor for solid slabs on tau_c, by the base's thickness", "k", f"D_b = {_n(geo.db, 0)}", heel.k, "", 2)
    sheet.check("shear_heel", f"{REF}, Cl. 40.2.1.1, Table 19", "Heel: shear at the counterforts, on the bars in tension there", "tau_v", heel.tau, "<=",
                "k tau_c", heel.tc, "N/mm2", 3)
    for i, (_, _, c) in enumerate(heel_cases(st, B_m)):
        sheet.step(f"{REF}, Table 18", f"Toe, {c.name}: factored moment at the stem's front face, the pressure{up} up, the toe's weight down, the soil "
                   "over it left out" + (" (interpretation 203)" if i >= 2 else ""), "M_u,toe", "", act.toe_by_case[i], "kN m", 2)
    for lay, what in ((bottom, "toe"), (top, "top")):
        face = lay.name
        sheet.step("Geometry", f"Effective depth of the {face} bars across the base, T{lay.dia}, outermost", "d = D_b - c - phi/2",
                   f"{_n(geo.db, 0)} - {_n(cover, 0)} - {lay.dia}/2", lay.d, "mm", 1)
        sheet.check(f"mulim_{what}", f"{REF}, Annex G-1.1(c)", f"{face.capitalize()} bars across: no compression steel needed", "M_u", lay.m, "<=",
                    "M_u,lim", lay.mu_lim, "kN m", 2)
        sheet.step(f"{REF}, Annex G-1.1(b), Cl. 26.5.2.1", f"{face.capitalize()} bars across: steel for the "
                   + ("toe's moment" if face == "bottom" else "toe's moment the other way, if any") + f", and not less than {pct} percent of the "
                   "base's section", "A_s,req", f"A_s = {_n(lay.as_flex, 0)}, A_s,min = {_n(lay.as_min, 0)}", lay.as_req, "mm2", 0)
        sheet.step("Selected", f"{face.capitalize()} bars across the base: T{lay.dia} at {lay.bars.spacing:.0f}, bent at both ends", "A_s,prov", "",
                   lay.bars.area, "mm2", 0)
        sheet.check(f"as_{face}", f"{REF}, Cl. 26.5.2.1", f"{face.capitalize()} bars across: steel provided", "A_s,req", lay.as_req, "<=", "A_s,prov",
                    lay.bars.area, "mm2", 0)
    if act.toe_hog > 0:
        sheet.flag("warning", f"The toe bends downward in one case ({act.toe_hog:.1f} kN m): the top bars carry it.", f"{REF}, Cl. 34.2.3.1")
    worst = max(((x.bars.spacing, sl.max_spacing_main(x.d)) for x in (top, bottom)), key=lambda x: x[0] / x[1])
    sheet.check("spacing_base", f"{REF}, Cl. 26.3.3(b)", "Base: spacing of the bars across", "s", worst[0], "<=", "s_max", worst[1], "mm", 0)
    sheet.check("bar_size_base", f"{REF}, Cl. 26.5.2.2", "Base: bar diameter not more than one-eighth of its thickness", "phi",
                max(top.dia, bottom.dia, heel.top.dia, heel.bottom.dia), "<=", "D_b / 8", sl.max_bar_diameter(geo.db), "mm", 1)
    sheet.step(f"{REF}, Cl. 34.2.4.1(a)", "Toe: factored one-way shear at d from the stem's front face", "V_u,toe",
               f"section at {_n(max(geo.toe - bottom.d, 0.0), 0)} from the toe's end", bottom.v, "kN", 2)
    sheet.check("shear_toe", f"{REF}, Cl. 34.2.4.1(a), Table 19", "Toe: one-way shear at d from the stem", "tau_v", bottom.tau, "<=", "tau_c", bottom.tc,
                "N/mm2", 3)

    # ------------------------------------------------------------------ the counterforts
    sheet.section(f"{n}. Counterforts")
    n += 1
    mh, vh = rw.stem_moment(inp, ka, geo.h, geo), rw.stem_shear(inp, ka, geo.h, geo)
    if incs:
        sheet.step(rw.QUAKE, "Counterfort's own inertia in the earthquake, horizontal at its centroid h/3 above the base, and its moment there "
                   "(interpretation 239)", "F_e = alpha_h gamma_c b_w heel h / 2; M_e = F_e h / 3",
                   f"{_n(inp.alpha_h, 3)} x {_n(inp.concrete_unit_weight_kn_m3, 1)} x {_n(rib.bw / 1000, 3)} x {_n(geo.heel / 1000, 3)} x "
                   f"{_n(geo.h / 1000, 3)} / 2", f"{_n(rib.v_e, 2)} kN; {_n(rib.m_e, 2)}", "kN m")
    sheet.step(f"{REF}, Table 18", "Factored moment at the counterfort's base: the pressure on a spacing of the stem over its whole height "
               "(interpretation 210" + (", the earthquake's the larger case's, and its own inertia, interpretation 239)" if incs else ")"),
               "M_u = gamma_f (s M(h) + M_e)" if incs else "M_u = gamma_f s M(h)",
               f"{_n(gf, 2)} x ({_n(s_m, 3)} x {_n(mh, 2)} + {_n(rib.m_e, 2)})" if incs else f"{_n(gf, 2)} x {_n(s_m, 3)} x {_n(mh, 2)}", rib.mu, "kN m", 2)
    sheet.step(f"{REF}, Table 18", "Factored shear at its base", "V_u = gamma_f (s V(h) + F_e)" if incs else "V_u = gamma_f s V(h)",
               f"{_n(gf, 2)} x ({_n(s_m, 3)} x {_n(vh, 2)} + {_n(rib.v_e, 2)})" if incs else f"{_n(gf, 2)} x {_n(s_m, 3)} x {_n(vh, 2)}", rib.vu, "kN", 2)
    sheet.step("Geometry", "Slope of its back edge from the vertical", "theta = atan(heel / h)", f"atan({_n(geo.heel, 0)} / {_n(geo.h, 0)})",
               math.degrees(rib.theta), "deg", 2)
    sheet.step("Geometry", f"Its depth at the base normal to the back edge, and the effective depth to {rib.count}-T{rib.dia} inside T{rib.link} ties",
               "D = (t + heel) cos theta, d = D - c - phi_t - phi/2", "", f"{_n(rib.D, 0)}, {_n(rib.d, 0)}", "mm")
    sheet.step(f"{REF}, Cl. 23.1.2(a)", "Effective width of the stem as its flange, l_0 the height, not more than a spacing", "b_f = min(h/6 + b_w + 6 t, s)",
               f"min({_n(geo.h, 0)}/6 + {_n(rib.bw, 0)} + 6 x {_n(stem.tb, 0)}, {_n(p.s, 0)})", rib.bf, "mm", 0)
    sheet.check("mulim_counterfort", f"{REF}, Annex G-2.2", "Counterfort: no compression steel needed", "M_u", rib.mu, "<=", "M_u,lim", rib.mu_lim,
                "kN m", 2)
    sheet.step(f"{REF}, Annex G-2, Cl. 26.5.1.1(a)", "Counterfort: steel for the moment, the stem in compression, and not less than 0.85 b_w d / f_y",
               "A_s,req", f"A_s = {_n(rib.as_flex, 0)}, A_s,min = {_n(rib.as_min, 0)}", rib.as_req, "mm2", 0)
    sheet.step("Selected", f"Counterfort: {rib.count}-T{rib.dia} in one layer along the back edge, the smallest bar that fits", "A_s,prov", "",
               rib.as_prov, "mm2", 0)
    sheet.check("as_counterfort", f"{REF}, Cl. 26.5.1.1(a)", "Counterfort: steel provided", "A_s,req", rib.as_req, "<=", "A_s,prov", rib.as_prov, "mm2", 0)
    sheet.check("as_max_counterfort", f"{REF}, Cl. 26.5.1.1(b)", "Counterfort: steel not more than 4 percent", "A_s,prov", rib.as_prov, "<=",
                "0.04 b_w D", rib.as_max, "mm2", 0)
    sheet.check("fit_counterfort", f"{REF}, Cl. 26.3.2", "Counterfort: clear distance between its bars in one layer", "(b_w - 2c - 2 phi_t - n phi) / (n - 1)",
                rib.clear, ">=", "s_min", rib.clear_min, "mm", 0, ratio=False)
    sheet.step(f"{REF}, Cl. 40.1.1", "Shear on the section at the base, less the share the inclined compression carries, the depth increasing with the "
               "moment", "V_u' = V_u - (M_u / d) tan theta", f"{_n(rib.vu, 2)} - ({_n(rib.mu, 2)} / {_n(rib.d / 1000, 3)}) x {_n(math.tan(rib.theta), 4)}",
               rib.vu_net, "kN", 2)
    sheet.step(f"{REF}, Cl. 40.1", "Nominal shear stress", "tau_v = V_u' / (b_w d)", "", rib.tau, "N/mm2", 3)
    sheet.check("shear_max_counterfort", f"{REF}, Cl. 40.2.3, Table 20", "Counterfort: shear stress not more than the maximum", "tau_v", rib.tau, "<=",
                "tau_c,max", rib.tc_max, "N/mm2", 2)
    sheet.step(f"{REF}, Table 19", "Design shear strength of the concrete with the bars provided", "tau_c", f"p_t = {_n(100 * rib.as_prov / (rib.bw * rib.d), 2)}",
               rib.tc, "N/mm2", 3)
    sheet.step(f"{REF}, Cl. 40.4(a), Cl. 26.5.1.6", "Shear reinforcement as horizontal ties, per metre of height: what the shear needs beyond the "
               "concrete's, not less than the least", "A_sv/s_v = max((V_u' - tau_c b_w d) / (0.87 f_y d), 0.4 b_w / (0.87 f_y))",
               f"{_n(rib.asv_need, 0)}, {_n(rib.asv_min, 0)}", rib.asv_shear, "mm2/m", 0)

    # ------------------------------------------------------------------ the ties
    sheet.section(f"{n}. Ties")
    n += 1
    for i, (b, t) in enumerate(zip(stem.bands, rib.ties, strict=True), start=1):
        sheet.step("Interpretation 210", f"Band {i}: horizontal ties holding the stem to the counterfort, for its reaction at the greatest pressure in "
                   "the band, plus the shear reinforcement", "A_t = gamma_f p s / (0.87 f_y) + A_sv/s_v", f"p = {_n(b.p_max, 2)}", t.req, "mm2/m", 0)
        sheet.step(f"{REF}, Cl. 26.5.1.5", f"Band {i}: two-legged T{t.dia} at {t.spacing:.0f}, the spacing not more than 0.75 d at the band's foot or "
                   "300 mm", "A_t,prov", f"s_max = {_n(t.s_max, 0)}", t.area, "mm2/m", 0)
    w = min(rib.ties, key=lambda t: t.area / t.req if t.req > 0 else math.inf)
    sheet.check("ties_horizontal", "Interpretation 210", "Horizontal ties: area provided in the band where it is least ahead", "A_t", w.req, "<=", "A_t,prov",
                w.area, "mm2/m", 0)
    sheet.check("ties_spacing", "Practice", "Horizontal ties: the closest spacing, not less than 100 mm", "s_v", min(t.spacing for t in rib.ties), ">=",
                "100", PRACTICAL_MIN_SPACING, "mm", 0, ratio=False)
    sheet.step("Interpretation 210", "Vertical ties holding the heel to the counterfort, per metre of heel: its greatest net load down over a spacing, "
               "not less than the least shear reinforcement", "A_t = max(w_down s / (0.87 f_y), 0.4 b_w / (0.87 f_y))",
               f"w_down = {_n(heel.w_down, 2)}", vt.req, "mm2/m", 0)
    sheet.step("Selected", f"Vertical ties: two-legged T{vt.dia} at {vt.spacing:.0f}", "A_t,prov", "", vt.area, "mm2/m", 0)
    sheet.check("ties_vertical", "Interpretation 210", "Vertical ties: area provided", "A_t", vt.req, "<=", "A_t,prov", vt.area, "mm2/m", 0)

    # ------------------------------------------------------------------ development
    sheet.section(f"{n}. Development of the bars")
    n += 1
    need_s, down_s, leg_s, leg_max = dz.anchor
    sheet.step(f"{REF}, Cl. 26.2.1", f"Development length of the stem's vertical T{v.dia}", "L_d", "", v.ld, "mm", 0)
    sheet.step("IS 2502:1963", "The stem's vertical bars into the base: down to the bend, the bend's 8 phi, and a leg along the bottom towards the toe, "
               "at least 12 phi, in 50 mm steps (interpretation 172)", "leg", f"room for {_n(leg_max, 0)}", leg_s, "mm", 0)
    sheet.check("anchorage_stem", f"{REF}, Cl. 26.2.1, 26.2.2.1(b)", "Stem's vertical bars developed in the base for the stress they carry at its top",
                "L_d A_s / A_s,prov", need_s, "<=", "D_b - c - (r + phi) + 8 phi + leg", down_s + leg_s, "mm", 0)
    for lay, what, face in ((top, "heel", "top"), (bottom, "toe", "bottom")):
        sheet.step(f"{REF}, Cl. 26.2.1", f"Development length of the {face} bars across, T{lay.dia}", "L_d", "", lay.ld, "mm", 0)
        sheet.check(f"anchorage_{what}", f"{REF}, Cl. 26.2.1, 26.2.2.1(b)", f"{face.capitalize()} bars across developed beyond the stem's face into "
                    f"the {what}, with the bend and the leg to the other face (interpretation 172)", "L_d A_s / A_s,prov", lay.need, "<=",
                    f"{what} - c - (r + phi) + 8 phi + leg", lay.room, "mm", 0)
    need_r, down_r, leg_r, leg_r_max = cf.anchor_rib
    sheet.step(f"{REF}, Cl. 26.2.1", f"Development length of the counterfort's T{rib.dia}", "L_d", "", rib.ld, "mm", 0)
    sheet.step("IS 2502:1963", "The counterfort's bars into the base: bent down at the heel's end to the bottom, the bend's 8 phi, and a leg along the "
               "bottom towards the toe, at least 12 phi, in 50 mm steps (interpretation 210)", "leg", f"room for {_n(leg_r_max, 0)}", leg_r, "mm", 0)
    sheet.check("anchorage_counterfort", f"{REF}, Cl. 26.2.1, 26.2.2.1(b)", "Counterfort's bars developed in the base for the stress they carry at "
                "its top", "L_d A_s / A_s,prov", need_r, "<=", "D_b - c - (r + phi) + 8 phi + leg", down_r + leg_r, "mm", 0)
    sheet.check("anchorage_end_stem", f"{REF}, Cl. 26.2.1", "Stem's earth-face bars run on beyond the end counterforts to the panel's end, the "
                "worst band (interpretation 207)", "L_d A_s / A_s,prov", cf.end_stem[0], "<=", "a - b_w/2 - c", cf.end_stem[1], "mm", 0)
    sheet.check("anchorage_end_heel", f"{REF}, Cl. 26.2.1", "Heel's bars along the wall run on beyond the end counterforts to the panel's end, "
                "the worse face (interpretation 207)", "L_d A_s / A_s,prov", cf.end_heel[0], "<=", "a - b_w/2 - c", cf.end_heel[1], "mm", 0)

    # ------------------------------------------------------------------ the shear key
    if key is not None:
        rw.key_section(sheet, inp, geo, key, cover, n, rw.key_mesh(inp, key, cover))

    # ------------------------------------------------------------------ flags and outputs
    rw.common_flags(sheet, inp, key)
    sheet.flag("info", f"{p.n} counterforts {rib.bw:.0f} thick at {p.s:.0f} centres in each panel, its ends {p.a:.0f} beyond the end ones: the stem "
                       "and the heel are designed as slabs continuous over them, the counterforts as T-beams cantilevered from the base, tied to "
                       "the stem and the heel (interpretations 207 to 210" + ("; in the earthquake, interpretation 239" if incs else "") + ").")
    sheet.flag("info", "The span-to-depth rules of Cl. 23.2.1 are not applied to the stem: the active pressure assumes the wall yields "
                       "(interpretation 170).")
    if any(x is not None for x in (inp.stem_base_mm, inp.base_thickness_mm, inp.toe_mm)) and not dz.passes:
        sheet.flag("warning", "The dimensions entered fail a check: change them, or leave them blank for the engine to choose.")

    reinforcement = reinforcement_of(inp, dz, cover)
    bbs = det.counterfort_bar_schedule(inp, reinforcement)
    quantities = det.counterfort_quantities(inp, reinforcement, bbs)
    drawing = det.counterfort_drawing(inp, reinforcement)
    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    key_results = [
        {"label": "Base B x D_b", "sym": "", "value": f"{geo.B:.0f} x {geo.db:.0f}", "unit": "mm", "dp": 0},
        {"label": "Toe / stem / heel", "sym": "", "value": f"{geo.toe:.0f} / {geo.tb:.0f} / {geo.heel:.0f}", "unit": "mm", "dp": 0},
        {"label": "Counterforts", "sym": "", "value": f"{p.n} x {rib.bw:.0f} at {p.s:.0f}, {reinforcement['counterfort']['label']}", "unit": "mm", "dp": 0},
        {"label": "Stem, horizontal (earth face)", "sym": "", "value": reinforcement["stem"]["label"], "unit": "", "dp": 0},
        {"label": "Stem, vertical (earth face)", "sym": "", "value": reinforcement["vertical"]["label"], "unit": "", "dp": 0},
        {"label": "Heel, along (top / bottom)", "sym": "", "value": f"{reinforcement['along']['top']['label']} / {reinforcement['along']['bottom']['label']}",
         "unit": "", "dp": 0},
        {"label": "Toe bars (bottom)", "sym": "", "value": reinforcement["bottom"]["label"], "unit": "", "dp": 0},
        *([{"label": "Shear key w x a", "sym": "", "value": f"{key.w:.0f} x {key.a:.0f}, {reinforcement['key']['label']}", "unit": "mm", "dp": 0}]
          if key is not None else []),
        {"label": "Sliding factor", "sym": "R/P_H", "value": round(st.fs, 2), "unit": "", "dp": 2},
        {"label": "Largest pressure", "sym": "q_max", "value": round(worst_q.q_max, 1), "unit": "kN/m2", "dp": 1},
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
        {"label": "Concrete", "sym": "", "value": quantities["concrete_m3"], "unit": "m3", "dp": 3},
    ]

    def lay_data(lay: Layer) -> dict[str, Any]:
        return {"dia": lay.dia, "d": lay.d, "m": round(lay.m, 6), "mu_lim": round(lay.mu_lim, 6), "as_flex": round(lay.as_flex, 4),
                "as_min": round(lay.as_min, 4), "s": lay.bars.spacing, "area": round(lay.bars.area, 4), "tau": round(lay.tau, 6),
                "tc": round(lay.tc, 6), "ld": round(lay.ld, 3), "need": round(lay.need, 3), "room": round(lay.room, 3)}

    def along_data(x: Along) -> dict[str, Any]:
        return {"dia": x.dia, "d": x.d, "m": round(x.m, 6), "mu_lim": round(x.mu_lim, 6), "as_flex": round(x.as_flex, 4), "as_min": round(x.as_min, 4),
                "s": x.bars.spacing, "area": round(x.bars.area, 4), "ld": round(x.ld, 3)}

    def tie_data(t: Tie) -> dict[str, Any]:
        return {"req": round(t.req, 4), "dia": t.dia, "s": t.spacing, "s_max": round(t.s_max, 3), "area": round(t.area, 4)}

    data = {
        **rw.common_data(inp, dz, ka, cover),
        "wall": "counterfort",
        "panel": {"n": p.n, "s": p.s, "a": round(p.a, 3)},
        "stem": {"t": stem.tb, "bands": [
            {"dia": b.dia, "z1": round(b.z1, 3), "z2": round(b.z2, 3), "z": round(b.z, 3), "pd": round(b.pd, 6), "pq": round(b.pq, 6), "p_max": round(b.p_max, 6),
             "m_sup": round(b.m_sup, 6), "m_span": round(b.m_span, 6), "v": round(b.v, 6), "d": b.d, "mu_lim": round(b.mu_lim, 6),
             "as_sup": round(b.as_sup, 4), "as_span": round(b.as_span, 4), "as_min": round(b.as_min, 4), "back": b.back.spacing,
             "front": b.front.spacing, "back_area": round(b.back.area, 4), "front_area": round(b.front.area, 4), "k": round(b.k, 6),
             "tau": round(b.tau, 6), "tc": round(b.tc, 6), "case": b.case} for b in stem.bands],
            "vertical": {"av": v.av, "dia": v.dia, "d": v.d, "mu": round(v.mu, 6), "vu": round(v.vu, 6), "mu_lim": round(v.mu_lim, 6),
                         "as_flex": round(v.as_flex, 4), "as_min": round(v.as_min, 4), "s": v.bars.spacing, "area": round(v.bars.area, 4),
                         "tau": round(v.tau, 6), "tc": round(v.tc, 6), "ld": round(v.ld, 3)},
            "front": {"dia": stem.front.bars.dia, "s": stem.front.bars.spacing, "req": round(stem.front.req, 4)}},
        "heel_slab": {"loads": [{"case": x.case, "x": round(x.x * 1000, 3), "w": round(x.w, 6)} for x in heel.loads], "w_down": round(heel.w_down, 6),
                      "w_up": round(heel.w_up, 6), "m_top": round(heel.m_top, 6), "m_bottom": round(heel.m_bottom, 6), "v": round(heel.v, 6),
                      "k": round(heel.k, 6), "tau": round(heel.tau, 6), "tc": round(heel.tc, 6), "top": along_data(heel.top),
                      "bottom": along_data(heel.bottom)},
        "toe_actions": {"m": [round(x, 6) for x in act.toe_by_case], "v": round(bottom.v, 6)},
        "top": lay_data(top), "bottom": lay_data(bottom),
        "counterfort": {"bw": rib.bw, "mu": round(rib.mu, 6), "vu": round(rib.vu, 6), "theta": round(math.degrees(rib.theta), 6), "D": round(rib.D, 3),
                        "d": round(rib.d, 3), "bf": round(rib.bf, 3), "mu_lim": round(rib.mu_lim, 6), "as_flex": round(rib.as_flex, 4),
                        "as_min": round(rib.as_min, 4), "as_max": round(rib.as_max, 4), "dia": rib.dia, "count": rib.count, "link": rib.link,
                        "clear": round(rib.clear, 3), "vu_net": round(rib.vu_net, 6), "tau": round(rib.tau, 6), "tc": round(rib.tc, 6),
                        "asv_need": round(rib.asv_need, 4), "asv_min": round(rib.asv_min, 4), "ld": round(rib.ld, 3),
                        "ties": [tie_data(t) for t in rib.ties], "vties": tie_data(vt), "m_e": round(rib.m_e, 6), "v_e": round(rib.v_e, 6)},
        "anchorage_stem": {"need": round(need_s, 3), "down": round(down_s, 3), "leg": leg_s, "leg_max": round(leg_max, 3)},
        "anchorage_counterfort": {"need": round(need_r, 3), "down": round(down_r, 3), "leg": leg_r, "leg_max": round(leg_r_max, 3)},
        "ends": {"stem": [round(x, 3) for x in cf.end_stem], "heel": [round(x, 3) for x in cf.end_heel]},
    }
    return {
        "element_type": rw.ELEMENT_TYPE, "engine_version": rw.ENGINE_VERSION, "code_basis": list(rw.CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok), "checks_total": len(checks), "max_utilisation": max(utils) if utils else None,
        "key_results": key_results, "data": data,
        "reinforcement": reinforcement, "sheet": sheet.to_dict(), "bbs": bbs, "quantities": quantities, "drawing": drawing,
        "charts": [_stem_chart(inp, dz, ka), rw.pressure_chart(inp, dz)],
    }


def reinforcement_of(inp: RetainingWallInput, dz: Design, cover: float) -> dict[str, Any]:
    geo, stem, top, bottom, key, cf = dz.geo, dz.stem, dz.top, dz.bottom, dz.key, dz.cf
    p, rib, heel, vt, v = cf.panel, cf.rib, cf.heel, cf.vties, stem.vertical
    km = rw.key_mesh(inp, key, cover) if key is not None else None
    fr = stem.front.bars
    return {
        "wall": "counterfort",
        "cover": cover, "df": geo.df, "hr": geo.hr, "H": geo.H, "h": geo.h, "db": geo.db, "tt": geo.tt, "tb": geo.tb, "toe": geo.toe, "heel": geo.heel,
        "B": geo.B, "beta": geo.beta, "length": inp.length_mm,
        "water": None if inp.water != "water_table" else inp.water_table_mm,
        "quake": None if inp.earthquake != "seismic" else {"ah": inp.alpha_h, "av": round(rw.quake_alpha_v(inp), 4)},
        "layers": None if not rw.profiled(inp) else [{"top": round(ly.top * 1000.0, 3), "gamma": ly.gamma, "phi": ly.phi, "c": ly.c}
                                                     for ly in rw.soils(inp)],
        "panel": {"n": p.n, "s": p.s, "a": p.a, "positions": list(p.positions)},
        "stem": {"dia": stem.dia, "bands": [{"dia": b.dia, "z1": b.z1, "z2": b.z2, "back": b.back.spacing, "front": b.front.spacing}
                                            for b in stem.bands],
                 "label": " / ".join(f"T{b.dia} @ {b.back.spacing:.0f}" for b in stem.bands) + " (top to bottom)",
                 "front_label": " / ".join(f"T{b.dia} @ {b.front.spacing:.0f}" for b in stem.bands) + " (top to bottom)"},
        "vertical": {"dia": v.dia, "spacing": v.bars.spacing, "leg": dz.anchor[2], "label": f"T{v.dia} @ {v.bars.spacing:.0f}"},
        "front": {"dia": fr.dia, "spacing": fr.spacing, "label": f"T{fr.dia} @ {fr.spacing:.0f}"},
        "top": {"dia": top.dia, "spacing": top.bars.spacing, "label": f"T{top.dia} @ {top.bars.spacing:.0f}"},
        "bottom": {"dia": bottom.dia, "spacing": bottom.bars.spacing, "label": f"T{bottom.dia} @ {bottom.bars.spacing:.0f}"},
        "along": {f: {"dia": x.dia, "spacing": x.bars.spacing, "label": f"T{x.dia} @ {x.bars.spacing:.0f}"} for f, x in (("top", heel.top),
                                                                                                                       ("bottom", heel.bottom))},
        "counterfort": {"bw": rib.bw, "dia": rib.dia, "count": rib.count, "link": rib.link, "leg": cf.anchor_rib[2],
                        "ties": [{"z1": b.z1, "z2": b.z2, "spacing": t.spacing} for b, t in zip(stem.bands, rib.ties, strict=True)],
                        "label": f"{rib.count}-T{rib.dia}", "ties_label": f"T{rib.link} @ " + " / ".join(f"{t.spacing:.0f}" for t in rib.ties)},
        "vties": {"dia": vt.dia, "spacing": vt.spacing, "label": f"T{vt.dia} @ {vt.spacing:.0f}",
                  # each leg from the heel's bottom cover up into the counterfort by its development length beyond the heel's top
                  "height": geo.db - 2.0 * cover + rw.ceil_step(is456.development_length(vt.dia, float(inp.fck), float(inp.fy)))},
        "key": None if key is None or km is None else {
            "w": key.w, "a": key.a, "dia": key.dia, "spacing": key.bars.spacing, "label": f"U-bars T{key.dia} @ {key.bars.spacing:.0f}",
            "along": {"dia": km.bars.dia, "spacing": km.bars.spacing, "label": f"T{km.bars.dia} @ {km.bars.spacing:.0f}"}},
    }


def _stem_chart(inp: RetainingWallInput, dz: Design, ka: float) -> dict[str, Any]:
    """The stem's factored moments along the wall by depth, against the moment of resistance of each band's bars."""
    stem, p, h = dz.stem, dz.cf.panel, dz.geo.h
    fck, fy, gf = float(inp.fck), float(inp.fy), inp.load_factor
    s, a = _sa(p)
    zs = sorted({h * i / 60.0 for i in range(61)})
    incs = increments(inp, ka, h)
    sup, span = [], []
    for z in zs:  # the largest of the cases (interpretation 239)
        ps = pressures(inp, ka, incs, h, stem.tb, z)
        sup.append([round(z / 1000.0, 4), round(max(gf * max(pd * s * s / 12.0 + pq * s * s / 9.0, (pd + pq) * a * a / 2.0) for _, pd, pq in ps), 2)])
        span.append([round(z / 1000.0, 4), round(max(gf * (pd * s * s / 16.0 + pq * s * s / 12.0) for _, pd, pq in ps), 2)])
    back = [pt for b in stem.bands for pt in ([round(b.z1 / 1000.0, 4), round(rw.resistance(b.back.area, b.d, fck, fy), 2)],
                                              [round(b.z2 / 1000.0, 4), round(rw.resistance(b.back.area, b.d, fck, fy), 2)])]
    front = [pt for b in stem.bands for pt in ([round(b.z1 / 1000.0, 4), round(rw.resistance(b.front.area, b.d, fck, fy), 2)],
                                               [round(b.z2 / 1000.0, 4), round(rw.resistance(b.front.area, b.d, fck, fy), 2)])]
    return {"id": "stem", "title": "Stem between the counterforts: factored moments and moments of resistance",
            "x": {"label": "depth below the stem's top", "unit": "m"}, "y": {"label": "M", "unit": "kN m"},
            "series": [{"name": "Over the counterforts", "kind": "line", "points": sup}, {"name": "At mid-span", "kind": "line", "points": span},
                       {"name": "Earth face bars", "kind": "line", "points": back}, {"name": "Front face bars", "kind": "line", "points": front}],
            "note": "Per metre of height. Each of the three bands is designed for the greatest pressure in it"
                    + (", the static case or the earthquake's, whichever is larger." if incs else ".")}
