"""Water treatment plant of a water supply scheme: the conventional plant for a river's water, its units in series designed for one
flow, to the CPHEEO Manual on Water Supply and Treatment.

* the design flow: the day's demand of the design year with the water used in treatment, treated in the hours the plant runs;
  Table 2.1 designs treatment units for 15 years (interpretation 312); the water's viscosity at its coldest (interpretation 313);
* a cascade aerator at the inlet, its area for the flow and its fall (interpretation 314);
* the alum: the day's use, the store, the solution tanks and the dosing (interpretation 315);
* flash mixers: detention 30 to 60 seconds, a velocity gradient of 300 per second or more, the power and motor (interpretation 316);
* clariflocculators: flocculation by paddles in the central zone, detention 10 to 40 minutes, G 10 to 75 per second, G t 10^4 to
  10^5, the paddles' area and tip velocity (interpretation 317); clarification in the ring round it, its surface loading, detention
  and weir loading (interpretation 318);
* rapid gravity filters: their number, sizes, rate and media (interpretation 319), the underdrains (interpretation 320), the
  backwash, its water against the water allowed for treatment, and the troughs (interpretation 321);
* chlorination: the dose, the chlorinators, the store, the residual and the contact time (interpretation 322);
* the plant's capacity: the demand at which the first of the checks bound by the flow is reached, against the demand through the
  stages, and the extension the last stage's demand needs (interpretation 323).

The manual's clause numbers for treatment are not confirmed: its values are cited to the manual as a whole, as commonly published
(D53). One element designs the whole plant because its units share the flow and the wash water is checked against the water the
flow allows for treatment (D100).

Worked example (the defaults): Sahyadri Nagar's plant for the water demand's 24.803 MLD in 2043, 15 years after 2028, with 5 per
cent more used in treatment: 26,043 m3 treated in 20 hours, 0.3617 m3/s (1302.2 m3/h). The water at 20 degrees C, 1.0017 mPa s. A
cascade aerator 7.1 m across, four steps of 0.3 m. Alum at 30 mg/L on average, 781 kg a day, 23.4 t stored; two solution tanks of
6.25 m3. One flash mixer 2.3 m square and 3.1 m deep, 45.3 s, 1.48 kW into the water at G 300 per second, a 2.2 kW motor. Two
clariflocculators, each a flocculator 10.9 m across and 3.5 m deep (30.1 minutes, G 30 per second, 294 W, paddles 6.2 m2, 16.3 per
cent of its section) in a clarifier 28.3 m across (29.76 m3/m2/day, 2.82 hours, a weir loading of 176 m3/m/day). Eight filters of 7.0
by 5.6 m at 99.66 m3/m2/day; 70 laterals of 65 mm with 13 perforations of 12 mm each (0.263 per cent of the bed), a 700 mm manifold.
Washed at 0.5 m/min for 8 minutes once in 24 hours of filtering: 1045 m3 a day, 4.21 per cent of the demand, within the 5 allowed;
four troughs 0.35 m wide and 0.45 m deep. Chlorine at 1.5 mg/L, 39.1 kg a day; a 5 kg/h chlorinator working and one standby for the
3.91 kg/h of the greatest dose. The plant can treat 24.89 MLD of the average day's demand, set by the filters' rate: the demand
of 2058 needs 5.53 MLD more.
tests/handcheck/check_treatment.py reproduces the results independently.

Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engineering import cpheeo, hydraulics, pumping
from app.engineering.trace import CalcSheet
from app.engineering.unit_processes import filters_for_flow, next_bore, paddle_area, power_for_gradient, trough_depth

ELEMENT_TYPE = "treatment_plant"
ENGINE_VERSION = "1.0.0"
REF = cpheeo.CODE
CODE_BASIS = (REF,)

IMPORT_STAGES = {"element_type": "water_demand", "title": "Water demand", "columns": {"year": "years", "demand_mld": "average_mld"},
                 "note": "demand_source"}

# The criteria the units are checked against, as commonly published from the manual; its clauses are not confirmed (D53).
FALL_M = (1.0, 3.0)  # a cascade aerator's fall, m (interpretation 314)
MIX_S = (30.0, 60.0)  # a flash mixer's detention, s (interpretation 316)
MIX_G = 300.0  # a flash mixer's least velocity gradient, 1/s
FLOC_MIN = (10.0, 40.0)  # a flocculator's detention, min (interpretation 317)
FLOC_G = (10.0, 75.0)  # its velocity gradient, 1/s
FLOC_GT = (1.0e4, 1.0e5)  # G t
PADDLE_V = (0.2, 0.6)  # the paddles' tip velocity, m/s
PADDLE_SHARE = (0.10, 0.25)  # the paddles' area, a share of the flocculator's cross-section
FILTERS_LEAST = 2  # so that one may be washed while the rest filter (interpretation 319)
SAND_LEAST = 0.6  # the least depth of sand, m
SAND_ES = (0.45, 0.70)  # the sand's effective size, mm
SAND_UC = 1.7  # its uniformity coefficient, the most
PERFORATIONS = (0.2, 0.5)  # the perforations' area, per cent of the bed (interpretation 320)
LATERAL_RATIO = 2.0  # a lateral's area over its perforations', the least
MANIFOLD_RATIO = 1.5  # the manifold's area over the laterals', the least
LATERAL_LENGTH = 60.0  # a lateral's length over its bore, the most
TROUGH_SPACING = 2.0  # troughs apart, the most, m (interpretation 321)
TROUGH_FREEBOARD = 0.1  # over the water at a trough's upper end, m
RESIDUAL_LEAST = 0.2  # free chlorine, mg/L (interpretation 322)
CONTACT_LEAST = 30.0  # min
STANDBY_LEAST = 1  # chlorinators


def _f(default: Any, title: str, group: str, unit: str = "", year: bool = False, blank: str | None = None,
       import_from: dict[str, Any] | None = None, show_if: dict[str, Any] | None = None, **kw: Any) -> Any:
    """A field with the property grid's metadata."""
    extra: dict[str, Any] = {"group": group, "unit": unit}
    for key, value in (("blank", blank), ("import_from", import_from), ("show_if", show_if)):
        if value:
            extra[key] = value
    if year:
        extra["year"] = True
    return Field(default, title=title, json_schema_extra=extra, **kw)


class StageRow(BaseModel):
    """The day's demand in one year."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    year: int = _f(2043, "Year", "Flow", year=True, ge=1900, le=2200)
    demand_mld: float = _f(10.0, "Demand", "Flow", "MLD", gt=0, le=20_000)


_STAGES = ((2028, 20.018), (2043, 24.803), (2058, 30.423))
_AERATOR = {"aerator": True}


class TreatmentInput(BaseModel):
    """Everything the treatment plant reads. Sizes in metres, the demand in MLD, doses in mg/L."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("Sahyadri Nagar treatment plant", "Treatment plant", "Scheme", min_length=1, max_length=40)
    stages: list[StageRow] = _f([StageRow(year=y, demand_mld=q) for y, q in _STAGES], "Demand", "Flow", min_length=1, max_length=6,
                                import_from=IMPORT_STAGES, description="The day's demand at each stage, in order of the years")
    demand_source: str = _f("Water demand Sahyadri Nagar", "Source of the demand", "Flow", max_length=120,
                            description="The water demand the figures are from, recorded on the sheet; filled when they are taken from one")
    design_year: int = _f(2043, "Design year", "Flow", year=True, ge=1900, le=2200,
                          description="The year the plant is for, within the stages: Table 2.1 gives treatment units 15 years from the first")
    max_day_factor: float = _f(1.0, "Maximum day factor", "Flow", ge=1, le=3, description="1.0 for the average day")
    treatment_pct: float = _f(5.0, "Water used in treatment", "Flow", "%", ge=0, le=20,
                              description="Of the demand, treated as well: the filters' washing and the sludge; 5 per cent as commonly allowed")
    hours: float = _f(20.0, "Hours the plant runs", "Flow", "h/day", ge=1, le=24, description="As the raw water pumps that feed it")
    temperature_c: float = _f(20.0, "Water temperature, the coldest", "Flow", "°C", ge=10, le=40,
                              description="For the water's viscosity: the power for a velocity gradient rises as the water cools")
    aerator: bool = _f(True, "Cascade aerator", "Aeration", description="At the inlet: strips gases and tastes, takes up oxygen")
    aerator_area: float = _f(0.03, "Area for each m3/h of the flow", "Aeration", "m2", show_if=_AERATOR, ge=0.005, le=0.1,
                             description="0.015 to 0.045 m2 for each m3/h as commonly published")
    aerator_steps: int = _f(4, "Steps", "Aeration", show_if=_AERATOR, ge=2, le=10)
    aerator_rise_m: float = _f(0.3, "Rise of a step", "Aeration", "m", show_if=_AERATOR, ge=0.1, le=1.0)
    aerator_diameter_m: float | None = _f(None, "Diameter", "Aeration", "m", blank="sized", show_if=_AERATOR, ge=1, le=40,
                                          description="Of the lowest step; blank: the least for the area, to 0.1 m above")
    alum_avg_mgl: float = _f(30.0, "Alum dose, average", "Coagulant", "mg/L", ge=1, le=200,
                             description="For the alum used and stored; from jar tests on the raw water")
    alum_max_mgl: float = _f(60.0, "Alum dose, greatest", "Coagulant", "mg/L", ge=1, le=300,
                             description="For the turbid water of the monsoon: sizes the solution tanks and the dosing")
    alum_store_days: float = _f(30.0, "Alum stored", "Coagulant", "days", ge=1, le=180)
    alum_strength_pct: float = _f(10.0, "Strength of the solution", "Coagulant", "%", ge=2, le=20,
                                  description="Alum by mass in the solution's volume: 10 per cent is 100 kg in a cubic metre")
    alum_batch_h: float = _f(8.0, "Solution made up every", "Coagulant", "h", ge=2, le=24,
                             description="Hours of the plant's running; two tanks, one dosing while the other is made up")
    mixers: int = _f(1, "Flash mixers", "Flash mixer", ge=1, le=4, description="In parallel, each taking an equal share of the flow")
    mixer_detention_s: float = _f(45.0, "Detention", "Flash mixer", "s", ge=10, le=180,
                                  description="The target; 30 to 60 s as commonly published from the manual")
    mixer_g: float = _f(300.0, "Velocity gradient", "Flash mixer", "1/s", ge=100, le=2000,
                        description="300 per second or more as commonly published from the manual")
    mixer_depth_ratio: float = _f(1.5, "Depth over side", "Flash mixer", ge=0.5, le=3, description="Of the square tank")
    drive_efficiency: float = _f(0.75, "Drive efficiency", "Flash mixer", ge=0.3, le=1,
                                 description="Of the motor and gearbox, the flash mixers' and the flocculators' alike")
    clariflocculators: int = _f(2, "Clariflocculators", "Flocculation", ge=1, le=8,
                                description="In parallel, each taking an equal share of the flow")
    floc_detention_min: float = _f(30.0, "Detention", "Flocculation", "min", ge=5, le=90,
                                   description="The target; 10 to 40 minutes as commonly published from the manual")
    floc_depth_m: float = _f(3.5, "Depth of water", "Flocculation", "m", ge=1.5, le=6)
    floc_g: float = _f(30.0, "Velocity gradient", "Flocculation", "1/s", ge=5, le=150,
                       description="10 to 75 per second as commonly published from the manual")
    paddle_velocity: float = _f(0.5, "Paddles' tip velocity", "Flocculation", "m/s", ge=0.1, le=1.2,
                                description="0.2 to 0.6 m/s as commonly published")
    paddle_slip: float = _f(0.75, "Paddles' velocity relative to the water", "Flocculation", ge=0.5, le=1,
                            description="A share of their own: the water turns at about a quarter of the paddles' speed")
    drag_coefficient: float = _f(1.8, "Drag coefficient of a paddle", "Flocculation", ge=1, le=2.5,
                                 description="1.8 for a flat blade about twenty times as long as it is wide")
    floc_diameter_m: float | None = _f(None, "Diameter of the flocculator", "Flocculation", "m", blank="sized", ge=2, le=40,
                                       description="Blank: the least for the detention, to 0.1 m above")
    floc_wall_m: float = _f(0.3, "Its wall", "Flocculation", "m", ge=0.1, le=1,
                            description="Between the flocculator and the clarifier round it")
    sor_max: float = _f(30.0, "Surface loading, the most", "Clarification", "m3/m2/day", ge=10, le=80,
                        description="30 m3 a day on each m2 as commonly taken for water coagulated with alum")
    clar_detention_h: float = _f(2.5, "Detention, the least", "Clarification", "h", ge=0.5, le=6,
                                 description="2.5 hours as commonly taken")
    clar_depth_m: float = _f(3.5, "Side water depth", "Clarification", "m", ge=2, le=6)
    weir_max: float = _f(300.0, "Weir loading, the most", "Clarification", "m3/m/day", ge=50, le=1000,
                         description="300 m3 a day on each metre as commonly taken")
    clar_diameter_m: float | None = _f(None, "Diameter of a clariflocculator", "Clarification", "m", blank="sized", ge=5, le=80,
                                       description="Inside; blank: the least for the loading, the detention and the weir, to 0.1 m above")
    filter_rate: float = _f(100.0, "Rate of filtration, the most", "Filters", "m3/m2/day", ge=50, le=400,
                            description="80 to 100 m3 a day on each m2 as commonly published from the manual for rapid gravity filters")
    filters: int | None = _f(None, "Filters", "Filters", blank="sized", ge=1, le=60,
                             description="Blank: 1.22 sqrt(Q), Q in MLD, up to an even number, and enough that none exceeds the largest area")
    filter_area_max: float = _f(100.0, "Area of a filter, the most", "Filters", "m2", ge=10, le=200)
    filter_ratio: float = _f(1.25, "Length over width", "Filters", ge=1, le=4)
    sand_m: float = _f(0.75, "Depth of sand", "Filters", "m", ge=0.3, le=2, description="0.6 to 0.75 m as commonly published")
    sand_es_mm: float = _f(0.5, "Sand, effective size", "Filters", "mm", ge=0.2, le=2, description="0.45 to 0.70 mm as commonly published")
    sand_uc: float = _f(1.5, "Sand, uniformity coefficient", "Filters", ge=1, le=3, description="1.3 to 1.7 as commonly published")
    gravel_m: float = _f(0.45, "Depth of gravel", "Filters", "m", ge=0.2, le=1, description="In graded layers over the underdrains")
    water_over_sand_m: float = _f(1.5, "Water over the sand", "Filters", "m", ge=0.5, le=3)
    filter_freeboard_m: float = _f(0.5, "Free board", "Filters", "m", ge=0.2, le=1.5)
    perforation_mm: float = _f(12.0, "Perforations' diameter", "Underdrains", "mm", ge=5, le=20, description="5 to 12 mm as commonly published")
    perforation_pct: float = _f(0.25, "Perforations' area", "Underdrains", "%", ge=0.1, le=1.0,
                                description="Of the bed's area, the least; 0.2 to 0.5 per cent as commonly published")
    lateral_spacing_m: float = _f(0.2, "Laterals apart", "Underdrains", "m", ge=0.1, le=0.5,
                                  description="On each side of the manifold, along the filter's length")
    wash_rate: float = _f(0.5, "Rate of washing", "Backwash", "m/min", ge=0.2, le=1.2,
                          description="The water rising through the bed: m3 a minute on each m2")
    wash_min: float = _f(8.0, "Washing lasts", "Backwash", "min", ge=2, le=20)
    filter_run_h: float = _f(24.0, "Filter run", "Backwash", "h", ge=6, le=96, description="Hours of filtering between washes")
    wash_tank_washes: float = _f(2.0, "Washes the wash water tank holds", "Backwash", ge=1, le=6)
    troughs: int | None = _f(None, "Troughs in a filter", "Backwash", blank="sized", ge=1, le=20,
                             description="Across the filter's width; blank: the least for 2.0 m apart")
    trough_width_m: float = _f(0.35, "Width of a trough", "Backwash", "m", ge=0.15, le=1.0)
    cl_demand_mgl: float = _f(1.0, "Chlorine demand", "Disinfection", "mg/L", ge=0, le=10, description="Of the filtered water, from tests")
    cl_residual_mgl: float = _f(0.5, "Residual leaving the plant", "Disinfection", "mg/L", ge=0, le=5,
                                description="Free chlorine; at least 0.2 mg/L as commonly published")
    cl_max_mgl: float = _f(3.0, "Dose, greatest", "Disinfection", "mg/L", ge=0.1, le=20,
                           description="For the chlorinators: in the monsoon, or an outbreak")
    chlorinators: int = _f(1, "Chlorinators working", "Disinfection", ge=1, le=6)
    chlorinators_standby: int = _f(1, "Chlorinators standby", "Disinfection", ge=0, le=6)
    chlorinator_kgh: float = _f(5.0, "Capacity of a chlorinator", "Disinfection", "kg/h", ge=0.1, le=200)
    cl_store_days: float = _f(30.0, "Chlorine stored", "Disinfection", "days", ge=1, le=180)
    cl_container_kg: float = _f(900.0, "Chlorine container", "Disinfection", "kg", ge=10, le=1000,
                                description="900 kg tonners; 100 kg cylinders at a small plant")
    contact_min: float = _f(30.0, "Contact time", "Disinfection", "min", ge=1, le=240,
                            description="Before the first consumer, in the clear water sump: at least 30 minutes")

    @model_validator(mode="after")
    def _consistent(self) -> TreatmentInput:
        years = [r.year for r in self.stages]
        if any(b <= a for a, b in zip(years, years[1:], strict=False)):
            raise ValueError("Enter the demand in order of the years, one for each year.")
        if not years[0] <= self.design_year <= years[-1]:
            raise ValueError(f"The design year must lie within the stages, {years[0]} to {years[-1]}: take or enter stages that span it.")
        if self.alum_max_mgl < self.alum_avg_mgl:
            raise ValueError("The greatest alum dose must be at least the average.")
        if self.cl_max_mgl < self.cl_demand_mgl + self.cl_residual_mgl:
            raise ValueError("The greatest chlorine dose must be at least the demand and the residual together.")
        return self


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def _up(x: float, step: float = 0.1) -> float:
    """Rounded up to the step (0.1 m), a whisker of rounding noise forgiven."""
    return round(math.ceil(x / step - 1e-9) * step, 9)


def _between(stages: list[StageRow], t: int) -> tuple[float, str]:
    """The demand in year t, straight between the stages either side, with the working."""
    for a, b in zip(stages, stages[1:], strict=False):
        if a.year < t < b.year:
            fa, fb = a.demand_mld, b.demand_mld
            return fa + (fb - fa) * (t - a.year) / (b.year - a.year), f"{fa:g} + ({fb:g} - {fa:g}) x ({t} - {a.year}) / ({b.year} - {a.year})"
    s = next(s for s in stages if s.year == t)
    return s.demand_mld, f"the stage of {t}"


def _bore(need: float) -> tuple[float, bool]:
    """The next nominal bore (m) covering a diameter, or the diameter to 0.1 m above where it is beyond the largest (made to order)."""
    b = next_bore(need)
    return (b, False) if b is not None else (_up(need), True)


# The units, each sized by its own function so that the hand check can plant a fault in one.

@dataclass(frozen=True)
class Flow:
    demand: float  # MLD, the design year's average daily demand
    how: str
    daily: float  # m3 treated in the day
    q: float  # m3/s while the plant runs
    qh: float  # m3/h
    rate: float  # m3/day, the flow as a day's volume


def design_flow(inp: TreatmentInput) -> Flow:
    """The design flow (interpretation 312)."""
    mld, how = _between(inp.stages, inp.design_year)
    daily = mld * inp.max_day_factor * (1 + inp.treatment_pct / 100.0) * 1000.0
    q = daily / (3600.0 * inp.hours)
    return Flow(mld, how, daily, q, 3600.0 * q, 86400.0 * q)


@dataclass(frozen=True)
class Aerator:
    need: float  # m2, a Q_h
    diameter_need: float  # m
    diameter: float  # m
    area: float  # m2
    fall: float  # m


def design_aerator(inp: TreatmentInput, flow: Flow) -> Aerator:
    """A cascade aerator (interpretation 314)."""
    need = inp.aerator_area * flow.qh
    d_need = math.sqrt(4.0 * need / math.pi)
    dia = _up(d_need) if inp.aerator_diameter_m is None else inp.aerator_diameter_m
    return Aerator(need, d_need, dia, math.pi * dia * dia / 4.0, inp.aerator_steps * inp.aerator_rise_m)


@dataclass(frozen=True)
class Coagulant:
    daily: float  # kg a day at the average dose
    peak_daily: float  # kg a day at the greatest dose
    store: float  # t
    batch: float  # kg of alum in a batch at the greatest dose
    tank: float  # m3, each of the two solution tanks
    doser: float  # L/h of solution at the greatest dose


def design_coagulant(inp: TreatmentInput, flow: Flow) -> Coagulant:
    """The alum (interpretation 315)."""
    daily = flow.daily * inp.alum_avg_mgl / 1000.0
    strength = 10.0 * inp.alum_strength_pct  # kg in a cubic metre of solution
    batch = flow.qh * inp.alum_batch_h * inp.alum_max_mgl / 1000.0
    return Coagulant(daily, flow.daily * inp.alum_max_mgl / 1000.0, daily * inp.alum_store_days / 1000.0, batch, batch / strength,
                     flow.qh * inp.alum_max_mgl / strength)


@dataclass(frozen=True)
class Mixer:
    q: float  # m3/s through each
    need: float  # m3 for the target detention
    side_need: float  # m
    side: float  # m
    depth_need: float  # m
    depth: float  # m
    volume: float  # m3
    detention: float  # s
    power: float  # W into the water
    motor_need: float  # kW at the motor
    motor: float | None  # kW, the rating


def design_mixer(inp: TreatmentInput, flow: Flow, mu: float) -> Mixer:
    """A flash mixer, a square tank (interpretation 316)."""
    q = flow.q / inp.mixers
    need = q * inp.mixer_detention_s
    b_need = (need / inp.mixer_depth_ratio) ** (1.0 / 3.0)
    b = _up(b_need)
    d_need = need / (b * b)
    d = _up(d_need)
    vol = b * b * d
    p = power_for_gradient(inp.mixer_g, mu, vol)
    kw = p / (1000.0 * inp.drive_efficiency)
    return Mixer(q, need, b_need, b, d_need, d, vol, vol / q, p, kw, pumping.motor_rating(kw))


@dataclass(frozen=True)
class Flocculator:
    q: float  # m3/s through each clariflocculator
    need: float  # m3 for the target detention
    diameter_need: float  # m
    diameter: float  # m
    volume: float  # m3
    detention: float  # min
    gt: float
    power: float  # W into the water
    motor_need: float  # kW
    motor: float | None  # kW
    v_rel: float  # m/s
    paddles: float  # m2
    section: float  # m2, D h
    share: float


def design_flocculator(inp: TreatmentInput, flow: Flow, mu: float) -> Flocculator:
    """The central flocculation zone of a clariflocculator, stirred by paddles (interpretation 317)."""
    q = flow.q / inp.clariflocculators
    need = 60.0 * q * inp.floc_detention_min
    h = inp.floc_depth_m
    d_need = math.sqrt(4.0 * need / (math.pi * h))
    dia = _up(d_need) if inp.floc_diameter_m is None else inp.floc_diameter_m
    vol = math.pi * dia * dia * h / 4.0
    t = vol / (60.0 * q)
    p = power_for_gradient(inp.floc_g, mu, vol)
    kw = p / (1000.0 * inp.drive_efficiency)
    v_rel = inp.paddle_slip * inp.paddle_velocity
    a_p = paddle_area(p, inp.drag_coefficient, hydraulics.RHO, v_rel)
    return Flocculator(q, need, d_need, dia, vol, t, inp.floc_g * 60.0 * t, p, kw, pumping.motor_rating(kw), v_rel, a_p, dia * h,
                       a_p / (dia * h))


@dataclass(frozen=True)
class Clarifier:
    q: float  # m3/s through each
    rate: float  # m3/day
    inner: float  # m, round the flocculator's wall
    area_sor: float  # m2 for the surface loading
    area_det: float  # m2 for the detention
    d_sor: float  # m
    d_det: float
    d_weir: float
    diameter: float
    area: float  # m2, the ring
    sor: float  # m3/m2/day
    detention: float  # h
    weir: float  # m3/m/day


def design_clarifier(inp: TreatmentInput, flow: Flow, floc: Flocculator) -> Clarifier | None:
    """The clarifier in the ring round the flocculator (interpretation 318); None where an entered diameter leaves no ring."""
    q = flow.q / inp.clariflocculators
    rate = 86400.0 * q
    inner = floc.diameter + 2.0 * inp.floc_wall_m
    a_sor = rate / inp.sor_max
    a_det = 3600.0 * q * inp.clar_detention_h / inp.clar_depth_m
    d_sor = math.sqrt(4.0 * a_sor / math.pi + inner * inner)
    d_det = math.sqrt(4.0 * a_det / math.pi + inner * inner)
    d_weir = rate / (math.pi * inp.weir_max)
    dia = _up(max(d_sor, d_det, d_weir)) if inp.clar_diameter_m is None else inp.clar_diameter_m
    if dia <= inner + 1e-9:
        return None
    area = math.pi * (dia * dia - inner * inner) / 4.0
    return Clarifier(q, rate, inner, a_sor, a_det, d_sor, d_det, d_weir, dia, area, rate / area,
                     area * inp.clar_depth_m / (3600.0 * q), rate / (math.pi * dia))


@dataclass(frozen=True)
class Filters:
    need: float  # m2, all of them
    suggested: float  # 1.22 sqrt(Q)
    number: int
    each: float  # m2 needed of each
    width_need: float  # m
    width: float
    length_need: float
    length: float
    area: float  # m2, each
    rate: float  # m3/m2/day
    rate_washing: float | None  # one filter washing
    depth: float  # m, the box


def _filter_size(each: float, ratio: float) -> tuple[float, float, float, float]:
    """A filter's width and length for an area, to 0.1 m above: the width needed and adopted, the length needed and adopted."""
    b_need = math.sqrt(each / ratio)
    b = _up(b_need)
    l_need = each / b
    return b_need, b, l_need, _up(l_need)


def design_filters(inp: TreatmentInput, flow: Flow) -> Filters:
    """Rapid gravity filters (interpretation 319)."""
    need = flow.rate / inp.filter_rate
    n0 = filters_for_flow(flow.rate / 1000.0)
    if inp.filters is None:
        n = max(FILTERS_LEAST, math.ceil(n0 - 1e-9))
        n += n % 2
        while True:
            b_need, b, l_need, length = _filter_size(need / n, inp.filter_ratio)
            if length * b <= inp.filter_area_max * (1 + 1e-9):
                break
            n += 2
    else:
        n = inp.filters
        b_need, b, l_need, length = _filter_size(need / n, inp.filter_ratio)
    area = length * b
    depth = inp.gravel_m + inp.sand_m + inp.water_over_sand_m + inp.filter_freeboard_m
    return Filters(need, n0, n, need / n, b_need, b, l_need, length, area, flow.rate / (n * area),
                   flow.rate / ((n - 1) * area) if n > 1 else None, depth)


@dataclass(frozen=True)
class Underdrain:
    laterals: int  # in a filter
    length: float  # m, of a lateral
    hole: float  # m2, a perforation
    holes: int  # perforations in a lateral
    share: float  # per cent of the bed, all the perforations
    lateral_need: float  # m
    lateral: float  # m, the bore
    lateral_order: bool  # beyond the bores listed
    manifold_need: float  # m
    manifold: float  # m
    manifold_order: bool


def design_underdrain(inp: TreatmentInput, filters: Filters) -> Underdrain:
    """A filter's manifold and laterals (interpretation 320)."""
    n_l = 2 * math.floor(filters.length / inp.lateral_spacing_m + 1e-9)
    a_o = math.pi * (inp.perforation_mm / 1000.0) ** 2 / 4.0
    holes = math.ceil(inp.perforation_pct / 100.0 * filters.area / (n_l * a_o) - 1e-9)
    d_need = math.sqrt(LATERAL_RATIO * holes) * inp.perforation_mm / 1000.0
    d, d_order = _bore(d_need)
    m_need = d * math.sqrt(MANIFOLD_RATIO * n_l)
    m, m_order = _bore(m_need)
    return Underdrain(n_l, filters.width / 2.0, a_o, holes, 100.0 * holes * n_l * a_o / filters.area, d_need, d, d_order, m_need, m,
                      m_order)


@dataclass(frozen=True)
class Backwash:
    flow: float  # m3/s to wash a filter
    volume: float  # m3, a wash
    washes: float  # a day, all the filters
    daily: float  # m3 a day
    share: float  # per cent of the demand
    tank: float  # m3
    troughs: int
    spacing: float  # m
    trough_flow: float  # m3/s
    trough_water: float  # m
    trough_depth: float  # m


def design_backwash(inp: TreatmentInput, flow: Flow, filters: Filters) -> Backwash:
    """The backwash, its water and the troughs (interpretation 321)."""
    qw = filters.area * inp.wash_rate / 60.0
    vol = filters.area * inp.wash_rate * inp.wash_min
    washes = filters.number * inp.hours / inp.filter_run_h
    daily = washes * vol
    n_t = math.ceil(filters.length / TROUGH_SPACING - 1e-9) if inp.troughs is None else inp.troughs
    q_t = qw / n_t
    h = trough_depth(q_t, inp.trough_width_m)
    return Backwash(qw, vol, washes, daily, 100.0 * daily / (1000.0 * flow.demand * inp.max_day_factor), inp.wash_tank_washes * vol,
                    n_t, filters.length / n_t, q_t, h, _up(h + TROUGH_FREEBOARD, 0.05))


@dataclass(frozen=True)
class Disinfection:
    dose: float  # mg/L
    daily: float  # kg a day
    peak: float  # kg/h at the greatest dose
    capacity: float  # kg/h, the chlorinators working
    store: float  # kg
    containers: int
    contact: float  # m3 held for the contact time


def design_disinfection(inp: TreatmentInput, flow: Flow) -> Disinfection:
    """Chlorination (interpretation 322)."""
    dose = inp.cl_demand_mgl + inp.cl_residual_mgl
    daily = flow.daily * dose / 1000.0
    store = daily * inp.cl_store_days
    return Disinfection(dose, daily, flow.qh * inp.cl_max_mgl / 1000.0, inp.chlorinators * inp.chlorinator_kgh, store,
                        math.ceil(store / inp.cl_container_kg - 1e-9), 60.0 * flow.q * inp.contact_min)


def _motor(kw: float | None) -> float | str:
    return kw if kw is not None else "made to order"


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped",
        "stop_message": message, "checks_passed": 0, "checks_total": 0, "max_utilisation": None, "key_results": [], "data": {},
        "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }


def _reaches(stages: list[StageRow], demand: float) -> float | None:
    """The year the demand, straight between the stages, first reaches a figure; None if it does not within them."""
    if stages[0].demand_mld >= demand:
        return float(stages[0].year)
    for a, b in zip(stages, stages[1:], strict=False):
        if a.demand_mld < demand <= b.demand_mld:
            return a.year + (b.year - a.year) * (demand - a.demand_mld) / (b.demand_mld - a.demand_mld)
    return None


def design_treatment_plant(inp: TreatmentInput) -> dict[str, Any]:
    sheet = CalcSheet()
    stages = inp.stages
    t = inp.design_year
    flow = design_flow(inp)
    mu = hydraulics.dynamic_viscosity(inp.temperature_c)
    w = inp.treatment_pct / 100.0

    # Flow
    sheet.section("Flow")
    sheet.step("Interpretation 312", "Source of the demand", "", "", inp.demand_source.strip() or "Entered", "")
    for s in stages:
        sheet.step("Input", f"Demand in {s.year}", "D", "", s.demand_mld, "MLD", 3)
    sheet.step("Input", "Design year", "t", "", f"{t}", "")
    if len(stages) > 1:
        component, period = cpheeo.DESIGN_PERIODS["treatment"]
        sheet.step(f"{REF}, Table 2.1", "Component designed for", "", "", component, "")
        sheet.check("design_period", f"{REF}, Table 2.1", f"Design period from the first stage, {stages[0].year}, not less than Table 2.1's",
                    "t - t_0", t - stages[0].year, ">=", "Table 2.1", period, "years", 0, ratio=False)
    sheet.step("Interpretation 312", f"Demand in {t}", "D_t", flow.how, flow.demand, "MLD", 3)
    sheet.step("Input", "Water used in treatment, a share of the demand", "w", "", inp.treatment_pct, "%", 1)
    sheet.step("Interpretation 312", "Water treated in the day", "Q_d = k_d D_t (1 + w) 10^3",
               f"{inp.max_day_factor:g} x {_n(flow.demand, 3)} x (1 + {w:g}) x 10^3", flow.daily, "m3", 0)
    sheet.step("Input", "Hours the plant runs", "h", "", inp.hours, "h/day", 1)
    sheet.step("Interpretation 312", "Design flow", "Q = Q_d / (3600 h)", f"{_n(flow.daily, 0)} / (3600 x {inp.hours:g})", flow.q, "m3/s", 4)
    sheet.step("Interpretation 312", "Design flow in an hour", "Q_h = 3600 Q", f"3600 x {flow.q:.4f}", flow.qh, "m3/h", 1)
    sheet.step("Interpretation 312", "Design flow as a day's volume", "Q_r = 86400 Q", f"86400 x {flow.q:.4f}", flow.rate, "m3/day", 0)
    sheet.step("Input", "Water temperature, the coldest", "T", "", inp.temperature_c, "°C", 1)
    sheet.step("Interpretation 313", "Dynamic viscosity of the water, by Vogel's equation",
               "mu = 2.414 x 10^-5 x 10^(247.8 / (T + 273.15 - 140))", f"2.414 x 10^-5 x 10^(247.8 / ({inp.temperature_c:g} + 133.15))",
               mu * 1000.0, "mPa s", 4)
    factors: list[tuple[str, float]] = []  # the flow each check bound by the flow allows, a multiple of the design flow

    # Aeration
    aer = None
    if inp.aerator:
        aer = design_aerator(inp, flow)
        sheet.section("Aeration")
        sheet.step("Input", "Area of a cascade aerator for each m3/h of the flow", "a", "", inp.aerator_area, "m^2", 3)
        sheet.step("Interpretation 314", "Area needed", "A_r = a Q_h", f"{inp.aerator_area:g} x {flow.qh:.1f}", aer.need, "m^2", 2)
        if inp.aerator_diameter_m is None:
            sheet.step("Interpretation 314", "Diameter needed", "D_r = sqrt(4 A_r / pi)", f"sqrt(4 x {aer.need:.2f} / pi)", aer.diameter_need,
                       "m", 3)
            sheet.step("Interpretation 314", "Diameter of the lowest step adopted, to 0.1 m above", "D_a", "", aer.diameter, "m", 1)
        else:
            sheet.step("Input", "Diameter of the lowest step", "D_a", "", aer.diameter, "m", 2)
        sheet.step("Interpretation 314", "Area of the aerator", "A_a = pi D_a^2 / 4", f"pi x {aer.diameter:g}^2 / 4", aer.area, "m^2", 2)
        sheet.check("aerator_area", "Interpretation 314", "Area of the aerator for the flow", "A_a", aer.area, ">=", "A_r", aer.need, "m^2", 2)
        factors.append(("aerator's area", aer.area / aer.need))
        sheet.step("Input", "Steps, and the rise of each", "n, r", "", f"{inp.aerator_steps} of {inp.aerator_rise_m:g} m", "")
        sheet.step("Interpretation 314", "Fall of the water", "H_a = n r", f"{inp.aerator_steps} x {inp.aerator_rise_m:g}", aer.fall, "m", 2)
        sheet.check("aerator_fall_low", "Interpretation 314", "Fall, not less than 1 m", "H_a", aer.fall, ">=", "1 m", FALL_M[0], "m", 2,
                    ratio=False)
        sheet.check("aerator_fall_high", "Interpretation 314", "Fall, not more than 3 m", "H_a", aer.fall, "<=", "3 m", FALL_M[1], "m", 2,
                    ratio=False)

    # Coagulant
    coag = design_coagulant(inp, flow)
    sheet.section("Coagulant")
    sheet.step("Input", "Alum dose, average and greatest", "c_a, c_m", "", f"{inp.alum_avg_mgl:g} and {inp.alum_max_mgl:g} mg/L", "")
    sheet.step("Interpretation 315", "Alum for the day, at the average dose", "M_a = Q_d c_a / 10^3",
               f"{_n(flow.daily, 0)} x {inp.alum_avg_mgl:g} / 10^3", coag.daily, "kg", 1)
    sheet.step("Interpretation 315", "Alum for the day, at the greatest dose", "M_m = Q_d c_m / 10^3",
               f"{_n(flow.daily, 0)} x {inp.alum_max_mgl:g} / 10^3", coag.peak_daily, "kg", 1)
    sheet.step("Input", "Alum stored", "n_s", "", inp.alum_store_days, "days", 0)
    sheet.step("Interpretation 315", "Alum in the store", "S_a = M_a n_s / 10^3", f"{coag.daily:.1f} x {inp.alum_store_days:g} / 10^3",
               coag.store, "t", 2)
    sheet.step("Input", "Strength of the solution, and made up every", "s, t_b", "",
               f"{inp.alum_strength_pct:g} per cent, every {inp.alum_batch_h:g} h", "")
    sheet.step("Interpretation 315", "Alum in a batch, at the greatest dose", "M_b = Q_h t_b c_m / 10^3",
               f"{flow.qh:.1f} x {inp.alum_batch_h:g} x {inp.alum_max_mgl:g} / 10^3", coag.batch, "kg", 1)
    sheet.step("Interpretation 315", "Each of the two solution tanks", "V_s = M_b / (10 s)", f"{coag.batch:.1f} / (10 x {inp.alum_strength_pct:g})",
               coag.tank, "m3", 2)
    sheet.step("Interpretation 315", "Solution dosed at the greatest dose", "q_s = Q_h c_m / (10 s)",
               f"{flow.qh:.1f} x {inp.alum_max_mgl:g} / (10 x {inp.alum_strength_pct:g})", coag.doser, "L/h", 0)

    # Flash mixing
    mix = design_mixer(inp, flow, mu)
    sheet.section("Flash mixing")
    sheet.step("Input", "Flash mixers, in parallel", "n_m", "", f"{inp.mixers}", "")
    sheet.step("Interpretation 316", "Flow through each", "q_m = Q / n_m", f"{flow.q:.4f} / {inp.mixers}", mix.q, "m3/s", 4)
    sheet.step("Input", "Detention, the target", "t_m", "", inp.mixer_detention_s, "s", 0)
    sheet.step("Interpretation 316", "Volume for the target", "V_r = q_m t_m", f"{mix.q:.4f} x {inp.mixer_detention_s:g}", mix.need, "m3", 2)
    sheet.step("Input", "Depth over side of the square tank", "k", "", inp.mixer_depth_ratio, "", 2)
    sheet.step("Interpretation 316", "Side needed", "b_r = (V_r / k)^(1/3)", f"({mix.need:.2f} / {inp.mixer_depth_ratio:g})^(1/3)", mix.side_need,
               "m", 3)
    sheet.step("Interpretation 316", "Side adopted, to 0.1 m above", "b", "", mix.side, "m", 1)
    sheet.step("Interpretation 316", "Depth of water needed", "d_r = V_r / b^2", f"{mix.need:.2f} / {mix.side:g}^2", mix.depth_need, "m", 3)
    sheet.step("Interpretation 316", "Depth of water adopted, to 0.1 m above", "d", "", mix.depth, "m", 1)
    sheet.step("Interpretation 316", "Volume of each mixer", "V_m = b^2 d", f"{mix.side:g}^2 x {mix.depth:g}", mix.volume, "m3", 2)
    sheet.check("mixer_detention_low", "Interpretation 316", "Detention, not less than 30 s", "t = V_m / q_m", mix.detention, ">=", "30 s",
                MIX_S[0], "s", 1, ratio=False)
    sheet.check("mixer_detention_high", "Interpretation 316", "Detention, not more than 60 s", "t = V_m / q_m", mix.detention, "<=", "60 s",
                MIX_S[1], "s", 1, ratio=False)
    factors.append(("flash mixer's detention, at least 30 s", mix.detention / MIX_S[0]))
    sheet.step("Input", "Velocity gradient", "G_m", "", inp.mixer_g, "1/s", 0)
    sheet.check("mixer_gradient", "Interpretation 316", "Velocity gradient, not less than 300 per second", "G_m", inp.mixer_g, ">=", "300",
                MIX_G, "1/s", 0, ratio=False)
    sheet.step("Interpretation 313", "Power into the water", "P = G_m^2 mu V_m",
               f"{inp.mixer_g:g}^2 x {mu * 1000:.4f} x 10^-3 x {mix.volume:.2f}", mix.power, "W", 0)
    sheet.step("Input", "Drive efficiency", "eta", "", inp.drive_efficiency, "", 2)
    sheet.step("Interpretation 313", "Power at the motor", "P_d = P / (10^3 eta)", f"{mix.power:.0f} / (10^3 x {inp.drive_efficiency:g})",
               mix.motor_need, "kW", 2)
    sheet.step("Interpretation 313", "Motor of each mixer, the least standard rating covering it", "", "", _motor(mix.motor), "kW", 2)

    # Flocculation
    floc = design_flocculator(inp, flow, mu)
    h_f = inp.floc_depth_m
    sheet.section("Flocculation")
    sheet.step("Input", "Clariflocculators, in parallel", "n_c", "", f"{inp.clariflocculators}", "")
    sheet.step("Interpretation 317", "Flow through each", "q_c = Q / n_c", f"{flow.q:.4f} / {inp.clariflocculators}", floc.q, "m3/s", 4)
    sheet.step("Input", "Detention, the target", "t_f", "", inp.floc_detention_min, "min", 1)
    sheet.step("Interpretation 317", "Volume for the target", "V_r = 60 q_c t_f", f"60 x {floc.q:.4f} x {inp.floc_detention_min:g}", floc.need,
               "m3", 1)
    sheet.step("Input", "Depth of water", "h_f", "", h_f, "m", 2)
    if inp.floc_diameter_m is None:
        sheet.step("Interpretation 317", "Diameter needed", "D_r = sqrt(4 V_r / (pi h_f))", f"sqrt(4 x {floc.need:.1f} / (pi x {h_f:g}))",
                   floc.diameter_need, "m", 3)
        sheet.step("Interpretation 317", "Diameter of the flocculator adopted, to 0.1 m above", "D_f", "", floc.diameter, "m", 1)
    else:
        sheet.step("Input", "Diameter of the flocculator", "D_f", "", floc.diameter, "m", 2)
    sheet.step("Interpretation 317", "Volume of each flocculator", "V_f = pi D_f^2 h_f / 4", f"pi x {floc.diameter:g}^2 x {h_f:g} / 4",
               floc.volume, "m3", 1)
    sheet.check("floc_detention_low", "Interpretation 317", "Detention, not less than 10 minutes", "t = V_f / (60 q_c)", floc.detention, ">=",
                "10 min", FLOC_MIN[0], "min", 1, ratio=False)
    sheet.check("floc_detention_high", "Interpretation 317", "Detention, not more than 40 minutes", "t = V_f / (60 q_c)", floc.detention, "<=",
                "40 min", FLOC_MIN[1], "min", 1, ratio=False)
    factors.append(("flocculator's detention, at least 10 minutes", floc.detention / FLOC_MIN[0]))
    sheet.step("Input", "Velocity gradient", "G_f", "", inp.floc_g, "1/s", 0)
    sheet.check("floc_gradient_low", "Interpretation 317", "Velocity gradient, not less than 10 per second", "G_f", inp.floc_g, ">=", "10",
                FLOC_G[0], "1/s", 0, ratio=False)
    sheet.check("floc_gradient_high", "Interpretation 317", "Velocity gradient, not more than 75 per second", "G_f", inp.floc_g, "<=", "75",
                FLOC_G[1], "1/s", 0, ratio=False)
    sheet.check("floc_gt_low", "Interpretation 317", "G t, not less than 10^4", "60 G_f t", floc.gt, ">=", "10^4", FLOC_GT[0], "", 0,
                ratio=False)
    sheet.check("floc_gt_high", "Interpretation 317", "G t, not more than 10^5", "60 G_f t", floc.gt, "<=", "10^5", FLOC_GT[1], "", 0,
                ratio=False)
    factors.append(("flocculator's G t, at least 10^4", floc.gt / FLOC_GT[0]))
    sheet.step("Interpretation 313", "Power into the water", "P = G_f^2 mu V_f",
               f"{inp.floc_g:g}^2 x {mu * 1000:.4f} x 10^-3 x {floc.volume:.1f}", floc.power, "W", 1)
    sheet.step("Interpretation 313", "Power at the motor", "P_d = P / (10^3 eta)", f"{floc.power:.1f} / (10^3 x {inp.drive_efficiency:g})",
               floc.motor_need, "kW", 3)
    sheet.step("Interpretation 313", "Motor of each flocculator, the least standard rating covering it", "", "", _motor(floc.motor), "kW", 2)
    sheet.step("Input", "Paddles' tip velocity", "v_p", "", inp.paddle_velocity, "m/s", 2)
    sheet.check("paddle_velocity_low", "Interpretation 317", "Paddles' tip velocity, not less than 0.2 m/s", "v_p", inp.paddle_velocity, ">=",
                "0.2 m/s", PADDLE_V[0], "m/s", 2, ratio=False)
    sheet.check("paddle_velocity_high", "Interpretation 317", "Paddles' tip velocity, not more than 0.6 m/s", "v_p", inp.paddle_velocity, "<=",
                "0.6 m/s", PADDLE_V[1], "m/s", 2, ratio=False)
    sheet.step("Interpretation 317", "Paddles' velocity relative to the water", "v_r = k_r v_p", f"{inp.paddle_slip:g} x {inp.paddle_velocity:g}",
               floc.v_rel, "m/s", 3)
    sheet.step("Input", "Drag coefficient of a paddle", "C_D", "", inp.drag_coefficient, "", 2)
    sheet.step("Interpretation 317", "Area of the paddles", "A_p = 2 P / (C_D rho v_r^3)",
               f"2 x {floc.power:.1f} / ({inp.drag_coefficient:g} x 1000 x {floc.v_rel:.3f}^3)", floc.paddles, "m^2", 2)
    sheet.step("Interpretation 317", "Cross-section of the flocculator", "A_x = D_f h_f", f"{floc.diameter:g} x {h_f:g}", floc.section, "m^2", 2)
    sheet.check("paddle_share_low", "Interpretation 317", "Paddles' area, not less than 10 per cent of the cross-section", "A_p / A_x",
                floc.share, ">=", "0.10", PADDLE_SHARE[0], "", 3, ratio=False)
    sheet.check("paddle_share_high", "Interpretation 317", "Paddles' area, not more than 25 per cent of the cross-section", "A_p / A_x",
                floc.share, "<=", "0.25", PADDLE_SHARE[1], "", 3, ratio=False)

    # Clarification
    clar = design_clarifier(inp, flow, floc)
    if clar is None:
        return _stopped(sheet, f"The clariflocculator's diameter entered, {inp.clar_diameter_m:g} m, leaves no room for the clarifier round "
                               f"the flocculator, {floc.diameter:g} m across with its walls {inp.floc_wall_m:g} m thick: enter a larger "
                               "diameter, or leave it blank to size it.")
    sheet.section("Clarification")
    sheet.step("Interpretation 318", "Flow through each, as a day's volume", "q_r = 86400 q_c", f"86400 x {clar.q:.4f}", clar.rate, "m3/day", 0)
    sheet.step("Input", "Flocculator's wall", "t_w", "", inp.floc_wall_m, "m", 2)
    sheet.step("Interpretation 318", "Inside diameter of the clarifier's ring", "D_i = D_f + 2 t_w", f"{floc.diameter:g} + 2 x {inp.floc_wall_m:g}",
               clar.inner, "m", 2)
    sheet.step("Input", "Surface loading, the most", "s_o", "", inp.sor_max, "m3/m^2/day", 1)
    sheet.step("Interpretation 318", "Area for the surface loading", "A_s = q_r / s_o", f"{clar.rate:.0f} / {inp.sor_max:g}", clar.area_sor,
               "m^2", 1)
    sheet.step("Input", "Detention, the least, and the side water depth", "t_c, h_c", "",
               f"{inp.clar_detention_h:g} h, {inp.clar_depth_m:g} m", "")
    sheet.step("Interpretation 318", "Area for the detention", "A_t = 3600 q_c t_c / h_c",
               f"3600 x {clar.q:.4f} x {inp.clar_detention_h:g} / {inp.clar_depth_m:g}", clar.area_det, "m^2", 1)
    sheet.step("Input", "Weir loading, the most", "w_o", "", inp.weir_max, "m3/m/day", 0)
    if inp.clar_diameter_m is None:
        sheet.step("Interpretation 318", "Diameter for the surface loading", "D_s = sqrt(4 A_s / pi + D_i^2)",
                   f"sqrt(4 x {clar.area_sor:.1f} / pi + {clar.inner:g}^2)", clar.d_sor, "m", 2)
        sheet.step("Interpretation 318", "Diameter for the detention", "D_t = sqrt(4 A_t / pi + D_i^2)",
                   f"sqrt(4 x {clar.area_det:.1f} / pi + {clar.inner:g}^2)", clar.d_det, "m", 2)
        sheet.step("Interpretation 318", "Diameter for the weir round the wall", "D_w = q_r / (pi w_o)", f"{clar.rate:.0f} / (pi x {inp.weir_max:g})",
                   clar.d_weir, "m", 2)
        sheet.step("Interpretation 318", "Diameter adopted, the greatest, to 0.1 m above", "D",
                   f"max({_n(clar.d_sor)}, {_n(clar.d_det)}, {_n(clar.d_weir)})", clar.diameter, "m", 1)
    else:
        sheet.step("Input", "Diameter of a clariflocculator", "D", "", clar.diameter, "m", 2)
    sheet.step("Interpretation 318", "Area of the clarifier", "A_c = pi (D^2 - D_i^2) / 4", f"pi x ({clar.diameter:g}^2 - {clar.inner:g}^2) / 4",
               clar.area, "m^2", 1)
    sheet.check("surface_loading", "Interpretation 318", "Surface loading", "s = q_r / A_c", clar.sor, "<=", "s_o", inp.sor_max, "m3/m^2/day", 2)
    sheet.check("clarifier_detention", "Interpretation 318", "Detention", "t = A_c h_c / (3600 q_c)", clar.detention, ">=", "t_c",
                inp.clar_detention_h, "h", 2)
    sheet.check("weir_loading", "Interpretation 318", "Weir loading, the weir round the outer wall", "q_r / (pi D)", clar.weir, "<=", "w_o",
                inp.weir_max, "m3/m/day", 1)
    factors += [("clarifier's surface loading", inp.sor_max / clar.sor), ("clarifier's detention", clar.detention / inp.clar_detention_h),
                ("weir loading", inp.weir_max / clar.weir)]

    # Filtration
    fil = design_filters(inp, flow)
    sheet.section("Filtration")
    sheet.step("Input", "Rate of filtration, the most", "r_o", "", inp.filter_rate, "m3/m^2/day", 0)
    sheet.step("Interpretation 319", "Area of the filters needed", "A_r = Q_r / r_o", f"{flow.rate:.0f} / {inp.filter_rate:g}", fil.need, "m^2", 1)
    if inp.filters is None:
        sheet.step("Interpretation 319", "Filters, as commonly taken for the flow", "N_0 = 1.22 sqrt(Q_r / 10^3)",
                   f"1.22 x sqrt({flow.rate / 1000:.3f})", fil.suggested, "", 2)
        sheet.step("Interpretation 319", "Filters adopted: up to an even number, and enough that none exceeds the largest area", "N", "",
                   f"{fil.number}", "")
    else:
        sheet.step("Input", "Filters", "N", "", f"{fil.number}", "")
    sheet.check("filters", "Interpretation 319", "At least two filters, so that one may be washed", "N", fil.number, ">=", "2",
                FILTERS_LEAST, "", 0, ratio=False)
    sheet.step("Interpretation 319", "Area of a filter needed", "a_r = A_r / N", f"{fil.need:.1f} / {fil.number}", fil.each, "m^2", 2)
    sheet.step("Input", "Length over width", "L / B", "", inp.filter_ratio, "", 2)
    sheet.step("Interpretation 319", "Width needed", "B_r = sqrt(a_r / (L / B))", f"sqrt({fil.each:.2f} / {inp.filter_ratio:g})", fil.width_need,
               "m", 3)
    sheet.step("Interpretation 319", "Width adopted, to 0.1 m above", "B", "", fil.width, "m", 1)
    sheet.step("Interpretation 319", "Length needed", "L_r = a_r / B", f"{fil.each:.2f} / {fil.width:g}", fil.length_need, "m", 3)
    sheet.step("Interpretation 319", "Length adopted, to 0.1 m above", "L", "", fil.length, "m", 1)
    sheet.step("Interpretation 319", "Area of a filter", "a = L B", f"{fil.length:g} x {fil.width:g}", fil.area, "m^2", 2)
    sheet.check("filter_area", "Interpretation 319", "Area of a filter, not more than the largest", "a", fil.area, "<=", "a_max",
                inp.filter_area_max, "m^2", 1)
    sheet.check("filtration_rate", "Interpretation 319", "Rate of filtration", "r = Q_r / (N a)", fil.rate, "<=", "r_o", inp.filter_rate,
                "m3/m^2/day", 2)
    factors.append(("rate of filtration", inp.filter_rate / fil.rate))
    if fil.rate_washing is not None:
        sheet.step("Interpretation 319", "Rate with one filter washing", "r_1 = Q_r / ((N - 1) a)",
                   f"{flow.rate:.0f} / ({fil.number - 1} x {fil.area:.2f})", fil.rate_washing, "m3/m^2/day", 1)
    sheet.step("Input", "Sand: depth, effective size, uniformity coefficient", "d_s, ES, UC", "",
               f"{inp.sand_m:g} m, {inp.sand_es_mm:g} mm, {inp.sand_uc:g}", "")
    sheet.check("sand_depth", "Interpretation 319", "Depth of sand, not less than 0.6 m", "d_s", inp.sand_m, ">=", "0.6 m", SAND_LEAST, "m", 2,
                ratio=False)
    sheet.check("sand_size_low", "Interpretation 319", "Effective size of the sand, not less than 0.45 mm", "ES", inp.sand_es_mm, ">=",
                "0.45 mm", SAND_ES[0], "mm", 2, ratio=False)
    sheet.check("sand_size_high", "Interpretation 319", "Effective size of the sand, not more than 0.70 mm", "ES", inp.sand_es_mm, "<=",
                "0.70 mm", SAND_ES[1], "mm", 2, ratio=False)
    sheet.check("sand_uniformity", "Interpretation 319", "Uniformity coefficient of the sand, not more than 1.7", "UC", inp.sand_uc, "<=", "1.7",
                SAND_UC, "", 2, ratio=False)
    sheet.step("Interpretation 319", "Depth of a filter box: gravel, sand, water over it, free board", "H_f = d_g + d_s + d_w + f",
               f"{inp.gravel_m:g} + {inp.sand_m:g} + {inp.water_over_sand_m:g} + {inp.filter_freeboard_m:g}", fil.depth, "m", 2)

    # Underdrains
    ud = design_underdrain(inp, fil)
    sheet.section("Underdrains")
    sheet.step("Input", "Laterals apart, along the manifold", "s_l", "", inp.lateral_spacing_m, "m", 2)
    sheet.step("Interpretation 320", "Laterals in a filter, either side of the manifold along its length", "n_l = 2 floor(L / s_l)",
               f"2 x floor({fil.length:g} / {inp.lateral_spacing_m:g})", f"{ud.laterals}", "")
    sheet.step("Interpretation 320", "Length of a lateral, from the filter's middle to its side", "l = B / 2", f"{fil.width:g} / 2", ud.length,
               "m", 2)
    hole_mm2 = ud.hole * 1e6
    sheet.step("Input", "Perforations: diameter, and their least area", "d_o, p", "",
               f"{inp.perforation_mm:g} mm, {inp.perforation_pct:g} per cent of the bed", "")
    sheet.step("Interpretation 320", "Area of a perforation", "a_o = pi d_o^2 / 4", f"pi x {inp.perforation_mm:g}^2 / 4", hole_mm2, "mm^2", 1)
    sheet.step("Interpretation 320", "Perforations in a lateral", "m = ceil(10^4 p a / (n_l a_o))",
               f"ceil(10^4 x {inp.perforation_pct:g} x {fil.area:.2f} / ({ud.laterals} x {hole_mm2:.1f}))", f"{ud.holes}", "")
    sheet.step("Interpretation 320", "Perforations' area, a share of the bed", "p_a = 10^-4 m n_l a_o / a",
               f"10^-4 x {ud.holes} x {ud.laterals} x {hole_mm2:.1f} / {fil.area:.2f}", ud.share, "%", 3)
    sheet.check("perforations_low", "Interpretation 320", "Perforations' area, not less than 0.2 per cent of the bed", "p_a", ud.share, ">=",
                "0.2 %", PERFORATIONS[0], "%", 3, ratio=False)
    sheet.check("perforations_high", "Interpretation 320", "Perforations' area, not more than 0.5 per cent of the bed", "p_a", ud.share, "<=",
                "0.5 %", PERFORATIONS[1], "%", 3, ratio=False)
    made = " (made to order)"
    sheet.step("Interpretation 320", "Bore of a lateral needed, for twice its perforations' area", "d_r = d_o sqrt(2 m)",
               f"{inp.perforation_mm:g} x sqrt(2 x {ud.holes})", ud.lateral_need * 1000, "mm", 1)
    sheet.step("Interpretation 320", "Bore of a lateral adopted, the next made" + (made if ud.lateral_order else ""), "d_l", "",
               ud.lateral * 1000, "mm", 0)
    a_l = math.pi * ud.lateral ** 2 / 4.0
    sheet.check("lateral_area", "Interpretation 320", "Area of a lateral, not less than twice its perforations'", "pi d_l^2 / 4", a_l, ">=",
                "2 m a_o", LATERAL_RATIO * ud.holes * ud.hole, "m^2", 4)
    sheet.check("lateral_length", "Interpretation 320", "Length of a lateral, not more than 60 times its bore", "l / d_l", ud.length / ud.lateral,
                "<=", "60", LATERAL_LENGTH, "", 1)
    sheet.step("Interpretation 320", "Bore of the manifold needed, for 1.5 times the laterals' area", "D_r = d_l sqrt(1.5 n_l)",
               f"{ud.lateral * 1000:g} x sqrt(1.5 x {ud.laterals})", ud.manifold_need * 1000, "mm", 0)
    sheet.step("Interpretation 320", "Bore of the manifold adopted, the next made" + (made if ud.manifold_order else ""), "D_m", "",
               ud.manifold * 1000, "mm", 0)
    sheet.check("manifold_area", "Interpretation 320", "Area of the manifold, not less than 1.5 times the laterals'", "pi D_m^2 / 4",
                math.pi * ud.manifold ** 2 / 4.0, ">=", "1.5 n_l pi d_l^2 / 4", MANIFOLD_RATIO * ud.laterals * a_l, "m^2", 3)

    # Backwash
    bw = design_backwash(inp, flow, fil)
    sheet.section("Backwash")
    sheet.step("Input", "Rate of washing, and how long it lasts", "r_w, t_w", "", f"{inp.wash_rate:g} m/min for {inp.wash_min:g} min", "")
    sheet.step("Interpretation 321", "Flow to wash a filter", "Q_w = a r_w / 60", f"{fil.area:.2f} x {inp.wash_rate:g} / 60", bw.flow, "m3/s", 3)
    sheet.step("Interpretation 321", "Water for a wash", "V_w = a r_w t_w", f"{fil.area:.2f} x {inp.wash_rate:g} x {inp.wash_min:g}", bw.volume,
               "m3", 1)
    sheet.step("Input", "Filter run, hours of filtering between washes", "t_r", "", inp.filter_run_h, "h", 0)
    sheet.step("Interpretation 321", "Washes in a day, all the filters", "n_w = N h / t_r", f"{fil.number} x {inp.hours:g} / {inp.filter_run_h:g}",
               bw.washes, "", 2)
    sheet.step("Interpretation 321", "Wash water in a day", "W = n_w V_w", f"{bw.washes:.2f} x {bw.volume:.1f}", bw.daily, "m3", 0)
    sheet.check("wash_water", "Interpretation 321", "Wash water within the water allowed for treatment, a share of the demand",
                "100 W / (10^3 k_d D_t)", bw.share, "<=", "w", inp.treatment_pct, "%", 2)
    sheet.step("Interpretation 321", "Wash water tank", "V_t = n V_w", f"{inp.wash_tank_washes:g} x {bw.volume:.1f}", bw.tank, "m3", 0)
    if inp.troughs is None:
        sheet.step("Interpretation 321", "Troughs in a filter, across its width, at most 2.0 m apart", "n_t = ceil(L / 2.0)",
                   f"ceil({fil.length:g} / 2.0)", f"{bw.troughs}", "")
    else:
        sheet.step("Input", "Troughs in a filter, across its width", "n_t", "", f"{bw.troughs}", "")
    sheet.check("trough_spacing", "Interpretation 321", "Troughs apart, not more than 2.0 m", "L / n_t", bw.spacing, "<=", "2.0 m",
                TROUGH_SPACING, "m", 2)
    sheet.step("Interpretation 321", "Flow to each trough", "q_t = Q_w / n_t", f"{bw.flow:.3f} / {bw.troughs}", bw.trough_flow, "m3/s", 4)
    sheet.step("Input", "Width of a trough", "b_t", "", inp.trough_width_m, "m", 2)
    sheet.step("Interpretation 321", "Water at a trough's upper end", "h_t = (q_t / (1.38 b_t))^(2/3)",
               f"({bw.trough_flow:.4f} / (1.38 x {inp.trough_width_m:g}))^(2/3)", bw.trough_water, "m", 3)
    sheet.step("Interpretation 321", "Depth of a trough, with 0.1 m of free board, to 0.05 m above", "d_t = h_t + 0.1", "", bw.trough_depth, "m", 2)

    # Disinfection
    dis = design_disinfection(inp, flow)
    sheet.section("Disinfection")
    sheet.step("Input", "Chlorine demand, and the residual leaving the plant", "c_d, c_r", "",
               f"{inp.cl_demand_mgl:g} and {inp.cl_residual_mgl:g} mg/L", "")
    sheet.check("residual", "Interpretation 322", "Residual, not less than 0.2 mg/L", "c_r", inp.cl_residual_mgl, ">=", "0.2 mg/L",
                RESIDUAL_LEAST, "mg/L", 2, ratio=False)
    sheet.step("Interpretation 322", "Dose", "c = c_d + c_r", f"{inp.cl_demand_mgl:g} + {inp.cl_residual_mgl:g}", dis.dose, "mg/L", 2)
    sheet.step("Interpretation 322", "Chlorine for the day", "C = Q_d c / 10^3", f"{_n(flow.daily, 0)} x {dis.dose:g} / 10^3", dis.daily, "kg", 1)
    sheet.step("Input", "Dose, greatest", "c_m", "", inp.cl_max_mgl, "mg/L", 2)
    sheet.step("Interpretation 322", "Chlorine in an hour at the greatest dose", "C_m = Q_h c_m / 10^3", f"{flow.qh:.1f} x {inp.cl_max_mgl:g} / 10^3",
               dis.peak, "kg/h", 2)
    sheet.step("Input", "Chlorinators: working, standby, and the capacity of each", "n_w, n_s, c_1", "",
               f"{inp.chlorinators} working and {inp.chlorinators_standby} standby of {inp.chlorinator_kgh:g} kg/h", "")
    sheet.check("chlorinators", "Interpretation 322", "Chlorinators working, for the greatest dose", "C_m", dis.peak, "<=", "n_w c_1",
                dis.capacity, "kg/h", 2)
    factors.append(("chlorinators' capacity", dis.capacity / dis.peak))
    sheet.check("chlorinator_standby", "Interpretation 322", "A chlorinator standby, at least", "n_s", inp.chlorinators_standby, ">=", "1",
                STANDBY_LEAST, "", 0, ratio=False)
    sheet.step("Input", "Chlorine stored", "d_c", "", inp.cl_store_days, "days", 0)
    sheet.step("Interpretation 322", "Chlorine in the store", "S_c = C d_c", f"{dis.daily:.1f} x {inp.cl_store_days:g}", dis.store, "kg", 0)
    sheet.step("Interpretation 322", f"Containers of {inp.cl_container_kg:g} kg", "n = ceil(S_c / m_c)",
               f"ceil({dis.store:.0f} / {inp.cl_container_kg:g})", f"{dis.containers}", "")
    sheet.step("Input", "Contact time, in the clear water sump", "t_k", "", inp.contact_min, "min", 0)
    sheet.check("contact", "Interpretation 322", "Contact time, not less than 30 minutes", "t_k", inp.contact_min, ">=", "30 min",
                CONTACT_LEAST, "min", 0, ratio=False)
    sheet.step("Interpretation 322", "Water held for the contact", "V_k = 60 Q t_k", f"60 x {flow.q:.4f} x {inp.contact_min:g}", dis.contact,
               "m3", 0)

    # Capacity: the demand at which the first check bound by the flow is reached (interpretation 323)
    governing, factor = min(factors, key=lambda f: f[1])
    capacity = factor * flow.demand
    sheet.section("Capacity")
    for name, f in factors:
        sheet.step("Interpretation 323", f"Flow allowed by the {name}, over the design flow", "F_i = Q_i / Q", "", f, "", 3)
    sheet.step("Interpretation 323", f"Capacity, the least multiple: the {governing}", "F", "", factor, "", 3)
    sheet.step("Interpretation 323", "Average day's demand the plant can treat", "D_c = F D_t", f"{factor:.3f} x {_n(flow.demand, 3)}", capacity,
               "MLD", 3)
    year = _reaches(stages, capacity) if len(stages) > 1 else None
    last = stages[-1]
    extension = max(0.0, last.demand_mld - capacity) if last.year > t else None
    if len(stages) > 1:
        sheet.step("Interpretation 323", "Year the demand reaches it, straight between the stages", "", "",
                   f"{year:.1f}" if year is not None else f"not by {last.year}", "")
    if extension is not None:
        sheet.step("Interpretation 323", f"Extension for the demand of {last.year}", "D_e = D_N - D_c",
                   f"{_n(last.demand_mld, 3)} - {_n(capacity, 3)}" if extension > 0 else "", extension if extension > 0 else "none",
                   "MLD" if extension > 0 else "", 3)

    # Notes
    sheet.flag("info", "The doses are illustrative: jar tests on the raw water through the seasons settle the alum's, and tests on the "
                       "filtered water the chlorine's, before the plant is adopted (interpretations 315, 322).")
    if len(stages) == 1:
        sheet.flag("info", "With one stage, the design period is not checked against Table 2.1: enter the first stage's demand too.")
    if ud.lateral_order or ud.manifold_order:
        sheet.flag("info", "A bore of the underdrains is larger than the largest listed, 3000 mm: a channel or a pipe made to order "
                           "(interpretation 320).")
    if mix.motor is None or floc.motor is None:
        sheet.flag("info", "A motor is larger than the largest standard rating, 1000 kW: made to order (interpretation 313).")

    charts = []
    if len(stages) > 1:
        charts.append({
            "id": "capacity", "title": f"Demand and the plant's capacity, {inp.mark}",
            "x": {"label": "Year", "unit": "", "from_zero": False, "year": True}, "y": {"label": "Demand", "unit": "MLD"},
            "series": [
                {"name": "Average daily demand", "kind": "line", "ink": "strong", "points": [[s.year, s.demand_mld] for s in stages]},
                {"name": "Capacity of the plant", "kind": "line", "slot": 1, "dashed": True,
                 "points": [[stages[0].year, round(capacity, 3)], [stages[-1].year, round(capacity, 3)]]},
                {"name": "Design year", "kind": "point", "slot": 2, "points": [[t, round(flow.demand, 3)]]},
            ],
            "note": (f"The plant treats {capacity:.2f} MLD of the average day's demand in {inp.hours:g} hours, its capacity set by the "
                     f"{governing}" + (f"; the demand reaches it in {year:.0f}" if year is not None else
                                               f"; the demand does not reach it by {last.year}")
                     + (f", and the demand of {last.year} needs {extension:.2f} MLD more" if extension else "")
                     + ". The calculation gives every figure (interpretation 323)."),
        })

    checks = sheet.checks()
    ok = sheet.all_ok()
    key_results: list[dict[str, Any]] = [
        {"label": "Design flow", "sym": "Q", "value": round(flow.q * 1000, 1), "unit": "L/s", "dp": 1},
        *([{"label": "Cascade aerator", "sym": "D_a", "value": round(aer.diameter, 2), "unit": "m", "dp": 1}] if aer else []),
        {"label": "Flash mixer", "sym": "", "value": f"{inp.mixers} of {mix.side:.1f} x {mix.side:.1f} x {mix.depth:.1f} m", "unit": "", "dp": 0},
        {"label": "Clariflocculators", "sym": "D", "value": f"{inp.clariflocculators} of {clar.diameter:.1f} m", "unit": "", "dp": 0},
        {"label": "Filters", "sym": "N", "value": f"{fil.number} of {fil.length:.1f} x {fil.width:.1f} m", "unit": "", "dp": 0},
        {"label": "Chlorine", "sym": "C", "value": round(dis.daily, 1), "unit": "kg/day", "dp": 1},
        {"label": "Capacity", "sym": "D_c", "value": round(capacity, 2), "unit": "MLD", "dp": 2},
    ]
    r9 = 9
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c_ in checks if c_.ok), "checks_total": len(checks), "max_utilisation": None,
        "key_results": key_results,
        "data": {
            "design_year": t, "demand_mld": round(flow.demand, 9), "daily_m3": round(flow.daily, r9), "flow": round(flow.q, 9),
            "flow_m3h": round(flow.qh, r9), "rate_m3d": round(flow.rate, r9), "viscosity": round(mu, 12),
            "aerator": None if aer is None else {"need": round(aer.need, r9), "diameter": aer.diameter, "area": round(aer.area, r9),
                                                  "fall": round(aer.fall, 9)},
            "alum": {"daily": round(coag.daily, r9), "peak_daily": round(coag.peak_daily, r9), "store": round(coag.store, 9),
                     "batch": round(coag.batch, r9), "tank": round(coag.tank, 9), "doser": round(coag.doser, r9)},
            "mixer": {"side": mix.side, "depth": mix.depth, "volume": round(mix.volume, 9), "detention": round(mix.detention, 9),
                      "power": round(mix.power, r9), "motor_need": round(mix.motor_need, 9), "motor": mix.motor},
            "flocculator": {"diameter": floc.diameter, "volume": round(floc.volume, 9), "detention": round(floc.detention, 9),
                            "gt": round(floc.gt, r9), "power": round(floc.power, r9), "motor_need": round(floc.motor_need, 9),
                            "motor": floc.motor, "paddles": round(floc.paddles, 9), "share": round(floc.share, 9)},
            "clarifier": {"inner": round(clar.inner, 9), "diameter": clar.diameter, "area": round(clar.area, r9), "sor": round(clar.sor, 9),
                          "detention": round(clar.detention, 9), "weir": round(clar.weir, 9)},
            "filters": {"number": fil.number, "suggested": round(fil.suggested, 9), "length": fil.length, "width": fil.width,
                        "area": round(fil.area, 9), "rate": round(fil.rate, 9),
                        "rate_washing": None if fil.rate_washing is None else round(fil.rate_washing, 9), "depth": round(fil.depth, 9)},
            "underdrain": {"laterals": ud.laterals, "holes": ud.holes, "share": round(ud.share, 9), "lateral": ud.lateral,
                           "manifold": ud.manifold},
            "backwash": {"flow": round(bw.flow, 9), "volume": round(bw.volume, r9), "washes": round(bw.washes, 9), "daily": round(bw.daily, r9),
                         "share": round(bw.share, 9), "tank": round(bw.tank, r9), "troughs": bw.troughs, "spacing": round(bw.spacing, 9),
                         "trough_water": round(bw.trough_water, 9), "trough_depth": bw.trough_depth},
            "chlorine": {"dose": round(dis.dose, 9), "daily": round(dis.daily, r9), "peak": round(dis.peak, 9), "store": round(dis.store, r9),
                         "containers": dis.containers, "contact": round(dis.contact, r9)},
            "capacity": {"factor": round(factor, 9), "governing": governing, "demand": round(capacity, 9),
                         "year": None if year is None else round(year, 6), "extension": None if extension is None else round(extension, 9)},
        },
        "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": charts,
    }
