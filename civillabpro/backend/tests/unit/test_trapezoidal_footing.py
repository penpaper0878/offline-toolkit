"""Trapezoidal combined footing engine (STR-047): plan, statics, bars along and across, stops and refusals, outputs."""

import itertools
import json
import math

import pytest
from pydantic import ValidationError

from app.engineering import is456
from app.modules.structural.domain import combined_footing as cf
from app.modules.structural.domain import trapezoidal_footing as tf
from app.modules.structural.domain.trapezoidal_footing import TrapezoidalFootingInput, design_trapezoidal_footing


def _failed(r):
    return [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check" and not i["ok"]]


def _setup(**kw):
    inp = TrapezoidalFootingInput(**kw)
    r = design_trapezoidal_footing(inp)
    d = r["data"]
    plan = tf.make_plan(inp, d["a"], d["L"], d["B1"], d["B2"])
    return inp, r, d, plan


def test_worked_example():
    r = design_trapezoidal_footing(TrapezoidalFootingInput())
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == []
    assert (d["a"], d["L"], d["B1"], d["B2"], d["D"]) == (225, 4925, 3300, 1500, 1050)
    assert d["area"] == pytest.approx(11.82) and d["q_max"] == pytest.approx(195.65, abs=0.01)
    assert r["key_results"][0]["value"] == "4925 x 3300/1500 x 1050" and d["widened"] == ""


def test_plan_properties_of_the_trapezoid():
    plan = tf.Plan(4925, 3300, 1500, 225, (cf.Col(225, 450, 450, 1200, 0), cf.Col(4725, 400, 400, 900, 0)))
    # a rectangle of the narrower width and a triangle, by parallel axes
    L, b, t = 4.925, 1.5, 1.8
    a_r, a_t = L * b, L * t / 2
    xc = (a_r * L / 2 + a_t * L / 3) / (a_r + a_t)
    i_m4 = b * L ** 3 / 12 + a_r * (L / 2 - xc) ** 2 + t * L ** 3 / 36 + a_t * (L / 3 - xc) ** 2
    assert plan.area / 1e6 == pytest.approx(a_r + a_t) and plan.centroid / 1000 == pytest.approx(xc) and plan.inertia / 1e12 == pytest.approx(i_m4)
    assert plan.width(0) == 3300 and plan.width(4925) == 1500 and plan.least(0, 4925) == 1500 and plan.most(0, 4925) == 3300
    assert plan.cos == pytest.approx(math.cos(math.atan(900 / 4925)))


def test_statics_close_at_both_ends():
    for kw in ({}, {"m1_service_knm": 60, "m2_service_knm": -30}, {"length_mm": 5150}, {"p1_service_kn": 900, "p2_service_kn": 1300, "length_mm": 4925, "fck": 30}):
        inp, r, d, plan = _setup(**kw)
        st = tf.Statics(plan, 1.5)
        assert st.shear(0) == pytest.approx(0, abs=1e-9) and st.moment(0) == pytest.approx(0, abs=1e-9)
        assert st.shear(d["L"]) == pytest.approx(0, abs=1e-6) and st.moment(d["L"]) == pytest.approx(0, abs=1e-6)
        # the line load integrates to the factored loads, and the pressure is linear about the centroid
        assert st.up_force(d["L"] / 1000) == pytest.approx(sum(st.pu))
        assert st.q(plan.centroid) == pytest.approx(sum(st.pu) / (plan.area * 1e-6))


def test_equal_ends_are_the_combined_footing():
    c = cf.design_combined_footing(cf.CombinedFootingInput())["data"]
    t = design_trapezoidal_footing(TrapezoidalFootingInput(
        column1_width_mm=400, column1_depth_mm=400, p1_service_kn=900, column2_width_mm=450, column2_depth_mm=450, p2_service_kn=1200,
        spacing_mm=3600, left_end_mm=c["a"], length_mm=c["L"], width_left_mm=c["B"], width_right_mm=c["B"]))["data"]
    for k in ("D", "q_max", "m_hog", "as_flex_top", "as_top", "as_bottom"):
        assert t[k] == pytest.approx(c[k], rel=1e-9), k
    assert (t["top"]["n"], t["bottom"]["n"]) == (c["n_top"], c["n_bottom"])
    assert [b["m"] for b in t["bands"]] == pytest.approx([b["m"] for b in c["bands"]])


def test_widths_are_the_least_for_the_pressure_and_the_depth_the_least_that_passes():
    inp, r, d, plan = _setup()
    a, L = d["a"], d["L"]
    less = tf.make_plan(inp, a, L, *tf.widths_for(inp, L, d["B1"] - 50))
    assert not (tf.pressure_ok(inp, less) and tf.fits(less))
    st = tf.Statics(plan, inp.load_factor)
    assert not tf.passes(tf.trial(inp, plan, st, d["D"] - 50, d["cover"]))
    assert tf.passes(tf.trial(inp, plan, st, d["D"], d["cover"]))


def test_the_narrow_end_held_by_the_columns():
    inp, r, d, plan = _setup(p1_service_kn=1300, p2_service_kn=800, column2_width_mm=700, sbc_kn_m2=300)
    less = tf.make_plan(inp, d["a"], d["L"], *tf.widths_for(inp, d["L"], d["B1"] - 50))
    assert r["status"] == "ok" and tf.pressure_ok(inp, less) and not tf.fits(less)  # the pressure would pass; column 2 would not fit


def test_widened_for_the_bars_where_the_bearing_width_does_not_design():
    inp, r, d, plan = _setup(p1_service_kn=1300, p2_service_kn=800, spacing_mm=6000)
    assert r["status"] == "ok" and d["widened"] and d["B1"] > d["W_bearing"]
    for w in range(int(d["W_bearing"]), int(d["B1"]), 50):  # every narrower width the bearing allows fails
        narrower = tf.make_plan(inp, d["a"], d["L"], *tf.widths_for(inp, d["L"], w))
        if tf.pressure_ok(inp, narrower) and tf.fits(narrower):
            assert tf.select_depth(inp, narrower, d["cover"])[0] is None
    assert any("wider" in i["title"].lower() for s in r["sheet"]["sections"] for i in s["items"])


def test_top_steel_is_the_most_any_section_between_the_columns_needs():
    inp, r, d, plan = _setup(p1_service_kn=1300, p2_service_kn=800)
    st = tf.Statics(plan, inp.load_factor)
    c1, c2 = plan.cols
    xs = [c1.hi + (c2.lo - c1.hi) * i / 997 for i in range(998)]
    need = [cf._as_flex(st.hogging(x), inp.fck, inp.fy, plan.width(x), d["d_top"]) for x in xs]
    assert d["as_flex_top"] >= max(need) * (1 - 1e-9)
    assert d["as_flex_top"] == pytest.approx(max(need), rel=1e-4)
    assert d["as_flex_top"] > cf._as_flex(d["m_hog"], inp.fck, inp.fy, plan.width(d["x_hog"]), d["d_top"])  # not at the greatest hogging
    ratio = max(st.hogging(x) / plan.width(x) for x in xs)
    assert d["lim_top"]["m"] / d["lim_top"]["b"] == pytest.approx(ratio, rel=1e-5)


def test_band_development_is_governed_by_its_first_or_last_bar():
    for kw in ({}, {"p1_service_kn": 1300, "p2_service_kn": 800}, {"sbc_kn_m2": 120}, {"fy": 250, "fck": 20, "exposure": "mild"}):
        inp, r, d, plan = _setup(**kw)
        for band, c in zip(d["bands"], plan.cols, strict=True):
            ld = is456.development_length(d["dia_across"], inp.fck, inp.fy)
            margins = []
            for x in tf.bar_places(band["lo"], band["hi"], band["n"], band["s"], d["dia_across"], d["L"], d["cover"]):
                a = (plan.width(x) - c.b) / 2
                m = tf.strip_moment(band["q"], band["w"], a)
                req = ld * min(cf._as_flex(m, inp.fck, inp.fy, band["w"], d["d_t"]) / band["as_prov"], 1.0)
                margins.append(a - d["cover"] / plan.cos - req)
            assert band["avail"] - band["ld_req"] == pytest.approx(min(margins), abs=2e-3)  # as rounded


def test_nib_shorter_than_the_cover_is_plain_concrete():
    r = design_trapezoidal_footing(TrapezoidalFootingInput(length_mm=4960))
    nib = [i for s in r["sheet"]["sections"] for i in s["items"] if i.get("id", "").startswith("nib_")]
    assert r["status"] == "ok" and len(nib) == 1 and nib[0]["ok"] and "Cl. 6.2.2" in nib[0]["ref"]
    assert [sg["x"] for sg in r["data"]["sag"]] == []  # no bar reaches it, so no bottom steel is designed for it


def test_refusals():
    with pytest.raises(ValidationError, match="A rectangle centred on the loads reaches past column 2"):
        TrapezoidalFootingInput(p1_service_kn=900, p2_service_kn=1200)
    with pytest.raises(ValidationError, match="strap footing"):
        TrapezoidalFootingInput(p1_service_kn=1800, p2_service_kn=600)
    with pytest.raises(ValidationError, match="Enter both widths, or neither"):
        TrapezoidalFootingInput(width_left_mm=3000)
    with pytest.raises(ValidationError, match="does not reach past column 2"):
        TrapezoidalFootingInput(length_mm=4800)
    with pytest.raises(ValidationError, match="wider than column 1"):
        TrapezoidalFootingInput(width_left_mm=400, width_right_mm=1500)


def test_stops():
    steep = design_trapezoidal_footing(TrapezoidalFootingInput(p1_service_kn=1350, p2_service_kn=800))
    assert steep["status"] == "stopped" and "the bars along cannot pass the narrow end" in steep["stop_message"]
    assert steep["stop_message"].endswith("enter widths, or use a strap footing.")
    longer = design_trapezoidal_footing(TrapezoidalFootingInput(p1_service_kn=1350, p2_service_kn=800, length_mm=5000))
    assert longer["status"] == "stopped" and "a shorter length for a gentler taper" in longer["stop_message"]
    entered = design_trapezoidal_footing(TrapezoidalFootingInput(width_left_mm=1400, width_right_mm=1200, column1_width_mm=600,
                                                                 column2_width_mm=500, p1_service_kn=3000, p2_service_kn=2000, depth_mm=500))
    assert entered["status"] == "stopped" and entered["stop_message"].startswith("The bars across cannot be developed")
    thin = design_trapezoidal_footing(TrapezoidalFootingInput(depth_mm=400))
    assert thin["status"] == "stopped" and "compression steel" in thin["stop_message"]
    for r in (steep, longer, entered, thin):
        assert r["data"] == {} and r["bbs"] is None and r["drawing"] is None
        json.dumps(r, allow_nan=False)


def test_outputs():
    r = design_trapezoidal_footing(TrapezoidalFootingInput())
    d = r["data"]
    items = r["bbs"]["items"]
    assert [i["description"].split(",")[0] for i in items] == ["Bars along"] * 2 + ["Bars across"] * 3
    assert items[0]["count"] == d["bottom"]["n"] and items[1]["count"] == d["top"]["n"]
    assert r["bbs"]["total_weight_kg"] == pytest.approx(sum(i["weight_kg"] for i in items), abs=0.05)
    assert [v["id"] for v in r["drawing"]["views"]] == ["plan", "elevation", "section"] and [c["id"] for c in r["charts"]] == ["moments", "shear"]
    m = r["charts"][0]["series"][0]["points"]
    assert min(y for _, y in m) == pytest.approx(-d["m_hog"], rel=1e-3)
    q = r["quantities"]
    assert q["concrete_m3"] == pytest.approx((3.3 + 1.5) / 2 * 4.925 * 1.05, abs=1e-3)
    json.dumps(r, allow_nan=False)
    for s in r["sheet"]["sections"]:
        for i in s["items"]:
            assert i["ref"], i


def test_sweep_never_breaks_and_ok_results_are_self_consistent():
    grid = itertools.product(((450, 400), (600, 450)), ((1200, 900), (1300, 800), (2500, 1500)), (4500, 6000), (120, 300), ((25, 415), (30, 500)))
    n = n_ok = 0
    for (b1, b2), (p1, p2), s, sbc, (fck, fy) in grid:
        inp = TrapezoidalFootingInput(column1_width_mm=b1, column1_depth_mm=b1, column2_width_mm=b2, column2_depth_mm=b2, p1_service_kn=p1,
                                      p2_service_kn=p2, spacing_mm=s, sbc_kn_m2=sbc, fck=fck, fy=fy)
        r = design_trapezoidal_footing(inp)
        n += 1
        json.dumps(r, allow_nan=False)
        if r["status"] == "stopped":
            assert "in every footing up to 3000 mm wider than the bearing needs" in r["stop_message"], r["stop_message"]
            continue
        assert _failed(r) == [], _failed(r)
        d = r["data"]
        assert d["q_max"] <= sbc + 1e-6 and d["q_min"] >= -1e-6 and d["B1"] > d["B2"]
        for key in ("bottom", "top"):
            g = d[key]
            assert g["as_eff"] >= d[f"as_{key}"] - 1e-6 and g["s_wide"] <= 300 + 1e-9
        assert all(b["as_prov"] >= b["as_req"] - 1e-6 for b in d["bands"])
        n_ok += 1
    assert n == 48 and n_ok >= 30


def test_punching_carries_the_moment_about_each_perimeter_cut_by_an_end(monkeypatch):
    """STR-049 (1.1.0): column 1 stands at the property line and column 2 at the right end, so each perimeter is open at an end and
    the column's load turns it about its centroid."""
    r = design_trapezoidal_footing(TrapezoidalFootingInput())
    d = r["data"]
    p1, p2 = d["punching"]
    assert p1["carries"] and p1["x_bar"] > d["x1"] and p1["moments"]["L"]["m"] < 0  # toward the left end
    assert p2["carries"] and p2["x_bar"] < d["x2"] and p2["moments"]["L"]["m"] > 0  # toward the right end
    for p in (p1, p2):
        assert p["tau"] == pytest.approx(p["tau_v"] + p["moments"]["L"]["tau"], abs=2e-6) and p["tau"] <= p["allow"]
    checks = [i for s in r["sheet"]["sections"] for i in s["items"] if i.get("id", "").startswith("punching")]
    assert [c["lhs_label"] for c in checks] == ["tau_v = tau_V + tau_M,L"] * 2
    # with Fe 250 and M20 the share sets the depth: 900 mm, where the loads alone would take 850
    mild = dict(fy=250, fck=20, exposure="mild")
    assert design_trapezoidal_footing(TrapezoidalFootingInput(**mild))["data"]["D"] == 900
    real = cf.punching.stress
    monkeypatch.setattr(cf.punching, "stress", lambda s, v, mx=0.0, my=0.0: real(s, v, 0.0, 0.0))
    assert design_trapezoidal_footing(TrapezoidalFootingInput(**mild))["data"]["D"] == 850
