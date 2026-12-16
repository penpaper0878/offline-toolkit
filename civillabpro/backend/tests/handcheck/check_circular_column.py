#!/usr/bin/env python3
"""Independent hand check of the circular column engine.

Written from the clauses of IS 456:2000 and the tables of SP 16, not from the engine, and by a
different route for every capacity:

  * concrete: the Fig. 21 stress block summed over 1000 horizontal strips of the circle, each
    strip's area exact (the difference of two circular segments) and its stress at its middle
    (engine: closed-form segment for the plateau, Gauss-Legendre in the angle for the parabola);
  * steel: the points printed in SP 16, Table A, as in the column hand check (engine: its own
    interpolation of Fig. 23);
  * orientation of the bars: 17 angles from a bar in the plane of bending to midway between two
    bars, the least moment capacity and the largest P_b (engine: five angles);
  * neutral axis at P_u: a scan over a logarithmic grid, then bisection on this file's own force
    function;
  * helix: the volume ratio and the pitch of Cl. 39.4.1 and 26.5.3.2(d)(1) recomputed, and the
    helix's length from the unrolled helix, a straight line of rise H over a run of n pi D
    (engine: turns times the length of one turn);
  * effective length, slenderness, minimum eccentricity, moments, resultants, P_uz, k, the axial
    formula with the 1.05 of Cl. 39.4: recomputed line by line.

Run:  python tests/handcheck/check_circular_column.py
Last line on success:  OK: n results agree ... (exit code 0)
"""

from __future__ import annotations

import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from check_column import COVER, TABLE_28, concrete, steel, strain  # noqa: E402  (SP 16 Table A, Fig. 21, Cl. 39.1 by hand)

from app.modules.structural.domain import circular_column as engine  # noqa: E402
from app.modules.structural.domain.circular_column import CircularColumnInput, design_circular_column  # noqa: E402

BASE = dict(
    mark="C1", diameter_mm=450, unsupported_length_mm=3600, unsupported_length_y_mm=None,
    end_x="c", k_x=1.0, sway_x=False, end_y="c", k_y=1.0, sway_y=False,
    fck=25, fy=500, exposure="moderate", clear_cover_mm=None, max_aggregate_mm=20,
    pu_kn=1800, mux_knm=110, mux_other_knm=-55, muy_knm=70, muy_other_knm=35,
    main_bar_dia_mm=None, lateral="helix", lateral_dia_mm=8, helix_fy=500, max_steel_pct=4.0, beam_depth_mm=450,
)

# Worked by hand from the clauses (module docstring of circular_column.py).
BASE_EXPECTED = dict(
    cover=32.0,  # max(30, 40 - 8)
    ratio_x=8.0,  # 3600 / 450
    ex_min=22.2,  # 3600/500 + 450/30
    case1_mx=110.0, case1_my=70.0,  # Pu e_min = 1800 x 0.0222 = 39.96, below both end moments
    core=386.0,  # 450 - 2 x 32
    pitch=60.0,  # min(65.5, 75, 386/6 = 64.3) rounded down to 5
)
BASE_BARS = "14-T16"

CASES: list[tuple[str, dict]] = [
    ("circular ties", dict(lateral="ties")),
    ("M20 Fe415 mild", dict(fck=20, fy=415, exposure="mild")),
    ("Fe550 M40 600 dia", dict(fy=550, fck=40, exposure="severe", diameter_mm=600, pu_kn=4200, mux_knm=200, mux_other_knm=100, muy_knm=120, muy_other_knm=-60)),
    ("Fe250 M20", dict(fy=250, fck=20, exposure="mild", pu_kn=1500, mux_knm=60, mux_other_knm=-30, muy_knm=40, muy_other_knm=20)),
    ("axial only, helix (1.05)", dict(pu_kn=2200, mux_knm=0, mux_other_knm=0, muy_knm=0, muy_other_knm=0, unsupported_length_mm=3000)),
    ("axial only, ties", dict(lateral="ties", pu_kn=2000, mux_knm=0, mux_other_knm=0, muy_knm=0, muy_other_knm=0, unsupported_length_mm=3000)),
    ("axial only, e_min > 0.05 D", dict(diameter_mm=300, pu_kn=900, mux_knm=0, mux_other_knm=0, muy_knm=0, muy_other_knm=0, unsupported_length_mm=3000)),
    ("braced slender", dict(unsupported_length_mm=6000, pu_kn=1600, mux_knm=80, mux_other_knm=-40, muy_knm=50, muy_other_knm=25)),
    ("sway both axes", dict(end_x="d", end_y="d", unsupported_length_mm=4500, pu_kn=1500, mux_knm=100, mux_other_knm=-80, muy_knm=60, muy_other_knm=-40)),
    ("cantilever (free end)", dict(end_x="g", end_y="g", unsupported_length_mm=3000, diameter_mm=500, pu_kn=300, mux_knm=80, mux_other_knm=0,
                                   muy_knm=40, muy_other_knm=0)),
    ("small 300 dia", dict(diameter_mm=300, pu_kn=700, mux_knm=25, mux_other_knm=0, muy_knm=15, muy_other_knm=0, unsupported_length_mm=3000)),
    ("large 900 dia, T10 helix of Fe 415", dict(diameter_mm=900, lateral_dia_mm=10, helix_fy=415, fck=30, pu_kn=9000, mux_knm=500, mux_other_knm=-250,
                                                muy_knm=300, muy_other_knm=150)),
    ("fixed T20", dict(main_bar_dia_mm=20)),
    ("custom factors, sway", dict(end_x="custom", k_x=1.6, sway_x=True, end_y="custom", k_y=1.3, sway_y=True, pu_kn=1500, mux_knm=80, muy_knm=50,
                                  mux_other_knm=-40, muy_other_knm=25)),
    ("different lengths", dict(unsupported_length_y_mm=6000, end_x="b", end_y="c", pu_kn=1500)),
    ("low axial load", dict(pu_kn=200, mux_knm=120, mux_other_knm=-60, muy_knm=40, muy_other_knm=0)),
    ("user cover, T10 helix", dict(clear_cover_mm=40, lateral_dia_mm=10)),
    ("helix of Fe 250", dict(helix_fy=250)),
    ("tall slender, ties", dict(lateral="ties", unsupported_length_mm=9000, pu_kn=900, mux_knm=40, mux_other_knm=20, muy_knm=20, muy_other_knm=10)),
]

# designed, but a check fails: the helix cannot meet Cl. 39.4.1 at an allowed pitch
NOT_OK: list[tuple[str, dict, str]] = [
    ("helix too thin for a small M50 column", dict(diameter_mm=200, fck=50, exposure="mild", pu_kn=300, mux_knm=5, mux_other_knm=0, muy_knm=0,
                                                   muy_other_knm=0, unsupported_length_mm=2000), "helix_pitch_min"),
]

STOPS: list[tuple[str, dict, str]] = [
    ("overloaded", dict(pu_kn=8000), "No ring of bars"),
]

N_STRIPS = 1000
ANGLES = 17


def segment(y: float, r: float) -> float:
    """Area of the part of a circle of radius r within depth y of its edge."""
    y = min(max(y, 0.0), 2 * r)
    return r * r * math.acos(1 - y / r) - (r - y) * math.sqrt(max(2 * r * y - y * y, 0.0))


def forces(D: float, bars: list[tuple[float, float]], fck: float, fy: float, xu: float) -> tuple[float, float]:
    """(P in N, M about the centre in N mm) by strips of exact area and bar-by-bar steel."""
    r = D / 2
    h = D / N_STRIPS
    p = m = 0.0
    below = 0.0
    for i in range(N_STRIPS):
        above = segment((i + 1) * h, r)
        a = above - below
        below = above
        y = (i + 0.5) * h
        f = concrete(strain(y, xu, D), fck) * a
        p += f
        m += f * (r - y)
    for y, a in bars:
        e = strain(y, xu, D)
        f = a * (steel(e, fy) - (concrete(e, fck) if e > 0 else 0.0))
        p += f
        m += f * (r - y)
    return p, m


def squash(D: float, bars: list[tuple[float, float]], fck: float, fy: float) -> float:
    a_bars = sum(a for _, a in bars)
    return 0.67 * fck / 1.5 * (math.pi * D * D / 4 - a_bars) + a_bars * steel(0.002, fy)


def moment_at(D: float, bars: list[tuple[float, float]], fck: float, fy: float, p_target: float) -> float:
    if p_target > squash(D, bars, fck, fy):
        return 0.0
    grid = [D * 0.02 * (1.25**i) for i in range(60)]  # 0.02 D to about 10^4 D
    prev = None
    for xu in grid:
        if forces(D, bars, fck, fy, xu)[0] >= p_target:
            lo, hi = (prev if prev is not None else xu * 0.5), xu
            for _ in range(50):
                mid = 0.5 * (lo + hi)
                if forces(D, bars, fck, fy, mid)[0] < p_target:
                    lo = mid
                else:
                    hi = mid
            return forces(D, bars, fck, fy, 0.5 * (lo + hi))[1]
        prev = xu
    return 0.0


def bars_at(D: float, n: int, dia: float, rs: float, phi: float) -> list[tuple[float, float]]:
    """(depth from the compression edge, area) of each bar, the first bar phi from the compression side of the plane of bending."""
    a1 = math.pi * dia * dia / 4
    out = []
    for i in range(n):
        x, z = rs * math.sin(phi + 2 * math.pi * i / n), rs * math.cos(phi + 2 * math.pi * i / n)
        assert abs(math.hypot(x, z) - rs) < 1e-9
        out.append((D / 2 - z, a1))
    return out


def hand(s: dict, main: dict, lateral: dict) -> dict:
    D, fck, fy, pu = s["diameter_mm"], s["fck"], s["fy"], s["pu_kn"]
    lx = s["unsupported_length_mm"]
    ly = s["unsupported_length_y_mm"] or lx
    out: dict = {}
    dh = s["lateral_dia_mm"]
    cover = s["clear_cover_mm"] if s["clear_cover_mm"] is not None else max(COVER[s["exposure"]], 40 - dh)
    out["cover"] = cover

    axes = {}
    for ax, length, end, kc, swc, m2, m1 in (("x", lx, s["end_x"], s["k_x"], s["sway_x"], s["mux_knm"], s["mux_other_knm"]),
                                              ("y", ly, s["end_y"], s["k_y"], s["sway_y"], s["muy_knm"], s["muy_other_knm"])):
        k, sway = (kc, swc) if end == "custom" else TABLE_28[end]
        ratio = k * length / D
        slender = not ratio < 12
        e_min = max(length / 500 + D / 30, 20)
        mi = max(0.4 * m1 + 0.6 * m2, 0.4 * m2) if (slender and not sway) else m2
        ma = pu * D / 1000 / 2000 * ratio**2 if slender else 0.0
        axes[ax] = dict(ratio=ratio, slender=slender, e_min=e_min, mi=mi, ma=ma, m2=m2)
    out.update(ratio_x=axes["x"]["ratio"], ratio_y=axes["y"]["ratio"], ex_min=axes["x"]["e_min"], ey_min=axes["y"]["e_min"],
               mix=axes["x"]["mi"], miy=axes["y"]["mi"], max=axes["x"]["ma"], may=axes["y"]["ma"],
               slender_x=axes["x"]["slender"], slender_y=axes["y"]["slender"])

    n, dia = main["count"], main["dia"]
    rs = D / 2 - cover - dh - dia / 2  # Cl. 26.5.3.1(f): the bars touch the inside of the helix or ties
    out["radius"] = rs
    ag = math.pi * D * D / 4
    asc = n * math.pi * dia * dia / 4
    ac = ag - asc
    out.update(ag=ag, asc=asc, p_pct=100 * asc / ag)
    out["puz"] = (0.45 * fck * ac + 0.75 * fy * asc) / 1000

    # helix, Cl. 39.4.1 and 26.5.3.2(d)(1)
    dk = D - 2 * cover
    out["core"] = dk
    helix_ok = False
    if s["lateral"] == "helix":
        ak = math.pi * dk * dk / 4
        fyh = min(s["helix_fy"], 415)
        rho_req = 0.36 * (ag / ak - 1) * fck / fyh
        vol_per_turn = math.pi * dh * dh / 4 * math.pi * (dk - dh)  # bar area x the length of a level turn on the centre line
        p_req = vol_per_turn / (rho_req * ak)
        out.update(rho_req=rho_req, helix_pitch_req=p_req)
        p_allow = min(p_req, 75, dk / 6)
        p = math.floor(p_allow / 5 + 1e-9) * 5
        out["pitch"] = p
        out["rho"] = vol_per_turn / (p * ak)
        helix_ok = p >= max(25, 3 * dh)
        out["helix_ok"] = helix_ok
    else:
        out["pitch_allow"] = min(D, 16 * dia, 300)
    out["pu_cap_393"] = (1.05 if helix_ok else 1.0) * (0.4 * fck * ac + 0.67 * fy * asc) / 1000

    kxu = 0.0035 / (0.0055 + 0.87 * fy / 2e5)
    phis = [k * math.pi / n / (ANGLES - 1) for k in range(ANGLES)]
    pb = max(forces(D, b, fck, fy, kxu * max(y for y, _ in b))[0] for b in (bars_at(D, n, dia, rs, phi) for phi in phis)) / 1000
    out["pb"] = pb
    kf = {}
    for ax in ("x", "y"):
        g = axes[ax]
        kf[ax] = 1.0 if (not g["slender"] or out["puz"] <= pb) else min(max((out["puz"] - pu) / (out["puz"] - pb), 0.0), 1.0)
    out.update(k_x=kf["x"], k_y=kf["y"])

    def total(ax: str, emin: bool) -> float:
        g = axes[ax]
        init = max(g["mi"], pu * g["e_min"] / 1000) if emin else g["mi"]
        return max(init + kf[ax] * g["ma"], g["m2"])

    out.update(case1_mx=total("x", True), case1_my=total("y", False), case2_mx=total("x", False), case2_my=total("y", True))
    out["case1_mu"] = math.sqrt(out["case1_mx"] ** 2 + out["case1_my"] ** 2)
    out["case2_mu"] = math.sqrt(out["case2_mx"] ** 2 + out["case2_my"] ** 2)
    axial_only = (not axes["x"]["slender"] and not axes["y"]["slender"] and s["mux_knm"] == 0 and s["muy_knm"] == 0
                  and axes["x"]["e_min"] <= 0.05 * D and axes["y"]["e_min"] <= 0.05 * D)
    out["axial_only"] = axial_only
    if not axial_only:
        mu1 = min(moment_at(D, bars_at(D, n, dia, rs, phi), fck, fy, pu * 1000) for phi in phis) / 1e6
        out.update(mu1=mu1, ratio_case1=out["case1_mu"] / mu1, ratio_case2=out["case2_mu"] / mu1)

    # bar spacing, Cl. 26.5.3.1(g) and 26.3.2
    out["_arc"] = 2 * math.pi * rs / n
    out["_clear"] = 2 * rs * math.sin(math.pi / n) - dia
    out["_clear_min"] = max(dia, s["max_aggregate_mm"] + 5)
    # helix length from the unrolled helix: a line of rise H over a run of (H / p) pi D_c, plus 1.5 level turns at each end
    if s["lateral"] == "helix":
        dc = dk - dh
        H = s["unsupported_length_mm"]
        out["_helix_length"] = math.hypot(H / lateral["spacing"] * math.pi * dc, H) + 3 * math.pi * dc
    out["_concrete_m3"] = ag * s["unsupported_length_mm"] * 1e-9
    return out


# relative tolerances: exact arithmetic unless the route differs from the engine's
TOL = {
    "pb": 4e-3, "k_x": 6e-3, "k_y": 6e-3,
    # the routes differ only by SP 16 Table A's rounding of the steel stresses (up to 0.1 percent here); tight enough to see the
    # orientation of the bars, whose spread is 0.01 to 1.3 percent in these cases
    "mu1": 1.5e-3, "ratio_case1": 1.5e-3, "ratio_case2": 1.5e-3,
    "case1_mx": 6e-3, "case1_my": 6e-3, "case2_mx": 6e-3, "case2_my": 6e-3, "case1_mu": 6e-3, "case2_mu": 6e-3,  # through k
}


def compare(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    reinf = res["reinforcement"]
    h = hand(s, reinf["main"], reinf["lateral"])
    eng = res["data"]
    bad, n = [], 0
    for key, hv in h.items():
        if key.startswith("_") or key == "pitch_allow":
            continue
        ev = eng[key]
        n += 1
        if isinstance(hv, bool):
            if ev != hv:
                bad.append(f"{name}: {key} engine {ev} hand {hv}")
            continue
        tol = TOL.get(key, 1e-4)
        scale = max(abs(hv), 0.05 * h["puz"]) if key == "pb" else max(abs(hv), 1e-9)
        if abs(ev - hv) > tol * scale + 1e-6:
            bad.append(f"{name}: {key} engine {ev:.6g} hand {hv:.6g} (tolerance {tol:g})")
    if not h["axial_only"]:
        worst = max(h["ratio_case1"], h["ratio_case2"])
        if worst > 1.0 + TOL["ratio_case1"]:
            bad.append(f"{name}: hand ratio {worst:.4f} exceeds 1 for the bars selected")
        if not s["pu_kn"] < h["puz"]:
            bad.append(f"{name}: P_u not below P_uz by hand")
    elif s["pu_kn"] > h["pu_cap_393"] * (1 + 1e-9):
        bad.append(f"{name}: hand axial capacity {h['pu_cap_393']:.1f} below P_u")
    n_bars = reinf["main"]["count"]
    if n_bars < 6:
        bad.append(f"{name}: {n_bars} bars, fewer than six (Cl. 26.5.3.1(c), (e))")
    if not 0.8 - 1e-9 <= h["p_pct"] <= s["max_steel_pct"] + 1e-9:
        bad.append(f"{name}: steel {h['p_pct']:.2f} % outside the limits")
    if h["_arc"] > 300 + 1e-9:
        bad.append(f"{name}: bars {h['_arc']:.0f} mm apart along the periphery")
    if h["_clear"] < h["_clear_min"] - 1e-9:
        bad.append(f"{name}: clear distance {h['_clear']:.0f} below {h['_clear_min']:.0f}")
    if s["lateral"] == "helix":
        p = eng["pitch"]
        if not (max(25, 3 * s["lateral_dia_mm"]) <= p <= min(75, h["core"] / 6) and h["rho"] >= h["rho_req"]):
            bad.append(f"{name}: helix pitch {p} outside Cl. 26.5.3.2(d)(1) or short of Cl. 39.4.1")
        helix = next(it for it in res["bbs"]["items"] if it["shape"] == "helix")
        got, want = helix["cutting_length_mm"], h["_helix_length"]
        if not want <= got < want + 5:
            bad.append(f"{name}: helix length {got} for {want:.1f} by the unrolled helix")
        n += 1
    elif eng["pitch"] > h["pitch_allow"] + 1e-9:
        bad.append(f"{name}: tie pitch {eng['pitch']} above {h['pitch_allow']}")
    if abs(res["quantities"]["concrete_m3"] - h["_concrete_m3"]) > 5e-4:
        bad.append(f"{name}: concrete {res['quantities']['concrete_m3']} for {h['_concrete_m3']:.4f}")
    return n + 1, bad



def _one_orientation():
    """A faulty engine that checks only a bar in the plane of bending."""
    saved = engine.Ring.angles
    engine.Ring.angles = lambda self: [0.0]
    return lambda: setattr(engine.Ring, "angles", saved)


def _helix_grade_uncapped():
    """A faulty engine that takes the helix's grade above 415 in Cl. 39.4.1."""
    saved = engine.HELIX_FY_MAX
    engine.HELIX_FY_MAX = 1e6
    return lambda: setattr(engine, "HELIX_FY_MAX", saved)


FAULTS = [("one orientation of the bars", _one_orientation), ("helix grade not capped at 415", _helix_grade_uncapped)]

def main() -> int:
    bad: list[str] = []
    defaults = CircularColumnInput().model_dump()
    if defaults != BASE:
        diff = {k: (defaults.get(k), BASE.get(k)) for k in set(defaults) | set(BASE) if defaults.get(k) != BASE.get(k)}
        bad.append(f"engine defaults differ from BASE: {diff}")
    base = design_circular_column(CircularColumnInput(**BASE))
    for key, want in BASE_EXPECTED.items():
        got = base["data"][key]
        if abs(got - want) > 1e-9 * max(1.0, abs(want)) + 1e-6:
            bad.append(f"base: {key} engine {got} expected {want}")
    if base["reinforcement"]["main"]["label"] != BASE_BARS:
        bad.append(f"base: bars {base['reinforcement']['main']['label']} expected {BASE_BARS}")
    n_base, b0 = compare("base", BASE, base)
    bad += b0
    n_cases = 0
    for name, ov in CASES:
        s = dict(BASE, **ov)
        res = design_circular_column(CircularColumnInput(**s))
        if res["status"] == "stopped":
            bad.append(f"{name}: stopped unexpectedly: {res['stop_message']}")
            continue
        n, b1 = compare(name, s, res)
        n_cases += n
        bad += b1
        if res["status"] != "ok":
            failed = [i["title"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check" and not i["ok"]]
            bad.append(f"{name}: engine reports Not OK: {failed}")
    for name, ov, check_id in NOT_OK:
        s = dict(BASE, **ov)
        res = design_circular_column(CircularColumnInput(**s))
        failed = [i["id"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check" and not i["ok"]]
        h = hand(s, res["reinforcement"]["main"], res["reinforcement"]["lateral"])
        if res["status"] != "not_ok" or check_id not in failed or h["helix_ok"] or res["data"]["helix_ok"]:
            bad.append(f"not ok '{name}': got {res['status']}, failing {failed}, helix by hand {'ok' if h['helix_ok'] else 'not ok'}")
        if abs(res["data"]["pu_cap_393"] - h["pu_cap_393"]) > 1e-4 * h["pu_cap_393"]:
            bad.append(f"not ok '{name}': P_u,R {res['data']['pu_cap_393']} for {h['pu_cap_393']:.4f} (no 1.05 without a valid helix)")
    for name, ov, want in STOPS:
        res = design_circular_column(CircularColumnInput(**dict(BASE, **ov)))
        if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
            bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
    caught = 0
    for fault, patch in FAULTS:
        undo = patch()
        try:
            found = []
            for name, ov in [("base", {})] + [c for c in CASES if c[0] in ("tall slender, ties", "helix of Fe 250")]:
                s = dict(BASE, **ov)
                res = design_circular_column(CircularColumnInput(**s))
                if res["status"] != "stopped":
                    found += compare(name, s, res)[1]
        finally:
            undo()
        if found:
            caught += 1
        else:
            bad.append(f"faulty engine not caught: {fault}")
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_base + len(BASE_EXPECTED) + 1} results agree with the independent hand check; "
          f"{n_cases} values of {len(CASES)} alternative-input cases, {len(NOT_OK)} failing helix and {len(STOPS)} stop state correct; "
          f"{caught} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
