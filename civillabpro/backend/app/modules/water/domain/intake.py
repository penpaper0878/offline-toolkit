"""Intake well of a water supply scheme: the jack well at a river or reservoir from which the raw water pumps draw, its ports, screens,
diameter and levels, to the CPHEEO Manual on Water Supply and Treatment.

* the design flow: the raw water for the day's demand of the design year with the water used in treatment, pumped in the hours
  entered; Table 2.1 designs the pump house's civil works, the intake well among them, for 30 years (interpretation 270);
* the ports in tiers between the lowest water level and the highest flood level, the lowest just below the lowest water level and
  clear of the bed, the highest just below the highest flood level; each tier passes the whole flow alone (interpretation 271);
* the entrance velocity through the clear openings of the bar screens on the ports, at most 0.15 m/s as commonly taken; the ports'
  width sized, or entered and checked (interpretation 272);
* the well's inside diameter, the greatest of the room for the detention of the design flow between the floor and the lowest water
  level, the room for the pumps, and the room for the ports with the walls between them (interpretation 273);
* the levels: the floor below the lowest water level by the pumps' suction depth, the deck above the highest flood level by a free
  board (interpretation 274); and the entrance velocity at every level of the river between the two (interpretation 275).

The manual's clause numbers for intakes are not confirmed: its values are cited to the manual as a whole (D53).

Worked example (the defaults): Sahyadri Nagar's intake on the river, for the water demand's 30.423 MLD in 2058, 30 years after 2028,
with 5 per cent more used in treatment: 31.944 MLD pumped in 20 hours, 0.4437 m3/s. The river's bed is at 547.0 m, its lowest water
level 551.5 m and its highest flood level 559.0 m (illustrative). Three tiers of four ports 1.0 m high, the lowest's sill at 550.0 m and
the highest's at 557.5 m, 3.75 m apart. Bars 10 mm thick at 25 mm clear leave 0.714 of a screen open: 4.141 m2 of a tier for 0.15 m/s,
so each port 1.1 m wide, the velocity 0.141 m/s. The floor is 3.0 m below the lowest water level, at 548.5 m: 5 minutes of the flow,
133.1 m3, needs a well 7.6 m across, more than the three pumps' 6.0 m and the ports' 2.7 m. The deck is at 560.5 m, 12.0 m above the
floor. tests/handcheck/check_intake.py reproduces the results independently.

Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engineering import cpheeo
from app.engineering.trace import CalcSheet

ELEMENT_TYPE = "intake_well"
ENGINE_VERSION = "1.0.0"
REF = cpheeo.CODE
CODE_BASIS = (REF,)

IMPORT_STAGES = {"element_type": "water_demand", "title": "Water demand", "columns": {"year": "years", "demand_mld": "average_mld"},
                 "note": "demand_source"}


def _f(default: Any, title: str, group: str, unit: str = "", year: bool = False, blank: str | None = None,
       import_from: dict[str, Any] | None = None, **kw: Any) -> Any:
    """A field with the property grid's metadata."""
    extra: dict[str, Any] = {"group": group, "unit": unit}
    for key, value in (("blank", blank), ("import_from", import_from)):
        if value:
            extra[key] = value
    if year:
        extra["year"] = True
    return Field(default, title=title, json_schema_extra=extra, **kw)


class StageRow(BaseModel):
    """The day's demand in one year."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    year: int = _f(2058, "Year", "Flow", year=True, ge=1900, le=2200)
    demand_mld: float = _f(10.0, "Demand", "Flow", "MLD", gt=0, le=20_000)


_STAGES = ((2028, 20.018), (2043, 24.803), (2058, 30.423))


class IntakeInput(BaseModel):
    """Everything the intake well reads. Levels and sizes in metres, the demand in MLD, the screens' bars in millimetres."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("Sahyadri Nagar intake", "Intake well", "Scheme", min_length=1, max_length=40)
    stages: list[StageRow] = _f([StageRow(year=y, demand_mld=q) for y, q in _STAGES], "Demand", "Flow", min_length=1, max_length=6,
                                import_from=IMPORT_STAGES, description="The day's demand at each stage, in order of the years")
    demand_source: str = _f("Water demand Sahyadri Nagar", "Source of the demand", "Flow", max_length=120,
                            description="The water demand the figures are from, recorded on the sheet; filled when they are taken from one")
    design_year: int = _f(2058, "Design year", "Flow", year=True, ge=1900, le=2200,
                          description="The year the intake is for, within the stages: Table 2.1 gives the pump house 30 years from the first")
    max_day_factor: float = _f(1.0, "Maximum day factor", "Flow", ge=1, le=3, description="1.0 for the average day")
    treatment_pct: float = _f(5.0, "Water used in treatment", "Flow", "%", ge=0, le=20,
                              description="Of the demand, drawn as well: the filters' washing and the sludge; 5 per cent as commonly allowed")
    hours: float = _f(20.0, "Hours of pumping", "Flow", "h/day", ge=1, le=24)
    bed_m: float = _f(547.0, "Bed at the intake", "Levels", "m", ge=-500, le=9000, description="The river's or reservoir's bed at the well")
    lwl_m: float = _f(551.5, "Lowest water level", "Levels", "m", ge=-500, le=9000,
                      description="Of the driest season on record, or an impounding reservoir's dead storage level")
    hfl_m: float = _f(559.0, "Highest flood level", "Levels", "m", ge=-500, le=9000)
    tiers: int = _f(3, "Tiers of ports", "Ports and screens", ge=1, le=6,
                    description="Between the lowest water level and the highest flood level, so the water is drawn from near the surface")
    ports: int = _f(4, "Ports in a tier", "Ports and screens", ge=1, le=12)
    port_height_m: float = _f(1.0, "Height of a port", "Ports and screens", "m", ge=0.3, le=3)
    port_width_m: float | None = _f(None, "Width of a port", "Ports and screens", "m", blank="sized", ge=0.2, le=5,
                                    description="Blank: the least for the entrance velocity, to 0.1 m above")
    submergence_m: float = _f(0.5, "Water over a port's top", "Ports and screens", "m", ge=0.3, le=3,
                              description="The least, so floating matter and air are not drawn in")
    bed_clear_m: float = _f(1.0, "Lowest ports above the bed", "Ports and screens", "m", ge=0, le=5,
                            description="The least height of their sill, so bed load and silt are not drawn in")
    v_max: float = _f(0.15, "Entrance velocity, the most", "Ports and screens", "m/s", ge=0.05, le=1.0,
                      description="Through the clear openings of the screens; 0.15 m/s as commonly taken")
    bar_mm: float = _f(10.0, "Screen bars, thickness", "Ports and screens", "mm", ge=3, le=50)
    gap_mm: float = _f(25.0, "Screen bars, clear spacing", "Ports and screens", "mm", ge=5, le=150)
    blocked_pct: float = _f(0.0, "Screen blocked by debris", "Ports and screens", "%", ge=0, le=75,
                            description="A share of the clear openings allowed for debris on the bars")
    pier_m: float = _f(1.0, "Wall between ports", "Ports and screens", "m", ge=0.3, le=5)
    detention_min: float = _f(5.0, "Detention", "Well", "min", ge=1, le=60,
                              description="Of the design flow, held between the floor and the lowest water level; 3 to 5 minutes as commonly taken")
    suction_m: float = _f(3.0, "Floor below the lowest water level", "Well", "m", ge=1, le=15,
                          description="The pumps' suction: their bellmouths' submergence and clearance off the floor, from the maker")
    pumps: int = _f(3, "Pumps, working and standby", "Well", ge=1, le=8)
    pump_room_m: float = _f(2.0, "Room for each pump", "Well", "m", ge=0.5, le=6,
                            description="Across the well, a pump's suction with its clearances, from the maker")
    diameter_m: float | None = _f(None, "Inside diameter", "Well", "m", blank="sized", ge=2, le=40,
                                  description="Blank: the least for the detention, the pumps and the ports, to 0.1 m above")
    freeboard_m: float = _f(1.5, "Deck above the highest flood level", "Well", "m", ge=0.3, le=5,
                            description="So the motors and switchgear on the deck stay dry")

    @model_validator(mode="after")
    def _consistent(self) -> IntakeInput:
        years = [r.year for r in self.stages]
        if any(b <= a for a, b in zip(years, years[1:], strict=False)):
            raise ValueError("Enter the demand in order of the years, one for each year.")
        if not years[0] <= self.design_year <= years[-1]:
            raise ValueError(f"The design year must lie within the stages, {years[0]} to {years[-1]}: take or enter stages that span it.")
        if not self.bed_m < self.lwl_m < self.hfl_m:
            raise ValueError("The levels must rise from the bed to the lowest water level to the highest flood level.")
        return self


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def _up(x: float, step: float = 0.1) -> float:
    """Rounded up to the step (0.1 m), a whisker of rounding noise forgiven."""
    return math.ceil(x / step - 1e-9) * step


def _level_ticks(low: float, high: float) -> list[float]:
    """Ticks for the river's levels, low to high: the first round step giving no more than eight intervals over the range."""
    step = next(x for x in (0.1, 0.2, 0.25, 0.5, 1, 2, 2.5, 5, 10, 20, 25, 50, 100, 200, 500, 1000, 5000) if (high - low) / x <= 8)
    first = math.floor(low / step + 1e-9) * step
    last = math.ceil(high / step - 1e-9) * step
    return [round(first + k * step, 3) for k in range(round((last - first) / step) + 1)]


def _between(stages: list[StageRow], t: int) -> tuple[float, str]:
    """The demand in year t, straight between the stages either side, with the working."""
    for a, b in zip(stages, stages[1:], strict=False):
        if a.year < t < b.year:
            fa, fb = a.demand_mld, b.demand_mld
            return fa + (fb - fa) * (t - a.year) / (b.year - a.year), f"{fa:g} + ({fb:g} - {fa:g}) x ({t} - {a.year}) / ({b.year} - {a.year})"
    s = next(s for s in stages if s.year == t)
    return s.demand_mld, f"the stage of {t}"


def design_intake_well(inp: IntakeInput) -> dict[str, Any]:
    sheet = CalcSheet()
    stages = inp.stages
    t = inp.design_year

    # Flow
    sheet.section("Flow")
    sheet.step("Interpretation 270", "Source of the demand", "", "", inp.demand_source.strip() or "Entered", "")
    for s in stages:
        sheet.step("Input", f"Demand in {s.year}", "D", "", s.demand_mld, "MLD", 3)
    sheet.step("Input", "Design year", "t", "", f"{t}", "")
    if len(stages) > 1:
        component, period = cpheeo.DESIGN_PERIODS["pump_house"]
        sheet.step(f"{REF}, Table 2.1", "Component designed for", "", "", f"{component}: the intake well", "")
        sheet.check("design_period", f"{REF}, Table 2.1", f"Design period from the first stage, {stages[0].year}, not less than Table 2.1's",
                    "t - t_0", t - stages[0].year, ">=", "Table 2.1", period, "years", 0, ratio=False)
    mld, how = _between(stages, t)
    w = inp.treatment_pct / 100.0
    raw = mld * inp.max_day_factor * (1 + w) * 1000.0  # m3 a day
    q = raw / (3600.0 * inp.hours)  # m3/s
    sheet.step("Interpretation 270", f"Demand in {t}", "D_t", how, mld, "MLD", 3)
    sheet.step("Input", "Water used in treatment, a share of the demand", "w", "", inp.treatment_pct, "%", 1)
    sheet.step("Interpretation 270", "Raw water drawn in the day", "Q_d = k_d D_t (1 + w) 10^3",
               f"{inp.max_day_factor:g} x {_n(mld, 3)} x (1 + {w:g}) x 10^3", raw, "m3", 0)
    sheet.step("Input", "Hours of pumping", "h", "", inp.hours, "h/day", 1)
    sheet.step("Interpretation 270", "Design flow", "Q = Q_d / (3600 h)", f"{_n(raw, 0)} / (3600 x {inp.hours:g})", q, "m3/s", 4)

    # Ports and screens
    sheet.section("Ports and screens")
    n_t, n_p, h_p, s = inp.tiers, inp.ports, inp.port_height_m, inp.submergence_m
    sheet.step("Input", "Tiers of ports, and ports in a tier", "n_t, n_p", "", f"{n_t} tier{'s' if n_t > 1 else ''} of {n_p}", "")
    sheet.step("Input", "Height of a port", "h_p", "", h_p, "m", 2)
    sheet.step("Input", "Least water over a port's top", "s", "", s, "m", 2)
    sill1 = inp.lwl_m - s - h_p
    sheet.step("Interpretation 271", "Lowest tier: its sill, its top the least depth below the lowest water level", "z_1 = z_l - s - h_p",
               f"{_n(inp.lwl_m)} - {s:g} - {h_p:g}", sill1, "m", 2)
    sheet.check("port_bed", "Interpretation 271", "Lowest ports clear of the bed", "z_1", sill1, ">=", "z_b + h_b",
                inp.bed_m + inp.bed_clear_m, "m", 2, ratio=False)
    sills = [sill1]
    spacing = None
    if n_t > 1:
        top_sill = inp.hfl_m - s - h_p
        sheet.step("Interpretation 271", "Highest tier: its sill, its top the least depth below the highest flood level", "z_n = z_h - s - h_p",
                   f"{_n(inp.hfl_m)} - {s:g} - {h_p:g}", top_sill, "m", 2)
        spacing = (top_sill - sill1) / (n_t - 1)
        sheet.step("Interpretation 271", "Tiers evenly between, apart by", "dz = (z_n - z_1) / (n_t - 1)",
                   f"({_n(top_sill)} - {_n(sill1)}) / {n_t - 1}", spacing, "m", 2)
        sills = [sill1 + k * spacing for k in range(n_t)]
        for k in range(1, n_t - 1):
            sheet.step("Interpretation 271", f"Tier {k + 1}: its sill", "z_k = z_1 + (k - 1) dz", f"{_n(sill1)} + {k} x {_n(spacing)}", sills[k], "m", 2)
        sheet.check("tiers_apart", "Interpretation 271", "Tiers apart by no less than a port's height", "dz", spacing, ">=", "h_p", h_p, "m", 2,
                    ratio=False)
    bar, gap = inp.bar_mm, inp.gap_mm
    c = gap / (gap + bar)
    blocked = inp.blocked_pct / 100.0
    c_e = c * (1 - blocked)
    sheet.step("Input", "Screen bars: thickness and clear spacing", "t, a", "", f"{bar:g} mm at {gap:g} mm clear", "")
    sheet.step("Interpretation 272", "Open share of a screen", "c = a / (a + t)", f"{gap:g} / ({gap:g} + {bar:g})", c, "", 3)
    if blocked:
        sheet.step("Interpretation 272", "Open share, a part blocked by debris", "c_e = c (1 - b)", f"{c:.3f} x (1 - {blocked:g})", c_e, "", 3)
    sheet.step("Input", "Entrance velocity through the clear openings, the most", "v_max", "", inp.v_max, "m/s", 2)
    a_clear = q / inp.v_max
    a_gross = a_clear / c_e
    sheet.step("Interpretation 272", "Clear openings a tier needs, passing the whole flow", "A_c = Q / v_max", f"{q:.4f} / {inp.v_max:g}", a_clear, "m^2", 3)
    sheet.step("Interpretation 272", "Area of the ports of a tier needed", "A_g = A_c / c" + ("_e" if blocked else ""),
               f"{a_clear:.3f} / {c_e:.3f}", a_gross, "m^2", 3)
    if inp.port_width_m is None:
        w_req = a_gross / (n_p * h_p)
        sheet.step("Interpretation 272", "Width of a port needed", "b_r = A_g / (n_p h_p)", f"{a_gross:.3f} / ({n_p} x {h_p:g})", w_req, "m", 3)
        width = _up(w_req)
        sheet.step("Interpretation 272", "Width of a port adopted, to 0.1 m above", "b", "", width, "m", 1)
    else:
        width = inp.port_width_m
        sheet.step("Input", "Width of a port", "b", "", width, "m", 2)
    a_tier = n_p * width * h_p
    v = q / (a_tier * c_e)
    sheet.step("Interpretation 272", "Area of the ports of a tier", "A_t = n_p b h_p", f"{n_p} x {width:g} x {h_p:g}", a_tier, "m^2", 3)
    sheet.step("Interpretation 272", "Velocity approaching the screens", "v_a = Q / A_t", f"{q:.4f} / {a_tier:.3f}", q / a_tier, "m/s", 3)
    sheet.check("velocity", "Interpretation 272", "Entrance velocity through the screens, one tier drawing", "v = Q / (A_t c" + ("_e" if blocked else "") + ")",
                v, "<=", "v_max", inp.v_max, "m/s", 3)

    # Well
    sheet.section("Well")
    d_s = inp.suction_m
    vol = q * 60.0 * inp.detention_min
    sheet.step("Input", "Detention of the design flow", "t_d", "", inp.detention_min, "min", 1)
    sheet.step("Input", "Floor below the lowest water level, the pumps' suction", "d_s", "", d_s, "m", 2)
    sheet.step("Interpretation 273", "Water held for the detention", "V_d = 60 Q t_d", f"60 x {q:.4f} x {inp.detention_min:g}", vol, "m3", 1)
    d_det = math.sqrt(4 * vol / (math.pi * d_s))
    sheet.step("Interpretation 273", "Diameter for the detention", "D_d = sqrt(4 V_d / (pi d_s))", f"sqrt(4 x {vol:.1f} / (pi x {d_s:g}))", d_det, "m", 2)
    d_pumps = inp.pumps * inp.pump_room_m
    sheet.step("Interpretation 273", "Diameter for the pumps across the well", "D_u = N r", f"{inp.pumps} x {inp.pump_room_m:g}", d_pumps, "m", 2)
    ring = n_p * (width + inp.pier_m)
    d_ports = ring / math.pi
    sheet.step("Interpretation 273", "Diameter for the ports and the walls between them", "D_w = n_p (b + p) / pi",
               f"{n_p} x ({width:g} + {inp.pier_m:g}) / pi", d_ports, "m", 2)
    if inp.diameter_m is None:
        need = max(d_det, d_pumps, d_ports)
        dia = _up(need)
        sheet.step("Interpretation 273", "Inside diameter adopted, the greatest, to 0.1 m above", "D", f"max({_n(d_det)}, {_n(d_pumps)}, {_n(d_ports)})",
                   dia, "m", 1)
    else:
        dia = inp.diameter_m
        sheet.step("Input", "Inside diameter", "D", "", dia, "m", 2)
    area = math.pi * dia * dia / 4
    held = area * d_s / (60.0 * q)
    sheet.step("Interpretation 273", "Area inside the well", "A = pi D^2 / 4", f"pi x {dia:g}^2 / 4", area, "m^2", 2)
    sheet.check("detention", "Interpretation 273", "Detention between the floor and the lowest water level", "t = A d_s / (60 Q)", held, ">=",
                "t_d", inp.detention_min, "min", 2)
    sheet.check("pumps", "Interpretation 273", "Room for the pumps across the well", "D_u", d_pumps, "<=", "D", dia, "m", 2)
    sheet.check("ports_fit", "Interpretation 273", "Ports of a tier and the walls between them round the well", "n_p (b + p)", ring, "<=",
                "pi D", math.pi * dia, "m", 2)

    # Levels
    sheet.section("Levels")
    floor = inp.lwl_m - d_s
    deck = inp.hfl_m + inp.freeboard_m
    sheet.step("Input", "Bed at the intake", "z_b", "", inp.bed_m, "m", 2)
    sheet.step("Input", "Lowest water level", "z_l", "", inp.lwl_m, "m", 2)
    sheet.step("Input", "Highest flood level", "z_h", "", inp.hfl_m, "m", 2)
    sheet.step("Interpretation 274", "Floor of the well", "z_f = z_l - d_s", f"{_n(inp.lwl_m)} - {d_s:g}", floor, "m", 2)
    sheet.check("floor", "Interpretation 274", "Floor below the lowest ports", "z_f", floor, "<=", "z_1", sill1, "m", 2, ratio=False)
    sheet.step("Interpretation 274", "Deck, above the highest flood level", "z_d = z_h + f", f"{_n(inp.hfl_m)} + {inp.freeboard_m:g}", deck, "m", 2)
    sheet.step("Interpretation 274", "Height of the well, the floor to the deck", "H = z_d - z_f", f"{_n(deck)} - {_n(floor)}", deck - floor, "m", 2)

    # The entrance velocity as the river rises: a tier draws once the water stands the least depth over its top (interpretation 275)
    draws = [z + h_p + s for z in sills]  # the level at which each tier starts to draw; the first is the lowest water level
    v_tier = [q / ((k + 1) * a_tier * c_e) for k in range(n_t)]
    pts: list[list[float]] = []
    for k in range(n_t):
        z0 = draws[k]
        z1 = draws[k + 1] if k + 1 < n_t else inp.hfl_m
        if z1 > z0 + 1e-9:
            pts += [[round(z0, 3), round(v_tier[k], 4)], [round(z1, 3), round(v_tier[k], 4)]]
        else:  # the highest tier starts to draw at the highest flood level itself
            pts.append([round(z0, 3), round(v_tier[k], 4)])
    tiers_note = (f"At the lowest water level one tier draws the whole flow at {v:.3f} m/s; each tier more as the river rises shares it."
                  if n_t > 1 else f"One tier draws the whole flow at {v:.3f} m/s at every level of the river.")
    charts = [{
        "id": "velocity", "title": f"Entrance velocity as the river rises, {inp.mark}",
        "x": {"label": "Level of the water", "unit": "m", "ticks": _level_ticks(inp.lwl_m, inp.hfl_m)},
        "y": {"label": "Velocity", "unit": "m/s", "from_zero": True},
        "series": [
            {"name": "Through the screens", "kind": "line", "ink": "strong", "points": pts},
            {"name": "Most allowed", "kind": "line", "slot": 1, "dashed": True,
             "points": [[round(inp.lwl_m, 3), inp.v_max], [round(inp.hfl_m, 3), inp.v_max]]},
        ],
        "note": tiers_note + " A tier draws once the water stands the least depth over its top (interpretation 275).",
    }]

    # Notes
    sheet.flag("info", "The river's levels of the worked example are illustrative: take the bed, the lowest water level and the highest "
                       "flood level from the site's survey and gauge records before adopting the intake (interpretation 274).")
    if len(stages) == 1:
        sheet.flag("info", "With one stage, the design period is not checked against Table 2.1: enter the first stage's demand too.")
    if inp.tiers == 1:
        sheet.flag("info", "One tier of ports draws from near the bed at every level of the river; tiers up to the highest flood level let "
                           "the cleaner water near the surface be drawn in a flood (interpretation 271).")

    checks = sheet.checks()
    ok = sheet.all_ok()
    key_results = [
        {"label": "Design flow", "sym": "Q", "value": round(q * 1000, 1), "unit": "L/s", "dp": 1},
        {"label": "Width of a port", "sym": "b", "value": round(width, 2), "unit": "m", "dp": 1},
        {"label": "Entrance velocity", "sym": "v", "value": round(v, 3), "unit": "m/s", "dp": 3},
        {"label": "Inside diameter", "sym": "D", "value": round(dia, 2), "unit": "m", "dp": 1},
        {"label": "Floor of the well", "sym": "z_f", "value": round(floor, 2), "unit": "m", "dp": 2},
        {"label": "Deck", "sym": "z_d", "value": round(deck, 2), "unit": "m", "dp": 2},
    ]
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c_ in checks if c_.ok), "checks_total": len(checks), "max_utilisation": None,
        "key_results": key_results,
        "data": {
            "design_year": t, "demand_mld": round(mld, 9), "raw_m3": round(raw, 6), "flow": round(q, 9),
            "sills": [round(z, 6) for z in sills], "spacing": None if spacing is None else round(spacing, 6),
            "open_share": round(c_e, 9), "clear_area": round(a_clear, 9), "gross_area": round(a_gross, 9), "port_width": round(width, 6),
            "tier_area": round(a_tier, 9), "velocity": round(v, 9), "approach_velocity": round(q / a_tier, 9),
            "detention_volume": round(vol, 6), "diameter_detention": round(d_det, 6), "diameter_pumps": round(d_pumps, 6),
            "diameter_ports": round(d_ports, 6), "diameter": round(dia, 6), "detention": round(held, 6),
            "floor": round(floor, 6), "deck": round(deck, 6), "height": round(deck - floor, 6),
            "lwl": inp.lwl_m, "hfl": inp.hfl_m,  # the river's levels, offered to the pump selection (D97)
        },
        "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": charts,
    }
