"""RCC staircase: one flight of a waist-slab stair spanning along its length, with its landings where they span with it, to IS 456:2000.

The flight has n risers of R and n - 1 treads of T; its going is G = (n - 1) T and its rise H = n R. The waist is a slab of t, the least
thickness perpendicular to the soffit measured from the line through the steps' internal corners (Cl. 33.3); the landings are as thick
as the waist, and the soffit kinks where the waist's soffit meets a landing's (interpretation 173). The flight is designed for one
metre of its breadth as a slab simply supported over the effective span of Cl. 33.1:

* (a) on beams at the bottom and top risers, the span between the beams' centres, the flight's load over all of it;
* (b) on landing slabs spanning across the flight, the going plus, at each end, half the landing or 1 m, whichever is less, the
  landing's load over the part of the span within it; each landing is then designed as a slab spanning across between the walls or
  beams at its sides, carrying the flight's reaction and its own load (interpretations 184, 185);
* (c) together with landings spanning with it, one slab between the supports' centres.

The loads are per square metre of plan: the waist gamma t / cos(theta), the steps gamma_s R / 2, the finishes and the imposed load
(interpretation 174). Sides built into walls by at least 110 mm take a 150 mm strip off the loaded width and add 75 mm to the
effective breadth (Cl. 33.2), and the landings of an open-well stair, common to two flights at right angles, carry half their load
each way (Cl. 33.2, Fig. 10).

Checks: flexure at the point of zero shear (Annex G-1.1), the minimum steel, bar size and spacing (Cl. 26.5.2, 26.3.3), shear without
shear reinforcement at d from the face of a support (Cl. 22.6.2.1, 40.2.1.1; interpretation 175), deflection by Cl. 23.2.1 on the
horizontal span, the bars beyond the supports (Cl. 26.2.3.3(a); interpretation 178) and past the soffit's re-entrant kink below the
top landing, where the flight's bars and the landing's cross, each developed by L_d (Cl. 26.2.1; interpretation 177). Top bars at a
beam or wall are half the mid-span steel over 0.1 of the span (Annex D-1.6 applied as practice; interpretation 176).

Worked example (the defaults): a flight of 10 risers of 150 and 9 treads of 300, 1200 mm wide, with landings of 1200 mm at both ends
spanning with it on 230 mm walls (Cl. 33.1(c)); finishes 1.0 and imposed 3.0 kN/m2, M25 and Fe 415, moderate exposure.
tests/handcheck/check_staircase.py reproduces the results independently.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, replace
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.engineering import is456
from app.engineering import is456_slabs as sl
from app.engineering.rebar import bar_area
from app.engineering.trace import CalcSheet, Check, Section, Step
from app.modules.structural.domain import footing as iso
from app.modules.structural.domain.footing import bent_value
from app.modules.structural.domain.slab import SLAB_BAR_DIAMETERS, Bars, spacing_for

_f, _n = iso._f, iso._n

ELEMENT_TYPE = "staircase"
ENGINE_VERSION = "1.1.0"
CODE_BASIS = ("IS 456:2000", "IS 875 (Part 1):1987", "IS 2502:1963")
REF = is456.CODE

DISTRIBUTION_DIAMETERS = (8, 10)
PRACTICAL_MIN_SPACING = 100.0  # mm: closer bars are hard to place
ABSOLUTE_MIN_SPACING = 75.0
STEP = 10.0  # the waist in 10 mm steps
MIN_WAIST = 100.0  # the thinnest waist tried
MAX_WAIST = 400.0
MIN_LANDING = 600.0  # a landing, where there is one
LANDING_EXTENSION = 1000.0  # Cl. 33.1(b): at most 1 m of a landing in the span
BUILT_IN_LOADED = 150.0  # Cl. 33.2: strip off the loaded width per side built in
BUILT_IN_BREADTH = 75.0  # Cl. 33.2: added to the effective breadth per side built in
BUILT_IN_DEPTH = 110.0  # Cl. 33.2: the least embedment
OPEN_WELL_SHARE = 0.5  # Cl. 33.2: the load on an area common to two spans, half each way
LANDING_STRIP = 2.0  # interpretation 184: the flight's reaction over a strip of the landing e each side of the span's end
COMFORT = (550.0, 700.0)  # 2R + T, mm: the usual range for a comfortable stair (practice)
STRUCTURAL_ONLY = ("grade", "cover")  # checks the waist and bars cannot change

Support = Literal["beams", "landings_across", "landings_along"]
SUPPORT_LABELS = {
    "beams": "Beams at the bottom and top risers (Cl. 33.1(a))",
    "landings_across": "Landings spanning across the flight (Cl. 33.1(b))",
    "landings_along": "Landings spanning with the flight (Cl. 33.1(c))",
}
_SIDES = {"none": 0, "one": 1, "both": 2}


class StaircaseInput(BaseModel):
    """Everything the staircase engine reads. Lengths in mm, loads in kN/m2 of plan, unit weights in kN/m3."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("ST1", "Flight mark", "Member", min_length=1, max_length=40)
    width_mm: float = _f(1200, "Width of the flight W", "Member", "mm", ge=600, le=4000, description="Clear, between the walls where its sides are built in")

    risers: int = _f(10, "Risers in the flight n", "Steps", "", ge=2, le=25, description="The flight has n - 1 treads")
    riser_mm: float = _f(150, "Riser R", "Steps", "mm", ge=100, le=250)
    tread_mm: float = _f(300, "Tread T", "Steps", "mm", ge=200, le=400, description="The going of one step")

    support: Support = _f("landings_along", "Support of the flight", "Supports", labels=SUPPORT_LABELS)
    support_width_mm: float = _f(230, "Width of the supports", "Supports", "mm", ge=100, le=600,
                                 description="The beams or walls at the ends of the span; where the landings span across, those at their sides")
    landing_bottom_mm: float = _f(1200, "Landing at the bottom L_b", "Supports", "mm", ge=0, le=3000,
                                  show_if={"support": ["landings_across", "landings_along"]},
                                  description="From the first riser to the support's face, or to the landing's far edge; 0 for none")
    landing_top_mm: float = _f(1200, "Landing at the top L_t", "Supports", "mm", ge=0, le=3000,
                               show_if={"support": ["landings_across", "landings_along"]},
                               description="From the last riser to the support's face, or to the landing's far edge; 0 for none")
    sides_built_in: Literal["none", "one", "both"] = _f("none", "Sides built into walls", "Supports",
                                                        labels={"none": "Neither", "one": "One side", "both": "Both sides"},
                                                        description="By at least 110 mm (Cl. 33.2)")
    open_well: bool = _f(False, "Landings common to two flights at right angles", "Supports", show_if={"support": "landings_along"},
                         description="An open-well stair: half of each landing's load each way (Cl. 33.2)")

    waist_mm: float | None = _f(None, "Waist t", "Size", "mm", ge=75, le=400,
                                description="Least thickness perpendicular to the soffit (Cl. 33.3). Blank: the least that passes, in 10 mm steps")

    finishes_kn_m2: float = _f(1.0, "Finishes", "Loading", "kN/m2", ge=0, le=10, description="Characteristic, per square metre of plan")
    live_load_kn_m2: float = _f(3.0, "Imposed load", "Loading", "kN/m2", ge=0, le=20,
                                description="Per square metre of plan, IS 875 (Part 2): 3.0 for the stairs of dwellings, more for public buildings")
    unit_weight_kn_m3: float = _f(25, "Unit weight of concrete", "Loading", "kN/m3", ge=20, le=30, description="IS 875 (Part 1)")
    step_unit_weight_kn_m3: float = _f(25, "Unit weight of the steps", "Loading", "kN/m3", ge=15, le=30,
                                       description="Concrete 25; brickwork about 20 (IS 875 (Part 1))")
    load_factor: float = _f(1.5, "Load factor", "Loading", "", ge=1.0, le=2.0, description="On dead and imposed load, Table 18")

    fck: Literal[20, 25, 30, 35, 40, 45, 50, 55] = _f(25, "Concrete grade", "Materials", "N/mm2", labels={str(g): f"M{g}" for g in is456.CONCRETE_GRADES})
    fy: Literal[250, 415, 500, 550] = _f(415, "Steel", "Materials", "N/mm2", labels={str(g): f"Fe {g}" for g in is456.STEEL_GRADES})
    exposure: Literal["mild", "moderate", "severe", "very_severe", "extreme"] = _f(
        "moderate", "Exposure", "Materials", labels={"mild": "Mild", "moderate": "Moderate", "severe": "Severe", "very_severe": "Very severe", "extreme": "Extreme"})
    clear_cover_mm: float | None = _f(None, "Clear cover", "Materials", "mm", ge=15, le=75, description="Blank: Table 16")
    max_aggregate_mm: float = _f(20, "Aggregate size", "Materials", "mm", ge=10, le=40)

    bar_dia_mm: Literal[8, 10, 12, 16] | None = _f(None, "Main bars", "Reinforcement", "mm", description="Blank lets the engine choose")

    @model_validator(mode="after")
    def _consistent(self) -> StaircaseInput:
        if self.support == "landings_across":
            if self.landing_bottom_mm < MIN_LANDING or self.landing_top_mm < MIN_LANDING:
                raise ValueError(f"A flight spanning on to landings across it needs a landing of at least {MIN_LANDING:.0f} mm at each end.")
        elif self.support == "landings_along":
            for v in (self.landing_bottom_mm, self.landing_top_mm):
                if 0 < v < MIN_LANDING:
                    raise ValueError(f"A landing must be at least {MIN_LANDING:.0f} mm long, or 0 for none.")
        return self


# ---------------------------------------------------------------------------------------------------------------- geometry

@dataclass(frozen=True)
class Geometry:
    """The flight in its vertical plane: x horizontal from the start of the effective span, y up from the top of the bottom landing
    (or the floor at the first riser). Lengths in mm."""

    t: float
    R: float
    T: float
    n: int
    theta: float  # radians
    cos: float
    sin: float
    tan: float
    going: float
    rise: float
    w: float  # width of the beams or walls (0 on landings across)
    lb: float  # landings within the slab (0: none)
    lt: float
    span: float  # L, Cl. 33.1
    xk1: float  # the first riser
    xk2: float  # the last riser
    x_start: float  # the slab's ends, over the far faces of the supports or at the landings' edges
    x_end: float
    faces: tuple[float, float] | None  # the faces of the beams or walls
    eb: float  # Cl. 33.1(b): the landings' parts in the span
    et: float
    sk1: float | None  # the soffit's kinks: convex at the bottom landing, re-entrant at the top
    sk2: float | None
    tk1: float | None  # the kinks of the top face (the waist's line through the steps' internal corners and the landings)
    tk2: float | None
    segments: tuple[tuple[float, float, str], ...]  # (x0, x1, "flight" | "landing") over the span


def geometry(inp: StaircaseInput, t: float) -> Geometry:
    R, T, n = inp.riser_mm, inp.tread_mm, inp.risers
    theta = math.atan2(R, T)
    going, rise = (n - 1) * T, n * R
    if inp.support == "landings_across":
        w = 0.0
        lb, lt = inp.landing_bottom_mm, inp.landing_top_mm
        eb, et = min(lb / 2.0, LANDING_EXTENSION), min(lt / 2.0, LANDING_EXTENSION)
        xk1 = eb
        xk2 = xk1 + going
        span = eb + going + et
        x_start, x_end = xk1 - lb, xk2 + lt
        faces = None
        segs = ((0.0, xk1, "landing"), (xk1, xk2, "flight"), (xk2, span, "landing"))
    else:
        w = inp.support_width_mm
        lb, lt = (0.0, 0.0) if inp.support == "beams" else (inp.landing_bottom_mm, inp.landing_top_mm)
        eb = et = 0.0
        xk1 = w / 2.0 + lb
        xk2 = xk1 + going
        span = lb + going + lt + w
        x_start, x_end = -w / 2.0, span + w / 2.0
        faces = (w / 2.0, span - w / 2.0)
        segs = ((0.0, xk1, "landing" if lb > 0 else "flight"), (xk1, xk2, "flight"), (xk2, span, "landing" if lt > 0 else "flight"))
    shift = t * math.tan(theta / 2.0)  # the soffit's kink beyond the top face's, t tan(theta/2)
    return Geometry(
        t=t, R=R, T=T, n=n, theta=theta, cos=math.cos(theta), sin=math.sin(theta), tan=R / T, going=going, rise=rise, w=w, lb=lb, lt=lt,
        span=span, xk1=xk1, xk2=xk2, x_start=x_start, x_end=x_end, faces=faces, eb=eb, et=et,
        sk1=xk1 + shift if lb > 0 else None, sk2=xk2 + T + shift if lt > 0 else None,
        tk1=xk1 if lb > 0 else None, tk2=xk2 + T if lt > 0 else None, segments=segs,
    )


def developed(g: Geometry, x0: float, x1: float, k1: float | None, k2: float | None) -> float:
    """Length along a face between x0 and x1 (x0 <= x1): level outside the kinks k1 and k2, along the slope between them (a missing
    kink lets the slope run on)."""
    lo = k1 if k1 is not None else -math.inf
    hi = k2 if k2 is not None else math.inf
    sloped = max(0.0, min(x1, hi) - max(x0, lo))
    return (x1 - x0 - sloped) + sloped / g.cos


def soffit(g: Geometry, x: float) -> float:
    """The soffit's level at x: the waist's, t / cos(theta) below the steps' internal corners, and the landings' level soffits."""
    y = (x - g.xk1) * g.tan - g.t / g.cos
    if g.lb > 0:
        y = max(y, -g.t)
    if g.lt > 0:
        y = min(y, g.rise - g.t)
    return y


def top(g: Geometry, x: float) -> float:
    """The stepped top surface at x: the bottom landing, the treads, the top landing."""
    if x < g.xk1:
        return 0.0
    if x >= g.xk2:
        return g.rise
    return (math.floor((x - g.xk1) / g.T + 1e-9) + 1) * g.R


def slab_extent(g: Geometry) -> tuple[float, float]:
    """Where the stair's concrete runs: over the supports with a landing, to the faces of the beams at a flight's end without one."""
    return (g.x_start if g.lb > 0 else g.xk1, g.x_end if g.lt > 0 else g.xk2)


def section_area(g: Geometry, x0: float, x1: float) -> float:
    """Area of the vertical section between x0 and x1, mm2: the stepped top less the soffit, integrated exactly over their breakpoints."""
    pts = {x0, x1}
    pts.update(x for x in (g.sk1, g.sk2) if x is not None and x0 < x < x1)
    pts.update(g.xk1 + i * g.T for i in range(g.n) if x0 < g.xk1 + i * g.T < x1)
    xs = sorted(pts)
    area = 0.0
    for a, b in zip(xs, xs[1:], strict=False):
        area += (top(g, (a + b) / 2.0) - (soffit(g, a) + soffit(g, b)) / 2.0) * (b - a)
    return area


# ---------------------------------------------------------------------------------------------------------------- analysis

@dataclass(frozen=True)
class Analysis:
    ra: float  # kN per metre of the effective breadth
    rb: float
    x0: float  # m, the point of zero shear
    mu: float  # kN m per metre
    loads: tuple[tuple[float, float, float], ...]  # (x0, x1 in m, w in kN/m2)


def shear_at(an: Analysis, x: float) -> float:
    """V(x), kN per metre, x in m."""
    return an.ra - sum(w * max(0.0, min(x, b) - a) for a, b, w in an.loads)


def moment_at(an: Analysis, x: float) -> float:
    """M(x), kN m per metre, x in m."""
    m = an.ra * x
    for a, b, w in an.loads:
        if x > a:
            e = min(x, b)
            m -= w * (e - a) * (x - (a + e) / 2.0)
    return m


def analyse(loads: tuple[tuple[float, float, float], ...], span: float) -> Analysis:
    """A simply supported span under piecewise uniform loads: the reactions, the point of zero shear and the largest moment."""
    total = sum(w * (b - a) for a, b, w in loads)
    ra = sum(w * (b - a) * (span - (a + b) / 2.0) for a, b, w in loads) / span
    rb = total - ra
    v, x0 = ra, span
    for a, b, w in loads:
        if w > 0 and w * (b - a) >= v:
            x0 = a + v / w
            break
        v -= w * (b - a)
    an = Analysis(ra, rb, x0, 0.0, loads)
    return Analysis(ra, rb, x0, moment_at(an, x0), loads)


# ---------------------------------------------------------------------------------------------------------------- design

def effective_cover(inp: StaircaseInput) -> float:
    return inp.clear_cover_mm if inp.clear_cover_mm is not None else is456.nominal_cover(inp.exposure)


def crossing(g: Geometry, cover: float) -> float:
    """x where the flight's bottom bars and the top landing's cross below the re-entrant kink: the lines a cover above the two
    soffits meet c tan(theta/2) before the soffit's kink."""
    assert g.sk2 is not None
    return g.sk2 - cover * math.tan(g.theta / 2.0)


def kink_room(g: Geometry, cover: float) -> tuple[float, float]:
    """Length along the bars past their crossing below the re-entrant kink, within the slab (interpretation 177): the flight's bars
    run on up to the landing's top cover, h / sin(theta) with h = t - 2 cover, then level along its top to the slab's end; the
    landing's bars run on level to the waist's top cover, the same h / sin(theta), then down along it to the first riser."""
    x = crossing(g, cover)
    h = g.t - 2.0 * cover
    run = h / g.sin
    room = g.x_end - cover - x
    flight = room / g.cos if room <= h / g.tan else run + (room - h / g.tan)
    back = x - g.xk1
    landing = back if back <= run else run + (back - run) / g.cos
    return flight, landing


@dataclass
class Trial:
    sheet: CalcSheet
    r: dict[str, Any]

    def fails(self) -> list[str]:
        return [c.id for c in self.sheet.checks() if not c.ok and c.id not in STRUCTURAL_ONLY]


def distribution(as_min: float, d: float, dia: int) -> tuple[Bars, float]:
    """Distribution bars on the main bars: 8 mm, or 10 mm where 8 mm would be closer than 100 mm (interpretation 179); with their
    effective depth."""
    for dd in DISTRIBUTION_DIAMETERS:
        d_dist = d - dia / 2.0 - dd / 2.0
        b = spacing_for(as_min, dd, sl.max_spacing_distribution(d_dist))
        if b.spacing >= PRACTICAL_MIN_SPACING or dd == DISTRIBUTION_DIAMETERS[-1]:
            return b, d_dist
    raise AssertionError("unreachable")


def deflection_allowance(fy: float, as_req: float, area: float, d: float, span: float) -> tuple[float, float, float, float]:
    """Cl. 23.2.1 for a simply supported span: (f_s, p_t, k_t, allowable span / d)."""
    pt = 100.0 * area / (1000.0 * d)
    fs = is456.service_steel_stress(fy, as_req, area)
    kt = is456.tension_modification_factor(fs, pt)
    return fs, pt, kt, 20.0 * (10000.0 / span if span > 10000.0 else 1.0) * kt


def main_bars(fy: float, as_req: float, dia: int, s_max: float, d: float, span: float, floor: float, close_up: bool) -> tuple[Bars, Bars] | None:
    """The main bars at the spacing the area needs (10 mm steps, within s_max); with ``close_up``, closed up in 10 mm steps, not below
    ``floor``, until the deflection passes, the spacing the area needs if none does (interpretation 179). With the bars for the area
    alone. None where the area alone needs them closer than ``floor``."""
    for_area = spacing_for(as_req, dia, s_max)
    if for_area.spacing < floor - 1e-9:
        return None
    if not close_up:
        return for_area, for_area
    a = bar_area(dia)
    sp = for_area.spacing
    while sp >= floor - 1e-9:
        bars = Bars(dia, sp, 1000.0 * a / sp)
        if span / d <= deflection_allowance(fy, as_req, bars.area, d, span)[3] * (1 + 1e-9):
            return bars, for_area
        sp -= 10.0
    return for_area, for_area


# ---------------------------------------------------------------------------------------------------------------- the landings across

def landing_span(clear: float, d: float, w: float) -> float:
    """Cl. 22.2(a): a simply supported slab spans its clear span plus d, or between the supports' centres, whichever is less."""
    return min(clear + d, clear + w)


def landing_load(reaction: float, w_own: float, e: float) -> tuple[float, float]:
    """Interpretation 184: on the strip of the landing e each side of the end of the flight's span, the load per metre of the
    landing's span, the flight's reaction and the landing's own load beyond the flight's span (kN/m); and the design load per square
    metre, not less than the landing's own."""
    p = reaction + w_own * e / 1000.0
    return p, max(p / (LANDING_STRIP * e / 1000.0), w_own)


@dataclass
class LandingTrial:
    section: Section
    r: dict[str, Any]

    def ok(self) -> bool:
        return all(i.ok for i in self.section.items if isinstance(i, Check))


def landing_trial(inp: StaircaseInput, end: str, number: int, t: float, cover: float, flight: Bars, reaction_r: float, breadth: float,
                  w_own: float, g_l: float, dia: int, floor: float) -> LandingTrial | None:
    """The landing at ``end`` ("bottom" or "top") as a slab spanning across the flight, with bars across of dia, its sheet section
    written (interpretations 184, 185). ``flight``: the flight's main bars, which run along the landing under its bars across;
    ``reaction_r``: the flight's reaction per metre of its effective breadth ``breadth``. With ``floor`` > 0, the bars at the spacing
    the area needs, closed up for the deflection not below ``floor``, None where the area needs them closer; with 0, at the area's
    spacing whatever it is. None where the landing has no effective depth."""
    fck, fy = float(inp.fck), float(inp.fy)
    W, w = inp.width_mm, inp.support_width_mm
    length = inp.landing_bottom_mm if end == "bottom" else inp.landing_top_mm
    e = min(length / 2.0, LANDING_EXTENSION)
    d = t - cover - flight.dia - dia / 2.0
    if d <= 0:
        return None
    reaction = reaction_r * breadth / W
    p, wd = landing_load(reaction, w_own, e)
    span = landing_span(W, d, w)
    mu = wd * (span / 1000.0) ** 2 / 8.0
    mu_lim = is456.limiting_moment(fck, fy, 1000.0, d) / 1e6
    as_flex = is456.design_rectangular(min(mu, mu_lim) * 1e6, fck, fy, 1000.0, d, 0.0).ast_req
    as_min = sl.min_steel(1000.0, t, fy)
    as_req = max(as_flex, as_min)
    s_max = sl.max_spacing_main(d)
    if floor > 0:
        picked = main_bars(fy, as_req, dia, s_max, d, span, floor, close_up=True)
        if picked is None:
            return None
        bars, for_area = picked
    else:
        bars = for_area = spacing_for(as_req, dia, s_max)
    as_top = sl.DISCONTINUOUS_TOP_FRACTION * as_req
    top_bars = spacing_for(as_top, dia, s_max)
    d_along = t - cover - flight.dia / 2.0
    s_max_dist = sl.max_spacing_distribution(d_along)
    vu = wd * max(W / 2.0 - d, 0.0) / 1000.0
    tau_v = vu * 1e3 / (1000.0 * d)
    fs, pt, kt, allow = deflection_allowance(fy, as_req, bars.area, d, span)
    tc = is456.tau_c(fck, pt)
    k = sl.shear_factor_k(t)
    ld = is456.development_length(dia, fck, fy)
    need = ld / 3.0
    straight = w - cover
    bend = straight < need
    anchor = bent_value(straight, dia, fy) if bend else straight
    pre, sym = ("lb", "R_A") if end == "bottom" else ("lt", "R_B")

    sh = CalcSheet()
    sh.section(f"{number}. The {end} landing, spanning across the flight")
    sh.step(f"{REF}, Cl. 33.1(b)", f"The {end} landing spans across the flight between the walls or beams at its sides, as wide as the flight; "
            "its length along the flight and its part in the flight's span", "L_x; e = min(L_x / 2, 1000)", "",
            f"{_n(length, 0)}; {_n(e, 0)}", "mm")
    if breadth != W:
        sh.step("Statics", "The flight's reaction on it, per metre of the landing's span: the reaction per metre of the effective breadth over "
                "the flight's width", f"R' = {sym} b_e / W", f"{_n(reaction_r)} x {_n(breadth, 0)} / {_n(W, 0)}", reaction, "kN/m", 2)
    else:
        sh.step("Statics", "The flight's reaction on it, per metre of the landing's span", f"R' = {sym}", "", reaction, "kN/m", 2)
    sh.step(f"{REF}, Table 18", "The landing's own design load", "w_0 = gamma_f (g_l + q_k)",
            f"{_n(inp.load_factor)} x ({_n(g_l, 3)} + {_n(inp.live_load_kn_m2, 2)})", w_own, "kN/m2", 3)
    sh.step("Interpretation 184", "On the strip e each side of the end of the flight's span: the flight's reaction and the landing's own load "
            "beyond the span", "p = R' + w_0 e", f"{_n(reaction)} + {_n(w_own, 3)} x {_n(e / 1000, 3)}", p, "kN/m", 2)
    sh.step("Interpretation 184", "Design load on the landing, per square metre", "w_x = max(p / 2e, w_0)",
            f"max({_n(p)} / {_n(2 * e / 1000, 3)}, {_n(w_own, 3)})", wd, "kN/m2", 3)
    sh.step(f"{REF}, Cl. 33.3", "Effective depth of the bars across, which lie on the flight's bars along (interpretation 185)",
            "d_x = t - c - d_b - d_x,b / 2", f"{_n(t, 0)} - {_n(cover, 0)} - {flight.dia} - {dia}/2", d, "mm", 1)
    sh.step(f"{REF}, Cl. 22.2(a)", "Effective span: the clear span plus d, or between the supports' centres, whichever is less",
            "l_x = min(W + d_x, W + w)", f"min({_n(W, 0)} + {_n(d, 1)}, {_n(W, 0)} + {_n(w, 0)})", span, "mm", 0)
    sh.step("Statics", "Moment, simply supported", "M_x = w_x l_x^2 / 8", f"{_n(wd, 3)} x {_n(span / 1000, 3)}^2 / 8", mu, "kN m/m", 2)
    sh.check(f"{pre}_dia_max", f"{REF}, Cl. 26.5.2.2", "Bar diameter not more than one-eighth of the landing's thickness", "d_x,b", dia, "<=",
             "t/8", t / 8, "mm", 1)
    sh.check(f"{pre}_flexure", f"{REF}, Annex G-1.1(c)", "Moment within the singly reinforced section's limit", "M_x", mu, "<=", "M_u,lim",
             mu_lim, "kN m/m", 2)
    sh.step(f"{REF}, Annex G-1.1(b)", f"Steel for M_x = {_n(min(mu, mu_lim))} kN m/m", "A_s = 0.5 (f_ck/f_y) [1 - sqrt(1 - 4.6 M / (f_ck b d^2))] b d",
            f"d = {_n(d, 1)}", as_flex, "mm2/m", 0)
    sh.step(f"{REF}, Cl. 26.5.2.1", f"Minimum steel ({'0.15' if fy <= 250 else '0.12'} percent of b t)", "A_s,min", "", as_min, "mm2/m", 0)
    closed = f", closed up from {for_area.spacing:.0f} mm for the deflection" if bars.spacing < for_area.spacing else ""
    sh.step("Selected", f"Bars across, bottom: T{dia} at {bars.spacing:.0f} mm{closed} (interpretation 185)", "A_x,prov", "", bars.area, "mm2/m", 0)
    sh.check(f"{pre}_as", f"{REF}, Annex G-1.1(b)", "Bars across: steel provided", "A_s,req", as_req, "<=", "A_x,prov", bars.area, "mm2/m", 0)
    sh.check(f"{pre}_s", f"{REF}, Cl. 26.3.3(b)", "Bars across: spacing", "s", bars.spacing, "<=", "min(3d, 300)", s_max, "mm", 0)
    sh.check(f"{pre}_s_min", f"{REF}, Cl. 26.3.2(a)", "Clear distance between the bars across", "s - d_b", bars.spacing - dia, ">=", "s_min",
             is456.min_clear_bar_spacing_horizontal(dia, inp.max_aggregate_mm), "mm", 0, ratio=False)
    sh.step("Interpretation 185", f"Distribution bars along the landing: the flight's bars, T{flight.dia} at {flight.spacing:.0f} mm, "
            f"d = {_n(d_along, 1)}", "A_d,prov", "", flight.area, "mm2/m", 0)
    sh.check(f"{pre}_dist", f"{REF}, Cl. 26.5.2.1", "Distribution bars: minimum steel", "A_s,min", as_min, "<=", "A_d,prov", flight.area, "mm2/m", 0)
    sh.check(f"{pre}_s_dist", f"{REF}, Cl. 26.3.3(b)", "Distribution bars: spacing", "s_d", flight.spacing, "<=", "min(5d, 450)", s_max_dist, "mm", 0)
    sh.step(f"{REF}, Annex D-1.6", "Top bars at each support, the rule for slabs applied as practice: half the steel, 0.1 of the span from the "
            "face (interpretation 176)", "A_t = 0.5 A_s,req", f"0.5 x {_n(as_req, 0)}", as_top, "mm2/m", 0)
    sh.step("Selected", f"Top bars: T{dia} at {top_bars.spacing:.0f} mm", "A_t,prov", "", top_bars.area, "mm2/m", 0)
    sh.check(f"{pre}_as_top", f"{REF}, Annex D-1.6", "Top bars at the supports (applied as practice): steel provided", "A_t", as_top, "<=",
             "A_t,prov", top_bars.area, "mm2/m", 0)
    sh.check(f"{pre}_s_top", f"{REF}, Cl. 26.3.3(b)", "Top bars: spacing", "s", top_bars.spacing, "<=", "min(3d, 300)", s_max, "mm", 0)
    sh.step(f"{REF}, Cl. 22.6.2.1", "Shear at d from the face of each support", "V_x = w_x (W / 2 - d_x)",
            f"{_n(wd, 3)} x ({_n(W / 2000, 3)} - {_n(d / 1000, 4)})", vu, "kN/m", 2)
    sh.step(f"{REF}, Cl. 40.1", "Nominal shear stress", "tau_v = V_x / (b d_x)", f"{_n(vu)} x 10^3 / (1000 x {_n(d, 1)})", tau_v, "N/mm2", 3)
    sh.step(f"{REF}, Table 19", "Shear strength of concrete with the bars across", "tau_c", f"p_t = {_n(pt, 3)} %", tc, "N/mm2", 3)
    sh.step(f"{REF}, Cl. 40.2.1.1", "Factor for solid slabs by overall depth", "k", f"t = {_n(t, 0)} mm", k, "", 2)
    sh.check(f"{pre}_shear", f"{REF}, Cl. 40.2.1.1", "Shear without shear reinforcement", "tau_v", tau_v, "<=", "k tau_c", k * tc, "N/mm2", 3)
    sh.check(f"{pre}_shear_max", f"{REF}, Cl. 40.2.3.1", "Nominal shear stress in a slab not more than half of Table 20",
             "tau_v", tau_v, "<=", "tau_c,max / 2", is456.tau_c_max(fck) / 2.0, "N/mm2", 3)
    sh.step(f"{REF}, Fig. 4", "Modification factor for tension steel", "k_t", f"f_s = {_n(fs, 1)} N/mm2, p_t = {_n(pt, 3)} %", kt, "", 3)
    sh.check(f"{pre}_deflection", f"{REF}, Cl. 23.2.1", "Span to effective depth, simply supported", "l_x / d_x", span / d, "<=", "20 k_t", allow, "", 2)
    sh.step(f"{REF}, Cl. 26.2.1", f"Development length of T{dia} at 0.87 f_y", "L_d = d_b 0.87 f_y / (4 tau_bd)", "", ld, "mm", 0)
    how = "with a 90 degree bend up at the end, its straight part plus 8 d_b (Cl. 26.2.2.1(b))" if bend else "straight"
    sh.step(f"{REF}, Cl. 26.2.3.3(a)", f"Bars across into each support: the support's width less the cover, {how}", "A_anc",
            f"w - c = {_n(straight, 0)}", anchor, "mm", 0)
    sh.check(f"{pre}_anchor", f"{REF}, Cl. 26.2.3.3(a)", "Bars across beyond the face of each support", "L_d / 3", need, "<=", "A_anc", anchor, "mm", 0)

    r = {
        "length": length, "e": e, "reaction": reaction, "w_own": w_own, "p": p, "w": wd, "d": d, "span": span, "support": w, "mu": mu,
        "mu_lim": mu_lim, "as_flex": as_flex, "as_min": as_min, "as_req": as_req, "s_max": s_max, "bars": bars, "for_area": for_area,
        "as_top": as_top, "top": top_bars, "d_along": d_along, "s_max_dist": s_max_dist, "vu": vu, "tau_v": tau_v, "pt": pt, "tau_c": tc,
        "k": k, "fs": fs, "kt": kt, "allow": allow, "ld": ld, "need": need, "bend": bend, "anchor": anchor,
        "side": wd * span / 2000.0,  # on each support, per metre along it
    }
    return LandingTrial(sh.sections[0], r)


def landing_of(inp: StaircaseInput, end: str, number: int, t: float, cover: float, flight: Bars, reaction_r: float, breadth: float,
               w_own: float, g_l: float) -> LandingTrial | None:
    """The landing's bars across (interpretation 185): the smallest bar, at the spacing its area needs and 100 mm or more, closed up for
    the deflection not below 100 mm, that passes every check of the landing; where none passes, the first that is 100 mm apart; where
    none is, the largest at the spacing its area needs. Its failures then make the waist thicker."""
    dias = [d for d in SLAB_BAR_DIAMETERS if d <= sl.max_bar_diameter(t)] or [SLAB_BAR_DIAMETERS[0]]
    first: LandingTrial | None = None
    for dia in dias:
        x = landing_trial(inp, end, number, t, cover, flight, reaction_r, breadth, w_own, g_l, dia, PRACTICAL_MIN_SPACING)
        if x is None:
            continue
        if x.ok():
            return x
        first = first or x
    return first or landing_trial(inp, end, number, t, cover, flight, reaction_r, breadth, w_own, g_l, dias[-1], 0.0)


def evaluate(inp: StaircaseInput, t: float, dia: int, floor: float = ABSOLUTE_MIN_SPACING, close_up: bool = True,
             landing_extra_mm: float = 0.0) -> Trial | None:
    """The design with a waist t and main bars of dia, its sheet written; None where the moment needs compression steel or the area
    needs the bars closer than ``floor``. ``landing_extra_mm``: a further width of the landings, beyond the flight's own, whose load
    the flight carries (a dog-legged stair's well, interpretation 180)."""
    fck, fy = float(inp.fck), float(inp.fy)
    cover = effective_cover(inp)
    g = geometry(inp, t)
    d = t - cover - dia / 2.0
    if d <= 0:
        return None

    # loads per square metre of plan
    ns = _SIDES[inp.sides_built_in]
    W = inp.width_mm
    loaded, breadth = W - BUILT_IN_LOADED * ns, W + BUILT_IN_BREADTH * ns
    rho = loaded / breadth
    g_w = inp.unit_weight_kn_m3 * t / 1000.0 / g.cos
    g_s = inp.step_unit_weight_kn_m3 * g.R / 2000.0
    g_f = g_w + g_s + inp.finishes_kn_m2
    g_l = inp.unit_weight_kn_m3 * t / 1000.0 + inp.finishes_kn_m2
    q = inp.live_load_kn_m2
    share = OPEN_WELL_SHARE if (inp.open_well and inp.support == "landings_along") else 1.0
    if landing_extra_mm > 0:
        share = (loaded + landing_extra_mm) / loaded
    w_f = inp.load_factor * (g_f + q) * rho
    w_l = inp.load_factor * (g_l + q) * share * rho
    loads = tuple((a / 1000.0, b / 1000.0, w_f if kind == "flight" else w_l) for a, b, kind in g.segments if b > a)
    L = g.span / 1000.0
    an = analyse(loads, L)

    # flexure
    mu_lim = is456.limiting_moment(fck, fy, 1000.0, d) / 1e6
    if an.mu > mu_lim:
        return None
    as_flex = is456.design_rectangular(an.mu * 1e6, fck, fy, 1000.0, d, 0.0).ast_req
    as_min = sl.min_steel(1000.0, t, fy)
    as_req = max(as_flex, as_min)
    s_max = sl.max_spacing_main(d)
    picked = main_bars(fy, as_req, dia, s_max, d, g.span, floor, close_up)
    if picked is None:
        return None
    main, for_area = picked
    dist, d_dist = distribution(as_min, d, dia)
    s_max_dist = sl.max_spacing_distribution(d_dist)
    supports = g.faces is not None
    as_top = sl.DISCONTINUOUS_TOP_FRACTION * as_req if supports else 0.0
    top_bars = spacing_for(as_top, dia, s_max) if supports else None

    # shear
    if g.faces is not None:
        xa, xb = (g.faces[0] + d) / 1000.0, (g.faces[1] - d) / 1000.0
        va, vb = shear_at(an, xa), -shear_at(an, xb)
    else:
        xa, xb = 0.0, L
        va, vb = an.ra, an.rb
    vu = max(va, vb)
    tau_v = vu * 1e3 / (1000.0 * d)
    fs, pt, kt, allow = deflection_allowance(fy, as_req, main.area, d, g.span)
    tc = is456.tau_c(fck, pt)
    k = sl.shear_factor_k(t)

    # deflection
    span_factor = 10000.0 / g.span if g.span > 10000.0 else 1.0

    # anchorage
    ld = is456.development_length(dia, fck, fy)
    need = ld / 3.0
    if g.faces is not None:
        straight = g.w - cover
        bend = straight < need
        avail = bent_value(straight, dia, fy) if bend else straight
        anchors = {"bottom": avail, "top": avail}
    else:
        bend = False
        anchors = {"bottom": g.lb - cover - g.eb, "top": g.lt - cover - g.et}
    kinks = kink_room(g, cover) if g.sk2 is not None else None

    sheet = CalcSheet()
    # ------------------------------------------------------------------ 1. materials
    sheet.section("1. Materials and durability")
    sheet.step("Input", "Concrete grade and steel", "f_ck, f_y", "", f"M{inp.fck}, Fe {inp.fy}", "")
    sheet.check("grade", f"{REF}, Table 5", f"Minimum grade for {inp.exposure.replace('_', ' ')} exposure",
                "f_ck", fck, ">=", "f_ck,min", is456.min_grade(inp.exposure), "N/mm2", 0, ratio=False)
    sheet.step(f"{REF}, Table 16" if inp.clear_cover_mm is None else "Input", "Clear cover", "c", "", cover, "mm", 0)
    sheet.check("cover", f"{REF}, Table 16", "Nominal cover", "c", cover, ">=", "c_nom", is456.nominal_cover(inp.exposure), "mm", 0, ratio=False)

    # ------------------------------------------------------------------ 2. geometry and span
    sheet.section("2. Geometry and effective span")
    sheet.step("Geometry", f"Steps: {g.n} risers of R and {g.n - 1} treads of T", "theta = atan(R / T)",
               f"atan({_n(g.R, 0)} / {_n(g.T, 0)})", math.degrees(g.theta), "deg", 2)
    sheet.step("Geometry", "Going and rise of the flight", "G = (n - 1) T; H = n R",
               f"{g.n - 1} x {_n(g.T, 0)}; {g.n} x {_n(g.R, 0)}", f"{_n(g.going, 0)}; {_n(g.rise, 0)}", "mm")
    if inp.support == "beams":
        sheet.step(f"{REF}, Cl. 33.1(a)", "On beams at the bottom and top risers: the span between the beams' centres", "L = G + w",
                   f"{_n(g.going, 0)} + {_n(g.w, 0)}", g.span, "mm", 0)
    elif inp.support == "landings_across":
        sheet.step(f"{REF}, Cl. 33.1(b)", "On landings spanning across the flight: the going plus, at each end, half the landing or 1 m, "
                   "whichever is less", "L = G + min(L_b/2, 1000) + min(L_t/2, 1000)",
                   f"{_n(g.going, 0)} + {_n(g.eb, 0)} + {_n(g.et, 0)}", g.span, "mm", 0)
    else:
        sheet.step(f"{REF}, Cl. 33.1(c)", "Landings spanning with the flight: one slab, the span between the supports' centres",
                   "L = L_b + G + L_t + w", f"{_n(g.lb, 0)} + {_n(g.going, 0)} + {_n(g.lt, 0)} + {_n(g.w, 0)}", g.span, "mm", 0)
    if ns:
        sheet.step(f"{REF}, Cl. 33.2", f"{'One side' if ns == 1 else 'Both sides'} built into walls: 150 mm off the loaded width and 75 mm on the "
                   "effective breadth for each", "W_l = W - 150 n_s; b_e = W + 75 n_s",
                   f"{_n(W, 0)} - {150 * ns}; {_n(W, 0)} + {75 * ns}", f"{_n(loaded, 0)}; {_n(breadth, 0)}", "mm")
        sheet.step(f"{REF}, Cl. 33.2", "Load per metre of the effective breadth, as a fraction of the load per metre width", "rho = W_l / b_e",
                   f"{_n(loaded, 0)} / {_n(breadth, 0)}", rho, "", 4)
    sheet.step(f"{REF}, Cl. 33.3", "Waist: the least thickness perpendicular to the soffit; the landings as thick (interpretation 173)", "t",
               "entered" if inp.waist_mm is not None else "the least that passes, in 10 mm steps", t, "mm", 0)

    # ------------------------------------------------------------------ 3. loads
    sheet.section("3. Loads (per square metre of plan)")
    sheet.step("IS 875 (Part 1):1987", "Waist on plan (interpretation 174)", "g_w = gamma t sqrt(R^2 + T^2) / T",
               f"{_n(inp.unit_weight_kn_m3, 0)} x {_n(t / 1000, 3)} / {_n(g.cos, 4)}", g_w, "kN/m2", 3)
    sheet.step("IS 875 (Part 1):1987", "Steps on plan", "g_s = gamma_s R / 2", f"{_n(inp.step_unit_weight_kn_m3, 0)} x {_n(g.R / 1000, 3)} / 2",
               g_s, "kN/m2", 3)
    sheet.step("Input", "Finishes and imposed load", "g_fin, q_k", "", f"{_n(inp.finishes_kn_m2, 2)}, {_n(q, 2)}", "kN/m2")
    sheet.step("Statics", "Flight, dead load", "g_f = g_w + g_s + g_fin", f"{_n(g_w, 3)} + {_n(g_s, 3)} + {_n(inp.finishes_kn_m2, 2)}", g_f, "kN/m2", 3)
    has_landing = any(kind == "landing" for _, _, kind in g.segments)
    if has_landing:
        sheet.step("IS 875 (Part 1):1987", "Landing, dead load", "g_l = gamma t + g_fin",
                   f"{_n(inp.unit_weight_kn_m3, 0)} x {_n(t / 1000, 3)} + {_n(inp.finishes_kn_m2, 2)}", g_l, "kN/m2", 3)
    rho_s = f" x {_n(rho, 4)}" if ns else ""
    sheet.step(f"{REF}, Table 18", "Design load on the flight" + (", per metre of the effective breadth" if ns else ""),
               "w_f = gamma_f (g_f + q_k)" + (" rho" if ns else ""), f"{_n(inp.load_factor)} x ({_n(g_f, 3)} + {_n(q, 2)}){rho_s}", w_f, "kN/m2", 3)
    if has_landing:
        if share < 1.0:
            sheet.step(f"{REF}, Cl. 33.2", "Open well: the landings, common to two flights at right angles, carry half their load each way",
                       "", "", share, "", 2)
        elif share > 1.0:
            sheet.step("Interpretation 180", "The landing is wider than the flight: the flight carries its own strip of it and a further e",
                       "k_l = (W_l + e) / W_l", f"({_n(loaded, 0)} + {_n(landing_extra_mm, 0)}) / {_n(loaded, 0)}", share, "", 4)
        factor_eq = " x 0.5" if share < 1 else (" k_l" if share > 1 else "")
        factor_sub = " x 0.5" if share < 1 else (f" x {_n(share, 4)}" if share > 1 else "")
        sheet.step(f"{REF}, Table 18", "Design load on the landings", "w_l = gamma_f (g_l + q_k)" + factor_eq + (" rho" if ns else ""),
                   f"{_n(inp.load_factor)} x ({_n(g_l, 3)} + {_n(q, 2)}){factor_sub}{rho_s}", w_l, "kN/m2", 3)

    # ------------------------------------------------------------------ 4. analysis
    sheet.section("4. Moments and shears (simply supported)")
    parts = "; ".join(f"{'w_f' if kind == 'flight' else 'w_l'} from {_n(a / 1000, 3)} to {_n(b / 1000, 3)} m" for a, b, kind in g.segments if b > a)
    sheet.step("Statics", "Reaction at the bottom: the moments of the loads about the top end", "R_A = sum w l (L - x_bar) / L", parts, an.ra, "kN/m", 2)
    sheet.step("Statics", "Reaction at the top", "R_B = sum w l - R_A", "", an.rb, "kN/m", 2)
    sheet.step("Statics", "Point of zero shear, from the bottom end of the span", "x_0", "", an.x0, "m", 3)
    sheet.step("Statics", "Largest moment", "M_u = M(x_0)", "", an.mu, "kN m/m", 2)
    if g.faces is not None:
        sheet.step(f"{REF}, Cl. 22.6.2.1", "Shear at d from the face of each support (interpretation 175)", "V_u = max(V(w/2 + d), V(L - w/2 - d))",
                   f"{_n(va, 2)}, {_n(vb, 2)}", vu, "kN/m", 2)
    else:
        sheet.step("Statics", "Shear at the ends of the span, on the landings (interpretation 175)", "V_u = max(R_A, R_B)", "", vu, "kN/m", 2)

    # ------------------------------------------------------------------ 5. flexure
    sheet.section("5. Flexure (per metre width)")
    sheet.step("Selected" if inp.bar_dia_mm is None else "Input", "Main bars", "d_b", "", dia, "mm", 0)
    sheet.check("dia_max", f"{REF}, Cl. 26.5.2.2", "Bar diameter not more than one-eighth of the waist", "d_b", max(dia, dist.dia), "<=", "t/8", t / 8, "mm", 1)
    sheet.step(f"{REF}, Cl. 33.3", "Effective depth, normal to the soffit", "d = t - c - d_b/2", f"{_n(t, 0)} - {_n(cover, 0)} - {dia}/2", d, "mm", 1)
    sheet.check("flexure", f"{REF}, Annex G-1.1(c)", "Moment within the singly reinforced section's limit", "M_u", an.mu, "<=", "M_u,lim", mu_lim, "kN m/m", 2)
    sheet.step(f"{REF}, Annex G-1.1(b)", f"Steel for M_u = {_n(an.mu)} kN m/m", "A_s = 0.5 (f_ck/f_y) [1 - sqrt(1 - 4.6 M / (f_ck b d^2))] b d",
               f"d = {_n(d, 1)}", as_flex, "mm2/m", 0)
    sheet.step(f"{REF}, Cl. 26.5.2.1", f"Minimum steel ({'0.15' if fy <= 250 else '0.12'} percent of b t)", "A_s,min", "", as_min, "mm2/m", 0)
    if main.spacing < for_area.spacing:
        sheet.step("Selected", f"Main bars: T{dia} at {main.spacing:.0f} mm, closed up from {for_area.spacing:.0f} mm for the deflection "
                   "(interpretation 179)", "A_s,prov", "", main.area, "mm2/m", 0)
    else:
        sheet.step("Selected", f"Main bars: T{dia} at {main.spacing:.0f} mm", "A_s,prov", "", main.area, "mm2/m", 0)
    sheet.check("as_main", f"{REF}, Annex G-1.1(b)", "Main bars: steel provided", "A_s,req", as_req, "<=", "A_s,prov", main.area, "mm2/m", 0)
    sheet.check("s_main", f"{REF}, Cl. 26.3.3(b)", "Main bars: spacing", "s", main.spacing, "<=", "min(3d, 300)", s_max, "mm", 0)
    sheet.step("Selected", f"Distribution bars across the flight (interpretation 179): T{dist.dia} at {dist.spacing:.0f} mm, d = {_n(d_dist, 1)}",
               "A_d,prov", "", dist.area, "mm2/m", 0)
    sheet.check("as_dist", f"{REF}, Cl. 26.5.2.1", "Distribution bars: minimum steel", "A_s,min", as_min, "<=", "A_d,prov", dist.area, "mm2/m", 0)
    sheet.check("s_dist", f"{REF}, Cl. 26.3.3(b)", "Distribution bars: spacing", "s_d", dist.spacing, "<=", "min(5d, 450)", s_max_dist, "mm", 0)
    if top_bars is not None:
        sheet.step(f"{REF}, Annex D-1.6", "Top bars at each support, the rule for slabs applied as practice: half the mid-span steel, 0.1 of "
                   "the span from the face (interpretation 176)", "A_t = 0.5 A_s,req", f"0.5 x {_n(as_req, 0)}", as_top, "mm2/m", 0)
        sheet.step("Selected", f"Top bars: T{dia} at {top_bars.spacing:.0f} mm", "A_t,prov", "", top_bars.area, "mm2/m", 0)
        sheet.check("as_top", f"{REF}, Annex D-1.6", "Top bars at the supports (applied as practice): steel provided", "A_t", as_top, "<=", "A_t,prov",
                    top_bars.area, "mm2/m", 0)
        sheet.check("s_top", f"{REF}, Cl. 26.3.3(b)", "Top bars: spacing", "s", top_bars.spacing, "<=", "min(3d, 300)", s_max, "mm", 0)
    sheet.check("s_min", f"{REF}, Cl. 26.3.2(a)", "Clear distance between the main bars", "s - d_b", main.spacing - dia, ">=", "s_min",
                is456.min_clear_bar_spacing_horizontal(dia, inp.max_aggregate_mm), "mm", 0, ratio=False)

    # ------------------------------------------------------------------ 6. shear
    sheet.section("6. Shear")
    sheet.step(f"{REF}, Cl. 40.1", "Nominal shear stress", "tau_v = V_u / (b d)", f"{_n(vu)} x 10^3 / (1000 x {_n(d, 1)})", tau_v, "N/mm2", 3)
    sheet.step(f"{REF}, Table 19", "Shear strength of concrete with the main bars", "tau_c", f"p_t = {_n(pt, 3)} %", tc, "N/mm2", 3)
    sheet.step(f"{REF}, Cl. 40.2.1.1", "Factor for solid slabs by overall depth", "k", f"t = {_n(t, 0)} mm", k, "", 2)
    sheet.check("shear", f"{REF}, Cl. 40.2.1.1", "Shear without shear reinforcement", "tau_v", tau_v, "<=", "k tau_c", k * tc, "N/mm2", 3)
    sheet.check("shear_max", f"{REF}, Cl. 40.2.3.1", "Nominal shear stress in a slab not more than half of Table 20",
                "tau_v", tau_v, "<=", "tau_c,max / 2", is456.tau_c_max(fck) / 2.0, "N/mm2", 3)

    # ------------------------------------------------------------------ 7. deflection
    sheet.section("7. Deflection")
    sheet.step(f"{REF}, Cl. 23.2.1(a)", "Basic span to effective depth ratio, simply supported, on the horizontal span (interpretation 175)", "", "", 20, "", 0)
    if span_factor != 1.0:
        sheet.step(f"{REF}, Cl. 23.2.1(b)", "Reduction for spans above 10 m", "10 / L", f"10 / {_n(L, 2)}", span_factor, "", 3)
    sheet.step(f"{REF}, Fig. 4", "Modification factor for tension steel", "k_t", f"f_s = {_n(fs, 1)} N/mm2, p_t = {_n(pt, 3)} %", kt, "", 3)
    sheet.check("deflection", f"{REF}, Cl. 23.2.1", "Span to effective depth", "L / d", g.span / d, "<=", "allowable", allow, "", 2)

    # ------------------------------------------------------------------ 8. detailing
    sheet.section("8. Detailing")
    sheet.step(f"{REF}, Cl. 26.2.1", f"Development length of T{dia} at 0.87 f_y", "L_d = d_b 0.87 f_y / (4 tau_bd)", "", ld, "mm", 0)
    if g.faces is not None:
        how = "with a 90 degree bend up at the end, its straight part plus 8 d_b (Cl. 26.2.2.1(b))" if bend else "straight"
        sheet.step(f"{REF}, Cl. 26.2.3.3(a)", f"Bottom bars into each support: the support's width less the cover, {how} (interpretation 178)",
                   "A_anc", f"w - c = {_n(g.w - cover, 0)}", avail, "mm", 0)
        for end, label in (("bottom", "bottom"), ("top", "top")):
            sheet.check(f"anchor_{end}", f"{REF}, Cl. 26.2.3.3(a)", f"Bottom bars beyond the face of the {label} support", "L_d / 3", need, "<=",
                        "A_anc", anchors[end], "mm", 0)
    else:
        for end in ("bottom", "top"):
            sheet.check(f"anchor_{end}", f"{REF}, Cl. 26.2.3.3(a)", f"Bars beyond the end of the span, to the {end} landing's far edge (interpretation 178)",
                        "L_d / 3", need, "<=", "L - c - e", anchors[end], "mm", 0)
    if g.lb > 0:
        sheet.step("Interpretation 177", "At the convex kink of the soffit, below the first riser, the bottom bars run on round it along the landing", "", "", "", "")
    if kinks is not None:
        sheet.step("Interpretation 177", "At the re-entrant kink of the soffit, below the top landing, the flight's bars and the landing's cross: each "
                   "runs on straight to the other face, then along it, to L_d past the kink", "", f"h = t - 2c = {_n(t - 2 * cover, 0)}", "", "")
        sheet.check("kink_flight", f"{REF}, Cl. 26.2.1", "Flight's bars past the kink, into the top landing", "L_d", ld, "<=", "room", kinks[0], "mm", 0)
        sheet.check("kink_landing", f"{REF}, Cl. 26.2.1", "Top landing's bars past the kink, into the flight", "L_d", ld, "<=", "room", kinks[1], "mm", 0)

    # ------------------------------------------------------------------ 9, 10. the landings spanning across
    landings: dict[str, dict[str, Any]] | None = None
    if inp.support == "landings_across":
        w_own = inp.load_factor * (g_l + q)
        landings = {}
        for number, (end, reaction_r) in enumerate((("bottom", an.ra), ("top", an.rb)), start=9):
            lx = landing_of(inp, end, number, t, cover, main, reaction_r, breadth, w_own, g_l)
            if lx is None:
                return None
            sheet.sections.append(lx.section)
            landings[end] = lx.r

    r = {
        "g": g, "cover": cover, "dia": dia, "d": d, "d_dist": d_dist, "rho": rho, "loaded": loaded, "breadth": breadth, "share": share,
        "g_w": g_w, "g_s": g_s, "g_f": g_f, "g_l": g_l, "w_f": w_f, "w_l": w_l, "an": an, "mu_lim": mu_lim, "va": va, "vb": vb, "vu": vu,
        "as_flex": as_flex, "as_min": as_min, "as_req": as_req, "s_max": s_max, "main": main, "dist": dist, "s_max_dist": s_max_dist,
        "as_top": as_top, "top": top_bars, "tau_v": tau_v, "pt": pt, "tau_c": tc, "k": k, "fs": fs, "kt": kt, "allow": allow,
        "span_factor": span_factor, "ld": ld, "need": need, "bend": bend, "anchors": anchors, "kinks": kinks, "ns": ns,
        "landings": landings,
    }
    return Trial(sheet, r)


def stair_sections(sheet: CalcSheet, k: int, trial: Trial, waist_basis: str, start: int) -> int:
    """Flight k's sheet within a stair's, after its materials: the sections numbered on from ``start``, their titles led by the flight,
    its checks' ids prefixed f1_, f2_, ... and its waist's basis the stair's. Returns the next section's number."""
    num = start
    for sec in trial.sheet.sections[1:]:
        title = sec.title.split(". ", 1)[1]
        items: list[Step | Check] = []
        for it in sec.items:
            if isinstance(it, Check):
                items.append(replace(it, id=f"f{k}_{it.id}"))
            elif it.title.startswith("Waist:"):
                items.append(replace(it, sub=waist_basis))
            else:
                items.append(it)
        sheet.sections.append(Section(f"{num}. Flight {k}: {title[0].lower()}{title[1:]}", items))
        num += 1
    return num


def _dias(inp: StaircaseInput, t: float) -> list[int]:
    return [inp.bar_dia_mm] if inp.bar_dia_mm else [d for d in SLAB_BAR_DIAMETERS if d <= sl.max_bar_diameter(t)]


def first_fit(inp: StaircaseInput, t: float, landing_extra_mm: float = 0.0) -> Trial | None:
    """At waist t, the smallest bar 100 mm apart or more at the spacing its area needs; None where none fits."""
    trials = (evaluate(inp, t, dia, PRACTICAL_MIN_SPACING, close_up=False, landing_extra_mm=landing_extra_mm) for dia in _dias(inp, t))
    return next((x for x in trials if x is not None), None)


def waists(inp: StaircaseInput) -> list[float]:
    if inp.waist_mm is not None:
        return [inp.waist_mm]
    n = int(round((MAX_WAIST - MIN_WAIST) / STEP))
    return [MIN_WAIST + STEP * i for i in range(n + 1)]


def select(inp: StaircaseInput, landing_extra_mm: float = 0.0) -> tuple[Trial | None, bool]:
    """The design shown, and whether it passes every check (interpretation 179).

    * Waist blank: the least, from 100 mm in 10 mm steps, at which the smallest bar 100 mm apart or more, at the spacing its area
      needs, passes every check.
    * Waist entered, or no waist passes so: the least waist, and at it the smallest bar, that passes with its bars closed up for the
      deflection, not below 100 mm, then not below 75 mm.
    * Nothing passes: of the bars closed up to 75 mm at every waist, the design with the fewest failing checks, the thinnest first.
    """
    if inp.waist_mm is None:
        for t in waists(inp):
            tr = first_fit(inp, t, landing_extra_mm)
            if tr is not None and not tr.fails():
                return tr, True
    tried: list[Trial] = []
    for floor in (PRACTICAL_MIN_SPACING, ABSOLUTE_MIN_SPACING):
        for t in waists(inp):
            for dia in _dias(inp, t):
                tr = evaluate(inp, t, dia, floor, landing_extra_mm=landing_extra_mm)
                if tr is None:
                    continue
                if not tr.fails():
                    return tr, True
                if floor == ABSOLUTE_MIN_SPACING:
                    tried.append(tr)
    if not tried:
        return None, False
    return min(tried, key=lambda tr: (len(tr.fails()), tr.r["g"].t, tr.r["dia"])), False


def design_staircase(inp: StaircaseInput) -> dict[str, Any]:
    from app.modules.structural.domain import staircase_detailing

    chosen, passed = select(inp)
    if chosen is None:
        sheet = CalcSheet()
        t = waists(inp)[-1]
        bars = f"T{inp.bar_dia_mm} bars do not carry" if inp.bar_dia_mm else "no bar size carries"
        fix = ("a larger bar, " if inp.bar_dia_mm else "") + (
            "a thicker waist or a higher grade." if inp.waist_mm is not None else "a shorter span or another support.")
        return _stopped(sheet, f"At a waist of {t:.0f} mm {bars} the moment at 75 mm or more without compression steel: try {fix}")
    sheet, r = chosen.sheet, chosen.r
    g: Geometry = r["g"]
    an: Analysis = r["an"]
    main: Bars = r["main"]
    dist: Bars = r["dist"]

    if not passed:
        if inp.waist_mm is not None:
            sheet.flag("warning", "The waist entered does not pass every check; leave it blank for the least that does.")
        else:
            sheet.flag("warning", f"No waist up to {MAX_WAIST:.0f} mm passes every check; the sheet shows {g.t:.0f} mm, with the fewest failures.")
    if main.spacing < PRACTICAL_MIN_SPACING:
        sheet.flag("warning", "The main bars are closer than 100 mm: consider a thicker waist.")
    two_r_t = 2.0 * g.R + g.T
    if not COMFORT[0] <= two_r_t <= COMFORT[1]:
        sheet.flag("info", f"2R + T = {two_r_t:.0f} mm, outside the usual {COMFORT[0]:.0f} to {COMFORT[1]:.0f} mm of a comfortable stair; check the "
                           "riser and tread against the building rules that apply.", "Practice")
    if inp.support == "landings_across":
        lb, lt = r["landings"]["bottom"], r["landings"]["top"]
        sheet.flag("info", f"The landings span across the flight (Cl. 33.1(b)), each designed as a slab carrying its own load and the flight's "
                           f"reaction: design the walls or beams at their sides for {lb['side']:.2f} kN/m along the bottom landing and "
                           f"{lt['side']:.2f} kN/m along the top (factored).", f"{REF}, Cl. 33.1")
    elif inp.support == "beams":
        sheet.flag("info", f"Design the beams at the risers for the flight's reactions, {an.ra:.2f} kN/m at the bottom and {an.rb:.2f} kN/m at the "
                           "top (factored), with the landings they carry.", f"{REF}, Cl. 33.1")
    if r["ns"]:
        sheet.flag("info", f"The sides built into the walls must be embedded at least {BUILT_IN_DEPTH:.0f} mm (Cl. 33.2).", f"{REF}, Cl. 33.2")
    sheet.flag("info", ("The flight is designed as a simply supported slab; its top bars at the supports are nominal, for the restraint a beam "
                        "or wall gives." if g.faces is not None else "The flight is designed as a slab simply supported on the landings, and each "
                        "landing as a slab simply supported at its sides; their top bars there are nominal.")
               + " The steps are unreinforced, cast on the waist.")

    reinforcement = reinforcement_of(inp, r)
    bbs = staircase_detailing.bar_schedule(inp, reinforcement)
    quantities = staircase_detailing.quantities(inp, reinforcement, bbs)
    drawing = staircase_detailing.drawing(inp, reinforcement)

    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    top_bars: Bars | None = r["top"]
    key_results = [
        {"label": "Waist", "sym": "t", "value": round(g.t, 0), "unit": "mm", "dp": 0},
        {"label": "Effective span", "sym": "L", "value": round(g.span, 0), "unit": "mm", "dp": 0},
        {"label": "Design moment", "sym": "M_u", "value": round(an.mu, 2), "unit": "kN m/m", "dp": 2},
        {"label": "Main bars", "sym": "", "value": f"T{r['dia']} @ {main.spacing:.0f}", "unit": "", "dp": 0},
        {"label": "Distribution", "sym": "", "value": f"T{dist.dia} @ {dist.spacing:.0f}", "unit": "", "dp": 0},
        *([{"label": "Top bars at supports", "sym": "", "value": f"T{r['dia']} @ {top_bars.spacing:.0f}", "unit": "", "dp": 0}] if top_bars else []),
        *([{"label": "Landings, bars across", "sym": "", "value": ", ".join(
            f"T{x['bars'].dia} @ {x['bars'].spacing:.0f}" for x in (r["landings"]["bottom"], r["landings"]["top"])), "unit": "", "dp": 0}]
          if r["landings"] else []),
        {"label": "Reactions R_A, R_B", "sym": "", "value": f"{an.ra:.1f}, {an.rb:.1f}", "unit": "kN/m", "dp": 0},
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
        {"label": "Concrete", "sym": "", "value": quantities["concrete_m3"], "unit": "m3", "dp": 3},
    ]
    return {
        "element_type": ELEMENT_TYPE,
        "engine_version": ENGINE_VERSION,
        "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok",
        "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok),
        "checks_total": len(checks),
        "max_utilisation": max(utils) if utils else None,
        "key_results": key_results,
        "data": data_of(r),
        "reinforcement": reinforcement,
        "sheet": sheet.to_dict(),
        "bbs": bbs,
        "quantities": quantities,
        "drawing": drawing,
        "charts": [],
    }


def reinforcement_of(inp: StaircaseInput, r: dict[str, Any]) -> dict[str, Any]:
    """What the detailing reads: the geometry, cover and bars of a chosen design."""
    g: Geometry = r["g"]
    main: Bars = r["main"]
    dist: Bars = r["dist"]
    return {
        "geometry": asdict(g), "cover": r["cover"], "dia": r["dia"], "spacing": main.spacing, "area": round(main.area, 1),
        "dist_dia": dist.dia, "dist_spacing": dist.spacing, "top_spacing": r["top"].spacing if r["top"] else None,
        "ld": r["ld"], "bend": r["bend"], "width": inp.width_mm, "sides": r["ns"], "extent": slab_extent(g),
        "landings": {end: {"dia": x["bars"].dia, "spacing": x["bars"].spacing, "top_spacing": x["top"].spacing, "bend": x["bend"],
                           "span": x["span"], "support": x["support"], "length": x["length"]} for end, x in r["landings"].items()}
        if r.get("landings") else None,
    }


def data_of(r: dict[str, Any]) -> dict[str, Any]:
    """The figures of a chosen design, for the result's data."""
    g: Geometry = r["g"]
    an: Analysis = r["an"]
    main: Bars = r["main"]
    dist: Bars = r["dist"]
    top_bars: Bars | None = r["top"]
    kinks = r["kinks"]
    return {
        "t": g.t, "dia": r["dia"], "cover": r["cover"], "theta_deg": round(math.degrees(g.theta), 6), "going": g.going, "rise": g.rise,
        "span": round(g.span, 3), "xk1": round(g.xk1, 3), "xk2": round(g.xk2, 3), "eb": round(g.eb, 3), "et": round(g.et, 3),
        "rho": round(r["rho"], 6), "share": r["share"],
        "g_w": round(r["g_w"], 6), "g_s": round(r["g_s"], 6), "g_f": round(r["g_f"], 6), "g_l": round(r["g_l"], 6),
        "w_f": round(r["w_f"], 6), "w_l": round(r["w_l"], 6),
        "ra": round(an.ra, 6), "rb": round(an.rb, 6), "x0": round(an.x0, 6), "mu": round(an.mu, 6), "mu_lim": round(r["mu_lim"], 6),
        "va": round(r["va"], 6), "vb": round(r["vb"], 6), "vu": round(r["vu"], 6), "d": round(r["d"], 3), "d_dist": round(r["d_dist"], 3),
        "as_flex": round(r["as_flex"], 4), "as_min": round(r["as_min"], 4), "as_req": round(r["as_req"], 4),
        "spacing": main.spacing, "as_prov": round(main.area, 4), "s_max": r["s_max"],
        "dist_dia": dist.dia, "dist_spacing": dist.spacing, "dist_area": round(dist.area, 4), "s_max_dist": r["s_max_dist"],
        "as_top": round(r["as_top"], 4), "top_spacing": top_bars.spacing if top_bars else None,
        "tau_v": round(r["tau_v"], 6), "pt": round(r["pt"], 6), "tau_c": round(r["tau_c"], 6), "k": round(r["k"], 6),
        "fs": round(r["fs"], 6), "kt": round(r["kt"], 6), "defl_ratio": round(g.span / r["d"], 6), "defl_allow": round(r["allow"], 6),
        "ld": round(r["ld"], 4), "anchor_need": round(r["need"], 4), "anchor_bottom": round(r["anchors"]["bottom"], 4),
        "anchor_top": round(r["anchors"]["top"], 4), "bend": r["bend"],
        "kink_flight": round(kinks[0], 4) if kinks else None, "kink_landing": round(kinks[1], 4) if kinks else None,
        "landings": {end: _landing_data(x) for end, x in r["landings"].items()} if r.get("landings") else None,
    }


def _landing_data(x: dict[str, Any]) -> dict[str, Any]:
    bars: Bars = x["bars"]
    return {
        "length": x["length"], "e": round(x["e"], 3), "reaction": round(x["reaction"], 6), "w_own": round(x["w_own"], 6), "p": round(x["p"], 6),
        "w": round(x["w"], 6), "d": round(x["d"], 3), "span": round(x["span"], 3), "mu": round(x["mu"], 6), "mu_lim": round(x["mu_lim"], 6),
        "as_flex": round(x["as_flex"], 4), "as_min": round(x["as_min"], 4), "as_req": round(x["as_req"], 4), "s_max": x["s_max"],
        "dia": bars.dia, "spacing": bars.spacing, "as_prov": round(bars.area, 4), "as_top": round(x["as_top"], 4),
        "top_spacing": x["top"].spacing, "d_along": round(x["d_along"], 3), "s_max_dist": x["s_max_dist"], "vu": round(x["vu"], 6),
        "tau_v": round(x["tau_v"], 6), "pt": round(x["pt"], 6), "tau_c": round(x["tau_c"], 6), "k": round(x["k"], 6), "fs": round(x["fs"], 6),
        "kt": round(x["kt"], 6), "defl_ratio": round(x["span"] / x["d"], 6), "defl_allow": round(x["allow"], 6), "ld": round(x["ld"], 4),
        "anchor_need": round(x["need"], 4), "anchor": round(x["anchor"], 4), "bend": x["bend"], "side": round(x["side"], 6),
    }


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped", "stop_message": message,
        "checks_passed": sum(1 for c in sheet.checks() if c.ok), "checks_total": len(sheet.checks()), "max_utilisation": None, "key_results": [],
        "data": {}, "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }
