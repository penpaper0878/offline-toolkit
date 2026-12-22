"""RCC staircase engine (STR-022): the geometry for each support, the loads with the built-in sides and the open well, the
statics, the waist search and the bars, anchorage, the bars at the kinks, entered sizes, validation and stops, and the outputs; the
landings spanning across the flight designed as slabs (STR-056)."""

import itertools
import json
import math

import pytest
from pydantic import ValidationError

from app.modules.structural.domain import staircase as st
from app.modules.structural.domain.slab import spacing_for
from app.modules.structural.domain.staircase import StaircaseInput, design_staircase


def _failed(r):
    return [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check" and not i["ok"]]


def _flags(r):
    return [f["message"] for f in r["sheet"]["flags"]]


def test_worked_example():
    r = design_staircase(StaircaseInput())
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == 18
    # 10 risers of 150, 9 treads of 300, landings 1200 each end, walls 230: L = 1200 + 2700 + 1200 + 230 (Cl. 33.1(c))
    assert (d["going"], d["rise"], d["span"], d["xk1"], d["xk2"]) == (2700, 1500, 5330, 1315, 4015)
    assert d["theta_deg"] == pytest.approx(math.degrees(math.atan(0.5)))
    assert (d["t"], d["dia"], d["spacing"], d["cover"], d["d"]) == (250, 12, 120, 30, 214)
    g_f = 25 * 0.25 * math.sqrt(1.25) + 25 * 0.15 / 2 + 1.0  # the waist on the slope, the steps, the finishes
    assert d["g_f"] == pytest.approx(g_f) and d["g_l"] == pytest.approx(7.25)
    w_f, w_l = 1.5 * (g_f + 3), 1.5 * (7.25 + 3)
    assert d["w_f"] == pytest.approx(w_f) and d["w_l"] == pytest.approx(w_l)
    ra = (2 * w_l * 1.315 + w_f * 2.7) / 2
    assert d["ra"] == pytest.approx(ra) and d["rb"] == pytest.approx(ra) and d["x0"] == pytest.approx(2.665)
    assert d["mu"] == pytest.approx(ra * 2.665 - w_l * 1.315 * (2.665 - 1.315 / 2) - w_f * 1.35 ** 2 / 2)
    assert d["vu"] == pytest.approx(ra - w_l * (0.115 + 0.214))  # at d from the wall's face (Cl. 22.6.2.1)
    # Annex G-1.1(b): the area carries the moment (the closed form's 4.6 for 4 / 0.87)
    a = d["as_flex"]
    assert 0.87 * 415 * a * 214 * (1 - 415 * a / (25 * 1000 * 214)) / 1e6 == pytest.approx(d["mu"], rel=1e-3)
    assert d["as_prov"] == pytest.approx(1000 * math.pi * 36 / 120) and 1000 * math.pi * 36 / 130 < a
    assert (d["dist_dia"], d["dist_spacing"], d["top_spacing"]) == (8, 160, 240) and d["as_top"] == pytest.approx(a / 2)
    assert d["ld"] == pytest.approx(12 * 0.87 * 415 / (4 * 1.4 * 1.6))
    assert d["defl_ratio"] == pytest.approx(5330 / 214) and d["defl_ratio"] <= d["defl_allow"]
    assert d["anchor_need"] == pytest.approx(d["ld"] / 3) and d["anchor_bottom"] == d["anchor_top"] == 200 and not d["bend"]
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Main bars"] == "T12 @ 120" and kr["Distribution"] == "T8 @ 160" and kr["Top bars at supports"] == "T12 @ 240"
    assert kr["Steel"] == r["quantities"]["steel_kg"] and kr["Concrete"] == r["quantities"]["concrete_m3"]


def test_geometry_for_each_support():
    beams = st.geometry(StaircaseInput(support="beams"), 150)
    assert beams.span == 2700 + 230 and beams.xk1 == 115 and beams.faces == (115, 2815)  # Cl. 33.1(a)
    assert beams.lb == beams.lt == 0 and {s[2] for s in beams.segments} == {"flight"}
    across = st.geometry(StaircaseInput(support="landings_across"), 190)
    assert (across.eb, across.et, across.span) == (600, 600, 3900) and across.faces is None  # Cl. 33.1(b), half of 1.2 m
    long = st.geometry(StaircaseInput(support="landings_across", landing_bottom_mm=3000, landing_top_mm=2400), 220)
    assert (long.eb, long.et, long.span) == (1000, 1000, 4700)  # at most 1 m each
    assert long.x_start == long.xk1 - 3000 and long.x_end == long.xk2 + 2400
    along = st.geometry(StaircaseInput(landing_bottom_mm=0), 190)
    assert along.span == 0 + 2700 + 1200 + 230 and along.sk1 is None and along.sk2 is not None  # Cl. 33.1(c)
    g = st.geometry(StaircaseInput(), 250)
    half = math.tan(g.theta / 2)
    assert g.sk1 == pytest.approx(g.xk1 + 250 * half) and g.sk2 == pytest.approx(g.xk2 + 300 + 250 * half)
    assert st.soffit(g, g.xk1 - 500) == -250 and st.soffit(g, g.xk2 + 800) == pytest.approx(1500 - 250)
    assert st.soffit(g, 2500) == pytest.approx((2500 - g.xk1) * 0.5 - 250 * math.sqrt(1.25))
    assert st.crossing(g, 30) == pytest.approx(g.sk2 - 30 * half)


def test_section_area_is_exact():
    g = st.geometry(StaircaseInput(), 250)
    x0, x1 = g.faces
    h = 0.5  # midpoint strips: exact on the straight pieces, the risers on the strips' edges
    n = int((x1 - x0) / h)
    strips = sum(st.top(g, x0 + (i + 0.5) * h) - st.soffit(g, x0 + (i + 0.5) * h) for i in range(n)) * h
    assert st.section_area(g, x0, x1) == pytest.approx(strips, rel=1e-7)
    r = design_staircase(StaircaseInput())
    assert r["quantities"]["concrete_m3"] == pytest.approx(st.section_area(g, x0, x1) * 1200 * 1e-9, abs=5e-4)


def test_built_in_sides_and_the_open_well():
    both = design_staircase(StaircaseInput(sides_built_in="both"))["data"]
    one = design_staircase(StaircaseInput(sides_built_in="one"))["data"]
    # Cl. 33.2: 150 mm strips not loaded, 75 mm added to the breadth for each side built in
    assert both["rho"] == pytest.approx((1200 - 300) / (1200 + 150)) and one["rho"] == pytest.approx(1050 / 1275)
    assert both["w_f"] == pytest.approx(both["rho"] * 1.5 * (both["g_f"] + 3))
    well = design_staircase(StaircaseInput(open_well=True))["data"]
    assert well["share"] == 0.5 and well["w_l"] == pytest.approx(0.5 * 1.5 * (well["g_l"] + 3))  # Cl. 33.2, the common areas
    assert well["w_f"] == pytest.approx(1.5 * (well["g_f"] + 3))


def test_statics_of_an_unsymmetric_flight():
    r = design_staircase(StaircaseInput(landing_bottom_mm=0))
    d = r["data"]
    g = st.geometry(StaircaseInput(landing_bottom_mm=0), d["t"])
    loads = tuple((a / 1000, b / 1000, d["w_f"] if kind == "flight" else d["w_l"]) for a, b, kind in g.segments)
    an = st.analyse(loads, g.span / 1000)
    total = sum(w * (b - a) for a, b, w in loads)
    assert an.ra + an.rb == pytest.approx(total) and an.ra != pytest.approx(an.rb)
    assert an.ra == pytest.approx(d["ra"]) and an.mu == pytest.approx(d["mu"]) and an.x0 == pytest.approx(d["x0"])
    assert st.shear_at(an, an.x0) == pytest.approx(0, abs=1e-9) and st.moment_at(an, an.x0) == pytest.approx(an.mu)
    assert st.moment_at(an, g.span / 1000) == pytest.approx(0, abs=1e-9)
    assert max(st.moment_at(an, i * g.span / 1e6) for i in range(1001)) <= an.mu + 1e-9


def test_the_waist_is_the_least_that_passes_with_the_bars_the_area_needs():
    inp = StaircaseInput()
    thinner = next(tr for tr in (st.evaluate(inp, 240, dia, 100, close_up=False) for dia in (8, 10, 12, 16)) if tr is not None)
    assert thinner.r["dia"] == 12 and thinner.fails() == ["deflection"]
    beams = design_staircase(StaircaseInput(support="beams"))["data"]
    assert (beams["t"], beams["dia"], beams["spacing"]) == (150, 8, 120)
    # an entered waist: the bars closed up for the deflection, not below 100 mm
    closed = design_staircase(StaircaseInput(waist_mm=220))
    d = closed["data"]
    assert closed["status"] == "ok" and d["t"] == 220 and 100 <= d["spacing"] < spacing_for(d["as_req"], d["dia"], d["s_max"]).spacing
    thin = design_staircase(StaircaseInput(waist_mm=170))
    assert thin["status"] == "not_ok" and _failed(thin) == ["deflection"] and thin["data"]["spacing"] == 80
    assert any("waist entered does not pass" in m for m in _flags(thin)) and any("closer than 100 mm" in m for m in _flags(thin))
    fixed = design_staircase(StaircaseInput(bar_dia_mm=16))
    assert fixed["status"] == "ok" and fixed["data"]["dia"] == 16


def test_anchorage_into_the_supports_and_the_landings():
    bent = design_staircase(StaircaseInput(bar_dia_mm=12, support_width_mm=180))["data"]
    # 150 mm straight is short of L_d / 3, so the bars are bent down: 150 - (4 x 12 + 12) + 8 x 12 (Cl. 26.2.3.3(a), 26.2.2.1)
    assert bent["bend"] and bent["anchor_bottom"] == pytest.approx(150 - 60 + 96) and bent["anchor_bottom"] >= bent["anchor_need"]
    across = design_staircase(StaircaseInput(support="landings_across", landing_bottom_mm=3000, landing_top_mm=3000))["data"]
    assert across["anchor_bottom"] == across["anchor_top"] == 3000 - 30 - 1000 and across["vu"] == pytest.approx(across["ra"])


def test_bars_cross_at_the_re_entrant_kink():
    d = design_staircase(StaircaseInput())["data"]
    assert d["kink_flight"] >= d["ld"] and d["kink_landing"] >= d["ld"]
    short = design_staircase(StaircaseInput(support="landings_across", landing_bottom_mm=600, landing_top_mm=600))
    assert short["status"] == "not_ok" and "kink_flight" in _failed(short)
    assert short["data"]["kink_flight"] < short["data"]["ld"]
    assert any("No waist up to 400 mm passes every check" in m for m in _flags(short))


def test_validation_and_stops():
    with pytest.raises(ValidationError, match="needs a landing of at least 600 mm at each end"):
        StaircaseInput(support="landings_across", landing_bottom_mm=0)
    with pytest.raises(ValidationError, match="at least 600 mm long, or 0 for none"):
        StaircaseInput(landing_bottom_mm=500)
    with pytest.raises(ValidationError):
        StaircaseInput(waist_mm=50)
    thin = design_staircase(StaircaseInput(waist_mm=100))
    assert thin["status"] == "stopped" and thin["stop_message"].startswith("At a waist of 100 mm no bar size carries the moment")
    t8 = design_staircase(StaircaseInput(bar_dia_mm=8))
    assert t8["status"] == "stopped" and t8["stop_message"].startswith("At a waist of 400 mm T8 bars do not carry")
    far = design_staircase(StaircaseInput(risers=25, landing_bottom_mm=3000, landing_top_mm=3000, live_load_kn_m2=20))
    assert far["status"] == "stopped" and "a shorter span or another support" in far["stop_message"]
    assert far["bbs"] is None and far["drawing"] is None and far["sheet"]["flags"][-1]["level"] == "error"


def test_flags():
    steep = design_staircase(StaircaseInput(riser_mm=200, tread_mm=350))
    assert any(m.startswith("2R + T = 750 mm") for m in _flags(steep))
    assert not any(m.startswith("2R + T") for m in _flags(design_staircase(StaircaseInput())))
    assert any("Design the beams at the risers" in m for m in _flags(design_staircase(StaircaseInput(support="beams"))))
    assert any("embedded at least 110 mm" in m for m in _flags(design_staircase(StaircaseInput(sides_built_in="one"))))


def test_outputs():
    r = design_staircase(StaircaseInput())
    items = r["bbs"]["items"]
    assert [i["mark"] for i in items] == list("abcdef")
    a, b, c, dd = items[:4]
    assert a["dia"] == b["dia"] == 12 and a["count"] == b["count"] == math.floor((1200 - 60 - 12) / 120) + 1
    assert c["count"] == dd["count"] == math.floor((1200 - 60 - 12) / 240) + 1 and c["dims"]["B"] == 250 - 60
    assert all(i["cutting_length_mm"] % 5 == 0 for i in items)
    assert r["bbs"]["total_weight_kg"] == pytest.approx(sum(i["weight_kg"] for i in items), abs=0.05)
    q = r["quantities"]
    assert q["steel_kg"] == pytest.approx(r["bbs"]["total_weight_kg"], abs=0.05) and q["length_m"] == 5.1
    assert [v["id"] for v in r["drawing"]["views"]] == ["section", "across"]
    beams = design_staircase(StaircaseInput(support="beams"))
    assert [i["mark"] for i in beams["bbs"]["items"]] == list("abcde")  # no top landing's bars
    json.dumps(r, allow_nan=False)
    for s in r["sheet"]["sections"]:
        for i in s["items"]:
            assert i["ref"], i


def test_landings_across_are_slabs_carrying_the_flights_reaction():
    r = design_staircase(StaircaseInput(support="landings_across"))
    d = r["data"]
    assert r["status"] == "ok" and r["checks_total"] == 16 + 2 * 13 and (d["t"], d["dia"], d["spacing"]) == (190, 10, 130)
    assert [s["title"] for s in r["sheet"]["sections"]][-2:] == ["9. The bottom landing, spanning across the flight",
                                                                "10. The top landing, spanning across the flight"]
    lb = d["landings"]["bottom"]
    # the flight's reaction over the strip e = 600 each side of the span's end, the whole 1200 landing, with its own load beyond the span
    w0 = 1.5 * (25 * 0.19 + 1.0 + 3.0)
    assert lb["reaction"] == pytest.approx(d["ra"]) and lb["w_own"] == pytest.approx(w0) and lb["e"] == 600
    assert lb["p"] == pytest.approx(d["ra"] + w0 * 0.6) and lb["w"] == pytest.approx(lb["p"] / 1.2)
    # on the flight's T10 bars: d = 190 - 30 - 10 - 4; the span 1200 + d, less than 1200 + 230 between the walls' centres (Cl. 22.2(a))
    assert lb["d"] == 146 and lb["span"] == 1346 and lb["mu"] == pytest.approx(lb["w"] * 1.346 ** 2 / 8)
    assert lb["vu"] == pytest.approx(lb["w"] * (0.6 - 0.146)) and lb["side"] == pytest.approx(lb["w"] * 1.346 / 2)
    assert (lb["dia"], lb["spacing"], lb["as_req"], lb["top_spacing"]) == (8, 220, 228, 300)  # the least steel governs
    assert d["landings"]["top"] == lb  # the flight is symmetric
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Landings, bars across"] == "T8 @ 220, T8 @ 220"
    assert any("walls or beams at their sides for 21.54 kN/m along the bottom landing" in m for m in _flags(r))
    # a landing over 2 m: the reaction on a strip of 2 m, the landing beyond it at its own load
    long = design_staircase(StaircaseInput(support="landings_across", landing_bottom_mm=3000, landing_top_mm=2400))["data"]["landings"]["bottom"]
    assert long["e"] == 1000 and long["w"] == pytest.approx(max(long["p"] / 2.0, long["w_own"]))
    # both sides built in: the reaction per metre of the effective breadth, over the flight's width
    built = design_staircase(StaircaseInput(support="landings_across", sides_built_in="both", width_mm=1500))["data"]
    assert built["landings"]["bottom"]["reaction"] == pytest.approx(built["ra"] * 1650 / 1500)


def test_a_wide_landing_governs_the_waist():
    inp = StaircaseInput(support="landings_across", width_mm=4000)
    r = design_staircase(inp)
    assert r["status"] == "ok" and r["data"]["t"] == 220
    thinner = st.first_fit(inp, 210.0)
    assert thinner is not None and thinner.fails() == ["lb_deflection", "lt_deflection"]  # the flight passes; its landings do not
    lb = r["data"]["landings"]["bottom"]
    assert (lb["dia"], lb["spacing"]) == (16, 100) and lb["bend"] and lb["anchor"] >= lb["anchor_need"]  # bent up into the 230 walls
    walls = design_staircase(StaircaseInput(support="landings_across", support_width_mm=100))
    assert walls["status"] == "not_ok" and set(_failed(walls)) == {"lb_anchor", "lt_anchor"}
    assert any("No waist up to 400 mm passes every check" in m for m in _flags(walls))


def test_landings_across_in_the_schedule_quantities_and_drawing():
    r = design_staircase(StaircaseInput(support="landings_across"))
    items = {i["description"]: i for i in r["bbs"]["items"]}
    g = st.geometry(StaircaseInput(support="landings_across"), 190)
    assert g.sk1 is not None and g.sk2 is not None
    # the flight's distribution bars stop at the soffit's kinks, where the landings' bars across take over
    dist = items["Distribution bars, bottom, across the flight, T8 at 220"]
    assert dist["count"] == math.floor((g.sk2 - g.sk1) / g.cos / 220) + 1 - 2
    across = items["Bottom landing, bars across, bottom, T8 at 220: into the supports at its sides"]
    assert across["count"] == math.floor((g.sk1 - g.x_start - 30) / 220) + 1 and across["cutting_length_mm"] == 1200 + 460 - 60
    top = items["Top landing, bars across, bottom, T8 at 220: into the supports at its sides"]
    assert top["count"] == math.floor((g.x_end - 30 - g.sk2) / 220) + 1
    # the flight's 9 bars along cover 1200; the landing is 1660 across, so 4 more over its supports
    assert items["Bottom landing, bars along over its supports, T10 at 130"]["count"] == 13 - 9
    assert items["Bottom landing, top bars at its supports, T8 at 300"]["dims"] == {"A": 335, "B": 130}  # 200 + 0.1 x 1346
    assert [i["mark"] for i in r["bbs"]["items"]] == list("abcdefghijk")
    assert r["bbs"]["total_weight_kg"] == pytest.approx(sum(i["weight_kg"] for i in r["bbs"]["items"]), abs=0.05)
    q = r["quantities"]
    flight = st.section_area(g, g.xk1, g.xk2) * 1200
    landings = (st.section_area(g, g.x_start, g.xk1) + st.section_area(g, g.xk2, g.x_end)) * 1660
    assert q["concrete_m3"] == pytest.approx((flight + landings) * 1e-9, abs=0.0006) and q["length_m"] == 5.1
    assert [v["id"] for v in r["drawing"]["views"]] == ["section", "across", "landing_bottom", "landing_top"]
    assert r["drawing"]["views"][2]["title"] == "Section across the bottom landing"
    json.dumps(r, allow_nan=False)
    assert design_staircase(StaircaseInput())["data"]["landings"] is None  # landings along: no slabs across


def test_sweep_never_breaks_and_ok_results_are_self_consistent():
    grid = itertools.product(("beams", "landings_along", "landings_across"), (6, 14), ("none", "both"), ((25, 250), (25, 415), (30, 500)), (3.0, 5.0))
    n = n_ok = 0
    for support, risers, sides, (fck, fy), live in grid:
        r = design_staircase(StaircaseInput(support=support, risers=risers, sides_built_in=sides, fck=fck, fy=fy, live_load_kn_m2=live))
        n += 1
        json.dumps(r, allow_nan=False)
        assert r["status"] == "ok", (support, risers, sides, fy, live, _failed(r))
        d = r["data"]
        assert d["as_prov"] >= d["as_req"] - 1e-6 and 100 <= d["spacing"] <= d["s_max"] + 1e-9 and d["as_req"] >= d["as_min"]
        assert d["defl_ratio"] <= d["defl_allow"] + 1e-9 and d["tau_v"] <= d["k"] * d["tau_c"] + 1e-9
        assert d["dia"] <= d["t"] / 8 and d["t"] % 10 == 0 and 100 <= d["t"] <= 400
        if d["kink_flight"] is not None:
            assert min(d["kink_flight"], d["kink_landing"]) >= d["ld"] - 1e-9
        for x in (d["landings"] or {}).values():
            assert x["as_prov"] >= x["as_req"] - 1e-6 and x["spacing"] <= x["s_max"] and x["mu"] <= x["mu_lim"]
            assert x["defl_ratio"] <= x["defl_allow"] + 1e-9 and x["tau_v"] <= x["k"] * x["tau_c"] + 1e-9 and x["anchor"] >= x["anchor_need"]
        n_ok += 1
    assert n == n_ok == 72
