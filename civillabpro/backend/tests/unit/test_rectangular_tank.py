"""RCC rectangular water tank to IS 3370 (STR-024): the worked example, the cases and their loads, the earth at rest, the points'
cut, symmetry, the long wall's middle as a beam, the groundwater, a hinged base and an open tank, refusals and the stop, failing
walls, the outputs, the hint for taking the plan from a service reservoir, the detailing's helpers, and a sweep."""

import json
import math
import random
from unittest import mock

import pytest
from pydantic import ValidationError

from app.modules.structural.domain import rectangular_tank as rt
from app.modules.structural.domain import rectangular_tank_detailing as det
from app.modules.structural.domain import tank_sections as ts
from app.modules.structural.domain.rectangular_tank import RectangularTankInput, design_rectangular_tank

SMALL = dict(compartments=1, width_m=6.0, length_m=8.0, floor_level_m=100.0, fsl_m=103.5, top_level_m=104.0, ground_m=100.5,
             wall_mm=300, floor_mm=350, plan_source="")


def _failed(r):
    return sorted(i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check" and not i["ok"])


def _ids(r):
    return [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"]


def _steps(r):
    return [i for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "step"]


def test_worked_example():
    r = design_rectangular_tank(RectangularTankInput())
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == len(_ids(r)) == 95
    g = d["geometry"]
    assert (g["n"], g["H"], g["hw"], g["he"], g["hg"]) == (2, pytest.approx(5.1), pytest.approx(4.8), pytest.approx(0.8), None)
    assert g["xc"] == pytest.approx(2 * 21.8 + 0.4 + 0.45) and g["yc"] == pytest.approx(32.7 + 0.45)
    assert g["junctions"] == [pytest.approx(0.225 + 21.8 + 0.2)]
    assert d["cases"] == ["All compartments full", "Compartment 1 full, the others empty", "Compartment 2 full, the others empty",
                          "Empty, the earth outside"]
    assert d["top"] == "hinged" and d["m"] == pytest.approx(2e5 / (5000 * math.sqrt(30) / 2)) and d["small"] is False
    w = d["walls"]
    bars = {(gr, k): (v["dia"], v["spacing"]) for gr, wd in w.items() for k, v in wd.items() if isinstance(v, dict)}
    assert bars[("side", "vertical_inner")] == (16, 220) and bars[("side", "vertical_outer")] == (16, 250)
    assert bars[("dividing", "vertical_each")] == (16, 180) and bars[("dividing", "horizontal_each")] == (12, 160)
    assert w["side"]["least"] == pytest.approx(0.0035 * 225 * 1000) and w["dividing"]["least"] == pytest.approx(0.0035 * 200 * 1000)
    fl = d["floor"]
    assert (fl["top"]["dia"], fl["top"]["spacing"], fl["bottom"]["dia"], fl["bottom"]["spacing"]) == (16, 250, 10, 220)
    assert fl["zones"] == [225, 100] and fl["edge"]["outer_top"]["extra"] == {"dia": 10, "spacing": 250}
    assert d["volume"] == pytest.approx(2 * 21.8 * 32.7 * 4.8, abs=1e-3) and d["flotation"] is None
    assert 0 < d["widest"] <= 0.2 and d["tie"] > 0 and d["q_net"] < 150
    labels = [k["label"] for k in r["key_results"]]  # the six short ones first: they head the workspace
    assert labels[:6] == ["Compartments", "Liquid held", "Walls / dividing / floor", "Widest crack", "Net pressure on the ground", "Steel"]
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Compartments"] == "2, 21.8 x 32.7 m" and kr["Walls / dividing / floor"] == "450 / 400 / 450"
    assert kr["Side walls, vertical bars (inner / outer)"] == "T16 @ 220 / T16 @ 250"
    assert kr["Floor mesh (top / bottom)"] == "T16 @ 250 / T10 @ 220" and kr["Widest crack"] == round(d["widest"], 3)
    flags = [f["message"] for f in r["sheet"]["flags"]]
    assert any(f.startswith("The roof slab holds the walls' tops") and f"{1.5 * d['tie']:.1f} kN/m" in f for f in flags)


def test_cases_and_their_loads():
    g = rt.geometry(RectangularTankInput(compartments=3, ground_m=605.2))
    cases = rt.cases_of(RectangularTankInput(compartments=3, ground_m=605.2), g)
    assert [c.name for c in cases] == ["All compartments full"] + [f"Compartment {k} full, the others empty" for k in (1, 2, 3)] + \
        [f"Compartment {k} empty, the others full" for k in (1, 2, 3)]
    water = rt.water_pressure(9.81, g.hw)
    assert g.hw == pytest.approx(4.8) and water == ((0.0, 9.81 * g.hw), (g.hw, 0.0))
    full = cases[0].loads
    assert full[(0, 0)] == full[(0, 2)] == full[(2, 0)] == full[1] == full[3] == water and 4 not in full and 5 not in full
    middle = cases[2].loads  # compartment 2 alone: its dividing walls pushed outward from it, its parts of the side walls loaded
    assert set(middle) == {(0, 1), (2, 1), 4, 5} and middle[5] == water and middle[4] == tuple((y, -v) for y, v in water)
    assert cases[0].water == (0, 1, 2) and cases[4].water == (1, 2) and cases[5].water == (0, 2) and not any(c.earth for c in cases)
    one = rt.cases_of(RectangularTankInput(compartments=1, ground_m=605.2), rt.geometry(RectangularTankInput(compartments=1, ground_m=605.2)))
    assert [c.name for c in one] == ["Full"]


def test_earth_at_rest_with_the_groundwater_and_a_surcharge():
    inp = RectangularTankInput(ground_m=607.0, groundwater_m=606.0, surcharge_kn_m2=10.0, phi_deg=30.0)
    g = rt.geometry(inp)
    pts, k0 = rt.earth_pressure(inp, g)
    he, hg = 607.0 - 605.2, 606.0 - 605.2
    assert k0 == pytest.approx(0.5) and g.he == pytest.approx(he) and g.hg == pytest.approx(hg)
    assert pts[0][1] == pytest.approx(-(0.5 * (18 * (he - hg) + (20 - 9.81) * hg + 10) + 9.81 * hg))
    assert pts[1] == (pytest.approx(hg), pytest.approx(-0.5 * (18 * (he - hg) + 10)))
    assert pts[2] == (pytest.approx(he), pytest.approx(-5.0)) and pts[3] == (pytest.approx(he), 0.0)
    assert rt.earth_pressure(RectangularTankInput(ground_m=605.0), rt.geometry(RectangularTankInput(ground_m=605.0)))[0] == ()
    # the groundwater weighs as water, whatever the liquid held
    heavy = RectangularTankInput(ground_m=607.0, groundwater_m=606.0, liquid_kn_m3=12.0)
    assert rt.earth_pressure(heavy, rt.geometry(heavy))[0][0][1] == pytest.approx(-(0.5 * (18 * (he - hg) + (20 - 9.81) * hg) + 9.81 * hg))


def test_the_points_cut_to_those_that_can_govern():
    pts = [rt.Point(m, n, 0, 0, 0.0, 0.0) for m, n in ((5, 0), (4, 2), (3, 1), (2, 3), (5, 1), (1, 3))]
    assert [(p.m, p.n) for p in ts.pareto(pts)] == [(5, 1), (4, 2), (2, 3)]
    assert ts.pareto([]) == [] and ts.governing([]) == []
    # with the points of most moment for no more tension, which govern the moment about the bars, M - N e
    assert [(p.m, p.n) for p in ts.governing(pts)] == [(5, 1), (4, 2), (2, 3), (5, 0)]
    rng = random.Random(3370)
    for _ in range(200):
        cloud = [rt.Point(rng.uniform(-50, 50), rng.choice([0.0, rng.uniform(0, 300)]), 0, 0, 0.0, 0.0) for _ in range(rng.randint(1, 40))]
        kept = ts.governing(cloud)
        assert all(p in cloud for p in kept) and len(kept) == len({(p.m, p.n) for p in kept})
        assert ts.pareto(kept) == ts.pareto(cloud)
        for e in (0.0, 0.05, 0.15, 0.3, 1.0):
            assert max(p.m - p.n * e for p in kept) == pytest.approx(max(p.m - p.n * e for p in cloud), abs=1e-6)


def test_a_square_tank_is_symmetric():
    r = design_rectangular_tank(RectangularTankInput(**dict(SMALL, width_m=7.7, length_m=7.7, roof="tied")))
    assert r["status"] == "ok"
    side, end = (row for row in r["data"]["table"] if row[0] == "Full")
    assert side[2:] == pytest.approx(end[2:], rel=1e-9, abs=1e-9)
    w = r["data"]["walls"]
    for k in ("vertical_inner", "vertical_outer", "horizontal_inner", "horizontal_outer"):
        assert (w["side"][k]["dia"], w["side"][k]["spacing"]) == (w["end"][k]["dia"], w["end"][k]["spacing"])


def test_the_middle_of_a_long_open_wall_is_a_cantilever():
    r = design_rectangular_tank(RectangularTankInput(**dict(SMALL, width_m=40.0, length_m=4.0, fsl_m=101.8, top_level_m=102.0, ground_m=100.0,
                                                            wall_mm=250, floor_mm=300, roof="none")))
    d = r["data"]
    my = d["profiles"]["side"]["my"]
    assert d["top"] == "free" and my[0][0] == pytest.approx(-9.81 * 1.8 ** 3 / 6, rel=1e-3) and my[-1] == [0.0, 2.0]
    mid = min(d["along"]["mx"], key=lambda q: abs(q[0] - d["profiles"]["side"]["x"]))
    assert mid[1] / next(m for m, y in my if y == d["along"]["y"]) == pytest.approx(ts.NU, abs=2e-3)
    assert d["shears"]["base_side_inner"]["v"] == pytest.approx(9.81 * 1.8 ** 2 / 2, rel=0.015)
    assert not any(s["title"].startswith("The greatest pull") for s in _steps(r))
    assert not any(f["message"].startswith("The roof slab") for f in r["sheet"]["flags"])


def test_groundwater_uplift_and_flotation():
    r = design_rectangular_tank(RectangularTankInput(compartments=3, length_m=20, width_m=12, floor_level_m=100, fsl_m=104, top_level_m=104.5,
                                                     ground_m=101, groundwater_m=100.8, roof="none", wall_mm=400, dividing_mm=350,
                                                     floor_mm=400, plan_source=""))
    d = r["data"]
    assert r["status"] == "not_ok" and _failed(r) == ["floor_uplift"]
    assert d["geometry"]["uplift"] == pytest.approx(1.2) and d["geometry"]["hg"] == pytest.approx(0.8)
    up = next(i for s in r["sheet"]["sections"] for i in s["items"] if i.get("id") == "floor_uplift")
    assert up["lhs"] == pytest.approx(25 * 0.4 / (9.81 * 1.2), abs=1e-6) and up["rhs"] == 1.2
    w = d["weights"]
    assert d["flotation"] == pytest.approx((w["walls"] + w["floor"] + w["roof"] + w["earth"]) / (9.81 * 1.2 * w["area"]), rel=1e-5)
    assert d["flotation"] > 1.2 and "flotation" in _ids(r)
    assert d["cases"][-1] == "Empty, the earth outside with the groundwater"
    flags = [f["message"] for f in r["sheet"]["flags"] if f["level"] == "warning"]
    assert flags == [next(f for f in flags if f.startswith("The groundwater's uplift on the floor exceeds its own weight"))]
    assert {k["label"] for k in r["key_results"]} >= {"Against flotation", "Net pressure on the ground"}


def test_a_hinged_base_and_a_roof_resting_on_the_walls():
    hinged = design_rectangular_tank(RectangularTankInput(**dict(SMALL, base="hinged", roof="tied")))
    d = hinged["data"]
    assert hinged["status"] == "ok" and d["top"] == "hinged"
    assert all(abs(d["profiles"][gr]["my"][0][0]) < 1e-9 for gr in ("side", "end"))  # a hinge carries no moment
    resting = design_rectangular_tank(RectangularTankInput(**dict(SMALL, roof="resting")))
    assert resting["data"]["top"] == "free" and resting["data"]["tie"] == 0.0
    assert resting["data"]["weights"]["roof"] == pytest.approx(6.6 * 8.6 * (0.2 * 25 + 1.5))
    assert design_rectangular_tank(RectangularTankInput(**dict(SMALL, roof="none")))["data"]["weights"]["roof"] == 0.0


def test_refusals():
    for kw, msg in ((dict(fsl_m=610.5), "The full supply level must lie above the floor"),
                    (dict(top_level_m=616.0, fsl_m=615.0), "The walls must be 1 m to 10 m high"),
                    (dict(top_level_m=606.0, fsl_m=605.9), "The walls must be 1 m to 10 m high"),
                    (dict(ground_m=604.0), "The tank rests on the ground"),
                    (dict(ground_m=611.0), "The ground cannot be above the top of the walls"),
                    (dict(groundwater_m=606.5), "The groundwater cannot be above the ground outside"),
                    (dict(groundwater_m=605.5, soil_sat_kn_m3=17.0), "The saturated unit weight of the soil cannot be less"),
                    (dict(compartments=5), "less than or equal to 4"), (dict(wall_mm=150), "greater than or equal to 200")):
        with pytest.raises(ValidationError, match=msg):
            RectangularTankInput(**kw)


def test_a_failure_of_the_plates_stops_the_engine():
    with mock.patch.object(rt.pl, "Analysis", side_effect=ValueError("The plates need a height and at least one element up it.")):
        r = design_rectangular_tank(RectangularTankInput(**SMALL))
    assert r["status"] == "stopped" and r["stop_message"].startswith("The plates need a height")
    assert r["bbs"] is None and r["drawing"] is None and r["data"] == {} and r["sheet"]["flags"][-1]["level"] == "error"
    json.dumps(r, allow_nan=False)


def test_walls_too_thin_fail_with_a_warning():
    r = design_rectangular_tank(RectangularTankInput(wall_mm=200, dividing_mm=200))
    assert r["status"] == "not_ok"
    warnings = [f["message"] for f in r["sheet"]["flags"] if f["level"] == "warning"]
    failing = {k for k, fd in ((f"{gr}_{k}", fd) for gr, wd in r["data"]["walls"].items() for k, fd in wd.items() if isinstance(fd, dict))
               if not fd["ok"]}
    assert failing and len(warnings) >= len(failing)
    assert all(" do not pass even at T" in f and f.endswith("thicken the walls or raise the concrete's grade.") for f in warnings[:len(failing)])
    assert set(_failed(r)) <= {i for i in _ids(r)} and _failed(r)


def test_outputs():
    r = design_rectangular_tank(RectangularTankInput(**SMALL))
    json.dumps(r, allow_nan=False)
    assert r["element_type"] == "rectangular_tank" and r["engine_version"] == rt.ENGINE_VERSION
    for s in r["sheet"]["sections"]:
        for i in s["items"]:
            assert i["ref"], i
    assert [s["title"].split(".")[0] for s in r["sheet"]["sections"]] == ["1", "2", "3", "4", "5", "6", "8", "9"]
    items = r["bbs"]["items"]
    assert [i["mark"] for i in items] == list("abcdefghijklmn")[: len(items)] and len(items) >= 12
    assert r["bbs"]["total_weight_kg"] == pytest.approx(sum(i["weight_kg"] for i in items), abs=0.05)
    q = r["quantities"]
    assert q["steel_kg"] == pytest.approx(r["bbs"]["total_weight_kg"], abs=0.05) and q["length_m"] == 6.6  # outside, across the compartments
    assert q["walls_concrete_m3"] == pytest.approx((6.6 * 8.6 - 6 * 8) * 4.0, abs=1e-3)  # from the floor to the walls' top
    assert q["floor_concrete_m3"] == pytest.approx(7.2 * 9.2 * 0.35, abs=1e-3)
    assert q["concrete_m3"] == pytest.approx(q["walls_concrete_m3"] + q["floor_concrete_m3"], abs=2e-3)
    assert q["formwork_m2"] == pytest.approx(2 * 14 * 4.0 + 2 * 15.2 * 4.0 + 2 * 16.4 * 0.35, abs=1e-3)
    assert q["excavation_m3"] > 0 and len(q["basis"]) >= 2
    assert [v["id"] for v in r["drawing"]["views"]] == ["plan", "section_aa", "side_foot", "end_foot"]
    layers = {it["layer"] for v in r["drawing"]["views"] for it in v["items"] if "layer" in it}
    assert {"concrete", "rebar", "dimension", "text"} <= layers
    assert [c["id"] for c in r["charts"]] == ["vertical", "horizontal"]
    vertical = r["charts"][0]
    # at their middles, along the centre lines 6.3 m and 8.3 m long between the corners; the moments at the foot negative
    assert [s["name"] for s in vertical["series"]] == ["Side walls", "End walls"]
    assert vertical["note"].startswith("Every compartment full: the side walls 3.15 m along and the end walls 4.15 m along. The moment")
    assert vertical["x"]["from_zero"] is False and min(x for s in vertical["series"] for x, _ in s["points"]) < 0
    # the middles of long walls bend alike, as propped cantilevers: one line, for every wall it stands for, hides no other
    long = design_rectangular_tank(RectangularTankInput())["charts"][0]
    assert [s["name"] for s in long["series"]] == ["Side, end and dividing walls"]
    assert long["note"] == ("Every compartment full, the dividing walls with compartment 1 full alone: the side walls 11.11 m along, the end "
                            "walls 16.57 m along and the dividing walls 16.57 m along. The moment at the base is the floor's, the top held "
                            "by the roof. Walls whose moments agree within 1 per cent at every height are drawn as one line.")
    assert not vertical["note"].endswith("drawn as one line.")
    two = design_rectangular_tank(RectangularTankInput(**dict(SMALL, compartments=2, dividing_mm=250)))
    assert [v["id"] for v in two["drawing"]["views"]][-1] == "dividing_foot"
    assert two["charts"][0]["note"].startswith("Every compartment full, the dividing walls with compartment 1 full alone: the side walls")
    reinf = r["reinforcement"]
    assert reinf["x_out"] == pytest.approx(6600) and reinf["walls"]["side"]["vertical_inner"]["ld"] == pytest.approx(
        rt.is456.development_length(reinf["walls"]["side"]["vertical_inner"]["dia"], 30, 500), abs=0.05)


def test_the_hint_for_taking_the_plan_from_a_service_reservoir():
    hint = RectangularTankInput.model_json_schema()["properties"]["plan_source"]["import_from"]
    assert hint["element_type"] == "service_reservoir" and hint["only"] == {"shape": ["rectangular"], "kind": ["gsr", "sump"]}
    assert set(hint["fields"]) == {"compartments", "length_m", "width_m", "floor_level_m", "fsl_m", "top_level_m", "ground_m"}
    assert hint["only_why"].startswith("it is circular or elevated")


def test_detailing_helpers():
    assert det.count(1000, 45, 16, 200) == math.floor((1000 - 90 - 16) / 200) + 1 == 5 and det.count(100, 45, 16, 200) == 2
    assert det.lap(16, 30, 500) == pytest.approx(max(2 * 16 * 0.87 * 500 / (4 * 1.5 * 1.6), 30 * 16))
    assert det.lapped(11000, 1450) == (11000, 0)
    assert det.lapped(30000, 1450) == (30000 + 2 * 1450, 2)  # three bars of 12 m reach 33.1 m less the laps' overlap
    assert det.lapped(12000 + 10550 + 1, 1450) == (12000 + 10550 + 1 + 2 * 1450, 2)


@pytest.mark.parametrize("n, roof, base, crack", [(1, "tied", "fixed", "normal"), (2, "none", "fixed", "tight"), (3, "resting", "hinged", "normal")])
def test_sweep_never_breaks_and_ok_results_are_self_consistent(n, roof, base, crack):
    inp = RectangularTankInput(**dict(SMALL, compartments=n, roof=roof, base=base, crack=crack, dividing_mm=300, wall_mm=350, floor_mm=400))
    r = design_rectangular_tank(inp)
    json.dumps(r, allow_nan=False)
    assert r["status"] in ("ok", "not_ok")
    limit = 0.2 if crack == "normal" else 0.1
    for wd in r["data"]["walls"].values():
        for k, fd in wd.items():
            if not isinstance(fd, dict) or not fd["ok"]:
                continue
            assert fd["area"] >= max(fd["req"], fd["least"]) - 1e-6 and fd["width"] <= limit + 1e-9 and fd["fs"] <= 0.8 * inp.fy + 1e-6, k
            assert fd["spacing"] <= min(300, 3 * fd["depth"]) + 1e-9 and fd["dia"] <= wd["t"] / 8
    assert r["checks_passed"] + len(_failed(r)) == r["checks_total"] == len(_ids(r)) == len(set(_ids(r)))
    # all full; each compartment full alone; each emptied of three or more; and the empty tank with the earth 0.5 m high
    assert len(r["data"]["cases"]) == 1 + (n if n > 1 else 0) + (n if n > 2 else 0) + 1
