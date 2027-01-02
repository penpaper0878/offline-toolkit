"""Water demand of a supply scheme at each stage of its design period, to the CPHEEO Manual on Water Supply and Treatment.

For each stage (a year with the resident and floating populations served) the daily demand is built up from:

* the resident population at the per capita supply of Table 2.2 for the kind of town, or a figure entered, which is not to be less
  (interpretation 252);
* the floating population at the supply of Cl. 2.2.8 for its kind;
* institutions whose demand the per capita figure does not cover, at the rates of Table 2.3 (interpretation 254), and industrial
  and other bulk demand entered;
* losses (unaccounted-for water) on the whole, the note to Table 2.2 allowing 15 per cent (interpretation 253).

That gives the average daily demand. The fire demand, 100 sqrt(P) kL/d with P in thousands (Cl. 2.2.8), is given beside it
(interpretation 255): it is held in the service reservoirs rather than drawn every day. The distribution system carries the peak
flow, the average flow times the peak factor for the population served, or, where water is supplied for fewer than 24 hours, the
larger of that and the flow that delivers the day's demand in the hours of supply (interpretation 256).

The populations are entered, or taken from a population forecast saved in the project (the client copies its figures adopted and
records which forecast; interpretation 257).

Worked example (the defaults): Sahyadri Nagar, a city with piped water supply and sewerage (135 lpcd), the populations of its
forecast (121091, 151817 and 187926 in 2028, 2043 and 2058) and 3000 to 4000 visitors a day without bathing (25 lpcd), a hospital
of 300 beds, a junction station used by 5000 persons a day and 500 kL/d of bulk demand, 15 per cent losses, continuous supply. In
2058 the net demand is 26.455 MLD, the average daily demand 30.423 MLD (161.9 lpcd on the resident population), the fire demand
1371 kL/d, and the peak flow 880.3 L/s at a peak factor of 2.5. tests/handcheck/check_demand.py reproduces the results
independently.

Pure Python: no framework imports.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engineering import cpheeo
from app.engineering.trace import CalcSheet

ELEMENT_TYPE = "water_demand"
ENGINE_VERSION = "1.0.0"
REF = cpheeo.CODE
CODE_BASIS = (REF,)

SECONDS_A_DAY = 86_400.0
TOWN_LABELS = {k: f"{label} ({q:.0f} lpcd)" for k, (label, q) in cpheeo.PER_CAPITA.items()}
FLOATING_LABELS = {k: f"{label} ({q:.0f} lpcd)" for k, (label, q) in cpheeo.FLOATING.items()}
INSTITUTION_LABELS = {k: f"{label} ({q:.0f} l per {unit})" for k, (label, q, unit) in cpheeo.INSTITUTIONS.items()}
FIRE_LABELS = {"cpheeo": "100 sqrt(P) kL/d (Cl. 2.2.8)", "entered": "Entered", "none": "None"}

TownKind = Literal["stand_posts", "piped_no_sewers", "piped_sewers", "metro_sewers"]
FloatingKind = Literal["bathing", "no_bathing", "public_only"]
Institution = Literal["hospital_large", "hospital_small", "hotel", "hostel", "nurses_home", "boarding_school", "restaurant", "airport",
                      "junction_station", "terminal_station", "intermediate_station", "day_school", "office", "factory", "cinema"]
Fire = Literal["cpheeo", "entered", "none"]

# The forecast's figures adopted fill the populations (interpretation 257): its data lists, zipped into rows, column by column.
IMPORT_POPULATIONS = {"element_type": "population_forecast", "title": "Population forecast",
                      "columns": {"year": "years", "population": "adopted"}, "note": "population_source"}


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
    """The population served in one year of the design period."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    year: int = _f(2058, "Year", "Population", year=True, ge=1900, le=2200)
    population: int = _f(10000, "Resident", "Population", "persons", ge=1, le=100_000_000)
    floating: int = _f(0, "Floating", "Population", "persons", ge=0, le=10_000_000)


class InstitutionRow(BaseModel):
    """An institution whose demand the town's per capita supply does not cover."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Institution = _f("hospital_large", "Institution", "Other demands", labels=INSTITUTION_LABELS)
    number: int = _f(100, "Number", "Other demands", "units", ge=1, le=1_000_000,
                     description="Beds, residents, seats or persons, as the institution's rate is given")
    rate: float | None = _f(None, "Rate", "Other demands", "l/d", blank="Table 2.3", ge=1, le=2000,
                            description="Litres a day for each; blank: Table 2.3's (its notes allow less at stations without bathing and "
                                        "factories without bathrooms)")


_STAGES = ((2028, 121091, 3000), (2043, 151817, 3500), (2058, 187926, 4000))


class DemandInput(BaseModel):
    """Everything the water demand reads. Populations in persons, supplies in litres per head per day, bulk demands in kL/d."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("Sahyadri Nagar", "Town or scheme", "Scheme", min_length=1, max_length=40)
    stages: list[StageRow] = _f([StageRow(year=y, population=p, floating=f) for y, p, f in _STAGES], "Populations", "Population",
                                min_length=1, max_length=6, import_from=IMPORT_POPULATIONS,
                                description="The year and the resident and floating populations served, for the base year, an intermediate "
                                            "stage and the end of the design period; at most six, in order")
    population_source: str = _f("Population forecast Sahyadri Nagar", "Source of the populations", "Population", max_length=120,
                                description="The forecast the populations are from, recorded on the sheet; filled when they are taken from one")
    town_kind: TownKind = _f("piped_sewers", "Kind of town", "Per capita supply", labels=TOWN_LABELS,
                             description="Table 2.2's supply for designing the scheme, losses excluded")
    per_capita_lpcd: float | None = _f(None, "Per capita supply", "Per capita supply", "lpcd", blank="Table 2.2", ge=10, le=500,
                                       description="Blank: Table 2.2's for the kind of town; a figure entered is not to be less")
    floating_kind: FloatingKind = _f("no_bathing", "Floating population", "Per capita supply", labels=FLOATING_LABELS,
                                     description="The supply for the floating population (Cl. 2.2.8)")
    institutions: list[InstitutionRow] = _f(
        [InstitutionRow(kind="hospital_large", number=300), InstitutionRow(kind="junction_station", number=5000)],
        "Institutions", "Other demands", max_length=20,
        description="Institutions whose demand the per capita supply does not cover (Table 2.3), as expected by the end of the design period")
    bulk_kld: float = _f(500.0, "Industrial and other bulk demand", "Other demands", "kL/d", ge=0, le=1_000_000,
                         description="Industries, trade and other consumers supplied in bulk, as expected by the end of the design period")
    losses_pct: float = _f(15.0, "Losses", "Losses and fire", "%", ge=0, le=50,
                           description="Unaccounted-for water, added on the net demand; the note to Table 2.2 allows 15 per cent")
    fire: Fire = _f("cpheeo", "Fire demand", "Losses and fire", labels=FIRE_LABELS,
                    description="The manual's provision for communities larger than 50,000, entered, or none")
    fire_kld: float = _f(1000.0, "Fire demand entered", "Losses and fire", "kL/d", show_if={"fire": "entered"}, ge=0, le=100_000)
    supply_hours: float = _f(24.0, "Hours of supply", "Supply", "h/day", ge=1, le=24,
                             description="24 for continuous supply; fewer for intermittent supply, when the distribution carries the day's "
                                         "demand in these hours")
    peak_factor: float | None = _f(None, "Peak factor", "Supply", blank="by population", ge=1, le=6,
                                   description="Blank: the manual's for the population served (3.0 up to 50,000, 2.5 to 2,00,000, 2.0 "
                                               "above); a figure entered is not to be less")

    @model_validator(mode="after")
    def _consistent(self) -> DemandInput:
        years = [s.year for s in self.stages]
        if any(b <= a for a, b in zip(years, years[1:], strict=False)):
            raise ValueError("Enter the populations in order of their years, one for each year.")
        return self


def _n(x: float, dp: int = 0) -> str:
    return f"{x:.{dp}f}"


def _mld(litres: float) -> float:
    return litres / 1e6


def design_water_demand(inp: DemandInput) -> dict[str, Any]:
    sheet = CalcSheet()
    q_table = cpheeo.per_capita(inp.town_kind)
    q = q_table if inp.per_capita_lpcd is None else inp.per_capita_lpcd
    q_f = cpheeo.FLOATING[inp.floating_kind][1]
    u = inp.losses_pct / 100.0
    years = [float(s.year) for s in inp.stages]
    t_end = years[-1]

    sheet.section("Population served")
    sheet.step("Interpretation 257", "Source of the populations", "", "", inp.population_source.strip() or "Entered", "")
    for s in inp.stages:
        sheet.step("Input", f"Resident population in {s.year}", "P", "", s.population, "persons", 0)
        if s.floating:
            sheet.step("Input", f"Floating population in {s.year}", "F", "", s.floating, "persons", 0)

    sheet.section("Per capita supply")
    sheet.step("Selected", "Kind of town", "", "", cpheeo.PER_CAPITA[inp.town_kind][0], "")
    sheet.step(f"{REF}, Table 2.2", "Supply for designing the scheme, losses excluded", "q_t", "", q_table, "lpcd", 0)
    if inp.per_capita_lpcd is not None:
        sheet.step("Input", "Per capita supply entered", "q", "", q, "lpcd", 0)
    sheet.check("per_capita", f"{REF}, Table 2.2", "Per capita supply not less than Table 2.2's", "q", q, ">=", "q_t", q_table, "lpcd", 0,
                ratio=False)
    if any(s.floating for s in inp.stages):
        sheet.step(f"{REF}, Cl. 2.2.8", f"Supply for the floating population: {cpheeo.FLOATING[inp.floating_kind][0].lower()}", "q_f", "",
                   q_f, "lpcd", 0)

    sheet.section("Domestic demand")
    domestic, floating = [], []
    for s in inp.stages:
        d = s.population * q
        sheet.step(f"{REF}, Table 2.2", f"Resident population's demand in {s.year}", "D_r = P q / 10^6", f"{s.population} x {_n(q, 1)} / 10^6",
                   _mld(d), "MLD", 3)
        domestic.append(d)
        f = s.floating * q_f
        if s.floating:
            sheet.step(f"{REF}, Cl. 2.2.8", f"Floating population's demand in {s.year}", "D_f = F q_f / 10^6",
                       f"{s.floating} x {_n(q_f)} / 10^6", _mld(f), "MLD", 3)
        floating.append(f)

    sheet.section("Institutional and bulk demand")
    inst_rows = []
    for i, row in enumerate(inp.institutions, 1):
        label, rate_t, unit = cpheeo.INSTITUTIONS[row.kind]
        rate = rate_t if row.rate is None else row.rate
        d = row.number * rate
        ref = f"{REF}, Table 2.3" if row.rate is None else "Input"
        sheet.step(ref, f"{i}. {label}: {row.number} x {rate:g} l a {unit}", "D_i = n w / 10^6", f"{row.number} x {rate:g} / 10^6", _mld(d), "MLD", 3)
        inst_rows.append({"kind": row.kind, "number": row.number, "rate": rate, "table_rate": rate_t, "unit": unit, "litres": d})
    institutional = sum(r["litres"] for r in inst_rows)
    if inst_rows:
        sheet.step("Interpretation 254", "Institutional demand", "D_inst = sum(D_i)", "", _mld(institutional), "MLD", 3)
    bulk = inp.bulk_kld * 1000.0
    sheet.step("Input", "Industrial and other bulk demand", "D_b", f"{inp.bulk_kld:g} / 10^3", _mld(bulk), "MLD", 3)

    sheet.section("Losses and average daily demand")
    sheet.step(f"{REF}, Table 2.2, Note", "Losses (unaccounted-for water) on the net demand", "u", "", inp.losses_pct, "%", 1)
    nets, losses, averages = [], [], []
    for s, d_r, d_f in zip(inp.stages, domestic, floating, strict=True):
        net = d_r + d_f + institutional + bulk
        loss = u * net
        avg = net + loss
        parts = [p for p in (d_r, d_f, institutional, bulk) if p]
        sheet.step("Interpretation 254", f"Net demand in {s.year}", "D_n = D_r + D_f + D_inst + D_b",
                   " + ".join(_n(_mld(p), 3) for p in parts), _mld(net), "MLD", 3)
        sheet.step("Interpretation 253", f"Average daily demand in {s.year}", "D = D_n (1 + u)", f"{_n(_mld(net), 3)} x (1 + {u:.3f})",
                   _mld(avg), "MLD", 3)
        nets.append(net)
        losses.append(loss)
        averages.append(avg)
    per_head = averages[-1] / inp.stages[-1].population
    sheet.step("Interpretation 253", f"Supply per head of the resident population in {t_end:.0f}, losses included", "D / P",
               f"{_n(averages[-1])} / {inp.stages[-1].population}", per_head, "lpcd", 1)

    sheet.section("Fire demand")
    fires = []
    for s in inp.stages:
        if inp.fire == "cpheeo":
            fk = cpheeo.fire_demand(s.population)
            sheet.step(f"{REF}, Cl. 2.2.8", f"Fire demand in {s.year}", "F_d = 100 sqrt(P / 1000)", f"100 x sqrt({s.population} / 1000)", fk, "kL/d", 0)
        elif inp.fire == "entered":
            fk = inp.fire_kld
            sheet.step("Input", f"Fire demand in {s.year}", "F_d", "", fk, "kL/d", 0)
        else:
            fk = 0.0
        fires.append(fk)
    if inp.fire == "none":
        sheet.step("Selected", "Fire demand", "", "", "None", "")
    else:
        sheet.step("Interpretation 255", f"Fire demand as a flow in {t_end:.0f}", "F_d x 10^3 / 86400", f"{_n(fires[-1], 1)} x 10^3 / 86400",
                   fires[-1] * 1000.0 / SECONDS_A_DAY, "L/s", 1)
        for s, avg, fk in zip(inp.stages, averages, fires, strict=True):
            sheet.step("Interpretation 255", f"Daily demand with the fire provision in {s.year}", "D + F_d / 10^3", f"{_n(_mld(avg), 3)} + {_n(fk / 1000, 3)}",
                       _mld(avg) + fk / 1000.0, "MLD", 3)

    sheet.section("Peak flow in the distribution system")
    intermittent = inp.supply_hours < 24
    hours_factor = 24.0 / inp.supply_hours
    tables, factors, peaks = [], [], []
    for s, avg in zip(inp.stages, averages, strict=True):
        k_t = cpheeo.peak_factor(s.population)
        tables.append(k_t)
        k = k_t if inp.peak_factor is None else inp.peak_factor
        if inp.peak_factor is None:
            sheet.step(REF, f"Peak factor for {s.population} persons, {s.year}", "k", "", k_t, "", 2)
        if intermittent:
            sheet.step("Interpretation 256", f"Supply in {inp.supply_hours:g} hours: the factor of the hours, {s.year}", "k_h = 24 / h",
                       f"24 / {inp.supply_hours:g}", hours_factor, "", 2)
            k_design = max(k, hours_factor)
            sheet.step("Interpretation 256", f"Factor adopted, {s.year}", "max(k, k_h)", f"max({k:.2f}, {hours_factor:.2f})", k_design, "", 2)
        else:
            k_design = k
        q_avg = avg / SECONDS_A_DAY
        peak = k_design * q_avg
        sheet.step("Interpretation 256", f"Peak flow in {s.year}", "Q_p = k D / 86400", f"{k_design:.2f} x {_n(avg)} / 86400", peak, "L/s", 1)
        factors.append(k_design)
        peaks.append(peak)
    if inp.peak_factor is not None:
        sheet.step("Input", "Peak factor entered", "k", "", inp.peak_factor, "", 2)
        sheet.check("peak_factor", "Interpretation 256", "Peak factor not less than the manual's for the smallest population served", "k",
                    inp.peak_factor, ">=", "k_t", max(tables), "", 2, ratio=False)

    # Notes
    if inp.losses_pct > cpheeo.LOSSES_ALLOWED * 100 + 1e-9:
        sheet.flag("info", f"Losses of {inp.losses_pct:g} per cent are more than the 15 per cent the note to Table 2.2 allows: the demand is on the "
                           "safe side, but a scheme is meant to bring its losses down to that.", f"{REF}, Table 2.2, Note")
    elif inp.losses_pct < cpheeo.LOSSES_ALLOWED * 100 - 1e-9:
        sheet.flag("info", f"Losses of {inp.losses_pct:g} per cent are less than the 15 per cent the note to Table 2.2 allows: the demand is lower "
                           "than the manual's.", f"{REF}, Table 2.2, Note")
    if inp.fire == "cpheeo" and inp.stages[-1].population <= cpheeo.FIRE_POPULATION:
        sheet.flag("info", f"The manual makes the fire provision for communities larger than {cpheeo.FIRE_POPULATION:,}; it is included here for "
                           f"{inp.stages[-1].population:,} persons. Choose none if the fire service is supplied otherwise.", f"{REF}, Cl. 2.2.8")
    if intermittent:
        sheet.flag("info", f"Water is supplied for {inp.supply_hours:g} hours a day: the distribution system carries the day's demand in those "
                           "hours (interpretation 256).")
    if inst_rows:
        sheet.flag("info", "Institutions are added to the per capita demand: enter only those whose demand the per capita supply does not "
                           "cover, such as large hospitals, hostels and stations.", f"{REF}, Table 2.3")
    sheet.flag("info", "The fire demand is given beside the average daily demand, not in it: a third of it is commonly held in the service "
                       "reservoirs (interpretation 255).")

    charts = []
    if len(inp.stages) > 1:
        charts.append({
            "id": "demand", "title": f"Water demand, {inp.mark}",
            "x": {"label": "Year", "unit": "", "from_zero": False, "year": True}, "y": {"label": "Demand", "unit": "MLD"},
            "series": [
                {"name": "Average daily demand", "kind": "line", "ink": "strong",
                 "points": [[t, round(_mld(a), 3)] for t, a in zip(years, averages, strict=True)]},
                *([{"name": "With the fire provision", "kind": "line", "slot": 3, "dashed": True,
                    "points": [[t, round(_mld(a) + fk / 1000.0, 3)] for t, a, fk in zip(years, averages, fires, strict=True)]}]
                  if inp.fire != "none" else []),
                {"name": "Peak flow, as a daily volume", "kind": "line", "slot": 2,
                 "points": [[t, round(p * SECONDS_A_DAY / 1e6, 3)] for t, p in zip(years, peaks, strict=True)]},
            ],
            "note": "The peak flow is the rate the distribution system carries, shown as the volume it would deliver in a day. The "
                    "calculation gives every figure.",
        })

    checks = sheet.checks()
    ok = sheet.all_ok()
    first = inp.stages[0]
    key_results = [
        {"label": f"Average daily demand in {t_end:.0f}", "sym": "D", "value": round(_mld(averages[-1]), 3), "unit": "MLD", "dp": 2},
        {"label": f"Peak flow in {t_end:.0f}", "sym": "Q_p", "value": round(peaks[-1], 1), "unit": "L/s", "dp": 1},
        *([{"label": f"Fire demand in {t_end:.0f}", "sym": "F_d", "value": round(fires[-1], 1), "unit": "kL/d", "dp": 0}] if inp.fire != "none" else []),
        *([{"label": f"Average daily demand in {first.year}", "sym": "D", "value": round(_mld(averages[0]), 3), "unit": "MLD", "dp": 2}]
          if len(inp.stages) > 1 else []),
        {"label": "Supply per head with losses", "sym": "", "value": round(per_head, 1), "unit": "lpcd", "dp": 1},
        {"label": f"Peak factor in {t_end:.0f}", "sym": "k", "value": round(factors[-1], 2), "unit": "", "dp": 2},
    ]
    stages = [{
        "year": s.year, "population": s.population, "floating": s.floating, "domestic": round(d_r, 3), "floating_demand": round(d_f, 3),
        "institutional": round(institutional, 3), "bulk": round(bulk, 3), "net": round(net, 3), "losses": round(loss, 3),
        "average": round(avg, 3), "average_lps": round(avg / SECONDS_A_DAY, 6), "fire_kld": round(fk, 6),
        "with_fire": round(avg + fk * 1000.0, 3), "peak_factor_table": k_t, "factor": round(k, 6), "peak_lps": round(p, 6),
    } for s, d_r, d_f, net, loss, avg, fk, k_t, k, p in zip(inp.stages, domestic, floating, nets, losses, averages, fires, tables, factors, peaks,
                                                         strict=True)]
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok), "checks_total": len(checks), "max_utilisation": None,
        "key_results": key_results,
        "data": {
            "per_capita": q, "per_capita_table": q_table, "floating_supply": q_f, "losses": u, "institutions": inst_rows,
            "supply_hours": inp.supply_hours, "stages": stages, "years": [s.year for s in inp.stages],
            "average_mld": [round(_mld(a), 3) for a in averages],  # to a kilolitre: what a main takes from it (D94)
            "peak_lps": [round(p, 6) for p in peaks],
            "fire_kld": [round(f, 3) for f in fires],  # to a litre: what a reservoir takes from it (D94)
            "per_head": round(per_head, 6),
            # offered to the sewer network (D97): the years of the first and last stages, and the first's population as a share of the last's
            "first_year": inp.stages[0].year, "last_year": inp.stages[-1].year,
            "first_share_pct": round(100.0 * inp.stages[0].population / inp.stages[-1].population, 2),
        },
        "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": charts,
    }
