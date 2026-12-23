#!/usr/bin/env python3
"""Independent hand check of the pile cap engine.

From the clauses of IS 456:2000 and IS 2911 (Part 1/Sec 2):2010, by a different route where one exists:

  * the piles set out from their rows and columns, the plan from the piles' extent (engine: the same rules, written apart);
  * the piles' reactions under a rigid cap as the plane R = a + b x + c y that balances the load and both moments, solved by
    Cramer's rule (engine: P/n + M x / sum x^2, which holds for the symmetric layouts);
  * the moments at the column faces by integrating the shear diagram from the face to the edge (engine: the sum of the
    reactions times their lever arms);
  * steel areas by bisection on the stress block of Cl. 38.1 (engine: Annex G-1.1(b) closed form);
  * tau_c from Table 19 written out here and interpolated (engine: its own table), and by the SP 16 closed form within 3 percent;
  * the ties from the strut's angle, T = R / tan(theta), tan(theta) = d / (|x| - a/4) (interpretation 161);
  * the share of a pile's reaction by Cl. 34.2.4.2 as min(max(1/2 + u/D_p, 0), 1), on the distance of its centre from the
    punching perimeter found by clamping (interpretation 163);
  * the arc of a pile's punching perimeter within the cap by sampling the circle (engine: the angles where it crosses the edges);
  * top bars where a face hogs (interpretation 191): the hogging moment by integrating the shear diagram from the lighter face,
    the steel by bisection, the bar size searched again from 12 mm, the shear pulling down at d from that face against Table 19
    of the top bars, and their development by the run inside the bottom bars' legs, the bend and the leg down;
  * side-face bars (Cl. 26.5.1.3; interpretation 192): 0.1 percent of a web as thick as the cap's least side up to 500 mm, by
    trying each size of 10 to 16 mm, at most 300 mm apart;
  * the depth, the bar and the layout searched again with all of the above: the engine's depth passes by hand and 50 mm less
    fails with every bar; a smaller bar fails at its depth; under "fewest piles", every layout with fewer piles fails, three in a
    triangle by its own hand check (check_pile_cap_triangle.py);
  * the earthwork with a working space and sloping sides: the prismoid in closed form (engine: Simpson's rule over the widened
    plan, EST-011).

Run:  python tests/handcheck/check_pile_cap.py
"""

from __future__ import annotations

import math
import pathlib
import sys
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from earthwork_by_hand import dig, prismoid  # noqa: E402  (earthwork by hand)

from app.modules.structural.domain.pile_cap import PileCapInput, design_pile_cap  # noqa: E402

BASE = dict(
    mark="PC1", column_width_mm=500, column_depth_mm=500, column_bar_dia_mm=20, p_service_kn=3000, m_l_service_knm=0, m_b_service_knm=0,
    load_factor=1.5, unit_weight_kn_m3=25, layout="auto", pile_dia_mm=500, pile_action="friction", pile_spacing_mm=None, safe_load_kn=1000,
    uplift_kn=0, embedment_mm=75, pile_bar_dia_mm=16, overhang_mm=150, depth_mm=None, founding_depth_mm=None, pcc_thickness_mm=75, pcc_margin_mm=150,
    working_space_mm=0, side_slope=0, fck=25, fy=415,
    exposure="moderate", clear_cover_mm=None, max_aggregate_mm=20, bar_dia_mm=None,
)

# By hand for the defaults: s = 3 x 500 = 1500; 2 x 2 piles at (+/-750, +/-750), plan 1500 + 500 + 300 = 2300 square;
# R_u = 1.5 x 3000 / 4 = 1125 kN; M at the face = 2 x 1125 x (0.75 - 0.25) = 1125 kN m. Two piles fail: (3000 + W)/2 > 1000.
BASE_EXPECTED = dict(layout="2x2", n=4, L=2300.0, B=2300.0, D=800.0, dia=20, cover=75.0)

# name, inputs, and the checks the engine must fail (and the hand check with it)
CASES: list[tuple[str, dict] | tuple[str, dict, set[str]]] = [
    ("two piles", dict(p_service_kn=1200)),
    ("three in a row", dict(p_service_kn=1500, layout="3x1")),
    ("five piles", dict(p_service_kn=3000, layout="five")),
    ("five piles by the moment", dict(column_width_mm=600, column_depth_mm=600, p_service_kn=3000, m_l_service_knm=1500)),
    ("six piles, moments both ways", dict(column_width_mm=600, column_depth_mm=750, p_service_kn=4500, m_l_service_knm=600, m_b_service_knm=250)),
    ("nine piles", dict(column_width_mm=750, column_depth_mm=750, p_service_kn=7500)),
    ("twelve piles", dict(column_width_mm=900, column_depth_mm=900, p_service_kn=9500, layout="4x3")),
    ("sixteen piles", dict(column_width_mm=1000, column_depth_mm=1000, p_service_kn=12000)),
    ("moments with uplift: the light face hogs", dict(p_service_kn=1500, m_l_service_knm=1200, uplift_kn=250, layout="2x2")),
    ("piles in tension, top bars along L", dict(p_service_kn=1200, m_l_service_knm=1200, uplift_kn=300, layout="2x2")),
    ("piles in tension both ways, top bars along L and B", dict(p_service_kn=1200, m_l_service_knm=1300, m_b_service_knm=1300, uplift_kn=600,
                                                                 safe_load_kn=1400, layout="2x2")),
    ("six piles, the light end pulled down", dict(column_width_mm=600, column_depth_mm=750, p_service_kn=2000, m_l_service_knm=2500, uplift_kn=400,
                                                  layout="3x2")),
    ("piles in tension, T16 entered", dict(p_service_kn=1200, m_l_service_knm=1200, uplift_kn=300, layout="2x2", bar_dia_mm=16)),
    ("two piles pulled apart, depth entered", dict(p_service_kn=600, m_l_service_knm=700, uplift_kn=400, layout="2x1", depth_mm=1100)),
    ("end bearing", dict(pile_action="end_bearing")),
    ("wide spacing, the ties' reach", dict(pile_spacing_mm=2000, pile_dia_mm=400, safe_load_kn=900)),
    ("Fe500 M30", dict(fy=500, fck=30)),
    ("long column", dict(column_width_mm=300, column_depth_mm=1200)),
    ("small piles", dict(p_service_kn=2000, pile_dia_mm=300, safe_load_kn=400)),
    ("fixed T25", dict(bar_dia_mm=25)),
    ("severe exposure, cover entered", dict(exposure="severe", fck=30, clear_cover_mm=90, embedment_mm=60)),
    ("bars below the pile heads", dict(clear_cover_mm=60, embedment_mm=100), {"cover_piles"}),
    ("depth entered, thin", dict(depth_mm=600)),
    ("depth entered, deep", dict(depth_mm=1200)),
]

STOPS: list[tuple[str, dict, str]] = [
    ("two piles under a moment across", dict(p_service_kn=1200, m_b_service_knm=50, layout="2x1"), "Piles in a row along L cannot resist"),
    ("too heavy for sixteen piles", dict(column_width_mm=1200, column_depth_mm=1200, p_service_kn=16000), "No layout up to 16 piles"),
    ("depth entered, far too thin", dict(depth_mm=300, p_service_kn=3000), "The depth entered needs compression steel"),
]

# Table 19, tau_c in N/mm2, as commonly published
_PT = (0.15, 0.25, 0.50, 0.75, 1.00, 1.25, 1.50, 1.75, 2.00, 2.25, 2.50, 2.75, 3.00)
_TABLE19 = {
    20: (0.28, 0.36, 0.48, 0.56, 0.62, 0.67, 0.72, 0.75, 0.79, 0.81, 0.82, 0.82, 0.82),
    25: (0.29, 0.36, 0.49, 0.57, 0.64, 0.70, 0.74, 0.78, 0.82, 0.85, 0.88, 0.90, 0.92),
    30: (0.29, 0.37, 0.50, 0.59, 0.66, 0.71, 0.76, 0.80, 0.84, 0.88, 0.91, 0.94, 0.96),
    35: (0.29, 0.37, 0.50, 0.59, 0.67, 0.73, 0.78, 0.82, 0.86, 0.90, 0.93, 0.96, 0.99),
    40: (0.30, 0.38, 0.51, 0.60, 0.68, 0.74, 0.79, 0.84, 0.88, 0.92, 0.95, 0.98, 1.01),
}
_TC_MAX = {20: 2.8, 25: 3.1, 30: 3.5, 35: 3.7, 40: 4.0}  # Table 20
_BOND = {20: 1.2, 25: 1.4, 30: 1.5, 35: 1.7, 40: 1.9}  # Cl. 26.2.1.1, plain bars in tension
_COVER = {"mild": 20, "moderate": 30, "severe": 45, "very_severe": 50, "extreme": 75}  # Table 16
_ROWS = {"2x1": (2, 1), "3x1": (3, 1), "2x2": (2, 2), "3x2": (3, 2), "3x3": (3, 3), "4x3": (4, 3), "4x4": (4, 4)}
ORDER = ("2x1", "triangle", "2x2", "five", "3x2", "3x3", "4x3", "4x4")
DIAS = (12, 16, 20, 25, 32)


def table19(fck: float, pt: float) -> float:
    row = _TABLE19[int(fck)]
    if pt <= _PT[0]:
        return row[0]
    if pt >= _PT[-1]:
        return row[-1]
    k = next(i for i in range(1, len(_PT)) if pt <= _PT[i])
    return row[k - 1] + (row[k] - row[k - 1]) * (pt - _PT[k - 1]) / (_PT[k] - _PT[k - 1])


def sp16_tau_c(fck: float, pt: float) -> float:
    pt = min(max(pt, 0.15), 3.0)
    beta = max(0.8 * fck / (6.89 * pt), 1.0)
    return 0.85 * math.sqrt(0.8 * fck) * (math.sqrt(1 + 5 * beta) - 1) / (6 * beta)


def steel(m_knm: float, b: float, d: float, fck: float, fy: float) -> float:
    """By bisection on the stress block: 0.36 f_ck b x (d - 0.42 x) = M, A_s = 0.36 f_ck b x / (0.87 f_y)."""
    if m_knm <= 0:
        return 0.0
    lo, hi = 0.0, d
    for _ in range(200):
        x = (lo + hi) / 2
        if 0.36 * fck * b * x * (d - 0.42 * x) / 1e6 < m_knm:
            lo = x
        else:
            hi = x
    return 0.36 * fck * b * x / (0.87 * fy)


def mu_lim(fck: float, fy: float, b: float, d: float) -> float:
    xm = 0.0035 / (0.0055 + 0.87 * fy / 2e5) * d
    return 0.36 * fck * b * xm * (d - 0.42 * xm) / 1e6


def ld(dia: float, fck: float, fy: float, compression: bool = False) -> float:
    tbd = _BOND[int(min(fck, 40))] * (1.6 if fy >= 415 else 1.0) * (1.25 if compression else 1.0)
    return dia * 0.87 * fy / (4 * tbd)


def layout(s: dict, key: str) -> tuple[list[tuple[float, float]], float, float, float]:
    dp, e = s["pile_dia_mm"], s["overhang_mm"]
    sp = s["pile_spacing_mm"] or math.ceil((3.0 if s["pile_action"] == "friction" else 2.5) * dp / 50 - 1e-9) * 50
    if key == "five":
        side = math.ceil(sp * math.sqrt(2) / 50 - 1e-9) * 50  # every corner at least s from the centre pile
        pts = [(x * side / 2, y * side / 2) for y in (-1, 1) for x in (-1, 1)] + [(0.0, 0.0)]
    else:
        nx, ny = _ROWS[key]
        pts = [(-(nx - 1) * sp / 2 + i * sp, -(ny - 1) * sp / 2 + j * sp) for j in range(ny) for i in range(nx)]
    ext_x = max(p[0] for p in pts) - min(p[0] for p in pts)
    ext_y = max(p[1] for p in pts) - min(p[1] for p in pts)
    L = max(ext_x + dp + 2 * e, s["column_depth_mm"] + 200)
    B = max(ext_y + dp + 2 * e, s["column_width_mm"] + 200)
    return pts, sp, L, B


def plane(pts: list[tuple[float, float]], p: float, ml: float, mb: float) -> list[float]:
    """R = a + b x + c y with sum R = P, sum R x = M_L, sum R y = M_B (kN, kN mm), by Cramer's rule."""
    n = len(pts)
    sx, sy = sum(x for x, _ in pts), sum(y for _, y in pts)
    sxx, syy, sxy = sum(x * x for x, _ in pts), sum(y * y for _, y in pts), sum(x * y for x, y in pts)
    rhs = (p, ml * 1e3, mb * 1e3)
    if syy == 0:  # one row along x: R = a + b x
        det = n * sxx - sx * sx
        a, b, c = (rhs[0] * sxx - sx * rhs[1]) / det, (n * rhs[1] - sx * rhs[0]) / det, 0.0
    else:
        m = [[n, sx, sy], [sx, sxx, sxy], [sy, sxy, syy]]

        def det3(q: list[list[float]]) -> float:
            return (q[0][0] * (q[1][1] * q[2][2] - q[1][2] * q[2][1]) - q[0][1] * (q[1][0] * q[2][2] - q[1][2] * q[2][0])
                    + q[0][2] * (q[1][0] * q[2][1] - q[1][1] * q[2][0]))

        dm = det3(m)
        sol = []
        for k in range(3):
            mk = [row[:] for row in m]
            for i in range(3):
                mk[i][k] = rhs[i]
            sol.append(det3(mk) / dm)
        a, b, c = sol
    return [a + b * x + c * y for x, y in pts]


def face_moment(rs: list[float], us: list[float], c: float) -> float:
    """Integrate the shear diagram from the face to the edge: between breakpoints the shear is the reactions of the piles beyond."""
    marks = sorted({u for u in us if u > c})
    total, prev = 0.0, c
    for m in marks:
        v = sum(r for r, u in zip(rs, us, strict=True) if u >= m)
        total += v * (m - prev)
        prev = m
    return total / 1e3  # kN m


def k_share(u: float, dp: float) -> float:
    return min(max(0.5 + u / dp, 0.0), 1.0)


def beyond(x: float, y: float, hx: float, hy: float) -> float:
    dx, dy = max(abs(x) - hx, 0.0), max(abs(y) - hy, 0.0)
    if dx == 0 and dy == 0:
        return -min(hx - abs(x), hy - abs(y))
    return math.hypot(dx, dy)


_N_ARC = 7200
_TRIG = [(math.cos((i + 0.5) * 2 * math.pi / _N_ARC), math.sin((i + 0.5) * 2 * math.pi / _N_ARC)) for i in range(_N_ARC)]


def arc(cx: float, cy: float, r: float, hl: float, hb: float) -> float:
    """The circle sampled at 7200 points: the share of them within the cap, times its circumference."""
    inside = sum(1 for co, si in _TRIG if abs(cx + r * co) <= hl and abs(cy + r * si) <= hb)
    return 2 * math.pi * r * inside / _N_ARC


def bars(as_req: float, width: float, dia: int, s_max: float, c: float) -> tuple[float, int]:
    a1 = math.pi * dia * dia / 4
    n = max(math.ceil(as_req / a1 - 1e-9), 2)
    usable = width - 2 * c - dia
    if usable / (n - 1) > s_max:
        n = math.ceil(usable / s_max - 1e-9) + 1
    return math.floor(usable / (n - 1) / 10 + 1e-9) * 10, n


def on_rows(n: int, s: float, width: float, rows: list[float], reach: float) -> list[int]:
    first = -width / 2 + (width - (n - 1) * s) / 2
    counts = [0] * len(rows)
    for i in range(n):
        p = first + i * s
        dist = [abs(p - r) for r in rows]
        k = dist.index(min(dist))
        if dist[k] <= reach + 1e-6:
            counts[k] += 1
    return counts


def cover_of(s: dict) -> float:
    return s["clear_cover_mm"] or max(s["embedment_mm"], 60.0, 50.0, _COVER[s["exposure"]])


def hand_top(s: dict, ru: list[float], spec: list[tuple], D: float, dia: int, c: float) -> dict[str, dict]:
    """Top bars of one size for every hogging face (interpretation 191), the smallest of 12 to 32 mm that passes (or the bar entered)."""
    fck, fy, dp = float(s["fck"]), float(s["fy"]), s["pile_dia_mm"]
    hog = {name: -min(face_moment(ru, along, half), face_moment(ru, [-u for u in along], half)) for name, along, half, *_ in spec}
    if all(v <= 0 for v in hog.values()):
        return {}
    first: dict[str, dict] = {}
    for td in ([s["bar_dia_mm"]] if s["bar_dia_mm"] else list(DIAS)):
        rb = (2 if fy <= 250 else 4) * td
        out: dict[str, dict] = {}
        for name, along, half, col, length, width, _under in spec:
            if hog[name] <= 0:
                continue
            under_t = 0.0 if name == "L" else float(td)
            d_t = D - c - td / 2 - under_t
            o: dict = {"dia": td, "d": d_t, "m": hog[name], "mu_lim": mu_lim(fck, fy, width, d_t), "ok": True}
            if o["m"] > o["mu_lim"]:
                o["ok"] = False
                out[name] = o
                continue
            o["as_flex"] = steel(o["m"], width, d_t, fck, fy)
            s_max = min(3 * d_t, 300.0)
            o["s"], o["n"] = bars(o["as_flex"], width, td, s_max, c)
            o["area"] = o["n"] * math.pi * td * td / 4
            # the shear diagram on the lighter side, at d from the face: the piles beyond pulling the cap down
            o["v"] = max(0.0, -min(sum(r * k_share(g * u - (half + d_t), dp) for r, u in zip(ru, along, strict=True)) for g in (1, -1)))
            o["tau"] = o["v"] * 1e3 / (width * d_t)
            o["tc"] = table19(fck, 100 * o["area"] / (width * d_t))
            o["leg"] = D - 2 * c - 2 * dia - under_t - (rb + td)
            o["room"] = (length - col) / 2 - c - dia - (rb + td) + 8 * td + o["leg"]
            o["need"] = ld(td, fck, fy) * min(o["as_flex"] / o["area"], 1.0)
            o["ok"] = (o["s"] >= 100 - 1e-9 and o["s"] - td >= max(td, s["max_aggregate_mm"] + 5) - 1e-9 and o["s"] <= s_max + 1e-9
                       and o["tau"] <= o["tc"] + 1e-12 and o["need"] <= o["room"] + 1e-9)
            out[name] = o
        if not first:
            first = out
        if all(o["ok"] for o in out.values()):
            return out
    return first


def hand_side(L: float, B: float, D: float, c: float, dia: int, top: dict[str, dict]) -> dict | None:
    """Cl. 26.5.1.3 where D > 750: each face 0.05 percent of D times a web as thick as the cap's least side, at most 500 mm."""
    if D <= 750:
        return None
    mats = 2 * top["B"]["dia"] if "B" in top else top["L"]["dia"] if "L" in top else 0.0
    low, high = c + 2 * dia, D - c - mats
    need = 0.0005 * min(500.0, L, B) * D
    options = []
    for sd in (10, 12, 16):
        a1 = math.pi * sd * sd / 4
        n = 1
        while n * a1 < need - 1e-9 or (high - low) / (n + 1) > 300 + 1e-9:
            n += 1
        options.append((n * a1, sd, n))
    area, sd, n = min(options, key=lambda o: (round(o[0], 6), o[1]))
    return {"need": need, "dia": sd, "per_face": n, "area": area, "s": (high - low) / (n + 1), "low": low, "high": high}


def hand_trial(s: dict, key: str, D: float, dia: int) -> dict:
    fck, fy = float(s["fck"]), float(s["fy"])
    bc, dc, dp = s["column_width_mm"], s["column_depth_mm"], s["pile_dia_mm"]
    c = cover_of(s)
    pts, _, L, B = layout(s, key)
    ru = [s["load_factor"] * r for r in plane(pts, s["p_service_kn"], s["m_l_service_knm"], s["m_b_service_knm"])]
    a1 = math.pi * dia * dia / 4
    rb = (2 if fy <= 250 else 4) * dia
    d_l, d_b = D - c - dia / 2, D - c - 1.5 * dia
    h: dict = {"D": D, "dia": dia, "d_l": d_l, "d_b": d_b, "ok": True, "fail": []}

    def fail(why: str) -> None:
        h["ok"] = False
        h["fail"].append(why)

    for name, along, across, half, col, length, width, d, under in (
            ("L", [p[0] for p in pts], [p[1] for p in pts], dc / 2, dc, L, B, d_l, 0.0),
            ("B", [p[1] for p in pts], [p[0] for p in pts], bc / 2, bc, B, L, d_b, float(dia))):
        sides = [face_moment(ru, along, half), face_moment(ru, [-u for u in along], half)]
        m = max(sides)
        o: dict = {"m": m, "m_light": min(sides), "mu_lim": mu_lim(fck, fy, width, d)}
        if m > o["mu_lim"]:
            fail(f"compression steel {name}")
            h[name] = o
            continue
        o["as_flex"] = steel(m, width, d, fck, fy)
        o["as_min"] = (0.0015 if fy <= 250 else 0.0012) * width * D
        rows: dict[float, float] = {}
        if key in ("2x1", "2x2"):
            for r, u, v in zip(ru, along, across, strict=True):
                arm = abs(u) - col / 4
                if arm > 0 and r > 0:
                    tan = d / arm
                    rows[round(v, 6)] = max(rows.get(round(v, 6), 0.0), r * 1e3 / tan)
        lines = sorted(rows)
        o["as_tie"] = sum(rows.values()) / (0.87 * fy)
        o["as_req"] = max(o["as_flex"], o["as_min"], o["as_tie"])
        s_max = min(3 * d, 300.0)
        sp, n = bars(o["as_req"], width, dia, s_max, c)
        usable = width - 2 * c - dia
        counts = on_rows(n, sp, width, lines, 1.5 * dp) if lines else []
        while lines and any(k * a1 * 0.87 * fy < rows[v] - 1e-6 for k, v in zip(counts, lines, strict=True)) and sp > 50:
            n += 1
            sp = math.floor(usable / (n - 1) / 10 + 1e-9) * 10
            counts = on_rows(n, sp, width, lines, 1.5 * dp)
        area = n * a1
        o.update(n=n, s=sp, area=area, ties=[(v, rows[v], k) for v, k in zip(lines, counts, strict=True)])
        if sp < 100 - 1e-9 or sp - dia < max(dia, s["max_aggregate_mm"] + 5) - 1e-9 or sp > s_max + 1e-9:
            fail(f"spacing {name}")
        for _v, t, k in o["ties"]:
            if k * a1 * 0.87 * fy < t - 1e-6:
                fail(f"tie {name}")
        o["v_d"] = max(0.0, max(sum(r * k_share(g * u - (half + d), dp) for r, u in zip(ru, along, strict=True)) for g in (1, -1)))
        o["v_face"] = max(0.0, max(sum(r * k_share(g * u - half, dp) for r, u in zip(ru, along, strict=True)) for g in (1, -1)))
        o["tau_d"], o["tau_face"] = o["v_d"] * 1e3 / (width * d), o["v_face"] * 1e3 / (width * d)
        o["tc_d"] = table19(fck, 100 * area / (width * d))
        o["tc_sp16"] = sp16_tau_c(fck, 100 * area / (width * d))
        if o["tau_d"] > o["tc_d"] + 1e-12:
            fail(f"one-way shear {name}")
        if o["tau_face"] > _TC_MAX[int(fck)] + 1e-12:
            fail(f"shear at the face {name}")
        leg = D - 2 * c - under - (rb + dia)
        o["leg"] = leg
        o["need"] = ld(dia, fck, fy) * min(o["as_flex"] / area, 1.0)
        o["room"] = (length - col) / 2 - c - (rb + dia) + 8 * dia + leg
        if o["need"] > o["room"] + 1e-9:
            fail(f"development at the face {name}")
        room_tie = length / 2 - max(abs(u) for u in along) - c - (rb + dia) + 8 * dia + leg
        o["tie_needs"] = [(ld(dia, fck, fy) * min(t / (0.87 * fy * k * a1), 1.0) if k else math.inf, room_tie) for _, t, k in o["ties"]]
        if any(nd > rm + 1e-9 for nd, rm in o["tie_needs"]):
            fail(f"development of the tie {name}")
        h[name] = o
    if not h["ok"] and any(f.startswith("compression") for f in h["fail"]):
        return h
    spec = [("L", [p[0] for p in pts], dc / 2, dc, L, B, 0.0), ("B", [p[1] for p in pts], bc / 2, bc, B, L, float(dia))]
    h["top"] = hand_top(s, ru, spec, D, dia, c)
    for name, o in h["top"].items():
        if not o["ok"]:
            fail(f"top bars {name}")
    h["side"] = hand_side(L, B, D, c, dia, h["top"])
    # punching round the column, the perimeter cut at the cap's edges
    dm = (d_l + d_b) / 2
    a1p, a2p = dc + dm, bc + dm
    inside = a1p / 2 < L / 2 - 1e-9 and a2p / 2 < B / 2 - 1e-9
    b0 = (2 * min(a2p, B) if a1p / 2 < L / 2 - 1e-9 else 0) + (2 * min(a1p, L) if a2p / 2 < B / 2 - 1e-9 else 0)
    vp = max(0.0, sum(r * k_share(beyond(x, y, a1p / 2, a2p / 2), dp) for r, (x, y) in zip(ru, pts, strict=True)))
    h.update(b0=b0, vp=vp, inside=inside, d_p=dm)
    if b0:
        tau = vp * 1e3 / (b0 * dm)
        if inside:
            for m_s, aa1, aa2 in ((s["m_l_service_knm"], a1p, a2p), (s["m_b_service_knm"], a2p, a1p)):
                if m_s:
                    gamma = 1 - 1 / (1 + (2 / 3) * math.sqrt(aa1 / aa2))
                    jc = dm * aa1 ** 3 / 6 + aa1 * dm ** 3 / 6 + dm * aa2 * aa1 ** 2 / 2
                    tau += gamma * s["load_factor"] * m_s * 1e6 * (aa1 / 2) / jc
        h["tau_p"] = tau
        h["allow_p"] = min(0.5 + min(bc, dc) / max(bc, dc), 1.0) * 0.25 * math.sqrt(fck)
        if tau > h["allow_p"] + 1e-12:
            fail("punching round the column")
    rp = (dp + dm) / 2
    taus = [r * 1e3 / (arc(x, y, rp, L / 2, B / 2) * dm) for r, (x, y) in zip(ru, pts, strict=True)]
    h["pile_tau"] = max(taus)
    if h["pile_tau"] > 0.25 * math.sqrt(fck) + 1e-12:
        fail("punching round a pile")
    h["room_col"] = D - c - 2 * dia
    h["room_pile"] = D - s["embedment_mm"] - c
    if ld(s["column_bar_dia_mm"], fck, fy, True) > h["room_col"] + 1e-9:
        fail("column bars")
    if ld(s["pile_bar_dia_mm"], fck, fy) > h["room_pile"] + 1e-9:
        fail("pile bars")
    if D - s["embedment_mm"] < 300 - 1e-9:
        fail("edge")
    return h


def hand_depth(s: dict, key: str) -> dict | None:
    dias = [s["bar_dia_mm"]] if s["bar_dia_mm"] else list(DIAS)
    D = math.ceil((s["embedment_mm"] + 300) / 50 - 1e-9) * 50
    while D <= 3000:
        for dia in dias:
            h = hand_trial(s, key, D, dia)
            if h["ok"]:
                return h
        D += 50
    return None


def carries(s: dict, key: str, D: float) -> tuple[bool, list[float], float]:
    pts, _, L, B = layout(s, key)
    w = s["unit_weight_kn_m3"] * L * B * D / 1e9
    rs = plane(pts, s["p_service_kn"] + w, s["m_l_service_knm"], s["m_b_service_knm"])
    return max(rs) <= s["safe_load_kn"] + 1e-9 and min(rs) >= -s["uplift_kn"] - 1e-9, rs, w


def compare(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    d = res["data"]
    key = d["layout"]
    bad: list[str] = []
    n = 0

    def same(what: str, ev: float, hv: float, tol: float = 1e-4) -> None:
        nonlocal n
        n += 1
        if not (abs(ev - hv) <= tol * max(abs(hv), 1e-9) + 1e-6):
            bad.append(f"{name}: {what} engine {ev} hand {hv:.6g}")

    pts, sp, L, B = layout(s, key)
    same("L", d["L"], L)
    same("B", d["B"], B)
    same("spacing", d["spacing"], sp)
    same("piles", d["n"], len(pts))
    for p, (x, y) in zip(d["piles"], pts, strict=True):
        same("pile x", p["x"], x)
        same("pile y", p["y"], y)
    ok, rs, w = carries(s, key, d["D"])
    same("own weight", d["own_weight"], w)
    for p, r in zip(d["piles"], rs, strict=True):
        same("service reaction", p["r"], r)
    ru = [s["load_factor"] * r for r in plane(pts, s["p_service_kn"], s["m_l_service_knm"], s["m_b_service_knm"])]
    for p, r in zip(d["piles"], ru, strict=True):
        same("factored reaction", p["r_u"], r)
    h = hand_trial(s, key, d["D"], d["dia"])
    same("cover", d["cover"], cover_of(s))
    for name_ in ("L", "B"):
        e, o = d["directions"][name_], h[name_]
        for k in ("m", "m_light", "mu_lim"):
            same(f"{k} {name_}", e[k], o[k])
        if "as_flex" not in o:
            continue
        for k, tol in (("as_flex", 3e-3), ("as_min", 1e-4), ("as_tie", 1e-4), ("as_req", 3e-3), ("n", 0), ("s", 0), ("area", 1e-4), ("v_d", 1e-4),
                       ("tau_d", 1e-4), ("v_face", 1e-4), ("tau_face", 1e-4), ("tc_d", 1e-3), ("need", 3e-3), ("room", 1e-4), ("leg", 1e-4)):
            same(f"{k} {name_}", e[k], o[k], tol)
        if abs(e["tc_d"] - o["tc_sp16"]) > 0.03 * o["tc_sp16"]:
            bad.append(f"{name}: tau_c {name_} engine {e['tc_d']} against SP 16 {o['tc_sp16']:.4f}")
        if len(e["ties"]) != len(o["ties"]):
            bad.append(f"{name}: ties {name_} engine {len(e['ties'])} hand {len(o['ties'])}")
        for et, (v, t, k), (nd, rm) in zip(e["ties"], o["ties"], o["tie_needs"], strict=True):
            same(f"tie position {name_}", et["at"], v)
            same(f"tie {name_}", et["t"], t / 1e3)
            same(f"tie bars {name_}", et["bars"], k, 0)
            same(f"tie development {name_}", et["need"], nd, 3e-3)
            same(f"tie room {name_}", et["room"], rm)
        ht = h.get("top", {}).get(name_)
        if (e["top"] is None) != (ht is None):
            bad.append(f"{name}: top bars {name_} engine {e['top']} hand {ht}")
        elif ht is not None and "as_flex" in ht:
            for k, tol in (("dia", 0), ("d", 1e-4), ("m", 1e-4), ("mu_lim", 1e-4), ("as_flex", 3e-3), ("n", 0), ("s", 0), ("area", 1e-4), ("v", 1e-4),
                           ("tau", 1e-4), ("tc", 1e-3), ("need", 3e-3), ("room", 1e-4), ("leg", 1e-4)):
                same(f"top {k} {name_}", e["top"][k], ht[k], tol)
    if "side" in h:
        es, hs = d["side"], h["side"]
        if (es is None) != (hs is None):
            bad.append(f"{name}: side-face bars engine {es} hand {hs}")
        elif hs is not None:
            for k, tol in (("need", 1e-4), ("dia", 0), ("per_face", 0), ("area", 1e-4), ("s", 1e-4), ("low", 1e-4), ("high", 1e-4)):
                same(f"side {k}", es[k], hs[k], tol)
    if "b0" in h:
        if h["b0"]:
            same("punching b0", d["b0"], h["b0"])
            same("punching tau", d["tau_p"], h["tau_p"])
            same("punching allowable", d["tau_p_allow"], h["allow_p"])
        same("punching load", d["vp"], h["vp"])
        same("pile punching tau", d["pile_punching"]["tau"], h["pile_tau"], 2e-3)
        same("room for the column bars", d["room_col"], h["room_col"])
        same("room for the pile bars", d["room_pile"], h["room_pile"])
    fck, fy = float(s["fck"]), float(s["fy"])
    same("L_d", d["ld"], ld(d["dia"], fck, fy))
    same("L_d,c", d["ld_col"], ld(s["column_bar_dia_mm"], fck, fy, True))
    same("L_d,p", d["ld_pile"], ld(s["pile_bar_dia_mm"], fck, fy))
    ratio = min(L / s["column_depth_mm"], B / s["column_width_mm"], 1 + 4 * d["D"] / max(s["column_width_mm"], s["column_depth_mm"]), 2)
    same("bearing", d["bearing_allow"], 0.45 * fck * ratio)

    # the search: the engine's section passes by hand (unless the depth was entered); 50 mm less fails with every bar; a smaller
    # bar fails at the engine's depth; under "fewest piles", every layout with fewer piles fails
    if not s["depth_mm"]:
        if not h["ok"]:
            bad.append(f"{name}: the engine's section fails by hand: {h['fail']}")
        dias = [s["bar_dia_mm"]] if s["bar_dia_mm"] else list(DIAS)
        least = math.ceil((s["embedment_mm"] + 300) / 50 - 1e-9) * 50
        if d["D"] - 50 >= least:
            for dia in dias:
                n += 1
                if hand_trial(s, key, d["D"] - 50, dia)["ok"]:
                    bad.append(f"{name}: {d['D'] - 50:.0f} deep with T{dia} passes by hand")
        for dia in dias:
            if dia < d["dia"]:
                n += 1
                if hand_trial(s, key, d["D"], dia)["ok"]:
                    bad.append(f"{name}: T{dia} passes by hand at {d['D']:.0f}")
        if s["layout"] == "auto":
            for k in ORDER[:ORDER.index(key)]:
                n += 1
                if k == "triangle":  # by its own hand check (STR-050); passed by where a pile would be in tension
                    import check_pile_cap_triangle as tri_hand

                    least = math.ceil((s["embedment_mm"] + 300) / 50 - 1e-9) * 50
                    if tri_hand.in_tension(s) or not tri_hand.carries(s, least)[0]:
                        continue
                    ht = tri_hand.hand_depth(s)
                    if ht is not None and tri_hand.carries(s, ht["D"])[0]:
                        bad.append(f"{name}: three piles in a triangle carry the load by hand at {ht['D']:.0f}")
                    continue
                pk, _, _, _ = layout(s, k)
                if s["m_b_service_knm"] and all(y == 0 for _, y in pk):
                    continue
                hk = hand_depth(s, k)
                if hk is not None and carries(s, k, hk["D"])[0]:
                    bad.append(f"{name}: layout {k} carries the load by hand at {hk['D']:.0f}")
        if not ok:
            bad.append(f"{name}: the piles do not carry the load by hand")
    return n, bad


# Earthwork (interpretation 121) for the defaults founded at 1500: plan 2300 x 2300 x 800; levelling course 2.6 x 2.6 x 0.075 =
# 0.507 m3; excavation 2.6 x 2.6 x 1.575 = 10.647 m3; backfill 10.647 - 0.507 - 4.232 - 0.5 x 0.5 x 0.7 = 5.733 m3. With a working
# space of 300 mm and sides at 1 in 2 (EST-011): the pit 3200 square at its bottom, 1575 deep, 1.575 x 3.2^2 + 0.5 x 1.575^2 x 6.4
# + 4/3 x 0.25 x 1.575^3 = 16.128 + 7.938 + 1.302 = 25.368 m3; backfill 25.368 - 0.507 - 4.232 - 0.175 = 20.454 m3.
EARTH: list[tuple[str, dict, dict[str, float] | None]] = [
    ("base founded at 1500", dict(founding_depth_mm=1500), {"pcc_m3": 0.507, "excavation_m3": 10.647, "backfill_m3": 5.733}),
    ("base, working space 300, sides 1 in 2", dict(founding_depth_mm=1500, working_space_mm=300, side_slope=0.5),
     {"pcc_m3": 0.507, "excavation_m3": 25.368, "backfill_m3": 20.454}),
    ("no levelling course, sides 1 in 1", dict(founding_depth_mm=2000, pcc_thickness_mm=0, side_slope=1.0), None),
    ("2 x 3 piles, 100 mm course 300 beyond, working space 600", dict(p_service_kn=5000, founding_depth_mm=2500, pcc_thickness_mm=100,
                                                                      pcc_margin_mm=300, working_space_mm=600, side_slope=0.75), None),
    ("base, no founding depth", dict(), None),
    ("top bars both ways, side-face bars", dict(p_service_kn=1200, m_l_service_knm=1300, m_b_service_knm=1300, uplift_kn=600, safe_load_kn=1400,
                                                layout="2x2"), None),
    ("founded above its own top", dict(founding_depth_mm=500), None),
]


def earth(name: str, s: dict, res: dict, worked: dict[str, float] | None) -> tuple[int, list[str]]:
    q, d = res["quantities"], res["data"]
    L, B, D = d["L"], d["B"], d["D"]
    t, m, w, slope = dig(s)
    P = (L + 2 * m) * (B + 2 * m)
    want = {"pcc_m3": P * t / 1e9, "concrete_m3": L * B * D / 1e9, "formwork_m2": 2 * (L + B) * D / 1e6}
    Df = s.get("founding_depth_mm")
    if Df is not None and Df >= D:
        want["excavation_m3"] = prismoid(L + 2 * m + 2 * w, B + 2 * m + 2 * w, Df + t, slope) / 1e9
        want["backfill_m3"] = want["excavation_m3"] - want["pcc_m3"] - want["concrete_m3"] - s["column_width_mm"] * s["column_depth_mm"] * (Df - D) / 1e9
    elif "excavation_m3" in q or "backfill_m3" in q:
        return 1, [f"{name}: earthwork measured without a founding depth below the cap's top"]
    bad = [f"{name}: {k} engine {q.get(k)} hand {v:.4f}" for k, v in want.items() if q.get(k) is None or abs(q[k] - v) > 0.0005 + 1e-9]
    if worked:
        bad += [f"{name}: {k} hand {want.get(k):.4f} worked {v}" for k, v in worked.items() if abs(want.get(k, -1) - v) > 0.0005]
    if Df is not None and Df < D and not any("founding depth" in f["message"] for f in res["sheet"]["flags"]):
        bad.append(f"{name}: no warning for a founding depth above the cap's top")
    # the schedule: bent up (or down) at both ends, A + 2 B - 4 phi, rounded up to 5 mm; the top bars inside the bottom bars' legs,
    # their legs down to the bottom mats; the side-face bars straight between the legs, two faces each way
    dia, c = d["dia"], d["cover"]
    tops = {k: d["directions"][k]["top"] for k in "LB" if d["directions"][k]["top"]}
    td = next(iter(tops.values()))["dia"] if tops else 0
    want_items = [(L - 2 * c, D - 2 * c, d["directions"]["L"]["n"], dia), (B - 2 * c, D - 2 * c - dia, d["directions"]["B"]["n"], dia)]
    if "L" in tops:
        want_items.append((L - 2 * c - 2 * dia, D - 2 * c - 2 * dia, tops["L"]["n"], td))
    if "B" in tops:
        want_items.append((B - 2 * c - 2 * dia, D - 2 * c - 2 * dia - td, tops["B"]["n"], td))
    if d["side"]:
        want_items += [(side - 2 * c - 2 * dia, None, 2 * d["side"]["per_face"], d["side"]["dia"]) for side in (L, B)]
    if len(want_items) != len(res["bbs"]["items"]):
        bad.append(f"{name}: schedule has {len(res['bbs']['items'])} items, hand {len(want_items)}")
    for item, (run, leg, count, bar) in zip(res["bbs"]["items"], want_items, strict=False):
        cut = math.ceil((run + 2 * leg - 4 * bar if leg is not None else run) / 5 - 1e-9) * 5
        if item["cutting_length_mm"] != cut or item["count"] != count or item["dia"] != bar:
            bad.append(f"{name}: schedule {item['mark']} engine {item['count']} T{item['dia']} x {item['cutting_length_mm']} hand {count} T{bar} x {cut}")
    weight = sum(item["count"] * item["cutting_length_mm"] / 1000 * math.pi * item["dia"] ** 2 / 4 * 7850e-6 for item in res["bbs"]["items"])
    if abs(res["quantities"]["steel_kg"] - weight) > 0.06 + 1e-9:
        bad.append(f"{name}: steel engine {res['quantities']['steel_kg']} hand {weight:.2f}")
    return len(want) + len(want_items) + 1, bad


PC = "app.modules.structural.domain.pile_cap"
FAULTS = [
    ("the piles shared by their centres alone, not Cl. 34.2.4.2", f"{PC}.share", lambda u, dp: 1.0 if u > 0 else 0.0, "base"),
    ("every bar counted in the ties", f"{PC}.TIE_REACH", 100.0, "wide spacing, the ties' reach"),
    ("the whole circle round a corner pile", f"{PC}.arc_within", lambda cx, cy, r, hl, hb: 2 * math.pi * r, "base"),
    ("the moments left out of the reactions", f"{PC}.reactions", lambda lay, p, ml, mb: [p / lay.n] * lay.n, "six piles, moments both ways"),
    ("bottom bars only, as engine 1.0.0: no top bars where a face hogs", f"{PC}.hogging", lambda sides: 0.0, "piles in tension, top bars along L"),
    ("the side-face bars from the cap's whole width", f"{PC}.SIDE_STRIP", 1e9, "base"),
]


def main() -> int:
    bad: list[str] = []
    defaults = PileCapInput().model_dump()
    if defaults != BASE:
        bad.append(f"engine defaults differ from BASE: { {k: (defaults.get(k), BASE.get(k)) for k in set(defaults) | set(BASE) if defaults.get(k) != BASE.get(k)} }")
    base = design_pile_cap(PileCapInput(**BASE))
    for key, want in BASE_EXPECTED.items():
        if base["data"].get(key) != want:
            bad.append(f"base: {key} engine {base['data'].get(key)} expected {want}")
    n_base, b0 = compare("base", BASE, base)
    bad += b0
    if base["status"] != "ok":
        bad.append("base: engine reports Not OK")
    n_cases = 0
    for name, ov, *expect in CASES:
        must_fail = expect[0] if expect else set()
        s = dict(BASE, **ov)
        res = design_pile_cap(PileCapInput(**s))
        if res["status"] == "stopped":
            bad.append(f"{name}: stopped unexpectedly: {res['stop_message']}")
            continue
        n, b1 = compare(name, s, res)
        n_cases += n
        bad += b1
        failed = [i["id"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check" and not i["ok"]]
        if s["depth_mm"]:
            h = hand_trial(s, res["data"]["layout"], s["depth_mm"], res["data"]["dia"])
            if (res["status"] == "ok") != h["ok"]:
                bad.append(f"{name}: engine {res['status']} {failed}, hand {h['fail']}")
        elif set(failed) != must_fail:
            bad.append(f"{name}: engine fails {failed}, expected {sorted(must_fail)}")
        if ("hogs" in name or "tension" in name or "pulled" in name) and not any(res["data"]["directions"][k]["top"] for k in "LB"):
            bad.append(f"{name}: no top bars")
    n_earth = 0
    for name, ov, worked in EARTH:
        s = dict(BASE, **ov)
        n, b1 = earth(name, s, design_pile_cap(PileCapInput(**s)), worked)
        n_earth += n
        bad += b1
    for name, ov, want in STOPS:
        res = design_pile_cap(PileCapInput(**dict(BASE, **ov)))
        if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
            bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
    caught = 0
    for label, target, replacement, case in FAULTS:
        s = dict(BASE, **(next(c[1] for c in CASES if c[0] == case) if case != "base" else {}))
        with mock.patch(target, replacement):
            res = design_pile_cap(PileCapInput(**s))
        _, b = compare(label, s, res) if res["status"] != "stopped" else (0, ["stopped"])
        if b:
            caught += 1
        else:
            bad.append(f"faulty engine not caught: {label}")
    from app.modules.structural.domain import pile_cap
    assert pile_cap.TIE_REACH == 1.5  # the patches are undone
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_base + len(BASE_EXPECTED)} results agree with the independent hand check; {n_cases} values of {len(CASES)} alternative-input "
          f"cases, {n_earth} take-off values of {len(EARTH)} cases and {len(STOPS)} stop states correct; {caught} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
