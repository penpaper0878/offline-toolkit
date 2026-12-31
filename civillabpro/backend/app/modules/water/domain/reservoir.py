"""Service reservoir (ground or elevated) or clear water sump of a water supply scheme: its capacity, plan and levels, to the CPHEEO
Manual on Water Supply and Treatment.

* the day's demand at the design year, from the stages entered or taken from a saved water demand; Table 2.1 designs service
  reservoirs and the clear water reservoirs at the head works for 15 years (interpretation 264);
* the balancing storage, by the mass curve of the inflow (the hours the reservoir is filled, at a steady rate) against the outflow
  (the demand through the day as factors of the average or, for a sump, the hours of pumping), or as hours of the day's demand
  (interpretations 265, 266);
* a fire reserve, the fire flow for some hours (a third of the day's provision for 8 hours), and a reserve for a breakdown
  (interpretation 267);
* the plan: the capacity in equal compartments of a depth entered, circular or rectangular, sized or entered and checked, with the
  dead storage below the outlet and the free board above the full supply level (interpretation 268);
* the levels: the lowest water level against the level the critical point of the zone needs (its ground, the residual head for
  the storeys served and the losses to it), and an elevated reservoir's staging (interpretation 269).

The manual's clause numbers for storage are not confirmed: its values are cited to the manual as a whole (D53).

Worked example (the defaults): Sahyadri Nagar's master balancing reservoir, a ground service reservoir on the hill the rising main
climbs (WAT-010), for the water demand's 24.803 MLD in 2043, 15 years after 2028. The main pumps for 20 hours, stopping from 18:00
to 22:00; the town draws by an illustrative pattern peaking at 2.5 times the average from 06:00 to 08:00. The mass curve's greatest
surplus is 4547 m3 at 06:00 and its greatest deficit 1447 m3 at 22:00: 5994 m3 of balancing storage, 24.2 per cent of the day's
demand. With 411 m3 of fire reserve, 6405 m3 is needed: two compartments 32.7 m by 21.8 m, 4.5 m deep, hold 6416 m3. On a floor at
605.2 m with 0.3 m of dead depth, the lowest water level is 605.5 m and the full supply level 610.0 m, the main's delivery; the critical
point of the town (ground 575.0 m, two storeys, 12 m of losses) needs 599.0 m.
tests/handcheck/check_reservoir.py reproduces the results independently.

Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engineering import cpheeo
from app.engineering.trace import CalcSheet

ELEMENT_TYPE = "service_reservoir"
ENGINE_VERSION = "1.0.0"
REF = cpheeo.CODE
CODE_BASIS = (REF,)

KIND_LABELS = {"gsr": "Ground service reservoir (GSR)", "esr": "Elevated service reservoir (ESR)", "sump": "Clear water sump"}
METHOD_LABELS = {"mass_curve": "Mass curve of the inflow and outflow", "hours": "Hours of the day's demand"}
SHAPE_LABELS = {"rectangular": "Rectangular", "circular": "Circular"}
IMPORT_STAGES = {"element_type": "water_demand", "title": "Water demand",
                 "columns": {"year": "years", "demand_mld": "average_mld", "fire_kld": "fire_kld"}, "note": "demand_source"}

Kind = Literal["gsr", "esr", "sump"]
Method = Literal["mass_curve", "hours"]
Shape = Literal["rectangular", "circular"]

_SERVICE, _SUMP, _ESR = {"kind": ["gsr", "esr"]}, {"kind": "sump"}, {"kind": "esr"}


def _f(default: Any, title: str, group: str, unit: str = "", labels: dict[str, str] | None = None, year: bool = False,
       show_if: dict[str, Any] | None = None, blank: str | None = None, import_from: dict[str, Any] | None = None, **kw: Any) -> Any:
    """A field with the property grid's metadata."""
    extra: dict[str, Any] = {"group": group, "unit": unit}
    for key, value in (("labels", labels), ("show_if", show_if), ("blank", blank), ("import_from", import_from)):
        if value:
            extra[key] = value
    if year:
        extra["year"] = True
    return Field(default, title=title, json_schema_extra=extra, **kw)


class StageRow(BaseModel):
    """The day's demand and fire provision in one year."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    year: int = _f(2043, "Year", "Demand", year=True, ge=1900, le=2200)
    demand_mld: float = _f(10.0, "Demand", "Demand", "MLD", gt=0, le=20_000)
    fire_kld: float = _f(0.0, "Fire provision", "Demand", "kL/d", ge=0, le=1_000_000,
                         description="The day's fire demand of the water demand; held in part in the service reservoirs")


class PeriodRow(BaseModel):
    """Hours of the day when water flows at a steady rate, from one hour to another (0 to 24)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    start_h: float = _f(0.0, "From", "Inflow and outflow", "h", ge=0, le=24)
    end_h: float = _f(24.0, "To", "Inflow and outflow", "h", ge=0, le=24)


class PatternRow(BaseModel):
    """The demand through part of the day, as a factor of the day's average rate."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    start_h: float = _f(0.0, "From", "Inflow and outflow", "h", ge=0, le=24)
    end_h: float = _f(24.0, "To", "Inflow and outflow", "h", ge=0, le=24)
    factor: float = _f(1.0, "Factor", "Inflow and outflow", ge=0, le=10, description="Of the day's average rate")


_STAGES = ((2028, 20.018, 1100.414), (2043, 24.803, 1232.14), (2058, 30.423, 1370.861))
_INFLOW = ((0.0, 18.0), (22.0, 24.0))  # the rising main pumps for 20 hours, stopped in the evening's peak tariff
# An illustrative pattern of a town supplied all day: low at night, the morning's peak at the demand's peak factor, the evening's
# lower and longer. The factors average 1.
_PATTERN = ((0, 4, 0.3), (4, 6, 0.8), (6, 8, 2.5), (8, 10, 1.6), (10, 12, 1.1), (12, 17, 0.7), (17, 20, 1.5), (20, 22, 0.9), (22, 24, 0.5))


class ReservoirInput(BaseModel):
    """Everything the service reservoir reads. Volumes in m3, levels and depths in metres, demand in MLD, hours of the day 0 to 24."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("Sahyadri Nagar MBR", "Reservoir", "Scheme", min_length=1, max_length=40)
    kind: Kind = _f("gsr", "Kind", "Scheme", labels=KIND_LABELS)
    stages: list[StageRow] = _f([StageRow(year=y, demand_mld=q, fire_kld=f) for y, q, f in _STAGES], "Demand", "Demand",
                                min_length=1, max_length=6, import_from=IMPORT_STAGES,
                                description="The day's demand and fire provision at each stage, in order of the years")
    demand_source: str = _f("Water demand Sahyadri Nagar", "Source of the demand", "Demand", max_length=120,
                            description="The water demand the figures are from, recorded on the sheet; filled when they are taken from one")
    design_year: int = _f(2043, "Design year", "Demand", year=True, ge=1900, le=2200,
                          description="The year the capacity is for, within the stages: Table 2.1 gives 15 years from the first")
    max_day_factor: float = _f(1.0, "Maximum day factor", "Demand", ge=1, le=3,
                               description="1.0 balances the average day, as is common to the manual; more for a maximum day")
    inflow: list[PeriodRow] = _f([PeriodRow(start_h=a, end_h=b) for a, b in _INFLOW], "Hours of inflow", "Inflow and outflow",
                                 min_length=1, max_length=8,
                                 description="When the reservoir is filled at a steady rate (the main pumping, or a sump's treatment "
                                             "works), in order; a period over midnight is two, to 24 and from 0")
    pattern: list[PatternRow] = _f([PatternRow(start_h=a, end_h=b, factor=k) for a, b, k in _PATTERN], "Demand through the day",
                                   "Inflow and outflow", show_if=_SERVICE, min_length=1, max_length=24,
                                   description="From 0 to 24 h, each period from where the last ended, as factors of the average; "
                                               "illustrative in the worked example")
    pumping: list[PeriodRow] = _f([PeriodRow(start_h=a, end_h=b) for a, b in _INFLOW], "Hours of pumping out", "Inflow and outflow",
                                  show_if=_SUMP, min_length=1, max_length=8,
                                  description="When the pumps draw from the sump at a steady rate, in order")
    method: Method = _f("mass_curve", "Balancing storage by", "Storage", labels=METHOD_LABELS)
    balancing_hours: float = _f(cpheeo.BALANCING_HOURS, "Balancing storage", "Storage", "h", show_if={"method": "hours"}, gt=0, le=24,
                                description="Hours of the day's demand; 8 is a third of it, as commonly taken")
    fire_hours: float = _f(cpheeo.FIRE_RESERVE_HOURS, "Fire reserve", "Storage", "h", show_if=_SERVICE, ge=0, le=24,
                           description="Hours of the fire flow held; 8 is a third of the day's provision, as commonly taken")
    breakdown_hours: float = _f(0.0, "Reserve for a breakdown", "Storage", "h", ge=0, le=24,
                                description="Hours of the day's average demand held against a failure of the supply")
    shape: Shape = _f("rectangular", "Shape", "Plan", labels=SHAPE_LABELS)
    compartments: int = _f(2, "Compartments", "Plan", ge=1, le=4,
                           description="Of equal capacity, so one can be emptied and cleaned while the others serve")
    depth_m: float = _f(4.5, "Depth of water", "Plan", "m", gt=0.5, le=15,
                        description="From the lowest water level (the outlet) to the full supply level")
    dead_m: float = _f(0.3, "Dead depth below the outlet", "Plan", "m", ge=0, le=2)
    freeboard_m: float = _f(0.3, "Free board", "Plan", "m", ge=0, le=2, description="Above the full supply level, to the roof")
    ratio: float = _f(1.5, "Length to width", "Plan", show_if={"shape": "rectangular"}, ge=1, le=4,
                      description="Of a compartment, for the plan sized")
    diameter_m: float | None = _f(None, "Diameter", "Plan", "m", show_if={"shape": "circular"}, blank="sized", gt=1, le=150,
                                  description="Of a compartment; blank: the least for the capacity, to 0.1 m")
    length_m: float | None = _f(None, "Length", "Plan", "m", show_if={"shape": "rectangular"}, blank="sized", gt=1, le=300,
                                description="Of a compartment; blank: sized with the width")
    width_m: float | None = _f(None, "Width", "Plan", "m", show_if={"shape": "rectangular"}, blank="sized", gt=1, le=300)
    ground_m: float = _f(606.0, "Ground at the site", "Levels", "m", ge=-500, le=9000)
    floor_m: float | None = _f(605.2, "Floor level", "Levels", "m", blank="by the critical point (ESR) or the ground", ge=-500, le=9000,
                               description="The top of the floor; an ESR's blank gives the least staging for the critical point")
    critical_ground_m: float = _f(575.0, "Ground at the critical point", "Levels", "m", show_if=_SERVICE, ge=-500, le=9000,
                                  description="The point of the zone served that needs the highest water level: high, far, or both")
    storeys: int = _f(2, "Storeys served", "Levels", show_if=_SERVICE, ge=1, le=3,
                      description="For the least residual head: 7, 12 or 17 m for 1, 2 or 3 storeys")
    residual_m: float | None = _f(None, "Residual head", "Levels", "m", show_if=_SERVICE, blank="by storeys", ge=0, le=100)
    losses_m: float = _f(12.0, "Losses to the critical point", "Levels", "m", show_if=_SERVICE, ge=0, le=200,
                         description="In the distribution system at the peak, from the network's analysis or an estimate")

    @model_validator(mode="after")
    def _consistent(self) -> ReservoirInput:
        years = [r.year for r in self.stages]
        if any(b <= a for a, b in zip(years, years[1:], strict=False)):
            raise ValueError("Enter the demand in order of the years, one for each year.")
        if not years[0] <= self.design_year <= years[-1]:
            raise ValueError(f"The design year must lie within the stages, {years[0]} to {years[-1]}: take or enter stages that span it.")
        for name, rows in (("hours of inflow", self.inflow), ("hours of pumping out", self.pumping)):
            if any(r.end_h <= r.start_h for r in rows) or any(b.start_h < a.end_h for a, b in zip(rows, rows[1:], strict=False)):
                raise ValueError(f"Enter the {name} in order, each from its start to its end within the day (0 to 24) and without "
                                 "overlaps; a period over midnight is two, to 24 and from 0.")
        p = self.pattern
        if p[0].start_h != 0 or p[-1].end_h != 24 or any(r.end_h <= r.start_h for r in p) \
                or any(b.start_h != a.end_h for a, b in zip(p, p[1:], strict=False)):
            raise ValueError("Enter the demand through the day from 0 to 24 h, each period starting where the last ended.")
        if sum(r.factor * (r.end_h - r.start_h) for r in p) <= 0:
            raise ValueError("The factors of the demand through the day cannot all be nought.")
        if (self.length_m is None) != (self.width_m is None):
            raise ValueError("Enter both the length and the width of a compartment, or neither.")
        return self


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def _clock(t: float) -> str:
    """An hour of the day as a time, 6.5 as 06:30."""
    m = round(t * 60)
    return f"{m // 60:02d}:{m % 60:02d}"


def _up(x: float, step: float = 0.1) -> float:
    """Rounded up to the step (0.1 m), a whisker of rounding noise forgiven."""
    return round(math.ceil(x / step - 1e-9) * step, 9)


def _between(stages: list[StageRow], t: int, attr: str) -> tuple[float, str]:
    """A stage figure in year t, straight between the stages either side, with the working."""
    for a, b in zip(stages, stages[1:], strict=False):
        if a.year < t < b.year:
            fa, fb = getattr(a, attr), getattr(b, attr)
            return fa + (fb - fa) * (t - a.year) / (b.year - a.year), f"{fa:g} + ({fb:g} - {fa:g}) x ({t} - {a.year}) / ({b.year} - {a.year})"
    s = next(s for s in stages if s.year == t)
    return getattr(s, attr), f"the stage of {t}"


def _periods(rows: list[PeriodRow]) -> str:
    return ", ".join(f"{_clock(r.start_h)} to {_clock(r.end_h)}" for r in rows)


def _integral(segments: list[tuple[float, float, float]], t: float) -> float:
    """The volume to hour t of flows at steady rates (from, to, m3/h)."""
    return sum(rate * (min(b, t) - a) for a, b, rate in segments if t > a)


def _rate(segments: list[tuple[float, float, float]], t0: float, t1: float) -> float:
    """The steady rate between two breakpoints t0 < t1, m3/h."""
    mid = (t0 + t1) / 2
    return sum(rate for a, b, rate in segments if a <= mid < b)


def design_service_reservoir(inp: ReservoirInput) -> dict[str, Any]:
    sheet = CalcSheet()
    service = inp.kind in ("gsr", "esr")
    esr = inp.kind == "esr"
    stages = inp.stages
    t = inp.design_year

    # Demand
    sheet.section("Demand")
    sheet.step("Interpretation 264", "Source of the demand", "", "", inp.demand_source.strip() or "Entered", "")
    for s in stages:
        sheet.step("Input", f"Demand in {s.year}", "D", "", s.demand_mld, "MLD", 3)
    sheet.step("Input", "Design year", "t", "", f"{t}", "")
    if len(stages) > 1:
        component, period = cpheeo.DESIGN_PERIODS["reservoirs"]
        sheet.step(f"{REF}, Table 2.1", "Component designed for", "", "", component, "")
        sheet.check("design_period", f"{REF}, Table 2.1", f"Design period from the first stage, {stages[0].year}, not less than Table 2.1's",
                    "t - t_0", t - stages[0].year, ">=", "Table 2.1", period, "years", 0, ratio=False)
    mld, how = _between(stages, t, "demand_mld")
    day = mld * inp.max_day_factor * 1000.0  # m3 a day
    sheet.step("Interpretation 264", f"Demand in {t}", "D_t", how, mld, "MLD", 3)
    sheet.step("Interpretation 264", "The day's demand balanced", "D = k_d D_t 10^3", f"{inp.max_day_factor:g} x {_n(mld, 3)} x 10^3", day, "m3", 0)
    fire = 0.0
    if service:
        fire, how_f = _between(stages, t, "fire_kld")
        sheet.step("Interpretation 267", f"Fire provision in {t}", "F", how_f, fire, "kL/d", 1)

    # Inflow and outflow
    sheet.section("Inflow and outflow")
    h_in = sum(r.end_h - r.start_h for r in inp.inflow)
    q_in = day / h_in
    sheet.step("Input", "Hours of inflow", "", "", _periods(inp.inflow), "")
    sheet.step("Interpretation 265", "Inflow, the day's demand in its hours", "q_i = D / h_i", f"{_n(day, 0)} / {h_in:g}", q_in, "m3/h", 1)
    inflow = [(r.start_h, r.end_h, q_in) for r in inp.inflow]
    mean = 1.0
    peak = 1.0
    if service:
        mean = sum(r.factor * (r.end_h - r.start_h) for r in inp.pattern) / 24.0
        for r in inp.pattern:
            sheet.step("Input", f"Demand {_clock(r.start_h)} to {_clock(r.end_h)}, a factor of the average", "k", "", r.factor, "", 2)
        sheet.step("Interpretation 265", "Mean of the factors over the day", "m = sum k dt / 24",
                   "(" + " + ".join(f"{r.factor:g} x {r.end_h - r.start_h:g}" for r in inp.pattern) + ") / 24", mean, "", 3)
        peak = max(r.factor for r in inp.pattern) / mean
        sheet.step("Interpretation 265", "Peak of the demand through the day", "k_h = k_max / m", f"{max(r.factor for r in inp.pattern):g} / {mean:.3f}",
                   peak, "", 2)
        outflow = [(r.start_h, r.end_h, r.factor / mean * day / 24.0) for r in inp.pattern]
        h_out = 24.0
    else:
        h_out = sum(r.end_h - r.start_h for r in inp.pumping)
        sheet.step("Input", "Hours of pumping out", "", "", _periods(inp.pumping), "")
        sheet.step("Interpretation 265", "Outflow, the day's demand in its hours", "q_o = D / h_o", f"{_n(day, 0)} / {h_out:g}", day / h_out, "m3/h", 1)
        outflow = [(r.start_h, r.end_h, day / h_out) for r in inp.pumping]

    # Balancing storage, by the mass curve: the flows are steady between breakpoints, so the surplus is straight between them
    bounds = sorted({0.0, 24.0, *(x for a, b, _ in inflow + outflow for x in (a, b))})
    points = []
    for x in bounds:
        i, o = _integral(inflow, x), _integral(outflow, x)
        points.append({"t": x, "inflow": i, "outflow": o, "surplus": i - o})
    hi = max(points, key=lambda p: p["surplus"])
    lo = min(points, key=lambda p: p["surplus"])
    mass = hi["surplus"] - lo["surplus"]
    sheet.section("Balancing storage")
    if inp.method == "mass_curve":
        for p in points:
            sheet.step("Interpretation 265", f"At {_clock(p['t'])}: inflow and outflow since 00:00, the surplus", "S = I - O",
                       f"{_n(p['inflow'], 0)} - {_n(p['outflow'], 0)}", p["surplus"], "m3", 0)
        sheet.step("Interpretation 265", f"Greatest surplus, at {_clock(hi['t'])}", "S_max", "", hi["surplus"], "m3", 0)
        sheet.step("Interpretation 265", f"Least surplus, the greatest deficit, at {_clock(lo['t'])}", "S_min", "", lo["surplus"], "m3", 0)
        balancing = mass
        sheet.step("Interpretation 265", "Balancing storage", "V_b = S_max - S_min", f"{_n(hi['surplus'], 0)} - ({_n(lo['surplus'], 0)})",
                   balancing, "m3", 0)
    else:
        balancing = day * inp.balancing_hours / 24.0
        sheet.step("Interpretation 266", f"Balancing storage, {inp.balancing_hours:g} hours of the day's demand", "V_b = D t_b / 24",
                   f"{_n(day, 0)} x {inp.balancing_hours:g} / 24", balancing, "m3", 0)
    sheet.step("Interpretation 265" if inp.method == "mass_curve" else "Interpretation 266", "Balancing storage, a share of the day's demand",
               "V_b / D", f"{_n(balancing, 0)} / {_n(day, 0)}", 100 * balancing / day, "%", 1)

    # Reserves and the capacity
    sheet.section("Reserves and capacity")
    v_fire = fire * inp.fire_hours / 24.0 if service else 0.0
    v_break = day * inp.breakdown_hours / 24.0
    if service:
        sheet.step("Interpretation 267", f"Fire reserve: the fire flow for {inp.fire_hours:g} hours", "V_f = F t_f / 24",
                   f"{_n(fire, 1)} x {inp.fire_hours:g} / 24", v_fire, "m3", 0)
    if inp.breakdown_hours:
        sheet.step("Interpretation 267", f"Reserve for a breakdown, {inp.breakdown_hours:g} hours of the day's demand", "V_e = D t_e / 24",
                   f"{_n(day, 0)} x {inp.breakdown_hours:g} / 24", v_break, "m3", 0)
    need = balancing + v_fire + v_break
    sheet.step("Interpretation 267", "Capacity required, between the lowest and full supply levels", "V = V_b + V_f + V_e",
               f"{_n(balancing, 0)} + {_n(v_fire, 0)} + {_n(v_break, 0)}", need, "m3", 0)
    if need <= 0:
        return _stopped(sheet, "The capacity required is nothing: the inflow and the outflow keep pace through the day and no reserve is "
                               "entered. Enter the hours of each as they run, or a reserve for a breakdown.")

    # Plan
    sheet.section("Plan")
    n, depth = inp.compartments, inp.depth_m
    area_req = need / (n * depth)
    sheet.step("Input", "Compartments, of equal capacity", "n", "", n, "", 0)
    sheet.step("Input", "Depth of water, the lowest to the full supply level", "H", "", depth, "m", 2)
    sheet.step("Interpretation 268", "Area of a compartment required", "A = V / (n H)", f"{_n(need, 0)} / ({n} x {depth:g})", area_req, "m^2", 1)
    if inp.shape == "circular":
        d_req = math.sqrt(4 * area_req / math.pi)
        sheet.step("Interpretation 268", "Diameter required", "D_r = sqrt(4 A / pi)", f"sqrt(4 x {_n(area_req, 1)} / pi)", d_req, "m", 2)
        dia = _up(d_req) if inp.diameter_m is None else inp.diameter_m
        sheet.step("Interpretation 268" if inp.diameter_m is None else "Input", "Diameter adopted" + (", to 0.1 m above" if inp.diameter_m is None else ""),
                   "D", "", dia, "m", 1)
        area = math.pi * dia * dia / 4
        dims = {"diameter": dia}
        sheet.step("Interpretation 268", "Area of a compartment", "A_p = pi D^2 / 4", f"pi x {dia:g}^2 / 4", area, "m^2", 1)
    else:
        if inp.length_m is None:
            b_req = math.sqrt(area_req / inp.ratio)
            sheet.step("Interpretation 268", f"Width required, the length {inp.ratio:g} times it", "B_r = sqrt(A / r)",
                       f"sqrt({_n(area_req, 1)} / {inp.ratio:g})", b_req, "m", 2)
            width = _up(b_req)
            sheet.step("Interpretation 268", "Width adopted, to 0.1 m above", "B", "", width, "m", 1)
            length = _up(area_req / width)
            sheet.step("Interpretation 268", "Length adopted, to 0.1 m above", "L >= A / B", f"{_n(area_req, 1)} / {width:g}", length, "m", 1)
        else:
            width, length = inp.width_m, inp.length_m
            assert width is not None
            sheet.step("Input", "Length of a compartment", "L", "", length, "m", 1)
            sheet.step("Input", "Width of a compartment", "B", "", width, "m", 1)
        area = length * width
        dims = {"length": length, "width": width}
        sheet.step("Interpretation 268", "Area of a compartment", "A_p = L B", f"{length:g} x {width:g}", area, "m^2", 1)
    provided = n * area * depth
    sheet.step("Interpretation 268", "Capacity provided", "V_p = n A_p H", f"{n} x {_n(area, 1)} x {depth:g}", provided, "m3", 0)
    sheet.check("capacity", "Interpretation 268", "Capacity provided not less than required", "V_p", provided, ">=", "V", need, "m3", 0)
    dead = n * area * inp.dead_m
    sheet.step("Interpretation 268", "Dead storage below the outlet", "V_d = n A_p d", f"{n} x {_n(area, 1)} x {inp.dead_m:g}", dead, "m3", 0)
    sheet.step("Interpretation 268", "Depth overall, the dead depth, the water and the free board", "h = d + H + f",
               f"{inp.dead_m:g} + {depth:g} + {inp.freeboard_m:g}", inp.dead_m + depth + inp.freeboard_m, "m", 2)
    held = provided / day * 24.0
    sheet.step("Interpretation 268", "Time the day's demand would take to draw the capacity provided", "t_r = 24 V_p / D",
               f"24 x {_n(provided, 0)} / {_n(day, 0)}", held, "h", 1)

    # Levels
    sheet.section("Levels")
    need_lwl = None
    if service:
        residual = cpheeo.residual_head(inp.storeys) if inp.residual_m is None else inp.residual_m
        sheet.step(REF if inp.residual_m is None else "Input",
                   f"Least residual head, {inp.storeys} storey{'s' if inp.storeys > 1 else ''}" if inp.residual_m is None else "Residual head",
                   "p_r", "", residual, "m", 1)
        sheet.step("Input", "Losses to the critical point, at the peak", "h_l", "", inp.losses_m, "m", 2)
        need_lwl = inp.critical_ground_m + residual + inp.losses_m
        sheet.step("Interpretation 269", "Lowest water level needed", "z_r = z_c + p_r + h_l",
                   f"{_n(inp.critical_ground_m)} + {_n(residual)} + {_n(inp.losses_m)}", need_lwl, "m", 2)
    sheet.step("Input", "Ground at the site", "z_g", "", inp.ground_m, "m", 2)
    low_ground = False
    if inp.floor_m is not None:
        floor = inp.floor_m
        sheet.step("Input", "Floor level", "z_f", "", floor, "m", 2)
    elif esr and need_lwl is not None:
        floor = _up(need_lwl - inp.dead_m)
        sheet.step("Interpretation 269", "Floor level, the least for the critical point, to 0.1 m above", "z_f >= z_r - d",
                   f"{_n(need_lwl)} - {inp.dead_m:g}", floor, "m", 2)
        if floor < inp.ground_m:
            low_ground = True
            floor = inp.ground_m
            sheet.step("Interpretation 269", "Floor level, at the ground: the site is high enough", "z_f = z_g", "", floor, "m", 2)
    else:
        floor = inp.ground_m
        sheet.step("Interpretation 269", "Floor level, at the ground", "z_f = z_g", "", floor, "m", 2)
    lwl = floor + inp.dead_m
    fsl = lwl + depth
    top = fsl + inp.freeboard_m
    sheet.step("Interpretation 269", "Lowest water level, at the outlet", "z_l = z_f + d", f"{_n(floor)} + {inp.dead_m:g}", lwl, "m", 2)
    sheet.step("Interpretation 269", "Full supply level", "z_s = z_l + H", f"{_n(lwl)} + {depth:g}", fsl, "m", 2)
    sheet.step("Interpretation 269", "Underside of the roof", "z_l + H + f", f"{_n(fsl)} + {inp.freeboard_m:g}", top, "m", 2)
    staging = floor - inp.ground_m
    if esr:
        sheet.step("Interpretation 269", "Staging, the ground to the floor", "h_s = z_f - z_g", f"{_n(floor)} - {_n(inp.ground_m)}", staging, "m", 2)
    if need_lwl is not None:
        sheet.check("residual", "Interpretation 269", "Lowest water level gives the residual head at the critical point", "z_l", lwl, ">=",
                    "z_r", need_lwl, "m", 2, ratio=False)

    # Notes
    if service and abs(mean - 1.0) > 1e-9:
        sheet.flag("info", f"The factors of the demand through the day average {mean:.3f}; they are scaled to average 1, so the day's "
                           "outflow is the day's demand (interpretation 265).")
    if inp.method == "hours":
        sheet.flag("info", f"The balancing storage is taken as {inp.balancing_hours:g} hours of the day's demand; the mass curve of the "
                           f"hours entered gives {mass:.0f} m3, {100 * mass / day:.1f} per cent of it (interpretation 266).")
    if service:
        sheet.flag("info", "The demand through the day of the worked example is illustrative: enter the town's own, from records of its "
                           "supply or a similar town's, before adopting the capacity (interpretation 265).")
    if len(stages) == 1:
        sheet.flag("info", "With one stage, the design period is not checked against Table 2.1: enter the first stage's demand too.")
    if low_ground:
        sheet.flag("info", "The site is high enough for the critical point without staging: a ground service reservoir would serve "
                           "(interpretation 269).")
    if inp.kind == "sump":
        sheet.flag("info", "A sump holds no fire reserve: the fire reserve is held in the service reservoirs (interpretation 267).")

    # Charts
    hours = [0, 3, 6, 9, 12, 15, 18, 21, 24]
    out_name = "Demand" if service else "Pumping out"
    in_name = "Pumping in" if service else "Inflow"

    def steps(segments: list[tuple[float, float, float]]) -> list[list[float]]:
        pts: list[list[float]] = []
        for a, b in zip(bounds, bounds[1:], strict=False):
            r = round(_rate(segments, a, b), 3)
            pts += [[a, r], [b, r]]
        return pts

    charts = [
        {
            "id": "flows", "title": f"Inflow and outflow through the day, {inp.mark}",
            "x": {"label": "Hour of the day", "unit": "h", "ticks": hours}, "y": {"label": "Rate", "unit": "m³/h"},
            "series": [
                {"name": in_name, "kind": "line", "ink": "strong", "points": steps(inflow)},
                {"name": out_name, "kind": "line", "slot": 1, "points": steps(outflow)},
            ],
            "note": f"The day's demand of {t}, {day:.0f} m3: what comes in above what goes out fills the reservoir, and the reverse empties it.",
        },
        {
            "id": "mass", "title": f"Mass curve, {inp.mark}",
            "x": {"label": "Hour of the day", "unit": "h", "ticks": hours}, "y": {"label": "Volume", "unit": "m³"},
            "series": [
                {"name": in_name, "kind": "line", "ink": "strong", "points": [[p["t"], round(p["inflow"], 3)] for p in points]},
                {"name": out_name, "kind": "line", "slot": 1, "points": [[p["t"], round(p["outflow"], 3)] for p in points]},
            ],
            "note": f"The volumes since 00:00. The greatest surplus, {hi['surplus']:.0f} m3 at {_clock(hi['t'])}, and the greatest deficit, "
                    f"{-lo['surplus']:.0f} m3 at {_clock(lo['t'])}: {mass:.0f} m3 to balance them.",
        },
    ]

    checks = sheet.checks()
    ok = sheet.all_ok()
    dim_results = ([{"label": "Diameter", "sym": "D", "value": dims["diameter"], "unit": "m", "dp": 1}] if inp.shape == "circular" else
                   [{"label": "Length", "sym": "L", "value": dims["length"], "unit": "m", "dp": 1},
                    {"label": "Width", "sym": "B", "value": dims["width"], "unit": "m", "dp": 1}])
    key_results = [
        {"label": "Capacity required", "sym": "V", "value": round(need, 0), "unit": "m3", "dp": 0},
        {"label": "Capacity provided", "sym": "V_p", "value": round(provided, 0), "unit": "m3", "dp": 0},
        {"label": "Balancing, of the day's demand", "sym": "V_b / D", "value": round(100 * balancing / day, 1), "unit": "%", "dp": 1},
        *dim_results,
        {"label": "Full supply level", "sym": "z_s", "value": round(fsl, 2), "unit": "m", "dp": 2},
        *([{"label": "Staging", "sym": "h_s", "value": round(staging, 2), "unit": "m", "dp": 1}] if esr else []),
    ]
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok), "checks_total": len(checks), "max_utilisation": None,
        "key_results": key_results,
        "data": {
            "kind": inp.kind, "shape": inp.shape, "ground": round(inp.ground_m, 6), "design_year": t, "demand_mld": round(mld, 9),
            "day_m3": round(day, 6), "fire_kld": round(fire, 6),
            "inflow_hours": h_in, "outflow_hours": h_out, "pattern_mean": round(mean, 9), "pattern_peak": round(peak, 9),
            "mass_curve": [{k: round(v, 6) for k, v in p.items()} for p in points], "mass_curve_storage": round(mass, 6),
            "balancing": round(balancing, 6), "fire_reserve": round(v_fire, 6), "breakdown_reserve": round(v_break, 6),
            "required": round(need, 6), "provided": round(provided, 6), "compartments": n, "area": round(area, 6), **dims,
            "dead_storage": round(dead, 6), "floor": round(floor, 6), "lwl": round(lwl, 6), "fsl": round(fsl, 6), "top": round(top, 6),
            "staging": round(staging, 6) if esr else None, "lwl_required": None if need_lwl is None else round(need_lwl, 6),
        },
        "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": charts,
    }


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped", "stop_message": message,
        "checks_passed": 0, "checks_total": 0, "max_utilisation": None, "key_results": [],
        "data": {}, "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }
