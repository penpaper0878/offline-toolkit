#!/usr/bin/env python3
"""Independent hand check of the circular water tank (STR-073, interpretations 306 to 311).

From the theory of shells and the clauses of IS 456:2000 and IS 3370 (Parts 1, 2 and 4) as commonly published, by a different
route where one exists:

  * the wall by integrating the shell's equation D w'''' + (E t / R^2) w = p step by step, E = 1 (engine: its exact solution, waves
    decaying from each end of each part of the height): the classical fourth-order Runge-Kutta rule on (w, w', w'', w''') in steps
    of 4 mm or less, the height cut where the pressure steps or bends; the two values at the foot that its support leaves free
    found by superposition, a run under the pressure and one for each of them, so that the top's two conditions hold (shooting);
    the ring tension E t w / R, the moment -D w'' and the shear -D w''' at each height the engine reads, the floor's hold on the
    foot and the roof's on the top; and, of the whole, the two holds against the pressure less the rings' share, the integral
    of p - N_theta / R by Simpson's rule on the engine's own ring tensions;
  * the pressures again: the liquid's gamma_w (h_w - x); the earth's at rest, K_0 = 1 - sin phi', on the effective stress, with
    its surcharge and the groundwater's own pressure below its level;
  * the points each face's bars are designed for, from those forces: the hoops' (nu M_x, N_theta) band by band, the vertical bars'
    M_x, the shear at the foot on the face in tension there, the floor's edge (M_0 with the thrust) and its tension; the bars
    searched among the points not exceeded in both by another, every point checked;
  * the sections (engine: ``engineering/is3370.py``): the steel at collapse by bisection on Annex G-1.1(b)'s moment about the bars,
    the tension added at 0.87 f_y, or with both faces in tension by statics about the far bars (engine: the closed-form root); the
    cracked section by moments about the tension's line of action, a cubic in the neutral axis's depth solved by regula falsi
    (engine: bisection), or the bars alone where the section is cracked through; Annex F's width with IS 3370's stiffening; a_cr
    by Pythagoras; Table 19 written out here, k of Cl. 40.2.1.1 as 1.3 - 0.002 (D - 150) between 1.0 and 1.3;
  * the bars searched again, scanning each size's spacings down from the widest allowed (engine: bisection): the hoops alike on
    both faces, each face against its points with the other's bars as the far layer; the vertical bars, their zone at the foot,
    the main bars, any extra bars between them at the foot and how far these run; then every face with the far face's bars as
    provided;
  * the dome by the membrane theory from its geometry, the stress at collapse, a quarter of Zoelly's pressure with the long-term
    modulus, its mesh; the ring beam's tension H R, its bars round its section by their gaps, the width of its cracks in direct
    tension by the bars alone;
  * the floor: its meshes raised by a tenth at a time for the wall's thrust, the thrust's crack, lambda, the edge's extra bars
    and their reach by stepping along the floor in 1 mm (engine: bisection);
  * the weights from the outlines and the dome's cap 2 pi a h; the uplift, flotation and the net pressure on the ground;
  * the take-off: the schedule's rows again (the counts round the circles, the rings and their laps, the floor's chords and the
    dome's arcs at their offsets), their weights at d^2/162.2 kg/m; the concrete, the formwork and the earthwork from the
    outlines, the excavation a frustum of a cone;
  * every check on the sheet against its value by hand, the set of checks as expected; faults planted in the engine, each caught.
"""

import dataclasses
import math
import pathlib
import sys
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from pydantic import ValidationError  # noqa: E402

from app.engineering import is456, shells  # noqa: E402
from app.modules.structural.domain import circular_tank as ct  # noqa: E402
from app.modules.structural.domain import circular_tank_detailing as det  # noqa: E402
from app.modules.structural.domain import tank_sections as ts  # noqa: E402
from app.modules.structural.domain.circular_tank import CircularTankInput, design_circular_tank  # noqa: E402

GW = 9.81  # kN/m3, water and the groundwater
NU = 0.2  # Poisson's ratio of concrete
ES = 2e5  # N/mm2
GAMMA_F = 1.5
STRESS = 0.8  # the bars' stress in service, times f_y
FLOAT = 1.2  # against flotation and the floor's uplift
DIAS = (10, 12, 16, 20, 25)
STOCK = 12000.0
WIDTHS = {"normal": 0.2, "tight": 0.1}
AS_TOL = 1e-3  # the engine's closed form of Annex G-1.1(b) takes 4.6 for 4 / 0.87
GRID = 120  # the heights the engine reads the wall at: a 120th of its height apart
STEP = 0.004  # m, the Runge-Kutta rule's longest step

# Table 19, tau_c in N/mm2, as commonly published; M 40 and above alike
_PT = (0.15, 0.25, 0.50, 0.75, 1.00, 1.25, 1.50, 1.75, 2.00, 2.25, 2.50, 2.75, 3.00)
_TABLE19 = {
    30: (0.29, 0.37, 0.50, 0.59, 0.66, 0.71, 0.76, 0.80, 0.84, 0.88, 0.91, 0.94, 0.96),
    35: (0.29, 0.37, 0.50, 0.59, 0.67, 0.73, 0.78, 0.82, 0.86, 0.90, 0.93, 0.96, 0.99),
    40: (0.30, 0.38, 0.51, 0.60, 0.68, 0.74, 0.79, 0.84, 0.88, 0.92, 0.95, 0.98, 1.01),
}
_BOND = {30: 1.5, 35: 1.7, 40: 1.9}  # Cl. 26.2.1.1, plain bars in tension, M 40 and above alike; deformed bars 60 per cent more


def table19(fck: float, pt: float) -> float:
    row = _TABLE19[min(int(fck), 40)]
    if pt <= _PT[0]:
        return row[0]
    if pt >= _PT[-1]:
        return row[-1]
    k = next(i for i in range(1, len(_PT)) if pt <= _PT[i])
    return row[k - 1] + (row[k] - row[k - 1]) * (pt - _PT[k - 1]) / (_PT[k] - _PT[k - 1])


def k_slab(t: float) -> float:
    return min(max(1.3 - 0.002 * (t - 150.0), 1.0), 1.3)


def ld(dia: float, fck: float, fy: float) -> float:
    return dia * 0.87 * fy / (4.0 * _BOND[min(int(fck), 40)] * 1.6)


def sizes(t: float) -> list[int]:
    """Cl. 26.5.2.2: bars not thicker than an eighth of the section."""
    return [d for d in DIAS if d <= t / 8.0] or [DIAS[0]]


def simpson_points(ys: list[float], h: float) -> float:
    """Simpson's rule on an even number of equal intervals."""
    n = len(ys) - 1
    assert n % 2 == 0
    return h / 3.0 * (ys[0] + ys[-1] + sum((4 if k % 2 else 2) * ys[k] for k in range(1, n)))


class Tally:
    def __init__(self) -> None:
        self.n = 0
        self.bad: list[str] = []

    def rel(self, label: str, got: float | None, want: float, tol: float, floor: float = 1e-9) -> None:
        """Within tol of the value by hand, and 1e-6 for the data's six places."""
        self.n += 1
        if got is None or not math.isfinite(got) or abs(got - want) > max(tol * max(abs(want), floor), 1e-6):
            self.bad.append(f"{label}: engine {got}, hand {want:.6g}")

    def near(self, label: str, got: float | None, want: float, tol: float) -> None:
        self.n += 1
        if got is None or not math.isfinite(got) or abs(got - want) > tol:
            self.bad.append(f"{label}: engine {got}, hand {want:.6g} (within {tol:.3g})")

    def equal(self, label: str, got, want) -> None:
        self.n += 1
        if got != want:
            self.bad.append(f"{label}: engine {got}, hand {want}")


# ------------------------------------------------------------------------------------------- the wall, step by step


@dataclasses.dataclass(frozen=True)
class Hand:
    """The tank's plan, heights and pressures by hand, m and kN."""

    r_in: float
    t: float
    R: float  # to the wall's mid-surface
    r_out: float
    r_floor: float
    tf: float
    H: float
    hw: float
    he: float
    hg: float | None  # the groundwater above the floor's top; None below the floor's underside
    uplift: float
    k0: float
    top: str  # how the roof holds the wall's top
    small: bool


def hand_of(inp: CircularTankInput) -> Hand:
    t, tf = inp.wall_mm / 1000.0, inp.floor_mm / 1000.0
    r_in = inp.diameter_m / 2.0
    under = inp.floor_level_m - tf
    gw = inp.groundwater_m
    hg = None if gw is None or gw <= under + 1e-9 else gw - inp.floor_level_m
    r_out = r_in + t
    H = inp.top_level_m - inp.floor_level_m
    return Hand(r_in, t, r_in + t / 2.0, r_out, r_out + inp.projection_mm / 1000.0, tf, H, inp.fsl_m - inp.floor_level_m,
                max(inp.ground_m - inp.floor_level_m, 0.0), hg, 0.0 if hg is None else gw - under,
                1.0 - math.sin(math.radians(inp.phi_deg)), "hinged" if inp.roof == "tied" else "free",
                max(2.0 * r_out, H) <= 15.0 + 1e-9)


def water(inp: CircularTankInput, h: Hand):
    return lambda x: inp.liquid_kn_m3 * (h.hw - x) if x < h.hw else 0.0


def earth(inp: CircularTankInput, h: Hand):
    """The earth's pressure on the empty tank, inward (negative)."""
    wet_top = min(max(h.hg, 0.0), h.he) if h.hg is not None else 0.0

    def p(x: float) -> float:
        if x >= h.he:
            return 0.0
        wet = max(wet_top - x, 0.0)
        sigma = inp.soil_kn_m3 * (h.he - max(x, wet_top)) + (inp.soil_sat_kn_m3 - GW) * wet  # effective, vertical
        return -(h.k0 * (sigma + inp.surcharge_kn_m2) + GW * wet)

    return p, [wet_top, h.he]


@dataclasses.dataclass(frozen=True)
class Shot:
    """The wall's forces by hand at the heights asked for: the ring tension, the moment (outer face in tension positive), and the
    floor's and the roof's holds (positive with the wall pushing the floor and pulling the roof outward)."""

    hoop: list[float]
    moment: list[float]
    foot: float
    top: float


def shoot(h: Hand, foot: str, load, breaks: list[float], xs: list[float]) -> Shot:
    """D w'''' + k w = p by the Runge-Kutta rule from the foot, by superposition of a run under the load with nothing at the foot
    and a run for each value the foot leaves free, those found so that the top's conditions hold."""
    d = h.t ** 3 / (12.0 * (1.0 - NU * NU))
    k = h.t / (h.R * h.R)
    nodes: list[float] = []
    for x in sorted([*xs, *[b for b in breaks if 0.0 < b < h.H]]):
        if not nodes or x > nodes[-1] + 1e-9:
            nodes.append(x)
    free = {"fixed": (2, 3), "hinged": (1, 3), "free": (0, 1)}[foot]
    held = {"free": (2, 3), "hinged": (0, 2)}[h.top]
    runs = [[0.0] * 4, [0.0] * 4, [0.0] * 4]
    runs[1][free[0]], runs[2][free[1]] = 1.0, 1.0
    at = [[list(r) for r in runs]]

    def rk4(x: float, y: list[float], step: float, p) -> list[float]:
        def f(x: float, y: list[float]) -> tuple[float, float, float, float]:
            return y[1], y[2], y[3], ((p(x) if p is not None else 0.0) - k * y[0]) / d

        k1 = f(x, y)
        k2 = f(x + step / 2.0, [y[i] + step / 2.0 * k1[i] for i in range(4)])
        k3 = f(x + step / 2.0, [y[i] + step / 2.0 * k2[i] for i in range(4)])
        k4 = f(x + step, [y[i] + step * k3[i] for i in range(4)])
        return [y[i] + step / 6.0 * (k1[i] + 2.0 * k2[i] + 2.0 * k3[i] + k4[i]) for i in range(4)]

    for a, b in zip(nodes, nodes[1:], strict=False):
        n = max(1, math.ceil((b - a) / STEP - 1e-9))
        step = (b - a) / n
        lo, hi = a + 1e-12, b - 1e-12

        def piece(x: float, lo: float = lo, hi: float = hi) -> float:  # the load within the piece, its ends' one-sided values
            return load(min(max(x, lo), hi))

        for j in range(3):
            y, x = runs[j], a
            for _ in range(n):
                y = rk4(x, y, step, piece if j == 0 else None)
                x += step
            runs[j] = y
        at.append([list(r) for r in runs])
    p_, a_, b_ = runs
    i0, i1 = held
    det_ = a_[i0] * b_[i1] - a_[i1] * b_[i0]
    ca = (-p_[i0] * b_[i1] + p_[i1] * b_[i0]) / det_
    cb = (-a_[i0] * p_[i1] + a_[i1] * p_[i0]) / det_

    def state(q: int) -> list[float]:
        s = at[q]
        return [s[0][i] + ca * s[1][i] + cb * s[2][i] for i in range(4)]

    index = [min(range(len(nodes)), key=lambda q, x=x: abs(nodes[q] - x)) for x in xs]
    ws = [state(q) for q in index]
    return Shot([h.t * w[0] / h.R for w in ws], [-d * w[2] for w in ws], -d * state(0)[3], d * state(len(nodes) - 1)[3])


@dataclasses.dataclass
class Env:
    """The points each face is designed for, from the forces by hand."""

    shots: list[Shot]
    xs: list[float]
    vertical: dict[str, list[tuple[float, float]]]  # face -> (m, y), every case
    hoop: dict[tuple[int, str], list[tuple[float, float]]]  # (band, face) -> (m, n)
    shear: dict[str, float]  # face -> the greatest shear at the foot in service, of the cases putting the face in tension there
    edge: dict[str, list[tuple[float, float]]]
    tension: float
    tie: float
    compression: float | None


_ANALYSIS: dict[str, tuple[Hand, Env, list]] = {}


def analysis(name: str, inp: CircularTankInput) -> tuple[Hand, Env, list]:
    """The forces by hand of each case and the points from them, once for each tank."""
    if name in _ANALYSIS:
        return _ANALYSIS[name]
    h = hand_of(inp)
    xs = [h.H * i / GRID for i in range(GRID + 1)]
    cases = [(water(inp, h), [h.hw])]
    if h.he > 0:
        p, br = earth(inp, h)
        cases.append((p, br))
    shots = [shoot(h, inp.base, p, br, xs) for p, br in cases]
    bands = [(h.H * k / inp.hoop_bands, h.H * (k + 1) / inp.hoop_bands) for k in range(inp.hoop_bands)]
    vertical: dict[str, list[tuple[float, float]]] = {"inner": [], "outer": []}
    hoop: dict[tuple[int, str], list[tuple[float, float]]] = {(k, f): [] for k in range(len(bands)) for f in ("inner", "outer")}
    edge: dict[str, list[tuple[float, float]]] = {"top": [], "bottom": []}
    shear: dict[str, float] = {}
    tension, compression = 0.0, None
    for s in shots:
        for y, n, m in zip(xs, s.hoop, s.moment, strict=True):
            for f, sign in (("inner", -1.0), ("outer", 1.0)):
                vertical[f].append((sign * m, y))
                for k, (lo, hi) in enumerate(bands):
                    if lo - 1e-9 <= y <= hi + 1e-9:
                        hoop[(k, f)].append((sign * NU * m, max(n, 0.0)))
            if n < 0 and (compression is None or -n > compression):
                compression = -n
        if inp.base == "free":
            continue
        m_face = s.moment[0] if inp.base == "fixed" else s.moment[1]  # just above a hinge
        f = "outer" if m_face > 0 else "inner"
        if abs(s.foot) > 0:
            shear[f] = max(shear.get(f, 0.0), abs(s.foot))
        edge["top"].append((-s.moment[0], max(s.foot, 0.0)))
        edge["bottom"].append((s.moment[0], max(s.foot, 0.0)))
        tension = max(tension, s.foot)
    tie = max([s.top for s in shots] + [0.0]) if h.top == "hinged" else 0.0
    out = (h, Env(shots, xs, vertical, hoop, shear, edge, tension, tie, compression), cases)
    _ANALYSIS[name] = out
    return out


def analysis_by_hand(name: str, inp: CircularTankInput, res: dict, h: Hand, env: Env, cases: list, t: Tally) -> None:
    d = res["data"]
    g = d["geometry"]
    for k, v in (("r_in", h.r_in), ("r_mid", h.R), ("r_out", h.r_out), ("r_floor", h.r_floor), ("H", h.H), ("hw", h.hw), ("he", h.he),
                 ("uplift", h.uplift)):
        t.rel(f"{name}: {k}", g[k], v, 1e-9)
    t.equal(f"{name}: the groundwater above the underside", g["hg"] is None, h.hg is None)
    t.rel(f"{name}: K_0", d["k0"], h.k0, 1e-9)
    t.equal(f"{name}: the top held", d["top"], h.top)
    t.equal(f"{name}: a small tank", d["small"], h.small)
    t.rel(f"{name}: beta", d["beta"], (3.0 * (1.0 - NU * NU)) ** 0.25 / math.sqrt(h.R * h.t), 1e-8)
    t.equal(f"{name}: the cases", len(d["cases"]), len(cases))
    for i, (y, x) in enumerate(zip(d["heights"], env.xs, strict=True)):
        if i % 20 == 0:
            t.near(f"{name}: height {i}", y, x, 1e-6)
    for ci, (s, f) in enumerate(zip(env.shots, d["forces"], strict=False)):
        nmax = max(max(abs(v) for v in s.hoop), 1.0)
        mmax = max(max(abs(v) for v in s.moment), 1.0)
        for i in range(0, GRID + 1, 4):
            t.near(f"{name}: case {ci + 1}: N_theta at {env.xs[i]:.3f} m", f["hoop"][i], s.hoop[i], 1e-6 * nmax + 2e-6)
            t.near(f"{name}: case {ci + 1}: M_x at {env.xs[i]:.3f} m", f["moment"][i], s.moment[i], 1e-6 * mmax + 2e-6)
        t.near(f"{name}: case {ci + 1}: the floor's hold", f["foot_shear"], s.foot, 1e-6 * max(abs(s.foot), 1.0) + 2e-6)
        t.near(f"{name}: case {ci + 1}: the roof's hold", f["top_force"], s.top if h.top == "hinged" else 0.0,
               1e-6 * max(abs(s.top), 1.0) + 2e-6)
        # of the whole: the holds carry the pressure the rings do not, integral of p - N_theta / R
        p, breaks = cases[ci]
        cuts = sorted({0.0, h.H, *[b for b in breaks if 0.0 < b < h.H]})
        load = sum((b - a) / 6.0 * (p(a + 1e-12) + 4.0 * p((a + b) / 2.0) + p(b - 1e-12)) for a, b in zip(cuts, cuts[1:], strict=False))
        rings = simpson_points([n / h.R for n in f["hoop"]], h.H / GRID)
        t.near(f"{name}: case {ci + 1}: the holds against the load less the rings'", f["foot_shear"] + f["top_force"], load - rings,
               2e-4 * max(abs(load), 1.0))
    for face, v in env.shear.items():
        got = d["shear"].get(face)
        t.rel(f"{name}: the shear at the foot, {face} face", None if got is None else got["v"], v, 1e-6, 1.0)
    t.equal(f"{name}: the faces with a shear at the foot", sorted(d["shear"]), sorted(env.shear))
    t.rel(f"{name}: the floor's tension", d["floor"]["tension"], env.tension, 1e-6, 1.0)
    t.rel(f"{name}: the pull on the roof", d["tie"], env.tie, 1e-6, 1.0)
    if env.compression is None:
        t.equal(f"{name}: no ring compression", d["compression"], None)
    else:
        t.rel(f"{name}: the greatest ring compression", d["compression"], env.compression, 1e-6, 1.0)


# ------------------------------------------------------------------------------------------------------ the sections by hand


@dataclasses.dataclass(frozen=True)
class Ctx:
    fck: float
    fy: float
    m: float
    limit: float
    cover: float


def m_lim(c: Ctx, d: float) -> float:
    """Annex G-1.1(c), N mm on 1000 mm."""
    xu = 0.0035 / (0.0055 + 0.87 * c.fy / ES) * d
    return 0.36 * c.fck * 1000.0 * xu * (d - 0.42 * xu)


def a_one(c: Ctx, ms: float, d: float) -> float:
    """Annex G-1.1(b) by bisection: 0.87 f_y A d (1 - A f_y / (b d f_ck)) = M."""
    lo, hi = 0.0, 1000.0 * d * c.fck / (2.0 * c.fy)  # the moment rises to its peak there
    for _ in range(100):
        mid = (lo + hi) / 2.0
        lo, hi = (mid, hi) if 0.87 * c.fy * mid * d * (1.0 - mid * c.fy / (1000.0 * d * c.fck)) < ms else (lo, mid)
    return (lo + hi) / 2.0


def steel(c: Ctx, t: float, d: float, d_far: float, mu: float, nu: float) -> tuple[float, float]:
    """The near face's steel at collapse (mm2/m) and the moment about its bars (N mm): moments about the bars, or both faces in
    tension by statics about the far bars."""
    ms = mu - nu * (d - t / 2.0)
    if ms > 0:
        return a_one(c, min(ms, m_lim(c, d)), d) + nu / (0.87 * c.fy), ms
    return max((mu + nu * (t / 2.0 - d_far)) / (d - d_far), 0.0) / (0.87 * c.fy), ms


def _root(g, lo: float, hi: float) -> float:
    """The first sign change of g scanning up from lo, refined by regula falsi (the Illinois rule)."""
    n = 64
    xs = [lo + (hi - lo) * k / n for k in range(n + 1)]
    gs = [g(x) for x in xs]
    for k in range(n):
        if gs[k] == 0.0:
            return xs[k]
        if gs[k] * gs[k + 1] < 0:
            a, b, fa, fb = xs[k], xs[k + 1], gs[k], gs[k + 1]
            x = b
            for _ in range(300):
                x = b - fb * (b - a) / (fb - fa)
                fx = g(x)
                if fx == 0.0 or abs(b - a) < 1e-13 * max(1.0, abs(x)):
                    return x
                if fx * fb < 0:
                    a, fa = b, fb
                else:
                    fa /= 2.0
                b, fb = x, fx
            return x
    raise ValueError("no neutral axis")


def section(t: float, a: float, d: float, a2: float, d2: float, m: float, moment: float, tension: float) -> tuple[str, float, float, float]:
    """The cracked section (b = 1000 mm): the kind, the neutral axis's depth from the far face, the strain at the near face and the
    near bars' stress. The moment (N mm, positive with the near face in tension) about the mid-depth, the tension (N) at it."""
    b = 1000.0
    if tension > 0:
        z = t / 2.0 + moment / tension  # the tension's line of action, from the far face
        tt = tension * (z - d2) / (d - d2)  # the bars alone: moments about each other
        e_n, e_f = tt / (ES * a), (tension - tt) / (ES * a2)
        slope = (e_n - e_f) / (d - d2)
        near_face, far_face = e_n + slope * (t - d), e_f - slope * d2
        if near_face <= 0:
            return "compression", 0.0, 0.0, 0.0
        if far_face >= 0:
            return "tension", 0.0, near_face, ES * e_n
    elif moment <= 0:
        return "compression", 0.0, 0.0, 0.0

    def mf(x: float) -> float:
        return m - 1.0 if d2 < x else m

    def force(x: float) -> float:
        return -b * x * x / 2.0 + m * a * (d - x) + mf(x) * a2 * (d2 - x)

    if tension > 0:
        x = _root(lambda x: -b * x * x / 2.0 * (x / 3.0 - z) + m * a * (d - x) * (d - z) + mf(x) * a2 * (d2 - x) * (d2 - z), 1e-9, d)
        ek = tension / force(x)  # E_c kappa
    else:
        x = _root(force, 1e-9, d)
        ek = moment / (-b * x * x / 2.0 * (x / 3.0 - t / 2.0) + m * a * (d - x) * (d - t / 2.0) + mf(x) * a2 * (d2 - x) * (d2 - t / 2.0))
    kappa = ek * m / ES
    return "flexure", x, kappa * (t - x), ES * kappa * (d - x)


def width(c: Ctx, t: float, a: float, d: float, a2: float, d2: float, moment: float, tension: float, acr: float,
          cmin: float) -> tuple[float, float]:
    """Annex F's width (in flexure) or 3 a_cr eps_m (cracked through), with IS 3370's stiffening; and the near bars' stress."""
    kind, x, e1, fs = section(t, a, d, a2, d2, c.m, moment, tension)
    tight = c.limit < 0.15
    if kind == "compression":
        return 0.0, 0.0
    if kind == "flexure":
        em = e1 - (1.5 if tight else 1.0) * 1000.0 * (t - x) ** 2 / (3.0 * ES * a * (d - x))
        return (3.0 * acr * em / (1.0 + 2.0 * (acr - cmin) / (t - x)) if em > 0 else 0.0), fs
    em = e1 - (1.0 if tight else 2.0 / 3.0) * 1000.0 * t / (ES * (a + a2))
    return (3.0 * acr * em if em > 0 else 0.0), fs


def a_cr(s: float, cover: float, dia: float) -> float:
    return math.sqrt((s / 2.0) ** 2 + (cover + dia / 2.0) ** 2) - dia / 2.0


def bar_area(dia: float, s: float) -> float:
    return 1000.0 * math.pi * dia * dia / 4.0 / s


def one(dia: float) -> float:
    return math.pi * dia * dia / 4.0


@dataclasses.dataclass
class Face:
    req: float
    ms: float  # kN m/m
    mlim: float
    width: float
    fs: float
    tau: float | None = None
    cap: float | None = None


def face(c: Ctx, t: float, area: float, d: float, acr: float, cmin: float, far: tuple[float, float], points: list,
         vu: float | None = None, early: tuple[float, float] | None = None) -> Face | None:
    """A face's bars by hand against its points (m, n); None as soon as one fails, when ``early`` (the least steel and the spacing
    allowed) is given."""
    out = Face(0.0, 0.0, m_lim(c, d) / 1e6, 0.0, 0.0)
    if vu is not None:
        pt = min(100.0 * area / (1000.0 * d), 3.0)
        out.tau, out.cap = vu * 1e3 / (1000.0 * d), k_slab(t) * table19(c.fck, pt)
        if early is not None and out.tau > out.cap + 1e-9:
            return None
    ms_max = -math.inf
    for m, n in points:
        req, ms = steel(c, t, d, far[1], GAMMA_F * m * 1e6, GAMMA_F * n * 1e3)
        ms_max = max(ms_max, ms)
        out.req = max(out.req, req)
        w, fs = width(c, t, area, d, far[0], far[1], m * 1e6, n * 1e3, acr, cmin)
        out.width, out.fs = max(out.width, w), max(out.fs, fs)
        if early is not None and (out.req > area + 1e-6 or ms > m_lim(c, d) + 1e-9 or out.width > c.limit + 1e-9
                                  or out.fs > STRESS * c.fy + 1e-9):
            return None
    out.ms = max(ms_max, 0.0) / 1e6
    return out


def passes(c: Ctx, f: Face | None, area: float, least: float, spacing: float, s_max: float) -> bool:
    return f is not None and (area >= least - 1e-6 and spacing <= s_max + 1e-9 and f.req <= area + 1e-6 and f.ms <= f.mlim + 1e-9
                              and f.width <= c.limit + 1e-9 and f.fs <= STRESS * c.fy + 1e-9 and (f.tau is None or f.tau <= f.cap + 1e-9))


def pareto(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """The points not exceeded in both the moment and the tension by another."""
    out: list[tuple[float, float]] = []
    best = -math.inf
    for m, n in sorted(points, key=lambda q: (-q[0], -q[1])):
        if n > best + 1e-9:
            out.append((m, n))
            best = n
    return out


def search(c: Ctx, t: float, points: list, least: float, depth_of, cover_to: float, far: tuple[float, float],
           vu: float | None) -> tuple[int, float]:
    """Of each size the widest spacing that passes, scanning down from the widest allowed; of those the least steel."""
    best: tuple[int, float] | None = None
    for dia in sizes(t):
        d = depth_of(dia)
        s_max = min(300.0, 3.0 * d)
        for q in range(int((s_max - 100.0) / 10.0 + 1e-9), -1, -1):
            s = 100.0 + 10.0 * q
            area = bar_area(dia, s)
            if area < least - 1e-6:
                continue
            f = face(c, t, area, d, a_cr(s, cover_to, dia), cover_to, far, points, vu, early=(least, s_max))
            if passes(c, f, area, least, s, s_max):
                if best is None or area < bar_area(*best) * (1.0 - 1e-6):
                    best = (dia, s)
                break
    return best if best is not None else (sizes(t)[-1], 100.0)


def hoops_search(c: Ctx, t: float, pts_in: list, pts_out: list, least: float) -> tuple[int, float]:
    """The hoops alike on both faces: of each size the widest spacing at which both pass, each against its own points with the
    other's bars as the far layer; of those the least steel."""
    best: tuple[int, float] | None = None
    for dia in sizes(t):
        d = t - c.cover - dia / 2.0
        s_max = min(300.0, 3.0 * d)
        for q in range(int((s_max - 100.0) / 10.0 + 1e-9), -1, -1):
            s = 100.0 + 10.0 * q
            area = bar_area(dia, s)
            if area < least - 1e-6:
                continue
            far, acr = (area, c.cover + dia / 2.0), a_cr(s, c.cover, dia)
            if all(passes(c, face(c, t, area, d, acr, c.cover, far, pts, early=(least, s_max)), area, least, s, s_max)
                   for pts in (pts_in, pts_out)):
                if best is None or area < bar_area(*best) * (1.0 - 1e-6):
                    best = (dia, s)
                break
    return best if best is not None else (sizes(t)[-1], 100.0)


def zone_of(pts: list[tuple[float, float]]) -> float:
    """The height up to which a face's greatest moment of the cases falls from the foot's, where that is the greatest on the wall
    and puts the face in tension; 0 otherwise."""
    top: dict[float, float] = {}
    for m, y in pts:
        top[y] = max(top.get(y, -math.inf), m)
    ys = sorted(top)
    env = [top[y] for y in ys]
    if env[0] <= 1e-9 or env[0] < max(env) - 1e-9:
        return 0.0
    i = next((q for q in range(len(env) - 1) if env[q + 1] >= env[q] - 1e-12), len(env) - 1)  # the first that does not fall
    return ys[i]


def vertical_search(c: Ctx, t: float, pts: list[tuple[float, float]], least: float, dh_f: float, dh_o: float, v_serv: float | None,
                    xs: list[float]) -> tuple[tuple[int, float], tuple[int, float] | None, float, float]:
    """A face's vertical bars searched again: the main bars, any extra bars at the foot, their reach (mm) and the zone (m)."""

    def depth_of(dia: float) -> float:
        return t - c.cover - dh_f - dia / 2.0

    cover_to = c.cover + dh_f
    far0 = (least, c.cover + dh_o + DIAS[0] / 2.0)
    vu = GAMMA_F * v_serv if v_serv is not None else None
    zone = zone_of(pts)
    above = [(m, 0.0) for m, y in pts if y >= zone - 1e-9] if zone > 0 else [(m, 0.0) for m, _ in pts]
    below = [(m, 0.0) for m, y in pts if y < zone - 1e-9] if zone > 0 else []
    main = search(c, t, pareto(above), least, depth_of, cover_to, far0, None if below else vu)
    if not below:
        return main, None, 0.0, 0.0
    dia, s = main
    area, d = bar_area(dia, s), depth_of(dia)
    s_max = min(300.0, 3.0 * d)
    if passes(c, face(c, t, area, d, a_cr(s, cover_to, dia), cover_to, far0, below, vu), area, least, s, s_max):
        return search(c, t, pareto([(m, 0.0) for m, _ in pts]), least, depth_of, cover_to, far0, vu), None, 0.0, 0.0
    extra: tuple[int, float] | None = None
    dd = d
    for de in sizes(t):
        extra, dd = (de, s), min(d, depth_of(de))
        total = area + bar_area(de, s)
        if passes(c, face(c, t, total, dd, a_cr(s / 2.0, cover_to, min(dia, de)), cover_to, far0, below, vu), total, least, s, s_max):
            break
    assert extra is not None
    bad = [y for m, y in pts if y < zone + 1e-9
           and not passes(c, face(c, t, area, d, a_cr(s, cover_to, dia), cover_to, far0, [(m, 0.0)]), area, least, s, s_max)]
    top = max(bad, default=0.0)
    nxt = next((y for y in xs if y > top + 1e-9), top)
    return main, extra, max(nxt * 1000.0 + max(dd, 12.0 * extra[0]), ld(extra[0], c.fck, c.fy)), zone


def sheet_checks(res: dict) -> dict[str, dict]:
    return {i["id"]: i for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check"}


def expect(t: Tally, checks: dict, want: set[str], label: str, key: str, lhs: float, rhs: float, tol: float) -> None:
    want.add(key)
    ch = checks.get(key)
    if ch is None:
        t.bad.append(f"{label}: no check {key}")
        return
    t.rel(f"{label} {key}: value", ch["lhs"], lhs, tol, 1e-6)
    t.rel(f"{label} {key}: limit", ch["rhs"], rhs, tol, 1e-6)


def face_checks(t: Tally, checks: dict, want: set[str], label: str, key: str, c: Ctx, f: Face, area: float, least: float, s: float,
                s_max: float) -> None:
    for suffix, lhs, rhs, tol in (("collapse", area, f.req, AS_TOL), ("mlim", f.ms, f.mlim, 1e-6), ("crack", f.width, c.limit, 1e-4),
                                  ("stress", f.fs, STRESS * c.fy, 1e-4), ("least", area, least, 1e-6), ("spacing", s, s_max, 1e-9)):
        expect(t, checks, want, label, f"{key}_{suffix}", lhs, rhs, tol)
    if f.tau is not None:
        expect(t, checks, want, label, f"{key}_shear", f.tau, f.cap, 1e-6)


def wall_by_hand(name: str, inp: CircularTankInput, res: dict, h: Hand, env: Env, c: Ctx, t: Tally, again: bool, want: set[str]) -> float:
    """The hoops and the vertical bars by hand against the sheet, searched again where ``again``. Returns the widest crack."""
    d = res["data"]
    wd = d["wall"]
    tw, cv = inp.wall_mm, inp.cover_mm
    ratio = 0.0024 if h.small else 0.0035
    least = ratio * min(tw / 2.0, 250.0) * 1000.0
    t.rel(f"{name}: the wall's least steel", wd["least"], least, 1e-9)
    checks = sheet_checks(res)
    widest = 0.0
    for k in range(inp.hoop_bands):
        hp = {f: wd["hoops"][f"{k + 1}_{f}"] for f in ("inner", "outer")}
        label = f"{name}: hoops, band {k + 1}"
        t.equal(f"{label}: alike on both faces", (hp["inner"]["dia"], hp["inner"]["spacing"]), (hp["outer"]["dia"], hp["outer"]["spacing"]))
        if again:
            t.equal(f"{label}: bars", (hp["inner"]["dia"], hp["inner"]["spacing"]),
                    hoops_search(c, tw, pareto(env.hoop[(k, "inner")]), pareto(env.hoop[(k, "outer")]), least))
        dia, s = hp["inner"]["dia"], hp["inner"]["spacing"]
        dd = tw - cv - dia / 2.0
        area = bar_area(dia, s)
        for f in ("inner", "outer"):
            t.rel(f"{label}, {f}: depth", hp[f]["depth"], dd, 1e-9)
            fh = face(c, tw, area, dd, a_cr(s, cv, dia), cv, (area, cv + dia / 2.0), env.hoop[(k, f)])
            assert fh is not None
            face_checks(t, checks, want, f"{label}, {f}", f"hoop{k + 1}_{f}", c, fh, area, least, s, min(300.0, 3.0 * dd))
            widest = max(widest, fh.width)
    dh = {f: max(wd["hoops"][f"{k + 1}_{f}"]["dia"] for k in range(inp.hoop_bands)) for f in ("inner", "outer")}
    vd = wd["vertical"]
    for f in ("inner", "outer"):
        o = "outer" if f == "inner" else "inner"
        v, vo = vd[f], vd[o]
        label = f"{name}: vertical bars, {f}"
        v_serv = env.shear.get(f)
        if again:
            main, extra, reach, zone = vertical_search(c, tw, env.vertical[f], least, dh[f], dh[o], v_serv, env.xs)
            t.equal(f"{label}: main bars", (v["main"]["dia"], v["main"]["spacing"]), main)
            t.equal(f"{label}: extra bars", None if v["extra"] is None else (v["extra"]["dia"], v["extra"]["spacing"]), extra)
            if extra is not None:
                t.near(f"{label}: the extra bars' reach", v["reach"], reach, 1e-3)
                t.near(f"{label}: the foot's zone", v["zone"], zone, 1e-6)
        dia, s = v["main"]["dia"], v["main"]["spacing"]
        cover_to = cv + dh[f]
        dd = tw - cv - dh[f] - dia / 2.0
        area = bar_area(dia, s)
        far = (bar_area(vo["main"]["dia"], vo["main"]["spacing"]), cv + dh[o] + vo["main"]["dia"] / 2.0)
        t.rel(f"{label}: depth", v["main"]["depth"], dd, 1e-9)
        ex = v["extra"]
        zone = v["zone"] if ex is not None else 0.0
        pts = [(m, 0.0) for m, y in env.vertical[f] if ex is None or y >= zone - 1e-9]
        vu = GAMMA_F * v_serv if v_serv is not None else None
        fm = face(c, tw, area, dd, a_cr(s, cover_to, dia), cover_to, far, pts, vu if ex is None else None)
        assert fm is not None
        s_max = min(300.0, 3.0 * dd)
        face_checks(t, checks, want, label, f"vertical_{f}", c, fm, area, least, s, s_max)
        widest = max(widest, fm.width)
        if ex is not None:
            de = ex["dia"]
            total = area + bar_area(de, s)
            df = min(dd, tw - cv - dh[f] - de / 2.0)
            foot_pts = [(m, 0.0) for m, y in env.vertical[f] if y < zone - 1e-9]
            ff = face(c, tw, total, df, a_cr(s / 2.0, cover_to, min(dia, de)), cover_to, far, foot_pts, vu)
            assert ff is not None
            face_checks(t, checks, want, f"{label}, at the foot", f"foot_{f}", c, ff, total, least, s, s_max)
            widest = max(widest, ff.width)
            t.rel(f"{label}: the extra bars' L_d", v["ld"], ld(de, c.fck, c.fy), 1e-6)
    if env.compression is not None:
        expect(t, checks, want, name, "ring_compression", GAMMA_F * env.compression / tw, 0.4 * c.fck, 1e-5)
    return widest


# ------------------------------------------------------------------------------------------------------ the roof by hand


def dome_by_hand(name: str, inp: CircularTankInput, res: dict, h: Hand, c: Ctx, t: Tally, want: set[str]) -> tuple[float, float]:
    """The dome and its ring beam. Returns the ring beam's widest crack and the dome's thrust (kN/m)."""
    d = res["data"]
    dm, rg = d["dome"], d["ring"]
    checks = sheet_checks(res)
    span = 2.0 * h.R
    rise = inp.dome_rise * span
    a = ((span / 2.0) ** 2 + rise * rise) / (2.0 * rise)
    phi0 = math.asin(span / 2.0 / a)
    td = inp.dome_mm
    g = td / 1000.0 * inp.concrete_kn_m3 + inp.roof_finish_kn_m2
    q = inp.roof_imposed_kn_m2
    n_phi = -g * a / (1.0 + math.cos(phi0)) - q * a / 2.0

    def n_theta(phi: float) -> float:
        return g * a * (1.0 / (1.0 + math.cos(phi)) - math.cos(phi)) - q * a / 2.0 * math.cos(2.0 * phi)

    for k, v in (("radius", a), ("angle", phi0), ("g", g), ("n_phi", n_phi), ("n_theta_foot", n_theta(phi0)), ("n_theta_crown", n_theta(0.0))):
        t.rel(f"{name}: the dome's {k}", dm[k], v, 1e-7, 1.0)
    stress = GAMMA_F * max(abs(n_phi), abs(n_theta(phi0)), abs(n_theta(0.0))) / td
    p_cr = 0.25 * 2.0 * (2500.0 * math.sqrt(c.fck) * 1000.0) * (td / 1000.0 / a) ** 2 / math.sqrt(3.0 * (1.0 - NU * NU))
    p_u = GAMMA_F * (g + q)
    least = 0.0012 * td * 1000.0
    s_max = min(2.5 * td, 450.0)
    best = None
    for dia in [dd for dd in (10, 12) if dd <= td / 8.0] or [10]:
        s = max(math.floor(min(1000.0 * one(dia) / least, s_max) / 10.0 + 1e-9) * 10.0, 100.0)
        if best is None or bar_area(dia, s) < bar_area(*best) * (1.0 - 1e-6):
            best = (dia, s)
    assert best is not None
    t.equal(f"{name}: the dome's bars", (dm["dia"], dm["spacing"]), best)
    expect(t, checks, want, name, "dome_imposed", q, max(0.75 - 0.52 * (rise / span) ** 2, 0.4), 1e-6)
    expect(t, checks, want, name, "dome_stress", stress, 0.4 * c.fck, 1e-6)
    expect(t, checks, want, name, "dome_buckling", p_u, p_cr, 1e-6)
    expect(t, checks, want, name, "dome_least", bar_area(*best), least, 1e-6)
    expect(t, checks, want, name, "dome_spacing", best[1], s_max, 1e-9)
    expect(t, checks, want, name, "dome_cover", td / 2.0 - best[0] / 2.0, inp.cover_mm, 1e-9)
    thrust = -n_phi * math.cos(phi0)
    t.rel(f"{name}: the dome's thrust", dm["thrust"], thrust, 1e-7, 1.0)
    t.rel(f"{name}: the dome's load on the ring beam", dm["load"], -n_phi * math.sin(phi0), 1e-7, 1.0)
    # the ring beam: of each size the fewest bars, an even number, that pass; of those the least steel
    b, hh = inp.ring_width_mm, inp.ring_depth_mm
    T = thrust * h.R
    inset = c.cover + 10.0

    def trial(dia: int, n: int) -> tuple[bool, float, float, float, float, float, float]:
        w0, d0 = b - 2.0 * (inset + dia / 2.0), hh - 2.0 * (inset + dia / 2.0)
        half = (n - 4) // 2
        kw = int(math.floor(half * w0 / (w0 + d0) + 0.5))
        gaps = (w0 / (kw + 1), d0 / (half - kw + 1))
        area = n * one(dia)
        acr = a_cr(max(gaps), inset, dia)
        e1, e2 = T * 1e3 / (ES * area), (1.0 if c.limit < 0.15 else 2.0 / 3.0) * b * hh / (ES * area)
        w = 3.0 * acr * (e1 - e2) if e1 > e2 else 0.0
        req, fs, s_min = GAMMA_F * T * 1e3 / (0.87 * c.fy), T * 1e3 / area, dia + max(dia, 25.0)
        ok = area >= req - 1e-6 and w <= c.limit + 1e-9 and fs <= STRESS * c.fy + 1e-9 and min(gaps) >= s_min - 1e-9
        return ok, area, req, w, fs, min(gaps), s_min

    chosen = None
    for dia in (12, 16, 20, 25):
        n = 4
        while True:
            r = trial(dia, n)
            if r[5] < r[6] - 1e-9:
                break
            if r[0]:
                if chosen is None or r[1] < chosen[2][1] * (1.0 - 1e-6):
                    chosen = (dia, n, r)
                break
            n += 2
    if chosen is None:
        n = 4
        while trial(25, n + 2)[5] >= trial(25, n + 2)[6] - 1e-9:
            n += 2
        chosen = (25, n, trial(25, n))
    dia, n, (ok, area, req, w, fs, close, s_min) = chosen
    t.equal(f"{name}: the ring beam's bars", (rg["count"], rg["dia"]), (n, dia))
    t.rel(f"{name}: the ring beam's tension", rg["tension"], T, 1e-7, 1.0)
    expect(t, checks, want, name, "ring_collapse", area, req, 1e-6)
    expect(t, checks, want, name, "ring_crack", w, c.limit, 1e-5)
    expect(t, checks, want, name, "ring_stress", fs, STRESS * c.fy, 1e-6)
    expect(t, checks, want, name, "ring_spacing", close, s_min, 1e-9)
    dl = hh - inset - dia / 2.0
    t.equal(f"{name}: the ring beam's links", (rg["link"]["dia"], rg["link"]["spacing"]), (10, math.floor(min(300.0, 0.75 * dl) / 10.0 + 1e-9) * 10.0))
    return w, thrust


# ------------------------------------------------------------------------------------------------------ the floor by hand


def floor_by_hand(name: str, inp: CircularTankInput, res: dict, h: Hand, env: Env, c: Ctx, t: Tally, want: set[str]) -> float:
    d = res["data"]
    fl = d["floor"]
    ratio = 0.0024 if h.small else 0.0035
    tf, cv = inp.floor_mm, inp.cover_mm
    zones = (min(tf / 2.0, 250.0), min(100.0, tf / 2.0))
    least = (ratio * zones[0] * 1000.0, ratio * zones[1] * 1000.0)
    t.rel(f"{name}: floor's top zone", fl["zones"][0], zones[0], 1e-9)
    t.rel(f"{name}: floor's bottom zone", fl["zones"][1], zones[1], 1e-9)
    checks = sheet_checks(res)

    def inner(dia: float) -> float:
        return tf - cv - 1.5 * dia

    def mesh(area: float) -> tuple[int, float]:
        best = None
        for dia in sizes(tf):
            s = math.floor(min(1000.0 * one(dia) / area, min(300.0, 3.0 * inner(dia))) / 10.0 + 1e-9) * 10.0
            if s >= 100.0 and (best is None or bar_area(dia, s) < bar_area(*best) * (1.0 - 1e-6)):
                best = (dia, s)
        return best or (DIAS[-1], 100.0)

    T = env.tension

    def tension_width(top: tuple[int, float], bottom: tuple[int, float]) -> float:
        if T <= 0:
            return 0.0
        at, ab = bar_area(*top), bar_area(*bottom)
        wb, _ = width(c, tf, ab, inner(bottom[0]), at, tf - inner(top[0]), 0.0, T * 1e3, a_cr(bottom[1], cv + bottom[0], bottom[0]), cv + bottom[0])
        wt, _ = width(c, tf, at, inner(top[0]), ab, tf - inner(bottom[0]), 0.0, T * 1e3, a_cr(top[1], cv + top[0], top[0]), cv + top[0])
        return max(wb, wt)

    k, step = 1.0, 0
    while True:
        top, bottom = mesh(k * least[0]), mesh(k * least[1])
        w_t = tension_width(top, bottom)
        if (0.87 * c.fy * (bar_area(*top) + bar_area(*bottom)) / 1e3 >= GAMMA_F * T - 1e-9 and w_t <= c.limit + 1e-9) or step >= 25:
            break
        k, step = k * 1.1, step + 1
    t.equal(f"{name}: floor's meshes", ((fl["top"]["dia"], fl["top"]["spacing"]), (fl["bottom"]["dia"], fl["bottom"]["spacing"])), (top, bottom))
    t.equal(f"{name}: floor's meshes raised", fl["raised"], step > 0)
    for face_, mesh_, lst in (("top", top, least[0]), ("bottom", bottom, least[1])):
        expect(t, checks, want, name, f"floor_{face_}_least", bar_area(*mesh_), lst, 1e-6)
        expect(t, checks, want, name, f"floor_{face_}_spacing", mesh_[1], min(300.0, 3.0 * inner(mesh_[0])), 1e-9)
    at, ab = bar_area(*top), bar_area(*bottom)
    if T > 0:
        expect(t, checks, want, name, "floor_tension", 0.87 * c.fy * (at + ab) / 1e3, GAMMA_F * T, 1e-5)
        expect(t, checks, want, name, "floor_tension_crack", w_t, c.limit, 1e-4)
    t.rel(f"{name}: floor's tension crack", fl["tension_width"], w_t, 1e-4, 1e-6)
    widest = w_t
    lam = (inp.subgrade_kn_m3 / (4.0 * 5000.0 * math.sqrt(c.fck) * 1000.0 * (tf / 1000.0) ** 3 / 12.0)) ** 0.25
    t.rel(f"{name}: the floor's lambda", fl["lam"], lam, 1e-6)
    t.equal(f"{name}: the floor's edges", sorted(fl["edge"]), [] if inp.base == "free" else ["bottom", "top"])
    for face_, e in fl["edge"].items():
        mesh_, other = (top, bottom) if face_ == "top" else (bottom, top)
        dpt, far = inner(mesh_[0]), (bar_area(*other), tf - inner(other[0]))
        zl = least[0] if face_ == "top" else least[1]
        cover_to = cv + mesh_[0]
        s_max = min(300.0, 3.0 * dpt)
        pts = env.edge[face_]

        def trial(add: tuple[int, float] | None, mesh_=mesh_, dpt=dpt, far=far, pts=pts, cover_to=cover_to, zl=zl,
                  s_max=s_max) -> tuple[Face, float, bool]:
            area = bar_area(*mesh_) + (bar_area(*add) if add else 0.0)
            spacing, dia = (mesh_[1], mesh_[0]) if add is None else (mesh_[1] / 2.0, min(mesh_[0], add[0]))
            f = face(c, tf, area, dpt, a_cr(spacing, cover_to, dia), cover_to, far, pts)
            assert f is not None
            return f, area, passes(c, f, area, zl, mesh_[1], s_max)

        f, area, ok = trial(None)
        add = None
        if not ok:
            for dia in sizes(tf):
                add = (dia, mesh_[1])
                f, area, ok = trial(add)
                if ok:
                    break
        got = None if e["extra"] is None else (e["extra"]["dia"], e["extra"]["spacing"])
        t.equal(f"{name}: floor's {face_} edge's extra bars", got, add)
        for suffix, lhs, rhs, tol in (("collapse", area, f.req, AS_TOL), ("mlim", f.ms, f.mlim, 1e-6), ("crack", f.width, c.limit, 1e-4),
                                      ("stress", f.fs, STRESS * c.fy, 1e-4)):
            expect(t, checks, want, name, f"floor_edge_{face_}_{suffix}", lhs, rhs, tol)
        widest = max(widest, f.width)
        if add is not None:
            share = bar_area(*mesh_) / area
            x = 0.0
            while math.exp(-lam * x) * (math.cos(lam * x) + math.sin(lam * x)) > share:
                x += 0.001
            reach = max(x * 1000.0 + max(dpt, 12.0 * add[0]), ld(add[0], c.fck, c.fy))
            t.near(f"{name}: floor's {face_} edge's reach", e["reach"], reach, 1.5)
    return widest


# ------------------------------------------------------------------------------------------------------ the statics by hand


def statics_by_hand(name: str, inp: CircularTankInput, res: dict, h: Hand, t: Tally, want: set[str]) -> None:
    d = res["data"]
    gc = inp.concrete_kn_m3
    area = math.pi * h.r_floor ** 2
    wall = math.pi * (h.r_out ** 2 - h.r_in ** 2) * h.H * gc
    floor = area * h.tf * gc
    if inp.roof == "dome":
        span = 2.0 * h.R
        rise = inp.dome_rise * span
        a = ((span / 2.0) ** 2 + rise * rise) / (2.0 * rise)
        roof = 2.0 * math.pi * a * rise * (inp.dome_mm / 1000.0 * gc + inp.roof_finish_kn_m2)
        roof += 2.0 * math.pi * h.R * inp.ring_width_mm / 1000.0 * inp.ring_depth_mm / 1000.0 * gc
        imposed = math.pi * h.R ** 2 * inp.roof_imposed_kn_m2
    elif inp.roof in ("tied", "resting"):
        roof = math.pi * h.r_out ** 2 * (inp.roof_mm / 1000.0 * gc + inp.roof_finish_kn_m2)
        imposed = math.pi * h.r_out ** 2 * inp.roof_imposed_kn_m2
    else:
        roof = imposed = 0.0
    wet = min(max(h.hg, 0.0), h.he) if h.hg is not None else 0.0
    earth_ = (area - math.pi * h.r_out ** 2) * (inp.soil_kn_m3 * (h.he - wet) + inp.soil_sat_kn_m3 * wet)
    volume = math.pi * h.r_in ** 2 * h.hw
    water_ = volume * inp.liquid_kn_m3
    w = d["weights"]
    for k, v in (("wall", wall), ("floor", floor), ("roof", roof), ("roof_imposed", imposed), ("water", water_), ("earth", earth_), ("area", area)):
        t.near(f"{name}: weight of the {k}", w[k], v, 1e-4 + 1e-6 * abs(v))  # the data's four places
    t.near(f"{name}: liquid held", d["volume"], volume, 1e-4 + 1e-6 * volume)
    checks = sheet_checks(res)
    if h.hg is not None:
        pu = GW * h.uplift
        expect(t, checks, want, name, "floor_uplift", gc * h.tf / pu if pu > 0 else 99.0, FLOAT, 1e-6)
        if h.uplift > 0:
            ratio = (wall + floor + roof + earth_) / (pu * area)
            t.rel(f"{name}: against flotation", d["flotation"], ratio, 1e-6)
            expect(t, checks, want, name, "flotation", ratio, FLOAT, 1e-6)
    else:
        t.equal(f"{name}: no flotation", d["flotation"], None)
    q_net = (wall + floor + roof + imposed + water_ + earth_) / area - inp.soil_kn_m3 * (inp.ground_m - (inp.floor_level_m - h.tf))
    t.rel(f"{name}: net pressure on the ground", d["q_net"], q_net, 1e-6, 1.0)
    expect(t, checks, want, name, "bearing", q_net, inp.sbc_kn_m2, 1e-6)


# ------------------------------------------------------------------------------------------------------ the take-off by hand


def ceil5(x: float) -> float:
    return math.ceil(x / 5.0 - 1e-9) * 5.0


def with_laps(length: float, lap: float) -> float:
    if length <= STOCK + 1e-9:
        return length
    return length + math.ceil((length - STOCK) / (STOCK - lap) - 1e-9) * lap


def around(radius: float, spacing: float) -> int:
    return max(math.ceil(2.0 * math.pi * radius / spacing - 1e-9), 4)


def schedule_by_hand(inp: CircularTankInput, r: dict) -> list[tuple[int, int, str, float, float]]:
    """The schedule's rows (diameter, count, the dimension compared, its value, the cutting length) in its order."""
    fck, fy = float(inp.fck), float(inp.fy)
    c, t, tf, proj, H = inp.cover_mm, inp.wall_mm, inp.floor_mm, inp.projection_mm, r["H"]
    r_in, r_out, r_mid, r_f = r["r_in"], r["r_out"], r["r_mid"], r["r_floor"]
    bands, vert, fl = r["bands"], r["vertical"], r["floor"]
    dh = {f: max(b[f]["dia"] for b in bands) for f in ("inner", "outer")}
    db = fl["bottom"]["dia"]
    domed = inp.roof == "dome"
    ring_h = inp.ring_depth_mm if domed else 0.0
    fixed = inp.base == "fixed"
    rows: list[tuple[int, int, str, float, float]] = []

    def nominal(dia: float) -> float:  # a lap of bars not in direct tension
        return max(ld(dia, fck, fy), 30.0 * dia)

    def tension_lap(dia: float) -> float:
        return max(2.0 * ld(dia, fck, fy), 30.0 * dia)

    for f in ("inner", "outer"):
        v = vert[f]
        dv = v["dia"]
        rv = r_in + c + dh["inner"] + dv / 2.0 if f == "inner" else r_out - c - dh["outer"] - dv / 2.0
        n = around(rv, v["spacing"])
        if fixed:
            up = tf + H + ring_h - 2.0 * c - 2.0 * db
            foot = t + proj - 2.0 * c if f == "inner" else ld(dv, fck, fy)
            rows.append((dv, n, "A", up, ceil5(with_laps(up + foot - 2.0 * dv, nominal(dv)))))
        else:
            up = H + ring_h - 2.0 * c
            rows.append((dv, n, "A", up, ceil5(with_laps(up, nominal(dv)))))
        e = v["extra"]
        if e:
            de = e["dia"]
            if fixed:
                a = tf - c - 2.0 * db + e["reach"]
                foot = t + proj - 2.0 * c if f == "inner" else ld(de, fck, fy)
                rows.append((de, n, "A", a, ceil5(a + foot - 2.0 * de)))
            else:
                rows.append((de, n, "A", e["reach"], ceil5(e["reach"])))
    for b in bands:
        for f in ("inner", "outer"):
            hb = b[f]
            dia = hb["dia"]
            rr = r_in + c + dia / 2.0 if f == "inner" else r_out - c - dia / 2.0
            lap = tension_lap(dia)
            pieces = max(1, math.ceil(2.0 * math.pi * rr / (STOCK - lap) - 1e-9))
            rows.append((dia, max(math.ceil((b["hi"] - b["lo"]) / hb["spacing"] - 1e-9), 1), "R", rr, ceil5(2.0 * math.pi * rr + pieces * lap)))
    for face_ in ("bottom", "top"):
        m = fl[face_]
        dia, s = m["dia"], m["spacing"]
        n = max(int(math.floor((2.0 * r_f - 2.0 * c - dia) / s + 1e-9)) + 1, 2)
        cut = [with_laps(2.0 * math.sqrt(max((r_f - c) ** 2 - ((i - (n - 1) / 2.0) * s) ** 2, 0.0)), tension_lap(dia)) for i in range(n)]
        mean = sum(cut) / n
        rows.append((dia, 2 * n, "A", mean, ceil5(mean)))
    ex = fl["extra"]
    e = ex.get("top")
    if e:
        a = e["reach"] + t - c - dh["outer"] - vert["outer"]["dia"]
        rows.append((e["dia"], around(r_in, e["spacing"]), "A", a, ceil5(a + ld(e["dia"], fck, fy) - 2.0 * e["dia"])))
    e = ex.get("bottom")
    if e:
        a = e["reach"] + t + proj - c
        rows.append((e["dia"], around(r_in, e["spacing"]), "A", a, ceil5(a)))
    if domed:
        dm, rg = r["dome"], r["ring"]
        dia, s, a, foot = dm["dia"], dm["spacing"], dm["radius"], dm["span"] / 2.0
        n = max(int(2.0 * foot / s + 1e-9), 1)
        cut = []
        for i in range(n):
            y = (i - (n - 1) / 2.0) * s
            rho = math.sqrt(a * a - y * y)
            arc = 2.0 * rho * math.asin(min(math.sqrt(max(foot * foot - y * y, 0.0)) / rho, 1.0)) + 2.0 * ld(dia, fck, fy)
            cut.append(with_laps(arc, nominal(dia)))
        mean = sum(cut) / n
        rows.append((dia, 2 * n, "A", mean, ceil5(mean)))
        lap = tension_lap(rg["dia"])
        pieces = max(1, math.ceil(2.0 * math.pi * r_mid / (STOCK - lap) - 1e-9))
        rows.append((rg["dia"], rg["count"], "R", r_mid, ceil5(2.0 * math.pi * r_mid + pieces * lap)))
        lk = rg["link"]
        a, hh = rg["b"] - 2.0 * c, rg["h"] - 2.0 * c
        rows.append((lk["dia"], around(r_mid, lk["spacing"]), "A", a, ceil5(2.0 * (a + hh) + 2.0 * max(10.0 * lk["dia"], 75.0) - 12.0 * lk["dia"])))
    return rows


def take_off(name: str, inp: CircularTankInput, res: dict, h: Hand, t: Tally) -> None:
    r, q, bbs = res["reinforcement"], res["quantities"], res["bbs"]
    want = schedule_by_hand(inp, r)
    items = bbs["items"]
    t.equal(f"{name}: rows in the schedule", len(items), len(want))
    for it, (dia, n, key, dim, length) in zip(items, want, strict=False):
        t.equal(f"{name}: row {it['mark']} bars", (it["dia"], it["count"], it["cutting_length_mm"]), (dia, n, length))
        t.near(f"{name}: row {it['mark']} {key}", it["dims"][key], round(dim), 0.5)
        t.rel(f"{name}: row {it['mark']} weight", it["weight_kg"], it["count"] * it["cutting_length_mm"] / 1000.0 * it["dia"] ** 2 / 162.2,
              5e-4, 1.0)
    total = sum(it["weight_kg"] for it in items)
    t.rel(f"{name}: the schedule's total", bbs["total_weight_kg"], total, 1e-6, 1.0)
    t.rel(f"{name}: steel in the take-off", q["steel_kg"], total, 1e-4, 1.0)
    t.equal(f"{name}: links counted", bbs["stirrup_count"], want[-1][1] if inp.roof == "dome" else 0)
    # the concrete, m3, from the outlines
    wall = math.pi * (h.r_out ** 2 - h.r_in ** 2) * h.H
    floor = math.pi * h.r_floor ** 2 * h.tf
    parts = {"wall": wall, "floor": floor}
    form = 2.0 * math.pi * (h.r_in + h.r_out) * h.H + 2.0 * math.pi * h.r_floor * h.tf
    if inp.roof == "dome":
        a, phi0, td = r["dome"]["radius"] / 1000.0, r["dome"]["angle"], inp.dome_mm / 1000.0
        b, hh = inp.ring_width_mm / 1000.0, inp.ring_depth_mm / 1000.0
        cap = 1.0 - math.cos(phi0)  # the cap's area over 2 pi a^2
        parts["dome"] = 2.0 * math.pi / 3.0 * cap * ((a + td / 2.0) ** 3 - (a - td / 2.0) ** 3)
        parts["ring"] = 2.0 * math.pi * h.R * b * hh
        form += 2.0 * math.pi * (a - td / 2.0) ** 2 * cap  # the dome's soffit
        form += 2.0 * math.pi * (h.R - b / 2.0) * hh + 2.0 * math.pi * (h.R + b / 2.0) * hh  # the ring beam's sides
        form += math.pi * ((h.R - h.t / 2.0) ** 2 - (h.R - b / 2.0) ** 2) + math.pi * ((h.R + b / 2.0) ** 2 - (h.R + h.t / 2.0) ** 2)
    for k, v in parts.items():
        t.near(f"{name}: concrete of the {k}", q[f"{k}_concrete_m3"], v, 1e-3)
    t.near(f"{name}: concrete", q["concrete_m3"], sum(parts.values()), 2e-3)
    t.near(f"{name}: formwork", q["formwork_m2"], form, 2e-3)
    # the levelling course and the pit, a frustum of a cone
    pcc_t = inp.pcc_thickness_mm / 1000.0
    bed = h.r_floor + (inp.pcc_margin_mm / 1000.0 if pcc_t > 0 else 0.0)
    pcc = math.pi * bed * bed * pcc_t
    founding = inp.ground_m - (inp.floor_level_m - h.tf)
    depth = founding + pcc_t
    rb = bed + inp.working_space_mm / 1000.0
    rt = rb + inp.side_slope * depth
    dug = math.pi * depth / 3.0 * (rb * rb + rb * rt + rt * rt) if depth > 0 else 0.0
    t.near(f"{name}: levelling course", q["pcc_m3"], pcc, 1e-3)
    t.near(f"{name}: excavation", q["excavation_m3"], dug, 1e-3)
    t.near(f"{name}: backfill", q["backfill_m3"], dug - pcc - floor - math.pi * h.r_out ** 2 * max(founding - h.tf, 0.0), 2e-3)
    t.near(f"{name}: the member's length, the diameter outside", q["length_m"], 2.0 * h.r_out, 5e-4)
    views = [v["id"] for v in res["drawing"]["views"]]
    t.equal(f"{name}: the drawing's views", views, ["plan", "section_aa", "wall_foot"] + (["ring_beam"] if inp.roof == "dome" else []))


# ------------------------------------------------------------------------------------------------------------- the cases

SMALL = dict(diameter_m=8.0, wall_mm=250, floor_mm=300, roof="none", floor_level_m=100.0, fsl_m=103.5, top_level_m=104.0, ground_m=100.5,
             plan_source="")

# name, inputs, search the bars again, the checks failing
CASES = [
    ("base", {}, True, set()),
    ("hinged on the floor", dict(base="hinged"), True, set()),
    ("free to slide", dict(base="free"), True, set()),
    ("roof tied to the wall", dict(roof="tied"), True, set()),
    ("small open tank", SMALL, True, set()),
    ("small tank hinged, roof tied", dict(SMALL, base="hinged", roof="tied"), True, set()),
    ("tall tank in six bands", dict(diameter_m=12.0, floor_level_m=100.0, fsl_m=109.5, top_level_m=110.0, ground_m=101.0, hoop_bands=6,
                                    plan_source=""), True, set()),
    ("sump buried in groundwater", dict(roof="resting", ground_m=610.3, groundwater_m=609.0, surcharge_kn_m2=10.0), True,
     {"floor_uplift", "flotation"}),
    ("groundwater under the floor, the pit sloped", dict(groundwater_m=605.0, surcharge_kn_m2=5.0, working_space_mm=600.0, side_slope=0.5),
     True, set()),
    ("tight cracks, Fe 415, M 35", dict(crack="tight", fy=415, fck=35, cover_mm=50, diameter_m=16.0, floor_level_m=100.0, fsl_m=104.0,
                                        top_level_m=104.5, ground_m=101.0, wall_mm=350, floor_mm=350, plan_source=""), True, set()),
    ("large tank, M 40", dict(diameter_m=50.0, floor_level_m=100.0, fsl_m=106.0, top_level_m=106.5, ground_m=101.0, wall_mm=450, floor_mm=450,
                              dome_mm=150, fck=40, plan_source=""), True, set()),
]

STOPS = [
    ("full supply level above the wall", dict(fsl_m=610.5), "The full supply level must lie above the floor"),
    ("wall too high", dict(top_level_m=616.0, fsl_m=615.0), "The wall must be 1 m to 10 m high"),
    ("wall too low", dict(top_level_m=606.0, fsl_m=605.9), "The wall must be 1 m to 10 m high"),
    ("wall too thick for a thin shell", dict(diameter_m=3.0, wall_mm=400), "The wall is too thick for its diameter"),
    ("ground below the floor's underside", dict(ground_m=604.0), "The tank rests on the ground"),
    ("ground above the wall", dict(ground_m=611.0), "The ground cannot be above the top of the wall"),
    ("groundwater above the ground", dict(groundwater_m=606.5), "The groundwater cannot be above the ground outside"),
    ("saturated soil lighter than dry", dict(groundwater_m=605.5, soil_sat_kn_m3=17.0), "The saturated unit weight of the soil cannot be less"),
    ("ring beam narrower than the wall", dict(ring_width_mm=300), "The ring beam must be at least as wide as the wall"),
]

_ORIG = {"solve": shells.solve, "thrust": shells.dome_thrust, "earth": ct.earth_pressure, "weights": ct.weights, "envelope": ct.envelope,
         "layout": ct.ring_layout, "rings": det.rings_in, "ld": is456.development_length, "dome": ct.design_dome}


def _moments_low(cyl, pressures, xs):
    f = _ORIG["solve"](cyl, pressures, xs)
    return dataclasses.replace(f, moment=tuple(0.97 * m for m in f.moment))


def _thrust_low(dome, g, q):
    h_, v = _ORIG["thrust"](dome, g, q)
    return 0.9 * h_, v


def _earth_heavy(inp, g):
    p, k0 = _ORIG["earth"](inp, g)
    return tuple((y, 1.2 * v) for y, v in p), k0


def _roof_52(ctx, inp, g):
    """The curved roof's least imposed load as 0.75 - 52 (h/l)^2, not less than 0.4: the figure the engine first took."""
    d = _ORIG["dome"](ctx, inp, g)
    return dataclasses.replace(d, q_min=max(0.75 - 52.0 * (d.dome.rise / d.dome.span) ** 2, 0.4))


def _layout_closest(b, h, inset, dia, n):
    pts, close, _ = _ORIG["layout"](b, h, inset, dia, n)
    return pts, close, close


FAULTS = [
    ("the partial factor 1.4", "app.modules.structural.domain.tank_sections.GAMMA_F", 1.4, "base"),
    ("Poisson's ratio 0.15", "app.modules.structural.domain.tank_sections.NU", 0.15, "base"),
    ("the moments 3 per cent low", "app.engineering.shells.solve", _moments_low, "base"),
    ("the least steel of a small tank", "app.engineering.is3370.least_ratio", lambda fy, small: 0.0024, "base"),
    ("the short-term modular ratio", "app.engineering.is3370.long_term_ratio", lambda fck: 2e5 / (5000.0 * math.sqrt(fck)), "base"),
    ("a_cr to the bar's surface", "app.engineering.is3370.a_cr", lambda s, c, d: math.hypot(s / 2.0, c) - d / 2.0, "base"),
    ("k for a thin slab", "app.modules.structural.domain.tank_sections.shear_factor_k", lambda t: 1.3, "base"),
    ("spacing up to 450 mm", "app.modules.structural.domain.tank_sections.LONGEST_SPACING", 450.0, "base"),
    ("the floor's bottom zone half its thickness", "app.engineering.is3370.surface_zones",
     lambda h, on_ground=False: (min(h / 2.0, 250.0), min(h / 2.0, 250.0)), "base"),
    ("the water 5 per cent heavier", "app.modules.structural.domain.circular_tank.water_pressure",
     lambda gamma, hw: ((0.0, 1.05 * gamma * hw), (hw, 0.0)), "base"),
    ("the floor's thrust left out", "app.modules.structural.domain.circular_tank.envelope",
     lambda *a: dataclasses.replace(_ORIG["envelope"](*a), floor_tension=0.0), "base"),
    ("the points cut to the Pareto front alone", "app.modules.structural.domain.tank_sections.governing", ts.pareto, "base"),
    ("the dome against half the classical pressure", "app.modules.structural.domain.circular_tank.DOME_BUCKLING", 0.5, "base"),
    ("the dome's thrust a tenth low", "app.engineering.shells.dome_thrust", _thrust_low, "base"),
    ("the curved roof's least load with 52 for 0.52", "app.modules.structural.domain.circular_tank.design_dome", _roof_52, "base"),
    ("the ring beam's cracks at its closest bars", "app.modules.structural.domain.circular_tank.ring_layout", _layout_closest, "base"),
    ("the earth a fifth heavier", "app.modules.structural.domain.circular_tank.earth_pressure", _earth_heavy, "sump buried in groundwater"),
    ("the groundwater at 10 kN/m3", "app.modules.structural.domain.tank_sections.GAMMA_GW", 10.0, "sump buried in groundwater"),
    ("flotation's margin 1.0", "app.modules.structural.domain.tank_sections.FLOTATION", 1.0, "sump buried in groundwater"),
    ("the earth on the projection left out", "app.modules.structural.domain.circular_tank.weights",
     lambda inp, g, dome: dataclasses.replace(_ORIG["weights"](inp, g, dome), earth=0.0), "sump buried in groundwater"),
    ("a ring too many in each band", "app.modules.structural.domain.circular_tank_detailing.rings_in",
     lambda lo, hi, spacing: _ORIG["rings"](lo, hi, spacing) + 1, "base"),
    ("laps of 30 phi", "app.modules.structural.domain.circular_tank_detailing.lap", lambda dia, fck, fy: 30.0 * dia, "base"),
    ("L_d halved", "app.engineering.is456.development_length",
     lambda dia, fck, fy, compression=False: 0.5 * _ORIG["ld"](dia, fck, fy, compression), "base"),
]


def compare(name: str, s: dict, res: dict, again: bool = False) -> tuple[int, list[str]]:
    inp = CircularTankInput(**s)
    t = Tally()
    if res["status"] == "stopped":
        return 0, [f"{name}: stopped: {res['stop_message']}"]
    fck, fy = float(inp.fck), float(inp.fy)
    c = Ctx(fck, fy, 2.0 * ES / (5000.0 * math.sqrt(fck)), WIDTHS[inp.crack], inp.cover_mm)
    t.rel(f"{name}: modular ratio", res["data"]["m"], c.m, 1e-6)
    want: set[str] = set()
    checks = sheet_checks(res)
    expect(t, checks, want, name, "grade", fck, 30.0, 1e-9)
    expect(t, checks, want, name, "cover", inp.cover_mm, 45.0, 1e-9)
    h, env, cases = analysis(name, inp)
    analysis_by_hand(name, inp, res, h, env, cases, t)
    widest = wall_by_hand(name, inp, res, h, env, c, t, again, want)
    if inp.roof == "dome":
        w, _ = dome_by_hand(name, inp, res, h, c, t, want)
        widest = max(widest, w)
    else:
        t.equal(f"{name}: no dome", (res["data"]["dome"], res["data"]["ring"]), (None, None))
    widest = max(widest, floor_by_hand(name, inp, res, h, env, c, t, want))
    t.rel(f"{name}: the widest crack", res["data"]["widest"], widest, 1e-4, 1e-6)
    statics_by_hand(name, inp, res, h, t, want)
    take_off(name, inp, res, h, t)
    t.equal(f"{name}: the checks on the sheet", sorted(checks), sorted(want))
    for k, ch in checks.items():
        ok = {">=": ch["lhs"] >= ch["rhs"] - 1e-9 * max(1.0, abs(ch["rhs"])), "<=": ch["lhs"] <= ch["rhs"] + 1e-9 * max(1.0, abs(ch["rhs"]))}
        t.equal(f"{name}: verdict of {k}", ch["ok"], ok.get(ch["op"], ch["ok"]))
    return t.n, t.bad


def main() -> int:
    bad: list[str] = []
    total = 0
    base = CircularTankInput().model_dump()
    for name, ov, again, must_fail in CASES:
        s = dict(base, **ov)
        res = design_circular_tank(CircularTankInput(**s))
        n, b = compare(name, s, res, again)
        total += n
        bad += b
        failed = {k for k, ch in sheet_checks(res).items() if not ch["ok"]}
        if failed != must_fail:
            bad.append(f"{name}: engine fails {sorted(failed)}, expected {sorted(must_fail)}")
        if res["status"] != ("ok" if not must_fail else "not_ok"):
            bad.append(f"{name}: status {res['status']}")
    for name, ov, want in STOPS:
        try:
            CircularTankInput(**dict(base, **ov))
            bad.append(f"stop '{name}': accepted")
        except ValidationError as e:
            if want not in str(e):
                bad.append(f"stop '{name}': {e}")
    caught = 0
    for label, target, replacement, case in FAULTS:
        s = dict(base, **next(c[1] for c in CASES if c[0] == case))
        with mock.patch(target, replacement):
            res = design_circular_tank(CircularTankInput(**s))
        _, b = compare(case, s, res)
        if b:
            caught += 1
        else:
            bad.append(f"faulty engine not caught: {label}")
    # the patches are undone
    assert ts.GAMMA_F == GAMMA_F and ts.NU == NU and shells.solve is _ORIG["solve"] and ct.weights is _ORIG["weights"]
    assert det.rings_in is _ORIG["rings"] and ct.envelope is _ORIG["envelope"]
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {total} values of {len(CASES)} tanks agree with the independent hand check (the shell's equation step by step, the "
          f"sections, the dome and its ring beam, the floor, the statics and the take-off); {len(STOPS)} inputs refused; {caught} faulty "
          "engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
