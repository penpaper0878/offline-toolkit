"""The service reservoir (WAT-020): the worked example, the refusals, the branches, checks and notes, and a sweep. The arithmetic is in
the hand check (tests/handcheck/check_reservoir.py)."""

import random

import pytest
from pydantic import ValidationError

from app.engineering import cpheeo
from app.modules.water.domain.reservoir import IMPORT_STAGES, ReservoirInput, design_service_reservoir


def _checks(r):
    return {c["id"]: c for s in r["sheet"]["sections"] for c in s["items"] if c["kind"] == "check"}


def _flags(r):
    return " ".join(f["message"] for f in r["sheet"]["flags"])


def _titles(r):
    return [i["title"] for s in r["sheet"]["sections"] for i in s["items"]]


ESR = {"kind": "esr", "stages": [{"year": 2028, "demand_mld": 1.8, "fire_kld": 260}, {"year": 2043, "demand_mld": 2.4, "fire_kld": 300}],
       "inflow": [{"start_h": 6, "end_h": 18}], "shape": "circular", "compartments": 1, "depth_m": 5.0, "dead_m": 0.2,
       "ground_m": 588.0, "floor_m": None, "critical_ground_m": 590.0, "storeys": 3, "losses_m": 8.0}


def test_the_manuals_values():
    assert cpheeo.residual_head(1) == 7 and cpheeo.residual_head(3) == 17 and cpheeo.FIRE_RESERVE_HOURS == 8
    assert cpheeo.DESIGN_PERIODS["reservoirs"][1] == 15


def test_the_worked_example():
    r = design_service_reservoir(ReservoirInput())
    assert r["status"] == "ok" and (r["checks_passed"], r["checks_total"]) == (3, 3) and r["max_utilisation"] is None
    keys = {k["label"]: k["value"] for k in r["key_results"]}
    assert keys == {"Capacity required": 6405, "Capacity provided": 6416, "Balancing, of the day's demand": 24.2, "Length": 32.7,
                    "Width": 21.8, "Full supply level": 610.0}
    d = r["data"]
    assert d["mass_curve_storage"] == pytest.approx(0.241666667 * 24803) and d["fire_reserve"] == pytest.approx(1232.14 / 3)
    assert (d["lwl"], d["fsl"], d["lwl_required"]) == (605.5, 610.0, 599.0) and d["staging"] is None
    assert [c["id"] for c in r["charts"]] == ["flows", "mass"] and r["bbs"] is None and r["drawing"] is None
    assert "Greatest surplus, at 06:00" in _titles(r) and "Least surplus, the greatest deficit, at 22:00" in _titles(r)


@pytest.mark.parametrize(("inputs", "message"), [
    ({"stages": []}, "at least 1"),
    ({"stages": [{"year": 2043, "demand_mld": 5}, {"year": 2028, "demand_mld": 4}], "design_year": 2035}, "in order of the years"),
    ({"design_year": 2060}, "must lie within the stages, 2028 to 2058"),
    ({"inflow": [{"start_h": 18, "end_h": 6}]}, "a period over midnight is two"),
    ({"inflow": [{"start_h": 0, "end_h": 12}, {"start_h": 10, "end_h": 20}]}, "without overlaps"),
    ({"pumping": [{"start_h": 4, "end_h": 4}]}, "hours of pumping out in order"),
    ({"pattern": [{"start_h": 0, "end_h": 12, "factor": 1}, {"start_h": 13, "end_h": 24, "factor": 1}]}, "each period starting where the last ended"),
    ({"pattern": [{"start_h": 0, "end_h": 20, "factor": 1}]}, "from 0 to 24 h"),
    ({"pattern": [{"start_h": 0, "end_h": 24, "factor": 0}]}, "cannot all be nought"),
    ({"length_m": 30.0}, "both the length and the width"),
    ({"compartments": 5}, "less than or equal to 4"),
])
def test_inputs_out_of_bounds_are_refused(inputs, message):
    with pytest.raises(ValidationError) as exc:
        ReservoirInput.model_validate(inputs)
    assert message in str(exc.value)


def test_an_esr_takes_the_least_staging_for_the_critical_point():
    r = design_service_reservoir(ReservoirInput.model_validate(ESR))
    d = r["data"]
    assert d["lwl_required"] == 590 + 17 + 8 and d["floor"] == pytest.approx(614.8) and d["staging"] == pytest.approx(26.8)
    assert d["lwl"] == pytest.approx(615.0) and "diameter" in d and "length" not in d
    keys = {k["label"]: k["value"] for k in r["key_results"]}
    assert keys["Staging"] == 26.8 and "Diameter" in keys and r["status"] == "ok"
    high = design_service_reservoir(ReservoirInput.model_validate({**ESR, "ground_m": 640.0}))
    assert high["data"]["staging"] == 0 and "a ground service reservoir would serve" in _flags(high)
    low = design_service_reservoir(ReservoirInput.model_validate({**ESR, "floor_m": 600.0}))
    assert not _checks(low)["residual"]["ok"] and low["status"] == "not_ok"


def test_a_sump_balances_the_treatment_works_against_the_pumps():
    r = design_service_reservoir(ReservoirInput(kind="sump", inflow=[{"start_h": 0, "end_h": 24}], floor_m=557.2, depth_m=3.5))
    d = r["data"]
    assert d["balancing"] == pytest.approx(24803 * 4 / 24) and d["fire_reserve"] == 0 and d["lwl"] == pytest.approx(557.5)
    assert "residual" not in _checks(r) and "A sump holds no fire reserve" in _flags(r)
    assert [s["name"] for s in r["charts"][0]["series"]] == ["Inflow", "Pumping out"]
    assert not any(t.startswith("Fire") for t in _titles(r))


def test_a_sump_whose_inflow_and_pumping_keep_pace_holds_nothing_and_stops():
    r = design_service_reservoir(ReservoirInput(kind="sump"))  # the pumps out run in the very hours the water comes in
    assert r["status"] == "stopped" and "The capacity required is nothing" in r["stop_message"] and r["data"] == {}
    assert design_service_reservoir(ReservoirInput(kind="sump", breakdown_hours=2.0))["status"] == "ok"


def test_a_reservoir_filled_by_gravity_all_day_balances_the_pattern_alone():
    r = design_service_reservoir(ReservoirInput(inflow=[{"start_h": 0, "end_h": 24}]))
    assert r["data"]["balancing"] == pytest.approx(r["data"]["mass_curve_storage"]) and r["data"]["inflow_hours"] == 24
    assert r["data"]["balancing"] < design_service_reservoir(ReservoirInput())["data"]["balancing"]


def test_hours_of_the_days_demand_name_the_mass_curve():
    r = design_service_reservoir(ReservoirInput(method="hours"))
    assert r["data"]["balancing"] == pytest.approx(24803 / 3) and "the mass curve of the hours entered gives 5994 m3" in _flags(r)
    assert not any(t.startswith("At 06:00") for t in _titles(r))


def test_factors_that_do_not_average_one_are_scaled():
    doubled = [{"start_h": p.start_h, "end_h": p.end_h, "factor": 2 * p.factor} for p in ReservoirInput().pattern]
    r = design_service_reservoir(ReservoirInput(pattern=doubled))
    assert r["data"]["pattern_mean"] == pytest.approx(2) and r["data"]["balancing"] == pytest.approx(design_service_reservoir(ReservoirInput())["data"]["balancing"])
    assert "average 2.000; they are scaled" in _flags(r)


def test_a_design_year_too_soon_fails_table_2_1_and_one_stage_is_not_checked():
    soon = design_service_reservoir(ReservoirInput(design_year=2035))
    assert not _checks(soon)["design_period"]["ok"] and soon["data"]["demand_mld"] == pytest.approx(20.018 + (24.803 - 20.018) * 7 / 15)
    one = design_service_reservoir(ReservoirInput(stages=[{"year": 2043, "demand_mld": 24.803, "fire_kld": 1232.14}]))
    assert "design_period" not in _checks(one) and "With one stage" in _flags(one) and one["status"] == "ok"


def test_a_plan_entered_is_checked_and_a_breakdown_reserve_added():
    small = design_service_reservoir(ReservoirInput(length_m=30.0, width_m=20.0))
    assert not _checks(small)["capacity"]["ok"] and small["data"]["provided"] == pytest.approx(5400)
    big = design_service_reservoir(ReservoirInput(shape="circular", diameter_m=31.0))
    assert _checks(big)["capacity"]["ok"] and big["data"]["diameter"] == 31.0
    reserve = design_service_reservoir(ReservoirInput(breakdown_hours=2.0))
    assert reserve["data"]["required"] == pytest.approx(design_service_reservoir(ReservoirInput())["data"]["required"] + 24803 / 12)


def test_a_residual_head_entered_replaces_the_storeys():
    r = design_service_reservoir(ReservoirInput(residual_m=22.0, losses_m=15.0, critical_ground_m=572.0))
    assert r["data"]["lwl_required"] == 609.0 and not _checks(r)["residual"]["ok"]
    assert "Residual head" in _titles(r)


def test_the_import_from_a_water_demand_and_the_source_on_the_sheet():
    assert IMPORT_STAGES == {"element_type": "water_demand", "title": "Water demand",
                             "columns": {"year": "years", "demand_mld": "average_mld", "fire_kld": "fire_kld"}, "note": "demand_source"}
    assert ReservoirInput.model_json_schema()["properties"]["stages"]["import_from"] == IMPORT_STAGES
    r = design_service_reservoir(ReservoirInput(demand_source=" "))
    assert next(i for s in r["sheet"]["sections"] for i in s["items"] if i["title"] == "Source of the demand")["value"] == "Entered"


def test_the_charts_step_through_the_day():
    r = design_service_reservoir(ReservoirInput())
    flows, mass = r["charts"]
    assert flows["x"]["ticks"] == [0, 3, 6, 9, 12, 15, 18, 21, 24] and mass["y"]["unit"] == "m³"
    pumping = flows["series"][0]["points"]
    assert [18.0, 0.0] in pumping and [22.0, 0.0] in pumping and pumping[0] == [0.0, pytest.approx(24803 / 20, abs=1e-3)]
    assert mass["series"][0]["points"][-1] == [24.0, pytest.approx(24803)] == [24.0, mass["series"][1]["points"][-1][1]]


def _periods(rnd):
    """One to three periods of whole or half hours, in order and apart."""
    cuts = sorted(rnd.sample([x / 2 for x in range(1, 48)], rnd.choice([2, 4, 6])))
    return [{"start_h": a, "end_h": b} for a, b in zip(cuts[::2], cuts[1::2], strict=True)]


def test_a_sweep_of_reservoirs_never_fails_and_holds_what_it_must():
    rnd = random.Random(2020)
    for _ in range(250):
        kind = rnd.choice(["gsr", "esr", "sump"])
        cuts = sorted(rnd.sample(range(1, 24), rnd.randint(0, 8)))
        bounds = [0, *cuts, 24]
        pattern = [{"start_h": a, "end_h": b, "factor": round(rnd.uniform(0, 3), 2)} for a, b in zip(bounds, bounds[1:], strict=False)]
        if not any(p["factor"] for p in pattern):
            pattern[0]["factor"] = 1.0
        y0 = rnd.randint(2020, 2035)
        inp = ReservoirInput.model_validate({
            "kind": kind, "stages": [{"year": y0, "demand_mld": rnd.uniform(0.2, 50), "fire_kld": rnd.uniform(0, 2000)},
                                     {"year": y0 + 30, "demand_mld": rnd.uniform(50, 80), "fire_kld": rnd.uniform(0, 2000)}],
            "design_year": y0 + rnd.randint(0, 30), "inflow": _periods(rnd), "pumping": _periods(rnd), "pattern": pattern,
            "method": rnd.choice(["mass_curve", "hours"]), "breakdown_hours": rnd.choice([0, 1, 4]), "shape": rnd.choice(["circular", "rectangular"]),
            "compartments": rnd.randint(1, 4), "depth_m": rnd.uniform(2, 8), "floor_m": rnd.choice([None, 600.0]), "ground_m": rnd.uniform(560, 620),
            "critical_ground_m": rnd.uniform(560, 620), "storeys": rnd.randint(1, 3), "losses_m": rnd.uniform(0, 20),
        })
        r = design_service_reservoir(inp)
        d = r["data"]
        assert r["status"] in ("ok", "not_ok")
        assert d["provided"] >= d["required"] - 1e-6 and d["required"] >= d["balancing"] >= 0
        surplus = [p["surplus"] for p in d["mass_curve"]]
        assert surplus[0] == 0 and abs(surplus[-1]) < 1e-6 * d["day_m3"] and d["mass_curve_storage"] == pytest.approx(max(surplus) - min(surplus))
        if kind == "esr" and inp.floor_m is None:
            assert _checks(r)["residual"]["ok"] and d["staging"] >= 0
