"""Sewage pumping station of a sewerage scheme: the wet well by the pumps' cycle, the pumps against the rising main's curve, and the
rising main, to the CPHEEO Manual on Sewerage and Sewage Treatment Systems.

* the inflow: the average and peak flows at the sewer network's outfall in its first and design years, as a saved network gives
  them (D97); the pumps and their motors are for 15 years, their design flow the peak of their year, straight between the two; the
  wet well, a civil work, is for 30 (interpretation 346);
* the levels of the wet well: the top water level at the incoming sewer's invert (less a margin), the working pumps' start levels
  stepped below it, the lowest water level, where the pumps stop, a band below the lead pump's start, and the floor the pumps'
  submergence below that (interpretation 347);
* the system's curve: the static head from the wet well's lowest and top water levels to the delivery, with the rising main's friction
  and minor losses (interpretation 348);
* the pumps alike in parallel, standing in the wet well, each delivering through its own pipework into the main: their curve as
  published, the operating points with every number of them working down to one, the duty against their design flow, the curve and
  the preferred region (interpretations 288, 290, 349);
* the rising main's velocity with one pump running, against the self-cleansing velocity, and with all of them, against the greatest
  (interpretation 348);
* the wet well's plan: the lead pump's band holding the volume for the least time between its starts, a quarter of that time's
  pumping, no smaller than the pumps' layout needs; the sewage's detention at the first year's average flow, not over 30 minutes
  (interpretations 350, 351);
* the motor (interpretation 292), the standby pumps (interpretation 293), the surge of a power failure at the station (interpretation
  352) and the energy (interpretation 353).

The manual's clause numbers are not confirmed: its values are cited to the manual as a whole (D53).

Worked example (the defaults): the pumping station at the outfall of Sahyadri Nagar's sewer zone 1 (MH12, ground 584.35 m, the
incoming sewer's invert 583.10 m) lifts its sewage through a 1.5 km, 200 mm ductile iron rising main (C 120 for sewage) to the
treatment plant's inlet chamber at 596.50 m. The network's peaks, 21.421 L/s in 2028 and 33.222 L/s in 2058, give the pumps 27.32 L/s
in 2043, 15 years on. One pump works, with one standby, on an illustrative curve of 30 L/s at 25.0 m and 72 per cent at its best: it
delivers 30.14 L/s at 24.91 m with the wet well at its lowest, 0.96 m/s in the main, and 30.91 L/s at its top water level, needing
10.34 kW at its shaft: a 15 kW motor. A cycle of 10 minutes (6 starts an hour) needs 4.64 m³ in the lead pump's 1.0 m band, 2.43 m
across; the pumps' layout asks 3.0 m: the well is 3.0 m in diameter and 2.85 m deep, its pump starting at most 3.9 times an hour, and
holds the first year's average flow, 7.163 L/s, for 16.4 minutes. A power failure would raise a surge of 120.6 m in the main
unprotected; the protection is to hold it to 15 m. tests/handcheck/check_sewage_pumping_station.py reproduces the results
independently.

Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.engineering import cpheeo, hydraulics, pumping
from app.engineering import cpheeo_sewerage as cps
from app.engineering.trace import CalcSheet
from app.modules.sewerage.domain.network import _f

ELEMENT_TYPE = "sewage_pumping_station"
ENGINE_VERSION = "1.0.0"
REF = cps.CODE
CODE_BASIS = (REF,)

SHAPE_LABELS = {"circular": "Circular", "rectangular": "Rectangular"}
FORMULA_LABELS = {"hazen_williams": "Hazen-Williams", "darcy_weisbach": "Darcy-Weisbach (Colebrook-White)"}
MATERIAL_LABELS = {k: label for k, (label, _c, _k, _e) in cpheeo.PIPES.items()}
PROTECTION_LABELS = {"none": "None: the surge as worked", "limited": "Provided: the surge held to a figure"}
LEVELS = ("lowest", "highest")

# The saved sewer network whose main outfall's flows, years and levels fill the fields (D97)
IMPORT_NETWORK = {
    "element_type": "sewer_network", "title": "Sewer network",
    "fields": {"first_year": "first_year", "design_year": "design_year", "present_average_lps": "inflow_present_average_lps",
               "present_peak_lps": "inflow_present_peak_lps", "design_average_lps": "inflow_design_average_lps",
               "design_peak_lps": "inflow_design_peak_lps", "ground_m": "outfall_ground", "invert_m": "outfall_invert_m"},
}

Shape = Literal["circular", "rectangular"]
Formula = Literal["hazen_williams", "darcy_weisbach"]
Material = Literal["di_cml", "ci", "ms_lined", "psc", "pvc", "hdpe"]
Protection = Literal["none", "limited"]

_HW, _DW = {"formula": "hazen_williams"}, {"formula": "darcy_weisbach"}


class CurveRow(BaseModel):
    """A point of the pump's curve as its maker publishes it, at the rated speed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    flow_lps: float = _f(0.0, "Flow", "Pumps", "L/s", ge=0, le=100_000)
    head_m: float = _f(20.0, "Head", "Pumps", "m", gt=0, le=1000)
    efficiency_pct: float = _f(0.0, "Efficiency", "Pumps", "%", ge=0, le=100)


# An illustrative curve, not a maker's: a submersible non-clog pump of 30 L/s at 25 m, 72 per cent at its best
_CURVE = ((0, 33.0, 0.0), (10, 32.0, 40.0), (20, 29.6, 62.0), (25, 27.6, 69.0), (30, 25.0, 72.0), (35, 21.8, 70.0), (40, 18.0, 63.0),
          (45, 13.6, 52.0))


class StationInput(BaseModel):
    """Everything the sewage pumping station reads. Levels and heads in metres, flows in litres a second, pipe bores in millimetres."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("Sahyadri Nagar zone 1 pumping station", "Pumping station", "Station", min_length=1, max_length=40)
    inflow_source: str = _f("Sewer network Sahyadri Nagar sewer zone 1", "Source of the inflow", "Inflow", max_length=120,
                            import_from=IMPORT_NETWORK,
                            description="The saved sewer network whose main outfall's flows, years and levels fill the fields")
    first_year: int = _f(2028, "First year", "Inflow", year=True, ge=1900, le=2200)
    design_year: int = _f(2058, "Design year", "Inflow", year=True, ge=1900, le=2200,
                          description="The network's: the wet well, a civil work, is for it")
    present_average_lps: float = _f(7.163, "Average flow, first year", "Inflow", "L/s", gt=0, le=100_000,
                                    description="The sewage with the infiltration and other flows, not peaked")
    present_peak_lps: float = _f(21.421, "Peak flow, first year", "Inflow", "L/s", gt=0, le=100_000)
    design_average_lps: float = _f(11.097, "Average flow, design year", "Inflow", "L/s", gt=0, le=100_000)
    design_peak_lps: float = _f(33.222, "Peak flow, design year", "Inflow", "L/s", gt=0, le=100_000)
    pumps_year: int | None = _f(None, "Year the pumps are for", "Inflow", year=True, blank="15 years on", ge=1900, le=2200,
                                description="Blank: 15 years from the first, as the manual designs pumping machinery")
    ground_m: float = _f(584.35, "Ground at the station", "Wet well", "m", ge=-500, le=9000)
    invert_m: float = _f(583.1, "Invert of the incoming sewer", "Wet well", "m", ge=-500, le=9000)
    top_margin_m: float = _f(0.0, "Top water level below the invert", "Wet well", "m", ge=0, le=5,
                             description="0: the top water level at the incoming sewer's invert, the sewer never backed up")
    band_m: float = _f(1.0, "Lead pump's band", "Wet well", "m", gt=0, le=5,
                       description="The depth between the lead pump's stop and start levels")
    step_m: float = _f(0.15, "Start levels apart", "Wet well", "m", ge=0, le=2,
                       description="Each working pump after the lead starts this much higher")
    submergence_m: float = _f(0.6, "Floor below the lowest water level", "Wet well", "m", ge=0, le=5,
                              description="The pumps' least submergence, from their maker: illustrative in the worked example")
    starts_per_hour: float = _f(6.0, "Starts an hour, the most", "Wet well", ge=0.5, le=60,
                                description="The motor maker's limit; 6 is commonly taken where it is not known")
    shape: Shape = _f("circular", "Shape of the wet well", "Wet well", labels=SHAPE_LABELS)
    breadth_m: float = _f(2.5, "Breadth", "Wet well", "m", show_if={"shape": "rectangular"}, gt=0, le=50, description="Inside")
    least_size_m: float = _f(3.0, "Least diameter, or length", "Wet well", "m", gt=0, le=100,
                             description="Inside, for the pumps' layout and access: their guide rails and the space between and about them")
    size_m: float | None = _f(None, "Diameter, or length", "Wet well", "m", blank="for the cycle", gt=0, le=100,
                              description="Inside; blank: the least that holds the cycle's volume and the pumps' layout, to 0.1 m")
    curve_source: str = _f("Illustrative: replace with the tested curve of the pump offered", "Source of the curve", "Pumps",
                           max_length=120, description="The maker, model and impeller the curve is for, recorded on the sheet")
    curve: list[CurveRow] = _f([CurveRow(flow_lps=q, head_m=h, efficiency_pct=e) for q, h, e in _CURVE], "Curve of a pump", "Pumps",
                               min_length=3, max_length=20,
                               description="At its rated speed, from shut-off, the flow rising and the head falling: as its maker publishes it")
    working: int = _f(1, "Working pumps", "Pumps", ge=1, le=8)
    standby: int = _f(1, "Standby pumps", "Pumps", ge=0, le=8, description="Alike, as large as a working pump")
    delivery_length_m: float = _f(6.0, "Delivery pipe, length", "Pipework of a pump", "m", ge=0, le=500,
                                  description="From the pump's outlet to the header joining the main")
    delivery_mm: float = _f(150.0, "Delivery pipe, bore", "Pipework of a pump", "mm", ge=25, le=3000)
    delivery_k: float = _f(5.0, "Delivery fittings, sum of K", "Pipework of a pump", ge=0, le=50,
                           description="The discharge bend, the non-return and sluice valves, bends and the tee to the header; illustrative")
    main_length_m: float = _f(1500.0, "Length of the main", "Rising main", "m", ge=1, le=100_000)
    bore_mm: float = _f(200.0, "Bore of the main", "Rising main", "mm", ge=50, le=3000, description="The internal diameter the sewage flows in")
    material: Material = _f("di_cml", "Pipe material", "Rising main", labels=MATERIAL_LABELS, description="For the speed of a surge's wave")
    wall_mm: float = _f(6.0, "Wall", "Rising main", "mm", gt=0, le=300, description="For the speed of a surge's wave")
    formula: Formula = _f("hazen_williams", "Friction loss by", "Rising main", labels=FORMULA_LABELS,
                          description="For the main and the pumps' own pipework")
    c_value: float | None = _f(120.0, "Hazen-Williams C", "Rising main", show_if=_HW, ge=40, le=160,
                               description="For sewage, below a new pipe's for the slime that grows in it: 120 in the worked example")
    roughness_mm: float | None = _f(0.3, "Roughness k", "Rising main", "mm", show_if=_DW, ge=0, le=10)
    main_minor_pct: float = _f(10.0, "Minor losses of the main", "Rising main", "%", ge=0, le=50,
                               description="Of its friction loss: its bends and valves, and the exit at the delivery")
    delivery_level_m: float = _f(596.5, "Water level at the delivery", "Rising main", "m", ge=-500, le=9000,
                                 description="Where the main discharges: the treatment plant's inlet chamber, or a gravity sewer's manhole")
    residual_m: float = _f(0.0, "Residual head at the delivery", "Rising main", "m", ge=0, le=100)
    main_level_m: float = _f(583.35, "Level of the main at the station", "Rising main", "m", ge=-500, le=9000,
                             description="Its centre where it leaves the station, for the pressures in it")
    protection: Protection = _f("limited", "Surge protection", "Surge", labels=PROTECTION_LABELS,
                                description="An air vessel or valves designed by a surge analysis to hold the surge to a figure")
    surge_limit_m: float = _f(15.0, "Surge held to", "Surge", "m", show_if={"protection": "limited"}, gt=0, le=500)
    temperature_c: float = _f(30.0, "Sewage temperature", "Surge", "°C", ge=0, le=50,
                              description="The warmest expected, for the vapour pressure in a down-surge")
    motor_efficiency_pct: float = _f(88.0, "Motor's efficiency", "Motor", "%", ge=50, le=99)
    motor_margin_pct: float = _f(10.0, "Motor's margin", "Motor", "%", ge=0, le=50,
                                 description="Over the greatest power at a pump's shaft at any operating point")
    motor_kw: float | None = _f(None, "Motor's rating", "Motor", "kW", blank="the next made", gt=0, le=10_000,
                                description="Blank: the least of the ratings commonly made that covers the power with the margin")
    v_min: float = _f(cps.V_SELF_PRESENT, "Velocity in the main, the least", "Limits", "m/s", ge=0.1, le=3,
                      description="With one pump running, the wet well at its lowest: the sewers' self-cleansing velocity")
    v_max: float = _f(cps.V_MAX, "Velocity in the main, the most", "Limits", "m/s", ge=0.5, le=6,
                      description="With all the working pumps, the wet well at its top water level")
    delivery_v_max: float = _f(3.0, "Velocity in a pump's delivery, the most", "Limits", "m/s", ge=0.5, le=6)
    region_low_pct: float = _f(70.0, "Preferred region, from", "Limits", "%", ge=10, le=100,
                               description="Of the best efficiency flow; 70 to 120 per cent as commonly taken")
    region_high_pct: float = _f(120.0, "Preferred region, to", "Limits", "%", ge=100, le=200)
    standby_pct: float = _f(50.0, "Standby, the least share", "Limits", "%", ge=0, le=200,
                            description="Of the working pumps, rounded up, and one at least")
    detention_max_min: float = _f(cps.WET_WELL_DETENTION_MIN, "Detention at the average flow, the most", "Limits", "min", gt=0, le=240,
                                  description="In the wet well, before the sewage turns septic: 30 minutes as commonly published")
    working_rating_m: float = _f(100.0, "Pipe's working pressure", "Limits", "m", gt=0, le=1000,
                                 description="The allowable working pressure of the main's class, as a head of water")
    surge_rating_m: float = _f(120.0, "Pipe's pressure in a surge", "Limits", "m", gt=0, le=1500,
                               description="The pressure the main's class allows with a surge, as a head of water")
    energy_rate: float = _f(7.5, "Energy rate", "Energy", "₹/kWh", ge=0, le=100, description="Illustrative in the worked example")

    @model_validator(mode="after")
    def _consistent(self) -> StationInput:
        if self.design_year <= self.first_year:
            raise ValueError("The design year must come after the first year.")
        if self.pumps_year is not None and not self.first_year <= self.pumps_year <= self.design_year:
            raise ValueError(f"The year the pumps are for must lie within the first and design years, {self.first_year} to "
                             f"{self.design_year}.")
        if self.present_peak_lps < self.present_average_lps or self.design_peak_lps < self.design_average_lps:
            raise ValueError("A peak flow cannot be less than the average flow of its year.")
        if self.invert_m > self.ground_m:
            raise ValueError("The incoming sewer's invert cannot be above the ground at the station.")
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
        if self.surge_rating_m < self.working_rating_m:
            raise ValueError("The pipe's pressure in a surge cannot be less than its working pressure.")
        return self


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def _pumps(k: int) -> str:
    return f"{k} pump{'s' if k > 1 else ''}"


def _dp(kw: float) -> int:
    """Decimals to show a motor's rating to: 0.37, 18.5, 200."""
    return 2 if kw < 1 else 0 if float(kw).is_integer() else 1


def up_to_tenth(x: float) -> float:
    """x rounded up to the next 0.1 (m), a whisker of rounding forgiven."""
    return math.ceil(x * 10.0 - 1e-9) / 10.0


def _start_name(k: int, n: int) -> str:
    """The name of the k-th working pump's start level (the lead pump's the first) among n."""
    if n == 1:
        return "Top water level: the pump starts"
    if k == n:
        return f"Top water level: pump {k} starts"
    return "Lead pump starts" if k == 1 else f"Pump {k} starts"


def design_sewage_pumping_station(inp: StationInput) -> dict[str, Any]:
    sheet = CalcSheet()
    n = inp.working
    hw = inp.formula == "hazen_williams"
    c = inp.c_value or 0.0
    k_mm = inp.roughness_mm or 0.0
    g2 = 2.0 * hydraulics.G
    the_working = "the working pump" if n == 1 else f"the {n} working pumps"
    t0, td = inp.first_year, inp.design_year
    tp = inp.pumps_year if inp.pumps_year is not None else min(t0 + cps.DESIGN_PERIOD_PUMPING_MACHINERY, td)
    q0, qd, qa0, qad = inp.present_peak_lps, inp.design_peak_lps, inp.present_average_lps, inp.design_average_lps

    # Inflow
    sheet.section("Inflow")
    sheet.step("Interpretation 346", "Source of the inflow", "", "", inp.inflow_source.strip() or "Entered", "")
    sheet.step("Input", f"Average flow in {t0}", "Q_a0", "", qa0, "L/s", 3)
    sheet.step("Input", f"Peak flow in {t0}", "Q_0", "", q0, "L/s", 3)
    sheet.step("Input", f"Average flow in {td}", "Q_ad", "", qad, "L/s", 3)
    sheet.step("Input", f"Peak flow in {td}", "Q_d", "", qd, "L/s", 3)
    sheet.check("design_period_civil", REF, f"Design period of the civil works, the wet well, from the first year, {t0}, not less than the "
                "manual's", "t_d - t_0", td - t0, ">=", "T_c", cps.DESIGN_PERIOD_PUMPING_CIVIL, "years", 0, ratio=False)
    if inp.pumps_year is None:
        sheet.step("Interpretation 346", "Year the pumps are for, the manual's design period of pumping machinery on", "t_p = t_0 + T_m",
                   f"{t0} + {cps.DESIGN_PERIOD_PUMPING_MACHINERY}", f"{tp}", "")
    else:
        sheet.step("Input", "Year the pumps are for", "t_p", "", f"{tp}", "")
    sheet.check("design_period_pumps", REF, "Design period of the pumps and their motors from the first year, not less than the manual's",
                "t_p - t_0", tp - t0, ">=", "T_m", cps.DESIGN_PERIOD_PUMPING_MACHINERY, "years", 0, ratio=False)
    share = (tp - t0) / (td - t0)
    q_p = (q0 + (qd - q0) * share) / 1000.0  # m3/s
    q_ap = (qa0 + (qad - qa0) * share) / 1000.0
    sheet.step("Interpretation 346", f"Design flow of the pumps, the peak in {tp}", "Q_p = Q_0 + (Q_d - Q_0) (t_p - t_0) / (t_d - t_0)",
               f"{q0:g} + ({qd:g} - {q0:g}) x ({tp} - {t0}) / ({td} - {t0})", q_p * 1000, "L/s", 2)
    sheet.step("Interpretation 346", f"Average flow in {tp}", "Q_ap = Q_a0 + (Q_ad - Q_a0) (t_p - t_0) / (t_d - t_0)",
               f"{qa0:g} + ({qad:g} - {qa0:g}) x ({tp} - {t0}) / ({td} - {t0})", q_ap * 1000, "L/s", 2)
    if n > 1:
        sheet.step("Interpretation 349", "Design flow of a pump, the working pumps in parallel", "q_p = Q_p / n",
                   f"{_n(q_p * 1000)} / {n}", q_p * 1000 / n, "L/s", 2)

    # Levels of the wet well
    sheet.section("Levels of the wet well")
    twl = inp.invert_m - inp.top_margin_m
    starts = [twl - (n - k) * inp.step_m for k in range(1, n + 1)]  # the lead pump's first
    lwl = starts[0] - inp.band_m
    floor = lwl - inp.submergence_m
    depth = inp.ground_m - floor
    sheet.step("Input", "Ground at the station", "z_g", "", inp.ground_m, "m", 2)
    sheet.step("Input", "Invert of the incoming sewer", "z_i", "", inp.invert_m, "m", 3)
    sheet.step("Interpretation 347", "Top water level, where the last pump starts", "z_t = z_i - m_t", f"{_n(inp.invert_m, 3)} - {inp.top_margin_m:g}",
               twl, "m", 3)
    if n > 1:
        sheet.step("Interpretation 347", "Lead pump's start level, the others stepped above it", "z_1 = z_t - (n - 1) s",
                   f"{_n(twl, 3)} - ({n} - 1) x {inp.step_m:g}", starts[0], "m", 3)
    sheet.step("Interpretation 347", "Lowest water level, where the pumps stop", "z_l = z_1 - h_e", f"{_n(starts[0], 3)} - {inp.band_m:g}",
               lwl, "m", 3)
    sheet.step("Interpretation 347", "Floor of the wet well, the pumps' submergence below", "z_f = z_l - h_s", f"{_n(lwl, 3)} - {inp.submergence_m:g}",
               floor, "m", 3)
    sheet.step("Interpretation 347", "Depth of the wet well below the ground", "H = z_g - z_f", f"{_n(inp.ground_m)} - {_n(floor, 3)}", depth, "m", 2)
    rows: list[list[float | str | None]] = [["Ground", inp.ground_m], ["Invert of the incoming sewer", inp.invert_m]]
    rows += [[_start_name(k, n), starts[k - 1]] for k in range(n, 0, -1)]
    rows += [["Lowest water level: the pumps stop", lwl], ["Floor", floor]]
    sheet.table("Interpretation 347", "Levels of the wet well, from the top", [("Level", "", 0), ("Reduced level", "m", 3)], rows)

    # The pipes: the main's loss at the station's flow, and a pump's own pipework's at its flow
    def slope(q: float, d: float) -> float:
        if q <= 0:
            return 0.0
        v = q / hydraulics.area(d)
        if hw:
            return hydraulics.hazen_williams_slope(v, d, c)
        return hydraulics.darcy_slope(v, d, hydraulics.colebrook(hydraulics.reynolds(v, d), k_mm / 1000.0 / d))

    d_main, length, minor = inp.bore_mm / 1000.0, inp.main_length_m, inp.main_minor_pct / 100.0
    a_main = hydraulics.area(d_main)
    d_dl = inp.delivery_mm / 1000.0

    def main_loss(q: float) -> float:
        return (1 + minor) * slope(q, d_main) * length

    def pipework_loss(q: float) -> float:
        v = q / hydraulics.area(d_dl)
        return slope(q, d_dl) * inp.delivery_length_m + inp.delivery_k * v * v / g2

    # Rising main
    sheet.section("Rising main")
    sheet.step("Input", "Length of the main", "L", "", length, "m", 0)
    sheet.step("Input", "Bore of the main", "D", "", inp.bore_mm, "mm", 0)
    if hw:
        sheet.step("Interpretation 348", "Friction loss by Hazen-Williams, its C for sewage", "C", "", c, "", 0)
    else:
        sheet.step("Interpretation 348", "Friction loss by Darcy-Weisbach, its roughness for sewage", "k", "", k_mm, "mm", 3)
    sheet.step("Input", "Minor losses of the main, a share of its friction", "m", "", inp.main_minor_pct, "%", 1)
    z_top = inp.delivery_level_m + inp.residual_m
    sheet.step("Input", "Water level at the delivery", "z_d", "", inp.delivery_level_m, "m", 2)
    if inp.residual_m > 0:
        sheet.step("Input", "Residual head at the delivery", "h_r", "", inp.residual_m, "m", 2)
    z_w = {"lowest": lwl, "highest": twl}
    static = {lv: z_top - z_w[lv] for lv in LEVELS}
    res = " + h_r" if inp.residual_m > 0 else ""
    res_n = f" + {_n(inp.residual_m)}" if inp.residual_m > 0 else ""
    sheet.step("Interpretation 348", "Static head, the wet well at its lowest", f"H_st = z_d{res} - z_l",
               f"{_n(inp.delivery_level_m)}{res_n} - {_n(lwl, 3)}", static["lowest"], "m", 2)
    sheet.step("Interpretation 348", "Static head, the wet well at its top water level", f"H_st' = z_d{res} - z_t",
               f"{_n(inp.delivery_level_m)}{res_n} - {_n(twl, 3)}", static["highest"], "m", 2)
    v_p = q_p / a_main
    s_p = slope(q_p, d_main)
    sheet.step("Interpretation 348", "Velocity in the main at the pumps' design flow", "v = Q_p / (pi D^2 / 4)",
               f"{q_p:.5f} / (pi x {d_main:g}^2 / 4)", v_p, "m/s", 3)
    if hw:
        sheet.step("Interpretation 348", "Friction slope of the main, by Hazen-Williams", "V = 0.849 C R^0.63 S^0.54, R = D / 4",
                   f"S = ({_n(v_p, 3)} / (0.849 x {c:g} x {d_main / 4:g}^0.63))^(1 / 0.54)", s_p * 1000, "m/km", 3)
    else:
        f_p = hydraulics.colebrook(hydraulics.reynolds(v_p, d_main), k_mm / 1000.0 / d_main)
        sheet.step("Interpretation 348", "Friction factor of the main, by Colebrook-White", "1 / sqrt(f) = -2 log(k / 3.7 D + 2.51 / (Re sqrt(f)))",
                   f"Re = {hydraulics.reynolds(v_p, d_main):.0f}", f_p, "", 4)
        sheet.step("Interpretation 348", "Friction slope of the main, by Darcy-Weisbach", "S = f v^2 / (2 g D)",
                   f"{f_p:.4f} x {_n(v_p, 3)}^2 / (2 x 9.81 x {d_main:g})", s_p * 1000, "m/km", 3)
    h_m = main_loss(q_p)
    sheet.step("Interpretation 348", "Loss in the main at the pumps' design flow", "h_m = (1 + m) S L",
               f"(1 + {minor:g}) x {s_p:.6f} x {length:g}", h_m, "m", 2)
    sheet.step("Interpretation 348", "System's head at the pumps' design flow, the wet well at its lowest", "H_s = H_st + h_m",
               f"{_n(static['lowest'])} + {_n(h_m)}", static["lowest"] + h_m, "m", 2)
    lea_lo, lea_hi = hydraulics.lea_diameter(q_p)
    sheet.step("Interpretation 348", "Economical bore by Lea's formula, a first estimate", "D = 0.97 to 1.22 sqrt(Q_p)",
               f"sqrt({q_p:.5f}) = {math.sqrt(q_p):.4f}", f"{lea_lo * 1000:.0f} to {lea_hi * 1000:.0f}", "mm")

    # Pumps
    sheet.section("Pumps")
    sheet.step("Interpretation 288", "Curve of a pump", "", "", inp.curve_source.strip() or "Entered", "")
    sheet.table("Interpretation 288", "The curve published, at the rated speed", [("Flow", "L/s", 1), ("Head", "m", 2), ("Efficiency", "%", 1)],
                [[p.flow_lps, p.head_m, p.efficiency_pct] for p in inp.curve])
    qs = [p.flow_lps / 1000.0 for p in inp.curve]
    hs = [p.head_m for p in inp.curve]
    etas = [p.efficiency_pct / 100.0 for p in inp.curve]
    q_end = qs[-1]
    best = max(range(len(etas)), key=lambda i: (etas[i], -i))
    q_b, h_b, eta_b = qs[best], hs[best], etas[best]
    sheet.step("Interpretation 288", "Best efficiency point: its flow", "q_b", "the published point of the greatest efficiency", q_b * 1000, "L/s", 1)
    sheet.step("Interpretation 288", "Best efficiency point: its head", "H_b", "", h_b, "m", 2)
    sheet.step("Interpretation 288", "Best efficiency", "eta_b", "", eta_b * 100, "%", 1)
    sheet.step("Input", "Pumps working, in parallel", "n", "", f"{n}", "")
    sheet.step("Input", "Standby pumps", "n_s", "", f"{inp.standby}", "")
    need_s = max(1, math.ceil(inp.standby_pct / 100.0 * n - 1e-9))
    sheet.check("standby", "Interpretation 293", f"Standby pumps not fewer than {inp.standby_pct:g} per cent of the working, and one at least",
                "n_s", inp.standby, ">=", "n_s,min", need_s, "", 0, ratio=False)
    sheet.check("shut_off", "Interpretation 349", "Head at shut-off above the greatest static head", "H_0", hs[0], ">=", "H_st",
                static["lowest"], "m", 2, ratio=False)

    # Pipework of a pump
    sheet.section("Pipework of a pump")
    q_pd = q_p / n
    v_dl = q_pd / hydraulics.area(d_dl)
    sheet.step("Input", "Delivery pipe: length, bore, sum of the fittings' K", "L_p, d_p, K_p", "",
               f"{inp.delivery_length_m:g} m, {inp.delivery_mm:g} mm, {inp.delivery_k:g}", "")
    sheet.step("Interpretation 349", "Velocity in the delivery at the design flow of a pump", "v_p = q_p / (pi d_p^2 / 4)",
               f"{q_pd:.5f} / (pi x {d_dl:g}^2 / 4)", v_dl, "m/s", 3)
    sheet.step("Interpretation 349", "Loss in a pump's pipework at its design flow", "h_b = S_p L_p + K_p v_p^2 / 2g",
               f"{slope(q_pd, d_dl):.6f} x {inp.delivery_length_m:g} + {inp.delivery_k:g} x {_n(v_dl, 3)}^2 / 19.62", pipework_loss(q_pd), "m", 3)

    # Operating points
    sheet.section("Operating points")
    sheet.step("Interpretation 349", "Operating point of k pumps in parallel", "H_p(q) - h_b(q) = H_st + h_m(k q)", "", "", "")
    points: list[dict[str, Any]] = []
    for k, lv in [(k, lv) for k in range(n, 0, -1) for lv in LEVELS]:

        def balance(q: float, k: int = k, lv: str = lv) -> float:
            return pumping.along(qs, hs, q) - pipework_loss(q) - (static[lv] + main_loss(k * q))

        if balance(0.0) <= 0:
            q, on, flows = 0.0, True, False
        else:
            q, on = pumping.operating_flow(balance, q_end)
            flows = True
        head = pumping.along(qs, hs, q)
        eta = pumping.along(qs, etas, q) if on and flows else None
        power = pumping.shaft_power(q, head, eta) if eta else None
        points.append({
            "running": k, "level": lv, "static": static[lv], "flow": k * q, "pump_flow": q, "head": head, "loss": pipework_loss(q),
            "main_loss": main_loss(k * q), "efficiency": eta, "power": power, "velocity": k * q / a_main, "on_curve": on, "flows": flows,
        })
    sheet.table("Interpretation 349", "The operating points",
                [("Pumps running", "", 0), ("Water", "", 0), ("Static head", "m", 2), ("Flow", "L/s", 2), ("Flow of a pump", "L/s", 2),
                 ("Head of a pump", "m", 2), ("Loss in its pipework", "m", 2), ("Efficiency", "%", 1), ("Shaft power", "kW", 2),
                 ("Velocity in the main", "m/s", 2)],
                [[p["running"], f"at its {p['level']}", p["static"], p["flow"] * 1000, p["pump_flow"] * 1000, p["head"], p["loss"],
                  None if p["efficiency"] is None else p["efficiency"] * 100, p["power"], p["velocity"]] for p in points])

    def label(p: dict[str, Any]) -> str:
        return f"{_pumps(p['running'])}, the water at its {p['level']}"

    def point(k: int, lv: str) -> dict[str, Any]:
        return next(p for p in points if p["running"] == k and p["level"] == lv)

    for p in points:
        if p["flows"]:
            sheet.check(f"curve_{p['running']}_{p['level']}", "Interpretation 288", f"{label(p)}: flow of a pump within the curve published",
                        "q", p["pump_flow"] * 1000, "<=", "q_end", q_end * 1000, "L/s", 2, ratio=False)
    low, high = point(n, "lowest"), point(n, "highest")
    sheet.check("duty", "Interpretation 349", f"Flow of {the_working}, the wet well at its lowest, not less than "
                f"{'its' if n == 1 else 'their'} design flow",
                "Q", low["flow"] * 1000, ">=", "Q_p", q_p * 1000, "L/s", 2)
    q_lo, q_hi = inp.region_low_pct / 100.0 * q_b, inp.region_high_pct / 100.0 * q_b
    sheet.check("region_low", "Interpretation 290",
                f"Flow of a pump at the duty, the wet well at its lowest, not below {inp.region_low_pct:g} per cent of the best efficiency flow",
                "q", low["pump_flow"] * 1000, ">=", "q_min", q_lo * 1000, "L/s", 2, ratio=False)
    sheet.check("region_high", "Interpretation 290",
                f"Flow of a pump at the duty, the wet well at its top water level, not above {inp.region_high_pct:g} per cent of the best "
                "efficiency flow", "q", high["pump_flow"] * 1000, "<=", "q_max", q_hi * 1000, "L/s", 2, ratio=False)
    sheet.check("delivery_velocity", "Interpretation 349", "Velocity in a pump's delivery at the duty, the wet well at its top water level",
                "v_p", high["pump_flow"] / hydraulics.area(d_dl), "<=", "v_p,max", inp.delivery_v_max, "m/s", 2)

    # Velocities in the rising main
    sheet.section("Velocities in the rising main")
    alone, full = point(1, "lowest"), high
    sheet.step("Interpretation 348", "Least flow pumped: one pump, the wet well at its lowest", "q_1", "", alone["flow"] * 1000, "L/s", 2)
    sheet.check("main_least", "Interpretation 348", "Velocity in the main with one pump running, not less than the self-cleansing velocity",
                "v_1 = q_1 / (pi D^2 / 4)", alone["velocity"], ">=", "v_min", inp.v_min, "m/s", 2)
    sheet.step("Interpretation 348", f"Greatest flow pumped: {the_working}, the wet well at its top water level", "Q_g", "",
               full["flow"] * 1000, "L/s", 2)
    sheet.check("main_greatest", "Interpretation 348", f"Velocity in the main with {the_working}, not more than the greatest",
                "v_g = Q_g / (pi D^2 / 4)", full["velocity"], "<=", "v_max", inp.v_max, "m/s", 2)
    sheet.check("main_design", "Interpretation 348", f"Velocity in the main at the peak of {td}, for the pumps that follow, not more than "
                "the greatest", "v_d = Q_d / (pi D^2 / 4)", qd / 1000.0 / a_main, "<=", "v_max", inp.v_max, "m/s", 2)

    # Wet well
    sheet.section("Wet well")
    lead = point(1, "highest")
    q_1 = lead["pump_flow"]
    t_min = 60.0 / inp.starts_per_hour  # minutes
    v_cycle = t_min * 60.0 * q_1 / 4.0
    a_cycle = v_cycle / inp.band_m
    sheet.step("Interpretation 350", "Greatest flow of the lead pump: alone, the wet well at its top water level", "q_l", "", q_1 * 1000, "L/s", 2)
    sheet.step("Input", "Starts an hour, the most", "N", "", inp.starts_per_hour, "", 1)
    sheet.step("Interpretation 350", "Least time between the lead pump's starts", "T = 60 / N", f"60 / {inp.starts_per_hour:g}", t_min, "min", 1)
    sheet.step("Interpretation 350", "Volume of the lead pump's band for its cycle, the inflow half its flow", "V_c = T q_l / 4",
               f"{t_min:g} x 60 x {q_1:.5f} / 4", v_cycle, "m3", 2)
    sheet.step("Input", "Lead pump's band", "h_e", "", inp.band_m, "m", 2)
    sheet.step("Interpretation 350", "Plan area for the cycle", "A_c = V_c / h_e", f"{_n(v_cycle)} / {inp.band_m:g}", a_cycle, "m2", 2)
    circular = inp.shape == "circular"
    if circular:
        need = math.sqrt(4.0 * a_cycle / math.pi)
        sheet.step("Interpretation 350", "Diameter for the cycle", "D_c = sqrt(4 A_c / pi)", f"sqrt(4 x {_n(a_cycle)} / pi)", need, "m", 2)
    else:
        need = a_cycle / inp.breadth_m
        sheet.step("Input", "Breadth of the wet well", "B", "", inp.breadth_m, "m", 2)
        sheet.step("Interpretation 350", "Length for the cycle", "L_c = A_c / B", f"{_n(a_cycle)} / {inp.breadth_m:g}", need, "m", 2)
    word = "Diameter" if circular else "Length"
    sheet.step("Input", f"Least {word.lower()} for the pumps' layout", "D_min" if circular else "L_min", "", inp.least_size_m, "m", 2)
    if inp.size_m is None:
        size = up_to_tenth(max(need, inp.least_size_m))
        sheet.step("Interpretation 350", f"{word} of the wet well, the greater up to 0.1 m", "D" if circular else "L",
                   f"max({_n(need)}, {inp.least_size_m:g})", size, "m", 1)
    else:
        size = inp.size_m
        sheet.step("Input", f"{word} of the wet well", "D" if circular else "L", "", size, "m", 2)
    area = math.pi * size * size / 4.0 if circular else size * inp.breadth_m
    sheet.step("Interpretation 350", "Plan area of the wet well", "A = pi D^2 / 4" if circular else "A = L B",
               f"pi x {size:g}^2 / 4" if circular else f"{size:g} x {inp.breadth_m:g}", area, "m2", 2)
    v_band = area * inp.band_m
    sheet.check("cycle", "Interpretation 350", "Volume of the lead pump's band not less than its cycle needs", "V_b = A h_e", v_band, ">=",
                "V_c", v_cycle, "m3", 2)
    cycle = 4.0 * v_band / q_1 / 60.0 if q_1 > 0 else None
    if cycle is not None:
        sheet.step("Interpretation 350", "Least time between the lead pump's starts, as built", "T_b = 4 V_b / q_l",
                   f"4 x {_n(v_band)} / {q_1:.5f} / 60", cycle, "min", 1)
        sheet.step("Interpretation 350", "The lead pump's starts an hour, the most", "N_b = 60 / T_b", f"60 / {_n(cycle, 1)}", 60.0 / cycle, "", 1)
    v_eff = area * (twl - lwl)
    detention = v_eff / (qa0 / 1000.0) / 60.0
    sheet.step("Interpretation 351", "Volume between the lowest and top water levels", "V_e = A (z_t - z_l)",
               f"{_n(area)} x ({_n(twl, 3)} - {_n(lwl, 3)})", v_eff, "m3", 2)
    sheet.check("detention", REF, f"Detention at the average flow of {t0}, not more than the manual's", "t = V_e / Q_a0", detention, "<=",
                "t_max", inp.detention_max_min, "min", 1)

    # Motor
    sheet.section("Motor")
    known = [p for p in points if p["power"] is not None]
    worst = max(known, key=lambda p: p["power"]) if known else None
    p_max = worst["power"] if worst else 0.0
    if worst:
        sheet.step("Interpretation 292", "Greatest power at a pump's shaft", "P = rho g q H / eta",
                   f"9.81 x {worst['pump_flow']:.5f} x {_n(worst['head'])} / {worst['efficiency']:.3f}, {label(worst)}", p_max, "kW", 2)
    need_kw = p_max * (1 + inp.motor_margin_pct / 100.0)
    sheet.step("Input", "Motor's margin", "m_m", "", inp.motor_margin_pct, "%", 1)
    sheet.step("Interpretation 292", "Least rating for the motor", "P_m,min = (1 + m_m) P", f"(1 + {inp.motor_margin_pct / 100:g}) x {_n(p_max)}",
               need_kw, "kW", 2)
    if inp.motor_kw is not None:
        motor = inp.motor_kw
        sheet.step("Input", "Motor's rating", "P_m", "", motor, "kW", _dp(motor))
    else:
        made = pumping.motor_rating(need_kw)
        motor = made if made is not None else pumping.MOTOR_RATINGS[-1]
        sheet.step("Interpretation 292", "Motor's rating, the least commonly made that covers it" if made is not None
                   else "Motor's rating, the largest commonly made", "P_m", "", motor, "kW", _dp(motor))
    sheet.check("motor", "Interpretation 292", "Motor's rating not less than the greatest power at a pump's shaft with the margin", "P_m",
                motor, ">=", "P_m,min", need_kw, "kW", 2)

    # Surge
    sheet.section("Surge")
    label_m, _c, _k, modulus = cpheeo.PIPES[inp.material]
    v_g = full["velocity"]
    sheet.step("Input", "Pipe of the main, its wall", "e", "", f"{label_m}, {inp.wall_mm:g} mm", "")
    a = hydraulics.wave_speed(inp.bore_mm, inp.wall_mm, modulus)
    sheet.step("Interpretation 352", "Speed of the pressure wave", "a = 1425 / sqrt(1 + (K / E) (D / e))",
               f"1425 / sqrt(1 + (2.07 x 10^9 / {modulus:.3g}) x ({inp.bore_mm:g} / {inp.wall_mm:g}))", a, "m/s", 0)
    dh = a * v_g / hydraulics.G
    sheet.step("Interpretation 352", "Surge of a power failure, the pumps' flow stopped at once", "dH = a v_g / g",
               f"{a:.0f} x {_n(v_g, 3)} / 9.81", dh, "m", 1)
    used = dh if inp.protection == "none" else min(dh, inp.surge_limit_m)
    if inp.protection == "limited":
        sheet.step("Interpretation 352", "Surge held to, by the protection provided", "dH_p = min(dH, dH_l)",
                   f"min({_n(dh, 1)}, {inp.surge_limit_m:g})", used, "m", 1)
    h_mg = main_loss(full["flow"])
    p_w = z_top + h_mg - inp.main_level_m
    sheet.step("Input", "Level of the main at the station", "z_m", "", inp.main_level_m, "m", 2)
    sheet.step("Interpretation 352", "Greatest working head in the main at the station", f"p = z_d{res} + h_m(Q_g) - z_m",
               f"{_n(inp.delivery_level_m)}{res_n} + {_n(h_mg)} - {_n(inp.main_level_m)}", p_w, "m", 2)
    sheet.check("working_pressure", "Interpretation 352", "Greatest working head within the pipe's working pressure", "p", p_w, "<=", "p_w",
                inp.working_rating_m, "m", 2)
    sheet.check("surge_pressure", "Interpretation 352", "Head in the up-surge within the pipe's pressure in a surge", "p + dH", p_w + used,
                "<=", "p_s", inp.surge_rating_m, "m", 2)
    h_atm = hydraulics.atmospheric_head(inp.main_level_m)
    h_vap = hydraulics.vapour_head(inp.temperature_c)
    sheet.step("Interpretation 352", "Head of the atmosphere at the main's level", "H_a = 10.33 (1 - 2.25577 x 10^-5 z_m)^5.25588",
               f"10.33 x (1 - 2.25577 x 10^-5 x {inp.main_level_m:g})^5.25588", h_atm, "m", 3)
    sheet.step("Interpretation 352", "Vapour head of the sewage, by Antoine's equation", "h_v = 10^(8.07131 - 1730.63 / (233.426 + T)) x 133.322 / (rho g)",
               f"10^(8.07131 - 1730.63 / (233.426 + {inp.temperature_c:g})) x 133.322 / 9810", h_vap, "m", 3)
    low_abs = p_w - used + h_atm
    sheet.check("vapour", "Interpretation 352", "Down-surge at the station above the vapour pressure (no column separation)", "p - dH + H_a",
                low_abs, ">=", "h_v", h_vap, "m", 2, ratio=False)

    # Energy
    sheet.section("Energy")
    eta_m = inp.motor_efficiency_pct / 100.0
    sheet.step("Input", "Motor's efficiency", "eta_m", "", inp.motor_efficiency_pct, "%", 1)
    energy: dict[str, float] = {}
    k_e = next((k for k in range(1, n + 1) if point(k, "lowest")["flow"] >= q_ap), n)
    run_pts = [point(k_e, lv) for lv in LEVELS]
    who = "the lead pump alone" if k_e == 1 else f"{_pumps(k_e)} running"
    sheet.step("Interpretation 353", f"Pumps that carry the average flow of {tp}, {_n(q_ap * 1000)} L/s", "k_e", "", f"{k_e}", "")
    if all(p["power"] is not None for p in run_pts):
        for p in run_pts:
            p_in = k_e * p["power"] / eta_m
            e = p_in / (3.6 * p["flow"])
            energy[p["level"]] = e
            sheet.step("Interpretation 353", f"Input power of {who}, the water at its {p['level']}", "P_in = k_e P / eta_m",
                       f"{k_e} x {_n(p['power'])} / {eta_m:g}", p_in, "kW", 2)
            sheet.step("Interpretation 353", f"Energy for a megalitre, the water at its {p['level']}", "E = P_in / (3.6 Q)",
                       f"{_n(p_in)} / (3.6 x {p['flow']:.5f})", e, "kWh/ML", 1)
        e_mean = (energy["lowest"] + energy["highest"]) / 2
        v_day = q_ap * 86400.0
        e_day = e_mean * v_day / 1000.0
        cost = e_day * 365.0 * inp.energy_rate
        sheet.step("Interpretation 353", "Energy for a megalitre, the mean of the two", "E_m = (E + E') / 2",
                   f"({_n(energy['lowest'], 1)} + {_n(energy['highest'], 1)}) / 2", e_mean, "kWh/ML", 1)
        sheet.step("Interpretation 353", f"Sewage of an average day in {tp}", "V = 86 400 Q_ap", f"86400 x {q_ap:.5f}", v_day, "m3", 0)
        sheet.step("Interpretation 353", f"Energy for an average day in {tp}", "E_d = E_m V / 10^3", f"{_n(e_mean, 1)} x {_n(v_day, 0)} / 10^3",
                   e_day, "kWh", 1)
        sheet.step("Input", "Energy rate", "r", "", inp.energy_rate, "₹/kWh", 2)
        sheet.step("Interpretation 353", f"Energy's cost for a year at {tp}'s flows", "C = 365 E_d r", f"365 x {_n(e_day, 1)} x {inp.energy_rate:g}",
                   cost / 1e5, "₹ lakh", 2)
    else:
        e_mean = e_day = cost = None
        sheet.flag("warning", f"The energy is not worked: with {who} a pump runs off its curve published, or delivers nothing, so its "
                              "efficiency is not known.")

    charts = _charts(inp, n, tp, qs, hs, q_p, static, main_loss, pipework_loss, points, v_band, q_1, t_min, qa0 / 1000.0, q_ap)

    # Notes
    sheet.flag("info", "Take the pump's curve from the maker's tested curve of the pump offered, at its rated speed and impeller: the "
                       "worked example's is illustrative (interpretation 288).")
    if qd / 1000.0 > low["flow"] + 1e-12 and low["flows"]:
        sheet.flag("info", f"The peak of {td}, {qd:g} L/s, is more than the {_n(low['flow'] * 1000)} L/s the working pumps deliver: the manual "
                           f"designs the pumps for 15 years and the wet well for 30, so the pumps for the later years, to {td}, are a "
                           "selection of their own in the same wet well, and the rising main is to be checked for their flow.")
    if inp.size_m is None and inp.least_size_m >= need - 1e-9:
        sheet.flag("info", f"The wet well is as large as the pumps' layout asks, {size:g} m, more than its cycle needs: the lead pump "
                           "starts fewer times an hour than the most allowed (interpretation 350).")
    if inp.protection == "limited":
        if inp.surge_limit_m >= dh:
            sheet.flag("info", f"The surge as worked, {dh:.1f} m, is within the {inp.surge_limit_m:g} m entered for the protection: the "
                               "surge as worked is taken (interpretation 352).")
        else:
            sheet.flag("info", f"Unprotected, the surge would be {dh:.1f} m. The protection provided (an air vessel, or surge anticipating "
                               f"or non-return valves) must hold it to {inp.surge_limit_m:g} m: confirm it by a surge analysis of the main "
                               "(interpretation 352).")
    for p in points:
        if not p["flows"]:
            sheet.flag("error", f"With {label(p)}, the pumps cannot lift the sewage to the delivery: their head at shut-off, "
                                f"{_n(hs[0])} m, does not clear the static head, {_n(p['static'])} m.")
        elif not p["on_curve"]:
            sheet.flag("warning", f"With {label(p)}, a pump runs beyond its curve published, to {_n(p['pump_flow'] * 1000)} L/s by the "
                                  "curve's last segment carried on: its efficiency and power there are not known. Offer a pump whose curve "
                                  "reaches that flow (interpretation 288).")

    checks = sheet.checks()
    ok = sheet.all_ok()
    plan = f"{size:g} m dia" if circular else f"{size:g} x {inp.breadth_m:g} m"
    key_results = [
        {"label": f"Design flow of the pumps, {tp}", "sym": "Q_p", "value": round(q_p * 1000, 2), "unit": "L/s", "dp": 2},
        {"label": "Duty flow", "sym": "Q", "value": round(low["flow"] * 1000, 2), "unit": "L/s", "dp": 2},
        {"label": "Head of a pump at the duty", "sym": "H", "value": round(low["head"], 2), "unit": "m", "dp": 2},
        {"label": "Motor", "sym": "P_m", "value": motor, "unit": "kW", "dp": _dp(motor)},
        {"label": "Wet well", "sym": "", "value": f"{plan}, {depth:.2f} m deep", "unit": "", "dp": 0},
        {"label": f"Detention at the average flow, {t0}", "sym": "t", "value": round(detention, 1), "unit": "min", "dp": 1},
        {"label": "Velocity in the main, one pump", "sym": "v_1", "value": round(alone["velocity"], 2), "unit": "m/s", "dp": 2},
    ]

    def r9(x: float | None) -> float | None:
        return None if x is None else round(x, 9)

    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c_ in checks if c_.ok), "checks_total": len(checks), "max_utilisation": None,
        "key_results": key_results,
        "data": {
            "pumps_year": tp, "design_flow": r9(q_p), "average_flow": r9(q_ap), "pump_flow": r9(q_pd),
            "top_level": r9(twl), "starts": [r9(z) for z in starts], "lowest_level": r9(lwl), "floor": r9(floor), "depth": r9(depth),
            "static_lowest": r9(static["lowest"]), "static_highest": r9(static["highest"]), "main_loss": r9(h_m),
            "best_flow": r9(q_b), "best_head": h_b, "best_efficiency": r9(eta_b),
            "points": [{k_: (r9(v_) if isinstance(v_, float) else v_) for k_, v_ in p.items()} for p in points],
            "duty_flow": r9(low["flow"]), "duty_head": r9(low["head"]), "lead_flow": r9(q_1),
            "cycle_volume": r9(v_cycle), "size": r9(size), "area": r9(area), "band_volume": r9(v_band), "cycle_min": r9(cycle),
            "effective_volume": r9(v_eff), "detention_min": r9(detention),
            "greatest_power": r9(p_max), "motor_kw": motor, "wave_speed": r9(a), "surge": r9(dh), "surge_used": r9(used),
            "working_head": r9(p_w), "energy_pumps": k_e, "energy_kwh_ml": r9(e_mean), "energy_kwh_day": r9(e_day), "energy_cost": r9(cost),
        },
        "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": charts,
    }


def _charts(inp: StationInput, n: int, tp: int, qs: list[float], hs: list[float], q_p: float, static: dict[str, float], main_loss: Any,
            pipework_loss: Any, points: list[dict[str, Any]], v_band: float, q_1: float, t_min: float, q_a0: float,
            q_ap: float) -> list[dict[str, Any]]:
    """The head and flow of the pumps and the system; the lead pump's cycle against the inflow. One axis and one unit each."""
    q_end = qs[-1]
    x_max = max([n * q_end] + [p["flow"] for p in points])
    steps = 24
    system = {lv: [[round(x_max * i / steps * 1000, 3), round(static[lv] + main_loss(x_max * i / steps), 3)] for i in range(steps + 1)]
              for lv in LEVELS}

    def net(k: int) -> list[list[float]]:
        return [[round(k * q * 1000, 3), round(h - pipework_loss(q), 3)] for q, h in zip(qs, hs, strict=True)]

    head_series: list[dict[str, Any]] = [
        {"name": "System, the wet well at its lowest", "kind": "line", "slot": 1, "points": system["lowest"]},
        {"name": "System, the wet well at its top water level", "kind": "line", "slot": 1, "dashed": True, "points": system["highest"]},
        {"name": "One pump", "kind": "line", "slot": 2, "points": net(1)},
    ]
    if n > 1:
        head_series.append({"name": f"{n} pumps in parallel", "kind": "line", "slot": 3, "points": net(n)})
    flowing = [p for p in points if p["flows"]]
    head_series.append({"name": "Operating points", "kind": "point", "ink": "strong",
                        "points": [[round(p["flow"] * 1000, 3), round(p["static"] + p["main_loss"], 3)] for p in flowing],
                        "labels": [f"{p['running']} at {p['level']}" for p in flowing],
                        "label_sides": ["left" if p["level"] == "lowest" else "right" for p in flowing]})
    head_series.append({"name": "Design flow of the pumps", "kind": "point", "ink": "muted",
                        "points": [[round(q_p * 1000, 3), round(static["lowest"] + main_loss(q_p), 3)]], "labels_left": True})
    charts: list[dict[str, Any]] = [{
        "id": "head", "title": f"Head and flow, {inp.mark}",
        "x": {"label": "Flow", "unit": "L/s"}, "y": {"label": "Head", "unit": "m"},
        "series": head_series,
        "note": "The pumps' curves are net of the losses in their own pipework; the system's is the static head and the main's losses. "
                "Each operating point is labelled with the pumps running and the water's level: at its lowest to the left, at its top "
                "water level to the right.",
    }]
    if q_1 > 0:
        def cycle(q_in: float) -> float:
            """Minutes between the lead pump's starts at an inflow: the time its band takes to fill, and to empty with the pump running."""
            return (v_band / q_in + v_band / (q_1 - q_in)) / 60.0

        fracs = [0.1 + 0.8 * i / 32 for i in range(33)]
        marks = [(q, name) for q, name in ((q_a0, f"Average, {inp.first_year}"), (q_ap, f"Average, {tp}")) if 0 < q < q_1]
        charts.append({
            "id": "cycle", "title": f"Cycle of the lead pump, {inp.mark}",
            "x": {"label": "Inflow", "unit": "L/s"}, "y": {"label": "Cycle time", "unit": "min"},
            "series": [
                {"name": "Time between the lead pump's starts", "kind": "line", "slot": 1,
                 "points": [[round(f * q_1 * 1000, 3), round(cycle(f * q_1), 3)] for f in fracs]},
                {"name": f"Least allowed, {inp.starts_per_hour:g} starts an hour", "kind": "line", "ink": "muted", "dashed": True,
                 "points": [[round(0.1 * q_1 * 1000, 3), round(t_min, 3)], [round(0.9 * q_1 * 1000, 3), round(t_min, 3)]]},
                {"name": "Inflows", "kind": "point", "ink": "strong", "points": [[round(q * 1000, 3), round(cycle(q), 3)] for q, _ in marks],
                 "labels": [name for _, name in marks]},
            ],
            "note": "The cycle time, between the lead pump's starts, is the time its band takes to fill at the inflow and to empty with "
                    "the pump running: least at half the pump's flow, where the band's volume is set. Above the pump's flow the next pump "
                    "starts.",
        })
    return charts
