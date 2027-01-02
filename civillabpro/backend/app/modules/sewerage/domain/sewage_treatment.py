"""Sewage treatment plant of a sewerage scheme: its preliminary treatment, primary settling and the activated sludge process, the units
in series for one design flow, to the CPHEEO Manual on Sewerage and Sewage Treatment Systems, and its effluent against the standards
notified for sewage treatment plants.

* the inflow: the average and peak flows at the sewer network's outfall in its first and design years, and its populations, as a saved
  network gives them (D97); the plant is for 15 years, its flows those of its year, straight between the two (interpretation 354);
* the sewage's strength, its BOD and suspended solids: from the loads a head a day and the population, or as measured (interpretation
  355);
* bar screens in channels, a standby beside the working ones: the channel's width for the velocity through the openings at the peak,
  the approach velocity, and the head lost clean and half clogged (interpretation 356);
* grit channels whose velocity a proportional weir holds at every flow: the grit's settling velocity, the channel's width and depth at
  the peak, its length for the grit to settle with an allowance for the turbulence (interpretation 357); the weir's base, its crest
  below the channel's floor and the profile of its opening (interpretation 358);
* primary settling tanks, for the conventional process: circular, by the surface loading at the average and peak flows, the detention
  and the weir loading; the BOD and the solids they remove and their sludge (interpretation 359);
* the aeration tanks by the sludge age and the MLSS, with Monod's kinetics for the soluble BOD the cells leave; the F/M and the
  detention against the manual's ranges for the process (interpretation 360); the return and waste sludge (interpretation 361);
* the oxygen for the BOD removed and the ammonia nitrified, its transfer from diffused air in the field, the air and the blowers
  (interpretation 362);
* secondary settling tanks: circular, by the surface and solids loadings at the average and peak flows and the weir loading
  (interpretation 363);
* the effluent's BOD, the cells' soluble BOD and its suspended solids', and its suspended solids against the standards for the area
  the plant serves (interpretation 364);
* the plant's capacity: the average flow at which the first of the checks bound by the flow is reached, the year the inflow reaches it
  and the extension the design year's flow needs (interpretation 365).

The manual's clause numbers are not confirmed: its values are cited to the manual as a whole, as is the notification of the standards
(D53). One element designs the whole plant, as the water treatment plant is one (D100): its units share the flow, and the effluent
is the last unit's.

Worked example (the defaults): the plant for Sahyadri Nagar's sewer zone 1, its inflow the network's outfall, 7.163 L/s on average and
21.421 L/s at the peak in 2028, 11.097 and 33.222 in 2058: in 2043, 15 years on, 9.130 L/s, 788.8 m3 a day (0.789 MLD), and 27.32 L/s
at the peak, 2.99 times. Its 7,276.5 people, straight between the years, put 30 g of BOD and 40 g of suspended solids a head a day into
it: 276.7 and 369.0 mg/L. Extended aeration, without primary settling. A mechanically raked screen of 10 mm bars at 20 mm and 60
degrees in a channel 0.30 m wide, and a hand-raked standby: 0.35 m/s approaching it at every flow, 0.45 m/s through it at the peak,
0.060 m lost half clogged. A grit channel and a standby, 0.35 m wide and 7.2 m long, 0.26 m deep at the peak, the grit of 0.15 mm
settling at 16.4 mm/s; the proportional weir's base 0.171 m wide and 0.05 m high, its crest 0.017 m below the floor. Two aeration tanks
of 10.8 by 5.4 m and 4.0 m deep, 466.6 m3, at 3,500 mg/L of MLSS and a sludge age of 25 days: 14.2 hours, an F/M of 0.134; 2.07 mg/L
of soluble BOD left. The return sludge 0.54 of the flow; 65.0 kg of sludge wasted a day, 4.93 m3. 335 kg of oxygen a day with the
ammonia nitrified; at 30 degrees C and 584 m, 1,144 m3 of air an hour at the peak from one blower of 18.7 kW (22 kW motor) and a
standby. Two secondary tanks of 6.6 m, 34.5 m3/m2/day at the peak. The effluent's BOD 14.6 mg/L and its suspended solids 20, within
the 30 and 100 of the standards for other areas. The plant treats 0.793 MLD, set by the aeration tanks' volume, which the inflow
reaches in 2043.3; the flow of 2058 needs 0.166 MLD more. tests/handcheck/check_sewage_treatment.py reproduces the results
independently.

Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.engineering import activated_sludge as asp
from app.engineering import cpheeo_sewerage as cps
from app.engineering import discharge, hydraulics, pumping
from app.engineering import unit_processes as up
from app.engineering.trace import CalcSheet
from app.modules.sewerage.domain.network import _f

ELEMENT_TYPE = "sewage_treatment_plant"
ENGINE_VERSION = "1.0.0"
REF = cps.CODE
DISCHARGE = "MoEFCC STP Standards:2017"  # discharge.CODE, named here for the clause index
CODE_BASIS = (REF, DISCHARGE)

SLUDGE_SG = 1.02  # the specific gravity of a primary sludge, as commonly taken
SRT_SAFETY = 2.0  # the least sludge age over the washout's, as commonly taken

Process = Literal["conventional", "extended"]
Strength = Literal["per_head", "measured"]
Standard = Literal["metro", "other", "consent"]
BarShape = Literal["rectangular", "rounded_front", "circular", "rounded", "teardrop"]

PROCESS_LABELS = {k: p.label for k, p in cps.PROCESSES.items()}
STRENGTH_LABELS = {"per_head": "From the loads a head a day and the population", "measured": "Measured: its BOD and suspended solids"}
STANDARD_LABELS = {
    "metro": "Metro cities and the state capitals named: BOD 20, suspended solids 50 mg/L",
    "other": "Other areas: BOD 30, suspended solids 100 mg/L",
    "consent": "The pollution control board's consent: the limits entered",
}
BAR_LABELS = {k: label for k, (label, _beta) in up.BAR_FACTORS.items()}

# The saved sewer network whose main outfall's flows, years, populations and ground fill the fields (D97)
IMPORT_NETWORK = {
    "element_type": "sewer_network", "title": "Sewer network",
    "fields": {"first_year": "first_year", "design_year": "design_year", "present_average_lps": "inflow_present_average_lps",
               "present_peak_lps": "inflow_present_peak_lps", "design_average_lps": "inflow_design_average_lps",
               "design_peak_lps": "inflow_design_peak_lps", "population_first": "first_population", "population_design": "population",
               "site_level_m": "outfall_ground"},
}

_HEAD, _MEASURED = {"strength": "per_head"}, {"strength": "measured"}
_CONV, _CONSENT = {"process": "conventional"}, {"standard": "consent"}


class TreatmentInput(BaseModel):
    """Everything the sewage treatment plant reads. Flows in litres a second, sizes in metres, concentrations in mg/L."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("Sahyadri Nagar zone 1 treatment plant", "Treatment plant", "Plant", min_length=1, max_length=40)
    process: Process = _f("extended", "Process", "Plant", labels=PROCESS_LABELS,
                          description="Extended aeration for a small plant, its sludge stabilised in the aeration tanks; the conventional "
                                      "process, with primary settling, for a larger one")
    inflow_source: str = _f("Sewer network Sahyadri Nagar sewer zone 1", "Source of the inflow", "Inflow", max_length=120,
                            import_from=IMPORT_NETWORK,
                            description="The saved sewer network whose main outfall's flows, years, populations and ground fill the fields")
    first_year: int = _f(2028, "First year", "Inflow", year=True, ge=1900, le=2200)
    design_year: int = _f(2058, "Design year", "Inflow", year=True, ge=1900, le=2200, description="The network's")
    present_average_lps: float = _f(7.163, "Average flow, first year", "Inflow", "L/s", gt=0, le=100_000,
                                    description="The sewage with the infiltration and other flows, not peaked")
    present_peak_lps: float = _f(21.421, "Peak flow, first year", "Inflow", "L/s", gt=0, le=100_000)
    design_average_lps: float = _f(11.097, "Average flow, design year", "Inflow", "L/s", gt=0, le=100_000)
    design_peak_lps: float = _f(33.222, "Peak flow, design year", "Inflow", "L/s", gt=0, le=100_000)
    plant_year: int | None = _f(None, "Year the plant is for", "Inflow", year=True, blank="15 years on", ge=1900, le=2200,
                                description="Blank: 15 years from the first, as the manual designs a treatment plant, built in modules")
    strength: Strength = _f("per_head", "Strength of the sewage", "Sewage", labels=STRENGTH_LABELS)
    population_first: int = _f(5703, "Population, first year", "Sewage", show_if=_HEAD, ge=1, le=50_000_000,
                               description="Served by the plant: the network's at its main outfall")
    population_design: int = _f(8850, "Population, design year", "Sewage", show_if=_HEAD, ge=1, le=50_000_000)
    bod_head_g: float = _f(30.0, "BOD a head a day", "Sewage", "g", show_if=_HEAD, gt=0, le=200,
                           description="27 to 50 g as commonly published for Indian towns: illustrative in the worked example")
    tss_head_g: float = _f(40.0, "Suspended solids a head a day", "Sewage", "g", show_if=_HEAD, gt=0, le=300,
                           description="Illustrative in the worked example: from the survey of the town's sewage")
    bod_mgl: float = _f(250.0, "BOD", "Sewage", "mg/L", show_if=_MEASURED, gt=0, le=5000, description="Of the sewage, from tests")
    tss_mgl: float = _f(300.0, "Suspended solids", "Sewage", "mg/L", show_if=_MEASURED, gt=0, le=10_000)
    temperature_c: float = _f(20.0, "Sewage temperature, the coldest", "Sewage", "°C", ge=5, le=40,
                              description="For the grit's settling and the cells' growth, both slowest when cold")
    site_level_m: float = _f(584.35, "Level of the site", "Sewage", "m", ge=-500, le=6000,
                             description="Above the sea, for the oxygen's saturation and the blowers' air: the outfall's ground when taken "
                                         "from a network")
    standard: Standard = _f("other", "Standards for the effluent", "Effluent", labels=STANDARD_LABELS,
                            description="As notified for sewage treatment plants; the board's consent may set stricter limits")
    bod_limit_mgl: float = _f(10.0, "BOD, the most", "Effluent", "mg/L", show_if=_CONSENT, gt=0, le=100)
    tss_limit_mgl: float = _f(20.0, "Suspended solids, the most", "Effluent", "mg/L", show_if=_CONSENT, gt=0, le=200)
    effluent_tss_mgl: float = _f(20.0, "Suspended solids leaving the secondary tanks", "Effluent", "mg/L", gt=0, le=200,
                                 description="What the secondary settling tanks let through: 10 to 30 mg/L as commonly taken")
    screens: int = _f(1, "Screens working", "Screens", ge=1, le=10, description="Mechanically raked bar screens, each in its own channel")
    screens_standby: int = _f(1, "Screens standby", "Screens", ge=0, le=5,
                              description="A hand-raked screen in a channel beside them, for when one is out of use")
    bar_spacing_mm: float = _f(20.0, "Clear spacing of the bars", "Screens", "mm", ge=3, le=150)
    bar_mm: float = _f(10.0, "Thickness of the bars", "Screens", "mm", gt=0, le=50)
    bar_shape: BarShape = _f("rectangular", "Shape of the bars", "Screens", labels=BAR_LABELS)
    screen_angle_deg: float = _f(60.0, "Angle to the horizontal", "Screens", "°", ge=30, le=90,
                                 description="45 to 60 degrees for a hand-raked screen, 60 to 90 for a mechanically raked one, as commonly taken")
    screen_width_m: float | None = _f(None, "Width of a screen's channel", "Screens", "m", blank="sized", ge=0.1, le=10,
                                      description="Blank: the least for the velocity through the openings at the peak and the head lost "
                                                  "half clogged, no narrower than the least width of a channel, to 0.05 m above")
    screen_loss_max_m: float = _f(0.15, "Head loss allowed, half clogged", "Screens", "m", gt=0, le=2,
                                  description="Before the screen is raked: 0.15 m as commonly allowed")
    grit_channels: int = _f(1, "Grit channels working", "Grit chambers", ge=1, le=10)
    grit_standby: int = _f(1, "Grit channels standby", "Grit chambers", ge=0, le=5)
    grit_mm: float = _f(0.15, "Smallest grit removed", "Grit chambers", "mm", ge=0.05, le=2, description="0.15 to 0.2 mm as commonly taken")
    grit_sg: float = _f(2.65, "Specific gravity of the grit", "Grit chambers", ge=1.1, le=5)
    grit_velocity: float = _f(0.3, "Velocity along a channel", "Grit chambers", "m/s", gt=0, le=1,
                              description="Held at every flow by the proportional weir at the channel's end")
    depth_max_m: float = _f(0.3, "Depth of flow at the peak, the most", "Grit chambers", "m", gt=0, le=5,
                            description="In the grit channels and the screens' channels, their floors level: the channels' depth less the "
                                        "free board")
    grit_allowance: float = _f(1.5, "Length over the settling length", "Grit chambers", ge=1, le=3,
                               description="The allowance for the turbulence at the inlet and the outlet: 1.5 as commonly taken")
    channel_least_m: float = _f(0.3, "Least width of a channel", "Grit chambers", "m", gt=0, le=5,
                                description="Of the screens' and grit channels, for raking and cleaning")
    grit_width_m: float | None = _f(None, "Width of a grit channel", "Grit chambers", "m", blank="sized", ge=0.1, le=10,
                                    description="Blank: the least for the depth at the peak, no narrower than the least width, to 0.05 m above")
    grit_length_m: float | None = _f(None, "Length of a grit channel", "Grit chambers", "m", blank="sized", ge=0.5, le=100,
                                     description="Blank: the least for the grit to settle, to 0.1 m above")
    weir_base_m: float = _f(0.05, "Height of the weir's rectangular base", "Grit chambers", "m", gt=0, le=1,
                            description="Of the proportional weir: below it the weir runs as a rectangular notch")
    primary_tanks: int = _f(2, "Primary tanks", "Primary settling", show_if=_CONV, ge=1, le=20)
    primary_depth_m: float = _f(3.0, "Side water depth", "Primary settling", "m", show_if=_CONV, ge=1.5, le=6,
                                description="2.5 to 3.5 m as commonly taken")
    primary_bod_pct: float = _f(30.0, "BOD removed", "Primary settling", "%", show_if=_CONV, ge=0, le=60,
                                description="25 to 40 per cent as commonly published")
    primary_tss_pct: float = _f(60.0, "Suspended solids removed", "Primary settling", "%", show_if=_CONV, ge=0, le=90,
                                description="50 to 70 per cent as commonly published")
    primary_sludge_pct: float = _f(4.0, "Solids in the primary sludge", "Primary settling", "%", show_if=_CONV, gt=0, le=15,
                                   description="3 to 6 per cent as commonly taken")
    primary_diameter_m: float | None = _f(None, "Diameter of a primary tank", "Primary settling", "m", blank="sized", show_if=_CONV, ge=2,
                                          le=80, description="Blank: the least for the loadings and the detention, to 0.1 m above")
    mlss_mgl: float = _f(3500.0, "MLSS", "Aeration", "mg/L", ge=500, le=10_000,
                         description="The mixed liquor's suspended solids: 1500 to 3000 mg/L for the conventional process, 3000 to 5000 "
                                     "for extended aeration, as commonly published from the manual")
    srt_d: float = _f(25.0, "Sludge age", "Aeration", "days", gt=0, le=100,
                      description="The mean cell residence time: 5 to 8 days for the conventional process, 20 to 30 for extended aeration")
    vss_share: float = _f(0.8, "Volatile share of the MLSS", "Aeration", ge=0.4, le=0.95,
                          description="The MLVSS over the MLSS, the cells' share: 0.8 as commonly taken")
    yield_y: float = _f(0.6, "Yield", "Aeration", "kg/kg", ge=0.2, le=1.0,
                        description="Kg of cells (VSS) grown for each kg of BOD used, at 20 °C: 0.4 to 0.8, 0.6 typical")
    decay_kd: float = _f(0.06, "Endogenous decay", "Aeration", "1/day", ge=0, le=0.3, description="At 20 °C: 0.025 to 0.075, 0.06 typical")
    rate_k: float = _f(5.0, "Greatest rate of use", "Aeration", "1/day", gt=0, le=20,
                       description="Kg of BOD a day for each kg of the cells, at 20 °C: 2 to 10, 5 typical")
    half_ks: float = _f(60.0, "Half-velocity constant", "Aeration", "mg/L", gt=0, le=500, description="As BOD: 25 to 100, 60 typical")
    nitrified_mgl: float = _f(25.0, "Ammonia nitrified", "Aeration", "mg/L", ge=0, le=100,
                              description="As nitrogen: the TKN less what the cells take up and what leaves; 0 for a process not to nitrify")
    aeration_tanks: int = _f(2, "Aeration tanks", "Aeration", ge=1, le=20)
    aeration_depth_m: float = _f(4.0, "Depth of water", "Aeration", "m", ge=1.5, le=10)
    aeration_ratio: float = _f(2.0, "Length over width", "Aeration", ge=1, le=20, description="For the tanks' plan when it is sized")
    aeration_width_m: float | None = _f(None, "Width of a tank", "Aeration", "m", blank="sized", ge=1, le=100,
                                        description="Blank: for the volume needed at the length over width, to 0.1 m above")
    aeration_length_m: float | None = _f(None, "Length of a tank", "Aeration", "m", blank="sized", ge=1, le=300,
                                         description="Blank: for the volume needed at the width, to 0.1 m above")
    svi: float = _f(100.0, "Sludge volume index", "Aeration", "mL/g", ge=30, le=400,
                    description="The return sludge settles to 10^6 / SVI mg/L: about 100 for a sludge that settles well")
    air_temperature_c: float = _f(30.0, "Sewage temperature, the warmest", "Air", "°C", ge=5, le=45,
                                  description="For the oxygen's saturation, least when warm")
    inlet_temperature_c: float = _f(40.0, "Air at the blowers' inlet, the hottest", "Air", "°C", ge=-10, le=55)
    do_mgl: float = _f(2.0, "Oxygen kept in the tanks", "Air", "mg/L", ge=0.5, le=4, description="1 to 2 mg/L as commonly published")
    alpha: float = _f(0.5, "Alpha", "Air", ge=0.2, le=1.0,
                      description="The transfer in the mixed liquor over that in clean water: 0.4 to 0.8 for fine bubble diffusers")
    beta: float = _f(0.95, "Beta", "Air", ge=0.7, le=1.0, description="The oxygen's saturation in the sewage over that in clean water")
    sote_pct: float = _f(20.0, "Standard transfer efficiency", "Air", "%", gt=0, le=60,
                         description="Of the diffusers at their submergence, from their maker: illustrative in the worked example")
    oxygen_peak: float = _f(1.5, "Peak oxygen demand over the average", "Air", ge=1, le=4,
                            description="The blowers are for the peak: 1.5 as commonly taken")
    diffuser_height_m: float = _f(0.3, "Diffusers above the floor", "Air", "m", ge=0, le=2)
    air_loss_m: float = _f(0.5, "Losses in the air pipes and diffusers", "Air", "m", ge=0, le=5,
                           description="As a head of water, from the diffusers' maker")
    blowers: int = _f(1, "Blowers working", "Air", ge=1, le=20)
    blowers_standby: int = _f(1, "Blowers standby", "Air", ge=0, le=10)
    blower_efficiency_pct: float = _f(70.0, "Blower's efficiency", "Air", "%", ge=30, le=95)
    secondary_tanks: int = _f(2, "Secondary tanks", "Secondary settling", ge=1, le=20)
    secondary_depth_m: float = _f(3.5, "Side water depth", "Secondary settling", "m", ge=2, le=7, description="3.5 to 4.5 m as commonly taken")
    secondary_diameter_m: float | None = _f(None, "Diameter of a secondary tank", "Secondary settling", "m", blank="sized", ge=2, le=80,
                                            description="Blank: the least for the surface, solids and weir loadings, to 0.1 m above")

    @model_validator(mode="after")
    def _consistent(self) -> TreatmentInput:
        if self.design_year <= self.first_year:
            raise ValueError("The design year must come after the first year.")
        if self.plant_year is not None and not self.first_year <= self.plant_year <= self.design_year:
            raise ValueError(f"The year the plant is for must lie within the first and design years, {self.first_year} to "
                             f"{self.design_year}.")
        if self.present_peak_lps < self.present_average_lps or self.design_peak_lps < self.design_average_lps:
            raise ValueError("A peak flow cannot be less than the average flow of its year.")
        x_r = 1.0e6 / self.svi
        if self.mlss_mgl >= x_r:
            raise ValueError(f"The return sludge, 10^6 / SVI = {x_r:.0f} mg/L, must be thicker than the MLSS: lower the MLSS or the "
                             "sludge volume index.")
        k = asp.at_temperature(self.rate_k, self.temperature_c)
        kd = asp.at_temperature(self.decay_kd, self.temperature_c)
        if self.srt_d * (self.yield_y * k - kd) <= 1.0:
            least = f": enter more than {1.0 / (self.yield_y * k - kd):.2f} days" if self.yield_y * k > kd else ""
            raise ValueError(f"The sludge age, {self.srt_d:g} days, is too short for the cells to grow at {self.temperature_c:g} °C{least}.")
        cs = asp.oxygen_saturation(self.air_temperature_c) * hydraulics.atmospheric_head(self.site_level_m) / hydraulics.atmospheric_head(0.0)
        if self.beta * cs <= self.do_mgl:
            raise ValueError(f"The oxygen kept in the tanks must be below its saturation in the sewage, {self.beta * cs:.2f} mg/L at "
                             f"{self.air_temperature_c:g} °C and the site's level.")
        if self.diffuser_height_m >= self.aeration_depth_m:
            raise ValueError("The diffusers must lie below the water in the aeration tanks.")
        return self


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def _up(x: float, step: float = 0.1) -> float:
    """Rounded up to the step, a whisker of rounding noise forgiven."""
    return round(math.ceil(x / step - 1e-9) * step, 9)


def _circle(area: float) -> float:
    return math.sqrt(4.0 * area / math.pi)


# The units, each sized by its own function so that the hand check can plant a fault in one (D100).

@dataclass(frozen=True)
class Flow:
    year: int
    share: float  # of the way from the first year to the design year
    average_lps: float
    peak_lps: float
    average: float  # m3/day
    peak: float  # m3/s
    factor: float  # the peak over the average
    population: float | None


def design_flow(inp: TreatmentInput) -> Flow:
    """The plant's year and its flows, straight between the first and design years (interpretation 354)."""
    t0, td = inp.first_year, inp.design_year
    tp = inp.plant_year if inp.plant_year is not None else min(t0 + cps.DESIGN_PERIOD_TREATMENT, td)
    s = (tp - t0) / (td - t0)
    qa = inp.present_average_lps + (inp.design_average_lps - inp.present_average_lps) * s
    qp = inp.present_peak_lps + (inp.design_peak_lps - inp.present_peak_lps) * s
    pop = inp.population_first + (inp.population_design - inp.population_first) * s if inp.strength == "per_head" else None
    return Flow(tp, s, qa, qp, 86.4 * qa, qp / 1000.0, qp / qa, pop)


@dataclass(frozen=True)
class Sewage:
    bod: float  # mg/L
    tss: float
    bod_load: float  # kg/day
    tss_load: float


def design_sewage(inp: TreatmentInput, flow: Flow) -> Sewage:
    """The sewage's BOD and suspended solids (interpretation 355)."""
    if flow.population is not None:
        bl, tl = inp.bod_head_g * flow.population / 1000.0, inp.tss_head_g * flow.population / 1000.0
        return Sewage(1000.0 * bl / flow.average, 1000.0 * tl / flow.average, bl, tl)
    return Sewage(inp.bod_mgl, inp.tss_mgl, inp.bod_mgl * flow.average / 1000.0, inp.tss_mgl * flow.average / 1000.0)


@dataclass(frozen=True)
class Grit:
    nu: float  # m2/s
    settling: float  # m/s
    re: float
    cd: float
    q: float  # m3/s along each working channel at the peak
    width_need: float
    width: float
    depth: float  # m at the peak
    length_need: float
    length: float
    detention: float  # s at the peak
    loading: float  # m3/m2/day at the peak


def design_grit(inp: TreatmentInput, flow: Flow) -> Grit:
    """The grit channels, their velocity held by proportional weirs (interpretation 357)."""
    nu = hydraulics.dynamic_viscosity(inp.temperature_c) / hydraulics.RHO
    vs, re, cd = up.settling_velocity(inp.grit_mm / 1000.0, inp.grit_sg, nu)
    q = flow.peak / inp.grit_channels
    need = q / (inp.grit_velocity * inp.depth_max_m)
    width = _up(max(need, inp.channel_least_m), 0.05) if inp.grit_width_m is None else inp.grit_width_m
    depth = q / (width * inp.grit_velocity)
    l_need = inp.grit_allowance * depth * inp.grit_velocity / vs
    length = _up(l_need) if inp.grit_length_m is None else inp.grit_length_m
    return Grit(nu, vs, re, cd, q, need, width, depth, l_need, length, length / inp.grit_velocity, 86400.0 * q / (width * length))


@dataclass(frozen=True)
class Weir:
    base: float  # m, the width of its rectangular base
    crest: float  # m, the crest below the channel's floor
    head_peak: float  # m of water over the crest at the peak
    flow_peak: float  # m3/s over it then, as a check
    depth_first: float  # m in the channel at the first year's average flow
    head_first: float
    top: float  # m over the crest at the channels' most depth
    profile: list[tuple[float, float]]  # (height above the crest, width of the opening)


def design_weir(inp: TreatmentInput, grit: Grit) -> Weir:
    """The proportional weir at a grit channel's end (interpretation 358)."""
    a = inp.weir_base_m
    b = up.sutro_base(grit.width, inp.grit_velocity, a)
    crest = a / 3.0
    hp = grit.depth + crest
    y0 = inp.present_average_lps / 1000.0 / inp.grit_channels / (grit.width * inp.grit_velocity)
    top = max(inp.depth_max_m, grit.depth) + crest
    # the heights closer together near the base, where the opening narrows fastest
    heights = [0.0, a] + [a + (top - a) * (k / 12.0) ** 2 for k in range(1, 13)] if top > a else [0.0, a]
    profile = [(z, b if z <= a else up.sutro_width(b, a, z - a)) for z in heights]
    return Weir(b, crest, hp, up.sutro_flow(b, a, hp), y0, y0 + crest, top, profile)


@dataclass(frozen=True)
class Screens:
    q: float  # m3/s through each working screen at the peak
    depth: float  # m
    clear: float  # the open share of the width, b / (b + t)
    width_velocity: float  # for the velocity through the openings
    width_loss: float  # for the head lost half clogged
    width: float
    approach: float  # m/s
    through: float  # m/s
    beta: float
    loss_clean: float  # m
    through_clogged: float  # m/s half clogged
    loss_clogged: float  # m


def design_screens(inp: TreatmentInput, flow: Flow, grit: Grit) -> Screens:
    """The bar screens in their channels, at the grit channels' depth (interpretation 356)."""
    q = flow.peak / inp.screens
    d = grit.depth
    b, t = inp.bar_spacing_mm / 1000.0, inp.bar_mm / 1000.0
    clear = b / (b + t)
    sin = math.sin(math.radians(inp.screen_angle_deg))
    need_v = q * sin / (clear * d * cps.SCREEN_VELOCITY_MAX)
    # half clogged, h = (K / B)^2 ((2 sin(theta) / c)^2 - 1) / (2 g C) with K = q / y: the width for the loss allowed
    grow = (2.0 * sin / clear) ** 2 - 1.0
    need_h = q / d * math.sqrt(grow / (2.0 * hydraulics.G * up.SCREEN_CLOGGED * inp.screen_loss_max_m)) if grow > 0.0 else 0.0
    width = _up(max(need_v, need_h, inp.channel_least_m), 0.05) if inp.screen_width_m is None else inp.screen_width_m
    u = q / (width * d)
    v = u * sin / clear
    beta = up.BAR_FACTORS[inp.bar_shape][1]
    return Screens(q, d, clear, need_v, need_h, width, u, v, beta, up.kirschmer_loss(beta, t, b, u, inp.screen_angle_deg), 2.0 * v,
                   up.screen_loss(2.0 * v, u, up.SCREEN_CLOGGED))


@dataclass(frozen=True)
class Primary:
    q: float  # m3/day into each at the average
    q_peak: float  # m3/day at the peak
    area_avg: float  # m2 for the surface loading at the average
    area_peak: float
    area_det: float  # for the least detention
    d_weir: float  # m for the weir loading
    d_need: float
    diameter: float
    area: float
    sor: float  # m3/m2/day
    sor_peak: float
    detention: float  # h
    weir: float  # m3/m/day
    bod: float  # mg/L leaving
    tss: float
    sludge: float  # kg/day of dry solids
    sludge_m3: float  # m3/day


def design_primary(inp: TreatmentInput, flow: Flow, sewage: Sewage) -> Primary:
    """The primary settling tanks, circular (interpretation 359)."""
    n = inp.primary_tanks
    q, qp = flow.average / n, 86400.0 * flow.peak / n
    a_avg, a_pk = q / cps.PRIMARY_SOR[0], qp / cps.PRIMARY_SOR[1]
    a_det = q * cps.PRIMARY_DETENTION_H[0] / (24.0 * inp.primary_depth_m)
    d_w = q / (math.pi * cps.PRIMARY_WEIR)
    d_need = max(_circle(a_avg), _circle(a_pk), _circle(a_det), d_w)
    dia = _up(d_need) if inp.primary_diameter_m is None else inp.primary_diameter_m
    area = math.pi * dia * dia / 4.0
    sludge = sewage.tss_load * inp.primary_tss_pct / 100.0
    return Primary(q, qp, a_avg, a_pk, a_det, d_w, d_need, dia, area, q / area, qp / area, 24.0 * area * inp.primary_depth_m / q,
                   q / (math.pi * dia), sewage.bod * (1.0 - inp.primary_bod_pct / 100.0), sewage.tss * (1.0 - inp.primary_tss_pct / 100.0),
                   sludge, sludge / (SLUDGE_SG * inp.primary_sludge_pct / 100.0 * 1000.0))


@dataclass(frozen=True)
class Aeration:
    s0: float  # mg/L of BOD into the tanks
    k: float  # 1/day at the coldest
    kd: float
    srt_min: float  # days, the washout's
    s: float  # mg/L of soluble BOD left
    x_v: float  # mg/L, the MLVSS
    need: float  # m3
    width_need: float
    width: float
    length: float
    volume: float  # m3 provided
    hrt: float  # h
    fm: float  # 1/day on the MLSS
    cells: float  # kg of VSS grown a day
    sludge: float  # kg of suspended solids wasted a day


def kinetics(inp: TreatmentInput) -> tuple[float, float, float]:
    """The greatest rate of use and the decay at the sewage's coldest, and the soluble BOD the cells leave (interpretation 360)."""
    t = inp.temperature_c
    k, kd = asp.at_temperature(inp.rate_k, t), asp.at_temperature(inp.decay_kd, t)
    return k, kd, asp.effluent_bod(inp.half_ks, k, inp.yield_y, kd, inp.srt_d)


def design_aeration(inp: TreatmentInput, flow: Flow, s0: float) -> Aeration:
    """The aeration tanks by the sludge age and the MLSS (interpretation 360), for cells that leave less BOD than reaches them: the
    engine stops before sizing them otherwise."""
    k, kd, s = kinetics(inp)
    y, srt = inp.yield_y, inp.srt_d
    x_v = inp.vss_share * inp.mlss_mgl
    need = asp.aeration_volume(flow.average, s0, s, x_v, y, kd, srt)
    n, h = inp.aeration_tanks, inp.aeration_depth_m
    w_need = math.sqrt(need / (n * h * inp.aeration_ratio))
    w = _up(w_need) if inp.aeration_width_m is None else inp.aeration_width_m
    length = _up(need / (n * h * w)) if inp.aeration_length_m is None else inp.aeration_length_m
    vol = n * length * w * h
    cells = asp.cells_grown(flow.average, s0, s, y, kd, srt)
    return Aeration(s0, k, kd, asp.washout_srt(inp.half_ks, k, y, kd, s0), s, x_v, need, w_need, w, length, vol,
                    24.0 * vol / flow.average, flow.average * s0 / (vol * inp.mlss_mgl), cells, cells / inp.vss_share)


@dataclass(frozen=True)
class Sludge:
    x_r: float  # mg/L of the return sludge
    ratio: float  # R, of the average flow
    returned: float  # m3/day
    effluent: float  # kg/day of suspended solids leaving in the effluent
    waste_flow: float  # m3/day drawn from the return


def design_sludge(inp: TreatmentInput, flow: Flow, aer: Aeration) -> Sludge:
    """The return and waste sludge (interpretation 361)."""
    x_r, x, x_e = 1.0e6 / inp.svi, inp.mlss_mgl, inp.effluent_tss_mgl
    r = x / (x_r - x)
    return Sludge(x_r, r, r * flow.average, flow.average * x_e / 1000.0, (1000.0 * aer.sludge - flow.average * x_e) / (x_r - x_e))


@dataclass(frozen=True)
class Air:
    carbon: float  # kg of oxygen a day for the BOD
    nitrogen: float  # for the nitrification
    aor: float  # kg/day, the average
    cs_20: float  # mg/L
    cs_t: float  # at the warmest, at the sea's level
    pressure: float  # the site's over the sea's
    cs_field: float  # at the warmest and the site
    sotr: float  # kg/h at the standard conditions, the average
    sotr_peak: float
    air: float  # m3/h of standard air, the average
    air_peak: float
    each: float  # m3/h from each working blower at the peak
    mass: float  # kg/s
    h_atm: float  # m of water, the atmosphere at the site
    head: float  # m of water the blowers work against
    ratio: float  # p2 / p1
    power: float  # kW of a blower
    motor: float | None  # kW, the rating


def design_air(inp: TreatmentInput, flow: Flow, aer: Aeration) -> Air:
    """The oxygen, the air and the blowers (interpretation 362)."""
    oc, on = asp.oxygen_demand(flow.average, aer.s0, aer.s, aer.cells, inp.nitrified_mgl)
    aor = oc + on
    cs20, cst = asp.oxygen_saturation(20.0), asp.oxygen_saturation(inp.air_temperature_c)
    h_atm = hydraulics.atmospheric_head(inp.site_level_m)
    pr = h_atm / hydraulics.atmospheric_head(0.0)
    csf = cst * pr
    sotr = asp.standard_oxygen(aor, cs20, csf, inp.do_mgl, inp.alpha, inp.beta, inp.air_temperature_c) / 24.0
    sotr_p = inp.oxygen_peak * sotr
    e = inp.sote_pct / 100.0
    air, air_p = asp.air_for_oxygen(sotr, e), asp.air_for_oxygen(sotr_p, e)
    each = air_p / inp.blowers
    mass = asp.AIR_DENSITY * each / 3600.0
    head = inp.aeration_depth_m - inp.diffuser_height_m + inp.air_loss_m
    ratio = (h_atm + head) / h_atm
    power = asp.blower_power(mass, inp.inlet_temperature_c, ratio, inp.blower_efficiency_pct / 100.0)
    return Air(oc, on, aor, cs20, cst, pr, csf, sotr, sotr_p, air, air_p, each, mass, h_atm, head, ratio, power,
               pumping.motor_rating(power))


@dataclass(frozen=True)
class Secondary:
    q: float  # m3/day into each at the average
    q_peak: float
    q_r: float  # m3/day of return sludge through each
    area_sor: float
    area_sor_peak: float
    area_solids: float
    area_solids_peak: float
    d_weir: float
    d_need: float
    diameter: float
    area: float
    sor: float  # m3/m2/day
    sor_peak: float
    solids: float  # kg/m2/day
    solids_peak: float
    weir: float  # m3/m/day
    detention: float  # h at the average


def design_secondary(inp: TreatmentInput, flow: Flow, sludge: Sludge) -> Secondary:
    """The secondary settling tanks, circular (interpretation 363)."""
    proc = cps.PROCESSES[inp.process]
    n, x = inp.secondary_tanks, inp.mlss_mgl / 1000.0  # kg/m3
    q, qp, qr = flow.average / n, 86400.0 * flow.peak / n, sludge.returned / n
    a1, a2 = q / proc.sor[0], qp / proc.sor[1]
    a3, a4 = (q + qr) * x / proc.solids[0], (qp + qr) * x / proc.solids[1]
    d_w = q / (math.pi * cps.SECONDARY_WEIR)
    d_need = max(_circle(a1), _circle(a2), _circle(a3), _circle(a4), d_w)
    dia = _up(d_need) if inp.secondary_diameter_m is None else inp.secondary_diameter_m
    area = math.pi * dia * dia / 4.0
    return Secondary(q, qp, qr, a1, a2, a3, a4, d_w, d_need, dia, area, q / area, qp / area, (q + qr) * x / area, (qp + qr) * x / area,
                     q / (math.pi * dia), 24.0 * area * inp.secondary_depth_m / q)


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped",
        "stop_message": message, "checks_passed": 0, "checks_total": 0, "max_utilisation": None, "key_results": [], "data": {},
        "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }


def limits(inp: TreatmentInput) -> tuple[str, float, float]:
    """The effluent's limits of BOD and suspended solids, mg/L, with the standard's label (interpretation 364)."""
    if inp.standard == "consent":
        return STANDARD_LABELS["consent"], inp.bod_limit_mgl, inp.tss_limit_mgl
    label, bod, tss = discharge.AREAS[inp.standard]
    return label, bod, tss


def _reaches(inp: TreatmentInput, mld: float) -> float | None:
    """The year the average inflow, straight between the first and design years, reaches a flow (MLD); None if it does not by the
    design year."""
    a0, ad = 0.0864 * inp.present_average_lps, 0.0864 * inp.design_average_lps
    if mld <= a0:
        return float(inp.first_year)
    if mld > ad or ad <= a0:
        return None
    return inp.first_year + (inp.design_year - inp.first_year) * (mld - a0) / (ad - a0)


def design_sewage_treatment_plant(inp: TreatmentInput) -> dict[str, Any]:
    sheet = CalcSheet()
    proc = cps.PROCESSES[inp.process]
    conventional = inp.process == "conventional"
    t0, td = inp.first_year, inp.design_year
    flow = design_flow(inp)
    tp = flow.year
    q = flow.average
    sew = design_sewage(inp, flow)
    grit = design_grit(inp, flow)
    weir = design_weir(inp, grit)
    scr = design_screens(inp, flow, grit)
    prim = design_primary(inp, flow, sew) if conventional else None
    s0 = prim.bod if prim else sew.bod
    k, kd, s_left = kinetics(inp)
    x_v = inp.vss_share * inp.mlss_mgl
    factors: list[tuple[str, float]] = []  # the flow each check bound by the flow allows, a multiple of the design flow

    # Inflow
    sheet.section("Inflow")
    sheet.step("Interpretation 354", "Source of the inflow", "", "", inp.inflow_source.strip() or "Entered", "")
    sheet.step("Input", f"Average flow in {t0}", "Q_a0", "", inp.present_average_lps, "L/s", 3)
    sheet.step("Input", f"Peak flow in {t0}", "Q_0", "", inp.present_peak_lps, "L/s", 3)
    sheet.step("Input", f"Average flow in {td}", "Q_ad", "", inp.design_average_lps, "L/s", 3)
    sheet.step("Input", f"Peak flow in {td}", "Q_d", "", inp.design_peak_lps, "L/s", 3)
    if inp.plant_year is None:
        sheet.step("Interpretation 354", "Year the plant is for, the manual's design period of a treatment plant on", "t_p = t_0 + T_t",
                   f"{t0} + {cps.DESIGN_PERIOD_TREATMENT}", f"{tp}", "")
    else:
        sheet.step("Input", "Year the plant is for", "t_p", "", f"{tp}", "")
    sheet.check("design_period", REF, "Design period of the treatment plant from the first year, not less than the manual's", "t_p - t_0",
                tp - t0, ">=", "T_t", cps.DESIGN_PERIOD_TREATMENT, "years", 0, ratio=False)
    span = f"({tp} - {t0}) / ({td} - {t0})"
    sheet.step("Interpretation 354", f"Average flow in {tp}", "Q_a = Q_a0 + (Q_ad - Q_a0) (t_p - t_0) / (t_d - t_0)",
               f"{inp.present_average_lps:g} + ({inp.design_average_lps:g} - {inp.present_average_lps:g}) x {span}", flow.average_lps, "L/s", 3)
    sheet.step("Interpretation 354", f"Peak flow in {tp}", "Q_p = Q_0 + (Q_d - Q_0) (t_p - t_0) / (t_d - t_0)",
               f"{inp.present_peak_lps:g} + ({inp.design_peak_lps:g} - {inp.present_peak_lps:g}) x {span}", flow.peak_lps, "L/s", 3)
    sheet.step("Interpretation 354", "Design flow, the average as a day's volume", "Q = 86.4 Q_a", f"86.4 x {_n(flow.average_lps, 3)}", q,
               "m^3/day", 1)
    sheet.step("Interpretation 354", "Design flow in megalitres a day", "Q / 1000", f"{_n(q, 1)} / 1000", q / 1000.0, "MLD", 3)
    sheet.step("Interpretation 354", "Peak factor at the plant", "F = Q_p / Q_a", f"{_n(flow.peak_lps, 3)} / {_n(flow.average_lps, 3)}",
               flow.factor, "", 2)

    # Sewage
    sheet.section("Sewage")
    if flow.population is not None:
        sheet.step("Input", f"Population in {t0}", "P_0", "", inp.population_first, "", 0)
        sheet.step("Input", f"Population in {td}", "P_d", "", inp.population_design, "", 0)
        sheet.step("Interpretation 355", f"Population in {tp}", "P = P_0 + (P_d - P_0) (t_p - t_0) / (t_d - t_0)",
                   f"{inp.population_first} + ({inp.population_design} - {inp.population_first}) x {span}", flow.population, "", 0)
        sheet.step("Input", "BOD a head a day", "b_B", "", inp.bod_head_g, "g", 1)
        sheet.step("Input", "Suspended solids a head a day", "b_S", "", inp.tss_head_g, "g", 1)
        sheet.step("Interpretation 355", "BOD load", "L_B = b_B P / 1000", f"{inp.bod_head_g:g} x {_n(flow.population, 1)} / 1000",
                   sew.bod_load, "kg/day", 1)
        sheet.step("Interpretation 355", "Suspended solids load", "L_S = b_S P / 1000", f"{inp.tss_head_g:g} x {_n(flow.population, 1)} / 1000",
                   sew.tss_load, "kg/day", 1)
        sheet.step("Interpretation 355", "BOD of the sewage", "S_r = 1000 L_B / Q", f"1000 x {_n(sew.bod_load, 1)} / {_n(q, 1)}", sew.bod,
                   "mg/L", 1)
        sheet.step("Interpretation 355", "Suspended solids of the sewage", "X_s = 1000 L_S / Q", f"1000 x {_n(sew.tss_load, 1)} / {_n(q, 1)}",
                   sew.tss, "mg/L", 1)
    else:
        sheet.step("Input", "BOD of the sewage, measured", "S_r", "", sew.bod, "mg/L", 1)
        sheet.step("Input", "Suspended solids of the sewage, measured", "X_s", "", sew.tss, "mg/L", 1)
        sheet.step("Interpretation 355", "BOD load", "L_B = S_r Q / 1000", f"{sew.bod:g} x {_n(q, 1)} / 1000", sew.bod_load, "kg/day", 1)
        sheet.step("Interpretation 355", "Suspended solids load", "L_S = X_s Q / 1000", f"{sew.tss:g} x {_n(q, 1)} / 1000", sew.tss_load,
                   "kg/day", 1)
    sheet.step("Input", "Sewage temperature, the coldest", "T", "", inp.temperature_c, "°C", 1)

    # Screens
    sheet.section("Screens")
    sheet.step("Input", "Screens working, each in its own channel", "n_s", "", inp.screens, "", 0)
    sheet.check("screens_standby", "Interpretation 356", "A standby screen, hand raked, beside the working ones", "n_sb", inp.screens_standby,
                ">=", "1", 1, "", 0, ratio=False)
    sheet.step("Interpretation 356", "Peak flow through a screen", "q_s = Q_p / n_s", f"{_n(flow.peak, 5)} / {inp.screens}", scr.q, "m^3/s", 5)
    sheet.step("Interpretation 356", "Depth of flow at the peak, the grit channels' (the floors level)", "y_p", "", scr.depth, "m", 3)
    sheet.step("Input", "Clear spacing of the bars", "b", "", inp.bar_spacing_mm, "mm", 1)
    sheet.step("Input", "Thickness of the bars", "t", "", inp.bar_mm, "mm", 1)
    sheet.step("Input", "Angle of the screen to the horizontal", "theta", "", inp.screen_angle_deg, "°", 0)
    sheet.step("Interpretation 356", "Open share of the screen's width", "c = b / (b + t)", f"{inp.bar_spacing_mm:g} / ({inp.bar_spacing_mm:g} + "
               f"{inp.bar_mm:g})", scr.clear, "", 3)
    if inp.screen_width_m is None:
        sheet.step("Interpretation 356", "Width for the velocity through the openings at the peak", "B_v = q_s sin(theta) / (c y_p v_max)",
                   f"{_n(scr.q, 5)} x sin({inp.screen_angle_deg:g}) / ({_n(scr.clear, 3)} x {_n(scr.depth, 3)} x {cps.SCREEN_VELOCITY_MAX:g})",
                   scr.width_velocity, "m", 3)
        sheet.step("Interpretation 356", "Width for the head loss allowed half clogged, the velocity through the openings doubled",
                   "B_h = (q_s / y_p) sqrt(((2 sin(theta) / c)^2 - 1) / (2 g x 0.6 h_max))",
                   f"({_n(scr.q, 5)} / {_n(scr.depth, 3)}) x sqrt(((2 x sin({inp.screen_angle_deg:g}) / {_n(scr.clear, 3)})^2 - 1) / (2 x 9.81 x "
                   f"0.6 x {inp.screen_loss_max_m:g}))", scr.width_loss, "m", 3)
        sheet.step("Input", "Least width of a channel", "B_min", "", inp.channel_least_m, "m", 2)
        sheet.step("Interpretation 356", "Width of a screen's channel adopted, the greatest, to 0.05 m above", "B_s", "", scr.width, "m", 2)
    else:
        sheet.step("Input", "Width of a screen's channel", "B_s", "", scr.width, "m", 2)
    sheet.step("Interpretation 356", "Velocity approaching the screen, the same at every flow the weirs hold", "u = q_s / (B_s y_p)",
               f"{_n(scr.q, 5)} / ({scr.width:g} x {_n(scr.depth, 3)})", scr.approach, "m/s", 3)
    sheet.step("Interpretation 356", "Velocity through the openings, over the screen's inclined length", "v = u sin(theta) / c",
               f"{_n(scr.approach, 3)} x sin({inp.screen_angle_deg:g}) / {_n(scr.clear, 3)}", scr.through, "m/s", 3)
    sheet.check("screen_velocity", REF, "Velocity through the openings at the peak, not more than the manual's", "v", scr.through, "<=",
                "v_max", cps.SCREEN_VELOCITY_MAX, "m/s", 3)
    sheet.check("screen_approach", REF, "Velocity approaching the screen, not less than the manual's, for the grit not to settle", "u",
                scr.approach, ">=", "u_min", cps.SCREEN_APPROACH_MIN, "m/s", 3)
    sheet.step("Selected", f"Kirschmer's factor of the bars, {BAR_LABELS[inp.bar_shape].lower()}", "beta", "", scr.beta, "", 2)
    sheet.step("Interpretation 356", "Head lost through the clean screen, by Kirschmer's formula",
               "h_c = beta (t / b)^(4/3) (u^2 / 2g) sin(theta)",
               f"{scr.beta:g} x ({inp.bar_mm:g} / {inp.bar_spacing_mm:g})^(4/3) x ({_n(scr.approach, 3)}^2 / (2 x 9.81)) x sin({inp.screen_angle_deg:g})",
               scr.loss_clean, "m", 4)
    sheet.step("Interpretation 356", "Velocity through the openings half clogged", "v_c = 2 v", f"2 x {_n(scr.through, 3)}", scr.through_clogged,
               "m/s", 3)
    sheet.step("Interpretation 356", "Head lost half clogged, the openings as an orifice", "h_s = (v_c^2 - u^2) / (2 g x 0.6)",
               f"({_n(scr.through_clogged, 3)}^2 - {_n(scr.approach, 3)}^2) / (2 x 9.81 x 0.6)", scr.loss_clogged, "m", 4)
    sheet.check("screen_loss", "Interpretation 356", "Head lost half clogged, within that allowed before raking", "h_s", scr.loss_clogged, "<=",
                "h_max", inp.screen_loss_max_m, "m", 3)

    # Grit chambers
    sheet.section("Grit chambers")
    sheet.step("Input", "Grit channels working", "n_g", "", inp.grit_channels, "", 0)
    sheet.check("grit_standby", "Interpretation 357", "A standby grit channel beside the working ones", "n_gb", inp.grit_standby, ">=", "1", 1,
                "", 0, ratio=False)
    sheet.step("Input", "Smallest grit removed", "d", "", inp.grit_mm, "mm", 2)
    sheet.step("Input", "Specific gravity of the grit", "s", "", inp.grit_sg, "", 2)
    sheet.step("Interpretation 357", f"Kinematic viscosity of the sewage at {inp.temperature_c:g} °C, as water's by Vogel's equation",
               "nu = mu / rho", "", grit.nu * 1.0e6, "mm^2/s", 4)
    sheet.step("Interpretation 357", "Settling velocity of the grit, the transitional range's drag by iteration",
               "v_s = sqrt(4 g (s - 1) d / (3 C_D)), C_D = 24 / Re + 3 / sqrt(Re) + 0.34", "", grit.settling, "m/s", 5)
    sheet.step("Interpretation 357", "Reynolds number of the settling grain", "Re = v_s d / nu",
               f"{_n(grit.settling, 5)} x {inp.grit_mm:g} x 10^-3 / ({_n(grit.nu * 1.0e6, 4)} x 10^-6)", grit.re, "", 2)
    sheet.step("Interpretation 357", "Its drag coefficient", "C_D", "", grit.cd, "", 2)
    sheet.step("Interpretation 357", "Peak flow along a channel", "q_g = Q_p / n_g", f"{_n(flow.peak, 5)} / {inp.grit_channels}", grit.q,
               "m^3/s", 5)
    sheet.step("Input", "Velocity along a channel, held by its proportional weir", "v_h", "", inp.grit_velocity, "m/s", 2)
    sheet.check("grit_velocity_low", REF, "Velocity along a grit channel, not less than the manual's, for the organic matter to be carried "
                "through", "v_h", inp.grit_velocity, ">=", "v_h,min", cps.GRIT_VELOCITY[0], "m/s", 2, ratio=False)
    sheet.check("grit_velocity_high", REF, "Velocity along a grit channel, not more than the manual's, for the grit to settle and stay",
                "v_h", inp.grit_velocity, "<=", "v_h,max", cps.GRIT_VELOCITY[1], "m/s", 2, ratio=False)
    sheet.step("Input", "Depth of flow at the peak, the most", "y_max", "", inp.depth_max_m, "m", 2)
    if inp.grit_width_m is None:
        sheet.step("Interpretation 357", "Width for the most depth at the peak", "B_y = q_g / (v_h y_max)",
                   f"{_n(grit.q, 5)} / ({inp.grit_velocity:g} x {inp.depth_max_m:g})", grit.width_need, "m", 3)
        sheet.step("Interpretation 357", "Width of a grit channel adopted, not less than the least, to 0.05 m above", "B_g", "", grit.width, "m", 2)
    else:
        sheet.step("Input", "Width of a grit channel", "B_g", "", grit.width, "m", 2)
    sheet.step("Interpretation 357", "Depth of flow at the peak", "y_p = q_g / (B_g v_h)", f"{_n(grit.q, 5)} / ({grit.width:g} x "
               f"{inp.grit_velocity:g})", grit.depth, "m", 3)
    sheet.check("grit_depth", "Interpretation 357", "Depth of flow at the peak, within the channels' depth", "y_p", grit.depth, "<=", "y_max",
                inp.depth_max_m, "m", 3)
    factors.append(("grit channels' depth", inp.depth_max_m / grit.depth))
    sheet.step("Input", "Length over the settling length, for the turbulence", "f", "", inp.grit_allowance, "", 2)
    sheet.step("Interpretation 357", "Length for the grit to settle through the depth at the peak", "L_s = f y_p v_h / v_s",
               f"{inp.grit_allowance:g} x {_n(grit.depth, 3)} x {inp.grit_velocity:g} / {_n(grit.settling, 5)}", grit.length_need, "m", 2)
    if inp.grit_length_m is None:
        sheet.step("Interpretation 357", "Length of a grit channel adopted, to 0.1 m above", "L_g", "", grit.length, "m", 1)
    else:
        sheet.step("Input", "Length of a grit channel", "L_g", "", grit.length, "m", 2)
    sheet.check("grit_length", "Interpretation 357", "Length of a grit channel, not less than that for the grit to settle", "L_g", grit.length,
                ">=", "L_s", grit.length_need, "m", 2)
    factors.append(("grit channels' length", grit.length / grit.length_need))
    sheet.step("Interpretation 357", "Detention at the peak", "t_g = L_g / v_h", f"{grit.length:g} / {inp.grit_velocity:g}", grit.detention, "s", 1)
    sheet.step("Interpretation 357", "Surface loading at the peak", "86 400 q_g / (B_g L_g)", f"86400 x {_n(grit.q, 5)} / ({grit.width:g} x "
               f"{grit.length:g})", grit.loading, "m^3/m^2/day", 0)

    # Proportional weir
    a = inp.weir_base_m
    sheet.section("Proportional weir")
    sheet.step("Input", "Height of the weir's rectangular base", "a", "", a, "m", 3)
    sheet.step("Interpretation 358", "Base width of the weir, holding the channel's velocity at every flow",
               "b_w = B_g v_h / (C_d sqrt(2 g a)), C_d = 0.62", f"{grit.width:g} x {inp.grit_velocity:g} / (0.62 x sqrt(2 x 9.81 x {a:g}))",
               weir.base, "m", 3)
    sheet.step("Interpretation 358", "Crest of the weir below the channel's floor", "a / 3", f"{a:g} / 3", weir.crest, "m", 3)
    sheet.step("Interpretation 358", "Water over the crest at the peak", "h_p = y_p + a / 3", f"{_n(grit.depth, 3)} + {_n(weir.crest, 3)}",
               weir.head_peak, "m", 3)
    sheet.step("Interpretation 358", "Flow over the weir then, as a check on the peak along a channel", "Q_w = C_d b_w sqrt(2 g a) (h_p - a / 3)",
               f"0.62 x {_n(weir.base, 4)} x sqrt(2 x 9.81 x {a:g}) x ({_n(weir.head_peak, 3)} - {_n(weir.crest, 3)})", weir.flow_peak, "m^3/s", 5)
    sheet.step("Interpretation 358", f"Depth in a channel at the average flow of {t0}", "y_0 = Q_a0 / (n_g B_g v_h)",
               f"{inp.present_average_lps:g} x 10^-3 / ({inp.grit_channels} x {grit.width:g} x {inp.grit_velocity:g})", weir.depth_first, "m", 3)
    sheet.step("Interpretation 358", "Water over the crest then", "h_0 = y_0 + a / 3", f"{_n(weir.depth_first, 3)} + {_n(weir.crest, 3)}",
               weir.head_first, "m", 3)
    sheet.check("weir_base", "Interpretation 358", f"Water over the crest at the average flow of {t0}, above the weir's rectangular base",
                "h_0", weir.head_first, ">=", "a", a, "m", 3)
    sheet.table("Interpretation 358", "The weir's opening, x = b_w (1 - (2 / pi) atan(sqrt((z - a) / a))) above its base, centred on the "
                "channel", [("Height above the crest", "m", 3), ("Width of the opening", "m", 4), ("Each side of the centre line", "m", 4)],
                [[round(z, 6), round(x, 6), round(x / 2.0, 6)] for z, x in weir.profile])

    # Primary settling
    if prim is not None:
        sheet.section("Primary settling")
        sheet.step("Input", "Primary tanks, circular", "n_p", "", inp.primary_tanks, "", 0)
        sheet.step("Interpretation 359", "Average flow into each", "q_p = Q / n_p", f"{_n(q, 1)} / {inp.primary_tanks}", prim.q, "m^3/day", 1)
        sheet.step("Interpretation 359", "Peak flow into each", "q_pp = 86 400 Q_p / n_p", f"86400 x {_n(flow.peak, 5)} / {inp.primary_tanks}",
                   prim.q_peak, "m^3/day", 1)
        sheet.step("Input", "Side water depth", "h_p", "", inp.primary_depth_m, "m", 2)
        if inp.primary_diameter_m is None:
            sheet.step("Interpretation 359", "Area for the manual's surface loading at the average", "A_1 = q_p / SOR_a",
                       f"{_n(prim.q, 1)} / {cps.PRIMARY_SOR[0]:g}", prim.area_avg, "m^2", 2)
            sheet.step("Interpretation 359", "Area for the manual's surface loading at the peak", "A_2 = q_pp / SOR_p",
                       f"{_n(prim.q_peak, 1)} / {cps.PRIMARY_SOR[1]:g}", prim.area_peak, "m^2", 2)
            sheet.step("Interpretation 359", "Area for the manual's least detention", "A_3 = q_p t_min / (24 h_p)",
                       f"{_n(prim.q, 1)} x {cps.PRIMARY_DETENTION_H[0]:g} / (24 x {inp.primary_depth_m:g})", prim.area_det, "m^2", 2)
            sheet.step("Interpretation 359", "Diameter for the manual's weir loading, the weir round the tank", "D_4 = q_p / (pi w_max)",
                       f"{_n(prim.q, 1)} / (pi x {cps.PRIMARY_WEIR:g})", prim.d_weir, "m", 2)
            sheet.step("Interpretation 359", "Diameter needed, the greatest", "D_n = max(sqrt(4 A_i / pi), D_4)", "", prim.d_need, "m", 3)
            sheet.step("Interpretation 359", "Diameter of a primary tank adopted, to 0.1 m above", "D_p", "", prim.diameter, "m", 1)
        else:
            sheet.step("Input", "Diameter of a primary tank", "D_p", "", prim.diameter, "m", 2)
        sheet.step("Interpretation 359", "Area of a tank", "A_p = pi D_p^2 / 4", f"pi x {prim.diameter:g}^2 / 4", prim.area, "m^2", 2)
        sheet.step("Interpretation 359", "Surface loading at the average", "SOR = q_p / A_p", f"{_n(prim.q, 1)} / {_n(prim.area, 2)}", prim.sor,
                   "m^3/m^2/day", 1)
        sheet.check("primary_sor", REF, "Surface loading at the average flow, not more than the manual's", "SOR", prim.sor, "<=", "SOR_a",
                    cps.PRIMARY_SOR[0], "m3/m2/day", 1)
        sheet.step("Interpretation 359", "Surface loading at the peak", "SOR_p = q_pp / A_p", f"{_n(prim.q_peak, 1)} / {_n(prim.area, 2)}",
                   prim.sor_peak, "m^3/m^2/day", 1)
        sheet.check("primary_sor_peak", REF, "Surface loading at the peak flow, not more than the manual's", "SOR_p", prim.sor_peak, "<=",
                    "SOR_p,max", cps.PRIMARY_SOR[1], "m3/m2/day", 1)
        sheet.step("Interpretation 359", "Detention at the average", "t_p = 24 A_p h_p / q_p",
                   f"24 x {_n(prim.area, 2)} x {inp.primary_depth_m:g} / {_n(prim.q, 1)}", prim.detention, "h", 2)
        sheet.check("primary_detention_low", REF, "Detention at the average flow, not less than the manual's least", "t_p", prim.detention,
                    ">=", "t_min", cps.PRIMARY_DETENTION_H[0], "h", 2)
        sheet.check("primary_detention_high", REF, "Detention at the average flow, not more than the manual's, against the sewage turning "
                    "septic", "t_p", prim.detention, "<=", "t_max", cps.PRIMARY_DETENTION_H[1], "h", 2, ratio=False)
        sheet.step("Interpretation 359", "Weir loading at the average", "w = q_p / (pi D_p)", f"{_n(prim.q, 1)} / (pi x {prim.diameter:g})",
                   prim.weir, "m^3/m/day", 1)
        sheet.check("primary_weir", REF, "Weir loading at the average flow, not more than the manual's", "w", prim.weir, "<=", "w_max",
                    cps.PRIMARY_WEIR, "m3/m/day", 1)
        factors += [("primary tanks' surface loading at the average", cps.PRIMARY_SOR[0] / prim.sor),
                    ("primary tanks' surface loading at the peak", cps.PRIMARY_SOR[1] / prim.sor_peak),
                    ("primary tanks' detention", prim.detention / cps.PRIMARY_DETENTION_H[0]),
                    ("primary tanks' weir loading", cps.PRIMARY_WEIR / prim.weir)]
        sheet.step("Input", "BOD removed", "r_B", "", inp.primary_bod_pct, "%", 1)
        sheet.step("Input", "Suspended solids removed", "r_S", "", inp.primary_tss_pct, "%", 1)
        sheet.step("Interpretation 359", "BOD leaving the primary tanks", "S_0 = S_r (1 - r_B)", f"{_n(sew.bod, 1)} x (1 - {inp.primary_bod_pct:g} / 100)",
                   prim.bod, "mg/L", 1)
        sheet.step("Interpretation 359", "Suspended solids leaving them", "X_1 = X_s (1 - r_S)",
                   f"{_n(sew.tss, 1)} x (1 - {inp.primary_tss_pct:g} / 100)", prim.tss, "mg/L", 1)
        sheet.step("Interpretation 359", "Primary sludge, its dry solids", "M_p = r_S L_S", f"{inp.primary_tss_pct:g} / 100 x {_n(sew.tss_load, 1)}",
                   prim.sludge, "kg/day", 1)
        sheet.step("Input", "Solids in the primary sludge", "s_p", "", inp.primary_sludge_pct, "%", 1)
        sheet.step("Interpretation 359", "Primary sludge's volume, its specific gravity 1.02", "V_p = M_p / (1000 x 1.02 s_p)",
                   f"{_n(prim.sludge, 1)} / (1000 x 1.02 x {inp.primary_sludge_pct:g} / 100)", prim.sludge_m3, "m^3/day", 2)

    # Aeration tanks
    t = inp.temperature_c
    sheet.section("Aeration tanks")
    sheet.step("Selected", "Process", "", "", proc.label, "")
    sheet.step("Interpretation 360", "BOD into the aeration tanks", "S_0", "the primary tanks' effluent" if prim else "the sewage's", s0,
               "mg/L", 1)
    sheet.step("Input", "MLSS", "X", "", inp.mlss_mgl, "mg/L", 0)
    sheet.check("mlss_low", REF, "MLSS within the manual's range for the process, not less than its least", "X", inp.mlss_mgl, ">=", "X_min",
                proc.mlss[0], "mg/L", 0, ratio=False)
    sheet.check("mlss_high", REF, "MLSS within the manual's range for the process, not more than its most", "X", inp.mlss_mgl, "<=", "X_max",
                proc.mlss[1], "mg/L", 0, ratio=False)
    sheet.step("Input", "Volatile share of the MLSS", "f_v", "", inp.vss_share, "", 2)
    sheet.step("Interpretation 360", "MLVSS, the cells", "X_v = f_v X", f"{inp.vss_share:g} x {inp.mlss_mgl:g}", x_v, "mg/L", 0)
    sheet.step("Input", "Sludge age", "theta_c", "", inp.srt_d, "days", 1)
    sheet.check("srt_low", REF, "Sludge age within the manual's range for the process, not less than its least", "theta_c", inp.srt_d, ">=",
                "theta_c,min", proc.srt[0], "days", 1, ratio=False)
    sheet.check("srt_high", REF, "Sludge age within the manual's range for the process, not more than its most", "theta_c", inp.srt_d, "<=",
                "theta_c,max", proc.srt[1], "days", 1, ratio=False)
    sheet.step("Input", "Yield at 20 °C", "Y", "", inp.yield_y, "kg/kg", 2)
    sheet.step("Input", "Endogenous decay at 20 °C", "k_d,20", "", inp.decay_kd, "1/day", 3)
    sheet.step("Input", "Greatest rate of use at 20 °C", "k_20", "", inp.rate_k, "1/day", 2)
    sheet.step("Input", "Half-velocity constant, as BOD", "K_s", "", inp.half_ks, "mg/L", 1)
    if t != 20.0:
        sheet.step("Interpretation 360", f"Greatest rate of use at {t:g} °C", "k = k_20 x 1.04^(T - 20)", f"{inp.rate_k:g} x 1.04^({t:g} - 20)",
                   k, "1/day", 3)
        sheet.step("Interpretation 360", f"Endogenous decay at {t:g} °C", "k_d = k_d,20 x 1.04^(T - 20)", f"{inp.decay_kd:g} x 1.04^({t:g} - 20)",
                   kd, "1/day", 4)
    else:
        sheet.step("Interpretation 360", "Coefficients at the sewage's coldest, 20 °C, as entered", "k = k_20, k_d = k_d,20", "", "no correction", "")
    sheet.step("Interpretation 360", "Soluble BOD the cells leave, by Monod's kinetics", "S = K_s (1 + k_d theta_c) / (theta_c (Y k - k_d) - 1)",
               f"{inp.half_ks:g} x (1 + {_n(kd, 4)} x {inp.srt_d:g}) / ({inp.srt_d:g} x ({inp.yield_y:g} x {_n(k, 3)} - {_n(kd, 4)}) - 1)",
               s_left, "mg/L", 2)
    if s_left >= s0:  # before the washout's line: the cells growing at all on this sewage makes it finite
        return _stopped(sheet, f"The cells would leave {s_left:.1f} mg/L of soluble BOD, no less than the {s0:.1f} mg/L reaching them: "
                               "lengthen the sludge age, or check the kinetic coefficients and the sewage's strength.")
    aer = design_aeration(inp, flow, s0)
    sheet.step("Interpretation 360", "Sludge age at which the cells wash out", "1 / theta_c,w = Y k S_0 / (K_s + S_0) - k_d",
               f"{inp.yield_y:g} x {_n(aer.k, 3)} x {_n(s0, 1)} / ({inp.half_ks:g} + {_n(s0, 1)}) - {_n(aer.kd, 4)}", aer.srt_min, "days", 3)
    sheet.check("srt_washout", "Interpretation 360", "Sludge age, at least twice the washout's", "theta_c", inp.srt_d, ">=", "2 theta_c,w",
                SRT_SAFETY * aer.srt_min, "days", 2)
    sheet.step("Interpretation 360", "Volume of the aeration tanks needed", "V = theta_c Y Q (S_0 - S) / (X_v (1 + k_d theta_c))",
               f"{inp.srt_d:g} x {inp.yield_y:g} x {_n(q, 1)} x ({_n(s0, 1)} - {_n(aer.s, 2)}) / ({_n(aer.x_v, 0)} x (1 + {_n(aer.kd, 4)} x "
               f"{inp.srt_d:g}))", aer.need, "m^3", 1)
    sheet.step("Input", "Aeration tanks", "n_a", "", inp.aeration_tanks, "", 0)
    sheet.step("Input", "Depth of water", "h_a", "", inp.aeration_depth_m, "m", 2)
    if inp.aeration_width_m is None:
        sheet.step("Input", "Length over width", "r", "", inp.aeration_ratio, "", 2)
        sheet.step("Interpretation 360", "Width of a tank needed", "W_n = sqrt(V / (n_a h_a r))",
                   f"sqrt({_n(aer.need, 1)} / ({inp.aeration_tanks} x {inp.aeration_depth_m:g} x {inp.aeration_ratio:g}))", aer.width_need, "m", 3)
        sheet.step("Interpretation 360", "Width adopted, to 0.1 m above", "W", "", aer.width, "m", 1)
    else:
        sheet.step("Input", "Width of a tank", "W", "", aer.width, "m", 2)
    if inp.aeration_length_m is None:
        sheet.step("Interpretation 360", "Length adopted, to 0.1 m above", "L = V / (n_a h_a W)",
                   f"{_n(aer.need, 1)} / ({inp.aeration_tanks} x {inp.aeration_depth_m:g} x {aer.width:g})", aer.length, "m", 1)
    else:
        sheet.step("Input", "Length of a tank", "L", "", aer.length, "m", 2)
    sheet.step("Interpretation 360", "Volume provided", "V_a = n_a L W h_a", f"{inp.aeration_tanks} x {aer.length:g} x {aer.width:g} x "
               f"{inp.aeration_depth_m:g}", aer.volume, "m^3", 1)
    sheet.check("aeration_volume", "Interpretation 360", "Volume provided, not less than that needed", "V_a", aer.volume, ">=", "V", aer.need,
                "m3", 1)
    sheet.step("Interpretation 360", "Detention at the average flow", "t_a = 24 V_a / Q", f"24 x {_n(aer.volume, 1)} / {_n(q, 1)}", aer.hrt,
               "h", 2)
    sheet.check("hrt_low", REF, "Detention within the manual's range for the process, not less than its least", "t_a", aer.hrt, ">=", "t_min",
                proc.hrt[0], "h", 2)
    sheet.check("hrt_high", REF, "Detention within the manual's range for the process, not more than its most", "t_a", aer.hrt, "<=", "t_max",
                proc.hrt[1], "h", 2, ratio=False)
    sheet.step("Interpretation 360", "Food to micro-organisms, on the MLSS", "F/M = Q S_0 / (V_a X)",
               f"{_n(q, 1)} x {_n(s0, 1)} / ({_n(aer.volume, 1)} x {inp.mlss_mgl:g})", aer.fm, "1/day", 3)
    sheet.check("fm_low", REF, "F/M within the manual's range for the process, not less than its least", "F/M", aer.fm, ">=", "F/M_min",
                proc.fm[0], "1/day", 3, ratio=False)
    sheet.check("fm_high", REF, "F/M within the manual's range for the process, not more than its most", "F/M", aer.fm, "<=", "F/M_max",
                proc.fm[1], "1/day", 3)
    factors += [("aeration tanks' volume", aer.volume / aer.need), ("aeration tanks' F/M", proc.fm[1] / aer.fm),
                ("aeration tanks' detention", aer.hrt / proc.hrt[0])]

    # Return and waste sludge
    sl = design_sludge(inp, flow, aer)
    sheet.section("Return and waste sludge")
    sheet.step("Input", "Sludge volume index", "SVI", "", inp.svi, "mL/g", 0)
    sheet.step("Interpretation 361", "Suspended solids of the return sludge", "X_r = 10^6 / SVI", f"10^6 / {inp.svi:g}", sl.x_r, "mg/L", 0)
    sheet.step("Interpretation 361", "Return ratio holding the MLSS", "R = X / (X_r - X)", f"{inp.mlss_mgl:g} / ({_n(sl.x_r, 0)} - {inp.mlss_mgl:g})",
               sl.ratio, "", 3)
    sheet.check("return_ratio", REF, "Return ratio, within the manual's most for the process", "R", sl.ratio, "<=", "R_max", proc.return_max, "", 2)
    sheet.step("Interpretation 361", "Return sludge", "Q_r = R Q", f"{_n(sl.ratio, 3)} x {_n(q, 1)}", sl.returned, "m^3/day", 1)
    sheet.step("Interpretation 361", "Cells grown", "P_x = Y Q (S_0 - S) / (1000 (1 + k_d theta_c))",
               f"{inp.yield_y:g} x {_n(q, 1)} x ({_n(s0, 1)} - {_n(aer.s, 2)}) / (1000 x (1 + {_n(aer.kd, 4)} x {inp.srt_d:g}))", aer.cells,
               "kg/day", 2)
    sheet.step("Interpretation 361", "Sludge wasted, its suspended solids", "M_w = P_x / f_v", f"{_n(aer.cells, 2)} / {inp.vss_share:g}",
               aer.sludge, "kg/day", 2)
    sheet.step("Input", "Suspended solids leaving the secondary tanks", "X_e", "", inp.effluent_tss_mgl, "mg/L", 1)
    sheet.step("Interpretation 361", "Solids leaving in the effluent", "Q X_e / 1000", f"{_n(q, 1)} x {inp.effluent_tss_mgl:g} / 1000",
               sl.effluent, "kg/day", 2)
    if sl.waste_flow <= 0.0:
        return _stopped(sheet, f"The effluent carries away {sl.effluent:.1f} kg of solids a day, no less than the {aer.sludge:.1f} kg the "
                               "cells grow: no sludge is left to waste. Lower the suspended solids leaving the secondary tanks, or check "
                               "the sludge age.")
    sheet.step("Interpretation 361", "Waste sludge drawn from the return", "Q_w = (1000 M_w - Q X_e) / (X_r - X_e)",
               f"(1000 x {_n(aer.sludge, 2)} - {_n(q, 1)} x {inp.effluent_tss_mgl:g}) / ({_n(sl.x_r, 0)} - {inp.effluent_tss_mgl:g})",
               sl.waste_flow, "m^3/day", 2)

    # Oxygen and air
    air = design_air(inp, flow, aer)
    tw = inp.air_temperature_c
    sheet.section("Oxygen and air")
    sheet.step("Interpretation 362", "Oxygen for the BOD removed, less the cells grown's", "O_c = Q (S_0 - S) / (1000 x 0.68) - 1.42 P_x",
               f"{_n(q, 1)} x ({_n(s0, 1)} - {_n(aer.s, 2)}) / 680 - 1.42 x {_n(aer.cells, 2)}", air.carbon, "kg/day", 1)
    sheet.step("Input", "Ammonia nitrified, as nitrogen", "N", "", inp.nitrified_mgl, "mg/L", 1)
    sheet.step("Interpretation 362", "Oxygen for the nitrification", "O_n = 4.57 Q N / 1000", f"4.57 x {_n(q, 1)} x {inp.nitrified_mgl:g} / 1000",
               air.nitrogen, "kg/day", 1)
    sheet.step("Interpretation 362", "Oxygen used in the tanks, the average", "AOR = O_c + O_n", f"{_n(air.carbon, 1)} + {_n(air.nitrogen, 1)}",
               air.aor, "kg/day", 1)
    sheet.step("Interpretation 362", "Oxygen for each kg of BOD removed", "AOR / (Q (S_0 - S) / 1000)",
               f"{_n(air.aor, 1)} / ({_n(q, 1)} x ({_n(s0, 1)} - {_n(aer.s, 2)}) / 1000)", air.aor / (q * (s0 - aer.s) / 1000.0), "kg/kg", 2)
    sheet.step("Input", "Sewage temperature, the warmest", "T_w", "", tw, "°C", 1)
    sheet.step("Interpretation 362", "Oxygen's saturation in clean water at 20 °C, by Benson and Krause", "C_s,20", "", air.cs_20, "mg/L", 3)
    sheet.step("Interpretation 362", f"Its saturation at {tw:g} °C", "C_s,T", "", air.cs_t, "mg/L", 3)
    sheet.step("Input", "Level of the site", "z", "", inp.site_level_m, "m", 2)
    sheet.step("Interpretation 362", "Air's pressure at the site over the sea's", "p / p_0 = (1 - 2.25577 x 10^-5 z)^5.25588",
               f"(1 - 2.25577 x 10^-5 x {inp.site_level_m:g})^5.25588", air.pressure, "", 4)
    sheet.step("Interpretation 362", "Saturation in clean water at the site", "C_s,T,H = C_s,T p / p_0", f"{_n(air.cs_t, 3)} x {_n(air.pressure, 4)}",
               air.cs_field, "mg/L", 3)
    sheet.step("Input", "Alpha", "alpha", "", inp.alpha, "", 2)
    sheet.step("Input", "Beta", "beta", "", inp.beta, "", 2)
    sheet.step("Input", "Oxygen kept in the tanks", "C_L", "", inp.do_mgl, "mg/L", 1)
    sheet.step("Interpretation 362", "Oxygen to transfer at the standard conditions, the average",
               "SOTR = AOR C_s,20 / (24 alpha (beta C_s,T,H - C_L) 1.024^(T_w - 20))",
               f"{_n(air.aor, 1)} x {_n(air.cs_20, 3)} / (24 x {inp.alpha:g} x ({inp.beta:g} x {_n(air.cs_field, 3)} - {inp.do_mgl:g}) x "
               f"1.024^({tw:g} - 20))", air.sotr, "kg/h", 2)
    sheet.step("Input", "Peak oxygen demand over the average", "F_o", "", inp.oxygen_peak, "", 2)
    sheet.step("Interpretation 362", "Oxygen to transfer at the peak", "SOTR_p = F_o SOTR", f"{inp.oxygen_peak:g} x {_n(air.sotr, 2)}",
               air.sotr_peak, "kg/h", 2)
    sheet.step("Input", "Standard transfer efficiency of the diffusers", "E", "", inp.sote_pct, "%", 1)
    sheet.step("Interpretation 362", "Air at the standard conditions, the average", "Q_air = SOTR / (E x 1.204 x 0.232)",
               f"{_n(air.sotr, 2)} / ({inp.sote_pct:g} / 100 x 1.204 x 0.232)", air.air, "m^3/h", 0)
    sheet.step("Interpretation 362", "Air at the peak", "Q_air,p = SOTR_p / (E x 1.204 x 0.232)",
               f"{_n(air.sotr_peak, 2)} / ({inp.sote_pct:g} / 100 x 1.204 x 0.232)", air.air_peak, "m^3/h", 0)
    sheet.step("Input", "Blowers working", "n_b", "", inp.blowers, "", 0)
    sheet.check("blowers_standby", "Interpretation 362", "A standby blower beside the working ones", "n_bb", inp.blowers_standby, ">=", "1", 1,
                "", 0, ratio=False)
    sheet.step("Interpretation 362", "Air from each blower at the peak", "q_b = Q_air,p / n_b", f"{_n(air.air_peak, 1)} / {inp.blowers}",
               air.each, "m^3/h", 0)
    sheet.step("Interpretation 362", "Its mass", "w = 1.204 q_b / 3600", f"1.204 x {_n(air.each, 1)} / 3600", air.mass, "kg/s", 4)
    sheet.step("Interpretation 362", "Atmosphere at the site, as a head of water", "H_a", "", air.h_atm, "m", 3)
    sheet.step("Interpretation 362", "Head the blowers work against, the diffusers' submergence and the losses", "H_b = h_a - h_d + h_l",
               f"{inp.aeration_depth_m:g} - {inp.diffuser_height_m:g} + {inp.air_loss_m:g}", air.head, "m", 2)
    sheet.step("Interpretation 362", "Ratio of the pressures", "p_2 / p_1 = (H_a + H_b) / H_a", f"({_n(air.h_atm, 3)} + {_n(air.head, 2)}) / "
               f"{_n(air.h_atm, 3)}", air.ratio, "", 4)
    sheet.step("Input", "Air at the blowers' inlet, the hottest", "T_1", "", inp.inlet_temperature_c, "°C", 1)
    sheet.step("Interpretation 362", "Power of a blower, the air compressed adiabatically", "P = w R T_1 ((p_2 / p_1)^n - 1) / (n e), "
               f"R = {asp.AIR_GAS:g}, n = {asp.AIR_EXPONENT:g}",
               f"{_n(air.mass, 4)} x {asp.AIR_GAS:g} x ({inp.inlet_temperature_c:g} + 273.15) x ({_n(air.ratio, 4)}^{asp.AIR_EXPONENT:g} - 1) / "
               f"({asp.AIR_EXPONENT:g} x {inp.blower_efficiency_pct:g} / 100)", air.power, "kW", 2)
    sheet.step("Interpretation 362", "Motor of a blower, the next standard rating", "", "", air.motor if air.motor is not None else "made to order",
               "kW" if air.motor is not None else "", 1)

    # Secondary settling
    sec = design_secondary(inp, flow, sl)
    sheet.section("Secondary settling")
    sheet.step("Input", "Secondary tanks, circular", "n_c", "", inp.secondary_tanks, "", 0)
    sheet.step("Interpretation 363", "Average flow into each", "q_c = Q / n_c", f"{_n(q, 1)} / {inp.secondary_tanks}", sec.q, "m^3/day", 1)
    sheet.step("Interpretation 363", "Peak flow into each", "q_cp = 86 400 Q_p / n_c", f"86400 x {_n(flow.peak, 5)} / {inp.secondary_tanks}",
               sec.q_peak, "m^3/day", 1)
    sheet.step("Interpretation 363", "Return sludge through each", "q_r = Q_r / n_c", f"{_n(sl.returned, 1)} / {inp.secondary_tanks}", sec.q_r,
               "m^3/day", 1)
    if inp.secondary_diameter_m is None:
        sheet.step("Interpretation 363", "Area for the manual's surface loading at the average", "A_1 = q_c / SOR_a", f"{_n(sec.q, 1)} / {proc.sor[0]:g}",
                   sec.area_sor, "m^2", 2)
        sheet.step("Interpretation 363", "Area for the manual's surface loading at the peak", "A_2 = q_cp / SOR_p",
                   f"{_n(sec.q_peak, 1)} / {proc.sor[1]:g}", sec.area_sor_peak, "m^2", 2)
        sheet.step("Interpretation 363", "Area for the manual's solids loading at the average", "A_3 = (q_c + q_r) X / (1000 SL_a)",
                   f"({_n(sec.q, 1)} + {_n(sec.q_r, 1)}) x {inp.mlss_mgl:g} / (1000 x {proc.solids[0]:g})", sec.area_solids, "m^2", 2)
        sheet.step("Interpretation 363", "Area for the manual's solids loading at the peak, the return held", "A_4 = (q_cp + q_r) X / (1000 SL_p)",
                   f"({_n(sec.q_peak, 1)} + {_n(sec.q_r, 1)}) x {inp.mlss_mgl:g} / (1000 x {proc.solids[1]:g})", sec.area_solids_peak, "m^2", 2)
        sheet.step("Interpretation 363", "Diameter for the manual's weir loading, the weir round the tank", "D_5 = q_c / (pi w_max)",
                   f"{_n(sec.q, 1)} / (pi x {cps.SECONDARY_WEIR:g})", sec.d_weir, "m", 2)
        sheet.step("Interpretation 363", "Diameter needed, the greatest", "D_n = max(sqrt(4 A_i / pi), D_5)", "", sec.d_need, "m", 3)
        sheet.step("Interpretation 363", "Diameter of a secondary tank adopted, to 0.1 m above", "D_c", "", sec.diameter, "m", 1)
    else:
        sheet.step("Input", "Diameter of a secondary tank", "D_c", "", sec.diameter, "m", 2)
    sheet.step("Interpretation 363", "Area of a tank", "A_c = pi D_c^2 / 4", f"pi x {sec.diameter:g}^2 / 4", sec.area, "m^2", 2)
    sheet.step("Interpretation 363", "Surface loading at the average", "SOR = q_c / A_c", f"{_n(sec.q, 1)} / {_n(sec.area, 2)}", sec.sor,
               "m^3/m^2/day", 1)
    sheet.check("secondary_sor", REF, "Surface loading at the average flow, not more than the manual's for the process", "SOR", sec.sor, "<=",
                "SOR_a", proc.sor[0], "m3/m2/day", 1)
    sheet.step("Interpretation 363", "Surface loading at the peak", "SOR_p = q_cp / A_c", f"{_n(sec.q_peak, 1)} / {_n(sec.area, 2)}", sec.sor_peak,
               "m^3/m^2/day", 1)
    sheet.check("secondary_sor_peak", REF, "Surface loading at the peak flow, not more than the manual's for the process", "SOR_p",
                sec.sor_peak, "<=", "SOR_p,max", proc.sor[1], "m3/m2/day", 1)
    sheet.step("Interpretation 363", "Solids loading at the average", "SL = (q_c + q_r) X / (1000 A_c)",
               f"({_n(sec.q, 1)} + {_n(sec.q_r, 1)}) x {inp.mlss_mgl:g} / (1000 x {_n(sec.area, 2)})", sec.solids, "kg/m^2/day", 1)
    sheet.check("secondary_solids", REF, "Solids loading at the average flow, not more than the manual's for the process", "SL", sec.solids,
                "<=", "SL_a", proc.solids[0], "kg/m2/day", 1)
    sheet.step("Interpretation 363", "Solids loading at the peak", "SL_p = (q_cp + q_r) X / (1000 A_c)",
               f"({_n(sec.q_peak, 1)} + {_n(sec.q_r, 1)}) x {inp.mlss_mgl:g} / (1000 x {_n(sec.area, 2)})", sec.solids_peak, "kg/m^2/day", 1)
    sheet.check("secondary_solids_peak", REF, "Solids loading at the peak flow, not more than the manual's for the process", "SL_p",
                sec.solids_peak, "<=", "SL_p,max", proc.solids[1], "kg/m2/day", 1)
    sheet.step("Interpretation 363", "Weir loading at the average", "w = q_c / (pi D_c)", f"{_n(sec.q, 1)} / (pi x {sec.diameter:g})", sec.weir,
               "m^3/m/day", 1)
    sheet.check("secondary_weir", REF, "Weir loading at the average flow, not more than the manual's", "w", sec.weir, "<=", "w_max",
                cps.SECONDARY_WEIR, "m3/m/day", 1)
    sheet.step("Input", "Side water depth", "h_c", "", inp.secondary_depth_m, "m", 2)
    sheet.step("Interpretation 363", "Detention at the average", "t_c = 24 A_c h_c / q_c", f"24 x {_n(sec.area, 2)} x {inp.secondary_depth_m:g} / "
               f"{_n(sec.q, 1)}", sec.detention, "h", 2)
    factors += [("secondary tanks' surface loading at the average", proc.sor[0] / sec.sor),
                ("secondary tanks' surface loading at the peak", proc.sor[1] / sec.sor_peak),
                ("secondary tanks' solids loading at the average", proc.solids[0] / sec.solids),
                ("secondary tanks' solids loading at the peak", proc.solids[1] / sec.solids_peak),
                ("secondary tanks' weir loading", cps.SECONDARY_WEIR / sec.weir)]

    # Effluent
    std_label, bod_lim, tss_lim = limits(inp)
    std_ref = "Input" if inp.standard == "consent" else DISCHARGE
    s_x = asp.BOD_OF_SOLIDS * inp.effluent_tss_mgl
    s_e = aer.s + s_x
    sheet.section("Effluent")
    sheet.step("Selected", "Standards for the effluent", "", "", std_label, "")
    sheet.step(std_ref, "BOD, the most", "BOD_max", "", bod_lim, "mg/L", 1)
    sheet.step(std_ref, "Suspended solids, the most", "TSS_max", "", tss_lim, "mg/L", 1)
    sheet.step("Interpretation 364", "BOD of the effluent's suspended solids, 65 per cent of them biodegradable cells",
               "S_x = 0.65 x 1.42 x 0.68 X_e", f"0.65 x 1.42 x 0.68 x {inp.effluent_tss_mgl:g}", s_x, "mg/L", 2)
    sheet.step("Interpretation 364", "BOD of the effluent", "S_e = S + S_x", f"{_n(aer.s, 2)} + {_n(s_x, 2)}", s_e, "mg/L", 2)
    sheet.check("effluent_bod", std_ref, "BOD of the effluent, not more than the standard's", "S_e", s_e, "<=", "BOD_max", bod_lim, "mg/L", 1)
    sheet.check("effluent_tss", std_ref, "Suspended solids of the effluent, within the standard's", "X_e", inp.effluent_tss_mgl, "<=", "TSS_max",
                tss_lim, "mg/L", 1)
    sheet.step("Interpretation 364", "BOD removed by the plant", "(S_r - S_e) / S_r", f"({_n(sew.bod, 1)} - {_n(s_e, 2)}) / {_n(sew.bod, 1)}",
               100.0 * (sew.bod - s_e) / sew.bod, "%", 1)
    sludges = ([["Primary sludge", round(prim.sludge, 3), round(prim.sludge_m3, 3), inp.primary_sludge_pct]] if prim else []) + [
        ["Waste activated sludge", round(aer.sludge, 3), round(sl.waste_flow, 3), round(sl.x_r / 1.0e4, 3)]]
    sheet.table("Interpretation 361", "Sludge to the sludge works", [("Sludge", "", 0), ("Dry solids", "kg/day", 1), ("Volume", "m3/day", 2),
                                                                     ("Solids", "%", 2)], sludges)

    # Capacity: the average flow at which the first check bound by the flow is reached (interpretation 365)
    governing, factor = min(factors, key=lambda f: f[1])
    capacity = factor * q / 1000.0
    year = _reaches(inp, capacity)
    extension = max(0.0, 0.0864 * inp.design_average_lps - capacity)
    sheet.section("Capacity")
    for name, f in factors:
        sheet.step("Interpretation 365", f"Flow allowed by the {name}, over the design flow", "F_i = Q_i / Q", "", f, "", 3)
    sheet.step("Interpretation 365", f"Capacity, the least multiple: the {governing}", "F", "", factor, "", 3)
    sheet.step("Interpretation 365", "Average flow the plant can treat", "Q_c = F Q / 1000", f"{factor:.3f} x {_n(q, 1)} / 1000", capacity,
               "MLD", 3)
    sheet.step("Interpretation 365", "Year the average inflow reaches it, straight between the first and design years", "", "",
               f"{year:.1f}" if year is not None else f"not by {td}", "")
    sheet.step("Interpretation 365", f"Extension for the average flow of {td}", "Q_e = Q_ad - Q_c",
               f"{_n(0.0864 * inp.design_average_lps, 3)} - {_n(capacity, 3)}" if extension > 0 else "", extension if extension > 0 else "none",
               "MLD" if extension > 0 else "", 3)

    # Notes
    if flow.population is not None:
        sheet.flag("info", "The loads a head a day and the kinetic coefficients are illustrative: tests on the town's sewage, or the figures "
                           "the scheme adopts, set them before the plant is adopted (interpretations 355, 360).")
    else:
        sheet.flag("info", "The kinetic coefficients are illustrative: tests on the sewage, or the figures the scheme adopts, set them "
                           "(interpretation 360).")
    sheet.flag("info", f"The faecal coliforms' limit, less than {discharge.FAECAL_COLIFORMS:,.0f} MPN in 100 mL, calls for the effluent to be "
                       "disinfected after the secondary tanks, and its pH is to lie within 6.5 to 9.0: neither is designed here "
                       "(interpretation 364).")
    if air.motor is None:
        sheet.flag("info", "A blower's motor is larger than the largest standard rating, 1000 kW: made to order.")

    charts = [
        {"id": "capacity", "title": f"Inflow and the plant's capacity, {inp.mark}",
         "x": {"label": "Year", "unit": "", "from_zero": False, "year": True}, "y": {"label": "Flow", "unit": "MLD"},
         "series": [
             {"name": "Average inflow", "kind": "line", "ink": "strong",
              "points": [[t0, round(0.0864 * inp.present_average_lps, 6)], [td, round(0.0864 * inp.design_average_lps, 6)]]},
             {"name": "Capacity of the plant", "kind": "line", "slot": 1, "dashed": True,
              "points": [[t0, round(capacity, 6)], [td, round(capacity, 6)]]},
             {"name": "Year the plant is for", "kind": "point", "slot": 2, "points": [[tp, round(q / 1000.0, 6)]]},
         ],
         "note": (f"The plant treats {capacity:.3f} MLD on average, its capacity set by the {governing}"
                  + (f"; the inflow reaches it in {year:.0f}" if year is not None else f"; the inflow does not reach it by {td}")
                  + (f", and the flow of {td} needs {extension:.3f} MLD more" if extension > 0 else "")
                  + ". The calculation gives every figure (interpretation 365)."),
         },
        {"id": "weir", "title": f"Opening of the proportional weir, {inp.mark}",
         "x": {"label": "Across the channel", "unit": "m", "from_zero": False}, "y": {"label": "Height", "unit": "m"},
         "series": [
             {"name": "Edge of the opening", "kind": "line", "ink": "strong",
              "points": [[round(-x / 2.0, 6), round(z, 6)] for z, x in reversed(weir.profile)]
              + [[round(x / 2.0, 6), round(z, 6)] for z, x in weir.profile]},
             {"name": f"Water at the peak of {tp}", "kind": "line", "slot": 1, "dashed": True,
              "points": [[round(-grit.width / 2.0, 6), round(weir.head_peak, 6)], [round(grit.width / 2.0, 6), round(weir.head_peak, 6)]]},
             {"name": f"Water at the average of {t0}", "kind": "line", "slot": 2, "dashed": True,
              "points": [[round(-grit.width / 2.0, 6), round(weir.head_first, 6)], [round(grit.width / 2.0, 6), round(weir.head_first, 6)]]},
         ],
         "note": (f"Heights above the weir's crest. Its opening narrows above its base, {weir.base:.3f} m wide and {a:g} m high, so that the "
                  f"flow over it keeps pace with the depth in the channel, {grit.width:g} m wide, and the velocity along it stays at "
                  f"{inp.grit_velocity:g} m/s; its crest is {weir.crest:.3f} m below the channel's floor (interpretation 358)."),
         },
    ]

    checks = sheet.checks()
    ok = sheet.all_ok()
    key_results: list[dict[str, Any]] = [
        {"label": f"Design flow, {tp}", "sym": "Q", "value": round(q / 1000.0, 3), "unit": "MLD", "dp": 3},
        *([{"label": "Primary tanks", "sym": "", "value": f"{inp.primary_tanks} of {prim.diameter:.1f} m dia", "unit": "", "dp": 0}] if prim else []),
        {"label": "Aeration tanks", "sym": "", "value": f"{inp.aeration_tanks} of {aer.length:.1f} x {aer.width:.1f} x {inp.aeration_depth_m:g} m",
         "unit": "", "dp": 0},
        {"label": "Secondary tanks", "sym": "", "value": f"{inp.secondary_tanks} of {sec.diameter:.1f} m dia", "unit": "", "dp": 0},
        {"label": "Air at the peak", "sym": "Q_air", "value": round(air.air_peak), "unit": "m3/h", "dp": 0},
        {"label": "Effluent BOD", "sym": "S_e", "value": round(s_e, 1), "unit": "mg/L", "dp": 1},
        {"label": "Capacity", "sym": "Q_c", "value": round(capacity, 3), "unit": "MLD", "dp": 3},
    ]

    def r9(x: float) -> float:
        return round(x, 9)

    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c_ in checks if c_.ok), "checks_total": len(checks), "max_utilisation": None,
        "key_results": key_results,
        "data": {
            "plant_year": tp, "average_flow": r9(q), "average_mld": r9(q / 1000.0), "peak_flow": r9(flow.peak), "peak_factor": r9(flow.factor),
            "population": None if flow.population is None else r9(flow.population),
            "bod": r9(sew.bod), "tss": r9(sew.tss), "bod_load": r9(sew.bod_load), "tss_load": r9(sew.tss_load),
            "screens": {"width": scr.width, "width_velocity": r9(scr.width_velocity), "width_loss": r9(scr.width_loss),
                        "approach": r9(scr.approach), "through": r9(scr.through),
                        "loss_clean": r9(scr.loss_clean), "loss_clogged": r9(scr.loss_clogged)},
            "grit": {"settling": round(grit.settling, 12), "re": r9(grit.re), "width": grit.width, "depth": r9(grit.depth),
                     "length_need": r9(grit.length_need), "length": grit.length, "detention": r9(grit.detention), "loading": r9(grit.loading)},
            "weir": {"base": r9(weir.base), "crest": r9(weir.crest), "head_peak": r9(weir.head_peak), "head_first": r9(weir.head_first),
                     "profile": [[r9(z), r9(x)] for z, x in weir.profile]},
            "primary": None if prim is None else {
                "diameter": prim.diameter, "d_need": r9(prim.d_need), "sor": r9(prim.sor), "sor_peak": r9(prim.sor_peak),
                "detention": r9(prim.detention), "weir": r9(prim.weir), "bod": r9(prim.bod), "tss": r9(prim.tss), "sludge": r9(prim.sludge),
                "sludge_m3": r9(prim.sludge_m3)},
            "aeration": {"s0": r9(s0), "s": r9(aer.s), "srt_min": r9(aer.srt_min), "need": r9(aer.need), "width": aer.width,
                         "length": aer.length, "volume": r9(aer.volume), "hrt": r9(aer.hrt), "fm": r9(aer.fm), "cells": r9(aer.cells),
                         "sludge": r9(aer.sludge)},
            "sludge": {"return_ss": r9(sl.x_r), "ratio": r9(sl.ratio), "returned": r9(sl.returned), "waste_flow": r9(sl.waste_flow)},
            "air": {"aor": r9(air.aor), "carbon": r9(air.carbon), "nitrogen": r9(air.nitrogen), "cs_20": r9(air.cs_20),
                    "cs_field": r9(air.cs_field), "sotr": r9(air.sotr), "air": r9(air.air), "air_peak": r9(air.air_peak),
                    "ratio": r9(air.ratio), "power": r9(air.power), "motor": air.motor},
            "secondary": {"diameter": sec.diameter, "d_need": r9(sec.d_need), "sor": r9(sec.sor), "sor_peak": r9(sec.sor_peak),
                          "solids": r9(sec.solids), "solids_peak": r9(sec.solids_peak), "weir": r9(sec.weir), "detention": r9(sec.detention)},
            "effluent": {"bod": r9(s_e), "tss": inp.effluent_tss_mgl, "bod_limit": bod_lim, "tss_limit": tss_lim},
            "capacity": {"factor": r9(factor), "governing": governing, "flow": r9(capacity),
                         "year": None if year is None else round(year, 6), "extension": r9(extension)},
        },
        "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": charts,
    }
