"""RCC dog-legged stair (STR-057): two flights side by side, the second returning above the first, and the landing between them at
mid height, designed as one stair.

Each flight spans along its length with its part of the mid landing as one slab (IS 456 Cl. 33.1(c)), from a beam at its floor to
the wall or beam at the landing's far end, and is designed by the staircase engine (STR-022) as it stands, with:

* the riser H / n and the risers of the two flights from the floor-to-floor height;
* the landing over the well between the flights carried half by each flight (interpretation 180);
* one waist for both flights and the landing, the least at which every check passes (interpretation 181);
* the landing's distribution bars across its whole breadth and bars along over the well (interpretation 182), the well's strip
  checked as a slab spanning across the well between the flights (interpretation 183).

Pure Python: no framework imports.
"""

from __future__ import annotations

import dataclasses
import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.engineering import is456
from app.engineering import is456_slabs as sl
from app.engineering.rebar import bar_area
from app.engineering.trace import CalcSheet, Check, Section, Step
from app.modules.structural.domain import staircase as st
from app.modules.structural.domain.slab import Bars

_f, _n = st._f, st._n

ELEMENT_TYPE = "dog_legged_stair"
ENGINE_VERSION = "1.0.0"
CODE_BASIS = st.CODE_BASIS
REF = st.REF

MIN_RISER, MAX_RISER = 100.0, 250.0  # the staircase engine's range
MAX_FLIGHT_RISERS = 25
WELL_SHARE = 0.5  # interpretation 180: each flight carries half the landing over the well
SIDE_LABELS = {"none": "Neither", "outer": "The outer side of each flight"}
COMMON = ("waist_mm", "finishes_kn_m2", "live_load_kn_m2", "unit_weight_kn_m3", "step_unit_weight_kn_m3", "load_factor", "fck", "fy", "exposure",
          "clear_cover_mm", "max_aggregate_mm", "bar_dia_mm")
WAIST_BASIS = {
    "least": "the least at which both flights pass, in 10 mm steps",
    "entered": "entered",
    "thicker": "the thicker of the two flights' designs with the fewest failures",
}


class DogLeggedStairInput(BaseModel):
    """Everything the dog-legged stair engine reads. Lengths in mm, loads in kN/m2 of plan, unit weights in kN/m3."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("DL1", "Stair mark", "Member", min_length=1, max_length=40)
    width_mm: float = _f(1200, "Width of each flight W", "Member", "mm", ge=600, le=3000,
                         description="Clear, to the wall where its outer side is built in")
    gap_mm: float = _f(150, "Well between the flights g", "Member", "mm", ge=0, le=900, description="The landing spans across it; 0 for none")

    floor_height_mm: float = _f(3000, "Floor to floor height H", "Steps", "mm", ge=600, le=6000)
    risers: int = _f(20, "Risers in the stair n", "Steps", "", ge=4, le=40, description="Both flights together; the riser is H / n")
    first_flight_risers: int | None = _f(None, "Risers in the first flight n_1", "Steps", "", ge=2, le=MAX_FLIGHT_RISERS,
                                         description="Up to the mid landing. Blank: half of n, the odd one in the first flight")
    tread_mm: float = _f(300, "Tread T", "Steps", "mm", ge=200, le=400, description="The going of one step")

    landing_mm: float = _f(1200, "Mid landing L_m", "Supports", "mm", ge=st.MIN_LANDING, le=3000,
                           description="From the line of the risers to the face of the wall or beam at its end")
    support_width_mm: float = _f(230, "Width of the supports", "Supports", "mm", ge=100, le=600,
                                 description="The beams at the floors and the wall or beam at the landing's end")
    sides_built_in: Literal["none", "outer"] = _f("none", "Sides built into walls", "Supports", labels=SIDE_LABELS,
                                                  description="By at least 110 mm (Cl. 33.2)")

    waist_mm: float | None = _f(None, "Waist t", "Size", "mm", ge=75, le=400,
                                description="Of both flights and the landing (Cl. 33.3). Blank: the least that passes, in 10 mm steps")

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

    bar_dia_mm: Literal[8, 10, 12, 16] | None = _f(None, "Main bars", "Reinforcement", "mm", description="Of both flights. Blank lets the engine choose")

    @property
    def riser(self) -> float:
        return self.floor_height_mm / self.risers

    @property
    def flights(self) -> tuple[int, int]:
        """Risers of the first flight, up to the mid landing, and of the second."""
        n1 = self.first_flight_risers if self.first_flight_risers is not None else math.ceil(self.risers / 2)
        return n1, self.risers - n1

    @model_validator(mode="after")
    def _consistent(self) -> DogLeggedStairInput:
        if not MIN_RISER <= self.riser <= MAX_RISER:
            raise ValueError(f"The riser H / n = {self.riser:.1f} mm is outside {MIN_RISER:.0f} to {MAX_RISER:.0f} mm: change the number of risers.")
        n2 = self.flights[1]
        if n2 < 2:
            raise ValueError("The second flight needs at least 2 risers: enter fewer in the first.")
        if n2 > MAX_FLIGHT_RISERS:
            raise ValueError(f"A flight may have at most {MAX_FLIGHT_RISERS} risers: enter more in the first.")
        return self


def flight_input(inp: DogLeggedStairInput, k: int) -> st.StaircaseInput:
    """Flight k as the staircase engine reads it: flight 1 from the beam at the lower floor up to the mid landing, flight 2 from the
    mid landing up to the beam at the upper floor, each with its part of the landing in its span (Cl. 33.1(c))."""
    n1, n2 = inp.flights
    return st.StaircaseInput(
        mark=f"F{k}", width_mm=inp.width_mm, risers=n1 if k == 1 else n2, riser_mm=inp.riser, tread_mm=inp.tread_mm, support="landings_along",
        support_width_mm=inp.support_width_mm, landing_bottom_mm=0.0 if k == 1 else inp.landing_mm, landing_top_mm=inp.landing_mm if k == 1 else 0.0,
        sides_built_in="one" if inp.sides_built_in == "outer" else "none", open_well=False, **{f: getattr(inp, f) for f in COMMON},
    )


# ---------------------------------------------------------------------------------------------------------------- the well

def _le(a: float, b: float) -> bool:
    """a <= b within the calculation sheet's tolerance."""
    return a <= b + 1e-9 * max(abs(a), abs(b), 1.0)


def landing_bars(inp: DogLeggedStairInput, trials: list[st.Trial]) -> tuple[Bars, int, float]:
    """The landing's distribution bars across its whole breadth (interpretation 182): the denser of the flights', on the larger of
    their main bars, and over a well closed up to the main bars' spacing of Cl. 26.3.3(b)(1), being the main bars of the well's
    strip; with that larger bar and their effective depth."""
    r = trials[0].r
    dist = max((tr.r["dist"] for tr in trials), key=lambda b: b.area)
    dia = max(tr.r["dia"] for tr in trials)
    d = r["g"].t - r["cover"] - dia - dist.dia / 2.0
    s_lim = math.floor(sl.max_spacing_main(d) / st.STEP + 1e-9) * st.STEP
    if inp.gap_mm > 0 and dist.spacing > s_lim:
        dist = Bars(dist.dia, s_lim, 1000.0 * bar_area(dist.dia) / s_lim)
    return dist, dia, d


def well_span(gap: float, d: float) -> float:
    """Cl. 22.2(a): the clear span plus the effective depth."""
    return gap + d


def well_of(inp: DogLeggedStairInput, trials: list[st.Trial]) -> dict[str, Any] | None:
    """The landing's strip over the well as a slab spanning across it between the flights' strips (interpretation 183); None
    without a well."""
    if inp.gap_mm <= 0:
        return None
    r = trials[0].r
    t = r["g"].t
    dist, dia, d = landing_bars(inp, trials)
    span = well_span(inp.gap_mm, d)
    w = inp.load_factor * (r["g_l"] + inp.live_load_kn_m2)
    mu = w * (span / 1000.0) ** 2 / 8.0
    mr = is456.moment_capacity(float(inp.fck), float(inp.fy), 1000.0, d, dist.area, 0.0, 0.0).mu / 1e6
    vu = w * span / 1000.0 / 2.0
    tau_v = vu * 1e3 / (1000.0 * d)
    pt = 100.0 * dist.area / (1000.0 * d)
    tc = is456.tau_c(float(inp.fck), pt)
    k = sl.shear_factor_k(t)
    s_max = sl.max_spacing_main(d)
    return {
        "dist": dist, "dia": dia, "d": d, "span": span, "w": w, "mu": mu, "mr": mr, "vu": vu, "tau_v": tau_v, "pt": pt, "tau_c": tc, "k": k,
        "s_max": s_max, "ok": {"well_flexure": _le(mu, mr), "well_shear": _le(tau_v, k * tc), "well_spacing": _le(dist.spacing, s_max)},
    }


# ---------------------------------------------------------------------------------------------------------------- the choice

@dataclasses.dataclass
class Choice:
    trials: list[st.Trial]
    passed: bool
    how: str  # a key of WAIST_BASIS
    well: dict[str, Any] | None


def choose(inp: DogLeggedStairInput) -> Choice | tuple[int, float]:
    """The flights at one waist (interpretation 181); or, where a flight cannot be designed, the flight and the waist it failed at.

    * Waist blank: the least, from 100 mm in 10 mm steps, at which each flight's smallest bar 100 mm apart or more, at the spacing its
      area needs, passes every check, and the landing over the well passes too.
    * Waist entered: each flight at it, as the staircase engine chooses its bars.
    * Nothing passes: each flight as the staircase engine designs it alone, the thinner flight again at the thicker one's waist.
    """
    fl = [flight_input(inp, 1), flight_input(inp, 2)]
    extra = WELL_SHARE * inp.gap_mm
    if inp.waist_mm is None:
        for t in st.waists(fl[0]):
            found = [st.first_fit(f, t, extra) for f in fl]
            trials = [tr for tr in found if tr is not None and not tr.fails()]
            if len(trials) == 2:
                well = well_of(inp, trials)
                if well is None or all(well["ok"].values()):
                    return Choice(trials, True, "least", well)
    picks = [st.select(f, extra) for f in fl]
    for k, (tr, _) in enumerate(picks, 1):
        if tr is None:
            return k, st.waists(fl[k - 1])[-1]
    t = max(tr.r["g"].t for tr, _ in picks if tr is not None)
    out: list[tuple[st.Trial, bool]] = []
    for k, (f, (tr, ok)) in enumerate(zip(fl, picks, strict=True), 1):
        assert tr is not None
        if tr.r["g"].t < t:
            tr, ok = st.select(f.model_copy(update={"waist_mm": t}), extra)
            if tr is None:
                return k, t
        out.append((tr, ok))
    trials = [tr for tr, _ in out]
    well = well_of(inp, trials)
    passed = all(ok for _, ok in out) and (well is None or all(well["ok"].values()))
    return Choice(trials, passed, "entered" if inp.waist_mm is not None else "thicker", well)


# ---------------------------------------------------------------------------------------------------------------- the sheet

def _flight_sections(sheet: CalcSheet, k: int, trial: st.Trial, how: str, start: int) -> int:
    """Flight k's sheet after its materials, the sections numbered on from ``start`` and its checks' ids prefixed f1_ or f2_."""
    num = start
    for sec in trial.sheet.sections[1:]:
        title = sec.title.split(". ", 1)[1]
        items: list[Step | Check] = []
        for it in sec.items:
            if isinstance(it, Check):
                items.append(dataclasses.replace(it, id=f"f{k}_{it.id}"))
            elif it.title.startswith("Waist:"):
                items.append(dataclasses.replace(it, sub=WAIST_BASIS[how]))
            else:
                items.append(it)
        sheet.sections.append(Section(f"{num}. Flight {k}: {title[0].lower()}{title[1:]}", items))
        num += 1
    return num


def _sheet(inp: DogLeggedStairInput, ch: Choice) -> CalcSheet:
    r1, r2 = ch.trials[0].r, ch.trials[1].r
    g1, g2 = r1["g"], r2["g"]
    n1, n2 = inp.flights
    R, T, W, gap = inp.riser, inp.tread_mm, inp.width_mm, inp.gap_mm
    sheet = CalcSheet()
    sheet.sections.append(ch.trials[0].sheet.sections[0])  # materials and durability: the same for both flights

    sheet.section("2. The stair")
    sheet.step("Input", "Floor to floor height", "H", "", inp.floor_height_mm, "mm", 0)
    sheet.step("Input", "Risers in the stair, both flights", "n", "", inp.risers, "", 0)
    sheet.step("Geometry", "Riser", "R = H / n", f"{_n(inp.floor_height_mm, 0)} / {inp.risers}", R, "mm", 1)
    sheet.step("Input" if inp.first_flight_risers is not None else "Geometry", "Risers of the flights: up to the mid landing, then on up to the floor",
               "n_1; n_2 = n - n_1", "entered" if inp.first_flight_risers is not None else "n_1 = n / 2, rounded up", f"{n1}; {n2}", "")
    sheet.step("Geometry", "Level of the mid landing above the floor", "h_m = n_1 R", f"{n1} x {_n(R, 1)}", n1 * R, "mm", 0)
    sheet.step("Geometry", "Goings of the flights", "G_1 = (n_1 - 1) T; G_2 = (n_2 - 1) T", f"{n1 - 1} x {_n(T, 0)}; {n2 - 1} x {_n(T, 0)}",
               f"{_n(g1.going, 0)}; {_n(g2.going, 0)}", "mm")
    sheet.step("Geometry", "The stair on plan: across, the flights and the well; along, the longer going and the landing",
               "B_s = 2 W + g; L_s = max(G_1, G_2) + L_m", f"2 x {_n(W, 0)} + {_n(gap, 0)}; {_n(max(g1.going, g2.going), 0)} + {_n(inp.landing_mm, 0)}",
               f"{_n(2 * W + gap, 0)}; {_n(max(g1.going, g2.going) + inp.landing_mm, 0)}", "mm")
    sheet.step(f"{REF}, Cl. 33.1(c)", "Each flight spans with its part of the mid landing as one slab, from the beam at its floor to the wall or "
               "beam at the landing's end", "", "", "", "")
    if gap > 0:
        sheet.step("Interpretation 180", "The landing over the well is carried half by each flight: a further width of landing on each",
                   "e = g / 2", f"{_n(gap, 0)} / 2", WELL_SHARE * gap, "mm", 0)
    sheet.step(f"{REF}, Cl. 33.3", "One waist for both flights and the landing (interpretation 181)", "t", WAIST_BASIS[ch.how], g1.t, "mm", 0)

    num = _flight_sections(sheet, 1, ch.trials[0], ch.how, 3)
    num = _flight_sections(sheet, 2, ch.trials[1], ch.how, num)

    wl = ch.well
    if wl is not None:
        dist: Bars = wl["dist"]
        cover = r1["cover"]
        sheet.section(f"{num}. The landing over the well")
        sheet.step("Interpretation 182", "The landing's distribution bars run across its whole breadth: the denser of the flights', on the larger "
                   "of their main bars, closed up to 3 d_w or 300 mm as the main bars of the well's strip", "", "",
                   f"T{dist.dia} @ {dist.spacing:.0f} on T{wl['dia']}", "")
        sheet.step("Geometry", "Effective depth of the bars across", "d_w = t - c - d_b - d_d / 2",
                   f"{_n(g1.t, 0)} - {_n(cover, 0)} - {wl['dia']} - {dist.dia} / 2", wl["d"], "mm", 1)
        sheet.step(f"{REF}, Cl. 22.2(a)", "The well's strip spans across the well between the flights' strips (interpretation 183): the clear "
                   "span plus the effective depth", "l_w = g + d_w", f"{_n(gap, 0)} + {_n(wl['d'], 1)}", wl["span"], "mm", 0)
        sheet.step(f"{REF}, Table 18", "Design load on the landing", "w = gamma_f (g_l + q_k)",
                   f"{_n(inp.load_factor)} x ({_n(r1['g_l'], 3)} + {_n(inp.live_load_kn_m2, 2)})", wl["w"], "kN/m2", 3)
        sheet.step("Statics", "Moment and shear, per metre along the landing", "M_w = w l_w^2 / 8; V_w = w l_w / 2",
                   f"{_n(wl['w'], 3)} x {_n(wl['span'] / 1000, 3)}^2 / 8; {_n(wl['w'], 3)} x {_n(wl['span'] / 1000, 3)} / 2",
                   f"{wl['mu']:.3f}; {wl['vu']:.3f}", "kN m/m; kN/m")
        sheet.step(f"{REF}, Cl. 38.1", "Moment of resistance of the bars across", "M_R", f"A_s = {_n(dist.area, 0)} mm2/m, d = {_n(wl['d'], 1)}",
                   wl["mr"], "kN m/m", 2)
        sheet.check("well_flexure", f"{REF}, Cl. 38.1", "Bending across the well", "M_w", wl["mu"], "<=", "M_R", wl["mr"], "kN m/m", 3)
        sheet.step(f"{REF}, Table 19, Cl. 40.2.1.1", "Shear strength of the slab across the well", "k tau_c",
                   f"{_n(wl['k'], 2)} x {_n(wl['tau_c'], 3)} (p_t = {_n(wl['pt'], 3)})", wl["k"] * wl["tau_c"], "N/mm2", 3)
        sheet.check("well_shear", f"{REF}, Cl. 40.2.1.1", "Shear across the well", "tau_v", wl["tau_v"], "<=", "k tau_c", wl["k"] * wl["tau_c"],
                    "N/mm2", 3)
        sheet.check("well_spacing", f"{REF}, Cl. 26.3.3(b)(1)", "Spacing of the bars across the well, as its main bars", "s", dist.spacing, "<=",
                    "s_max", wl["s_max"], "mm", 0)
    return sheet


def _flags(sheet: CalcSheet, inp: DogLeggedStairInput, ch: Choice) -> None:
    r1, r2 = ch.trials[0].r, ch.trials[1].r
    t = r1["g"].t
    if not ch.passed:
        if inp.waist_mm is not None:
            sheet.flag("warning", "The waist entered does not pass every check; leave it blank for the least that does.")
        else:
            sheet.flag("warning", f"No waist up to {st.MAX_WAIST:.0f} mm passes every check in both flights; the sheet shows {t:.0f} mm, "
                                  "with the fewest failures.")
    for k, r in enumerate((r1, r2), 1):
        if r["main"].spacing < st.PRACTICAL_MIN_SPACING:
            sheet.flag("warning", f"Flight {k}: the main bars are closer than 100 mm: consider a thicker waist.")
    two_r_t = 2.0 * inp.riser + inp.tread_mm
    if not st.COMFORT[0] <= two_r_t <= st.COMFORT[1]:
        sheet.flag("info", f"2R + T = {two_r_t:.0f} mm, outside the usual {st.COMFORT[0]:.0f} to {st.COMFORT[1]:.0f} mm of a comfortable stair; "
                           "check the riser and tread against the building rules that apply.", "Practice")
    if inp.landing_mm < inp.width_mm:
        sheet.flag("info", "The mid landing is narrower than the flights: building rules usually ask for a landing at least as wide as the "
                           "stair.", "Practice")
    sheet.flag("info", f"Design the beams at the floors for flight 1's R_A = {r1['an'].ra:.2f} kN/m at the lower floor and flight 2's "
                       f"R_B = {r2['an'].rb:.2f} kN/m at the upper, and the wall or beam at the landing's end for {r1['an'].rb:.2f} and "
                       f"{r2['an'].ra:.2f} kN/m from flights 1 and 2, each per metre of its flight's breadth (factored).", f"{REF}, Cl. 33.1")
    if inp.sides_built_in == "outer":
        sheet.flag("info", f"The sides built into the walls must be embedded at least {st.BUILT_IN_DEPTH:.0f} mm (Cl. 33.2).", f"{REF}, Cl. 33.2")
    sheet.flag("info", "Each flight is designed as a simply supported slab; its top bars at the supports are nominal, for the restraint a "
                       "beam or wall gives. The steps are unreinforced, cast on the waist.")


# ---------------------------------------------------------------------------------------------------------------- the design

def design_dog_legged_stair(inp: DogLeggedStairInput) -> dict[str, Any]:
    from app.modules.structural.domain import dog_legged_stair_detailing as detailing

    ch = choose(inp)
    if not isinstance(ch, Choice):
        k, t = ch
        bars = f"T{inp.bar_dia_mm} bars do not carry" if inp.bar_dia_mm else "no bar size carries"
        fix = ("a larger bar, " if inp.bar_dia_mm else "") + (
            "a thicker waist or a higher grade." if inp.waist_mm is not None else "shorter flights or a higher grade.")
        return _stopped(f"Flight {k}: at a waist of {t:.0f} mm {bars} the moment at 75 mm or more without compression steel: try {fix}")

    sheet = _sheet(inp, ch)
    _flags(sheet, inp, ch)
    r1, r2 = ch.trials[0].r, ch.trials[1].r
    g1 = r1["g"]
    fl = [flight_input(inp, 1), flight_input(inp, 2)]
    dist, _, _ = landing_bars(inp, ch.trials)
    assert g1.sk2 is not None
    reinforcement = {
        "flights": [st.reinforcement_of(f, tr.r) for f, tr in zip(fl, ch.trials, strict=True)],
        "gap": inp.gap_mm, "landing": inp.landing_mm, "dist_dia": dist.dia, "dist_spacing": dist.spacing,
        "shared": st.slab_extent(g1)[1] - g1.sk2,  # from the landing's far end to flight 1's soffit kink: level in every strip
    }
    bbs = detailing.bar_schedule(inp, reinforcement)
    quantities = detailing.quantities(inp, reinforcement, bbs)
    drawing = detailing.drawing(inp, reinforcement)

    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    an1, an2 = r1["an"], r2["an"]
    tops = [r["top"] for r in (r1, r2)]
    R = inp.riser
    key_results = [
        {"label": "Risers", "sym": "n x R", "value": f"{inp.risers} x {R:.0f}" if R == round(R) else f"{inp.risers} x {R:.1f}", "unit": "mm", "dp": 0},
        {"label": "Flights", "sym": "n_1, n_2", "value": f"{inp.flights[0]}, {inp.flights[1]}", "unit": "risers", "dp": 0},
        {"label": "Waist", "sym": "t", "value": round(g1.t, 0), "unit": "mm", "dp": 0},
        {"label": "Effective spans", "sym": "L_1, L_2", "value": f"{g1.span:.0f}, {r2['g'].span:.0f}", "unit": "mm", "dp": 0},
        {"label": "Design moments", "sym": "M_u", "value": f"{an1.mu:.2f}, {an2.mu:.2f}", "unit": "kN m/m", "dp": 0},
        {"label": "Main bars, flight 1", "sym": "", "value": f"T{r1['dia']} @ {r1['main'].spacing:.0f}", "unit": "", "dp": 0},
        {"label": "Main bars, flight 2", "sym": "", "value": f"T{r2['dia']} @ {r2['main'].spacing:.0f}", "unit": "", "dp": 0},
        {"label": "Distribution", "sym": "", "value": f"T{r1['dist'].dia} @ {r1['dist'].spacing:.0f}"
         + ("" if (r1["dist"].dia, r1["dist"].spacing) == (r2["dist"].dia, r2["dist"].spacing) else f", T{r2['dist'].dia} @ {r2['dist'].spacing:.0f}"),
         "unit": "", "dp": 0},
        {"label": "Top bars at supports", "sym": "", "value": ", ".join(f"T{r['dia']} @ {b.spacing:.0f}" for r, b in zip((r1, r2), tops, strict=True) if b),
         "unit": "", "dp": 0},
        {"label": "On the landing's support", "sym": "", "value": f"{an1.rb:.1f}, {an2.ra:.1f}", "unit": "kN/m", "dp": 0},
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
        {"label": "Concrete", "sym": "", "value": quantities["concrete_m3"], "unit": "m3", "dp": 3},
    ]
    wl = ch.well
    n1, n2 = inp.flights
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
        "data": {
            "riser": round(R, 6), "n1": n1, "n2": n2, "t": g1.t, "level": round(n1 * R, 3), "extra": WELL_SHARE * inp.gap_mm,
            "breadth": 2 * inp.width_mm + inp.gap_mm, "length": max(g1.going, r2["g"].going) + inp.landing_mm, "how": ch.how,
            "shared": round(reinforcement["shared"], 4), "dist_dia": dist.dia, "dist_spacing": dist.spacing,
            "well": None if wl is None else {
                "d": round(wl["d"], 3), "span": round(wl["span"], 3), "w": round(wl["w"], 6), "mu": round(wl["mu"], 6), "mr": round(wl["mr"], 6),
                "vu": round(wl["vu"], 6), "tau_v": round(wl["tau_v"], 6), "pt": round(wl["pt"], 6), "tau_c": round(wl["tau_c"], 6),
                "k": round(wl["k"], 6), "s_max": wl["s_max"]},
            "flights": [st.data_of(r1), st.data_of(r2)],
        },
        "reinforcement": reinforcement,
        "sheet": sheet.to_dict(),
        "bbs": bbs,
        "quantities": quantities,
        "drawing": drawing,
        "charts": [],
    }


def _stopped(message: str) -> dict[str, Any]:
    sheet = CalcSheet()
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped", "stop_message": message,
        "checks_passed": 0, "checks_total": 0, "max_utilisation": None, "key_results": [], "data": {}, "reinforcement": None,
        "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }
