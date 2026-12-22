"""RCC stair spanning across: each step, with its share of the waist, spans across the flight, to IS 456:2000.

The flight has n risers of R and n - 1 treads of T, W wide; its n - 1 steps are designed (the last riser is the edge of the landing
or floor above). The flight is a slab inclined at theta spanning across, horizontally (interpretation 196):

* between walls or stringer beams at both sides, simply supported, over the effective span of Cl. 22.2(a), the clear width plus d
  or between the supports' centres, whichever is less; its bars at the bottom of the waist;
* or as a cantilever from a wall or beam at one side, the other free, over its length plus d/2 (Cl. 22.2(c)); its bars at the top,
  under the treads, run into the support and bent down there.

Each step's vertical load w is resolved: w cos(theta), perpendicular to the flight, bends the step about an axis parallel to the slope;
w sin(theta), in the flight's plane, is carried by the flight as a member as deep as its length and is not examined. The step's
section is s = sqrt(R^2 + T^2) wide along the slope:

* between walls the compression is at the stepped top, in the steps' triangles, which taper to nothing; their strength is left out
  and the waist alone, s by t, is designed, its bars at the soffit;
* for a cantilever the compression is at the soffit across the whole s and the bars are under the treads; the section is the
  rectangle s wide of the step's mean depth t + R cos(theta) / 2, and the depth to the bars is taken at their centroid, mid-tread.

The loads per step, per metre across: the step and its waist, gamma (R T / 2 + t s), the finishes and the imposed load on T
(interpretation 197). Checks: flexure (Annex G-1.1), the least steel of the section, bar size and spacing (Cl. 26.5.2, 26.3.3), shear
without shear reinforcement with the slabs' factor k at d from the face of a support, or at the face of a cantilever's (Cl. 22.6.2.1,
40.2.1), deflection by Cl. 23.2.1 (20 for a simply supported span, 7 for a cantilever), the bars into the supports (Cl. 26.2.3.3(a);
Cl. 26.2.1 for a cantilever), and the distribution bars along the flight (Cl. 26.5.2.1, 26.3.3(b)(2)). The reactions on the walls or
beams, per metre along them, are given for their design (interpretation 198).

The waist is the least from 80 mm in 10 mm steps at which a bar of 8 to 16 mm, the smallest, passes with the fewest bars a step.

Worked example (the defaults): 10 risers of 150 and treads of 300, 1200 mm wide between 230 mm walls; finishes 1.0 and imposed
3.0 kN/m2, M25 and Fe 415, moderate exposure. tests/handcheck/check_stair_across.py reproduces the results independently.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.engineering import is456
from app.engineering import is456_slabs as sl
from app.engineering.rebar import bar_area, bend_radius
from app.engineering.trace import CalcSheet
from app.modules.structural.domain import footing as iso
from app.modules.structural.domain.footing import BEND_90_VALUE, BEND_LEG_DIAMETERS, bent_value
from app.modules.structural.domain.slab import spacing_for

_f, _n = iso._f, iso._n

ELEMENT_TYPE = "stair_across"
ENGINE_VERSION = "1.0.0"
CODE_BASIS = ("IS 456:2000", "IS 875 (Part 1):1987", "IS 2502:1963")
REF = is456.CODE

BAR_DIAMETERS = (8, 10, 12, 16)
DISTRIBUTION_DIAMETERS = (8, 10)
MAX_BARS_PER_STEP = 4
PRACTICAL_MIN_SPACING = 100.0  # mm: the distribution bars
STEP = 10.0  # the waist in 10 mm steps
MIN_WAIST = 80.0
MAX_WAIST = 250.0
MAX_CANTILEVER = 2000.0
LEG_STEP = 50.0  # a cantilever's leg down into its support, in 50 mm steps
COMFORT = (550.0, 700.0)  # 2R + T, mm: the usual range for a comfortable stair (practice)
BASIC = {"walls": 20.0, "cantilever": 7.0}  # Cl. 23.2.1: span / d, simply supported and cantilever
STRUCTURAL_ONLY = ("grade", "cover")

SUPPORT_LABELS = {
    "walls": "Walls or stringer beams at both sides: each step simply supported",
    "cantilever": "A wall or beam at one side: each step a cantilever",
}


class StairAcrossInput(BaseModel):
    """Everything the engine reads. Lengths in mm, loads in kN/m2 of plan, unit weights in kN/m3."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("ST1", "Flight mark", "Member", min_length=1, max_length=40)
    width_mm: float = _f(1200, "Width of the flight W", "Member", "mm", ge=600, le=3000,
                         description="Clear, between the walls or beams; for a cantilever, from the support's face to the free end")

    risers: int = _f(10, "Risers in the flight n", "Steps", "", ge=2, le=25,
                     description="The flight's n - 1 steps each span across; the last riser is the edge of the landing or floor above")
    riser_mm: float = _f(150, "Riser R", "Steps", "mm", ge=100, le=250)
    tread_mm: float = _f(300, "Tread T", "Steps", "mm", ge=200, le=400, description="The going of one step")

    support: Literal["walls", "cantilever"] = _f("walls", "Support of the steps", "Supports", labels=SUPPORT_LABELS)
    support_width_mm: float = _f(230, "Width of the supports", "Supports", "mm", ge=100, le=600,
                                 description="The walls or beams the steps bear on; for a cantilever, the one it is built into")

    waist_mm: float | None = _f(None, "Waist t", "Size", "mm", ge=60, le=250,
                                description="Thickness perpendicular to the soffit. Blank: the least that passes, in 10 mm steps from 80 mm")

    finishes_kn_m2: float = _f(1.0, "Finishes", "Loading", "kN/m2", ge=0, le=10, description="Characteristic, per square metre of plan")
    live_load_kn_m2: float = _f(3.0, "Imposed load", "Loading", "kN/m2", ge=0, le=20,
                                description="Per square metre of plan, IS 875 (Part 2): 3.0 for the stairs of dwellings, more for public buildings")
    unit_weight_kn_m3: float = _f(25, "Unit weight of concrete", "Loading", "kN/m3", ge=20, le=30,
                                  description="The steps and the waist, cast as one (IS 875 (Part 1))")
    load_factor: float = _f(1.5, "Load factor", "Loading", "", ge=1.0, le=2.0, description="On dead and imposed load, Table 18")

    fck: Literal[20, 25, 30, 35, 40, 45, 50, 55] = _f(25, "Concrete grade", "Materials", "N/mm2", labels={str(g): f"M{g}" for g in is456.CONCRETE_GRADES})
    fy: Literal[250, 415, 500, 550] = _f(415, "Steel", "Materials", "N/mm2", labels={str(g): f"Fe {g}" for g in is456.STEEL_GRADES})
    exposure: Literal["mild", "moderate", "severe", "very_severe", "extreme"] = _f(
        "moderate", "Exposure", "Materials", labels={"mild": "Mild", "moderate": "Moderate", "severe": "Severe", "very_severe": "Very severe", "extreme": "Extreme"})
    clear_cover_mm: float | None = _f(None, "Clear cover", "Materials", "mm", ge=15, le=75, description="Blank: Table 16")
    max_aggregate_mm: float = _f(20, "Aggregate size", "Materials", "mm", ge=10, le=40)

    bar_dia_mm: Literal[8, 10, 12, 16] | None = _f(None, "Main bars", "Reinforcement", "mm", description="Blank lets the engine choose")

    @model_validator(mode="after")
    def _consistent(self) -> StairAcrossInput:
        if self.support == "cantilever" and self.width_mm > MAX_CANTILEVER:
            raise ValueError(f"A cantilevered step may be at most {MAX_CANTILEVER:.0f} mm long.")
        return self


# ---------------------------------------------------------------------------------------------------------------- the step

@dataclass(frozen=True)
class Step:
    """One step with its share of the waist, mm."""

    R: float
    T: float
    t: float

    @property
    def s(self) -> float:  # the step's length along the slope, the section's width
        return math.hypot(self.R, self.T)

    @property
    def cos(self) -> float:
        return self.T / self.s

    @property
    def waist_v(self) -> float:  # the waist's vertical thickness
        return self.t / self.cos

    @property
    def area(self) -> float:  # mm2: the step's triangle and the waist below it
        return self.R * self.T / 2.0 + self.t * self.s

    @property
    def mean(self) -> float:  # the mean depth perpendicular to the slope, the area over s
        return self.t + self.R * self.cos / 2.0


def effective_cover(inp: StairAcrossInput) -> float:
    return inp.clear_cover_mm if inp.clear_cover_mm is not None else is456.nominal_cover(inp.exposure)


def depth_of(inp: StairAcrossInput, st: Step) -> float:
    """The overall depth of the section designed (interpretation 196): the waist between walls, the step's mean for a cantilever."""
    return st.t if inp.support == "walls" else st.mean


def effective_depth(inp: StairAcrossInput, st: Step, cover: float, dia: float) -> float:
    """Perpendicular to the slope: between walls the bars at the soffit, d = t - c - phi/2; for a cantilever the bars under the treads,
    their centroid mid-tread, (c + phi/2) below the tread vertically, d = t + R cos / 2 - (c + phi/2) cos."""
    if inp.support == "walls":
        return st.t - cover - dia / 2.0
    return st.mean - (cover + dia / 2.0) * st.cos


def bar_limit(inp: StairAcrossInput, st: Step, cover: float, dia: int) -> int:
    """The most bars a step (interpretation 197): four, at the clear spacing of Cl. 26.3.2, max(phi, a_g + 5), over the slope between
    walls or the tread for a cantilever; under a tread each bar has T/n and the first is clear of the riser below by the cover."""
    gap = dia + max(dia, inp.max_aggregate_mm + 5.0)
    if inp.support == "walls":
        return max(1, min(MAX_BARS_PER_STEP, int(st.s / gap + 1e-9)))
    return max(1, min(MAX_BARS_PER_STEP, int(st.T / gap + 1e-9), int(st.T / (2.0 * (cover + dia / 2.0)) + 1e-9)))


def loads(inp: StairAcrossInput, st: Step) -> tuple[float, float, float, float, float]:
    """Per step, per metre across, kN/m: (its own weight, the finishes, the imposed load, the factored total, its part perpendicular
    to the flight)."""
    own = inp.unit_weight_kn_m3 * st.area * 1e-6
    fin = inp.finishes_kn_m2 * st.T / 1000.0
    imp = inp.live_load_kn_m2 * st.T / 1000.0
    wu = inp.load_factor * (own + fin + imp)
    return own, fin, imp, wu, wu * st.cos


def span(inp: StairAcrossInput, d: float) -> float:
    """Cl. 22.2(a): a simply supported span, the clear span plus d or between the supports' centres, whichever is less; Cl. 22.2(c):
    a cantilever, its length to the support's face plus d/2. mm."""
    W, b = inp.width_mm, inp.support_width_mm
    return min(W + d, W + b) if inp.support == "walls" else W + d / 2.0


def actions(inp: StairAcrossInput, wp: float, L: float, d: float) -> tuple[float, float]:
    """Factored moment (kN m) and shear (kN) of one step from the perpendicular load: w L^2 / 8 and the shear at d from the face, or
    w L^2 / 2 and the shear at the face."""
    W = inp.width_mm / 1000.0
    Lm = L / 1000.0
    if inp.support == "walls":
        return wp * Lm ** 2 / 8.0, wp * max(W / 2.0 - d / 1000.0, 0.0)
    return wp * Lm ** 2 / 2.0, wp * W


@dataclass(frozen=True)
class Trial:
    """The step designed at a waist with a bar size: every value the sheet reports."""

    st: Step
    cover: float
    dia: int
    D: float  # the section's overall depth
    d: float
    L: float
    own: float
    fin: float
    imp: float
    wu: float
    wp: float
    mu: float
    vu: float
    mu_lim: float
    as_flex: float
    as_min: float
    as_req: float
    n_max: int
    n: int  # bars a step
    area: float  # provided, a step
    spacing: float  # s / n
    s_max: float
    tau: float
    k: float
    tc: float
    fs: float
    pt: float
    kt: float
    allow: float  # span / d allowed
    ld: float
    need: float
    straight: float
    bend: bool
    leg: float  # a cantilever's leg down into the support; nought between walls
    anchor: float
    dist_dia: int
    dist_s: float
    dist_req: float
    dist_d: float
    dist_s_max: float

    @property
    def ok_flexure(self) -> bool:
        return math.isfinite(self.as_flex)

    def verdicts(self) -> dict[str, bool]:
        f = self.ok_flexure
        return {
            "mulim": f,
            "as": f and self.area >= self.as_req - 1e-9,
            "spacing": f and self.spacing <= self.s_max + 1e-9,
            "bar_size": self.dia <= sl.max_bar_diameter(self.D) + 1e-9,
            "shear": f and self.tau <= self.tc + 1e-12,
            "deflection": f and self.L / self.d <= self.allow * (1 + 1e-9),
            "anchorage": f and self.need <= self.anchor + 1e-9,
            "distribution": self.dist_s <= self.dist_s_max + 1e-9,
        }

    def passes(self) -> bool:
        return all(self.verdicts().values())


def distribution(inp: StairAcrossInput, st: Step, cover: float, dia: int) -> tuple[int, float, float, float, float]:
    """The distribution bars along the flight, the least steel of the waist (Cl. 26.5.2.1), at most 5d or 450 apart (d to them in the
    waist): 8 mm, or 10 mm where 8 mm would be closer than 100 mm. Between walls they lie on the main bars at the soffit; for a
    cantilever they are bent to the steps' profile under the main bars (interpretation 198). (dia, spacing, area, d, s_max)."""
    req = sl.min_steel(1000.0, st.t, float(inp.fy))
    for dd in DISTRIBUTION_DIAMETERS:
        d_dist = st.t - cover - dia - dd / 2.0
        s_max = sl.max_spacing_distribution(d_dist)
        b = spacing_for(req, dd, s_max)
        if b.spacing >= PRACTICAL_MIN_SPACING or dd == DISTRIBUTION_DIAMETERS[-1]:
            return dd, b.spacing, req, d_dist, s_max
    raise AssertionError("unreachable")


def cantilever_leg(need: float, straight: float, dia: int) -> float:
    """The leg down into the support past the bend, in 50 mm steps, at least 12 phi (IS 2502 practice), for the anchorage needed."""
    return math.ceil(max(need - straight - BEND_90_VALUE * dia, BEND_LEG_DIAMETERS * dia) / LEG_STEP - 1e-9) * LEG_STEP


def trial(inp: StairAcrossInput, t: float, dia: int) -> Trial:
    fck, fy = float(inp.fck), float(inp.fy)
    st = Step(inp.riser_mm, inp.tread_mm, t)
    cover = effective_cover(inp)
    D = depth_of(inp, st)
    d = effective_depth(inp, st, cover, dia)
    L = span(inp, d)
    own, fin, imp, wu, wp = loads(inp, st)
    mu, vu = actions(inp, wp, L, d)
    b = st.s
    mu_lim = is456.limiting_moment(fck, fy, b, d) / 1e6
    as_flex = is456.design_rectangular(mu * 1e6, fck, fy, b, d, 0).ast_req if mu <= mu_lim else math.inf
    as_min = sl.min_steel(b, D, fy)
    as_req = max(as_flex, as_min)
    s_max = sl.max_spacing_main(d)
    a = bar_area(dia)
    basic = BASIC[inp.support]
    ld = is456.development_length(dia, fck, fy)
    n_max = bar_limit(inp, st, cover, dia)
    if math.isfinite(as_req):
        n = min(n_max, max(1, math.ceil(as_req / a - 1e-9), math.ceil(b / s_max - 1e-9)))
        while True:  # one bar more a step, within the most, until the deflection passes (interpretation 197)
            area = n * a
            fs = is456.service_steel_stress(fy, as_req, area)
            pt = 100.0 * area / (b * d)
            kt = is456.tension_modification_factor(fs, pt)
            if L / d <= basic * kt * (1 + 1e-9) or n >= n_max:
                break
            n += 1
        tc_base = is456.tau_c(fck, pt)
    else:
        n, area, fs, pt, kt, tc_base = 0, math.nan, math.nan, math.nan, math.nan, math.nan
    spacing = b / n if n else math.nan
    k = sl.shear_factor_k(D)
    tau = vu * 1e3 / (b * d)
    if inp.support == "walls":
        need = ld / 3.0
        straight = inp.support_width_mm - cover
        bend = straight < need - 1e-9
        anchor = bent_value(straight, dia, fy) if bend else straight
        leg = 0.0
    else:
        need = ld * min(as_flex / area, 1.0) if n else ld
        straight = inp.support_width_mm - cover - (bend_radius(dia, fy) + dia)  # to where the bend starts at the far face
        bend = True
        leg = cantilever_leg(need, straight, dia)
        anchor = straight + BEND_90_VALUE * dia + leg
    dd, ds, dreq, dd_d, ds_max = distribution(inp, st, cover, dia)
    return Trial(st, cover, dia, D, d, L, own, fin, imp, wu, wp, mu, vu, mu_lim, as_flex, as_min, as_req, n_max, n, area, spacing, s_max,
                 tau, k, k * tc_base, fs, pt, kt, basic * kt if n else math.nan, ld, need, straight, bend, leg, anchor, dd, ds, dreq, dd_d,
                 ds_max)


def select(inp: StairAcrossInput) -> tuple[Trial | None, bool]:
    """(the trial, whether it passes): the least waist from 80 mm in 10 mm steps, then the smallest bar, that passes; an entered waist
    with the smallest bar that passes, or else the first that needs no compression steel, to report."""
    dias = [inp.bar_dia_mm] if inp.bar_dia_mm else list(BAR_DIAMETERS)
    waists = [float(inp.waist_mm)] if inp.waist_mm is not None else \
        [MIN_WAIST + STEP * i for i in range(int((MAX_WAIST - MIN_WAIST) / STEP + 1e-9) + 1)]
    for t in waists:
        for dia in dias:
            tr = trial(inp, t, dia)
            if tr.passes():
                return tr, True
    if inp.waist_mm is not None:
        for dia in dias:
            tr = trial(inp, float(inp.waist_mm), dia)
            if tr.ok_flexure:
                return tr, False
    return None, False


def reactions(inp: StairAcrossInput, tr: Trial) -> dict[str, float]:
    """On the walls or beams, per metre along them on plan (interpretation 198), service and factored, from the whole vertical load:
    between walls each takes half of each step; a cantilever's support takes the step's shear and its moment at the face."""
    per = 1000.0 / tr.st.T  # steps a metre
    w = tr.own + tr.fin + tr.imp
    W = inp.width_mm / 1000.0
    if inp.support == "walls":
        return {"v": w * W / 2.0 * per, "vu": tr.wu * W / 2.0 * per, "m": 0.0, "mu": 0.0}
    return {"v": w * W * per, "vu": tr.wu * W * per, "m": w * W ** 2 / 2.0 * per, "mu": tr.wu * W ** 2 / 2.0 * per}


# ---------------------------------------------------------------------------------------------------------------- the design

def design_stair_across(inp: StairAcrossInput) -> dict[str, Any]:
    from app.modules.structural.domain import stair_across_detailing as det

    sheet = CalcSheet()
    fck, fy = float(inp.fck), float(inp.fy)
    cover = effective_cover(inp)
    R, T, n_r, W = inp.riser_mm, inp.tread_mm, inp.risers, inp.width_mm
    walls = inp.support == "walls"

    sheet.section("1. Materials and durability")
    sheet.step("Input", "Concrete grade and steel", "f_ck, f_y", "", f"M{inp.fck}, Fe {inp.fy}", "")
    sheet.check("grade", f"{REF}, Table 5", f"Minimum grade for {inp.exposure.replace('_', ' ')} exposure", "f_ck", fck, ">=", "f_ck,min",
                is456.min_grade(inp.exposure), "N/mm2", 0, ratio=False)
    sheet.step("Input" if inp.clear_cover_mm is not None else f"{REF}, Table 16", "Clear cover", "c", "", cover, "mm", 0)
    sheet.check("cover", f"{REF}, Cl. 26.4.2", "Nominal cover for the exposure", "c", cover, ">=", "c_min", is456.nominal_cover(inp.exposure), "mm", 0,
                ratio=False)

    found, ok = select(inp)
    if found is None:
        msg = ("The waist entered needs compression steel with every bar: increase it or leave it blank." if inp.waist_mm is not None else
               f"No waist up to {MAX_WAIST:.0f} mm passes with bars of 8 to 16 mm, at most {MAX_BARS_PER_STEP} a step: shorten the span, "
               "support the steps at both sides, or widen the supports for the bars' anchorage.")
        return _stopped(sheet, msg)
    tr = found
    st = tr.st
    v = tr.verdicts()

    sheet.section("2. The step")
    sheet.step("Input", "Risers and treads of the flight; its steps, each spanning across (interpretation 196)", "n, R, T; n - 1", "",
               f"{n_r}, {_n(R, 0)}, {_n(T, 0)}; {n_r - 1}", "mm")
    sheet.step("Geometry", "Slope of the flight, and the step's length along it, the width of its section", "theta = atan(R / T), s = sqrt(R^2 + T^2)",
               f"atan({_n(R, 0)} / {_n(T, 0)})", f"{_n(math.degrees(math.atan2(R, T)), 2)} deg, {_n(st.s, 1)} mm", "")
    sheet.step("Input" if inp.waist_mm is not None else "Selected", "Waist, perpendicular to the soffit" +
               ("" if inp.waist_mm is not None else ": the least in 10 mm steps from 80 mm at which the step passes"), "t", "", st.t, "mm", 0)
    sheet.step("Geometry", "The step's section: its triangle and the waist below it", "A = R T / 2 + t s",
               f"{_n(R, 0)} x {_n(T, 0)} / 2 + {_n(st.t, 0)} x {_n(st.s, 1)}", st.area, "mm2", 0)
    if walls:
        sheet.step("Interpretation 196", "Section designed: the waist alone, s wide, the steps' triangles above it, in compression and tapering "
                   "to nothing, left out", "b x D = s x t", "", f"{_n(st.s, 1)} x {_n(st.t, 0)}", "mm")
    else:
        sheet.step("Interpretation 196", "Section designed: s wide, of the step's mean depth perpendicular to the slope, the soffit in "
                   "compression across the whole width", "b x D = s x (t + R cos theta / 2)", f"{_n(st.t, 0)} + {_n(R, 0)} x {_n(st.cos, 4)} / 2",
                   f"{_n(st.s, 1)} x {_n(st.mean, 1)}", "mm")

    sheet.section("3. Loads on one step, per metre across")
    sheet.step("IS 875 (Part 1):1987", "The step and its waist", "g_s = gamma A", f"{_n(inp.unit_weight_kn_m3, 1)} x {_n(st.area / 1e6, 5)}",
               tr.own, "kN/m", 3)
    sheet.step("Input", "Finishes on the tread", "g_f = q_f T", f"{_n(inp.finishes_kn_m2, 2)} x {_n(T / 1000, 3)}", tr.fin, "kN/m", 3)
    sheet.step("Input", "Imposed load on the tread (IS 875 (Part 2) for its value)", "q = q_i T", f"{_n(inp.live_load_kn_m2, 2)} x {_n(T / 1000, 3)}", tr.imp,
               "kN/m", 3)
    sheet.step(f"{REF}, Table 18", "Factored load (interpretation 197)", "w_u = gamma_f (g_s + g_f + q)",
               f"{_n(inp.load_factor, 2)} x ({_n(tr.own, 3)} + {_n(tr.fin, 3)} + {_n(tr.imp, 3)})", tr.wu, "kN/m", 3)
    sheet.step("Interpretation 196", "Its part perpendicular to the flight; the part along the slope is carried by the flight in its own "
               "plane", "w_p = w_u cos theta", f"{_n(tr.wu, 3)} x {_n(st.cos, 4)}", tr.wp, "kN/m", 3)

    sheet.section("4. Span and actions")
    if walls:
        sheet.step("Geometry", f"Effective depth of the T{tr.dia} at the soffit", "d = t - c - phi/2", f"{_n(st.t, 0)} - {_n(cover, 0)} - {tr.dia}/2",
                   tr.d, "mm", 1)
        sheet.step(f"{REF}, Cl. 22.2(a)", "Effective span between the walls or beams: the clear width plus d, or between the supports' centres, "
                   "whichever is less", "L = min(W + d, W + w)", f"min({_n(W, 0)} + {_n(tr.d, 1)}, {_n(W, 0)} + {_n(inp.support_width_mm, 0)})",
                   tr.L, "mm", 0)
        sheet.step("Statics", "Factored moment at mid-span", "M_u = w_p L^2 / 8", f"{_n(tr.wp, 3)} x {_n(tr.L / 1000, 4)}^2 / 8", tr.mu, "kN m", 3)
        sheet.step(f"{REF}, Cl. 22.6.2.1", "Factored shear at d from the face of a support", "V_u = w_p (W/2 - d)",
                   f"{_n(tr.wp, 3)} x ({_n(W / 2000, 3)} - {_n(tr.d / 1000, 4)})", tr.vu, "kN", 3)
    else:
        sheet.step("Geometry", f"Effective depth of the T{tr.dia} under the treads, their centroid mid-tread", "d = t + R cos theta / 2 - (c + phi/2) cos theta",
                   f"{_n(st.mean, 1)} - ({_n(cover, 0)} + {tr.dia}/2) x {_n(st.cos, 4)}", tr.d, "mm", 1)
        sheet.step(f"{REF}, Cl. 22.2(c)", "Effective length of the cantilever: to the support's face plus d/2", "L = W + d/2",
                   f"{_n(W, 0)} + {_n(tr.d, 1)}/2", tr.L, "mm", 0)
        sheet.step("Statics", "Factored moment at the support", "M_u = w_p L^2 / 2", f"{_n(tr.wp, 3)} x {_n(tr.L / 1000, 4)}^2 / 2", tr.mu, "kN m", 3)
        sheet.step("Statics", "Factored shear at the support's face (interpretation 197)", "V_u = w_p W", f"{_n(tr.wp, 3)} x {_n(W / 1000, 3)}",
                   tr.vu, "kN", 3)

    sheet.section("5. Bending")
    sheet.check("mulim", f"{REF}, Annex G-1.1(c)", "No compression steel needed", "M_u", tr.mu, "<=", "M_u,lim", tr.mu_lim, "kN m", 3)
    pct = "0.15" if fy <= 250 else "0.12"
    sheet.step(f"{REF}, Annex G-1.1(b), Cl. 26.5.2.1", f"Steel for the moment, and not less than {pct} percent of the section", "A_s,req",
               f"A_s = {_n(tr.as_flex, 1)}, A_s,min = {_n(tr.as_min, 1)}", tr.as_req, "mm2", 1)
    fewest = max(1, math.ceil(tr.as_req / bar_area(tr.dia) - 1e-9), math.ceil(st.s / tr.s_max - 1e-9))
    sheet.step("Selected", f"{tr.n}-T{tr.dia} a step, " + ("at the soffit" if walls else "under the tread") +
               f": the fewest for the area and the spacing{', and more for the deflection' if tr.n > fewest else ''}, at most {tr.n_max} "
               "(the clear spacing of Cl. 26.3.2" + (")" if walls else ", and the first bar clear of the riser below by the cover)"),
               "A_s,prov", "", tr.area, "mm2", 1)
    sheet.check("as", f"{REF}, Cl. 26.5.2.1", "Steel provided", "A_s,req", tr.as_req, "<=", "A_s,prov", tr.area, "mm2", 1)
    sheet.check("spacing", f"{REF}, Cl. 26.3.3(b)(1)", "Spacing of the main bars along the flight", "s / n", tr.spacing, "<=", "min(3d, 300)",
                tr.s_max, "mm", 0)
    sheet.check("bar_size", f"{REF}, Cl. 26.5.2.2", "Bar diameter not more than one-eighth of the section's depth", "phi", tr.dia, "<=", "D / 8",
                sl.max_bar_diameter(tr.D), "mm", 1)

    sheet.section("6. Shear")
    sheet.step(f"{REF}, Cl. 40.2.1.1", "Factor for a solid slab, by its overall depth", "k", f"D = {_n(tr.D, 1)}", tr.k, "", 2)
    sheet.check("shear", f"{REF}, Cl. 40.2.1, Table 19", "Shear without shear reinforcement", "tau_v = V_u / (s d)", tr.tau, "<=", "k tau_c",
                tr.tc, "N/mm2", 3)

    sheet.section("7. Deflection")
    sheet.step(f"{REF}, Cl. 23.2.1, Fig. 4", "Modification factor for the tension steel", "k_t",
               f"f_s = {_n(tr.fs, 1)}, p_t = {_n(tr.pt, 3)}", tr.kt, "", 3)
    sheet.check("deflection", f"{REF}, Cl. 23.2.1", f"Span to effective depth, the basic {BASIC[inp.support]:.0f} for a " +
                ("simply supported span" if walls else "cantilever"), "L / d", tr.L / tr.d, "<=", f"{BASIC[inp.support]:.0f} k_t", tr.allow, "", 2)

    sheet.section("8. The bars at the supports")
    sheet.step(f"{REF}, Cl. 26.2.1", f"Development length of T{tr.dia}", "L_d", "", tr.ld, "mm", 0)
    if walls:
        how = "bent up 90 degrees, with the bend's 8 phi (Cl. 26.2.2.1(b))" if tr.bend else "straight"
        sheet.step(f"{REF}, Cl. 26.2.3.3(a)", f"Bars into each support: its width less the cover, {how}", "A_anc", f"w - c = {_n(tr.straight, 0)}",
                   tr.anchor, "mm", 0)
        sheet.check("anchorage", f"{REF}, Cl. 26.2.3.3(a)", "Bottom bars beyond the face of each support", "L_d / 3", tr.need, "<=", "A_anc", tr.anchor,
                    "mm", 0)
    else:
        sheet.step("IS 2502:1963", "Bars into the support to its far face less the cover, bent down there with a leg of at least 12 phi, in "
                   "50 mm steps (interpretation 198)", "leg", f"w - c - (r + phi) = {_n(tr.straight, 0)} to the bend", tr.leg, "mm", 0)
        sheet.check("anchorage", f"{REF}, Cl. 26.2.1, 26.2.2.1(b)", "Top bars developed beyond the support's face for the stress they carry",
                    "L_d A_s / A_s,prov", tr.need, "<=", "w - c - (r + phi) + 8 phi + leg", tr.anchor, "mm", 0)

    sheet.section("9. Distribution bars")
    sheet.step(f"{REF}, Cl. 26.5.2.1", f"Along the flight, {pct} percent of the waist, " +
               ("on the main bars at the soffit" if walls else "bent to the steps' profile under the main bars (interpretation 198)"),
               "A_s,d", f"t = {_n(st.t, 0)}", tr.dist_req, "mm2/m", 0)
    sheet.check("distribution", f"{REF}, Cl. 26.3.3(b)(2)", f"Distribution bars T{tr.dist_dia} at {tr.dist_s:.0f}", "s", tr.dist_s, "<=",
                "min(5d, 450)", tr.dist_s_max, "mm", 0)

    rx = reactions(inp, tr)
    sheet.section("10. On the supports")
    if walls:
        sheet.step("Statics", "Reaction on each wall or beam, per metre along it on plan, factored (interpretation 198)", "R_u = w_u W / 2 / T",
                   f"service {_n(rx['v'], 2)}", rx["vu"], "kN/m", 2)
    else:
        sheet.step("Statics", "Shear and moment on the wall or beam, per metre along it on plan, factored (interpretation 198)",
                   "V_u = w_u W / T, M_u = w_u W^2 / 2 / T", f"service {_n(rx['v'], 2)} kN/m, {_n(rx['m'], 2)} kN m/m",
                   f"{_n(rx['vu'], 2)}, {_n(rx['mu'], 2)}", "kN/m, kN m/m")

    two_r_t = 2 * R + T
    if not COMFORT[0] <= two_r_t <= COMFORT[1]:
        sheet.flag("info", f"2R + T = {two_r_t:.0f} mm, outside the usual {COMFORT[0]:.0f} to {COMFORT[1]:.0f} mm of a comfortable stair; check the "
                           "building rules.")
    if walls:
        sheet.flag("info", "Each step spans across between the walls or beams; the waist alone is designed, the steps' triangles carried as load "
                           "(interpretation 196). The walls or stringer beams are designed apart, for the reactions given here.")
    else:
        sheet.flag("info", "Each step cantilevers from the wall or beam; the wall or beam is designed apart, for the shear and the moment given "
                           "here, the moment as torsion in a beam. A masonry wall must hold the steps down by the weight above them; no "
                           "concentrated load at the free end is taken (interpretation 198).")
    if not ok:
        sheet.flag("warning", "The waist entered fails a check: increase it, or leave it blank for the engine to choose.")

    reinforcement = reinforcement_of(inp, tr)
    bbs = det.bar_schedule(inp, reinforcement)
    quantities = det.quantities(inp, reinforcement, bbs)
    drawing = det.drawing(inp, reinforcement)
    checks = sheet.checks()
    assert all(c.ok == v[c.id] for c in checks if c.id in v), "the sheet's verdicts and the trial's differ"
    utils = [c.util for c in checks if c.util is not None]
    status_ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    key_results = [
        {"label": "Waist", "sym": "t", "value": round(st.t, 0), "unit": "mm", "dp": 0},
        {"label": "Main bars", "sym": "", "value": reinforcement["main"]["label"], "unit": "", "dp": 0},
        {"label": "Distribution bars", "sym": "", "value": reinforcement["distribution"]["label"], "unit": "", "dp": 0},
        {"label": "Span" if walls else "Cantilever", "sym": "L", "value": round(tr.L, 0), "unit": "mm", "dp": 0},
        {"label": "Moment a step", "sym": "M_u", "value": round(tr.mu, 3), "unit": "kN m", "dp": 3},
        {"label": "On each support" if walls else "On the support", "sym": "V_u", "value": round(rx["vu"], 2), "unit": "kN/m", "dp": 2},
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
        {"label": "Concrete", "sym": "", "value": quantities["concrete_m3"], "unit": "m3", "dp": 3},
    ]
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if status_ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok), "checks_total": len(checks), "max_utilisation": max(utils) if utils else None,
        "key_results": key_results,
        "data": data_of(inp, tr, rx),
        "reinforcement": reinforcement, "sheet": sheet.to_dict(), "bbs": bbs, "quantities": quantities, "drawing": drawing, "charts": [],
    }


def data_of(inp: StairAcrossInput, tr: Trial, rx: dict[str, float]) -> dict[str, Any]:
    st = tr.st
    r6 = {k: round(getattr(tr, k), 6) for k in ("D", "d", "L", "own", "fin", "imp", "wu", "wp", "mu", "vu", "mu_lim", "as_flex", "as_min",
                                                "as_req", "area", "spacing", "s_max", "tau", "k", "tc", "fs", "pt", "kt", "allow", "ld",
                                                "need", "straight", "anchor")}
    return {
        "support": inp.support, "R": st.R, "T": st.T, "t": st.t, "s": round(st.s, 6), "cos": round(st.cos, 8), "area_step": round(st.area, 4),
        "mean": round(st.mean, 6), "cover": tr.cover, "dia": tr.dia, "n_max": tr.n_max, "n": tr.n, "bend": tr.bend, "leg": tr.leg, **r6,
        "dist": {"dia": tr.dist_dia, "s": tr.dist_s, "req": round(tr.dist_req, 4), "d": round(tr.dist_d, 4), "s_max": round(tr.dist_s_max, 4)},
        "reactions": {k: round(x, 6) for k, x in rx.items()},
    }


def reinforcement_of(inp: StairAcrossInput, tr: Trial) -> dict[str, Any]:
    st = tr.st
    return {
        "support": inp.support, "cover": tr.cover, "W": inp.width_mm, "w": inp.support_width_mm, "risers": inp.risers, "R": st.R, "T": st.T,
        "t": st.t, "s": st.s, "cos": st.cos,
        "main": {"dia": tr.dia, "n": tr.n, "bend": tr.bend, "leg": tr.leg, "label": f"{tr.n}-T{tr.dia} a step"},
        "distribution": {"dia": tr.dist_dia, "spacing": tr.dist_s, "label": f"T{tr.dist_dia} @ {tr.dist_s:.0f}"},
    }


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped", "stop_message": message,
        "checks_passed": sum(1 for c in sheet.checks() if c.ok), "checks_total": len(sheet.checks()), "max_utilisation": None, "key_results": [],
        "data": {}, "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }
