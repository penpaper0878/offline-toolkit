"""The intake well (WAT-021): the worked example, the refusals, the branches, checks and notes, and a sweep. The arithmetic is in the
hand check (tests/handcheck/check_intake.py)."""

import math
import random

import pytest
from pydantic import ValidationError

from app.engineering import cpheeo
from app.modules.water.domain.intake import IMPORT_STAGES, IntakeInput, design_intake_well


def _checks(r):
    return {c["id"]: c for s in r["sheet"]["sections"] for c in s["items"] if c["kind"] == "check"}


def _flags(r):
    return " ".join(f["message"] for f in r["sheet"]["flags"])


def _titles(r):
    return [i["title"] for s in r["sheet"]["sections"] for i in s["items"]]


def test_the_pump_houses_design_period():
    assert cpheeo.DESIGN_PERIODS["pump_house"] == ("Pumping: pump house (civil works)", 30)


def test_the_worked_example():
    r = design_intake_well(IntakeInput())
    assert r["status"] == "ok" and (r["checks_passed"], r["checks_total"]) == (8, 8) and r["max_utilisation"] is None
    keys = {k["label"]: k["value"] for k in r["key_results"]}
    assert keys == {"Design flow": 443.7, "Width of a port": 1.1, "Entrance velocity": 0.141, "Inside diameter": 7.6,
                    "Floor of the well": 548.5, "Deck": 560.5}
    d = r["data"]
    assert d["flow"] == pytest.approx(30.423 * 1.05 * 1000 / 72000) and d["sills"] == [550.0, 553.75, 557.5]
    assert d["open_share"] == pytest.approx(25 / 35) and d["detention"] == pytest.approx(math.pi * 7.6**2 / 4 * 3 / (60 * d["flow"]))
    assert [c["id"] for c in r["charts"]] == ["velocity"] and r["bbs"] is None and r["drawing"] is None
    assert "Pumping: pump house (civil works): the intake well" in [i.get("value") for s in r["sheet"]["sections"] for i in s["items"]]


@pytest.mark.parametrize(("inputs", "message"), [
    ({"stages": []}, "at least 1"),
    ({"stages": [{"year": 2058, "demand_mld": 5}, {"year": 2028, "demand_mld": 4}], "design_year": 2040}, "in order of the years"),
    ({"design_year": 2070}, "must lie within the stages, 2028 to 2058"),
    ({"lwl_m": 546.0}, "rise from the bed to the lowest water level"),
    ({"hfl_m": 551.0}, "to the highest flood level"),
    ({"tiers": 7}, "less than or equal to 6"),
    ({"submergence_m": 0.1}, "greater than or equal to 0.3"),
    ({"port_width_m": 0.1}, "greater than or equal to 0.2"),
])
def test_inputs_out_of_bounds_are_refused(inputs, message):
    with pytest.raises(ValidationError) as exc:
        IntakeInput.model_validate(inputs)
    assert message in str(exc.value)


def test_a_shallow_river_and_tiers_too_close_are_not_ok():
    shallow = design_intake_well(IntakeInput(bed_m=549.5))
    assert not _checks(shallow)["port_bed"]["ok"] and shallow["status"] == "not_ok"
    close = design_intake_well(IntakeInput(hfl_m=553.0))
    assert not _checks(close)["tiers_apart"]["ok"] and close["data"]["spacing"] == pytest.approx(0.75)


def test_one_tier_has_no_spacing_and_says_so():
    r = design_intake_well(IntakeInput(tiers=1))
    assert "tiers_apart" not in _checks(r) and r["data"]["spacing"] is None and r["status"] == "ok"
    assert "One tier of ports draws from near the bed" in _flags(r)
    assert r["charts"][0]["series"][0]["points"] == [[551.5, 0.1412], [559.0, 0.1412]]


def test_entered_sizes_are_checked():
    narrow = design_intake_well(IntakeInput(port_width_m=0.8))
    assert not _checks(narrow)["velocity"]["ok"] and _checks(narrow)["velocity"]["util"] > 1
    small = design_intake_well(IntakeInput(diameter_m=5.0))
    assert {k for k, c in _checks(small).items() if not c["ok"]} == {"detention", "pumps"}
    assert "Inside diameter adopted, the greatest, to 0.1 m above" not in _titles(small)


def test_blocked_screens_widen_the_ports():
    r = design_intake_well(IntakeInput(blocked_pct=30.0))
    assert r["data"]["open_share"] == pytest.approx(25 / 35 * 0.7) and r["data"]["port_width"] == 1.5
    assert "Open share, a part blocked by debris" in _titles(r)
    assert "Open share, a part blocked by debris" not in _titles(design_intake_well(IntakeInput()))


def test_the_greatest_need_sets_the_diameter():
    pumps = design_intake_well(IntakeInput(pumps=5, pump_room_m=2.5))
    assert pumps["data"]["diameter"] == 12.5
    ports = design_intake_well(IntakeInput(ports=12, pier_m=1.5, detention_min=1.0))
    assert ports["data"]["diameter"] == pytest.approx(math.ceil(ports["data"]["diameter_ports"] * 10) / 10)


def test_a_design_year_too_soon_fails_table_2_1_and_one_stage_is_not_checked():
    soon = design_intake_well(IntakeInput(design_year=2043))
    assert not _checks(soon)["design_period"]["ok"] and soon["data"]["demand_mld"] == pytest.approx(24.803)
    one = design_intake_well(IntakeInput(stages=[{"year": 2058, "demand_mld": 30.423}]))
    assert "design_period" not in _checks(one) and "With one stage" in _flags(one) and one["status"] == "ok"


def test_a_floor_too_shallow_for_the_lowest_ports():
    r = design_intake_well(IntakeInput(suction_m=1.2))
    assert not _checks(r)["floor"]["ok"] and r["data"]["floor"] == pytest.approx(550.3)


def test_the_import_from_a_water_demand_and_the_source_on_the_sheet():
    assert IMPORT_STAGES == {"element_type": "water_demand", "title": "Water demand", "columns": {"year": "years", "demand_mld": "average_mld"},
                             "note": "demand_source"}
    assert IntakeInput.model_json_schema()["properties"]["stages"]["import_from"] == IMPORT_STAGES
    r = design_intake_well(IntakeInput(demand_source=""))
    assert next(i for s in r["sheet"]["sections"] for i in s["items"] if i["title"] == "Source of the demand")["value"] == "Entered"


def test_the_rivers_levels_are_offered_to_the_pump_selection():
    d = design_intake_well(IntakeInput(lwl_m=550.0, hfl_m=560.0))["data"]
    assert (d["lwl"], d["hfl"]) == (550.0, 560.0)


def test_the_chart_steps_down_as_tiers_start_to_draw():
    chart = design_intake_well(IntakeInput())["charts"][0]
    through, limit = chart["series"]
    assert through["points"] == [[551.5, 0.1412], [555.25, 0.1412], [555.25, 0.0706], [559.0, 0.0706], [559.0, 0.0471]]
    assert limit["dashed"] and limit["points"] == [[551.5, 0.15], [559.0, 0.15]] and chart["y"]["from_zero"]
    assert chart["x"]["ticks"] == [551, 552, 553, 554, 555, 556, 557, 558, 559]


def test_a_sweep_of_intakes_never_fails_and_holds_what_it_must():
    rnd = random.Random(2021)
    for _ in range(300):
        bed = rnd.uniform(100, 700)
        lwl = bed + rnd.uniform(1.5, 15)
        y0 = rnd.randint(2020, 2035)
        inp = IntakeInput.model_validate({
            "stages": [{"year": y0, "demand_mld": rnd.uniform(0.5, 100)}, {"year": y0 + 30, "demand_mld": rnd.uniform(100, 300)}],
            "design_year": y0 + rnd.randint(0, 30), "max_day_factor": rnd.choice([1.0, 1.2]), "treatment_pct": rnd.uniform(0, 10),
            "hours": rnd.choice([8, 16, 20, 24]), "bed_m": bed, "lwl_m": lwl, "hfl_m": lwl + rnd.uniform(0.5, 25), "tiers": rnd.randint(1, 6),
            "ports": rnd.randint(1, 12), "port_height_m": rnd.uniform(0.3, 3), "submergence_m": rnd.uniform(0.3, 2),
            "bed_clear_m": rnd.uniform(0, 2), "v_max": rnd.uniform(0.05, 0.6), "bar_mm": rnd.uniform(3, 30), "gap_mm": rnd.uniform(5, 100),
            "blocked_pct": rnd.choice([0, 25, 50]), "pier_m": rnd.uniform(0.3, 2), "detention_min": rnd.uniform(1, 20),
            "suction_m": rnd.uniform(1, 10), "pumps": rnd.randint(1, 8), "pump_room_m": rnd.uniform(0.5, 4),
        })
        r = design_intake_well(inp)
        d = r["data"]
        checks = _checks(r)
        assert r["status"] in ("ok", "not_ok")
        assert checks["velocity"]["ok"] and checks["detention"]["ok"] and checks["pumps"]["ok"] and checks["ports_fit"]["ok"]
        assert d["sills"][0] == pytest.approx(inp.lwl_m - inp.submergence_m - inp.port_height_m)
        assert d["sills"][-1] == pytest.approx(inp.hfl_m - inp.submergence_m - inp.port_height_m if inp.tiers > 1 else d["sills"][0])
        pts = r["charts"][0]["series"][0]["points"]
        assert pts[0][0] == round(inp.lwl_m, 3) and pts[-1][0] == round(inp.hfl_m, 3)
        assert all(b[1] <= a[1] + 1e-12 for a, b in zip(pts, pts[1:], strict=False))  # the velocity never rises with the river
