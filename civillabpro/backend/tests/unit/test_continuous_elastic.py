"""Continuous beam by elastic analysis with redistribution (STR-036): the analysis kernel and the engine."""

import json
import random

import pytest
from pydantic import ValidationError

from app.engineering import continuous as an
from app.modules.structural.domain.continuous_beam import ContinuousBeamInput, design_continuous_beam


def checks(res):
    return {i["id"]: i for s in res["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"}


def elastic(**kw):
    return design_continuous_beam(ContinuousBeamInput(analysis="elastic", **kw))


def spans(*c, dl=25.0, ll=15.0):
    return [dict(clear_span_mm=x, dead_load_kn_m=dl, live_load_kn_m=ll) for x in c]


# ----------------------------------------------------------------------------- kernel


def test_three_moment_equation_with_point_loads_against_closed_forms():
    # two equal spans, P at the middle of each: M_B = -3 P L / 16
    ms = an.support_moments_loads([6.0, 6.0], [an.SpanLoad(0, ((3.0, 100.0),)), an.SpanLoad(0, ((3.0, 100.0),))])
    assert ms[1] == pytest.approx(-3 * 100 * 6 / 16)
    # P at a in one span only: M_B = -P a b (l + a) / (4 l^2)
    P, a, s = 50.0, 2.0, 6.0
    assert an.support_moments_loads([s, s], [an.SpanLoad(0, ((a, P),)), an.SpanLoad()])[1] == pytest.approx(-P * a * (s - a) * (s + a) / (4 * s * s))
    # uniform loads: the same as the routine of the coefficient method
    assert an.support_moments_loads([5.0, 6.0, 4.0], [an.SpanLoad(10), an.SpanLoad(12), an.SpanLoad(8)]) == pytest.approx(
        an.support_moments([5.0, 6.0, 4.0], [10, 12, 8]))


def test_free_diagrams_and_statics():
    load = an.SpanLoad(10.0, ((2.0, 30.0),))
    # the shear drops by P across the load, and the moment is the integral of the shear
    assert an.free_shear(load, 6.0, 2.0 - 1e-9) - an.free_shear(load, 6.0, 2.0 + 1e-9) == pytest.approx(30.0)
    assert an.free_moment(load, 6.0, 2.0) == pytest.approx(10 * 2 * 4 / 2 + 30 * 4 * 2 / 6)
    assert an.moment_in(-20.0, -10.0, load, 6.0, 0.0) == pytest.approx(-20.0)
    assert an.moment_in(-20.0, -10.0, load, 6.0, 6.0) == pytest.approx(-10.0)


def test_redistribution_holds_each_support_to_its_cap():
    cases = [[0.0, -100.0, -60.0, 0.0], [0.0, -80.0, -90.0, 0.0]]
    out, caps = an.redistribute(cases, 0.15)
    assert caps == pytest.approx([0.0, 85.0, 76.5, 0.0])
    assert out == [[0.0, -85.0, -60.0, 0.0], [0.0, -80.0, -76.5, 0.0]]  # only moments above the cap fall, and only to it


def test_envelopes_have_stations_either_side_of_a_point_load():
    loads = [an.SpanLoad(20.0), an.SpanLoad(20.0, ((2.5, 80.0),))]
    envs, hog_e, caps = an.envelopes([5.0, 5.0], [loads], 0.0, 50)
    xs = envs[1].x
    below = max(k for k, x in enumerate(xs) if x < 2.5)
    above = min(k for k, x in enumerate(xs) if x > 2.5)
    assert 2.5 - xs[below] < 1e-4 and xs[above] - 2.5 < 1e-4
    assert envs[1].shear[below] + envs[1].shear[above] > 70.0  # the jump in shear is caught
    assert hog_e[1] == pytest.approx(caps[1])


# ----------------------------------------------------------------------------- engine


def test_worked_example():
    r = elastic()
    d, ch = r["data"], checks(r)
    assert r["status"] == "ok" and r["engine_version"] == "1.8.0"
    # support moments: 15 percent below the elastic greatest, not below 70 percent of it (Cl. 37.1.1)
    for j in (1, 2):
        assert d["m_sup"][j] == pytest.approx(0.85 * d["m_sup_elastic"][j], rel=1e-6)
        assert ch[f"redistribution_{j + 1}"]["ok"]
    # equilibrium: the span moments rise where the support moments fell (span 2 carries the point load)
    assert d["m_span"][1] > d["m_span_elastic"][1]
    assert all(m >= 0.7 * e - 1e-9 for m, e in zip(d["m_span"], d["m_span_elastic"], strict=True))
    assert [g for g in r["drawing"]["views"] if g["id"].startswith("elevation")] and len(r["drawing"]["views"]) == 4  # 3 spans and the sections
    assert {c["id"] for c in r["charts"]} == {"moments", "shear"}
    hog = next(s for s in r["charts"][0]["series"] if s["name"] == "Greatest hogging")
    assert min(y for _, y in hog["points"]) < -200
    json.dumps(r, allow_nan=False)


def test_condition_d_limits_the_neutral_axis_where_moments_fell():
    r = elastic(redistribution_pct=30.0, depth_mm=550)
    d, ch = r["data"], checks(r)
    for j in (1, 2):
        sup = d["support"][j]
        key = f"xu_redistribution_s{j + 1}"
        if sup["capacity"] < d["m_sup_elastic"][j]:
            assert ch[key]["ok"] and ch[key]["lhs"] == pytest.approx(sup["xu"] / sup["d"] + 0.30, rel=1e-4)
            assert sup["xu"] / sup["d"] <= 0.30 + 1e-9
        else:
            assert key not in ch


def test_no_redistribution_designs_for_the_elastic_envelope():
    r = elastic(redistribution_pct=0.0, depth_mm=550)
    d = r["data"]
    assert d["m_sup"] == pytest.approx(d["m_sup_elastic"]) and d["m_span"] == pytest.approx(d["m_span_elastic"])
    assert not any(k.startswith("xu_redistribution") for k in checks(r))


def test_two_spans_and_a_symmetric_schedule():
    r = elastic(span_table=spans(5000, 5000), point_loads=[])
    assert r["status"] == "ok"
    assert r["data"]["m_span"][0] == pytest.approx(r["data"]["m_span"][1], rel=1e-4)
    # alike rows of the two spans are merged
    assert any(", spans 1 and 2" in i["description"] for i in r["bbs"]["items"])
    z = r["reinforcement"]["curtailment"]["zones"]
    assert [(round(5000 - b, 1), round(5000 - a, 1), s) for a, b, s in reversed(z[0]["bands"])] == z[1]["bands"]  # mirror images


def test_short_middle_span_laps_the_support_bars_and_checks_the_lap():
    r = elastic(span_table=spans(7000, 3000, 7000), point_loads=[], depth_mm=600)
    lay = r["reinforcement"]["layout"]
    assert lay[1]["kind"] == "meet" and lay[1]["a_left"] + lay[1]["a_right"] - 3000 >= lay[1]["lap"] - 1e-6
    assert checks(r)["lap_hogging_2"]["ok"]


def test_point_load_within_d_takes_the_shear_at_the_face():
    r = elastic(point_loads=[dict(span=1, distance_mm=200.0, dead_kn=60.0, live_kn=40.0)])
    steps = [i["title"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "step"]
    assert any(t.startswith("Span 1, left end: shear at the face (a point load lies within d)") for t in steps)


def test_stops_and_input_errors():
    assert elastic(span_table=spans(1000, 1200), point_loads=[], depth_mm=600)["status"] == "stopped"
    with pytest.raises(ValidationError, match="on span 4, but the beam has 3 spans"):
        ContinuousBeamInput(analysis="elastic", point_loads=[dict(span=4, distance_mm=100.0, dead_kn=10.0, live_kn=0.0)])
    with pytest.raises(ValidationError, match="beyond the clear span of span 1"):
        ContinuousBeamInput(analysis="elastic", point_loads=[dict(span=1, distance_mm=5500.0, dead_kn=10.0, live_kn=0.0)])
    with pytest.raises(ValidationError):
        ContinuousBeamInput(analysis="elastic", span_table=spans(5000))  # one span is a simple beam
    # the coefficient method keeps its own rule of three or more spans
    with pytest.raises(ValidationError):
        ContinuousBeamInput(spans=2)


def test_coefficient_method_is_the_default_and_unchanged():
    r = design_continuous_beam(ContinuousBeamInput())
    assert "method" not in r["data"] and r["key_results"][2]["value"] == "5-T16"


def test_sweep_is_json_safe_and_never_raises():
    rnd = random.Random(11)
    statuses = set()
    for _ in range(40):
        n = rnd.randint(2, 6)
        rows = spans(*[rnd.choice([3000, 4500, 6000, 7500]) for _ in range(n)], dl=rnd.choice([10, 25, 40]), ll=rnd.choice([0, 10, 20]))
        pls = [dict(span=(sp := rnd.randint(1, n)), distance_mm=rnd.uniform(0, rows[sp - 1]["clear_span_mm"]), dead_kn=rnd.choice([0, 30]),
                    live_kn=rnd.choice([0, 50])) for _ in range(rnd.randint(0, 2))]
        r = elastic(span_table=rows, point_loads=pls, redistribution_pct=rnd.choice([0, 15, 30]), depth_mm=rnd.choice([450, 600, 750]),
                    width_mm=rnd.choice([230, 300]), section=rnd.choice(["rectangular", "t_beam"]))
        json.dumps(r, allow_nan=False)
        statuses.add(r["status"])
        if r["status"] != "stopped":
            assert len(r["reinforcement"]["span"]) == n and len(r["reinforcement"]["curtailment"]["zones"]) == n
    assert "ok" in statuses


def test_redistribution_keeps_its_value_by_raising_the_compression_steel():
    r = elastic(redistribution_pct=30.0)  # 500 deep: support 3 needs more compression steel to keep x_u/d within 0.3
    assert r["status"] == "ok" and r["data"]["redistribution_applied"] == [0.0, 0.3, 0.3, 0.0]
    steps = [i["title"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "step"]
    assert any(t.startswith("Span 3: its bottom bars are increased") and "support 3" in t for t in steps)
    assert checks(r)["xu_redistribution_s3"]["ok"]


def test_redistribution_steps_down_where_no_heavier_bars_can_help(monkeypatch):
    from app.modules.structural.domain import continuous_elastic as ce
    plain = ce.select_span_bars
    monkeypatch.setattr(ce, "select_span_bars", lambda *a, **k: None if (a[7] if len(a) > 7 else k.get("min_area", 0.0)) > 0 else plain(*a, **k))
    r = elastic(redistribution_pct=30.0)
    fr = r["data"]["redistribution_applied"]
    assert r["status"] == "ok" and fr[0] == fr[-1] == 0.0 and fr[1] == pytest.approx(0.30) and fr[2] < 0.30
    d = r["data"]
    assert d["m_sup"][2] == pytest.approx((1 - fr[2]) * d["m_sup_elastic"][2], rel=1e-6)
    steps = [i["title"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "step"]
    assert any(t.startswith("Support 3: no arrangement of top bars meets x_u/d + dM/100 <= 0.6") for t in steps)
    assert r["key_results"][2]["label"] == "Redistribution, least at a support" and r["key_results"][2]["value"] == pytest.approx(100 * fr[2])


def test_monolithic_supports_are_designed_for_the_face_moments():
    centre = elastic()
    faces = elastic(support_moments_at="faces")
    dc, df = centre["data"], faces["data"]
    assert dc["support_moments_at"] == "centre" and dc["m_sup"] == dc["m_sup_node"]
    for j in (1, 2):
        assert df["m_sup"][j] < df["m_sup_node"][j]  # the face moment is less than the centre-line moment
        assert df["m_sup_node"][j] == pytest.approx(dc["m_sup"][j])  # the analysis is the same
        assert df["m_sup"][j] >= 0.7 * df["m_sup_elastic"][j] - 1e-6  # Cl. 37.1.1(b) at the face too
    assert faces["quantities"]["steel_kg"] < centre["quantities"]["steel_kg"]
    steps = [i["ref"] for s in faces["sheet"]["sections"] for i in s["items"] if i["kind"] == "step"]
    assert any(r.endswith("Cl. 22.6.2") for r in steps)
    assert any("faces of the supports (Cl. 22.6.2)" in f["message"] for f in faces["sheet"]["flags"])


# ----------------------------------------------------------------------------- cantilever ends (STR-042)


def test_kernel_takes_a_cantilevers_moment_at_the_end_support():
    # two equal spans with a known moment at A: M_0 l + 4 M_B l = -w l^3 / 2
    s, w, m0 = 5.0, 10.0, -30.0
    ms = an.support_moments_loads([s, s], [an.SpanLoad(w), an.SpanLoad(w)], (m0, 0.0))
    assert ms[0] == m0 and ms[1] == pytest.approx((-w * s**3 / 2 - m0 * s) / (4 * s)) and ms[2] == 0.0


def test_a_cantilever_at_each_end():
    r = elastic(cantilever_left_mm=1500, cantilever_right_mm=2000, cantilever_right_tip_kn=12, depth_mm=550)
    d, reinf = r["data"], r["reinforcement"]
    assert r["status"] == "ok"
    sw = 300
    for j, key, lc, tip in ((0, "left", 1500, 0.0), (3, "right", 2000, 12.0)):
        c = d["cantilever"][key]
        assert c["length"] == lc + sw / 2  # Cl. 22.2(c): to the centre of the support
        w = 1.5 * (20 + 25 * 0.3 * 0.55) + 1.5 * 10
        assert c["m_node"] == pytest.approx(w * (c["length"] / 1000) ** 2 / 2 + 1.5 * tip * c["length"] / 1000, rel=1e-4)
        assert d["m_sup_node"][j] == pytest.approx(c["m_node"], rel=1e-6)  # statically determinate, not redistributed
        assert d["redistribution_applied"][j] == 0.0
        assert reinf["support"][j] is not None  # the end support now has top bars
    ch = checks(r)
    for key in ("cl", "cr"):
        assert ch[f"anchorage_{key}"]["ok"] and ch[f"deflection_{key}"]["ok"] and ch[f"sv_{key}"]["ok"]
        assert ch[f"deflection_{key}"]["rhs"] < 15  # basic ratio 7 times the modification factors
    # the end spans' bottom bars meet no simple support: no end detail, a point of inflection near each end instead
    assert "anchorage_end_left" not in ch and "anchorage_end_right" not in ch
    assert "anchorage_inflection_1" in ch and "anchorage_inflection_3" in ch
    shapes = {i["shape"] for i in r["bbs"]["items"]}
    assert "L-bend at the cantilever tip" in shapes and "U-hook at the end support" not in shapes
    assert any(v["id"] == "cantilever_left" for v in r["drawing"]["views"]) and any(v["id"] == "cantilever_right" for v in r["drawing"]["views"])
    assert r["quantities"]["length_m"] == pytest.approx((5000 + 6500 + 4500 + 1500 + 2000 + 4 * 300) / 1000)
    moments = r["charts"][0]["series"][1]["points"]
    assert moments[0][0] == 0.0 and moments[0][1] == 0.0  # the left tip
    json.dumps(r, allow_nan=False)


def test_a_cantilever_too_short_for_its_bars_takes_smaller_ones():
    r = elastic(cantilever_left_mm=600, cantilever_left_dead_kn_m=40, cantilever_left_live_kn_m=20, cantilever_left_tip_kn=30, depth_mm=550)
    top = r["reinforcement"]["support"][0]["top"]
    from app.engineering import is456
    assert is456.development_length(top["dia"], 25, 500) <= r["data"]["cantilever"]["left"]["available"]
    assert checks(r)["anchorage_cl"]["ok"]


def test_a_supports_compression_steel_raises_a_spans_bottom_bars():
    # with a left cantilever span 1 needs less sagging steel, but support 2 needs its bottom bars as compression steel
    r = elastic(cantilever_left_mm=1500)
    assert r["status"] == "ok"
    steps = [i["title"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "step"]
    assert any(t.startswith("Span 1: its bottom bars are increased") for t in steps)
    sup = r["data"]["support"][1]
    assert r["reinforcement"]["span"][0]["bottom"]["area"] >= sup["asc_req"]


def test_cantilever_inputs_are_checked():
    with pytest.raises(ValidationError, match="less than 300 mm"):
        ContinuousBeamInput(analysis="elastic", cantilever_right_mm=200)


def test_supports_of_their_own_widths():
    widths = [230, 300, 450, 600]
    from app.modules.structural.domain import continuous_elastic as ce
    inp = ContinuousBeamInput(analysis="elastic", span_table=spans(5000, 6500, 4500), support_table=[{"width_mm": w} for w in widths])
    res = design_continuous_beam(inp)
    assert res["status"] == "ok"
    d = 500 - 30 - 8 - 6  # one layer of T12 inside 8 mm stirrups, the longest effective spans
    geo = ce.effective_spans(inp, d)
    # spans 1 and 2: both supports narrow (l_c/12 = 417 and 542): l_c + d, not more than centre to centre; span 3: a 600 mm support
    assert [g.rule for g in geo] == ["a", "a", "b2"]
    assert geo[0].l_eff == pytest.approx(min(5000 + d, 5000 + 230 / 2 + 300 / 2))
    assert geo[1].l_eff == pytest.approx(min(6500 + d, 6500 + 300 / 2 + 450 / 2))
    assert geo[2].l_eff == pytest.approx(4500 + min(d / 2, 600 / 2))
    # the schedule and the quantities take each support's width
    assert res["quantities"]["length_m"] == pytest.approx((5000 + 6500 + 4500 + sum(widths)) / 1000)
    over_2 = next(i for i in res["bbs"]["items"] if i["description"].startswith("Top bars over the support") and "support 2" in i["description"])
    lay = res["reinforcement"]["layout"]
    assert over_2["dims"]["A"] == pytest.approx(round(300 + lay[0]["a_right"] + lay[1]["a_left"]), abs=1)
    elev = res["drawing"]["views"][0]
    supports = [it for it in elev["items"] if it["t"] == "polyline" and it["layer"] == "support"]
    assert [round(max(p[0] for p in it["points"]) - min(p[0] for p in it["points"])) for it in supports[:2]] == [230, 300]
    assert any("Widths of the 4 supports" in i["title"] for s in res["sheet"]["sections"] for i in s["items"])


def test_supports_table_needs_a_row_per_support():
    with pytest.raises(ValidationError, match="one per support, 4 for 3 spans"):
        ContinuousBeamInput(analysis="elastic", span_table=spans(5000, 6500, 4500), support_table=[{"width_mm": 300}] * 3)
    # the coefficient method keeps one support width
    coef = ContinuousBeamInput(support_table=[{"width_mm": 300}] * 2)
    assert design_continuous_beam(coef)["status"] == "ok"


# ----------------------------------------------------------------------------- spans of their own sections (STR-048)


def test_three_moment_equation_with_a_stiffness_per_span():
    # two spans of uniform load, pinned ends: M_B = -w (l1^3/I1 + l2^3/I2) / (8 (l1/I1 + l2/I2))
    w, l1, l2, i1, i2 = 20.0, 5.0, 7.0, 1.0, 2.5
    ms = an.support_moments_loads([l1, l2], [an.SpanLoad(w), an.SpanLoad(w)], inertia=[i1, i2])
    assert ms[1] == pytest.approx(-w * (l1**3 / i1 + l2**3 / i2) / (8 * (l1 / i1 + l2 / i2)))
    # only the ratios count, and equal ones give the result without them
    assert an.support_moments_loads([l1, l2], [an.SpanLoad(w), an.SpanLoad(w)], inertia=[4.0, 10.0]) == pytest.approx(ms)
    loads = [an.SpanLoad(10, ((1.5, 40.0),)), an.SpanLoad(12), an.SpanLoad(8)]
    assert an.support_moments_loads([5.0, 6.0, 4.0], loads, (-15.0, 0.0), [3.0] * 3) == an.support_moments_loads([5.0, 6.0, 4.0], loads, (-15.0, 0.0))
    # a very stiff middle span fixes its supports: the end spans become propped cantilevers, M = -w l^2 / 8
    ms = an.support_moments_loads([5.0, 6.0, 5.0], [an.SpanLoad(10)] * 3, inertia=[1.0, 1e9, 1.0])
    assert ms[1] == pytest.approx(-10 * 5.0**2 / 8, rel=1e-6)


def test_sections_table_is_checked():
    with pytest.raises(ValidationError, match="lists span 4, but the beam has 3 spans"):
        ContinuousBeamInput(analysis="elastic", section_table=[{"span": 4, "width_mm": 300, "depth_mm": 600}])
    with pytest.raises(ValidationError, match="lists span 2 twice"):
        ContinuousBeamInput(analysis="elastic", section_table=[{"span": 2, "width_mm": 300, "depth_mm": 600}] * 2)
    with pytest.raises(ValidationError, match="Span 2: the flange must be at least 100 mm thinner"):
        ContinuousBeamInput(analysis="elastic", section="t_beam", flange_thickness_mm=150, section_table=[{"span": 2, "width_mm": 300, "depth_mm": 240}])
    with pytest.raises(ValidationError, match="Span 1: the flange width available must be more than the web width"):
        ContinuousBeamInput(analysis="elastic", section="l_beam", flange_width_mm=600, section_table=[{"span": 1, "width_mm": 600, "depth_mm": 600}])
    # the coefficient method has one section: the table is not read
    assert design_continuous_beam(ContinuousBeamInput(section_table=[{"span": 9, "width_mm": 300, "depth_mm": 600}]))["status"] == "ok"


def test_a_span_listed_with_the_beams_own_section_changes_nothing():
    plain = elastic()
    listed = elastic(section_table=[{"span": 2, "width_mm": 300, "depth_mm": 500}])
    for key in ("data", "reinforcement", "bbs", "quantities", "drawing", "key_results", "sheet"):
        assert listed[key] == plain[key], key


def test_a_deeper_middle_span_is_stiffer_and_heavier():
    uniform = elastic(span_table=spans(5000, 7500, 5000), point_loads=[])
    deep = elastic(span_table=spans(5000, 7500, 5000), point_loads=[], section_table=[{"span": 2, "width_mm": 300, "depth_mm": 650}])
    assert deep["status"] == "ok"
    sec = deep["data"]["sections"]
    assert [x["D"] for x in sec] == [500, 650, 500]
    assert sec[1]["i_rel"] == pytest.approx((650 / 500) ** 3)
    assert sec[1]["w_self"] == pytest.approx(25 * 0.3 * 0.65) and sec[0]["w_self"] == pytest.approx(25 * 0.3 * 0.5)
    # stiffer, the middle span restrains its supports: their moments fall and its own sagging rises, though it is heavier
    assert deep["data"]["m_sup_elastic_node"][1] < uniform["data"]["m_sup_elastic_node"][1]
    assert deep["data"]["m_span_elastic"][1] > uniform["data"]["m_span_elastic"][1]
    # each span designed in its own section, each support in the section of each span beside it
    span = deep["reinforcement"]["span"]
    assert span[1]["d"] > span[0]["d"] + 140
    sides = {e["span"]: e for e in deep["data"]["support"][1]["sides"]}
    assert set(sides) == {1, 2} and sides[2]["d"] - sides[1]["d"] == pytest.approx(150)
    assert deep["reinforcement"]["support"][1]["governs"] == 0  # the shallower span has the least resistance
    titles = [i["title"] for s in deep["sheet"]["sections"] for i in s["items"]]
    assert any("Relative stiffness of each span" in t for t in titles)
    assert any(t.startswith("Support 2, as span 1 (300 x 500)") for t in titles)
    assert "moment_s2_span_2" in checks(deep) and "moment_s2_span_1" in checks(deep)


def test_a_wider_span_spreads_the_top_bars_and_details_its_own_stirrups():
    res = elastic(width_mm=230, depth_mm=450, span_table=spans(4500, 7000, 4500), point_loads=[], cantilever_left_mm=1500,
                  section_table=[{"span": 2, "width_mm": 300, "depth_mm": 600}])
    assert res["status"] == "ok"
    sides = {e["span"]: e for e in res["data"]["support"][1]["sides"]}
    assert sides[2]["clear"] > sides[1]["clear"]  # the same bars across a wider web
    # stirrups of each section: A = b - 2c, B = D - 2c; the cantilever takes span 1's section
    stirrups = [i for i in res["bbs"]["items"] if i["description"].startswith("Stirrups")]
    dims = {(i["dims"]["A"], i["dims"]["B"]) for i in stirrups}
    assert {(230 - 60, 450 - 60), (300 - 60, 600 - 60)} <= dims
    cant = next(i for i in stirrups if "left cantilever" in i["description"])
    assert (cant["dims"]["A"], cant["dims"]["B"]) == (170, 390)
    tip = next(i for i in res["bbs"]["items"] if "left cantilever" in i["description"] and i["description"].startswith("Top bars"))
    assert tip["dims"]["B"] == pytest.approx(450 - 2 * (30 + 8), abs=5)
    # concrete: each span its own section, a support the larger beside it, the cantilever span 1's
    ws, lc = [300] * 4, [4500, 7000, 4500]
    a1, a2 = 230 * 450, 300 * 600
    vol = (a1 * (lc[0] + 1500) + a2 * lc[1] + a1 * lc[2] + a1 * ws[0] + a2 * ws[1] + a2 * ws[2] + a1 * ws[3]) * 1e-9
    assert res["quantities"]["concrete_m3"] == pytest.approx(round(vol, 3))
    form = ((230 + 900) * (lc[0] + 1500) + (300 + 1200) * lc[1] + (230 + 900) * lc[2] + 2 * (a2 - 230 * 450)) * 1e-6
    assert res["quantities"]["formwork_m2"] == pytest.approx(round(form, 3))
    # the elevation of span 1 steps down over support 2, where span 2's deeper section runs through
    elev = res["drawing"]["views"][0]
    outline = next(it for it in elev["items"] if it["t"] == "polyline" and it["layer"] == "concrete")
    assert min(p[1] for p in outline["points"]) == pytest.approx(450 - 600)
    assert any("Each span has its own section" in n for n in res["drawing"]["notes"])


def test_side_face_bars_only_in_a_span_deeper_than_750():
    res = elastic(section="t_beam", flange_thickness_mm=125, flange_width_mm=3000, width_mm=350, depth_mm=500, span_table=spans(6000, 9000, dl=35, ll=20),
                  point_loads=[], section_table=[{"span": 2, "width_mm": 350, "depth_mm": 800}], stirrup_legs=4, stirrup_dia_mm=10)
    assert res["status"] == "ok"
    span = res["reinforcement"]["span"]
    assert span[0]["side_face"] is None and span[1]["side_face"] is not None
    side = [i for i in res["bbs"]["items"] if i["description"].startswith("Side face bars")]
    assert len(side) == 1 and side[0]["description"].endswith("span 2")
    sections = next(v for v in res["drawing"]["views"] if v["id"] == "sections")
    assert any("B-B: over support 2, at the face of span" in it.get("text", "") for it in sections["items"])


def test_a_deep_span_listed_stops_as_a_deep_beam():
    res = elastic(span_table=spans(5000, 3000, 5000), point_loads=[], section_table=[{"span": 2, "width_mm": 300, "depth_mm": 1400}])
    assert res["status"] == "stopped" and res["stop_message"].startswith("An effective span is less than 2.5 times")


def test_sweep_of_sections_per_span_is_json_safe_and_never_raises():
    rnd = random.Random(48)
    statuses = set()
    for _ in range(30):
        n = rnd.randint(2, 5)
        rows = spans(*[rnd.choice([3000, 4500, 6000, 7500]) for _ in range(n)], dl=rnd.choice([10, 25, 40]), ll=rnd.choice([0, 10, 20]))
        listed = rnd.sample(range(1, n + 1), rnd.randint(1, n))
        table = [dict(span=k, width_mm=rnd.choice([230, 300, 400]), depth_mm=rnd.choice([400, 550, 700, 850])) for k in listed]
        b, D = rnd.choice([230, 300]), rnd.choice([450, 600])
        r = elastic(span_table=rows, point_loads=[], redistribution_pct=rnd.choice([0, 15, 30]), depth_mm=D, width_mm=b,
                    section=rnd.choice(["rectangular", "t_beam"]), section_table=table, cantilever_left_mm=rnd.choice([0, 1200]),
                    stirrup_legs=rnd.choice([2, 4]), support_moments_at=rnd.choice(["centre", "faces"]))
        json.dumps(r, allow_nan=False)
        statuses.add(r["status"])
        if r["status"] != "stopped":
            own = {t["span"]: (t["width_mm"], t["depth_mm"]) for t in table}
            assert [(x["b"], x["D"]) for x in r["data"]["sections"]] == [own.get(i + 1, (b, D)) for i in range(n)]
            assert all(len(s["sides"]) in (1, 2) for s in r["data"]["support"] if s)
    assert "ok" in statuses
