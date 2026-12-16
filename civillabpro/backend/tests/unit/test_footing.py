"""Footing engine: the worked example, each rule, stop states, validation and a sweep."""

import itertools
import json
import math

import pytest
from pydantic import ValidationError

from app.engineering import is456
from app.engineering.rebar import bar_area, bar_unit_weight
from app.modules.structural.domain import footing as ft
from app.modules.structural.domain.footing import FootingInput, design_footing


def checks(res):
    return {i["id"]: i for s in res["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"}


def test_worked_example():
    r = design_footing(FootingInput())
    d = r["data"]
    assert r["status"] == "ok" and r["checks_passed"] == r["checks_total"]
    assert (d["L"], d["B"]) == (2200.0, 2050.0) and d["cover"] == 50.0
    assert d["q_max"] == pytest.approx(880 / (2.2 * 2.05))
    assert d["qu"] == pytest.approx(1200 / (2.2 * 2.05))
    a_l = (2200 - 450) / 2
    assert d["m_l"] == pytest.approx(d["qu"] * 2.05 * (a_l / 1000) ** 2 / 2, rel=1e-9)
    assert d["D"] == 450.0 and d["dia"] == 20
    # the depth is the least with straight bars: 50 mm less has no straight-bar design (bent ends are the fallback)
    assert not d["bent_ends"]
    for dia in ft.FOOTING_BAR_DIAMETERS:
        t = ft.trial(FootingInput(), 2200, 2050, 400.0, dia, 50.0, ft.factored_pressure(FootingInput(), 2200, 2050))
        assert not (t.ok_flexure and t.ok_spacing and t.ok_shear and t.ok_anchorage and not t.bent_ends)
    assert d["ks"] == 1.0  # 0.5 + 300/450 = 1.17, not more than 1
    assert d["tau_p_allow"] == pytest.approx(1.0 * 0.25 * 5)


def test_plan_sizing_with_moments_keeps_contact_and_bearing():
    inp = FootingInput(m_l_service_knm=150, m_b_service_knm=40)
    r = design_footing(inp)
    d = r["data"]
    assert d["q_max"] <= 200 + 1e-6 and d["q_min"] >= -1e-6
    # one step smaller fails one of the two limits
    L, B = d["L"] - 50, d["B"] - 50
    pr = ft.service_pressures(inp, L / 1000, B / 1000)
    assert pr.q_max > 200 or pr.q_min < 0
    assert any("varies linearly under the moments" in f["message"] for f in r["sheet"]["flags"])


def test_central_band_rule():
    r = design_footing(FootingInput(length_mm=4000, width_mm=2000, column_depth_mm=600, p_service_kn=1200))
    d = r["data"]
    beta = 2.0
    band_req = d["as_b"] * 2 / (beta + 1)
    assert d["n_b_outer"] > 0
    assert d["n_b_band"] * bar_area(d["dia"]) >= band_req - 1e-6
    assert checks(r)["band"]["ok"]
    items = [i for i in r["bbs"]["items"] if "outer" in i["description"]]
    assert items and items[0]["count"] == 2 * d["n_b_outer"]


def test_nearly_square_footing_spreads_the_short_bars_uniformly():
    n_band, s_band, n_out, s_out, area = ft.bars_short_direction(2000.0, 2200.0, 2050.0, 16, 300.0, 50.0)
    assert s_band == s_out  # one uniform spacing over the length
    assert n_band * bar_area(16) >= 2000 * 2 / (2200 / 2050 + 1) - 1e-6
    assert area >= 2000


def test_entered_depth_is_checked_as_it_is():
    r = design_footing(FootingInput(length_mm=2200, width_mm=2050, depth_mm=350))
    c = checks(r)
    assert r["status"] == "not_ok" and r["data"]["D"] == 350
    assert not c["punching"]["ok"]
    assert any("depth entered fails a shear check" in f["message"] for f in r["sheet"]["flags"])


def test_bearing_failure_is_reported_with_the_remedy():
    r = design_footing(FootingInput(column_width_mm=230, column_depth_mm=230, p_service_kn=1000, fck=30))
    c = checks(r)
    assert not c["bearing"]["ok"] and r["status"] == "not_ok"
    assert c["bearing"]["rhs"] == pytest.approx(0.45 * 30 * 2)  # sqrt(A1/A2) capped at 2
    assert any("dowels" in f["message"] for f in r["sheet"]["flags"])


def test_bearing_area_stays_within_a_one_in_two_frustum():
    r = design_footing(FootingInput(column_width_mm=500, column_depth_mm=2000, p_service_kn=1200, sbc_kn_m2=100))
    d, c = r["data"], checks(r)
    assert r["status"] == "ok" and (d["L"], d["B"], d["D"]) == (4500, 3000, 350)
    by_plan = min(d["L"] / 2000, d["B"] / 500, 2.0)  # 2.0: the plan alone would allow the full increase
    by_depth = 1 + 4 * d["D"] / 2000  # 1.7: the frustum reaches only 2 D beyond each face
    assert by_depth < by_plan and c["bearing"]["rhs"] == pytest.approx(0.45 * 25 * by_depth)


def test_anchorage_drives_the_bar_size():
    r = design_footing(FootingInput())
    d = r["data"]
    avail = min((2200 - 450) / 2, (2050 - 300) / 2) - 50
    assert d["ld"] <= avail and d["ld"] == pytest.approx(is456.development_length(d["dia"], 25, 415))
    assert is456.development_length(25, 25, 415) > avail  # T25 would not fit the projection


def test_cover_rules():
    assert ft.effective_cover(FootingInput()) == 50.0
    assert ft.effective_cover(FootingInput(exposure="severe", fck=30)) == 50.0
    assert ft.effective_cover(FootingInput(exposure="extreme", fck=40)) == 75.0
    r = design_footing(FootingInput(clear_cover_mm=40))
    assert not checks(r)["cover"]["ok"]


def test_stop_and_validation():
    r = design_footing(FootingInput(length_mm=4000, width_mm=4000, depth_mm=200, p_service_kn=3000, sbc_kn_m2=300))
    assert r["status"] == "stopped" and r["bbs"] is None
    for bad in (dict(length_mm=2000), dict(length_mm=400, width_mm=2000), dict(length_mm=2000, width_mm=250), dict(p_service_kn=0),
                dict(fck=45), dict(clear_cover_mm=30), dict(unknown=1)):
        with pytest.raises(ValidationError):
            FootingInput(**bad)


def test_schedule_quantities_and_drawing():
    r = design_footing(FootingInput())
    d = r["data"]
    items = r["bbs"]["items"]
    assert items[0]["count"] == d["n_l"] and items[0]["cutting_length_mm"] == 2200 - 100
    assert items[1]["cutting_length_mm"] == 2050 - 100
    for it in items:
        assert it["weight_kg"] == pytest.approx(it["count"] * it["cutting_length_mm"] / 1000 * bar_unit_weight(it["dia"]), abs=0.01)
    q = r["quantities"]
    assert q["concrete_m3"] == pytest.approx(2.2 * 2.05 * 0.45, abs=1e-3) and q["formwork_m2"] == pytest.approx(2 * (2.2 + 2.05) * 0.45, abs=1e-3)
    plan, sec = r["drawing"]["views"]
    assert plan["id"] == "plan" and sec["id"] == "elevation"
    assert "NaN" not in json.dumps(r, allow_nan=False)


def test_every_line_cites_a_reference():
    for kw in ({}, dict(m_l_service_knm=80), dict(length_mm=4000, width_mm=2000, column_depth_mm=600)):
        r = design_footing(FootingInput(**kw))
        for s in r["sheet"]["sections"]:
            for i in s["items"]:
                assert i["ref"], i


def test_sweep_never_breaks_and_ok_results_are_self_consistent():
    grid = itertools.product(((230, 230), (300, 450), (450, 600)), (300, 900, 2500), (0, 60), (100, 200, 400), ((20, 415), (25, 500), (30, 550)))
    n = n_ok = 0
    for (bc, dc), p, m, sbc, (fck, fy) in grid:
        exposure = "mild" if fck == 20 else "moderate"
        r = design_footing(FootingInput(column_width_mm=bc, column_depth_mm=dc, p_service_kn=p, m_l_service_knm=m, sbc_kn_m2=sbc, fck=fck, fy=fy,
                                        exposure=exposure))
        n += 1
        json.dumps(r, allow_nan=False)
        assert r["status"] != "stopped", ((bc, dc), p, m, sbc, fck, fy, r["stop_message"])
        d = r["data"]
        if r["status"] == "not_ok":
            assert [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check" and not i["ok"]] == ["bearing"]
        assert d["q_max"] <= sbc + 1e-6 and d["q_min"] >= -1e-6
        assert d["as_prov_l"] >= d["as_l"] - 1e-6 and d["as_prov_b"] >= d["as_b"] - 1e-6
        assert d["tau_p"] <= d["tau_p_allow"] + 1e-9 and d["tau1_l"] <= d["tc_l"] + 1e-9 and d["tau1_b"] <= d["tc_b"] + 1e-9
        assert d["D"] >= 150 and math.isfinite(d["m_l"])
        if r["status"] == "ok":
            n_ok += 1
    assert n == 162 and n_ok > 100
    # what does not pass is the bearing under small, heavily loaded columns (reported with its remedy), never a stop


def test_short_projections_use_bent_ends():
    r = design_footing(FootingInput(column_width_mm=230, column_depth_mm=230, p_service_kn=300, fy=500))
    d = r["data"]
    assert r["status"] == "ok" and d["bent_ends"]
    avail = min((d["L"] - 230) / 2, (d["B"] - 230) / 2) - 50
    assert avail < d["ld"] <= avail - (4 * d["dia"] + d["dia"]) + 8 * d["dia"]  # straight to the start of the bend (r = 4 phi), plus 8 phi
    item = r["bbs"]["items"][0]
    assert item["shape"] == "bent up 90 deg both ends" and item["dims"]["B"] == 12 * d["dia"]
    assert item["cutting_length_mm"] == math.ceil((d["L"] - 100 + 24 * d["dia"] - 4 * d["dia"]) / 5 - 1e-9) * 5


def test_plan_grows_until_the_bars_can_be_anchored():
    small = dict(column_width_mm=230, column_depth_mm=230, p_service_kn=300, sbc_kn_m2=400, fck=20, exposure="mild")
    inp = FootingInput(**small)
    r = design_footing(inp)
    d = r["data"]
    assert r["status"] == "ok"
    L0, B0 = ft.size_plan(inp)
    assert (L0, B0) == (950.0, 950.0) and d["L"] > L0
    assert any("larger than the 950 x 950 mm" in f["message"] for f in r["sheet"]["flags"])
    # the bars develop at this plan, and the next smaller plan has no design at all
    avail = (d["L"] - 230) / 2 - 50
    assert d["ld"] <= avail - 5 * d["dia"] + 8 * d["dia"]
    smaller = d["L"] - 50
    t, blocked = ft.select_section(inp, smaller, smaller, 50.0, ft.factored_pressure(inp, smaller, smaller))
    assert t is None and blocked
    # an entered plan is never changed: too small a one stops with the remedy
    s = design_footing(FootingInput(**small, length_mm=950, width_mm=950))
    assert s["status"] == "stopped" and "too short to develop" in s["stop_message"] and "larger length and width" in s["stop_message"]


def test_enlarge_plan_keeps_equal_projections_and_never_shrinks():
    assert ft.enlarge_plan(950, 950, 230, 230) == (1000, 1000)
    L, B = ft.enlarge_plan(1350, 1200, 300, 450)
    assert (L, B) == (1400, 1250) and (L - 450) / 2 == (B - 300) / 2


MOMENTS_SET_THE_DEPTH = dict(column_width_mm=300, column_depth_mm=300, p_service_kn=1000, m_l_service_knm=100, m_b_service_knm=80)


def test_punching_adds_the_share_of_the_moments_carried_by_eccentric_shear():
    """STR-049: Cl. 31.3.3 and 31.6.2.2 (interpretation 133). A square perimeter sends 0.4 of each moment through shear."""
    r = design_footing(FootingInput(**MOMENTS_SET_THE_DEPTH))
    d = r["data"]
    assert r["status"] == "ok" and d["D"] == 550.0
    da = (d["d_l"] + d["d_b"]) / 2
    a = 300 + da
    jc = da * a ** 3 / 6 + a * da ** 3 / 6 + da * a * a ** 2 / 2
    for plane, m in (("L", 100), ("B", 80)):
        pm = d["punching_moments"][plane]
        assert pm["gamma"] == pytest.approx(0.4) and pm["m"] == pytest.approx(1.5 * m)
        assert pm["tau"] == pytest.approx(0.4 * 1.5 * m * 1e6 * (a / 2) / jc, abs=1e-6)
    assert d["tau_p"] == pytest.approx(d["tau_p_direct"] + d["punching_moments"]["L"]["tau"] + d["punching_moments"]["B"]["tau"], abs=2e-6)
    c = checks(r)["punching"]
    assert "31.6.2.2" in c["ref"] and c["lhs"] == pytest.approx(d["tau_p"], abs=1e-3) and c["lhs_label"].startswith("tau_v = tau_V + tau_M,L")
    lines = [i for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "step"]
    assert sum("share carried by shear on the perimeter" in i["title"] for i in lines) == 2
    assert any(i["ref"] == "Interpretation 133" for i in lines)
    # 50 mm less passes on the load alone, and fails with the moments' share: the share sets the depth
    inp = FootingInput(**MOMENTS_SET_THE_DEPTH)
    t = ft.trial(inp, d["L"], d["B"], 500.0, d["dia"], d["cover"], ft.factored_pressure(inp, d["L"], d["B"]))
    assert t.tau_p_direct <= t.tau_p_allow < t.tau_p


def test_without_moments_punching_is_the_load_alone():
    d = design_footing(FootingInput())["data"]
    assert d["punching_moments"] == {} and d["tau_p"] == d["tau_p_direct"]


def test_a_perimeter_beyond_the_footing_carries_no_moment():
    r = design_footing(FootingInput(column_width_mm=600, column_depth_mm=600, p_service_kn=300, m_l_service_knm=20, m_b_service_knm=20,
                                    sbc_kn_m2=300, length_mm=1400, width_mm=1400, depth_mm=1000, fck=40, bar_dia_mm=10))
    assert r["data"]["punching_moments"] == {} and r["data"]["tau_p"] == r["data"]["tau_p_direct"]
    assert any("reaches the footing's edge" in f["message"] for f in r["sheet"]["flags"])


def test_the_pressure_varies_linearly_under_the_moments():
    """STR-035 (interpretation 35): bending and shear at each face from the forces on one side of it (Cl. 34.2.3.1), on the side of
    the larger pressure; punching from the load outside the perimeter. Lighter than the largest pressure over the whole footing."""
    kw = dict(m_l_service_knm=150, m_b_service_knm=40, length_mm=2800, width_mm=2400, depth_mm=600, bar_dia_mm=16)
    lin, uni = design_footing(FootingInput(**kw)), design_footing(FootingInput(**kw, pressure_for_design="uniform"))
    dl, du = lin["data"], uni["data"]
    pu, mul, mub = 1.5 * 800, 1.5 * 150, 1.5 * 40
    q0 = pu / (2.8 * 2.4)
    assert dl["q0"] == pytest.approx(q0) and du["q0"] == pytest.approx(du["qu"])
    assert dl["qu"] == pytest.approx(q0 + 6 * mul / (2.4 * 2.8 ** 2) + 6 * mub / (2.8 * 2.4 ** 2)) == pytest.approx(du["qu"])
    assert dl["qu_min"] == pytest.approx(q0 - 6 * mul / (2.4 * 2.8 ** 2) - 6 * mub / (2.8 * 2.4 ** 2))
    # bars along L: the trapezoid beyond the face at x = 0.225 m, from the pressure across the whole width
    qf, qe = q0 + 12 * mul * 0.225 / (2.4 * 2.8 ** 3), q0 + 12 * mul * 1.4 / (2.4 * 2.8 ** 3)
    a = (2.8 - 0.45) / 2
    assert dl["m_l"] == pytest.approx(2.4 * a * a * (qf + 2 * qe) / 6, abs=1e-5)
    assert du["m_l"] == pytest.approx(du["qu"] * 2.4 * a * a / 2, abs=1e-5)
    # the lighter face, from the mirror image of the pressure
    qf2, qe2 = q0 - 12 * mul * 0.225 / (2.4 * 2.8 ** 3), q0 - 12 * mul * 1.4 / (2.4 * 2.8 ** 3)
    assert dl["m_light"]["L"] == pytest.approx(2.4 * a * a * (qf2 + 2 * qe2) / 6, abs=1e-5) and du["m_light"] == {}
    # one-way shear beyond d; punching takes the mean pressure outside the perimeter, the linear part summing to nothing within
    x = 0.225 + dl["d_l"] / 1000
    assert dl["v1_l"] == pytest.approx(2.4 * (a - dl["d_l"] / 1000) * (q0 + 12 * mul * x / (2.4 * 2.8 ** 3) + qe) / 2, abs=1e-5)
    da = (dl["d_l"] + dl["d_b"]) / 2000
    assert dl["vp"] == pytest.approx(q0 * (2.8 * 2.4 - (0.3 + da) * (0.45 + da)), abs=1e-5)
    assert du["vp"] == pytest.approx(du["qu"] * (2.8 * 2.4 - (0.3 + da) * (0.45 + da)), abs=1e-5)
    for key in ("m_l", "m_b", "v1_l", "v1_b", "vp", "as_l", "as_b"):
        assert dl[key] <= du[key] + 1e-9, key
    assert dl["m_b"] < 0.8 * du["m_b"]  # across, the moment in the plane of L sums to nothing: the pressure is the mean plus M_B's
    c = checks(lin)["sagging"]
    assert c["ok"] and c["lhs"] == pytest.approx(min(dl["m_light"].values()), abs=1e-2) and "sagging" not in checks(uni)
    lines = [i for s in lin["sheet"]["sections"] for i in s["items"] if i["kind"] == "step"]
    assert sum("trapezoid of pressure" in i["title"] for i in lines) == 2
    assert any(f["message"].startswith("The factored pressure varies linearly") for f in lin["sheet"]["flags"])
    assert any("safe side with moments" in f["message"] for f in uni["sheet"]["flags"])


def test_without_moments_both_pressures_give_the_same_footing():
    lin, uni = design_footing(FootingInput()), design_footing(FootingInput(pressure_for_design="uniform"))
    assert lin["data"] == uni["data"] and lin["sheet"] == uni["sheet"]
    assert "sagging" not in checks(lin)


def test_the_lighter_face_bending_upward_fails_its_check():
    """A heavy own-weight allowance lets the factored net pressure fall below nought at the lighter edge with contact kept. Where the
    column is large beside the footing, the face there then bends upward, which bottom bars do not carry. Rare, and slight."""
    r = design_footing(FootingInput(column_width_mm=450, column_depth_mm=450, p_service_kn=300, m_l_service_knm=150, self_weight_pct=40,
                                    length_mm=2200, width_mm=1500, sbc_kn_m2=500))
    d = r["data"]
    assert d["q_min"] >= 0 and d["qu_min"] < 0  # in contact, the net factored pressure negative at the edge
    c = checks(r)["sagging"]
    assert d["m_light"]["L"] < 0 and not c["ok"] and r["status"] == "not_ok"


def test_a_perimeter_beyond_the_footing_carries_no_load():
    """The area within a perimeter that reaches beyond the footing is taken within the footing: no punching load, not a negative one."""
    r = design_footing(FootingInput(column_width_mm=600, column_depth_mm=600, p_service_kn=300, sbc_kn_m2=300, length_mm=1400, width_mm=1400,
                                    depth_mm=1000, fck=40, bar_dia_mm=10))
    assert r["data"]["vp"] == 0.0 and r["data"]["tau_p"] == 0.0


# ----------------------------------------------------------------------------- sloped and stepped tops (STR-034)

from app.modules.structural.domain.footing_outline import Outline  # noqa: E402


def failing(res):
    return {k for k, c in checks(res).items() if not c["ok"]}


def test_outline_geometry():
    sl_ = Outline("sloped", 2200, 2000, 600, 200, 600, 400)
    # the prismatoid: the box under D_e, the prism on the level top, the wedges and the four corner pyramids
    rl, rb, h = 800, 800, 400
    assert sl_.volume() == pytest.approx(2200 * 2000 * 200 + 600 * 400 * h + rl * h * 400 + rb * h * 600 + 4 * rl * rb * h / 3)
    assert sl_.height(0, 0) == 600 and sl_.height(1100, 0) == 200 and sl_.height(700, 0) == pytest.approx(200 + 400 * 400 / 800)
    face = sl_.across("L", 300)  # within the level top: the level top's width, widening to B at D_e
    assert (face.top, face.base, face.depth, face.rise) == (400, 2000, 600, 400)
    mid = sl_.across("L", 700)  # halfway down the slope
    assert mid.depth == pytest.approx(400) and mid.top == pytest.approx(2000 - 2 * 800 * 0.5) and mid.rise == pytest.approx(200)
    assert mid.area == pytest.approx(sum(sl_.height(700, -1000 + (i + 0.5) * 0.5) * 0.5 for i in range(4000)), rel=1e-6)
    assert sl_.least_height(500, 300) == pytest.approx(200 + 400 * min((1100 - 500) / 800, (1000 - 300) / 800))
    # rise 400 over a run of 800: 1 in 2 exactly, so the frustum is not limited and the faces need no top formwork
    assert math.isinf(sl_.frustum_reach("L", 450)) and sl_.formwork() == pytest.approx(2 * (2200 + 2000) * 200)
    steep = Outline("sloped", 1400, 1400, 600, 150, 600, 600)
    s = 450 / 400
    assert steep.frustum_reach("L", 450) == pytest.approx(s * 75 / (s - 0.5))
    assert steep.formwork() > 2 * 2800 * 150
    st = Outline("stepped", 2200, 2000, 700, 300, 1200, 1000)
    assert st.volume() == pytest.approx(2200 * 2000 * 300 + 1200 * 1000 * 400)
    assert st.across("L", 500).stepped and st.across("L", 650).depth == 300
    assert st.frustum_reach("L", 450) == pytest.approx(375)  # a tread of 375 against a rise of 400: the frustum stops at the step


def test_flat_footing_is_unchanged_by_the_new_options():
    r = design_footing(FootingInput())
    assert r["engine_version"] == "1.5.0" and r["data"]["top"] == "flat" and r["data"]["D_edge"] == r["data"]["D"] == 450.0
    assert not any(k.endswith(("_step", "_slope")) or "_step_" in k or "_slope_" in k for k in checks(r))
    assert r["checks_total"] == 16 and r["quantities"]["concrete_m3"] == pytest.approx(2.2 * 2.05 * 0.45, abs=1e-3)


@pytest.mark.parametrize("top", ["sloped", "stepped"])
def test_a_shaped_top_saves_concrete_and_passes_at_every_section(top):
    flat, r = design_footing(FootingInput()), design_footing(FootingInput(top=top))
    d = r["data"]
    assert r["status"] == "ok" and r["checks_passed"] == r["checks_total"]
    assert 150 <= d["D_edge"] < d["D"] and r["quantities"]["concrete_m3"] < 0.9 * flat["quantities"]["concrete_m3"]
    assert (d["L"], d["B"]) == (flat["data"]["L"], flat["data"]["B"])  # the plan is from the bearing pressure alone
    c = checks(r)
    if top == "sloped":
        assert {"mulim_slope_L", "mulim_slope_B", "shear_slope_L", "shear_slope_B", "punching_slope"} <= set(c)
        assert len(d["bending"]["L"]) == ft.SLOPE_SECTIONS and len(d["punches"]) == ft.SLOPE_SECTIONS
        assert (d["Lt"], d["Bt"]) == (450 + 150, 300 + 150)
    else:
        assert {"mulim_step_L", "shear_step_L", "punching_step", "anchorage_step_L", "anchorage_step_B"} <= set(c)
        assert [p["around"] for p in d["punches"]] == ["column", "step"]
        o = (d["Lt"] - 450) / 2
        assert o == math.floor(min(2200 - 450, 2050 - 300) / 4 / 50) * 50  # half the shorter projection, down to 50 mm
    # every section beyond the face needs no more steel than is provided
    for along, prov in (("L", d["as_prov_l"]), ("B", d["as_prov_b"])):
        assert max(b["as_flex"] for b in d["bending"][along]) <= d["as_l" if along == "L" else "as_b"] <= prov
    assert all(o["tau"] <= o["tc"] for cuts in d["shear"].values() for o in cuts)
    assert all(p["tau"] <= p["allow"] for p in d["punches"])
    assert c["edge"]["lhs"] == d["D_edge"]


def test_the_least_concrete_is_found_with_both_depths_blank():
    r = design_footing(FootingInput(top="sloped"))
    d, v = r["data"], r["quantities"]["concrete_m3"]
    thinner = design_footing(FootingInput(top="sloped", depth_mm=d["D"], edge_depth_mm=d["D_edge"] - 50)) if d["D_edge"] > 150 else None
    assert thinner is None or thinner["status"] != "ok"
    for other in (d["D"] - 50, d["D"] + 50):
        alt = design_footing(FootingInput(top="sloped", depth_mm=other))
        assert alt["status"] != "ok" or alt["quantities"]["concrete_m3"] >= v
    # with the depth at the column entered, the least edge that passes there
    r6 = design_footing(FootingInput(top="sloped", depth_mm=700))
    assert r6["status"] == "ok" and r6["data"]["D"] == 700 and r6["data"]["D_edge"] == 150


def test_compression_is_taken_on_the_sections_own_width():
    r = design_footing(FootingInput(top="sloped", depth_mm=600, edge_depth_mm=200))
    face = r["data"]["bending"]["L"][0]
    assert face["top_width"] == 300 + 150
    flat = design_footing(FootingInput(depth_mm=600))
    # the same moment and depth: a narrower compression zone needs a deeper neutral axis and more steel
    assert face["m"] == pytest.approx(flat["data"]["m_l"]) and face["as_flex"] > flat["data"]["as_flex_l"]


def test_entered_depths_report_what_fails_beyond_the_faces():
    heavy = dict(column_width_mm=400, column_depth_mm=400, p_service_kn=1800, sbc_kn_m2=250)
    r = design_footing(FootingInput(top="stepped", depth_mm=1000, edge_depth_mm=400, step_offset_mm=300, **heavy))
    assert r["status"] == "not_ok" and failing(r) == {"shear_step_L", "shear_step_B"}
    r = design_footing(FootingInput(top="sloped", depth_mm=600, edge_depth_mm=200, **heavy))
    assert r["status"] == "not_ok" and {"shear_slope_L", "punching_slope"} <= failing(r)
    # a lower step too thin to bend without compression steel at the step's face
    r = design_footing(FootingInput(top="stepped", depth_mm=650, edge_depth_mm=200, step_offset_mm=300, **heavy))
    assert r["status"] == "stopped" and r["stop_message"].startswith("The depths entered need compression steel")


@pytest.mark.parametrize("kw", [dict(depth_mm=500, p_service_kn=1200, sbc_kn_m2=150),
                                dict(top="sloped", depth_mm=500, edge_depth_mm=250, sbc_kn_m2=150)])
def test_an_entered_depth_takes_a_bar_that_passes_shear_where_one_does(kw):
    # T10 or T16 would do for bending, spacing and anchorage, but only a larger bar's steel lifts tau_c enough for shear
    inp = FootingInput(**kw)
    r = design_footing(inp)
    d = r["data"]
    assert r["status"] == "ok"
    pr = ft.factored_pressure(inp, d["L"], d["B"])
    smaller = [ft.trial(inp, d["L"], d["B"], d["D"], dia, 50.0, pr, d["D_edge"]) for dia in ft.FOOTING_BAR_DIAMETERS if dia < d["dia"]]
    assert any(t.ok_flexure and t.ok_spacing and t.ok_anchorage for t in smaller) and not any(t.ok_shear for t in smaller if t.ok_flexure)


def test_shaped_top_validation_and_stops():
    with pytest.raises(ValidationError, match="depth at the edge"):
        FootingInput(top="sloped", depth_mm=500, edge_depth_mm=500)
    FootingInput(top="flat", depth_mm=500, edge_depth_mm=500)  # ignored for a flat top
    r = design_footing(FootingInput(top="sloped", length_mm=1200, width_mm=1100, top_margin_mm=400))
    assert r["status"] == "stopped" and r["stop_message"].startswith("The level top")
    r = design_footing(FootingInput(top="stepped", length_mm=1200, width_mm=1100, step_offset_mm=400))
    assert r["status"] == "stopped" and r["stop_message"].startswith("The upper step")


def test_a_steep_slope_limits_the_frustum_and_needs_top_formwork():
    r = design_footing(FootingInput(top="sloped", sbc_kn_m2=450))
    d = r["data"]
    out = Outline("sloped", d["L"], d["B"], d["D"], d["D_edge"], d["Lt"], d["Bt"])
    assert max(out.slope("L"), out.slope("B")) > 0.5
    assert d["bearing_ratio"] < 2.0 and d["bearing_ratio"] == pytest.approx(min(1 + 2 * out.frustum_reach("L", 450) / 450,
                                                                                1 + 2 * out.frustum_reach("B", 300) / 300, 2.0), abs=1e-6)
    assert r["quantities"]["formwork_m2"] > 2 * (d["L"] + d["B"]) * d["D_edge"] / 1e6
    assert any("top formwork" in f["message"] for f in r["sheet"]["flags"])
    assert "prismatoid" in r["quantities"]["basis"][0]


def test_end_bends_stand_within_the_edge():
    r = design_footing(FootingInput(top="stepped", column_width_mm=230, column_depth_mm=230, p_service_kn=300, sbc_kn_m2=400, fck=20, exposure="mild"))
    d, c = r["data"], checks(r)
    assert r["status"] == "ok" and d["bent_ends"] and c["bend_room"]["lhs"] == 2 * 50 + 12 * d["dia"] <= d["D_edge"]
    assert r["bbs"]["items"][0]["dims"]["B"] == 12 * d["dia"]


def test_shaped_drawing_schedule_and_json():
    for top in ("sloped", "stepped"):
        r = design_footing(FootingInput(top=top, m_l_service_knm=80))
        json.dumps(r, allow_nan=False)
        plan, sec = r["drawing"]["views"]
        outlines = [i for i in sec["items"] if i["t"] == "polyline" and i["closed"] and i["layer"] == "concrete"]
        assert len(outlines) == 1 and len(outlines[0]["points"]) == (6 if top == "sloped" else 8)
        assert any("D_e" in (i.get("text") or "") for i in sec["items"])
        assert any(("level top" if top == "sloped" else "upper step") in (i.get("text") or "") for i in plan["items"])
        assert any("Cl. 34.1.1" in n for n in r["drawing"]["notes"])
        for s in r["sheet"]["sections"]:
            for i in s["items"]:
                assert i["ref"], i
