"""The transmission main (WAT-010): the hydraulics kernel, the engine's branches, checks, notes and stop, and a sweep. The arithmetic is
in the hand check (tests/handcheck/check_transmission.py)."""

import math
import random

import pytest
from pydantic import ValidationError

from app.engineering import cpheeo, hydraulics
from app.modules.water.domain.transmission import IMPORT_FLOWS, MainInput, design_transmission_main


def _checks(r):
    return {c["id"]: c for s in r["sheet"]["sections"] for c in s["items"] if c["kind"] == "check"}


def _flags(r):
    return " ".join(f["message"] for f in r["sheet"]["flags"])


GRAVITY = {"kind": "gravity", "flows": [{"year": 2030, "demand_mld": 6.0}, {"year": 2060, "demand_mld": 9.0}], "low_level_m": 655.0,
           "delivery_level_m": 612.0, "profile": [{"chainage_m": c, "ground_m": z} for c, z in ((0, 650), (3000, 628), (6000, 607))],
           "pipes": [{"nominal_mm": d, "wall_mm": 7.5, "rate": 1000.0 * d / 40} for d in (250, 300, 350, 400)], "protection": "none", "closure_s": 120}


def test_the_kernel():
    v, d = 1.5, 0.6
    s = hydraulics.hazen_williams_slope(v, d, 140)
    assert v == pytest.approx(0.849 * 140 * (d / 4) ** 0.63 * s ** 0.54)
    f = hydraulics.colebrook(1e6, 1e-4)
    assert 1 / math.sqrt(f) == pytest.approx(-2 * math.log10(1e-4 / 3.7 + 2.51 / (1e6 * math.sqrt(f))), abs=1e-9)
    assert hydraulics.colebrook(1000, 1e-3) == pytest.approx(0.064)
    assert hydraulics.wave_speed(600, 1e9, 2e11) == pytest.approx(1425, abs=1e-3)  # a rigid pipe
    assert hydraulics.surge_head(1000, 1.0, 1000, 0)[1] == "joukowsky" and hydraulics.surge_head(1000, 1.0, 1000, 2.0)[1] == "joukowsky"
    dh, how = hydraulics.surge_head(1000, 1.0, 1000, 20)
    assert how == "michaud" and dh == pytest.approx(2 * 1000 * 1.0 / (9.81 * 20))
    assert hydraulics.atmospheric_head(0) == pytest.approx(10.33) and hydraulics.atmospheric_head(1000) == pytest.approx(9.16, abs=0.01)
    assert hydraulics.lea_diameter(0.25) == pytest.approx((0.485, 0.61))
    assert cpheeo.PIPES["di_cml"][1] == 140 and cpheeo.V_MIN < cpheeo.V_MAX


def test_the_worked_example():
    r = design_transmission_main(MainInput())
    assert r["status"] == "ok" and (r["checks_passed"], r["checks_total"]) == (6, 6) and r["max_utilisation"] is None
    keys = {k["label"]: k["value"] for k in r["key_results"]}
    assert keys == {"Diameter adopted": 600, "Design flow, 2058": 422.5, "Velocity": 1.49, "Pump head": 65.27, "Pump power": 375.8,
                    "Present worth": 2427.38, "Surge": 15.0}
    totals = {c["nominal"]: c["total"] for c in r["data"]["candidates"]}
    assert min(totals, key=totals.get) == 600 and r["data"]["surge"] == pytest.approx(164.665, abs=1e-3)
    assert [c["id"] for c in r["charts"]] == ["gradient", "cost"] and r["bbs"] is None and r["drawing"] is None


@pytest.mark.parametrize(("inputs", "message"), [
    ({"flows": []}, "at least 1"),
    ({"flows": [{"year": 2040, "demand_mld": 5}, {"year": 2030, "demand_mld": 6}]}, "in order of the years"),
    ({"profile": [{"chainage_m": 0, "ground_m": 1}]}, "at least 2"),
    ({"profile": [{"chainage_m": 0, "ground_m": 1}, {"chainage_m": 0, "ground_m": 2}]}, "in order of chainage"),
    ({"pipes": [{"nominal_mm": 600, "wall_mm": 9}, {"nominal_mm": 500, "wall_mm": 9}]}, "smallest first"),
    ({"diameter_mm": 650}, "one of those offered: 500, 600, 700, 800 mm"),
    ({"v_min": 3.0, "v_max": 2.0}, "least velocity must be less"),
    ({"surge_rating_m": 80}, "cannot be less than its working pressure"),
    ({"flows": [{"year": 2040, "demand_mld": 0}]}, "greater than 0"),
])
def test_inputs_out_of_bounds_are_refused(inputs, message):
    with pytest.raises(ValidationError) as exc:
        MainInput.model_validate(inputs)
    assert message in str(exc.value)


def test_a_gravity_main_takes_the_least_diameter_the_head_covers():
    r = design_transmission_main(MainInput.model_validate(GRAVITY))
    passing = [c["nominal"] for c in r["data"]["candidates"] if c["ok"]]
    assert r["data"]["adopted"] == passing[0] and "head_available" in _checks(r)
    assert [c["id"] for c in r["charts"]] == ["gradient"] and r["data"]["surge_kind"] == "michaud"
    keys = {k["label"] for k in r["key_results"]}
    assert {"Losses", "Head available"} <= keys and "Present worth" not in keys and "illustrative" not in _flags(r)
    spare = next(i for s in r["sheet"]["sections"] for i in s["items"] if i["title"].startswith("Head to spare"))
    adopted = next(c for c in r["data"]["candidates"] if c["nominal"] == passing[0])
    assert spare["value"] == pytest.approx(43.0 - adopted["h"], abs=1e-3)


def test_a_gravity_main_from_a_source_below_the_delivery_stops():
    r = design_transmission_main(MainInput.model_validate({**GRAVITY, "low_level_m": 610.0}))
    assert r["status"] == "stopped" and "a gravity main cannot carry the flow" in r["stop_message"] and r["charts"] == []


def test_no_surge_protection_fails_the_surge_checks_and_says_nothing_of_protection():
    r = design_transmission_main(MainInput(protection="none"))
    c = _checks(r)
    assert not c["surge_pressure"]["ok"] and not c["vapour"]["ok"] and r["status"] == "not_ok"
    assert r["data"]["surge_used"] == r["data"]["surge"] and "Unprotected" not in _flags(r)
    held = design_transmission_main(MainInput(surge_limit_m=500))
    assert held["data"]["surge_used"] == held["data"]["surge"] and "is within the 500 m entered" in _flags(held)


def test_a_diameter_entered_is_used_and_the_others_named():
    r = design_transmission_main(MainInput(diameter_mm=800))
    assert r["data"]["adopted"] == 800 and not _checks(r)["v_min"]["ok"] and "DN 800 was entered" in _flags(r)
    assert "DN 500, DN 600, DN 700 meet the velocity limits" in _flags(r)


def test_darcy_weisbach_and_a_c_entered():
    dw = design_transmission_main(MainInput(formula="darcy_weisbach"))
    cand = dw["data"]["candidates"][1]
    assert cand["re"] == pytest.approx(cand["v"] * cand["d"] / 1e-6) and 0.008 < cand["f"] < 0.02 and dw["data"]["c"] is None
    titles = [i["title"] for s in dw["sheet"]["sections"] for i in s["items"]]
    assert any("Colebrook-White" in t for t in titles) and not any("Hazen-Williams" in t for t in titles)
    rough = design_transmission_main(MainInput(c_value=100))
    assert rough["data"]["c"] == 100 and rough["data"]["candidates"][1]["h"] > design_transmission_main(MainInput())["data"]["candidates"][1]["h"]


def test_a_longer_closure_lowers_the_surge_by_michaud():
    quick = design_transmission_main(MainInput(protection="none"))
    slow = design_transmission_main(MainInput(protection="none", closure_s=120))
    assert slow["data"]["surge_kind"] == "michaud" and slow["data"]["surge"] < quick["data"]["surge"]
    assert slow["data"]["surge"] == pytest.approx(2 * 4200 * slow["data"]["candidates"][1]["v"] / (9.81 * 120))


def test_one_diameter_has_no_cost_chart_and_one_stage_no_least_flow():
    r = design_transmission_main(MainInput(pipes=[{"nominal_mm": 600, "wall_mm": 9.9, "rate": 16500}], flows=[{"year": 2058, "demand_mld": 30.423}]))
    assert [c["id"] for c in r["charts"]] == ["gradient"] and r["data"]["least_flow"] == r["data"]["flow"]
    assert not any(i["title"].startswith("Least flow") for s in r["sheet"]["sections"] for i in s["items"])


def test_the_import_from_a_water_demand_and_the_source_on_the_sheet():
    assert IMPORT_FLOWS == {"element_type": "water_demand", "title": "Water demand", "columns": {"year": "years", "demand_mld": "average_mld"},
                            "note": "flow_source"}
    schema = MainInput.model_json_schema()
    assert schema["properties"]["flows"]["import_from"] == IMPORT_FLOWS
    r = design_transmission_main(MainInput(flow_source=""))
    assert next(i for s in r["sheet"]["sections"] for i in s["items"] if i["title"] == "Source of the demand")["value"] == "Entered"


def test_the_figures_offered_to_the_pump_selection():
    d = design_transmission_main(MainInput())["data"]
    assert (d["bore_mm"], d["formula"], d["c"], d["roughness_mm"], d["minor_pct"]) == (600.0, "hazen_williams", 140.0, None, 10.0)
    assert (d["hours"], d["max_day_factor"], d["length"], d["delivery_level"], d["residual"]) == (20.0, 1.0, 4200.0, 610.0, 0.0)
    d = design_transmission_main(MainInput(formula="darcy_weisbach", residual_m=2.0, diameter_mm=700,
                                           pipes=[{"nominal_mm": 600, "wall_mm": 9.9, "rate": 16500},
                                                  {"nominal_mm": 700, "internal_mm": 688.0, "wall_mm": 10.8, "rate": 22000}]))["data"]
    assert (d["bore_mm"], d["formula"], d["c"], d["roughness_mm"], d["residual"]) == (688.0, "darcy_weisbach", None, 0.1, 2.0)


def test_a_sweep_of_mains_never_fails_and_the_economical_is_the_cheapest_passing():
    rnd = random.Random(2010)
    for _ in range(200):
        pumped = rnd.random() < 0.6
        n = rnd.randint(2, 6)
        chain = sorted(rnd.sample(range(100, 20000, 50), n - 1))
        start = rnd.uniform(100, 800)
        profile = [{"chainage_m": 0, "ground_m": start}] + [{"chainage_m": c, "ground_m": start + rnd.uniform(-40, 60)} for c in chain]
        dns = sorted(rnd.sample([150, 200, 250, 300, 350, 400, 450, 500, 600, 700, 800, 900], rnd.randint(1, 5)))
        inp = MainInput.model_validate({
            "kind": "pumped" if pumped else "gravity", "flows": [{"year": 2030, "demand_mld": rnd.uniform(0.5, 10)},
                                                                   {"year": 2060, "demand_mld": rnd.uniform(10, 40)}],
            "hours": rnd.choice([8, 16, 20, 23]), "profile": profile, "low_level_m": start - 3 if pumped else start + rnd.uniform(-5, 120),
            "delivery_level_m": start + rnd.uniform(10, 80) if pumped else start - rnd.uniform(0, 40),
            "material": rnd.choice(list(cpheeo.PIPES)), "formula": rnd.choice(["hazen_williams", "darcy_weisbach"]),
            "pipes": [{"nominal_mm": d, "wall_mm": d / 50 + 5, "rate": d * 30.0} for d in dns], "closure_s": rnd.choice([0, 30, 300]),
            "protection": rnd.choice(["none", "limited"]),
        })
        r = design_transmission_main(inp)
        assert r["status"] in ("ok", "not_ok", "stopped")
        if r["status"] == "stopped":
            assert not pumped
            continue
        cands = r["data"]["candidates"]
        passing = [c for c in cands if c["ok"]]
        if pumped:
            pool = passing or cands
            assert r["data"]["adopted"] == min(pool, key=lambda c: (c["total"], c["nominal"]))["nominal"]
        else:
            assert r["data"]["adopted"] == (passing[0] if passing else cands[-1])["nominal"]
        assert all(p["up"] >= p["head"] >= p["down"] for p in r["data"]["profile"])
