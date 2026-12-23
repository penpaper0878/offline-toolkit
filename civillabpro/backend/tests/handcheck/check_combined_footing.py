#!/usr/bin/env python3
"""Independent hand check of the combined footing engine.

From the clauses of IS 456:2000, by a different route where one exists:

  * plan: the resultant by moments about the left end, L = 2 (a + x_r) rounded up; the left end that balances the
    greatest sagging and hogging, by its own scan (engine: ranking with its own statics);
  * statics: each column a point load at its centre, the pressure a trapezoid (its resultant and centroid), the
    greatest hogging where the shear is nil from the quadratic (engine: the load spread over each column, a scan and
    bisection); outside the columns the two must agree;
  * steel areas: the stress block of Cl. 38.1 by bisection (engine: Annex G-1.1(b) closed form);
  * tau_c: the SP 16 closed form (engine: Table 19);
  * punching: each perimeter by cases, two overlapping ones by inclusion and exclusion (engine: strips of the union);
    the moment about each outline's centroid and the share carried by eccentric shear (1.4.0, STR-049) from the outline as
    the rectangles' sides less what lies within another, J_c from its definition by Simpson's rule, the area within by
    inclusion and exclusion (punching_by_hand.py; engine: the strips' pieces, J_c in closed form);
  * bands, one-way shear, development at the stress of each section, bearing: recomputed line by line;
  * moments across and horizontal shears (1.3.0): the corner pressures; each band's pressure across as a trapezoid, or a
    triangle where it would pull, its moment and shear from the resultant and centroid of that shape (engine: integrals
    of the line pressure); the width the least at the depth found; sliding and overturning from the centroid of the
    dead loads (engine: moments of each load about the edge);
  * the earthwork with a working space and sloping sides: the prismoid in closed form (engine: Simpson's rule over the
    widened plan, EST-011).

Run:  python tests/handcheck/check_combined_footing.py
"""

from __future__ import annotations

import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from app.modules.structural.domain.combined_footing import CombinedFootingInput, design_combined_footing  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from earthwork_by_hand import dig, prismoid  # noqa: E402  (earthwork by hand)
from punching_by_hand import moments_by_hand  # noqa: E402  (punching outlines by hand)

BASE = dict(
    mark="CF1", column1_width_mm=400, column1_depth_mm=400, p1_service_kn=900, m1_service_knm=0, m1_across_knm=0, h1_along_kn=0, h1_across_kn=0,
    pd1_service_kn=None, column2_width_mm=450, column2_depth_mm=450, p2_service_kn=1200, m2_service_knm=0, m2_across_knm=0, h2_along_kn=0,
    h2_across_kn=0, pd2_service_kn=None,
    spacing_mm=3600, load_factor=1.5, self_weight_pct=10, sbc_kn_m2=200, founding_depth_mm=None, friction=0.5, pcc_thickness_mm=75, pcc_margin_mm=150,
    working_space_mm=0, side_slope=0, left_end_mm=None, length_mm=None, width_mm=None, depth_mm=None,
    fck=25, fy=415, exposure="moderate", clear_cover_mm=None, max_aggregate_mm=20, bar_dia_mm=None,
)

# By hand: x_r = 1200 x 3600 / 2100 = 2057.1 mm from column 1. Balancing the greatest sagging and hogging gives a = 975 mm,
# L = 2 (975 + 2057.1) = 6064.3, rounded up to 6100 mm. A = 2310 / 200 = 11.55 m2, so B = 11.55 / 6.1 = 1.893 m, 1900 mm;
# the 17.9 mm eccentricity from rounding takes q_max to 201.5 kN/m2, so B = 1950 mm.
BASE_EXPECTED = dict(a=975.0, L=6100.0, B=1950.0, cover=50.0, x_r=1200 * 3600 / 2100)

CASES: list[tuple[str, dict]] = [
    ("property line at column 1", dict(left_end_mm=200)),
    ("property line, column 1 heavier but within reach", dict(left_end_mm=500, p1_service_kn=1100, p2_service_kn=1000)),
    ("given length, centred", dict(length_mm=6600)),
    ("given length and left end, eccentric", dict(length_mm=6400, left_end_mm=700)),
    ("given plan and depth", dict(length_mm=6200, width_mm=2200, left_end_mm=1000, depth_mm=1000)),
    ("Fe500 M30", dict(fy=500, fck=30)),
    ("weak soil", dict(sbc_kn_m2=90)),
    ("strong soil", dict(sbc_kn_m2=400)),
    ("columns close, punching zones merge", dict(spacing_mm=1050, p1_service_kn=1500, p2_service_kn=1500, sbc_kn_m2=250)),
    ("oblong columns", dict(column1_width_mm=300, column1_depth_mm=600, column2_width_mm=600, column2_depth_mm=300)),
    ("wide spacing", dict(spacing_mm=6000)),
    ("heavy loads", dict(p1_service_kn=2500, p2_service_kn=3200, column1_width_mm=600, column1_depth_mm=600, column2_width_mm=650,
                         column2_depth_mm=650, sbc_kn_m2=300)),
    ("fixed T16", dict(bar_dia_mm=16)),
    ("mild steel M20", dict(fy=250, fck=20, exposure="mild")),
    ("severe exposure", dict(exposure="severe", fck=30)),
    ("equal loads", dict(p1_service_kn=1000, p2_service_kn=1000, column2_width_mm=400, column2_depth_mm=400)),
    ("heavier left column", dict(p1_service_kn=1500, p2_service_kn=800)),
    ("no own-weight allowance", dict(self_weight_pct=0)),
    # column moments in the plane of the length (STR-045): they move the resultant, and enter the statics as couples
    ("moment at column 2", dict(m2_service_knm=150)),
    ("moments of both signs", dict(m1_service_knm=-80, m2_service_knm=200)),
    ("moment against the property line", dict(left_end_mm=200, m1_service_knm=120)),
    ("moments on a given plan, pressure varies", dict(length_mm=6100, width_mm=2100, left_end_mm=975, m1_service_knm=100, m2_service_knm=100)),
    # the development of the bars at the stress of each section (Cl. 26.2.1), with end bends where straight bars fall short
    ("bottom bars with end bends", dict(sbc_kn_m2=300, p1_service_kn=2500, p2_service_kn=800, column1_width_mm=450, column1_depth_mm=450,
                                        column2_width_mm=450, column2_depth_mm=450, spacing_mm=2400, fck=30)),
    ("band bars with end bends", dict(sbc_kn_m2=450, p1_service_kn=600, p2_service_kn=800, column1_width_mm=450, column1_depth_mm=450,
                                      column2_width_mm=450, column2_depth_mm=450, spacing_mm=4000, fck=20, exposure="mild")),
    ("widened to develop the bars across", dict(sbc_kn_m2=600, p1_service_kn=600, p2_service_kn=2000, column1_width_mm=450, column1_depth_mm=450,
                                                column2_width_mm=450, column2_depth_mm=450, spacing_mm=4000, fck=20, exposure="mild")),
    # moments across and horizontal shears (STR-046): pressure varying across, bands for the heavier side, sliding and overturning
    ("moment across at column 2", dict(m2_across_knm=120)),
    ("moments across of both signs", dict(m1_across_knm=-60, m2_across_knm=150)),
    ("opposing moments across, band 1 a triangle", dict(m1_across_knm=400, m2_across_knm=-400)),
    ("opposing moments across, widened so band 1 bears", dict(m1_across_knm=950, m2_across_knm=-950)),
    ("horizontal shears both ways", dict(h1_along_kn=40, h2_along_kn=60, h1_across_kn=25, h2_across_kn=-10, pd1_service_kn=600, pd2_service_kn=800)),
    ("large shears across widen the footing", dict(h1_across_kn=100, h2_across_kn=150, pd1_service_kn=700, pd2_service_kn=900)),
    ("moments both ways, overturning", dict(m1_service_knm=150, m2_service_knm=150, m2_across_knm=200, pd1_service_kn=300, pd2_service_kn=400)),
    ("everything at a property line", dict(left_end_mm=200, m1_service_knm=80, m1_across_knm=90, h2_along_kn=-50, pd1_service_kn=500,
                                           pd2_service_kn=700)),
    ("shears along at an entered depth", dict(depth_mm=1200, h1_along_kn=150, h2_along_kn=150, pd1_service_kn=600, pd2_service_kn=800)),
    ("shears along to the left, Fe 500", dict(h1_along_kn=-120, h2_along_kn=-80, h2_across_kn=60, pd1_service_kn=650, pd2_service_kn=850,
                                              fy=500, friction=0.4)),
    ("moments across on a given plan", dict(length_mm=6100, width_mm=2800, left_end_mm=975, m1_across_knm=-150, m2_across_knm=-180,
                                            h1_across_kn=-30, pd1_service_kn=600, pd2_service_kn=800)),
    # punching with the moment about each perimeter's centroid (1.4.0, STR-049)
    ("the moment's share sets the depth at a property line", dict(left_end_mm=200, p1_service_kn=1200, p2_service_kn=1500, sbc_kn_m2=600,
                                                                  spacing_mm=2400, m1_service_knm=-100)),
    ("merged perimeters with moments both ways", dict(spacing_mm=1050, p1_service_kn=1500, p2_service_kn=1500, sbc_kn_m2=250, m1_service_knm=250,
                                                      m1_across_knm=150, m2_across_knm=-200)),
    ("perimeters from side to side", dict(length_mm=6100, width_mm=1800, left_end_mm=975, depth_mm=1200, column1_width_mm=700, column2_width_mm=700,
                                          p1_service_kn=800, p2_service_kn=1000, m2_service_knm=50)),
]

STOPS: list[tuple[str, dict, str]] = [
    ("thin entered depth", dict(length_mm=6100, width_mm=1950, depth_mm=200, p1_service_kn=3000, p2_service_kn=3000),
     "The depth entered needs compression steel"),
    ("a band that cannot bear, width entered", dict(length_mm=6100, width_mm=1950, left_end_mm=975, m1_across_knm=900, m2_across_knm=-900),
     "A column's moment across is at least its load times half the width"),
]

# By hand, "moment across at column 2" (M_y2 = 120 kN m): the plan along is the base's (a = 975, L = 6100). Corner pressures with
# B = 2150: 2310/(6.1 x 2.15) = 176.13, + 6 x 2100 x 17.86/1000/(2.15 x 6.1^2) = 2.80, + 6 x 120/(6.1 x 2.15^2) = 25.53, so 204.46 > 200;
# B = 2200: 172.13 + 2.73 + 24.39 = 199.25 kN/m2, the least width. Band 2 (M_ut = 180, P_u = 1800): e = 0.1 m < B/6, so
# q = 1800/2.2 +/- 6 x 180/2.2^2 = 818.18 +/- 223.14 kN/m; at the face (y = 0.225 m) q = 818.18 + 12 x 180 x 0.225/2.2^3 = 863.83;
# over the overhang a = 0.875 m the trapezoid 863.83 to 1041.32 gives M = 0.875^2 x (863.83 + 2 x 1041.32)/6 = 376.0 kN m (without
# the moment, 1800/2.2 x 0.875^2/2 = 313.2).
WORKED_ACROSS = ("moment across at column 2", dict(B=2200.0, q_max=199.25), 376.0)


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


def tau_c(fck: float, pt: float) -> float:
    pt = min(max(pt, 0.15), 3.0)
    fc = min(fck, 40)
    beta = max(0.8 * fc / (6.89 * pt), 1.0)
    return 0.85 * math.sqrt(0.8 * fc) * (math.sqrt(1 + 5 * beta) - 1) / (6 * beta)


def l_d(dia: float, fck: float, fy: float) -> float:
    tbd = {20: 1.2, 25: 1.4, 30: 1.5, 35: 1.7, 40: 1.9}[min(int(fck), 40)] * (1.6 if fy >= 415 else 1.0)
    return dia * 0.87 * fy / (4 * tbd)


class Hand:
    """Point loads at the column centres on a trapezoid of factored pressure (kN, m inside). A horizontal shear at the top of a footing D
    deep turns it by H D about the underside: that joins the column's couple along, and its moment across."""

    def __init__(self, s: dict, a: float, L: float, B: float, D: float = 0.0) -> None:
        self.s, self.L, self.B = s, L / 1000, B / 1000
        self.x = [a / 1000, (a + s["spacing_mm"]) / 1000]
        self.p = [s["p1_service_kn"], s["p2_service_kn"]]
        self.pu = [s["load_factor"] * p for p in self.p]
        g, Dm = s["load_factor"], D / 1000
        self.mu = [g * (s[f"m{i}_service_knm"] + s[f"h{i}_along_kn"] * Dm) for i in (1, 2)]  # couples, clockwise positive
        self.mb = [g * (s[f"m{i}_across_knm"] + s[f"h{i}_across_kn"] * Dm) for i in (1, 2)]
        P = sum(self.pu)
        xr = (sum(p * x for p, x in zip(self.pu, self.x, strict=True)) + sum(self.mu)) / P  # moments about the left end
        e = xr - self.L / 2
        self.e = e
        # q at the ends: P/A (1 -/+ 6 e / L)
        self.q_left = P / (self.L * self.B) * (1 - 6 * e / self.L)
        self.q_right = P / (self.L * self.B) * (1 + 6 * e / self.L)

    def q(self, x: float) -> float:
        return self.q_left + (self.q_right - self.q_left) * x / self.L

    def shear(self, x: float) -> float:
        up = self.B * x * (self.q_left + self.q(x)) / 2
        return up - sum(p for p, xc in zip(self.pu, self.x, strict=True) if xc < x)

    def moment(self, x: float) -> float:
        # the trapezoid's resultant B x (q0 + qx)/2 at x (2 q0 + qx) / (3 (q0 + qx)) from the left end
        q0, qx = self.q_left, self.q(x)
        up = self.B * x * x * (2 * q0 + qx) / 6  # resultant times its lever arm about x: B x^2 (q0/2 + (qx - q0)/6)
        down = sum(p * (x - xc) for p, xc in zip(self.pu, self.x, strict=True) if xc < x)
        return up - down + sum(m for m, xc in zip(self.mu, self.x, strict=True) if xc < x)

    def zero_shear(self) -> float:
        # between the columns: B (q0 x + k x^2 / 2) = P_u1
        q0, k = self.q_left, (self.q_right - self.q_left) / self.L
        if abs(k) < 1e-12:
            return self.pu[0] / (self.B * q0)
        return (-q0 + math.sqrt(q0 * q0 + 2 * k * self.pu[0] / self.B)) / k


def horizontal(s: dict) -> bool:
    return any(s[k] for k in ("h1_along_kn", "h2_along_kn", "h1_across_kn", "h2_across_kn"))


def service_q(s: dict, Lm: float, Bm: float, e_mm: float, my: float) -> tuple[float, float]:
    """Corner pressures: the mean, the eccentric load along and the moment across, each by the middle-third formula."""
    P = s["p1_service_kn"] + s["p2_service_kn"]
    mean = P * (1 + s["self_weight_pct"] / 100) / (Lm * Bm)
    var = P * abs(e_mm) / 1000 * 6 / (Bm * Lm * Lm) + abs(my) * 6 / (Lm * Bm * Bm)
    return mean + var, mean - var


def shift(s: dict, D: float) -> tuple[float, float]:
    """(the horizontal shears' share of the eccentricity along, mm; the service moment across at the underside, kN m) at depth D."""
    P = s["p1_service_kn"] + s["p2_service_kn"]
    return (s["h1_along_kn"] + s["h2_along_kn"]) * D / P, s["m1_across_knm"] + s["m2_across_knm"] + (s["h1_across_kn"] + s["h2_across_kn"]) * D / 1000


def band_by_hand(pu: float, mb: float, Bm: float, c: float, d: float) -> tuple[float, float, bool]:
    """(moment at the face on the heavier side, kN m; shear beyond d from it, kN; whether the pressure is a triangle) for a column's load
    and moment across spread across the width. The pressure as a shape: a trapezoid, or a triangle with its resultant at e from the axis;
    each part beyond a section taken as a trapezoid or triangle, by its resultant and centroid. c, d in m."""
    h = Bm / 2
    e = abs(mb) / pu
    if e <= Bm / 6 + 1e-12:
        y0, q_edge = -h, pu / Bm * (1 + 6 * e / Bm)

        def q(y: float) -> float:
            return pu / Bm * (1 + 12 * e * y / Bm ** 2)
    else:
        n = 3 * (h - e)  # length in contact
        y0, q_edge = h - n, 2 * pu / n

        def q(y: float) -> float:
            return max(q_edge * (y - y0) / n, 0.0)

    def part(y: float) -> tuple[float, float]:  # (resultant, its distance from y) of the pressure beyond y
        start = max(y, y0)
        if start >= h:
            return 0.0, 0.0
        a, q1 = h - start, q(start)
        r = a * (q1 + q_edge) / 2
        arm = (start - y) + a * (q1 + 2 * q_edge) / (3 * (q1 + q_edge))
        return r, arm

    r, arm = part(c)
    return r * arm, part(c + d)[0], y0 > -h


def stability_by_hand(s: dict, d: dict) -> dict:
    """Sliding and overturning from the service loads (Cl. 20.1, 20.2), the dead weight about its own centroid."""
    L, B, D = d["L"] / 1000, d["B"] / 1000, d["D"] / 1000
    W = 25 * L * B * D
    pd = [s["pd1_service_kn"], s["pd2_service_kn"]]
    xs = [d["x1"] / 1000, d["x2"] / 1000]
    dead = sum(pd) + W
    x_dead = (pd[0] * xs[0] + pd[1] * xs[1] + W * L / 2) / dead  # centroid of the dead weight from the left end
    hx, hy = s["h1_along_kn"] + s["h2_along_kn"], s["h1_across_kn"] + s["h2_across_kn"]
    out = {"w_f": W, "pd": sum(pd), "h": math.hypot(hx, hy), "r": s["friction"] * 0.9 * dead, "overturning": []}
    m_x = s["m1_service_knm"] + s["m2_service_knm"] + hx * D
    if abs(m_x) > 1e-9:
        out["overturning"].append(("overturning_along", abs(m_x), dead * ((L - x_dead) if m_x > 0 else x_dead)))
    m_y = s["m1_across_knm"] + s["m2_across_knm"] + hy * D
    if abs(m_y) > 1e-9:
        out["overturning"].append(("overturning_across", abs(m_y), dead * B / 2))
    return out


def faces(s: dict, a: float) -> list[float]:
    d1, d2, sp = s["column1_depth_mm"], s["column2_depth_mm"], s["spacing_mm"]
    return [a - d1 / 2, a + d1 / 2, a + sp - d2 / 2, a + sp + d2 / 2]


def balance(s: dict, a: float) -> float:
    xr = (s["spacing_mm"] * s["p2_service_kn"] + 1000 * (s["m1_service_knm"] + s["m2_service_knm"])) / (s["p1_service_kn"] + s["p2_service_kn"])
    L = math.ceil(2 * (a + xr) / 50 - 1e-9) * 50
    h = Hand(s, a, L, 1000, (s["depth_mm"] or 0.0) if horizontal(s) else 0.0)  # the shears' share at the depth entered, or none
    m_pos = max(max(h.moment(f / 1000) for f in faces(s, a)), 0.0)
    g0, g1 = faces(s, a)[1] / 1000, faces(s, a)[2] / 1000
    xz = h.zero_shear()
    cand = [g0, g1] + ([xz] if g0 < xz < g1 else [])
    m_hog = max(-min(h.moment(x) for x in cand), 0.0)
    return abs(m_hog - m_pos)


def punching(s: dict, h: Hand, d: dict, dp: float) -> list[tuple[tuple[int, ...], float, float, list[tuple[float, float, float]]]]:
    """(columns, b0, V_p, the rectangles) by cases."""
    L, B = d["L"], d["B"]
    rects = []
    for i, (x, b, D) in enumerate(((d["x1"], s["column1_width_mm"], s["column1_depth_mm"]), (d["x2"], s["column2_width_mm"], s["column2_depth_mm"]))):
        x0, x1 = max(x - D / 2 - dp / 2, 0.0), min(x + D / 2 + dp / 2, L)
        rects.append((i, x0, x1, min(b + dp, B)))

    def load(x0: float, x1: float, hgt: float) -> float:
        return h.q((x0 + x1) / 2000) * (x1 - x0) * hgt / 1e6

    (i1, a0, a1, h1), (i2, b0_, b1, h2) = rects
    if b0_ < a1:  # overlapping: one outline
        inside = load(a0, a1, h1) + load(b0_, b1, h2) - load(b0_, a1, min(h1, h2))
        hmax = max(h1, h2)
        per = (2 * (b1 - a0) if hmax < B else 0.0)
        if hmax < B and min(h1, h2) >= B:
            per = 0.0
        if h1 < B and h2 < B:
            per = 2 * (b1 - a0)
        per += (h1 if a0 > 0 else 0.0) + (h2 if b1 < L else 0.0) + abs(h1 - h2)
        return [((1, 2), per, sum(h.pu) - inside, [(a0, a1, h1), (b0_, b1, h2)])]
    out = []
    for i, x0, x1, hh in rects:
        per = (2 * (x1 - x0) if hh < B else 0.0) + (hh if x0 > 0 else 0.0) + (hh if x1 < L else 0.0)
        out.append(((i + 1,), per, h.pu[i] - load(x0, x1, hh), [(x0, x1, hh)]))
    return out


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

    cover = s["clear_cover_mm"] or max(50.0, {"mild": 20, "moderate": 30, "severe": 45, "very_severe": 50, "extreme": 75}[s["exposure"]])
    same("cover", d["cover"], cover)
    P = s["p1_service_kn"] + s["p2_service_kn"]
    xr = (s["spacing_mm"] * s["p2_service_kn"] + 1000 * (s["m1_service_knm"] + s["m2_service_knm"])) / P  # moments shift the resultant
    same("x_r", d["x_r"], xr)
    L, B, a, D = d["L"], d["B"], d["a"], d["D"]
    # the plan
    if s["length_mm"] is None:
        same("L", L, math.ceil(2 * (a + xr) / 50 - 1e-9) * 50)
    else:
        same("L", L, s["length_mm"])
        if s["left_end_mm"] is None:
            same("a", a, round((L / 2 - xr) / 25) * 25)
    if s["left_end_mm"] is not None:
        same("a", a, s["left_end_mm"])
    pg = P * (1 + s["self_weight_pct"] / 100)
    if s["left_end_mm"] is None and s["length_mm"] is None:
        a_min = math.ceil(max(s["column1_depth_mm"] / 2, s["spacing_mm"] - 2 * xr + s["column2_depth_mm"] / 2) / 25 - 1e-9) * 25
        side = math.sqrt(pg / s["sbc_kn_m2"]) * 1000
        grid = [g for g in (a_min + 25 * k for k in range(int((s["spacing_mm"] + side) / 25) + 1))
                if math.ceil(2 * (g + xr) / 50 - 1e-9) * 50 - g - s["spacing_mm"] >= s["column2_depth_mm"] / 2]

        d0 = s["depth_mm"] or 0.0  # the ranking takes the horizontal shears' share at the depth entered, or none

        def longer(g: float) -> bool:  # the least width the pressure allows is no more than the length
            Lg = math.ceil(2 * (g + xr) / 50 - 1e-9) * 50
            de, my0 = shift(s, d0)
            eg = (g + xr) - Lg / 2 + de
            area = pg / s["sbc_kn_m2"]  # m2; the eccentricity adds a little, so test the width that passes
            Bg = max(max(s["column1_width_mm"], s["column2_width_mm"]) + 100, math.ceil(area / (Lg / 1000) * 1000 / 50 - 1e-9) * 50)
            while True:
                qa, qb = service_q(s, Lg / 1000, Bg / 1000, eg, my0)
                if qa <= s["sbc_kn_m2"] + 1e-9 and qb >= -1e-9:
                    break
                Bg += 50
            return Bg <= Lg

        pool = [g for g in grid if longer(g)] or grid
        best = min(balance(s, g) for g in pool)
        n += 1
        if (a in pool) != bool(pool) or longer(a) != longer(pool[0]):
            bad.append(f"{name}: left end {a} gives a footing wider than long where a longer one exists")
        n += 1
        if balance(s, a) > best + 1e-6:
            bad.append(f"{name}: left end {a} does not balance the moments ({balance(s, a):.3f} against {best:.3f} kN m)")
    Lm, Bm = L / 1000, B / 1000
    de, my = shift(s, D)  # the horizontal shears turn the footing about its underside, D below their line of action
    e = (a + xr) - L / 2 + de
    same("e", d["e"], e, 1e-6)
    same("m_across", d["m_across"], my, 1e-6)
    q_max, q_min = service_q(s, Lm, Bm, e, my)
    same("q_max", d["q_max"], q_max)
    same("q_min", d["q_min"], q_min)
    if q_max > s["sbc_kn_m2"] + 1e-6 or q_min < -1e-6:
        bad.append(f"{name}: pressures {q_max:.1f} / {q_min:.1f} outside the limits")
    widened = any("widened" in i["title"].lower() for sec in res["sheet"]["sections"] for i in sec["items"])
    if s["width_mm"] is None:
        b_min = max(s["column1_width_mm"], s["column2_width_mm"]) + 100
        q_less, q_less_min = service_q(s, Lm, (B - 50) / 1000, e, my)
        n += 1
        if B - 50 >= b_min and q_less <= s["sbc_kn_m2"] and q_less_min >= 0 and not widened:
            bad.append(f"{name}: width {B} is not the least at its own depth ({B - 50} gives {q_less:.1f} kN/m2)")
    h = Hand(s, a, L, B, D)
    same("q_u_left", d["q_u_left"], h.q_left)
    same("q_u_right", d["q_u_right"], h.q_right)
    # moments and shears at the faces (outside the columns the point loads give the same as the spread ones)
    for f, me, ve in zip(faces(s, a), d["m_faces"], d["v_faces"], strict=True):
        same(f"M at {f:.0f}", me, h.moment(f / 1000), 1e-6)
        same(f"V at {f:.0f}", ve, h.shear(f / 1000 + (1e-12 if f in (faces(s, a)[1], faces(s, a)[3]) else -1e-12)), 1e-6)
    g0, g1 = faces(s, a)[1] / 1000, faces(s, a)[2] / 1000
    xz = h.zero_shear()
    cand = [g0, g1] + ([xz] if g0 < xz < g1 else [])
    m_hog = max(-min(h.moment(x) for x in cand), 0.0)
    same("m_hog", d["m_hog"], m_hog, 1e-7)
    same("m_pos", d["m_pos"], max(max(h.moment(f / 1000) for f in faces(s, a)), 0.0), 1e-7)
    # flexure along
    dt, db, dtop = d["d_t"], d["d_b"], d["d_top"]
    layer = max(d["dia_across"], d["dia_dist"])
    same("d_t", dt, D - cover - d["dia_across"] / 2)
    same("d_b", db, D - cover - layer - d["dia_bottom"] / 2)
    same("d_top", dtop, D - cover - d["dia_top"] / 2)
    rmin = 0.0015 if fy <= 250 else 0.0012
    for key, m, dd in (("bottom", d["m_pos"], db), ("top", d["m_hog"], dtop)):
        asf = steel(m, B, dd, fck, fy)
        same(f"as_flex_{key}", d[f"as_flex_{key}"], asf, 3e-3)
        req = max(asf, rmin * B * D)
        same(f"as_{key}", d[f"as_{key}"], req, 3e-3)
        dia, n_b, sp = d[f"dia_{key}"], d[f"n_{key}"], d[f"s_{key}"]
        same(f"as_prov_{key}", d[f"as_prov_{key}"], n_b * math.pi * dia * dia / 4, 1e-6)
        if d[f"as_prov_{key}"] < req * (1 - 3e-3):
            bad.append(f"{name}: {key} steel {d[f'as_prov_{key}']:.0f} below {req:.0f}")
        if sp > min(3 * dd, 300) + 1e-9 or sp < 100 - 1e-9 or (n_b - 1) * sp > B - 2 * cover - dia + 1e-6:
            bad.append(f"{name}: {key} bars {n_b} at {sp} do not fit the rules")
    # development along, at the stress of each section
    for x, req, avail in d["anchor_bottom"]:
        m = h.moment(x / 1000)
        want = l_d(d["dia_bottom"], fck, fy) * min(steel(m, B, db, fck, fy) / d["as_prov_bottom"], 1.0)
        same(f"anchor bottom at {x:.0f}", req, want, 3e-3)
        same(f"available at {x:.0f}", avail, min(x, L - x) - cover)
        r_b = (2 if fy <= 250 else 4) * d["dia_bottom"]
        cap = avail - (r_b + d["dia_bottom"]) + 8 * d["dia_bottom"] if d["bent_bottom"] else avail
        if want > cap * (1 + 3e-3):
            bad.append(f"{name}: bottom bars not developed at {x:.0f} ({want:.0f} > {cap:.0f})")
    if d["m_hog"] > 0:
        want = l_d(d["dia_top"], fck, fy) * min(steel(d["m_hog"], B, dtop, fck, fy) / d["as_prov_top"], 1.0)
        same("anchor top", d["anchor_top"][0], want, 3e-3)
        avail = min(d["x_hog"], L - d["x_hog"]) - cover
        if want > avail + 1e-6 and not d["bent_top"]:
            bad.append(f"{name}: top bars not developed")
    # across: the bands
    mid = ((d["x1"] + s["column1_depth_mm"] / 2) + (d["x2"] - s["column2_depth_mm"] / 2)) / 2
    for i, (bd, x, b, Dc, pu) in enumerate(zip(d["bands"], (d["x1"], d["x2"]), (s["column1_width_mm"], s["column2_width_mm"]),
                                             (s["column1_depth_mm"], s["column2_depth_mm"]), h.pu, strict=True), start=1):
        lo, hi = max(x - Dc / 2 - 0.75 * dt, 0.0), min(x + Dc / 2 + 0.75 * dt, L)
        lo, hi = (lo, min(hi, mid)) if i == 1 else (max(lo, mid), hi)
        same(f"band {i} width", bd["w"], hi - lo)
        a_t = (B - b) / 2
        mb = h.mb[i - 1]
        same(f"band {i} moment across", bd["mb"], mb, 1e-6)
        m_t, v_t, tri = band_by_hand(pu, mb, Bm, b / 2000, dt / 1000)
        if not mb:
            n += 1
            if abs(m_t - pu / Bm * (a_t / 1000) ** 2 / 2) > 1e-9 * m_t:
                bad.append(f"{name}: band {i} by shape {m_t} against the uniform formula")
        same(f"band {i} moment", bd["m"], m_t)
        n += 1
        if (bd["contact"] < B - 1e-6) != tri:
            bad.append(f"{name}: band {i} contact {bd['contact']} of {B}, by hand {'a triangle' if tri else 'full'}")
        if s["width_mm"] is None and any("bears on the soil" in f["message"] for f in res["sheet"]["flags"]):
            n += 1
            if not any(abs(m) / pu_ >= (B - 50) / 2000 - 1e-9 for m, pu_ in zip(h.mb, h.pu, strict=True)):
                bad.append(f"{name}: widened for a band's uplift, yet {B - 50} would bear")
        asf = steel(m_t, hi - lo, dt, fck, fy)
        same(f"band {i} as_flex", bd["as_flex"], asf, 3e-3)
        req = max(asf, rmin * (hi - lo) * D)
        same(f"band {i} as_req", bd["as_req"], req, 3e-3)
        if bd["as_prov"] < req * (1 - 3e-3) or bd["s"] > min(3 * dt, 300) + 1e-9 or bd["s"] < 100 - 1e-9:
            bad.append(f"{name}: band {i} bars {bd['n']} at {bd['s']} short of the rules")
        want = l_d(d["dia_across"], fck, fy) * min(asf / bd["as_prov"], 1.0)
        same(f"band {i} anchorage", bd["ld_req"], want, 3e-3)
        r_b = (2 if fy <= 250 else 4) * d["dia_across"]
        cap = a_t - cover - (r_b + d["dia_across"]) + 8 * d["dia_across"] if bd["bent"] else a_t - cover
        if want > cap * (1 + 3e-3):
            bad.append(f"{name}: band {i} bars not developed ({want:.0f} > {cap:.0f})")
        if a_t > dt:
            v = v_t
            if not mb:
                n += 1
                if abs(v - pu / Bm * (a_t - dt) / 1000) > 1e-9 * v:
                    bad.append(f"{name}: band {i} shear by shape {v} against the uniform formula")
            same(f"band {i} shear", bd["v"], v)
            tau, tc = v * 1e3 / ((hi - lo) * dt), tau_c(fck, 100 * bd["as_prov"] / ((hi - lo) * dt))
            same(f"band {i} tau_c", bd["tc"], tc, 0.03)
            if not s["depth_mm"] and tau > tc * 1.03:
                bad.append(f"{name}: band {i} one-way shear fails by hand")
    dist_need = rmin * 1000 * D
    if math.pi * d["dia_dist"] ** 2 / 4 * 1000 / d["s_dist"] < dist_need * (1 - 1e-9) or d["s_dist"] > min(3 * (D - cover - d["dia_dist"] / 2), 300):
        bad.append(f"{name}: steel across outside the bands below the minimum")
    # one-way shear along at d from the faces
    f = faces(s, a)
    want_sections = []
    for x, inner in ((f[0] - db, False), (f[1] + dtop, True), (f[2] - dtop, True), (f[3] + db, False)):
        if 0 < x < L and (not inner or f[1] < x < f[2]):
            want_sections.append(x)
    n += 1
    if [round(sc["x"], 1) for sc in d["shear"]] != [round(x, 1) for x in want_sections]:
        bad.append(f"{name}: shear sections {[sc['x'] for sc in d['shear']]} against {want_sections}")
    for sc in d["shear"]:
        x = sc["x"] / 1000
        same(f"V at {sc['x']:.0f}", sc["v"], h.shear(x), 1e-6)
        m = h.moment(x)
        top = m < 0
        dd = dtop if top else db
        tau = abs(h.shear(x)) * 1e3 / (B * dd)
        tc = tau_c(fck, 100 * (d["as_prov_top"] if top else d["as_prov_bottom"]) / (B * dd))
        same(f"tau at {sc['x']:.0f}", sc["tau"], tau)
        same(f"tau_c at {sc['x']:.0f}", sc["tc"], tc, 0.03)
        if not s["depth_mm"] and tau > tc * 1.03:
            bad.append(f"{name}: one-way shear at {sc['x']:.0f} fails by hand ({tau:.3f} > {tc:.3f})")
    # punching
    dp = (dt + db) / 2
    hand_p = punching(s, h, d, dp)
    n += 1
    if [tuple(p["cols"]) for p in d["punching"]] != [c for c, _, _, _ in hand_p]:
        bad.append(f"{name}: punching groups {[p['cols'] for p in d['punching']]} against {[c for c, _, _, _ in hand_p]}")
    else:
        for p, (cols, b0, vp, rr) in zip(d["punching"], hand_p, strict=True):
            same(f"b0 {cols}", p["b0"], b0)
            same(f"V_p {cols}", p["vp"], vp)
            dims = [(s["column1_width_mm"], s["column1_depth_mm"]), (s["column2_width_mm"], s["column2_depth_mm"])]
            ks = min(min(0.5 + min(dims[c - 1]) / max(dims[c - 1]), 1.0) for c in cols)
            allow = ks * 0.25 * math.sqrt(fck)
            same(f"allow {cols}", p["allow"], allow)
            tau = moments_by_hand(name, p, cols, vp, rr, dp, L, lambda r: r[2] >= B - 1e-9, [d["x1"], d["x2"]], h.pu, h.mu, h.mb, same, bad)
            same(f"tau {cols}", p["tau"], tau)
            if not s["depth_mm"] and tau > allow + 1e-9:
                bad.append(f"{name}: punching {cols} fails by hand ({tau:.3f} > {allow:.3f})")
    # bearing at the column bases
    for i, (bg, x, b, Dc, pu) in enumerate(zip(d["bearing"], (d["x1"], d["x2"]), (s["column1_width_mm"], s["column2_width_mm"]),
                                             (s["column1_depth_mm"], s["column2_depth_mm"]), h.pu, strict=True), start=1):
        along = min(2 * min(x, L - x), Dc + 4 * D) / Dc  # the frustum's base along, within the footing and at 1 in 2
        across = min(B, b + 4 * D) / b
        same(f"bearing ratio {i}", bg["ratio"], min(along, across, 2.0))
        same(f"bearing stress {i}", bg["sigma"], pu * 1e3 / (b * Dc))
    # sliding and overturning, where the dead loads are given (Cl. 20.1, 20.2)
    st = d["stability"]
    if s["pd1_service_kn"] is None:
        n += 1
        if st is not None:
            bad.append(f"{name}: stability reported without dead loads")
        return n, bad
    hs = stability_by_hand(s, d)
    for k in ("w_f", "pd", "h", "r"):
        same(f"stability {k}", st[k], hs[k])
    checks = {i["id"]: i for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check"}
    if hs["h"] > 0:
        same("sliding factor", st["fs"], hs["r"] / hs["h"])
        n += 1
        if checks["sliding"]["ok"] != (hs["r"] / hs["h"] >= 1.4):
            bad.append(f"{name}: sliding verdict")
    n += 1
    if [o["id"] for o in st["overturning"]] != [o[0] for o in hs["overturning"]]:
        bad.append(f"{name}: overturning about {[o['about'] for o in st['overturning']]} against {[o[0] for o in hs['overturning']]}")
    else:
        for o, (oid, mo, mr) in zip(st["overturning"], hs["overturning"], strict=True):
            same(f"{oid} M_o", o["m_o"], mo)
            same(f"{oid} M_r", o["m_r"], mr)
            n += 1
            if checks[oid]["ok"] != (1.4 * mo <= 0.9 * mr):
                bad.append(f"{name}: {oid} verdict")
    return n, bad


# Earthwork (interpretation 121), arranged another way: the ring of the levelling course's plan beside the footing up to its top,
# then the whole plan up to the ground less the two columns. By hand for the base footing, 6100 x 1950 x 900, founded at 1500: plan
# 6400 x 2250 = 14.4 m2; levelling course 1.08 m3; excavation 14.4 x 1.575 = 22.68 m3; backfill (14.4 - 11.895) x 0.9 + 14.4 x 0.6
# - (0.16 + 0.2025) x 0.6 = 2.2545 + 8.64 - 0.2175 = 10.677 m3. With a working space of 300 mm and sides at 1 in 2 (EST-011): the pit
# 7000 x 2850 at its bottom, 1575 deep, 1.575 x 7.0 x 2.85 + 0.5 x 1.575^2 x 9.85 + 4/3 x 0.25 x 1.575^3 = 31.421 + 12.217 + 1.302
# = 44.941 m3 (44.94065625); the backfill gains 44.941 - 22.68, so 32.938 m3 (32.93765625).
EARTH: list[tuple[str, dict, dict[str, float] | None]] = [
    ("base founded at 1500", dict(founding_depth_mm=1500), {"pcc_m3": 1.08, "excavation_m3": 22.68, "backfill_m3": 10.677}),
    ("base, working space 300, sides 1 in 2", dict(founding_depth_mm=1500, working_space_mm=300, side_slope=0.5),
     {"pcc_m3": 1.08, "excavation_m3": 44.94065625, "backfill_m3": 32.93765625}),
    ("no levelling course, sides 1 in 1", dict(founding_depth_mm=1800, pcc_thickness_mm=0, side_slope=1.0), None),
    ("100 mm course 300 beyond, working space 450", dict(founding_depth_mm=2200, pcc_thickness_mm=100, pcc_margin_mm=300, working_space_mm=450,
                                                         side_slope=0.25), None),
    ("base, no founding depth", dict(), None),
    ("weak soil founded at 2000", dict(sbc_kn_m2=90, founding_depth_mm=2000), None),
    ("oblong columns founded at 3000", dict(column1_width_mm=300, column1_depth_mm=600, column2_width_mm=600, column2_depth_mm=300,
                                            founding_depth_mm=3000), None),
    ("founded above its own top", dict(founding_depth_mm=600), None),
]


def earth(name: str, s: dict, res: dict, worked: dict[str, float] | None) -> tuple[int, list[str]]:
    q, d = res["quantities"], res["data"]
    L, B, D = d["L"], d["B"], d["D"]
    t, m, w, slope = dig(s)
    P = (L + 2 * m) * (B + 2 * m)
    want = {"pcc_m3": P * t / 1e9}
    Df = s.get("founding_depth_mm")
    if Df is not None and Df >= D:
        cols = s["column1_width_mm"] * s["column1_depth_mm"] + s["column2_width_mm"] * s["column2_depth_mm"]
        V = prismoid(L + 2 * m + 2 * w, B + 2 * m + 2 * w, Df + t, slope)
        want["excavation_m3"] = V / 1e9
        want["backfill_m3"] = ((P - L * B) * D + (P - cols) * (Df - D) + V - P * (Df + t)) / 1e9  # and all the pit adds beyond the course
    elif "excavation_m3" in q or "backfill_m3" in q:
        return 1, [f"{name}: earthwork measured without a founding depth below the footing's top"]
    bad = [f"{name}: {k} engine {q.get(k)} hand {v:.4f}" for k, v in want.items() if q.get(k) is None or abs(q[k] - v) > 0.0005 + 1e-9]
    if worked:
        bad += [f"{name}: {k} hand {want.get(k)} worked {v}" for k, v in worked.items() if abs(want.get(k, -1) - v) > 1e-9]
    if Df is not None and Df < D and not any("founding depth" in f["message"] for f in res["sheet"]["flags"]):
        bad.append(f"{name}: no warning for a founding depth above the footing's top")
    return len(want), bad


def sabotage() -> dict[str, bool]:
    """Run faulty engines on the cases with moments across and horizontal shears; the comparison must report each."""
    from app.modules.structural.domain import combined_footing as cf

    def run(name: str) -> list[str]:
        s = dict(BASE, **dict(CASES)[name])
        return check(name, s, design_combined_footing(CombinedFootingInput(**s)))[1]

    out = {}
    real_pr, real_e, real_st = cf.across_pressure, cf.eccentricity, cf.stability
    try:  # the bands designed for their column's load alone, the moment across left out
        cf.across_pressure = lambda pu, mu, B: real_pr(pu, 0.0, B)
        out["the bands without the moments across"] = any("band 2 moment engine" in b for b in run("moment across at column 2"))
    finally:
        cf.across_pressure = real_pr
    try:  # the horizontal shears' moment about the underside left out of the pressure along
        cf.eccentricity = lambda plan, D=0.0: real_e(plan, 0.0)
        out["the shears' moment left out along"] = any(": e engine" in b for b in run("horizontal shears both ways"))
    finally:
        cf.eccentricity = real_e
    try:  # sliding resisted by friction on the whole service load
        def whole(inp: CombinedFootingInput, plan: object, D: float) -> object:
            st = real_st(inp, plan, D)  # type: ignore[arg-type]
            if st is not None:
                st.r = inp.friction * 0.9 * (inp.p1_service_kn + inp.p2_service_kn + st.w_f)
            return st
        cf.stability = whole  # type: ignore[assignment]
        out["sliding on the whole service load"] = any("stability r engine" in b for b in run("horizontal shears both ways"))
    finally:
        cf.stability = real_st
    real_along = cf.Punch.m_along
    try:  # the moment about a perimeter cut by the end taken as the columns' moments alone, the loads' offset left out
        cf.Punch.m_along = property(lambda self: self.m_cols - self.m_pressure)  # type: ignore[assignment, method-assign]
        out["the loads' offset from the perimeter's centroid left out"] = any("(1,) L m engine" in b for b in run("moment against the property line"))
    finally:
        cf.Punch.m_along = real_along  # type: ignore[method-assign]
    real_alpha = cf.punching.alpha
    try:  # alpha of Cl. 31.3.3 with a_1 and a_2 the wrong way round
        cf.punching.alpha = lambda a1, a2: real_alpha(a2, a1)
        out["alpha with a_1 and a_2 swapped"] = any("L gamma engine" in b for b in run("property line at column 1"))
    finally:
        cf.punching.alpha = real_alpha
    return out


def main() -> int:
    bad: list[str] = []
    defaults = CombinedFootingInput().model_dump()
    if defaults != BASE:
        bad.append(f"engine defaults differ from BASE: { {k: (defaults.get(k), BASE.get(k)) for k in set(defaults) | set(BASE) if defaults.get(k) != BASE.get(k)} }")
    base = design_combined_footing(CombinedFootingInput(**BASE))
    n_total = 0
    if base["status"] != "ok":
        bad.append(f"base: engine reports {base['status']}")
    else:
        for key, want in BASE_EXPECTED.items():
            n_total += 1
            if abs(base["data"][key] - want) > 1e-6 * max(1, abs(want)):
                bad.append(f"base: {key} engine {base['data'][key]} expected {want}")
        n, b0 = check("base", BASE, base)
        n_total += n
        bad += b0
    wname, wdata, wband = WORKED_ACROSS
    wres = design_combined_footing(CombinedFootingInput(**dict(BASE, **dict(CASES)[wname])))
    for key, want in wdata.items():
        n_total += 1
        if abs(wres["data"][key] - want) > 0.006 * max(1, abs(want)) / 100 + 0.006:
            bad.append(f"{wname}: {key} engine {wres['data'][key]} worked by hand {want}")
    n_total += 1
    if abs(wres["data"]["bands"][1]["m"] - wband) > 0.05:
        bad.append(f"{wname}: band 2 moment engine {wres['data']['bands'][1]['m']} worked by hand {wband}")
    n_cases = 0
    for name, ov in CASES:
        s = dict(BASE, **ov)
        res = design_combined_footing(CombinedFootingInput(**s))
        if res["status"] == "stopped":
            bad.append(f"{name}: stopped unexpectedly: {res['stop_message']}")
            continue
        if res["status"] != "ok":
            failed = [i["id"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check" and not i["ok"]]
            if not (s.get("depth_mm") and all(f.startswith(("shear", "punching")) for f in failed)):
                bad.append(f"{name}: engine reports Not OK: {failed}")
        n, b1 = check(name, s, res)
        n_cases += n
        bad += b1
    n_earth = 0
    for name, ov, worked in EARTH:
        s = dict(BASE, **ov)
        n, b1 = earth(name, s, design_combined_footing(CombinedFootingInput(**s)), worked)
        n_earth += n
        bad += b1
    for name, ov, want in STOPS:
        res = design_combined_footing(CombinedFootingInput(**dict(BASE, **ov)))
        if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
            bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
    caught = sabotage()
    bad += [f"sabotage '{what}' was not caught" for what, found in caught.items() if not found]
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_total} results of the worked example and {n_cases} values of {len(CASES)} alternative-input cases agree with the "
          f"independent hand check; {n_earth} earthwork values of {len(EARTH)} cases and {len(STOPS)} stop state{'' if len(STOPS) == 1 else 's'} correct; "
          f"{len(caught)} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
