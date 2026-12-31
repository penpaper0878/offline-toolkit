"""RCC circular water tank to IS 3370 (STR-073): the worked example, the cases and their pressures, the bands, a sliding wall as rings
alone, a long fixed wall against the classical solution, a hinged foot and a tied roof, the dome and its ring beam, the groundwater,
refusals, failing sections, the outputs, the hint for taking the plan from a service reservoir, the detailing's helpers, and a sweep."""

import json
import math

import pytest
from pydantic import ValidationError

from app.engineering import is456, shells
from app.modules.structural.domain import circular_tank as ct
from app.modules.structural.domain import circular_tank_detailing as det
from app.modules.structural.domain import tank_sections as ts
from app.modules.structural.domain.circular_tank import CircularTankInput, design_circular_tank

SMALL = dict(diameter_m=8.0, wall_mm=250, floor_mm=300, roof="none", floor_level_m=100.0, fsl_m=103.5, top_level_m=104.0, ground_m=100.5,
             plan_source="")
LEVER = math.sqrt(12.0 * (1.0 - 0.2 ** 2))  # sqrt(12 (1 - nu^2))


def _failed(r):
    return [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check" and not i["ok"]]


def _ids(r):
    return [i["id"] for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"]


def _check(r, key):
    return next(i for s in r["sheet"]["sections"] for i in s["items"] if i.get("id") == key)


def _flags(r, level=None):
    return [f["message"] for f in r["sheet"]["flags"] if level is None or f["level"] == level]


def test_worked_example():
    r = design_circular_tank(CircularTankInput())
    d = r["data"]
    assert r["status"] == "ok" and _failed(r) == [] and r["checks_total"] == len(_ids(r)) == 78
    g = d["geometry"]
    assert (g["D"], g["t"], g["tf"], g["proj"], g["hg"]) == (30.2, 0.4, 0.4, 0.3, None)
    assert (g["H"], g["hw"], g["he"]) == (pytest.approx(5.1), pytest.approx(4.8), pytest.approx(0.8))
    assert (g["r_in"], g["r_mid"], g["r_out"], g["r_floor"]) == (15.1, 15.3, 15.5, 15.8)
    assert d["cases"] == ["Full, no earth outside", "Empty, the earth outside"] and d["top"] == "free" and d["small"] is False
    assert d["m"] == pytest.approx(2e5 / (5000 * math.sqrt(30) / 2)) and d["k0"] == pytest.approx(0.5)
    assert d["beta"] == pytest.approx((3 * (1 - 0.04)) ** 0.25 / math.sqrt(15.3 * 0.4), rel=1e-8)
    assert d["bands"] == [[0.0, 1.7], [1.7, 3.4], [3.4, 5.1]] and len(d["heights"]) == ct.GRID + 1
    w = d["wall"]
    assert {k: (h["dia"], h["spacing"]) for k, h in w["hoops"].items()} == {f"{k}_{f}": (12, 160) for k in (1, 2, 3) for f in ("inner", "outer")}
    assert {f: (v["main"]["dia"], v["main"]["spacing"], v["extra"]) for f, v in w["vertical"].items()} == {
        "inner": (12, 160, None), "outer": (12, 160, None)}
    assert w["least"] == pytest.approx(0.0035 * 200 * 1000)
    fl = d["floor"]
    assert (fl["top"], fl["bottom"], fl["zones"], fl["least"]) == ({"dia": 12, "spacing": 160}, {"dia": 10, "spacing": 220}, [200, 100], [700, 350])
    # the full tank's wall pushes the floor outward at its foot, the inner face in tension there: the floor's tension is that thrust
    full = d["forces"][0]
    assert full["moment"][0] < 0 and full["foot_shear"] > 0 and d["shear"]["inner"] == {"v": full["foot_shear"], "case": 0}
    assert fl["tension"] == pytest.approx(full["foot_shear"]) and fl["edge"]["top"]["extra"] is None
    assert (d["dome"]["dia"], d["dome"]["spacing"]) == (10, 310) and (d["ring"]["count"], d["ring"]["dia"]) == (38, 12)
    assert d["volume"] == pytest.approx(math.pi * 15.1 ** 2 * 4.8, abs=1e-3) and d["flotation"] is None and d["tie"] == 0.0
    assert 0 < d["widest"] <= 0.2 and d["q_net"] < 150
    labels = [k["label"] for k in r["key_results"]]  # the six short ones first: they head the workspace
    assert labels[:6] == ["Diameter inside", "Liquid held", "Wall / floor", "Widest crack", "Net pressure on the ground", "Steel"]
    kr = {k["label"]: k["value"] for k in r["key_results"]}
    assert kr["Diameter inside"] == 30.2 and kr["Wall / floor"] == "400 / 400" and kr["Widest crack"] == round(d["widest"], 3)
    assert kr["Hoop bars, band 1, 0.00 to 1.70 m, each face"] == "T12 @ 160" and kr["Vertical bars (inner / outer)"] == "T12 @ 160 / T12 @ 160"
    assert kr["Floor mesh (top / bottom)"] == "T12 @ 160 / T10 @ 220" and kr["Dome, both ways"] == "T10 @ 310" and kr["Ring beam"] == "38 T12"
    assert _flags(r, "warning") == []
    assert any(f.startswith("The dome bends near its foot where the ring beam holds it") for f in _flags(r, "info"))


def test_the_cases_and_their_pressures():
    inp = CircularTankInput()
    g = ct.geometry(inp)
    assert [c.name for c in ct.cases_of(inp, g)] == ["Full, no earth outside", "Empty, the earth outside"]
    assert ct.water_pressure(9.81, 4.8) == ((0.0, 9.81 * 4.8), (4.8, 0.0))
    p, k0 = ct.earth_pressure(inp, g)
    assert k0 == pytest.approx(0.5) and p == ((0.0, pytest.approx(-0.5 * 18 * 0.8)), (pytest.approx(0.8), 0.0))
    # the groundwater: the effective weight below it, the water's own pressure beside, and the surcharge to the ground
    wet = CircularTankInput(groundwater_m=605.6, surcharge_kn_m2=10.0)
    gw = ct.geometry(wet)
    p, _ = ct.earth_pressure(wet, gw)
    he, hg = 0.8, 0.4
    assert gw.hg == pytest.approx(hg) and gw.uplift == pytest.approx(0.8)
    assert p[0] == (0.0, pytest.approx(-(0.5 * (18 * (he - hg) + (20 - 9.81) * hg + 10) + 9.81 * hg)))
    assert p[1] == (pytest.approx(hg), pytest.approx(-0.5 * (18 * (he - hg) + 10))) and p[2] == (pytest.approx(he), pytest.approx(-5.0))
    assert [c.name for c in ct.cases_of(wet, gw)][-1] == "Empty, the earth outside with the groundwater"
    # the groundwater under the floor's top lifts the floor but adds no case of its own
    low = CircularTankInput(groundwater_m=605.0)
    assert ct.geometry(low).hg == pytest.approx(-0.2) and ct.cases_of(low, ct.geometry(low))[-1].name == "Empty, the earth outside"
    # no earth against the wall: the full case alone
    bare = CircularTankInput(ground_m=605.2)
    assert [c.name for c in ct.cases_of(bare, ct.geometry(bare))] == ["Full, no earth outside"]
    r = design_circular_tank(bare)
    assert len(r["data"]["forces"]) == 1 and r["data"]["shear"].keys() == {"inner"}


def test_the_bands_and_the_heights():
    for n in range(1, 7):
        g = ct.geometry(CircularTankInput(hoop_bands=n))
        bands = ct.bands_of(g, n)
        assert len(bands) == n and bands[0][0] == 0 and bands[-1][1] == pytest.approx(g.H)
        assert all(b[1] - b[0] == pytest.approx(g.H / n) for b in bands)
        assert ct.GRID % n == 0  # every band's ends are heights the wall is read at
    r = design_circular_tank(CircularTankInput(hoop_bands=6, diameter_m=12.0, plan_source=""))
    assert len(r["data"]["wall"]["hoops"]) == 12 and len([k for k in r["key_results"] if k["label"].startswith("Hoop bars")]) == 6
    assert {f"hoop{k}_{f}_crack" for k in range(1, 7) for f in ("inner", "outer")} <= set(_ids(r))


def test_a_wall_free_to_slide_carries_the_liquid_as_rings():
    r = design_circular_tank(CircularTankInput(**dict(SMALL, base="free", fsl_m=104.0)))
    d = r["data"]
    full = d["forces"][0]
    radius = d["geometry"]["r_mid"]
    # the liquid to the top: a linear pressure, which the rings carry alone, p R, without bending
    assert all(n == pytest.approx(9.81 * (4.0 - y) * radius, abs=1e-4) for n, y in zip(full["hoop"], d["heights"], strict=True))
    assert max(abs(m) for m in full["moment"]) < 1e-9 and abs(full["foot_shear"]) < 1e-9
    assert d["shear"] == {} and d["floor"]["edge"] == {} and d["floor"]["tension"] == 0.0
    assert not any(k.startswith(("floor_edge", "floor_tension")) or k.endswith("_shear") for k in _ids(r))
    assert any(f.startswith("The wall is free to slide on the floor") for f in _flags(r, "info"))


def test_a_long_wall_fixed_at_the_floor_as_the_classical_solution():
    # 20 m across, 200 mm thick and 10 m high, full to the top: beta H = 9, so the foot does not feel the top. The long cylinder
    # under a liquid d deep: M_0 = -gamma R d t (1 - 1 / (beta d)) / sqrt(12 (1 - nu^2)), Q_0 = gamma R t (2 beta d - 1) /
    # sqrt(12 (1 - nu^2)), and N = gamma R [d - x - e^(-beta x) (d cos beta x + (d - 1 / beta) sin beta x)]
    r = design_circular_tank(CircularTankInput(diameter_m=20.0, wall_mm=200, floor_level_m=100.0, fsl_m=110.0, top_level_m=110.0,
                                               ground_m=100.0, roof="none", plan_source=""))
    d = r["data"]
    radius, t, depth, beta = 10.1, 0.2, 10.0, d["beta"]
    assert beta * depth > 9.0
    full = d["forces"][0]
    assert full["moment"][0] == pytest.approx(-9.81 * radius * depth * t * (1 - 1 / (beta * depth)) / LEVER, rel=1e-4)
    assert full["foot_shear"] == pytest.approx(9.81 * radius * t * (2 * beta * depth - 1) / LEVER, rel=1e-4)
    for x, n in zip(d["heights"], full["hoop"], strict=True):
        ring = depth - x - math.exp(-beta * x) * (depth * math.cos(beta * x) + (depth - 1 / beta) * math.sin(beta * x))
        assert n == pytest.approx(9.81 * radius * ring, abs=1e-3 * 9.81 * radius * depth)


def test_a_hinged_foot_and_a_tied_roof():
    hinged = design_circular_tank(CircularTankInput(**dict(SMALL, base="hinged")))
    d = hinged["data"]
    assert hinged["status"] == "ok" and all(abs(f["moment"][0]) < 1e-9 for f in d["forces"])
    v = max(abs(f["foot_shear"]) for f in d["forces"])
    assert any(f.startswith(f"The wall is hinged on the floor: the joint must carry a radial shear of {1.5 * v:.1f} kN/m")
               for f in _flags(hinged, "info"))
    tied = design_circular_tank(CircularTankInput(roof="tied"))
    d = tied["data"]
    assert d["top"] == "hinged" and all(abs(f["moment"][-1]) < 1e-9 for f in d["forces"])
    assert d["tie"] == pytest.approx(max(f["top_force"] for f in d["forces"])) and d["tie"] > 0
    assert any(f.startswith("The roof slab holds the wall's top") and f"{1.5 * d['tie']:.1f} kN/m" in f for f in _flags(tied, "info"))
    assert d["dome"] is None and d["ring"] is None and [v["id"] for v in tied["drawing"]["views"]] == ["plan", "section_aa", "wall_foot"]
    assert d["weights"]["roof"] == pytest.approx(math.pi * 15.5 ** 2 * (0.2 * 25 + 1.0), abs=1e-3)
    resting = design_circular_tank(CircularTankInput(roof="resting"))
    assert resting["data"]["top"] == "free" and resting["data"]["tie"] == 0.0
    assert resting["data"]["weights"]["roof"] == pytest.approx(d["weights"]["roof"])
    assert design_circular_tank(CircularTankInput(**SMALL))["data"]["weights"]["roof"] == 0.0


def test_the_dome_and_its_ring_beam():
    r = design_circular_tank(CircularTankInput())
    dm, rg = r["data"]["dome"], r["data"]["ring"]
    span, rise = 30.6, 30.6 / 8
    a = ((span / 2) ** 2 + rise ** 2) / (2 * rise)
    phi = math.asin(span / 2 / a)
    gk, q = 0.125 * 25 + 1.0, 0.75
    assert (dm["span"], dm["rise"]) == (pytest.approx(span), pytest.approx(rise))
    assert dm["radius"] == pytest.approx(a) and dm["angle"] == pytest.approx(phi) and dm["g"] == pytest.approx(gk)
    n_phi = -gk * a / (1 + math.cos(phi)) - q * a / 2
    assert dm["n_phi"] == pytest.approx(n_phi, rel=1e-6)
    assert dm["n_theta_crown"] == pytest.approx(gk * a * (0.5 - 1) - q * a / 2, rel=1e-6)
    assert dm["n_theta_foot"] == pytest.approx(gk * a * (1 / (1 + math.cos(phi)) - math.cos(phi)) - q * a / 2 * math.cos(2 * phi), rel=1e-6)
    assert dm["thrust"] == pytest.approx(-n_phi * math.cos(phi), rel=1e-6) and dm["load"] == pytest.approx(-n_phi * math.sin(phi), rel=1e-6)
    assert dm["thrust"] == pytest.approx(shells.dome_thrust(shells.Dome(span, rise), gk, q)[0], abs=1e-6)
    # IS 875 (Part 2) for a curved roof: 0.75 - 0.52 (h / l)^2, not less than 0.4
    assert _check(r, "dome_imposed")["rhs"] == pytest.approx(max(0.75 - 0.52 / 64, 0.4))
    assert dm["p_cr"] == pytest.approx(0.25 * 2 * 2500 * math.sqrt(30) * 1000 * (0.125 / a) ** 2 / math.sqrt(3 * 0.96), rel=1e-6)
    assert rg["tension"] == pytest.approx(dm["thrust"] * 15.3, rel=1e-6) and rg["count"] % 2 == 0 and rg["close"] >= rg["s_min"]
    assert rg["req"] == pytest.approx(1.5 * rg["tension"] * 1e3 / (0.87 * 500), rel=1e-6) and rg["req"] <= rg["area"]
    assert rg["fs"] == pytest.approx(rg["tension"] * 1e3 / rg["area"], rel=1e-5) and rg["link"] == {"dia": 10, "spacing": 300}
    # a wide, flat, thin dome buckles; a small ring beam cannot hold its thrust
    flat = design_circular_tank(CircularTankInput(diameter_m=60, dome_rise=0.1, dome_mm=100, roof_imposed_kn_m2=1.5))
    assert "dome_buckling" in _failed(flat) and "The dome does not pass: thicken it, or give it more rise." in _flags(flat, "warning")
    small = design_circular_tank(CircularTankInput(diameter_m=60, ring_width_mm=400, ring_depth_mm=200))
    assert {"ring_collapse", "ring_crack"} <= set(_failed(small))
    assert "The ring beam does not pass even with the most bars that fit: enlarge its section." in _flags(small, "warning")


def test_groundwater_uplift_and_flotation():
    r = design_circular_tank(CircularTankInput(roof="resting", ground_m=610.3, groundwater_m=609.0, surcharge_kn_m2=10.0))
    d = r["data"]
    assert r["status"] == "not_ok" and _failed(r) == ["floor_uplift", "flotation"]
    assert d["geometry"]["uplift"] == pytest.approx(609.0 - 604.8) and d["geometry"]["hg"] == pytest.approx(3.8)
    up = _check(r, "floor_uplift")
    assert up["lhs"] == pytest.approx(25 * 0.4 / (9.81 * 4.2), abs=1e-6) and up["rhs"] == 1.2
    w = d["weights"]
    assert w["earth"] == pytest.approx(math.pi * (15.8 ** 2 - 15.5 ** 2) * (18 * (5.1 - 3.8) + 20 * 3.8), abs=1e-3)
    assert d["flotation"] == pytest.approx((w["wall"] + w["floor"] + w["roof"] + w["earth"]) / (9.81 * 4.2 * w["area"]), rel=1e-5)
    assert d["flotation"] < 1.2
    assert d["cases"][-1] == "Empty, the earth outside with the groundwater"
    warnings = _flags(r, "warning")
    assert len(warnings) == 2 and warnings[0].startswith("The groundwater's uplift on the floor exceeds its own weight")
    assert warnings[1].startswith("The empty tank would float")
    assert {k["label"] for k in r["key_results"]} >= {"Against flotation", "Net pressure on the ground"}
    # the net pressure: the full tank's weight on the floor's area less the earth dug out to its underside
    assert d["q_net"] == pytest.approx(sum(w[k] for k in ("wall", "floor", "roof", "roof_imposed", "water", "earth")) / w["area"]
                                       - 18 * (610.3 - 604.8), rel=1e-5)


def test_refusals():
    for kw, msg in ((dict(fsl_m=610.5), "The full supply level must lie above the floor"),
                    (dict(fsl_m=605.2), "The full supply level must lie above the floor"),
                    (dict(top_level_m=616.0, fsl_m=615.0), "The wall must be 1 m to 10 m high"),
                    (dict(top_level_m=606.0, fsl_m=605.9), "The wall must be 1 m to 10 m high"),
                    (dict(diameter_m=3.0, wall_mm=400), "The wall is too thick for its diameter"),
                    (dict(ground_m=604.0), "The tank rests on the ground"),
                    (dict(ground_m=611.0), "The ground cannot be above the top of the wall"),
                    (dict(groundwater_m=606.5), "The groundwater cannot be above the ground outside"),
                    (dict(groundwater_m=605.5, soil_sat_kn_m3=17.0), "The saturated unit weight of the soil cannot be less"),
                    (dict(ring_width_mm=300), "The ring beam must be at least as wide as the wall"),
                    (dict(hoop_bands=7), "less than or equal to 6"), (dict(wall_mm=100), "greater than or equal to 150"),
                    (dict(dome_rise=0.3), "less than or equal to 0.2")):
        with pytest.raises(ValidationError, match=msg):
            CircularTankInput(**kw)
    # a ring beam narrower than the wall matters only under a dome
    assert CircularTankInput(roof="tied", ring_width_mm=300).roof == "tied"


def test_failing_sections_warn():
    thin = design_circular_tank(CircularTankInput(wall_mm=150))
    assert thin["status"] == "not_ok" and set(_failed(thin)) >= {"foot_inner_mlim"}
    assert any(f.startswith("The vertical bars on the inner face do not pass even with the largest extra bars at the foot")
               for f in _flags(thin, "warning"))
    heavy = design_circular_tank(CircularTankInput(sbc_kn_m2=40))
    assert _failed(heavy) == ["bearing"] and _flags(heavy, "warning") == [
        "The ground is overloaded: widen the floor's projection, or found the tank deeper or on piles."]


def test_outputs():
    r = design_circular_tank(CircularTankInput())
    json.dumps(r, allow_nan=False)
    assert r["element_type"] == "circular_tank" and r["engine_version"] == ct.ENGINE_VERSION
    for s in r["sheet"]["sections"]:
        for i in s["items"]:
            assert i["ref"], i
    assert [s["title"].split(".")[0] for s in r["sheet"]["sections"]] == [str(k) for k in range(1, 10)]
    items = r["bbs"]["items"]
    assert [i["mark"] for i in items] == list("abcdefghijklm")
    assert r["bbs"]["total_weight_kg"] == pytest.approx(sum(i["weight_kg"] for i in items), abs=0.05) and r["bbs"]["stirrup_count"] == items[-1]["count"]
    q = r["quantities"]
    assert q["steel_kg"] == pytest.approx(r["bbs"]["total_weight_kg"], abs=0.05) and q["length_m"] == 31.0  # the diameter outside
    assert q["wall_concrete_m3"] == pytest.approx(math.pi * (15.5 ** 2 - 15.1 ** 2) * 5.1, abs=1e-3)
    assert q["floor_concrete_m3"] == pytest.approx(math.pi * 15.8 ** 2 * 0.4, abs=1e-3)
    assert q["ring_concrete_m3"] == pytest.approx(2 * math.pi * 15.3 * 0.6 * 0.5, abs=1e-3)
    parts = ("wall", "floor", "dome", "ring")
    assert q["concrete_m3"] == pytest.approx(sum(q[f"{k}_concrete_m3"] for k in parts), abs=2e-3)
    assert q["excavation_m3"] > q["pcc_m3"] > 0 and q["backfill_m3"] > 0 and len(q["basis"]) >= 2
    assert [v["id"] for v in r["drawing"]["views"]] == ["plan", "section_aa", "wall_foot", "ring_beam"]
    layers = {it["layer"] for v in r["drawing"]["views"] for it in v["items"] if "layer" in it}
    assert {"concrete", "rebar", "dimension", "text"} <= layers
    assert [c["id"] for c in r["charts"]] == ["hoop", "vertical"]
    hoop, vertical = r["charts"]
    assert [s["name"] for s in hoop["series"]] == ["Full, no earth outside", "Empty, the earth outside", "Full, the ring alone (a sliding foot)"]
    assert hoop["note"].startswith("The wall fixed at the floor, its top free.")
    assert vertical["note"].endswith(f"Greatest at the foot, {r['data']['forces'][0]['moment'][0]:.1f} kN m/m with the tank full.")
    reinf = r["reinforcement"]
    assert reinf["r_out"] == pytest.approx(15500) and reinf["bands"][0]["inner"]["ld"] == pytest.approx(is456.development_length(12, 30, 500), abs=0.05)
    # an open tank: no roof, its sheet one section shorter
    open_ = design_circular_tank(CircularTankInput(**SMALL))
    assert [s["title"].split(".")[0] for s in open_["sheet"]["sections"]] == [str(k) for k in range(1, 9)]
    assert [i["mark"] for i in open_["bbs"]["items"]] == list("abcdefghij") and open_["bbs"]["stirrup_count"] == 0
    assert "dome_concrete_m3" not in open_["quantities"] and open_["quantities"]["length_m"] == 8.5


def test_the_hint_for_taking_the_plan_from_a_service_reservoir():
    hint = CircularTankInput.model_json_schema()["properties"]["plan_source"]["import_from"]
    assert hint["element_type"] == "service_reservoir" and hint["only"] == {"shape": ["circular"], "kind": ["gsr", "sump"]}
    # the compartments are tanks alike, the members of one design
    assert hint["fields"] == {"members": "compartments", "diameter_m": "diameter", "floor_level_m": "floor", "fsl_m": "fsl",
                              "top_level_m": "top", "ground_m": "ground"}
    assert hint["only_why"].startswith("it is rectangular or elevated")


def test_detailing_helpers():
    assert det.lap_nominal(12, 30, 500) == pytest.approx(max(is456.development_length(12, 30, 500), 360))
    length, pieces = det.ring(15000, 1200)
    assert pieces == math.ceil(2 * math.pi * 15000 / (12000 - 1200)) == 9 and length == pytest.approx(2 * math.pi * 15000 + 9 * 1200)
    assert det.ring(1000, 500) == (pytest.approx(2 * math.pi * 1000 + 500), 1)
    assert det.round_count(15000, 160) == math.ceil(2 * math.pi * 15000 / 160) and det.round_count(50, 300) == 4
    assert det.rings_in(0, 1700, 160) == 11 and det.rings_in(0, 1600, 160) == 10 and det.rings_in(0, 50, 160) == 1
    assert det.ring_heights(0, 1600, 160) == pytest.approx([80 + 160 * i for i in range(10)])
    cut = det.chords(1000, 50, 10, 300)
    assert len(cut) == 7 and cut[3] == pytest.approx(1900) and cut[0] == pytest.approx(cut[-1])
    assert cut[0] == pytest.approx(2 * math.sqrt(950 ** 2 - 900 ** 2))
    arcs = det.arcs(15300, 32512.5, 310)
    assert len(arcs) == int(2 * 15300 / 310) and arcs[len(arcs) // 2] > 2 * 15300 * 0.99


@pytest.mark.parametrize("roof, base, crack, bands", [("dome", "fixed", "normal", 3), ("none", "hinged", "tight", 2),
                                                      ("tied", "free", "normal", 4), ("resting", "fixed", "tight", 1)])
def test_sweep_never_breaks_and_ok_results_are_self_consistent(roof, base, crack, bands):
    inp = CircularTankInput(**dict(SMALL, diameter_m=14.0, roof=roof, base=base, crack=crack, hoop_bands=bands, wall_mm=300, floor_mm=350,
                                   ring_width_mm=400, ground_m=101.0))
    r = design_circular_tank(inp)
    json.dumps(r, allow_nan=False)
    assert r["status"] in ("ok", "not_ok")
    limit = 0.2 if crack == "normal" else 0.1
    w = r["data"]["wall"]
    faces = list(w["hoops"].values()) + [v["main"] for v in w["vertical"].values()]
    for fd in faces:
        if fd["ok"]:
            assert fd["area"] >= max(fd["req"], fd["least"]) - 1e-6 and fd["width"] <= limit + 1e-9 and fd["fs"] <= 0.8 * inp.fy + 1e-6
            assert fd["spacing"] <= min(ts.LONGEST_SPACING, 3 * fd["depth"]) + 1e-9 and fd["dia"] <= inp.wall_mm / 8
    assert r["checks_passed"] + len(_failed(r)) == r["checks_total"] == len(_ids(r)) == len(set(_ids(r)))
    assert len(r["data"]["cases"]) == 2 and len(r["data"]["bands"]) == bands
    assert (r["data"]["dome"] is None) == (roof != "dome") and (r["data"]["top"] == "hinged") == (roof == "tied")
