"""Transmission main of a water supply scheme, pumped or by gravity, to the CPHEEO Manual on Water Supply and Treatment.

The main carries the day's demand at the design year from its source (a clear water sump, or a reservoir high enough to feed by
gravity) to a service or balancing reservoir:

* the design flow is the demand of the last stage entered (or taken from a saved water demand), times a maximum day factor, delivered
  in the hours of pumping, or in 24 hours by gravity; the first stage's flow is the least the main carries (interpretation 258);
* the friction loss is worked by Hazen-Williams with the manual's C for the pipe material, or by Darcy-Weisbach with Colebrook-White's
  friction factor; minor losses are a share of it (interpretation 259);
* each diameter offered is worked out. A pumped main adopts the one of least present worth, the pipe's cost with the pumping plant's
  and the energy of every year of the period, discounted (interpretation 263). A gravity main adopts the least diameter whose losses
  the head available covers. Either may be entered instead;
* the velocity is checked at the design flow against its maximum and at the first stage's against its minimum (interpretation 260);
* the hydraulic gradient is drawn along the ground profile: the head above the pipe is checked against a least head and the pipe's
  working pressure (interpretation 261);
* water hammer: the wave speed of the pipe, the surge of a pump trip or valve closure by Joukowsky or Michaud, held to a figure where
  surge protection is provided; the up-surge against the pipe's pressure in a surge, the down-surge against the vapour pressure
  (interpretation 262).

The manual's clause numbers for transmission are not confirmed: its values are cited to the manual as a whole (D53).

Worked example (the defaults): Sahyadri Nagar's rising main, 4.2 km of ductile iron (C 140) from the clear water sump (lowest water
level 557.5 m) to the master balancing reservoir (full supply level 610.0 m), for the water demand's 30.423 MLD in 2058 pumped in 20
hours: 422.5 L/s. Of DN 500 to 800, DN 600 has the least present worth, 2427 lakh rupees at the illustrative rates: 1.49 m/s, 12.77 m
of losses, a pump head of 65.27 m and 375.8 kW at the design flow. A pump trip would raise 165 m of surge in the unprotected main; the
surge protection holds it to 15 m.
tests/handcheck/check_transmission.py reproduces the results independently.

Pure Python: no framework imports.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engineering import cpheeo, hydraulics
from app.engineering.trace import CalcSheet

ELEMENT_TYPE = "transmission_main"
ENGINE_VERSION = "1.0.0"
REF = cpheeo.CODE
CODE_BASIS = (REF,)

KIND_LABELS = {"pumped": "Pumped (rising main)", "gravity": "By gravity"}
FORMULA_LABELS = {"hazen_williams": "Hazen-Williams", "darcy_weisbach": "Darcy-Weisbach (Colebrook-White)"}
MATERIAL_LABELS = {k: f"{label} (C {c:g})" for k, (label, c, _, _) in cpheeo.PIPES.items()}
PROTECTION_LABELS = {"none": "None: the surge as worked", "limited": "Provided: the surge held to a figure"}
IMPORT_FLOWS = {"element_type": "water_demand", "title": "Water demand", "columns": {"year": "years", "demand_mld": "average_mld"},
                "note": "flow_source"}

Kind = Literal["pumped", "gravity"]
Formula = Literal["hazen_williams", "darcy_weisbach"]
Material = Literal["di_cml", "ci", "ms_lined", "psc", "pvc", "hdpe"]
Protection = Literal["none", "limited"]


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


_PUMPED, _GRAVITY, _HW, _DW = {"kind": "pumped"}, {"kind": "gravity"}, {"formula": "hazen_williams"}, {"formula": "darcy_weisbach"}


class FlowRow(BaseModel):
    """The day's demand the main serves in one year."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    year: int = _f(2058, "Year", "Flow", year=True, ge=1900, le=2200)
    demand_mld: float = _f(10.0, "Demand", "Flow", "MLD", gt=0, le=20_000)


class ProfileRow(BaseModel):
    """A point of the main's route: its chainage and the ground level there."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    chainage_m: float = _f(0.0, "Chainage", "Route", "m", ge=0, le=500_000)
    ground_m: float = _f(100.0, "Ground level", "Route", "m", ge=-500, le=9000)


class PipeRow(BaseModel):
    """A diameter offered, with its wall and its cost laid."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    nominal_mm: int = _f(600, "Nominal", "Diameters", "mm", ge=50, le=4000)
    internal_mm: float | None = _f(None, "Internal", "Diameters", "mm", blank="nominal", ge=40, le=4200,
                                   description="The bore the water flows in; blank: the nominal diameter")
    wall_mm: float = _f(10.0, "Wall", "Diameters", "mm", gt=0, le=300, description="For the wave speed of a surge")
    rate: float = _f(10000.0, "Rate", "Diameters", "₹/m", ge=0, le=10_000_000,
                     description="Cost of a metre laid and jointed, with earthwork; illustrative in the worked example, not a schedule of rates")


_FLOWS = ((2028, 20.018), (2043, 24.803), (2058, 30.423))
_PROFILE = ((0, 562.0), (800, 570.0), (1600, 585.0), (2400, 578.0), (3200, 596.0), (4200, 598.0))
_PIPES = ((500, 9.0, 12500.0), (600, 9.9, 16500.0), (700, 10.8, 22000.0), (800, 11.7, 27500.0))


class MainInput(BaseModel):
    """Everything the transmission main reads. Levels and heads in metres, flows in MLD, diameters in mm, costs in rupees."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("Sahyadri Nagar rising main", "Main", "Scheme", min_length=1, max_length=40)
    flows: list[FlowRow] = _f([FlowRow(year=y, demand_mld=q) for y, q in _FLOWS], "Demand served", "Flow", min_length=1, max_length=6,
                              import_from=IMPORT_FLOWS,
                              description="The day's demand at each stage, in order of the years: the last is designed for, the first gives "
                                          "the least velocity")
    flow_source: str = _f("Water demand Sahyadri Nagar", "Source of the demand", "Flow", max_length=120,
                          description="The water demand the figures are from, recorded on the sheet; filled when they are taken from one")
    max_day_factor: float = _f(1.0, "Maximum day factor", "Flow", ge=1, le=3,
                               description="1.0 carries the average daily demand, as is common to the manual; more for a maximum day")
    kind: Kind = _f("pumped", "Pumped or by gravity", "Flow", labels=KIND_LABELS)
    hours: float = _f(20.0, "Hours of pumping", "Flow", "h/day", show_if=_PUMPED, ge=1, le=24,
                      description="The day's demand is pumped in these hours")
    low_level_m: float = _f(557.5, "Water level at the start", "Levels and route", "m", ge=-500, le=9000,
                            description="The lowest water level of the sump pumped from, or of the reservoir that feeds by gravity")
    delivery_level_m: float = _f(610.0, "Water level at the delivery", "Levels and route", "m", ge=-500, le=9000,
                                 description="The full supply level of the reservoir delivered into, or its inlet")
    residual_m: float = _f(0.0, "Residual head at the delivery", "Levels and route", "m", ge=0, le=100)
    profile: list[ProfileRow] = _f([ProfileRow(chainage_m=c, ground_m=z) for c, z in _PROFILE], "Ground along the route", "Levels and route",
                                   min_length=2, max_length=40,
                                   description="Chainage and ground level from the start to the delivery, at the high and low points")
    cover_m: float = _f(1.0, "Cover over the pipe", "Levels and route", "m", ge=0, le=10)
    material: Material = _f("di_cml", "Pipe material", "Pipe", labels=MATERIAL_LABELS)
    formula: Formula = _f("hazen_williams", "Friction loss by", "Pipe", labels=FORMULA_LABELS)
    c_value: float | None = _f(None, "Hazen-Williams C", "Pipe", show_if=_HW, blank="by material", ge=40, le=160)
    roughness_mm: float | None = _f(None, "Roughness k", "Pipe", "mm", show_if=_DW, blank="by material", ge=0, le=10)
    minor_pct: float = _f(10.0, "Minor losses", "Pipe", "%", ge=0, le=50, description="Of the friction loss: bends, valves, the entry and exit")
    pipes: list[PipeRow] = _f([PipeRow(nominal_mm=d, wall_mm=e, rate=r) for d, e, r in _PIPES], "Diameters offered", "Diameters",
                              min_length=1, max_length=10, description="Smallest first. The rates of the worked example are illustrative")
    diameter_mm: int | None = _f(None, "Diameter adopted", "Diameters", "mm", blank="by cost or head", ge=50, le=4000,
                                 description="Blank: the least present worth (pumped) or the least that passes (gravity); or one of those offered")
    v_min: float = _f(cpheeo.V_MIN, "Least velocity", "Limits", "m/s", ge=0, le=3, description="At the first stage's flow")
    v_max: float = _f(cpheeo.V_MAX, "Greatest velocity", "Limits", "m/s", ge=0.3, le=6, description="At the design flow")
    min_head_m: float = _f(1.0, "Least head above the pipe", "Limits", "m", ge=0, le=50)
    working_rating_m: float = _f(100.0, "Pipe's working pressure", "Limits", "m", gt=0, le=1000,
                                 description="The allowable working pressure of the pipe's class, as a head of water")
    surge_rating_m: float = _f(120.0, "Pipe's pressure in a surge", "Limits", "m", gt=0, le=1500,
                               description="The pressure the pipe's class allows with a surge, as a head of water")
    closure_s: float = _f(0.0, "Time to stop the flow", "Surge", "s", ge=0, le=3600,
                          description="0 for a pump trip or sudden closure; the closing time of the valve that stops a gravity main")
    protection: Protection = _f("limited", "Surge protection", "Surge", labels=PROTECTION_LABELS,
                                description="An air vessel, surge tank or valves designed by a surge analysis to hold the surge to a figure")
    surge_limit_m: float = _f(15.0, "Surge held to", "Surge", "m", show_if={"protection": "limited"}, gt=0, le=500)
    pump_efficiency: float = _f(0.72, "Efficiency of pump and motor", "Costs", show_if=_PUMPED, ge=0.3, le=0.95)
    energy_rate: float = _f(7.5, "Energy rate", "Costs", "₹/kWh", show_if=_PUMPED, ge=0, le=100, description="Illustrative in the worked example")
    plant_rate: float = _f(30000.0, "Pumping plant rate", "Costs", "₹/kW", show_if=_PUMPED, ge=0, le=1_000_000,
                           description="Pumps, motors and their electrics a kilowatt; illustrative in the worked example")
    interest_pct: float = _f(8.0, "Rate of interest", "Costs", "%", show_if=_PUMPED, ge=0, le=30)
    period_years: int = _f(30, "Period of the comparison", "Costs", "years", show_if=_PUMPED, ge=1, le=60,
                           description="Years of pumping counted, from the first stage's year; 30 is the design period of mains (Table 2.1)")

    @model_validator(mode="after")
    def _consistent(self) -> MainInput:
        years = [r.year for r in self.flows]
        if any(b <= a for a, b in zip(years, years[1:], strict=False)):
            raise ValueError("Enter the demand served in order of the years, one for each year.")
        chain = [p.chainage_m for p in self.profile]
        if any(b <= a for a, b in zip(chain, chain[1:], strict=False)):
            raise ValueError("Enter the ground along the route in order of chainage, one level at each.")
        noms = [p.nominal_mm for p in self.pipes]
        if any(b <= a for a, b in zip(noms, noms[1:], strict=False)):
            raise ValueError("Enter the diameters offered smallest first, each once.")
        if self.diameter_mm is not None and self.diameter_mm not in noms:
            raise ValueError(f"The diameter adopted must be one of those offered: {', '.join(map(str, noms))} mm.")
        if self.v_min >= self.v_max:
            raise ValueError("The least velocity must be less than the greatest.")
        if self.surge_rating_m < self.working_rating_m:
            raise ValueError("The pipe's pressure in a surge cannot be less than its working pressure.")
        return self


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def _flow_at(flows: list[FlowRow], t: float) -> float:
    """The day's demand in year t, MLD: straight between the stages, held before the first and after the last."""
    if t <= flows[0].year:
        return flows[0].demand_mld
    for a, b in zip(flows, flows[1:], strict=False):
        if t <= b.year:
            return a.demand_mld + (b.demand_mld - a.demand_mld) * (t - a.year) / (b.year - a.year)
    return flows[-1].demand_mld


def design_transmission_main(inp: MainInput) -> dict[str, Any]:
    sheet = CalcSheet()
    pumped = inp.kind == "pumped"
    hours = inp.hours if pumped else 24.0
    label, c_table, k_table, modulus = cpheeo.PIPES[inp.material]
    c = c_table if inp.c_value is None else inp.c_value
    k_mm = k_table if inp.roughness_mm is None else inp.roughness_mm
    hw = inp.formula == "hazen_williams"
    x0, x_end = inp.profile[0].chainage_m, inp.profile[-1].chainage_m
    length = x_end - x0
    minor = inp.minor_pct / 100.0

    def flow(mld: float) -> float:  # m3/s through the main
        return mld * inp.max_day_factor * 1000.0 / (hours * 3600.0)

    q, q0 = flow(inp.flows[-1].demand_mld), flow(inp.flows[0].demand_mld)
    t_end, t_first = inp.flows[-1].year, inp.flows[0].year

    sheet.section("Flow")
    sheet.step("Interpretation 258", "Source of the demand", "", "", inp.flow_source.strip() or "Entered", "")
    for r in inp.flows:
        sheet.step("Input", f"Demand served in {r.year}", "D", "", r.demand_mld, "MLD", 3)
    if inp.max_day_factor != 1.0:
        sheet.step("Input", "Maximum day factor", "k_d", "", inp.max_day_factor, "", 2)
    sheet.step("Selected" if pumped else "Interpretation 258", "Hours of pumping" if pumped else "Hours of flow (by gravity)", "h", "", hours, "h/day", 1)
    sheet.step("Interpretation 258", f"Design flow, {t_end}", "Q = k_d D 10^3 / (3600 h)",
               f"{inp.max_day_factor:g} x {_n(inp.flows[-1].demand_mld, 3)} x 10^3 / (3600 x {hours:g})", q * 1000, "L/s", 1)
    if len(inp.flows) > 1:
        sheet.step("Interpretation 258", f"Least flow, {t_first}", "Q_0", f"{inp.max_day_factor:g} x {_n(inp.flows[0].demand_mld, 3)} x 10^3 / (3600 x {hours:g})",
                   q0 * 1000, "L/s", 1)

    sheet.section("Levels and route")
    sheet.step("Input", "Length of the main, along the route", "L", f"{_n(x_end, 0)} - {_n(x0, 0)}", length, "m", 0)
    if pumped:
        static = inp.delivery_level_m + inp.residual_m - inp.low_level_m
        sheet.step("Interpretation 261", "Static lift, with the residual head", "H_s = z_d + h_r - z_s",
                   f"{_n(inp.delivery_level_m)} + {_n(inp.residual_m)} - {_n(inp.low_level_m)}", static, "m", 2)
    else:
        static = inp.low_level_m - inp.delivery_level_m - inp.residual_m
        sheet.step("Interpretation 261", "Head available", "H_a = z_s - z_d - h_r",
                   f"{_n(inp.low_level_m)} - {_n(inp.delivery_level_m)} - {_n(inp.residual_m)}", static, "m", 2)
        if static <= 0:
            return _stopped(sheet, f"The source ({_n(inp.low_level_m)} m) is not above the delivery and its residual head "
                                   f"({_n(inp.delivery_level_m + inp.residual_m)} m): a gravity main cannot carry the flow. Pump it, or "
                                   "choose a higher source.")

    sheet.section("Pipe")
    sheet.step("Selected", "Pipe material", "", "", label, "")
    if hw:
        sheet.step(REF if inp.c_value is None else "Input", "Hazen-Williams C for design", "C", "", c, "", 0)
    else:
        sheet.step("Interpretation 259" if inp.roughness_mm is None else "Input", "Roughness", "k", "", k_mm, "mm", 3)
        sheet.step("Interpretation 259", "Kinematic viscosity of water (about 20 degrees C)", "nu", "", hydraulics.NU * 1e6, "mm^2/s", 2)
    sheet.step("Input", "Minor losses, a share of the friction loss", "", "", inp.minor_pct, "%", 0)
    if pumped:
        lo, hi = hydraulics.lea_diameter(q)
        sheet.step("Interpretation 263", "First estimate of the economical diameter, by Lea", "D = 0.97 to 1.22 sqrt(Q)",
                   f"(0.97 to 1.22) x sqrt({q:.4f})", f"{lo * 1000:.0f} to {hi * 1000:.0f} mm", "")

    def losses(qq: float, d: float) -> dict[str, float]:
        v = qq / hydraulics.area(d)
        if hw:
            s, f, re = hydraulics.hazen_williams_slope(v, d, c), None, None
        else:
            re = hydraulics.reynolds(v, d)
            f = hydraulics.colebrook(re, k_mm / 1000.0 / d)
            s = hydraulics.darcy_slope(v, d, f)
        hf = s * length
        return {"v": v, "s": s, "hf": hf, "hm": minor * hf, "h": (1 + minor) * hf, "f": f or 0.0, "re": re or 0.0}

    i_rate = inp.interest_pct / 100.0

    def power_kw(qq: float, head: float) -> float:
        return hydraulics.RHO * hydraulics.G * qq * max(head, 0.0) / (1000.0 * inp.pump_efficiency)

    def present_worth(d: float) -> float:
        total = 0.0
        for yr in range(1, inp.period_years + 1):
            qq = flow(_flow_at(inp.flows, t_first + yr - 1))
            energy = power_kw(qq, static + losses(qq, d)["h"]) * hours * 365.0
            total += energy * inp.energy_rate / (1.0 + i_rate) ** yr
        return total

    cands: list[dict[str, Any]] = []
    for p in inp.pipes:
        d = (p.internal_mm or p.nominal_mm) / 1000.0
        at, at0 = losses(q, d), losses(q0, d)
        row: dict[str, Any] = {"nominal": p.nominal_mm, "d": d, "wall": p.wall_mm, "rate": p.rate, "v": at["v"], "v0": at0["v"], "s": at["s"],
                               "hf": at["hf"], "hm": at["hm"], "h": at["h"], "f": at["f"], "re": at["re"], "pipe_cost": p.rate * length}
        if pumped:
            row["head"] = static + at["h"]
            row["power"] = power_kw(q, row["head"])
            row["plant_cost"] = inp.plant_rate * row["power"]
            row["energy_pw"] = present_worth(d)
            row["total"] = row["pipe_cost"] + row["plant_cost"] + row["energy_pw"]
            row["ok"] = at["v"] <= inp.v_max + 1e-9 and at0["v"] >= inp.v_min - 1e-9
        else:
            row["ok"] = at["v"] <= inp.v_max + 1e-9 and at0["v"] >= inp.v_min - 1e-9 and at["h"] <= static + 1e-9
        cands.append(row)

    pwf = sum(1.0 / (1.0 + i_rate) ** yr for yr in range(1, inp.period_years + 1))
    sheet.section("Diameters offered")
    if pumped:
        sheet.step("Interpretation 263", f"Present worth of a rupee a year for {inp.period_years} years at {inp.interest_pct:g} per cent",
                   "sum (1 + i)^-n", "", pwf, "", 3)
    for r in cands:
        dn = f"DN {r['nominal']}"
        sheet.step("Interpretation 259", f"{dn}: velocity at the design flow", "V = Q / (pi D^2 / 4)", f"{q:.4f} / (pi x {r['d']:.3f}^2 / 4)", r["v"], "m/s", 2)
        if hw:
            sheet.step(REF, f"{dn}: friction loss by Hazen-Williams", "h_f = L [V / (0.849 C (D/4)^0.63)]^1.852",
                       f"{_n(length, 0)} x [{r['v']:.3f} / (0.849 x {c:g} x {r['d'] / 4:.4f}^0.63)]^1.852", r["hf"], "m", 2)
        else:
            sheet.step("Interpretation 259", f"{dn}: Reynolds number and friction factor (Colebrook-White)", "Re = V D / nu",
                       f"Re = {r['re']:.3g}, k / D = {k_mm / 1000 / r['d']:.2e}", r["f"], "", 4)
            sheet.step(REF, f"{dn}: friction loss by Darcy-Weisbach", "h_f = f L V^2 / (2 g D)",
                       f"{r['f']:.4f} x {_n(length, 0)} x {r['v']:.3f}^2 / (2 x 9.81 x {r['d']:.3f})", r["hf"], "m", 2)
        sheet.step("Interpretation 259", f"{dn}: losses with the minor losses", "h = h_f (1 + m)", f"{_n(r['hf'])} x (1 + {minor:.2f})", r["h"], "m", 2)
        if pumped:
            sheet.step("Interpretation 261", f"{dn}: pump head", "H = H_s + h", f"{_n(static)} + {_n(r['h'])}", r["head"], "m", 2)
            sheet.step("Interpretation 263", f"{dn}: power at the design flow", "P = rho g Q H / (1000 eta)",
                       f"1000 x 9.81 x {q:.4f} x {_n(r['head'])} / (1000 x {inp.pump_efficiency:g})", r["power"], "kW", 1)
            sheet.step("Interpretation 263", f"{dn}: pipe, laid", "C_p = rate L", f"{r['rate']:g} x {_n(length, 0)} / 10^5", r["pipe_cost"] / 1e5, "₹ lakh", 2)
            sheet.step("Interpretation 263", f"{dn}: pumping plant", "C_m = rate P", f"{inp.plant_rate:g} x {_n(r['power'], 1)} / 10^5", r["plant_cost"] / 1e5, "₹ lakh", 2)
            sheet.step("Interpretation 263", f"{dn}: energy of the period, its present worth", "C_e = sum E_n r (1 + i)^-n",
                       f"each year's flow and head, {hours:g} h a day at {inp.energy_rate:g} ₹/kWh", r["energy_pw"] / 1e5, "₹ lakh", 2)
            sheet.step("Interpretation 263", f"{dn}: present worth", "C = C_p + C_m + C_e",
                       f"{_n(r['pipe_cost'] / 1e5)} + {_n(r['plant_cost'] / 1e5)} + {_n(r['energy_pw'] / 1e5)}", r["total"] / 1e5, "₹ lakh", 2)

    # The diameter adopted
    sheet.section("Diameter adopted")
    passing = [r for r in cands if r["ok"]]
    if inp.diameter_mm is not None:
        best = next(r for r in cands if r["nominal"] == inp.diameter_mm)
        sheet.step("Input", "Diameter adopted", "", "", f"DN {best['nominal']}", "")
    elif pumped:
        pool = passing or cands
        best = min(pool, key=lambda r: (r["total"], r["nominal"]))
        why = "the least present worth" + ("" if passing else " (none offered meets the velocity limits)")
        sheet.step("Interpretation 263", f"Diameter adopted: {why}", "", "", f"DN {best['nominal']}", "")
    else:
        best = passing[0] if passing else cands[-1]
        why = "the least whose losses the head available covers, within the velocity limits" if passing else "the largest offered (none passes)"
        sheet.step("Interpretation 263", f"Diameter adopted: {why}", "", "", f"DN {best['nominal']}", "")
    d = best["d"]
    sheet.check("v_max", REF, f"Velocity at the design flow, {t_end}, not more than the greatest", "V", best["v"], "<=", "V_max", inp.v_max, "m/s", 2)
    sheet.check("v_min", REF, f"Velocity at the least flow, {t_first}, not less than the least", "V_0", best["v0"], ">=", "V_min", inp.v_min, "m/s", 2,
                ratio=False)
    if not pumped:
        sheet.check("head_available", "Interpretation 261", "Losses at the design flow covered by the head available", "h", best["h"], "<=", "H_a",
                    static, "m", 2)

    # Hydraulic gradient along the route
    sheet.section("Hydraulic gradient along the route")
    slope = best["h"] / length
    hgl0 = inp.low_level_m + (best["head"] if pumped else 0.0)
    sheet.step("Interpretation 261", "Hydraulic gradient at the start" + (": the pump's delivery" if pumped else ": the source's level"),
               "H_0 = z_s + H" if pumped else "H_0 = z_s", f"{_n(inp.low_level_m)} + {_n(best['head'])}" if pumped else "", hgl0, "m", 2)
    sheet.step("Interpretation 261", "Fall of the gradient", "i = h / L", f"{_n(best['h'])} / {_n(length, 0)}", slope * 1000, "m/km", 3)
    points = []
    for pt in inp.profile:
        z_pipe = pt.ground_m - inp.cover_m - d / 2.0
        hgl = hgl0 - slope * (pt.chainage_m - x0)
        head = hgl - z_pipe
        sheet.step("Interpretation 261", f"Chainage {pt.chainage_m:g} m: ground {pt.ground_m:g}, pipe {z_pipe:.2f}", "p = H_0 - i x - z_p",
                   f"{_n(hgl0)} - {slope:.5f} x {pt.chainage_m - x0:g} - {z_pipe:.2f}", head, "m", 2)
        points.append({"chainage": pt.chainage_m, "ground": pt.ground_m, "pipe": z_pipe, "hgl": hgl, "head": head})
    if not pumped:
        spare = static - best["h"]
        sheet.step("Interpretation 261", "Head to spare at the delivery, taken up by the control valve", "H_a - h", f"{_n(static)} - {_n(best['h'])}",
                   spare, "m", 2)
    heads = [p["head"] for p in points]
    sheet.check("min_head", "Interpretation 261", "Least head above the pipe along the route", "p_min", min(heads), ">=", "p_req", inp.min_head_m, "m", 2,
                ratio=False)
    sheet.check("working_pressure", "Interpretation 261", "Greatest working head within the pipe's working pressure", "p_max", max(heads), "<=",
                "p_w", inp.working_rating_m, "m", 2)

    # Water hammer
    sheet.section("Water hammer")
    d_mm = d * 1000.0
    a = hydraulics.wave_speed(d_mm, best["wall"], modulus)
    sheet.step(REF, "Speed of the pressure wave", "a = 1425 / sqrt(1 + (K / E) (D / e))",
               f"1425 / sqrt(1 + ({hydraulics.K_WATER:.3g} / {modulus:.3g}) x ({d_mm:g} / {best['wall']:g}))", a, "m/s", 0)
    t_r = 2.0 * length / a
    sheet.step("Interpretation 262", "Time of the wave's return", "t_r = 2 L / a", f"2 x {_n(length, 0)} / {a:.0f}", t_r, "s", 2)
    dh, how = hydraulics.surge_head(a, best["v"], length, inp.closure_s)
    if how == "joukowsky":
        sheet.step(REF, f"Surge: the flow stops in {inp.closure_s:g} s, within t_r (Joukowsky)", "dH = a V / g", f"{a:.0f} x {best['v']:.3f} / 9.81",
                   dh, "m", 2)
    else:
        sheet.step(REF, f"Surge: the flow stops in {inp.closure_s:g} s, longer than t_r (Michaud)", "dH = 2 L V / (g T)",
                   f"2 x {_n(length, 0)} x {best['v']:.3f} / (9.81 x {inp.closure_s:g})", dh, "m", 2)
    used = dh if inp.protection == "none" else min(dh, inp.surge_limit_m)
    if inp.protection == "limited":
        sheet.step("Interpretation 262", "Surge held to, by the protection provided", "dH_p = min(dH, dH_l)", f"min({_n(dh)}, {_n(inp.surge_limit_m)})",
                   used, "m", 2)
    lows = []
    for pt in points:
        absolute = pt["head"] - used + hydraulics.atmospheric_head(pt["pipe"])
        pt.update({"up": pt["head"] + used, "down": pt["head"] - used, "absolute": absolute})
        lows.append(absolute)
    worst = min(points, key=lambda p: p["absolute"])
    sheet.step("Interpretation 262", f"Lowest absolute head in the down-surge, at chainage {worst['chainage']:g} m", "p - dH + h_atm(z_p)",
               f"{_n(worst['head'])} - {_n(used)} + {_n(hydraulics.atmospheric_head(worst['pipe']))}", worst["absolute"], "m", 2)
    sheet.check("surge_pressure", "Interpretation 262", "Greatest head in the up-surge within the pipe's pressure in a surge", "p_max + dH",
                max(heads) + used, "<=", "p_s", inp.surge_rating_m, "m", 2)
    sheet.check("vapour", "Interpretation 262", "Down-surge above the vapour pressure of water (no column separation)", "p_abs,min", min(lows), ">=",
                "h_v", hydraulics.VAPOUR_HEAD, "m", 2, ratio=False)

    # Notes
    if inp.protection == "limited":
        if inp.surge_limit_m >= dh:
            sheet.flag("info", f"The surge as worked, {dh:.1f} m, is within the {inp.surge_limit_m:g} m entered for the protection: the surge as "
                               "worked is used.")
        else:
            sheet.flag("info", f"Unprotected, the surge would be {dh:.1f} m. The protection provided (an air vessel, a surge tank, surge "
                               f"anticipating or non-return valves) must hold it to {inp.surge_limit_m:g} m: confirm it by a surge analysis "
                               "(interpretation 262).")
    if pumped:
        sheet.flag("info", "The rates and the energy tariff of the worked example are illustrative, not a schedule of rates: enter current "
                           "ones before adopting the economical diameter (interpretation 263).")
    if inp.diameter_mm is not None and passing and best not in passing:
        sheet.flag("info", f"DN {best['nominal']} was entered; of those offered, " + ", ".join(f"DN {r['nominal']}" for r in passing)
                           + " meet the velocity limits" + ("" if pumped else " and the head available") + ".")
    if not passing and inp.diameter_mm is None:
        sheet.flag("info", "None of the diameters offered meets the velocity limits" + ("" if pumped else " and the head available")
                           + ": offer others, or change the hours of pumping or the route.")

    # Charts
    charts = [{
        "id": "gradient", "title": f"Hydraulic gradient, {inp.mark}",
        "x": {"label": "Chainage", "unit": "m", "from_zero": False, **({"ticks": [p["chainage"] for p in points]} if len(points) <= 8 else {})},
        "y": {"label": "Level", "unit": "m", "from_zero": False},
        "series": [
            {"name": "Ground", "kind": "line", "ink": "muted", "points": [[p["chainage"], p["ground"]] for p in points]},
            {"name": "Working gradient", "kind": "line", "ink": "strong", "points": [[p["chainage"], round(p["hgl"], 3)] for p in points]},
            {"name": "Up-surge", "kind": "line", "slot": 2, "dashed": True, "points": [[p["chainage"], round(p["hgl"] + used, 3)] for p in points]},
            {"name": "Down-surge", "kind": "line", "slot": 1, "dashed": True, "points": [[p["chainage"], round(p["hgl"] - used, 3)] for p in points]},
        ],
        "note": f"DN {best['nominal']} at the design flow. The surge envelopes are the working gradient with the surge "
                + ("held by the protection" if inp.protection == "limited" else "as worked") + " added and taken away, all along the main.",
    }]
    if pumped and len(cands) > 1:
        charts.append({
            "id": "cost", "title": "Present worth by diameter",
            "x": {"label": "Nominal diameter", "unit": "mm", "from_zero": False, "ticks": [r["nominal"] for r in cands]},
            "y": {"label": "Present worth", "unit": "₹ lakh"},
            "series": [
                {"name": "Pipe, laid", "kind": "line", "slot": 1, "points": [[r["nominal"], round(r["pipe_cost"] / 1e5, 3)] for r in cands]},
                {"name": "Energy", "kind": "line", "slot": 2, "points": [[r["nominal"], round(r["energy_pw"] / 1e5, 3)] for r in cands]},
                {"name": "Pumping plant", "kind": "line", "slot": 3, "points": [[r["nominal"], round(r["plant_cost"] / 1e5, 3)] for r in cands]},
                {"name": "Total", "kind": "line", "ink": "strong", "points": [[r["nominal"], round(r["total"] / 1e5, 3)] for r in cands]},
            ],
            "note": "The energy of each year of the period at that year's flow, discounted; the rates are those entered.",
        })

    checks = sheet.checks()
    ok = sheet.all_ok()
    key_results = [
        {"label": "Diameter adopted", "sym": "DN", "value": best["nominal"], "unit": "mm", "dp": 0},
        {"label": f"Design flow, {t_end}", "sym": "Q", "value": round(q * 1000, 1), "unit": "L/s", "dp": 1},
        {"label": "Velocity", "sym": "V", "value": round(best["v"], 2), "unit": "m/s", "dp": 2},
        *([{"label": "Pump head", "sym": "H", "value": round(best["head"], 2), "unit": "m", "dp": 1},
           {"label": "Pump power", "sym": "P", "value": round(best["power"], 1), "unit": "kW", "dp": 0},
           {"label": "Present worth", "sym": "C", "value": round(best["total"] / 1e5, 2), "unit": "₹ lakh", "dp": 1}] if pumped else
          [{"label": "Losses", "sym": "h", "value": round(best["h"], 2), "unit": "m", "dp": 2},
           {"label": "Head available", "sym": "H_a", "value": round(static, 2), "unit": "m", "dp": 2}]),
        {"label": "Surge", "sym": "dH", "value": round(used, 1), "unit": "m", "dp": 1},
    ]
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c_ in checks if c_.ok), "checks_total": len(checks), "max_utilisation": None,
        "key_results": key_results,
        "data": {
            "kind": inp.kind, "hours": hours, "flow": round(q, 9), "least_flow": round(q0, 9), "length": length, "static": round(static, 6),
            "c": c if hw else None, "roughness_mm": None if hw else k_mm, "present_worth_factor": round(pwf, 9),
            # offered to the pump selection (D97): the adopted pipe's bore and the main's own figures
            "bore_mm": round(best["d"] * 1000, 6), "formula": inp.formula, "minor_pct": inp.minor_pct, "max_day_factor": inp.max_day_factor,
            "delivery_level": inp.delivery_level_m, "residual": inp.residual_m,
            "candidates": [{k_: (round(v_, 9) if isinstance(v_, float) else v_) for k_, v_ in r.items()} for r in cands],
            "adopted": best["nominal"], "adopted_mld": inp.flows[-1].demand_mld,
            "profile": [{k_: round(v_, 6) for k_, v_ in p.items()} for p in points],
            "wave_speed": round(a, 6), "return_time": round(t_r, 6), "surge": round(dh, 6), "surge_kind": how, "surge_used": round(used, 6),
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

