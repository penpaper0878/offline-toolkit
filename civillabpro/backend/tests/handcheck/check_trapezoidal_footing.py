#!/usr/bin/env python3
"""Independent hand check of the trapezoidal footing engine.

From the clauses of IS 456:2000, by a different route where one exists:

  * plan: the resultant by moments about the left end; the widths from the area and the centroid; the area, centroid and
    second moment of the trapezoid as a rectangle of the narrower width and a triangle, by parallel axes (engine: the closed
    forms of a trapezoid); the wider end checked as the least that passes;
  * statics: each column a point load at its centre, the shear and moment of the line load q(x) B(x) by Simpson's rule (exact for
    it: the line load is quadratic, its moment cubic), the greatest hogging where the shear is nil by bisection (engine: closed-form
    integrals of the line load, each column's load spread over its depth, a scan and bisection); outside the columns the two agree;
  * steel areas: the stress block of Cl. 38.1 by bisection (engine: Annex G-1.1(b) closed form); tau_c: the SP 16 closed form;
  * fanned bars: their number from the area along the axis and the spacing at each end; bands, one-way shear, punching (by
    cases), development at the stress of each section, bearing: recomputed line by line;
  * the moment about each punching outline's centroid and the share carried by eccentric shear (1.1.0, STR-049): the outline
    as the rectangles' sides less what lies within another, J_c from its definition by Simpson's rule (punching_by_hand.py;
    engine: the strips' pieces, J_c in closed form);
  * schedule and take-off: each set of varying bars from the width at the mean of its places (the width is linear), the fanned
    bars by the series for their length; concrete, formwork and the levelling course from the plan; the excavation on the
    levelling course's rectangle, (L + 2 m) by the mean width + 2 m, with a working space and sloping sides by the prismoid in
    closed form (engine: Simpson's rule over the widened plan, EST-011).

A trapezoid of equal ends is the rectangular combined footing, whose engine is hand-checked on its own: the two engines are run on
that footing's worked plan and must agree on every value.

Run:  python tests/handcheck/check_trapezoidal_footing.py
"""

from __future__ import annotations

import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from app.modules.structural.domain.trapezoidal_footing import TrapezoidalFootingInput, design_trapezoidal_footing  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from earthwork_by_hand import dig, prismoid  # noqa: E402  (earthwork by hand)
from punching_by_hand import moments_by_hand  # noqa: E402  (punching outlines by hand)

BASE = dict(
    mark="TF1", column1_width_mm=450, column1_depth_mm=450, p1_service_kn=1200, m1_service_knm=0, column2_width_mm=400, column2_depth_mm=400,
    p2_service_kn=900, m2_service_knm=0, spacing_mm=4500, load_factor=1.5, self_weight_pct=10, sbc_kn_m2=200, founding_depth_mm=None,
    pcc_thickness_mm=75, pcc_margin_mm=150, working_space_mm=0, side_slope=0, left_end_mm=None, length_mm=None, width_left_mm=None, width_right_mm=None, depth_mm=None,
    fck=25, fy=415, exposure="moderate", clear_cover_mm=None, max_aggregate_mm=20, bar_dia_mm=None,
)

# By hand. x_r = 900 x 4500 / 2100 = 1928.57 mm from column 1, whose face is on the property line: a = 225, x_R = 2153.57 mm. A
# rectangle centred on it would be 4307 mm long, short of column 2's outer face at 225 + 4500 + 200 = 4925 mm: L = 4925.
# A = 2310 / 200 = 11.55 m2, so B_1 + B_2 = 2 x 11.55 / 4.925 = 4.6904 m, and B_2 share = 3 x 2153.57 / 4925 - 1 = 0.31182:
# B_1 = 3227.8, B_2 = 1462.6 mm. In 50 mm steps: 3250 with 3250 x 0.31182/0.68818 = 1472.6, to 1450. As a rectangle 4925 x 1450
# and a triangle 4925 x 1800 / 2: A = 7.1413 + 4.4325 = 11.5738 m2, x_c = (7.1413 x 2.4625 + 4.4325 x 1.6417) / 11.5738 = 2.1481 m,
# e = 2.1536 - 2.1481 = 5.5 mm toward the narrow end; I = 7.1413 x 4.925^2/12 + 7.1413 x 0.3144^2 + 1.8 x 4.925^3/36 + 4.4325 x
# 0.5064^2 = 14.435 + 0.706 + 5.973 + 1.137 = 22.25 m4; q at the right end = 2310/11.5738 + 2100 x 0.0055 x 2.777/22.25 = 199.6 +
# 1.4 = 201.0 > 200. So 3300 with 3300 x 0.45311 = 1495.3, to 1500: A = 11.82 m2, x_c = 4.925 x 6300 / 14400 = 2.15469 m, e = -1.12 mm
# (toward the wide end), I = 4.925^3 x 32.94 / 172.8 = 22.772 m4, and at the left end q_max = 195.43 + 2100 x 0.00112 x 2.15469 / 22.772
# = 195.65 kN/m2.
BASE_EXPECTED = dict(a=225.0, L=4925.0, B1=3300.0, B2=1500.0, cover=50.0, x_r=900 * 4500 / 2100)
WORKED = dict(area=11.82, q_max=195.65)

CASES: list[tuple[str, dict]] = [
    ("property line set back from column 1", dict(left_end_mm=400)),
    ("both ends fixed, a longer length", dict(length_mm=5150)),
    ("column moments along", dict(m1_service_knm=60, m2_service_knm=-30)),
    ("column moment pushing the resultant toward column 2", dict(m1_service_knm=150, m2_service_knm=100)),
    ("Fe500 M30", dict(fy=500, fck=30)),
    ("weak soil", dict(sbc_kn_m2=120)),
    ("strong soil", dict(sbc_kn_m2=350)),
    ("a steep taper", dict(p1_service_kn=1300, p2_service_kn=800)),
    ("widened for the bars", dict(p1_service_kn=1300, p2_service_kn=800, spacing_mm=6000)),
    ("widths and depth entered", dict(width_left_mm=3400, width_right_mm=1500, depth_mm=1100)),
    ("oblong columns", dict(column1_width_mm=350, column1_depth_mm=600, column2_width_mm=500, column2_depth_mm=300)),
    ("wide spacing", dict(spacing_mm=6000, p2_service_kn=1100, p1_service_kn=1500)),
    ("columns close, punching zones merge", dict(spacing_mm=1400, column1_width_mm=700, column1_depth_mm=700, column2_width_mm=700,
                                                 column2_depth_mm=700, p1_service_kn=1100, p2_service_kn=800, sbc_kn_m2=400)),
    ("wider at column 2, both ends fixed", dict(p1_service_kn=900, p2_service_kn=1300, length_mm=4925, fck=30)),
    ("one bar size", dict(bar_dia_mm=16)),
    ("severe exposure, cover 75", dict(exposure="severe", clear_cover_mm=75, fck=30)),
    ("a nib shorter than the cover past column 2", dict(length_mm=4960)),
    ("light load factor", dict(load_factor=1.2)),
    ("Fe250", dict(fy=250, fck=20, exposure="mild")),
    ("the narrow end held by the columns", dict(p1_service_kn=1300, p2_service_kn=800, column2_width_mm=700, sbc_kn_m2=300)),
    ("heavy loads", dict(p1_service_kn=3000, p2_service_kn=2000, column1_width_mm=600, column1_depth_mm=600, column2_width_mm=550,
                         column2_depth_mm=550, sbc_kn_m2=300, spacing_mm=5000, fck=30)),
]

STOPS: list[tuple[str, dict, str]] = [
    ("depth entered needing compression steel", dict(depth_mm=400), "The depth entered needs compression steel"),
    ("widths and depth entered too small for the bars across", dict(width_left_mm=1400, width_right_mm=1200, column1_width_mm=600,
                                                                   column2_width_mm=500, p1_service_kn=3000, p2_service_kn=2000, depth_mm=500),
     "The bars across cannot be developed beyond the column faces, even with end bends (Cl. 26.2.1): enter larger widths or a greater depth"),
    ("a taper too steep for the bars", dict(p1_service_kn=1350, p2_service_kn=800),
     "The bars across cannot be developed beyond the column faces, even with end bends (Cl. 26.2.1), or the bars along cannot pass the "
     "narrow end"),
]

REFUSED: list[tuple[str, dict, str]] = [
    ("a centred rectangle reaches column 2", dict(p1_service_kn=900, p2_service_kn=1200), "A rectangle centred on the loads reaches past column 2"),
    ("resultant within a third of the length", dict(p1_service_kn=1800, p2_service_kn=600), "The resultant of the loads is"),
    ("one width only", dict(width_left_mm=3000), "Enter both widths, or neither"),
    ("length short of column 2", dict(length_mm=4800), "The length entered does not reach past column 2"),
    ("columns too close", dict(spacing_mm=700), "The columns must stand at least"),
]


def steel(m_knm: float, b: float, d: float, fck: float, fy: float) -> float:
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


def m_lim(b: float, d: float, fck: float, fy: float) -> float:
    xu = {250: 0.53, 415: 0.48, 500: 0.46, 550: 0.44}[int(fy)] * d
    return 0.36 * fck * b * xu * (d - 0.42 * xu) / 1e6


def tau_c(fck: float, pt: float) -> float:
    pt = min(max(pt, 0.15), 3.0)
    fc = min(fck, 40)
    beta = max(0.8 * fc / (6.89 * pt), 1.0)
    return 0.85 * math.sqrt(0.8 * fc) * (math.sqrt(1 + 5 * beta) - 1) / (6 * beta)


def l_d(dia: float, fck: float, fy: float) -> float:
    tbd = {20: 1.2, 25: 1.4, 30: 1.5, 35: 1.7, 40: 1.9}[min(int(fck), 40)] * (1.6 if fy >= 415 else 1.0)
    return dia * 0.87 * fy / (4 * tbd)


def props(L: float, B1: float, B2: float) -> tuple[float, float, float]:
    """(area m2, centroid from the left end m, second moment m4) as a rectangle of the narrower width and a triangle, by parallel axes."""
    Lm, bn, bw = L / 1000, min(B1, B2) / 1000, max(B1, B2) / 1000
    ar, xr, ir = bn * Lm, Lm / 2, bn * Lm ** 3 / 12
    at = (bw - bn) * Lm / 2
    xt = Lm / 3 if B1 >= B2 else 2 * Lm / 3  # the triangle's centroid, a third from its base at the wider end
    it = (bw - bn) * Lm ** 3 / 36
    A = ar + at
    xc = (ar * xr + at * xt) / A
    return A, xc, ir + ar * (xr - xc) ** 2 + it + at * (xt - xc) ** 2


class Hand:
    """Point loads at the column centres on the soil's line load q(x) B(x) (kN, m inside)."""

    def __init__(self, s: dict, a: float, L: float, B1: float, B2: float) -> None:
        self.L, self.B1, self.B2 = L / 1000, B1 / 1000, B2 / 1000
        self.x = [a / 1000, (a + s["spacing_mm"]) / 1000]
        g = s["load_factor"]
        self.pu = [g * s["p1_service_kn"], g * s["p2_service_kn"]]
        self.mu = [g * s["m1_service_knm"], g * s["m2_service_knm"]]
        P = sum(self.pu)
        A, xc, i_m4 = props(L, B1, B2)
        xR = (sum(p * x for p, x in zip(self.pu, self.x, strict=True)) + sum(self.mu)) / P  # moments about the left end
        self.P, self.A, self.xc, self.I, self.e = P, A, xc, i_m4, xR - xc

    def B(self, x: float) -> float:
        return self.B1 + (self.B2 - self.B1) * x / self.L

    def q(self, x: float) -> float:
        return self.P / self.A + self.P * self.e * (x - self.xc) / self.I

    def w(self, x: float) -> float:
        return self.q(x) * self.B(x)

    def up(self, x: float) -> float:
        return x / 6 * (self.w(0) + 4 * self.w(x / 2) + self.w(x))  # Simpson, exact for the quadratic line load

    def up_moment(self, x: float) -> float:
        return x / 6 * (self.w(0) * x + 4 * self.w(x / 2) * x / 2)  # Simpson on w(t)(x - t), a cubic

    def shear(self, x: float) -> float:
        return self.up(x) - sum(p for p, xc in zip(self.pu, self.x, strict=True) if xc < x)

    def moment(self, x: float) -> float:
        down = sum(p * (x - xc) for p, xc in zip(self.pu, self.x, strict=True) if xc < x)
        return self.up_moment(x) - down + sum(m for m, xc in zip(self.mu, self.x, strict=True) if xc < x)

    def zero_shear(self, lo: float, hi: float) -> float:
        for _ in range(100):
            mid = (lo + hi) / 2
            if self.up(mid) < self.pu[0]:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2


def scan_max(f, lo: float, hi: float) -> float:  # noqa: ANN001
    """x of the greatest f on [lo, hi]: every 10 mm, then every 0.05 mm within 10 mm of the best (the engine: golden sections)."""
    n = max(int((hi - lo) / 10), 1)
    best = max((lo + (hi - lo) * i / n for i in range(n + 1)), key=f)
    a, b = max(best - 10, lo), min(best + 10, hi)
    m = max(int((b - a) / 0.05), 1)
    return max((a + (b - a) * i / m for i in range(m + 1)), key=f)


def bend(avail: float, dia: float, fy: float) -> float:
    """What a 90 degree end bend makes of a straight length: less the bend (radius 2 or 4 diameters, and one), plus 8 diameters."""
    return avail - ((2 if fy <= 250 else 4) * dia + dia) + 8 * dia


def service(s: dict, L: float, B1: float, B2: float, a: float) -> tuple[float, float]:
    """Service pressures at the left and right ends."""
    A, xc, i_m4 = props(L, B1, B2)
    P = s["p1_service_kn"] + s["p2_service_kn"]
    xR = (P * a / 1000 + s["p2_service_kn"] * s["spacing_mm"] / 1000 + s["m1_service_knm"] + s["m2_service_knm"]) / P
    mean = P * (1 + s["self_weight_pct"] / 100) / A
    return mean - P * (xR - xc) * xc / i_m4, mean + P * (xR - xc) * (L / 1000 - xc) / i_m4


def check(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    d = res["data"]
    fck, fy = float(s["fck"]), float(s["fy"])
    bad: list[str] = []
    n = 0

    def same(key: str, engine: float, hand: float, tol: float = 1e-4) -> None:
        nonlocal n
        n += 1
        if abs(engine - hand) > tol * max(abs(hand), 1e-9) + 1e-6:
            bad.append(f"{name}: {key} engine {engine:.6g} hand {hand:.6g}")

    def rule(ok: bool, text: str) -> None:
        nonlocal n
        n += 1
        if not ok:
            bad.append(f"{name}: {text}")

    cover = s["clear_cover_mm"] or max(50.0, {"mild": 20, "moderate": 30, "severe": 45, "very_severe": 50, "extreme": 75}[s["exposure"]])
    same("cover", d["cover"], cover)
    P = s["p1_service_kn"] + s["p2_service_kn"]
    xr = (s["spacing_mm"] * s["p2_service_kn"] + 1000 * (s["m1_service_knm"] + s["m2_service_knm"])) / P
    same("x_r", d["x_r"], xr)
    a = s["left_end_mm"] if s["left_end_mm"] is not None else s["column1_depth_mm"] / 2
    same("a", d["a"], a)
    same("x_R", d["x_res"], a + xr)
    L = s["length_mm"] or a + s["spacing_mm"] + s["column2_depth_mm"] / 2
    same("L", d["L"], L)
    B1, B2, D = d["B1"], d["B2"], d["D"]
    cols = [(d["x1"], s["column1_width_mm"], s["column1_depth_mm"]), (d["x2"], s["column2_width_mm"], s["column2_depth_mm"])]

    def B(x: float) -> float:
        return B1 + (B2 - B1) * x / L

    def least(lo: float, hi: float) -> float:
        return min(B(lo), B(hi))

    def holds(b1: float, b2: float) -> bool:
        return all(min(b1 + (b2 - b1) * (x - Dc / 2) / L, b1 + (b2 - b1) * (x + Dc / 2) / L) >= b + 100 - 1e-9 for x, b, Dc in cols)

    # the plan
    if s["width_left_mm"] is None:
        u = 3 * (a + xr) / L - 1
        rule(1 / 3 < (a + xr) / L < 2 / 3, f"resultant {a + xr:.0f} outside the middle third of {L:.0f}")
        wide, narrow = (B1, B2) if u <= 0.5 else (B2, B1)
        same("narrow end in proportion", narrow, max(math.floor(wide * min(u, 1 - u) / max(u, 1 - u) / 50 + 0.5) * 50, 50))
        area = P * (1 + s["self_weight_pct"] / 100) / s["sbc_kn_m2"]
        w_exact = 2 * area / (L / 1000) * max(u, 1 - u) * 1000
        w0 = math.ceil(w_exact / 50 - 1e-9) * 50
        rule(wide >= w0 - 1e-9, f"wider end {wide} below its exact {w_exact:.1f}")
        if not d["widened"] and wide - 50 >= w0:  # the one narrower by 50 mm must fail the pressure or leave a column too close to a side
            w_less = wide - 50
            n_less = max(math.floor(w_less * min(u, 1 - u) / max(u, 1 - u) / 50 + 0.5) * 50, 50)
            b1l, b2l = (w_less, n_less) if u <= 0.5 else (n_less, w_less)
            ql, qr = service(s, L, b1l, b2l, a)
            rule(max(ql, qr) > s["sbc_kn_m2"] or min(ql, qr) < 0 or not holds(b1l, b2l), f"wider end {wide} is not the least ({w_less} passes)")
        rule(holds(B1, B2), "a column within 50 mm of a side")
    else:
        same("B1", B1, s["width_left_mm"])
        same("B2", B2, s["width_right_mm"])
    A, xc, i_m4 = props(L, B1, B2)
    same("area", d["area"], A)
    same("x_c", d["x_c"], xc * 1000)
    same("I", d["inertia"], i_m4)
    same("e", d["e"], (a + xr) - xc * 1000, 1e-6)
    tan = abs(B1 - B2) / (2 * L)
    cos = math.cos(math.atan(tan))
    same("cos phi", d["cos_phi"], cos)
    ql, qr = service(s, L, B1, B2, a)
    same("q_left", d["q_left"], ql)
    same("q_right", d["q_right"], qr)
    if s["width_left_mm"] is None:
        rule(max(ql, qr) <= s["sbc_kn_m2"] + 1e-6 and min(ql, qr) >= -1e-6, f"pressures {ql:.1f} / {qr:.1f} outside the limits")
    # statics
    h = Hand(s, a, L, B1, B2)
    same("q_u_left", d["q_u_left"], h.q(0))
    same("q_u_right", d["q_u_right"], h.q(L / 1000))
    same("w_left", d["w_left"], h.w(0))
    same("w_right", d["w_right"], h.w(L / 1000))
    faces = [x - Dc / 2 for x, _, Dc in cols[:1]] + [cols[0][0] + cols[0][2] / 2, cols[1][0] - cols[1][2] / 2, cols[1][0] + cols[1][2] / 2]
    for f, me, ve, be in zip(faces, d["m_faces"], d["v_faces"], d["b_faces"], strict=True):
        same(f"M at {f:.0f}", me, h.moment(f / 1000), 1e-6)
        same(f"V at {f:.0f}", ve, h.shear(f / 1000 + (1e-12 if f in (faces[1], faces[3]) else -1e-12)), 1e-6)
        same(f"B at {f:.0f}", be, B(f))
    g0, g1 = faces[1] / 1000, faces[2] / 1000
    xz = h.zero_shear(g0, g1)
    cand = [g0, g1] + ([xz] if g0 < xz < g1 and h.shear(g0) < 0 < h.shear(g1) else [])
    m_hog = max(-min(h.moment(x) for x in cand), 0.0)
    same("m_hog", d["m_hog"], m_hog, 1e-7)
    # flexure along: each sagging face over its width; at every section between the columns, its hogging over its width
    dt, db, dtop = d["d_t"], d["d_b"], d["d_top"]

    def hog(x: float) -> float:
        return max(-h.moment(x / 1000), 0.0)

    def top_need(x: float) -> float:
        return steel(hog(x), B(x), dtop, fck, fy)
    layer = max(d["dia_across"], d["dia_dist"])
    same("d_t", dt, D - cover - d["dia_across"] / 2)
    same("d_b", db, D - cover - layer - d["dia_bottom"] / 2)
    same("d_top", dtop, D - cover - d["dia_top"] / 2)
    sag = [(f, h.moment(f / 1000)) for f in faces if h.moment(f / 1000) > 1e-9 and min(f, L - f) > 1e-6]
    reach = [(f, m) for f, m in sag if min(f, L - f) >= cover - 1e-9]
    rule([round(sg["x"], 1) for sg in d["sag"]] == [round(f, 1) for f, _ in reach], f"sagging sections {[sg['x'] for sg in d['sag']]}")
    for f, m in sag:
        if min(f, L - f) < cover:  # a nib no bar reaches: plain concrete, Cl. 6.2.2
            rule(m <= 0.7 * math.sqrt(fck) * B(f) * D * D / 6 / 1e6, f"the nib at {f:.0f} cracks")
    as_b = max((steel(m, B(f), db, fck, fy) for f, m in reach), default=0.0)
    same("as_flex_bottom", d["as_flex_bottom"], as_b, 3e-3)
    x_t = scan_max(top_need, faces[1], faces[2])
    as_t = top_need(x_t)
    same("as_flex_top", d["as_flex_top"], as_t, 3e-3)
    same("top steel's section: moment", d["top_at"]["m"], hog(d["top_at"]["x"]), 1e-6)
    same("top steel's section: width", d["top_at"]["b"], B(d["top_at"]["x"]))
    x_r = scan_max(lambda x: hog(x) / B(x), faces[1], faces[2])
    same("greatest M/B", d["lim_top"]["m"] / d["lim_top"]["b"], hog(x_r) / B(x_r), 1e-6)
    rule(hog(x_r) <= m_lim(B(x_r), dtop, fck, fy) + 1e-6, f"top needs compression steel at {x_r:.0f}")
    rmin = 0.0015 if fy <= 250 else 0.0012
    for key, asf, dd, sections in (("bottom", as_b, db, reach), ("top", as_t, dtop, [])):
        req = max(asf, rmin * max(B1, B2) * D)
        same(f"as_{key}", d[f"as_{key}"], req, 3e-3)
        g = d[key]
        dia, nb = g["dia"], g["n"]
        a1 = math.pi * dia * dia / 4
        same(f"as_prov_{key}", g["as_prov"], nb * a1, 1e-6)
        same(f"as_eff_{key}", g["as_eff"], nb * a1 * cos, 1e-6)
        k = 2 * (cover + dia / 2) / cos
        uw, un = max(B(cover), B(L - cover)) - k, min(B(cover), B(L - cover)) - k
        same(f"s_wide_{key}", g["s_wide"], uw / (nb - 1))
        same(f"s_narrow_{key}", g["s_narrow"], un / (nb - 1))
        rule(nb * a1 * cos >= req * (1 - 3e-3), f"{key} steel along the axis {nb * a1 * cos:.0f} below {req:.0f}")
        rule(uw / (nb - 1) <= min(3 * dd, 300) + 1e-9, f"{key} bars {uw / (nb - 1):.0f} apart at the wide end")
        rule(uw / (nb - 1) >= 100 - 1e-9, f"{key} bars closer than 100 mm at the wide end")
        rule(un / (nb - 1) * cos - dia >= max(dia, s["max_aggregate_mm"] + 5) - 1e-9, f"{key} bars crowded at the narrow end")
        fewer = nb - 1  # one bar fewer must fall short of the area or the spacing
        rule(fewer < 2 or fewer * a1 * cos < req * (1 - 1e-9) or uw / (fewer - 1) > min(3 * dd, 300) + 1e-9, f"{key}: {fewer} bars would do")
        for f, m in sections:
            rule(m <= m_lim(B(f), dd, fck, fy) + 1e-6, f"{key} needs compression steel at {f:.0f}")
    # development along, at the stress of each section
    for (x, req, avail), (f, m) in zip(d["anchor_bottom"], reach, strict=True):
        want = l_d(d["bottom"]["dia"], fck, fy) * min(steel(m, B(f), db, fck, fy) / d["bottom"]["as_eff"], 1.0)
        same(f"anchor bottom at {x:.0f}", req, want, 3e-3)
        same(f"available at {x:.0f}", avail, min(x, L - x) - cover)
    if d["m_hog"] > 0:  # developed beyond every section between the columns at the stress there, the least margin governing
        ld_t, eff_t = l_d(d["top"]["dia"], fck, fy), d["top"]["as_eff"]

        def margin(x: float) -> float:
            return (min(x, L - x) - cover) - ld_t * min(top_need(x) / eff_t, 1.0)
        xa, ra, aa = d["anchor_top"]
        same("anchor top", ra, ld_t * min(top_need(xa) / eff_t, 1.0), 3e-3)
        same("available top", aa, min(xa, L - xa) - cover)
        least_margin = margin(scan_max(lambda x: -margin(x), faces[1], faces[2]))
        rule(abs((aa - ra) - least_margin) <= 2.0, f"top bars' least margin {aa - ra:.1f}, by hand {least_margin:.1f}")
        rule(least_margin + (bend(0, d["top"]["dia"], fy) if d["top"]["bent"] else 0) >= -2.0, f"top bars not developed ({least_margin:.0f})")
    # across: the bands, for the widest section of each, developed in the narrowest
    mid = (faces[1] + faces[2]) / 2
    for i, (bd, (x, b, Dc), pu) in enumerate(zip(d["bands"], cols, h.pu, strict=True), start=1):
        lo, hi = max(x - Dc / 2 - 0.75 * dt, 0.0), min(x + Dc / 2 + 0.75 * dt, L)
        lo, hi = (lo, min(hi, mid)) if i == 1 else (max(lo, mid), hi)
        same(f"band {i} width", bd["w"], hi - lo)
        bw, bn = max(B(lo), B(hi)), min(B(lo), B(hi))
        same(f"band {i} widest", bd["b_wide"], bw)
        same(f"band {i} narrowest", bd["b_narrow"], bn)
        w_b = hi - lo
        q_b = pu / (w_b / 1000 * (B(lo) + B(hi)) / 2000)  # the column's load spread over the band's area
        same(f"band {i} pressure", bd["q"], q_b)

        def strip(a_x: float, q: float = q_b, w: float = w_b) -> float:  # a strip as wide as the band projecting a_x beyond the face, kN m
            return q * w / 1000 * (a_x / 1000) ** 2 / 2
        a_t = (bw - b) / 2
        m_t = strip(a_t)
        same(f"band {i} moment", bd["m"], m_t)
        asf = steel(m_t, hi - lo, dt, fck, fy)
        same(f"band {i} as_flex", bd["as_flex"], asf, 3e-3)
        req = max(asf, rmin * (hi - lo) * D)
        same(f"band {i} as_req", bd["as_req"], req, 3e-3)
        rule(bd["as_prov"] >= req * (1 - 3e-3) and 100 - 1e-9 <= bd["s"] <= min(3 * dt, 300) + 1e-9, f"band {i} bars {bd['n']} at {bd['s']}")
        # every bar developed beyond the face at the stress of its own strip, ending c/cos phi inside the side: all bars by brute force
        dia_x, ld_x = d["dia_across"], l_d(d["dia_across"], fck, fy)
        mid_b = (lo + hi) / 2
        bars = [min(max(mid_b + (k - (bd["n"] - 1) / 2) * bd["s"], cover + dia_x / 2), L - cover - dia_x / 2) for k in range(bd["n"])]
        each = []
        for xb in bars:
            a_x = (B(xb) - b) / 2
            each.append((a_x - cover / cos - ld_x * min(steel(strip(a_x), w_b, dt, fck, fy) / bd["as_prov"], 1.0), xb))
        worst, x_w = min(each)
        rule(abs((bd["avail"] - bd["ld_req"]) - worst) <= 2.0, f"band {i} least margin {bd['avail'] - bd['ld_req']:.1f}, by hand {worst:.1f} at {x_w:.0f}")
        a_e = (B(bd["x_dev"]) - b) / 2
        same(f"band {i} available", bd["avail"], a_e - cover / cos)
        same(f"band {i} anchorage", bd["ld_req"], ld_x * min(steel(strip(a_e), w_b, dt, fck, fy) / bd["as_prov"], 1.0), 3e-3)
        rule(worst + (bend(0, dia_x, fy) if bd["bent"] else 0) >= -2.0, f"band {i} bars not developed (margin {worst:.0f})")
        v = q_b * w_b / 1000 * max(a_t - dt, 0) / 1000
        same(f"band {i} shear", bd["v"], v)
        if a_t > dt:
            tau, tc = v * 1e3 / ((hi - lo) * dt), tau_c(fck, 100 * bd["as_prov"] / ((hi - lo) * dt))
            same(f"band {i} tau_c", bd["tc"], tc, 0.03)
            rule(s["depth_mm"] or tau <= tc * 1.03, f"band {i} one-way shear fails by hand")
    dist_need = rmin * 1000 * D
    rule(math.pi * d["dia_dist"] ** 2 / 4 * 1000 / d["s_dist"] >= dist_need * (1 - 1e-9) and d["s_dist"] <= min(3 * (D - cover - d["dia_dist"] / 2), 300),
         "steel across outside the bands below the minimum")
    # one-way shear along at d from the faces, over the width there
    want_sections = [x for x, inner in ((faces[0] - db, False), (faces[1] + dtop, True), (faces[2] - dtop, True), (faces[3] + db, False))
                     if 0 < x < L and (not inner or faces[1] < x < faces[2])]
    rule([round(sc["x"], 1) for sc in d["shear"]] == [round(x, 1) for x in want_sections], f"shear sections {[sc['x'] for sc in d['shear']]}")
    for sc in d["shear"]:
        x = sc["x"] / 1000
        same(f"V at {sc['x']:.0f}", sc["v"], h.shear(x), 1e-6)
        top = h.moment(x) < 0
        dd = dtop if top else db
        tau = abs(h.shear(x)) * 1e3 / (B(sc["x"]) * dd)
        tc = tau_c(fck, 100 * d["top" if top else "bottom"]["as_eff"] / (B(sc["x"]) * dd))
        same(f"tau at {sc['x']:.0f}", sc["tau"], tau)
        same(f"tau_c at {sc['x']:.0f}", sc["tc"], tc, 0.03)
        rule(s["depth_mm"] or tau <= tc * 1.03, f"one-way shear at {sc['x']:.0f} fails by hand ({tau:.3f})")
    # punching, by cases: each perimeter's rectangle, cut by the ends and by the width where the sides come within it
    dp = (dt + db) / 2
    rects = []
    for i, (x, b, Dc) in enumerate(cols):
        x0, x1 = max(x - Dc / 2 - dp / 2, 0.0), min(x + Dc / 2 + dp / 2, L)
        rects.append((i, x0, x1, min(b + dp, least(x0, x1))))

    def load(x0: float, x1: float, hgt: float) -> float:
        return h.q((x0 + x1) / 2000) * (x1 - x0) * hgt / 1e6

    (_, a0, a1, h1), (_, c0, c1_, h2) = rects
    if c0 < a1:  # overlapping: one outline, the shared stretch counted once at the lower height
        inside = load(a0, c0, h1) + load(c0, a1, max(h1, h2)) + load(a1, c1_, h2)
        per = 0.0
        for x0, x1, hh in ((a0, c0, h1), (c0, a1, max(h1, h2)), (a1, c1_, h2)):
            per += 2 * (x1 - x0) if hh < least(x0, x1) - 1e-9 else 0.0
        per += (h1 if a0 > 0 else 0.0) + (h2 if c1_ < L else 0.0) + abs(h1 - h2)
        hand_p = [((1, 2), per, sum(h.pu) - inside, [(a0, a1, h1), (c0, c1_, h2)])]
    else:
        hand_p = []
        for i, x0, x1, hh in rects:
            per = (2 * (x1 - x0) if hh < least(x0, x1) - 1e-9 else 0.0) + (hh if x0 > 0 else 0.0) + (hh if x1 < L else 0.0)
            hand_p.append(((i + 1,), per, h.pu[i] - load(x0, x1, hh), [(x0, x1, hh)]))
    rule([tuple(p["cols"]) for p in d["punching"]] == [c for c, _, _, _ in hand_p], f"punching groups {[p['cols'] for p in d['punching']]}")
    for p, (cs, b0, vp, rr) in zip(d["punching"], hand_p, strict=False):
        same(f"b0 {cs}", p["b0"], b0)
        same(f"V_p {cs}", p["vp"], vp)
        ks = min(min(0.5 + min(c[1], c[2]) / max(c[1], c[2]), 1.0) for c in (cols[j - 1] for j in cs))
        same(f"allow {cs}", p["allow"], ks * 0.25 * math.sqrt(fck))
        tau = moments_by_hand(name, p, cs, vp, rr, dp, L, lambda r: r[2] >= least(r[0], r[1]) - 1e-9, [d["x1"], d["x2"]], h.pu, h.mu, [0.0, 0.0],
                              same, bad)
        same(f"tau {cs}", p["tau"], tau)
        rule(s["depth_mm"] or tau <= ks * 0.25 * math.sqrt(fck) + 1e-9, f"punching {cs} fails by hand ({tau:.3f})")
    # bearing at the column bases, the width the least under the column
    for i, (bg, (x, b, Dc), pu) in enumerate(zip(d["bearing"], cols, h.pu, strict=True), start=1):
        along = min(2 * min(x, L - x), Dc + 4 * D) / Dc
        across = min(least(x - Dc / 2, x + Dc / 2), b + 4 * D) / b
        same(f"bearing ratio {i}", bg["ratio"], min(along, across, 2.0))
        same(f"bearing stress {i}", bg["sigma"], pu * 1e3 / (b * Dc))
    return n, bad


def schedule(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    """The schedule's sets and the take-off, from the plan."""
    d, rf, bbs, q = res["data"], res["reinforcement"], res["bbs"], res["quantities"]
    L, B1, B2, D, c = d["L"], d["B1"], d["B2"], d["D"], d["cover"]
    cos = d["cos_phi"]
    bad: list[str] = []
    n = 0

    def B(x: float) -> float:
        return B1 + (B2 - B1) * x / L

    def near(key: str, got: float, want: float, tol: float) -> None:
        nonlocal n
        n += 1
        if abs(got - want) > tol:
            bad.append(f"{name}: {key} engine {got} hand {want:.3f}")

    items = bbs["items"]
    # fanned bars: the series sqrt(l^2 + o^2) = l + o^2/(2 l) - o^4/(8 l^3), the offsets o spread evenly over (-u/2, u/2)
    for it, key in zip(items[:2], ("bottom", "top"), strict=True):
        g = d[key]
        k = 2 * (c + g["dia"] / 2) / cos
        u = abs((B(c) - k) - (B(L - c) - k))
        lr, nb = L - 2 * c, g["n"]
        o2 = u * u * (nb + 1) / (12 * (nb - 1))  # the mean of o^2 over nb offsets evenly from -u/2 to u/2
        o4 = sum((u * (i / (nb - 1) - 0.5)) ** 4 for i in range(nb)) / nb
        mean = lr + o2 / (2 * lr) - o4 / (8 * lr ** 3)
        legs = 2 * 12 * g["dia"] - 4 * g["dia"] if g["bent"] else 0.0
        near(f"{key} bars' count", it["count"], nb, 0)
        near(f"{key} bars' mean length", it["dims"]["A"], mean, 1.0)
        near(f"{key} bars' cutting length", it["cutting_length_mm"], math.ceil((mean + legs) / 5 - 1e-6) * 5, 5.0)
    # bands and the rest across: the width is linear, so the mean bar is the bar at the mean place
    for it, band in zip(items[2:4], rf["bands"], strict=True):
        nb, sp = band["count"], band["spacing"]
        m0 = (band["lo"] + band["hi"]) / 2
        xs = [min(max(m0 + (i - (nb - 1) / 2) * sp, c + band["dia"] / 2), L - c - band["dia"] / 2) for i in range(nb)]
        xm = sum(xs) / nb
        near(f"band {band['column']} mean length", it["dims"]["A"], B(xm) - 2 * c / cos, 1.0)
        near(f"band {band['column']} shortest", it["dims"].get("A1", it["dims"]["A"]), min(B(xs[0]), B(xs[-1])) - 2 * c / cos, 1.0)
        near(f"band {band['column']} count", it["count"], nb, 0)
    total = sum(it["count"] * it["cutting_length_mm"] / 1000 * it["unit_weight_kg_m"] for it in items)
    near("steel", bbs["total_weight_kg"], total, 0.02 * len(items))
    for it in items:
        near(f"unit mass T{it['dia']}", it["unit_weight_kg_m"], 7850e-6 * math.pi * it["dia"] ** 2 / 4, 1e-4)
    # the take-off
    near("concrete", q["concrete_m3"], (B1 + B2) / 2 * L * D / 1e9, 0.00051)
    near("formwork", q["formwork_m2"], (B1 + B2 + 2 * math.sqrt(L ** 2 + ((B1 - B2) / 2) ** 2)) * D / 1e6, 0.0005)
    t, m, w, slope = dig(s)
    pcc_plan = (L + 2 * m) * ((B1 + B2) / 2 + 2 * m)
    near("levelling course", q["pcc_m3"], pcc_plan * t / 1e9, 0.0005)
    Df = s.get("founding_depth_mm")
    if Df is not None and Df >= D:
        stubs = (s["column1_width_mm"] * s["column1_depth_mm"] + s["column2_width_mm"] * s["column2_depth_mm"]) * (Df - D)
        V = prismoid(L + 2 * m + 2 * w, (B1 + B2) / 2 + 2 * m + 2 * w, Df + t, slope)
        near("excavation", q["excavation_m3"], V / 1e9, 0.0005)
        near("backfill", q["backfill_m3"], (V - pcc_plan * t - (B1 + B2) / 2 * L * D - stubs) / 1e9, 0.0005)
    return n, bad


def rectangle() -> tuple[int, list[str]]:
    """A trapezoid of equal ends on the combined footing's worked plan: the two engines must agree on every value."""
    from app.modules.structural.domain.combined_footing import CombinedFootingInput, design_combined_footing

    r = design_combined_footing(CombinedFootingInput())
    d = r["data"]
    s = dict(BASE, column1_width_mm=400, column1_depth_mm=400, p1_service_kn=900, column2_width_mm=450, column2_depth_mm=450, p2_service_kn=1200,
             spacing_mm=3600, left_end_mm=d["a"], length_mm=d["L"], width_left_mm=d["B"], width_right_mm=d["B"])
    t = design_trapezoidal_footing(TrapezoidalFootingInput(**s))
    e = t["data"]
    pairs = [(k, d[k], e[k]) for k in ("D", "e", "q_max", "q_min", "q_u_left", "q_u_right", "m_hog", "x_hog", "d_t", "d_b", "d_top", "as_flex_bottom",
                                       "as_bottom", "as_flex_top", "as_top")]
    pairs += [(f"m_faces {i}", x, y) for i, (x, y) in enumerate(zip(d["m_faces"], e["m_faces"], strict=True))]
    pairs += [("n_bottom", d["n_bottom"], e["bottom"]["n"]), ("n_top", d["n_top"], e["top"]["n"]), ("as_prov_bottom", d["as_prov_bottom"], e["bottom"]["as_prov"])]
    for i, (b1, b2) in enumerate(zip(d["bands"], e["bands"], strict=True)):
        pairs += [(f"band {i} {k}", b1[k], b2[k]) for k in ("w", "a_t", "m", "as_req", "n", "s", "ld_req", "avail", "v", "tau", "tc")]
    pairs += [(f"shear {i}", x["tau"], y["tau"]) for i, (x, y) in enumerate(zip(d["shear"], e["shear"], strict=True))]
    pairs += [(f"punching {i} {k}", x[k], y[k]) for i, (x, y) in enumerate(zip(d["punching"], e["punching"], strict=True)) for k in ("b0", "vp", "tau")]
    pairs += [(f"bearing {i}", x["allow"], y["allow"]) for i, (x, y) in enumerate(zip(d["bearing"], e["bearing"], strict=True))]
    pairs += [(f"quantity {k}", r["quantities"][k], t["quantities"][k]) for k in ("concrete_m3", "formwork_m2", "steel_kg", "pcc_m3")]
    bad = [f"equal ends: {k} combined {x} trapezoidal {y}" for k, x, y in pairs if abs(x - y) > 1e-6 * max(1.0, abs(x))]
    return len(pairs), bad


def sabotage() -> dict[str, bool]:
    """Run faulty engines; the comparison must report each."""
    from app.modules.structural.domain import trapezoidal_footing as tf

    def run(name: str, ov: dict) -> list[str]:
        s = dict(BASE, **ov)
        return check(name, s, design_trapezoidal_footing(TrapezoidalFootingInput(**s)))[1]

    out = {}
    real_up, real_upm = tf.Statics.up_force, tf.Statics.up_moment
    try:  # the line load of the mean width, as if the footing were a rectangle
        def flat(self: tf.Statics, t: float) -> float:
            bm = (self.plan.B1 + self.plan.B2) / 2000  # type: ignore[attr-defined]
            return bm * (self.q0 * t + self.k * t * t / 2)

        def flat_m(self: tf.Statics, t: float) -> float:
            bm = (self.plan.B1 + self.plan.B2) / 2000  # type: ignore[attr-defined]
            return bm * (self.q0 * t * t / 2 + self.k * t ** 3 / 6)
        tf.Statics.up_force, tf.Statics.up_moment = flat, flat_m  # type: ignore[method-assign]
        out["the mean width along"] = any("m_hog engine" in b for b in run("base", {}))
    finally:
        tf.Statics.up_force, tf.Statics.up_moment = real_up, real_upm  # type: ignore[method-assign]
    real_most = tf.Plan.most
    try:  # the bands designed for their narrowest section
        tf.Plan.most = tf.Plan.least  # type: ignore[method-assign]
        out["the bands at their narrowest"] = any("band 1 widest engine" in b or "band 1 moment engine" in b for b in run("base", {}))
    finally:
        tf.Plan.most = real_most  # type: ignore[method-assign]
    real_grid = tf.Statics.grid
    try:  # the top designed at the greatest hogging only, not at every section between the columns over its width
        tf.Statics.grid = lambda self: [self.greatest_hogging()[0]]  # type: ignore[method-assign]
        out["the top at the greatest hogging only"] = any("greatest M/B" in b or "least margin" in b
                                                          for b in run("a steep taper", dict(CASES)["a steep taper"]))
    finally:
        tf.Statics.grid = real_grid  # type: ignore[method-assign]
    real_fan = tf.fan_bars
    try:  # the fanned bars counted at their whole area, as if parallel to the axis
        def whole(plan: tf.Plan, cover: float, as_req: float, dia: int, s_max: float) -> tf.Fan:
            g = real_fan(plan, cover, as_req * plan.cos, dia, s_max)
            g.eff = g.area
            return g
        tf.fan_bars = whole
        out["the fanned bars at their whole area"] = any("as_eff_" in b or "steel along the axis" in b for b in run("a steep taper", dict(CASES)["a steep taper"]))
    finally:
        tf.fan_bars = real_fan
    real_stress = tf.cf.punching.stress
    try:  # punching on the column loads alone, as before STR-049
        tf.cf.punching.stress = lambda section, v, mx=0.0, my=0.0: real_stress(section, v, 0.0, 0.0)  # type: ignore[assignment]
        out["punching without the moment by eccentric shear"] = any("moments in the planes [] against ['L']" in b for b in run("base", {}))
    finally:
        tf.cf.punching.stress = real_stress
    return out


def main() -> int:
    bad: list[str] = []
    defaults = TrapezoidalFootingInput().model_dump()
    if defaults != BASE:
        bad.append(f"engine defaults differ from BASE: { {k: (defaults.get(k), BASE.get(k)) for k in set(defaults) | set(BASE) if defaults.get(k) != BASE.get(k)} }")
    base = design_trapezoidal_footing(TrapezoidalFootingInput(**BASE))
    n_total = 0
    if base["status"] != "ok":
        bad.append(f"base: engine reports {base['status']} {base['stop_message']}")
    else:
        for key, want in BASE_EXPECTED.items():
            n_total += 1
            if abs(base["data"][key] - want) > 1e-6 * max(1, abs(want)):
                bad.append(f"base: {key} engine {base['data'][key]} expected {want}")
        for key, want in WORKED.items():
            n_total += 1
            if abs(base["data"][key] - want) > 0.05:
                bad.append(f"base: {key} engine {base['data'][key]} worked by hand {want}")
        n, b0 = check("base", BASE, base)
        n_total += n
        bad += b0
        n, b0 = schedule("base", BASE, base)
        n_total += n
        bad += b0
    n_cases = 0
    for name, ov in CASES:
        s = dict(BASE, **ov)
        res = design_trapezoidal_footing(TrapezoidalFootingInput(**s))
        if res["status"] == "stopped":
            bad.append(f"{name}: stopped unexpectedly: {res['stop_message']}")
            continue
        if res["status"] != "ok":
            failed = [i["id"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check" and not i["ok"]]
            if not (s.get("depth_mm") and all(f.startswith(("shear", "punching")) for f in failed)):
                bad.append(f"{name}: engine reports Not OK: {failed}")
        for fn in (check, schedule):
            n, b1 = fn(name, s, res)
            n_cases += n
            bad += b1
    n_earth = 0
    founded = (("base founded at 1800", dict(founding_depth_mm=1800)), ("steep taper founded at 2500", dict(CASES)["a steep taper"] | dict(founding_depth_mm=2500)),
                     ("working space 300, sides 1 in 2", dict(founding_depth_mm=1800, working_space_mm=300, side_slope=0.5)),
                     ("no levelling course, sides 1 in 1", dict(founding_depth_mm=2000, pcc_thickness_mm=0, side_slope=1.0)),
                     ("100 mm course 250 beyond, working space 600", dict(CASES)["a steep taper"] | dict(founding_depth_mm=2500, pcc_thickness_mm=100,
                                                                                                         pcc_margin_mm=250, working_space_mm=600,
                                                                                                         side_slope=0.25)))
    for name, ov in founded:
        s = dict(BASE, **ov)
        n, b1 = schedule(name, s, design_trapezoidal_footing(TrapezoidalFootingInput(**s)))
        n_earth += n
        bad += b1
    n_rect, b1 = rectangle()
    bad += b1
    for name, ov, want in STOPS:
        res = design_trapezoidal_footing(TrapezoidalFootingInput(**dict(BASE, **ov)))
        if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
            bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
    for name, ov, want in REFUSED:
        try:
            TrapezoidalFootingInput(**dict(BASE, **ov))
            bad.append(f"refusal '{name}': accepted")
        except ValueError as exc:
            if want not in str(exc):
                bad.append(f"refusal '{name}': {exc}")
    caught = sabotage()
    bad += [f"sabotage '{what}' was not caught" for what, found in caught.items() if not found]
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_total} results of the worked example and {n_cases} values of {len(CASES)} alternative-input cases agree with the "
          f"independent hand check; {n_earth} schedule and earthwork values of {len(founded)} founded cases; {n_rect} values of a trapezoid of equal ends "
          f"agree with the combined footing; {len(STOPS)} stop states and {len(REFUSED)} refusals correct; {len(caught)} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
