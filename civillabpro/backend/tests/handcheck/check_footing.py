#!/usr/bin/env python3
"""Independent hand check of the footing engine.

From the clauses of IS 456:2000, by a different route where one exists:

  * plan size: the required area solved as a quadratic for equal projections, then rounded up
    (engine: stepping the projection);
  * steel areas: the stress block of Cl. 38.1 by bisection (engine: Annex G-1.1(b) closed form);
  * tau_c: the SP 16 closed form (engine: Table 19);
  * the factored pressure written from the flexure formula, P_u/A + M_u x/I with I = B L^3/12 (engine: the slopes 12 M_u/(B L^3)),
    or its largest value over the whole footing where chosen; the moments at the faces, one-way shear and the punching load as
    double integrals of that pressure over the footing on one side of each section, by Simpson's rule each way (exact for these
    polynomials), on both sides, the larger taken (engine: the trapezoid's closed forms on the side of the larger pressure);
  * k_s, bearing and development length: recomputed line by line;
  * the share of the column's moments carried by eccentric shear on the punching perimeter (Cl. 31.3.3, 31.6.2.2,
    interpretation 133): the closed-form J_c of a rectangular perimeter, d a1^3/6 + a1 d^3/6 + d a2 a1^2/2, and the two
    stresses added at the corner (engine: the property summed piece by piece over any outline);
  * plans enlarged to anchor the bars: the development length of a T10 bar against the projection
    (engine: a search over depths and bar sizes at growing plans);
  * the earthwork with a working space and sloping sides: the prismoid in closed form (engine: Simpson's rule over the
    widened plan, EST-011).

Run:  python tests/handcheck/check_footing.py
"""

from __future__ import annotations

import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from app.modules.structural.domain.footing import FootingInput, design_footing  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from earthwork_by_hand import dig, prismoid  # noqa: E402  (earthwork by hand)

BASE = dict(
    mark="F1", column_width_mm=300, column_depth_mm=450, p_service_kn=800, m_l_service_knm=0, m_b_service_knm=0, load_factor=1.5,
    self_weight_pct=10, sbc_kn_m2=200, founding_depth_mm=None, pcc_thickness_mm=75, pcc_margin_mm=150, working_space_mm=0, side_slope=0,
    length_mm=None, width_mm=None, depth_mm=None, fck=25, fy=415, exposure="moderate",
    clear_cover_mm=None, max_aggregate_mm=20, bar_dia_mm=None, pressure_for_design="linear", top="flat", edge_depth_mm=None, top_margin_mm=75,
    step_offset_mm=None,
)

# By hand: A = 880 / 200 = 4.40 m2; (0.45 + 2a)(0.30 + 2a) = 4.40 gives a = 0.862 m, so L = 2.174 m and
# B = 2.024 m, rounded up to 2200 x 2050 mm. q_u = 1200 / (2.2 x 2.05) = 266.08 kN/m2.
BASE_EXPECTED = dict(L=2200.0, B=2050.0, qu=1200 / (2.2 * 2.05), cover=50.0)

CASES: list[tuple[str, dict]] = [
    ("moments both ways", dict(m_l_service_knm=80, m_b_service_knm=30)),
    ("moments both ways, the largest pressure taken as uniform", dict(m_l_service_knm=80, m_b_service_knm=30, pressure_for_design="uniform")),
    ("square column, heavy", dict(column_width_mm=400, column_depth_mm=400, p_service_kn=1800, sbc_kn_m2=250)),
    ("long footing, outer bars", dict(length_mm=4000, width_mm=2000, column_depth_mm=600, p_service_kn=1200)),
    ("Fe500 M30", dict(fy=500, fck=30)),
    ("weak soil", dict(sbc_kn_m2=80)),
    ("strong soil", dict(sbc_kn_m2=450)),
    ("large moment", dict(m_l_service_knm=300)),
    ("large moment, the largest pressure taken as uniform", dict(m_l_service_knm=300, pressure_for_design="uniform")),
    ("large moment in the plane of B, entered plan", dict(m_b_service_knm=150, length_mm=2600, width_mm=2800)),
    ("fixed T16", dict(bar_dia_mm=16)),
    ("given size and depth", dict(length_mm=2600, width_mm=2400, depth_mm=600)),
    ("mild steel M20", dict(fy=250, fck=20, exposure="mild")),
    ("severe exposure", dict(exposure="severe", fck=30)),
    ("no own-weight allowance", dict(self_weight_pct=0)),
    ("small column big load", dict(column_width_mm=230, column_depth_mm=230, p_service_kn=1000, fck=35)),
    ("long pier, bearing area limited by the depth", dict(column_width_mm=500, column_depth_mm=2000, p_service_kn=1200, sbc_kn_m2=100)),
    # STR-049: moments both ways where the share carried by eccentric shear sets the depth: at 500 mm the load alone gives
    # tau_V = 1.132 <= 1.25 N/mm2, with the moments' shares 1.466 > 1.25, so 550 mm
    ("the moments' shear share sets the depth", dict(column_width_mm=300, column_depth_mm=300, p_service_kn=1000, m_l_service_knm=100,
                                                     m_b_service_knm=80)),
    # STR-049: a perimeter at d/2 that reaches beyond the footing (d/2 = 470 against projections of 400) carries no moment by
    # eccentric shear; M40 lets T10 develop straight within the short projections
    ("deep, short projections, with moments", dict(column_width_mm=600, column_depth_mm=600, p_service_kn=300, m_l_service_knm=20,
                                                   m_b_service_knm=20, sbc_kn_m2=300, length_mm=1400, width_mm=1400, depth_mm=1000, fck=40,
                                                   bar_dia_mm=10)),
]

# Light loads on strong soil: the bearing plan leaves projections too short to develop even a 10 mm bar with a
# 90 degree bend (L_d = 0.87 f_y phi / (4 tau_bd) against the projection less cover, less the r + phi the bend takes from
# the straight part (IS 2502: r = 2 phi mild, 4 phi deformed), plus 8 phi, Cl. 26.2.1 and 26.2.2.1(b)), so the plan grows. By hand: the engine's plan anchors T10, and 50 mm less does not.
ENLARGED: list[tuple[str, dict]] = [
    ("light load, strong soil, M20 Fe415", dict(column_width_mm=230, column_depth_mm=230, p_service_kn=300, sbc_kn_m2=400, fck=20, exposure="mild")),
    ("light load, wide column, M30 Fe550", dict(column_width_mm=450, column_depth_mm=600, p_service_kn=300, sbc_kn_m2=200, fck=30, fy=550)),
]

STOPS: list[tuple[str, dict, str]] = [
    ("entered plan too small to anchor", dict(column_width_mm=230, column_depth_mm=230, p_service_kn=300, sbc_kn_m2=400, fck=20, exposure="mild",
                                              length_mm=950, width_mm=950), "The projections beyond the column are too short"),
    ("thin entered depth", dict(length_mm=4000, width_mm=4000, depth_mm=200, p_service_kn=3000, sbc_kn_m2=300), "The depth entered needs compression steel"),
]


def steel(m_knm: float, b: float, d: float, fck: float, fy: float) -> float:
    lo, hi = 0.0, d
    for _ in range(200):
        x = (lo + hi) / 2
        if 0.36 * fck * b * x * (d - 0.42 * x) / 1e6 < m_knm:
            lo = x
        else:
            hi = x
    return 0.36 * fck * b * x / (0.87 * fy)


def tau_c(fck: float, pt: float) -> float:
    pt = min(max(pt, 0.15), 3.0)
    fc = min(fck, 40)
    beta = max(0.8 * fc / (6.89 * pt), 1.0)
    return 0.85 * math.sqrt(0.8 * fc) * (math.sqrt(1 + 5 * beta) - 1) / (6 * beta)


def simpson(f, a: float, b: float, n: int = 4) -> float:
    h = (b - a) / n
    return h / 3 * sum((1 if i in (0, n) else 4 if i % 2 else 2) * f(a + i * h) for i in range(n + 1))


def integral(f, x0: float, x1: float, y0: float, y1: float) -> float:
    """The double integral of f(x, y) over a rectangle, by Simpson's rule each way: exact for a linear pressure times a lever arm."""
    return simpson(lambda x: simpson(lambda y: f(x, y), y0, y1), x0, x1)


def hand(s: dict, d: dict) -> dict:
    fck, fy = float(s["fck"]), float(s["fy"])
    bc, dc = s["column_width_mm"], s["column_depth_mm"]
    out: dict = {"cover": s["clear_cover_mm"] or max(50.0, {"mild": 20, "moderate": 30, "severe": 45, "very_severe": 50, "extreme": 75}[s["exposure"]])}
    p = s["p_service_kn"] * (1 + s["self_weight_pct"] / 100)
    if s["length_mm"] is None:
        if s["m_l_service_knm"] == 0 and s["m_b_service_knm"] == 0:
            area = p / s["sbc_kn_m2"] * 1e6
            # (dc + 2a)(bc + 2a) = area
            a = (-(bc + dc) + math.sqrt((bc + dc) ** 2 - 4 * (bc * dc - area))) / 4
            out["L"] = math.ceil((dc + 2 * a) / 50 - 1e-9) * 50
            out["B"] = math.ceil((bc + 2 * a) / 50 - 1e-9) * 50
            # the engine steps the projection by 25 mm: its plan may differ by a step; confirm it is no smaller
            L, B = d["L"], d["B"]
        else:
            L, B = d["L"], d["B"]
    else:
        L, B = s["length_mm"], s["width_mm"]
    Lm, Bm = L / 1000, B / 1000
    var = 6 * s["m_l_service_knm"] / (Bm * Lm * Lm) + 6 * s["m_b_service_knm"] / (Lm * Bm * Bm)
    out["q_max"], out["q_min"] = p / (Lm * Bm) + var, p / (Lm * Bm) - var
    f = s["load_factor"]
    pu, mul, mub = f * s["p_service_kn"], f * s["m_l_service_knm"], f * s["m_b_service_knm"]
    i_l, i_b = Bm * Lm ** 3 / 12, Lm * Bm ** 3 / 12

    def q_linear(x: float, y: float) -> float:  # kN/m2, x along L and y along B from the centre, m
        return pu / (Lm * Bm) + mul * x / i_l + mub * y / i_b

    corners = [q_linear(sx * Lm / 2, sy * Bm / 2) for sx in (-1, 1) for sy in (-1, 1)]
    out["qu"], out["qu_min"], out["q0"] = max(corners), min(corners), pu / (Lm * Bm)
    linear = s["pressure_for_design"] == "linear"
    if linear:
        q = q_linear
    else:
        out["qu_min"] = out["q0"] = out["qu"]

        def q(x: float, y: float) -> float:
            return out["qu"]
    D, dia, c = d["D"], d["dia"], out["cover"]
    dl, db = D - c - dia / 2, D - c - 1.5 * dia
    al, ab = (L - dc) / 2, (B - bc) / 2
    hl, hb, cl, cb = Lm / 2, Bm / 2, dc / 2000, bc / 2000
    # Cl. 34.2.3.1: the forces over the whole footing on one side of a vertical plane across it at the column face, their moment
    # about that plane; each side, the larger designed for and the lesser to be sagging
    sides_l = (integral(lambda x, y: q(x, y) * (x - cl), cl, hl, -hb, hb), integral(lambda x, y: q(x, y) * (-cl - x), -hl, -cl, -hb, hb))
    sides_b = (integral(lambda x, y: q(x, y) * (y - cb), -hl, hl, cb, hb), integral(lambda x, y: q(x, y) * (-cb - y), -hl, hl, -hb, -cb))
    out["m_l"], out["m_b"] = max(sides_l), max(sides_b)
    light = {}
    if linear and mul:
        light["L"] = min(sides_l)
    if linear and mub:
        light["B"] = min(sides_b)
    out["as_flex_l"] = steel(out["m_l"], B, dl, fck, fy)
    out["as_flex_b"] = steel(out["m_b"], L, db, fck, fy)
    rmin = 0.0015 if fy <= 250 else 0.0012
    out["as_l"] = max(out["as_flex_l"], rmin * B * D)
    out["as_b"] = max(out["as_flex_b"], rmin * L * D)
    # Cl. 34.2.4.1(a): the forces beyond d from the face, each side, the larger
    xl, yb = cl + dl / 1000, cb + db / 1000
    out["v1_l"] = max(integral(q, xl, hl, -hb, hb), integral(q, -hl, -xl, -hb, hb)) if al > dl else 0.0
    out["v1_b"] = max(integral(q, -hl, hl, yb, hb), integral(q, -hl, hl, -hb, -yb)) if ab > db else 0.0
    out["tau1_l"] = out["v1_l"] * 1e3 / (B * dl)
    out["tau1_b"] = out["v1_b"] * 1e3 / (L * db)
    out["tc_l"] = tau_c(fck, 100 * d["as_prov_l"] / (B * dl))
    out["tc_b"] = tau_c(fck, 100 * d["as_prov_b"] / (L * db))
    da = (dl + db) / 2
    out["b0"] = 2 * ((bc + da) + (dc + da))
    # the load outside the perimeter: the pressure over the whole footing less that within the perimeter, within the footing
    px, py = min((dc + da) / 2000, hl), min((bc + da) / 2000, hb)
    out["vp"] = integral(q, -hl, hl, -hb, hb) - integral(q, -px, px, -py, py)
    out["tau_p_direct"] = out["vp"] * 1e3 / (out["b0"] * da)
    # Cl. 31.3.3 and 31.6.2.2: the share 1 - 1/(1 + (2/3) sqrt(a1/a2)) of each factored moment, carried by shear varying linearly
    # about the centre of the rectangle a1 x a2 (a1 along the moment's plane), J_c in closed form; added at the corner. Only where
    # the perimeter lies within the footing.
    out["moments"] = {}
    if dc + da < L and bc + da < B:
        for name, m, a1, a2 in (("L", s["m_l_service_knm"], dc + da, bc + da), ("B", s["m_b_service_knm"], bc + da, dc + da)):
            if m:
                gamma = 1 - 1 / (1 + 2 / 3 * math.sqrt(a1 / a2))
                jc = da * a1 ** 3 / 6 + a1 * da ** 3 / 6 + da * a2 * a1 ** 2 / 2
                out["moments"][name] = {"gamma": gamma, "j": jc, "tau": gamma * f * m * 1e6 * (a1 / 2) / jc}
    out["tau_p"] = out["tau_p_direct"] + sum(v["tau"] for v in out["moments"].values())
    out["ks"] = min(0.5 + min(bc, dc) / max(bc, dc), 1.0)
    out["tau_p_allow"] = out["ks"] * 0.25 * math.sqrt(fck)
    tbd = {20: 1.2, 25: 1.4, 30: 1.5, 35: 1.7, 40: 1.9}[min(int(fck), 40)] * (1.6 if fy >= 415 else 1.0)
    out["ld"] = dia * 0.87 * fy / (4 * tbd)
    out["bearing"] = f * s["p_service_kn"] * 1e3 / (bc * dc)
    # Cl. 34.4: the similar area grows by 2 D on each side at most (frustum at 1 in 2), so sqrt(A1/A2) is that scale
    a1_l, a1_b = min(L, dc + 4 * D), min(B, bc + 4 * D)
    out["bearing_allow"] = 0.45 * fck * min(a1_l / dc, a1_b / bc, 2.0)  # similar to the column: the smaller scale governs
    out["m_light"] = light
    return out


TOL = {"as_flex_l": 3e-3, "as_flex_b": 3e-3, "as_l": 3e-3, "as_b": 3e-3, "tc_l": 0.03, "tc_b": 0.03}


def compare(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    d = res["data"]
    h = hand(s, d)
    bad, n = [], 0
    engine_moments = d.get("punching_moments", {})
    if set(engine_moments) != set(h["moments"]):
        bad.append(f"{name}: moments carried by eccentric shear, engine {sorted(engine_moments)} hand {sorted(h['moments'])}")
    engine_light, hand_light = d.get("m_light", {}), h.pop("m_light")
    if set(engine_light) != set(hand_light):
        bad.append(f"{name}: moments on the side of the lesser pressure, engine {sorted(engine_light)} hand {sorted(hand_light)}")
    for plane, hv in hand_light.items():
        n += 1
        if not abs(engine_light.get(plane, math.nan) - hv) <= 1e-4 * max(abs(hv), 1e-9) + 1e-6:
            bad.append(f"{name}: moment on the side of the lesser pressure {plane} engine {engine_light.get(plane)} hand {hv:.6g}")
        if hv < 0:
            bad.append(f"{name}: the face on the side of the lesser pressure bends upward ({hv:.1f} kN m)")
    for plane, hm in h.pop("moments").items():
        for key, hv in hm.items():
            n += 1
            ev = engine_moments.get(plane, {}).get(key, math.nan)
            if not abs(ev - hv) <= 1e-4 * max(abs(hv), 1e-9) + 1e-6:
                bad.append(f"{name}: punching moment {plane} {key} engine {ev} hand {hv:.6g}")
    for key, hv in h.items():
        if key in ("L", "B") and s["length_mm"] is None:
            continue  # checked separately against the quadratic
        n += 1
        tol = TOL.get(key, 1e-4)
        if abs(d[key] - hv) > tol * max(abs(hv), 1e-9) + 1e-6:
            bad.append(f"{name}: {key} engine {d[key]} hand {hv:.6g}")
    # the engine's result must satisfy the hand checks
    if h["q_max"] > s["sbc_kn_m2"] + 1e-6 or h["q_min"] < -1e-6:
        bad.append(f"{name}: hand pressures {h['q_max']:.1f} / {h['q_min']:.1f} outside the limits")
    if d["as_prov_l"] < h["as_l"] * (1 - 3e-3) or d["as_prov_b"] < h["as_b"] * (1 - 3e-3):
        bad.append(f"{name}: steel provided below the hand requirement")
    if not s.get("depth_mm"):
        if h["tau1_l"] > h["tc_l"] * 1.03 or h["tau1_b"] > h["tc_b"] * 1.03 or h["tau_p"] > h["tau_p_allow"] + 1e-9:
            bad.append(f"{name}: a hand shear check fails for the depth the engine chose")
        avail = min((d["L"] - s["column_depth_mm"]) / 2, (d["B"] - s["column_width_mm"]) / 2) - h["cover"]
        if d["bent_ends"]:
            # Cl. 26.2.2.1(b): a 90 degree bend is worth 8 diameters, the straight part stopping where the bend starts;
            # bends are used only when straight bars cannot develop
            r_b = (2 if s["fy"] <= 250 else 4) * d["dia"]
            if not (avail < h["ld"] <= avail - (r_b + d["dia"]) + 8 * d["dia"] + 1e-9):
                bad.append(f"{name}: bent ends reported but L_d {h['ld']:.0f} against straight {avail:.0f}")
        elif h["ld"] > avail + 1e-9:
            bad.append(f"{name}: development length {h['ld']:.0f} does not fit the projection")
    return n, bad


# Earthwork (interpretation 121), by another arrangement of the same volumes: the backfill is the ring of the levelling course's
# plan beside the footing, up to its top, and the whole plan above it to the ground, less the column there. By hand for the base
# footing founded at 1500: plan 2500 x 2350; levelling course 0.441 m3 (0.440625); excavation 2.5 x 2.35 x 1.575 = 9.253 m3;
# backfill (5.875 - 4.51) x 0.45 + 5.875 x 1.05 - 0.3 x 0.45 x 1.05 = 6.641 m3 (6.64125).
# With a working space of 300 mm and sides at 1 in 2 (EST-011, interpretation 214) the pit is 3100 x 2950 at its bottom, 1575 deep:
# 1.575 x 3.1 x 2.95 + 0.5 x 1.575^2 x (3.1 + 2.95) + 4/3 x 0.25 x 1.575^3 = 14.403 + 7.504 + 1.302 = 23.210 m3 (23.20959375); the
# backfill gains all that the pit gains, 23.210 - 9.253 = 13.956, so 20.598 m3 (20.59771875). A 100 mm course 100 mm beyond:
# 2400 x 2250, 0.540 m3; excavation 5.4 x 1.6 = 8.640 m3; backfill (5.4 - 4.51) x 0.45 + 5.4 x 1.05 - 0.14175 = 5.929 m3 (5.92875).
EARTH: list[tuple[str, dict, dict[str, float] | None]] = [
    ("base founded at 1500", dict(founding_depth_mm=1500), {"pcc_m3": 0.440625, "excavation_m3": 9.253125, "backfill_m3": 6.64125}),
    ("base, working space 300, sides 1 in 2", dict(founding_depth_mm=1500, working_space_mm=300, side_slope=0.5),
     {"pcc_m3": 0.440625, "excavation_m3": 23.20959375, "backfill_m3": 20.59771875}),
    ("base, 100 mm course 100 mm beyond", dict(founding_depth_mm=1500, pcc_thickness_mm=100, pcc_margin_mm=100),
     {"pcc_m3": 0.54, "excavation_m3": 8.64, "backfill_m3": 5.92875}),
    ("no levelling course, working space 600, sides 1 in 1", dict(founding_depth_mm=2000, pcc_thickness_mm=0, working_space_mm=600, side_slope=1.0),
     None),
    ("long footing, sides 1.5 to 1, wide course", dict(length_mm=4000, width_mm=2000, column_depth_mm=600, p_service_kn=1200, founding_depth_mm=2400,
                                                       side_slope=1.5, pcc_thickness_mm=150, pcc_margin_mm=450), None),
    ("thin course, no margin, working space only", dict(founding_depth_mm=1200, pcc_thickness_mm=50, pcc_margin_mm=0, working_space_mm=1000), None),
    ("base, no founding depth", dict(), None),
    ("long footing founded at 2400", dict(length_mm=4000, width_mm=2000, column_depth_mm=600, p_service_kn=1200, founding_depth_mm=2400), None),
    ("heavy, founded at the footing's top", dict(column_width_mm=400, column_depth_mm=400, p_service_kn=1800, sbc_kn_m2=250, founding_depth_mm=None), None),
    ("founded above its own top", dict(founding_depth_mm=300), None),
]


def earth(name: str, s: dict, res: dict, worked: dict[str, float] | None) -> tuple[int, list[str]]:
    q, d = res["quantities"], res["data"]
    L, B, D = d["L"], d["B"], d["D"]
    t, m, w, slope = dig(s)
    P = (L + 2 * m) * (B + 2 * m)
    want = {"pcc_m3": P * t / 1e9}
    Df = s.get("founding_depth_mm")
    if Df is not None and Df >= D:
        V = prismoid(L + 2 * m + 2 * w, B + 2 * m + 2 * w, Df + t, slope)
        want["excavation_m3"] = V / 1e9
        # the ring beside the footing up to its top, the plan above it to the ground less the column, and all the pit adds beyond
        # the levelling course's plan
        want["backfill_m3"] = ((P - L * B) * D + P * (Df - D) - s["column_width_mm"] * s["column_depth_mm"] * (Df - D) + V - P * (Df + t)) / 1e9
    elif "excavation_m3" in q or "backfill_m3" in q:
        return 1, [f"{name}: earthwork measured without a founding depth below the footing's top"]
    bad = [f"{name}: {k} engine {q.get(k)} hand {v:.4f}" for k, v in want.items() if q.get(k) is None or abs(q[k] - v) > 0.0005 + 1e-9]
    if worked:
        bad += [f"{name}: {k} hand {want.get(k)} worked {v}" for k, v in worked.items() if abs(want.get(k, -1) - v) > 1e-9]
    if Df is not None and Df < D and not any("founding depth" in f["message"] for f in res["sheet"]["flags"]):
        bad.append(f"{name}: no warning for a founding depth above the footing's top")
    return len(want), bad


def main() -> int:
    bad: list[str] = []
    defaults = FootingInput().model_dump()
    if defaults != BASE:
        bad.append(f"engine defaults differ from BASE: { {k: (defaults.get(k), BASE.get(k)) for k in set(defaults) | set(BASE) if defaults.get(k) != BASE.get(k)} }")
    base = design_footing(FootingInput(**BASE))
    for key, want in BASE_EXPECTED.items():
        if abs(base["data"][key] - want) > 1e-6 * max(1, abs(want)):
            bad.append(f"base: {key} engine {base['data'][key]} expected {want}")
    h = hand(BASE, base["data"])
    if (h["L"], h["B"]) != (base["data"]["L"], base["data"]["B"]):
        bad.append(f"base: plan by the quadratic {h['L']} x {h['B']}, engine {base['data']['L']} x {base['data']['B']}")
    n_base, b0 = compare("base", BASE, base)
    bad += b0
    if base["status"] != "ok":
        bad.append("base: engine reports Not OK")
    n_cases = 0
    for name, ov in CASES:
        s = dict(BASE, **ov)
        res = design_footing(FootingInput(**s))
        if res["status"] == "stopped":
            bad.append(f"{name}: stopped unexpectedly: {res['stop_message']}")
            continue
        n, b1 = compare(name, s, res)
        n_cases += n
        bad += b1
        if res["status"] != "ok":
            failed = [i["title"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check" and not i["ok"]]
            bad.append(f"{name}: engine reports Not OK: {failed}")
    n_enlarged = 0
    for name, ov in ENLARGED:
        s = dict(BASE, **ov)
        res = design_footing(FootingInput(**s))
        if res["status"] != "ok":
            bad.append(f"{name}: engine reports {res['status']}")
            continue
        n, b1 = compare(name, s, res)
        n_cases += n
        bad += b1
        d = res["data"]
        fck, fy = float(s["fck"]), float(s["fy"])
        tbd = {20: 1.2, 25: 1.4, 30: 1.5, 35: 1.7, 40: 1.9}[int(fck)] * (1.6 if fy >= 415 else 1.0)
        ld10 = 10 * 0.87 * fy / (4 * tbd)
        area = s["p_service_kn"] * (1 + s["self_weight_pct"] / 100) / s["sbc_kn_m2"] * 1e6
        bc, dc = s["column_width_mm"], s["column_depth_mm"]
        a_bearing = (-(bc + dc) + math.sqrt((bc + dc) ** 2 - 4 * (bc * dc - area))) / 4
        a_engine = min((d["L"] - dc) / 2, (d["B"] - bc) / 2)
        if a_engine <= a_bearing:
            bad.append(f"{name}: the plan was not enlarged ({d['L']} x {d['B']})")
        # compare() has confirmed that the chosen bar develops at the engine's plan
        a_less = a_engine - 25  # 50 mm less on L and B
        bent10 = a_less - 50 - ((2 if s["fy"] <= 250 else 4) * 10 + 10) + 80  # cover 50 (mild), straight to the bend, plus 8 phi
        if bent10 >= ld10:
            bad.append(f"{name}: T10 would already develop with 50 mm less ({bent10:.0f} >= {ld10:.0f}): plan not the least")
        n_enlarged += 1
    n_earth = 0
    for name, ov, worked in EARTH:
        s = dict(BASE, **ov)
        if name.endswith("the footing's top"):  # the founding depth equal to the footing's depth: nothing above it but the column
            s["founding_depth_mm"] = design_footing(FootingInput(**s))["data"]["D"]
        n, b1 = earth(name, s, design_footing(FootingInput(**s)), worked)
        n_earth += n
        bad += b1
    for name, ov, want in STOPS:
        res = design_footing(FootingInput(**dict(BASE, **ov)))
        if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
            bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_base + len(BASE_EXPECTED) + 1} results agree with the independent hand check; "
          f"{n_cases} values of {len(CASES) + n_enlarged} alternative-input cases (including {n_enlarged} enlarged plans), "
          f"{n_earth} earthwork values of {len(EARTH)} cases and {len(STOPS)} stop states correct.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
