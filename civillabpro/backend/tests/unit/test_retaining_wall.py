"""Cantilever retaining wall engine (STR-023): Rankine's pressure, stability, the pressure under the base, the stem and its
curtailment, the heel and the toe, development, the search for the sizes, entered sizes, stops and the outputs; the passive
pressure in front and the shear key (STR-053); a water table behind the wall (STR-054); the earthquake (STR-061); layered or
cohesive soils (STR-062); a thinner, wider base where it costs less (STR-060); the counterfort wall (STR-052); the earthquake with a
water table (STR-063)."""

import itertools
import json
import math
from unittest import mock

import pytest
from pydantic import ValidationError

from app.modules.structural.domain import retaining_wall as rw
from app.modules.structural.domain.retaining_wall import RetainingWallInput, design_retaining_wall


def _failed(r):
    return [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check" and not i["ok"]]


def _geo(r):
    d = r["data"]
    return rw.Geometry(d["H"] - d["df"], d["df"], d["db"], d["tt"], d["tb"], d["toe"], d["heel"], 0.0)


def test_worked_example():
    r = design_retaining_wall(RetainingWallInput())
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == 27
    assert d["ka"] == pytest.approx(1 / 3) and d["df_min"] == pytest.approx(200 / 18 / 9 * 1000) and d["df"] == 1250
    assert (d["H"], d["h"], d["db"], d["tb"], d["toe"], d["heel"], d["B"]) == (5250, 4900, 350, 350, 300, 2850, 3500)
    # the stem: M_u = 1.5 (1/3)(18 x 4.9^3/6 + 10 x 4.9^2/2)
    assert d["stem"]["mu"] == pytest.approx(1.5 / 3 * (18 * 4.9 ** 3 / 6 + 10 * 4.9 ** 2 / 2))
    assert d["stem"]["vu"] == pytest.approx(1.5 / 3 * (18 * 4.9 ** 2 / 2 + 10 * 4.9))
    assert (d["stem"]["dia"], d["stem"]["s"], d["stem"]["cut"]["height"]) == (20, 110, 1350)
    # stability: the thrusts on the plane through the heel's end, 5.25 m high
    assert d["p_s"] == pytest.approx(18 * 5.25 ** 2 / 6) and d["p_q"] == pytest.approx(10 * 5.25 / 3)
    assert d["overturning"] == pytest.approx(1.2 * d["p_s"] * 5.25 / 3 + 1.4 * d["p_q"] * 5.25 / 2)
    assert d["fs"] == pytest.approx(0.5 * 0.9 * d["w_d"] / (d["p_s"] + d["p_q"])) and d["fs"] >= 1.4
    assert (d["top"]["dia"], d["top"]["s"], d["bottom"]["dia"], d["bottom"]["s"]) == (20, 110, 10, 180)
    assert d["anchorage_stem"] == {"need": pytest.approx(752.586, abs=1e-3), "down": 360.0, "leg": 400.0, "leg_max": 450.0}
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Base B x D_b"] == "3500 x 350" and kr["Toe / stem / heel"] == "300 / 350 / 2850"
    assert kr["Stem bars"] == "T20 @ 110, alternate bars to 1350" and kr["Sliding factor"] == 1.42


def test_rankine_coefficient_and_least_depth():
    assert rw.ka_rankine(30, 0) == pytest.approx(1 / 3)
    # Coulomb with a vertical back and the wall's friction equal to the slope gives Rankine's
    phi, beta = math.radians(30), math.radians(20)
    coulomb = math.cos(phi) ** 2 / (math.cos(beta) * (1 + math.sqrt(math.sin(phi + beta) * math.sin(phi - beta)) / math.cos(beta)) ** 2)
    assert rw.ka_rankine(30, 20) == pytest.approx(coulomb) == pytest.approx(0.4142, abs=1e-4)
    assert rw.ka_rankine(30, 30) == pytest.approx(math.cos(phi))  # at the angle of repose
    assert rw.rankine_depth(200, 18, 30) == pytest.approx(200 / 18 * math.tan(math.radians(30)) ** 4 * 1000)
    assert rw.ceil_step(1234.6) == 1250 and rw.ceil_step(1250) == 1250


def test_pressure_under_the_base_in_and_beyond_the_middle_third():
    full = rw.Pressure("x", 300, 300 * 1.4, 3.0)  # e = 0.1 m
    assert full.full and full.q_toe == pytest.approx(100 * (1 + 0.2)) and full.q_heel == pytest.approx(100 * (1 - 0.2))
    q0, k = full.line()
    f0, f1 = rw.integrate(q0, k, 0, 3)
    assert f0 == pytest.approx(300) and f1 == pytest.approx(300 * 1.4)
    part = rw.Pressure("x", 300, 300 * 0.8, 3.0)  # the resultant 0.8 m from the toe: a triangle 2.4 m long
    assert not part.full and part.q_max == pytest.approx(2 * 300 / 2.4)
    q0, k = part.line()
    f0, f1 = rw.integrate(q0, k, 0, 3)
    assert f0 == pytest.approx(300) and f1 == pytest.approx(300 * 0.8)
    heel_side = rw.Pressure("x", 300, 300 * 2.2, 3.0)  # 0.8 m from the heel's end
    q0, k = heel_side.line()
    assert rw.integrate(q0, k, 0, 3) == pytest.approx((300, 300 * 2.2)) and heel_side.q_max == pytest.approx(250)


def test_stability_cases_and_the_surcharge():
    inp = RetainingWallInput()
    r = design_retaining_wall(inp)
    geo = _geo(r)
    st = rw.stability(inp, geo, 1 / 3)
    with_q, without = st.cases(geo.B / 1000)
    assert with_q.v - without.v == pytest.approx(10 * 2.85)  # the surcharge's weight over the heel
    assert st.overturning == pytest.approx(1.2 * st.mo_d + 1.4 * st.mo_q) and st.restoring == pytest.approx(0.9 * st.mr_d)
    assert st.resistance == pytest.approx(0.5 * 0.9 * st.w_d) and st.w_d == pytest.approx(sum(ld.w for ld in st.loads if ld.dead))
    assert {ld.key for ld in st.loads} == {"stem", "stem_taper", "base", "soil", "surcharge"}
    assert r["data"]["cases"][0]["q_max"] == pytest.approx(max(with_q.q_toe, with_q.q_heel))


def test_sloping_backfill_adds_its_wedge_and_the_thrusts_vertical_part():
    r = design_retaining_wall(RetainingWallInput(retained_height_mm=3000, backfill_slope_deg=20, surcharge_kn_m2=0))
    d = r["data"]
    assert r["status"] == "ok" and d["ka"] == pytest.approx(rw.ka_rankine(30, 20))
    assert d["hv"] == pytest.approx(d["H"] + d["heel"] * math.tan(math.radians(20)))
    loads = {ld["key"]: ld for ld in d["loads"]}
    assert loads["pv"]["w"] == pytest.approx(d["p_s"] * math.sin(math.radians(20))) and loads["pv"]["x"] == pytest.approx(d["B"] / 1000)
    assert loads["slope"]["w"] == pytest.approx(18 * d["heel"] / 1000 * d["heel"] / 1000 * math.tan(math.radians(20)) / 2)
    assert d["ph"] == pytest.approx(d["p_s"] * math.cos(math.radians(20)))
    with pytest.raises(ValidationError, match="less than its angle of internal friction"):
        RetainingWallInput(backfill_slope_deg=30)


def test_base_is_the_least_that_passes_with_the_most_even_pressure():
    inp = RetainingWallInput()
    r = design_retaining_wall(inp)
    geo = _geo(r)
    for toe in range(300, int(geo.B - 50 - geo.tb - 300) + 1, 50):
        g = rw._with(geo, toe=float(toe), heel=geo.B - 50 - geo.tb - toe)
        assert not rw.stable(inp, rw.stability(inp, g, 1 / 3), g.B / 1000)
    here = max(c.q_max for c in rw.stability(inp, geo, 1 / 3).cases(geo.B / 1000))
    for toe in range(300, int(geo.B - geo.tb - 300) + 1, 50):
        g = rw._with(geo, toe=float(toe), heel=geo.B - geo.tb - toe)
        st = rw.stability(inp, g, 1 / 3)
        assert not rw.stable(inp, st, g.B / 1000) or max(c.q_max for c in st.cases(g.B / 1000)) >= here - 1e-9
    thinner = design_retaining_wall(RetainingWallInput(base_thickness_mm=300))
    assert thinner["status"] != "ok"  # a 300 base fails, so the engine took 350
    for toe in range(300, 1000, 50):  # the search's quick verdict is stable() and the largest pressure
        g = rw._with(geo, toe=float(toe), heel=geo.B - geo.tb - toe)
        st = rw.stability(inp, g, 1 / 3)
        q = rw.quick(inp, g, 1 / 3)
        assert (q is not None) == rw.stable(inp, st, g.B / 1000)
        assert q is None or q == pytest.approx(max(c.q_max for c in st.cases(g.B / 1000)))


def test_curtailment_of_the_stems_bars():
    inp = RetainingWallInput()
    r = design_retaining_wall(inp)
    cut, st = r["data"]["stem"]["cut"], r["data"]["stem"]
    geo = _geo(r)
    y = cut["theory"]
    d_y = geo.t(geo.h - y) - 50 - 10
    assert 1.5 * rw.stem_moment(inp, 1 / 3, geo.h - y) == pytest.approx(rw.resistance(st["area"] / 2, d_y, 25, 415))
    assert cut["ext"] == pytest.approx(max(d_y, 12 * 20), abs=1e-3) and cut["height"] == rw.ceil_step(max(y + cut["ext"], cut["need"]))
    assert cut["v"] <= 2 / 3 * cut["vc"] and st["area"] / 2 >= cut["as_min"]
    # a heavy surcharge: the cut is raised until the shear there is two-thirds of what the section carries
    heavy = design_retaining_wall(RetainingWallInput(surcharge_kn_m2=50))["data"]["stem"]["cut"]
    assert heavy["height"] > rw.ceil_step(heavy["theory"] + heavy["ext"]) and heavy["v"] == pytest.approx(2 / 3 * heavy["vc"], rel=0.01)
    # a low wall: twice the spacing would exceed the largest spacing, so every bar runs to the top
    low = design_retaining_wall(RetainingWallInput(retained_height_mm=1000))
    assert low["data"]["stem"]["cut"] is None and "cutoff_shear" not in [i.get("id") for s in low["sheet"]["sections"] for i in s["items"]]
    assert any("twice the spacing" in i["title"] for s in low["sheet"]["sections"] for i in s["items"])
    assert low["reinforcement"]["stem"]["label"] == f"T{low['data']['stem']['dia']} @ {low['data']['stem']['s']:.0f}"


def test_heel_and_toe_actions_balance():
    inp = RetainingWallInput()
    r = design_retaining_wall(inp)
    geo = _geo(r)
    st = rw.stability(inp, geo, 1 / 3)
    act = rw.heel_toe(inp, geo, st)
    # with the surcharge's weight, the heel's and the toe's moments about the stem plus the stem's own balance the whole base
    assert act.heel_hog > 0 and act.toe_sag > 0 and act.heel_sag == 0 and act.toe_hog == 0
    case = st.cases(geo.B / 1000)[0]
    q0, k = case.line()
    toe_by_hand = 1.5 * (q0 * 0.3 ** 2 / 2 + k * 0.3 ** 3 / 6 - 25 * 0.35 * 0.3 ** 2 / 2)
    assert act.toe_by_case[0] == pytest.approx(toe_by_hand)
    assert rw.toe_shear(inp, geo, st, 400) == 0  # d reaches beyond the toe's end
    toe_v = 1.5 * (q0 * 0.005 + k * 0.005 ** 2 / 2 - 25 * 0.35 * 0.005)  # d = 295: 5 mm of the toe beyond it
    assert r["data"]["toe_actions"]["v"] == pytest.approx(toe_v, abs=1e-6) and r["data"]["heel_actions"]["v"] == pytest.approx(act.heel_v)


def test_entered_sizes_are_checked_as_they_are():
    stem = design_retaining_wall(RetainingWallInput(stem_base_mm=450))
    assert stem["status"] == "ok" and stem["data"]["tb"] == 450
    base = design_retaining_wall(RetainingWallInput(base_thickness_mm=500))
    assert base["status"] == "ok" and base["data"]["db"] == 500 and base["data"]["df"] == 1250
    narrow = design_retaining_wall(RetainingWallInput(toe_mm=300, heel_mm=1500))
    assert narrow["status"] == "not_ok" and {"overturning", "sliding", "middle_third", "bearing"} <= set(_failed(narrow))
    assert any("dimensions entered fail" in f["message"] for f in narrow["sheet"]["flags"])
    assert narrow["data"]["cases"][0]["q_max"] > narrow["data"]["cases"][0]["q_toe"]  # beyond the middle third: the triangle's peak
    fixed = design_retaining_wall(RetainingWallInput(stem_bar_dia_mm=16, base_bar_dia_mm=12))
    assert fixed["data"]["stem"]["dia"] == 16 and fixed["data"]["top"]["dia"] == fixed["data"]["bottom"]["dia"] == 12
    shallow = design_retaining_wall(RetainingWallInput(retained_height_mm=1000, founding_depth_mm=600))
    assert _failed(shallow) == ["founding"]


def test_validation_and_stops():
    with pytest.raises(ValidationError, match="at least as thick at its base"):
        RetainingWallInput(stem_top_mm=300, stem_base_mm=250)
    with pytest.raises(ValidationError, match="Enter both the toe and the heel"):
        RetainingWallInput(toe_mm=500)
    with pytest.raises(ValidationError, match="not less than its thickness"):
        RetainingWallInput(founding_depth_mm=400, base_thickness_mm=500)
    thin = design_retaining_wall(RetainingWallInput(retained_height_mm=6000, stem_base_mm=200))
    assert thin["status"] == "stopped" and thin["stop_message"].startswith("The stem's thickness entered needs compression steel")
    base = design_retaining_wall(RetainingWallInput(base_thickness_mm=200, toe_mm=300, heel_mm=4000))
    assert base["status"] == "stopped" and base["stop_message"].startswith("The base's thickness entered needs compression steel")
    weak = design_retaining_wall(RetainingWallInput(retained_height_mm=8000, sbc_kn_m2=60))
    assert weak["status"] == "stopped" and weak["stop_message"].startswith("No base up to 15 m wide")
    assert weak["bbs"] is None and weak["drawing"] is None and weak["sheet"]["flags"][-1]["level"] == "error"


def test_outputs():
    r = design_retaining_wall(RetainingWallInput())
    items = r["bbs"]["items"]
    assert [i["mark"] for i in items] == list("abcdefghi")
    a, b = items[0], items[1]
    assert a["dims"] == {"A": 350 + 4900 - 100, "B": 400 + 80 + 20} and a["cutting_length_mm"] == 5150 + 500 - 40
    assert b["dims"]["A"] == 350 - 50 + 1350 and a["count"] + b["count"] == math.floor((10000 - 100 - 20) / 110) + 1
    g = items[6]
    assert g["dia"] == 20 and g["dims"] == {"A": 3400, "B": 250} and g["cutting_length_mm"] == 3400 + 500 - 80
    assert r["bbs"]["total_weight_kg"] == pytest.approx(sum(i["weight_kg"] for i in items), abs=0.05)
    q = r["quantities"]
    assert q["concrete_m3"] == pytest.approx(((0.2 + 0.35) / 2 * 4.9 + 3.5 * 0.35) * 10, abs=5e-4)
    assert q["excavation_m3"] == pytest.approx(3.8 * 10.3 * 1.325, abs=5e-4) and q["steel_kg"] == pytest.approx(r["bbs"]["total_weight_kg"], abs=0.05)
    assert [v["id"] for v in r["drawing"]["views"]] == ["section", "elevation"]
    assert [c["id"] for c in r["charts"]] == ["stem", "pressure"]
    stem = r["charts"][0]["series"]
    assert [s["name"] for s in stem] == ["Factored moment", "All the bars", "Half the bars", "Where the stopped bars end"]
    assert all(m <= full + 1e-6 for (_, m), (_, full) in zip(stem[0]["points"], stem[1]["points"], strict=True))
    json.dumps(r, allow_nan=False)
    for s in r["sheet"]["sections"]:
        for i in s["items"]:
            assert i["ref"], i


def test_sweep_never_breaks_and_ok_results_are_self_consistent():
    grid = itertools.product((1500, 3500, 6000), (0, 20), (0, 20), ((120, 0.45), (250, 0.55)), ((25, 415), (30, 500)))
    n = n_ok = 0
    for hr, beta, q, (sbc, mu), (fck, fy) in grid:
        inp = RetainingWallInput(retained_height_mm=hr, backfill_slope_deg=beta, surcharge_kn_m2=q, sbc_kn_m2=sbc, friction=mu, fck=fck, fy=fy)
        r = design_retaining_wall(inp)
        n += 1
        json.dumps(r, allow_nan=False)
        if r["status"] == "stopped":
            assert r["stop_message"].startswith("No base up to 15 m wide"), r["stop_message"]
            continue
        assert r["status"] == "ok", (hr, beta, q, sbc, fy, _failed(r))
        d = r["data"]
        assert d["fs"] >= 1.4 - 1e-9 and d["overturning"] <= d["restoring"] + 1e-9
        assert all(c["q_max"] <= sbc + 1e-9 and abs(c["e"]) <= d["B"] / 6 + 1e-6 for c in d["cases"])
        for face in ("stem", "top", "bottom"):
            assert d[face]["area"] >= max(d[face]["as_flex"], d[face]["as_min"]) - 1e-6 and d[face]["s"] <= min(3 * d[face]["d"], 300) + 1e-9
        assert d["toe"] >= 300 and d["heel"] >= 300 and d["db"] % 50 == 0 and d["B"] % 50 == 0
        n_ok += 1
    assert n == 48 and n_ok >= 40


# ------------------------------------------------------------------------------------------------ STR-053: passive pressure, shear key

def _ids(r):
    return [i.get("id") for sec in r["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check"]


def test_passive_pressure_in_front_of_the_base():
    r = design_retaining_wall(RetainingWallInput(sliding_resistance="passive"))
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == 27 and r["engine_version"] == "1.11.0"
    assert d["kp"] == pytest.approx(3.0) == pytest.approx(rw.kp_rankine(30)) and d["key"] is None and "key" not in d["mesh"]
    # on the base's front face, 350 deep, its underside 1.25 m below the ground in front
    assert d["pp"] == pytest.approx(3 * 18 * 0.35 * (2 * 1.25 - 0.35) / 2)
    assert d["resistance"] == pytest.approx(0.5 * 0.9 * d["w_d"] + 0.9 * d["pp"]) and d["fs"] >= 1.4
    assert d["B"] == 3200 < 3500  # narrower than with friction alone
    # the least width: 50 mm narrower fails for every toe
    geo = _geo(r)
    inp = RetainingWallInput(sliding_resistance="passive")
    for toe in range(300, int(geo.B - 50 - geo.tb - 300) + 1, 50):
        g = rw._with(geo, toe=float(toe), heel=geo.B - 50 - geo.tb - toe)
        assert not rw.stable(inp, rw.stability(inp, g, 1 / 3), g.B / 1000)
    assert any("must never be dug away" in f["message"] for f in r["sheet"]["flags"])
    steps = [i["title"] for sec in r["sheet"]["sections"] for i in sec["items"] if i["kind"] == "step"]
    assert any(t.startswith("Passive thrust of the soil in front on the base's front face") for t in steps)
    assert "The design counts the passive pressure of the soil in front of the base: that soil must never be dug away." in r["drawing"]["notes"]


def test_shear_key_least_depth_at_the_least_base():
    inp = RetainingWallInput(sliding_resistance="key")
    r = design_retaining_wall(inp)
    d, k = r["data"], r["data"]["key"]
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == 34
    assert (d["B"], d["toe"], d["heel"], d["db"], k["w"], k["a"]) == (3050, 950, 1750, 350, 350, 600)
    # the passive thrust on the key's face, from D_f = 1.25 m to D_f + a below the ground in front
    assert d["pp"] == pytest.approx(3 * 18 * 0.6 * (2 * 1.25 + 0.6) / 2)
    assert d["resistance"] == pytest.approx(0.5 * 0.9 * d["w_d"] + 0.9 * d["pp"]) and d["fs"] >= 1.4
    geo = rw._with(_geo(r), key=600.0)
    st = rw.stability(inp, geo, 1 / 3)
    assert st.fs == pytest.approx(d["fs"]) and rw.stability(inp, rw._with(geo, key=550.0), 1 / 3).fs < 1.4  # 50 mm shallower fails
    assert rw.key_depth(inp, geo, 1 / 3) == 600
    # the base: the least width with the deepest key the engine chooses (600 mm)
    for toe in range(300, int(geo.B - 50 - geo.tb - 300) + 1, 50):
        g = rw._with(geo, toe=float(toe), heel=geo.B - 50 - geo.tb - toe)
        assert not rw.stable(inp, rw.stability(inp, g, 1 / 3), g.B / 1000)
    # the key's weight is left out of the stability and the pressure (interpretation 194)
    assert {ld.key for ld in st.loads} == {"stem", "stem_taper", "base", "soil", "surcharge"}


def test_shear_key_design_by_hand():
    r = design_retaining_wall(RetainingWallInput(sliding_resistance="key"))
    d, k = r["data"], r["data"]["key"]
    # M_u = 1.5 K_p gamma (D_f a^2/2 + a^3/3), V_u = 1.5 K_p gamma (D_f a + a^2/2)
    assert k["mu"] == pytest.approx(1.5 * 3 * 18 * (1.25 * 0.6 ** 2 / 2 + 0.6 ** 3 / 3))
    assert k["vu"] == pytest.approx(1.5 * 3 * 18 * (1.25 * 0.6 + 0.6 ** 2 / 2))
    assert (k["dia"], k["d"], k["s"]) == (10, 350 - 50 - 5, 180) and k["as_min"] == pytest.approx(0.0012 * 1000 * 350)
    # the room: straight up from the base's underside to below its top bars, T16
    assert d["top"]["dia"] == 16 and k["room"] == 350 - 50 - 16
    assert k["as_dev"] == pytest.approx(k["as_flex"] * k["ld"] / k["room"], rel=1e-5)
    assert k["area"] >= max(k["as_flex"], k["as_min"], k["as_dev"]) - 1e-9 and k["need"] <= k["room"]
    assert k["tau"] == pytest.approx(k["vu"] * 1e3 / (1000 * k["d"])) and k["tau"] <= k["tc"]
    assert _ids(r)[-7:] == ["mulim_key", "as_key", "spacing_key", "bar_size_key", "shear_key", "anchorage_key", "mesh_key"]
    assert r["sheet"]["sections"][-1]["title"] == "9. Shear key"
    assert d["mesh"]["key"] == {"dia": 8, "s": 230.0, "req": pytest.approx(0.0012 * 1000 * 350 / 2)}
    kr = {x["label"]: x["value"] for x in r["key_results"]}
    assert kr["Shear key w x a"] == "350 x 600, U-bars T10 @ 180" and r["key_results"][5]["label"] == "Shear key w x a"
    assert any("passive pressure on a shear key below the stem" in f["message"] for f in r["sheet"]["flags"])
    # the trial itself: T10 passes at the stem's width, so neither a wider key nor a larger bar is tried
    t10 = rw.key_trial(RetainingWallInput(sliding_resistance="key"), rw._with(_geo(r), key=600.0), 50, 350, 10, 16)
    assert t10.passes and t10.bars.spacing == 180 and t10.need == pytest.approx(k["need"], abs=1e-3)


def test_shear_key_entered_not_needed_and_too_shallow():
    entered = design_retaining_wall(RetainingWallInput(sliding_resistance="key", key_depth_mm=300))
    assert entered["status"] == "ok" and entered["data"]["key"]["a"] == 300 and entered["data"]["B"] == 3150
    assert any(i["title"].startswith("Shear key below the stem: its depth below the base (") for sec in entered["sheet"]["sections"]
               for i in sec["items"])
    # with the toe and heel entered, friction alone fails sliding; the least key (200) passes; 150 entered fails
    friction = design_retaining_wall(RetainingWallInput(toe_mm=1000, heel_mm=2500))
    assert _failed(friction) == ["sliding"]
    keyed = design_retaining_wall(RetainingWallInput(sliding_resistance="key", toe_mm=1000, heel_mm=2500))
    assert keyed["status"] == "ok" and keyed["data"]["key"]["a"] == 200
    shallow = design_retaining_wall(RetainingWallInput(sliding_resistance="key", key_depth_mm=150, toe_mm=1000, heel_mm=2500))
    assert _failed(shallow) == ["sliding"] and any("dimensions entered fail" in f["message"] for f in shallow["sheet"]["flags"])
    # friction alone safe: no key, and the sheet and the flag say so
    none = design_retaining_wall(RetainingWallInput(sliding_resistance="key", friction=0.6, toe_mm=300, heel_mm=2850))
    assert none["status"] == "ok" and none["data"]["key"] is None and none["data"]["pp"] == 0 and none["reinforcement"]["key"] is None
    assert "key" not in [k["label"].split()[0].lower() for k in none["key_results"]] and none["checks_total"] == 27
    assert any("none is provided" in f["message"] for f in none["sheet"]["flags"])
    assert any(i["title"].startswith("Shear key: none") for sec in none["sheet"]["sections"] for i in sec["items"])
    # the key's depth entered with friction or passive is ignored
    ignored = design_retaining_wall(RetainingWallInput(key_depth_mm=300))
    assert ignored["data"]["key"] is None and ignored["data"]["B"] == 3500


def test_shear_key_schedule_quantities_and_drawing():
    r = design_retaining_wall(RetainingWallInput(sliding_resistance="key"))
    q = r["quantities"]
    items = r["bbs"]["items"]
    assert [i["mark"] for i in items] == list("abcdefghijk")
    u, along = items[-2], items[-1]
    assert u["dims"] == {"A": 600 + 350 - 100 - 16, "B": 350 - 100} and u["cutting_length_mm"] == 1880  # 2 x 834 + 250 - 4 x 10, up to 5
    assert u["count"] == math.floor((10000 - 100 - 10) / 180) + 1 and u["shape"] == "U, legs up into the base"
    assert along["dia"] == 8 and along["count"] == 2 * (math.floor((600 - 50) / 230) + 1) and along["cutting_length_mm"] == 9900
    assert any("shear key's U-bars" in n for n in r["bbs"]["notes"])
    section = (0.2 + 0.35) / 2 * 4.9 + 3.05 * 0.35 + 0.35 * 0.6
    assert q["concrete_m3"] == pytest.approx(section * 10, abs=5e-4)
    plan = 3.35 * 10.3
    assert q["pcc_m3"] == pytest.approx((plan - 0.35 * 10) * 0.075, abs=5e-4)
    assert q["excavation_m3"] == pytest.approx(plan * 1.325 + 0.35 * 10 * 0.525, abs=5e-4)
    below = (3.05 * 0.35 + 0.35 * 0.6 + (0.35 + (0.2 + 0.15 * 4.0 / 4.9)) / 2 * 0.9) * 10  # the base, the key and the stem below the ground
    assert q["backfill_m3"] == pytest.approx(q["excavation_m3"] - q["pcc_m3"] - below, abs=2e-3)
    assert any("shear key's trench" in b for b in q["basis"])
    view = next(v for v in r["drawing"]["views"] if v["id"] == "section")
    texts = [i.get("text", "") for i in view["items"]]
    assert any(t.startswith("key 350 wide, U-bars T10 @ 180, T8 @ 230 along") for t in texts) and "600" in texts
    assert any("Cast the shear key against the undisturbed soil" in n for n in r["drawing"]["notes"])
    json.dumps(r, allow_nan=False)


def test_sweep_with_passive_pressure_and_a_key():
    grid = itertools.product(("passive", "key"), (1500, 3500, 6000), (0, 20), ((120, 0.45), (250, 0.55)))
    n_ok = 0
    for mode, hr, beta, (sbc, mu) in grid:
        r = design_retaining_wall(RetainingWallInput(sliding_resistance=mode, retained_height_mm=hr, backfill_slope_deg=beta, sbc_kn_m2=sbc, friction=mu))
        json.dumps(r, allow_nan=False)
        if r["status"] == "stopped":
            assert r["stop_message"].startswith("No base up to 15 m wide"), r["stop_message"]
            continue
        assert r["status"] == "ok", (mode, hr, beta, sbc, _failed(r))
        d, k = r["data"], r["data"]["key"]
        assert d["fs"] >= 1.4 - 1e-9 and d["resistance"] == pytest.approx(mu * 0.9 * d["w_d"] + 0.9 * d["pp"])
        if k is not None:
            assert mode == "key" and 150 <= k["a"] <= 600 and k["a"] % 50 == 0 and k["w"] >= d["tb"] and k["w"] % 50 == 0
            assert k["area"] >= max(k["as_flex"], k["as_min"], k["as_dev"]) - 1e-6 and k["need"] <= k["room"] + 1e-9 and k["tau"] <= k["tc"]
            assert k["s"] <= min(3 * k["d"], 300) + 1e-9 and k["dia"] <= k["w"] / 8
        n_ok += 1
    assert n_ok >= 20


WET = dict(water="water_table")
GW = rw.WATER


def test_water_up_to_the_top_by_closed_forms():
    """Water at the top of the backfill: gamma' all the way down, the water's full triangle, the uplift from D_f to H."""
    inp = RetainingWallInput(**WET, water_table_mm=0, surcharge_kn_m2=0)
    r = design_retaining_wall(inp)
    d, w = r["data"], r["data"]["water"]
    H, h, B, df = d["H"] / 1000, d["h"] / 1000, d["B"] / 1000, d["df"] / 1000
    gsub = 20 - GW
    assert w["gsub"] == pytest.approx(gsub) and w["h_heel"] == pytest.approx(H * 1000) and w["h_toe"] == pytest.approx(df * 1000)
    assert d["p_s"] == pytest.approx(gsub * H ** 2 / 6) and w["pw"] == pytest.approx(GW * H ** 2 / 2)
    assert d["ph"] == pytest.approx(d["p_s"] + w["pw"]) and w["mo_w"] == pytest.approx(GW * H ** 3 / 6)
    assert w["u"] == pytest.approx(GW * (df + H) * B / 2) and w["mo_u"] == pytest.approx(GW * (df * B ** 2 / 2 + (H - df) * B ** 2 / 3))
    assert d["stem"]["mu"] == pytest.approx(1.5 * (gsub * h ** 3 / 18 + GW * h ** 3 / 6))
    assert d["stem"]["vu"] == pytest.approx(1.5 * (gsub * h ** 2 / 6 + GW * h ** 2 / 2))
    soil = next(ld for ld in d["loads"] if ld["key"] == "soil")
    assert soil["w"] == pytest.approx(20 * d["heel"] / 1000 * h)  # all of it saturated
    assert d["resistance"] == pytest.approx(0.5 * (0.9 * d["w_d"] - w["u"]))
    assert d["overturning"] == pytest.approx(1.2 * (d["mo_d"] + w["mo_w"] + w["mo_u"]))
    assert r["status"] == "ok" and d["fs"] >= 1.4 - 1e-9


def test_effective_stress_below_the_water_table():
    inp = RetainingWallInput(**WET, water_table_mm=2000, surcharge_kn_m2=0)
    # 1 m below the water table: sigma' = 18 x 2 + (20 - 9.81) x 1, and the water's 9.81 x 1
    assert rw.overburden(inp, 2.0, 0.0, 3.0, 0.0)[0] == pytest.approx(18 * 4 / 2 + 18 * 2 * 1 + (20 - GW) / 2)
    m3 = rw.stem_moment(inp, 1 / 3, 3000)
    assert m3 == pytest.approx((18 * 4 / 2 * (1 + 2 / 3) + 36 * 0.5 + (20 - GW) / 6) / 3 + GW / 6)
    assert rw.stem_shear(inp, 1 / 3, 3000) == pytest.approx((36 + 36 + (20 - GW) / 2) / 3 + GW / 2)
    # above the water table nothing changes
    dry = RetainingWallInput(surcharge_kn_m2=0)
    assert rw.stem_moment(inp, 1 / 3, 1500) == pytest.approx(rw.stem_moment(dry, 1 / 3, 1500))
    # a water table below the base and below a key's reach changes nothing at all
    base, deep = design_retaining_wall(RetainingWallInput()), design_retaining_wall(RetainingWallInput(**WET, water_table_mm=6000))
    assert deep["key_results"] == base["key_results"] and deep["bbs"] == base["bbs"]
    assert deep["data"]["water"]["u"] == 0 and deep["data"]["water"]["pw"] == 0


def test_water_in_front_at_the_ground_or_level_with_that_behind():
    geo = rw.Geometry(4000, 1250, 350, 200, 350, 300, 2850, 0.0)
    assert rw.heads(RetainingWallInput(**WET, water_table_mm=2000), geo) == pytest.approx((1.25, 3.25))  # above the ground in front
    assert rw.heads(RetainingWallInput(**WET, water_table_mm=4500), geo) == pytest.approx((0.75, 0.75))  # below it: level both sides
    assert rw.heads(RetainingWallInput(**WET, water_table_mm=5500), geo) == (0.0, 0.0)
    assert rw.front_water(RetainingWallInput(**WET, water_table_mm=4500)) == pytest.approx(0.5)
    assert rw.front_water(RetainingWallInput(**WET, water_table_mm=1000)) == 0.0
    # the passive pressure in front on the effective stress: 0.5 m dry, then gamma'
    inp = RetainingWallInput(**WET, water_table_mm=4500, sliding_resistance="passive")
    kp = rw.kp_rankine(30)
    def to(y: float) -> float:  # the integral of sigma' from the ground in front down to y, the water 0.5 m below it
        return 18 * 0.5 ** 2 / 2 + 18 * 0.5 * (y - 0.5) + (20 - GW) * (y - 0.5) ** 2 / 2
    by_hand = kp * (to(1.25) - to(0.9))  # the base's front face, from 0.9 to 1.25 m below the ground
    assert rw.passive(inp, geo) == pytest.approx(by_hand)


def test_the_uplift_in_the_heel_and_the_toe():
    inp = RetainingWallInput(**WET, water_table_mm=2000)
    r = design_retaining_wall(inp)
    d = r["data"]
    geo = _geo(r)
    st = rw.stability(inp, geo, 1 / 3)
    act = rw.heel_toe(inp, geo, st)
    B, T, Db = geo.B / 1000, geo.toe / 1000, geo.db / 1000
    u0, ku = st.uplift(B)
    assert (u0, u0 + ku * B) == pytest.approx((GW * 1.25, GW * 3.25))
    case = st.cases(B)[1]
    q0, k = case.line()
    toe_by_hand = 1.5 * ((q0 + u0) * T ** 2 / 2 + (k + ku) * T ** 3 / 6 - 25 * Db * T ** 2 / 2)
    assert act.toe_by_case[1] == pytest.approx(toe_by_hand)
    # the base in equilibrium: the loads less the contact pressure and the uplift, nought
    loads = sum(ld.w for ld in st.loads if ld.dead)
    assert case.v + st.u == pytest.approx(loads)
    assert d["cases"][1]["v"] == pytest.approx(loads - d["water"]["u"])
    flags = " ".join(f["message"] for f in r["sheet"]["flags"])
    assert "water table 2000 mm below the top" in flags and "weep holes" not in flags


def test_water_validation_and_stop():
    with pytest.raises(ValidationError):
        RetainingWallInput(**WET, saturated_unit_weight_kn_m3=17)
    RetainingWallInput(saturated_unit_weight_kn_m3=17)  # not read when drained
    with pytest.raises(ValidationError):
        RetainingWallInput(**WET, water_table_mm=-1)
    r = design_retaining_wall(RetainingWallInput(**WET, water_table_mm=0, retained_height_mm=1000, founding_depth_mm=3000, base_thickness_mm=1000,
                                                 toe_mm=4000, heel_mm=300))
    assert r["status"] == "stopped" and r["stop_message"].startswith("The uplift under the base is more than the weight")


def test_water_outputs():
    r = design_retaining_wall(RetainingWallInput(**WET, water_table_mm=4500, sliding_resistance="passive"))
    json.dumps(r, allow_nan=False)
    assert r["engine_version"] == "1.11.0" and r["reinforcement"]["water"] == 4500
    view = r["drawing"]["views"][0]
    marks = [i for i in view["items"] if i["t"] == "line" and i["layer"] == "centerline"]
    assert len(marks) == 2 and all(i["y1"] == i["y2"] == r["data"]["H"] - 4500 for i in marks)  # behind, and in front below the ground
    assert any(i["t"] == "text" and i["text"].startswith("water table, 4500") for i in view["items"])
    assert any("water table 4500 mm" in n for n in r["drawing"]["notes"])
    ids = [i["title"] for s in r["sheet"]["sections"] for i in s["items"]]
    assert any(t.startswith("Uplift under the base") for t in ids) and any(t.startswith("Water table in front") for t in ids)
    dry = design_retaining_wall(RetainingWallInput())
    assert all(v["layer"] != "centerline" for v in dry["drawing"]["views"][0]["items"]) and dry["data"]["water"] is None


def test_sweep_with_a_water_table():
    grid = itertools.product((0, 1500, 3500, 5000), (2000, 4500), ("friction", "key"), (0, 15))
    n_ok = 0
    for hw, hr, mode, beta in grid:
        r = design_retaining_wall(RetainingWallInput(**WET, water_table_mm=hw, retained_height_mm=hr, sliding_resistance=mode, backfill_slope_deg=beta))
        json.dumps(r, allow_nan=False)
        if r["status"] == "stopped":
            assert r["stop_message"].startswith("No base up to"), r["stop_message"]
            continue
        assert r["status"] == "ok", (hw, hr, mode, beta, _failed(r))
        d, w = r["data"], r["data"]["water"]
        assert d["fs"] >= 1.4 - 1e-9 and d["overturning"] <= d["restoring"] + 1e-9
        assert d["resistance"] == pytest.approx(0.5 * max(0.9 * d["w_d"] - w["u"], 0) + 0.9 * d["pp"])
        assert 0 <= w["h_toe"] <= w["h_heel"] and all(c["v"] > 0 and c["q_max"] <= 200 + 1e-6 for c in d["cases"])
        n_ok += 1
    assert n_ok >= 24


QUAKE = dict(earthquake="seismic")


def _wedge(phi, beta, ah, av):
    """The active thrust's coefficient by scanning the trial wedge's failure plane (1 high, delta = beta), to 1e-6."""
    p, b = math.radians(phi), math.radians(beta)
    best = 0.0
    for i in range(1, 200000):
        rho = b + (math.pi / 2 - b) * i / 200000
        w = 0.5 / (math.tan(rho) - math.tan(b))
        best = max(best, w * (ah * math.cos(rho - p) + (1 + av) * math.sin(rho - p)) / math.cos(rho - p - b))
    return 2 * best


def test_mononobe_okabe_coefficients():
    assert rw.ca_quake(30, 0, 0, 0) == pytest.approx(1 / 3) and rw.ca_quake(30, 20, 0, 0) == pytest.approx(rw.ka_rankine(30, 20))
    assert rw.cp_quake(30, 0, 0) == pytest.approx(3.0)
    for args in ((30, 0, 0.1, 0.0), (30, 0, 0.1, 2 / 30), (30, 15, 0.08, -0.05)):
        assert rw.ca_quake(*args) == pytest.approx(_wedge(*args), rel=1e-6)
    # phi 30, level, alpha_h 0.1, alpha_v nought: lambda = 5.711 deg, C_a = cos^2(24.289) / (cos^2 5.711 (1 + sqrt(sin 30 sin 24.289 / cos 5.711))^2)
    assert rw.ca_quake(30, 0, 0.1, 0.0) == pytest.approx(0.39655, abs=1e-5)
    cas = [rw.ca_quake(30, 0, ah, 0.0) for ah in (0, 0.05, 0.1, 0.2)]
    cps = [rw.cp_quake(30, ah, 0.0) for ah in (0, 0.05, 0.1, 0.2)]
    assert cas == sorted(cas) and cps == sorted(cps, reverse=True)  # the active grows and the passive falls with the acceleration
    inp = RetainingWallInput(**QUAKE)
    assert rw.quake_alpha_v(inp) == pytest.approx(0.1 * 2 / 3) and rw.quake_alpha_v(RetainingWallInput(**QUAKE, alpha_v=0.02)) == 0.02
    assert math.degrees(rw.quake_lambda(inp, -1)) == pytest.approx(math.degrees(math.atan(0.1 / (1 - 0.2 / 3))))
    assert rw.quake_dk(inp, 1 / 3) == pytest.approx(rw.ca_quake(30, 0, 0.1, 0.2 / 3) - 1 / 3) and rw.quake_dk(RetainingWallInput(), 1 / 3) == 0


def test_the_earthquakes_cases_by_hand():
    r = design_retaining_wall(RetainingWallInput(**QUAKE))
    d, eq = r["data"], r["data"]["quake"]
    assert r["status"] == "ok" and _failed(r) == [] and (d["B"], d["db"], d["tb"]) == (6000, 500, 400)
    hv, h, B, db = 5.25, 4.75, 6.0, 0.5
    w_c = 25 * (0.2 * h + 0.2 * h / 2 + B * db)
    w_s = 18 * 5.3 * h
    y_c = (25 * 0.2 * h * (db + h / 2) + 25 * 0.1 * h * (db + h / 3) + 25 * B * db * db / 2) / w_c
    for c, g in zip(eq["cases"], (1, -1), strict=True):
        av = g * 0.2 / 3
        ca = rw.ca_quake(30, 0, 0.1, av)
        assert c["sign"] == g and c["ca"] == pytest.approx(ca) and c["lambda"] == pytest.approx(math.degrees(math.atan(0.1 / (1 + av))))
        assert c["dp_s"] == pytest.approx((ca - 1 / 3) * 18 * hv ** 2 / 2) and c["dp_q"] == pytest.approx((ca - 1 / 3) * 10 * hv)
        assert c["pe"] == pytest.approx(0.1 * (w_c + w_s))
        assert c["mo_e"] == pytest.approx(c["dp_s"] * hv / 2 + c["dp_q"] * 2 * hv / 3 + 0.1 * (w_c * y_c + w_s * (db + h / 2)))
        assert c["ph"] == pytest.approx(ca * (18 * hv ** 2 / 2 + 10 * hv) + c["pe"])
        assert c["w_d"] == pytest.approx((1 + av) * (w_c + w_s)) and c["resistance"] == pytest.approx(0.5 * 0.9 * c["w_d"])
        assert c["overturning"] == pytest.approx(1.2 * d["mo_d"] + 1.4 * (d["mo_q"] + c["mo_e"]))
        assert all(abs(p["e"]) <= B * 1000 / 6 + 1e-6 for p in c["pressure"])
    assert min(c["fs"] for c in eq["cases"]) == pytest.approx(1.4, abs=0.01) and d["fs"] > 2  # sliding in the earthquake governs
    # 50 mm narrower fails in the earthquake for every toe
    inp, geo = RetainingWallInput(**QUAKE), _geo(r)
    for toe in range(300, 5300 - 50 + 1, 50):
        g = rw.Geometry(geo.hr, geo.df, geo.db, geo.tt, geo.tb, toe, 6000 - 50 - 400 - toe, 0.0)
        assert not rw.stable(inp, rw.stability(inp, g, 1 / 3), g.B / 1000)


def test_the_stem_in_the_earthquake():
    r = design_retaining_wall(RetainingWallInput(**QUAKE))
    d = r["data"]
    h, tt, tb, dk = 4.75, 0.2, 0.4, d["quake"]["dk"]
    static = (18 * h ** 3 / 6 + 10 * h ** 2 / 2) / 3
    quake = dk * (18 * h ** 3 / 4 + 2 * 10 * h ** 2 / 3) + 0.1 * 25 * (tt * h ** 2 / 2 + (tb - tt) * h ** 2 / 6)
    assert d["stem"]["mu"] == pytest.approx(1.5 * (static + quake))
    v_static = (18 * h ** 2 / 2 + 10 * h) / 3
    assert d["stem"]["vu"] == pytest.approx(1.5 * (v_static + dk * (18 * h ** 2 / 2 + 10 * h) + 0.1 * 25 * (tt + tb) * h / 2))
    inp, geo = RetainingWallInput(**QUAKE), _geo(r)
    with pytest.raises(ValueError):
        rw.stem_moment(inp, 1 / 3, 1000)  # the stem's shape is needed for its inertia
    # the moment at a section by Simpson's rule on the increments' and the inertia's pressures
    z, n = 2.0, 200
    def p(u):
        return dk * (18 * h / 2 + 2 * 10 * (1 - u / h)) + 0.1 * 25 * (tt + (tb - tt) * u / h)
    hs = z / n
    by_simpson = hs / 3 * sum((1 if i in (0, n) else 4 if i % 2 else 2) * p(i * hs) * (z - i * hs) for i in range(n + 1))
    assert rw.stem_moment(inp, 1 / 3, 2000, geo) == pytest.approx((18 * z ** 3 / 6 + 10 * z ** 2 / 2) / 3 + by_simpson)
    cut = d["stem"]["cut"]
    y = cut["theory"]
    d_y = 200 + 200 * (4750 - y) / 4750 - 50 - 10  # the stem's thickness y above the base, less the cover and half a T20
    assert 1.5 * rw.stem_moment(inp, 1 / 3, geo.h - y, geo) == pytest.approx(rw.resistance(d["stem"]["area"] / 2, d_y, 25, 415))


def test_the_heel_and_toe_in_the_earthquake():
    r = design_retaining_wall(RetainingWallInput(**QUAKE))
    inp, geo = RetainingWallInput(**QUAKE), _geo(r)
    st = rw.stability(inp, geo, 1 / 3)
    act = rw.heel_toe(inp, geo, st)
    assert len(act.heel_by_case) == len(act.toe_by_case) == 6 and len(r["data"]["heel_actions"]["m"]) == 6
    up = st.quakes[1]  # (1 - alpha_v), without the surcharge's weight
    case = up.cases(6.0)[1]
    q0, k = case.line()
    T, gv = 0.3, up.gv
    toe_by_hand = 1.5 * (sum((q0 + k * x) * (T - x) * T / 1000 for x in [(i + 0.5) * T / 1000 for i in range(1000)]) - gv * 25 * 0.5 * T ** 2 / 2)
    assert act.toe_by_case[5] == pytest.approx(toe_by_hand, rel=1e-5)
    x0, B = 0.7, 6.0
    soil = [ld for ld in up.loads if ld.on_heel and ld.dead]
    heel_by_hand = 1.5 * (sum(ld.w * (ld.x - x0) for ld in soil) + gv * 25 * 0.5 * (B - x0) ** 2 / 2
                          - sum((q0 + k * x) * (x - x0) * (B - x0) / 1000 for x in [x0 + (i + 0.5) * (B - x0) / 1000 for i in range(1000)]))
    assert act.heel_by_case[5] == pytest.approx(heel_by_hand, rel=1e-5)
    assert act.heel_hog == pytest.approx(max(act.heel_by_case))


def test_earthquake_validation():
    RetainingWallInput(**QUAKE, water="water_table", water_table_mm=2000)  # designed since STR-063
    with pytest.raises(ValidationError, match="beta \\+ lambda"):
        RetainingWallInput(**QUAKE, backfill_slope_deg=25)
    RetainingWallInput(backfill_slope_deg=25)  # without the earthquake
    RetainingWallInput(**QUAKE, backfill_slope_deg=20, alpha_h=0.08)  # 20 + 5.1 < 30
    for bad in (dict(alpha_h=0.0), dict(alpha_h=0.6), dict(alpha_v=-0.1), dict(bearing_increase_pct=60)):
        with pytest.raises(ValidationError):
            RetainingWallInput(**QUAKE, **bad)


def test_earthquake_outputs():
    r = design_retaining_wall(RetainingWallInput(**QUAKE, sliding_resistance="key", bearing_increase_pct=25))
    json.dumps(r, allow_nan=False)
    assert r["status"] == "ok" and r["engine_version"] == "1.11.0" and "IS 1893 (Part 3):2014" in r["code_basis"]
    titles = [s["title"] for s in r["sheet"]["sections"]]
    assert titles[5:] == ["6. Earthquake", "7. Stem", "8. Heel and toe", "9. Development of the bars", "10. Shear key"]
    ids = {i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"}
    assert {"overturning_eq", "sliding_eq", "middle_third_eq", "bearing_eq"} <= ids and r["checks_total"] == 38
    eq = r["data"]["quake"]
    assert eq["bearing"] == 250 and [c["sign"] for c in eq["cases"]] == [1, -1] and eq["cases"][1]["cp"] < 3 < eq["cases"][0]["cp"]
    # the key loaded by the larger C_p of the (1 + alpha_v) case: M_u = 1.5 C_p gamma (D_f a^2/2 + a^3/3)
    k, df = r["data"]["key"], r["data"]["df"] / 1000
    assert rw.key_coefficient(RetainingWallInput(**QUAKE)) == pytest.approx(eq["cases"][0]["cp"]) and rw.key_coefficient(RetainingWallInput()) == 3
    assert k["mu"] == pytest.approx(1.5 * eq["cases"][0]["cp"] * 18 * (df * (k["a"] / 1000) ** 2 / 2 + (k["a"] / 1000) ** 3 / 3))
    labels = {k["label"]: k["value"] for k in r["key_results"]}
    assert labels["Sliding factor in the earthquake"] >= 1.4 and labels["Largest pressure in the earthquake"] <= 250
    assert any("alpha_h 0.1 and alpha_v 0.0667" in n for n in r["drawing"]["notes"]) and r["reinforcement"]["quake"] == {"ah": 0.1, "av": 0.0667}
    names = [x["name"] for x in r["charts"][1]["series"]]
    assert any(n.startswith("Pressure, in the earthquake") for n in names) and "Safe bearing pressure in the earthquake" in names
    flags = " ".join(f["message"] for f in r["sheet"]["flags"])
    assert "The earthquake is designed for" in flags
    # the key is deep enough for the earthquake's sliding, which governs
    g = rw._with(_geo(r), key=r["data"]["key"]["a"])
    st = rw.stability(RetainingWallInput(**QUAKE, sliding_resistance="key", bearing_increase_pct=25), g, 1 / 3)
    assert st.fs_least >= 1.4 - 1e-9 and st.fs_least < st.fs
    static = design_retaining_wall(RetainingWallInput())
    assert static["data"]["quake"] is None and static["reinforcement"]["quake"] is None
    assert not any(k["label"].endswith("in the earthquake") for k in static["key_results"])


def test_sweep_with_the_earthquake():
    grid = itertools.product((0.06, 0.12), (2000, 4000), ("friction", "key"), (0, 10))
    n_ok = 0
    for ah, hr, mode, beta in grid:
        r = design_retaining_wall(RetainingWallInput(**QUAKE, alpha_h=ah, retained_height_mm=hr, sliding_resistance=mode, backfill_slope_deg=beta,
                                                     bearing_increase_pct=25))
        json.dumps(r, allow_nan=False)
        if r["status"] == "stopped":
            assert r["stop_message"].startswith("No base up to"), r["stop_message"]
            continue
        assert r["status"] == "ok", (ah, hr, mode, beta, _failed(r))
        d, eq = r["data"], r["data"]["quake"]
        for c in eq["cases"]:
            assert c["fs"] >= 1.4 - 1e-9 and c["overturning"] <= c["restoring"] + 1e-9 and c["ph"] > d["ph"]
            assert all(abs(p["e"]) <= d["B"] / 6 + 1e-6 and p["q_max"] <= 250 + 1e-6 for p in c["pressure"])
        static = rw.stem_moment(RetainingWallInput(retained_height_mm=hr, backfill_slope_deg=beta), rw.ka_rankine(30, beta), d["h"])
        assert d["stem"]["mu"] > 1.5 * static  # the increments and the inertia add to the stem's moment
        n_ok += 1
    assert n_ok >= 12


TWO = dict(layers="two")


def test_two_equal_layers_are_one_soil():
    """The layer-by-layer path with two layers of the one soil gives the one soil's design."""
    same = dict(layers="two", layer2_unit_weight_kn_m3=18, layer2_phi_deg=30, layer2_cohesion_kn_m2=0, layer2_saturated_unit_weight_kn_m3=20)
    for extra in ({}, dict(water="water_table", water_table_mm=2500), dict(sliding_resistance="key")):
        one = design_retaining_wall(RetainingWallInput(**extra))
        two = design_retaining_wall(RetainingWallInput(**same, **extra))
        d1, d2 = one["data"], two["data"]
        assert two["key_results"][0]["value"] == one["key_results"][0]["value"]
        for k in ("p_s", "p_q", "ph", "mo_d", "mo_q", "w_d", "mr_d", "fs", "pp"):
            assert d2[k] == pytest.approx(d1[k], rel=1e-9, abs=2e-6), k
        assert d2["stem"]["mu"] == pytest.approx(d1["stem"]["mu"]) and d2["heel_actions"]["m"] == pytest.approx(d1["heel_actions"]["m"])


def test_cohesive_soil_by_hand():
    inp = RetainingWallInput(cohesion_kn_m2=5)
    r = design_retaining_wall(inp)
    d, sd = r["data"], r["data"]["soil"]
    assert r["status"] == "ok" and _failed(r) == [] and d["H"] == 5250 and d["df_min"] == pytest.approx(200 / 18 / 9 * 1000)
    rc = 2 * 5 / math.sqrt(1 / 3)  # 2 c' / sqrt(K_a) = 17.32 kN/m2 of vertical stress
    assert sd["crack"] == pytest.approx((rc - 10) / 18 * 1000, abs=1e-3) and sd["crack_q0"] == pytest.approx(rc / 18 * 1000, abs=1e-3)
    # without the surcharge Bell's 6 y - 5.77 is below 5 y down to 5.77 m: the least pressure throughout
    assert d["p_s"] == pytest.approx(5 * 5.25 ** 2 / 2) and d["mo_d"] == pytest.approx(5 * 5.25 ** 3 / 6)
    # with it, Bell's 6 y + 3.33 - 5.77 passes 5 y at 2.44 m: the surcharge's share is the triangle above 5 y
    y0 = 2 * 5 * math.sqrt(1 / 3) - 10 / 3
    assert sd["pressure_q"][1] == pytest.approx([y0 * 1000, 5 * y0])
    assert d["p_q"] == pytest.approx((5.25 - y0) ** 2 / 2) and d["mo_q"] == pytest.approx((5.25 - y0) ** 3 / 6)
    # the stem: the same diagram over h = 4.9 m
    h = d["h"] / 1000
    assert d["stem"]["mu"] == pytest.approx(1.5 * (5 * h ** 3 / 6 + (h - y0) ** 3 / 6))
    assert rw.active_at(inp, rw.soils(inp)[0], 18 * 3.0, 3.0, 10) == pytest.approx((54 + 10) / 3 - 2 * 5 * math.sqrt(1 / 3))
    assert rw.active_at(inp, rw.soils(inp)[0], 18 * 0.2, 0.2, 10) == pytest.approx(1.0)  # 5 y above the crack


def test_layers_by_hand():
    r = design_retaining_wall(RetainingWallInput(**TWO))
    d, sd = r["data"], r["data"]["soil"]
    ka2 = (1 - math.sin(math.radians(33))) / (1 + math.sin(math.radians(33)))
    # the soil in front and under the base is the second layer: Rankine's depth and K_p by it
    assert d["df_min"] == pytest.approx(200 / 19 * ka2 ** 2 * 1000) and d["df"] == 950 and d["H"] == 4950
    assert [ly["ka"] for ly in sd["layers"]] == [pytest.approx(1 / 3), pytest.approx(ka2)] and sd["layers"][1]["bottom"] is None
    d2 = 2.95  # the second layer's depth on the heel's plane
    assert d["p_s"] == pytest.approx(18 * 2 ** 2 / 6 + ka2 * (36 * d2 + 19 * d2 ** 2 / 2))
    assert d["p_q"] == pytest.approx(10 * 2 / 3 + ka2 * 10 * d2)
    assert sd["pressure"] == [[0.0, 0.0], [2000.0, pytest.approx(12.0)], [2000.0, pytest.approx(36 * ka2)], [4950.0, pytest.approx(ka2 * (36 + 19 * d2))]]
    mo = 18 * 2 ** 2 / 6 * (d2 + 2 / 3) + ka2 * (36 * d2 ** 2 / 2 + 19 * d2 ** 3 / 6)
    assert d["mo_d"] == pytest.approx(mo)
    soil = [ld for ld in rw.stability(RetainingWallInput(**TWO), _geo(r), 1 / 3).loads if ld.key == "soil"][0]
    assert soil.w == pytest.approx(d["heel"] / 1000 * (18 * 2 + 19 * (d["h"] / 1000 - 2)))
    passive = design_retaining_wall(RetainingWallInput(**TWO, sliding_resistance="passive"))
    assert passive["data"]["kp"] == pytest.approx(1 / ka2)


def test_layers_below_a_water_table():
    inp = RetainingWallInput(layers="three", layer2_cohesion_kn_m2=8, water="water_table", water_table_mm=2500)
    pieces = rw._pieces(inp, 2.5, 4.0)
    assert [(a, b) for a, b, *_ in pieces] == [(0.0, 2.0), (2.0, 2.5), (2.5, 3.0), (3.0, 4.0)]
    assert [g for _, _, _, g, _ in pieces] == pytest.approx([18, 19, 20 - 9.81, 21 - 9.81])
    assert pieces[3][2] == pytest.approx(36 + 19 * 0.5 + 10.19 * 0.5)
    assert rw.soil_weight(inp, 4.0) == pytest.approx(36 + 9.5 + 10 + 21)
    r = design_retaining_wall(inp)
    assert r["status"] == "ok" and _failed(r) == []
    sd = r["data"]["soil"]
    assert [2500.0, pytest.approx(12.5)] in sd["pressure"] and sd["crack"] == 0  # the second layer at its least pressure, 5 y
    flags = " ".join(f["message"] for f in r["sheet"]["flags"])
    assert "three level layers" in flags and "the cohesion lowers the pressure" in flags


def test_layer_and_cohesion_validation():
    for bad, msg in ((dict(layers="two", layer2_phi_deg=25, backfill_slope_deg=26), "less than its angle of internal friction, in each layer"),
                     (dict(layers="three", layer1_mm=3000, layer2_mm=1500), "at or above it"),
                     (dict(layers="two", water="water_table", layer2_saturated_unit_weight_kn_m3=18), "in each layer")):
        with pytest.raises(ValidationError, match=msg):
            RetainingWallInput(**bad)
    RetainingWallInput(layers="two", layer1_mm=4000)  # ends at the ground in front
    RetainingWallInput(layers="two", backfill_slope_deg=10, cohesion_kn_m2=5)  # layers parallel to a slope, cohesive (STR-064)
    RetainingWallInput(layers="one", layer2_saturated_unit_weight_kn_m3=15, water="water_table")  # a hidden layer not read
    RetainingWallInput(cohesion_kn_m2=5, earthquake="seismic")  # a cohesive soil in the earthquake (STR-067)
    RetainingWallInput(layers="two", layer2_cohesion_kn_m2=5, earthquake="seismic", backfill_slope_deg=10)


def test_layer_outputs():
    r = design_retaining_wall(RetainingWallInput(layers="three", layer2_cohesion_kn_m2=4, sliding_resistance="key"))
    json.dumps(r, allow_nan=False)
    assert r["status"] == "ok" and r["reinforcement"]["layers"] == [
        {"top": 0.0, "gamma": 18, "phi": 30, "c": 0}, {"top": 2000.0, "gamma": 19, "phi": 33, "c": 4}, {"top": 3000.0, "gamma": 20, "phi": 36, "c": 0}]
    titles = [i["title"] for s in r["sheet"]["sections"] for i in s["items"]]
    assert sum(t.startswith("Layer ") and "coefficient of active pressure" in t for t in titles) == 3
    assert any("of the deepest layer" in t for t in titles) and any(t.startswith("Thrust of the surcharge: the area") for t in titles)
    view = r["drawing"]["views"][0]
    H = r["data"]["H"]
    bounds = [i for i in view["items"] if i["t"] == "line" and i["layer"] == "support" and i["y1"] == i["y2"] and i["y1"] in (H - 2000, H - 3000)]
    assert len(bounds) == 2  # the boundaries behind the wall, both above the ground in front
    assert any(i["t"] == "text" and i["text"] == "layer 2: gamma 19, phi 33, c' 4" for i in view["items"])
    assert any("three level layers" in n for n in r["drawing"]["notes"])
    dry = design_retaining_wall(RetainingWallInput())
    assert dry["data"]["soil"] is None and dry["reinforcement"]["layers"] is None
    assert not any(i["t"] == "text" and i["text"].startswith("layer") for i in dry["drawing"]["views"][0]["items"])


def test_sweep_with_layers_and_cohesion():
    grid = itertools.product(("one", "two", "three"), (0, 6), ("drained", "water_table"), ("friction", "key"))
    n_ok = 0
    for layers, c, water, mode in grid:
        if layers == "one" and c == 0:
            continue
        inp = RetainingWallInput(layers=layers, cohesion_kn_m2=c, layer2_cohesion_kn_m2=c / 2, water=water, water_table_mm=2500, sliding_resistance=mode)
        r = design_retaining_wall(inp)
        json.dumps(r, allow_nan=False)
        if r["status"] == "stopped":
            assert r["stop_message"].startswith("No base up to"), r["stop_message"]
            continue
        assert r["status"] == "ok", (layers, c, water, mode, _failed(r))
        d = r["data"]
        assert d["fs"] >= 1.4 - 1e-9 and d["overturning"] <= d["restoring"] + 1e-9 and d["p_q"] >= -1e-9
        assert all(v >= -1e-9 for _, v in d["soil"]["pressure"]) and d["soil"]["pressure"][-1][0] == pytest.approx(d["hv"])
        # the stem's moment at its base equals the diagram's, by trapezoids on the listed points (exact: linear between them)
        pts = rw.pressure_points(inp, d["h"] / 1000.0, inp.surcharge_kn_m2)
        h = d["h"] / 1000
        m = sum((y2 - y1) / 6 * (p1 * (2 * (h - y1) + (h - y2)) + p2 * ((h - y1) + 2 * (h - y2)))
                for (y1, p1), (y2, p2) in zip(pts, pts[1:], strict=False))
        water_m = 9.81 * max(h - 2.5, 0) ** 3 / 6 if water == "water_table" else 0.0
        assert d["stem"]["mu"] == pytest.approx(1.5 * (m + water_m))
        n_ok += 1
    assert n_ok >= 16


TALL = dict(friction=0.7, retained_height_mm=6000)


def _cost(inp, q):
    return q["concrete_m3"] + inp.steel_cost_ratio * q["steel_kg"] / 1000


def test_a_thinner_wider_base_that_costs_less():
    inp = RetainingWallInput(**TALL)
    r = design_retaining_wall(inp)
    d, w, q = r["data"], r["data"]["widened"], r["quantities"]
    assert r["status"] == "ok" and _failed(r) == [] and r["engine_version"] == "1.11.0"
    assert (d["B"], d["db"], d["toe"]) == (4250, 550, 1000) and r["key_results"][0]["value"] == "4250 x 550"
    assert w == {"B0": 4050, "db0": 950, "toe0": 1300, "steel0": 3749.9, "concrete0": 58.95, "steel": q["steel_kg"],
                 "concrete": q["concrete_m3"], "ratio": 10}
    # the least thickness at its least width, entered, is the wall the search had before widening
    d0 = RetainingWallInput(**TALL, base_thickness_mm=950, toe_mm=1300, heel_mm=4050 - 1300 - design_retaining_wall(
        RetainingWallInput(**TALL, base_thickness_mm=950))["data"]["tb"])
    r0 = design_retaining_wall(d0)
    assert r0["quantities"]["steel_kg"] == 3749.9 and r0["quantities"]["concrete_m3"] == 58.95 and _failed(r0) == []
    assert _cost(inp, q) == pytest.approx(84.989, abs=1e-3) and _cost(inp, r0["quantities"]) == pytest.approx(96.449, abs=1e-3)
    # the widened wall entered is the same wall
    again = design_retaining_wall(RetainingWallInput(**TALL, base_thickness_mm=550, toe_mm=1000, heel_mm=d["heel"]))
    assert again["quantities"] == q and again["data"]["widened"] is None
    steps = {i["title"].split(":")[0]: i for sec in r["sheet"]["sections"] for i in sec["items"] if "interpretation 205" in i.get("title", "")}
    assert steps["Base thickness"]["value"] == 550 and steps["Base thickness"]["sub"].endswith("= 96.449")
    assert "Base" in steps and steps["Base"]["value"] == 4250


def test_the_ratio_weighs_the_steel():
    dear = design_retaining_wall(RetainingWallInput(**TALL, steel_cost_ratio=30))["data"]
    assert (dear["B"], dear["db"]) == (4250, 700)  # dear steel: a thicker base, less steel, than at 10
    least_concrete = design_retaining_wall(RetainingWallInput(steel_cost_ratio=0))
    d = least_concrete["data"]
    assert (d["B"], d["db"], d["toe"]) == (3950, 300, 800) and d["widened"]["concrete"] < d["widened"]["concrete0"]
    assert d["widened"]["steel"] > d["widened"]["steel0"]  # more steel, which the ratio of 0 does not count
    for kw in ({}, dict(friction=0.6), dict(sliding_resistance="key"), dict(earthquake="seismic"), dict(backfill_slope_deg=20)):
        assert design_retaining_wall(RetainingWallInput(**kw))["data"]["widened"] is None, kw  # ordinary walls keep the least thickness
    with pytest.raises(ValidationError):
        RetainingWallInput(steel_cost_ratio=-1)
    with pytest.raises(ValidationError):
        RetainingWallInput(steel_cost_ratio=51)


def test_entered_sizes_are_never_widened():
    for kw in (dict(base_thickness_mm=950), dict(toe_mm=1300, heel_mm=2250), dict(toe_mm=1000, heel_mm=2750)):
        r = design_retaining_wall(RetainingWallInput(**TALL, **kw))
        assert r["data"]["widened"] is None, kw
    r = design_retaining_wall(RetainingWallInput(**TALL, base_thickness_mm=950))
    assert r["data"]["db"] == 950 and not any("interpretation 205" in i.get("title", "") for s in r["sheet"]["sections"] for i in s["items"])


def test_the_walk_by_its_parts():
    inp = RetainingWallInput(**TALL)
    ka, cover = rw.ka_rankine(30, 0), rw.effective_cover(inp)
    chosen = rw.search(inp)
    assert chosen.widened is not None and chosen.geo.db == 550
    with mock.patch.object(rw, "thinner", lambda inp, ka, cover, d: d):
        base = rw.search(inp)
    assert (base.geo.B, base.geo.db) == (4050, 950)
    # down from 950: at each thickness the first width, from the one above, at which a toe in order of the least pressure passes
    B, walked = base.geo.B, []
    for db in range(900, 250, -50):
        geo = rw.Geometry(6000, rw.founding(inp, db), db, 200, 200, 300, 300, 0)
        stem = rw.select_stem(inp, geo, ka, cover)[0]
        geo, found = rw._with(geo, tb=stem.tb), None
        while B <= 4050 * 1.25 and found is None:
            found = rw.passing_toe(inp, ka, cover, geo, stem, B, base.df_min)
            B += 0 if found is not None else 50
        if found is None:
            break
        walked.append((db, B, found.geo.toe, rw.wall_cost(inp, *rw.take_off(inp, found, cover))))
    assert walked[-1][0] > 300 and min(walked, key=lambda w: w[3])[:3] == (550, 4250, 1000)
    assert all(b >= a for a, b in zip([w[1] for w in walked], [w[1] for w in walked][1:], strict=False))  # never narrower as it thins
    assert rw.wall_cost(inp, 3000.0, 40.0) == 70.0


def test_sweep_of_the_widening():
    grid = itertools.product((0.5, 0.7), (4000, 6000), (0, 10, 30), ("friction", "key"))
    widened = 0
    for mu, hr, ratio, mode in grid:
        inp = RetainingWallInput(friction=mu, retained_height_mm=hr, steel_cost_ratio=ratio, sliding_resistance=mode)
        r = design_retaining_wall(inp)
        json.dumps(r, allow_nan=False)
        assert r["status"] == "ok" and _failed(r) == [], (mu, hr, ratio, mode)
        w = r["data"]["widened"]
        if w is None:
            continue
        widened += 1
        assert r["data"]["db"] < w["db0"] and _cost(inp, r["quantities"]) < w["concrete0"] + ratio * w["steel0"] / 1000 - 1e-9
        heel0 = w["B0"] - w["toe0"] - design_retaining_wall(RetainingWallInput(
            friction=mu, retained_height_mm=hr, sliding_resistance=mode, base_thickness_mm=w["db0"]))["data"]["tb"]
        q0 = design_retaining_wall(RetainingWallInput(friction=mu, retained_height_mm=hr, sliding_resistance=mode, base_thickness_mm=w["db0"],
                                                      toe_mm=w["toe0"], heel_mm=heel0))["quantities"]
        assert (q0["steel_kg"], q0["concrete_m3"]) == (w["steel0"], w["concrete0"])
    assert widened >= 3


# ------------------------------------------------------------------------------------------------ STR-052: the counterfort wall

CF6 = dict(wall="counterfort", retained_height_mm=6000)


def test_counterfort_panel():
    from app.modules.structural.domain import retaining_wall_counterfort as cfw

    for L, smax, want in ((10000, 3000, (4, 2620, 1070)), (4000, 3000, (2, 2200, 900)), (10000, 4500, (3, 3550, 1450)), (2500, 6000, (2, 1370, 565))):
        p = cfw.panel(RetainingWallInput(wall="counterfort", length_mm=L, counterfort_spacing_mm=smax))
        assert (p.n, p.s, p.a) == want
        assert (p.n - 1) * p.s + 2 * p.a == pytest.approx(L) and p.s <= smax and p.s % 10 == 0
        # the ends' overhang moment w a^2/2 not less than an interior support's w s^2/12, a little more for the spacing rounded down by
        # under 10 mm: a grows by (n - 1)/2 of it and s / sqrt 6 falls by 1 / sqrt 6 of it
        assert 0 <= p.a - p.s / math.sqrt(6) <= 10 * ((p.n - 1) / 2 + 1 / math.sqrt(6))
        assert p.n == 2 or L / (p.n - 2 + 2 / math.sqrt(6)) > smax  # one fewer would be too far apart
        assert p.positions[0] == p.a and p.positions[-1] == pytest.approx(L - p.a)


def test_counterfort_validation_and_stop():
    with pytest.raises(ValidationError, match="uniform thickness"):
        RetainingWallInput(**CF6, stem_top_mm=250, stem_base_mm=300)
    with pytest.raises(ValidationError, match="at least 2500 mm"):
        RetainingWallInput(**CF6, length_mm=2000)
    assert RetainingWallInput(**CF6, stem_top_mm=300, stem_base_mm=300).stem_base_mm == 300
    thin = design_retaining_wall(RetainingWallInput(wall="counterfort", retained_height_mm=8000, stem_top_mm=150, stem_base_mm=150))
    assert thin["status"] == "stopped" and thin["stop_message"].startswith("The stem's thickness entered needs compression steel")
    # 8 m in the earthquake: the counterforts at 2620 need more than a metre's thickness at every base (STR-066)
    tall = design_retaining_wall(RetainingWallInput(wall="counterfort", retained_height_mm=8000, earthquake="seismic", sliding_resistance="key"))
    assert tall["status"] == "stopped" and tall["stop_message"].startswith("No counterfort up to 1 m thick carries the pressure")


def test_counterfort_worked_example():
    r = design_retaining_wall(RetainingWallInput(**CF6))
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == 52 and r["engine_version"] == "1.11.0"
    assert (d["h"], d["db"], d["tb"], d["tt"], d["toe"], d["heel"], d["B"]) == (6700, 550, 250, 250, 1400, 3700, 5350)
    assert d["panel"] == {"n": 4, "s": 2620, "a": 1070} and d["widened"]["db0"] == 850
    h, s, gf = 6.7, 2.62, 1.5
    # the stem's bands: the greatest pressure at each band's foot, p_d = K_a gamma z and p_q = K_a q
    for b, z in zip(d["stem"]["bands"], (h / 3, 2 * h / 3, h), strict=True):
        pd, pq = 18 * z / 3, 10 / 3
        assert b["pd"] == pytest.approx(pd) and b["pq"] == pytest.approx(pq)
        assert b["m_sup"] == pytest.approx(gf * (pd * s * s / 12 + pq * s * s / 9)) and b["m_span"] == pytest.approx(gf * (pd * s * s / 16 + pq * s * s / 12))
        assert b["v"] == pytest.approx(gf * (pd + pq) * 0.6 * s)
    assert [(b["dia"], b["back"]) for b in d["stem"]["bands"]] == [(10, 300), (10, 190), (20, 300)]
    # the stem's bottom a cantilever within half a spacing of the base
    av, v = 1.31, d["stem"]["vertical"]
    assert v["av"] == 1310 and v["mu"] == pytest.approx(gf / 3 * ((18 * h + 10) * av ** 2 / 2 - 18 * av ** 3 / 3))
    assert v["vu"] == pytest.approx(gf / 3 * ((18 * h + 10) * av - 18 * av ** 2 / 2)) and (v["dia"], v["s"]) == (12, 130)
    # the counterfort: the pressure on a spacing over the stem's height, a T-beam with the stem its flange
    c = d["counterfort"]
    assert c["mu"] == pytest.approx(gf * s / 3 * (18 * h ** 3 / 6 + 10 * h ** 2 / 2)) and c["vu"] == pytest.approx(gf * s / 3 * (18 * h ** 2 / 2 + 10 * h))
    assert c["theta"] == pytest.approx(math.degrees(math.atan(3.7 / h))) and c["D"] == pytest.approx(3950 * h / math.hypot(3.7, h))
    assert c["bf"] == 2620 and (c["bw"], c["count"], c["dia"], c["link"]) == (300, 3, 32, 8)
    assert c["vu_net"] == pytest.approx(c["vu"] - c["mu"] / (c["d"] / 1000) * 3.7 / h, abs=1e-5)
    assert [t["s"] for t in c["ties"]] == [190, 150, 120] and (c["vties"]["dia"], c["vties"]["s"]) == (8, 150)
    # the heel: its greatest net load down at the heel's end without the surcharge's weight
    assert d["heel_slab"]["w_down"] == pytest.approx(gf * (18 * h + 25 * 0.55 - d["cases"][1]["q_heel"]), abs=1e-5)
    # over the end counterforts a^2/2 = 0.5725 just exceeds an interior support's s^2/12 = 0.5720, the spacing rounded down
    assert d["heel_slab"]["m_top"] == pytest.approx(d["heel_slab"]["w_down"] * max(s * s / 12, 1.07 ** 2 / 2), abs=1e-5)
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Counterforts"] == "4 x 300 at 2620, 3-T32" and kr["Stem, horizontal (earth face)"] == "T10 @ 300 / T10 @ 190 / T20 @ 300 (top to bottom)"
    assert kr["Base B x D_b"] == "5350 x 550" and kr["Sliding factor"] == 1.41


def test_counterfort_weight_in_the_stability():
    r = design_retaining_wall(RetainingWallInput(**CF6))
    d = r["data"]
    w = {ld["key"]: ld for ld in d["loads"]}["counterfort"]
    # 4 counterforts 300 thick at 2620: each a triangle 3.7 x 6.7 / 2, its concrete less the soil
    assert w["w"] == pytest.approx((25 - 18) * 3.7 * 6.7 / 2 * 300 / 2620) and w["x"] == pytest.approx(1.4 + 0.25 + 3.7 / 3) and w["dead"]
    cantilever = design_retaining_wall(RetainingWallInput(retained_height_mm=6000))
    assert "counterfort" not in {ld["key"] for ld in cantilever["data"]["loads"]} and d["wall"] == "counterfort"


def test_counterfort_outputs():
    r = design_retaining_wall(RetainingWallInput(**CF6))
    items = r["bbs"]["items"]
    assert [i["mark"] for i in items] == list("abcdefghijklmnopq")
    assert items[0]["description"] == "Stem, horizontal, earth face, band 1, T10 at 300" and items[0]["count"] == math.ceil(6700 / 3 / 300)
    assert items[0]["cutting_length_mm"] == 10000 - 100
    m = items[12]
    assert m["description"].startswith("Counterforts, along the back edge, 3-T32") and m["count"] == 12
    assert m["dims"]["A"] == round(6650 * math.hypot(3700, 6700) / 6700)
    assert r["bbs"]["stirrup_count"] == sum(i["count"] for i in items if "ties" in i["description"])
    assert r["bbs"]["total_weight_kg"] == pytest.approx(sum(i["weight_kg"] for i in items), abs=0.05)
    q = r["quantities"]
    assert q["concrete_m3"] == pytest.approx((0.25 * 6.7 + 5.35 * 0.55) * 10 + 4 * 0.3 * 3.7 * 6.7 / 2, abs=5e-4)
    assert q["steel_kg"] == pytest.approx(r["bbs"]["total_weight_kg"], abs=0.05)
    assert [v["id"] for v in r["drawing"]["views"]] == ["section", "plan"] and [c["id"] for c in r["charts"]] == ["stem", "pressure"]
    stem = r["charts"][0]["series"]
    assert [x["name"] for x in stem] == ["Over the counterforts", "At mid-span", "Earth face bars", "Front face bars"]
    assert [sec["title"] for sec in r["sheet"]["sections"]][5:] == ["6. Stem between the counterforts", "7. Heel and toe", "8. Counterforts", "9. Ties",
                                                                    "10. Development of the bars"]
    assert any("4 counterforts 300 thick at 2620 centres" in f["message"] for f in r["sheet"]["flags"])
    json.dumps(r, allow_nan=False)
    for sec in r["sheet"]["sections"]:
        for i in sec["items"]:
            assert i["ref"], i


def test_counterfort_with_a_key_water_and_layers():
    keyed = design_retaining_wall(RetainingWallInput(**CF6, sliding_resistance="key"))
    assert keyed["status"] == "ok" and keyed["data"]["key"] is not None and keyed["sheet"]["sections"][-1]["title"] == "11. Shear key"
    assert keyed["bbs"]["items"][-2]["shape"] == "U, legs up into the base"
    wet = design_retaining_wall(RetainingWallInput(**CF6, water="water_table", water_table_mm=3000))
    assert wet["status"] == "ok" and wet["data"]["stem"]["bands"][2]["pd"] > design_retaining_wall(RetainingWallInput(**CF6))["data"]["stem"]["bands"][2]["pd"]
    layered = design_retaining_wall(RetainingWallInput(**CF6, layers="two", cohesion_kn_m2=5))
    assert layered["status"] == "ok" and _failed(layered) == []
    # a sloping backfill: the thrust's vertical component carried by the heel, spread across it
    slope = design_retaining_wall(RetainingWallInput(wall="counterfort", retained_height_mm=5000, backfill_slope_deg=15))
    d = slope["data"]
    pv = {ld["key"]: ld["w"] for ld in d["loads"]}
    loads = d["heel_slab"]["loads"]
    spread = 1.5 * (pv["pv"] + pv["pv_q"]) / (d["heel"] / 1000)
    c0 = d["cases"][0]
    q0, k = c0["q_toe"], (c0["q_heel"] - c0["q_toe"]) / (d["B"] / 1000)
    x0 = (d["toe"] + d["tb"]) / 1000
    without = 1.5 * (18 * d["h"] / 1000 + 10 + 25 * d["db"] / 1000 - (q0 + k * x0))  # the wedge is nought at the stem's face
    assert slope["status"] == "ok" and spread > 0 and loads[0]["x"] == x0 * 1000 and loads[0]["w"] == pytest.approx(without + spread, abs=1e-5)


def test_sweep_of_counterfort_walls():
    grid = itertools.product((3000, 6000), (0, 15), (2500, 4000), ("friction", "key"))
    for hr, beta, smax, mode in grid:
        r = design_retaining_wall(RetainingWallInput(wall="counterfort", retained_height_mm=hr, backfill_slope_deg=beta, counterfort_spacing_mm=smax,
                                                     sliding_resistance=mode))
        json.dumps(r, allow_nan=False)
        assert r["status"] == "ok" and _failed(r) == [], (hr, beta, smax, mode, _failed(r))
        d = r["data"]
        assert d["fs"] >= 1.4 - 1e-9 and d["tt"] == d["tb"] and d["panel"]["s"] <= smax
        for b in d["stem"]["bands"]:
            assert b["back_area"] >= max(b["as_sup"], b["as_min"]) - 1e-6 and b["front_area"] >= max(b["as_span"], b["as_min"]) - 1e-6
            assert max(b["back"], b["front"]) <= min(3 * b["d"], 300) + 1e-9 and b["tau"] <= b["tc"] + 1e-9
        c = d["counterfort"]
        assert c["count"] * math.pi * c["dia"] ** 2 / 4 >= max(c["as_flex"], c["as_min"]) - 1e-6 and c["tau"] <= 3.1
        assert all(t["area"] >= t["req"] - 1e-6 and 100 <= t["s"] <= t["s_max"] + 1e-9 for t in [*c["ties"], c["vties"]])
        assert d["ends"]["stem"][0] <= d["ends"]["stem"][1] and d["ends"]["heel"][0] <= d["ends"]["heel"][1]


# ------------------------------------------------------------------------------------------------ STR-066: the counterfort wall in the earthquake

def test_counterfort_in_the_earthquake_by_closed_forms():
    r = design_retaining_wall(RetainingWallInput(**CF6, earthquake="seismic"))
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == 56 and r["engine_version"] == "1.11.0"
    assert (d["db"], d["tb"], d["toe"], d["heel"], d["B"]) == (550, 250, 1050, 7050, 8350)
    h, s, gf, ka, t, av_ = 6.7, 2.62, 1.5, 1 / 3, 0.25, 0.1 * 2 / 3
    # the increments of each case on the stem: (C_a - K_a) gamma h^2/2 and (C_a - K_a) q h
    cas = {g: _mo(30, 0, math.degrees(math.atan(0.1 / (1 + g * av_))), g * av_) for g in (1, -1)}
    g = max(cas, key=cas.get)
    dk = cas[g] - ka
    dps, dpq = dk * 18 * h * h / 2, dk * 10 * h
    assert d["quake"]["stem"][0 if g == 1 else 1] == pytest.approx([dps, dpq], abs=1e-5)
    pe = dps / h + 0.1 * 25 * t  # the soil's increment spread over h and the stem's inertia, uniform, as dead load
    # each band at its foot, the earthquake's larger case governing: p_d with p_e, p_q with the surcharge's triangle 2 dP_q (1 - z/h) / h
    for b, z in zip(d["stem"]["bands"], (h / 3, 2 * h / 3, h), strict=True):
        pd, pq = 18 * z / 3 + pe, 10 / 3 + 2 * dpq / h * (1 - z / h)
        assert b["case"] == g and b["z"] == pytest.approx(z * 1000) and b["pd"] == pytest.approx(pd) and b["pq"] == pytest.approx(pq)
        assert b["m_sup"] == pytest.approx(gf * (pd * s * s / 12 + pq * s * s / 9)) and b["v"] == pytest.approx(gf * (pd + pq) * 0.6 * s)
    # the stem's bottom: the static pressure within a_v and the increments' there, p_e a_v^2/2 and the triangle's 2 dP_q a_v^3 / (3 h^2)
    av, v = 1.31, d["stem"]["vertical"]
    static_m = (18 * h + 10) * av ** 2 / 2 / 3 - 18 * av ** 3 / 3 / 3
    assert v["mu"] == pytest.approx(gf * (static_m + pe * av ** 2 / 2 + 2 * dpq * av ** 3 / (3 * h * h)))
    assert v["vu"] == pytest.approx(gf * ((18 * h + 10) * av / 3 - 18 * av ** 2 / 6 + pe * av + dpq * av ** 2 / (h * h)))
    # the counterfort: the stem's moment on a spacing with the increments at h/2 and 2h/3 and the stem's inertia, and its own inertia, a
    # triangle 7.05 x 6.7 / 2 by 550 at h/3
    c, lh, bw = d["counterfort"], 7.05, 0.55
    fe = 0.1 * 25 * bw * lh * h / 2
    assert (c["v_e"], c["m_e"]) == (pytest.approx(fe), pytest.approx(fe * h / 3)) and (c["bw"], c["count"], c["dia"]) == (550, 7, 32)
    m_stem = ka * (18 * h ** 3 / 6 + 10 * h * h / 2) + dps * h / 2 + dpq * 2 * h / 3 + 0.1 * 25 * t * h * h / 2
    v_stem = ka * (18 * h * h / 2 + 10 * h) + dps + dpq + 0.1 * 25 * t * h
    assert c["mu"] == pytest.approx(gf * (s * m_stem + fe * h / 3)) and c["vu"] == pytest.approx(gf * (s * v_stem + fe))
    # the stability: the counterforts' concrete less the soil it displaces, times alpha_h, at its centroid h/3 above the base's top
    w_cf = (25 - 18) * lh * h / 2 * 550 / 2620
    ine = {x["key"]: x for x in d["quake"]["inertia"]}
    assert ine["counterfort"]["f"] == pytest.approx(0.1 * w_cf) and ine["counterfort"]["y"] == pytest.approx(0.55 + h / 3)
    # the heel in all six cases, the earthquake's weights times (1 +/- alpha_v)
    names = {x["case"] for x in d["heel_slab"]["loads"]}
    assert len(names) == 6 and sum(n.startswith("in the earthquake") for n in names) == 4 and d["heel_slab"]["w_up"] > 0
    assert len(d["toe_actions"]["m"]) == 6


def test_counterfort_in_the_earthquake_outputs():
    r = design_retaining_wall(RetainingWallInput(**CF6, earthquake="seismic"))
    steps = [i for sec in r["sheet"]["sections"] for i in sec["items"]]
    assert sum("Stem in the earthquake" in i["title"] for i in steps) == 2
    assert all("interpretation 239" in i["title"] for i in steps if i["title"].startswith("Band ") and "the pressure where" in i["title"])
    assert any(i["title"].startswith("Counterfort's own inertia") for i in steps)
    assert sum(i["title"].startswith("Toe, ") for i in steps) == 6
    assert {"overturning_eq", "sliding_eq", "middle_third_eq", "bearing_eq"} <= {i["id"] for i in steps if i["kind"] == "check"}
    assert any("in the earthquake, interpretation 239" in f["message"] for f in r["sheet"]["flags"])
    assert r["reinforcement"]["quake"] == {"ah": 0.1, "av": 0.0667}
    assert any("the counterforts and the soil over the heel (IS 1893 (Part 3))" in n for n in r["drawing"]["notes"])
    assert r["charts"][0]["note"].endswith("the static case or the earthquake's, whichever is larger.")
    static = design_retaining_wall(RetainingWallInput(**CF6))
    assert all(b["case"] == 0 for b in static["data"]["stem"]["bands"]) and static["data"]["counterfort"]["m_e"] == 0
    assert static["reinforcement"]["quake"] is None
    json.dumps(r, allow_nan=False)


def test_sweep_of_counterfort_walls_in_the_earthquake():
    grid = itertools.product((3000, 5000), (0.08, 0.16), ("friction", "key"), ("drained", "water_table"))
    n_ok = 0
    for hr, ah, mode, water in grid:
        r = design_retaining_wall(RetainingWallInput(wall="counterfort", retained_height_mm=hr, earthquake="seismic", alpha_h=ah, sliding_resistance=mode,
                                                     water=water, water_table_mm=hr + 1000))
        json.dumps(r, allow_nan=False)
        if r["status"] == "stopped":
            continue
        n_ok += 1
        assert r["status"] == "ok" and _failed(r) == [], (hr, ah, mode, water, _failed(r))
        d = r["data"]
        assert min(c["fs"] for c in d["quake"]["cases"]) >= 1.4 - 1e-9 and d["tt"] == d["tb"]
        for b in d["stem"]["bands"]:
            assert b["case"] != 0 and b["back_area"] >= max(b["as_sup"], b["as_min"]) - 1e-6 and b["tau"] <= b["tc"] + 1e-9
        c = d["counterfort"]
        assert c["m_e"] > 0 and c["count"] * math.pi * c["dia"] ** 2 / 4 >= max(c["as_flex"], c["as_min"]) - 1e-6
        assert all(t["area"] >= t["req"] - 1e-6 and 100 <= t["s"] <= t["s_max"] + 1e-9 for t in [*c["ties"], c["vties"]])
    assert n_ok >= 12


# ------------------------------------------------------------------------------------------------ STR-063: the earthquake with a water table

QW = dict(earthquake="seismic", water="water_table")


def _mo(phi, beta, lam, av):
    """Mononobe and Okabe's C_a written out, (1 + av) and lambda given."""
    p, b, la = math.radians(phi), math.radians(beta), math.radians(lam)
    root = math.sqrt(math.sin(p + b) * math.sin(p - b - la) / (math.cos(b) * math.cos(b + la)))
    return (1 + av) * math.cos(p - la) ** 2 / (math.cos(la) * math.cos(b + la) * (1 + root) ** 2)


def test_earthquake_with_water_validation():
    RetainingWallInput(**QUAKE, backfill_slope_deg=21, alpha_h=0.08)  # drained: 21 + 4.83 < 30
    RetainingWallInput(**QW, water_table_mm=2000, backfill_slope_deg=20, alpha_h=0.08)  # 20 + 9.42 < 30
    with pytest.raises(ValidationError, match="submerged soil's inclination"):
        RetainingWallInput(**QW, water_table_mm=2000, backfill_slope_deg=21, alpha_h=0.08)  # 21 + 9.42 >= 30
    RetainingWallInput(**QW, water_table_mm=2000, layers="two")  # layers of cohesionless soil (STR-064)
    RetainingWallInput(**QW, water_table_mm=2000, layers="two", layer2_cohesion_kn_m2=5)  # and cohesive (STR-067)
    RetainingWallInput(**QW, water_table_mm=2000, wall="counterfort")  # a counterfort wall (STR-066)


def test_earthquake_with_water_to_the_top_by_closed_forms():
    """The backfill submerged throughout, a base entered: lambda', C_a', the thrusts on gamma', the water hydrostatic, the soil's inertia
    on its saturated weight."""
    r = design_retaining_wall(RetainingWallInput(**QW, water_table_mm=0, toe_mm=1000, heel_mm=5000, base_thickness_mm=500))
    d, gsat, gw = r["data"], 20.0, rw.WATER
    gb, ratio, av, ka = gsat - gw, gsat / (gsat - gw), 0.1 * 2 / 3, 1 / 3
    hv, h = 5.25, 4.75
    assert d["quake"]["ratio_wet"] == pytest.approx(ratio)
    for c, g in zip(d["quake"]["cases"], (1, -1), strict=True):
        lam_w = math.degrees(math.atan(ratio * 0.1 / (1 + g * av)))
        cw = _mo(30, 0, lam_w, g * av)
        assert c["lambda_wet"] == pytest.approx(lam_w, abs=1e-6) and c["ca_wet"] == pytest.approx(cw, abs=1e-6)
        assert c["dp_s"] == pytest.approx((cw - ka) * gb * hv ** 2 / 2, abs=1e-5) and c["dp_q"] == pytest.approx((cw - ka) * 10 * hv, abs=1e-5)
        # the horizontal force: the static thrusts on gamma' with the increments, the water's hydrostatic, the inertia
        assert c["ph"] == pytest.approx(cw * (gb * hv ** 2 / 2 + 10 * hv) + gw * hv ** 2 / 2 + c["pe"], abs=1e-4)
    assert d["water"]["pw"] == pytest.approx(gw * hv ** 2 / 2)
    soil = {x["key"]: x for x in d["quake"]["inertia"]}["soil"]
    assert soil["f"] == pytest.approx(0.1 * gsat * 5.0 * h) and soil["y"] == pytest.approx(0.5 + h / 2)
    # the stem's increments on gamma' over its height
    cw = max(_mo(30, 0, math.degrees(math.atan(ratio * 0.1 / (1 + g * av))), g * av) for g in (1, -1))
    assert d["quake"]["stem"][0] == pytest.approx([(cw - ka) * gb * h ** 2 / 2, (cw - ka) * 10 * h], abs=1e-5)


def test_earthquake_with_water_part_way_down():
    r = design_retaining_wall(RetainingWallInput(**QW, water_table_mm=2000, sliding_resistance="key", friction=0.6, alpha_h=0.06))
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and r["engine_version"] == "1.11.0" and d["B"] == 6400 and d["db"] == 500
    hv, zw, g, gb = d["hv"] / 1000, 2.0, 18.0, 20.0 - rw.WATER
    f_dry, f_wet = g * zw ** 2 / 2, g * zw * (hv - zw) + gb * (hv - zw) ** 2 / 2
    for c in d["quake"]["cases"]:
        ca, cw = c["ca"], c["ca_wet"]
        assert cw > ca
        assert c["dp_s"] == pytest.approx(ca * f_dry + cw * f_wet - (f_dry + f_wet) / 3, abs=5e-4)  # C_a, C_a' rounded to 6 places
        assert c["dp_q"] == pytest.approx(10 * (ca * zw + cw * (hv - zw) - hv / 3), abs=5e-4)
    # the soil over the heel: saturated below the water table, its inertia at the weighted centroid
    h, wet = d["h"] / 1000, d["h"] / 1000 - zw
    soil = {x["key"]: x for x in d["quake"]["inertia"]}["soil"]
    w = g * zw + 20 * wet
    assert soil["f"] == pytest.approx(0.06 * w * d["heel"] / 1000)
    assert soil["y"] == pytest.approx(d["db"] / 1000 + (g * zw * (wet + zw / 2) + 20 * wet * wet / 2) / w) and soil["y"] < d["db"] / 1000 + h / 2
    # the key loaded by the largest of K_p and the cases' C_p and C_p'
    assert rw.key_coefficient(RetainingWallInput(**QW, water_table_mm=2000, sliding_resistance="key")) == pytest.approx(
        max(3.0, *(rw.cp_quake(30, 0.1, s * 0.1 * 2 / 3) for s in (1, -1)), *(rw.cp_wet(RetainingWallInput(**QW, water_table_mm=2000), s) for s in (1, -1))))
    steps = [i for sec in r["sheet"]["sections"] for i in sec["items"]]
    assert any(i.get("eq", "").startswith("lambda' = atan(gamma_sat / gamma'") for i in steps)
    assert any("dP_s,h = C_a int_dry" in i.get("eq", "") for i in steps)
    assert any("interpretation 211" in f["message"] for f in r["sheet"]["flags"])


def test_earthquake_with_water_below_the_base_is_the_drained_wall():
    dry = design_retaining_wall(RetainingWallInput(**QUAKE))
    wet = design_retaining_wall(RetainingWallInput(**QW, water_table_mm=9000))
    assert wet["key_results"] == dry["key_results"] and wet["bbs"] == dry["bbs"] and wet["quantities"] == dry["quantities"]
    for a, b in zip(wet["data"]["quake"]["cases"], dry["data"]["quake"]["cases"], strict=True):
        for k in ("ca", "dp_s", "dp_q", "pe", "mo_e", "ph", "fs", "overturning"):
            assert a[k] == pytest.approx(b[k], abs=1e-6)


def test_earthquake_with_water_in_front_and_the_passive_pressure():
    r = design_retaining_wall(RetainingWallInput(**QW, water_table_mm=5000, sliding_resistance="passive", friction=0.6))
    d = r["data"]
    df, db, zf = d["df"] / 1000, d["db"] / 1000, 1.0  # the water 1000 mm below the ground in front, across the base's front face
    g, gb = 18.0, 20.0 - rw.WATER
    f_dry, f_wet = g * (zf ** 2 - (df - db) ** 2) / 2, g * zf * (df - zf) + gb * (df - zf) ** 2 / 2
    assert df - db < zf < df
    for c in d["quake"]["cases"]:
        assert c["cp_wet"] < c["cp"] and c["pp"] == pytest.approx(c["cp"] * f_dry + c["cp_wet"] * f_wet, abs=1e-4)
    assert d["pp"] == pytest.approx(3.0 * (f_dry + f_wet), abs=1e-5)  # the static on K_p throughout


def test_sweep_of_earthquake_walls_with_a_water_table():
    for hw, mode, beta in itertools.product((1500, 3000, 4500), ("passive", "key"), (0, 8)):
        r = design_retaining_wall(RetainingWallInput(**QW, water_table_mm=hw, sliding_resistance=mode, backfill_slope_deg=beta, friction=0.6,
                                                     alpha_h=0.06))
        json.dumps(r, allow_nan=False)
        assert r["status"] == "ok" and _failed(r) == [], (hw, mode, beta, _failed(r))
        d = r["data"]
        assert min(c["fs"] for c in d["quake"]["cases"]) >= 1.4 - 1e-9 and d["fs"] >= 1.4 - 1e-9
        for c in d["quake"]["cases"]:
            assert c["ca_wet"] >= c["ca"] and c["lambda_wet"] > c["lambda"]


# ---------------------------------------------------------------------------------------------------------------- STR-064

def _mohr(phi, c, beta, sv):
    """The active pressure on a vertical plane under a slope from Mohr's circle, found by bisection on the circle's centre: the circle
    through the stress on a plane parallel to the slope, touching the envelope c' + sigma tan phi; the conjugate stress along the chord."""
    b, f = math.radians(beta), math.radians(phi)
    xa, ya = sv * math.cos(b) ** 2, sv * math.cos(b) * math.sin(b)

    def gap(s):  # the distance to the point less the radius of a circle touching the envelope
        return math.hypot(xa - s, ya) - (s * math.sin(f) + c * math.cos(f))
    lo, hi = -c / math.tan(f), xa  # the envelope's apex, and a centre under the point (inside the circle)
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if gap(mid) > 0 else (lo, mid)
    return 2 * lo * math.cos(b) - sv * math.cos(b)


def test_inclined_pressure_reduces_to_bell_and_rankine_and_follows_mohrs_circle():
    for phi, c, beta, sv in itertools.product((24.0, 30.0, 38.0), (0.0, 4.0, 20.0), (0.0, 8.0, 20.0), (0.0, 15.0, 60.0, 180.0)):
        if beta >= phi:
            continue
        p = rw.active_sloping(phi, c, beta, sv)
        assert p == pytest.approx(_mohr(phi, c, beta, sv), abs=1e-7)
        if beta == 0:
            ka = rw.ka_rankine(phi, 0)
            assert p == pytest.approx(ka * sv - 2 * c * math.sqrt(ka), abs=1e-9)  # Bell's
        if c == 0:
            assert p == pytest.approx(rw.ka_rankine(phi, beta) * sv, abs=1e-9)  # Rankine's for a slope
    # nought at the tension crack's stress 2 c' / sqrt(K_a), whatever the slope
    for beta in (0.0, 5.0, 12.0, 25.0):
        ka = rw.ka_rankine(30, 0)
        assert rw.active_sloping(30, 8, beta, 2 * 8 / math.sqrt(ka)) == pytest.approx(0.0, abs=1e-9)


def test_curved_pressure_integrated_in_closed_form():
    ly = rw.Soil(0.0, math.inf, 18.0, 28.0, 6.0, 20.0)
    for beta, s0, g, u, v, y0 in ((10.0, 4.0, 18.0, 0.3, 4.2, 4.5), (20.0, 0.0, 10.19, 1.0, 6.0, 7.0), (5.0, 25.0, 18.0, 0.0, 3.0, 0.0)):
        n = 2000
        hh = (v - u) / n
        ys = [u + i * hh for i in range(n + 1)]
        w = [1 if i in (0, n) else 4 if i % 2 else 2 for i in range(n + 1)]
        over = [rw.active_sloping(28.0, 6.0, beta, s0 + g * y) - 5.0 * y for y in ys]
        f = hh / 3 * sum(a * b for a, b in zip(w, over, strict=True))
        m = hh / 3 * sum(a * b * (y - y0) for a, b, y in zip(w, over, ys, strict=True))
        cf, cm = rw.curved_integrals(ly, beta, s0, g, u, v, y0)
        assert cf == pytest.approx(f, rel=1e-9, abs=1e-9) and cm == pytest.approx(m, rel=1e-9, abs=1e-9)
        # raised in the earthquake by k s, the least pressure by fl (interpretation 241)
        k, fl = 0.085, 6.3
        over_e = [rw.active_sloping(28.0, 6.0, beta, s0 + g * y) + k * (s0 + g * y) - fl * y for y in ys]
        fe = hh / 3 * sum(a * b for a, b in zip(w, over_e, strict=True))
        me = hh / 3 * sum(a * b * (y - y0) for a, b, y in zip(w, over_e, ys, strict=True))
        cf, cm = rw.curved_integrals(ly, beta, s0, g, u, v, y0, k, fl)
        assert cf == pytest.approx(fe, rel=1e-9, abs=1e-9) and cm == pytest.approx(me, rel=1e-9, abs=1e-9)
        for a, b in rw.floor_parts(ly, beta, s0, g, u, v, k, fl):
            for x in (a, b):
                assert x in (u, v) or rw.active_sloping(28.0, 6.0, beta, s0 + g * x) + k * (s0 + g * x) == pytest.approx(fl * x, abs=1e-7)
        # where p > 5 y: each part's ends are crossings or the ends, p above 5 y inside and below it between the parts
        parts = rw.floor_parts(ly, beta, s0, g, u, v)
        for i, (a, b) in enumerate(parts):
            assert rw.active_sloping(28.0, 6.0, beta, s0 + g * (a + b) / 2) > 5.0 * (a + b) / 2
            for x in (a, b):
                assert x in (u, v) or rw.active_sloping(28.0, 6.0, beta, s0 + g * x) == pytest.approx(5.0 * x, abs=1e-7)
            if i:
                gap = (parts[i - 1][1] + a) / 2
                assert rw.active_sloping(28.0, 6.0, beta, s0 + g * gap) < 5.0 * gap


def test_layers_parallel_to_a_slope_by_closed_form():
    inp = RetainingWallInput(layers="two", backfill_slope_deg=10, surcharge_kn_m2=0)
    r = design_retaining_wall(inp)
    assert r["status"] == "ok" and _failed(r) == []
    d = r["data"]
    hv = d["hv"] / 1000
    k1, k2 = rw.ka_rankine(30, 10), rw.ka_rankine(33, 10)
    t = 2.0  # the first layer 2 m thick at every vertical, so on the heel's plane too
    p_s = k1 * 18 * t * t / 2 + k2 * (18 * t * (hv - t) + 19 * (hv - t) ** 2 / 2)
    assert d["p_s"] == pytest.approx(p_s, rel=1e-6)  # H_v reported to the micron
    assert {ld["key"]: ld["w"] for ld in d["loads"]}["pv"] == pytest.approx(p_s * math.sin(math.radians(10)), rel=1e-6)
    assert [ly["ka"] for ly in d["soil"]["layers"]] == [pytest.approx(k1, abs=1e-6), pytest.approx(k2, abs=1e-6)]
    # the soil over the heel: the first layer a band 2 m deep parallel to the surface, the second the rest of the trapezoid
    Lh, h = d["heel"] / 1000, d["h"] / 1000
    rise = hv - d["H"] / 1000
    w = 18 * Lh * t + 19 * Lh * (h + rise / 2 - t)
    assert sum(ld["w"] for ld in d["loads"] if ld["key"] in ("soil", "slope")) == pytest.approx(w, rel=1e-6)
    flags = " ".join(f["message"] for f in r["sheet"]["flags"])
    assert "two layers parallel to the backfill's slope" in flags
    notes = " ".join(r["drawing"]["notes"])
    assert "layers parallel to the backfill" in notes


def test_soil_columns_against_the_polygons():
    # three layers under a slope with a level water table: the weight and its centroid against the polygons by the shoelace formula
    inp = RetainingWallInput(layers="three", layer1_mm=1500, layer2_mm=1500, backfill_slope_deg=15, water="water_table", water_table_mm=2500)
    h, Lh = 4.6, 2.4
    rise = Lh * math.tan(math.radians(15))
    W, xbar, ybar = rw.soil_columns(inp, h, Lh, rise)

    def clip(poly, a, b, c):
        out = []
        for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1], strict=True):
            f1, f2 = a * x1 + b * y1 - c, a * x2 + b * y2 - c
            if f1 <= 0:
                out.append((x1, y1))
            if f1 * f2 < 0:
                out.append((x1 + f1 / (f1 - f2) * (x2 - x1), y1 + f1 / (f1 - f2) * (y2 - y1)))
        return out

    def area(poly):
        a = sx = sy = 0.0
        for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1], strict=True):
            cr = x1 * y2 - x2 * y1
            a, sx, sy = a + cr, sx + (x1 + x2) * cr, sy + (y1 + y2) * cr
        return a / 2, sx / (3 * a) if a else 0.0, sy / (3 * a) if a else 0.0
    tb = math.tan(math.radians(15))
    poly = [(0.0, 0.0), (Lh, 0.0), (Lh, h + rise), (0.0, h)]  # x from the stem's back face, y above the base's top
    yw = h - 2.5
    w = mx = my = 0.0
    for top, bot, g, gsat in ((0.0, 1.5, 18, 20), (1.5, 3.0, 19, 20), (3.0, math.inf, 20, 21)):  # the layers' defaults
        band = clip(poly, -tb, 1.0, h - top)
        if math.isfinite(bot):
            band = clip(band, tb, -1.0, bot - h)
        for gam, part in ((g, clip(band, 0.0, -1.0, -yw)), (gsat, clip(band, 0.0, 1.0, yw))):
            if len(part) >= 3:
                a, cx, cy = area(part)
                w, mx, my = w + gam * a, mx + gam * a * cx, my + gam * a * cy
    assert W == pytest.approx(w, rel=1e-12) and xbar == pytest.approx(mx / w, rel=1e-12) and ybar == pytest.approx(my / w, rel=1e-12)


def test_cohesive_soil_under_a_slope():
    r = design_retaining_wall(RetainingWallInput(cohesion_kn_m2=5, backfill_slope_deg=10))
    assert r["status"] == "ok" and _failed(r) == []
    sd = r["data"]["soil"]
    level = design_retaining_wall(RetainingWallInput(cohesion_kn_m2=5))["data"]["soil"]
    assert sd["crack"] == level["crack"] == 406.695 and sd["crack_q0"] == level["crack_q0"]  # the same depth whatever the slope
    hv = r["data"]["hv"] / 1000
    for y, v in sd["pressure"]:  # the pressure points on the heel's plane: the inclined pressure, not less than 5 y
        z = y / 1000
        assert v == pytest.approx(max(rw.active_sloping(30, 5, 10, 18 * z), 5 * z), abs=1e-5)  # y reported to the micron
    assert len(sd["pressure"]) > 4 and sd["pressure"][-1][0] == pytest.approx(hv * 1000)
    eqs = " ".join(i.get("eq", "") for sec in r["sheet"]["sections"] for i in sec["items"])
    assert "4 c'^2 cos^2 phi" in eqs and "Mazindrani and Ganjali" in " ".join(f["message"] for f in r["sheet"]["flags"])


def test_earthquake_with_layers_by_hand():
    inp = RetainingWallInput(layers="two", earthquake="seismic", surcharge_kn_m2=0)
    r = design_retaining_wall(inp)
    assert r["status"] == "ok" and _failed(r) == []
    d = r["data"]
    hv, t = d["hv"] / 1000, 2.0
    for c in d["quake"]["cases"]:
        av = c["sign"] * 0.1 * 2 / 3
        lam = math.degrees(math.atan(0.1 / (1 + av)))
        c1, c2 = _mo(30, 0, lam, av), _mo(33, 0, lam, av)
        assert c["ca_layers"] == [[pytest.approx(c1, abs=1e-6), None], [pytest.approx(c2, abs=1e-6), None]] and c["ca"] == pytest.approx(c1, abs=1e-6)
        f1, f2 = 18 * t * t / 2, 18 * t * (hv - t) + 19 * (hv - t) ** 2 / 2
        k1, k2 = rw.ka_rankine(30, 0), rw.ka_rankine(33, 0)
        assert c["dp_s"] == pytest.approx((c1 - k1) * f1 + (c2 - k2) * f2, abs=5e-4)
    dk = max(max(_mo(phi, 0, math.degrees(math.atan(0.1 / (1 + g * 0.1 * 2 / 3))), g * 0.1 * 2 / 3) for g in (1, -1)) - rw.ka_rankine(phi, 0)
             for phi in (30, 33))
    assert d["quake"]["dk"] == pytest.approx(dk, abs=1e-6)
    eqs = " ".join(i.get("title", "") for sec in r["sheet"]["sections"] for i in sec["items"])
    assert "Layer 2: coefficient of active pressure in the earthquake" in eqs


def test_earthquake_with_layers_validation():
    RetainingWallInput(layers="two", earthquake="seismic", layer2_phi_deg=24, backfill_slope_deg=15)  # 15 + 6.1 < 24
    with pytest.raises(ValidationError, match="in layer 2"):
        RetainingWallInput(layers="two", earthquake="seismic", layer2_phi_deg=21, backfill_slope_deg=15)  # 15 + 6.1 >= 21
    with pytest.raises(ValidationError, match="submerged soil's inclination in the earthquake together reach the soil's angle of friction in layer 2"):
        RetainingWallInput(layers="two", earthquake="seismic", water="water_table", water_table_mm=2500, layer2_phi_deg=24, backfill_slope_deg=13)
    # a layer wholly above the water table keeps the dry inclination
    RetainingWallInput(layers="two", earthquake="seismic", water="water_table", water_table_mm=2500, phi_deg=24, layer1_mm=2000,
                       backfill_slope_deg=12, layer2_phi_deg=36)


def test_sweep_of_sloping_layered_and_cohesive_walls():
    for beta, layers, c, hw, quake in itertools.product((0, 8, 15), ("one", "two", "three"), (0, 5), (None, 2500), (False, True)):
        if (layers == "one" and c == 0) or (quake and c):
            continue
        kw = dict(backfill_slope_deg=beta, layers=layers, cohesion_kn_m2=c, layer2_cohesion_kn_m2=c if layers == "three" else 0)
        if hw is not None:
            kw |= dict(water="water_table", water_table_mm=hw)
        if quake:
            kw |= dict(earthquake="seismic", alpha_h=0.06)
        r = design_retaining_wall(RetainingWallInput(**kw))
        assert r["status"] == "ok" and _failed(r) == [], (kw, _failed(r))
        json.dumps(r, allow_nan=False)
        d = r["data"]
        assert d["fs"] >= 1.4 - 1e-9 and all(x["fs"] >= 1.4 - 1e-9 for x in (d["quake"]["cases"] if quake else []))
        if quake:
            assert all(len(x["ca_layers"]) == len(d["soil"]["layers"]) for x in d["quake"]["cases"])


def test_counterfort_wall_with_layers_under_a_slope():
    r = design_retaining_wall(RetainingWallInput(**CF6, layers="two", backfill_slope_deg=10))
    assert r["status"] == "ok" and _failed(r) == [] and r["key_results"][0]["value"] == "5200 x 550"
    flat = design_retaining_wall(RetainingWallInput(**CF6, layers="two"))
    assert flat["status"] == "ok" and r["data"]["p_s"] > flat["data"]["p_s"]


# ------------------------------------------------------------------------------------------------- a cohesive soil in the earthquake

def _bell_thrust(k: float, q: float, c: float, ka: float, fl: float, h: float, gamma: float = 18.0) -> float:
    """The integral over 0 to h of max(k (gamma y + q) - 2 c sqrt(K_a), fl y), a single crossing with the least pressure."""
    rc = 2 * c * math.sqrt(ka)
    y1 = min(max((rc - k * q) / (k * gamma - fl), 0.0), h)  # below it the line exceeds the least pressure
    return fl * y1 ** 2 / 2 + k * (gamma * (h * h - y1 * y1) / 2 + q * (h - y1)) - rc * (h - y1)


def test_cohesive_soil_in_the_earthquake_by_closed_form():
    """A level cohesive backfill, drained, a base entered (interpretation 241): the earthquake's pressure C_a (gamma y + q) - 2 c'
    sqrt(K_a), not less than 5 y C_a / K_a; the increments the thrusts less the static; the crack where C_a (gamma z + q) = 2 c' sqrt(K_a)."""
    c, q = 5.0, 10.0
    inp = RetainingWallInput(cohesion_kn_m2=c, earthquake="seismic", toe_mm=700, heel_mm=4500, base_thickness_mm=600)
    r = design_retaining_wall(inp)
    assert r["status"] == "ok" and r["engine_version"] == "1.11.0"
    d = r["data"]
    ka, h = 1 / 3, d["hv"] / 1000
    static_s, static_q = _bell_thrust(ka, 0, c, ka, 5, h), _bell_thrust(ka, q, c, ka, 5, h) - _bell_thrust(ka, 0, c, ka, 5, h)
    assert d["p_s"] == pytest.approx(static_s, rel=1e-6) and d["p_q"] == pytest.approx(static_q, rel=1e-6)
    for case in d["quake"]["cases"]:
        ca = case["ca"]
        e_s = _bell_thrust(ca, 0, c, ka, 5 * ca / ka, h)
        e_q = _bell_thrust(ca, q, c, ka, 5 * ca / ka, h) - e_s
        assert case["dp_s"] == pytest.approx(e_s - static_s, rel=1e-5) and case["dp_q"] == pytest.approx(e_q - static_q, rel=1e-5)
        rc = 2 * c * math.sqrt(ka)
        assert case["crack"] == [pytest.approx((rc / ca - q) / 18 * 1000, abs=2e-3), pytest.approx(rc / ca / 18 * 1000, abs=2e-3)]
        assert case["crack"][0] < d["soil"]["crack"]  # the earthquake's pressure higher: a shallower crack
    titles = " ".join(i.get("title", "") for sec in r["sheet"]["sections"] for i in sec["items"])
    assert "Active pressure with cohesion in the earthquake" in titles and "(interpretation 241)" in titles
    assert "Depth of the tension crack in the earthquake" in titles
    assert any("(interpretation 241)" in f["message"] for f in r["sheet"]["flags"])


def test_cohesive_soil_in_the_earthquake_at_its_least_pressure():
    """Strongly cohesive: the least pressure governs to the heel's foot, so the increment is 5 C_a / K_a - 5 times H^2/2 in each case
    and the surcharge adds nothing (interpretation 241)."""
    r = design_retaining_wall(RetainingWallInput(cohesion_kn_m2=40, earthquake="seismic", toe_mm=700, heel_mm=4500, base_thickness_mm=600))
    d = r["data"]
    h, ka = d["hv"] / 1000, 1 / 3
    assert d["p_s"] == pytest.approx(5 * h * h / 2, rel=1e-5) and d["p_q"] == pytest.approx(0.0, abs=1e-9)  # H_v rounded to the micron
    for case in d["quake"]["cases"]:
        assert case["dp_s"] == pytest.approx(5 * (case["ca"] / ka - 1) * h * h / 2, rel=1e-5) and case["dp_q"] == pytest.approx(0.0, abs=1e-9)


def test_slight_cohesion_in_the_earthquake_meets_the_cohesionless():
    """The cohesive route with c' nearly nought gives the cohesionless soil's increments: continuous at c' = 0 where the least pressure
    does not govern (below a water table K_a gamma' < 5 and it does, in the static case as much)."""
    base = dict(earthquake="seismic", toe_mm=700, heel_mm=4500, base_thickness_mm=600)
    for extra in ({}, {"backfill_slope_deg": 10}, {"surcharge_kn_m2": 25, "alpha_v": 0.0}):
        dry = design_retaining_wall(RetainingWallInput(**base, **extra))["data"]["quake"]["cases"]
        wet = design_retaining_wall(RetainingWallInput(**base, **extra, cohesion_kn_m2=1e-4))["data"]["quake"]["cases"]
        for a, b in zip(dry, wet, strict=True):
            assert b["dp_s"] == pytest.approx(a["dp_s"], rel=1e-4, abs=1e-3) and b["dp_q"] == pytest.approx(a["dp_q"], rel=1e-4, abs=1e-3)
            assert b["fs"] == pytest.approx(a["fs"], rel=1e-4)


def test_cohesive_soil_in_the_earthquake_sweep():
    """Cohesive soils, one or in layers, level or under a slope, drained or wet, cantilever or counterfort: each designs or stops with a
    reason; the increments not negative; more cohesion never a wider base."""
    widths: dict[tuple, dict[float, float]] = {}
    for c in (3.0, 8.0, 15.0):
        for extra in ({}, {"backfill_slope_deg": 12}, {"water": "water_table", "water_table_mm": 3000, "alpha_h": 0.06, "friction": 0.6},
                      {"layers": "two", "layer2_cohesion_kn_m2": 4.0}, {"wall": "counterfort", "retained_height_mm": 6000}):
            r = design_retaining_wall(RetainingWallInput(earthquake="seismic", cohesion_kn_m2=c, **extra))
            if r["status"] == "stopped":
                assert r["stop_message"]
                continue
            assert r["status"] == "ok" and _failed(r) == []
            assert all(x["dp_s"] >= 0 and x["dp_q"] >= 0 for x in r["data"]["quake"]["cases"])
            widths.setdefault(tuple(sorted(extra.items())), {})[c] = r["data"]["B"]
    assert len(widths) == 5 and sum(len(v) for v in widths.values()) >= 13
    for v in widths.values():
        bs = [v[c] for c in sorted(v)]
        assert bs == sorted(bs, reverse=True)
