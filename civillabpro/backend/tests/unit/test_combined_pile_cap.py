"""Pile cap for columns in a line, two (STR-065), three or four (STR-072): the layouts and the group on the loads' resultant, rigid-cap
reactions, the cap along as a beam on the lines of piles, bands across to the rows, one-way shear with the other columns in the free
body, punching round each column or neighbouring columns together, the search for the layout and depth with the most piles along,
refusals and stops, and the outputs."""

import itertools
import json
import math

import pytest
from pydantic import ValidationError

from app.modules.structural.domain import combined_pile_cap as cpc
from app.modules.structural.domain.combined_pile_cap import CombinedPileCapInput, design_combined_pile_cap


def _failed(r):
    return [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check" and not i["ok"]]


def test_worked_example():
    r = design_combined_pile_cap(CombinedPileCapInput())
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == 42
    # the resultant 3600 x 3500 / 6000 = 2100 from column 1: the columns at -2100 and +1500 from the piles' centroid
    assert d["setout"] == 2100 and [c["x"] for c in d["columns"]] == [-2100, 1500]
    # eight piles 4 x 2 at 1500 (seven or fewer cannot carry 6000 kN at 1000 each, nor can six): 3 x 1500 + 800 by 1500 + 800
    assert (d["layout"], d["n"], d["L"], d["B"], d["D"], d["dia"], d["cover"]) == ("4x2", 8, 5300, 2300, 1100, 16, 75)
    # no moment about the centroid (2500 x -2.1 + 3500 x 1.5 = 0): each pile takes 6000/8 factored by 1.5, and its share of the weight
    assert d["m_x"] == pytest.approx(0) and all(p["r_u"] == pytest.approx(1125) for p in d["piles"])
    assert d["r_max"] == pytest.approx((6000 + 25 * 5.3 * 2.3 * 1.1) / 8, abs=1e-3)
    # the moments along from the left: lines of two piles at 2250 kN each; a column's load spread over its depth
    m = {s["x"]: s["m"] for s in d["sections"]}
    assert m[-2350] == pytest.approx(0)
    assert m[-1850] == pytest.approx(2250 * 0.4 - 3750 * 0.25)  # the line at -2250 and column 1 spread over 500
    assert m[-750] == pytest.approx(2250 * 1.5 - 3750 * 1.35)
    assert m[750] == pytest.approx(2250 * 3.0 + 2250 * 1.5 - 3750 * 2.85)
    assert m[1200] == pytest.approx(2250 * 3.45 + 2250 * 1.95 + 2250 * 0.45 - 3750 * 3.3)
    assert m[1800] == pytest.approx(2250 * 0.45)  # by the free body to the right: the line at 2250 alone
    assert m[2250] == pytest.approx(0)
    assert d["bottom"]["m"] == pytest.approx(1012.5) and d["top"]["m"] == pytest.approx(1687.5)
    assert (d["bottom"]["n"], d["bottom"]["s"], d["top"]["n"], d["top"]["s"], d["top"]["dia"]) == (16, 140, 16, 140, 20)
    # the bands: each column's load to the two rows at +/-750, the moment at the column's face from the row beyond
    b1, b2 = d["bands"]
    assert b1["m"] == pytest.approx(3750 / 2 * (0.75 - 0.25)) and b2["m"] == pytest.approx(5250 / 2 * (0.75 - 0.3))
    # band 1 reaches from the bars' reach at the left end (2650 - 75 - 8) to 0.75 d beyond column 1's right face
    assert b1["lo"] == pytest.approx(-2567) and b1["hi"] == pytest.approx(-1850 + 0.75 * d["d_t"])
    assert (b1["n"], b1["s"], b2["n"], b2["s"]) == (14, 110, 18, 120)
    # one-way shear at d from the columns' inner faces, from the column's side: its load less the piles there (by Cl. 34.2.4.2)
    ow = {o["where"]: o for o in d["one_way"]}
    assert set(ow) == {"right of column 1", "left of column 2"} and len(d["skipped"]) == 2
    assert ow["right of column 1"]["v"] == pytest.approx(3750 - 2250 - 2250 * (1 - (0.5 + (-750 + 835) / 500)))
    assert ow["right of column 1"]["steel"] == "top" and ow["right of column 1"]["tau"] < ow["right of column 1"]["tc"]
    # punching: column 1's perimeter cut by the end, column 2's closed; the piles within taken off the column's load
    p1, p2 = d["punching"]
    assert (p1["cols"], p1["closed"], p2["cols"], p2["closed"]) == ([1], False, [2], True)
    assert p1["vp"] == pytest.approx(3750 - p1["within"]) and p2["vp"] == pytest.approx(5250 - p2["within"])
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Piles"] == "8 (4 x 2) at 1500" and kr["Size L x B x D"] == "5300 x 2300 x 1100"
    assert kr["Bars across"] == "14-T16 @ 110 under column 1, 18-T16 @ 120 under column 2" and kr["Side-face bars"] == "4-T10 each face"


def test_layouts_and_plans():
    inp = CombinedPileCapInput()
    a = cpc.setout(inp)
    for key in cpc.LAYOUTS:
        lay = cpc.make_layout(inp, key)
        nx, ny = (int(v) for v in key.split("x"))
        assert lay.n == nx * ny and sum(lay.xs) == pytest.approx(0) and sum(lay.ys) == pytest.approx(0)
        assert lay.least_spacing == pytest.approx(1500)
        assert [c.x for c in lay.cols] == pytest.approx([-a, 3600 - a])
        # symmetric about the centroid, on a 50 mm step, reaching 100 mm past each column and 150 mm past the piles
        assert lay.L % 50 == 0 and lay.B % 50 == 0
        assert lay.L / 2 >= max(max(lay.xs) + 400, max(abs(c.x) + c.D / 2 + 100 for c in lay.cols)) - 1e-9
        assert lay.B / 2 >= max(max(lay.ys) + 400, max(c.b / 2 + 100 for c in lay.cols)) - 1e-9
    assert cpc.setout(CombinedPileCapInput(spacing_mm=3000, p1_service_kn=1000, p2_service_kn=2000)) == 2000
    assert cpc.setout(CombinedPileCapInput(spacing_mm=3000, p1_service_kn=2000, p2_service_kn=2100)) == 1525  # 1536.6, to 25
    assert cpc.default_spacing(CombinedPileCapInput(pile_dia_mm=450, pile_action="end_bearing")) == 1150


def test_reactions_balance_the_loads_and_moments():
    inp = CombinedPileCapInput(m1_along_knm=300, m2_along_knm=-120, m1_across_knm=80, m2_across_knm=150)
    for key in cpc.LAYOUTS:
        if key.endswith("x1"):
            continue
        lay = cpc.make_layout(inp, key)
        rs = cpc.reactions(lay, 200)
        assert sum(rs) == pytest.approx(6200)
        mx, my = cpc.load_moments(lay)
        assert sum(r * x for r, x in zip(rs, lay.xs, strict=True)) / 1e3 == pytest.approx(mx)
        assert sum(r * y for r, y in zip(rs, lay.ys, strict=True)) / 1e3 == pytest.approx(my) == pytest.approx(230)
        assert mx == pytest.approx(sum(c.p * c.x / 1e3 + c.m for c in lay.cols))


def test_row_shares_and_beam_statics():
    inp = CombinedPileCapInput(m1_across_knm=200, m2_along_knm=150)
    lay = cpc.make_layout(inp, "4x3")
    for c in lay.cols:
        q = cpc.row_shares(lay, c, 1.5)
        assert len(q) == 3 and sum(v for _, v in q) == pytest.approx(1.5 * c.p) and sum(y * v for y, v in q) / 1e3 == pytest.approx(1.5 * c.mb)
    ru = [1.5 * r for r in cpc.reactions(lay)]
    beam = cpc.Beam(lay, ru, 1.5)
    # the free body balances: no moment or shear beyond the cap's ends, and the left and right moments agree at every section
    assert beam.moment(-lay.L / 2) == pytest.approx(0, abs=1e-6) and beam.moment(lay.L / 2) == pytest.approx(0, abs=1e-6)
    assert beam.shear(lay.L / 2) == pytest.approx(0, abs=1e-6)
    for x, _ in beam.sections():
        right = sum(r * (xk - x) for xk, r in beam.lines if xk > x) / 1e3
        for c in lay.cols:
            if c.lo >= x - 1e-9:
                right -= 1.5 * c.p * (c.x - x) / 1e3 + 1.5 * c.m
        assert beam.moment(x) == pytest.approx(right, abs=1e-6)


def test_outline_of_two_perimeters():
    # two rectangles meeting: one outline round both, its perimeter the two less the overlap
    pieces, closed = cpc.outline([(-1000, 200, 500), (0, 1400, 600)], 3000, 3000)
    # along: 1000 at 500 and 1400 at 600, top and bottom; across: 2 x 500 at the left, 2 x 100 at the step, 2 x 600 at the right
    assert closed and sum(p.length for p in pieces) == pytest.approx(2 * 1000 + 2 * 1400 + 1000 + 200 + 1200)
    # cut by the cap's left end: no piece on the edge, and not closed
    pieces, closed = cpc.outline([(-1200, 0, 400)], 1000, 3000)
    assert not closed and sum(p.length for p in pieces) == pytest.approx(2 * 1000 + 800)
    # wider than the cap: only the faces across remain
    pieces, closed = cpc.outline([(-500, 500, 2000)], 3000, 1000)
    assert not closed and sum(p.length for p in pieces) == pytest.approx(2 * 2000)


def test_close_columns_punch_as_one():
    r = design_combined_pile_cap(CombinedPileCapInput(spacing_mm=1000, p1_service_kn=1500, p2_service_kn=1800))
    d = r["data"]
    assert len(d["punching"]) == 1 and d["punching"][0]["cols"] == [1, 2]
    pz = d["punching"][0]
    assert pz["vp"] == pytest.approx(1.5 * 3300 - pz["within"])
    # equal columns merged into one closed rectangle carry the moments' share as one perimeter
    eq = design_combined_pile_cap(CombinedPileCapInput(spacing_mm=1100, column2_width_mm=500, column2_depth_mm=500, p1_service_kn=2000,
                                                       p2_service_kn=2400, m1_along_knm=250, m1_across_knm=120))
    pz = eq["data"]["punching"][0]
    assert pz["cols"] == [1, 2] and pz["closed"] and pz["tau"] > pz["tau_v"]


def test_auto_takes_the_fewest_piles_then_the_least_concrete():
    light = design_combined_pile_cap(CombinedPileCapInput(p1_service_kn=900, p2_service_kn=1100, spacing_mm=2400))
    assert light["data"]["layout"] == "3x1" and light["status"] == "ok"
    # two piles cannot carry 2000 kN at 1000 kN each once the cap's weight is on them
    assert max(cpc.reactions(cpc.make_layout(CombinedPileCapInput(p1_service_kn=900, p2_service_kn=1100, spacing_mm=2400), "2x1"), 1)) > 1000
    base = design_combined_pile_cap(CombinedPileCapInput())
    inp = CombinedPileCapInput()
    for key in ("6x1", "3x2"):  # six piles take 1000 kN each before the cap's weight, and more with it
        lay = cpc.make_layout(inp, key)
        assert max(cpc.reactions(lay)) == pytest.approx(1000) and max(cpc.reactions(lay, cpc.own_weight(inp, lay, cpc.least_depth(inp)))) > 1000
    entered = design_combined_pile_cap(CombinedPileCapInput(layout="5x2"))
    assert entered["data"]["layout"] == "5x2" and entered["status"] == "ok"
    assert entered["data"]["L"] * entered["data"]["D"] > base["data"]["L"] * base["data"]["D"]


def test_entered_depth_and_layout():
    thin = design_combined_pile_cap(CombinedPileCapInput(depth_mm=900))
    assert thin["status"] == "not_ok" and thin["data"]["D"] == 900 and any(f.startswith("shear") for f in _failed(thin))
    deep = design_combined_pile_cap(CombinedPileCapInput(depth_mm=1600, bar_dia_mm=20))
    assert deep["status"] == "ok" and deep["data"]["dia"] == 20
    over = design_combined_pile_cap(CombinedPileCapInput(layout="3x2"))
    assert over["status"] == "not_ok" and "pile_load" in _failed(over)


def test_piles_in_tension_and_uplift():
    r = design_combined_pile_cap(CombinedPileCapInput(p1_service_kn=500, p2_service_kn=700, m1_along_knm=-800, m2_along_knm=-800, uplift_kn=250,
                                                      spacing_mm=2000, layout="2x2"))
    d = r["data"]
    assert r["status"] == "ok" and d["r_min"] == pytest.approx(-168.708854) and d["r_min"] >= -250 and d["top"] is not None
    # more uplift than the piles can take
    weak = design_combined_pile_cap(CombinedPileCapInput(p1_service_kn=500, p2_service_kn=700, m1_along_knm=-800, m2_along_knm=-800, uplift_kn=100,
                                                         spacing_mm=2000, layout="2x2"))
    assert "uplift" in _failed(weak)


def test_validation_refusals_and_stops():
    with pytest.raises(ValidationError, match="more than the pile diameter"):
        CombinedPileCapInput(pile_spacing_mm=500)
    with pytest.raises(ValidationError, match="at least 300 mm apart"):
        CombinedPileCapInput(spacing_mm=800)
    row = design_combined_pile_cap(CombinedPileCapInput(layout="4x1", m1_across_knm=50))
    assert row["status"] == "stopped" and row["stop_message"].startswith("Piles in one row along L cannot resist a moment across")
    pulled = design_combined_pile_cap(CombinedPileCapInput(layout="4x2", m2_across_knm=3000))
    assert pulled["status"] == "stopped" and pulled["stop_message"].startswith("Column 2's moment across puts a row of piles")
    weak = design_combined_pile_cap(CombinedPileCapInput(safe_load_kn=100))
    assert weak["status"] == "stopped" and weak["stop_message"].startswith("No layout up to 18 piles carries the loads:")
    # in the search, a row of piles is passed over for a moment across rather than stopping
    auto = design_combined_pile_cap(CombinedPileCapInput(p1_service_kn=900, p2_service_kn=1100, spacing_mm=2400, m1_across_knm=40))
    assert auto["status"] != "stopped" and not auto["data"]["layout"].endswith("x1")


def test_bands_keep_within_the_bars_reach():
    for ov in ({}, dict(p1_service_kn=900, p2_service_kn=1100, spacing_mm=2400), dict(spacing_mm=1000, p1_service_kn=1500, p2_service_kn=1800)):
        r = design_combined_pile_cap(CombinedPileCapInput(**ov))
        d, rf = r["data"], r["reinforcement"]
        reach = d["L"] / 2 - d["cover"] - d["dia"] / 2
        assert d["bands"][0]["lo"] >= -reach - 1e-6 and d["bands"][1]["hi"] <= reach + 1e-6
        assert d["bands"][0]["hi"] <= d["bands"][1]["lo"] + 1e-6
        for b in rf["bands"]:  # the bars of a band at their spacing, within the band
            assert (b["count"] - 1) * b["spacing"] <= b["hi"] - b["lo"] + 1e-6
        assert all(s["count"] >= 0 for s in rf["dist"]["segments"])


def test_outputs():
    r = design_combined_pile_cap(CombinedPileCapInput(founding_depth_mm=2000))
    items = r["bbs"]["items"]
    assert [i["mark"] for i in items] == list("abcdefg")
    assert [i["shape"] for i in items] == ["bent up 90 deg both ends"] * 4 + ["bent down 90 deg both ends"] + ["straight"] * 2
    assert items[0]["dims"] == {"A": 5150, "B": 950} and items[0]["cutting_length_mm"] == 6990  # 5150 + 2 x 950 - 4 x 16, up to 5
    assert [i["count"] for i in items[:4]] == [16, 14, 18, 10] and [s["dia"] for s in r["bbs"]["summary"]] == [10, 16, 20]
    assert r["bbs"]["total_weight_kg"] == pytest.approx(sum(i["weight_kg"] for i in items), abs=0.05)
    assert [v["id"] for v in r["drawing"]["views"]] == ["plan", "section_l", "section_b"]
    plan = r["drawing"]["views"][0]["items"]
    assert sum(1 for i in plan if i["t"] == "circle" and i["layer"] == "support") == 8
    q = r["quantities"]
    assert q["concrete_m3"] == pytest.approx(5.3 * 2.3 * 1.1, abs=5e-4) and q["formwork_m2"] == pytest.approx(2 * 7.6 * 1.1, abs=5e-4)
    assert q["excavation_m3"] == pytest.approx(5.6 * 2.6 * 2.075, abs=5e-4)
    assert q["backfill_m3"] == pytest.approx(q["excavation_m3"] - q["pcc_m3"] - q["concrete_m3"] - (0.25 + 0.36) * 0.9, abs=1e-3)
    assert "piles" in q["basis"][-1]
    shallow = design_combined_pile_cap(CombinedPileCapInput(founding_depth_mm=800))
    assert "excavation_m3" not in shallow["quantities"] and any("founding depth" in f["message"] for f in shallow["sheet"]["flags"])
    assert [c["id"] for c in r["charts"]] == ["moments", "shear"]
    json.dumps(r, allow_nan=False)
    for s in r["sheet"]["sections"]:
        for i in s["items"]:
            assert i["ref"], i


def test_sweep_never_breaks_and_ok_results_are_self_consistent():
    grid = itertools.product(((900, 1100), (2500, 3500), (4000, 4500)), (1200, 3600), ((0, 0, 0, 0), (250, -150, 100, 60)), (400, 500),
                             ("friction", "end_bearing"), ((25, 415), (30, 500)))
    n = n_ok = 0
    for (p1, p2), sc, (m1, m2, mb1, mb2), dp, action, (fck, fy) in grid:
        inp = CombinedPileCapInput(p1_service_kn=p1, p2_service_kn=p2, spacing_mm=sc, m1_along_knm=m1, m2_along_knm=m2, m1_across_knm=mb1,
                                   m2_across_knm=mb2, pile_dia_mm=dp, pile_action=action, safe_load_kn=dp * dp / 250, fck=fck, fy=fy)
        r = design_combined_pile_cap(inp)
        n += 1
        json.dumps(r, allow_nan=False)
        if r["status"] == "stopped":
            assert r["stop_message"].startswith(("No layout up to 18 piles", "No depth up to 3 m")), r["stop_message"]
            continue
        d = r["data"]
        if r["status"] == "not_ok":
            assert set(_failed(r)) <= {"bearing_1", "bearing_2"}, _failed(r)
            continue
        n_ok += 1
        assert d["r_max"] <= inp.safe_load_kn + 1e-6 and d["r_min"] >= -1e-6
        assert d["bottom"]["area"] >= d["bottom"]["as_req"] - 1e-6 and d["bottom"]["s"] <= min(3 * d["d_l"], 300) + 1e-9
        assert (d["top"] is not None) == (min(s["m"] for s in d["sections"]) < -1e-9)
        for b in d["bands"]:
            assert b["area"] >= b["as_req"] - 1e-6 and b["tau"] <= b["tc"] + 1e-9 and b["need"] <= b["room"] + 1e-9
        for o in d["one_way"]:
            assert o["tau"] <= o["tc"] + 1e-9
        for pz in d["punching"]:
            assert pz["tau"] is None or math.isnan(pz["tau"]) or pz["tau"] <= pz["allow"] + 1e-9
        assert (d["side"] is not None) == (d["D"] > 750) and d["D"] - 75 >= 300
    assert n == 96 and n_ok >= 30


def test_three_columns_worked_example():
    r = design_combined_pile_cap(CombinedPileCapInput(columns=3))
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == 51
    # the resultant (3500 x 3600 + 2500 x 7200) / 8500 = 3600 from column 1: the columns at -3600, 0 and 3600
    assert d["setout"] == 3600 and [c["x"] for c in d["columns"]] == [-3600, 0, 3600]
    # ten piles 5 x 2 at 1500: L from column 3's reach, 2 x (3600 + 250 + 100); no moment about the centroid, 1.5 x 8500 / 10 each
    assert (d["layout"], d["L"], d["B"], d["D"], d["dia"]) == ("5x2", 7900, 2300, 1550, 16)
    assert d["m_x"] == pytest.approx(0) and all(p["r_u"] == pytest.approx(1275) for p in d["piles"])
    # the moments along: lines of two piles at 2550 kN; columns 1 and 3 stand beyond the end lines, so the cap hogs throughout
    m = {s["x"]: s["m"] for s in d["sections"]}
    assert m[-3000] == pytest.approx(-3750 * 0.6)
    assert m[-1500] == pytest.approx(2550 * 1.5 - 3750 * 2.1)
    assert m[-300] == pytest.approx(2550 * 2.7 + 2550 * 1.2 - 3750 * 3.3)
    assert m[1500] == pytest.approx(m[-1500]) and d["top"]["m"] == pytest.approx(4050) and d["bottom"]["m"] == pytest.approx(0)
    # the bands: column 2's load to the rows at +/-750, its band 0.75 d each side of it, short of the middles of the gaps (-1825, 1825)
    b1, b2, b3 = d["bands"]
    assert b2["m"] == pytest.approx(5250 / 2 * (0.75 - 0.3)) and b1["m"] == b3["m"] == pytest.approx(3750 / 2 * (0.75 - 0.25))
    assert b2["lo"] == pytest.approx(-300 - 0.75 * d["d_t"]) and b2["hi"] == pytest.approx(300 + 0.75 * d["d_t"]) and b1["hi"] < -1825
    # one-way shear at d from each inner face: right of column 1, its 3750 less the end line's 2550; the middle column's faces the same
    # by the free body on the other side; the outer faces lie within d of the ends
    ow = {o["where"]: o for o in d["one_way"]}
    assert set(ow) == {"right of column 1", "left of column 2", "right of column 2", "left of column 3"}
    assert all(o["v"] == pytest.approx(1200) for o in ow.values()) and len(d["skipped"]) == 2
    # punching: column 2's perimeter closed, its two piles (centred 750 off the axis, reaching 1000) within its half-width 1029.5
    p1, p2, p3 = d["punching"]
    dm = (d["d_l"] + d["d_t"]) / 2  # 1459
    assert (p1["cols"], p2["cols"], p3["cols"], p2["closed"], p1["closed"]) == ([1], [2], [3], True, False)
    assert p2["b0"] == pytest.approx(4 * (600 + dm)) and p2["within"] == pytest.approx(2 * 1275) and p2["vp"] == pytest.approx(2700)
    # column 1's half-width 979.5 takes the piles' share by Cl. 34.2.4.2, (979.5 - 500) / 500 of each; its perimeter cut by the end
    assert p1["within"] == pytest.approx(2 * 1275 * ((500 + dm) / 2 - 500) / 500)
    assert p1["b0"] == pytest.approx(2 * (3950 - 3600 + (500 + dm) / 2) + (500 + dm))
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Bars across"] == "17-T16 @ 100 under column 1, 28-T16 @ 100 under column 2, 17-T16 @ 100 under column 3"
    assert r["drawing"]["title"].startswith("Pile cap CPC1 for three columns")


def test_most_piles_along_and_four_columns():
    # as many as fit at the spacing between the outer columns' centres, and one more; not fewer than 6 nor more than 8
    for ov, want in ((dict(), 6), (dict(columns=3), 6), (dict(spacing_mm=6000), 6), (dict(spacing_mm=7500), 7), (dict(spacing_mm=9000), 8),
                     (dict(columns=4), 8), (dict(spacing_mm=6000, pile_spacing_mm=1000), 8)):
        assert cpc.most_along(CombinedPileCapInput(**ov)) == want, ov
    four = design_combined_pile_cap(CombinedPileCapInput(columns=4))
    d = four["data"]
    assert four["status"] == "ok" and (d["layout"], d["n"], d["L"]) == ("7x2", 14, 11850) and len(d["bands"]) == 4
    assert [c["x"] for c in d["columns"]] == pytest.approx([x - d["setout"] for x in (0, 3600, 7200, 10800)])
    # rows of six cannot reach under the outer columns: no depth up to 3 m passes, so the search goes on to rows of seven
    six = design_combined_pile_cap(CombinedPileCapInput(columns=4, layout="6x2"))
    assert six["status"] == "stopped" and six["stop_message"].startswith("No depth up to 3 m")
    weak = design_combined_pile_cap(CombinedPileCapInput(columns=4, safe_load_kn=300))
    assert weak["status"] == "stopped" and weak["stop_message"].startswith("No layout up to 24 piles carries the loads:")


def test_three_close_columns_punch_as_one_and_bands_stop_at_the_gaps():
    r = design_combined_pile_cap(CombinedPileCapInput(columns=3, spacing_mm=1000, spacing23_mm=1000, p1_service_kn=1500, p2_service_kn=1800,
                                                      p3_service_kn=1500))
    d = r["data"]
    assert r["status"] == "ok" and len(d["punching"]) == 1 and d["punching"][0]["cols"] == [1, 2, 3]
    assert d["punching"][0]["vp"] == pytest.approx(1.5 * 4800 - d["punching"][0]["within"])
    c1, c2, c3 = d["columns"]
    b1, b2, b3 = d["bands"]
    # each band stopped at the middle of the clear gap to its neighbour
    assert b1["hi"] == pytest.approx((c1["x"] + 250 + c2["x"] - 300) / 2) == pytest.approx(b2["lo"])
    assert b2["hi"] == pytest.approx((c2["x"] + 300 + c3["x"] - 250) / 2) == pytest.approx(b3["lo"])
    assert [s["count"] for s in r["reinforcement"]["dist"]["segments"]][1:3] == [0, 0]
    assert "column 1, column 2 and column 3" in json.dumps(r["sheet"])


def test_outline_of_three_perimeters():
    # a chain of three: A meets B, B meets C, A and C apart; the union's perimeter by inclusion and exclusion
    rects = [(-1000, 200, 500), (0, 1400, 600), (1200, 2400, 500)]
    pieces, closed = cpc.outline(rects, 6000, 3000)
    per = [2 * (hi - lo) + 4 * h for lo, hi, h in rects]
    assert closed and sum(p.length for p in pieces) == pytest.approx(sum(per) - (2 * 200 + 4 * 500) - (2 * 200 + 4 * 500)) == pytest.approx(9200)


def test_three_and_four_column_validation():
    with pytest.raises(ValidationError, match="Columns 2 and 3 must stand at least 300 mm apart"):
        CombinedPileCapInput(columns=3, spacing23_mm=700)
    with pytest.raises(ValidationError, match="Columns 3 and 4 must stand at least 300 mm apart"):
        CombinedPileCapInput(columns=4, spacing34_mm=700)
    CombinedPileCapInput(columns=2, spacing23_mm=700)  # column 3's spacing is not read for two columns
    off = design_combined_pile_cap(CombinedPileCapInput(columns=3, layout="5x1", m3_across_knm=60))
    assert off["status"] == "stopped" and off["stop_message"].startswith("Piles in one row along L cannot resist a moment across")


def test_sweep_three_and_four_columns():
    grid = itertools.product((3, 4), ((1800, 2400, 1800), (2500, 3500, 3000)), ((2400, 3000), (3600, 4800)), ((0, 0), (200, 80)),
                             ("friction", "end_bearing"))
    n = n_ok = 0
    for cols, (p1, p2, p3), (s1, s2), (m, mb), action in grid:
        inp = CombinedPileCapInput(columns=cols, p1_service_kn=p1, p2_service_kn=p2, p3_service_kn=p3, p4_service_kn=p1, spacing_mm=s1,
                                   spacing23_mm=s2, spacing34_mm=s1, m2_along_knm=m, m3_along_knm=-m, m1_across_knm=mb, m4_across_knm=mb,
                                   pile_action=action, safe_load_kn=1000 if action == "friction" else 1400)
        r = design_combined_pile_cap(inp)
        n += 1
        json.dumps(r, allow_nan=False)
        if r["status"] == "stopped":
            assert r["stop_message"].startswith(("No layout up to", "No depth up to 3 m")), r["stop_message"]
            continue
        d = r["data"]
        if r["status"] == "not_ok":
            assert set(_failed(r)) <= {f"bearing_{k}" for k in range(1, 5)}, _failed(r)
            continue
        n_ok += 1
        assert len(d["columns"]) == cols and len(d["bands"]) == cols and d["r_max"] <= inp.safe_load_kn + 1e-6
        assert all(b0["hi"] <= b1["lo"] + 1e-6 for b0, b1 in itertools.pairwise(d["bands"]))
        assert sorted(c for pz in d["punching"] for c in pz["cols"]) == list(range(1, cols + 1))
        assert int(d["layout"].split("x")[0]) <= cpc.most_along(inp)
        for o in d["one_way"]:
            assert o["tau"] <= o["tc"] + 1e-9
    assert n == 32 and n_ok >= 28
