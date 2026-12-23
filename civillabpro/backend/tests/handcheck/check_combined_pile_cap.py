#!/usr/bin/env python3
"""Independent hand check of the pile cap for columns in a line: two (STR-065), three or four (STR-072).

From the clauses of IS 456:2000 and IS 2911 (Part 1/Sec 2):2010, by a different route where one exists:

  * the piles set out from their rows, the group on the loads' resultant to the nearest 25 mm, the plan from the piles' extent
    and the columns' reach (engine: the same rules, written apart; interpretation 236); the most piles along by counting those that
    fit between the outer columns' centres (interpretation 240);
  * the piles' reactions as the plane R = a + b x + c y that balances the loads and both moments about any point, by Cramer's rule
    (check_pile_cap.plane; engine: P/n + M x / sum x^2 about the centroid);
  * the moments along from the free body to the RIGHT of each section, a clockwise couple there hogging it (engine: the left);
    and every point outside the columns sampled at 5 mm, to show that the greatest sagging and hogging lie at a face or a line of
    piles (interpretation 237);
  * each column's share to the rows across by the normal equations of a straight line (engine: P/n + M y / sum y^2);
  * steel by bisection on the stress block of Cl. 38.1, Table 19 written out (check_pile_cap);
  * one-way shear from the free body on the column's side of the section, the piles shared by Cl. 34.2.4.2 as min(max(1/2 + u/D_p,
    0), 1) (engine: the side away from the column; interpretation 238);
  * punching: the perimeters that meet grouped by testing every pair (engine: a sweep along the cap); b_0 as the union's perimeter by
    inclusion and exclusion over every subset of the rectangles, which holds for axis-parallel rectangles because the number of
    pieces of each slice does, less its parts on the cap's edges (engine: the outline built piece by piece); the share of the
    moments by the closed form J_c = d a_1^3/6 + a_1 d^3/6 + d a_2 a_1^2/2 where the perimeter is one rectangle;
  * the arc of a pile's perimeter within the cap by sampling the circle (check_pile_cap.arc);
  * the depth, the bar and the layout searched again: the engine's depth passes by hand and 50 mm less fails with every bar; under
    "fewest piles", every layout with fewer piles fails and none of as many passes with less concrete;
  * the schedule and the take-off by hand, the earthwork as a prismoid in closed form.

Run:  python tests/handcheck/check_combined_pile_cap.py
"""

from __future__ import annotations

import itertools
import math
import pathlib
import sys
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import check_pile_cap as rect  # noqa: E402  (Table 19, the stress block, Cramer's rule, the sampled arc)
from earthwork_by_hand import dig, prismoid  # noqa: E402  (earthwork by hand)

from app.modules.structural.domain.combined_pile_cap import CombinedPileCapInput, design_combined_pile_cap  # noqa: E402

BASE = dict(
    mark="CPC1", column1_width_mm=500, column1_depth_mm=500, column1_bar_dia_mm=20, p1_service_kn=2500, m1_along_knm=0, m1_across_knm=0,
    column2_width_mm=600, column2_depth_mm=600, column2_bar_dia_mm=20, p2_service_kn=3500, m2_along_knm=0, m2_across_knm=0, spacing_mm=3600,
    columns=2, column3_width_mm=500, column3_depth_mm=500, column3_bar_dia_mm=20, p3_service_kn=2500, m3_along_knm=0, m3_across_knm=0,
    column4_width_mm=500, column4_depth_mm=500, column4_bar_dia_mm=20, p4_service_kn=2500, m4_along_knm=0, m4_across_knm=0, spacing23_mm=3600,
    spacing34_mm=3600,
    load_factor=1.5, unit_weight_kn_m3=25, layout="auto", pile_dia_mm=500, pile_action="friction", pile_spacing_mm=None, safe_load_kn=1000,
    uplift_kn=0, embedment_mm=75, pile_bar_dia_mm=16, overhang_mm=150, depth_mm=None, founding_depth_mm=None, pcc_thickness_mm=75, pcc_margin_mm=150,
    working_space_mm=0, side_slope=0, fck=25, fy=415, exposure="moderate", clear_cover_mm=None, max_aggregate_mm=20, bar_dia_mm=None,
)

# By hand for the defaults: the resultant 3600 x 3500 / 6000 = 2100 from column 1, so the columns stand at -2100 and +1500. Eight
# piles 4 x 2 at 1500: x = +/-750, +/-2250, y = +/-750; L = 3 x 1500 + 800 = 5300, B = 1500 + 800 = 2300. The moment about the
# centroid is 2500 x (-2.1) + 3500 x 1.5 = 0, so each pile takes 1.5 x 6000 / 8 = 1125 kN factored; the line at -750 sees 2 x 1125 x
# 1.5 - 1.5 x 2500 x 1.35 = -1687.5 kN m, the greatest hogging. Seven piles in any layout fail (6000 / 7 > 857, 6 x 1 too).
BASE_EXPECTED = dict(layout="4x2", n=8, L=5300.0, B=2300.0, D=1100.0, dia=16, cover=75.0, setout=2100.0)

CASES: list[tuple[str, dict] | tuple[str, dict, set[str]]] = [
    ("lighter, three in a row", dict(p1_service_kn=900, p2_service_kn=1100, spacing_mm=2400)),
    ("four in a row", dict(p1_service_kn=1400, p2_service_kn=1900, spacing_mm=2400, column1_width_mm=450, column1_depth_mm=450,
                           column2_width_mm=500, column2_depth_mm=500)),
    ("moments both ways", dict(m1_along_knm=300, m2_along_knm=-200, m1_across_knm=150, m2_across_knm=250)),
    ("columns close, one perimeter", dict(spacing_mm=1000, p1_service_kn=1500, p2_service_kn=1800)),
    ("columns close, 3 x 2 entered", dict(spacing_mm=1100, p1_service_kn=2000, p2_service_kn=2000, layout="3x2")),
    ("equal columns close, one perimeter with moments", dict(spacing_mm=1100, column2_width_mm=500, column2_depth_mm=500, p1_service_kn=2000,
                                                          p2_service_kn=2400, m1_along_knm=250, m2_along_knm=150, m1_across_knm=120,
                                                          m2_across_knm=80)),
    ("heavy, bearing fails", dict(p1_service_kn=4000, p2_service_kn=5000, spacing_mm=4000), {"bearing_1"}),
    ("3 x 2 entered, overloaded", dict(layout="3x2"), {"pile_load"}),
    ("depth entered", dict(depth_mm=900)),
    ("depth entered, deep", dict(depth_mm=1600, bar_dia_mm=20)),
    ("moments one way, a long row", dict(p1_service_kn=800, p2_service_kn=1000, m1_along_knm=-1500, m2_along_knm=-1500, uplift_kn=300, spacing_mm=3000)),
    ("piles pulled, 2 x 2 entered", dict(p1_service_kn=500, p2_service_kn=700, m1_along_knm=-800, m2_along_knm=-800, uplift_kn=250, spacing_mm=2000,
                                         layout="2x2")),
    ("three rows", dict(p1_service_kn=5000, p2_service_kn=5000, spacing_mm=1800, layout="3x3", safe_load_kn=1300, column1_width_mm=650,
                         column1_depth_mm=650, column2_width_mm=650, column2_depth_mm=650)),
    ("end bearing, wider spacing entered", dict(pile_action="end_bearing", pile_spacing_mm=1600, safe_load_kn=1200)),
    ("M30 and Fe 500, a 20 mm bar", dict(fck=30, fy=500, bar_dia_mm=20, p2_service_kn=3000)),
    ("a column beyond the piles", dict(layout="2x2", p1_service_kn=1200, p2_service_kn=1500, spacing_mm=2200)),
    ("small piles", dict(pile_dia_mm=350, safe_load_kn=450, p1_service_kn=900, p2_service_kn=1200, spacing_mm=2000, column1_depth_mm=400,
                         column1_width_mm=400, column2_depth_mm=450, column2_width_mm=450)),
    ("cover entered, severe", dict(exposure="severe", clear_cover_mm=90, fck=30)),
    ("long column across", dict(column2_width_mm=1200, column2_depth_mm=400, p2_service_kn=3000, m2_across_knm=-400)),
    ("five in a row, entered", dict(layout="5x1", p1_service_kn=1600, p2_service_kn=2200, spacing_mm=4500)),
    ("six by two, heavy", dict(p1_service_kn=5000, p2_service_kn=6000, spacing_mm=5000, column1_width_mm=700, column1_depth_mm=700,
                               column2_width_mm=750, column2_depth_mm=750)),
    # three and four columns (STR-072, interpretation 240)
    ("three columns", dict(columns=3)),
    ("three columns light, one row", dict(columns=3, p1_service_kn=600, p2_service_kn=800, p3_service_kn=600, spacing_mm=2000, spacing23_mm=2000,
                                          column1_width_mm=400, column1_depth_mm=400, column2_width_mm=400, column2_depth_mm=400,
                                          column3_width_mm=400, column3_depth_mm=400)),
    ("three columns close, one perimeter round all three", dict(columns=3, spacing_mm=1000, spacing23_mm=1000, p1_service_kn=1500,
                                                                p2_service_kn=1800, p3_service_kn=1500)),
    ("three columns close, deep entered: the outer perimeters meet too", dict(columns=3, spacing_mm=1000, spacing23_mm=1000, p1_service_kn=1500,
                                                                             p2_service_kn=1800, p3_service_kn=1500, depth_mm=1800)),
    ("three columns, moments both ways", dict(columns=3, m1_along_knm=200, m2_along_knm=-150, m3_along_knm=300, m1_across_knm=100,
                                              m2_across_knm=150, m3_across_knm=-120)),
    ("three columns at unequal spacings, end bearing", dict(columns=3, spacing_mm=2400, spacing23_mm=4200, pile_action="end_bearing",
                                                           safe_load_kn=1400, p3_service_kn=3000)),
    ("four columns", dict(columns=4)),
    ("four columns at 3000, the middle ones heavy", dict(columns=4, spacing_mm=3000, spacing23_mm=3000, spacing34_mm=3000, p1_service_kn=1500,
                                                         p2_service_kn=3000, p3_service_kn=3000, p4_service_kn=1500)),
    ("four columns, 8 x 2 entered", dict(columns=4, layout="8x2")),
    ("two columns far apart, rows of up to 8 tried", dict(spacing_mm=9000)),
]

STOPS = [
    ("one row with a moment across", dict(layout="4x1", m1_across_knm=50), "Piles in one row along L cannot resist a moment across"),
    ("a row in tension under a column", dict(layout="4x2", m2_across_knm=3000), "Column 2's moment across puts a row of piles"),
    ("no layout carries", dict(safe_load_kn=100), "No layout up to 18 piles carries the loads"),
    ("four columns, no layout carries", dict(columns=4, safe_load_kn=300), "No layout up to 24 piles carries the loads"),
]

EARTH = [
    ("base, founded at 2000", dict(founding_depth_mm=2000), None),
    ("working space and slopes", dict(founding_depth_mm=1800, working_space_mm=300, side_slope=0.5, pcc_thickness_mm=100, pcc_margin_mm=100), None),
    ("founding depth above the cap", dict(founding_depth_mm=800), None),
    ("three in a row, no levelling course", dict(p1_service_kn=900, p2_service_kn=1100, spacing_mm=2400, pcc_thickness_mm=0, founding_depth_mm=2500),
     None),
]

ROWS = tuple((nx, ny) for ny in (1, 2, 3) for nx in range(2, 9) if nx >= ny)
DIAS = rect.DIAS


def centres(s: dict) -> list[float]:
    """Each column's centre from column 1's: the spacings added in turn."""
    out, x = [0.0], 0.0
    for key in ("spacing_mm", "spacing23_mm", "spacing34_mm")[:s["columns"] - 1]:
        x += s[key]
        out.append(x)
    return out


def setout(s: dict) -> float:
    """The resultant of the service loads from column 1, as the balance of moments about column 1, to the nearest 25 mm."""
    ps = [s[f"p{k}_service_kn"] for k in range(1, s["columns"] + 1)]
    e = sum(p * x for p, x in zip(ps, centres(s), strict=True)) / sum(ps)
    return math.floor(e / 25 + 0.5) * 25


def pile_spacing(s: dict) -> float:
    return s["pile_spacing_mm"] or math.ceil((3.0 if s["pile_action"] == "friction" else 2.5) * s["pile_dia_mm"] / 50 - 1e-9) * 50


def most_along(s: dict) -> int:
    """Count the piles that fit at the spacing from one outer column's centre to the other's, add one, keep within 6 to 8."""
    span, sp, n = centres(s)[-1], pile_spacing(s), 1
    while n * sp <= span + 1e-9:
        n += 1
    return min(max(n + 1, 6), 8)


def hand_layout(s: dict, key: str) -> dict:
    nx, ny = (int(v) for v in key.split("x"))
    dp, e = s["pile_dia_mm"], s["overhang_mm"]
    sp = pile_spacing(s)
    a = setout(s)
    cols = []
    for k, x in enumerate((xc - a for xc in centres(s)), start=1):
        b, D = s[f"column{k}_width_mm"], s[f"column{k}_depth_mm"]
        cols.append(dict(k=k, x=x, b=b, D=D, lo=x - D / 2, hi=x + D / 2, p=s[f"p{k}_service_kn"], m=s[f"m{k}_along_knm"], mb=s[f"m{k}_across_knm"],
                         bar=s[f"column{k}_bar_dia_mm"]))
    pts = [(-(nx - 1) * sp / 2 + i * sp, -(ny - 1) * sp / 2 + j * sp) for j in range(ny) for i in range(nx)]
    reach = max(abs(c["x"]) + c["D"] / 2 for c in cols) + 100
    L = math.ceil(max((nx - 1) * sp + dp + 2 * e, 2 * reach) / 50 - 1e-9) * 50
    B = math.ceil(max((ny - 1) * sp + dp + 2 * e, max(c["b"] for c in cols) + 200) / 50 - 1e-9) * 50
    return dict(key=key, nx=nx, ny=ny, pts=pts, sp=sp, L=L, B=B, cols=cols, a=a)


def hand_reactions(lay: dict, w: float = 0.0) -> list[float]:
    """The plane through the reactions that balances the loads and the moments about the centroid, kN."""
    cols = lay["cols"]
    p = sum(c["p"] for c in cols) + w
    mx = sum(c["p"] * c["x"] / 1000 + c["m"] for c in cols)
    my = sum(c["mb"] for c in cols)
    return rect.plane(lay["pts"], p, mx, my)


def m_right(x: float, lines: list[tuple[float, float]], cols: list[dict], gf: float) -> float:
    """The moment at x from the free body to its right (a face, or a point outside the columns), sagging positive, kN m."""
    m = sum(r * (xk - x) for xk, r in lines if xk > x) / 1000
    for c in cols:
        if c["lo"] >= x - 1e-9:
            m -= gf * c["p"] * (c["x"] - x) / 1000 + gf * c["m"]  # its load down, and its clockwise couple on the right part hogs
        elif c["hi"] > x + 1e-9:
            raise AssertionError("a section within a column")
    return m


def shares(lay: dict, c: dict, gf: float) -> list[tuple[float, float]]:
    """A column's load and moment across shared to the rows: q = a + b y with sum q = P and sum q y = M, by the normal equations."""
    ys = sorted({round(y, 6) for _, y in lay["pts"]})
    n, sy, syy = len(ys), sum(ys), sum(y * y for y in ys)
    P, M = gf * c["p"], gf * c["mb"] * 1e3
    if n == 1:
        return [(ys[0], P)]
    det = n * syy - sy * sy
    a, b = (P * syy - sy * M) / det, (n * M - sy * P) / det
    return [(y, a + b * y) for y in ys]


def k_share(u: float, dp: float) -> float:
    return rect.k_share(u, dp)


def union_b0(rects: list[tuple[float, float, float]], L: float, B: float) -> tuple[float, bool]:
    """The perimeter of the union of rectangles (lo, hi, half-height) centred on the axis, clipped to the cap, by inclusion and
    exclusion over every subset (each meet a rectangle again), less its parts on the cap's edges; and whether none of it lies there."""
    cl = [(max(lo, -L / 2), min(hi, L / 2), min(h, B / 2)) for lo, hi, h in rects]

    def per(r: tuple[float, float, float]) -> float:
        return 2 * (r[1] - r[0]) + 4 * r[2]

    total = 0.0
    for size in range(1, len(cl) + 1):
        for sub in itertools.combinations(cl, size):
            meet = (max(r[0] for r in sub), min(r[1] for r in sub), min(r[2] for r in sub))
            if meet[1] > meet[0] + 1e-9:
                total += (-1) ** (size + 1) * per(meet)
    edge = 0.0
    for end in (-1, 1):  # the union's slice at each end of the cap is as tall as the tallest rectangle reaching it
        edge += 2 * max((h for lo, hi, h in cl if (lo <= -L / 2 + 1e-9 if end < 0 else hi >= L / 2 - 1e-9)), default=0.0)
    full = sorted((lo, hi) for lo, hi, h in cl if h >= B / 2 - 1e-9)
    run, last = 0.0, -math.inf
    for lo, hi in full:
        lo = max(lo, last)
        if hi > lo:
            run += hi - lo
            last = hi
    edge += 2 * run
    return total - edge, edge <= 1e-9


def hand_trial(s: dict, key: str, D: float, dia: int) -> dict:
    fck, fy, gf, dp = float(s["fck"]), float(s["fy"]), s["load_factor"], s["pile_dia_mm"]
    c = rect.cover_of(s)
    lay = hand_layout(s, key)
    L, B, pts, cols = lay["L"], lay["B"], lay["pts"], lay["cols"]
    ru = [gf * r for r in hand_reactions(lay)]
    totals: dict[float, float] = {}
    for (x, _), r in zip(pts, ru, strict=True):
        totals[round(x, 6)] = totals.get(round(x, 6), 0.0) + r
    lines = sorted(totals.items())
    a1 = math.pi * dia * dia / 4
    rb = (2 if fy <= 250 else 4) * dia
    pct = 0.0015 if fy <= 250 else 0.0012
    d_l, d_t = D - c - dia / 2, D - c - 1.5 * dia
    h: dict = {"D": D, "dia": dia, "d_l": d_l, "d_t": d_t, "ok": True, "fail": [], "ru": ru, "lines": lines, "lay": lay}

    def fail(why: str) -> None:
        h["ok"] = False
        h["fail"].append(why)

    def spaced(sp: float, d: float, bar: int) -> bool:
        return sp >= 100 - 1e-9 and sp - bar >= max(bar, s["max_aggregate_mm"] + 5) - 1e-9 and sp <= min(3 * d, 300) + 1e-9

    # along: the faces and the lines of piles outside the columns; every 5 mm outside the columns sampled for the extremes
    secs = [cc[e] for cc in cols for e in ("lo", "hi")] + [xk for xk, _ in lines if not any(cc["lo"] - 1e-6 <= xk <= cc["hi"] + 1e-6 for cc in cols)]
    h["sections"] = {round(x, 3): m_right(x, lines, cols, gf) for x in secs}
    sampled = [m_right(-L / 2 + 5 * i, lines, cols, gf) for i in range(int(L / 5) + 1)
               if not any(cc["lo"] + 1e-6 < -L / 2 + 5 * i < cc["hi"] - 1e-6 for cc in cols)]
    h["sampled"] = (max(sampled), min(sampled))
    m_pos, m_neg = max(max(h["sections"].values()), 0.0), max(-min(h["sections"].values()), 0.0)

    def along(m: float, d: float, bar: int, sign: float, inside: float, leg: float) -> dict:
        o: dict = {"m": m, "d": d, "dia": bar, "mu_lim": rect.mu_lim(fck, fy, B, d), "ok": True}
        if m > o["mu_lim"] + 1e-9:
            o["ok"] = False
            return o
        o["as_flex"] = rect.steel(m, B, d, fck, fy)
        o["as_min"] = pct * B * D
        o["as_req"] = max(o["as_flex"], o["as_min"])
        o["s"], o["n"] = rect.bars(o["as_req"], B, bar, min(3 * d, 300), c)
        o["area"] = o["n"] * math.pi * bar * bar / 4
        rbar = (2 if fy <= 250 else 4) * bar
        o["anchors"] = {}
        for x, mx in h["sections"].items():
            if sign * mx > 1e-9:
                need = rect.ld(bar, fck, fy) * min(rect.steel(sign * mx, B, d, fck, fy) / o["area"], 1.0)
                o["anchors"][x] = (need, L / 2 - abs(x) - inside - (rbar + bar) + 8 * bar + leg)
        o["ok"] = spaced(o["s"], d, bar) and all(nd <= rm + 1e-9 for nd, rm in o["anchors"].values())
        return o

    h["bottom"] = along(m_pos, d_l, dia, 1.0, c, D - 2 * c - (rb + dia))
    if not h["bottom"]["ok"]:
        fail("bottom bars along")
    h["top"] = None
    if m_neg > 1e-9:
        first = None
        for td in ([s["bar_dia_mm"]] if s["bar_dia_mm"] else list(DIAS)):
            o = along(m_neg, D - c - td / 2, td, -1.0, c + dia, D - 2 * c - 2 * dia - ((2 if fy <= 250 else 4) * td + td))
            first = first or o
            if o["ok"]:
                h["top"] = o
                break
        h["top"] = h["top"] or first
        if not h["top"]["ok"]:
            fail("top bars along")
    if any(not o["ok"] and "as_flex" not in o for o in (h["bottom"], h["top"]) if o):
        fail("compression steel")
        return h

    # across: the bands under the columns, to the rows of piles, each stopped at the middle of the gap to a neighbour
    reach = L / 2 - c - dia / 2  # the bars' reach: the cover and half a bar from the ends
    limits = []
    for cc in cols:
        left = [(o["hi"] + cc["lo"]) / 2 for o in cols if o["x"] < cc["x"]]
        right = [(cc["hi"] + o["lo"]) / 2 for o in cols if o["x"] > cc["x"]]
        limits.append((max(cc["lo"] - 0.75 * d_t, max(left, default=-reach)), min(cc["hi"] + 0.75 * d_t, min(right, default=reach))))
    h["bands"] = []
    for cc, (lo, hi) in zip(cols, limits, strict=True):
        q = shares(lay, cc, gf)
        w = hi - lo
        m = max(0.0, max(sum(v * (g * y - cc["b"] / 2) for y, v in q if g * y > cc["b"] / 2) / 1e3 for g in (1, -1)))
        o = {"lo": lo, "hi": hi, "w": w, "shares": q, "m": m, "mu_lim": rect.mu_lim(fck, fy, w, d_t)}
        if m > o["mu_lim"] + 1e-9:
            fail(f"band {cc['k']} compression steel")
            return h
        o["as_flex"] = rect.steel(m, w, d_t, fck, fy)
        o["as_req"] = max(o["as_flex"], pct * w * D)
        o["s"] = max(math.floor(min(min(3 * d_t, 300), a1 * w / o["as_req"]) / 10 + 1e-9) * 10, 10)
        o["n"] = max(math.ceil(w / o["s"] - 1e-9), 2)
        o["area"] = o["n"] * a1
        o["need"] = rect.ld(dia, fck, fy) * min(o["as_flex"] / o["area"], 1.0)
        o["room"] = (B - cc["b"]) / 2 - c - (rb + dia) + 8 * dia + (D - 2 * c - dia - (rb + dia))
        o["v"] = max(0.0, max(sum(v * k_share(g * y - (cc["b"] / 2 + d_t), dp) for y, v in q) for g in (1, -1)))
        o["v_face"] = max(0.0, max(sum(v * k_share(g * y - cc["b"] / 2, dp) for y, v in q) for g in (1, -1)))
        o["tau"], o["tau_face"] = o["v"] * 1e3 / (w * d_t), o["v_face"] * 1e3 / (w * d_t)
        o["tc"] = rect.table19(fck, 100 * o["area"] / (w * d_t))
        if not spaced(o["s"], d_t, dia):
            fail(f"band {cc['k']} spacing")
        if o["need"] > o["room"] + 1e-9:
            fail(f"band {cc['k']} development")
        if o["tau"] > o["tc"] + 1e-12 or o["tau_face"] > rect._TC_MAX[int(fck)] + 1e-12:
            fail(f"band {cc['k']} shear")
        h["bands"].append(o)
    h["dist_s"] = math.floor(min(min(3 * d_t, 300), a1 * 1000 / (pct * 1000 * D)) / 10 + 1e-9) * 10
    if not spaced(h["dist_s"], d_t, dia):
        fail("bars across spacing")

    # one-way shear from the column's side of the section: its load (and the other's, where it stands there) less the piles there
    def near(x_s: float, g: float) -> float:
        loads = sum(gf * cc["p"] for cc in cols if g * (cc["x"] - x_s) < 0)
        return abs(loads - sum(r * (1 - k_share(g * (xk - x_s), dp)) for xk, r in lines))

    def steel_at(m: float) -> tuple[str, float, float]:
        if m < 0 and h["top"]:
            return "top", h["top"]["d"], h["top"]["area"]
        return "bottom", h["bottom"]["d"], h["bottom"]["area"]

    h["one_way"], h["faces"], h["skipped"] = {}, {}, 0
    for cc in cols:
        for g, side in ((-1.0, "left"), (1.0, "right")):
            x_f = cc["lo"] if g < 0 else cc["hi"]
            m_f = m_right(x_f, lines, cols, gf)
            _, d_f, _ = steel_at(m_f)
            h["faces"][f"{side} face of column {cc['k']}"] = (near(x_f, g), near(x_f, g) * 1e3 / (B * d_f))
            d0 = h["bottom"]["d"]
            x_try = x_f + g * d0
            beyond_end = abs(x_try) >= L / 2 - 1e-9
            reaches = any(g * (o["x"] - cc["x"]) > 0 and g * (x_try - (o["lo"] if g > 0 else o["hi"])) >= -1e-9 for o in cols if o is not cc)
            if not (beyond_end or reaches) and m_right(x_try, lines, cols, gf) < 0 and h["top"]:
                x_try = x_f + g * h["top"]["d"]
            if abs(x_try) >= L / 2 - 1e-9 or any(g * (o["x"] - cc["x"]) > 0 and g * (x_try - (o["lo"] if g > 0 else o["hi"])) >= -1e-9
                                                 for o in cols if o is not cc):
                h["skipped"] += 1
                continue
            steel, d, area = steel_at(m_right(x_try, lines, cols, gf))
            v = near(x_try, g)
            h["one_way"][f"{side} of column {cc['k']}"] = (x_try, v, v * 1e3 / (B * d), rect.table19(fck, 100 * area / (B * d)), steel)
    for where, (_x, _v, tau, tc, _st) in h["one_way"].items():
        if tau > tc + 1e-12:
            fail(f"one-way shear {where}")
    if max(t for _, t in h["faces"].values()) > rect._TC_MAX[int(fck)] + 1e-12:
        fail("shear at a face")

    # punching round each column, or both where the perimeters meet
    dm = (d_l + d_t) / 2
    rects = [(cc, cc["x"] - (cc["D"] + dm) / 2, cc["x"] + (cc["D"] + dm) / 2, (cc["b"] + dm) / 2) for cc in cols]
    # the perimeters that meet, by testing every pair and joining their groups
    group = list(range(len(rects)))
    for i, j in itertools.combinations(range(len(rects)), 2):
        if rects[i][1] < rects[j][2] - 1e-9 and rects[j][1] < rects[i][2] - 1e-9:
            gi, gj = group[i], group[j]
            group = [gi if g == gj else g for g in group]
    zones = [[r for r, g in zip(rects, group, strict=True) if g == key] for key in sorted(set(group))]
    h["punch"] = {}
    for z in zones:
        zc = [r[0] for r in z]
        b0, closed = union_b0([(lo, hi, hh) for _, lo, hi, hh in z], L, B)
        kept = [(r * (1 - k_share(min(rect.beyond(x - (lo + hi) / 2, y, (hi - lo) / 2, hh) for _, lo, hi, hh in z), dp)), x, y)
                for r, (x, y) in zip(ru, pts, strict=True)]
        within = sum(k for k, _, _ in kept)
        vp = sum(gf * cc["p"] for cc in zc) - within
        o = {"b0": b0, "closed": closed, "within": within, "vp": vp, "allow": min(min(0.5 + min(cc["b"], cc["D"]) / max(cc["b"], cc["D"]), 1.0)
                                                                                for cc in zc) * 0.25 * math.sqrt(fck)}
        o["tau_v"] = vp * 1e3 / (b0 * dm) if b0 > 0 else None
        o["tau"] = o["tau_v"]
        one = all(abs(r[3] - z[0][3]) < 1e-9 for r in z)  # one rectangle: a column's, or columns of one width merged
        o["one"] = closed and one
        if closed and one:
            lo, hi, hh = min(r[1] for r in z), max(r[2] for r in z), z[0][3]
            xb = (lo + hi) / 2
            m_l = sum(gf * cc["m"] + gf * cc["p"] * (cc["x"] - xb) / 1e3 for cc in zc) - sum(k * (x - xb) for k, x, _ in kept) / 1e3
            m_b = sum(gf * cc["mb"] for cc in zc) - sum(k * y for k, _, y in kept) / 1e3
            for m_u, aa1, aa2 in ((m_l, hi - lo, 2 * hh), (m_b, 2 * hh, hi - lo)):
                if abs(m_u) > 1e-6:
                    gamma = 1 - 1 / (1 + (2 / 3) * math.sqrt(aa1 / aa2))
                    jc = dm * aa1 ** 3 / 6 + aa1 * dm ** 3 / 6 + dm * aa2 * aa1 ** 2 / 2
                    o["tau"] += gamma * abs(m_u) * 1e6 * (aa1 / 2) / jc
        h["punch"][tuple(cc["k"] for cc in zc)] = o
        if o["tau"] is not None and o["tau"] > o["allow"] + 1e-12 and (one or not closed):
            fail(f"punching {zc[0]['k']}")
    rp = (dp + dm) / 2
    h["pile_tau"] = max(r * 1e3 / (rect.arc(x, y, rp, L / 2, B / 2) * dm) for r, (x, y) in zip(ru, pts, strict=True))
    if h["pile_tau"] > 0.25 * math.sqrt(fck) + 1e-12:
        fail("punching round a pile")
    h["ld_col"] = max(rect.ld(cc["bar"], fck, fy, True) for cc in cols)
    h["room_col"], h["ld_pile"], h["room_pile"] = D - c - 2 * dia, rect.ld(s["pile_bar_dia_mm"], fck, fy), D - s["embedment_mm"] - c
    if h["ld_col"] > h["room_col"] + 1e-9:
        fail("column bars")
    if h["ld_pile"] > h["room_pile"] + 1e-9:
        fail("pile bars")
    if D - s["embedment_mm"] < 300 - 1e-9:
        fail("edge")
    # side-face bars: 0.05 percent of D times a web as thick as the cap's least side up to 500 mm, between the bottom mats and the top bars
    h["side"] = None
    if D > 750:
        low, high = c + 2 * dia, D - c - (h["top"]["dia"] if h["top"] else 0)
        need = 0.0005 * min(500.0, L, B) * D
        opts = []
        for sd in (10, 12, 16):
            n = 1
            while n * math.pi * sd * sd / 4 < need - 1e-9 or (high - low) / (n + 1) > 300 + 1e-9:
                n += 1
            opts.append((n * math.pi * sd * sd / 4, sd, n))
        area, sd, n = min(opts, key=lambda q: (round(q[0], 6), q[1]))
        h["side"] = {"need": need, "dia": sd, "per_face": n, "area": area, "s": (high - low) / (n + 1)}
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
    lay = hand_layout(s, key)
    w = s["unit_weight_kn_m3"] * lay["L"] * lay["B"] * D / 1e9
    rs = hand_reactions(lay, w)
    return max(rs) <= s["safe_load_kn"] + 1e-9 and min(rs) >= -s["uplift_kn"] - 1e-9, rs, w


def compare(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    d = res["data"]
    key, D, dia = d["layout"], d["D"], d["dia"]
    h = hand_trial(s, key, D, dia)
    lay = h["lay"]
    bad: list[str] = []
    n = 0

    def eq(label: str, engine: float | None, hand: float | None, tol: float = 1e-3, rel: float = 1e-6) -> None:
        nonlocal n
        n += 1
        if engine is None or hand is None:
            if engine is not hand:
                bad.append(f"{name}: {label} engine {engine} hand {hand}")
            return
        if abs(engine - hand) > tol + rel * abs(hand):
            bad.append(f"{name}: {label} engine {engine} hand {hand}")

    for k in ("L", "B"):
        eq(k, d[k], lay[k])
    eq("setout", d["setout"], lay["a"])
    eq("cover", d["cover"], rect.cover_of(s))
    ok_c, rs, w = carries(s, key, D)
    eq("own weight", d["own_weight"], w)
    for i, (p, (x, y), r, q) in enumerate(zip(d["piles"], lay["pts"], rs, h["ru"], strict=True)):
        eq(f"pile {i + 1} x", p["x"], x)
        eq(f"pile {i + 1} y", p["y"], y)
        eq(f"pile {i + 1} R", p["r"], r)
        eq(f"pile {i + 1} R_u", p["r_u"], q)
    # the moments along, from the right; the sections where they peak
    secs = {round(sc["x"], 3): sc["m"] for sc in d["sections"]}
    if set(secs) != set(h["sections"]):
        bad.append(f"{name}: sections engine {sorted(secs)} hand {sorted(h['sections'])}")
    for x, m in h["sections"].items():
        eq(f"M at x = {x}", secs.get(x), m)
    eq("greatest sagging sampled", max(max(h["sections"].values()), h["sampled"][0]), max(h["sections"].values()))
    eq("greatest hogging sampled", min(min(h["sections"].values()), h["sampled"][1]), min(h["sections"].values()))
    for label, eng, hd in (("bottom", d["bottom"], h["bottom"]), ("top", d["top"], h["top"])):
        if (eng is None) != (hd is None):
            bad.append(f"{name}: {label} bars engine {eng is not None} hand {hd is not None}")
            continue
        if eng is None:
            continue
        for k in ("m", "d", "mu_lim", "as_flex", "as_req", "n", "s", "dia"):  # the steel within 0.3 percent: Annex G against the stress block
            eq(f"{label} {k}", eng[k], hd.get(k), tol=1e-2, rel=3e-3 if k.startswith("as_") else 1e-5)
        for a in eng["anchors"]:
            nd, rm = hd["anchors"].get(round(a["x"], 3), (None, None))
            eq(f"{label} need at {a['x']}", a["need"], nd, tol=1e-2, rel=3e-3)
            eq(f"{label} room at {a['x']}", a["room"], rm, tol=1e-2)
    for b, hb in zip(d["bands"], h["bands"], strict=False):
        for k in ("lo", "hi", "w", "m", "mu_lim", "as_flex", "as_req", "n", "s", "need", "room", "v", "tau", "tc", "v_face", "tau_face"):
            eq(f"band {b['column']} {k}", b[k], hb[k], tol=1e-2, rel=3e-3 if k in ("as_flex", "as_req", "need") else 1e-5)
        for (y, q), (yh, qh) in zip(b["shares"], hb["shares"], strict=True):
            eq(f"band {b['column']} share at {y}", q, qh)
            eq(f"band {b['column']} row", y, yh)
    eq("bars across, spacing", d["dist"]["s"], h["dist_s"])
    got = {o["where"]: o for o in d["one_way"]}
    if set(got) != set(h["one_way"]):
        bad.append(f"{name}: one-way sections engine {sorted(got)} hand {sorted(h['one_way'])}")
    for where, (x, v, tau, tc, steel) in h["one_way"].items():
        if where in got:
            eq(f"shear {where} x", got[where]["x"], x)
            eq(f"shear {where} V", got[where]["v"], v)
            eq(f"shear {where} tau", got[where]["tau"], tau, tol=1e-5)
            eq(f"shear {where} tau_c", got[where]["tc"], tc, tol=1e-5)
            if got[where]["steel"] != steel:
                bad.append(f"{name}: shear {where} steel engine {got[where]['steel']} hand {steel}")
    eq("sections not taken", len(d["skipped"]), h["skipped"])
    for f in d["faces"]:
        v, tau = h["faces"][f["where"]]
        eq(f"face shear {f['where']}", f["v"], v)
        eq(f"face tau {f['where']}", f["tau"], tau, tol=1e-5)
    for p in d["punching"]:
        hp = h["punch"].get(tuple(p["cols"]))
        if hp is None:
            bad.append(f"{name}: punching zone {p['cols']} not found by hand ({list(h['punch'])})")
            continue
        eq(f"punching {p['cols']} b0", p["b0"], hp["b0"], tol=1e-2)
        if p["closed"] != hp["closed"]:
            bad.append(f"{name}: punching {p['cols']} closed engine {p['closed']} hand {hp['closed']}")
        eq(f"punching {p['cols']} within", p["within"], hp["within"])
        eq(f"punching {p['cols']} V_p", p["vp"], hp["vp"])
        eq(f"punching {p['cols']} tau_V", p["tau_v"], hp["tau_v"], tol=1e-6)
        if hp["one"] or not hp["closed"]:
            eq(f"punching {p['cols']} tau", p["tau"], hp["tau"], tol=1e-6)
        eq(f"punching {p['cols']} allow", p["allow"], hp["allow"], tol=1e-9)
    eq("pile punching", d["pile_punching"]["tau"], h["pile_tau"], tol=2e-3, rel=2e-3)
    for k in ("ld_col", "room_col", "ld_pile", "room_pile"):
        eq(k, d[k], h[k], tol=1e-2)
    for bg, cc in zip(d["bearing"], lay["cols"], strict=True):
        pu = s["load_factor"] * cc["p"]
        ratio = min(lay["L"] / cc["D"], lay["B"] / cc["b"], 1 + 4 * D / max(cc["b"], cc["D"]), 2.0)
        eq(f"bearing {cc['k']}", bg["sigma"], pu * 1e3 / (cc["b"] * cc["D"]))
        eq(f"bearing allow {cc['k']}", bg["allow"], 0.45 * float(s["fck"]) * ratio)
    if (d["side"] is None) != (h["side"] is None):
        bad.append(f"{name}: side-face bars engine {d['side']} hand {h['side']}")
    elif d["side"]:
        for k in ("need", "dia", "per_face", "area", "s"):
            eq(f"side {k}", d["side"][k], h["side"][k], tol=1e-2)
    # the search: the depth passes by hand, 50 mm less fails with every bar, a smaller bar fails at the depth
    entered = bool(s["depth_mm"])
    if not entered:
        if not h["ok"]:
            bad.append(f"{name}: the engine's depth {D} with T{dia} fails by hand: {h['fail']}")
        dias = [s["bar_dia_mm"]] if s["bar_dia_mm"] else list(DIAS)
        least = math.ceil((s["embedment_mm"] + 300) / 50 - 1e-9) * 50
        if D - 50 >= least and any(hand_trial(s, key, D - 50, b)["ok"] for b in dias):
            bad.append(f"{name}: {D - 50} passes by hand")
        if any(hand_trial(s, key, D, b)["ok"] for b in dias if b < dia):
            bad.append(f"{name}: a smaller bar passes at {D}")
        n += 3
    return n, bad


def fewest(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    """Under "fewest piles": every layout with fewer piles fails by hand, and none of as many passes with less concrete."""
    d = res["data"]
    n_chosen = d["n"]
    bad, n = [], 0
    vol = d["L"] * d["B"] * d["D"]
    for nx, ny in ROWS:
        key = f"{nx}x{ny}"
        if nx * ny > n_chosen:
            continue
        lay = hand_layout(s, key)
        if nx > most_along(s) and s["layout"] == "auto":
            continue
        if ny == 1 and any(s[f"m{k}_across_knm"] for k in range(1, s["columns"] + 1)):
            continue
        if any(q < -1e-9 for cc in lay["cols"] for _, q in shares(lay, cc, 1.0)):
            continue
        n += 1
        if max(hand_reactions(lay)) > s["safe_load_kn"] + 1e-9:
            if key == d["layout"]:
                bad.append(f"{name}: the chosen layout {key} is overloaded by hand")
            continue
        h = hand_depth(s, key)
        good = h is not None and carries(s, key, h["D"])[0]
        if key == d["layout"]:
            if not good or h["D"] != d["D"] or h["dia"] != d["dia"]:
                bad.append(f"{name}: hand finds {key} at {h and h['D']} T{h and h['dia']}, engine {d['D']} T{d['dia']}")
        elif good and nx * ny < n_chosen:
            bad.append(f"{name}: {key} ({nx * ny} piles) passes by hand at {h['D']}")
        elif good and lay["L"] * lay["B"] * h["D"] < vol - 1e-6:
            bad.append(f"{name}: {key} passes with less concrete by hand")
    return n, bad


def earth(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    q, d = res["quantities"], res["data"]
    L, B, D = d["L"], d["B"], d["D"]
    t, m, w, slope = dig(s)
    want = {"pcc_m3": (L + 2 * m) * (B + 2 * m) * t / 1e9, "concrete_m3": L * B * D / 1e9, "formwork_m2": 2 * (L + B) * D / 1e6}
    Df = s.get("founding_depth_mm")
    if Df is not None and Df >= D:
        want["excavation_m3"] = prismoid(L + 2 * m + 2 * w, B + 2 * m + 2 * w, Df + t, slope) / 1e9
        stubs = sum(s[f"column{k}_width_mm"] * s[f"column{k}_depth_mm"] for k in range(1, s["columns"] + 1)) * (Df - D) / 1e9
        want["backfill_m3"] = want["excavation_m3"] - want["pcc_m3"] - want["concrete_m3"] - stubs
    elif "excavation_m3" in q or "backfill_m3" in q:
        return 1, [f"{name}: earthwork measured without a founding depth below the cap's top"]
    bad = [f"{name}: {k} engine {q.get(k)} hand {v:.4f}" for k, v in want.items() if q.get(k) is None or abs(q[k] - v) > 0.0005 + 1e-9]
    # the schedule: bent up (or down) at both ends, A + 2 B - 4 phi, rounded up to 5 mm
    dia, c = d["dia"], d["cover"]
    r = res["reinforcement"]
    items = [(L - 2 * c, D - 2 * c, d["bottom"]["n"], dia)] + [(B - 2 * c, D - 2 * c - dia, b["n"], dia) for b in d["bands"]]
    items.append((B - 2 * c, D - 2 * c - dia, r["dist"]["count"], dia))
    if d["top"]:
        items.append((L - 2 * c - 2 * dia, D - 2 * c - 2 * dia, d["top"]["n"], d["top"]["dia"]))
    if d["side"]:
        items += [(side - 2 * c - 2 * dia, None, 2 * d["side"]["per_face"], d["side"]["dia"]) for side in (L, B)]
    items = [i for i in items if i[2] > 0]
    # the bars across outside the bands: from each band's edge to the ends at the spacing, and no gap wider than it between the bands
    s_d = d["dist"]["s"]
    spans = [(b["lo"] + L / 2, b["hi"] + L / 2) for b in d["bands"]]
    lo1, hi2 = spans[0][0], spans[-1][1]
    count = max(math.floor((lo1 - c) / s_d + 1e-9), 0) + max(math.floor((L - c - hi2) / s_d + 1e-9), 0)
    count += sum(max(math.ceil((nxt[0] - prev[1]) / s_d - 1e-9) - 1, 0) for prev, nxt in zip(spans, spans[1:], strict=False))
    if any(x < c + dia / 2 - 1e-6 or x > L - c - dia / 2 + 1e-6 for x in (lo1, hi2)):
        bad.append(f"{name}: a band reaches past the bars' reach ({lo1}, {hi2})")
    if any(nxt[0] < prev[1] - 1e-6 for prev, nxt in zip(spans, spans[1:], strict=False)):
        bad.append(f"{name}: bands overlap {spans}")
    if count != r["dist"]["count"]:
        bad.append(f"{name}: bars across outside the bands engine {r['dist']['count']} hand {count}")
    if len(items) != len(res["bbs"]["items"]):
        bad.append(f"{name}: schedule has {len(res['bbs']['items'])} items, hand {len(items)}")
    for item, (run, leg, cnt, bar) in zip(res["bbs"]["items"], items, strict=False):
        cut = math.ceil((run + 2 * leg - 4 * bar if leg is not None else run) / 5 - 1e-9) * 5
        if item["cutting_length_mm"] != cut or item["count"] != cnt or item["dia"] != bar:
            bad.append(f"{name}: schedule {item['mark']} engine {item['count']} T{item['dia']} x {item['cutting_length_mm']} hand {cnt} T{bar} x {cut}")
    weight = sum(i["count"] * i["cutting_length_mm"] / 1000 * math.pi * i["dia"] ** 2 / 4 * 7850e-6 for i in res["bbs"]["items"])
    if abs(q["steel_kg"] - weight) > 0.06 + 1e-9:
        bad.append(f"{name}: steel engine {q['steel_kg']} hand {weight:.2f}")
    if Df is not None and Df < D and not any("founding depth" in f["message"] for f in res["sheet"]["flags"]):
        bad.append(f"{name}: no warning for a founding depth above the cap's top")
    return len(want) + len(items) + 2, bad


CPC = "app.modules.structural.domain.combined_pile_cap"


def _no_column(self, x_s: float, sg: float, dp: float) -> float:
    from app.modules.structural.domain import pile_cap as pc
    return sum(r * pc.share(sg * (xk - x_s), dp) for xk, r in self.lines)


def _first_two(self, x_s: float, sg: float, dp: float) -> float:
    from app.modules.structural.domain import pile_cap as pc
    v = sum(r * pc.share(sg * (xk - x_s), dp) for xk, r in self.lines)
    return v - sum(pu for c, pu in list(zip(self.cols, self.pu, strict=True))[:2] if sg * (c.x - x_s) > 0 and (c.lo >= x_s or c.hi <= x_s))


FAULTS = [
    ("the piles shared by their centres alone, not Cl. 34.2.4.2", "app.modules.structural.domain.pile_cap.share",
     lambda u, dp: 1.0 if u > 0 else 0.0, "base"),
    ("the bands only as wide as the columns", f"{CPC}.BAND_SPREAD", 0.0, "base"),
    ("the bending only at the columns' faces, not over the piles", f"{CPC}.Beam.sections",
     lambda self: sorted([(c.lo, "l") for c in self.cols] + [(c.hi, "r") for c in self.cols]), "base"),
    ("the other column left out of the one-way shear", f"{CPC}.Beam.far_shear", _no_column, "base"),
    ("the piles within ignored in punching", "app.modules.structural.domain.pile_cap.beyond_rectangle", lambda x, y, hx, hy: 1e9, "base"),
    ("the whole circle round a corner pile", "app.modules.structural.domain.pile_cap.arc_within", lambda cx, cy, r, hl, hb: 2 * math.pi * r, "base"),
    ("the group centred between the columns, not on the loads", f"{CPC}.setout", lambda inp: inp.spacing_mm / 2, "base"),
    ("the columns' moments left out of the reactions", f"{CPC}.load_moments", lambda lay: (sum(c.p * c.x / 1000 for c in lay.cols), 0.0),
     "moments both ways"),
    ("the bands not stopped at the middle of the gap to a neighbour", f"{CPC}.band_limits",
     lambda lay, d, reach: [(max(c.lo - 0.75 * d, -reach), min(c.hi + 0.75 * d, reach)) for c in lay.cols], "three columns close, one perimeter round all three"),
    ("the resultant of the first two columns only", f"{CPC}.setout",
     lambda inp: math.floor(inp.spacing_mm * inp.p2_service_kn / (inp.p1_service_kn + inp.p2_service_kn) / 25 + 0.5) * 25, "three columns"),
    ("rows of up to 6 piles only under a long line of columns", f"{CPC}.ALONG", (6, 6), "four columns"),
    ("only the first two columns in the far side's shear", f"{CPC}.Beam.far_shear", _first_two, "four columns"),
]


def main() -> int:
    bad: list[str] = []
    defaults = CombinedPileCapInput().model_dump()
    if defaults != BASE:
        bad.append(f"engine defaults differ from BASE: { {k: (defaults.get(k), BASE.get(k)) for k in set(defaults) | set(BASE) if defaults.get(k) != BASE.get(k)} }")
    base = design_combined_pile_cap(CombinedPileCapInput(**BASE))
    for key, want in BASE_EXPECTED.items():
        if base["data"].get(key) != want:
            bad.append(f"base: {key} engine {base['data'].get(key)} expected {want}")
    n_base, b0 = compare("base", BASE, base)
    bad += b0
    n_f, bf = fewest("base", BASE, base)
    n_base += n_f
    bad += bf
    if base["status"] != "ok":
        bad.append("base: engine reports Not OK")
    n_cases = 0
    for name, ov, *expect in CASES:
        must_fail = expect[0] if expect else set()
        s = dict(BASE, **ov)
        res = design_combined_pile_cap(CombinedPileCapInput(**s))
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
        if s["layout"] == "auto" and not s["depth_mm"] and name.startswith(("lighter", "four", "small", "three columns", "two columns far")):
            n, b2 = fewest(name, s, res)
            n_cases += n
            bad += b2
    n_earth = 0
    for name, ov, _ in EARTH:
        s = dict(BASE, **ov)
        n, b1 = earth(name, s, design_combined_pile_cap(CombinedPileCapInput(**s)))
        n_earth += n
        bad += b1
    for name, ov, want in STOPS:
        res = design_combined_pile_cap(CombinedPileCapInput(**dict(BASE, **ov)))
        if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
            bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
    caught = 0
    for label, target, replacement, case in FAULTS:
        s = dict(BASE, **(next(c[1] for c in CASES if c[0] == case) if case != "base" else {}))
        with mock.patch(target, replacement):
            res = design_combined_pile_cap(CombinedPileCapInput(**s))
        _, b = compare(label, s, res) if res["status"] != "stopped" else (0, ["stopped"])
        if b:
            caught += 1
        else:
            bad.append(f"faulty engine not caught: {label}")
    from app.modules.structural.domain import combined_pile_cap
    assert combined_pile_cap.BAND_SPREAD == 0.75  # the patches are undone
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_base + len(BASE_EXPECTED)} results agree with the independent hand check; {n_cases} values of {len(CASES)} alternative-input "
          f"cases, {n_earth} take-off values of {len(EARTH)} cases and {len(STOPS)} stop states correct; {caught} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
