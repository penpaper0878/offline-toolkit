"""Calculated deflection (IS 456 Annex C, with the weighting of Annex C-2 for continuous spans) and crack width (Annex F) for the
continuous beam (STR-068)."""

from __future__ import annotations

import math

import pytest

from app.engineering import continuous as analysis
from app.engineering import serviceability as svc
from app.modules.structural.domain.continuous_beam import ContinuousBeamInput, design_continuous_beam

CALC = {"serviceability": "calculated"}


def _checks(res: dict) -> dict[str, dict]:
    return {c["id"]: c for s in res["sheet"]["sections"] for c in s["items"] if "op" in c}


def _design(**kw: object) -> dict:
    return design_continuous_beam(ContinuousBeamInput(**{"analysis": "elastic", **CALC, **kw}))


# ----------------------------------------------------------------------------- the general functions


def test_table_25_and_the_weighting():
    assert [svc.k1_coefficient(k) for k in (0.0, 0.5, 0.6, 0.9, 1.0, 1.2, 1.4, 2.0)] == pytest.approx([0, 0, 0.03, 0.30, 0.50, 0.91, 1.0, 1.0])
    assert svc.k1_coefficient(0.75) == pytest.approx(0.12)  # halfway between 0.08 and 0.16
    assert svc.k1_coefficient(1.05) == pytest.approx(0.615)
    assert svc.weighted(0.0, 10.0, 20.0, 50.0) == 50.0 and svc.weighted(1.0, 10.0, 20.0, 50.0) == 15.0
    assert svc.weighted(0.5, 10.0, 20.0, 50.0) == pytest.approx(32.5)


def test_the_closed_forms_of_a_span_with_end_moments():
    L, w, ei = 5.0, 10.0, 1.0
    assert svc.span_deflection(w, (), L, 0, 0, L / 2) / ei == pytest.approx(5 * w * L**4 / 384)
    mf = w * L * L / 12
    assert svc.span_deflection(w, (), L, -mf, -mf, L / 2) == pytest.approx(w * L**4 / 384)  # both ends fixed
    assert svc.span_end_slopes(w, (), L, -mf, -mf) == pytest.approx((0.0, 0.0), abs=1e-12)
    y, x = svc.greatest_span_deflection(w, (), L, -w * L * L / 8, 0.0)  # propped cantilever: w l^4/185 at 0.5785 l from the fixed end
    assert y == pytest.approx(w * L**4 / 184.6, rel=1e-3) and x == pytest.approx(0.5785 * L, rel=1e-3)
    pts = ((1.0, 10.0), (3.5, 6.0))
    f = svc.fixed_end_moments(0.0, pts, L)
    assert f == pytest.approx((10 * 1 * 16 / 25 + 6 * 3.5 * 1.5**2 / 25, 10 * 1 * 4 / 25 + 6 * 3.5**2 * 1.5 / 25))
    assert svc.span_end_slopes(0.0, pts, L, -f[0], -f[1]) == pytest.approx((0.0, 0.0), abs=1e-12)
    assert svc.span_deflection(0.0, ((2.5, 20.0),), L, 0, 0, 2.5) == pytest.approx(20 * L**3 / 48)
    assert svc.cantilever_tip_deflection(4.0, 3.0, 2.0) == pytest.approx(4 * 16 / 8 + 3 * 8 / 3)
    assert svc.deflection_mm(1.0, 25000, 1e9) == pytest.approx(0.04)  # 10^12 / (25000 x 10^9)


def test_the_greatest_moment_is_found_exactly():
    load = analysis.SpanLoad(10.0, ((1.0, 50.0), (3.0, 20.0)))
    x, m = analysis.greatest_moment(-30.0, -10.0, load, 5.0)
    grid = max(analysis.moment_in(-30.0, -10.0, load, 5.0, 5.0 * k / 50000) for k in range(50001))
    assert m == pytest.approx(grid, abs=1e-6) and x == pytest.approx(2.7)
    assert analysis.greatest_moment(-30.0, -10.0, analysis.SpanLoad(0.0, ((1.0, 50.0),)), 5.0) == pytest.approx((1.0, 14.0))


def test_the_upper_bound_is_applied_last():
    """A heavily reinforced section with m_ce: the cracked I_r above I_gr, which neglects the steel, takes I_gr (interpretation 224)."""
    i, den, gov = svc.effective_inertia(3.5e9, 3.1e9, 40e6, 200e6, 380.0, 450.0, 200.0, 300.0, 300.0)
    assert (i, gov) == (3.1e9, "I_gr") and den > 1.0


# ----------------------------------------------------------------------------- the element


def test_the_default_is_unchanged():
    for method in ("elastic", "coefficients"):
        res = design_continuous_beam(ContinuousBeamInput(analysis=method))
        titles = [s["title"] for s in res["sheet"]["sections"]]
        assert "7. Deflection control (span to effective depth)" in titles
        assert res["data"]["serviceability"] is None
        assert _checks(res)["deflection_1"]["ref"].endswith("Cl. 23.2.1")


def test_two_equal_spans_by_hand():
    """Dead load on both of two equal spans: M_B = w l^2/8, so k_2 = (0 + w l^2/8)/(2 w l^2/12) = 0.75 and k_1 = 0.12; the span deflects
    as a propped cantilever, y = w x (l^3 - 3 l x^2 + 2 x^3)/(48 E I)."""
    res = _design(span_table=[{"clear_span_mm": 5000, "dead_load_kn_m": 25, "live_load_kn_m": 15}] * 2, point_loads=[])
    s = res["data"]["serviceability"]
    L = res["reinforcement"]["span"][0]["l"] / 1000
    w = 25 + 25 * 0.3 * 0.5  # with the self-weight of 300 x 500
    assert s["ms_dead"][1] == pytest.approx(-w * L * L / 8, abs=1e-5)
    sp = s["spans"][0]
    assert sp["dead"]["k2"] == pytest.approx(0.75, abs=1e-6) and sp["dead"]["k1"] == pytest.approx(0.12, abs=1e-6)
    sec_mid, sec_sup = s["sections"]["span 1"], s["sections"]["support 2"]
    i_r = 0.12 * (sec_mid["i_r"] + sec_sup["i_r"]) / 2 + 0.88 * sec_mid["i_r"]  # the free end takes the middle's values
    assert sp["dead"]["i_r"] == pytest.approx(i_r, rel=1e-6)
    x = sp["x"]
    y = w * x * (L**3 - 3 * L * x * x + 2 * x**3) / 48 * 1e12 / (s["e_c"] * sp["dead"]["i_eff"])
    assert sp["dead"]["a"] == pytest.approx(y, rel=1e-5)
    assert sp["k3"] == 0.086 and sp["case"] == "imposed load on odd spans"  # one end continuous; its own imposed load alone deflects it most
    assert s["spans"][1]["a_total"] == pytest.approx(sp["a_total"], rel=1e-6)  # symmetry
    assert sp["a_total"] == pytest.approx(sp["total"]["a"] + sp["a_cs"] + sp["a_cc"], abs=3e-5)  # five decimals kept of each
    assert sp["a_after"] == pytest.approx(sp["a_cs"] + sp["a_cc"] + sp["total"]["a"] - sp["dead"]["a"], abs=4e-5)


def test_the_route_replaces_the_rule_in_section_7():
    res = _design()
    sec = next(s for s in res["sheet"]["sections"] if s["title"].startswith("7."))
    assert sec["title"] == "7. Deflection and crack width by calculation (Annex C, Annex F)"
    checks = _checks(res)
    assert not any(c["ref"].endswith("Cl. 23.2.1") for c in checks.values())
    for i in (1, 2, 3):
        assert {f"deflection_{i}", f"deflection_after_{i}", f"crack_width_span_{i}", f"steel_strain_span_{i}"} <= set(checks)
    assert {"crack_width_s2", "crack_width_s3"} <= set(checks) and "crack_width_s1" not in checks
    assert any("for comparison only" in it["title"] for it in sec["items"])
    keys = {k["label"]: k for k in res["key_results"]}
    assert keys["Greatest final deflection"]["value"] == pytest.approx(res["data"]["serviceability"]["a_total_max"], abs=0.005)
    assert [s["k3"] for s in res["data"]["serviceability"]["spans"]] == [0.086, 0.063, 0.086]
    assert res["data"]["defl"][0]["ratio"] > 0  # the ratio is still worked out, for comparison


def test_both_methods_and_cantilevers():
    res = design_continuous_beam(ContinuousBeamInput(analysis="coefficients", **CALC))
    s = res["data"]["serviceability"]
    assert res["status"] == "ok" and len(s["spans"]) == 4 and s["spans"][0]["a_total"] == pytest.approx(s["spans"][3]["a_total"], rel=1e-6)
    res = _design(cantilever_right_mm=1500, cantilever_right_tip_kn=15)
    c = res["data"]["serviceability"]["cantilevers"]["right"]
    assert c["a_i"] == pytest.approx(c["own"] + c["rotation"], abs=1e-4)
    assert "the right cantilever loaded" in c["case"] and c["rotation"] > 0  # span 3 unloaded beside it: it rotates the tip down
    assert res["data"]["serviceability"]["spans"][2]["k3"] == 0.063  # continuous into the cantilever
    assert {"deflection_cr", "deflection_after_cr"} <= set(_checks(res)) and c["limit_total"] == pytest.approx(1650 / 250)


def test_long_spans_fail_and_creep_and_shrinkage_add():
    res = _design(span_table=[{"clear_span_mm": c, "dead_load_kn_m": 30, "live_load_kn_m": 15} for c in (8000, 9000, 8000)], depth_mm=550,
                  point_loads=[])
    checks = _checks(res)
    assert res["status"] == "not_ok" and not checks["deflection_1"]["ok"] and not checks["deflection_after_2"]["ok"]
    assert checks["deflection_2"]["ok"]  # the middle span, held at both ends, passes Cl. 23.2(a)
    base = _design()["data"]["serviceability"]["spans"][1]
    young = _design(age_at_loading_days=7)["data"]["serviceability"]["spans"][1]
    dry = _design(shrinkage_microstrain=0)["data"]["serviceability"]["spans"][1]
    held = _design(sustained_live_share=0.8)["data"]["serviceability"]["spans"][1]
    assert young["a_cc"] > base["a_cc"] and dry["a_cs"] == 0 and held["a_cc"] > base["a_cc"]
    assert young["total"]["a"] == pytest.approx(base["total"]["a"])  # the short-term deflection does not depend on creep


def test_crack_width_limits_and_faces():
    s = _design(exposure="severe", fck=30)["data"]["serviceability"]
    assert s["w_limit"] == pytest.approx(min(0.004 * (45 + 8), 0.2))
    assert _design(cracks_harmful=True)["data"]["serviceability"]["w_limit"] == 0.2
    centre = {c["where"]: c["moment"] for c in _design()["data"]["serviceability"]["cracks"]}
    faces = {c["where"]: c["moment"] for c in _design(support_moments_at="faces")["data"]["serviceability"]["cracks"]}
    assert faces["support 2"] < centre["support 2"] and faces["span 2"] == pytest.approx(centre["span 2"])


def test_a_section_each_side_where_the_spans_differ():
    res = _design(section_table=[{"span": 2, "width_mm": 300, "depth_mm": 650}])
    s = res["data"]["serviceability"]
    assert {"support 2 (span 1 side)", "support 2 (span 2 side)"} <= set(s["sections"])
    assert s["sections"]["support 2 (span 2 side)"]["i_gr"] == pytest.approx(300 * 650**3 / 12)
    assert {"crack_width_s2_span_1", "crack_width_s2_span_2"} <= set(_checks(res))


def test_flanged_supports_take_each_span_s_flange_in_the_gross_section():
    res = _design(section="t_beam", flange_thickness_mm=125, flange_width_mm=3000, point_loads=[],
                  span_table=[{"clear_span_mm": c, "dead_load_kn_m": 35, "live_load_kn_m": 20} for c in (6000, 6500, 5500)])
    s = res["data"]["serviceability"]
    assert s["sections"]["support 2 (span 1 side)"]["i_gr"] != s["sections"]["support 2 (span 2 side)"]["i_gr"]
    assert "crack_width_s2" in _checks(res)  # one web: one crack width over the support
    sup = s["sections"]["support 2 (span 1 side)"]
    assert sup["y_t"] < 250  # the flange in tension at the top lifts the centroid
    mid = s["sections"]["span 1"]
    assert math.isclose(sup["i_gr"], mid["i_gr"]) and mid["y_t"] == pytest.approx(500 - sup["y_t"])
