"""Circular column engine: the worked example, the helix and ties, the orientation of the bars, stop states, validation and a sweep."""

import itertools
import json
import math

import pytest
from pydantic import ValidationError

from app.engineering import rc_section as rc
from app.engineering.rebar import bar_area, bar_unit_weight
from app.modules.structural.domain import circular_column as cc
from app.modules.structural.domain.circular_column import CircularColumnInput, design_circular_column
from app.modules.structural.domain.circular_column_detailing import helix_length


def checks(res):
    return {i["id"]: i for s in res["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"}


def test_worked_example_matches_the_hand_calculation():
    r = design_circular_column(CircularColumnInput())
    d = r["data"]
    assert r["status"] == "ok" and r["checks_passed"] == r["checks_total"]
    assert d["cover"] == 32.0  # max(Table 16 30, 40 - 8)
    assert d["ratio_x"] == d["ratio_y"] == 8.0 and not d["slender_x"] and not d["slender_y"]
    assert d["ex_min"] == pytest.approx(22.2)  # 3600/500 + 450/30
    assert (d["case1_mx"], d["case1_my"]) == (110, 70) == (d["case2_mx"], d["case2_my"])  # Pu e_min = 39.96 below both
    assert d["case1_mu"] == pytest.approx(math.hypot(110, 70))
    assert d["core"] == 386.0 and d["pitch"] == 60.0
    ag, ak = math.pi * 450**2 / 4, math.pi * 386**2 / 4
    assert d["rho_req"] == pytest.approx(0.36 * (ag / ak - 1) * 25 / 415, rel=1e-6)
    assert d["helix_pitch_req"] == pytest.approx(bar_area(8) * math.pi * 378 / (ak * d["rho_req"]), rel=1e-6)  # 65.5
    assert r["reinforcement"]["main"]["label"] == "14-T16" and d["radius"] == 450 / 2 - 32 - 8 - 8
    assert d["angle_deg"] == pytest.approx(180 / 14, abs=1e-4)  # the weaker orientation: bars either side of the plane of bending
    assert d["mu1"] == pytest.approx(132.2, abs=0.2) and d["ratio_case1"] == pytest.approx(130.38 / d["mu1"], rel=1e-4)


def test_every_lighter_ring_fails():
    inp = CircularColumnInput()
    cover = cc.effective_cover(inp)
    lat = cc.lateral_design(inp, cover)
    gx, gy = cc.axes(inp)
    rings = cc.candidates(inp, cover, lat)
    chosen = next(i for i, ring in enumerate(rings) if cc.evaluate(inp, ring, gx, gy, lat).ok)
    assert rings[chosen].label() == "14-T16" and chosen > 0
    for ring in rings[:chosen]:
        assert not cc.evaluate(inp, ring, gx, gy, lat).ok


def test_capacity_is_the_least_over_the_orientations_and_p_b_the_largest():
    inp = CircularColumnInput(lateral="ties", unsupported_length_mm=9000, pu_kn=900, mux_knm=40, mux_other_knm=20, muy_knm=20, muy_other_knm=10)
    gx, gy = cc.axes(inp)
    lat = cc.lateral_design(inp, cc.effective_cover(inp))
    ring = cc.Ring(16, 7, 450 / 2 - 32 - 8 - 8)
    cap = cc.evaluate(inp, ring, gx, gy, lat)
    shape = rc.Circle(450)
    ms = [rc.section_at_axial_load(shape, ring.layers(450, a), 25, 500, 900e3).m / 1e6 for a in ring.angles()]
    pbs = [rc.section_balanced(shape, ring.layers(450, a), 25, 500).p / 1e3 for a in ring.angles()]
    assert cap.mu1 == pytest.approx(min(ms)) and cap.pb == pytest.approx(max(pbs))
    assert max(ms) / min(ms) > 1.01  # seven bars: the orientation matters by more than a percent
    assert ring.angles() == pytest.approx([0, math.pi / 28, math.pi / 14, 3 * math.pi / 28, math.pi / 7])


def test_bars_are_equally_spaced_on_the_circle():
    ring = cc.Ring(16, 8, 177.0)
    layers = ring.layers(450, 0.0)
    assert layers[0].y == pytest.approx(225 - 177) and layers[-1].y == pytest.approx(225 + 177)
    assert sum(layer.area for layer in layers) == pytest.approx(8 * bar_area(16))
    assert ring.arc == pytest.approx(2 * math.pi * 177 / 8) and ring.chord == pytest.approx(2 * 177 * math.sin(math.pi / 8))


def test_helix_follows_clauses_39_4_1_and_26_5_3_2_d():
    inp = CircularColumnInput(diameter_mm=600, fck=30)
    lat = cc.lateral_design(inp, 32.0)
    assert lat.core == 536 and lat.centre == 528 and lat.fy_eff == 415
    assert lat.pitch_max == min(lat.pitch_req, 75, 536 / 6) and lat.pitch == math.floor(lat.pitch_max / 5) * 5
    assert lat.rho >= lat.rho_req and lat.ok
    # the helix's grade is taken as 415 at most; a lower grade needs more helix
    assert cc.lateral_design(CircularColumnInput(helix_fy=550), 32.0).rho_req == cc.lateral_design(CircularColumnInput(helix_fy=415), 32.0).rho_req
    assert cc.lateral_design(CircularColumnInput(helix_fy=250), 32.0).pitch < cc.lateral_design(CircularColumnInput(), 32.0).pitch


def test_helix_that_cannot_meet_clause_39_4_1_fails_and_loses_the_enhancement():
    r = design_circular_column(CircularColumnInput(diameter_mm=200, fck=50, exposure="mild", pu_kn=300, mux_knm=5, mux_other_knm=0, muy_knm=0,
                                                   muy_other_knm=0, unsupported_length_mm=2000))
    c = checks(r)
    assert r["status"] == "not_ok" and not c["helix_pitch_min"]["ok"] and r["data"]["helix_ok"] is False
    assert any(f["level"] == "error" and "larger helix bar" in f["message"] for f in r["sheet"]["flags"])


def test_axially_loaded_short_column_with_a_helix_gets_1_05():
    kw = dict(pu_kn=2200, mux_knm=0, mux_other_knm=0, muy_knm=0, muy_other_knm=0, unsupported_length_mm=3000)
    helix = design_circular_column(CircularColumnInput(**kw))
    ties = design_circular_column(CircularColumnInput(lateral="ties", main_bar_dia_mm=helix["reinforcement"]["main"]["dia"], **kw))
    assert helix["data"]["axial_only"] and helix["status"] == "ok" and not helix["charts"]
    asc = helix["data"]["asc"]
    ac = math.pi * 450**2 / 4 - asc
    assert helix["data"]["pu_cap_393"] == pytest.approx(1.05 * (0.4 * 25 * ac + 0.67 * 500 * asc) / 1000, rel=1e-6)
    assert ties["data"]["axial_only"]
    # without the 1.05 the same load needs more steel
    assert ties["data"]["asc"] >= asc


def test_moments_or_slenderness_take_the_column_to_bending():
    r = design_circular_column(CircularColumnInput(diameter_mm=300, pu_kn=900, mux_knm=0, mux_other_knm=0, muy_knm=0, muy_other_knm=0,
                                                   unsupported_length_mm=3000))
    assert not r["data"]["axial_only"]  # e_min 20 > 0.05 x 300
    assert any("rather than by the axial formula" in f["message"] for f in r["sheet"]["flags"])
    s = design_circular_column(CircularColumnInput(unsupported_length_mm=6000, pu_kn=1600, mux_knm=80, mux_other_knm=-40, muy_knm=50, muy_other_knm=25))
    d = s["data"]
    assert d["slender_x"] and d["max"] == pytest.approx(1600 * 0.45 / 2000 * (6000 / 450) ** 2)
    assert d["k_x"] == pytest.approx(min((d["puz"] - 1600) / (d["puz"] - d["pb"]), 1.0), rel=1e-5)
    assert d["case1_mx"] == pytest.approx(max(max(d["mix"], 1600 * d["ex_min"] / 1000) + d["k_x"] * d["max"], 80), rel=1e-6)


def test_ties_follow_clause_26_5_3_2_c():
    r = design_circular_column(CircularColumnInput(lateral="ties"))
    c, dia = checks(r), r["reinforcement"]["main"]["dia"]
    assert r["data"]["pitch_allow"] == min(450, 16 * dia, 300) and r["data"]["pitch"] <= r["data"]["pitch_allow"]
    assert "tie_dia" in c and "helix_volume" not in c and "n_bars_helix" not in c
    assert r["reinforcement"]["lateral"]["label"].startswith("T8 circular ties @")


def test_cantilever_and_length_limits():
    r = design_circular_column(CircularColumnInput(end_x="g", end_y="g", unsupported_length_mm=3000, diameter_mm=500, pu_kn=300,
                                                   mux_knm=80, mux_other_knm=0, muy_knm=40, muy_other_knm=0))
    c = checks(r)
    assert c["l_cantilever_x"]["rhs"] == 100 * 500 and c["l_cantilever_x"]["ok"]
    long = design_circular_column(CircularColumnInput(diameter_mm=250, unsupported_length_mm=16000, pu_kn=100, mux_knm=5, mux_other_knm=0,
                                                      muy_knm=0, muy_other_knm=0))
    assert long["status"] in ("not_ok", "stopped")
    if long["status"] == "not_ok":
        assert not checks(long)["l_max"]["ok"]


def test_overloaded_column_stops_with_advice():
    r = design_circular_column(CircularColumnInput(pu_kn=8000))
    assert r["status"] == "stopped" and r["stop_message"].startswith("No ring of bars") and r["bbs"] is None


@pytest.mark.parametrize(
    "bad",
    [
        dict(mux_other_knm=-120),
        dict(muy_other_knm=71),
        dict(pu_kn=0),
        dict(diameter_mm=150),
        dict(lateral="spiral"),
        dict(lateral_dia_mm=6),
        dict(helix_fy=300),
        dict(max_steel_pct=7),
        dict(width_mm=300),
    ],
)
def test_invalid_input_is_rejected(bad):
    with pytest.raises(ValidationError):
        CircularColumnInput(**bad)


def test_schedule_quantities_and_drawing():
    r = design_circular_column(CircularColumnInput())
    items = {i["mark"]: i for i in r["bbs"]["items"]}
    lap = r["reinforcement"]["lap"]
    assert items["a"]["count"] == 14 and items["a"]["cutting_length_mm"] == math.ceil((3600 + 450 + lap) / 5) * 5
    turns, length = helix_length(378, 60, 3600)
    assert turns == 60 and length == pytest.approx(math.hypot(60 * math.pi * 378, 3600) + 3 * math.pi * 378)
    assert items["b"]["shape"] == "helix" and items["b"]["count"] == 1 and items["b"]["cutting_length_mm"] == math.ceil(length / 5) * 5
    for it in r["bbs"]["items"]:
        assert it["weight_kg"] == pytest.approx(it["count"] * it["cutting_length_mm"] / 1000 * bar_unit_weight(it["dia"]), abs=0.01)
    q = r["quantities"]
    assert q["concrete_m3"] == pytest.approx(math.pi * 0.45**2 / 4 * 3.6, abs=5e-4) and q["formwork_m2"] == pytest.approx(math.pi * 0.45 * 3.6, abs=5e-4)
    sec, elev = r["drawing"]["views"]
    bars = [i for i in sec["items"] if i["t"] == "circle" and i["layer"] == "rebar"]
    assert len(bars) == 14 and all(math.hypot(b["cx"] - 225, b["cy"] - 225) == pytest.approx(177) for b in bars)
    assert [i["r"] for i in sec["items"] if i["t"] == "circle" and i["layer"] == "stirrup"] == [189.0]
    assert any(i["t"] == "polyline" and i["layer"] == "stirrup" for i in elev["items"])
    # ties: one per pitch, as in the rectangular column
    t = design_circular_column(CircularColumnInput(lateral="ties"))
    tie = t["bbs"]["items"][1]
    assert tie["shape"].startswith("circular tie") and tie["count"] == t["bbs"]["stirrup_count"]
    assert tie["cutting_length_mm"] == math.ceil((math.pi * 378 + 2 * 80 - 48) / 5) * 5


def test_chart_shows_the_capacity_at_the_weaker_orientation_and_the_resultants():
    r = design_circular_column(CircularColumnInput())
    (chart,) = r["charts"]
    curve = chart["series"][0]["points"]
    assert [p for _, p in curve] == sorted(p for _, p in curve) and curve[0][1] == 0
    assert chart["series"][1] == {"name": "Design forces", "kind": "point", "points": [[130.38, 1800.0]], "labels": ["Cases 1 and 2"]}
    above = next(i for i, (_, p) in enumerate(curve) if p >= 1800)
    (m0, p0), (m1, p1) = curve[above - 1], curve[above]
    assert m0 + (m1 - m0) * (1800 - p0) / (p1 - p0) == pytest.approx(r["data"]["mu1"], rel=0.03)


def test_every_line_cites_a_reference_and_the_result_is_json_safe():
    for inp in (CircularColumnInput(end_x="d", end_y="d", unsupported_length_mm=4500, pu_kn=1500, mux_knm=100, mux_other_knm=-80),
                CircularColumnInput(lateral="ties", pu_kn=2000, mux_knm=0, mux_other_knm=0, muy_knm=0, muy_other_knm=0, unsupported_length_mm=3000)):
        r = design_circular_column(inp)
        for s in r["sheet"]["sections"]:
            for i in s["items"]:
                assert i["ref"], i
        text = json.dumps(r, allow_nan=False)
        assert "NaN" not in text and "Infinity" not in text


def test_sweep_never_breaks_and_ok_results_are_self_consistent():
    grid = itertools.product(
        (250, 450, 750),
        (3000, 7000),
        ("c", "d"),
        ((20, 415), (30, 500)),
        ("helix", "ties"),
        ((300, 15, 10), (1800, 100, 60), (4000, 200, 150)),
    )
    n = n_ok = 0
    for D, lu, end, (fck, fy), lateral, (pu, mx, my) in grid:
        inp = CircularColumnInput(diameter_mm=D, unsupported_length_mm=lu, end_x=end, end_y=end, fck=fck, fy=fy, exposure="mild",
                                  lateral=lateral, pu_kn=pu, mux_knm=mx, mux_other_knm=-mx / 2, muy_knm=my, muy_other_knm=my / 2)
        r = design_circular_column(inp)
        n += 1
        json.dumps(r, allow_nan=False)
        if r["status"] == "stopped":
            assert r["stop_message"]
            continue
        d = r["data"]
        assert 0.8 - 1e-9 <= d["p_pct"] <= 4.0 + 1e-9 and r["reinforcement"]["main"]["count"] >= 6
        if not d["axial_only"]:
            assert max(d["ratio_case1"], d["ratio_case2"]) <= 1.0 + 1e-9 and d["puz"] > pu
            for case in ("case1", "case2"):
                assert d[f"{case}_mu"] >= math.hypot(mx, my) - 1e-6
        if lateral == "helix" and d["helix_ok"]:
            assert max(25, 24) <= d["pitch"] <= min(75, d["core"] / 6) and d["rho"] >= d["rho_req"]
        if r["status"] == "ok":
            n_ok += 1
            assert r["checks_passed"] == r["checks_total"]
    assert n == 144 and n_ok > 50
