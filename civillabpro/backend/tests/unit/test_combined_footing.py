"""Combined footing engine (STR-020): plan, statics, sections, checks, detailing."""

import itertools
import json
import math

import pytest
from pydantic import ValidationError

from app.modules.structural.domain import combined_footing as cf
from app.modules.structural.domain.combined_footing import CombinedFootingInput, design_combined_footing


def _failed(r):
    return [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check" and not i["ok"]]


def test_worked_example():
    r = design_combined_footing(CombinedFootingInput())
    d = r["data"]
    assert r["status"] == "ok" and r["key_results"][0]["value"] == "6100 x 1950 x 900"
    assert (d["a"], d["L"], d["B"], d["D"]) == (975, 6100, 1950, 900)
    assert d["x_r"] == pytest.approx(1200 * 3600 / 2100)
    assert d["e"] == pytest.approx(975 + 1200 * 3600 / 2100 - 3050)
    assert d["q_max"] <= 200 and d["q_min"] > 0
    # sagging at the outer faces, hogging between the columns; the greatest of each nearly equal (the plan was chosen so)
    assert d["m_faces"][0] > 0 and d["m_faces"][3] > 0 and d["m_hog"] > 0
    assert abs(d["m_hog"] - d["m_pos"]) < 0.05 * d["m_pos"]
    assert d["faces"][1] < d["x_hog"] < d["faces"][2]
    assert [p["cols"] for p in d["punching"]] == [[1], [2]] and all(p["tau"] <= p["allow"] for p in d["punching"])


def test_statics_close_and_match_point_loads_outside_the_columns():
    inp = CombinedFootingInput()
    for a, L, B in ((975, 6100, 1950), (700, 6400, 2500), (200, 4550, 2600)):
        plan = cf.make_plan(inp, a, L, B)
        st = cf.Statics(plan, 1.5)
        assert st.shear(L) == pytest.approx(0, abs=1e-6) and st.moment(L) == pytest.approx(0, abs=1e-6)
        assert (st.q(0) + st.q(L)) / 2 * L / 1000 * B / 1000 == pytest.approx(sum(st.pu))
        for x in (st.faces()[0] - 1, st.faces()[1] + 1, (st.faces()[1] + st.faces()[2]) / 2, st.faces()[3] + 1):
            point = st.Bm * ((x / 1000) ** 2 / 2 * st.q0 + st.k * (x / 1000) ** 3 / 6) - sum(
                pu * (x - c.x) / 1000 for pu, c in zip(st.pu, plan.cols, strict=True) if c.x < x)
            assert st.moment(x) == pytest.approx(point, abs=1e-9)
        # spread over the columns, shear and moment are continuous
        for x in st.faces():
            assert st.shear(x - 1e-6) == pytest.approx(st.shear(x + 1e-6), abs=1e-3)


def test_property_line_puts_column_1_at_the_end():
    r = design_combined_footing(CombinedFootingInput(left_end_mm=200))
    d = r["data"]
    assert r["status"] == "ok" and d["a"] == 200 and d["L"] == cf.length_centred(200, 1200 * 3600 / 2100)
    assert d["m_faces"][0] == pytest.approx(0, abs=1e-9)  # no overhang, no moment at the outer face
    assert not any(s["where"] == "left of column 1" for s in d["shear"])
    p1 = d["punching"][0]
    dp = p1["d"]
    assert p1["b0"] == pytest.approx(2 * (400 + dp / 2) + (400 + dp))  # three sides: the end of the footing is the fourth
    assert d["bands"][0]["lo"] == 0


def test_validation():
    with pytest.raises(ValidationError, match="300 mm apart"):
        CombinedFootingInput(spacing_mm=650)
    with pytest.raises(ValidationError, match="cannot cut column 1"):
        CombinedFootingInput(left_end_mm=150)
    with pytest.raises(ValidationError, match="strap"):
        CombinedFootingInput(left_end_mm=300, p1_service_kn=2000)
    with pytest.raises(ValidationError, match="does not reach past column 2"):
        CombinedFootingInput(left_end_mm=500, length_mm=4200)
    with pytest.raises(ValidationError, match="would cut a column"):
        CombinedFootingInput(length_mm=3000)
    with pytest.raises(ValidationError, match="wider than both columns"):
        CombinedFootingInput(width_mm=500, column1_width_mm=500)
    # with the length entered as well, the heavier column can sit at the property line: the pressure is then not uniform
    r = design_combined_footing(CombinedFootingInput(left_end_mm=300, p1_service_kn=2000, length_mm=5400, width_mm=3400))
    assert r["data"]["e"] < -100 and r["data"]["q_u_left"] > r["data"]["q_u_right"]


def test_given_length_is_centred_and_given_plan_is_kept():
    r = design_combined_footing(CombinedFootingInput(length_mm=6600))
    assert r["data"]["a"] == cf.left_end_centred(6600, 1200 * 3600 / 2100) and abs(r["data"]["e"]) <= 12.5 + 1e-9
    r = design_combined_footing(CombinedFootingInput(length_mm=6400, left_end_mm=700, width_mm=2500))
    d = r["data"]
    assert (d["L"], d["a"], d["B"]) == (6400, 700, 2500) and d["e"] == pytest.approx(700 + 1200 * 3600 / 2100 - 3200)


def test_least_depth_and_entered_depth():
    inp = CombinedFootingInput()
    r = design_combined_footing(inp)
    d = r["data"]
    plan = cf.make_plan(inp, d["a"], d["L"], d["B"])
    st = cf.Statics(plan, inp.load_factor)
    assert cf.passes(cf.trial(inp, plan, st, d["D"], d["cover"]))
    assert not cf.passes(cf.trial(inp, plan, st, d["D"] - 50, d["cover"]))
    thin = design_combined_footing(CombinedFootingInput(length_mm=6100, width_mm=1950, depth_mm=600))
    assert thin["status"] == "not_ok" and all(f.startswith(("shear", "punching")) for f in _failed(thin))
    assert any("fails a shear check" in f["message"] for f in thin["sheet"]["flags"])
    stop = design_combined_footing(CombinedFootingInput(length_mm=6100, width_mm=1950, depth_mm=200, p1_service_kn=3000, p2_service_kn=3000))
    assert stop["status"] == "stopped" and stop["stop_message"].startswith("The depth entered needs compression steel")


def test_left_end_balances_the_moments_and_keeps_the_footing_longer_than_wide():
    inp = CombinedFootingInput()
    ends = cf.left_ends(inp)
    r = design_combined_footing(inp)
    assert r["data"]["a"] == min(ends, key=lambda a: (cf.balance(inp, a), a))
    close = CombinedFootingInput(spacing_mm=1050, p1_service_kn=1500, p2_service_kn=1500, sbc_kn_m2=250)
    r = design_combined_footing(close)
    d = r["data"]
    assert r["status"] == "ok" and d["L"] >= d["B"]
    assert [p["cols"] for p in d["punching"]] == [[1, 2]]  # the two perimeters overlap: one outline round both
    assert [sc["where"] for sc in d["shear"]] == ["left of column 1", "right of column 2"]  # the gap between them is less than d


def test_merged_punching_outline():
    inp = CombinedFootingInput(spacing_mm=1050, p1_service_kn=1500, p2_service_kn=1500, sbc_kn_m2=250, column2_width_mm=600)
    plan = cf.make_plan(inp, 1300, 3650, 3650)
    st = cf.Statics(plan, 1.5)
    (p,) = cf.punching_zones(plan, st, 700)
    x0, x1 = 1300 - 200 - 350, 1300 + 1050 + 225 + 350
    h1, h2 = 400 + 700, 600 + 700
    assert p.b0 == pytest.approx(2 * (x1 - x0) + h1 + h2 + (h2 - h1))
    overlap = (1300 + 200 + 350) - (1300 + 1050 - 225 - 350)
    area = (400 + 700) * (h1) + (450 + 700) * h2 - overlap * h1
    assert p.vp == pytest.approx(sum(st.pu) - st.q(1825) * area / 1e6, rel=2e-3)  # q nearly uniform here


def test_bends_and_widening():
    bottom = design_combined_footing(CombinedFootingInput(sbc_kn_m2=300, p1_service_kn=2500, p2_service_kn=800, column1_width_mm=450,
                                                          column1_depth_mm=450, column2_width_mm=450, column2_depth_mm=450, spacing_mm=2400, fck=30))
    assert bottom["status"] == "ok" and bottom["data"]["bent_bottom"]
    assert bottom["bbs"]["items"][0]["shape"] == "bent up 90 deg both ends"
    band = design_combined_footing(CombinedFootingInput(sbc_kn_m2=450, p1_service_kn=600, p2_service_kn=800, column1_width_mm=450, column1_depth_mm=450,
                                                        column2_width_mm=450, column2_depth_mm=450, spacing_mm=4000, fck=20, exposure="mild"))
    assert band["status"] == "ok" and all(b["bent"] for b in band["data"]["bands"])
    wide = design_combined_footing(CombinedFootingInput(sbc_kn_m2=600, p1_service_kn=600, p2_service_kn=2000, column1_width_mm=450, column1_depth_mm=450,
                                                        column2_width_mm=450, column2_depth_mm=450, spacing_mm=4000, fck=20, exposure="mild"))
    assert wide["status"] == "ok" and any("so that the bars across can be anchored" in f["message"] for f in wide["sheet"]["flags"])
    narrow = design_combined_footing(CombinedFootingInput(sbc_kn_m2=600, p1_service_kn=600, p2_service_kn=2000, column1_width_mm=450,
                                                          column1_depth_mm=450, column2_width_mm=450, column2_depth_mm=450, spacing_mm=4000, fck=20,
                                                          exposure="mild", left_end_mm=225, width_mm=650))
    assert narrow["status"] == "stopped" and "bars across cannot be developed" in narrow["stop_message"]


def test_schedule_quantities_drawing_and_charts():
    r = design_combined_footing(CombinedFootingInput())
    items = r["bbs"]["items"]
    assert [i["description"].split(",")[0] for i in items] == ["Bars along", "Bars along", "Bars across", "Bars across"]
    rf = r["reinforcement"]
    assert items[2]["count"] == rf["bands"][0]["count"] + rf["bands"][1]["count"]  # same bars in both bands: one row
    assert items[3]["count"] == rf["dist"]["count"] == sum(s["count"] for s in rf["dist"]["segments"])
    assert items[0]["cutting_length_mm"] == 6100 - 100 and items[2]["cutting_length_mm"] == 1950 - 100
    assert r["bbs"]["total_weight_kg"] == pytest.approx(sum(i["weight_kg"] for i in items), abs=0.02)
    assert r["quantities"]["concrete_m3"] == pytest.approx(6.1 * 1.95 * 0.9, abs=1e-3)
    assert [v["id"] for v in r["drawing"]["views"]] == ["plan", "elevation", "section"]
    m = r["charts"][0]["series"][0]["points"]
    assert m[0] == [0.0, 0.0] and m[-1][1] == pytest.approx(0, abs=0.01)
    assert min(y for _, y in m) == pytest.approx(-r["data"]["m_hog"], abs=0.01)
    json.dumps(r, allow_nan=False)


def test_distribution_counts_leave_no_gap_wider_than_the_spacing():
    bands = [{"lo": 0.0, "hi": 900.0}, {"lo": 2500.0, "hi": 3600.0}]
    segs = cf_det().distribution_counts(5000.0, 50.0, bands, 200.0)
    assert [s["count"] for s in segs] == [0, 7, 6]  # nothing beyond a band at the end; 1600 / 200 less one; 1350 / 200 rounded down
    # between the bands: 7 bars leave 8 gaps of 200 over 1600


def cf_det():
    from app.modules.structural.domain import combined_footing_detailing

    return combined_footing_detailing


def test_every_line_cites_a_reference():
    for kw in ({}, dict(left_end_mm=200), dict(length_mm=6400, left_end_mm=700, width_mm=2500)):
        r = design_combined_footing(CombinedFootingInput(**kw))
        for s in r["sheet"]["sections"]:
            for i in s["items"]:
                assert i["ref"], i


def test_sweep_never_breaks_and_ok_results_are_self_consistent():
    grid = itertools.product((300, 450), ((600, 1500), (1200, 1200), (2200, 900)), (100, 250, 450), (1800, 4000), ((20, 415), (30, 500)))
    n = n_ok = 0
    for b, (p1, p2), sbc, s, (fck, fy) in grid:
        try:
            inp = CombinedFootingInput(column1_width_mm=b, column1_depth_mm=b, column2_width_mm=b, column2_depth_mm=b, p1_service_kn=p1, p2_service_kn=p2,
                                       sbc_kn_m2=sbc, spacing_mm=s, fck=fck, fy=fy, exposure="mild" if fck == 20 else "moderate")
        except ValidationError:
            continue
        r = design_combined_footing(inp)
        n += 1
        json.dumps(r, allow_nan=False)
        assert r["status"] != "stopped", (b, p1, p2, sbc, s, fck, fy, r["stop_message"])
        d = r["data"]
        if r["status"] == "not_ok":
            assert set(_failed(r)) <= {"bearing1", "bearing2"}, _failed(r)
        assert d["q_max"] <= sbc + 1e-6 and d["q_min"] >= -1e-6 and d["L"] >= d["B"]
        assert d["as_prov_bottom"] >= d["as_bottom"] - 1e-6 and d["as_prov_top"] >= d["as_top"] - 1e-6
        assert all(b_["as_prov"] >= b_["as_req"] - 1e-6 for b_ in d["bands"])
        assert all(sc["tau"] <= sc["tc"] + 1e-9 for sc in d["shear"]) and all(p["tau"] <= p["allow"] + 1e-9 for p in d["punching"])
        assert math.isfinite(d["m_hog"]) and d["D"] >= 300
        n_ok += r["status"] == "ok"
    assert n == 72 and n_ok >= 45
    # what does not pass is the bearing under small, heavily loaded columns (reported with its remedy), never a stop


def test_column_moments_move_the_plan_and_enter_the_statics_as_couples():
    base = design_combined_footing(CombinedFootingInput())["data"]
    inp = CombinedFootingInput(m2_service_knm=150)
    assert inp.resultant_offset() == pytest.approx((1200 * 3600 + 150_000) / 2100)
    r = design_combined_footing(inp)
    d = r["data"]
    assert r["status"] == "ok" and abs(d["e"]) <= 25 + 1e-9  # centred on the loads and the moments
    assert d["a"] + d["x_r"] - d["L"] / 2 == pytest.approx(d["e"])
    assert d["x_r"] > base["x_r"] and d["mu2"] == pytest.approx(225)
    assert any("one load case" in f["message"] for f in r["sheet"]["flags"])
    # on a given plan, a clockwise moment at column 2 bears harder on the right; the statics still close
    fixed = dict(length_mm=6100, width_mm=2100, left_end_mm=975)
    plain = design_combined_footing(CombinedFootingInput(**fixed))["data"]
    turned = design_combined_footing(CombinedFootingInput(**fixed, m2_service_knm=150))["data"]
    assert turned["q_u_right"] > plain["q_u_right"] and turned["q_u_left"] < plain["q_u_left"]
    plan = cf.make_plan(CombinedFootingInput(**fixed, m1_service_knm=-80, m2_service_knm=200), 975, 6100, 2100)
    st = cf.Statics(plan, 1.5)
    assert st.moment(6100) == pytest.approx(0, abs=1e-6) and st.shear(6100) == pytest.approx(0, abs=1e-6)
    # across a column the bending jumps by the couple, beyond what the load alone gives
    c = plan.cols[1]
    load_only = cf.Statics(cf.make_plan(CombinedFootingInput(**fixed), 975, 6100, 2100), 1.5)
    jump = (st.moment(c.hi) - st.moment(c.lo)) - (load_only.moment(c.hi) - load_only.moment(c.lo))
    k_shift = st.k - load_only.k  # the pressure itself changes with the moments: take its share out
    q_part = st.Bm * k_shift * ((c.hi / 1000) ** 3 - (c.lo / 1000) ** 3) / 6 + st.Bm * (st.q0 - load_only.q0) * ((c.hi / 1000) ** 2 - (c.lo / 1000) ** 2) / 2
    assert jump - q_part == pytest.approx(1.5 * 200, rel=1e-9)


# ---------------------------------------------------------------------------- moments across and horizontal shears (STR-046, 1.3.0)


def _check(r, cid):
    return next(i for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check" and i["id"] == cid)


def test_nothing_new_entered_changes_nothing():
    r = design_combined_footing(CombinedFootingInput())
    d = r["data"]
    assert r["engine_version"] == "1.4.0" and "IS 875 (Part 1):1987" in r["code_basis"]
    assert d["stability"] is None and d["m_across"] == 0 and d["mb1"] == d["mb2"] == 0
    assert all(b["contact"] == d["B"] and b["mb"] == 0 for b in d["bands"])
    assert not any(s["title"].startswith("7.") for s in r["sheet"]["sections"])
    assert not any("Punching adds" in f["message"] or "Overturning" in f["message"] for f in r["sheet"]["flags"])


def test_across_pressure_keeps_its_resultant_and_centroid():
    pu, B = 1800.0, 2200.0
    h = B / 2000
    for mu in (0.0, 120.0, pu * B / 6000.0, 500.0, 900.0, -900.0):
        pr = cf.across_pressure(pu, mu, B)
        assert pr is not None
        a, k, y0 = pr
        assert cf.across_force(pr, -h, h) == pytest.approx(pu)
        # the moment of the pressure about the axis is the column's moment, heavier side positive
        moment = (a * (h * h - y0 * y0) / 2 + k * (h ** 3 - y0 ** 3) / 3)
        assert moment == pytest.approx(abs(mu), abs=1e-9)
        assert a + k * y0 >= -1e-9  # never tension
        assert (y0 > -h) == (abs(mu) / pu > B / 6000.0 + 1e-12)
    # continuous at the edge of the middle third, and none once the load leaves the width
    at = cf.across_pressure(pu, pu * B / 6000.0, B)
    past = cf.across_pressure(pu, pu * B / 6000.0 * (1 + 1e-9), B)
    assert at is not None and past is not None
    assert at[0] + at[1] * h == pytest.approx(past[0] + past[1] * h)
    assert cf.across_pressure(pu, pu * h, B) is None
    # uniform: the old formula; a moment adds 2 M a^2 (B + b/2)/B^3 on the heavier side
    c = 0.225
    uni = cf.across_moment(cf.across_pressure(pu, 0.0, B), c, h)
    assert uni == pytest.approx(pu / 2.2 * (h - c) ** 2 / 2)
    assert cf.across_moment(cf.across_pressure(pu, 180.0, B), c, h) - uni == pytest.approx(2 * 180 * (h - c) ** 2 * (2.2 + c) / 2.2 ** 3)


def test_moment_across_widens_the_footing_and_designs_the_heavier_side():
    r = design_combined_footing(CombinedFootingInput(m2_across_knm=120))
    d = r["data"]
    assert r["status"] == "ok" and (d["a"], d["L"], d["B"]) == (975, 6100, 2200)  # 1950 without the moment
    Lm, Bm = 6.1, 2.2
    mean = 2310 / (Lm * Bm)
    along = 6 * 2100 * abs(d["e"]) / 1000 / (Bm * Lm * Lm)
    assert d["q_max"] == pytest.approx(mean + along + 6 * 120 / (Lm * Bm * Bm))
    assert d["q_max"] == pytest.approx(199.27, abs=0.01)
    b2 = d["bands"][1]
    assert b2["mb"] == pytest.approx(180) and b2["m"] == pytest.approx(376.0, abs=0.05)
    assert b2["q_heavy"] == pytest.approx(1800 / 2.2 + 6 * 180 / 2.2 ** 2) and b2["q_light"] == pytest.approx(1800 / 2.2 - 6 * 180 / 2.2 ** 2)
    # the bands do not care which side is heavier, nor does the soil
    flipped = design_combined_footing(CombinedFootingInput(m2_across_knm=-120))["data"]
    assert flipped["B"] == d["B"] and flipped["q_max"] == pytest.approx(d["q_max"])
    assert [b["m"] for b in flipped["bands"]] == pytest.approx([b["m"] for b in d["bands"]])
    # bending along is the integral across, which the moment across leaves alone
    plain = design_combined_footing(CombinedFootingInput(width_mm=2200, length_mm=6100, left_end_mm=975))["data"]
    turned = design_combined_footing(CombinedFootingInput(width_mm=2200, length_mm=6100, left_end_mm=975, m2_across_knm=120))["data"]
    assert turned["m_faces"] == pytest.approx(plain["m_faces"]) and turned["m_hog"] == pytest.approx(plain["m_hog"])
    assert [p["vp"] for p in turned["punching"]] == pytest.approx([p["vp"] for p in plain["punching"]])
    assert any("across it." in f["message"] for f in r["sheet"]["flags"])


def test_opposing_moments_across_make_a_triangle_and_widen_until_the_band_bears():
    r = design_combined_footing(CombinedFootingInput(m1_across_knm=400, m2_across_knm=-400))
    d = r["data"]
    assert r["status"] == "ok" and d["B"] == 1950 and d["m_across"] == 0  # the soil sees no moment across
    b1 = d["bands"][0]
    e = 400 / 900
    assert b1["contact"] == pytest.approx(3 * (0.975 - e) * 1000) and b1["q_light"] == 0
    assert b1["q_heavy"] == pytest.approx(2 * 1350 / (3 * (0.975 - e)))
    assert any("triangle of pressure" in f["message"] for f in r["sheet"]["flags"])
    wide = design_combined_footing(CombinedFootingInput(m1_across_knm=950, m2_across_knm=-950))
    assert wide["status"] == "ok" and wide["data"]["B"] == 2150 and 950 / 900 < 2.15 / 2 and 950 / 900 >= 2.10 / 2
    assert any("bears on the soil" in f["message"] for f in wide["sheet"]["flags"])
    stop = design_combined_footing(CombinedFootingInput(length_mm=6100, width_mm=1950, left_end_mm=975, m1_across_knm=950, m2_across_knm=-950))
    assert stop["status"] == "stopped" and "enter a larger width" in stop["stop_message"]


def test_horizontal_shears_turn_the_footing_about_its_underside():
    kw = dict(h1_along_kn=40, h2_along_kn=60, h1_across_kn=25, h2_across_kn=-10, pd1_service_kn=600, pd2_service_kn=800)
    inp = CombinedFootingInput(**kw)
    r = design_combined_footing(inp)
    d = r["data"]
    assert r["status"] == "ok"
    D = d["D"] / 1000
    assert d["e"] == pytest.approx(d["a"] + d["x_r"] - d["L"] / 2 + 100 * d["D"] / 2100)
    assert d["mu1"] == pytest.approx(1.5 * 40 * D) and d["mu2"] == pytest.approx(1.5 * 60 * D)
    assert d["m_across"] == pytest.approx(15 * D) and d["mb1"] == pytest.approx(1.5 * 25 * D)
    plan = cf.make_plan(inp, d["a"], d["L"], d["B"])
    st = cf.Statics(plan, 1.5, d["D"])
    assert st.moment(d["L"]) == pytest.approx(0, abs=1e-6) and st.shear(d["L"]) == pytest.approx(0, abs=1e-6)
    # sliding: friction on 0.9 times the dead loads and the footing's concrete
    w_f = 25 * d["L"] * d["B"] * d["D"] / 1e9
    s = d["stability"]
    assert s["w_f"] == pytest.approx(w_f) and s["h"] == pytest.approx(math.hypot(100, 15))
    assert s["fs"] == pytest.approx(0.5 * 0.9 * (1400 + w_f) / math.hypot(100, 15))
    assert _check(r, "sliding")["ok"] and r["key_results"][-3]["label"] == "Sliding factor of safety"
    # overturning along about the right end (the shears push right), across about the top edge
    ot = {o["id"]: o for o in s["overturning"]}
    assert ot["overturning_along"]["about"] == "the right end" and ot["overturning_along"]["m_o"] == pytest.approx(100 * D)
    x1, x2 = d["x1"] / 1000, d["x2"] / 1000
    assert ot["overturning_along"]["m_r"] == pytest.approx(600 * (d["L"] / 1000 - x1) + 800 * (d["L"] / 1000 - x2) + w_f * d["L"] / 2000)
    assert ot["overturning_across"]["about"] == "the top edge of the plan"
    assert ot["overturning_across"]["m_r"] == pytest.approx((1400 + w_f) * d["B"] / 2000)
    assert any("horizontal shears are one load case" in f["message"] for f in r["sheet"]["flags"])


def test_sliding_and_overturning_fail_with_their_verdicts():
    r = design_combined_footing(CombinedFootingInput(h1_along_kn=300, h2_along_kn=300, pd1_service_kn=500, pd2_service_kn=600, friction=0.3))
    assert r["status"] == "not_ok" and not _check(r, "sliding")["ok"]
    assert _check(r, "sliding")["util"] == pytest.approx(1.4 / r["data"]["stability"]["fs"], abs=1e-3)
    # a large moment across on light dead loads: the soil bears it, overturning (with 0.9 and 1.4) does not
    r = design_combined_footing(CombinedFootingInput(m1_across_knm=300, m2_across_knm=300, pd1_service_kn=100, pd2_service_kn=100))
    c = _check(r, "overturning_across")
    assert not c["ok"] and r["status"] == "not_ok" and r["data"]["q_min"] > 0
    assert _failed(r) == ["overturning_across"]
    assert design_combined_footing(CombinedFootingInput(m1_across_knm=300, m2_across_knm=300, pd1_service_kn=150, pd2_service_kn=200))["status"] == "ok"
    # the moments to the left turn the footing about its left end
    r = design_combined_footing(CombinedFootingInput(m1_service_knm=-100, m2_service_knm=-100, pd1_service_kn=600, pd2_service_kn=800))
    assert r["data"]["stability"]["overturning"][0]["about"] == "the left end" and _check(r, "overturning_along")["ok"]


def test_dead_loads_are_validated_and_needed_for_horizontal_shears():
    with pytest.raises(ValidationError, match="enter the dead load of each column"):
        CombinedFootingInput(h1_along_kn=50)
    with pytest.raises(ValidationError, match="both columns, or of neither"):
        CombinedFootingInput(pd1_service_kn=500)
    with pytest.raises(ValidationError, match="cannot be more than its service load"):
        CombinedFootingInput(pd1_service_kn=950, pd2_service_kn=800)
    # moments without dead loads: designed, overturning not checked and said so
    r = design_combined_footing(CombinedFootingInput(m2_across_knm=100))
    assert r["data"]["stability"] is None and any("Overturning (Cl. 20.1) is not checked" in f["message"] for f in r["sheet"]["flags"])
    assert any("Punching adds the share" in f["message"] for f in r["sheet"]["flags"])


def test_the_width_is_the_least_at_the_depth_it_takes():
    kw = dict(h1_along_kn=-120, h2_along_kn=-80, h2_across_kn=60, pd1_service_kn=650, pd2_service_kn=850, fy=500, friction=0.4)
    inp = CombinedFootingInput(**kw)
    r = design_combined_footing(inp)
    d = r["data"]
    cover = cf.effective_cover(inp)
    assert r["status"] == "ok" and cf.pressure_ok(inp, cf.make_plan(inp, d["a"], d["L"], d["B"]), d["D"])
    # 50 mm narrower the footing is deeper, and the shears' moment then needs the width back
    narrower = cf.make_plan(inp, d["a"], d["L"], d["B"] - 50)
    t, _ = cf.select_depth(inp, narrower, cover)
    assert t is not None and t.D > d["D"] and not cf.pressure_ok(inp, narrower, t.D)
    assert cf.least_width(inp, d["L"], d["a"], d["D"]) == d["B"] - 50
    assert any(i["title"].startswith("Widened in 50 mm steps until the pressure") for s in r["sheet"]["sections"] for i in s["items"])
    # with the depth entered, the width is simply the least at that depth
    r = design_combined_footing(CombinedFootingInput(**kw, depth_mm=1200))
    d = r["data"]
    assert d["D"] == 1200 and d["B"] == cf.least_width(inp, d["L"], d["a"], 1200.0)


def test_sweep_of_moments_and_shears_never_breaks():
    grid = itertools.product((0, 150), (-200, 0, 250), (0, 80), (0, -60))
    n = 0
    for m_along, m_across, hx, hy in grid:
        kw = dict(m2_service_knm=m_along, m1_across_knm=m_across, m2_across_knm=m_across / 2, h1_along_kn=hx, h2_across_kn=hy)
        if hx or hy:
            kw.update(pd1_service_kn=600, pd2_service_kn=800)
        r = design_combined_footing(CombinedFootingInput(**kw))
        n += 1
        json.dumps(r, allow_nan=False)
        assert r["status"] == "ok", (kw, _failed(r), r["stop_message"])
        d = r["data"]
        assert d["q_max"] <= 200 + 1e-6 and d["q_min"] >= -1e-6
        assert all(b["as_prov"] >= b["as_req"] - 1e-6 for b in d["bands"])
        assert all(p["tau"] <= p["allow"] + 1e-9 for p in d["punching"])
    assert n == 24


# ---------------------------------------------------------------------------- punching with the moment about the perimeter (STR-049, 1.4.0)

EDGE = dict(left_end_mm=200, p1_service_kn=1200, p2_service_kn=1500, sbc_kn_m2=600, spacing_mm=2400, m1_service_knm=-100)


def _punch(r, cols):
    return next(p for p in r["data"]["punching"] if p["cols"] == cols)


def test_a_perimeter_cut_by_the_end_carries_the_loads_offset_from_its_centroid(monkeypatch):
    r = design_combined_footing(CombinedFootingInput(**EDGE))
    d = r["data"]
    assert r["status"] == "ok" and d["D"] == 850
    p = _punch(r, [1])
    # three sides, open at the left end: the centroid lies inward of the column, so its load turns the perimeter toward the end
    assert p["carries"] and p["x_bar"] > d["x1"] and p["m_load"] == pytest.approx(d["pu1"] * (d["x1"] - p["x_bar"]) / 1000, rel=1e-5)
    assert p["m_cols"] == pytest.approx(d["mu1"]) and p["m_pressure"] < 0  # the pressure within also lies toward the end, and resists
    sh = p["moments"]["L"]
    assert sh["m"] == pytest.approx(p["m_cols"] + p["m_load"] - p["m_pressure"], abs=1e-5) and sh["m"] < 0
    assert sh["c"] == pytest.approx(p["x_bar"], abs=1e-3)  # the stress is greatest at the ends of the sides, on the footing's edge
    assert p["tau"] == pytest.approx(p["tau_v"] + sh["tau"], abs=2e-6) and "B" not in p["moments"]
    check = next(i for s in r["sheet"]["sections"] for i in s["items"] if i.get("id") == "punching_1")
    assert check["lhs_label"] == "tau_v = tau_V + tau_M,L" and check["ref"].endswith("Cl. 31.6.2.2, 31.6.3")
    titles = [i["title"] for s in r["sheet"]["sections"] for i in s["items"]]
    assert any(t.startswith("Moment along about the centroid of the perimeter, x_bar = ") for t in titles)
    assert any("Punching adds the share" in f["message"] for f in r["sheet"]["flags"])
    # 50 mm less passes on the loads alone, but not with the share: the share sets the depth
    thinner = design_combined_footing(CombinedFootingInput(**EDGE, depth_mm=800))
    assert thinner["status"] != "ok" and set(_failed(thinner)) <= {"punching_1", "punching_2"} and _failed(thinner)
    real = cf.punching.stress
    monkeypatch.setattr(cf.punching, "stress", lambda s, v, mx=0.0, my=0.0: real(s, v, 0.0, 0.0))
    assert design_combined_footing(CombinedFootingInput(**EDGE, depth_mm=800))["status"] == "ok"


def test_a_perimeter_centred_on_a_column_without_moments_carries_none():
    r = design_combined_footing(CombinedFootingInput())
    for p in r["data"]["punching"]:
        assert p["carries"] and p["moments"] == {} and p["tau"] == p["tau_v"]
        assert p["m_load"] == pytest.approx(0, abs=1e-9) and p["m_pressure"] == pytest.approx(0, abs=1e-9)
    checks = [i for s in r["sheet"]["sections"] for i in s["items"] if i.get("id", "").startswith("punching")]
    assert [c["lhs_label"] for c in checks] == ["tau_v", "tau_v"]
    assert not any("Punching adds" in f["message"] or "one edge of the footing" in f["message"] for f in r["sheet"]["flags"])


def test_a_merged_perimeter_takes_both_columns_about_its_centroid():
    kw = dict(spacing_mm=1050, p1_service_kn=1500, p2_service_kn=1500, sbc_kn_m2=250, m1_service_knm=250, m1_across_knm=150, m2_across_knm=-200)
    r = design_combined_footing(CombinedFootingInput(**kw))
    d = r["data"]
    (p,) = d["punching"]
    assert p["cols"] == [1, 2] and p["carries"]
    assert p["m_load"] == pytest.approx((d["pu1"] * (d["x1"] - p["x_bar"]) + d["pu2"] * (d["x2"] - p["x_bar"])) / 1000, rel=1e-4)
    assert p["m_cols"] == pytest.approx(d["mu1"] + d["mu2"]) and p["moments"]["B"]["m"] == pytest.approx(d["mb1"] + d["mb2"])
    assert p["moments"]["B"]["a1"] == p["moments"]["L"]["a2"] and p["tau"] <= p["allow"]


def test_a_perimeter_from_side_to_side_carries_no_moment():
    kw = dict(length_mm=6100, width_mm=1800, left_end_mm=975, depth_mm=1200, column1_width_mm=700, column2_width_mm=700, p1_service_kn=800,
              p2_service_kn=1000, m2_service_knm=50)
    r = design_combined_footing(CombinedFootingInput(**kw))
    assert r["status"] == "ok"
    for p in r["data"]["punching"]:
        assert not p["carries"] and p["moments"] == {} and p["x_bar"] is None and p["tau"] == p["tau_v"]
    assert sum("runs from one edge of the footing to the opposite one" in f["message"] for f in r["sheet"]["flags"]) == 2
