#!/usr/bin/env python3
"""Independent hand check of the RCC dog-legged stair engine.

Each flight is set up here from the stair's inputs and checked by the staircase hand check (check_staircase.py), so its own
derivations hold: the flight as coordinates, the loads from the shoelace areas of a step, the statics by 1 mm strips of load, the steel
by bisection. Here, besides:

  * the riser, the flights' risers and the stair on plan written out from the height;
  * the landing over the well as a further loaded width of half the well on each flight, over the loaded width plus it;
  * the waist searched again: at the engine's waist both flights pass by hand and so does the landing over the well, 10 mm thinner
    they do not; where nothing passes, no waist passes by hand;
  * the well's strip as a slab spanning across between the flights, its moment of resistance from the stress block's equilibrium
    found by bisection (engine: the neutral axis in closed form);
  * the bars along over the well by stepping across between the flights' bars nearest it (engine: a ceiling), the landing's bars
    across over its level part from flight 1's coordinates, the concrete and formwork by the shoelace formula on each flight's
    section and the landing over the well as a block.

Run:  python tests/handcheck/check_dog_legged_stair.py
"""

from __future__ import annotations

import math
import pathlib
import sys
import types
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import check_staircase as cs  # noqa: E402  (the flights by hand)

from app.engineering import is456_slabs  # noqa: E402
from app.modules.structural.domain import dog_legged_stair_detailing as dld  # noqa: E402
from app.modules.structural.domain.dog_legged_stair import DogLeggedStairInput, design_dog_legged_stair  # noqa: E402

BASE = dict(
    mark="DL1", width_mm=1200, gap_mm=150, floor_height_mm=3000, risers=20, first_flight_risers=None, tread_mm=300, landing_mm=1200,
    support_width_mm=230, sides_built_in="none", waist_mm=None, finishes_kn_m2=1.0, live_load_kn_m2=3.0, unit_weight_kn_m3=25,
    step_unit_weight_kn_m3=25, load_factor=1.5, fck=25, fy=415, exposure="moderate", clear_cover_mm=None, max_aggregate_mm=20, bar_dia_mm=None,
)

# By hand for the defaults at the 190 mm waist: R = 3000 / 20 = 150, ten risers in each flight; flight 1's span
# L = 0 + 2700 + 1200 + 230 = 4130, the flight's load over 2.815 m from the beam's centre and the landing's over the last 1.315 m.
# w_f = 1.5 (25 x 0.19 / 0.8944 + 25 x 0.15 / 2 + 1.0 + 3.0) = 16.779 and w_l = 1.5 (25 x 0.19 + 1.0 + 3.0) x (1200 + 75) / 1200
# = 13.945 kN/m2; R_A = (16.779 x 2.815 x 2.7225 + 13.945 x 1.315 x 0.6575) / 4.13 = 34.05 kN/m, zero shear at
# 34.05 / 16.779 = 2.030 m, M_u = 34.05 x 2.030 / 2 = 34.56 kN m/m. Flight 2 is its mirror image.
BASE_EXPECTED = dict(t=190.0, dia=10, spacing=110.0, span=4130.0)
BASE_MU = 34.56

CASES: list[tuple[str, dict] | tuple[str, dict, set[str]]] = [
    ("outer sides built in", dict(sides_built_in="outer")),
    ("odd number of risers", dict(risers=19)),
    ("more risers in the first flight", dict(first_flight_risers=12)),
    ("the second flight longer", dict(first_flight_risers=7)),
    ("no well", dict(gap_mm=0)),
    ("a wide well", dict(gap_mm=900)),
    ("a landing narrower than the flights", dict(landing_mm=900)),
    ("wide flights", dict(width_mm=1800)),
    ("a tall storey", dict(floor_height_mm=4200, risers=26)),
    ("a low stair: the bars across the well closed up", dict(floor_height_mm=1000, risers=6, landing_mm=900)),
    ("steep stair", dict(floor_height_mm=3200, risers=18, tread_mm=250)),
    ("outside the comfort range", dict(floor_height_mm=2000, tread_mm=250)),
    ("Fe500 M30", dict(fy=500, fck=30)),
    ("Fe250 M20, mild", dict(fy=250, fck=20, exposure="mild")),
    ("heavy loads", dict(live_load_kn_m2=5.0, finishes_kn_m2=1.5)),
    ("brick steps", dict(step_unit_weight_kn_m3=20)),
    ("waist entered", dict(waist_mm=220)),
    ("waist entered too thin", dict(waist_mm=150), {"f1_deflection", "f2_deflection"}),
    ("T12 bars entered", dict(bar_dia_mm=12)),
    ("T8 bars entered", dict(bar_dia_mm=8)),
    ("bars bent up at narrow supports", dict(bar_dia_mm=12, support_width_mm=180)),
    ("supports too narrow to anchor T12 bars", dict(bar_dia_mm=12, support_width_mm=150),
     {"f1_anchor_bottom", "f1_anchor_top", "f2_anchor_bottom", "f2_anchor_top"}),
    ("severe exposure, cover entered", dict(exposure="severe", fck=30, clear_cover_mm=50)),
    ("grade below the exposure's", dict(exposure="severe"), {"grade"}),
]

STOPS: list[tuple[str, dict, str]] = [
    ("the waist entered far too thin", dict(waist_mm=100), "Flight 1: at a waist of 100 mm no bar size"),
    ("a stair no waist can carry", dict(floor_height_mm=6000, risers=40, landing_mm=3000, live_load_kn_m2=20), "Flight 1: at a waist of 400 mm no bar size"),
    ("a second flight no waist can carry", dict(floor_height_mm=6000, risers=40, first_flight_risers=15, landing_mm=3000, live_load_kn_m2=10),
     "Flight 2: at a waist of 400 mm no bar size"),
]

FLIGHT_KEYS = ("width_mm", "tread_mm", "support_width_mm", "waist_mm", "finishes_kn_m2", "live_load_kn_m2", "unit_weight_kn_m3",
               "step_unit_weight_kn_m3", "load_factor", "fck", "fy", "exposure", "clear_cover_mm", "max_aggregate_mm", "bar_dia_mm")


def flights_of(s: dict) -> tuple[dict, dict]:
    """The flights as the staircase hand check reads them: R = H / n; n_1 half of n rounded up unless entered; flight 1 from the
    beam at the floor to the landing's support with the landing at its top, flight 2 the other way; half the well on each."""
    n = s["risers"]
    n1 = s["first_flight_risers"] if s["first_flight_risers"] is not None else (n + 1) // 2
    common = dict({k: s[k] for k in FLIGHT_KEYS}, mark="", riser_mm=s["floor_height_mm"] / n, support="landings_along", open_well=False,
                  sides_built_in="one" if s["sides_built_in"] == "outer" else "none", landing_extra_mm=s["gap_mm"] / 2)
    return (dict(common, risers=n1, landing_bottom_mm=0.0, landing_top_mm=s["landing_mm"]),
            dict(common, risers=n - n1, landing_bottom_mm=s["landing_mm"], landing_top_mm=0.0))


def floor10(x: float) -> float:
    return math.floor(x / 10 + 1e-9) * 10


def landing_dist(s: dict, hs: list[dict]) -> tuple[int, float, float]:
    """The landing's bars across: the denser of the flights' distribution bars, on the larger main bar; over a well no further
    apart than its main bars may be (Cl. 26.3.3(b)(1)). With their effective depth."""
    dd, sp = hs[0]["dd"], hs[0]["s_dist"]
    if cs.area_of(hs[1]["dd"]) / hs[1]["s_dist"] > cs.area_of(dd) / sp:
        dd, sp = hs[1]["dd"], hs[1]["s_dist"]
    d = hs[0]["f"]["t"] - hs[0]["c"] - max(h["dia"] for h in hs) - dd / 2
    if s["gap_mm"] > 0:
        sp = min(sp, floor10(min(3 * d, 300.0)))
    return dd, sp, d


def well(s: dict, hs: list[dict]) -> dict | None:
    """The well's strip simply supported across the well, between the flights' strips."""
    if s["gap_mm"] <= 0:
        return None
    fck, fy = float(s["fck"]), float(s["fy"])
    t = hs[0]["f"]["t"]
    dd, sp, d = landing_dist(s, hs)
    as_ = 1000 * cs.area_of(dd) / sp
    span = s["gap_mm"] + d
    w = s["load_factor"] * (s["unit_weight_kn_m3"] * t / 1000 + s["finishes_kn_m2"] + s["live_load_kn_m2"])
    mu = w * (span / 1000) ** 2 / 8
    lo, hi = 0.0, d  # the neutral axis: 0.36 fck b x = 0.87 fy A_s
    for _ in range(200):
        x = (lo + hi) / 2
        lo, hi = (x, hi) if 0.36 * fck * 1000 * x < 0.87 * fy * as_ else (lo, x)
    x = (lo + hi) / 2
    mr = 0.36 * fck * 1000 * x * (d - 0.42 * x) / 1e6
    vu = w * span / 1000 / 2
    tau_v = vu * 1000 / (1000 * d)
    pt = 100 * as_ / (1000 * d)
    tc, k = cs.table19(fck, pt), cs.k_slab(t)
    s_max = min(3 * d, 300.0)
    return dict(dd=dd, sp=sp, d=d, span=span, w=w, mu=mu, mr=mr, vu=vu, tau_v=tau_v, pt=pt, tau_c=tc, k=k, s_max=s_max,
                verdicts={"well_flexure": mu <= mr + 1e-9, "well_shear": tau_v <= k * tc + 1e-9, "well_spacing": sp <= s_max + 1e-9})


def joint(s: dict, t: float) -> list[dict | None]:
    return [cs.pass_a(sk, t) for sk in flights_of(s)]


def joint_passes(s: dict, hs: list[dict | None]) -> bool:
    if not all(cs.passes(h) for h in hs):
        return False
    w = well(s, [h for h in hs if h is not None])
    return w is None or all(w["verdicts"].values())


def shared_length(s: dict, t: float) -> float:
    """From the landing's far end to flight 1's soffit kink, where every strip of the landing is level."""
    f1 = cs.flight(flights_of(s)[0], t)
    return f1["xe"] - f1["sk2"]


# ---------------------------------------------------------------------------------------------------------------- comparison

def compare(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    d = res["data"]
    bad: list[str] = []
    n = 0

    def same(what: str, ev: float, hv: float, tol: float = 1e-4) -> None:
        nonlocal n
        n += 1
        if not (abs(ev - hv) <= tol * max(abs(hv), 1e-9) + 1e-6):
            bad.append(f"{name}: {what} engine {ev} hand {hv:.6g}")

    items = [i for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check"]
    flags = res["sheet"]["flags"]
    hs = []
    for k, (sk, dk) in enumerate(zip(flights_of(s), d["flights"], strict=True), 1):
        own = [dict(i, id=i["id"][3:]) for i in items if i["id"].startswith(f"f{k}_")] + [i for i in items if i["id"] in ("grade", "cover")]
        mine = [fl for fl in flags if not fl["message"].startswith("Flight ") or fl["message"].startswith(f"Flight {k}:")]
        m, b = cs.compare(f"{name}, flight {k}", sk, {"data": dk, "sheet": {"sections": [{"items": own}], "flags": mine}})
        n += m
        bad += b
        h = cs.hand(sk, dk["t"], dk["dia"], dk["spacing"])
        if h is None:
            return n, bad
        hs.append(h)
    s1, s2 = flights_of(s)
    t = d["t"]
    n += 1
    if not d["flights"][0]["t"] == d["flights"][1]["t"] == t:
        bad.append(f"{name}: the flights' waists differ")
    same("riser", d["riser"], s1["riser_mm"])
    n += 1
    if (d["n1"], d["n2"]) != (s1["risers"], s2["risers"]):
        bad.append(f"{name}: flights engine {d['n1']}, {d['n2']} hand {s1['risers']}, {s2['risers']}")
    same("level", d["level"], s1["risers"] * s1["riser_mm"])
    same("extra", d["extra"], s["gap_mm"] / 2)
    same("breadth", d["breadth"], 2 * s["width_mm"] + s["gap_mm"])
    same("length", d["length"], max(s1["risers"] - 1, s2["risers"] - 1) * s["tread_mm"] + s["landing_mm"])
    same("shared", d["shared"], shared_length(s, t))
    dd, sp, _ = landing_dist(s, hs)
    n += 1
    if (d["dist_dia"], d["dist_spacing"]) != (dd, sp):
        bad.append(f"{name}: the landing's bars across engine T{d['dist_dia']} @ {d['dist_spacing']} hand T{dd} @ {sp}")
    w = well(s, hs)
    checks = {i["id"]: i["ok"] for i in items}
    if w is None:
        n += 1
        if d["well"] is not None or any(i.startswith("well_") for i in checks):
            bad.append(f"{name}: a well by the engine, none by hand")
    else:
        for key in ("d", "span", "w", "mu", "vu", "tau_v", "pt", "tau_c", "k", "s_max", "mr"):
            same(f"well {key}", d["well"][key], w[key])
        for key, v in w["verdicts"].items():
            n += 1
            if checks.get(key) != v:
                bad.append(f"{name}: check {key} engine {checks.get(key)} hand {v}")
    # flags
    messages = [fl["message"] for fl in flags]
    n += 2
    if any("narrower than the flights" in m for m in messages) != (s["landing_mm"] < s["width_mm"]):
        bad.append(f"{name}: the landing's width flag")
    beams = next((m for m in messages if m.startswith("Design the beams at the floors")), "")
    if not all(f"{v:.2f}" in beams for v in (hs[0]["ra"], hs[1]["rb"], hs[0]["rb"], hs[1]["ra"])):
        bad.append(f"{name}: the reactions in the supports' flag: {beams}")
    return n, bad


def take_off(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    """The schedule and the quantities from the flights' coordinates."""
    d = res["data"]
    t = d["t"]
    D = shared_length(s, t)
    sks = flights_of(s)
    hs = [cs.hand(sk, dk["t"], dk["dia"], dk["spacing"]) for sk, dk in zip(sks, d["flights"], strict=True)]
    assert hs[0] is not None and hs[1] is not None
    want: list[tuple[int, int, float]] = []
    for k, (sk, dk, h) in enumerate(zip(sks, d["flights"], hs, strict=True), 1):
        want += cs.flight_bars(sk, dk, h, {"top" if k == 1 else "bottom": D})
    f1, f2 = (cs.flight(sk, t) for sk in sks)
    c, gap, w = hs[0]["c"], s["gap_mm"], s["support_width_mm"]
    B = s["width_mm"] + 110 * hs[0]["ns"]
    leg = t - 2 * c

    def last(dia: float, sp: float) -> float:
        """The flight's bar nearest the well, from its outer edge."""
        x = c + dia / 2
        while x + sp <= B - c - dia / 2 + 1e-9:
            x += sp
        return x

    def stepping(clear: float, sp: float) -> int:
        m = 0
        while clear / (m + 1) > sp + 1e-9:
            m += 1
        return m

    # the bars along over the well, the denser flight's (flight 1's where they are alike)
    dias = [dk["dia"] for dk in d["flights"]]
    sps = [dk["spacing"] for dk in d["flights"]]
    i = 1 if cs.area_of(dias[1]) / sps[1] > cs.area_of(dias[0]) / sps[0] else 0
    m = stepping(sum(B - last(dias[k], sps[k]) for k in (0, 1)) + gap, sps[i])
    if m:
        bend = w - c < cs.ld(dias[i], float(s["fck"]), float(s["fy"])) / 3
        want.append((dias[i], m, cs.ceil5(s["landing_mm"] + w - 2 * c + (leg - 2 * dias[i] if bend else 0.0))))
    tops = [h["s_top"] for h in hs]
    j = 1 if cs.area_of(dias[1]) / tops[1] > cs.area_of(dias[0]) / tops[0] else 0
    m_t = stepping(sum(B - last(dias[k], tops[k]) for k in (0, 1)) + gap, tops[j])
    if m_t:
        e1, e2 = 0.1 * f1["L"], 0.1 * f2["L"]
        a = max(cs.length_on(f1["top_line"], f1["faces"][1] - e1, f1["xe"] - c), cs.length_on(f2["top_line"], f2["xs"] + c, f2["faces"][0] + e2))
        want.append((dias[j], m_t, cs.ceil5(a + leg - 2 * dias[j])))
    dd, sp, _ = landing_dist(s, hs)
    whole = cs.ceil5(2 * B + gap - 2 * c)
    reach = max(w + 0.1 * f1["L"], w + 0.1 * f2["L"])
    for run in (D, min(reach, D)):
        want.append((dd, math.floor((run - c) / sp + 1e-9) + 1, whole))
    got = [(it["dia"], it["count"], it["cutting_length_mm"]) for it in res["bbs"]["items"]]
    bad: list[str] = []
    if got != want:
        bad.append(f"{name}: schedule engine {got} hand {want}")
    weight = sum(nb * length / 1000 * cs.STEEL * cs.area_of(db) * 1e-6 for db, nb, length in want)
    q = res["quantities"]
    figures = 0
    for what, ev, hv, tol, dp in (("steel", res["bbs"]["total_weight_kg"], weight, 1e-3, 0.005), ("steel kg", q["steel_kg"], weight, 1e-3, 0.05)):
        figures += 1
        if abs(ev - hv) > tol * hv + dp:
            bad.append(f"{name}: {what} engine {ev} hand {hv:.3f}")
    concrete = formwork = 0.0
    for k, f in enumerate((f1, f2), 1):
        a0, a1 = f["faces"]
        section = cs.shoelace(cs.clip(f["outline"], a0, a1))
        inner = cs.shoelace(cs.clip(f["outline"], a0, f["x2"])) if k == 1 else cs.shoelace(cs.clip(f["outline"], f["x1"], a1))
        concrete += section * B
        formwork += cs.length_on(f["soffit_line"], a0, a1) * s["width_mm"] + f["n"] * f["R"] * s["width_mm"] + (1 - hs[0]["ns"]) * section + inner
    concrete = (concrete + s["landing_mm"] * gap * t) * 1e-9
    formwork = (formwork + s["landing_mm"] * gap + gap * t) * 1e-6
    for what, ev, hv in (("concrete", q["concrete_m3"], concrete), ("formwork", q["formwork_m2"], formwork)):
        figures += 1
        if abs(ev - hv) > 0.0006 + 1e-9:
            bad.append(f"{name}: {what} engine {ev} hand {hv:.4f}")
    return len(want) + figures, bad


def minimal(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    """The engine's waist is the one the rules give."""
    d = res["data"]
    t, bad = d["t"], []
    if s["waist_mm"] is not None:
        if d["how"] != "entered":
            bad.append(f"{name}: the waist entered, the engine says {d['how']}")
        return 1, bad
    if d["how"] == "least":
        hs = joint(s, t)
        if not joint_passes(s, hs):
            bad.append(f"{name}: at the engine's waist of {t} the stair does not pass by hand")
            return 1, bad
        for k, (h, dk) in enumerate(zip(hs, d["flights"], strict=True), 1):
            assert h is not None
            if (h["dia"], h["s_area"]) != (dk["dia"], dk["spacing"]):
                bad.append(f"{name}: flight {k} at t = {t}: T{h['dia']} @ {h['s_area']} by hand, engine T{dk['dia']} @ {dk['spacing']}")
        thinner = joint(s, t - 10) if t - 10 >= 100 else None
        if thinner is not None and joint_passes(s, thinner) and not any(cs.borderline(h) for h in thinner if h is not None):
            bad.append(f"{name}: a waist of {t - 10} passes by hand")
    elif any(joint_passes(s, joint(s, 100 + 10 * i)) for i in range(31)):
        bad.append(f"{name}: a waist passes by hand, but the engine found none")
    return 2, bad


DL = "app.modules.structural.domain.dog_legged_stair"
_well_bars = dld.well_bars
FAULTS = [
    ("the well's load left off the flights", f"{DL}.WELL_SHARE", 0.0, "base"),
    ("the well spanning its clear width alone", f"{DL}.well_span", lambda gap, d: gap, "base"),
    ("the bars across the well left at the flights' spacing", f"{DL}.sl",
     types.SimpleNamespace(max_spacing_main=lambda d: 1e9, shear_factor_k=is456_slabs.shear_factor_k), "a low stair: the bars across the well closed up"),
    ("the bars along over the well left out", f"{DL}_detailing.well_bars", lambda inp, rf: _well_bars(inp, rf) | {"count": 0, "top_count": 0}, "base"),
]


def main() -> int:
    bad: list[str] = []
    defaults = DogLeggedStairInput().model_dump()
    if defaults != BASE:
        bad.append(f"engine defaults differ from BASE: { {k: (defaults.get(k), BASE.get(k)) for k in set(defaults) | set(BASE) if defaults.get(k) != BASE.get(k)} }")
    base = design_dog_legged_stair(DogLeggedStairInput(**BASE))
    for k, fd in enumerate(base["data"]["flights"], 1):
        for key, want in BASE_EXPECTED.items():
            if fd.get(key) != want:
                bad.append(f"base: flight {k} {key} engine {fd.get(key)} expected {want}")
        if abs(fd["mu"] - BASE_MU) > 0.005:
            bad.append(f"base: flight {k} M_u engine {fd['mu']} worked {BASE_MU}")
    n_base, b0 = compare("base", BASE, base)
    n_take, bt = take_off("base", BASE, base)
    n_min, bm = minimal("base", BASE, base)
    bad += b0 + bt + bm
    if base["status"] != "ok":
        bad.append("base: engine reports Not OK")
    n_cases = 0
    for name, ov, *expect in CASES:
        must_fail = expect[0] if expect else set()
        s = dict(BASE, **ov)
        res = design_dog_legged_stair(DogLeggedStairInput(**s))
        if res["status"] == "stopped":
            bad.append(f"{name}: stopped unexpectedly: {res['stop_message']}")
            continue
        n1, b1 = compare(name, s, res)
        n2, b2 = take_off(name, s, res)
        n3, b3 = minimal(name, s, res)
        n_cases += n1 + n2 + n3
        bad += b1 + b2 + b3
        failed = {i["id"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check" and not i["ok"]}
        if failed != must_fail:
            bad.append(f"{name}: engine fails {sorted(failed)}, expected {sorted(must_fail)}")
        warned = any("does not pass every check" in fl["message"] or "passes every check in both flights" in fl["message"] for fl in res["sheet"]["flags"])
        if warned != bool(failed - {"grade", "cover"}):
            bad.append(f"{name}: the warning that the stair does not pass {'given' if warned else 'missing'}")
    for name, ov, want in STOPS:
        res = design_dog_legged_stair(DogLeggedStairInput(**dict(BASE, **ov)))
        if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
            bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
    caught = 0
    for label, target, replacement, case in FAULTS:
        s = dict(BASE, **(next(c[1] for c in CASES if c[0] == case) if case != "base" else {}))
        with mock.patch(target, replacement):
            res = design_dog_legged_stair(DogLeggedStairInput(**s))
        if res["status"] == "stopped":
            b = ["stopped"]
        else:
            b = compare(label, s, res)[1] + take_off(label, s, res)[1]
        if b:
            caught += 1
        else:
            bad.append(f"faulty engine not caught: {label}")
    from app.modules.structural.domain import dog_legged_stair
    assert dog_legged_stair.WELL_SHARE == 0.5  # the patches are undone
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_base + n_take + n_min + 2 * len(BASE_EXPECTED) + 3} results agree with the independent hand check; {n_cases} values of "
          f"{len(CASES)} alternative-input cases and {len(STOPS)} stop states correct; {caught} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
