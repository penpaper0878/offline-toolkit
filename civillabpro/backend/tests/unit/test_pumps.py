"""The pump selection (WAT-050): the worked example, the refusals, the arrangements and the cases off the curve, the checks and notes,
the figures it takes from the designs it names, and a sweep. The arithmetic is in the hand check (tests/handcheck/check_pumps.py); the
kernel's tests are in test_pumping.py."""

import random

import pytest
from pydantic import ValidationError

from app.engineering import cpheeo
from app.modules.water.domain import intake, reservoir, transmission
from app.modules.water.domain.pumps import IMPORT_LEVELS, IMPORT_MAIN, IMPORT_STAGES, PumpInput, design_pump_selection

CURVE = [{"flow_lps": q, "head_m": h, "efficiency_pct": e, "npshr_m": r}
         for q, h, e, r in ((0, 76.0, 0.0, 2.0), (100, 71.8, 68.6, 2.8), (175, 63.0, 84.0, 4.3), (250, 49.5, 67.0, 7.6))]


def _checks(r):
    return {c["id"]: c for s in r["sheet"]["sections"] for c in s["items"] if c["kind"] == "check"}


def _flags(r):
    return " ".join(f["message"] for f in r["sheet"]["flags"])


def _steps(r):
    return {i["title"]: i for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "step"}


def test_the_pumps_design_period():
    assert cpheeo.DESIGN_PERIODS["pumps"] == ("Pumping: electric motors and pumps", 15)


def test_the_worked_example():
    r = design_pump_selection(PumpInput())
    assert r["status"] == "ok" and (r["checks_passed"], r["checks_total"]) == (17, 17) and r["max_utilisation"] is None
    keys = {k["label"]: k["value"] for k in r["key_results"]}
    assert keys == {"Design flow": 344.5, "Duty flow": 355.0, "Head of a pump at the duty": 62.6, "Efficiency at the duty": 83.8,
                    "Motor": 200.0, "Least NPSH margin": 4.59, "Energy": 214.0}
    d = r["data"]
    assert d["flow"] == pytest.approx(24.803 * 1000 / 72000) and (d["static_lowest"], d["static_highest"]) == (52.5, 49.0)
    assert [(p["running"], p["level"]) for p in d["points"]] == [(2, "lowest"), (2, "highest"), (1, "lowest"), (1, "highest")]
    assert all(p["on_curve"] and p["flows"] for p in d["points"])
    flows = [p["pump_flow"] for p in d["points"]]
    assert flows == sorted(flows)  # a pump runs further out with fewer pumps on the main, and with the water higher
    worst = max(d["points"], key=lambda p: p["power"])
    assert (worst["running"], worst["level"]) == (1, "highest") and d["greatest_power"] == pytest.approx(worst["power"])
    assert d["energy_kwh_day"] == pytest.approx(d["energy_kwh_ml"] * 24.803)
    assert [c["id"] for c in r["charts"]] == ["head", "efficiency", "npsh"] and r["bbs"] is None and r["drawing"] is None
    head = r["charts"][0]
    assert [s["name"] for s in head["series"]] == ["System, the water at its lowest", "System, the water at its highest", "One pump",
                                                   "2 pumps in parallel", "Operating points", "Design flow"]
    assert head["series"][4]["labels"] == ["2 at lowest", "2 at highest", "1 at lowest", "1 at highest"]
    assert "Pumping: electric motors and pumps" in [i.get("value") for s in r["sheet"]["sections"] for i in s["items"]]
    assert "15 years and the rising main 30" in _flags(r) and "suction lift" not in _flags(r)


@pytest.mark.parametrize(("inputs", "message"), [
    ({"design_year": 2070}, "must lie within the stages"),
    ({"curve": [{**CURVE[0], "flow_lps": 10}, *CURVE[1:]]}, "Start the pump's curve at shut-off"),
    ({"curve": [CURVE[0], CURVE[2], CURVE[1], CURVE[3]]}, "in order of the flow"),
    ({"curve": [{**CURVE[0], "head_m": 70.0}, *CURVE[1:]]}, "droops towards shut-off"),
    ({"curve": [CURVE[0], {**CURVE[1], "efficiency_pct": 0}, *CURVE[2:]]}, "efficiency at every point"),
    ({"c_value": None}, "Hazen-Williams C"),
    ({"formula": "darcy_weisbach", "roughness_mm": None}, "roughness of the main"),
    ({"high_level_m": 557.0}, "cannot be below the lowest"),
    ({"arrangement": "series", "working": 1}, "two or more"),
])
def test_inputs_out_of_bounds_are_refused(inputs, message):
    with pytest.raises(ValidationError, match=message):
        PumpInput(**inputs)


def test_a_suction_lift_is_noted_and_too_high_a_one_fails_npsh_at_the_lowest_water():
    r = design_pump_selection(PumpInput(pump_level_m=562.0, suction_k=2.5))
    c = _checks(r)
    assert r["status"] == "not_ok" and not c["npsh_2_lowest"]["ok"] and not c["npsh_1_lowest"]["ok"]
    assert c["npsh_2_highest"]["ok"] and c["npsh_1_highest"]["ok"] and "suction lift needs priming" in _flags(r)
    assert r["data"]["npsh_margin"] < 1.0


def test_fewer_pumps_than_the_share_of_standby_fail():
    r = design_pump_selection(PumpInput(working=3, standby=1))
    c = _checks(r)["standby"]
    assert not c["ok"] and (c["lhs"], c["rhs"]) == (1, 2)
    assert _checks(design_pump_selection(PumpInput(working=3, standby=2)))["standby"]["ok"]
    assert _checks(design_pump_selection(PumpInput(standby=0, standby_pct=0)))["standby"]["rhs"] == 1  # one at least


def test_pumps_in_series_add_their_heads_and_are_worked_all_together():
    r = design_pump_selection(PumpInput(arrangement="series", delivery_level_m=650.0, suction_mm=600, delivery_mm=500,
                                        curve=[{**p, "flow_lps": p["flow_lps"] * 2} for p in CURVE]))
    d = r["data"]
    assert [(p["running"], p["level"]) for p in d["points"]] == [(2, "lowest"), (2, "highest")]
    assert all(p["flow"] == p["pump_flow"] for p in d["points"]) and d["shut_off_head"] == 152.0
    for p in d["points"]:  # each pump gives half the head the system asks at the station's flow, its pipework's loss once
        assert 2 * p["head"] - p["loss"] == pytest.approx(p["static"] + p["main_loss"], abs=1e-6)
    assert [s["name"] for s in r["charts"][0]["series"]][3] == "2 pumps in series"
    assert "Operating point of the 2 pumps in series" in _steps(r)


def test_pumps_too_weak_deliver_nothing_and_their_energy_is_not_worked():
    r = design_pump_selection(PumpInput(delivery_level_m=640.0))
    c = _checks(r)
    assert r["status"] == "not_ok" and not c["shut_off"]["ok"] and not c["duty"]["ok"] and c["duty"]["lhs"] == 0
    assert not any(k.startswith(("curve_", "npsh_")) for k in c) and all(not p["flows"] for p in r["data"]["points"])
    assert "cannot lift the water to the delivery" in _flags(r) and "The energy is not worked" in _flags(r)
    keys = {k["label"] for k in r["key_results"]}
    assert "Energy" not in keys and "Efficiency at the duty" not in keys and "Least NPSH margin" not in keys
    assert r["data"]["energy_kwh_ml"] is None and r["data"]["greatest_power"] == 0.0


def test_pumps_running_beyond_their_curve_fail_and_their_power_is_not_known():
    r = design_pump_selection(PumpInput(delivery_level_m=585.0))
    c = _checks(r)
    assert all(not c[f"curve_{k}_{lv}"]["ok"] for k in (1, 2) for lv in ("lowest", "highest"))
    assert all(p["efficiency"] is None and p["power"] is None and p["npsh_r"] is None for p in r["data"]["points"])
    assert not any(k.startswith("npsh_") for k in c) and r["data"]["energy_kwh_ml"] is None
    assert _flags(r).count("runs beyond its curve published") == 4 and r["charts"][1]["series"][3]["points"] == []


def test_one_working_pump_has_no_curve_for_more_and_the_rating_entered_is_checked():
    r = design_pump_selection(PumpInput(working=1, motor_kw=160.0, stages=[{"year": 2043, "demand_mld": 12.0}]))
    assert [(p["running"], p["level"]) for p in r["data"]["points"]] == [(1, "lowest"), (1, "highest")]
    assert "One pump" in [s["name"] for s in r["charts"][0]["series"]] and not any("in parallel" in s["name"] for s in r["charts"][0]["series"])
    assert "Design flow of a pump, the working pumps in parallel" not in _steps(r)
    assert _steps(r)["Motor's rating"]["value"] == 160.0 and r["data"]["motor_kw"] == 160.0
    assert "With one stage, the design period is not checked" in _flags(r) and "design_period" not in _checks(r)


def test_a_motor_beyond_the_ratings_commonly_made_is_the_largest_and_fails():
    big = [{**p, "flow_lps": p["flow_lps"] * 8} for p in CURVE]
    r = design_pump_selection(PumpInput(curve=big, stages=[{"year": 2043, "demand_mld": 200.0}], bore_mm=1800, suction_mm=1400,
                                        delivery_mm=1200))
    assert r["data"]["greatest_power"] * 1.1 > 1000 and r["data"]["motor_kw"] == 1000.0
    assert not _checks(r)["motor"]["ok"] and "Motor's rating, the largest commonly made" in _steps(r)


def test_darcy_weisbach_and_the_site_entered():
    r = design_pump_selection(PumpInput(formula="darcy_weisbach", c_value=None, roughness_mm=0.25, elevation_m=1500.0, temperature_c=45.0))
    steps = _steps(r)
    assert "Friction factor of the main, by Colebrook-White" in steps and "Friction slope of the main, by Darcy-Weisbach" in steps
    assert steps["Elevation of the site"]["ref"] == "Input" and steps["Elevation of the site"]["value"] == 1500.0
    hw = design_pump_selection(PumpInput())
    assert r["data"]["atmosphere"] < hw["data"]["atmosphere"] and r["data"]["vapour"] > hw["data"]["vapour"]


def test_the_figures_it_takes_and_where_from():
    schema = PumpInput.model_json_schema()["properties"]
    assert schema["stages"]["import_from"] == IMPORT_STAGES and schema["main_source"]["import_from"] == IMPORT_MAIN
    assert schema["levels_source"]["import_from"] == IMPORT_LEVELS and [h["element_type"] for h in IMPORT_LEVELS] == ["service_reservoir", "intake_well"]
    # every field a hint fills is an input of the pumps', and every figure it names is in its source's data, of a kind the field takes
    sources = {"transmission_main": transmission.design_transmission_main(transmission.MainInput())["data"],
               "service_reservoir": reservoir.design_service_reservoir(reservoir.ReservoirInput(
                   kind="sump", inflow=[{"start_h": 0, "end_h": 24}], floor_m=557.2, depth_m=3.5))["data"],
               "intake_well": intake.design_intake_well(intake.IntakeInput())["data"]}
    for hint in [IMPORT_MAIN, *IMPORT_LEVELS]:
        data = sources[hint["element_type"]]
        taken = {field: data[key] for field, key in hint["fields"].items()}
        assert set(hint["fields"]) <= set(PumpInput.model_fields)
        PumpInput(**taken)  # what a saved design gives is a valid input
    sump = sources["service_reservoir"]
    assert (sump["lwl"], sump["fsl"]) == (557.5, 561.0)  # the worked example's sump gives the worked example's levels
    main = sources["transmission_main"]
    assert (main["bore_mm"], main["formula"], main["delivery_level"], main["minor_pct"]) == (600.0, "hazen_williams", 610.0, 10.0)
    r = design_pump_selection(PumpInput(main_source="", levels_source=""))
    assert _steps(r)["Source of the main"]["value"] == "Entered" and _steps(r)["Source of the levels"]["value"] == "Entered"


def test_raw_water_pumps_lift_the_water_used_in_treatment_too():
    r = design_pump_selection(PumpInput(treatment_pct=5.0))
    assert r["data"]["flow"] == pytest.approx(24.803 * 1.05 * 1000 / 72000)
    assert "Water used in treatment, a share of the demand" in _steps(r)
    assert "Water used in treatment, a share of the demand" not in _steps(design_pump_selection(PumpInput()))


def test_a_sweep_of_stations_never_fails_and_holds_what_it_must():
    rnd = random.Random(2050)
    for _ in range(150):
        h0 = rnd.uniform(30, 120)
        q_b = rnd.uniform(20, 400)
        pts = [(0.0, h0, 0.0, rnd.uniform(1, 3))]
        for x in (0.4, 0.7, 1.0, 1.2, 1.45):
            pts.append((q_b * x, h0 * (1 - 0.18 * x * x), 84 * (2 * x - x * x) + 5, pts[-1][3] + rnd.uniform(0.3, 1.5)))
        parallel = rnd.random() < 0.75
        inp = PumpInput(
            stages=[{"year": 2028, "demand_mld": rnd.uniform(2, 40)}, {"year": 2043, "demand_mld": rnd.uniform(40, 60)}],
            curve=[{"flow_lps": q, "head_m": h, "efficiency_pct": e, "npshr_m": r} for q, h, e, r in pts],
            arrangement="parallel" if parallel else "series", working=rnd.randint(1 if parallel else 2, 4), standby=rnd.randint(0, 2),
            delivery_level_m=557.5 + rnd.uniform(-5, 150), bore_mm=rnd.choice([300, 450, 600, 900]), main_length_m=rnd.uniform(100, 9000),
            formula=rnd.choice(["hazen_williams", "darcy_weisbach"]), pump_level_m=557.5 + rnd.uniform(-3, 5),
            temperature_c=rnd.uniform(10, 40), hours=rnd.uniform(8, 24),
        )
        r = design_pump_selection(inp)
        assert r["status"] in ("ok", "not_ok")
        assert r["status"] == "ok" if r["checks_passed"] == r["checks_total"] else r["status"] == "not_ok"
        for p in r["data"]["points"]:
            if p["flows"]:
                heads = 1 if parallel else inp.working
                share = p["running"] if parallel else 1
                assert p["flow"] == pytest.approx(share * p["pump_flow"])
                assert heads * p["head"] - p["loss"] == pytest.approx(p["static"] + p["main_loss"], abs=1e-6)
                assert (p["efficiency"] is None) == (not p["on_curve"])
