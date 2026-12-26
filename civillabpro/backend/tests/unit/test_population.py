"""The population forecast (WAT-001): the CPHEEO kernel, the engine's branches and stops, and a sweep. The arithmetic of the methods is
in the hand check (tests/handcheck/check_population.py)."""

import math
import random

import pytest
from pydantic import ValidationError

from app.engineering import cpheeo
from app.modules.water.domain.population import PopulationInput, design_population_forecast


def _census(*pairs):
    return [{"year": y, "population": p} for y, p in pairs]


def test_table_2_1_and_the_census_series():
    assert cpheeo.design_period("distribution") == 30 and cpheeo.design_period("pumps") == 15 and cpheeo.design_period("dams") == 50
    pops = [100.0, 150.0, 180.0, 200.0]
    assert cpheeo.increases(pops) == [50, 30, 20] and cpheeo.incremental_increases(pops) == [-20, -10]
    assert cpheeo.growth_rates(pops) == pytest.approx([0.5, 0.2, 1 / 9])
    with pytest.raises(ValueError, match="positive rate"):
        cpheeo.geometric_mean_rate([0.2, -0.1])


def test_the_decreasing_rate_compounds_a_part_interval_and_never_falls():
    steps = cpheeo.decreasing_rate_steps(1000.0, 2011, 10, 0.2, 0.15, 3)
    assert [(s.start, round(s.rate, 6)) for s in steps] == [(2011, 0.05), (2021, 0.0), (2031, 0.0)]
    assert [round(s.population, 6) for s in steps] == [1050.0, 1050.0, 1050.0]
    assert cpheeo.decreasing_rate(1000.0, 0.2, 0.15, 0.5) == pytest.approx(1000 * 1.05 ** 0.5)
    assert cpheeo.decreasing_rate(1000.0, 0.2, 0.15, 0) == 1000.0


def test_the_logistic_curve_needs_a_saturation_above_the_last_census():
    fit = cpheeo.logistic_fit(1971, 42350, 63410, 92180, 20)
    assert fit is not None and fit.n < 0 and fit.at(2011) == pytest.approx(92180) and fit.at(3000) == pytest.approx(fit.saturation)
    assert cpheeo.logistic_fit(1991, 10000, 12000, 15000, 10) is None  # 12000^2 < 10000 x 15000: faster than geometrical
    assert cpheeo.logistic_fit(1991, 15000, 17000, 16000, 10) is None  # not rising


@pytest.mark.parametrize(("inputs", "message"), [
    ({"census": _census((1991, 100), (2001, 120))}, "at least 3"),
    ({"census": _census((2001, 100), (1991, 120), (2011, 140))}, "oldest first"),
    ({"census": _census((1991, 100), (2001, 120), (2016, 140))}, "equally spaced"),
    ({"base_year": 2005}, "must not be before the last census, 2011"),
    ({"intermediate_years": 30}, "before the end of the design period"),
    ({"census": _census((1991, 0), (2001, 120), (2011, 140))}, "greater than or equal to 1"),
])
def test_inputs_out_of_bounds_are_refused(inputs, message):
    with pytest.raises(ValidationError) as exc:
        PopulationInput.model_validate(inputs)
    assert message in str(exc.value)


def test_a_design_period_shorter_than_table_2_1_is_not_ok():
    r = design_population_forecast(PopulationInput(component="mains", design_period_years=20, intermediate_years=10))
    check = next(c for s in r["sheet"]["sections"] for c in s["items"] if c["kind"] == "check")
    assert (check["lhs"], check["rhs"], check["ok"]) == (20, 30, False) and r["status"] == "not_ok" and r["checks_passed"] == 0
    assert r["max_utilisation"] is None  # a period is not a utilisation


def test_the_base_year_at_the_last_census_forecasts_the_census_figure():
    r = design_population_forecast(PopulationInput(base_year=2011))
    assert {m: v[0] for m, v in r["data"]["forecasts"].items()} == pytest.approx({m: 92180 for m in cpheeo.METHODS})
    assert r["data"]["intervals"][0] == 0


def test_methods_that_cannot_apply_say_why_and_the_mean_takes_the_rest():
    # a fall from 2001 to 2011 (no geometric mean), increases shrinking fast (the incremental method falls below nothing by 2060), the
    # last three figures not rising (no logistic curve); the decreasing rate holds the population once the rate reaches nothing
    inp = PopulationInput(census=_census((1981, 10000), (1991, 15000), (2001, 17000), (2011, 16000)), base_year=2030, design_period_years=30)
    r = design_population_forecast(inp)
    why = r["data"]["not_applicable"]
    assert set(why) == {"incremental", "geometric", "logistic"} and why["incremental"] == "it gives no population by 2060"
    assert "geometric mean needs a positive rate" in why["geometric"] and "P_1^2 must exceed P_0 P_2" in why["logistic"]
    flags = [f["message"] for f in r["sheet"]["flags"]]
    assert any(m.startswith("The geometrical increase method does not apply") for m in flags)
    assert r["data"]["forecasts"]["decreasing_rate"] == pytest.approx([16000, 16000, 16000])
    arith = r["data"]["forecasts"]["arithmetic"]
    assert r["data"]["adopted"] == pytest.approx([(a + 16000) / 2 for a in arith]) and r["status"] == "ok"
    names = [s["name"] for s in r["charts"][0]["series"]]
    assert names == ["Census", "Arithmetical increase", "Decreasing rate of growth", "Mean of the methods (adopted)", "Adopted"]
    slots = {s["name"]: s.get("slot") for s in r["charts"][0]["series"]}
    assert slots["Arithmetical increase"] == 1 and slots["Decreasing rate of growth"] == 4  # each method keeps its colour


def test_adopting_a_method_that_does_not_apply_stops():
    inp = PopulationInput(census=_census((1991, 10000), (2001, 12000), (2011, 15000)), adopted="logistic")
    r = design_population_forecast(inp)
    assert r["status"] == "stopped" and r["stop_message"].startswith("The logistic curve method does not apply to these census figures")
    assert r["key_results"] == [] and r["charts"] == []


def test_one_method_adopted_reports_its_figures_and_the_chart_marks_it():
    r = design_population_forecast(PopulationInput(adopted="incremental", intermediate_years=0))
    assert r["data"]["adopted"] == r["data"]["forecasts"]["incremental"] and len(r["data"]["years"]) == 2
    assert [k["label"] for k in r["key_results"][:2]] == ["Population in 2058", "Population in 2028"]
    chart = r["charts"][0]
    assert chart["x"]["from_zero"] is False and chart["x"]["year"] is True
    assert "Incremental increase (adopted)" in [s["name"] for s in chart["series"]]
    assert not any(s["name"].startswith("Mean") for s in chart["series"])


def test_years_print_as_years():
    from app.modules.structural.domain.compare import input_rows
    from app.modules.structural.domain.registry import ELEMENTS

    spec = ELEMENTS["population_forecast"]
    rows = {r.key: r.lines for r in input_rows(spec.input_schema(), spec.defaults())}
    assert rows["base_year"] == ["2028"] and rows["census"][0] == "1. year 1971, population 42,350 persons"


def test_a_sweep_of_towns_never_fails_and_the_mean_lies_among_the_methods():
    rnd = random.Random(20261226)
    for _ in range(300):
        k = rnd.randint(3, 8)
        interval = rnd.choice((5, 10))
        start = rnd.randint(1901, 2011 - (k - 1) * interval)
        pops = [rnd.randint(500, 200000)]
        for _ in range(k - 1):
            pops.append(max(1, round(pops[-1] * (1 + rnd.uniform(-0.15, 0.6)))))
        last = start + (k - 1) * interval
        inp = PopulationInput(census=_census(*((start + i * interval, p) for i, p in enumerate(pops))), base_year=last + rnd.randint(0, 20),
                              design_period_years=rnd.choice((15, 30, 50)), intermediate_years=0, component=rnd.choice(list(cpheeo.DESIGN_PERIODS)))
        r = design_population_forecast(inp)
        assert r["status"] in ("ok", "not_ok")
        live = [v for v in r["data"]["forecasts"].values() if v is not None]
        assert live and r["data"]["forecasts"]["arithmetic"] is not None or "arithmetic" in r["data"]["not_applicable"]
        for i, p in enumerate(r["data"]["adopted"]):
            values = [v[i] for v in live]
            assert min(values) - 1e-6 <= p <= max(values) + 1e-6 and p > 0 and math.isfinite(p)


def test_a_town_no_method_fits_stops():
    inp = PopulationInput(census=_census((1981, 3000), (1991, 1000), (2001, 3000), (2011, 1000)), intermediate_years=0)
    r = design_population_forecast(inp)
    assert r["status"] == "stopped" and r["stop_message"].startswith("None of the methods applies to these census figures")
    assert len([f for f in r["sheet"]["flags"] if "does not apply" in f["message"]]) == 5
