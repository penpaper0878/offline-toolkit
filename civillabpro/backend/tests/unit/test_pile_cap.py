"""Pile cap engine (STR-021): layouts, rigid-cap reactions, bending and the truss's ties, shear shared by Cl. 34.2.4.2, punching,
development, the search for the layout and depth, and the outputs."""

import itertools
import json
import math

import pytest
from pydantic import ValidationError

from app.modules.structural.domain import pile_cap as pc
from app.modules.structural.domain.pile_cap import PileCapInput, design_pile_cap


def _failed(r):
    return [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check" and not i["ok"]]


def test_worked_example():
    r = design_pile_cap(PileCapInput())
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == []
    assert (d["layout"], d["n"], d["L"], d["B"], d["D"], d["dia"], d["cover"]) == ("2x2", 4, 2300, 2300, 800, 20, 75)
    assert all(p["r_u"] == pytest.approx(1125) for p in d["piles"])
    assert d["r_max"] == pytest.approx((3000 + 25 * 2.3 * 2.3 * 0.8) / 4)
    dl = d["directions"]["L"]
    assert dl["m"] == pytest.approx(2 * 1125 * 0.5)
    # the ties govern: T = R (s/2 - D_c/4) / d for each row of piles
    assert [t["t"] for t in dl["ties"]] == pytest.approx([1125 * (750 - 125) / 715] * 2)
    assert dl["as_req"] == pytest.approx(dl["as_tie"]) and dl["as_tie"] > dl["as_flex"]
    assert (dl["n"], dl["s"]) == (18, 120) and [t["bars"] for t in dl["ties"]] == [9, 9]
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Piles"] == "4 (2 x 2) at 1500" and kr["Size L x B x D"] == "2300 x 2300 x 800"


def test_layouts_and_plans():
    inp = PileCapInput()
    for key, n in (("2x1", 2), ("3x1", 3), ("2x2", 4), ("five", 5), ("3x2", 6), ("3x3", 9), ("4x3", 12), ("4x4", 16)):
        lay = pc.make_layout(inp, key)
        assert lay.n == n and sum(lay.xs) == pytest.approx(0) and sum(lay.ys) == pytest.approx(0)
        assert lay.least_spacing >= 1500 - 1e-9
        assert lay.L == pytest.approx(max(max(lay.xs) - min(lay.xs) + 800, 700)) and lay.B == pytest.approx(max(max(lay.ys) - min(lay.ys) + 800, 700))
    five = pc.make_layout(inp, "five")
    assert five.xs[:4] == (-1075, 1075, -1075, 1075) and five.least_spacing == pytest.approx(1075 * math.sqrt(2))
    assert pc.make_layout(inp, "2x1").B == 800 and pc.make_layout(PileCapInput(column_width_mm=800), "2x1").B == 1000  # the column's margin
    assert pc.default_spacing(PileCapInput(pile_dia_mm=450, pile_action="end_bearing")) == 1150  # 2.5 x 450 = 1125, up to 50


def test_rigid_cap_reactions_balance_the_load_and_moments():
    for key in pc.LAYOUTS:
        lay = pc.make_layout(PileCapInput(), key)
        rs = pc.reactions(lay, 3000, 400, 0 if lay.sum_y2 == 0 else 250)
        assert sum(rs) == pytest.approx(3000)
        assert sum(r * x for r, x in zip(rs, lay.xs, strict=True)) / 1e3 == pytest.approx(400)
        assert sum(r * y for r, y in zip(rs, lay.ys, strict=True)) / 1e3 == pytest.approx(0 if lay.sum_y2 == 0 else 250)


def test_shear_share_and_distance_beyond_the_perimeter():
    assert [pc.share(u, 500) for u in (-300, -250, 0, 125, 250, 400)] == [0, 0, 0.5, 0.75, 1, 1]
    assert pc.beyond_rectangle(0, 0, 100, 200) == -100 and pc.beyond_rectangle(150, 0, 100, 200) == 50
    assert pc.beyond_rectangle(130, 240, 100, 200) == pytest.approx(50)  # beyond a corner: the distance to it


def test_arc_within_the_cap():
    r = 600.0
    assert pc.arc_within(0, 0, r, 5000, 5000) == pytest.approx(2 * math.pi * r)
    assert pc.arc_within(1000, 0, r, 1000, 5000) == pytest.approx(math.pi * r)  # centred on the cap's edge: half
    # a corner pile 400 from two edges: each edge cuts out 2a about its normal, a = acos(400/600) = 48.2 degrees; being over 45,
    # the two cuts overlap, from -a to 90 + a, as the cap's corner lies within the circle
    a = math.degrees(math.acos(400 / r))
    assert a > 45 and math.hypot(400, 400) < r
    assert pc.arc_within(750, 750, r, 1150, 1150) == pytest.approx(r * math.radians(360 - (90 + 2 * a)))
    assert pc.arc_within(0, 0, r, 400, 400) == 0  # a circle wholly outside a smaller square


def test_bars_on_the_tie_lines_are_counted_once_within_reach():
    assert pc.bars_on_lines(pc.bar_positions(5, 500), [-500, 500], 600) == [3, 2]  # the bar midway goes to the first line
    assert sum(pc.bars_on_lines(pc.bar_positions(11, 200), [-1000, 1000], 600)) == 8  # the middle three are beyond reach


def test_auto_takes_the_fewest_piles_that_carry_the_load():
    light = design_pile_cap(PileCapInput(p_service_kn=1200))
    assert light["data"]["layout"] == "2x1" and light["status"] == "ok"
    heavy = design_pile_cap(PileCapInput(column_width_mm=750, column_depth_mm=750, p_service_kn=7500))
    assert heavy["data"]["n"] == 9 and heavy["data"]["r_max"] <= 1000
    for key in ("2x1", "2x2", "five", "3x2"):  # fewer piles would be overloaded, or the cap would not pass
        lay = pc.make_layout(PileCapInput(p_service_kn=7500), key)
        assert (7500 + pc.own_weight(PileCapInput(), lay, 400)) / lay.n > 1000
    m = design_pile_cap(PileCapInput(column_width_mm=600, column_depth_mm=600, m_l_service_knm=1500))
    assert m["data"]["layout"] == "five"  # the moment overloads the corner piles of 2 x 2
    across = design_pile_cap(PileCapInput(p_service_kn=1200, m_b_service_knm=50))
    assert across["data"]["layout"] == "2x2"  # a row along L cannot take a moment across


def test_moments_add_the_punching_share_and_load_one_side():
    r = design_pile_cap(PileCapInput(column_width_mm=600, column_depth_mm=750, p_service_kn=4500, m_l_service_knm=600, m_b_service_knm=250))
    d = r["data"]
    assert r["status"] == "ok" and d["layout"] == "3x2"
    assert d["tau_p"] > d["tau_p_direct"] and d["punching_inside"]
    dl = d["directions"]["L"]
    assert dl["m"] > dl["m_light"] > 0
    assert any(i.get("id") == "sagging" for s in r["sheet"]["sections"] for i in s["items"])


def test_piles_in_tension_hog_the_cap_and_say_so():
    r = design_pile_cap(PileCapInput(p_service_kn=1200, m_l_service_knm=1200, uplift_kn=250, layout="2x2"))
    assert _failed(r) == ["sagging"] and -250 < r["data"]["r_min"] < 0
    assert any("top bars" in f["message"] for f in r["sheet"]["flags"] if f["level"] == "warning")
    no_uplift = design_pile_cap(PileCapInput(p_service_kn=1200, m_l_service_knm=1200, layout="2x2"))
    assert set(_failed(no_uplift)) == {"sagging", "uplift"}


def test_one_way_shear_governs_a_three_by_three_cap():
    r = design_pile_cap(PileCapInput(layout="3x3"))
    d = r["data"]
    dl = d["directions"]["L"]
    assert r["status"] == "ok" and dl["tau_d"] > 0.8 * dl["tc_d"]
    # 50 mm shallower fails one-way shear whatever the bar
    inp = PileCapInput(layout="3x3")
    lay = pc.make_layout(inp, "3x3")
    ru = [1.5 * x for x in pc.reactions(lay, 3000, 0, 0)]
    for dia in pc.CAP_BAR_DIAMETERS:
        t = pc.trial(inp, lay, d["D"] - 50, dia, 75, ru)
        assert not t.passes


def test_wide_spacing_counts_only_the_bars_near_the_piles():
    r = design_pile_cap(PileCapInput(pile_spacing_mm=2000, pile_dia_mm=400, safe_load_kn=900))
    dl = r["data"]["directions"]["L"]
    assert r["status"] == "ok" and sum(t["bars"] for t in dl["ties"]) < dl["n"]


def test_entered_depth_and_bar():
    thin = design_pile_cap(PileCapInput(depth_mm=600))
    assert thin["status"] == "not_ok" and thin["data"]["D"] == 600
    assert {"shear_L", "punching", "anchorage_column", "anchorage_pile"} <= set(_failed(thin))
    assert any("depth entered fails" in f["message"] for f in thin["sheet"]["flags"])
    deep = design_pile_cap(PileCapInput(depth_mm=1200))
    assert deep["status"] == "ok" and deep["data"]["D"] == 1200
    t25 = design_pile_cap(PileCapInput(bar_dia_mm=25))
    assert t25["status"] == "ok" and t25["data"]["dia"] == 25


def test_checks_of_the_pile_code():
    close = design_pile_cap(PileCapInput(pile_spacing_mm=1000))
    assert _failed(close) == ["spacing_piles"]
    assert design_pile_cap(PileCapInput(pile_spacing_mm=1250, pile_action="end_bearing"))["status"] == "ok"
    assert _failed(design_pile_cap(PileCapInput(overhang_mm=75))) == ["overhang"]
    assert _failed(design_pile_cap(PileCapInput(embedment_mm=40))) == ["embedment"]
    assert _failed(design_pile_cap(PileCapInput(clear_cover_mm=60, embedment_mm=100))) == ["cover_piles"]
    over = design_pile_cap(PileCapInput(layout="2x1"))
    assert _failed(over) == ["pile_load"]


def test_validation_and_stops():
    with pytest.raises(ValidationError, match="more than the pile diameter"):
        PileCapInput(pile_spacing_mm=500)
    row = design_pile_cap(PileCapInput(p_service_kn=1200, m_b_service_knm=50, layout="3x1"))
    assert row["status"] == "stopped" and "cannot resist a moment in the plane of B" in row["stop_message"]
    heavy = design_pile_cap(PileCapInput(column_width_mm=1200, column_depth_mm=1200, p_service_kn=16000))
    assert heavy["status"] == "stopped" and heavy["stop_message"].startswith("No layout up to 16 piles")
    thin = design_pile_cap(PileCapInput(depth_mm=300))
    assert thin["status"] == "stopped" and thin["stop_message"].startswith("The depth entered needs compression steel")
    thin_fixed = design_pile_cap(PileCapInput(depth_mm=300, layout="2x2"))
    assert thin_fixed["status"] == "stopped" and thin_fixed["stop_message"] == thin["stop_message"]


def test_outputs():
    r = design_pile_cap(PileCapInput(founding_depth_mm=1500))
    items = r["bbs"]["items"]
    assert [i["mark"] for i in items] == ["a", "b"] and all(i["shape"] == "bent up 90 deg both ends" for i in items)
    assert items[0]["dims"] == {"A": 2150, "B": 650} and items[0]["cutting_length_mm"] == 2150 + 1300 - 80
    assert items[1]["dims"] == {"A": 2150, "B": 630}
    assert r["bbs"]["total_weight_kg"] == pytest.approx(sum(i["weight_kg"] for i in items), abs=0.05)
    assert [v["id"] for v in r["drawing"]["views"]] == ["plan", "section_l", "section_b"]
    plan = r["drawing"]["views"][0]["items"]
    assert sum(1 for i in plan if i["t"] == "circle" and i["layer"] == "support") == 4
    q = r["quantities"]
    assert q["concrete_m3"] == pytest.approx(2.3 * 2.3 * 0.8, abs=5e-4) and q["formwork_m2"] == pytest.approx(4 * 2.3 * 0.8, abs=5e-4)
    assert q["excavation_m3"] == pytest.approx(2.6 * 2.6 * 1.575, abs=5e-4) and "piles" in q["basis"][-1]
    shallow = design_pile_cap(PileCapInput(founding_depth_mm=500))
    assert "excavation_m3" not in shallow["quantities"] and any("founding depth" in f["message"] for f in shallow["sheet"]["flags"])
    json.dumps(r, allow_nan=False)
    for s in r["sheet"]["sections"]:
        for i in s["items"]:
            assert i["ref"], i


def test_sweep_never_breaks_and_ok_results_are_self_consistent():
    grid = itertools.product(((400, 400), (600, 750)), (800, 2500, 6000), ((0, 0), (300, 150)), (400, 600), ("friction", "end_bearing"),
                             ((25, 415), (30, 500)))
    n = n_ok = 0
    for (b, dcol), p, (ml, mb), dp, action, (fck, fy) in grid:
        inp = PileCapInput(column_width_mm=b, column_depth_mm=dcol, p_service_kn=p, m_l_service_knm=ml, m_b_service_knm=mb, pile_dia_mm=dp,
                           pile_action=action, safe_load_kn=dp * dp / 250, fck=fck, fy=fy)
        r = design_pile_cap(inp)
        n += 1
        json.dumps(r, allow_nan=False)
        if r["status"] == "stopped":
            assert r["stop_message"].startswith("No layout up to 16 piles"), r["stop_message"]
            continue
        d = r["data"]
        if r["status"] == "not_ok":
            assert set(_failed(r)) <= {"bearing", "sagging"}, _failed(r)
        assert d["r_max"] <= inp.safe_load_kn + 1e-6 and d["r_min"] >= -1e-6 or r["status"] == "not_ok"
        for dr in d["directions"].values():
            assert dr["area"] >= dr["as_req"] - 1e-6 and dr["s"] <= min(3 * dr["d"], 300) + 1e-9
        assert d["D"] - 75 >= 300
        n_ok += r["status"] == "ok"
    assert n == 96 and n_ok >= 60
