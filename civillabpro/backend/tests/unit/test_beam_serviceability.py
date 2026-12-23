"""Calculated deflection (IS 456 Annex C) and crack width (Annex F) for the beam (STR-018)."""

from __future__ import annotations

import math

import pytest

from app.engineering import serviceability as svc
from app.modules.structural.domain.beam import BeamInput, design_beam


def _checks(res: dict) -> dict[str, dict]:
    return {c["id"]: c for s in res["sheet"]["sections"] for c in s["items"] if "op" in c}


def test_the_worked_example_by_hand():
    """230 x 450, 4.0 m clear, M25 / Fe 500, 3-T16 bottom, 2-T12 top, d = 404 mm, l = 4230 mm, w = 22.5875 kN/m (worked in the module note)."""
    res = design_beam(BeamInput(serviceability="calculated"))
    s = res["data"]["serviceability"]
    assert res["status"] == "ok"
    assert s["m"] == pytest.approx(8.0)
    assert s["m_total"] == pytest.approx(22.5875 * 4.23 ** 2 / 8, rel=1e-6)
    assert s["m_r"] == pytest.approx(3.5 * 230 * 450 ** 3 / 12 / 225 / 1e6, rel=1e-6)  # 27.17 kN m
    assert s["x"] == pytest.approx(107.54, abs=0.01)
    assert s["i_r"] / 1e6 == pytest.approx(525.85, abs=0.01)
    assert s["i_eff"] / 1e6 == pytest.approx(625.3, abs=0.1)
    assert s["a_i"] == pytest.approx(6.02, abs=0.01)
    assert s["k4"] == pytest.approx(0.3626, abs=1e-4)
    assert s["a_cs"] == pytest.approx(0.541, abs=1e-3)
    assert s["a_cc"] == pytest.approx(1.44, abs=0.01)
    assert s["a_total"] == pytest.approx(8.00, abs=0.01)
    assert s["a_after"] == pytest.approx(5.02, abs=0.01)
    assert s["limit_total"] == pytest.approx(16.92) and s["limit_after"] == pytest.approx(4230 / 350, abs=1e-4)
    assert s["fs"] == pytest.approx(227.85, abs=0.01)
    assert s["a_cr_corner"] == pytest.approx(46 * math.sqrt(2) - 8, abs=1e-4)
    assert s["a_cr_between"] == pytest.approx(49.5, abs=1e-4)  # 69 mm centres, 34.5 and 46 to the bar's centre
    assert s["w"] == pytest.approx(0.164, abs=1e-3) and s["w_limit"] == 0.3
    keys = {k["label"]: k["value"] for k in res["key_results"]}
    assert keys["Final deflection"] == pytest.approx(8.0, abs=0.01) and keys["Crack width"] == pytest.approx(0.164, abs=1e-3)


def test_the_span_depth_rule_is_unchanged_by_default():
    res = design_beam(BeamInput())
    titles = [s["title"] for s in res["sheet"]["sections"]]
    assert titles[5] == "6. Deflection control (span to effective depth)" and titles[6] == "7. Detailing"
    assert titles[-1] == "9. Anchorage at the supports"
    assert _checks(res)["deflection"]["ref"].endswith("Cl. 23.2.1")
    assert res["data"]["serviceability"] is None
    assert "crack_width" not in _checks(res)


def test_the_calculated_route_replaces_the_rule_and_renumbers():
    res = design_beam(BeamInput(serviceability="calculated"))
    titles = [s["title"] for s in res["sheet"]["sections"]]
    assert titles[5:] == ["6. Deflection by calculation (Annex C)", "7. Crack width (Annex F)", "8. Detailing",
                          "9. Stirrup zones and curtailment of the tension bars", "10. Anchorage at the supports"]
    c = _checks(res)
    assert c["deflection"]["ref"].endswith("Cl. 23.2(a)") and c["deflection_after"]["ref"].endswith("Cl. 23.2(b)")
    assert {"steel_strain", "crack_width"} <= set(c)
    # the span/depth ratio is shown, for comparison, as a step and not a check
    first = res["sheet"]["sections"][5]["items"][0]
    assert "op" not in first and first["ref"].endswith("Cl. 23.2.1") and "for comparison only" in first["title"]


def test_a_long_span_fails_by_calculation_where_the_rule_passes():
    long = dict(clear_span_mm=7500, width_mm=230, depth_mm=500, dead_load_kn_m=10, live_load_kn_m=6)
    calc = design_beam(BeamInput(serviceability="calculated", **long))
    assert calc["status"] == "not_ok"
    c = _checks(calc)
    assert not c["deflection"]["ok"] and c["deflection"]["util"] > 1
    assert design_beam(BeamInput(**long))["data"]["span_depth"] < design_beam(BeamInput(**long))["data"]["span_depth_allow"]


def test_with_forces_entered_the_rule_is_used_and_said_so():
    res = design_beam(BeamInput(mode="forces", mu_knm=140, vu_kn=110, width_mm=300, depth_mm=550, serviceability="calculated"))
    assert res["data"]["serviceability"] is None
    assert _checks(res)["deflection"]["ref"].endswith("Cl. 23.2.1")
    assert any("calculated from the loads" in f["message"] for f in res["sheet"]["flags"])


def test_creep_and_the_sustained_load():
    base = design_beam(BeamInput(serviceability="calculated"))["data"]["serviceability"]
    early = design_beam(BeamInput(serviceability="calculated", age_at_loading_days=7))["data"]["serviceability"]
    late = design_beam(BeamInput(serviceability="calculated", age_at_loading_days=365))["data"]["serviceability"]
    assert (early["theta"], base["theta"], late["theta"]) == (2.2, 1.6, 1.1)
    assert early["a_cc"] > base["a_cc"] > late["a_cc"] > 0
    none = design_beam(BeamInput(serviceability="calculated", sustained_live_share=0))["data"]["serviceability"]
    assert none["m_perm"] == pytest.approx(none["m_dead"]) and none["a_cc"] < base["a_cc"]
    dry = design_beam(BeamInput(serviceability="calculated", shrinkage_microstrain=0))["data"]["serviceability"]
    assert dry["a_cs"] == 0 and dry["a_total"] == pytest.approx(base["a_total"] - base["a_cs"], abs=1e-4)


def test_crack_width_limits():
    assert svc.crack_width_limit("mild", False, 38)[0] == 0.3
    assert svc.crack_width_limit("moderate", True, 38)[0] == 0.2
    assert svc.crack_width_limit("severe", False, 53)[0] == 0.2  # 0.004 x 53 = 0.212, not above 0.2
    assert svc.crack_width_limit("severe", False, 48)[0] == pytest.approx(0.192)
    assert svc.crack_width_limit("extreme", False, 83)[0] == 0.2
    res = design_beam(BeamInput(serviceability="calculated", cracks_harmful=True))
    assert res["data"]["serviceability"]["w_limit"] == 0.2 and "0.2 mm" in _checks(res)["crack_width"]["title"]


def test_cracked_section_against_the_closed_form():
    # singly reinforced rectangle: x = k d with k = sqrt(2 rho m + (rho m)^2) - rho m
    b, d, ast, m = 300.0, 500.0, 1500.0, 9.0
    cs = svc.cracked_section(b, b, 0.0, d, ast, 0.0, 50.0, m)
    rm = ast / (b * d) * m
    k = math.sqrt(2 * rm + rm * rm) - rm
    assert cs.x == pytest.approx(k * d, rel=1e-12)
    assert cs.i_r == pytest.approx(b * cs.x ** 3 / 3 + m * ast * (d - cs.x) ** 2, rel=1e-12)
    assert cs.z == pytest.approx(d - cs.x / 3, rel=1e-12)
    # a T with the axis in the web: the first moments balance
    t = svc.cracked_section(600, 250, 75, 450, 2400, 226, 44, 9.33)
    assert not t.flange_only and t.x > 75
    q = 250 * t.x ** 2 / 2 + 350 * 75 * (t.x - 37.5) + 8.33 * 226 * (t.x - 44) - 9.33 * 2400 * (450 - t.x)
    assert abs(q) < 1e-6 * 9.33 * 2400 * 450
    # compression steel below the axis is in tension (m, not m - 1)
    low = svc.cracked_section(1000, 1000, 0, 400, 300, 2000, 120, 8)
    assert low.x < 120 and not low.asc_compressed


def test_gross_section_and_effective_inertia_bounds():
    g = svc.gross_section(250, 500, 1000, 100, True)
    area = 250 * 500 + 750 * 100
    yc = (250 * 500 * 250 + 750 * 100 * 50) / area
    assert g.area == pytest.approx(area) and g.y_flange == pytest.approx(yc) and g.y_t == pytest.approx(500 - yc)
    assert svc.gross_section(250, 500, 1000, 100, False).y_t == pytest.approx(yc)  # the flange on the tension face
    f = 300 / 330 * (1 - 100 / 330)  # (z/d)(1 - x/d)
    assert svc.effective_inertia(100, 400, 100, 40, 300, 330, 100, 1, 1) == (400, pytest.approx(1.2 - 2.5 * f), "I_gr")  # den below 0
    assert svc.effective_inertia(100, 400, 60, 40, 300, 330, 100, 1, 1)[::2] == (400, "I_gr")  # I_r/den above I_gr
    assert svc.effective_inertia(100, 400, 30, 40, 300, 330, 100, 1, 1) == (pytest.approx(100 / (1.2 - 0.75 * f)), pytest.approx(1.2 - 0.75 * f),
                                                                          "formula")
    assert svc.effective_inertia(100, 400, 80, 40, 300, 330, 100, 250, 1000)[::2] == (pytest.approx(100 / (1.2 - 2 * f * 0.25)), "formula")  # b_w/b
    assert svc.effective_inertia(100, 400, 1, 1000, 300, 330, 100, 1, 1)[::2] == (100, "I_r")  # well cracked: not below I_r
    assert svc.effective_inertia(100, 400, 30, 0, 300, 330, 100, 1, 1)[0] == 400  # no moment: uncracked


def test_shrinkage_factor():
    assert svc.shrinkage_k4(0.6, 0.2) == pytest.approx(0.72 * 0.4 / math.sqrt(0.6))
    assert svc.shrinkage_k4(2.0, 0.5) == pytest.approx(0.65 * 1.5 / math.sqrt(2.0))
    assert svc.shrinkage_k4(4.0, 0.0) == 1.0  # capped
    assert svc.shrinkage_k4(0.5, 0.5) == 0.0 and svc.shrinkage_k4(0.4, 0.6) == 0.0
    assert svc.shrinkage_deflection(0.5, 0.4, 0.0003, 500, 2000) == (pytest.approx(2.4e-7), pytest.approx(0.5 * 2.4e-7 * 4e6))


def test_an_uncracked_section_has_no_crack_width():
    res = design_beam(BeamInput(serviceability="calculated", clear_span_mm=3000, depth_mm=600, dead_load_kn_m=0, live_load_kn_m=0))
    s = res["data"]["serviceability"]
    assert s["m_total"] < s["m_r"] and s["i_eff"] == pytest.approx(s["i_gr"])
    assert s["eps_m"] < 0 and s["w"] == 0 and svc.crack_width(50, 40, -1e-4, 600, 100) == 0


def test_the_report_writes_a_negative_power_as_a_superscript():
    from app.modules.structural.exports.pdf_report import fx

    assert fx("0.3626 x 300 x 10^-6 / 450", unicode=True) == "0.3626 \u00d7 300 \u00d7 10<super>-6</super> / 450"
    assert fx("x 10^-6", prose=True, unicode=True) == "x 10<super>-6</super>"  # the unit of the shrinkage strain
    assert fx("V_u x 10^3", unicode=True) == "V<sub>u</sub> \u00d7 10<super>3</super>"
