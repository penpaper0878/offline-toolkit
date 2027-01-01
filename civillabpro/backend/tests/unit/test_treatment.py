"""The water treatment plant (WAT-060): the kernel's physics, the worked example, the refusals, the branches, checks, notes and chart,
and a sweep. The arithmetic is in the hand check (tests/handcheck/check_treatment.py)."""

import math
import random

import pytest
from pydantic import ValidationError

from app.engineering import cpheeo, hydraulics, unit_processes
from app.modules.water.domain.treatment import IMPORT_STAGES, TreatmentInput, design_treatment_plant

BOUND_BY_FLOW = {"aerator_area", "mixer_detention_low", "floc_detention_low", "floc_gt_low", "surface_loading", "clarifier_detention",
                 "weir_loading", "filtration_rate", "chlorinators"}


def _checks(r):
    return {c["id"]: c for s in r["sheet"]["sections"] for c in s["items"] if c["kind"] == "check"}


def _flags(r):
    return " ".join(f["message"] for f in r["sheet"]["flags"])


def _steps(r, section):
    return {i["title"]: i for s in r["sheet"]["sections"] if s["title"] == section for i in s["items"]}


def test_the_treatment_units_design_period():
    assert cpheeo.DESIGN_PERIODS["treatment"] == ("Water treatment units", 15)


def test_the_kernels_physics():
    assert hydraulics.dynamic_viscosity(20.0) == pytest.approx(1.00175e-3, rel=1e-5)
    assert hydraulics.dynamic_viscosity(10.0) > hydraulics.dynamic_viscosity(20.0) > hydraulics.dynamic_viscosity(40.0)
    mu = 1.0e-3
    p = unit_processes.power_for_gradient(300.0, mu, 10.0)
    assert p == pytest.approx(900.0) and math.sqrt(p / (mu * 10.0)) == pytest.approx(300.0)
    a = unit_processes.paddle_area(294.45, 1.8, 1000.0, 0.375)
    assert 1.8 * a * 1000.0 * 0.375**3 / 2 == pytest.approx(294.45)  # the drag's power at the relative velocity
    h = unit_processes.trough_depth(0.0817, 0.35)
    assert 1.38 * 0.35 * h**1.5 == pytest.approx(0.0817)
    assert unit_processes.filters_for_flow(25.0) == pytest.approx(6.1)
    assert unit_processes.next_bore(0.0657) == 0.08 and unit_processes.next_bore(0.065) == 0.065 and unit_processes.next_bore(3.1) is None
    assert list(unit_processes.BORES_MM) == sorted(unit_processes.BORES_MM)


def test_the_worked_example():
    r = design_treatment_plant(TreatmentInput())
    assert r["status"] == "ok" and (r["checks_passed"], r["checks_total"]) == (38, 38) and r["max_utilisation"] is None
    keys = {k["label"]: k["value"] for k in r["key_results"]}
    assert keys == {"Design flow": 361.7, "Cascade aerator": 7.1, "Flash mixer": "1 of 2.3 x 2.3 x 3.1 m", "Clariflocculators": "2 of 28.3 m",
                    "Filters": "8 of 7.0 x 5.6 m", "Chlorine": 39.1, "Capacity": 24.89}
    d = r["data"]
    assert d["flow"] == pytest.approx(24.803 * 1.05 * 1000 / 72000)
    assert (d["mixer"]["motor"], d["flocculator"]["motor"]) == (2.2, 0.55)
    assert d["underdrain"] == {"laterals": 70, "holes": 13, "share": pytest.approx(13 * 70 * math.pi * 0.012**2 / 4 / 39.2 * 100), "lateral": 0.065,
                               "manifold": 0.7}
    assert d["backwash"]["troughs"] == 4 and d["backwash"]["trough_depth"] == 0.45 and d["chlorine"]["containers"] == 2
    assert d["capacity"]["governing"] == "rate of filtration" and d["capacity"]["extension"] == pytest.approx(30.423 - d["capacity"]["demand"])
    assert [c["id"] for c in r["charts"]] == ["capacity"] and r["bbs"] is None and r["drawing"] is None and r["quantities"] is None
    assert [s["title"] for s in r["sheet"]["sections"]] == ["Flow", "Aeration", "Coagulant", "Flash mixing", "Flocculation", "Clarification",
                                                           "Filtration", "Underdrains", "Backwash", "Disinfection", "Capacity"]
    assert "Water treatment units" in [i.get("value") for s in r["sheet"]["sections"] for i in s["items"]]


@pytest.mark.parametrize(("inputs", "message"), [
    ({"stages": [{"year": 2043, "demand_mld": 24.8}, {"year": 2028, "demand_mld": 20.0}]}, "in order of the years"),
    ({"design_year": 2020}, "must lie within the stages"),
    ({"alum_max_mgl": 10.0}, "greatest alum dose"),
    ({"cl_max_mgl": 1.2}, "greatest chlorine dose"),
    ({"temperature_c": 45.0}, "less than or equal to 40"),
    ({"mixers": 0}, "greater than or equal to 1"),
    ({"perforation_mm": 30.0}, "less than or equal to 20"),
    ({"aerator_diameter_m": 0.5}, "greater than or equal to 1"),
])
def test_inputs_out_of_bounds_are_refused(inputs, message):
    with pytest.raises(ValidationError, match=message):
        TreatmentInput(**inputs)


def test_without_an_aerator_its_section_key_and_bound_are_left_out():
    r = design_treatment_plant(TreatmentInput(aerator=False))
    assert r["status"] == "ok" and r["data"]["aerator"] is None and "Aeration" not in [s["title"] for s in r["sheet"]["sections"]]
    assert "Cascade aerator" not in {k["label"] for k in r["key_results"]}
    assert not any("aerator" in t for t in _steps(r, "Capacity")) and r["checks_total"] == 35


def test_the_aerators_fields_show_only_with_it_and_the_demand_is_taken_from_a_water_demand():
    props = TreatmentInput.model_json_schema()["properties"]
    assert all(props[k]["show_if"] == {"aerator": True} for k in ("aerator_area", "aerator_steps", "aerator_rise_m", "aerator_diameter_m"))
    assert props["aerator_diameter_m"]["blank"] == "sized" and props["filters"]["blank"] == "sized" and props["troughs"]["blank"] == "sized"
    assert IMPORT_STAGES == {"element_type": "water_demand", "title": "Water demand", "columns": {"year": "years", "demand_mld": "average_mld"},
                             "note": "demand_source"}
    assert props["stages"]["import_from"] == IMPORT_STAGES
    r = design_treatment_plant(TreatmentInput(demand_source=""))
    assert _steps(r, "Flow")["Source of the demand"]["value"] == "Entered"


def test_entered_sizes_are_checked_and_the_capacity_falls_below_the_demand():
    r = design_treatment_plant(TreatmentInput(aerator_diameter_m=5.0, floc_diameter_m=8.0, clar_diameter_m=24.0, filters=2, troughs=3))
    failed = {k for k, c in _checks(r).items() if not c["ok"]}
    assert r["status"] == "not_ok" and {"aerator_area", "surface_loading", "clarifier_detention", "filter_area", "trough_spacing"} <= failed
    cap = r["data"]["capacity"]
    assert cap["factor"] < 1 and cap["governing"] == "aerator's area" and cap["demand"] == pytest.approx(cap["factor"] * 24.803)
    assert cap["year"] < 2043 and cap["extension"] == pytest.approx(30.423 - cap["demand"])
    assert _steps(r, "Aeration")["Diameter of the lowest step"]["ref"] == "Input"


def test_a_clariflocculator_within_its_flocculator_is_stopped():
    r = design_treatment_plant(TreatmentInput(clar_diameter_m=11.0))
    assert r["status"] == "stopped" and "leaves no room for the clarifier" in r["stop_message"] and r["charts"] == []
    assert r["sheet"]["flags"][-1]["level"] == "error" and r["key_results"] == [] and r["checks_total"] == 0


def test_the_capacity_beyond_the_stages_before_them_and_with_one_stage():
    r = design_treatment_plant(TreatmentInput(design_year=2058))
    cap = r["data"]["capacity"]
    assert cap["year"] is None and cap["extension"] is None and "does not reach it by 2058" in r["charts"][0]["note"]
    assert _steps(r, "Capacity")["Year the demand reaches it, straight between the stages"]["value"] == "not by 2058"
    r = design_treatment_plant(TreatmentInput(chlorinator_kgh=2.0))
    cap = r["data"]["capacity"]
    assert cap["governing"] == "chlorinators' capacity" and cap["demand"] < 20.018 and cap["year"] == 2028.0
    r = design_treatment_plant(TreatmentInput(stages=[{"year": 2043, "demand_mld": 24.803}], design_year=2043))
    assert r["charts"] == [] and "With one stage" in _flags(r) and "design_period" not in _checks(r)
    assert r["data"]["capacity"]["year"] is None and r["data"]["capacity"]["extension"] is None


def test_a_plant_beyond_the_largest_pipes_and_motors_is_made_to_order():
    r = design_treatment_plant(TreatmentInput(stages=[{"year": 2028, "demand_mld": 1500.0}, {"year": 2043, "demand_mld": 2000.0}], hours=1.0,
                                              mixer_g=2000.0, mixer_detention_s=180.0, filters=1, filter_area_max=200.0, perforation_pct=1.0,
                                              lateral_spacing_m=0.1, chlorinator_kgh=200.0, chlorinators=6))
    flags = _flags(r)
    assert "larger than the largest listed, 3000 mm" in flags and "larger than the largest standard rating, 1000 kW" in flags
    assert r["data"]["mixer"]["motor"] is None and r["data"]["underdrain"]["manifold"] > 3.0
    assert _steps(r, "Flash mixing")["Motor of each mixer, the least standard rating covering it"]["value"] == "made to order"


def test_a_sweep_of_plants_never_fails_and_holds_what_it_must():
    rnd = random.Random(2060)
    for _ in range(300):
        y0 = rnd.randint(2020, 2035)
        inp = TreatmentInput.model_validate({
            "stages": [{"year": y0, "demand_mld": rnd.uniform(0.5, 80)}, {"year": y0 + 30, "demand_mld": rnd.uniform(80, 300)}],
            "design_year": y0 + rnd.randint(0, 30), "max_day_factor": rnd.choice([1.0, 1.2]), "treatment_pct": rnd.uniform(0, 10),
            "hours": rnd.choice([16, 20, 23, 24]), "temperature_c": rnd.uniform(10, 40), "aerator": rnd.random() < 0.7,
            "aerator_area": rnd.uniform(0.015, 0.045), "aerator_steps": rnd.randint(2, 8), "aerator_rise_m": rnd.uniform(0.1, 0.6),
            "alum_avg_mgl": 20.0, "alum_max_mgl": rnd.uniform(20, 120), "mixers": rnd.randint(1, 4), "mixer_detention_s": rnd.uniform(10, 120),
            "mixer_g": rnd.uniform(150, 1000), "mixer_depth_ratio": rnd.uniform(0.5, 3), "clariflocculators": rnd.randint(1, 8),
            "floc_detention_min": rnd.uniform(5, 60), "floc_depth_m": rnd.uniform(2, 5), "floc_g": rnd.uniform(5, 100),
            "paddle_velocity": rnd.uniform(0.1, 1.0), "sor_max": rnd.uniform(15, 60), "clar_detention_h": rnd.uniform(1, 4),
            "clar_depth_m": rnd.uniform(2.5, 5), "weir_max": rnd.uniform(100, 500), "filter_rate": rnd.uniform(60, 300),
            "filter_area_max": rnd.uniform(20, 150), "filter_ratio": rnd.uniform(1, 3), "perforation_mm": rnd.uniform(6, 14),
            "perforation_pct": rnd.uniform(0.15, 0.6), "lateral_spacing_m": rnd.uniform(0.1, 0.3), "wash_rate": rnd.uniform(0.3, 0.9),
            "wash_min": rnd.uniform(4, 12), "filter_run_h": rnd.uniform(12, 72), "chlorinator_kgh": rnd.uniform(1, 50),
        })
        r = design_treatment_plant(inp)
        d = r["data"]
        checks = _checks(r)
        assert r["status"] in ("ok", "not_ok")
        sized = ["surface_loading", "clarifier_detention", "weir_loading", "filter_area", "filtration_rate", "trough_spacing", "manifold_area",
                 "lateral_area"] + (["aerator_area"] if inp.aerator else [])
        assert all(checks[k]["ok"] for k in sized), [k for k in sized if not checks[k]["ok"]]
        n = d["filters"]["number"]
        assert n >= 2 and n % 2 == 0 and d["filters"]["area"] <= inp.filter_area_max + 1e-9
        bound = {k for k in BOUND_BY_FLOW if k in checks}
        cap = d["capacity"]
        assert (cap["factor"] >= 1 - 1e-9) == all(checks[k]["ok"] for k in bound)
        assert cap["demand"] == pytest.approx(cap["factor"] * d["demand_mld"])
        line = r["charts"][0]["series"][1]["points"]
        assert line[0][1] == line[1][1] == round(cap["demand"], 3)
