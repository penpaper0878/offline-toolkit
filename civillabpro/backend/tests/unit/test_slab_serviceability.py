"""Calculated deflection (IS 456 Annex C) and crack width (Annex F) for the slab, on a metre strip across the short span (STR-069)."""

from __future__ import annotations

import math

import pytest

from app.modules.structural.domain.slab import SlabInput, design_slab

CALC = {"serviceability": "calculated"}
ONE_WAY = {"span_x_mm": 3600, "span_y_mm": 8000}


def _checks(res: dict) -> dict[str, dict]:
    return {c["id"]: c for s in res["sheet"]["sections"] for c in s["items"] if "op" in c}


def _design(**kw: object) -> dict:
    return design_slab(SlabInput(**{**CALC, **kw}))


def test_the_default_is_unchanged():
    res = design_slab(SlabInput())
    assert res["engine_version"] == "1.1.0" and res["data"]["serviceability"] is None
    assert "7. Deflection" in [s["title"] for s in res["sheet"]["sections"]]
    assert _checks(res)["deflection"]["ref"].endswith("note 2")


def test_the_worked_example_by_hand():
    """The corner panel (Table 26 case 4), 3416 mm effective short span, D = 150, g = 1.5 + 3.75, q = 3.0 kN/m2, long edge 2 continuous."""
    res = _design()
    s, d = res["data"]["serviceability"], res["data"]
    L, w = d["lx"] / 1000, 8.25
    ax, nx = d["coefficients"]["pos_x"], d["coefficients"]["neg_x"]
    t = s["total"]
    assert t["load"] == pytest.approx(8 * (ax + nx / 2) * w, rel=1e-6)  # w_x l^2/8 = M_x+ + (0 + M_x-)/2
    assert (t["m_left"], t["m_right"]) == (0.0, pytest.approx(-nx * w * L * L, rel=1e-6))
    assert t["k2"] == pytest.approx(6 * nx * w / t["load"], rel=1e-5)  # M_2 / (2 w_x l^2/12)
    assert s["sections"]["middle of the short span"]["i_gr"] == pytest.approx(1000 * 150**3 / 12)
    assert s["sections"]["middle of the short span"]["m_r"] == pytest.approx(0.7 * 5 * (1000 * 150**3 / 12) / 75 / 1e6, rel=1e-6)
    assert t["i_eff"] == pytest.approx(1000 * 150**3 / 12)  # uncracked at service: I_gr
    x, m2 = s["x"], -nx * w * L * L
    y = t["load"] * x * (L**3 - 2 * L * x * x + x**3) / 24 + m2 * x * (L * L - x * x) / (6 * L)  # E I y, kN m3
    assert t["a"] == pytest.approx(y * 1e12 / (s["e_c"] * t["i_eff"]), rel=1e-5)
    assert s["k3"] == 0.086 and s["strip"] == "the short span's middle strip"
    assert res["status"] == "ok" and {c["where"] for c in s["cracks"]} == {"bottom_x", "top_x_cont", "bottom_y", "top_y_cont"}


def test_a_simply_supported_one_way_strip():
    res = _design(**ONE_WAY, long_edge_2="discontinuous", thickness_mm=140, live_load_kn_m2=4.0)
    s = res["data"]["serviceability"]
    L, w = res["data"]["lx"] / 1000, 1.5 + 25 * 0.14 + 4.0
    assert s["total"]["k1"] == 0 and s["k3"] == 0.125 and s["case"] == "the whole load" and s["x"] == pytest.approx(L / 2, abs=1e-4)
    assert s["total"]["m0"] == pytest.approx(w * L * L / 8, rel=1e-6)
    assert s["total"]["a"] == pytest.approx(5 * w * L**4 / 384 * 1e12 / (s["e_c"] * s["total"]["i_eff"]), rel=1e-5)
    assert res["status"] == "not_ok" and not _checks(res)["deflection"]["ok"]  # 3.6 m on 140 mm, by calculation


def test_continuous_one_way_strips_are_equal_spans():
    """End span: the end span of three equal spans, M_B = w l^2/10 under the dead load; interior: the middle of five, 3 w l^2/38."""
    end = _design(**ONE_WAY)["data"]
    g, L = 1.5 + 3.75, end["lx"] / 1000
    s = end["serviceability"]
    assert s["strip"] == "the end span of three equal spans" and s["k3"] == 0.086
    assert (s["dead"]["m_left"], s["dead"]["m_right"]) == (0.0, pytest.approx(-g * L * L / 10, abs=1e-6))  # six decimals kept
    inner = _design(**ONE_WAY, long_edge_1="continuous")["data"]["serviceability"]
    assert inner["strip"] == "the middle span of five equal spans" and inner["k3"] == 0.063
    assert inner["dead"]["m_left"] == pytest.approx(-3 * g * L * L / 38, abs=1e-6) and inner["dead"]["m_left"] == inner["dead"]["m_right"]
    assert inner["case"] in ("odd spans", "even spans")  # its own imposed load, and not its neighbours', deflects it most
    assert 0 < inner["dead"]["k1"] < 1 and inner["dead"]["k2"] == pytest.approx(2 * 3 / 38 * 12 / 2, abs=1e-6)


def test_table_27_panel():
    res = _design(long_edge_2="discontinuous", short_edge_2="discontinuous", corners_held_down=False, span_x_mm=4000, span_y_mm=5200)
    d = res["data"]
    s = d["serviceability"]
    assert d["table"] == "27" and s["total"]["k1"] == 0 and s["k3"] == 0.125
    assert s["total"]["load"] == pytest.approx(8 * d["coefficients"]["pos_x"] * (1.5 + 3.75 + 3.0), rel=1e-6)
    assert {c["where"] for c in s["cracks"]} == {"bottom_x", "bottom_y"}


def test_the_route_replaces_the_rule_in_section_7():
    for kw in ({}, {"fy": 500}, ONE_WAY):
        res = _design(**kw)
        titles = [s["title"] for s in res["sheet"]["sections"]]
        assert "7. Deflection and crack width by calculation (Annex C, Annex F)" in titles and "8. Detailing" in titles
        checks = _checks(res)
        assert not any(c["ref"].endswith(("Cl. 23.2.1", "note 2")) for c in checks.values())
        assert {"deflection", "deflection_after", "crack_width_bottom_x", "steel_strain_bottom_x"} <= set(checks)
        sec = next(s for s in res["sheet"]["sections"] if s["title"].startswith("7."))
        assert any("for comparison only" in it["title"] for it in sec["items"])
        keys = {k["label"]: k["value"] for k in res["key_results"]}
        sv = res["data"]["serviceability"]
        assert keys["Final deflection"] == pytest.approx(sv["a_total"], abs=0.005) and keys["Crack width"] == pytest.approx(sv["w_max"], abs=5e-4)
        assert res["data"]["defl_ratio"] > 0  # the rule's ratio is still worked out


def test_crack_widths_midway_between_bars():
    res = _design(span_x_mm=4500, span_y_mm=5500, live_load_kn_m2=5.0, finishes_kn_m2=2.0)
    rf, s = res["reinforcement"], res["data"]["serviceability"]
    c, dia = rf["cover"], rf["dia"]
    cracks = {k["where"]: k for k in s["cracks"]}
    sx, sy = rf["locations"]["bottom_x"]["spacing"], rf["locations"]["bottom_y"]["spacing"]
    assert cracks["bottom_x"]["a_cr"] == pytest.approx(math.hypot(sx / 2, c + dia / 2) - dia / 2, abs=1e-4)
    assert cracks["bottom_y"]["a_cr"] == pytest.approx(math.hypot(sy / 2, c + 1.5 * dia) - dia / 2, abs=1e-4)  # the inner layer
    assert cracks["bottom_y"]["d"] == pytest.approx(res["data"]["d_y"])
    w = 1.5 + 3.75 + 5.0 + 2.0 - 1.5
    assert cracks["bottom_x"]["moment"] == pytest.approx(res["data"]["coefficients"]["pos_x"] * w * (res["data"]["lx"] / 1000) ** 2, rel=1e-5)


def test_limits_creep_and_shrinkage():
    assert _design(exposure="severe", fck=30)["data"]["serviceability"]["w_limit"] == pytest.approx(min(0.004 * 45, 0.2))
    assert _design(cracks_harmful=True)["data"]["serviceability"]["w_limit"] == 0.2
    base = _design(**ONE_WAY)["data"]["serviceability"]
    young = _design(**ONE_WAY, age_at_loading_days=7)["data"]["serviceability"]
    dry = _design(**ONE_WAY, shrinkage_microstrain=0)["data"]["serviceability"]
    held = _design(**ONE_WAY, sustained_live_share=0.8)["data"]["serviceability"]
    assert young["a_cc"] > base["a_cc"] and held["a_cc"] > base["a_cc"] and dry["a_cs"] == 0 and base["a_cs"] > 0
    assert young["total"]["a"] == pytest.approx(base["total"]["a"])
    assert base["a_total"] == pytest.approx(base["total"]["a"] + base["a_cs"] + base["a_cc"], abs=3e-5)
    assert base["a_after"] == pytest.approx(base["a_cs"] + base["a_cc"] + base["total"]["a"] - base["dead"]["a"], abs=4e-5)
    lx = _design(**ONE_WAY)["data"]["lx"]
    assert base["limit_total"] == pytest.approx(lx / 250, abs=1e-4) and base["limit_after"] == pytest.approx(lx / 350, abs=1e-4)


def test_long_thin_slabs_fail_by_calculation():
    res = _design(span_x_mm=4800, span_y_mm=10000, long_edge_2="discontinuous", thickness_mm=160, live_load_kn_m2=4.0, finishes_kn_m2=2.0)
    checks = _checks(res)
    assert res["status"] == "not_ok" and not checks["deflection"]["ok"] and not checks["deflection_after"]["ok"]
    assert res["data"]["serviceability"]["total"]["i_eff"] < res["data"]["serviceability"]["total"]["i_gr"]
