"""Continuous beam by Tables 12 and 13 (STR-015, STR-043): the worked example, the tables on the per-span pipeline, the envelope
fitted to them, the layout of the bars, stops, validation and a sweep."""

import itertools
import json
import math

import pytest
from pydantic import ValidationError

from app.engineering import is456
from app.engineering.rebar import bar_unit_weight
from app.modules.structural.domain.continuous_beam import ContinuousBeamInput, design_continuous_beam, table_forces, tables_view
from app.modules.structural.domain.continuous_elastic_detailing import lap_compression, lap_tension

WD, WL = 1.5 * (25 + 25 * 0.3 * 0.5), 1.5 * 15  # the default beam's factored loads, kN/m


def checks(res):
    return {i["id"]: i for s in res["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"}


def steps(res):
    return [i["title"] for s in res["sheet"]["sections"] for i in s["items"] if i["kind"] == "step"]


def flat(pairs):
    return [x for p in pairs for x in p]


def items(res, start):
    return [i for i in res["bbs"]["items"] if i["description"].startswith(start)]


def count(res, start):
    return sum(i["count"] for i in items(res, start))


def test_worked_example():
    r = design_continuous_beam(ContinuousBeamInput())
    d, t, reinf = r["data"], r["data"]["tables"], r["reinforcement"]
    assert r["status"] == "ok" and r["checks_passed"] == r["checks_total"]
    assert d["method"] == reinf["method"] == "coefficients" and not any(d["redistribution_applied"])
    assert (t["wd"], t["wl"]) == pytest.approx((WD, WL))
    # d_max = 500 - 30 - 8 - 12/2 = 456; 300 mm supports are narrow, so centre to centre governs: min(5000 + 456, 5000 + 300)
    assert d["d_max"] == 456 and d["l_eff"] == [5300] * 4 and d["rules"] == ["a"] * 4
    m1, m2 = (WD / 12 + WL / 10) * 5.3**2, (WD / 16 + WL / 12) * 5.3**2
    mb, mc = (WD / 10 + WL / 9) * 5.3**2, (WD / 12 + WL / 9) * 5.3**2
    assert t["m_span"] == pytest.approx([m1, m2, m2, m1], abs=1e-3) and t["m_sup"] == pytest.approx([0, mb, mc, mb, 0], abs=1e-3)
    va, vb1, vb2, vc = (0.40 * WD + 0.45 * WL) * 5.3, 0.60 * (WD + WL) * 5.3, (0.55 * WD + 0.60 * WL) * 5.3, (0.50 * WD + 0.60 * WL) * 5.3
    assert flat(t["v_face"]) == pytest.approx([va, vb1, vb2, vc, vc, vb2, vb1, va], abs=1e-3)
    assert d["m_span"] == t["m_span"] and d["m_sup"] == t["m_sup"]  # the design moments are the tables'
    assert [s["bottom"]["label"] for s in reinf["span"]] == ["5-T16", "4-T16", "4-T16", "5-T16"]
    assert [s["top"]["label"] if s else None for s in reinf["support"]] == [None, "6-T16", "10-T12 (6+4)", "6-T16", None]
    for s, m in [*zip(d["span"], t["m_span"], strict=True), *((d["support"][j], t["m_sup"][j]) for j in (1, 2, 3))]:
        assert s["capacity"] >= m and s["xu"] <= s["xu_max"] and s["ast_prov"] >= s["ast_req"]
    assert [f["message"] for f in r["sheet"]["flags"]] == ["The coefficients of Table 12 do not allow redistribution of moments (Cl. 22.5.1)."]


def test_table_forces_follow_the_positions_of_tables_12_and_13():
    wd, wl, l1, l2 = 20.0, 10.0, 5000.0, 6000.0
    m_span, m_sup, v = table_forces(5, [l1, l2, l2, l2, l1], wd, wl)
    end_span, interior_span = (wd / 12 + wl / 10) * 25, (wd / 16 + wl / 12) * 36
    assert m_span == pytest.approx([end_span, interior_span, interior_span, interior_span, end_span])
    mb, mc = (wd / 10 + wl / 9) * (25 + 36) / 2, (wd / 12 + wl / 9) * 36  # B averages the squares of its two spans (Cl. 22.5.1)
    assert m_sup == pytest.approx([0, mb, mc, mc, mb, 0])
    end, outer, inner, interior = 0.40 * wd + 0.45 * wl, 0.60 * (wd + wl), 0.55 * wd + 0.60 * wl, 0.50 * wd + 0.60 * wl
    assert flat(v) == pytest.approx([end * 5, outer * 5, inner * 6, interior * 6, interior * 6, interior * 6, interior * 6, inner * 6,
                                     outer * 5, end * 5])
    # three spans: the middle span is next to an end span at both of its supports
    _, m_sup, v = table_forces(3, [l1, l2, l1], wd, wl)
    assert m_sup[1] == m_sup[2] == pytest.approx(mb) and v[1] == pytest.approx((inner * 6, inner * 6))


def test_the_envelope_has_the_shape_of_the_elastic_and_the_size_of_the_tables():
    inp = ContinuousBeamInput()
    r = design_continuous_beam(inp)
    d, t = r["data"], r["data"]["tables"]
    # the same beam by the elastic method, nothing redistributed: the fit moves no point of inflection (interpretation 125)
    e = design_continuous_beam(tables_view(inp).model_copy(update={"analysis": "elastic"}))["data"]
    for j in (1, 2, 3):
        for side in ("x0_left", "x0_right"):
            assert d["ext"][j][side] == pytest.approx(e["ext"][j][side], abs=0.1)
    # the elastic sagging is below Table 12 everywhere and scaled up; the elastic hogging at B is above it and scaled down, at C below
    assert all(k > 1 for k in t["k_sag"]) and t["k_hog"][0][1] < 1 < t["k_hog"][1][1]
    assert t["k_sag"][0] == pytest.approx(t["m_span"][0] / e["m_span_elastic"][0], rel=1e-3)
    assert t["k_hog"][0][1] == pytest.approx(t["m_sup"][1] / e["m_sup_elastic_node"][1], rel=1e-4)
    # the shear at the faces is that of Table 13
    assert d["v_end"] == pytest.approx([t["v_face"][0][0], t["v_face"][-1][1]], abs=1e-3)
    assert any("so that the peaks are those of Table 12" in s for s in steps(r))


def test_the_elastic_methods_inputs_change_nothing():
    base = design_continuous_beam(ContinuousBeamInput())
    other = design_continuous_beam(ContinuousBeamInput(redistribution_pct=30, support_moments_at="faces", point_loads=[], cantilever_left_mm=1500,
                                                       section_table=[dict(span=2, width_mm=300, depth_mm=600)]))
    assert other["data"] == base["data"] and other["bbs"] == base["bbs"]


def test_three_spans_hog_throughout_the_middle_span_and_lap_there():
    r = design_continuous_beam(ContinuousBeamInput(spans=3))
    d, reinf = r["data"], r["reinforcement"]
    assert r["status"] == "ok" and len(reinf["span"]) == 3 and d["tables"]["m_sup"][1] == d["tables"]["m_sup"][2]
    # no point of inflection in the middle span: each support's set is continued by a tension lap with the other's, which runs a
    # third of its steel on, and so stops half a lap past mid-span (interpretation 126)
    assert d["ext"][1]["right"] == d["ext"][2]["left"] == 5000
    lay, lt = reinf["layout"][1], lap_tension(16, 25, 500)
    assert lay["kind"] == "meet" and lay["lap"] == pytest.approx(lt) and lay["a_left"] == lay["a_right"] == pytest.approx((5000 + lt) / 2)
    assert checks(r)["lap_hogging_2"]["ok"]
    assert r["quantities"]["steel_kg"] < 245


def test_effective_spans_by_clause_22_2():
    r = design_continuous_beam(ContinuousBeamInput(spans=6, support_width_mm=600, clear_span_mm=6000))
    d, t = r["data"], r["data"]["tables"]
    # 600 > min(6000/12, 600): end spans l_c + min(d_max/2, w_s/2), interior spans l_c
    assert d["rules"] == ["b2", "b1", "b1", "b1", "b1", "b2"] and d["l_eff"] == [6228, 6000, 6000, 6000, 6000, 6228]
    assert t["m_sup"][1] == pytest.approx((t["wd"] / 10 + t["wl"] / 9) * (6.228**2 + 6**2) / 2, abs=1e-3)
    assert t["m_span"][0] == pytest.approx((t["wd"] / 12 + t["wl"] / 10) * 6.228**2, abs=1e-3)
    assert r["status"] == "ok"


def test_support_uses_the_bottom_bars_as_compression_steel():
    r = design_continuous_beam(ContinuousBeamInput(live_load_kn_m=40))
    d = r["data"]
    for j in (1, 2, 3):
        s = d["support"][j]
        assert s["doubly"] and 0 < s["asc_req"] <= s["asc_prov"]
    assert any("compression steel" in f["message"] for f in r["sheet"]["flags"])
    assert r["checks_passed"] == r["checks_total"]


def test_top_bar_extents_follow_clause_26_2_3_4():
    r = design_continuous_beam(ContinuousBeamInput())
    ext, sup = r["data"]["ext"][1], r["reinforcement"]["support"][1]
    phi = sup["top"]["dia"]
    for side in ("left", "right"):
        need = max(ext[f"x0_{side}"] + max(sup[f"d_{side}"], 12 * phi, 5000 / 16), is456.development_length(phi, 25, 500))
        assert ext[side] == pytest.approx(min(need, 5000), abs=0.1)
    assert 0 < ext["x0_left"] < ext["x0_right"] < 5000  # the end span's hogging zone is the shorter


def test_support_bars_that_meet_lap_at_mid_span():
    r = design_continuous_beam(ContinuousBeamInput())
    lay = r["reinforcement"]["layout"]
    span = lay[1]
    lt = lap_tension(16, 25, 500)
    assert span["kind"] == "meet" and span["hanger"] == 0 and span["lap"] == pytest.approx(lt)
    assert span["a_left"] == span["a_right"] == pytest.approx((5000 + lt) / 2)
    assert checks(r)["lap_hogging_2"]["ok"]
    long_b = items(r, "Top bars over the support, 3-T16 long")[0]
    assert long_b["dims"]["A"] == pytest.approx(lay[0]["a_right"] + 300 + span["a_left"], abs=5)


def test_hangers_lap_with_the_support_bars_in_the_end_span():
    r = design_continuous_beam(ContinuousBeamInput())
    lay, cover = r["reinforcement"]["layout"][0], r["reinforcement"]["cover"]
    lap = lap_compression(12, 25, 500)
    assert lay["kind"] == "hanger" and lay["lap"] == pytest.approx(lap)
    assert items(r, "Top hangers")[0]["dims"]["A"] == pytest.approx((300 - cover) + (5000 - lay["a_right"]) + lap, abs=1)


def test_schedule_counts_cover_the_whole_beam():
    for n in (3, 4, 7):
        r = design_continuous_beam(ContinuousBeamInput(spans=n))
        reinf = r["reinforcement"]
        assert count(r, "Bottom bars") == sum(s["bottom"]["count"] for s in reinf["span"])
        assert count(r, "Top bars over the support") == sum(s["top"]["count"] for s in reinf["support"] if s)
        assert count(r, "Stirrups") == sum(len(z["positions"]) for z in reinf["curtailment"]["zones"])
        for it in r["bbs"]["items"]:
            assert it["weight_kg"] == pytest.approx(it["count"] * it["cutting_length_mm"] / 1000 * bar_unit_weight(it["dia"]), abs=0.01)
        assert r["quantities"]["concrete_m3"] == pytest.approx(0.3 * 0.5 * (n * 5.0 + (n + 1) * 0.3), abs=1e-3)


def test_t_beam_uses_0_7_l_and_designs_supports_on_the_web():
    r = design_continuous_beam(ContinuousBeamInput(section="t_beam", width_mm=300, depth_mm=500, flange_thickness_mm=125, flange_width_mm=3000,
                                                   dead_load_kn_m=35, live_load_kn_m=20, clear_span_mm=6000))
    d = r["data"]
    assert r["status"] == "ok" and d["w_self"] == pytest.approx(25 * 0.3 * 0.375)
    for s, le in zip(d["span"], d["l_eff"], strict=True):
        assert s["bf"] == pytest.approx(min(0.7 * le / 6 + 300 + 6 * 125, 3000), abs=0.01)
    # over the supports the flange is in tension: the web alone, 300 wide, needs compression steel for Table 12's moment
    sup = d["support"][1]
    assert is456.limiting_moment(25, 500, 300, sup["d"]) / 1e6 < d["m_sup"][1] and sup["doubly"] and sup["asc_req"] > 0


def test_drawing_views():
    r = design_continuous_beam(ContinuousBeamInput())
    assert [v["id"] for v in r["drawing"]["views"]] == ["elevation_1", "elevation_2", "elevation_3", "elevation_4", "sections"]
    assert "NaN" not in json.dumps(r, allow_nan=False)


@pytest.mark.parametrize("bad", [dict(spans=2), dict(section="t_beam", flange_thickness_mm=450), dict(dead_load_kn_m=0, live_load_kn_m=0,
                                                                                                        include_self_weight=False), dict(unknown=1)])
def test_invalid_input(bad):
    with pytest.raises(ValidationError):
        ContinuousBeamInput(**bad)


@pytest.mark.parametrize("ov, message", [
    (dict(clear_span_mm=1000, depth_mm=600), "An effective span is less than 2.5 times"),
    (dict(depth_mm=300, width_mm=200, dead_load_kn_m=80, live_load_kn_m=60, clear_span_mm=7000), "No arrangement"),
    (dict(support_width_mm=150, clear_span_mm=4500, depth_mm=450, dead_load_kn_m=60, live_load_kn_m=40, main_bar_dia_mm=32),
     "The bottom bars that carry the moment of span 1 are too large to be anchored"),
])
def test_stops(ov, message):
    r = design_continuous_beam(ContinuousBeamInput(**ov))
    assert r["status"] == "stopped" and r["stop_message"].startswith(message) and r["bbs"] is None


def test_every_line_cites_a_reference():
    for kw in ({}, dict(spans=3), dict(section="l_beam", width_mm=250, depth_mm=450, flange_width_mm=1200)):
        r = design_continuous_beam(ContinuousBeamInput(**kw))
        for s in r["sheet"]["sections"]:
            for i in s["items"]:
                assert i["ref"], i


def test_sweep():
    grid = itertools.product((3, 4, 7), (3000, 6000, 9000), (400, 650), ((10, 5), (30, 20), (60, 40)), ("rectangular", "t_beam"))
    n = n_ok = 0
    for spans, lc, D, (dl, ll), sec in grid:
        r = design_continuous_beam(ContinuousBeamInput(spans=spans, clear_span_mm=lc, depth_mm=D, dead_load_kn_m=dl, live_load_kn_m=ll,
                                                       section=sec, width_mm=300, flange_width_mm=2500))
        n += 1
        json.dumps(r, allow_nan=False)
        if r["status"] == "stopped":
            assert r["stop_message"]
            continue
        d = r["data"]
        sections = [*zip(d["span"], d["tables"]["m_span"], strict=True), *((d["support"][j], d["tables"]["m_sup"][j]) for j in range(1, spans))]
        for s, m in sections:
            assert s["capacity"] >= m - 1e-6 and s["xu"] <= s["xu_max"] + 1e-6 and s["ast_prov"] >= s["ast_req"] - 1e-6
        for lay in r["reinforcement"]["layout"][1:-1]:
            assert lay["kind"] in ("hanger", "meet") and math.isfinite(lay["a_left"]) and 0 < lay["a_left"] <= lc
        n_ok += r["status"] == "ok"
    assert n == 108 and n_ok > 50


def test_curtailment_of_the_continuous_beam():
    r = design_continuous_beam(ContinuousBeamInput())
    cur, reinf = r["reinforcement"]["curtailment"], r["reinforcement"]
    tb = cur["top"][1]
    # a third of the top steel (3 of 6 T16) runs to the point of inflection; the rest stops where those suffice, L_d at least
    assert tb["long"]["label"] == "3-T16" and tb["short"]["label"] == "3-T16"
    ld = is456.development_length(16, 25, 500)
    assert ld <= tb["cut"]["left"] < reinf["layout"][0]["a_right"] and ld <= tb["cut"]["right"] < reinf["layout"][1]["a_left"]
    bi = cur["bottom"][1]
    assert bi["continuing"]["label"] == "2-T16" and min(bi["left"], bi["right"]) >= reinf["span"][1]["d"]
    # stirrups: the wider spacing between the bands near the supports, and no gap wider than it
    z = cur["zones"][1]
    assert all(s < z["s_mid"] for _, _, s in z["bands"])
    assert max(b - a for a, b in itertools.pairwise(z["positions"])) <= z["s_mid"] + 1e-6


def test_heavy_imposed_load_curtails_where_anchorage_allows():
    r = design_continuous_beam(ContinuousBeamInput(live_load_kn_m=40))
    cur = r["reinforcement"]["curtailment"]
    be = cur["bottom"][0]
    assert be and be["left"] != be["right"]  # the end span's diagram is not symmetric
    assert cur["top"][1] and cur["top"][2]
    assert r["checks_passed"] == r["checks_total"]


def test_anchorage_at_the_end_supports_and_points_of_inflection():
    r = design_continuous_beam(ContinuousBeamInput())
    c = checks(r)
    end, infl = c["anchorage_end_left"], c["anchorage_inflection_1"]
    assert end["ok"] and infl["ok"]
    # at the end support the bars are confined by the reaction (1.3 M_1/V); at a point of inflection L_0 = max(d, 12 phi), no 1.3
    assert "1.3" in end["rhs_label"] and "1.3" not in infl["rhs_label"]
    assert end["lhs"] == pytest.approx(is456.development_length(16, 25, 500))


def test_bar_selection_respects_anchorage():
    # 3-T32 carry the end span's moment but cannot develop at the end supports; a fourth bar raises M_1 enough (Cl. 26.2.3.3(c))
    r = design_continuous_beam(ContinuousBeamInput(support_width_mm=150, clear_span_mm=3000, depth_mm=450, dead_load_kn_m=60, live_load_kn_m=40,
                                                   main_bar_dia_mm=32))
    assert r["reinforcement"]["span"][0]["bottom"]["label"] == "4-T32" and r["reinforcement"]["span"][1]["bottom"]["label"] == "3-T32"
    c = checks(r)
    assert c["anchorage_end_left"]["ok"] and c["anchorage_end_right"]["ok"]


def test_u_hooks_at_the_end_supports():
    # narrow end supports: a 90 degree bend's 8 phi do not develop T20, a standard U-hook's 16 phi do (Cl. 26.2.2.1(b))
    r = design_continuous_beam(ContinuousBeamInput(support_width_mm=150, clear_span_mm=2500, depth_mm=450, dead_load_kn_m=80,
                                                   live_load_kn_m=48, main_bar_dia_mm=20))
    assert r["status"] == "ok" and r["reinforcement"]["curtailment"]["end_detail"] == {"left": "hook", "right": "hook"}
    assert checks(r)["anchorage_end_left"]["ok"]
    assert any("start of the hook" in t for t in steps(r)) and any("U-hook, worth 16 diameters" in t for t in steps(r))
    elev = next(v for v in r["drawing"]["views"] if v["id"] == "elevation_1")
    assert any(e["t"] == "polyline" and e["layer"] == "rebar" for e in elev["items"])


def test_curtailment_keeps_the_compression_steel_of_the_supports():
    # shallow beam: support 2 needs the bottom bars as compression steel, so the bars of spans 1 and 2 may not stop short of it
    r = design_continuous_beam(ContinuousBeamInput(depth_mm=400, width_mm=230, dead_load_kn_m=20, live_load_kn_m=15))
    d, reinf = r["data"], r["reinforcement"]
    assert d["support"][1]["doubly"]
    for i in (0, 1):
        cut = reinf["curtailment"]["bottom"][i]
        reach = cut["continuing"]["area"] if cut else reinf["span"][i]["bottom"]["area"]
        assert reach >= d["support"][1]["asc_req"]
    assert r["checks_passed"] == r["checks_total"]
