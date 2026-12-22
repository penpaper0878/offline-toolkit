"""Pile cap engine (STR-021, STR-051, STR-050): layouts, rigid-cap reactions, bending and the truss's ties, top bars where piles in
tension bend the cap upward, side-face bars in deep caps, shear shared by Cl. 34.2.4.2, punching, development, the search for the
layout and depth, the outputs, and three piles in a triangle under a cap with its corners cut."""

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
    # 800 deep, so side-face bars: 0.05 percent of 500 x 800 = 200 mm2 on each face, between the bottom mats (75 + 40) and the top
    # cover (725), at most 300 apart: two T12 (226 mm2), 203 apart
    assert d["side"] == {"t": 500, "need": 200, "dia": 12, "per_face": 2, "area": pytest.approx(226.1947), "s": pytest.approx(203.3333),
                         "low": 115, "high": 725}
    assert kr["Side-face bars"] == "2-T12 each face" and dl["top"] is None and "Top bars" not in kr


def test_layouts_and_plans():
    inp = PileCapInput()
    for key, n in (("2x1", 2), ("3x1", 3), ("2x2", 4), ("five", 5), ("3x2", 6), ("3x3", 9), ("4x3", 12), ("4x4", 16)):  # the triangle: below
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
    assert across["data"]["layout"] == "triangle"  # a row along L cannot take a moment across; three in a triangle can (STR-050)


def test_moments_add_the_punching_share_and_load_one_side():
    r = design_pile_cap(PileCapInput(column_width_mm=600, column_depth_mm=750, p_service_kn=4500, m_l_service_knm=600, m_b_service_knm=250))
    d = r["data"]
    assert r["status"] == "ok" and d["layout"] == "3x2"
    assert d["tau_p"] > d["tau_p_direct"] and d["punching_inside"]
    dl = d["directions"]["L"]
    assert dl["m"] > dl["m_light"] > 0 and dl["top"] is None
    assert any("so no top bars are needed" in i["title"] for s in r["sheet"]["sections"] for i in s["items"])


def test_piles_in_tension_get_top_bars():
    # R_u = 1.5 (1200/4 +/- 1200 x 750 / (4 x 0.75^2 x 1e3)) = 1.5 (300 +/- 400) = 1050 and -150 kN; at the lighter face two piles
    # pull 0.5 m beyond it: M_top = 2 x 150 x 0.5 = 150 kN m (interpretation 191)
    r = design_pile_cap(PileCapInput(p_service_kn=1200, m_l_service_knm=1200, uplift_kn=250, layout="2x2"))
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and -250 < d["r_min"] < 0
    assert sorted(p["r_u"] for p in d["piles"]) == pytest.approx([-150, -150, 1050, 1050])
    top = d["directions"]["L"]["top"]
    assert d["directions"]["B"]["top"] is None and top["m"] == pytest.approx(150)
    # the smallest bar that passes, T12, its own depth: 800 - 75 - 6 = 719; at most 3d or 300 apart, in 10 mm steps
    assert (top["dia"], top["d"], top["n"], top["s"]) == (12, 719, 9, 260) and top["area"] >= top["as_flex"]
    # developed inside the bottom bars' legs: (2300 - 500)/2 - 75 - 20 - (48 + 12) + 8 x 12 + the leg down to the bottom mats
    assert top["leg"] == pytest.approx(800 - 150 - 40 - 60) and top["room"] == pytest.approx(900 - 75 - 20 - 60 + 96 + top["leg"])
    # shear on the lighter side at d from the face: the piles' centres at 750 - 250 - 719 = -219 from it, shared 0.5 - 219/500
    assert top["v"] == pytest.approx(2 * 150 * (0.5 - 219 / 500)) and top["tau"] <= top["tc"]
    ids = [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"]
    assert {"mulim_top_L", "as_top_l", "spacing_top", "shear_top_L", "anchorage_top_L"} <= set(ids) and "sagging" not in ids
    assert any("top bars are designed" in f["message"] for f in r["sheet"]["flags"] if f["level"] == "info")
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Top bars"] == "9-T12 @ 260 along L" and r["key_results"][5]["label"] == "Top bars"
    item = next(i for i in r["bbs"]["items"] if i["description"].startswith("Top bars along L"))
    assert (item["dia"], item["count"], item["dims"]) == (12, 9, {"A": 2300 - 150 - 40, "B": 800 - 150 - 40})
    assert item["cutting_length_mm"] == 3285 and item["shape"] == "bent down 90 deg both ends"  # 2110 + 2 x 610 - 4 x 12, up to 5 mm
    assert r["reinforcement"]["top_l"]["label"] == "9-T12 @ 260" and r["reinforcement"]["top_b"] is None
    no_uplift = design_pile_cap(PileCapInput(p_service_kn=1200, m_l_service_knm=1200, layout="2x2"))
    assert _failed(no_uplift) == ["uplift"]
    # both ways: the top bars along B lie under those along L, one bar size for both
    both = design_pile_cap(PileCapInput(p_service_kn=1200, m_l_service_knm=1300, m_b_service_knm=1300, uplift_kn=600, safe_load_kn=1400, layout="2x2"))
    tl, tb = both["data"]["directions"]["L"]["top"], both["data"]["directions"]["B"]["top"]
    assert both["status"] == "ok" and tl["dia"] == tb["dia"] and tb["d"] == tl["d"] - tl["dia"]
    assert both["data"]["side"]["high"] == both["data"]["D"] - 75 - 2 * tl["dia"]
    sec = next(v for v in both["drawing"]["views"] if v["id"] == "section_l")
    assert any(i["t"] == "leader" and "top, bent down" in i["text"] for i in sec["items"])
    # a pile in tension on the column's line makes no tie (two piles, bars along B)
    two = design_pile_cap(PileCapInput(p_service_kn=600, m_l_service_knm=700, uplift_kn=400, layout="2x1", depth_mm=1100))
    assert two["data"]["directions"]["B"]["ties"] == [] and two["data"]["directions"]["L"]["top"] is not None


def test_side_face_bars_only_in_deep_caps():
    shallow = design_pile_cap(PileCapInput(depth_mm=700))
    assert shallow["data"]["side"] is None and shallow["reinforcement"]["side"] is None
    assert not any(i["description"].startswith("Side-face") for i in shallow["bbs"]["items"])
    assert any("Side-face bars: none" in i["title"] for s in shallow["sheet"]["sections"] for i in s["items"])
    deep = design_pile_cap(PileCapInput(depth_mm=1500))
    sf = deep["data"]["side"]
    # 0.05 percent of 500 x 1500 = 375 mm2 a face; 1500 - 2 x 75 - 40 = 1310 high, so at least four bars to keep within 300
    assert sf["need"] == pytest.approx(375) and sf["per_face"] * math.pi * sf["dia"] ** 2 / 4 >= 375 and sf["s"] <= 300
    assert sf["per_face"] >= 4 and {"side_area", "side_spacing"} <= {i["id"] for s in deep["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"}
    items = [i for i in deep["bbs"]["items"] if i["description"].startswith("Side-face")]
    assert [(i["count"], i["dims"]["A"]) for i in items] == [(2 * sf["per_face"], 2300 - 150 - 2 * deep["data"]["dia"])] * 2
    narrow = design_pile_cap(PileCapInput(column_width_mm=200, column_depth_mm=300, p_service_kn=300, pile_dia_mm=250, safe_load_kn=300,
                                          overhang_mm=100, layout="2x1", depth_mm=900))
    assert narrow["data"]["B"] == 450 and narrow["data"]["side"]["t"] == 450 and narrow["data"]["side"]["need"] == pytest.approx(0.0005 * 450 * 900)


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
    assert [i["mark"] for i in items] == ["a", "b", "c", "d"] and all(i["shape"] == "bent up 90 deg both ends" for i in items[:2])
    assert [i["shape"] for i in items[2:]] == ["straight"] * 2 and [s["dia"] for s in r["bbs"]["summary"]] == [12, 20]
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
    n = n_ok = n_tri = 0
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
            assert set(_failed(r)) <= {"bearing"}, _failed(r)
        assert d["r_max"] <= inp.safe_load_kn + 1e-6 and d["r_min"] >= -1e-6 or r["status"] == "not_ok"
        if d["layout"] == "triangle":
            tr = d["triangle"]
            n_tri += 1
            assert tr["area"] >= tr["as_req"] - 1e-6 and tr["s"] <= min(3 * d["d"], 300) + 1e-9 and tr["need"] <= tr["room"] + 1e-9
            assert min(p["r_u"] for p in d["piles"]) >= 0 and (d["side"] is not None) == (d["D"] > 750)
            n_ok += r["status"] == "ok"
            continue
        for dr in d["directions"].values():
            assert dr["area"] >= dr["as_req"] - 1e-6 and dr["s"] <= min(3 * dr["d"], 300) + 1e-9
            assert (dr["top"] is not None) == (dr["m_light"] < 0)
            if dr["top"]:
                assert dr["top"]["area"] >= dr["top"]["as_flex"] and dr["top"]["need"] <= dr["top"]["room"]
        assert (d["side"] is not None) == (d["D"] > 750)
        assert d["D"] - 75 >= 300
        n_ok += r["status"] == "ok"
    assert n == 96 and n_ok >= 60 and n_tri >= 4


# ---------------------------------------------------------------------- three piles in a triangle (STR-050, interpretation 206)

TRI = dict(layout="triangle", p_service_kn=2500)


def test_the_triangle_s_plan():
    from app.engineering import polygon as pg
    from app.modules.structural.domain import pile_cap_triangle as tri

    lay = pc.make_layout(PileCapInput(**TRI), "triangle")
    h = 1500 * math.sqrt(3) / 2
    assert lay.n == 3 and (lay.xs, lay.ys) == (pytest.approx([-750, 750, 0]), pytest.approx([-h / 3, -h / 3, 2 * h / 3]))
    assert lay.least_spacing == pytest.approx(1500) and lay.sum_x2 == pytest.approx(lay.sum_y2) == pytest.approx(1500 ** 2 / 2)
    r, t = 1500 / (2 * math.sqrt(3)), 400.0  # t = 500/2 + 150
    assert lay.offset == t and lay.area == pytest.approx(3 * math.sqrt(3) * (r + t) ** 2 - math.sqrt(3) * t * t)
    assert pg.perimeter(lay.outline) == pytest.approx(3 * 1500 + 4 * math.sqrt(3) * t)
    assert pg.edge_lengths(lay.outline)[:2] == pytest.approx([2 * math.sqrt(3) * (r + t) - 4 * t / math.sqrt(3), 2 * t / math.sqrt(3)])
    assert (lay.L, lay.B) == pytest.approx((1500 + 4 * t / math.sqrt(3), h + 2 * t))
    for x, y in zip(lay.xs, lay.ys, strict=True):  # every pile's face e = 150 within the cap, all round
        assert pg.arc_within(lay.outline, x, y, 250 + 150 - 1e-6) == pytest.approx(2 * math.pi * (400 - 1e-6))
        assert pg.arc_within(lay.outline, x, y, 401) < 2 * math.pi * 401
    big = pc.make_layout(PileCapInput(column_width_mm=1500, column_depth_mm=1500), "triangle")
    assert big.offset > 400 and pg.fit(big.outline, 850, 850) == pytest.approx(1.0)  # just holds the column and 100 mm
    assert tri.least_width(lay.outline) == pytest.approx(h + 2 * t)


def test_the_triangle_s_worked_example():
    r = design_pile_cap(PileCapInput(**TRI))
    d, tr = r["data"], r["data"]["triangle"]
    assert r["status"] == "ok" and _failed(r) == [] and (d["layout"], d["n"], d["D"], d["dia"], d["cover"]) == ("triangle", 3, 900, 20, 75)
    assert all(p["r_u"] == pytest.approx(1250) for p in d["piles"])
    dd = 900 - 75 - 2.5 * 20
    h = 1500 * math.sqrt(3) / 2
    # at P3 the thrust is radial: each side takes H / sqrt(3), H = R_u (2h/3 - b_c/4) / d
    assert tr["nodes"][2] == pytest.approx({"P2-P3": 1250 * (2 * h / 3 - 125) / dd / math.sqrt(3), "P3-P1": 1250 * (2 * h / 3 - 125) / dd / math.sqrt(3)})
    # at P1 the thrust (-625, -h/3 + 125) R_u / d balanced by T_12 (1, 0) + T_31 (1/2, sqrt(3)/2)
    t31 = 1250 * (h / 3 - 125) / dd / (math.sqrt(3) / 2)
    assert tr["nodes"][0] == pytest.approx({"P1-P2": 1250 * 625 / dd - t31 / 2, "P3-P1": t31})
    assert tr["ties"] == pytest.approx([1250 * 625 / dd - t31 / 2, 1250 * (2 * h / 3 - 125) / dd / math.sqrt(3)] + [max(t31, 1250 * (2 * h / 3 - 125) / dd / math.sqrt(3))])
    assert tr["as_tie"] == pytest.approx(max(tr["ties"]) * 1e3 / (0.87 * 415))
    by = {c["theta"]: c for c in tr["cuts"]}
    assert by[90.0]["m"] == pytest.approx(1250 * (2 * h / 3 - 250) / 1e3) and by[90.0]["factor"] == pytest.approx(math.sqrt(3))
    assert by[0.0]["m"] == pytest.approx(1250 * (750 - 250) / 1e3) and by[0.0]["factor"] == pytest.approx(1.5)  # band P1-P2 and half of P2-P3
    assert by[270.0]["m"] == pytest.approx(2 * 1250 * (h / 3 - 250) / 1e3)  # both of P1 and P2 beyond
    assert tr["as_req"] == pytest.approx(tr["as_tie"]) and (tr["n"], tr["s"]) == (7, 100) and d["w"] == 315
    assert tr["mesh"] == {"dia": 12, "s": 100, "min": pytest.approx(1080), "s_max": 300}  # 0.12 % of 900: 1.08 mm2/mm, T12 at 100
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Piles"] == "3 (triangle) at 1500" and kr["Size L x B x D"] == "2424 x 2099 x 900" and kr["Sides of the cap"] == "1962, cut 462 at the corners"
    assert kr["Bands over the piles"] == "7-T20 @ 100 in each of three" and kr["Mesh"] == "T12 @ 100 each way" and kr["Side-face bars"] == "2-T12 each face"
    q = r["quantities"]
    assert q["concrete_m3"] == pytest.approx(d["area"] * 900 / 1e9, abs=5e-4) and q["formwork_m2"] == pytest.approx(d["perimeter"] * 900 / 1e6, abs=5e-4)
    assert [i["description"][:14] for i in r["bbs"]["items"]] == ["Band over P1-P", "Band over P2-P", "Band over P3-P", "Mesh along L, ", "Mesh along B, ",
                                                                   "Side-face bars", "Side-face bars"]
    assert [i["count"] for i in r["bbs"]["items"][:3]] == [7, 7, 7] and [i["dims"]["B"] for i in r["bbs"]["items"][:3]] == [750, 730, 710]
    assert [v["id"] for v in r["drawing"]["views"]] == ["plan", "section_a", "section_b"]
    json.dumps(r, allow_nan=False)


def test_the_triangle_in_the_search_and_its_refusals():
    three = design_pile_cap(PileCapInput(p_service_kn=2000))
    assert three["data"]["layout"] == "triangle" and three["status"] == "ok"
    assert design_pile_cap(PileCapInput(p_service_kn=3000))["data"]["layout"] == "2x2"  # (3000 + W) / 3 > 1000
    pulled = dict(p_service_kn=1500, m_l_service_knm=900, uplift_kn=300)
    stop = design_pile_cap(PileCapInput(layout="triangle", **pulled))
    assert stop["status"] == "stopped" and stop["stop_message"].startswith("Three piles in a triangle with a pile in tension")
    assert design_pile_cap(PileCapInput(safe_load_kn=1300, **pulled))["data"]["layout"] != "triangle"  # passed by for the next layout
    big = design_pile_cap(PileCapInput(layout="triangle", column_width_mm=1500, column_depth_mm=1500, p_service_kn=2000))
    assert big["status"] == "ok" and big["data"]["punching_inside"] in (True, False)
    thin = design_pile_cap(PileCapInput(layout="triangle", p_service_kn=2500, depth_mm=700))
    assert thin["status"] == "not_ok" and "shear" in _failed(thin)


def test_the_triangle_s_sections_count_the_bands_crossing_them():
    from app.modules.structural.domain import pile_cap_triangle as tri

    lay = pc.make_layout(PileCapInput(**TRI), "triangle")
    ps = list(zip(lay.xs, lay.ys, strict=True))
    assert tri.crossing(ps, 90.0, 250.0) == pytest.approx(math.sqrt(3))  # both bands at P3, each at 30 degrees
    assert tri.crossing(ps, 0.0, 250.0) == pytest.approx(1.5)  # P1-P2 along, P2-P3 at 60 degrees; P3-P1 lies wholly behind
    assert tri.crossing(ps, 90.0, 1000.0) == 0.0  # beyond every pile
    ends = [tri.band_ends(lay.outline, ps, k, 75.0) for k in range(3)]
    assert tri.bands_across(ends, ps, 90.0, 1000.0) == pytest.approx(math.sqrt(3))  # but the bands pass P3 and are anchored beyond it
    nd = tri.node_ties(ps, 2, (0.0, 1000.0))
    assert nd == pytest.approx({1: 1000 / math.sqrt(3), 2: 1000 / math.sqrt(3)})


def test_polygons():
    from app.engineering import polygon as pg

    rect = pg.rectangle(1150, 400)
    assert pg.area(rect) == pytest.approx(2300 * 800) and pg.perimeter(rect) == pytest.approx(2 * (2300 + 800))
    assert pg.chord(rect, 1.0, 0.0, 500) == pytest.approx(800) and pg.chord(rect, 1.0, 0.0, 1200) == 0.0
    for cx, cy, r in ((750, 0, 400), (1000, 300, 250), (0, 0, 300)):
        assert pg.arc_within(rect, cx, cy, r) == pytest.approx(pc.arc_within(cx, cy, r, 1150, 400))
    assert pg.clip(rect, (-2000, 0), (2000, 0)) == ((-1150, 0), (1150, 0)) and pg.clip(rect, (0, 500), (10, 500)) is None
    assert pg.fit(rect, 250, 250) == pytest.approx(1.6) and pg.extent(pg.inset(rect, 100)) == pytest.approx((-1050, 1050, -300, 300))
