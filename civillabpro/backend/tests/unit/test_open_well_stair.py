"""RCC quarter-turn and open-well stair engine (STR-058, STR-059): two, three or four flights from the floor-to-floor height, turning
at quarter landings common to two flights at half load each, one waist for the stair, the flights' bars crossing in the landings, the
sheet and flags, validation and stops, and the outputs."""

import itertools
import json
import math

import pytest
from pydantic import ValidationError

from app.engineering import is456
from app.modules.structural.domain import open_well_stair as ow
from app.modules.structural.domain import staircase as st
from app.modules.structural.domain.open_well_stair import OpenWellStairInput, design_open_well_stair, flight_input


def _failed(r):
    return [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check" and not i["ok"]]


def _flags(r):
    return [f["message"] for f in r["sheet"]["flags"]]


def test_worked_example():
    r = design_open_well_stair(OpenWellStairInput())
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == 54
    assert (d["riser"], d["risers_of_flights"], d["t"], d["how"]) == (150, [8, 4, 8], 160, "least")
    assert (d["levels"], d["well"], d["breadth"], d["length"]) == ([1200, 1800], 900, 3300, 3300)  # the hall: 2 W + g by G1 + W
    f1, f2, f3 = d["flights"]
    # each flight from its support's centre to the next, its landings W = 1200 long: L = 2100 + 1200 + 230 = 900 + 2 x 1200 + 230
    assert f1["span"] == f2["span"] == f3["span"] == 3530
    w_f = 1.5 * (25 * 0.16 * math.sqrt(1.25) + 25 * 0.15 / 2 + 1.0 + 3.0)
    w_l = 1.5 * (25 * 0.16 + 1.0 + 3.0) * 0.5  # Cl. 33.2: a landing common to two flights at right angles, half its load each
    assert f1["w_f"] == pytest.approx(w_f) and f1["w_l"] == pytest.approx(w_l) == f2["w_l"] == f3["w_l"]
    ra = (w_f * 2.215 * (3.53 - 2.215 / 2) + w_l * 1.315 * 1.315 / 2) / 3.53
    assert f1["ra"] == pytest.approx(ra) and f1["mu"] == pytest.approx(ra ** 2 / (2 * w_f))
    r2 = (2 * w_l * 1.315 + w_f * 0.9) / 2  # flight 2 symmetric: landings both ends
    assert f2["ra"] == pytest.approx(r2) and f2["mu"] == pytest.approx(r2 * 1.765 - w_l * 1.315 * (1.765 - 1.315 / 2) - w_f * 0.45 ** 2 / 2)
    assert f3["rb"] == pytest.approx(f1["ra"]) and f3["mu"] == pytest.approx(f1["mu"])  # flight 3 is flight 1's mirror image
    assert [(f["dia"], f["spacing"]) for f in d["flights"]] == [(8, 100), (8, 130), (8, 100)]
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Risers"] == "20 x 150" and kr["Flights"] == "8, 4, 8" and kr["Main bars, flights 1 to 3"] == "T8 @ 100, T8 @ 130, T8 @ 100"
    assert kr["Outermost in the landings"] == "flight 2, flight 3"
    assert kr["Steel"] == r["quantities"]["steel_kg"] and kr["Concrete"] == r["quantities"]["concrete_m3"]


def test_flights_from_the_height():
    odd = OpenWellStairInput(risers=21)
    assert odd.flights == 3 and odd.risers_of_flights == (9, 4, 8) and odd.riser == pytest.approx(3000 / 21)  # the first flight takes the odd riser
    f1, f2, f3 = (flight_input(odd, k) for k in (1, 2, 3))
    assert (f1.risers, f1.landing_bottom_mm, f1.landing_top_mm, f1.support, f1.open_well) == (9, 0, 1200, "landings_along", True)
    assert (f2.risers, f2.landing_bottom_mm, f2.landing_top_mm) == (4, 1200, 1200)
    assert (f3.risers, f3.landing_bottom_mm, f3.landing_top_mm) == (8, 1200, 0)
    assert f1.riser_mm == f2.riser_mm == f3.riser_mm and f1.sides_built_in == "none"
    assert OpenWellStairInput(first_flight_risers=10).risers_of_flights == (10, 4, 6)
    assert flight_input(OpenWellStairInput(sides_built_in="outer"), 2).sides_built_in == "one"
    wide = design_open_well_stair(OpenWellStairInput(middle_flight_risers=7))
    assert wide["data"]["well"] == 1800 and wide["data"]["flights"][1]["span"] == 1800 + 2 * 1200 + 230


def test_a_quarter_turn_stair():
    inp = OpenWellStairInput(flights=2)
    r = design_open_well_stair(inp)
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == 35
    # n_1 = n / 2, the landing at 1500; the hall a landing and a going each way, no well
    assert (d["risers_of_flights"], d["t"], d["levels"], d["well"], d["breadth"], d["length"]) == ([10, 10], 190, [1500], None, 3900, 3900)
    f1, f2 = (flight_input(inp, k) for k in (1, 2))
    assert (f1.landing_bottom_mm, f1.landing_top_mm, f2.landing_bottom_mm, f2.landing_top_mm) == (0, 1200, 1200, 0)
    a, b = d["flights"]
    w_f = 1.5 * (25 * 0.19 * math.sqrt(1.25) + 25 * 0.15 / 2 + 1.0 + 3.0)
    w_l = 1.5 * (25 * 0.19 + 1.0 + 3.0) * 0.5
    ra = (w_f * 2.815 * (4.13 - 2.815 / 2) + w_l * 1.315 * 1.315 / 2) / 4.13  # L = 2700 + 1200 + 230, the flight over 2.815 m
    assert a["span"] == b["span"] == 4130 and a["ra"] == pytest.approx(ra) and a["mu"] == pytest.approx(ra ** 2 / (2 * w_f))
    assert b["rb"] == pytest.approx(a["ra"]) and b["mu"] == pytest.approx(a["mu"])  # flight 2 is flight 1's mirror image
    (x,) = d["landings"]
    assert (x["landing"], x["outer"], x["inner"]) == (1, 2, 1) and x["m_in"] <= x["mr"]
    # the middle flight's risers do not enter: flight 2 has the rest
    assert OpenWellStairInput(flights=2, middle_flight_risers=9).risers_of_flights == (10, 10)
    assert OpenWellStairInput(flights=2, risers=21).risers_of_flights == (11, 10)
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Flights"] == "10, 10" and kr["Main bars, flights 1 and 2"] == "T10 @ 130, T10 @ 130" and "Well" not in kr
    # the landing once: the two flights alone less the landing counted twice
    separate = sum(st.design_staircase(flight_input(inp, k).model_copy(update={"waist_mm": 190.0}))["quantities"]["concrete_m3"] for k in (1, 2))
    assert r["quantities"]["concrete_m3"] == pytest.approx(separate - 1.2 * 1.2 * 0.19, abs=0.002)
    assert [v["id"] for v in r["drawing"]["views"]] == ["plan", "section_1", "section_2"]
    assert r["drawing"]["views"][2]["title"] == "Section along flight 2, from landing 1"
    assert r["drawing"]["title"].startswith("Quarter-turn stair") and r["bbs"]["notes"][0].startswith("Two flights, each 1200 mm broad, at right angles")
    titles = [s["title"] for s in r["sheet"]["sections"]]
    assert titles[-1] == "17. The quarter landing: the flights' bars crossing"
    ids = [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"]
    assert all(i.startswith(("f1_", "f2_", "l1_")) for i in ids[2:]) and "l1_inner" in ids
    beams = next(m for m in _flags(r) if m.startswith("Design the beams"))
    assert f"flight 2's R_B = {b['rb']:.2f} kN/m at the upper" in beams and "at landing 2" not in beams
    schema = OpenWellStairInput.model_json_schema()["properties"]
    assert schema["middle_flight_risers"]["show_if"] == {"flights": [3, 4]} and schema["flights"]["enum"] == [2, 3, 4]


def test_four_flights_round_a_well():
    inp = OpenWellStairInput(flights=4)
    r = design_open_well_stair(inp)
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == 73
    # n_1 = (n - 2 n_2) / 2 = 6, flight 3 as flight 1, flight 4 the rest; the well G_2 by G_1, the hall 2 W + G_2 by 2 W + G_1
    assert (d["risers_of_flights"], d["levels"], d["well"], d["breadth"], d["length"]) == ([6, 4, 6, 4], [900, 1500, 2400], 900, 3300, 3900)
    tops = [(flight_input(inp, k).landing_bottom_mm, flight_input(inp, k).landing_top_mm) for k in (1, 2, 3, 4)]
    assert tops == [(0, 1200), (1200, 1200), (1200, 1200), (1200, 0)]
    f3 = d["flights"][2]
    t = d["t"] / 1000
    w_f = 1.5 * (25 * t * math.sqrt(1.25) + 25 * 0.15 / 2 + 1.0 + 3.0)
    w_l = 1.5 * (25 * t + 1.0 + 3.0) * 0.5
    r3 = (2 * w_l * 1.315 + w_f * 1.5) / 2  # L = 1200 + 1500 + 1200 + 230, symmetric
    assert f3["span"] == 4130 and f3["ra"] == pytest.approx(r3)
    assert f3["mu"] == pytest.approx(r3 * 2.065 - w_l * 1.315 * (2.065 - 1.315 / 2) - w_f * 0.75 ** 2 / 2)
    assert [{x["outer"], x["inner"]} for x in d["landings"]] == [{1, 2}, {2, 3}, {3, 4}]
    ids = [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"]
    assert {"l1_inner", "l2_inner", "l3_inner"} <= set(ids) and all(i.startswith(("f1_", "f2_", "f3_", "f4_", "l1_", "l2_", "l3_")) for i in ids[2:])
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Flights"] == "6, 4, 6, 4" and kr["Well"] == "900 x 1500" and list(kr)[5] == "Main bars, flights 1 to 4"
    separate = sum(st.design_staircase(flight_input(inp, k).model_copy(update={"waist_mm": d["t"]}))["quantities"]["concrete_m3"]
                   for k in (1, 2, 3, 4))
    assert r["quantities"]["concrete_m3"] == pytest.approx(separate - 3 * 1.2 * 1.2 * t, abs=0.003)
    views = r["drawing"]["views"]
    assert [v["title"] for v in views][1:] == ["Section along flight 1, up to landing 1", "Section along flight 2, between landings 1 and 2",
                                               "Section along flight 3, between landings 2 and 3", "Section along flight 4, from landing 3"]
    assert "landing 3" in [i["text"] for i in views[0]["items"] if i["t"] == "text"]
    # flight 4 comes down the hall over the floor at flight 1's foot: its going at most the well's and a landing's
    with pytest.raises(ValidationError, match="fourth flight's going, 2700 mm, runs past the stair hall's side, at most the well and a landing, 2100 mm"):
        OpenWellStairInput(flights=4, risers=24, first_flight_risers=5)
    assert OpenWellStairInput(flights=4, first_flight_risers=4).risers_of_flights == (4, 4, 4, 8)


def test_validation_and_stops():
    with pytest.raises(ValidationError, match="outside 100 to 250 mm"):
        OpenWellStairInput(floor_height_mm=3000, risers=10)
    with pytest.raises(ValidationError, match="third flight needs at least 2 risers"):
        OpenWellStairInput(first_flight_risers=15)
    with pytest.raises(ValidationError, match="at most 25 risers"):
        OpenWellStairInput(floor_height_mm=6000, risers=60)
    for bad in (dict(width_mm=500), dict(first_flight_risers=1), dict(middle_flight_risers=1)):
        with pytest.raises(ValidationError):
            OpenWellStairInput(**bad)
    thin = design_open_well_stair(OpenWellStairInput(waist_mm=100, width_mm=2400, live_load_kn_m2=10))
    assert thin["status"] == "stopped" and thin["stop_message"].startswith("Flight 1: at a waist of 100 mm no bar size carries the moment")
    assert thin["bbs"] is None and thin["drawing"] is None and thin["sheet"]["flags"][-1]["level"] == "error"
    far = design_open_well_stair(OpenWellStairInput(floor_height_mm=6000, risers=40, middle_flight_risers=20, first_flight_risers=10,
                                                    width_mm=3000, live_load_kn_m2=20))
    assert far["status"] == "stopped" and far["stop_message"].startswith("Flight 2: at a waist of 400 mm")


def test_one_waist_for_the_three_flights():
    inp = OpenWellStairInput(first_flight_risers=6)  # flight 3, 10 risers, governs
    r = design_open_well_stair(inp)
    d = r["data"]
    own = [st.select(flight_input(inp, k))[0] for k in (1, 2, 3)]
    assert all(o is not None for o in own)
    assert max(o.r["g"].t for o in own if o is not None) == d["t"] == 190 and {f["t"] for f in d["flights"]} == {190}
    waist = [i for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "step" and i["title"].startswith("Waist:")]
    assert len(waist) == 3 and {i["sub"] for i in waist} == {ow.WAIST_BASIS["least"]}
    entered = design_open_well_stair(OpenWellStairInput(waist_mm=200))
    assert entered["data"]["how"] == "entered" and {f["t"] for f in entered["data"]["flights"]} == {200}
    thin = design_open_well_stair(OpenWellStairInput(waist_mm=130))
    assert thin["status"] == "not_ok" and set(_failed(thin)) == {"f1_deflection", "f2_deflection", "f3_deflection"}
    assert any("waist entered does not pass" in m for m in _flags(thin))
    narrow = design_open_well_stair(OpenWellStairInput(bar_dia_mm=12, support_width_mm=150))
    assert narrow["data"]["how"] == "thicker" and any("passes every check in the flights and the landings" in m for m in _flags(narrow))


def test_the_bars_crossing_in_the_landings():
    r = design_open_well_stair(OpenWellStairInput())
    l1, l2 = r["data"]["landings"]
    f1, f2, f3 = r["data"]["flights"]
    # landing 1: flight 2's moment over its level soffit is the larger, so its bars go outermost and flight 1's sit on them
    assert l1["m"][1] > l1["m"][0] and (l1["outer"], l1["inner"]) == (2, 1)
    assert l1["d_in"] == 160 - 30 - 8 - 8 / 2 and l1["as_in"] == pytest.approx(f1["as_prov"])
    assert l1["mr"] == pytest.approx(is456.moment_capacity(25, 415, 1000, 118, f1["as_prov"], 0, 0).mu / 1e6, rel=1e-6)
    assert l1["m_in"] == l1["m"][0] <= l1["mr"]
    # each flight's mains stand in for the other's distribution bars: the lesser area and the wider spacing govern
    assert l1["as_dist"] == pytest.approx(min(f1["as_prov"], f2["as_prov"])) and l1["s_dist"] == max(f1["spacing"], f2["spacing"]) == 130
    assert l1["as_min"] == pytest.approx(0.0012 * 1000 * 160) and l1["s_max_dist"] == min(5 * 118, 450)
    assert (l2["outer"], l2["inner"]) == (3, 2) and l2["as_in"] == pytest.approx(f2["as_prov"]) and f3["spacing"] == 100
    assert r["reinforcement"]["landings"] == [{"landing": 1, "outer": 2, "inner": 1}, {"landing": 2, "outer": 3, "inner": 2}]
    # the largest moment over the level soffit: the zero-shear point where it lies there, otherwise the nearer end
    an = st.Analysis(ra=10.0, rb=10.0, x0=1.5, mu=7.5, loads=[(0.0, 3.0, 10.0 / 1.5)])
    assert ow.landing_moment(an, 1000.0, 2000.0) == (7.5, 1500.0)
    assert ow.landing_moment(an, 2000.0, 3000.0) == (pytest.approx(st.moment_at(an, 2.0)), 2000.0)


def test_the_crossing_can_set_the_waist():
    inp = OpenWellStairInput(middle_flight_risers=3)
    r = design_open_well_stair(inp)
    alone = [next(t for t in st.waists(flight_input(inp, k)) if (tr := st.first_fit(flight_input(inp, k), t)) is not None and not tr.fails())
             for k in (1, 2, 3)]
    assert max(alone) == 180 and r["data"]["t"] == 200 and r["status"] == "ok"
    at_190 = design_open_well_stair(inp.model_copy(update={"waist_mm": 190.0}))
    assert any(i.endswith("_inner") for i in _failed(at_190))
    weak = design_open_well_stair(OpenWellStairInput(middle_flight_risers=3, bar_dia_mm=10, waist_mm=170))
    assert _failed(weak) == ["l1_inner"] and weak["status"] == "not_ok"


def test_schedule_and_quantities():
    inp = OpenWellStairInput()
    r = design_open_well_stair(inp)
    items = {i["description"]: i for i in r["bbs"]["items"]}
    assert [i["mark"] for i in r["bbs"]["items"]] == list("abcdefghijklmnopq")
    assert "Flight 2: main bars, bottom, T8 at 130: landing 1 and flight, L_d past the kink into landing 2" in items
    assert "Flight 3: main bars, bottom, T8 at 100: landing 2 and flight" in items
    # a flight's distribution bars stop at the landings' level soffits, where the other flight's main bars run across
    alone = st.design_staircase(flight_input(inp, 1).model_copy(update={"waist_mm": 160.0}))
    own = {i["description"]: i["count"] for i in alone["bbs"]["items"]}
    assert items["Flight 1: distribution bars, bottom, across the flight, T8 at 260"]["count"] == 10
    assert own["Distribution bars, bottom, across the flight, T8 at 260"] == 15
    assert r["bbs"]["total_weight_kg"] == pytest.approx(sum(i["weight_kg"] for i in r["bbs"]["items"]), abs=0.05)
    # each quarter landing once: the three flights alone less the two landings counted twice
    q = r["quantities"]
    separate = sum(st.design_staircase(flight_input(inp, k).model_copy(update={"waist_mm": 160.0}))["quantities"]["concrete_m3"]
                   for k in (1, 2, 3))
    assert q["concrete_m3"] == pytest.approx(separate - 2 * 1.2 * 1.2 * 0.16, abs=0.002)
    assert q["steel_kg"] == pytest.approx(r["bbs"]["total_weight_kg"], abs=0.05) and q["length_m"] == 3.3
    assert all(i["cutting_length_mm"] % 5 == 0 for i in r["bbs"]["items"])


def test_flags():
    base = _flags(design_open_well_stair(OpenWellStairInput()))
    assert any(m.startswith("Design the beams at the floors for flight 1's R_A = 25.06 kN/m") for m in base)
    assert not any(m.startswith("2R + T") or "embedded" in m or "closer than 100 mm" in m for m in base)
    assert any(m.startswith("2R + T = 450 mm") for m in _flags(design_open_well_stair(OpenWellStairInput(floor_height_mm=2000, tread_mm=250))))
    assert any("embedded at least 110 mm" in m for m in _flags(design_open_well_stair(OpenWellStairInput(sides_built_in="outer"))))


def test_outputs():
    r = design_open_well_stair(OpenWellStairInput(sides_built_in="outer"))
    views = r["drawing"]["views"]
    assert [v["id"] for v in views] == ["plan", "section_1", "section_2", "section_3"]
    assert [v["title"] for v in views][1:] == ["Section along flight 1, up to landing 1", "Section along flight 2, between the landings",
                                               "Section along flight 3, from landing 2"]
    texts = [i["text"] for i in views[2]["items"] if i["t"] == "text"]
    f1, f3 = r["data"]["flights"][0], r["data"]["flights"][2]  # the other flights' bars, end on in the landings
    assert texts == [f"T{f1['dia']} @ {f1['spacing']:.0f} across,", "flight 1's", f"T{f3['dia']} @ {f3['spacing']:.0f} across,", "flight 3's"]
    titles = [s["title"] for s in r["sheet"]["sections"]]
    assert titles[:3] == ["1. Materials and durability", "2. The stair", "3. Flight 1: geometry and effective span"]
    assert titles[-1] == "24. The quarter landings: the flights' bars crossing"
    ids = [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"]
    assert len(ids) == len(set(ids)) and ids[:2] == ["grade", "cover"] and all(i.startswith(("f1_", "f2_", "f3_", "l1_", "l2_")) for i in ids[2:])
    json.dumps(r, allow_nan=False)
    for s in r["sheet"]["sections"]:
        for i in s["items"]:
            assert i["ref"], i


def test_sweep_never_breaks_and_ok_results_are_self_consistent():
    grid = itertools.product(((3000, 20, 4), (3000, 22, 2), (3600, 24, 6)), ("none", "outer"), (1000, 1500), ((25, 415), (30, 500)), (3.0, 5.0))
    n = 0
    for (height, risers, n2), sides, width, (fck, fy), live in grid:
        r = design_open_well_stair(OpenWellStairInput(floor_height_mm=height, risers=risers, middle_flight_risers=n2, sides_built_in=sides,
                                                      width_mm=width, fck=fck, fy=fy, live_load_kn_m2=live))
        n += 1
        json.dumps(r, allow_nan=False)
        assert r["status"] == "ok", (height, n2, sides, width, fy, live, _failed(r))
        d = r["data"]
        assert {f["t"] for f in d["flights"]} == {d["t"]} and d["t"] % 10 == 0
        for f in d["flights"]:
            assert f["as_prov"] >= f["as_req"] - 1e-6 and 100 <= f["spacing"] <= f["s_max"] + 1e-9
            assert f["defl_ratio"] <= f["defl_allow"] + 1e-9 and f["tau_v"] <= f["k"] * f["tau_c"] + 1e-9
        for x in d["landings"]:
            assert x["m_in"] <= x["mr"] + 1e-9 and x["as_min"] <= x["as_dist"] and x["s_dist"] <= x["s_max_dist"]
            assert x["m"][x["outer"] - x["landing"]] >= x["m"][x["inner"] - x["landing"]]
        assert r["quantities"]["concrete_m3"] > 0 and r["bbs"]["total_weight_kg"] > 0
    assert n == 48
    for flights, (height, risers), sides, width, live in itertools.product((2, 4), ((3000, 20), (3600, 24)), ("none", "outer"), (1000, 1500),
                                                                           (3.0, 5.0)):
        r = design_open_well_stair(OpenWellStairInput(flights=flights, floor_height_mm=height, risers=risers, sides_built_in=sides,
                                                      width_mm=width, live_load_kn_m2=live))
        json.dumps(r, allow_nan=False)
        assert r["status"] == "ok", (flights, height, sides, width, live, _failed(r))
        d = r["data"]
        assert len(d["flights"]) == flights and len(d["landings"]) == flights - 1 and {f["t"] for f in d["flights"]} == {d["t"]}
        assert sum(d["risers_of_flights"]) == risers and len(r["drawing"]["views"]) == flights + 1
