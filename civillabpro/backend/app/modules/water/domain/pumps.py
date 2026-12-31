"""Pump selection for a water supply scheme: the pumps that lift the design flow from a sump or an intake well into a rising main,
their operating points against the system's curve, alone and together, the suction they need, their motors and their energy, to the
CPHEEO Manual on Water Supply and Treatment.

* the design flow: the day's demand of the design year with any water used in treatment, pumped in the hours entered; Table 2.1
  designs pumps and their motors for 15 years (interpretation 286);
* the system's curve: the static head from the water in the sump or well to the delivery, at its lowest and highest levels, plus the
  rising main's friction and minor losses at the station's flow (interpretation 287);
* the pump's curve: the points its maker publishes, straight between them, not carried beyond them; the best efficiency point
  (interpretation 288);
* pumps alike in parallel, each with the losses of its own suction and delivery pipework, worked with all the working pumps and with
  fewer down to one, or in series with their heads added; the operating point where their head meets the system's (interpretation
  289), checked against the design flow, the curve published and the preferred region about the best efficiency flow (interpretation
  290);
* the net positive suction head available at every operating point, from the atmosphere's head at the site, the vapour head of the
  water at its temperature, the water's height over the pump and the suction's losses, against that required with a margin
  (interpretation 291);
* the motor for the greatest shaft power at any operating point with a margin, the next of the ratings commonly made (interpretation
  292); the standby pumps (interpretation 293); the velocities in a pump's pipework (interpretation 294); and the energy for a
  megalitre and for the year (interpretation 295).

The manual's clause numbers for pumping are not confirmed: its values are cited to the manual as a whole (D53).

Worked example (the defaults): Sahyadri Nagar's clear water pumps, lifting from the sump (lowest water level 557.5 m, full supply
level 561.0 m) through the 4.2 km DN 600 rising main (C 140) to the master balancing reservoir (610.0 m). Table 2.1 gives the pumps 15
years from 2028: the water demand's 24.803 MLD in 2043 pumped in 20 hours, 344.5 L/s. Two pumps work in parallel with one standby, on
an illustrative curve of 175 L/s at 63.0 m and 84 per cent at its best. With the sump at its lowest they deliver 355.0 L/s at 62.60 m,
83.8 per cent efficient; one pump alone runs out to 225.7 L/s with the sump full, needing 157.9 kW at its shaft: a 200 kW motor. The
suction is flooded, the pumps 1.0 m below the lowest water level: NPSH available exceeds that required by at least 4.59 m. The energy
is 214 kWh a megalitre. tests/handcheck/check_pumps.py reproduces the results independently.

Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engineering import cpheeo, hydraulics, pumping
from app.engineering.trace import CalcSheet

ELEMENT_TYPE = "pump_selection"
ENGINE_VERSION = "1.0.0"
REF = cpheeo.CODE
CODE_BASIS = (REF,)

ARRANGEMENT_LABELS = {"parallel": "In parallel", "series": "In series"}
FORMULA_LABELS = {"hazen_williams": "Hazen-Williams", "darcy_weisbach": "Darcy-Weisbach (Colebrook-White)"}
LEVELS = ("lowest", "highest")

# Where the figures can be taken from (D94, D97): the demand's stages fill the table; a saved main fills its fields, a saved sump
# (a service reservoir) or intake well the levels, the text field recording which design and revision.
IMPORT_STAGES = {"element_type": "water_demand", "title": "Water demand", "columns": {"year": "years", "demand_mld": "average_mld"},
                 "note": "demand_source"}
IMPORT_MAIN = {"element_type": "transmission_main", "title": "Transmission main",
               "fields": {"hours": "hours", "max_day_factor": "max_day_factor", "main_length_m": "length", "bore_mm": "bore_mm",
                          "formula": "formula", "c_value": "c", "roughness_mm": "roughness_mm", "main_minor_pct": "minor_pct",
                          "delivery_level_m": "delivery_level", "residual_m": "residual"}}
IMPORT_LEVELS = [
    {"element_type": "service_reservoir", "title": "Service reservoir", "fields": {"low_level_m": "lwl", "high_level_m": "fsl"}},
    {"element_type": "intake_well", "title": "Intake well", "fields": {"low_level_m": "lwl", "high_level_m": "hfl"}},
]

Arrangement = Literal["parallel", "series"]
Formula = Literal["hazen_williams", "darcy_weisbach"]


def _f(default: Any, title: str, group: str, unit: str = "", labels: dict[str, str] | None = None, year: bool = False,
       show_if: dict[str, Any] | None = None, blank: str | None = None, import_from: dict[str, Any] | list[dict[str, Any]] | None = None,
       **kw: Any) -> Any:
    """A field with the property grid's metadata."""
    extra: dict[str, Any] = {"group": group, "unit": unit}
    for key, value in (("labels", labels), ("show_if", show_if), ("blank", blank), ("import_from", import_from)):
        if value:
            extra[key] = value
    if year:
        extra["year"] = True
    return Field(default, title=title, json_schema_extra=extra, **kw)


_HW, _DW = {"formula": "hazen_williams"}, {"formula": "darcy_weisbach"}


class StageRow(BaseModel):
    """The day's demand in one year."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    year: int = _f(2043, "Year", "Flow", year=True, ge=1900, le=2200)
    demand_mld: float = _f(10.0, "Demand", "Flow", "MLD", gt=0, le=20_000)


class CurveRow(BaseModel):
    """A point of the pump's curve as its maker publishes it, at the rated speed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    flow_lps: float = _f(0.0, "Flow", "Pumps", "L/s", ge=0, le=100_000)
    head_m: float = _f(50.0, "Head", "Pumps", "m", gt=0, le=2000)
    efficiency_pct: float = _f(0.0, "Efficiency", "Pumps", "%", ge=0, le=100)
    npshr_m: float = _f(3.0, "NPSH required", "Pumps", "m", ge=0, le=100)


_STAGES = ((2028, 20.018), (2043, 24.803), (2058, 30.423))
# An illustrative curve, not a maker's: a horizontal split-casing pump of 175 L/s at 63 m, 84 per cent at its best
_CURVE = ((0, 76.0, 0.0, 2.0), (50, 74.9, 41.1, 2.2), (100, 71.8, 68.6, 2.8), (150, 66.4, 82.3, 3.7), (175, 63.0, 84.0, 4.3),
          (200, 59.0, 82.0, 5.1), (225, 54.5, 76.5, 6.2), (250, 49.5, 67.0, 7.6))


class PumpInput(BaseModel):
    """Everything the pump selection reads. Levels and heads in metres, the demand in MLD, a pump's flow in litres a second, pipe
    bores in millimetres."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("Sahyadri Nagar clear water pumps", "Pumping station", "Station", min_length=1, max_length=40)
    stages: list[StageRow] = _f([StageRow(year=y, demand_mld=q) for y, q in _STAGES], "Demand", "Flow", min_length=1, max_length=6,
                                import_from=IMPORT_STAGES, description="The day's demand at each stage, in order of the years")
    demand_source: str = _f("Water demand Sahyadri Nagar", "Source of the demand", "Flow", max_length=120,
                            description="The water demand the figures are from, recorded on the sheet; filled when they are taken from one")
    design_year: int = _f(2043, "Design year", "Flow", year=True, ge=1900, le=2200,
                          description="The year the pumps are for, within the stages: Table 2.1 gives pumps and their motors 15 years from the first")
    max_day_factor: float = _f(1.0, "Maximum day factor", "Flow", ge=1, le=3, description="1.0 for the average day")
    treatment_pct: float = _f(0.0, "Water used in treatment", "Flow", "%", ge=0, le=20,
                              description="Of the demand, lifted as well where raw water is pumped to the treatment plant; nil for clear water")
    hours: float = _f(20.0, "Hours of pumping", "Flow", "h/day", ge=1, le=24)
    main_source: str = _f("Transmission main Sahyadri Nagar rising main", "Source of the main", "Rising main", max_length=120,
                          import_from=IMPORT_MAIN,
                          description="The transmission main the pipe and the delivery are from, recorded on the sheet; filled when taken from one")
    main_length_m: float = _f(4200.0, "Length of the main", "Rising main", "m", ge=1, le=500_000)
    bore_mm: float = _f(600.0, "Bore of the main", "Rising main", "mm", ge=40, le=4200, description="The internal diameter the water flows in")
    formula: Formula = _f("hazen_williams", "Friction loss by", "Rising main", labels=FORMULA_LABELS,
                          description="For the main and the pumps' own pipework")
    c_value: float | None = _f(140.0, "Hazen-Williams C", "Rising main", show_if=_HW, ge=40, le=160)
    roughness_mm: float | None = _f(0.1, "Roughness k", "Rising main", "mm", show_if=_DW, ge=0, le=10)
    main_minor_pct: float = _f(10.0, "Minor losses of the main", "Rising main", "%", ge=0, le=50,
                               description="Of its friction loss: its bends and valves, and the exit at the delivery")
    delivery_level_m: float = _f(610.0, "Water level at the delivery", "Rising main", "m", ge=-500, le=9000,
                                 description="Where the main discharges: a reservoir's inlet above its full supply level")
    residual_m: float = _f(0.0, "Residual head at the delivery", "Rising main", "m", ge=0, le=100)
    levels_source: str = _f("Clear water sump Sahyadri Nagar", "Source of the levels", "Suction", max_length=120,
                            import_from=IMPORT_LEVELS,
                            description="The sump or intake well the levels are from, recorded on the sheet; filled when taken from one")
    low_level_m: float = _f(557.5, "Lowest water level", "Suction", "m", ge=-500, le=9000,
                            description="In the sump or well the pumps draw from")
    high_level_m: float = _f(561.0, "Highest water level", "Suction", "m", ge=-500, le=9000,
                             description="The sump's full supply level, or the river's highest flood level at an intake")
    pump_level_m: float = _f(556.5, "Pump's centreline", "Suction", "m", ge=-500, le=9000,
                             description="The eye of its impeller: below the lowest water level for a flooded suction, above it for a suction lift")
    elevation_m: float | None = _f(None, "Elevation of the site", "Suction", "m", blank="the pump's level", ge=-500, le=6000,
                                   description="Above the mean sea level, for the atmosphere's head; blank: the pump's level, the levels being reduced levels")
    temperature_c: float = _f(30.0, "Water temperature", "Suction", "°C", ge=0, le=50,
                              description="The warmest expected, for the water's vapour pressure")
    curve_source: str = _f("Illustrative: replace with the tested curve of the pump offered", "Source of the curve", "Pumps",
                           max_length=120, description="The maker, model and impeller the curve is for, recorded on the sheet")
    curve: list[CurveRow] = _f([CurveRow(flow_lps=q, head_m=h, efficiency_pct=e, npshr_m=r) for q, h, e, r in _CURVE], "Curve of a pump",
                               "Pumps", min_length=3, max_length=20,
                               description="At its rated speed, from shut-off, the flow rising and the head falling: as its maker publishes it")
    arrangement: Arrangement = _f("parallel", "Pumps working", "Pumps", labels=ARRANGEMENT_LABELS)
    working: int = _f(2, "Working pumps", "Pumps", ge=1, le=8)
    standby: int = _f(1, "Standby pumps", "Pumps", ge=0, le=8, description="Alike, as large as a working pump")
    suction_length_m: float = _f(5.0, "Suction pipe, length", "Pipework of a pump", "m", ge=0, le=500)
    suction_mm: float = _f(450.0, "Suction pipe, bore", "Pipework of a pump", "mm", ge=25, le=3000)
    suction_k: float = _f(1.0, "Suction fittings, sum of K", "Pipework of a pump", ge=0, le=50,
                          description="The entry, bends, valve and reducer, each a number of velocity heads; illustrative in the worked example")
    delivery_length_m: float = _f(10.0, "Delivery pipe, length", "Pipework of a pump", "m", ge=0, le=500,
                                  description="From the pump to the header joining the main")
    delivery_mm: float = _f(350.0, "Delivery pipe, bore", "Pipework of a pump", "mm", ge=25, le=3000)
    delivery_k: float = _f(4.0, "Delivery fittings, sum of K", "Pipework of a pump", ge=0, le=50,
                           description="The reducer, non-return and sluice valves, bends and the tee to the header; illustrative")
    motor_efficiency_pct: float = _f(94.0, "Motor's efficiency", "Motor", "%", ge=50, le=99)
    motor_margin_pct: float = _f(10.0, "Motor's margin", "Motor", "%", ge=0, le=50,
                                 description="Over the greatest power at a pump's shaft at any operating point")
    motor_kw: float | None = _f(None, "Motor's rating", "Motor", "kW", blank="the next made", gt=0, le=10_000,
                                description="Blank: the least of the ratings commonly made that covers the power with the margin")
    npsh_margin_m: float = _f(1.0, "NPSH margin", "Limits", "m", ge=0, le=10,
                              description="NPSH available over required, the least; 1.0 m as commonly taken")
    region_low_pct: float = _f(70.0, "Preferred region, from", "Limits", "%", ge=10, le=100,
                               description="Of the best efficiency flow; 70 to 120 per cent as commonly taken")
    region_high_pct: float = _f(120.0, "Preferred region, to", "Limits", "%", ge=100, le=200)
    suction_v_max: float = _f(1.5, "Velocity in the suction, the most", "Limits", "m/s", ge=0.3, le=5)
    delivery_v_max: float = _f(3.0, "Velocity in the delivery, the most", "Limits", "m/s", ge=0.5, le=6)
    standby_pct: float = _f(50.0, "Standby, the least share", "Limits", "%", ge=0, le=200,
                            description="Of the working pumps, rounded up, and one at least")
    energy_rate: float = _f(7.5, "Energy rate", "Energy", "₹/kWh", ge=0, le=100, description="Illustrative in the worked example")

    @model_validator(mode="after")
    def _consistent(self) -> PumpInput:
        years = [r.year for r in self.stages]
        if any(b <= a for a, b in zip(years, years[1:], strict=False)):
            raise ValueError("Enter the demand in order of the years, one for each year.")
        if not years[0] <= self.design_year <= years[-1]:
            raise ValueError(f"The design year must lie within the stages, {years[0]} to {years[-1]}: take or enter stages that span it.")
        pts = self.curve
        if pts[0].flow_lps != 0:
            raise ValueError("Start the pump's curve at shut-off, a flow of nothing.")
        if any(b.flow_lps <= a.flow_lps for a, b in zip(pts, pts[1:], strict=False)):
            raise ValueError("Enter the pump's curve in order of the flow, each flow once.")
        if any(b.head_m >= a.head_m for a, b in zip(pts, pts[1:], strict=False)):
            raise ValueError("The pump's head must fall as the flow rises: a curve that droops towards shut-off is not taken "
                             "(interpretation 288).")
        if any(p.efficiency_pct <= 0 for p in pts[1:]):
            raise ValueError("Enter the pump's efficiency at every point of its curve but shut-off.")
        if self.formula == "hazen_williams" and self.c_value is None:
            raise ValueError("Enter the Hazen-Williams C of the main.")
        if self.formula == "darcy_weisbach" and self.roughness_mm is None:
            raise ValueError("Enter the roughness of the main for Darcy-Weisbach.")
        if self.high_level_m < self.low_level_m:
            raise ValueError("The highest water level cannot be below the lowest.")
        if self.arrangement == "series" and self.working < 2:
            raise ValueError("Pumps in series are two or more: enter the working pumps of the set.")
        return self


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def _between(stages: list[StageRow], t: int) -> tuple[float, str]:
    """The demand in year t, straight between the stages either side, with the working."""
    for a, b in zip(stages, stages[1:], strict=False):
        if a.year < t < b.year:
            fa, fb = a.demand_mld, b.demand_mld
            return fa + (fb - fa) * (t - a.year) / (b.year - a.year), f"{fa:g} + ({fb:g} - {fa:g}) x ({t} - {a.year}) / ({b.year} - {a.year})"
    s = next(s for s in stages if s.year == t)
    return s.demand_mld, f"the stage of {t}"


def _pumps(k: int) -> str:
    return f"{k} pump{'s' if k > 1 else ''}"


def _dp(kw: float) -> int:
    """Decimals to show a motor's rating to: 0.37, 18.5, 200."""
    return 2 if kw < 1 else 0 if float(kw).is_integer() else 1


def design_pump_selection(inp: PumpInput) -> dict[str, Any]:
    sheet = CalcSheet()
    stages = inp.stages
    t = inp.design_year
    parallel = inp.arrangement == "parallel"
    n = inp.working
    hw = inp.formula == "hazen_williams"
    c = inp.c_value or 0.0
    k_mm = inp.roughness_mm or 0.0
    g2 = 2.0 * hydraulics.G

    # Flow
    sheet.section("Flow")
    sheet.step("Interpretation 286", "Source of the demand", "", "", inp.demand_source.strip() or "Entered", "")
    for s in stages:
        sheet.step("Input", f"Demand in {s.year}", "D", "", s.demand_mld, "MLD", 3)
    sheet.step("Input", "Design year", "t", "", f"{t}", "")
    if len(stages) > 1:
        component, period = cpheeo.DESIGN_PERIODS["pumps"]
        sheet.step(f"{REF}, Table 2.1", "Component designed for", "", "", f"{component}", "")
        sheet.check("design_period", f"{REF}, Table 2.1", f"Design period from the first stage, {stages[0].year}, not less than Table 2.1's",
                    "t - t_0", t - stages[0].year, ">=", "Table 2.1", period, "years", 0, ratio=False)
    mld, how = _between(stages, t)
    w = inp.treatment_pct / 100.0
    volume = mld * inp.max_day_factor * (1 + w) * 1000.0  # m3 a day
    q_d = volume / (3600.0 * inp.hours)  # m3/s
    sheet.step("Interpretation 286", f"Demand in {t}", "D_t", how, mld, "MLD", 3)
    sheet.step("Input", "Maximum day factor", "k_d", "", inp.max_day_factor, "", 2)
    if w > 0:
        sheet.step("Input", "Water used in treatment, a share of the demand", "w", "", inp.treatment_pct, "%", 1)
    sheet.step("Interpretation 286", "Water pumped in the day", "V = k_d D_t (1 + w) 10^3",
               f"{inp.max_day_factor:g} x {_n(mld, 3)} x (1 + {w:g}) x 10^3", volume, "m3", 0)
    sheet.step("Input", "Hours of pumping", "h", "", inp.hours, "h/day", 1)
    sheet.step("Interpretation 286", "Design flow of the station", "Q_d = V / (3600 h)", f"{_n(volume, 0)} / (3600 x {inp.hours:g})",
               q_d * 1000, "L/s", 1)
    if parallel and n > 1:
        sheet.step("Interpretation 289", "Design flow of a pump, the working pumps in parallel", "q_d = Q_d / n",
                   f"{_n(q_d * 1000, 1)} / {n}", q_d * 1000 / n, "L/s", 1)

    # The pipes: the main's loss at the station's flow, and a pump's own pipework's at its flow
    def slope(q: float, d: float) -> float:
        if q <= 0:
            return 0.0
        v = q / hydraulics.area(d)
        if hw:
            return hydraulics.hazen_williams_slope(v, d, c)
        return hydraulics.darcy_slope(v, d, hydraulics.colebrook(hydraulics.reynolds(v, d), k_mm / 1000.0 / d))

    d_main, length, minor = inp.bore_mm / 1000.0, inp.main_length_m, inp.main_minor_pct / 100.0
    d_s, d_dl = inp.suction_mm / 1000.0, inp.delivery_mm / 1000.0

    def main_loss(q: float) -> float:
        return (1 + minor) * slope(q, d_main) * length

    def suction_loss(q: float) -> float:
        v = q / hydraulics.area(d_s)
        return slope(q, d_s) * inp.suction_length_m + inp.suction_k * v * v / g2

    def delivery_loss(q: float) -> float:
        v = q / hydraulics.area(d_dl)
        return slope(q, d_dl) * inp.delivery_length_m + inp.delivery_k * v * v / g2

    def pipework_loss(q: float) -> float:
        return suction_loss(q) + delivery_loss(q)

    # Rising main and levels
    sheet.section("Rising main and levels")
    sheet.step("Interpretation 287", "Source of the main", "", "", inp.main_source.strip() or "Entered", "")
    sheet.step("Input", "Length of the main", "L", "", length, "m", 0)
    sheet.step("Input", "Bore of the main", "D", "", inp.bore_mm, "mm", 0)
    if hw:
        sheet.step("Input", "Friction loss by Hazen-Williams, its C", "C", "", c, "", 0)
    else:
        sheet.step("Input", "Friction loss by Darcy-Weisbach, its roughness", "k", "", k_mm, "mm", 3)
    sheet.step("Input", "Minor losses of the main, a share of its friction", "m", "", inp.main_minor_pct, "%", 1)
    z_top = inp.delivery_level_m + inp.residual_m
    sheet.step("Input", "Water level at the delivery", "z_d", "", inp.delivery_level_m, "m", 2)
    if inp.residual_m > 0:
        sheet.step("Input", "Residual head at the delivery", "h_r", "", inp.residual_m, "m", 2)
    sheet.step("Interpretation 287", "Source of the levels", "", "", inp.levels_source.strip() or "Entered", "")
    z_w = {"lowest": inp.low_level_m, "highest": inp.high_level_m}
    sheet.step("Input", "Lowest water level in the sump or well", "z_l", "", inp.low_level_m, "m", 2)
    sheet.step("Input", "Highest water level in the sump or well", "z_h", "", inp.high_level_m, "m", 2)
    static = {lv: z_top - z_w[lv] for lv in LEVELS}
    res = " + h_r" if inp.residual_m > 0 else ""
    res_n = f" + {_n(inp.residual_m)}" if inp.residual_m > 0 else ""
    sheet.step("Interpretation 287", "Static head, the water at its lowest", f"H_st = z_d{res} - z_l",
               f"{_n(inp.delivery_level_m)}{res_n} - {_n(inp.low_level_m)}", static["lowest"], "m", 2)
    sheet.step("Interpretation 287", "Static head, the water at its highest", f"H_st' = z_d{res} - z_h",
               f"{_n(inp.delivery_level_m)}{res_n} - {_n(inp.high_level_m)}", static["highest"], "m", 2)
    v_main = q_d / hydraulics.area(d_main)
    s_main = slope(q_d, d_main)
    sheet.step("Interpretation 287", "Velocity in the main at the design flow", "v = Q_d / (pi D^2 / 4)",
               f"{q_d:.4f} / (pi x {d_main:g}^2 / 4)", v_main, "m/s", 3)
    if hw:
        sheet.step("Interpretation 287", "Friction slope of the main, by Hazen-Williams", "V = 0.849 C R^0.63 S^0.54, R = D / 4",
                   f"S = ({_n(v_main, 3)} / (0.849 x {c:g} x {d_main / 4:g}^0.63))^(1 / 0.54)", s_main * 1000, "m/km", 3)
    else:
        f_main = hydraulics.colebrook(hydraulics.reynolds(v_main, d_main), k_mm / 1000.0 / d_main)
        sheet.step("Interpretation 287", "Friction factor of the main, by Colebrook-White", "1 / sqrt(f) = -2 log(k / 3.7 D + 2.51 / (Re sqrt(f)))",
                   f"Re = {hydraulics.reynolds(v_main, d_main):.0f}", f_main, "", 4)
        sheet.step("Interpretation 287", "Friction slope of the main, by Darcy-Weisbach", "S = f v^2 / (2 g D)",
                   f"{f_main:.4f} x {_n(v_main, 3)}^2 / (2 x 9.81 x {d_main:g})", s_main * 1000, "m/km", 3)
    h_m = main_loss(q_d)
    sheet.step("Interpretation 287", "Loss in the main at the design flow", "h_m = (1 + m) S L",
               f"(1 + {minor:g}) x {s_main:.6f} x {length:g}", h_m, "m", 2)
    sheet.step("Interpretation 287", "System's head at the design flow, the water at its lowest", "H_s = H_st + h_m",
               f"{_n(static['lowest'])} + {_n(h_m)}", static["lowest"] + h_m, "m", 2)

    # Pump
    sheet.section("Pump")
    sheet.step("Interpretation 288", "Curve of a pump", "", "", inp.curve_source.strip() or "Entered", "")
    sheet.table("Interpretation 288", "The curve published, at the rated speed",
                [("Flow", "L/s", 1), ("Head", "m", 2), ("Efficiency", "%", 1), ("NPSH required", "m", 2)],
                [[p.flow_lps, p.head_m, p.efficiency_pct, p.npshr_m] for p in inp.curve])
    qs = [p.flow_lps / 1000.0 for p in inp.curve]
    hs = [p.head_m for p in inp.curve]
    etas = [p.efficiency_pct / 100.0 for p in inp.curve]
    nps = [p.npshr_m for p in inp.curve]
    q_end = qs[-1]
    best = max(range(len(etas)), key=lambda i: (etas[i], -i))
    q_b, h_b, eta_b = qs[best], hs[best], etas[best]
    sheet.step("Interpretation 288", "Best efficiency point: its flow", "q_b", "the published point of the greatest efficiency",
               q_b * 1000, "L/s", 1)
    sheet.step("Interpretation 288", "Best efficiency point: its head", "H_b", "", h_b, "m", 2)
    sheet.step("Interpretation 288", "Best efficiency", "eta_b", "", eta_b * 100, "%", 1)
    sheet.step("Input", "Pumps working", "n", "", f"{n} {'in parallel' if parallel else 'in series'}" if n > 1 else "1", "")
    sheet.step("Input", "Standby pumps", "n_s", "", f"{inp.standby}", "")
    need_s = max(1, math.ceil(inp.standby_pct / 100.0 * n - 1e-9))
    sheet.check("standby", "Interpretation 293", f"Standby pumps not fewer than {inp.standby_pct:g} per cent of the working, and one at least",
                "n_s", inp.standby, ">=", "n_s,min", need_s, "", 0, ratio=False)
    m_heads = 1 if parallel else n
    h_shut = m_heads * hs[0]
    sheet.check("shut_off", "Interpretation 289", "Head at shut-off above the greatest static head", "H_0" if parallel else "n H_0",
                h_shut, ">=", "H_st", static["lowest"], "m", 2, ratio=False)

    # Pipework of a pump
    sheet.section("Pipework of a pump")
    q_pd = q_d / n if parallel else q_d
    v_s, v_dl = q_pd / hydraulics.area(d_s), q_pd / hydraulics.area(d_dl)
    sheet.step("Input", "Suction pipe: length, bore, sum of the fittings' K", "L_s, d_s, K_s", "",
               f"{inp.suction_length_m:g} m, {inp.suction_mm:g} mm, {inp.suction_k:g}", "")
    sheet.step("Input", "Delivery pipe: length, bore, sum of the fittings' K", "L_p, d_p, K_p", "",
               f"{inp.delivery_length_m:g} m, {inp.delivery_mm:g} mm, {inp.delivery_k:g}", "")
    sheet.step("Interpretation 289", "Velocity in the suction at the design flow of a pump", "v_s = q_d / (pi d_s^2 / 4)",
               f"{q_pd:.4f} / (pi x {d_s:g}^2 / 4)", v_s, "m/s", 3)
    sheet.step("Interpretation 289", "Loss in the suction", "h_s = S_s L_s + K_s v_s^2 / 2g",
               f"{slope(q_pd, d_s):.6f} x {inp.suction_length_m:g} + {inp.suction_k:g} x {_n(v_s, 3)}^2 / 19.62", suction_loss(q_pd), "m", 3)
    sheet.step("Interpretation 289", "Velocity in the delivery at the design flow of a pump", "v_p = q_d / (pi d_p^2 / 4)",
               f"{q_pd:.4f} / (pi x {d_dl:g}^2 / 4)", v_dl, "m/s", 3)
    sheet.step("Interpretation 289", "Loss in the delivery", "h_p = S_p L_p + K_p v_p^2 / 2g",
               f"{slope(q_pd, d_dl):.6f} x {inp.delivery_length_m:g} + {inp.delivery_k:g} x {_n(v_dl, 3)}^2 / 19.62",
               delivery_loss(q_pd), "m", 3)
    sheet.step("Interpretation 289", "Loss in a pump's pipework at its design flow", "h_b = h_s + h_p",
               f"{_n(suction_loss(q_pd), 3)} + {_n(delivery_loss(q_pd), 3)}", pipework_loss(q_pd), "m", 3)

    # Suction: the heads that do not change with the flow
    z_site = inp.pump_level_m if inp.elevation_m is None else inp.elevation_m
    h_atm = hydraulics.atmospheric_head(z_site)
    h_vap = hydraulics.vapour_head(inp.temperature_c)

    def npsh_available(q: float, lv: str) -> float:
        return h_atm - h_vap + (z_w[lv] - inp.pump_level_m) - suction_loss(q)

    # Operating points
    sheet.section("Operating points")
    if parallel:
        sheet.step("Interpretation 289", "Operating point of k pumps in parallel", "H_p(q) - h_b(q) = H_st + h_m(k q)", "", "", "")
        cases = [(k, lv) for k in range(n, 0, -1) for lv in LEVELS]
    else:
        sheet.step("Interpretation 289", f"Operating point of the {n} pumps in series", "n H_p(q) - h_b(q) = H_st + h_m(q)", "", "", "")
        cases = [(n, lv) for lv in LEVELS]
    points: list[dict[str, Any]] = []
    for k, lv in cases:
        share = k if parallel else 1

        def balance(q: float, share: int = share, lv: str = lv) -> float:
            return m_heads * pumping.along(qs, hs, q) - pipework_loss(q) - (static[lv] + main_loss(share * q))

        if balance(0.0) <= 0:
            q, on, flows = 0.0, True, False
        else:
            q, on = pumping.operating_flow(balance, q_end)
            flows = True
        head = pumping.along(qs, hs, q)
        eta = pumping.along(qs, etas, q) if on and flows else None
        npshr = pumping.along(qs, nps, q) if on and flows else None
        power = pumping.shaft_power(q, head, eta) if eta else None
        points.append({
            "running": k, "level": lv, "static": static[lv], "flow": share * q, "pump_flow": q, "head": head, "loss": pipework_loss(q),
            "main_loss": main_loss(share * q), "efficiency": eta, "power": power, "npsh_a": npsh_available(q, lv), "npsh_r": npshr,
            "on_curve": on, "flows": flows,
        })
    sheet.table("Interpretation 289", "The operating points",
                [("Pumps running", "", 0), ("Water", "", 0), ("Static head", "m", 2), ("Flow", "L/s", 1), ("Flow of a pump", "L/s", 1),
                 ("Head of a pump", "m", 2), ("Loss in its pipework", "m", 2), ("Efficiency", "%", 1), ("Shaft power", "kW", 1),
                 ("NPSH available", "m", 2), ("NPSH required", "m", 2)],
                [[p["running"], f"at its {p['level']}", p["static"], p["flow"] * 1000, p["pump_flow"] * 1000, p["head"], p["loss"],
                  None if p["efficiency"] is None else p["efficiency"] * 100, p["power"], p["npsh_a"], p["npsh_r"]] for p in points])

    def label(p: dict[str, Any]) -> str:
        return f"{_pumps(p['running'])}{'' if parallel else ' in series'}, the water at its {p['level']}"

    for p in points:
        if p["flows"]:
            sheet.check(f"curve_{p['running']}_{p['level']}", "Interpretation 288", f"{label(p)}: flow of a pump within the curve published",
                        "q", p["pump_flow"] * 1000, "<=", "q_end", q_end * 1000, "L/s", 1, ratio=False)
    duty = {lv: next(p for p in points if p["running"] == n and p["level"] == lv) for lv in LEVELS}
    low, high = duty["lowest"], duty["highest"]
    sheet.check("duty", "Interpretation 289", f"Flow of the {_pumps(n)} working, the water at its lowest, not less than the design flow",
                "Q", low["flow"] * 1000, ">=", "Q_d", q_d * 1000, "L/s", 1)
    q_lo, q_hi = inp.region_low_pct / 100.0 * q_b, inp.region_high_pct / 100.0 * q_b
    sheet.check("region_low", "Interpretation 290",
                f"Flow of a pump at the duty, the water at its lowest, not below {inp.region_low_pct:g} per cent of the best efficiency flow",
                "q", low["pump_flow"] * 1000, ">=", "q_min", q_lo * 1000, "L/s", 1, ratio=False)
    sheet.check("region_high", "Interpretation 290",
                f"Flow of a pump at the duty, the water at its highest, not above {inp.region_high_pct:g} per cent of the best efficiency flow",
                "q", high["pump_flow"] * 1000, "<=", "q_max", q_hi * 1000, "L/s", 1, ratio=False)
    q_top = high["pump_flow"]
    sheet.check("suction_velocity", "Interpretation 294", "Velocity in a pump's suction at the duty, the water at its highest", "v_s",
                q_top / hydraulics.area(d_s), "<=", "v_s,max", inp.suction_v_max, "m/s", 2)
    sheet.check("delivery_velocity", "Interpretation 294", "Velocity in a pump's delivery at the duty, the water at its highest", "v_p",
                q_top / hydraulics.area(d_dl), "<=", "v_p,max", inp.delivery_v_max, "m/s", 2)

    # Suction (NPSH)
    sheet.section("Net positive suction head")
    sheet.step("Input", "Pump's centreline", "z_p", "", inp.pump_level_m, "m", 2)
    if inp.elevation_m is None:
        sheet.step("Interpretation 291", "Elevation of the site, the pump's level", "z", "", z_site, "m", 1)
    else:
        sheet.step("Input", "Elevation of the site", "z", "", z_site, "m", 1)
    sheet.step("Interpretation 291", "Head of the atmosphere at the site", "H_a = 10.33 (1 - 2.25577 x 10^-5 z)^5.25588",
               f"10.33 x (1 - 2.25577 x 10^-5 x {z_site:g})^5.25588", h_atm, "m", 3)
    sheet.step("Input", "Water temperature", "T", "", inp.temperature_c, "°C", 1)
    sheet.step("Interpretation 291", "Vapour head of the water, by Antoine's equation", "h_v = 10^(8.07131 - 1730.63 / (233.426 + T)) x 133.322 / (rho g)",
               f"10^(8.07131 - 1730.63 / (233.426 + {inp.temperature_c:g})) x 133.322 / 9810", h_vap, "m", 3)
    sheet.step("Interpretation 291", "NPSH available", "NPSH_a = H_a - h_v + (z_w - z_p) - h_s(q)",
               f"{_n(h_atm, 3)} - {_n(h_vap, 3)} + (z_w - {_n(inp.pump_level_m)}) - h_s(q)", "", "")
    for p in points:
        if p["npsh_r"] is not None:
            sheet.check(f"npsh_{p['running']}_{p['level']}", "Interpretation 291", f"{label(p)}: NPSH available not less than required with the margin",
                        "NPSH_a", p["npsh_a"], ">=", "NPSH_r + m_n", p["npsh_r"] + inp.npsh_margin_m, "m", 2)

    # Motor
    sheet.section("Motor")
    known = [p for p in points if p["power"] is not None]
    worst = max(known, key=lambda p: p["power"]) if known else None
    p_max = worst["power"] if worst else 0.0
    if worst:
        sheet.step("Interpretation 292", "Greatest power at a pump's shaft", "P = rho g q H / eta",
                   f"9.81 x {worst['pump_flow']:.4f} x {_n(worst['head'])} / {worst['efficiency']:.3f}, {label(worst)}", p_max, "kW", 1)
    need_kw = p_max * (1 + inp.motor_margin_pct / 100.0)
    sheet.step("Input", "Motor's margin", "m_m", "", inp.motor_margin_pct, "%", 1)
    sheet.step("Interpretation 292", "Least rating for the motor", "P_m,min = (1 + m_m) P", f"(1 + {inp.motor_margin_pct / 100:g}) x {_n(p_max, 1)}",
               need_kw, "kW", 1)
    if inp.motor_kw is not None:
        motor = inp.motor_kw
        sheet.step("Input", "Motor's rating", "P_m", "", motor, "kW", _dp(motor))
    else:
        made = pumping.motor_rating(need_kw)
        motor = made if made is not None else pumping.MOTOR_RATINGS[-1]
        sheet.step("Interpretation 292", "Motor's rating, the least commonly made that covers it" if made is not None
                   else "Motor's rating, the largest commonly made", "P_m", "", motor, "kW", _dp(motor))
    sheet.check("motor", "Interpretation 292", "Motor's rating not less than the greatest power at a pump's shaft with the margin", "P_m",
                motor, ">=", "P_m,min", need_kw, "kW", 1)

    # Energy
    sheet.section("Energy")
    eta_m = inp.motor_efficiency_pct / 100.0
    sheet.step("Input", "Motor's efficiency", "eta_m", "", inp.motor_efficiency_pct, "%", 1)
    energy: dict[str, float] = {}
    if low["power"] is not None and high["power"] is not None:
        for p in (low, high):
            p_in = n * p["power"] / eta_m
            e = p_in / (3.6 * p["flow"])
            energy[p["level"]] = e
            sheet.step("Interpretation 295", f"Input power, the water at its {p['level']}", "P_in = n P / eta_m",
                       f"{n} x {_n(p['power'], 1)} / {eta_m:g}", p_in, "kW", 1)
            sheet.step("Interpretation 295", f"Energy for a megalitre, the water at its {p['level']}", "E = P_in / (3.6 Q)",
                       f"{_n(p_in, 1)} / (3.6 x {p['flow']:.4f})", e, "kWh/ML", 1)
        sheet.step("Interpretation 295", "Overall efficiency at the duty, pump and motor, the water at its lowest", "eta = eta_p eta_m",
                   f"{low['efficiency']:.3f} x {eta_m:g}", low["efficiency"] * eta_m * 100, "%", 1)
        e_mean = (energy["lowest"] + energy["highest"]) / 2
        e_day = e_mean * volume / 1000.0
        cost = e_day * 365.0 * inp.energy_rate
        sheet.step("Interpretation 295", "Energy for a megalitre, the mean of the two", "E_m = (E + E') / 2",
                   f"({_n(energy['lowest'], 1)} + {_n(energy['highest'], 1)}) / 2", e_mean, "kWh/ML", 1)
        sheet.step("Interpretation 295", f"Energy for the day's water in {t}", "E_d = E_m V / 10^3", f"{_n(e_mean, 1)} x {_n(volume, 0)} / 10^3",
                   e_day, "kWh", 0)
        sheet.step("Input", "Energy rate", "r", "", inp.energy_rate, "₹/kWh", 2)
        sheet.step("Interpretation 295", f"Energy's cost for a year at {t}'s demand", "C = 365 E_d r", f"365 x {_n(e_day, 0)} x {inp.energy_rate:g}",
                   cost / 1e5, "₹ lakh", 2)
    else:
        e_mean = e_day = cost = None
        sheet.flag("warning", "The energy is not worked: with all the working pumps a pump runs off its curve published, or delivers "
                              "nothing, so its efficiency is not known.")

    # Charts
    charts = _charts(inp, parallel, n, m_heads, qs, hs, etas, nps, q_d, static, main_loss, pipework_loss, npsh_available, points,
                     q_lo, q_hi, eta_b)

    # Notes
    sheet.flag("info", "Take the pump's curve from the maker's tested curve of the pump offered, at its rated speed and impeller: the "
                       "worked example's is illustrative (interpretation 288).")
    if t < stages[-1].year:
        sheet.flag("info", f"Table 2.1 gives pumps and their motors 15 years and the rising main 30: the pumps for the later years, to "
                           f"{stages[-1].year}, are a selection of their own on the same main.")
    if len(stages) == 1:
        sheet.flag("info", "With one stage, the design period is not checked against Table 2.1: enter the first stage's demand too.")
    for p in points:
        if not p["flows"]:
            sheet.flag("error", f"With {label(p)}, the pumps cannot lift the water to the delivery: their head at shut-off, "
                                f"{_n(m_heads * hs[0])} m, does not clear the static head, {_n(p['static'])} m.")
        elif not p["on_curve"]:
            sheet.flag("warning", f"With {label(p)}, a pump runs beyond its curve published, to {_n(p['pump_flow'] * 1000, 1)} L/s by "
                                  "the curve's last segment carried on: its efficiency, power and NPSH there are not known. Throttle it, "
                                  "or offer a pump whose curve reaches that flow (interpretation 288).")
    if inp.pump_level_m > inp.low_level_m:
        sheet.flag("info", "The pump stands above the lowest water level: a suction lift needs priming, by a foot valve or a vacuum "
                           "pump. A flooded suction, the pump below the lowest water level, is preferred where it can be had.")

    checks = sheet.checks()
    ok = sheet.all_ok()
    margins = [p["npsh_a"] - p["npsh_r"] for p in points if p["npsh_r"] is not None]
    key_results = [
        {"label": "Design flow", "sym": "Q_d", "value": round(q_d * 1000, 1), "unit": "L/s", "dp": 1},
        {"label": "Duty flow", "sym": "Q", "value": round(low["flow"] * 1000, 1), "unit": "L/s", "dp": 1},
        {"label": "Head of a pump at the duty", "sym": "H", "value": round(low["head"], 2), "unit": "m", "dp": 2},
    ]
    if low["efficiency"] is not None:
        key_results.append({"label": "Efficiency at the duty", "sym": "eta", "value": round(low["efficiency"] * 100, 1), "unit": "%", "dp": 1})
    key_results.append({"label": "Motor", "sym": "P_m", "value": motor, "unit": "kW", "dp": _dp(motor)})
    if margins:
        key_results.append({"label": "Least NPSH margin", "sym": "NPSH_a - NPSH_r", "value": round(min(margins), 2), "unit": "m", "dp": 2})
    if e_mean is not None:
        key_results.append({"label": "Energy", "sym": "E_m", "value": round(e_mean, 0), "unit": "kWh/ML", "dp": 0})

    def r9(x: float | None) -> float | None:
        return None if x is None else round(x, 9)

    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c_ in checks if c_.ok), "checks_total": len(checks), "max_utilisation": None,
        "key_results": key_results,
        "data": {
            "design_year": t, "demand_mld": r9(mld), "volume_m3": r9(volume), "flow": r9(q_d), "pump_flow": r9(q_pd),
            "static_lowest": r9(static["lowest"]), "static_highest": r9(static["highest"]), "main_loss": r9(h_m),
            "best_flow": r9(q_b), "best_head": h_b, "best_efficiency": r9(eta_b), "shut_off_head": h_shut,
            "points": [{k_: (r9(v_) if isinstance(v_, float) else v_) for k_, v_ in p.items()} for p in points],
            "duty_flow": r9(low["flow"]), "duty_head": r9(low["head"]), "atmosphere": r9(h_atm), "vapour": r9(h_vap),
            "greatest_power": r9(p_max), "motor_kw": motor, "npsh_margin": r9(min(margins)) if margins else None,
            "energy_kwh_ml": r9(e_mean), "energy_kwh_day": r9(e_day), "energy_cost": r9(cost),
        },
        "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": charts,
    }


def _charts(inp: PumpInput, parallel: bool, n: int, m_heads: int, qs: list[float], hs: list[float], etas: list[float], nps: list[float],
            q_d: float, static: dict[str, float], main_loss: Any, pipework_loss: Any, npsh_available: Any, points: list[dict[str, Any]],
            q_lo: float, q_hi: float, eta_b: float) -> list[dict[str, Any]]:
    """The head and flow of the pumps and the system, the efficiency, and the NPSH, each on one axis."""
    q_end = qs[-1]
    share = n if parallel else 1
    x_max = max([share * q_end] + [p["flow"] for p in points])
    steps = 24
    system = {lv: [[round(x_max * i / steps * 1000, 3), round(static[lv] + main_loss(x_max * i / steps), 3)] for i in range(steps + 1)]
              for lv in LEVELS}

    def net(k: int, heads: int) -> list[list[float]]:
        return [[round(k * q * 1000, 3), round(heads * h - pipework_loss(q), 3)] for q, h in zip(qs, hs, strict=True)]

    def tag(p: dict[str, Any]) -> str:
        return f"{p['running']} at {p['level']}"

    def ends(pts: list[dict[str, Any]]) -> list[str]:
        """A pump's points crowd its curve: only the least and the greatest flow are labelled there, the table naming the rest."""
        if not pts:
            return []
        lo, hi = min(pts, key=lambda r: r["pump_flow"]), max(pts, key=lambda r: r["pump_flow"])
        return ["left" if p is lo else "right" if p is hi else "none" for p in pts]

    head_series: list[dict[str, Any]] = [
        {"name": "System, the water at its lowest", "kind": "line", "slot": 1, "points": system["lowest"]},
        {"name": "System, the water at its highest", "kind": "line", "slot": 1, "dashed": True, "points": system["highest"]},
        {"name": "One pump", "kind": "line", "slot": 2, "points": net(1, 1)},
    ]
    if n > 1:
        head_series.append({"name": f"{n} pumps {'in parallel' if parallel else 'in series'}", "kind": "line", "slot": 3,
                            "points": net(n, 1) if parallel else net(1, m_heads)})
    flowing = [p for p in points if p["flows"]]
    # each pair of a number running at the two levels lies close together: the lowest's label to its left, the highest's to its right
    head_series.append({"name": "Operating points", "kind": "point", "ink": "strong",
                        "points": [[round(p["flow"] * 1000, 3), round(p["static"] + p["main_loss"], 3)] for p in flowing],
                        "labels": [tag(p) for p in flowing], "label_sides": ["left" if p["level"] == "lowest" else "right" for p in flowing]})
    head_series.append({"name": "Design flow", "kind": "point", "ink": "muted",
                        "points": [[round(q_d * 1000, 3), round(static["lowest"] + main_loss(q_d), 3)]], "labels_left": True})
    on = [p for p in points if p["efficiency"] is not None]
    top = round(eta_b * 100, 3)
    charts = [
        {
            "id": "head", "title": f"Head and flow, {inp.mark}",
            "x": {"label": "Flow", "unit": "L/s"}, "y": {"label": "Head", "unit": "m"},
            "series": head_series,
            "note": "The pumps' curves are net of the losses in their own pipework; the system's is the static head and the main's losses. "
                    "Each operating point is labelled with the pumps running and the water's level: at its lowest to the left, at its "
                    "highest to the right.",
        },
        {
            "id": "efficiency", "title": "Efficiency of a pump",
            "x": {"label": "Flow of a pump", "unit": "L/s"}, "y": {"label": "Efficiency", "unit": "%"},
            "series": [
                {"name": "Efficiency of a pump", "kind": "line", "slot": 2,
                 "points": [[round(q * 1000, 3), round(e * 100, 3)] for q, e in zip(qs, etas, strict=True)]},
                {"name": f"Preferred region, {inp.region_low_pct:g} per cent of the best efficiency flow", "kind": "line", "ink": "muted",
                 "dashed": True, "points": [[round(q_lo * 1000, 3), 0.0], [round(q_lo * 1000, 3), top]]},
                {"name": f"Preferred region, {inp.region_high_pct:g} per cent", "kind": "line", "ink": "muted", "dashed": True,
                 "points": [[round(q_hi * 1000, 3), 0.0], [round(q_hi * 1000, 3), top]]},
                {"name": "Operating points", "kind": "point", "ink": "strong",
                 "points": [[round(p["pump_flow"] * 1000, 3), round(p["efficiency"] * 100, 3)] for p in on], "labels": [tag(p) for p in on],
                 "label_sides": ends(on)},
            ],
            "note": "The published points joined straight; the preferred region about the best efficiency flow is checked at the duty. "
                    "The least and the greatest flow of a pump are labelled; the table names every point.",
        },
        {
            "id": "npsh", "title": "Net positive suction head of a pump",
            "x": {"label": "Flow of a pump", "unit": "L/s"}, "y": {"label": "NPSH", "unit": "m"},
            "series": [
                {"name": "Required", "kind": "line", "slot": 2, "points": [[round(q * 1000, 3), r] for q, r in zip(qs, nps, strict=True)]},
                {"name": "Available, the water at its lowest", "kind": "line", "slot": 4,
                 "points": [[round(q_end * i / 20 * 1000, 3), round(npsh_available(q_end * i / 20, "lowest"), 3)] for i in range(21)]},
                {"name": "Available, the water at its highest", "kind": "line", "slot": 4, "dashed": True,
                 "points": [[round(q_end * i / 20 * 1000, 3), round(npsh_available(q_end * i / 20, "highest"), 3)] for i in range(21)]},
                {"name": "Operating points", "kind": "point", "ink": "strong",
                 "points": [[round(p["pump_flow"] * 1000, 3), round(p["npsh_r"], 3)] for p in on], "labels": [tag(p) for p in on],
                 "label_sides": ends(on)},
            ],
            "note": f"The operating points on the NPSH required; the available must clear it by the margin, {inp.npsh_margin_m:g} m. "
                    "The least and the greatest flow of a pump are labelled; the table names every point.",
        },
    ]
    return charts
