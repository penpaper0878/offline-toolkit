"""RCC quarter-turn and open-well stairs (STR-058, STR-059): two, three or four flights turning a right angle at each quarter landing
between them, designed as one stair. Two flights make a quarter-turn stair; three or four go round a well.

Each flight spans along its length with its landings as one slab (IS 456 Cl. 33.1(c)) and is designed by the staircase engine
(STR-022) as it stands (interpretations 186 and 190):

* flight 1 from the beam at the lower floor to the wall or beam beyond quarter landing 1, at its top;
* each flight between, across the stair hall, from the wall or beam beyond the landing at its bottom to the one beyond the landing
  at its top;
* the last flight from the wall or beam beyond the landing at its bottom to the beam at the upper floor.

Each quarter landing is common to two flights spanning at right angles, so each carries half its load (Cl. 33.2, interpretation
187), and the stair has one waist, the least at which every check passes. In each landing the two flights' main bars cross: the
bars of the larger moment lie outermost, the other's on them, checked at their smaller depth; each flight's main bars stand in for
the other's distribution bars there (interpretation 188).

Pure Python: no framework imports.
"""

from __future__ import annotations

import dataclasses
import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.engineering import is456
from app.engineering import is456_slabs as sl
from app.engineering.trace import CalcSheet
from app.modules.structural.domain import staircase as st

_f, _n = st._f, st._n

ELEMENT_TYPE = "open_well_stair"
ENGINE_VERSION = "1.1.0"
CODE_BASIS = st.CODE_BASIS
REF = st.REF

MIN_RISER, MAX_RISER = 100.0, 250.0  # the staircase engine's range
MAX_FLIGHT_RISERS = 25
SIDE_LABELS = {"none": "Neither", "outer": "The outer side of each flight"}
FLIGHT_LABELS = {"2": "Two at right angles (quarter-turn)", "3": "Three round a well", "4": "Four round a well"}
WORDS = {2: "two", 3: "three", 4: "four"}
COMMON = ("waist_mm", "finishes_kn_m2", "live_load_kn_m2", "unit_weight_kn_m3", "step_unit_weight_kn_m3", "load_factor", "fck", "fy", "exposure",
          "clear_cover_mm", "max_aggregate_mm", "bar_dia_mm")
WAIST_BASIS = {
    "least": "the least at which the flights and the landings pass, in 10 mm steps",
    "entered": "entered",
    "thicker": "the thickest of the flights' designs with the fewest failures",
}


class OpenWellStairInput(BaseModel):
    """Everything the open-well stair engine reads. Lengths in mm, loads in kN/m2 of plan, unit weights in kN/m3."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("OW1", "Stair mark", "Member", min_length=1, max_length=40)
    width_mm: float = _f(1200, "Width of each flight W", "Member", "mm", ge=600, le=3000,
                         description="Clear, to the wall where its outer side is built in. The quarter landings are W square")

    flights: Literal[2, 3, 4] = _f(3, "Flights", "Steps", labels=FLIGHT_LABELS,
                                   description="Each turning a right angle at a quarter landing W square")
    floor_height_mm: float = _f(3000, "Floor to floor height H", "Steps", "mm", ge=600, le=6000)
    risers: int = _f(20, "Risers in the stair n", "Steps", "", ge=4, le=60, description="All the flights together; the riser is H / n")
    middle_flight_risers: int = _f(4, "Risers in flight 2 n_2", "Steps", "", ge=2, le=MAX_FLIGHT_RISERS, show_if={"flights": [3, 4]},
                                   description="Across the stair hall from landing 1; its going (n_2 - 1) T is the well's width")
    first_flight_risers: int | None = _f(None, "Risers in the first flight n_1", "Steps", "", ge=2, le=MAX_FLIGHT_RISERS,
                                         description="Up to the first landing; with four flights the third has as many. Blank: half of "
                                                     "those left, the odd one in the first flight")
    tread_mm: float = _f(300, "Tread T", "Steps", "mm", ge=200, le=400, description="The going of one step")

    support_width_mm: float = _f(230, "Width of the supports", "Supports", "mm", ge=100, le=600,
                                 description="The beams at the floors and the walls or beams round the stair hall at the landings")
    sides_built_in: Literal["none", "outer"] = _f("none", "Sides built into walls", "Supports", labels=SIDE_LABELS,
                                                  description="Into the stair hall's walls, by at least 110 mm (Cl. 33.2)")

    waist_mm: float | None = _f(None, "Waist t", "Size", "mm", ge=75, le=400,
                                description="Of the flights and the landings (Cl. 33.3). Blank: the least that passes, in 10 mm steps")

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

    bar_dia_mm: Literal[8, 10, 12, 16] | None = _f(None, "Main bars", "Reinforcement", "mm", description="Of all the flights. Blank lets the engine choose")

    @property
    def riser(self) -> float:
        return self.floor_height_mm / self.risers

    @property
    def risers_of_flights(self) -> tuple[int, ...]:
        """Risers of each flight, from the lower floor (interpretations 186 and 190): two flights, the first and the rest; three, the first,
        n_2 between the landings and the rest; four, the first, n_2 across the hall, the third as the first, and the rest."""
        n, n2, N = self.risers, self.middle_flight_risers, self.flights
        entered = self.first_flight_risers
        if N == 2:
            n1 = entered if entered is not None else math.ceil(n / 2)
            return n1, n - n1
        if N == 3:
            n1 = entered if entered is not None else math.ceil((n - n2) / 2)
            return n1, n2, n - n1 - n2
        n1 = entered if entered is not None else math.ceil((n - 2 * n2) / 2)
        return n1, n2, n1, n - 2 * n1 - n2

    @model_validator(mode="after")
    def _consistent(self) -> OpenWellStairInput:
        if not MIN_RISER <= self.riser <= MAX_RISER:
            raise ValueError(f"The riser H / n = {self.riser:.1f} mm is outside {MIN_RISER:.0f} to {MAX_RISER:.0f} mm: change the number of risers.")
        ns = self.risers_of_flights
        last = ns[-1]
        name = {2: "second", 3: "third", 4: "fourth"}[self.flights]
        if ns[0] < 2:
            raise ValueError("The first flight needs at least 2 risers: enter fewer in flight 2 or more in the stair.")
        if last < 2:
            raise ValueError(f"The {name} flight needs at least 2 risers: enter fewer in the first flight"
                             + (" or flight 2." if self.flights > 2 else " or more in the stair."))
        if max(ns) > MAX_FLIGHT_RISERS:
            raise ValueError(f"A flight may have at most {MAX_FLIGHT_RISERS} risers: change the first flight's"
                             + (" or flight 2's." if self.flights > 2 else " or the stair's."))
        if self.flights == 4 and (last - 1) * self.tread_mm > (ns[1] - 1) * self.tread_mm + self.width_mm:
            raise ValueError(f"The fourth flight's going, {(last - 1) * self.tread_mm:.0f} mm, runs past the stair hall's side, at most the well "
                             f"and a landing, {(ns[1] - 1) * self.tread_mm + self.width_mm:.0f} mm: enter more risers in the first flight or "
                             "flight 2, or fewer in the stair.")
        return self


def flight_input(inp: OpenWellStairInput, k: int) -> st.StaircaseInput:
    """Flight k as the staircase engine reads it (interpretation 186): each with its quarter landings in its span (Cl. 33.1(c)), W long
    along it, at half their load (Cl. 33.2)."""
    n = inp.risers_of_flights[k - 1]
    W = inp.width_mm
    return st.StaircaseInput(
        mark=f"F{k}", width_mm=W, risers=n, riser_mm=inp.riser, tread_mm=inp.tread_mm, support="landings_along",
        support_width_mm=inp.support_width_mm, landing_bottom_mm=0.0 if k == 1 else W, landing_top_mm=0.0 if k == inp.flights else W,
        sides_built_in="one" if inp.sides_built_in == "outer" else "none", open_well=True, **{f: getattr(inp, f) for f in COMMON},
    )


# ---------------------------------------------------------------------------------------------------------------- the landings

def _le(a: float, b: float) -> bool:
    """a <= b within the calculation sheet's tolerance."""
    return a <= b + 1e-9 * max(abs(a), abs(b), 1.0)


def landing_moment(an: st.Analysis, lo: float, hi: float) -> tuple[float, float]:
    """The largest moment over [lo, hi] mm of a simply supported span, and where: at the point of zero shear where it lies within,
    else at the nearer end, the moment being concave under downward load."""
    x0 = an.x0 * 1000.0
    if lo <= x0 <= hi:
        return an.mu, x0
    x = lo if x0 < lo else hi
    return st.moment_at(an, x / 1000.0), x


def crossing_of(inp: OpenWellStairInput, j: int, trials: list[st.Trial]) -> dict[str, Any]:
    """Quarter landing j, at the top of flight j and the bottom of flight j + 1 (interpretation 188): the moment of each flight over
    the landing's level soffit; the bars of the larger lie outermost (the second flight's where they are equal), the other's on them,
    their moment of resistance at that depth; and each flight's main bars as the other's distribution bars."""
    fck, fy = float(inp.fck), float(inp.fy)
    a, b = trials[j - 1].r, trials[j].r  # arriving (its top landing), leaving (its bottom landing)
    ga, gb = a["g"], b["g"]
    assert ga.sk2 is not None and gb.sk1 is not None
    m_a, x_a = landing_moment(a["an"], ga.sk2, ga.span)
    m_b, x_b = landing_moment(b["an"], 0.0, gb.sk1)
    outer = j + 1 if m_b >= m_a else j
    o, i = (b, a) if outer == j + 1 else (a, b)
    m_in = m_a if i is a else m_b
    t, c = ga.t, a["cover"]
    d_in = t - c - o["dia"] - i["dia"] / 2.0
    as_in = i["main"].area
    mr = is456.moment_capacity(fck, fy, 1000.0, d_in, as_in, 0.0, 0.0).mu / 1e6 if d_in > 0 else 0.0
    as_min = sl.min_steel(1000.0, t, fy)
    as_dist = min(a["main"].area, b["main"].area)
    s_dist = max(a["main"].spacing, b["main"].spacing)
    s_max_dist = sl.max_spacing_distribution(d_in) if d_in > 0 else 0.0
    return {
        "landing": j, "flights": (j, j + 1), "m": (m_a, m_b), "x": (x_a, x_b), "outer": outer, "inner": j if outer == j + 1 else j + 1,
        "dia_out": o["dia"], "spacing_out": o["main"].spacing, "dia_in": i["dia"], "spacing_in": i["main"].spacing, "as_in": as_in,
        "m_in": m_in, "d_in": d_in, "mr": mr, "as_min": as_min, "as_dist": as_dist, "s_dist": s_dist, "s_max_dist": s_max_dist,
        "ok": {f"l{j}_inner": _le(m_in, mr), f"l{j}_dist": _le(as_min, as_dist), f"l{j}_s_dist": _le(s_dist, s_max_dist)},
    }


def crossings(inp: OpenWellStairInput, trials: list[st.Trial]) -> list[dict[str, Any]]:
    return [crossing_of(inp, j, trials) for j in range(1, inp.flights)]


def _passes(cr: list[dict[str, Any]]) -> bool:
    return all(all(x["ok"].values()) for x in cr)


# ---------------------------------------------------------------------------------------------------------------- the choice

@dataclasses.dataclass
class Choice:
    trials: list[st.Trial]
    passed: bool
    how: str  # a key of WAIST_BASIS
    crossings: list[dict[str, Any]]


def choose(inp: OpenWellStairInput) -> Choice | tuple[int, float]:
    """The flights at one waist (interpretation 187); or, where a flight cannot be designed, the flight and the waist it failed at.

    * Waist blank: the least, from 100 mm in 10 mm steps, at which each flight's smallest bar 100 mm apart or more, at the spacing its
      area needs, passes every check, and so do the landings' crossing bars.
    * Waist entered: each flight at it, as the staircase engine chooses its bars.
    * Nothing passes: each flight as the staircase engine designs it alone, the thinner flights again at the thickest one's waist.
    """
    fl = [flight_input(inp, k) for k in range(1, inp.flights + 1)]
    if inp.waist_mm is None:
        for t in st.waists(fl[0]):
            found = [st.first_fit(f, t) for f in fl]
            trials = [tr for tr in found if tr is not None and not tr.fails()]
            if len(trials) == inp.flights:
                cr = crossings(inp, trials)
                if _passes(cr):
                    return Choice(trials, True, "least", cr)
    picks = [st.select(f) for f in fl]
    for k, (tr, _) in enumerate(picks, 1):
        if tr is None:
            return k, st.waists(fl[k - 1])[-1]
    t = max(tr.r["g"].t for tr, _ in picks if tr is not None)
    out: list[tuple[st.Trial, bool]] = []
    for k, (f, (tr, ok)) in enumerate(zip(fl, picks, strict=True), 1):
        assert tr is not None
        if tr.r["g"].t < t:
            tr, ok = st.select(f.model_copy(update={"waist_mm": t}))
            if tr is None:
                return k, t
        out.append((tr, ok))
    trials = [tr for tr, _ in out]
    cr = crossings(inp, trials)
    return Choice(trials, all(ok for _, ok in out) and _passes(cr), "entered" if inp.waist_mm is not None else "thicker", cr)


# ---------------------------------------------------------------------------------------------------------------- the sheet

def _sheet(inp: OpenWellStairInput, ch: Choice) -> CalcSheet:
    rs = [tr.r for tr in ch.trials]
    gs = [r["g"] for r in rs]
    ns = inp.risers_of_flights
    N = inp.flights
    R, T, W = inp.riser, inp.tread_mm, inp.width_mm
    Gs = [g.going for g in gs]
    entered = inp.first_flight_risers is not None
    sheet = CalcSheet()
    sheet.sections.append(ch.trials[0].sheet.sections[0])  # materials and durability: the same for every flight

    sheet.section("2. The stair")
    sheet.step("Input", "Floor to floor height", "H", "", inp.floor_height_mm, "mm", 0)
    sheet.step("Input", f"Flights, turning a right angle at each quarter landing between them (interpretation {186 if N == 3 else 190})", "N",
               FLIGHT_LABELS[str(N)], N, "", 0)
    sheet.step("Input", "Risers in the stair, " + ("both flights" if N == 2 else f"all {WORDS[N]} flights"), "n", "", inp.risers, "", 0)
    sheet.step("Geometry", "Riser", "R = H / n", f"{_n(inp.floor_height_mm, 0)} / {inp.risers}", R, "mm", 1)
    eq, basis = {
        2: ("n_1; n_2 = n - n_1", "n_1 = n / 2, rounded up"),
        3: ("n_1; n_2; n_3 = n - n_1 - n_2", "n_1 = (n - n_2) / 2, rounded up"),
        4: ("n_1; n_2; n_3 = n_1; n_4 = n - 2 n_1 - n_2", "n_1 = (n - 2 n_2) / 2, rounded up"),
    }[N]
    sheet.step("Input" if entered else "Geometry", "Risers of the flights, from the lower floor", eq, "entered" if entered else basis,
               "; ".join(str(x) for x in ns), "")
    levels = [sum(ns[:j]) for j in range(1, N)]
    sheet.step("Geometry", "Level of the quarter landing above the floor" if N == 2 else "Levels of the quarter landings above the floor",
               "; ".join(f"h_{j}" for j in range(1, N)),
               "; ".join(f"{m} x {_n(R, 1)}" for m in levels), "; ".join(_n(m * R, 0) for m in levels), "mm")
    sheet.step("Geometry", "Goings of the flights", "G_k = (n_k - 1) T", f"{', '.join(str(x - 1) for x in ns)} x {_n(T, 0)}",
               "; ".join(_n(G, 0) for G in Gs), "mm")
    if N == 2:
        sheet.step("Geometry", "The stair hall on plan: along flight 1, its going and the landing; along flight 2, the landing and its going",
                   "L_s = G_1 + W; B_s = W + G_2", f"{_n(Gs[0], 0)} + {_n(W, 0)}; {_n(W, 0)} + {_n(Gs[1], 0)}",
                   f"{_n(Gs[0] + W, 0)}; {_n(W + Gs[1], 0)}", "mm")
    elif N == 3:
        sheet.step("Geometry", "The well, between flights 1 and 3: as wide as the middle flight's going", "g = G_2", "", Gs[1], "mm", 0)
        sheet.step("Geometry", "The stair hall on plan: across, two flights and the well; along, the longer going and a landing",
                   "B_s = 2 W + G_2; L_s = max(G_1, G_3) + W", f"2 x {_n(W, 0)} + {_n(Gs[1], 0)}; {_n(max(Gs[0], Gs[2]), 0)} + {_n(W, 0)}",
                   f"{_n(2 * W + Gs[1], 0)}; {_n(max(Gs[0], Gs[2]) + W, 0)}", "mm")
    else:
        sheet.step("Geometry", "The well, between flights 1 and 3 and between flights 2 and 4", "g x l = G_2 x G_1", "",
                   f"{_n(Gs[1], 0)} x {_n(Gs[0], 0)}", "mm")
        sheet.step("Geometry", "The stair hall on plan: across, two flights and the well; along, two landings and flight 1's going",
                   "B_s = 2 W + G_2; L_s = 2 W + G_1", f"2 x {_n(W, 0)} + {_n(Gs[1], 0)}; 2 x {_n(W, 0)} + {_n(Gs[0], 0)}",
                   f"{_n(2 * W + Gs[1], 0)}; {_n(2 * W + Gs[0], 0)}", "mm")
    sheet.step(f"{REF}, Cl. 33.1(c)", f"Each flight spans with its quarter landing{'' if N == 2 else 's'} as one slab (interpretation {186 if N == 3 else 190}): flight 1 "
               "from the beam at the lower floor to the wall or beam beyond landing 1" + "".join(
                   f", flight {k} from the wall or beam beyond landing {k - 1} to the one beyond landing {k}" for k in range(2, N))
               + f", flight {N} from the wall or beam beyond landing {N - 1} to the beam at the upper floor", "", "", "", "")
    sheet.step(f"{REF}, Cl. 33.2", "Each quarter landing, W square, is common to two flights spanning at right angles: each flight carries half "
               "its load (interpretation 187)", "", "", st.OPEN_WELL_SHARE, "", 2)
    sheet.step(f"{REF}, Cl. 33.3", "One waist for the flights and the landings (interpretation 187)", "t", WAIST_BASIS[ch.how], gs[0].t, "mm", 0)

    num = 3
    for k, tr in enumerate(ch.trials, 1):
        num = st.stair_sections(sheet, k, tr, WAIST_BASIS[ch.how], num)

    sheet.section(f"{num}. The quarter landing{'s' if len(ch.crossings) > 1 else ''}: the flights' bars crossing")
    cover = rs[0]["cover"]
    t = gs[0].t
    for x in ch.crossings:
        j = x["landing"]
        a, b = x["flights"]
        sheet.step("Statics", f"Landing {j}: the largest moments over its level soffit, of flight {a} (spanning on to it) and of flight {b} "
                   "(spanning off it), each from its own statics", f"M_{a}; M_{b}",
                   f"at x = {_n(x['x'][0] / 1000, 3)} m of flight {a}; at x = {_n(x['x'][1] / 1000, 3)} m of flight {b}",
                   f"{x['m'][0]:.2f}; {x['m'][1]:.2f}", "kN m/m")
        sheet.step("Interpretation 188", f"Landing {j}: the bars of the larger moment lie outermost, flight {x['outer']}'s T{x['dia_out']} @ "
                   f"{x['spacing_out']:.0f}; flight {x['inner']}'s T{x['dia_in']} @ {x['spacing_in']:.0f} lie on them", "", "",
                   f"flight {x['outer']} outermost", "")
        sheet.step("Geometry", f"Landing {j}: effective depth of flight {x['inner']}'s bars", "d_i = t - c - d_o - d_i,b / 2",
                   f"{_n(t, 0)} - {_n(cover, 0)} - {x['dia_out']} - {x['dia_in']} / 2", x["d_in"], "mm", 1)
        sheet.step(f"{REF}, Cl. 38.1", f"Landing {j}: moment of resistance of flight {x['inner']}'s bars at that depth, the neutral axis not "
                   "below x_u,max", "M_R",
                   f"A_s = {_n(x['as_in'], 0)} mm2/m, d_i = {_n(x['d_in'], 1)}", x["mr"], "kN m/m", 2)
        sheet.check(f"l{j}_inner", f"{REF}, Cl. 38.1", f"Landing {j}: bending on the inner bars, flight {x['inner']}'s", f"M_{x['inner']}", x["m_in"],
                    "<=", "M_R", x["mr"], "kN m/m", 2)
        sheet.check(f"l{j}_dist", f"{REF}, Cl. 26.5.2.1", f"Landing {j}: each flight's main bars as the other's distribution bars, the lesser "
                    "area", "A_s,min", x["as_min"], "<=", "A_s,dist", x["as_dist"], "mm2/m", 0)
        sheet.check(f"l{j}_s_dist", f"{REF}, Cl. 26.3.3(b)(2)", f"Landing {j}: their spacing, the wider", "s", x["s_dist"], "<=", "min(5 d_i, 450)",
                    x["s_max_dist"], "mm", 0)
    return sheet


def _flags(sheet: CalcSheet, inp: OpenWellStairInput, ch: Choice) -> None:
    rs = [tr.r for tr in ch.trials]
    t = rs[0]["g"].t
    if not ch.passed:
        if inp.waist_mm is not None:
            sheet.flag("warning", "The waist entered does not pass every check; leave it blank for the least that does.")
        else:
            sheet.flag("warning", f"No waist up to {st.MAX_WAIST:.0f} mm passes every check in the flights and the landings; the sheet "
                                  f"shows {t:.0f} mm, with the fewest failures.")
    for k, r in enumerate(rs, 1):
        if r["main"].spacing < st.PRACTICAL_MIN_SPACING:
            sheet.flag("warning", f"Flight {k}: the main bars are closer than 100 mm: consider a thicker waist.")
    two_r_t = 2.0 * inp.riser + inp.tread_mm
    if not st.COMFORT[0] <= two_r_t <= st.COMFORT[1]:
        sheet.flag("info", f"2R + T = {two_r_t:.0f} mm, outside the usual {st.COMFORT[0]:.0f} to {st.COMFORT[1]:.0f} mm of a comfortable stair; "
                           "check the riser and tread against the building rules that apply.", "Practice")
    an = [r["an"] for r in rs]
    N = len(an)
    walls = "; ".join(f"at landing {j}, the wall or beam beyond its far end for flight {j}'s {an[j - 1].rb:.2f} kN/m and the one beyond its "
                      f"outer side for flight {j + 1}'s {an[j].ra:.2f} kN/m" for j in range(1, N))
    sheet.flag("info", f"Design the beams at the floors for flight 1's R_A = {an[0].ra:.2f} kN/m at the lower floor and flight {N}'s R_B = "
                       f"{an[-1].rb:.2f} kN/m at the upper; {walls}; each per metre of its flight's breadth (factored).", f"{REF}, Cl. 33.1")
    if inp.sides_built_in == "outer":
        sheet.flag("info", f"The sides built into the walls must be embedded at least {st.BUILT_IN_DEPTH:.0f} mm (Cl. 33.2).", f"{REF}, Cl. 33.2")
    sheet.flag("info", "Each flight is designed as a simply supported slab; its top bars at the supports are nominal, for the restraint a "
                       "beam or wall gives. The steps are unreinforced, cast on the waist.")


# ---------------------------------------------------------------------------------------------------------------- the design

def design_open_well_stair(inp: OpenWellStairInput) -> dict[str, Any]:
    from app.modules.structural.domain import open_well_stair_detailing as detailing

    ch = choose(inp)
    if not isinstance(ch, Choice):
        k, t = ch
        bars = f"T{inp.bar_dia_mm} bars do not carry" if inp.bar_dia_mm else "no bar size carries"
        fix = ("a larger bar, " if inp.bar_dia_mm else "") + (
            "a thicker waist or a higher grade." if inp.waist_mm is not None else "narrower flights, fewer risers in a flight or a higher grade.")
        return _stopped(f"Flight {k}: at a waist of {t:.0f} mm {bars} the moment at 75 mm or more without compression steel: try {fix}")

    sheet = _sheet(inp, ch)
    _flags(sheet, inp, ch)
    rs = [tr.r for tr in ch.trials]
    gs = [r["g"] for r in rs]
    fl = [flight_input(inp, k) for k in range(1, inp.flights + 1)]
    reinforcement = {
        "flights": [st.reinforcement_of(f, r) for f, r in zip(fl, rs, strict=True)],
        "landings": [{"landing": x["landing"], "outer": x["outer"], "inner": x["inner"]} for x in ch.crossings],
    }
    bbs = detailing.bar_schedule(inp, reinforcement)
    quantities = detailing.quantities(inp, reinforcement, bbs)
    drawing = detailing.drawing(inp, reinforcement)

    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    R = inp.riser
    ns = inp.risers_of_flights
    N = inp.flights
    W = inp.width_mm
    Gs = [g.going for g in gs]
    well: float | None = None if N == 2 else Gs[1]
    if N == 2:
        breadth, length = W + Gs[1], Gs[0] + W
    elif N == 3:
        breadth, length = 2 * W + Gs[1], max(Gs[0], Gs[2]) + W
    else:
        breadth, length = 2 * W + Gs[1], 2 * W + Gs[0]
    tops = [f"T{r['dia']} @ {r['top'].spacing:.0f}" for r in rs if r["top"]]
    dists = list(dict.fromkeys(f"T{r['dist'].dia} @ {r['dist'].spacing:.0f}" for r in rs))
    key_results = [
        {"label": "Risers", "sym": "n x R", "value": f"{inp.risers} x {R:.0f}" if R == round(R) else f"{inp.risers} x {R:.1f}", "unit": "mm", "dp": 0},
        {"label": "Flights", "sym": ", ".join(f"n_{k}" for k in range(1, N + 1)), "value": ", ".join(str(x) for x in ns), "unit": "risers", "dp": 0},
        {"label": "Waist", "sym": "t", "value": round(gs[0].t, 0), "unit": "mm", "dp": 0},
        {"label": "Effective spans", "sym": ", ".join(f"L_{k}" for k in range(1, N + 1)), "value": ", ".join(f"{g.span:.0f}" for g in gs), "unit": "mm", "dp": 0},
        {"label": "Design moments", "sym": "M_u", "value": ", ".join(f"{r['an'].mu:.2f}" for r in rs), "unit": "kN m/m", "dp": 0},
        {"label": f"Main bars, flights 1 {'and' if N == 2 else 'to'} {N}", "sym": "", "value": ", ".join(f"T{r['dia']} @ {r['main'].spacing:.0f}" for r in rs), "unit": "", "dp": 0},
        *([{"label": "Well", "sym": "g", "value": round(Gs[1], 0), "unit": "mm", "dp": 0}] if N == 3 else []),
        *([{"label": "Well", "sym": "g x l", "value": f"{Gs[1]:.0f} x {Gs[0]:.0f}", "unit": "mm", "dp": 0}] if N == 4 else []),
        {"label": "Distribution", "sym": "", "value": ", ".join(dists), "unit": "", "dp": 0},
        {"label": "Top bars at supports", "sym": "", "value": ", ".join(tops), "unit": "", "dp": 0},
        {"label": "Outermost in the landings", "sym": "", "value": ", ".join(f"flight {x['outer']}" for x in ch.crossings), "unit": "", "dp": 0},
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
        "data": {
            "riser": round(R, 6), "risers_of_flights": list(ns), "t": gs[0].t,
            "levels": [round(sum(ns[:j]) * R, 3) for j in range(1, N)], "well": well, "breadth": breadth, "length": length, "how": ch.how,
            "landings": [{
                "landing": x["landing"], "m": [round(v, 6) for v in x["m"]], "x": [round(v, 4) for v in x["x"]], "outer": x["outer"],
                "inner": x["inner"], "d_in": round(x["d_in"], 3), "as_in": round(x["as_in"], 4), "m_in": round(x["m_in"], 6),
                "mr": round(x["mr"], 6), "as_min": round(x["as_min"], 4), "as_dist": round(x["as_dist"], 4), "s_dist": x["s_dist"],
                "s_max_dist": x["s_max_dist"]} for x in ch.crossings],
            "flights": [st.data_of(r) for r in rs],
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
