"""Population forecast for a water supply scheme from the town's census figures, to the CPHEEO Manual on Water Supply and Treatment.

A scheme is designed for the population at the end of its design period, counted from the base year, the year it is expected to
be commissioned; the components that are built in stages (pumps, treatment units, service reservoirs) are commonly designed for
the population at an intermediate stage. The design period of the component the forecast is for is checked against Table 2.1.

The census figures, at equal intervals (interpretation 246), give the increase over each interval x, the change of the increase y,
the rate of growth r and the fall of the rate d. Five methods of Cl. 2.2.7 project from the last census by n intervals
(interpretation 247):

* arithmetical increase, P = P_c + n x_m (Cl. 2.2.7.1);
* incremental increase, P = P_c + n x_m + n (n + 1) / 2 y_m (Cl. 2.2.7.2);
* geometrical increase, P = P_c (1 + r_g)^n with r_g the geometric mean of the rates (Cl. 2.2.7.3; interpretation 248);
* decreasing rate of growth, the rate falling by d_m in each interval (Cl. 2.2.7.4; interpretation 249);
* the logistic curve through three census figures at equal intervals (Cl. 2.2.7.8; interpretation 250).

A method does not apply where its premise fails for the figures (a fall in some interval for the geometrical mean, a rate of
growth that has not fallen for the decreasing rate, no saturation above the last figure for the logistic curve) or where it gives
no population by a year asked for; the sheet says why. The forecast adopted is one method, or the mean of those that apply
(interpretation 251).

Worked example (the defaults): a town counted 42350, 51870, 63410, 76920 and 92180 at the censuses of 1971 to 2011; the forecast is
for a distribution system (30 years, Table 2.1) commissioned in 2028, with an intermediate stage 15 years on. By 2058 (n = 4.7) the
arithmetical increase gives 150730, the incremental 176359, the geometrical 229708, the decreasing rate 195171 and the logistic
curve 187663; their mean, adopted, is 187926 (151817 in 2043, 121091 in 2028). tests/handcheck/check_population.py reproduces the
results independently.

Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engineering import cpheeo
from app.engineering.trace import CalcSheet

ELEMENT_TYPE = "population_forecast"
ENGINE_VERSION = "1.0.0"
REF = cpheeo.CODE
CODE_BASIS = (REF,)

MIN_CENSUS = 3  # two increases and one change of increase
MAX_CENSUS = 15
CURVE_STEP = 1.0  # years between the points of the chart's curves
ADOPT_LABELS = {**cpheeo.METHOD_LABELS, "mean": "Mean of the methods that apply"}
COMPONENT_LABELS = {k: f"{label} ({years} years)" for k, (label, years) in cpheeo.DESIGN_PERIODS.items()}
_EXAMPLE = ((1971, 42350), (1981, 51870), (1991, 63410), (2001, 76920), (2011, 92180))

Component = Literal["dams", "infiltration", "pump_house", "pumps", "treatment", "connections", "mains", "reservoirs", "distribution"]
Adopted = Literal["arithmetic", "incremental", "geometric", "decreasing_rate", "logistic", "mean"]


def _f(default: Any, title: str, group: str, unit: str = "", labels: dict[str, str] | None = None, year: bool = False, **kw: Any) -> Any:
    """A field with the property grid's metadata; ``year`` prints the number as a year, without a thousands separator."""
    extra: dict[str, Any] = {"group": group, "unit": unit}
    if labels:
        extra["labels"] = labels
    if year:
        extra["year"] = True
    return Field(default, title=title, json_schema_extra=extra, **kw)


class CensusRow(BaseModel):
    """The town's population at one census."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    year: int = _f(2011, "Year", "Census", "", year=True, ge=1800, le=2100)
    population: int = _f(10000, "Population", "Census", "persons", ge=1, le=100_000_000)


class PopulationInput(BaseModel):
    """Everything the population forecast reads. Years as calendar years, populations in persons."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("Sahyadri Nagar", "Town or scheme", "Scheme", min_length=1, max_length=40)
    census: list[CensusRow] = _f([CensusRow(year=y, population=p) for y, p in _EXAMPLE], "Census figures", "Census", "",
                                 min_length=MIN_CENSUS, max_length=MAX_CENSUS,
                                 description="The town's population at each census, oldest first, at equal intervals (the decennial census: "
                                             "every ten years); at least three")
    component: Component = _f("distribution", "Designed for", "Design period", labels=COMPONENT_LABELS,
                              description="The component of the scheme whose design period is checked (Table 2.1)")
    base_year: int = _f(2028, "Base year", "Design period", "", year=True, ge=1900, le=2100,
                        description="The year the scheme is expected to be commissioned: the design period counts from it")
    design_period_years: int = _f(30, "Design period", "Design period", "years", ge=5, le=60,
                                  description="From the base year; not less than Table 2.1's for the component")
    intermediate_years: int = _f(15, "Intermediate stage", "Design period", "years", ge=0, le=59,
                                 description="From the base year, for the components built in stages (pumps, treatment units, service "
                                             "reservoirs); 0 for none")
    adopted: Adopted = _f("mean", "Forecast adopted", "Forecast", labels=ADOPT_LABELS,
                          description="One method, or the mean of the methods that apply to the census figures")

    @model_validator(mode="after")
    def _consistent(self) -> PopulationInput:
        years = [c.year for c in self.census]
        if any(b <= a for a, b in zip(years, years[1:], strict=False)):
            raise ValueError("Enter the census figures oldest first, one for each year.")
        if len({b - a for a, b in zip(years, years[1:], strict=False)}) > 1:
            raise ValueError(f"The census years must be equally spaced, as the methods work on the increase per interval: {', '.join(map(str, years))}.")
        if self.base_year < years[-1]:
            raise ValueError(f"The base year must not be before the last census, {years[-1]}.")
        if self.intermediate_years >= self.design_period_years:
            raise ValueError("The intermediate stage must come before the end of the design period, or be 0 for none.")
        return self


def _n(x: float, dp: int = 0) -> str:
    return f"{x:.{dp}f}"


def _pct(r: float) -> str:
    return f"{r * 100:.2f}"


def design_population_forecast(inp: PopulationInput) -> dict[str, Any]:
    sheet = CalcSheet()
    years = [float(c.year) for c in inp.census]
    pops = [float(c.population) for c in inp.census]
    T = years[1] - years[0]
    t_c, p_c = years[-1], pops[-1]
    x = cpheeo.increases(pops)
    y = cpheeo.incremental_increases(pops)
    r = cpheeo.growth_rates(pops)
    d = [a - b for a, b in zip(r, r[1:], strict=False)]

    sheet.section("Census figures")
    for t, p in zip(years, pops, strict=True):
        sheet.step("Input", f"Population at the census of {t:.0f}", "P", "", p, "persons", 0)
    sheet.step("Input", "Census interval", "T", "", T, "years", 0)
    for i, xi in enumerate(x):
        sheet.step(f"{REF}, Cl. 2.2.7.1", f"Increase {years[i]:.0f} to {years[i + 1]:.0f}", "x = P_(i+1) - P_i",
                   f"{_n(pops[i + 1])} - {_n(pops[i])}", xi, "persons", 0)
    for i, yi in enumerate(y):
        sheet.step(f"{REF}, Cl. 2.2.7.2", f"Change of the increase, {years[i + 1]:.0f} to {years[i + 2]:.0f} on the interval before",
                   "y = x_(i+1) - x_i", f"{_n(x[i + 1])} - {_n(x[i])}", yi, "persons", 0)
    for i, ri in enumerate(r):
        sheet.step(f"{REF}, Cl. 2.2.7.3", f"Rate of growth {years[i]:.0f} to {years[i + 1]:.0f}", "r = x_i / P_i",
                   f"{_n(x[i])} / {_n(pops[i])}", ri * 100, "%", 2)
    for i, di in enumerate(d):
        sheet.step(f"{REF}, Cl. 2.2.7.4", f"Fall of the rate of growth, {years[i + 1]:.0f} to {years[i + 2]:.0f} on the interval before",
                   "d = r_i - r_(i+1)", f"{_pct(r[i])} - {_pct(r[i + 1])}", di * 100, "%", 2)

    sheet.section("Design period")
    component, period = cpheeo.DESIGN_PERIODS[inp.component]
    sheet.step(f"{REF}, Table 2.1", "Component designed for", "", "", component, "")
    sheet.step(f"{REF}, Table 2.1", "Design period of the component", "", "", period, "years", 0)
    sheet.check("design_period", f"{REF}, Table 2.1", "Design period not less than Table 2.1's", "Entered", inp.design_period_years, ">=",
                "Table 2.1", period, "years", 0, ratio=False)
    base = float(inp.base_year)
    targets: list[tuple[str, float]] = [("base year", base)]
    if inp.intermediate_years:
        targets.append(("intermediate stage", base + inp.intermediate_years))
    targets.append(("end of the design period", base + inp.design_period_years))
    sheet.step("Input", "Base year, the year of commissioning", "t_0", "", f"{base:.0f}", "")
    ns = []
    for stage, t in targets:
        n = (t - t_c) / T
        ns.append(n)
        sheet.step("Interpretation 247", f"Intervals from the last census to {t:.0f}, the {stage}", "n = (t - t_c) / T",
                   f"({t:.0f} - {t_c:.0f}) / {T:.0f}", n, "", 2)

    fns: dict[str, Callable[[float], float]] = {}
    why: dict[str, str] = {}

    sheet.section(cpheeo.METHOD_LABELS["arithmetic"])
    xm = sum(x) / len(x)
    sheet.step(f"{REF}, Cl. 2.2.7.1", "Mean increase per interval", "x_m = sum(x) / (k - 1)", f"{_n(sum(x))} / {len(x)}", xm, "persons", 1)
    fns["arithmetic"] = lambda n: cpheeo.arithmetic(p_c, xm, n)
    for (_, t), n in zip(targets, ns, strict=True):
        sheet.step(f"{REF}, Cl. 2.2.7.1", f"Population in {t:.0f}", "P = P_c + n x_m", f"{_n(p_c)} + {n:.2f} x {xm:.1f}",
                   fns["arithmetic"](n), "persons", 0)

    sheet.section(cpheeo.METHOD_LABELS["incremental"])
    ym = sum(y) / len(y)
    sheet.step(f"{REF}, Cl. 2.2.7.2", "Mean change of the increase per interval", "y_m = sum(y) / (k - 2)", f"{_n(sum(y))} / {len(y)}", ym,
               "persons", 1)
    fns["incremental"] = lambda n: cpheeo.incremental(p_c, xm, ym, n)
    for (_, t), n in zip(targets, ns, strict=True):
        sheet.step(f"{REF}, Cl. 2.2.7.2", f"Population in {t:.0f}", "P = P_c + n x_m + n (n + 1) / 2 y_m",
                   f"{_n(p_c)} + {n:.2f} x {xm:.1f} + {n:.2f} x {n + 1:.2f} / 2 x {ym:.1f}", fns["incremental"](n), "persons", 0)

    sheet.section(cpheeo.METHOD_LABELS["geometric"])
    rg = None
    if all(ri > 0 for ri in r):
        rg = cpheeo.geometric_mean_rate(r)
        sheet.step(f"{REF}, Cl. 2.2.7.3", "Geometric mean of the rates of growth", "r_g = k-th root of (r_1 r_2 ... r_k)",
                   f"({' x '.join(f'{ri:.4f}' for ri in r)})^{1 / len(r):.4g}", rg * 100, "%", 2)
        rate = rg
        fns["geometric"] = lambda n: cpheeo.geometric(p_c, rate, n)
        for (_, t), n in zip(targets, ns, strict=True):
            sheet.step(f"{REF}, Cl. 2.2.7.3", f"Population in {t:.0f}", "P = P_c (1 + r_g)^n", f"{_n(p_c)} x (1 + {rg:.4f})^{n:.2f}",
                       fns["geometric"](n), "persons", 0)
    else:
        why["geometric"] = "the population did not grow in every census interval, and the geometric mean needs a positive rate in each"

    sheet.section(cpheeo.METHOD_LABELS["decreasing_rate"])
    dm = sum(d) / len(d)
    sheet.step(f"{REF}, Cl. 2.2.7.4", "Mean fall of the rate of growth per interval", "d_m = sum(d) / (k - 2)",
               f"({' + '.join(_pct(di) for di in d)}) / {len(d)}".replace("+ -", "- "), dm * 100, "%", 2)
    if dm > 0:
        whole = math.floor(max(ns) + 1e-9)
        steps = cpheeo.decreasing_rate_steps(p_c, t_c, T, r[-1], dm, whole + 1)
        prev_r, prev_p = r[-1], p_c
        for s in steps[:whole]:
            sheet.step(f"{REF}, Cl. 2.2.7.4", f"Rate of growth {s.start:.0f} to {s.start + T:.0f}", "r = r_before - d_m (not below nothing)",
                       f"{_pct(prev_r)} - {_pct(dm)}", s.rate * 100, "%", 2)
            sheet.step(f"{REF}, Cl. 2.2.7.4", f"Population in {s.start + T:.0f}", "P = P_before (1 + r)", f"{_n(prev_p)} x (1 + {s.rate:.4f})",
                       s.population, "persons", 0)
            prev_r, prev_p = s.rate, s.population
        last_rate = r[-1]
        fns["decreasing_rate"] = lambda n: cpheeo.decreasing_rate(p_c, last_rate, dm, n)
        for (_, t), n in zip(targets, ns, strict=True):
            j = math.floor(n + 1e-9)
            part = n - j
            if part <= 1e-9:
                continue  # a whole number of intervals: the population above
            p_j = steps[j - 1].population if j >= 1 else p_c
            t_j = t_c + j * T
            sheet.step("Interpretation 247", f"Population in {t:.0f}", f"P = P_{t_j:.0f} (1 + r)^n_p, with r of {t_j:.0f} to {t_j + T:.0f} and n_p = n - {j}",
                       f"{_n(p_j)} x (1 + {steps[j].rate:.4f})^{part:.2f}", fns["decreasing_rate"](n), "persons", 0)
    else:
        why["decreasing_rate"] = "the rate of growth has not fallen on the mean over the census intervals, and the method assumes it falls"

    sheet.section(cpheeo.METHOD_LABELS["logistic"])
    k = len(pops)
    i0 = 0 if k % 2 else 1
    i1 = (i0 + k - 1) // 2
    t0, t1, t2 = years[i0], years[i1], years[-1]
    p0, p1, p2 = pops[i0], pops[i1], pops[-1]
    fit = cpheeo.logistic_fit(t0, p0, p1, p2, t1 - t0)
    for name, t, p in (("P_0", t0, p0), ("P_1", t1, p1), ("P_2", t2, p2)):
        sheet.step("Interpretation 250", f"Census figure taken, {t:.0f}", name, "", p, "persons", 0)
    sheet.step("Interpretation 250", "Interval between them", "t_1", f"{t1:.0f} - {t0:.0f}", t1 - t0, "years", 0)
    if fit is not None:
        curve = fit
        sheet.step(f"{REF}, Cl. 2.2.7.8", "Saturation population", "P_s = (2 P_0 P_1 P_2 - P_1^2 (P_0 + P_2)) / (P_0 P_2 - P_1^2)",
                   f"(2 x {_n(p0)} x {_n(p1)} x {_n(p2)} - {_n(p1)}^2 x ({_n(p0)} + {_n(p2)})) / ({_n(p0)} x {_n(p2)} - {_n(p1)}^2)",
                   fit.saturation, "persons", 0)
        sheet.step(f"{REF}, Cl. 2.2.7.8", "Constant m", "m = (P_s - P_0) / P_0", f"({fit.saturation:.0f} - {_n(p0)}) / {_n(p0)}", fit.m, "", 4)
        sheet.step(f"{REF}, Cl. 2.2.7.8", "Constant n", "n = (1 / t_1) ln[P_0 (P_s - P_1) / (P_1 (P_s - P_0))]",
                   f"(1 / {t1 - t0:.0f}) ln[{_n(p0)} x ({fit.saturation:.0f} - {_n(p1)}) / ({_n(p1)} x ({fit.saturation:.0f} - {_n(p0)}))]",
                   fit.n, "per year", 6)
        fns["logistic"] = lambda n: curve.at(t_c + n * T)
        for (_, t), n in zip(targets, ns, strict=True):
            sheet.step(f"{REF}, Cl. 2.2.7.8", f"Population in {t:.0f}", "P = P_s / (1 + m exp[n (t - t_0)])",
                       f"{fit.saturation:.0f} / (1 + {fit.m:.4f} x exp[{fit.n:.6f} x ({t:.0f} - {t0:.0f})])", fns["logistic"](n), "persons", 0)
    else:
        why["logistic"] = (f"the census figures of {t0:.0f}, {t1:.0f} and {t2:.0f} do not rise toward a saturation above the last: "
                           "P_1^2 must exceed P_0 P_2")

    forecasts: dict[str, list[float] | None] = {}
    for m in cpheeo.METHODS:
        if m not in fns:
            forecasts[m] = None
            continue
        values = [fns[m](n) for n in ns]
        low = next((t for (_, t), v in zip(targets, values, strict=True) if not v > 0), None)
        if low is not None:
            why[m] = f"it gives no population by {low:.0f}"
            del fns[m]
            forecasts[m] = None
        else:
            forecasts[m] = values
    for m in cpheeo.METHODS:
        if m in why:
            sheet.flag("info", f"The {cpheeo.METHOD_LABELS[m].lower()} method does not apply: {why[m]}.", f"{REF}, {cpheeo.METHOD_CLAUSES[m]}")
    sheet.flag("info", "The forecast is of the resident population the census counts. A floating population (pilgrims, tourists, "
                       "commuters) and institutions are not included: add them where the demand is worked out.")

    applicable = [m for m in cpheeo.METHODS if forecasts[m] is not None]
    if not applicable:
        return _stopped(sheet, "None of the methods applies to these census figures (see the notes): check the figures, or forecast by the "
                               "master plan or a comparison with similar towns.")
    if inp.adopted != "mean" and forecasts[inp.adopted] is None:
        return _stopped(sheet, f"The {cpheeo.METHOD_LABELS[inp.adopted].lower()} method does not apply to these census figures "
                               f"({why[inp.adopted]}): adopt another method, or the mean of those that apply.")

    sheet.section("Forecast adopted")
    sheet.step("Interpretation 251", "Forecast adopted", "", "", ADOPT_LABELS[inp.adopted], "")
    adopted: list[float] = []
    for i, (stage, t) in enumerate(targets):
        if inp.adopted == "mean":
            vals = [forecasts[m][i] for m in applicable]  # type: ignore[index]
            p = sum(vals) / len(vals)
            sheet.step("Interpretation 251", f"Population in {t:.0f}, the {stage}", "P = sum(P_method) / j",
                       f"({' + '.join(_n(v) for v in vals)}) / {len(vals)}", p, "persons", 0)
        else:
            p = forecasts[inp.adopted][i]  # type: ignore[index]
            sheet.step(f"{REF}, {cpheeo.METHOD_CLAUSES[inp.adopted]}", f"Population in {t:.0f}, the {stage}", "", "", p, "persons", 0)
        adopted.append(p)
    finals = [forecasts[m][-1] for m in applicable]  # type: ignore[index]
    mean_final = sum(finals) / len(finals)
    spread = (max(finals) - min(finals)) / mean_final
    t_end = targets[-1][1]
    sheet.step("Interpretation 251", f"Spread of the methods in {t_end:.0f}", "(P_max - P_min) / P_mean",
               f"({_n(max(finals))} - {_n(min(finals))}) / {_n(mean_final)}", spread * 100, "%", 1)

    def curve_points(fn: Callable[[float], float]) -> list[list[float]]:
        pts, t = [], t_c
        while t < t_end + 1e-9:
            pts.append([t, round(fn((t - t_c) / T))])
            t += CURVE_STEP
        if pts[-1][0] < t_end:
            pts.append([t_end, round(fn((t_end - t_c) / T))])
        return pts

    # Each method keeps its colour (its slot) whichever others apply; the census and the figures adopted are in neutral inks.
    series: list[dict[str, Any]] = [{"name": "Census", "kind": "point", "ink": "muted",
                                     "points": [[t, p] for t, p in zip(years, pops, strict=True)]}]
    for m in applicable:
        series.append({"name": cpheeo.METHOD_LABELS[m] + (" (adopted)" if m == inp.adopted else ""), "kind": "line",
                       "slot": cpheeo.METHODS.index(m) + 1, "points": curve_points(fns[m])})
    if inp.adopted == "mean":
        series.append({"name": "Mean of the methods (adopted)", "kind": "line", "ink": "strong", "dashed": True,
                       "points": curve_points(lambda n: sum(fns[m](n) for m in applicable) / len(applicable))})
    series.append({"name": "Adopted", "kind": "point", "ink": "strong", "labels_left": True,
                   "points": [[t, round(p)] for (_, t), p in zip(targets, adopted, strict=True)], "labels": [f"{t:.0f}" for _, t in targets]})
    charts = [{
        "id": "forecast", "title": f"Population forecast, {inp.mark}",
        "x": {"label": "Year", "unit": "", "from_zero": False, "year": True}, "y": {"label": "Population", "unit": "persons"},
        "series": series,
        "note": "Each method projects from the last census; the logistic curve passes through the three census figures it takes. The "
                "calculation gives every method's figures.",
    }]

    checks = sheet.checks()
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    key_results = [
        *({"label": f"Population in {t:.0f}", "sym": "P", "value": round(p), "unit": "persons", "dp": 0}
          for (_, t), p in reversed(list(zip(targets, adopted, strict=True)))),
        {"label": "Forecast adopted", "sym": "", "value": ADOPT_LABELS[inp.adopted], "unit": "", "dp": 0},
        {"label": "Methods that apply", "sym": "", "value": f"{len(applicable)} of {len(cpheeo.METHODS)}", "unit": "", "dp": 0},
        {"label": f"Spread of the methods in {t_end:.0f}", "sym": "", "value": round(spread * 100, 1), "unit": "%", "dp": 1},
        {"label": f"Growth {years[-2]:.0f} to {t_c:.0f}", "sym": "r", "value": round(r[-1] * 100, 2), "unit": "%", "dp": 2},
    ]
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok), "checks_total": len(checks), "max_utilisation": None,
        "key_results": key_results,
        "data": {
            "interval": T, "census": [[t, p] for t, p in zip(years, pops, strict=True)], "increases": x, "incremental_increases": y,
            "rates": [round(v, 9) for v in r], "rate_falls": [round(v, 9) for v in d], "mean_increase": round(xm, 6),
            "mean_incremental_increase": round(ym, 6), "geometric_rate": None if rg is None else round(rg, 9), "mean_rate_fall": round(dm, 9),
            "logistic": None if fit is None else {"t0": t0, "p0": p0, "p1": p1, "p2": p2, "interval": t1 - t0,
                                                  "saturation": round(fit.saturation, 3), "m": round(fit.m, 9), "n": round(fit.n, 12)},
            "design_period": period, "years": [t for _, t in targets], "stages": [s for s, _ in targets], "intervals": [round(n, 6) for n in ns],
            "forecasts": {m: None if v is None else [round(p, 3) for p in v] for m, v in forecasts.items()},
            "not_applicable": why, "adopted": [round(p, 3) for p in adopted], "spread": round(spread, 6),
        },
        "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": charts,
    }


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped", "stop_message": message,
        "checks_passed": sum(1 for c in sheet.checks() if c.ok), "checks_total": len(sheet.checks()), "max_utilisation": None, "key_results": [],
        "data": {}, "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }
