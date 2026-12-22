#!/usr/bin/env python3
"""Independent hand check of the RCC staircase engine.

From the clauses of IS 456:2000, by a different route where one exists:

  * the flight drawn as coordinates: the steps' internal corners, the soffit a waist's thickness off their line along its normal,
    the landings' soffits, and the kinks where the lines meet (engine: offsets of t tan(theta/2));
  * the loads on plan from the areas of one step's waist and triangle by the shoelace formula (engine: t / cos(theta), R / 2);
  * the effective span of Cl. 33.1 written out for each support, and the loaded width and breadth of Cl. 33.2;
  * reactions, shears and moments by summing 1 mm strips of load, the largest moment where the shear changes sign (engine: closed
    forms for piecewise uniform loads);
  * steel by bisection on Annex G-1.1(b) (engine: its closed-form root, with 4.6 for 4 / 0.87, so within 0.1 percent);
  * tau_c from Table 19 and tau_c,max from Table 20 written out here; k of Cl. 40.2.1.1 as the straight line between 1.3 and 1.0;
    k_t from the expression for Fig. 4; L_d from the bond stresses of Cl. 26.2.1.1 written out;
  * the room for the bars past the re-entrant kink by intersecting the bars' lines with the covers (engine: h / sin(theta));
  * the concrete by the shoelace formula on the section clipped to the supports' faces, the soffit and the bars as the distances
    between their vertices (engine: integrals over the breakpoints);
  * the choice searched again: the engine's waist passes by hand; 10 mm thinner, the smallest bar 100 mm apart or more at the spacing
    its area needs fails; bars closed up for the deflection are the widest that pass it.

Run:  python tests/handcheck/check_staircase.py
"""

from __future__ import annotations

import math
import pathlib
import sys
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from app.modules.structural.domain.staircase import StaircaseInput, design_staircase  # noqa: E402

BASE = dict(
    mark="ST1", width_mm=1200, risers=10, riser_mm=150, tread_mm=300, support="landings_along", support_width_mm=230, landing_bottom_mm=1200,
    landing_top_mm=1200, sides_built_in="none", open_well=False, waist_mm=None, finishes_kn_m2=1.0, live_load_kn_m2=3.0, unit_weight_kn_m3=25,
    step_unit_weight_kn_m3=25, load_factor=1.5, fck=25, fy=415, exposure="moderate", clear_cover_mm=None, max_aggregate_mm=20, bar_dia_mm=None,
)

# By hand for the defaults at the 250 mm waist: L = 1200 + 2700 + 1200 + 230 = 5330; theta = atan(0.5), cos = 0.8944;
# w_f = 1.5 (25 x 0.25 / 0.8944 + 25 x 0.15 / 2 + 1.0 + 3.0) = 19.294 and w_l = 1.5 (25 x 0.25 + 1.0 + 3.0) = 15.375 kN/m2, the landing
# load over 1.315 m at each end; symmetric, so R_A = (2 x 15.375 x 1.315 + 19.294 x 2.7) / 2 = 46.27 kN/m and
# M_u = 46.27 x 2.665 - 15.375 x 1.315 x 2.0075 - 19.294 x 1.35^2 / 2 = 65.13 kN m/m.
BASE_EXPECTED = dict(t=250.0, dia=12, spacing=120.0, span=5330.0)
BASE_MU = 65.13

# name, inputs, and the checks the engine must fail (and the hand check with it)
CASES: list[tuple[str, dict] | tuple[str, dict, set[str]]] = [
    ("beams at the risers", dict(support="beams")),
    ("landings across", dict(support="landings_across")),
    ("landings across, more than 2 m long", dict(support="landings_across", landing_bottom_mm=2400, landing_top_mm=3000)),
    ("no bottom landing", dict(landing_bottom_mm=0)),
    ("no top landing", dict(landing_top_mm=0)),
    ("one side built in", dict(sides_built_in="one")),
    ("both sides built in", dict(sides_built_in="both", width_mm=1500)),
    ("open well", dict(open_well=True)),
    ("steep stair", dict(riser_mm=190, tread_mm=250, risers=12)),
    ("outside the comfort range", dict(riser_mm=100, tread_mm=250)),
    ("Fe500 M30", dict(fy=500, fck=30)),
    ("Fe250 M20, mild", dict(fy=250, fck=20, exposure="mild")),
    ("heavy loads", dict(live_load_kn_m2=5.0, finishes_kn_m2=1.5)),
    ("brick steps", dict(step_unit_weight_kn_m3=20)),
    ("waist entered, bars closed up", dict(waist_mm=220)),
    ("waist entered too thin", dict(waist_mm=170), {"deflection"}),
    ("T16 bars entered", dict(bar_dia_mm=16)),
    ("T8 bars entered on a short flight", dict(bar_dia_mm=8, risers=6, landing_bottom_mm=0)),
    ("bars bent up at narrow supports", dict(bar_dia_mm=12, support_width_mm=180)),
    ("short flight on beams", dict(support="beams", risers=4)),
    ("long flight", dict(risers=16, landing_bottom_mm=1500)),
    ("severe exposure, cover entered", dict(exposure="severe", fck=30, clear_cover_mm=50)),
    ("grade below the exposure's", dict(exposure="severe"), {"grade"}),
    ("short landings across: the bars cannot develop past the kink", dict(support="landings_across", landing_bottom_mm=600, landing_top_mm=600),
     {"kink_flight"}),
    ("landings across a wide flight: T12 across", dict(support="landings_across", width_mm=3000)),
    ("landings across a 4 m flight: the landings govern the waist, their bars bent", dict(support="landings_across", width_mm=4000)),
    ("landings across, both sides built in", dict(support="landings_across", sides_built_in="both", width_mm=1500)),
    ("landings across on 150 mm walls: a thicker waist for the landings", dict(support="landings_across", support_width_mm=150, width_mm=3000)),
    ("landings across, Fe250 M20", dict(support="landings_across", fy=250, fck=20, exposure="mild", width_mm=2500)),
    ("landings across, long and heavy", dict(support="landings_across", width_mm=3500, live_load_kn_m2=5.0, landing_bottom_mm=2400,
                                             landing_top_mm=3000)),
    ("landings across a wide flight, the waist entered too thin", dict(support="landings_across", width_mm=3000, waist_mm=150),
     {"deflection", "lb_deflection", "lt_deflection"}),
    ("landings across on 100 mm walls: the landings' bars cannot anchor", dict(support="landings_across", support_width_mm=100),
     {"lb_anchor", "lt_anchor"}),
]

STOPS: list[tuple[str, dict, str]] = [
    ("the waist entered far too thin", dict(waist_mm=100), "At a waist of 100 mm no bar size"),
    ("a span no waist can carry", dict(risers=25, landing_bottom_mm=3000, landing_top_mm=3000, live_load_kn_m2=20), "At a waist of 400 mm no bar size"),
    ("T8 bars entered on the default flight", dict(bar_dia_mm=8), "At a waist of 400 mm T8 bars do not carry"),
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
_TABLE20 = {20: 2.8, 25: 3.1, 30: 3.5, 35: 3.7, 40: 4.0}
_BOND = {20: 1.2, 25: 1.4, 30: 1.5, 35: 1.7, 40: 1.9}  # Cl. 26.2.1.1, plain bars in tension
_COVER = {"mild": 20, "moderate": 30, "severe": 45, "very_severe": 50, "extreme": 75}  # Table 16
_GRADE = {"mild": 20, "moderate": 25, "severe": 30, "very_severe": 35, "extreme": 40}  # Table 5
DIAS = (8, 10, 12, 16)
AS_TOL = 1e-3  # the closed form of Annex G-1.1(b) takes 4.6 for 4 / 0.87
STEEL = 7850.0  # kg/m3


def column(fck: float) -> int:
    return max(g for g in _TABLE19 if g <= min(fck, 40))


def table19(fck: float, pt: float) -> float:
    row = _TABLE19[column(fck)]
    if pt <= _PT[0]:
        return row[0]
    if pt >= _PT[-1]:
        return row[-1]
    k = next(i for i in range(1, len(_PT)) if pt <= _PT[i])
    return row[k - 1] + (row[k] - row[k - 1]) * (pt - _PT[k - 1]) / (_PT[k] - _PT[k - 1])


def k_slab(D: float) -> float:
    """Cl. 40.2.1.1: 1.30 at 150 mm or less falling by 0.05 every 25 mm to 1.00 at 300 mm or more."""
    return min(max(1.3 - 0.002 * (D - 150.0), 1.0), 1.3)


def kt(fs: float, pt: float) -> float:
    den = 0.225 + 0.00322 * fs - 0.625 * math.log10(1 / pt)
    return 2.0 if den <= 0.5 else min(2.0, 1 / den)


def moment_of(as_: float, d: float, fck: float, fy: float, b: float = 1000.0) -> float:
    """Annex G-1.1(b): the moment of resistance with A_s, kN m."""
    return 0.87 * fy * as_ * d * (1 - as_ * fy / (b * d * fck)) / 1e6


def steel(m_knm: float, d: float, fck: float, fy: float) -> float:
    """By bisection on Annex G-1.1(b), below the parabola's turning point."""
    lo, hi = 0.0, 0.5 * fck * 1000 * d / fy
    for _ in range(200):
        a = (lo + hi) / 2
        if moment_of(a, d, fck, fy) < m_knm:
            lo = a
        else:
            hi = a
    return (lo + hi) / 2


def mu_lim(fck: float, fy: float, d: float) -> float:
    xm = 0.0035 / (0.0055 + 0.87 * fy / 2e5) * d
    return 0.36 * fck * 1000 * xm * (d - 0.42 * xm) / 1e6


def ld(dia: float, fck: float, fy: float) -> float:
    tbd = _BOND[column(fck)] * (1.6 if fy >= 415 else 1.0)
    return dia * 0.87 * fy / (4 * tbd)


def floor_to(x: float, step: float) -> float:
    return math.floor(x / step + 1e-9) * step


def area_of(dia: float) -> float:
    return math.pi * dia * dia / 4


def spacing_for(as_req: float, dia: float, s_max: float) -> float:
    return floor_to(min(1000 * area_of(dia) / as_req, s_max), 10)


def ceil5(x: float) -> float:
    return math.ceil(x / 5 - 1e-9) * 5


def shoelace(pts: list[tuple[float, float]]) -> float:
    a = 0.0
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1], strict=True):
        a += x1 * y2 - x2 * y1
    return abs(a) / 2


def clip(pts: list[tuple[float, float]], lo: float, hi: float) -> list[tuple[float, float]]:
    """Sutherland-Hodgman against x >= lo and x <= hi."""
    def edge(poly: list[tuple[float, float]], inside, cut) -> list[tuple[float, float]]:
        out: list[tuple[float, float]] = []
        for p, q in zip(poly, poly[1:] + poly[:1], strict=True):
            if inside(q):
                if not inside(p):
                    out.append(cut(p, q))
                out.append(q)
            elif inside(p):
                out.append(cut(p, q))
        return out

    def at(xc: float):
        return lambda p, q: (xc, p[1] + (q[1] - p[1]) * (xc - p[0]) / (q[0] - p[0]))

    return edge(edge(pts, lambda p: p[0] >= lo - 1e-9, at(lo)), lambda p: p[0] <= hi + 1e-9, at(hi))


def y_on(poly: list[tuple[float, float]], x: float) -> float:
    for (x1, y1), (x2, y2) in zip(poly, poly[1:], strict=False):
        if x1 - 1e-9 <= x <= x2 + 1e-9:
            return y1 + (y2 - y1) * (x - x1) / (x2 - x1) if x2 > x1 else y1
    raise ValueError(x)


def length_on(poly: list[tuple[float, float]], a: float, b: float) -> float:
    """Length of a polyline (rising x) between x = a and x = b."""
    pts = [(a, y_on(poly, a))] + [p for p in poly if a < p[0] < b] + [(b, y_on(poly, b))]
    return sum(math.dist(p, q) for p, q in zip(pts, pts[1:], strict=False))


# ---------------------------------------------------------------------------------------------------------------- the flight

def cover_of(s: dict) -> float:
    return s["clear_cover_mm"] if s["clear_cover_mm"] is not None else _COVER[s["exposure"]]


def flight(s: dict, t: float) -> dict:
    R, T, n = s["riser_mm"], s["tread_mm"], s["risers"]
    hyp = math.hypot(R, T)
    sn, cs = R / hyp, T / hyp
    G, H = (n - 1) * T, n * R
    if s["support"] == "landings_across":
        lb, lt, w = s["landing_bottom_mm"], s["landing_top_mm"], 0.0
        eb = 1000.0 if lb > 2000 else lb / 2
        et = 1000.0 if lt > 2000 else lt / 2
        L = eb + G + et
        x1 = eb
        xs, xe = x1 - lb, x1 + G + lt
        faces = None
        segs = [(0.0, eb, "l"), (eb, eb + G, "f"), (eb + G, L, "l")]
    else:
        w = s["support_width_mm"]
        lb, lt = (0.0, 0.0) if s["support"] == "beams" else (s["landing_bottom_mm"], s["landing_top_mm"])
        eb = et = 0.0
        L = w / 2 + lb + G + lt + w / 2
        x1 = w / 2 + lb
        xs, xe = -w / 2, L + w / 2
        faces = (w / 2, L - w / 2)
        segs = [(0.0, x1, "l" if lb else "f"), (x1, x1 + G, "f"), (x1 + G, L, "l" if lt else "f")]
    x2 = x1 + G

    def waist_soffit(x: float) -> float:
        """The line a waist below the steps' internal corners (x1 + i T, i R), along the normal."""
        return -t * cs + (x - x1 - t * sn) * R / T

    sk1 = x1 + t * sn + (t * cs - t) * T / R if lb else None  # meets -t
    sk2 = x1 + t * sn + (H - t + t * cs) * T / R if lt else None  # meets H - t
    soffit_line = ([(xs, -t), (sk1, -t)] if lb else [(xs, waist_soffit(xs))]) + ([(sk2, H - t), (xe, H - t)] if lt else [(xe, waist_soffit(xe))])
    top_line = ([(xs, 0.0), (x1, 0.0)] if lb else [(xs, (xs - x1) * R / T)]) + ([(x1 + n * T, H), (xe, H)] if lt else [(xe, (xe - x1) * R / T)])
    # the concrete: the stepped top, then the soffit back, over the slab's extent
    top = ([(xs, 0.0)] if lb else []) + [(x1, 0.0)]
    for i in range(1, n):
        top += [(x1 + (i - 1) * T, i * R), (x1 + i * T, i * R)]
    if lt:
        top += [(x2, H), (xe, H)]
    lo, hi = (xs if lb else x1), (xe if lt else x2)
    bottom = [p for p in soffit_line if lo - 1e-9 <= p[0] <= hi + 1e-9]
    if not lb:
        bottom = [(x1, waist_soffit(x1))] + bottom
    if not lt:
        bottom = bottom + [(x2, waist_soffit(x2))]
    return dict(R=R, T=T, n=n, sn=sn, cs=cs, G=G, H=H, lb=lb, lt=lt, w=w, eb=eb, et=et, L=L, x1=x1, x2=x2, xs=xs, xe=xe, faces=faces,
                segs=segs, sk1=sk1, sk2=sk2, soffit_line=soffit_line, top_line=top_line, outline=top + bottom[::-1], bottom=bottom,
                extent=(lo, hi), t=t)


def loads(s: dict, f: dict) -> dict:
    """Per square metre of plan, from one step's areas: the waist's parallelogram and the step's triangle."""
    R, T, t = f["R"], f["T"], f["t"]
    nx, ny = f["sn"] * t, -f["cs"] * t  # the normal, a waist long
    waist = shoelace([(0.0, 0.0), (T, R), (T + nx, R + ny), (nx, ny)])
    tri = shoelace([(0.0, 0.0), (0.0, R), (T, R)])
    g_w = s["unit_weight_kn_m3"] * waist / T / 1000
    g_s = s["step_unit_weight_kn_m3"] * tri / T / 1000
    g_f = g_w + g_s + s["finishes_kn_m2"]
    g_l = s["unit_weight_kn_m3"] * t / 1000 + s["finishes_kn_m2"]
    ns = {"none": 0, "one": 1, "both": 2}[s["sides_built_in"]]
    W = s["width_mm"]
    rho = (W - 150 * ns) / (W + 75 * ns)
    share = 0.5 if (s["open_well"] and s["support"] == "landings_along") else 1.0
    q, gf = s["live_load_kn_m2"], s["load_factor"]
    w_l = gf * (g_l + q) * share * rho
    extra = s.get("landing_extra_mm", 0.0)  # a dog-legged stair's landing beyond the flight: its load over the loaded width plus e
    if extra:
        share = (W - 150 * ns + extra) / (W - 150 * ns)
        w_l = gf * (g_l + q) * (W - 150 * ns + extra) / (W + 75 * ns)
    return dict(g_w=g_w, g_s=g_s, g_f=g_f, g_l=g_l, rho=rho, share=share, ns=ns, w_f=gf * (g_f + q) * rho, w_l=w_l)


def statics(f: dict, ld_: dict) -> dict:
    """1 mm strips (or a little more) along the span: reactions, the shear at each strip's ends, the moment by the shear's area."""
    L = f["L"]
    N = math.ceil(L - 1e-9)
    h = L / N
    w = []
    for i in range(N):
        xm = (i + 0.5) * h
        kind = next(k for a, b, k in f["segs"] if a - 1e-9 <= xm <= b + 1e-9)
        w.append(ld_["w_f"] if kind == "f" else ld_["w_l"])
    ra = sum(w[i] * h / 1000 * (L - (i + 0.5) * h) / L for i in range(N))
    rb = sum(w) * h / 1000 - ra
    V = [ra]
    for wi in w:
        V.append(V[-1] - wi * h / 1000)
    M = [0.0]
    for i in range(N):
        M.append(M[-1] + (V[i] + V[i + 1]) / 2 * h / 1000)
    j = next(i for i in range(N) if V[i + 1] < 0)
    x0 = j * h + V[j] / (V[j] - V[j + 1]) * h
    mu = M[j] + V[j] * (x0 - j * h) / 1000 / 2

    def shear(x: float) -> float:
        i = min(int(x / h), N - 1)
        return V[i] + (V[i + 1] - V[i]) * (x - i * h) / h

    return dict(ra=ra, rb=rb, x0=x0 / 1000, mu=mu, shear=shear)


def hand(s: dict, t: float, dia: int, spacing: float | None = None) -> dict | None:
    """The design at a waist t with main bars dia, at ``spacing`` or the spacing the area needs; None where the moment needs
    compression steel."""
    fck, fy = float(s["fck"]), float(s["fy"])
    c = cover_of(s)
    f = flight(s, t)
    ld_ = loads(s, f)
    st = statics(f, ld_)
    d = t - c - dia / 2
    ml = mu_lim(fck, fy, d)
    if st["mu"] > ml:
        return None
    as_flex = steel(st["mu"], d, fck, fy)
    as_min = (0.0015 if fy <= 250 else 0.0012) * 1000 * t
    as_req = max(as_flex, as_min)
    s_max = min(3 * d, 300.0)
    s_area = spacing_for(as_req, dia, s_max)
    sp = s_area if spacing is None else spacing
    as_prov = 1000 * area_of(dia) / sp
    for dd in (8, 10):
        d_dist = d - dia / 2 - dd / 2
        s_max_dist = min(5 * d_dist, 450.0)
        s_dist = spacing_for(as_min, dd, s_max_dist)
        if s_dist >= 100 or dd == 10:
            break
    as_top = 0.5 * as_req if f["faces"] else 0.0
    s_top = spacing_for(as_top, dia, s_max) if f["faces"] else None
    if f["faces"]:
        va, vb = st["shear"](f["faces"][0] + d), -st["shear"](f["L"] - f["faces"][0] - d)
    else:
        va, vb = st["ra"], st["rb"]
    vu = max(va, vb)
    tau_v = vu * 1000 / (1000 * d)
    pt = 100 * as_prov / (1000 * d)
    tc = table19(fck, pt)
    k = k_slab(t)
    fs = 0.58 * fy * as_req / as_prov
    k_t = kt(fs, pt)
    allow = 20 * (10000 / f["L"] if f["L"] > 10000 else 1.0) * k_t
    L_d = ld(dia, fck, fy)
    need = L_d / 3
    if f["faces"]:
        straight = f["w"] - c
        bend = straight < need
        r = (2.0 if fy <= 250 else 4.0) * dia
        avail = straight - (r + dia) + 8 * dia if bend else straight
        anchors = (avail, avail)
    else:
        bend = False
        anchors = (f["lb"] - c - f["eb"], f["lt"] - c - f["et"])
    kinks = None
    X = None
    if f["sk2"] is not None:
        R, T, H, x1, sn, cs = f["R"], f["T"], f["H"], f["x1"], f["sn"], f["cs"]
        # the flight's bars a cover above its soffit meet the landing's, a cover above y = H - t
        X = x1 + (t - c) * sn + (H - t + c + (t - c) * cs) * T / R
        u = ((H - c) - (H - t + c)) / sn  # straight on up to the landing's top cover
        if X + u * cs <= f["xe"] - c:
            k1 = u + (f["xe"] - c - (X + u * cs))
        else:
            k1 = (f["xe"] - c - X) / cs
        xm = x1 + (H - t + c + c / cs) * T / R  # level back to the line a cover under the steps' internal corners
        k2 = (X - xm) + (xm - x1) / cs if xm >= x1 else X - x1
        kinks = (k1, k2)
    dmax = max(dia, dd)
    verdicts = {
        "grade": fck >= _GRADE[s["exposure"]], "cover": c >= _COVER[s["exposure"]], "dia_max": dmax <= t / 8 + 1e-9,
        "flexure": st["mu"] <= ml, "as_main": as_req <= as_prov + 1e-6, "s_main": sp <= s_max + 1e-9,
        "as_dist": as_min <= 1000 * area_of(dd) / s_dist + 1e-6, "s_dist": s_dist <= s_max_dist + 1e-9,
        "s_min": sp - dia >= max(dia, s["max_aggregate_mm"] + 5) - 1e-9,
        "shear": tau_v <= k * tc + 1e-9, "shear_max": tau_v <= _TABLE20[column(fck)] / 2 + 1e-9,
        "deflection": f["L"] / d <= allow * (1 + 1e-9),
        "anchor_bottom": need <= anchors[0] + 1e-9, "anchor_top": need <= anchors[1] + 1e-9,
    }
    if f["faces"]:
        assert s_top is not None
        verdicts["as_top"] = as_top <= 1000 * area_of(dia) / s_top + 1e-6
        verdicts["s_top"] = s_top <= s_max + 1e-9
    if kinks:
        verdicts["kink_flight"] = L_d <= kinks[0] + 1e-9
        verdicts["kink_landing"] = L_d <= kinks[1] + 1e-9
    out = dict(f=f, c=c, d=d, dia=dia, mu_lim=ml, as_flex=as_flex, as_min=as_min, as_req=as_req, s_max=s_max, s_area=s_area, spacing=sp,
               as_prov=as_prov, dd=dd, d_dist=d_dist, s_dist=s_dist, s_max_dist=s_max_dist, as_top=as_top, s_top=s_top, va=va, vb=vb,
               vu=vu, tau_v=tau_v, pt=pt, tc=tc, k=k, fs=fs, kt=k_t, allow=allow, ld=L_d, need=need, bend=bend, anchors=anchors,
               kinks=kinks, X=X, verdicts=verdicts, landings=None, **ld_, **{k_: v for k_, v in st.items() if k_ != "shear"})
    if s["support"] == "landings_across":
        picks = {end: landing_pick(s, out, end) for end in ("bottom", "top")}
        if any(x is None for x in picks.values()):
            return None
        out["landings"] = picks
        for x in picks.values():
            verdicts.update(x["verdicts"])
    return out


# ---------------------------------------------------------------------------------------------------------------- the landings across

def landing_hand(s: dict, h: dict, end: str, dia: int, spacing: float | None = None) -> dict | None:
    """A landing spanning across the flight, by hand (interpretations 184, 185): the flight's reaction from the 1 mm strips, spread with
    the landing's own load over the strip e each side of the end of the flight's span; the slab across between the walls or beams at
    its sides, its bars of dia on the flight's bars, at ``spacing`` or the spacing their area needs. None where it has no depth."""
    fck, fy = float(s["fck"]), float(s["fy"])
    c, t = h["c"], h["f"]["t"]
    W, w = s["width_mm"], s["support_width_mm"]
    lx = s["landing_bottom_mm"] if end == "bottom" else s["landing_top_mm"]
    e = 1000.0 if lx > 2000 else lx / 2  # its part in the flight's span, Cl. 33.1(b)
    reaction = (h["ra"] if end == "bottom" else h["rb"]) * (W + 75 * h["ns"]) / W  # the flight's whole reaction over the landing's span
    w0 = s["load_factor"] * (h["g_l"] + s["live_load_kn_m2"])
    p = reaction + w0 * e / 1000  # on the strip of 2e: the reaction, and the landing beyond the flight's span at its own load
    wd = max(p / (2 * e / 1000), w0)
    d = t - c - h["dia"] - dia / 2  # on the flight's bars
    if d <= 0:
        return None
    span = W + (d if d < w else w)  # Cl. 22.2(a)
    half = span / 2000
    mu = (wd * half) * half - wd * half * half / 2  # the reaction's moment about mid-span less the half-span's load
    ml = mu_lim(fck, fy, d)
    as_flex = steel(min(mu, ml), d, fck, fy)
    as_min = (0.0015 if fy <= 250 else 0.0012) * 1000 * t
    as_req = max(as_flex, as_min)
    s_max = min(3 * d, 300.0)
    s_area = spacing_for(as_req, dia, s_max)
    sp = s_area if spacing is None else spacing
    as_prov = 1000 * area_of(dia) / sp
    as_top = 0.5 * as_req
    s_top = spacing_for(as_top, dia, s_max)
    d_al = t - c - h["dia"] / 2
    s_max_dist = min(5 * d_al, 450.0)
    vu = wd * (W / 2 - d) / 1000  # at d from the face: the reaction less the load from the support's centre line
    tau_v = vu * 1000 / (1000 * d)
    pt = 100 * as_prov / (1000 * d)
    tc = table19(fck, pt)
    k = k_slab(t)
    fs = 0.58 * fy * as_req / as_prov
    k_t = kt(fs, pt)
    allow = 20 * k_t
    L_d = ld(dia, fck, fy)
    need = L_d / 3
    straight = w - c
    bend = straight < need
    anchor = straight - ((2.0 if fy <= 250 else 4.0) * dia + dia) + 8 * dia if bend else straight
    pre = "lb" if end == "bottom" else "lt"
    verdicts = {
        f"{pre}_dia_max": dia <= t / 8 + 1e-9, f"{pre}_flexure": mu <= ml + 1e-9, f"{pre}_as": as_req <= as_prov + 1e-6,
        f"{pre}_s": sp <= s_max + 1e-9, f"{pre}_s_min": sp - dia >= max(dia, s["max_aggregate_mm"] + 5) - 1e-9,
        f"{pre}_dist": as_min <= h["as_prov"] + 1e-6, f"{pre}_s_dist": h["spacing"] <= s_max_dist + 1e-9,
        f"{pre}_as_top": as_top <= 1000 * area_of(dia) / s_top + 1e-6, f"{pre}_s_top": s_top <= s_max + 1e-9,
        f"{pre}_shear": tau_v <= k * tc + 1e-9, f"{pre}_shear_max": tau_v <= _TABLE20[column(fck)] / 2 + 1e-9,
        f"{pre}_deflection": span / d <= allow * (1 + 1e-9), f"{pre}_anchor": need <= anchor + 1e-9,
    }
    return dict(end=end, length=lx, e=e, reaction=reaction, w_own=w0, p=p, w=wd, d=d, span=span, mu=mu, mu_lim=ml, as_flex=as_flex,
                as_min=as_min, as_req=as_req, s_max=s_max, s_area=s_area, dia=dia, spacing=sp, as_prov=as_prov, as_top=as_top, s_top=s_top,
                d_along=d_al, s_max_dist=s_max_dist, vu=vu, tau_v=tau_v, pt=pt, tc=tc, k=k, fs=fs, kt=k_t, allow=allow, ld=L_d, need=need,
                bend=bend, anchor=anchor, side=wd * span / 2000, verdicts=verdicts)


def landing_pick(s: dict, h: dict, end: str) -> dict | None:
    """The rule for the landing's bars: the smallest size whose spacing for the area is 100 mm or more and that passes every check,
    closed up for the deflection by 10 mm steps not below 100 mm; else the first 100 mm apart; else the largest at its area's spacing."""
    t = h["f"]["t"]
    dias = [d for d in DIAS if d <= t / 8] or [8]
    first = None
    for dia in dias:
        x = landing_hand(s, h, end, dia)
        if x is None or x["s_area"] < 100:
            continue
        defl = f"{'lb' if end == 'bottom' else 'lt'}_deflection"
        sp, y = x["s_area"], x
        while not y["verdicts"][defl] and sp - 10 >= 100:
            sp -= 10
            y = landing_hand(s, h, end, dia, sp)
            assert y is not None
        x = y if y["verdicts"][defl] else x
        if all(x["verdicts"].values()):
            return x
        first = first or x
    return first or landing_hand(s, h, end, dias[-1])


def passes(h: dict | None) -> bool:
    return h is not None and all(v for k, v in h["verdicts"].items() if k not in ("grade", "cover"))


def borderline(h: dict) -> bool:
    """The deflection passes by less than the closed form's rounding of the area (AS_TOL), so either verdict is right."""
    return abs(h["allow"] * h["d"] / h["f"]["L"] - 1) < AS_TOL


def pass_a(s: dict, t: float) -> dict | None:
    """The smallest bar 100 mm apart or more at the spacing its area needs, at waist t."""
    dias = [s["bar_dia_mm"]] if s["bar_dia_mm"] else [d for d in DIAS if d <= t / 8]
    for dia in dias:
        h = hand(s, t, dia)
        if h is not None and h["s_area"] >= 100:
            return h
    return None


def deflects(s: dict, t: float, dia: int, sp: float) -> bool:
    h = hand(s, t, dia, sp)
    return h is not None and h["verdicts"]["deflection"]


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

    t, dia = d["t"], d["dia"]
    h = hand(s, t, dia, d["spacing"])
    if h is None:
        return 1, [f"{name}: the moment at t = {t} needs compression steel by hand"]
    f = h["f"]
    same("cover", d["cover"], h["c"])
    same("theta", d["theta_deg"], math.degrees(math.asin(f["sn"])))
    for k, hv in (("going", f["G"]), ("rise", f["H"]), ("span", f["L"]), ("xk1", f["x1"]), ("xk2", f["x2"]), ("eb", f["eb"]), ("et", f["et"])):
        same(k, d[k], hv)
    for k in ("rho", "share", "g_w", "g_s", "g_f", "g_l", "w_f", "w_l", "ra", "rb", "x0", "mu", "mu_lim", "va", "vb", "vu", "d", "d_dist",
              "as_min", "s_max", "s_max_dist", "tau_v", "pt", "k", "ld"):
        same(k, d[k], h[k])
    for k in ("as_flex", "as_req", "fs", "kt"):  # f_s carries the area required, so k_t and the allowance follow it
        same(k, d[k], h[k], AS_TOL)
    same("tau_c", d["tau_c"], h["tc"])
    same("as_prov", d["as_prov"], h["as_prov"])
    same("defl_ratio", d["defl_ratio"], f["L"] / h["d"])
    same("defl_allow", d["defl_allow"], h["allow"], AS_TOL)
    same("anchor_need", d["anchor_need"], h["need"])
    same("anchor_bottom", d["anchor_bottom"], h["anchors"][0])
    same("anchor_top", d["anchor_top"], h["anchors"][1])
    n += 1
    if d["bend"] != h["bend"]:
        bad.append(f"{name}: bend engine {d['bend']} hand {h['bend']}")
    if h["kinks"]:
        same("kink_flight", d["kink_flight"], h["kinks"][0])
        same("kink_landing", d["kink_landing"], h["kinks"][1])
    elif d["kink_flight"] is not None:
        bad.append(f"{name}: a kink by the engine, none by hand")
    # spacings: the area's, within the tolerance of the closed form
    n += 3
    near = {spacing_for(h["as_req"] * (1 + e), dia, h["s_max"]) for e in (-AS_TOL, 0.0, AS_TOL)}
    if d["spacing"] not in near and d["spacing"] >= min(near):
        bad.append(f"{name}: main spacing engine {d['spacing']} hand {sorted(near)}")
    if d["spacing"] < min(near):  # closed up for the deflection: the widest that passes
        if not h["verdicts"]["deflection"] or (d["spacing"] + 10 <= max(near) and deflects(s, t, dia, d["spacing"] + 10)):
            bad.append(f"{name}: main bars closed up to {d['spacing']}, not the widest that passes the deflection")
    if (d["dist_dia"], d["dist_spacing"]) != (h["dd"], h["s_dist"]):
        bad.append(f"{name}: distribution engine T{d['dist_dia']} @ {d['dist_spacing']} hand T{h['dd']} @ {h['s_dist']}")
    same("as_top", d["as_top"], h["as_top"], AS_TOL)
    if h["s_top"] is not None:
        near_top = {spacing_for(h["as_top"] * (1 + e), dia, h["s_max"]) for e in (-AS_TOL, 0.0, AS_TOL)}
        if d["top_spacing"] not in near_top:
            bad.append(f"{name}: top spacing engine {d['top_spacing']} hand {sorted(near_top)}")
    # the landings across, at the engine's bars, and the bars the rule gives
    if h["landings"]:
        if not d.get("landings"):
            bad.append(f"{name}: no landings designed by the engine")
        else:
            for end in ("bottom", "top"):
                xe, xp = d["landings"][end], h["landings"][end]
                xh = landing_hand(s, h, end, xe["dia"], xe["spacing"])
                assert xh is not None
                for k in ("length", "e", "reaction", "w_own", "p", "w", "d", "span", "mu", "mu_lim", "as_min", "s_max", "d_along", "s_max_dist",
                          "vu", "tau_v", "pt", "k", "ld", "side"):
                    same(f"{end} landing {k}", xe[k], xh[k])
                for k in ("as_flex", "as_req", "fs", "kt", "as_top"):
                    same(f"{end} landing {k}", xe[k], xh[k], AS_TOL)
                same(f"{end} landing tau_c", xe["tau_c"], xh["tc"])
                same(f"{end} landing as_prov", xe["as_prov"], xh["as_prov"])
                same(f"{end} landing defl_ratio", xe["defl_ratio"], xh["span"] / xh["d"])
                same(f"{end} landing defl_allow", xe["defl_allow"], xh["allow"], AS_TOL)
                same(f"{end} landing anchor_need", xe["anchor_need"], xh["need"])
                same(f"{end} landing anchor", xe["anchor"], xh["anchor"])
                n += 3
                if xe["bend"] != xh["bend"]:
                    bad.append(f"{name}: {end} landing bend engine {xe['bend']} hand {xh['bend']}")
                near_top = {spacing_for(xh["as_top"] * (1 + e_), xe["dia"], xh["s_max"]) for e_ in (-AS_TOL, 0.0, AS_TOL)}
                if xe["top_spacing"] not in near_top:
                    bad.append(f"{name}: {end} landing top spacing engine {xe['top_spacing']} hand {sorted(near_top)}")
                if (xe["dia"], xe["spacing"]) != (xp["dia"], xp["spacing"]):
                    near = {spacing_for(xp["as_req"] * (1 + e_), xp["dia"], xp["s_max"]) for e_ in (-AS_TOL, 0.0, AS_TOL)}
                    if not (xe["dia"] == xp["dia"] and xe["spacing"] in near):
                        bad.append(f"{name}: {end} landing bars engine T{xe['dia']} @ {xe['spacing']} hand T{xp['dia']} @ {xp['spacing']}")
                h["verdicts"].update(xh["verdicts"])  # the engine's own bars, checked by hand
    elif d.get("landings"):
        bad.append(f"{name}: landings designed by the engine, none by hand")
    # verdicts
    checks = {i["id"]: i["ok"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check"}
    n += 1
    if set(checks) != set(h["verdicts"]):
        bad.append(f"{name}: checks engine {sorted(checks)} hand {sorted(h['verdicts'])}")
    for k, v in h["verdicts"].items():
        n += 1
        if checks.get(k) != v:
            bad.append(f"{name}: check {k} engine {checks.get(k)} hand {v}")
    # flags
    two = 2 * s["riser_mm"] + s["tread_mm"]
    flags = [fl["message"] for fl in res["sheet"]["flags"]]
    n += 3
    if any("2R + T" in m for m in flags) != (not 550 <= two <= 700):
        bad.append(f"{name}: the comfort flag")
    if any("embedded at least 110 mm" in m for m in flags) != (h["ns"] > 0):
        bad.append(f"{name}: the built-in flag")
    if any("closer than 100 mm" in m for m in flags) != (d["spacing"] < 100):
        bad.append(f"{name}: the spacing warning")
    return n, bad


def flight_bars(s: dict, d: dict, h: dict, shared: tuple[str, float] | None = None) -> list[tuple[int, int, float]]:
    """The flight's schedule as (dia, count, cutting length) from its coordinates. ``shared``: (end, length), the landing at that end
    shared with another flight, whose distribution bars over the length from the slab's end are counted with the stair, the flight's
    own stopping a spacing short of them."""
    f = flight(s, d["t"])
    c, dia, t, L_d = h["c"], d["dia"], d["t"], h["ld"]
    width = s["width_mm"] + 110 * h["ns"]
    leg = t - 2 * c
    kink = f["sk2"] is not None
    want: list[tuple[int, int, float]] = []  # (dia, count, cutting length)
    n_main = math.floor((width - 2 * c - dia) / d["spacing"] + 1e-9) + 1
    a_len = length_on(f["soffit_line"], f["xs"] + c, h["X"] if kink else f["xe"] - c) + (L_d if kink else 0.0)
    legs = (1 if h["bend"] else 0) + (1 if h["bend"] and not kink else 0)
    want.append((dia, n_main, ceil5(a_len + legs * (leg - 2 * dia))))
    if kink:
        want.append((dia, n_main, ceil5(f["xe"] - c - h["X"] + L_d + (leg - 2 * dia if h["bend"] else 0.0))))
    lo, hi = f["extent"]
    if f["faces"]:
        e = 0.1 * f["L"]
        n_top = math.floor((width - 2 * c - dia) / h["s_top"] + 1e-9) + 1
        tops = (length_on(f["top_line"], f["xs"] + c, f["faces"][0] + e), length_on(f["top_line"], f["faces"][1] - e, f["xe"] - c))
        for length in tops:
            want.append((dia, n_top, ceil5(length + leg - 2 * dia)))
    dd, sd = h["dd"], h["s_dist"]
    cut = None if shared is None else (hi - shared[1] if shared[0] == "top" else lo + shared[1])

    def bars(line: list[tuple[float, float]], a: float, b: float) -> int:
        """At sd along the line from a to b, one at each end; short of the shared landing's bars."""
        if cut is not None and shared is not None and shared[0] == "top" and b > cut:
            return math.floor(length_on(line, a, cut) / sd + 1e-9) if cut > a else 0
        if cut is not None and shared is not None and shared[0] == "bottom" and a < cut:
            return math.floor(length_on(line, cut, b) / sd + 1e-9) if b > cut else 0
        return math.floor(length_on(line, a, b) / sd + 1e-9) + 1

    landings = d.get("landings")
    if landings:  # the landings' bars across stand in for the distribution bars over their level soffits
        want.append((dd, max(math.floor(length_on(f["soffit_line"], f["sk1"], f["sk2"]) / sd + 1e-9) + 1 - 2, 0), ceil5(width - 2 * c)))
    else:
        want.append((dd, bars(f["soffit_line"], lo + c, hi - c), ceil5(width - 2 * c)))
    if f["faces"]:
        e = 0.1 * f["L"]
        n_td = sum(bars(f["top_line"], a, b) for a, b in ((lo + c, f["faces"][0] + e), (f["faces"][1] - e, hi - c)))
        if n_td:
            want.append((dd, n_td, ceil5(width - 2 * c)))
    if landings:
        W, w = s["width_mm"], s["support_width_mm"]
        across = W + 2 * w

        def across_count(b: float, db: float, sp: float) -> int:
            return math.floor((b - 2 * c - db) / sp + 1e-9) + 1

        for end in ("bottom", "top"):
            x = landings[end]
            dx, sx, st_ = x["dia"], x["spacing"], x["top_spacing"]
            level = f["sk1"] - f["xs"] - c if end == "bottom" else f["xe"] - c - f["sk2"]  # its level soffit from the far edge's cover
            top_len = f["x1"] - f["xs"] if end == "bottom" else f["xe"] - f["x2"]  # its level top, the far edge to the riser
            L_dx = ld(dx, float(s["fck"]), float(s["fy"]))
            bend = w - c < L_dx / 3
            want.append((dx, math.floor(level / sx + 1e-9) + 1, ceil5(across - 2 * c + (2 * (leg - 2 * dx) if bend else 0.0))))
            extra = across_count(across, dia, d["spacing"]) - across_count(width, dia, d["spacing"]) if across > width else 0
            if extra > 0:
                want.append((dia, extra, ceil5(level)))
            span = W + min(t - c - dia - dx / 2, w)
            a_top = (w - c) + 0.1 * span
            want.append((dx, 2 * (math.floor((top_len - 2 * c) / st_ + 1e-9) + 1), ceil5(a_top + leg - 2 * dx)))
            want.append((dd, 2 * (math.floor(a_top / sd + 1e-9) + 1), ceil5(top_len - 2 * c)))
    return want


def take_off(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    """The schedule and the quantities from the flight's coordinates."""
    d, f = res["data"], flight(s, res["data"]["t"])
    h = hand(s, d["t"], d["dia"], d["spacing"])
    assert h is not None
    bad: list[str] = []
    want = flight_bars(s, d, h)
    items = res["bbs"]["items"]
    got = [(i["dia"], i["count"], i["cutting_length_mm"]) for i in items]
    if got != want:
        bad.append(f"{name}: schedule engine {got} hand {want}")
    weight = sum(nb * length / 1000 * STEEL * area_of(db) * 1e-6 for db, nb, length in want)
    q = res["quantities"]
    figures = 0
    # the schedule's total to 0.01 kg and the take-off's to 0.1 kg, so each within its rounding as well as 0.1 %
    for what, ev, hv, tol, dp in (("steel", res["bbs"]["total_weight_kg"], weight, 1e-3, 0.005), ("steel kg", q["steel_kg"], weight, 1e-3, 0.05)):
        figures += 1
        if abs(ev - hv) > tol * hv + dp:
            bad.append(f"{name}: {what} engine {ev} hand {hv:.3f}")
    a0, a1 = (f["faces"] if f["faces"] else (f["x1"], f["x2"]))
    section = shoelace(clip(f["outline"], a0, a1))
    concrete = section * (s["width_mm"] + 110 * h["ns"]) * 1e-9
    soffit = length_on(f["soffit_line"], a0, a1)
    formwork = (soffit * s["width_mm"] + f["n"] * f["R"] * s["width_mm"] + (2 - h["ns"]) * section) * 1e-6
    if s["support"] == "landings_across":  # each landing from its far edge to the riser, across the supports at its sides
        across = s["width_mm"] + 2 * s["support_width_mm"]
        for b0, b1 in ((f["xs"], f["x1"]), (f["x2"], f["xe"])):
            concrete += shoelace(clip(f["outline"], b0, b1)) * across * 1e-9
            formwork += (length_on(f["soffit_line"], b0, b1) * s["width_mm"] + d["t"] * across) * 1e-6
    for what, ev, hv in (("concrete", q["concrete_m3"], concrete), ("formwork", q["formwork_m2"], formwork)):
        figures += 1
        if abs(ev - hv) > 0.0006 + 1e-9:
            bad.append(f"{name}: {what} engine {ev} hand {hv:.4f}")
    return len(want) + figures, bad


def minimal(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    """The engine's choice is the one the rules give."""
    d = res["data"]
    t, bad = d["t"], []
    if s["waist_mm"] is None and res["status"] == "ok":
        a = pass_a(s, t)
        if passes(a):
            assert a is not None
            if (a["dia"], a["s_area"]) != (d["dia"], d["spacing"]):
                bad.append(f"{name}: at t = {t} the smallest bar 100 mm apart is T{a['dia']} @ {a['s_area']}, engine T{d['dia']} @ {d['spacing']}")
            thinner = pass_a(s, t - 10) if t - 10 >= 100 else None
            if passes(thinner) and not borderline(thinner):
                bad.append(f"{name}: a waist of {t - 10} passes by hand")
        elif any(passes(pass_a(s, 100 + 10 * i)) for i in range(31)):
            bad.append(f"{name}: a waist passes with the bars the area needs, but the engine closed the bars up")
    return 2, bad


ST = "app.modules.structural.domain.staircase"
FAULTS = [
    ("the landing's part of the span not capped at 1 m", f"{ST}.LANDING_EXTENSION", 1e9, "landings across, more than 2 m long"),
    ("the built-in sides' strips left loaded", f"{ST}.BUILT_IN_LOADED", 0.0, "both sides built in"),
    ("the open well's landings loaded in full", f"{ST}.OPEN_WELL_SHARE", 1.0, "open well"),
    ("shear without the slab factor k", "app.engineering.is456_slabs.shear_factor_k", lambda D: 1.0, "base"),
    ("the bars measured from the soffit's kink", f"{ST}.crossing", lambda g, c: g.sk2, "base"),
    ("the flight's reaction left off the landings", f"{ST}.landing_load", lambda reaction, w_own, e: (w_own * e / 1000.0, w_own),
     "landings across a 4 m flight: the landings govern the waist, their bars bent"),
    ("the landing spanning its clear width alone", f"{ST}.landing_span", lambda clear, d, w: clear, "landings across a wide flight: T12 across"),
]


def main() -> int:
    bad: list[str] = []
    defaults = StaircaseInput().model_dump()
    if defaults != BASE:
        bad.append(f"engine defaults differ from BASE: { {k: (defaults.get(k), BASE.get(k)) for k in set(defaults) | set(BASE) if defaults.get(k) != BASE.get(k)} }")
    base = design_staircase(StaircaseInput(**BASE))
    for key, want in BASE_EXPECTED.items():
        if base["data"].get(key) != want:
            bad.append(f"base: {key} engine {base['data'].get(key)} expected {want}")
    if abs(base["data"]["mu"] - BASE_MU) > 0.005:
        bad.append(f"base: M_u engine {base['data']['mu']} worked {BASE_MU}")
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
        res = design_staircase(StaircaseInput(**s))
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
        warned = any("waist entered does not pass" in fl["message"] for fl in res["sheet"]["flags"])
        if warned != (s["waist_mm"] is not None and bool(failed - {"grade", "cover"})):
            bad.append(f"{name}: the warning on the waist entered {'given' if warned else 'missing'}")
    for name, ov, want in STOPS:
        res = design_staircase(StaircaseInput(**dict(BASE, **ov)))
        if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
            bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
    caught = 0
    for label, target, replacement, case in FAULTS:
        s = dict(BASE, **(next(c[1] for c in CASES if c[0] == case) if case != "base" else {}))
        with mock.patch(target, replacement):
            res = design_staircase(StaircaseInput(**s))
        _, b = compare(label, s, res) if res["status"] != "stopped" else (0, ["stopped"])
        if b:
            caught += 1
        else:
            bad.append(f"faulty engine not caught: {label}")
    from app.modules.structural.domain import staircase
    assert staircase.LANDING_EXTENSION == 1000.0  # the patches are undone
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_base + n_take + n_min + len(BASE_EXPECTED) + 1} results agree with the independent hand check; {n_cases} values of "
          f"{len(CASES)} alternative-input cases and {len(STOPS)} stop states correct; {caught} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
