"""Cantilever retaining wall engine (STR-023): Rankine's pressure, stability, the pressure under the base, the stem and its
curtailment, the heel and the toe, development, the search for the sizes, entered sizes, stops and the outputs; the passive
pressure in front and the shear key (STR-053); a water table behind the wall (STR-054)."""

import itertools
import json
import math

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
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == 27 and r["engine_version"] == "1.2.0"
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
    assert r["engine_version"] == "1.2.0" and r["reinforcement"]["water"] == 4500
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
