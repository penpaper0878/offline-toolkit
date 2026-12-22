"""RCC stair spanning across (STR-055): each step between walls or cantilevered from one side, the section designed, the bars a step,
the search for the waist, the anchorage, the sheet and flags, validation and stops, and the outputs."""

import itertools
import json
import math

import pytest
from pydantic import ValidationError

from app.modules.structural.domain import stair_across as sa
from app.modules.structural.domain.stair_across import StairAcrossInput, design_stair_across

S = math.hypot(150, 300)
COS = 300 / S


def _failed(r):
    return [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check" and not i["ok"]]


def _flags(r):
    return [f["message"] for f in r["sheet"]["flags"]]


def test_worked_example_between_walls():
    r = design_stair_across(StairAcrossInput())
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == 10
    area = 150 * 300 / 2 + 80 * S
    wu = 1.5 * (25 * area / 1e6 + 1.0 * 0.3 + 3.0 * 0.3)
    assert (d["t"], d["dia"], d["n"], d["n_max"], d["cover"]) == (80, 8, 3, 4, 30)
    assert d["s"] == pytest.approx(S) and d["area_step"] == pytest.approx(area, abs=1e-3) and d["D"] == 80
    assert d["wu"] == pytest.approx(wu) and d["wp"] == pytest.approx(wu * COS)
    # the waist alone, its bars at the soffit: d = 80 - 30 - 4; L = min(1200 + 46, 1200 + 230)
    assert d["d"] == 46 and d["L"] == 1246
    assert d["mu"] == pytest.approx(wu * COS * 1.246 ** 2 / 8) and d["vu"] == pytest.approx(wu * COS * (0.6 - 0.046))
    assert d["mu"] == pytest.approx(0.6336, abs=1e-4)
    assert d["spacing"] == pytest.approx(S / 3) and d["s_max"] == 138 and d["area"] == pytest.approx(3 * math.pi * 16)
    assert d["as_min"] == pytest.approx(0.0012 * S * 80) and d["k"] == 1.3
    assert (d["bend"], d["leg"], d["straight"]) == (False, 0, 200) and d["need"] == pytest.approx(d["ld"] / 3)
    rx = d["reactions"]
    assert rx["vu"] == pytest.approx(wu * 1.2 / 2 * 1000 / 300) and rx["mu"] == 0
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Waist"] == 80 and kr["Main bars"] == "3-T8 a step" and kr["Span"] == 1246 and kr["On each support"] == 7.3
    assert kr["Steel"] == r["quantities"]["steel_kg"] and kr["Concrete"] == r["quantities"]["concrete_m3"]


def test_distribution_bars():
    d = design_stair_across(StairAcrossInput())["data"]["dist"]
    # 0.12 percent of the 80 mm waist a metre, 96 mm2/m; T8 at 1000 x 50.27 / 96 = 523 -> within 5 x (80 - 30 - 8 - 4) = 190
    assert (d["dia"], d["req"], d["d"], d["s_max"], d["s"]) == (8, 96.0, 38.0, 190.0, 190.0)


def test_cantilever_by_hand():
    r = design_stair_across(StairAcrossInput(support="cantilever"))
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == []
    mean = 80 + 150 * COS / 2
    assert d["D"] == pytest.approx(mean) and d["mean"] == pytest.approx(mean)
    # the bars' centroid mid-tread, 34 mm below the tread: square to the slope 34 cos theta
    assert d["d"] == pytest.approx(mean - 34 * COS)
    assert d["L"] == pytest.approx(1200 + d["d"] / 2)
    assert d["mu"] == pytest.approx(d["wp"] * (d["L"] / 1000) ** 2 / 2) and d["vu"] == pytest.approx(d["wp"] * 1.2)
    assert (d["dia"], d["n"], d["n_max"]) == (8, 2, 4) and d["s_max"] == 300
    # into the wall to its far face less the cover, bent down: 230 - 30 - (32 + 8) to the bend, the leg 12 x 8 -> 100
    assert d["straight"] == 160 and d["leg"] == 100 and d["anchor"] == 160 + 64 + 100 and d["bend"] is True
    assert d["need"] == pytest.approx(d["ld"] * d["as_flex"] / d["area"])
    assert d["allow"] == pytest.approx(7 * d["kt"])
    rx = d["reactions"]
    assert rx["vu"] == pytest.approx(d["wu"] * 1.2 * 1000 / 300) and rx["mu"] == pytest.approx(d["wu"] * 1.44 / 2 * 1000 / 300)
    sheet = {i.get("id") or i["title"]: i for s in r["sheet"]["sections"] for i in s["items"]}
    assert sheet["anchorage"]["ref"].endswith("Cl. 26.2.1, 26.2.2.1(b)")
    assert any("cantilevers from the wall or beam" in m for m in _flags(r))


def test_bars_a_step_are_limited_by_their_clear_spacing():
    # 200 mm treads, 40 mm aggregate: under a tread T10 needs 10 + 45 apart, three fit; the first 35 mm clear of the riser allows two;
    # T8 needs 53 apart, three fit, and 34 mm clear of the riser, two; with 20 mm cover, three
    inp = StairAcrossInput(support="cantilever", tread_mm=200, riser_mm=175, max_aggregate_mm=40, width_mm=1800, live_load_kn_m2=5)
    st = sa.Step(175, 200, 100)
    assert sa.bar_limit(inp, st, 30, 10) == 2 and sa.bar_limit(inp, st, 30, 8) == 2 and sa.bar_limit(inp, st, 20, 8) == 3
    walls = StairAcrossInput(max_aggregate_mm=40)
    assert sa.bar_limit(walls, sa.Step(150, 300, 100), 30, 16) == 4 and sa.bar_limit(walls, sa.Step(100, 200, 100), 30, 16) == 3
    r = design_stair_across(inp)
    assert r["status"] == "ok" and (r["data"]["n"], r["data"]["n_max"]) == (2, 2)
    step = next(i for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "step" and i["eq"] == "A_s,prov")
    assert "at most 2 (the clear spacing of Cl. 26.3.2, and the first bar clear of the riser below by the cover)" in step["title"]


def test_the_least_waist_and_bar():
    inp = StairAcrossInput(width_mm=2500)
    r = design_stair_across(inp)
    d = r["data"]
    assert (d["t"], d["dia"], d["n"]) == (110, 10, 4)
    assert not sa.trial(inp, 110, 8).passes() and all(not sa.trial(inp, 100, dia).passes() for dia in sa.BAR_DIAMETERS)
    # more bars a step for the deflection: four T10 where the area alone needs two
    assert math.ceil(d["as_req"] / (math.pi * 25)) < d["n"]
    step = next(i for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "step" and i["eq"] == "A_s,prov")
    assert "and more for the deflection" in step["title"]
    entered = design_stair_across(StairAcrossInput(waist_mm=120))
    assert entered["status"] == "ok" and entered["data"]["t"] == 120
    t12 = design_stair_across(StairAcrossInput(bar_dia_mm=12))
    assert (t12["data"]["t"], t12["data"]["dia"]) == (100, 12)  # phi <= t / 8 needs 96 mm


def test_bars_bent_up_into_narrow_walls():
    d = design_stair_across(StairAcrossInput(support_width_mm=120))["data"]
    # 120 - 30 = 90 < L_d / 3 = 107: bent up, 90 - (32 + 8) + 64 = 114
    assert d["bend"] is True and d["straight"] == 90 and d["anchor"] == pytest.approx(114) and d["need"] == pytest.approx(d["ld"] / 3)


def test_validation_and_stops():
    with pytest.raises(ValidationError, match="cantilevered step may be at most 2000 mm"):
        StairAcrossInput(support="cantilever", width_mm=2100)
    with pytest.raises(ValidationError):
        StairAcrossInput(risers=1)
    narrow = design_stair_across(StairAcrossInput(support_width_mm=100))
    assert narrow["status"] == "stopped" and narrow["stop_message"].startswith("No waist up to 250 mm passes with bars of 8 to 16 mm")
    assert "widen the supports" in narrow["stop_message"] and narrow["bbs"] is None and narrow["sheet"]["flags"][-1]["level"] == "error"
    thin = design_stair_across(StairAcrossInput(support="cantilever", waist_mm=60, width_mm=2000, live_load_kn_m2=20))
    assert thin["status"] == "stopped" and thin["stop_message"].startswith("The waist entered needs compression steel")
    fails = design_stair_across(StairAcrossInput(waist_mm=60))
    assert fails["status"] == "not_ok" and _failed(fails) == ["spacing", "bar_size", "deflection"]
    assert any(m.startswith("The waist entered fails a check") for m in _flags(fails))


def test_flags():
    assert any(m.startswith("2R + T = 490 mm") for m in _flags(design_stair_across(StairAcrossInput(riser_mm=120, tread_mm=250))))
    base = _flags(design_stair_across(StairAcrossInput()))
    assert not any(m.startswith("2R + T") for m in base) and any("the waist alone is designed" in m for m in base)
    assert design_stair_across(StairAcrossInput(exposure="severe"))["status"] == "not_ok"


def test_schedule_quantities_and_drawing():
    walls = design_stair_across(StairAcrossInput())
    a, b = walls["bbs"]["items"]
    assert (a["dia"], a["count"], a["dims"], a["cutting_length_mm"]) == (8, 27, {"A": 1600}, 1600)
    assert (b["dia"], b["count"], b["cutting_length_mm"]) == (8, 6, 2960)  # 9 x 335.4 - 60, rounded up to 5
    q = walls["quantities"]
    assert q["concrete_m3"] == round(9 * (22500 + 80 * S) * 1200e-9, 3) and q["length_m"] == 2.7
    assert q["formwork_m2"] == round((9 * S * 1200 + 9 * 150 * 1200) * 1e-6, 3)
    assert [v["id"] for v in walls["drawing"]["views"]] == ["along", "across"]
    cant = design_stair_across(StairAcrossInput(support="cantilever"))
    a, b = cant["bbs"]["items"]
    assert (a["count"], a["dims"], a["cutting_length_mm"]) == (18, {"A": 1370, "B": 100}, 1455)
    # the profile bar: 9 (300 + 150) less 42 under the bars, 34 behind the first riser and 30 at the top; 17 bends of 90 deg
    assert b["cutting_length_mm"] == math.ceil((9 * 450 - 42 - 34 - 30 - 2 * 8 * 17) / 5) * 5 and b["shape"] == "bent to the steps"
    assert cant["quantities"]["formwork_m2"] == round((9 * S * 1200 + 9 * 150 * 1200 + 9 * (22500 + 80 * S)) * 1e-6, 3)
    assert any("bent down 100 mm" in n for n in cant["drawing"]["notes"])


def test_outputs():
    for support in ("walls", "cantilever"):
        r = design_stair_across(StairAcrossInput(support=support))
        titles = [s["title"] for s in r["sheet"]["sections"]]
        assert titles[0] == "1. Materials and durability" and titles[-1] == "10. On the supports" and len(titles) == 10
        ids = [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"]
        assert ids == ["grade", "cover", "mulim", "as", "spacing", "bar_size", "shear", "deflection", "anchorage", "distribution"]
        assert r["quantities"]["steel_kg"] == pytest.approx(r["bbs"]["total_weight_kg"], abs=0.05)
        assert all(i["cutting_length_mm"] % 5 == 0 for i in r["bbs"]["items"])
        json.dumps(r, allow_nan=False)
        for s in r["sheet"]["sections"]:
            for i in s["items"]:
                assert i["ref"], i


def test_sweep_never_breaks_and_ok_results_are_self_consistent():
    grid = itertools.product(("walls", "cantilever"), (900, 1500, 2000), ((150, 300), (175, 250), (120, 350)), ((25, 415), (30, 500), (25, 250)),
                             (3.0, 5.0), (3, 14))
    n = 0
    for support, width, (riser, tread), (fck, fy), live, risers in grid:
        r = design_stair_across(StairAcrossInput(support=support, width_mm=width, riser_mm=riser, tread_mm=tread, fck=fck, fy=fy,
                                                 live_load_kn_m2=live, risers=risers))
        n += 1
        json.dumps(r, allow_nan=False)
        assert r["status"] == "ok", (support, width, riser, fy, live, _failed(r))
        d = r["data"]
        assert d["t"] % 10 == 0 and 1 <= d["n"] <= d["n_max"] <= 4
        assert d["area"] >= d["as_req"] - 1e-6 and d["spacing"] <= d["s_max"] + 1e-9 and d["L"] / d["d"] <= d["allow"] + 1e-9
        assert d["tau"] <= d["tc"] + 1e-9 and d["need"] <= d["anchor"] + 1e-9 and d["mu"] <= d["mu_lim"]
        assert r["quantities"]["concrete_m3"] > 0 and r["bbs"]["total_weight_kg"] > 0
    assert n == 216
