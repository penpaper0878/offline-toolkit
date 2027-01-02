"""The sewage pumping station (SEW-020): the worked example, the refusals, the pumps' year, the wet well's levels, plan and cycle, the
pumps in parallel, the rising main's velocities and surge, the notes, the figures it takes from a saved sewer network, and a sweep. The
arithmetic of every case is in the hand check (tests/handcheck/check_sewage_pumping_station.py)."""

import random

import pytest
from pydantic import ValidationError

from app.engineering import cpheeo_sewerage as cps
from app.modules.sewerage.domain import network
from app.modules.sewerage.domain.pumping_station import IMPORT_NETWORK, StationInput, design_sewage_pumping_station

BASE = ((0, 33.0, 0.0), (10, 32.0, 40.0), (20, 29.6, 62.0), (25, 27.6, 69.0), (30, 25.0, 72.0), (35, 21.8, 70.0), (40, 18.0, 63.0),
        (45, 13.6, 52.0))
CURVE = [{"flow_lps": q, "head_m": h, "efficiency_pct": e} for q, h, e in BASE]
HALF = [{"flow_lps": q / 2, "head_m": h, "efficiency_pct": e} for q, h, e in BASE]


def _checks(r):
    return {c["id"]: c for s in r["sheet"]["sections"] for c in s["items"] if c["kind"] == "check"}


def _flags(r):
    return " ".join(f["message"] for f in r["sheet"]["flags"])


def _steps(r):
    return {i["title"]: i for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "step"}


def test_the_manuals_values_for_a_pumping_station():
    assert (cps.DESIGN_PERIOD_PUMPING_CIVIL, cps.DESIGN_PERIOD_PUMPING_MACHINERY, cps.WET_WELL_DETENTION_MIN) == (30, 15, 30.0)


def test_the_worked_example():
    r = design_sewage_pumping_station(StationInput())
    assert r["status"] == "ok" and (r["checks_passed"], r["checks_total"]) == (19, 19) and r["max_utilisation"] is None
    keys = {k["label"]: k["value"] for k in r["key_results"]}
    assert keys == {"Design flow of the pumps, 2043": 27.32, "Duty flow": 30.14, "Head of a pump at the duty": 24.91, "Motor": 15.0,
                    "Wet well": "3 m dia, 2.85 m deep", "Detention at the average flow, 2028": 16.4, "Velocity in the main, one pump": 0.96}
    d = r["data"]
    assert d["pumps_year"] == 2043 and d["design_flow"] == pytest.approx((21.421 + (33.222 - 21.421) / 2) / 1000)
    assert (d["top_level"], d["starts"], d["lowest_level"], d["floor"]) == (583.1, [583.1], 582.1, 581.5)
    assert (d["static_lowest"], d["static_highest"]) == (14.4, 13.4)
    assert [(p["running"], p["level"]) for p in d["points"]] == [(1, "lowest"), (1, "highest")]
    assert all(p["on_curve"] and p["flows"] for p in d["points"]) and d["points"][0]["flow"] < d["points"][1]["flow"]
    assert d["cycle_volume"] == pytest.approx(600 * d["lead_flow"] / 4) and d["size"] == 3.0  # the layout's, more than the cycle's
    assert d["cycle_min"] == pytest.approx(4 * d["band_volume"] / d["lead_flow"] / 60) and d["cycle_min"] > 10
    assert d["surge"] == pytest.approx(120.55, abs=0.01) and d["surge_used"] == 15.0 and d["motor_kw"] == 15.0
    assert d["energy_pumps"] == 1 and d["energy_kwh_day"] == pytest.approx(d["energy_kwh_ml"] * d["average_flow"] * 86.4)
    assert [c["id"] for c in r["charts"]] == ["head", "cycle"] and r["bbs"] is None and r["drawing"] is None and r["quantities"] is None
    head = r["charts"][0]
    assert [s["name"] for s in head["series"]] == ["System, the wet well at its lowest", "System, the wet well at its top water level",
                                                   "One pump", "Operating points", "Design flow of the pumps"]
    assert head["series"][3]["labels"] == ["1 at lowest", "1 at highest"]
    cycle = r["charts"][1]
    least = min(cycle["series"][0]["points"], key=lambda p: p[1])
    assert least[0] == pytest.approx(d["lead_flow"] * 500, rel=0.03) and least[1] == pytest.approx(d["cycle_min"], rel=1e-3)
    assert cycle["series"][2]["labels"] == ["Average, 2028", "Average, 2043"]
    flags = _flags(r)
    assert "a selection of their own in the same wet well" in flags and "as large as the pumps' layout asks, 3 m" in flags
    assert "Unprotected, the surge would be 120.6 m" in flags
    checks = _checks(r)
    assert checks["design_period_civil"]["ref"] == cps.CODE and checks["detention"]["ref"] == cps.CODE
    assert checks["vapour"]["util"] is None and checks["cycle"]["util"] is not None


@pytest.mark.parametrize(("inputs", "message"), [
    ({"design_year": 2028}, "design year must come after the first"),
    ({"pumps_year": 2060}, "must lie within the first and design years, 2028 to 2058"),
    ({"present_peak_lps": 7.0}, "A peak flow cannot be less than the average"),
    ({"invert_m": 585.0}, "invert cannot be above the ground"),
    ({"curve": [{**CURVE[0], "flow_lps": 5}, *CURVE[1:]]}, "Start the pump's curve at shut-off"),
    ({"curve": [CURVE[0], CURVE[2], CURVE[1], *CURVE[3:]]}, "in order of the flow"),
    ({"curve": [{**CURVE[0], "head_m": 31.0}, *CURVE[1:]]}, "droops towards shut-off"),
    ({"curve": [CURVE[0], {**CURVE[1], "efficiency_pct": 0}, *CURVE[2:]]}, "efficiency at every point"),
    ({"c_value": None}, "Hazen-Williams C"),
    ({"formula": "darcy_weisbach", "roughness_mm": None}, "roughness of the main"),
    ({"surge_rating_m": 90.0}, "cannot be less than its working pressure"),
])
def test_inputs_out_of_bounds_are_refused(inputs, message):
    with pytest.raises(ValidationError, match=message):
        StationInput(**inputs)


def test_the_pumps_year_is_fifteen_years_on_unless_entered_and_then_checked():
    blank = design_sewage_pumping_station(StationInput())
    assert _steps(blank)["Year the pumps are for, the manual's design period of pumping machinery on"]["value"] == "2043"
    soon = design_sewage_pumping_station(StationInput(pumps_year=2036))
    assert soon["data"]["pumps_year"] == 2036 and not _checks(soon)["design_period_pumps"]["ok"] and soon["status"] == "not_ok"
    assert soon["data"]["design_flow"] < blank["data"]["design_flow"]
    short = design_sewage_pumping_station(StationInput(design_year=2040))  # fewer than 15 years: the pumps are for the design year
    assert short["data"]["pumps_year"] == 2040 and not _checks(short)["design_period_civil"]["ok"]
    assert not _checks(short)["design_period_pumps"]["ok"]


def test_the_working_pumps_start_a_step_apart_below_the_top_water_level():
    r = design_sewage_pumping_station(StationInput(working=3, standby=2, curve=HALF, step_m=0.2, top_margin_m=0.1, delivery_mm=100))
    d = r["data"]
    assert d["top_level"] == pytest.approx(583.0) and d["starts"] == pytest.approx([582.6, 582.8, 583.0])
    assert d["lowest_level"] == pytest.approx(581.6) and d["floor"] == pytest.approx(581.0)
    levels = next(i for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "table" and i["title"].startswith("Levels"))
    assert [row[0] for row in levels["rows"]] == ["Ground", "Invert of the incoming sewer", "Top water level: pump 3 starts", "Pump 2 starts",
                                                  "Lead pump starts", "Lowest water level: the pumps stop", "Floor"]
    assert [(p["running"], p["level"]) for p in d["points"]][:2] == [(3, "lowest"), (3, "highest")] and len(d["points"]) == 6
    # the effective volume runs from the lowest water level to the top: the lead pump's band and the steps above it
    assert d["effective_volume"] == pytest.approx(d["area"] * 1.4)


def test_a_wet_well_is_sized_by_its_cycle_or_checked_when_entered():
    big = [{"flow_lps": q, "head_m": h, "efficiency_pct": e}
           for q, h, e in ((0, 30.0, 0.0), (10, 29.5, 45.0), (20, 28.0, 66.0), (30, 25.5, 76.0), (35, 23.8, 78.0), (40, 21.5, 77.0),
                           (50, 15.5, 68.0))]
    r = design_sewage_pumping_station(StationInput(curve=big, least_size_m=2.0, band_m=0.8, starts_per_hour=8.0, main_length_m=1100.0,
                                                   c_value=130.0, delivery_mm=200))
    d = r["data"]
    need = (4 * d["cycle_volume"] / 0.8 / 3.141592653589793) ** 0.5
    assert d["size"] == pytest.approx(2.6) and 2.5 < need <= 2.6 and r["status"] == "ok"
    assert "as large as the pumps' layout asks" not in _flags(r)
    assert d["cycle_min"] == pytest.approx(60 / 8 * d["band_volume"] / d["cycle_volume"])
    small = design_sewage_pumping_station(StationInput(size_m=2.0))
    assert not _checks(small)["cycle"]["ok"] and _steps(small)["Diameter of the wet well"]["ref"] == "Input"
    stands = design_sewage_pumping_station(StationInput(size_m=5.5, band_m=1.2))
    assert not _checks(stands)["detention"]["ok"] and stands["data"]["detention_min"] > 30
    rect = design_sewage_pumping_station(StationInput(shape="rectangular", breadth_m=2.0, least_size_m=2.5))
    d = rect["data"]
    assert d["size"] == 2.5 and d["area"] == pytest.approx(5.0) and "Length for the cycle" in _steps(rect)
    assert {k["label"]: k["value"] for k in rect["key_results"]}["Wet well"] == "2.5 x 2 m, 2.85 m deep"


def test_one_pump_alone_in_a_main_sized_for_several_is_too_slow_to_clean_it():
    r = design_sewage_pumping_station(StationInput(working=2, standby=1, curve=HALF, delivery_mm=100))
    c = _checks(r)
    assert not c["main_least"]["ok"] and c["main_least"]["lhs"] < 0.6 and c["main_greatest"]["ok"] and r["status"] == "not_ok"
    ok = design_sewage_pumping_station(StationInput(working=2, standby=1, curve=HALF, delivery_mm=100, bore_mm=150.0, main_length_m=400.0,
                                                    delivery_level_m=594.0))
    assert ok["status"] == "ok" and _checks(ok)["main_least"]["lhs"] > 1.0


def test_the_energy_is_of_the_pumps_that_carry_the_average_flow():
    r = design_sewage_pumping_station(StationInput(present_average_lps=14.0, present_peak_lps=24.0, design_average_lps=18.0,
                                                   design_peak_lps=36.0, working=3, standby=2,
                                                   curve=[{**p, "flow_lps": p["flow_lps"] / 3} for p in CURVE], delivery_mm=100))
    d = r["data"]
    two = next(p for p in d["points"] if p["running"] == 2 and p["level"] == "lowest")
    one = next(p for p in d["points"] if p["running"] == 1 and p["level"] == "lowest")
    assert one["flow"] < d["average_flow"] <= two["flow"] and d["energy_pumps"] == 2
    assert "Input power of 2 pumps running, the water at its lowest" in _steps(r)


def test_pumps_too_weak_deliver_nothing_and_the_energy_and_cycle_are_not_worked():
    r = design_sewage_pumping_station(StationInput(delivery_level_m=620.0))
    c = _checks(r)
    assert not c["shut_off"]["ok"] and not c["duty"]["ok"] and "curve_1_lowest" not in c and r["status"] == "not_ok"
    assert r["data"]["energy_kwh_ml"] is None and r["data"]["cycle_min"] is None and [ch["id"] for ch in r["charts"]] == ["head"]
    assert _flags(r).count("cannot lift the sewage to the delivery") == 2 and "The energy is not worked" in _flags(r)


def test_a_low_lift_runs_a_pump_beyond_its_curve():
    r = design_sewage_pumping_station(StationInput(delivery_level_m=586.0, main_length_m=300.0))
    c = _checks(r)
    assert not c["curve_1_lowest"]["ok"] and not c["region_high"]["ok"] and r["data"]["greatest_power"] == 0.0
    assert _flags(r).count("runs beyond its curve published, to") == 2


def test_a_main_unprotected_fails_its_surge_and_darcy_weisbach_is_worked():
    bare = design_sewage_pumping_station(StationInput(protection="none"))
    c = _checks(bare)
    assert not c["surge_pressure"]["ok"] and not c["vapour"]["ok"] and bare["data"]["surge_used"] == bare["data"]["surge"]
    assert "Unprotected" not in _flags(bare) and "Surge held to, by the protection provided" not in _steps(bare)
    held = design_sewage_pumping_station(StationInput(surge_limit_m=150.0))
    assert "is within the 150 m entered for the protection" in _flags(held)
    dw = design_sewage_pumping_station(StationInput(formula="darcy_weisbach", c_value=None, roughness_mm=0.6))
    assert "Friction factor of the main, by Colebrook-White" in _steps(dw) and dw["status"] == "ok"


def test_a_motor_entered_is_checked():
    r = design_sewage_pumping_station(StationInput(motor_kw=11.0))
    assert not _checks(r)["motor"]["ok"] and _steps(r)["Motor's rating"]["ref"] == "Input"


def test_the_figures_it_takes_from_a_saved_sewer_network():
    schema = StationInput.model_json_schema()["properties"]
    assert schema["inflow_source"]["import_from"] == IMPORT_NETWORK and IMPORT_NETWORK["element_type"] == network.ELEMENT_TYPE
    assert schema["pumps_year"]["blank"] == "15 years on" and schema["breadth_m"]["show_if"] == {"shape": "rectangular"}
    data = network.design_sewer_network(network.SewerNetworkInput())["data"]
    taken = {field: data[key] for field, key in IMPORT_NETWORK["fields"].items()}
    assert set(IMPORT_NETWORK["fields"]) <= set(StationInput.model_fields)
    defaults = StationInput()
    assert all(getattr(defaults, field) == value for field, value in taken.items())  # the worked example is the network's outfall
    assert taken["present_average_lps"] < taken["present_peak_lps"] and taken["design_average_lps"] < taken["design_peak_lps"]
    # the outfall's averages are its sewage with the infiltration along every sewer above it
    infiltration = 5000 * data["length"] / 1000 / 86400
    assert taken["design_average_lps"] == pytest.approx(data["average_lps"] + infiltration, abs=5e-4)
    r = design_sewage_pumping_station(StationInput(inflow_source=""))
    assert _steps(r)["Source of the inflow"]["value"] == "Entered"


def test_a_sweep_of_stations_never_fails_and_holds_what_it_must():
    rnd = random.Random(2020)
    for _ in range(150):
        h0 = rnd.uniform(15, 60)
        q_b = rnd.uniform(5, 120)
        pts = [(0.0, h0, 0.0)]
        for x in (0.4, 0.7, 1.0, 1.2, 1.45):
            pts.append((q_b * x, h0 * (1 - 0.2 * x * x), 80 * (2 * x - x * x) + 5))
        q0 = rnd.uniform(2, 100)
        a0 = q0 / rnd.uniform(2, 3.5)
        inp = StationInput(
            present_average_lps=a0, present_peak_lps=q0, design_average_lps=a0 * rnd.uniform(1, 1.8), design_peak_lps=q0 * rnd.uniform(1, 1.8),
            curve=[{"flow_lps": q, "head_m": h, "efficiency_pct": e} for q, h, e in pts], working=rnd.randint(1, 4), standby=rnd.randint(0, 2),
            delivery_level_m=583.1 + rnd.uniform(-2, 50), bore_mm=rnd.choice([100, 150, 200, 300, 450]), main_length_m=rnd.uniform(50, 5000),
            formula=rnd.choice(["hazen_williams", "darcy_weisbach"]), shape=rnd.choice(["circular", "rectangular"]),
            band_m=rnd.uniform(0.3, 2.0), step_m=rnd.uniform(0, 0.4), starts_per_hour=rnd.uniform(2, 15),
            size_m=rnd.choice([None, None, rnd.uniform(1.5, 8)]), protection=rnd.choice(["none", "limited"]),
        )
        r = design_sewage_pumping_station(inp)
        assert r["status"] == ("ok" if r["checks_passed"] == r["checks_total"] else "not_ok")
        d = r["data"]
        assert d["floor"] < d["lowest_level"] <= min(d["starts"]) and max(d["starts"]) == pytest.approx(d["top_level"])
        for p in d["points"]:
            if p["flows"]:
                assert p["flow"] == pytest.approx(p["running"] * p["pump_flow"], abs=5e-9)  # each rounded to 9 places
                assert p["head"] - p["loss"] == pytest.approx(p["static"] + p["main_loss"], abs=1e-6)
                assert (p["efficiency"] is None) == (not p["on_curve"])
        assert d["band_volume"] >= d["cycle_volume"] - 1e-9 or not _checks(r)["cycle"]["ok"]
