"""Calculated deflection (IS 456 Annex C) and crack width (Annex F) for a floor of slab panels (STR-070)."""

from __future__ import annotations

import pytest

from app.modules.structural.domain.slab_panels import BayRow, SlabPanelsInput, design_slab_panels

CALC = {"serviceability": "calculated"}


def bays(*spans: float) -> list[BayRow]:
    return [BayRow(clear_span_mm=s) for s in spans]


def _checks(res: dict) -> dict[str, dict]:
    return {c["id"]: c for s in res["sheet"]["sections"] for c in s["items"] if "op" in c}


def _design(**kw: object) -> dict:
    return design_slab_panels(SlabPanelsInput(**{**CALC, **kw}))


def test_the_default_is_unchanged():
    res = design_slab_panels(SlabPanelsInput())
    assert res["engine_version"] == "1.2.0" and res["data"]["serviceability"] is None
    assert "8. Deflection" in [s["title"] for s in res["sheet"]["sections"]]
    assert _checks(res)["deflection_P1"]["ref"].endswith("Cl. 23.2.1")  # l_x = 3716, over the 3.5 m of note 2
    assert "Final deflection" not in {k["label"] for k in res["key_results"]}


def test_each_panel_strip_carries_its_moments_after_cl_24_4_1_at_service_load():
    res = _design()
    d = res["data"]
    s, p1 = d["serviceability"], d["panels"]["P1"]  # 3600 x 4800: short along x, west edge discontinuous, east over P1-P2
    r = (1.5 + 3.75 + 3.0) / d["wu"]
    L = p1["lx"] / 1000
    t = s["panels"]["P1"]["total"]
    assert t["load"] == pytest.approx(8 * p1["s_short"] * r / L**2, rel=1e-5)  # the span moment plus the average support moment is kept
    assert (t["m_left"], t["m_right"]) == (0.0, pytest.approx(-p1["final"]["E"] * r, abs=1e-6))
    assert s["panels"]["P1"]["k3"] == 0.086 and s["panels"]["P2"]["k3"] == 0.063
    assert set(s["panels"]["P1"]["sections"]) == {"middle", "E"} and set(s["panels"]["P2"]["sections"]) == {"middle", "W", "E"}
    dead = s["panels"]["P1"]["dead"]
    assert dead["load"] == pytest.approx(t["load"] * 5.25 / 8.25, rel=1e-5)
    assert res["status"] == "ok"


def test_the_route_replaces_the_rule_in_section_8():
    res = _design()
    titles = [s["title"] for s in res["sheet"]["sections"]]
    assert "8. Deflection and crack width by calculation (Annex C, Annex F)" in titles and "9. Detailing" in titles
    checks = _checks(res)
    assert not any(c["ref"].endswith(("Cl. 23.2.1", "note 2")) for c in checks.values())
    marks = [f"P{k}" for k in range(1, 7)]
    assert {f"deflection_{m}" for m in marks} | {f"deflection_after_{m}" for m in marks} <= set(checks)
    assert {"crack_width_P1_bottom_x", "crack_width_P5_bottom_y", "steel_strain_P1-P2_top", "crack_width_P2-P5_top"} <= set(checks)
    sec = next(s for s in res["sheet"]["sections"] if s["title"].startswith("8."))
    assert sum("for comparison only" in it["title"] for it in sec["items"]) == 6
    keys = [k["label"] for k in res["key_results"]]
    assert keys[4:6] == ["Final deflection", "Crack width"]
    sv = res["data"]["serviceability"]
    values = {k["label"]: k["value"] for k in res["key_results"]}
    assert values["Final deflection"] == pytest.approx(max(p["a_total"] for p in sv["panels"].values()), abs=0.005)
    assert values["Crack width"] == pytest.approx(max(c["w"] for c in sv["cracks"]), abs=5e-4)


def test_crack_moments_are_the_design_moments_at_service_load():
    res = _design()
    d = res["data"]
    r = (1.5 + 3.75 + 3.0) / d["wu"]
    cracks = {c["where"]: c for c in d["serviceability"]["cracks"]}
    assert len(cracks) == 6 * 2 + len(d["edges"])
    assert cracks["P1-P2_top"]["moment"] == pytest.approx(d["edges"]["P1-P2"]["moment"] * r, abs=1e-5)
    assert cracks["P2_bottom_x"]["moment"] == pytest.approx(d["panels"]["P2"]["span_short"] * r, abs=1e-5)
    assert cracks["P2_bottom_y"]["d"] == pytest.approx(d["d_in"]) and cracks["P2_bottom_x"]["d"] == pytest.approx(d["d_out"])


def test_a_continuous_side_of_the_floor_is_an_end_of_the_strip_and_a_face_for_cracks():
    res = _design(bays_x=bays(3600, 4200), bays_y=bays(4000, 3600), west_edge="continuous", south_edge="continuous")
    sv = res["data"]["serviceability"]
    p1 = sv["panels"]["P1"]
    assert set(p1["sections"]) == {"middle", "W", "E"} and p1["k3"] == 0.063
    assert {"P1_top_x_cont", "P1_top_y_cont", "P2_top_x_cont", "P3_top_x_cont"} <= {c["where"] for c in sv["cracks"]}
    r = (1.5 + 3.75 + 3.0) / res["data"]["wu"]
    cr = next(c for c in sv["cracks"] if c["where"] == "P1_top_x_cont")
    assert cr["moment"] == pytest.approx(res["data"]["moments"]["P1_top_x_cont"] * r, abs=1e-5)


def test_the_larger_option_uses_its_own_moments():
    dist, larger = _design(), _design(support_moments="larger")
    e = larger["data"]["edges"]["P1-P2"]
    assert e["moment"] == pytest.approx(max(e["m_a"], e["m_b"]))
    r = (1.5 + 3.75 + 3.0) / larger["data"]["wu"]
    assert larger["data"]["serviceability"]["panels"]["P1"]["total"]["m_right"] == pytest.approx(-e["moment"] * r, abs=1e-6)
    assert dist["data"]["serviceability"]["panels"]["P1"]["total"]["m_right"] != larger["data"]["serviceability"]["panels"]["P1"]["total"]["m_right"]


def test_large_thin_panels_fail_by_calculation_and_limits_follow_the_inputs():
    res = _design(bays_x=bays(5500, 6000), bays_y=bays(6500, 6000), thickness_mm=160, live_load_kn_m2=4.0, finishes_kn_m2=2.0)
    checks = _checks(res)
    assert res["status"] == "not_ok" and not checks["deflection_P2"]["ok"] and not checks["deflection_after_P2"]["ok"]
    p2 = res["data"]["serviceability"]["panels"]["P2"]
    assert p2["total"]["i_eff"] < p2["total"]["i_gr"] and p2["limit_total"] == pytest.approx(res["data"]["panels"]["P2"]["lx"] / 250, abs=1e-4)
    assert _design(cracks_harmful=True)["data"]["serviceability"]["w_limit"] == 0.2
    assert _design(exposure="severe", fck=30)["data"]["serviceability"]["w_limit"] == pytest.approx(min(0.004 * 45, 0.2))
    young, base = _design(age_at_loading_days=7), _design()
    assert young["data"]["serviceability"]["panels"]["P2"]["a_cc"] > base["data"]["serviceability"]["panels"]["P2"]["a_cc"]
    assert _design(shrinkage_microstrain=0)["data"]["serviceability"]["panels"]["P2"]["a_cs"] == 0
