"""RCC dog-legged stair engine (STR-057): the flights from the floor-to-floor height, the landing over the well shared between them,
one waist for the stair, the landing's bars across its whole breadth and over the well, the sheet and flags, validation and stops,
and the outputs."""

import itertools
import json
import math

import pytest
from pydantic import ValidationError

from app.modules.structural.domain import dog_legged_stair as dl
from app.modules.structural.domain import staircase as st
from app.modules.structural.domain.dog_legged_stair import DogLeggedStairInput, design_dog_legged_stair, flight_input


def _failed(r):
    return [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check" and not i["ok"]]


def _flags(r):
    return [f["message"] for f in r["sheet"]["flags"]]


def test_worked_example():
    r = design_dog_legged_stair(DogLeggedStairInput())
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == 2 + 16 + 14 + 3  # flight 2 has no kink below a landing
    assert (d["riser"], d["n1"], d["n2"], d["t"], d["level"], d["how"]) == (150, 10, 10, 190, 1500, "least")
    assert (d["breadth"], d["length"], d["extra"]) == (2550, 3900, 75)
    f1, f2 = d["flights"]
    # flight 1: from the beam's centre over 2.815 m of flight, then 1.315 m of landing to the wall's centre: L = 2700 + 1200 + 230
    assert (f1["span"], f1["xk1"], f1["xk2"], f1["dia"], f1["spacing"]) == (4130, 115, 2815, 10, 110)
    w_f = 1.5 * (25 * 0.19 * math.sqrt(1.25) + 25 * 0.15 / 2 + 1.0 + 3.0)
    w_l = 1.5 * (25 * 0.19 + 1.0 + 3.0) * (1200 + 75) / 1200  # half the 150 mm well on the landing (interpretation 180)
    assert f1["w_f"] == pytest.approx(w_f) and f1["w_l"] == pytest.approx(w_l) and f1["share"] == pytest.approx(1275 / 1200)
    ra = (w_f * 2.815 * (4.13 - 2.815 / 2) + w_l * 1.315 * (4.13 - 2.815 - 1.315 / 2)) / 4.13
    assert f1["ra"] == pytest.approx(ra) and f1["mu"] == pytest.approx(ra ** 2 / (2 * w_f))
    # flight 2 is flight 1's mirror image: the landing at its bottom
    assert (f2["span"], f2["xk1"]) == (4130, 1315) and f2["rb"] == pytest.approx(f1["ra"]) and f2["ra"] == pytest.approx(f1["rb"])
    assert f2["mu"] == pytest.approx(f1["mu"]) and f2["kink_flight"] is None
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Risers"] == "20 x 150" and kr["Flights"] == "10, 10" and kr["Main bars, flight 1"] == kr["Main bars, flight 2"] == "T10 @ 110"
    assert kr["Steel"] == r["quantities"]["steel_kg"] and kr["Concrete"] == r["quantities"]["concrete_m3"]


def test_flights_from_the_height():
    odd = DogLeggedStairInput(floor_height_mm=3000, risers=19)
    assert odd.flights == (10, 9) and odd.riser == pytest.approx(3000 / 19)
    f1, f2 = flight_input(odd, 1), flight_input(odd, 2)
    assert (f1.risers, f1.landing_bottom_mm, f1.landing_top_mm, f1.support) == (10, 0, 1200, "landings_along")
    assert (f2.risers, f2.landing_bottom_mm, f2.landing_top_mm) == (9, 1200, 0)
    assert f1.riser_mm == f2.riser_mm == pytest.approx(157.894737) and f1.sides_built_in == "none" and not f1.open_well
    entered = DogLeggedStairInput(first_flight_risers=12, sides_built_in="outer")
    assert entered.flights == (12, 8) and flight_input(entered, 2).sides_built_in == "one"
    r = design_dog_legged_stair(odd)
    assert r["data"]["flights"][1]["span"] == r["data"]["flights"][0]["span"] - 300  # one tread shorter
    plan = next(v for v in r["drawing"]["views"] if v["id"] == "plan")
    assert plan["title"] == "Plan of the stair"


def test_the_landing_over_the_well_is_shared():
    built = design_dog_legged_stair(DogLeggedStairInput(sides_built_in="outer", gap_mm=300))
    f1 = built["data"]["flights"][0]
    loaded, breadth = 1200 - 150, 1200 + 75  # Cl. 33.2, the outer side built in
    assert f1["share"] == pytest.approx((loaded + 150) / loaded)
    assert f1["w_l"] == pytest.approx(1.5 * (f1["g_l"] + 3.0) * (loaded + 150) / breadth)
    none = design_dog_legged_stair(DogLeggedStairInput(gap_mm=0))
    assert none["data"]["flights"][0]["share"] == 1.0 and none["data"]["well"] is None
    assert not any(s["title"].endswith("The landing over the well") for s in none["sheet"]["sections"])
    # the same flight alone, from the staircase engine, with the well's half as a landing wider than the flight
    inp = DogLeggedStairInput(gap_mm=300)
    alone, _ = st.select(flight_input(inp, 1), 150.0)
    assert alone is not None and alone.r["w_l"] == pytest.approx(design_dog_legged_stair(inp)["data"]["flights"][0]["w_l"])


def test_one_waist_for_both_flights():
    inp = DogLeggedStairInput(first_flight_risers=7)  # the second flight, 13 risers, governs
    r = design_dog_legged_stair(inp)
    d = r["data"]
    own = [st.select(flight_input(inp, k), 75.0)[0] for k in (1, 2)]
    assert own[0] is not None and own[1] is not None
    assert own[0].r["g"].t < own[1].r["g"].t == d["t"] == d["flights"][0]["t"] == d["flights"][1]["t"]
    waist = [i for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "step" and i["title"].startswith("Waist:")]
    assert len(waist) == 2 and {i["sub"] for i in waist} == {dl.WAIST_BASIS["least"]}
    entered = design_dog_legged_stair(DogLeggedStairInput(waist_mm=220))
    assert entered["data"]["how"] == "entered" and {f["t"] for f in entered["data"]["flights"]} == {220}
    thin = design_dog_legged_stair(DogLeggedStairInput(waist_mm=150))
    assert thin["status"] == "not_ok" and set(_failed(thin)) == {"f1_deflection", "f2_deflection"}
    assert any("waist entered does not pass" in m for m in _flags(thin))
    narrow = design_dog_legged_stair(DogLeggedStairInput(bar_dia_mm=12, support_width_mm=150))
    assert narrow["data"]["how"] == "thicker" and any("passes every check in both flights" in m for m in _flags(narrow))


def test_bars_across_the_well():
    r = design_dog_legged_stair(DogLeggedStairInput())
    w = r["data"]["well"]
    assert w["d"] == 190 - 30 - 10 - 4 and w["span"] == 150 + w["d"]  # Cl. 22.2(a)
    assert w["w"] == pytest.approx(1.5 * (25 * 0.19 + 1.0 + 3.0)) and w["mu"] == pytest.approx(w["w"] * (w["span"] / 1000) ** 2 / 8)
    assert w["mu"] < w["mr"] and (r["data"]["dist_dia"], r["data"]["dist_spacing"]) == (8, 220)
    # a low stair: the flights' distribution bars at 290 mm are closed up to 3 d over the well (Cl. 26.3.3(b)(1))
    low = design_dog_legged_stair(DogLeggedStairInput(floor_height_mm=1000, risers=6, landing_mm=900))
    lw, lf = low["data"]["well"], low["data"]["flights"][0]
    assert lf["dist_spacing"] == 290 and low["data"]["dist_spacing"] == math.floor(3 * lw["d"] / 10) * 10 < 290
    assert low["status"] == "ok" and low["data"]["t"] == 100


def test_the_landing_is_reinforced_across_its_whole_breadth():
    r = design_dog_legged_stair(DogLeggedStairInput())
    items = {i["description"]: i for i in r["bbs"]["items"]}
    whole = items["Landing, distribution bars, bottom, across its whole breadth, T8 at 220"]
    assert whole["cutting_length_mm"] == 2 * 1200 + 150 - 60
    shared = r["data"]["shared"]  # from the landing's end to flight 1's soffit kink: every strip level
    g1 = st.geometry(flight_input(DogLeggedStairInput(), 1), 190)
    assert g1.sk2 is not None and shared == pytest.approx(g1.x_end - g1.sk2) and whole["count"] == math.floor((shared - 30) / 220) + 1
    alone = st.design_staircase(flight_input(DogLeggedStairInput(), 1).model_copy(update={"waist_mm": 190.0}))
    own = {i["description"]: i["count"] for i in alone["bbs"]["items"]}
    mine = items["Flight 1: distribution bars, bottom, across the flight, T8 at 220"]["count"]
    assert mine < own["Distribution bars, bottom, across the flight, T8 at 220"]
    well = items["Landing over the well, bottom bars along, T10 at 110"]
    assert well["count"] == 2 and well["cutting_length_mm"] == 1200 + 230 - 60
    assert [i["mark"] for i in r["bbs"]["items"]] == list("abcdefghijklmno")
    assert r["bbs"]["total_weight_kg"] == pytest.approx(sum(i["weight_kg"] for i in r["bbs"]["items"]), abs=0.05)
    # without a well the flights' outermost bars are 2 x 65 mm apart (11 bars at 110 from 35 mm): one more bar between them
    no_well = {i["description"]: i["count"] for i in design_dog_legged_stair(DogLeggedStairInput(gap_mm=0))["bbs"]["items"]}
    assert no_well["Landing between the flights, bottom bars along, T10 at 110"] == 1


def test_validation_and_stops():
    with pytest.raises(ValidationError, match="outside 100 to 250 mm"):
        DogLeggedStairInput(floor_height_mm=3000, risers=10)
    with pytest.raises(ValidationError, match="second flight needs at least 2 risers"):
        DogLeggedStairInput(risers=20, first_flight_risers=19)
    with pytest.raises(ValidationError, match="at most 25 risers"):
        DogLeggedStairInput(floor_height_mm=6000, risers=40, first_flight_risers=12)
    with pytest.raises(ValidationError):
        DogLeggedStairInput(landing_mm=500)
    thin = design_dog_legged_stair(DogLeggedStairInput(waist_mm=100))
    assert thin["status"] == "stopped" and thin["stop_message"].startswith("Flight 1: at a waist of 100 mm no bar size carries the moment")
    far = design_dog_legged_stair(DogLeggedStairInput(floor_height_mm=6000, risers=40, first_flight_risers=15, landing_mm=3000, live_load_kn_m2=10))
    assert far["status"] == "stopped" and far["stop_message"].startswith("Flight 2: at a waist of 400 mm") and "shorter flights" in far["stop_message"]
    assert far["bbs"] is None and far["drawing"] is None and far["sheet"]["flags"][-1]["level"] == "error"


def test_flags():
    assert any(m.startswith("2R + T = 450 mm") for m in _flags(design_dog_legged_stair(DogLeggedStairInput(floor_height_mm=2000, tread_mm=250))))
    base = _flags(design_dog_legged_stair(DogLeggedStairInput()))
    assert not any(m.startswith("2R + T") or "narrower than the flights" in m or "embedded" in m for m in base)
    assert any(m.startswith("Design the beams at the floors for flight 1's R_A = 34.05 kN/m") for m in base)
    assert any("narrower than the flights" in m for m in _flags(design_dog_legged_stair(DogLeggedStairInput(landing_mm=900))))
    assert any("embedded at least 110 mm" in m for m in _flags(design_dog_legged_stair(DogLeggedStairInput(sides_built_in="outer"))))


def test_outputs():
    r = design_dog_legged_stair(DogLeggedStairInput(sides_built_in="outer"))
    assert [v["id"] for v in r["drawing"]["views"]] == ["plan", "section_1", "section_2", "across"]
    titles = [s["title"] for s in r["sheet"]["sections"]]
    assert titles[:4] == ["1. Materials and durability", "2. The stair", "3. Flight 1: geometry and effective span", "4. Flight 1: loads (per square metre of plan)"]
    assert titles[-1] == "17. The landing over the well"
    ids = [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"]
    assert len(ids) == len(set(ids)) and ids[:2] == ["grade", "cover"] and all(i.startswith(("f1_", "f2_", "well_")) for i in ids[2:])
    q = r["quantities"]
    assert q["steel_kg"] == pytest.approx(r["bbs"]["total_weight_kg"], abs=0.05) and q["length_m"] == 3.9
    assert all(i["cutting_length_mm"] % 5 == 0 for i in r["bbs"]["items"])
    json.dumps(r, allow_nan=False)
    for s in r["sheet"]["sections"]:
        for i in s["items"]:
            assert i["ref"], i


def test_sweep_never_breaks_and_ok_results_are_self_consistent():
    grid = itertools.product(((2800, 16), (3000, 20), (3900, 24)), ("none", "outer"), (0, 150, 600), ((25, 415), (30, 500)), (3.0, 5.0))
    n = 0
    for (height, risers), sides, gap, (fck, fy), live in grid:
        r = design_dog_legged_stair(DogLeggedStairInput(floor_height_mm=height, risers=risers, sides_built_in=sides, gap_mm=gap, fck=fck, fy=fy,
                                                        live_load_kn_m2=live))
        n += 1
        json.dumps(r, allow_nan=False)
        assert r["status"] == "ok", (height, sides, gap, fy, live, _failed(r))
        d = r["data"]
        assert d["flights"][0]["t"] == d["flights"][1]["t"] == d["t"] and d["t"] % 10 == 0
        for f in d["flights"]:
            assert f["as_prov"] >= f["as_req"] - 1e-6 and 100 <= f["spacing"] <= f["s_max"] + 1e-9
            assert f["defl_ratio"] <= f["defl_allow"] + 1e-9 and f["tau_v"] <= f["k"] * f["tau_c"] + 1e-9
        if gap:
            assert d["well"]["mu"] <= d["well"]["mr"] and d["dist_spacing"] <= d["well"]["s_max"]
        assert r["quantities"]["concrete_m3"] > 0 and r["bbs"]["total_weight_kg"] > 0
    assert n == 72
