#!/usr/bin/env python3
"""Independent hand check of the rectangular water tank (STR-024, interpretations 296 to 305).

From the theory of plates and beams and the clauses of IS 456:2000 and IS 3370 (Parts 1, 2 and 4) as commonly published, by a
different route where one exists:

  * the walls by finite differences (engine: conforming plate elements on a graded mesh, the walls joined at their corners): a
    quarter of a tank of one compartment, half a side wall and half an end wall unfolded at the corner into one strip, the corner a
    line held from moving with the slope and the moment continuous across it, the walls' middles lines of symmetry; the biharmonic
    equation by its thirteen-point molecule on a square grid, the fixed or hinged base and the held top by mirrored nodes, solved by
    Gaussian elimination on the band; grids of 125 mm and 62.5 mm extrapolated by Richardson's rule;
      - the moments at the nodes; the thrust on the base and the pull on the roof by Kirchhoff's edge shear at the half step,
        extrapolated to the edge; the corner's line forces, the walls' direct tension, by Kirchhoff's edge shear from polynomials
        fitted on each wall's own nodes (the third derivatives jump at the corner);
      - a square tank, whose corners do not turn; the same hinged on the floor; a long tank, whose corners turn;
      - each group's greatest moments both ways, its tension, the greatest outward thrust at the base and pull on the roof, and the
        moments up the walls' middles and at the corner: the extremes within 1.5 per cent of the greatest moment and 2 per cent of
        their own, the elements' nodal moments near the base within 3 per cent of the greatest (their averaging);
  * the middle of a long wall as a beam: free at the top, the cantilever's M = -gamma h^3/6 and V = gamma h^2/2, and up it
    -gamma (h - y)^3/6; held at the top, the prop's force by the unit load method integrated by Simpson's rule, and up it
    R (H - y) - gamma <h - y>^3/6; M_x = nu M_y in its middle; the earth's pressure at rest on an open tank by Simpson's rule in
    pieces split at the groundwater (engine: the plates under a polyline of pressure);
  * the sections (engine: ``engineering/is3370.py``): the steel at collapse by bisection on Annex G-1.1(b)'s moment about the bars,
    the tension added at 0.87 f_y, or with both faces in tension by statics about the far bars (engine: the closed-form root); the
    cracked section by moments about the tension's line of action, a cubic in the neutral axis's depth solved by regula falsi
    (engine: bisection on the ratio of the moment to the force), or the bars alone where the section is cracked through; Annex F's
    width with IS 3370's stiffening; a_cr by Pythagoras; Table 19 written out here, k of Cl. 40.2.1.1 as 1.3 - 0.002 (D - 150)
    between 1.0 and 1.3;
  * the bars searched again: of each size the widest spacing in 10 mm steps, scanning down from the widest allowed, that passes every
    point by hand, and of those the least steel (engine: bisection); then all of it again with the far face's bars as provided;
  * the floor: its meshes searched again, the direct tension's crack by the bars alone, lambda, the extra bars, and their reach by
    stepping along the floor in 1 mm (engine: bisection);
  * the weights from the outlines, the walls as the outer outline less the compartments (engine: centreline lengths); the uplift,
    flotation and the net pressure on the ground;
  * the take-off: the concrete from the outlines, the formwork from the compartments' and the outline's perimeters, the steel as the
    schedule's rows at d^2/162.2 kg/m, the rows' counts and lengths again;
  * every check on the sheet against its value by hand, the set of checks as expected; faults planted in the engine, each caught.
"""

import dataclasses
import math
import pathlib
import sys
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from pydantic import ValidationError  # noqa: E402

from app.modules.structural.domain import rectangular_tank as rt  # noqa: E402
from app.modules.structural.domain import rectangular_tank_detailing as det  # noqa: E402
from app.modules.structural.domain import tank_sections as ts  # noqa: E402
from app.modules.structural.domain.rectangular_tank import RectangularTankInput, design_rectangular_tank  # noqa: E402

GW = 9.81  # kN/m3, water and the groundwater
NU = 0.2  # Poisson's ratio of concrete
ES = 2e5  # N/mm2
GAMMA_F = 1.5
STRESS = 0.8  # the bars' stress in service, times f_y
FLOAT = 1.2  # against flotation and the floor's uplift
M_S_PLACES = 3e-6  # kN m: M_s by hand from the points as the data gives them, to six places, times 1.5, and the sheet's own six
DIAS = (10, 12, 16, 20, 25)
STOCK = 12000.0
WIDTHS = {"normal": 0.2, "tight": 0.1}
AS_TOL = 1e-3  # the engine's closed form of Annex G-1.1(b) takes 4.6 for 4 / 0.87

# Table 19, tau_c in N/mm2, as commonly published; M 40 and above alike
_PT = (0.15, 0.25, 0.50, 0.75, 1.00, 1.25, 1.50, 1.75, 2.00, 2.25, 2.50, 2.75, 3.00)
_TABLE19 = {
    30: (0.29, 0.37, 0.50, 0.59, 0.66, 0.71, 0.76, 0.80, 0.84, 0.88, 0.91, 0.94, 0.96),
    35: (0.29, 0.37, 0.50, 0.59, 0.67, 0.73, 0.78, 0.82, 0.86, 0.90, 0.93, 0.96, 0.99),
    40: (0.30, 0.38, 0.51, 0.60, 0.68, 0.74, 0.79, 0.84, 0.88, 0.92, 0.95, 0.98, 1.01),
}
_BOND = {30: 1.5, 35: 1.7, 40: 1.9}  # Cl. 26.2.1.1, plain bars in tension; deformed bars 60 per cent more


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


def simpson(f, a: float, b: float, n: int = 400) -> float:
    if b <= a:
        return 0.0
    h = (b - a) / n
    return h / 3.0 * (f(a) + f(b) + sum((4 if k % 2 else 2) * f(a + k * h) for k in range(1, n)))


# ------------------------------------------------------------------------------------------- the walls by finite differences

STENCIL = (((0, 0), 20.0), ((1, 0), -8.0), ((-1, 0), -8.0), ((0, 1), -8.0), ((0, -1), -8.0), ((1, 1), 2.0), ((1, -1), 2.0),
           ((-1, 1), 2.0), ((-1, -1), 2.0), ((2, 0), 1.0), ((-2, 0), 1.0), ((0, 2), 1.0), ((0, -2), 1.0))


def solve_band(n: int, bw: int, a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination on a band: row k holds the columns k - bw to k + bw."""
    for k in range(n):
        rk = a[k]
        piv, tail = rk[bw], rk[bw:]
        for i in range(k + 1, min(n, k + bw + 1)):
            ri = a[i]
            off = k - i + bw
            f = ri[off]
            if f == 0.0:
                continue
            f /= piv
            ri[off:off + bw + 1] = [x - f * y for x, y in zip(ri[off:off + bw + 1], tail, strict=True)]
            b[i] -= f * b[k]
    x = [0.0] * n
    for k in range(n - 1, -1, -1):
        rk = a[k]
        x[k] = (b[k] - sum(rk[bw + c] * x[k + c] for c in range(1, min(bw, n - 1 - k) + 1))) / rk[bw]
    return x


def _fit(xs: list[float], ys: list[float], deg: int) -> list[float]:
    """c_1 .. c_deg of the polynomial through the origin and the points (x, y)."""
    n = len(xs)
    a = [[x ** (p + 1) for p in range(deg)] for x in xs]
    r = list(ys)
    for k in range(n):
        piv = max(range(k, n), key=lambda q, k=k: abs(a[q][k]))
        a[k], a[piv], r[k], r[piv] = a[piv], a[k], r[piv], r[k]
        for i in range(k + 1, n):
            f = a[i][k] / a[k][k]
            for j in range(k, deg):
                a[i][j] -= f * a[k][j]
            r[i] -= f * r[k]
    c = [0.0] * deg
    for k in range(deg - 1, -1, -1):
        c[k] = (r[k] - sum(a[k][j] * c[j] for j in range(k + 1, deg))) / a[k][k]
    return c


class Strip:
    """Half a side wall and half an end wall unfolded at the corner: x from the side wall's middle (0) through the corner (a1) to the
    end wall's middle (a1 + a2), y up from the floor; w = 0 along the base, the held top and the corner; D = 1, so that the moments
    come out in kN m/m."""

    def __init__(self, a1: float, a2: float, height: float, h: float, p, base: str) -> None:
        self.h, self.base = h, base
        nx, ny, i_f = round((a1 + a2) / h), round(height / h), round(a1 / h)
        assert abs(nx * h - a1 - a2) < 1e-9 and abs(i_f * h - a1) < 1e-9 and abs(ny * h - height) < 1e-9
        self.nx, self.ny, self.i_f = nx, ny, i_f
        lines = [i for i in range(nx + 1) if i != i_f]
        col = {i: q for q, i in enumerate(lines)}
        m = ny - 1
        n, bw = len(lines) * m, 2 * m
        a = [[0.0] * (2 * bw + 1) for _ in range(n)]
        rhs = [0.0] * n
        for i in lines:
            for j in range(1, ny):
                k = col[i] * m + j - 1
                rhs[k] = p(j * h) * h ** 4
                for (di, dj), c in STENCIL:
                    t = self._node(i + di, j + dj)
                    if t is not None:
                        ii, jj, s = t
                        a[k][col[ii] * m + jj - 1 - k + bw] += s * c
        sol = solve_band(n, bw, a, rhs)
        self.w = [[0.0] * (ny + 1) for _ in range(nx + 1)]
        for i in lines:
            for j in range(1, ny):
                self.w[i][j] = sol[col[i] * m + j - 1]

    def _node(self, i: int, j: int) -> tuple[int, int, float] | None:
        """A node mirrored onto the unknowns, with the mirror's sign; None where w = 0."""
        nx, ny, s = self.nx, self.ny, 1.0
        if i < 0:
            i = -i
        if i > nx:
            i = 2 * nx - i
        if j < 0:
            j, s = -j, (-1.0 if self.base == "hinged" else 1.0)
        if j > ny:
            j, s = 2 * ny - j, -s
        if j in (0, ny) or i == self.i_f:
            return None
        return i, j, s

    def W(self, i: int, j: int) -> float:
        t = self._node(i, j)
        return 0.0 if t is None else t[2] * self.w[t[0]][t[1]]

    def wxx(self, i: int, j: int) -> float:
        return (self.W(i + 1, j) - 2.0 * self.W(i, j) + self.W(i - 1, j)) / self.h ** 2

    def wyy(self, i: int, j: int) -> float:
        return (self.W(i, j + 1) - 2.0 * self.W(i, j) + self.W(i, j - 1)) / self.h ** 2

    def my(self, i: int, j: int) -> float:
        return -(self.wyy(i, j) + NU * self.wxx(i, j))

    def mx(self, i: int, j: int) -> float:
        return -(self.wxx(i, j) + NU * self.wyy(i, j))

    def _sy(self, i: int, j: int) -> float:
        return self.wyy(i, j) + (2.0 - NU) * self.wxx(i, j)

    def base_half(self, i: int) -> float:
        """The force the wall puts on the floor, outward positive, at the half step above it."""
        return -(self._sy(i, 1) - self._sy(i, 0)) / self.h

    def top_half(self, i: int) -> float:
        """The pull of the wall on the roof, at the half step below it."""
        return (self._sy(i, self.ny) - self._sy(i, self.ny - 1)) / self.h

    def line(self, j: int, side: int) -> float:
        """The force on the corner from the side wall (side -1) or the end wall (+1): Kirchhoff's edge shear from that wall's nodes."""
        h, f = self.h, self.i_f
        xs = [side * k * h for k in range(1, 5)]
        c = _fit(xs, [self.W(f + side * k, j) for k in range(1, 5)], 4)
        d = _fit(xs[:3], [self.wyy(f + side * k, j) for k in range(1, 4)], 3)
        v = 6.0 * c[2] + (2.0 - NU) * d[0]
        return v if side < 0 else -v


def fd(a1: float, a2: float, height: float, hw: float, base: str) -> dict:
    p = lambda y: GW * (hw - y) if y < hw else 0.0  # noqa: E731
    sc, sf = Strip(a1, a2, height, 0.125, p, base), Strip(a1, a2, height, 0.0625, p, base)

    def e2(c: float, f: float) -> float:
        return (4.0 * f - c) / 3.0

    def e1(c: float, f: float) -> float:
        return 2.0 * f - c

    out: dict = {}
    for gr, rng, mid in (("side", range(0, sc.i_f + 1), 0), ("end", range(sc.i_f, sc.nx + 1), sc.nx)):
        my = [e2(sc.my(i, j), sf.my(2 * i, 2 * j)) for i in rng for j in range(sc.ny + 1)]
        mx = [e2(sc.mx(i, j), sf.mx(2 * i, 2 * j)) for i in rng for j in range(sc.ny + 1)]
        out[gr] = {"my_min": min(my), "my_max": max(my), "mx_min": min(mx), "mx_max": max(mx),
                   "thrust": max(e1(sc.base_half(i), sf.base_half(2 * i)) for i in rng),
                   "pull": max(e1(sc.top_half(i), sf.top_half(2 * i)) for i in rng),
                   "profile": [e2(sc.my(mid, j), sf.my(2 * mid, 2 * j)) for j in range(sc.ny + 1)],
                   "mid_mx": [e2(sc.mx(mid, j), sf.mx(2 * mid, 2 * j)) for j in range(sc.ny + 1)]}
    side_line = [e2(sc.line(j, -1), sf.line(2 * j, -1)) for j in range(sc.ny + 1)]
    end_line = [e2(sc.line(j, +1), sf.line(2 * j, +1)) for j in range(sc.ny + 1)]
    out["side"]["n"], out["end"]["n"] = max(end_line), max(side_line)  # each wall pulled by the other's force on the corner
    out["corner_mx"] = [e2(sc.mx(sc.i_f, j), sf.mx(sf.i_f, 2 * j)) for j in range(sc.ny + 1)]
    return out


class Tally:
    def __init__(self) -> None:
        self.n = 0
        self.bad: list[str] = []

    def rel(self, label: str, got: float | None, want: float, tol: float, floor: float = 1e-9, least: float = 1e-6) -> None:
        """Within tol of the value by hand, and 1e-6 for the sheet's six places (``least``)."""
        self.n += 1
        if got is None or not math.isfinite(got) or abs(got - want) > max(tol * max(abs(want), floor), least):
            self.bad.append(f"{label}: engine {got}, hand {want:.6g}")

    def near(self, label: str, got: float | None, want: float, tol: float) -> None:
        self.n += 1
        if got is None or not math.isfinite(got) or abs(got - want) > tol:
            self.bad.append(f"{label}: engine {got}, hand {want:.6g} (within {tol:.3g})")

    def equal(self, label: str, got, want) -> None:
        self.n += 1
        if got != want:
            self.bad.append(f"{label}: engine {got}, hand {want}")


def analysis_fd(name: str, res: dict, a1: float, a2: float, base: str, t: Tally) -> None:
    d = res["data"]
    o = fd(a1, a2, d["geometry"]["H"], d["geometry"]["hw"], base)
    ref = max(abs(o[gr][k]) for gr in ("side", "end") for k in ("my_min", "my_max", "mx_min", "mx_max"))
    rows = {row[1]: row for row in d["table"] if row[0] == d["cases"][0]}
    for gr, title in (("side", "Side walls"), ("end", "End walls")):
        row, f = rows[title], o[gr]
        for k, col in (("my_min", 2), ("my_max", 3), ("mx_min", 4), ("mx_max", 5)):
            t.near(f"{name}: {gr} walls' {k}", row[col], f[k], 0.015 * ref + 0.02 * abs(f[k]))
        t.rel(f"{name}: {gr} walls' direct tension", row[6], f["n"], 0.02)
        t.rel(f"{name}: {gr} walls' outward thrust on the floor", d["shears"][f"base_{gr}_inner"]["v"], f["thrust"], 0.015)
        for m, y in d["profiles"][gr]["my"]:
            t.near(f"{name}: {gr} walls' M_y at their middle, {y:.2f} m up", m, f["profile"][round(y / 0.125)], 0.03 * ref + 0.02 * abs(m))
    if d["top"] == "hinged":
        t.rel(f"{name}: the pull on the roof", d["tie"], max(o["side"]["pull"], o["end"]["pull"]), 0.02)
    along = d["along"]
    j = round(along["y"] / 0.125)
    t.near(f"{name}: the corner's M_x, {along['y']:.2f} m up", along["mx"][0][1], o["corner_mx"][j], 0.03 * ref)
    x_mid = d["profiles"]["side"]["x"]
    mid = min(along["mx"], key=lambda q: abs(q[0] - x_mid))
    t.near(f"{name}: the side wall's M_x at its middle", mid[1], o["side"]["mid_mx"][j], 0.03 * ref)


def analysis_beam(name: str, res: dict, t: Tally) -> None:
    """The middle of a long side wall as a beam, fixed at the floor."""
    d = res["data"]
    g = d["geometry"]
    height, hw = g["H"], g["hw"]

    def load(y: float) -> float:  # the water's moment at y, from above
        return GW * max(hw - y, 0.0) ** 3 / 6.0

    r = 3.0 * simpson(lambda y: load(y) * (height - y), 0.0, hw) / height ** 3 if d["top"] == "hinged" else 0.0
    prof = d["profiles"]["side"]["my"]
    ref = abs(r * height - load(0.0))
    t.rel(f"{name}: the long wall's moment at the floor", prof[0][0], r * height - load(0.0), 0.003)
    for m, y in prof[1:]:
        t.near(f"{name}: the long wall's moment {y:.2f} m up", m, r * (height - y) - load(y), 0.03 * ref)
    t.rel(f"{name}: the long wall's thrust on the floor", d["shears"]["base_side_inner"]["v"], GW * hw * hw / 2.0 - r, 0.015)
    along = d["along"]
    mid = min(along["mx"], key=lambda q: abs(q[0] - d["profiles"]["side"]["x"]))
    my_at = next(m for m, y in prof if abs(y - along["y"]) < 1e-9)
    t.near(f"{name}: M_x / M_y in the long wall's middle", mid[1] / my_at, NU, 0.003)


def earth_beam(name: str, inp: RectangularTankInput, res: dict, t: Tally) -> None:
    """The earth at rest on the middle of a long side wall of an open tank, as a cantilever."""
    d = res["data"]
    k0 = 1.0 - math.sin(math.radians(inp.phi_deg))
    he = max(inp.ground_m - inp.floor_level_m, 0.0)
    hg = 0.0 if inp.groundwater_m is None else min(max(inp.groundwater_m - inp.floor_level_m, 0.0), he)

    def p(y: float) -> float:
        if y >= he:
            return 0.0
        wet = max(hg - y, 0.0)
        return k0 * (inp.soil_kn_m3 * (he - max(y, hg)) + (inp.soil_sat_kn_m3 - GW) * wet + inp.surcharge_kn_m2) + GW * wet

    m = simpson(lambda y: p(y) * y, 0.0, hg) + simpson(lambda y: p(y) * y, hg, he)
    v = simpson(p, 0.0, hg) + simpson(p, hg, he)
    t.rel(f"{name}: K_0", d["k0"], k0, 1e-9)
    row = next(row for row in d["table"] if row[1] == "Side walls" and row[0].startswith("Empty"))
    t.rel(f"{name}: the earth's moment at the long wall's foot", row[3], m, 0.003)
    t.rel(f"{name}: the earth's thrust at the long wall's foot", row[7], v, 0.015)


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
    for _ in range(200):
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
    """A face's bars by hand against its points; None as soon as one fails, when ``early`` (the least steel, the spacing check) is
    given."""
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


def passes(c: Ctx, f: Face, area: float, least: float, spacing: float, s_max: float) -> bool:
    return (area >= least - 1e-6 and spacing <= s_max + 1e-9 and f.req <= area + 1e-6 and f.ms <= f.mlim + 1e-9
            and f.width <= c.limit + 1e-9 and f.fs <= STRESS * c.fy + 1e-9 and (f.tau is None or f.tau <= f.cap + 1e-9))


def search(c: Ctx, t: float, points: list, least: float, depth_of, cover_of, far: tuple[float, float],
           vu: float | None) -> tuple[int, float]:
    """Of each size the widest spacing that passes, scanning down from the widest allowed; of those the least steel."""
    best: tuple[int, float, float] | None = None
    sizes = [dd for dd in DIAS if dd <= t / 8.0] or [DIAS[0]]
    for dia in sizes:
        d, cv = depth_of(dia), cover_of(dia)
        s_max = min(300.0, 3.0 * d)
        for q in range(int((s_max - 100.0) / 10.0 + 1e-9), -1, -1):
            s = 100.0 + 10.0 * q
            area = bar_area(dia, s)
            if area < least - 1e-6:
                continue
            f = face(c, t, area, d, a_cr(s, cv, dia), cv, far, points, vu, early=(least, s_max))
            if f is not None and passes(c, f, area, least, s, s_max):
                if best is None or area < best[2] * (1.0 - 1e-6):
                    best = (dia, s, area)
                break
    return (best[0], best[1]) if best is not None else (sizes[-1], 100.0)


def sheet_checks(res: dict) -> dict[str, dict]:
    return {i["id"]: i for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check"}


def walls_by_hand(name: str, inp: RectangularTankInput, res: dict, c: Ctx, t: Tally, again: bool, want: set[str]) -> float:
    """Each group's faces by hand against the sheet; the bars searched again where ``again``. Returns the widest crack."""
    d = res["data"]
    g = d["geometry"]
    small = max(g["x_out"], g["y_out"], g["H"]) <= 15.0 + 1e-9
    ratio = (0.0040 if small else 0.0064) if inp.fy <= 250 else (0.0024 if small else 0.0035)
    checks = sheet_checks(res)
    widest = 0.0
    for gr, wd in d["walls"].items():
        tw = inp.dividing_mm if gr == "dividing" else inp.wall_mm
        least = ratio * min(tw / 2.0, 250.0) * 1000.0
        t.rel(f"{name}: {gr} least steel", wd["least"], least, 1e-9)
        faces = ("each",) if gr == "dividing" else ("inner", "outer")
        other = {"inner": "outer", "outer": "inner", "each": "each"}
        cv = inp.cover_mm
        for direction in ("vertical", "horizontal"):
            for f in faces:
                fd_ = wd[f"{direction}_{f}"]
                o = wd[f"{direction}_{other[f]}"]
                dv = wd[f"vertical_{f}"]["dia"]
                dv_far = wd[f"vertical_{other[f]}"]["dia"]
                depth_of, cover_of = _layer(direction, tw, cv, dv)
                if direction == "vertical":
                    far0, where = (least, cv + DIAS[0] / 2.0), "base"
                else:
                    far0, where = (least, cv + dv_far + DIAS[0] / 2.0), "joints"
                sh = d["shears"].get(f"{where}_{gr}_{f}")
                vu = GAMMA_F * sh["v"] if sh is not None else None
                pts = fd_["points"]
                label = f"{name}: {gr} {direction} {f}"
                if again:
                    t.equal(f"{label} bars", (fd_["dia"], fd_["spacing"]), search(c, tw, pts, least, depth_of, cover_of, far0, vu))
                dia, s = fd_["dia"], fd_["spacing"]
                dd, cov = depth_of(dia), cover_of(dia)
                area = bar_area(dia, s)
                t.rel(f"{label} depth", fd_["depth"], dd, 1e-9)
                t.rel(f"{label} area", fd_["area"], area, 1e-6)
                far = (bar_area(o["dia"], o["spacing"]), tw - depth_of_any(tw, cv, direction, o["dia"], wd[f"vertical_{other[f]}"]["dia"]))
                h = face(c, tw, area, dd, a_cr(s, cov, dia), cov, far, pts, vu)
                assert h is not None
                key = f"{gr}_{direction[0]}_{f}"
                s_max = min(300.0, 3.0 * dd)
                for suffix, lhs, rhs, tol in (("collapse", area, h.req, AS_TOL), ("mlim", h.ms, h.mlim, 1e-6), ("crack", h.width, c.limit, 1e-4),
                                              ("stress", h.fs, STRESS * c.fy, 1e-4), ("least", area, least, 1e-6),
                                              ("spacing", s, s_max, 1e-9)):
                    ch = checks.get(f"{key}_{suffix}")
                    want.add(f"{key}_{suffix}")
                    if ch is None:
                        t.bad.append(f"{label}: no check {suffix}")
                        continue
                    t.rel(f"{label} {suffix}: value", ch["lhs"], lhs, tol, 1e-6, M_S_PLACES if suffix == "mlim" else 1e-6)
                    t.rel(f"{label} {suffix}: limit", ch["rhs"], rhs, tol, 1e-6)
                if h.tau is not None:
                    want.add(f"{key}_shear")
                    ch = checks.get(f"{key}_shear")
                    if ch is None:
                        t.bad.append(f"{label}: no check of the shear")
                    else:
                        t.rel(f"{label} shear: value", ch["lhs"], h.tau, 1e-6)
                        t.rel(f"{label} shear: strength", ch["rhs"], h.cap, 1e-6)
                widest = max(widest, h.width)
    return widest


def _layer(direction: str, tw: float, cv: float, dv: float):
    """A face's bars' depth from the far face and their cover, by their size: the vertical bars outermost, the horizontal inside them."""
    if direction == "vertical":
        return (lambda dia: tw - cv - dia / 2.0), (lambda dia: cv)
    return (lambda dia: tw - cv - dv - dia / 2.0), (lambda dia: cv + dv)


def depth_of_any(tw: float, cv: float, direction: str, dia: float, dv: float) -> float:
    """A face's bars' depth from the far face: the vertical bars outermost, the horizontal inside them."""
    return tw - cv - dia / 2.0 if direction == "vertical" else tw - cv - dv - dia / 2.0


def floor_by_hand(name: str, inp: RectangularTankInput, res: dict, c: Ctx, t: Tally, want: set[str]) -> float:
    d = res["data"]
    fl = d["floor"]
    g = d["geometry"]
    small = max(g["x_out"], g["y_out"], g["H"]) <= 15.0 + 1e-9
    ratio = 0.0024 if small else 0.0035
    tf, cv = inp.floor_mm, inp.cover_mm
    zones = (min(tf / 2.0, 250.0), min(100.0, tf / 2.0))
    least = (ratio * zones[0] * 1000.0, ratio * zones[1] * 1000.0)
    t.rel(f"{name}: floor's top zone", fl["zones"][0], zones[0], 1e-9)
    t.rel(f"{name}: floor's bottom zone", fl["zones"][1], zones[1], 1e-9)
    checks = sheet_checks(res)

    def inner(dia: float) -> float:
        return tf - cv - 1.5 * dia

    meshes = {}
    for k, face_ in enumerate(("top", "bottom")):
        best = None
        for dia in [dd for dd in DIAS if dd <= tf / 8.0] or [DIAS[0]]:
            s = math.floor(min(1000.0 * math.pi * dia * dia / 4.0 / least[k], min(300.0, 3.0 * inner(dia))) / 10.0 + 1e-9) * 10.0
            if s >= 100.0 and (best is None or bar_area(dia, s) < bar_area(*best) * (1.0 - 1e-6)):
                best = (dia, s)
        best = best or (DIAS[-1], 100.0)
        meshes[face_] = best
        t.equal(f"{name}: floor's {face_} mesh", (fl[face_]["dia"], fl[face_]["spacing"]), best)
        for suffix, lhs, rhs in (("least", bar_area(*best), least[k]), ("spacing", best[1], min(300.0, 3.0 * inner(best[0])))):
            want.add(f"floor_{face_}_{suffix}")
            ch = checks.get(f"floor_{face_}_{suffix}")
            if ch is None:
                t.bad.append(f"{name}: no check floor_{face_}_{suffix}")
            else:
                t.rel(f"{name}: floor_{face_}_{suffix} value", ch["lhs"], lhs, 1e-6)
                t.rel(f"{name}: floor_{face_}_{suffix} limit", ch["rhs"], rhs, 1e-6)
    top, bottom = meshes["top"], meshes["bottom"]
    at, ab = bar_area(*top), bar_area(*bottom)
    sh = d["shears"]
    tension = max([sh[k]["v"] for k in ("base_side_inner", "base_end_inner", "base_dividing_each") if k in sh] + [0.0])
    t.rel(f"{name}: the walls' thrust across the floor", fl["tension"], tension, 1e-5)
    widest = 0.0
    if tension > 0:
        w, _ = width(c, tf, ab, inner(bottom[0]), at, tf - inner(top[0]), 0.0, tension * 1e3, a_cr(bottom[1], cv + bottom[0], bottom[0]),
                     cv + bottom[0])
        widest = w
        want.update({"floor_tension", "floor_tension_crack"})
        ch = checks.get("floor_tension")
        if ch is not None:
            t.rel(f"{name}: floor_tension value", ch["lhs"], 0.87 * c.fy * (at + ab) / 1e3, 1e-6)
            t.rel(f"{name}: floor_tension limit", ch["rhs"], GAMMA_F * tension, 1e-5)
        ch = checks.get("floor_tension_crack")
        if ch is not None:
            t.rel(f"{name}: floor_tension_crack value", ch["lhs"], w, 1e-4, 1e-6)
    lam = (inp.subgrade_kn_m3 / (4.0 * 5000.0 * math.sqrt(c.fck) * 1000.0 * (tf / 1000.0) ** 3 / 12.0)) ** 0.25
    t.rel(f"{name}: the floor's lambda", fl["lam"], lam, 1e-6)
    for key, e in fl["edge"].items():
        where, face_ = key.split("_")
        mesh, other = (top, bottom) if face_ == "top" else (bottom, top)
        dpt, far = inner(mesh[0]), (bar_area(*other), tf - inner(other[0]))
        zl = least[0] if face_ == "top" else least[1]
        cover_to = cv + mesh[0]
        s_max = min(300.0, 3.0 * dpt)
        pts = e["points"]

        def trial(add: tuple[int, float] | None, mesh=mesh, dpt=dpt, far=far, pts=pts, cover_to=cover_to, zl=zl,
                  s_max=s_max) -> tuple[Face, float, bool]:
            area = bar_area(*mesh) + (bar_area(*add) if add else 0.0)
            spacing, dia = (mesh[1], mesh[0]) if add is None else (mesh[1] / 2.0, min(mesh[0], add[0]))
            f = face(c, tf, area, dpt, a_cr(spacing, cover_to, dia), cover_to, far, pts)
            return f, area, passes(c, f, area, zl, mesh[1], s_max)

        f, area, ok = trial(None)
        add = None
        if not ok:
            for dia in [dd for dd in DIAS if dd <= tf / 8.0] or [DIAS[0]]:
                add = (dia, mesh[1])
                f, area, ok = trial(add)
                if ok:
                    break
        got = None if e["extra"] is None else (e["extra"]["dia"], e["extra"]["spacing"])
        t.equal(f"{name}: floor {key} extra bars", got, add)
        for suffix, lhs, rhs, tol in (("collapse", area, f.req, AS_TOL), ("mlim", f.ms, f.mlim, 1e-6), ("crack", f.width, c.limit, 1e-4),
                                      ("stress", f.fs, STRESS * c.fy, 1e-4)):
            want.add(f"floor_{key}_{suffix}")
            ch = checks.get(f"floor_{key}_{suffix}")
            if ch is None:
                t.bad.append(f"{name}: no check floor_{key}_{suffix}")
                continue
            t.rel(f"{name}: floor_{key}_{suffix} value", ch["lhs"], lhs, tol, 1e-6, M_S_PLACES if suffix == "mlim" else 1e-6)
            t.rel(f"{name}: floor_{key}_{suffix} limit", ch["rhs"], rhs, tol, 1e-6)
        widest = max(widest, f.width)
        if add is not None:
            share = bar_area(*mesh) / area
            x = 0.0
            while math.exp(-lam * x) * (math.cos(lam * x) + math.sin(lam * x)) > share:
                x += 0.001
            reach = max(x * 1000.0 + max(dpt, 12.0 * add[0]), ld(add[0], c.fck, c.fy))
            t.near(f"{name}: floor {key} reach", e["reach"], reach, 1.5)
    return widest


def statics_by_hand(name: str, inp: RectangularTankInput, res: dict, t: Tally, want: set[str]) -> None:
    d = res["data"]
    n, B, L = inp.compartments, inp.width_m, inp.length_m
    to, td, tf, proj = inp.wall_mm / 1000.0, (inp.dividing_mm / 1000.0 if n > 1 else 0.0), inp.floor_mm / 1000.0, inp.projection_mm / 1000.0
    x_out, y_out = n * B + (n - 1) * td + 2 * to, L + 2 * to
    x_f, y_f = x_out + 2 * proj, y_out + 2 * proj
    height, hw = inp.top_level_m - inp.floor_level_m, inp.fsl_m - inp.floor_level_m
    he = max(inp.ground_m - inp.floor_level_m, 0.0)
    gc = inp.concrete_kn_m3
    walls = (x_out * y_out - n * B * L) * height * gc  # the outline less the compartments
    floor = x_f * y_f * tf * gc
    roofed = inp.roof != "none"
    roof = x_out * y_out * (inp.roof_mm / 1000.0 * gc + inp.roof_finish_kn_m2) if roofed else 0.0
    imposed = x_out * y_out * inp.roof_imposed_kn_m2 if roofed else 0.0
    under = inp.floor_level_m - tf
    wet_up = None if inp.groundwater_m is None or inp.groundwater_m <= under + 1e-9 else inp.groundwater_m - under
    hg = 0.0 if wet_up is None else min(max(inp.groundwater_m - inp.floor_level_m, 0.0), he)
    earth = (x_f * y_f - x_out * y_out) * (inp.soil_kn_m3 * (he - hg) + inp.soil_sat_kn_m3 * hg)
    water = n * B * L * hw * inp.liquid_kn_m3
    w = d["weights"]
    for k, v in (("walls", walls), ("floor", floor), ("roof", roof), ("roof_imposed", imposed), ("water", water), ("earth", earth)):
        t.near(f"{name}: weight of the {k}", w[k], v, 1e-4 + 1e-6 * abs(v))  # the data's four places
    checks = sheet_checks(res)
    if wet_up is not None:
        pu = GW * wet_up
        want.add("floor_uplift")
        ch = checks.get("floor_uplift")
        if ch is None:
            t.bad.append(f"{name}: no check of the floor's uplift")
        else:
            t.rel(f"{name}: the floor's weight over its uplift", ch["lhs"], gc * tf / pu, 1e-6)
            t.rel(f"{name}: the floor's uplift's margin", ch["rhs"], FLOAT, 1e-9)
        if wet_up > 0:
            ratio = (walls + floor + roof + earth) / (pu * x_f * y_f)
            t.rel(f"{name}: against flotation", d["flotation"], ratio, 1e-6)
            want.add("flotation")
            ch = checks.get("flotation")
            if ch is not None:
                t.rel(f"{name}: flotation's margin", ch["rhs"], FLOAT, 1e-9)
    q_net = (walls + floor + roof + imposed + water + earth) / (x_f * y_f) - inp.soil_kn_m3 * (inp.ground_m - under)
    t.rel(f"{name}: net pressure on the ground", d["q_net"], q_net, 1e-6, 1.0)
    want.add("bearing")
    ch = checks.get("bearing")
    if ch is not None:
        t.rel(f"{name}: bearing limit", ch["rhs"], inp.sbc_kn_m2, 1e-9)
    t.near(f"{name}: liquid held", d["volume"], n * B * L * hw, 1e-4 + 1e-6 * n * B * L * hw)


# ------------------------------------------------------------------------------------------------------ the take-off by hand


def count(length: float, cover: float, dia: float, s: float) -> int:
    return max(math.floor((length - 2.0 * cover - dia) / s + 1e-9) + 1, 2)


def run_with_laps(length: float, lap: float) -> float:
    if length <= STOCK + 1e-9:
        return length
    return length + math.ceil((length - STOCK) / (STOCK - lap) - 1e-9) * lap


def ceil5(x: float) -> float:
    return math.ceil(x / 5.0 - 1e-9) * 5.0


def schedule_by_hand(inp: RectangularTankInput, r: dict) -> list[tuple[int, int, float, float]]:
    """The schedule's rows (diameter, count, A, cutting length) in its order."""
    c, n, B, L, to, td, proj, H = r["cover"], r["n"], r["B"], r["L"], r["to"], r["td"], r["proj"], r["H"]
    fck, fy = float(inp.fck), float(inp.fy)
    w, fl = r["walls"], r["floor"]
    up = r["tf"] + H - 2 * c - 2 * fl["bottom"]["dia"]
    rows: list[tuple[int, int, float, float]] = []

    def lap(dia: float) -> float:
        return max(2.0 * ld(dia, fck, fy), 30.0 * dia)

    for gr, inner_len, runs, outer_len in (("side", B, 2 * n, r["x_out"]), ("end", L, 2, r["y_out"])):
        v = w[gr]["vertical_inner"]
        rows.append((v["dia"], runs * count(inner_len, c, v["dia"], v["spacing"]), up, ceil5(up + to + proj - 2 * c - 2 * v["dia"])))
        v = w[gr]["vertical_outer"]
        rows.append((v["dia"], 2 * count(outer_len, c, v["dia"], v["spacing"]), up, ceil5(up + ld(v["dia"], fck, fy) - 2 * v["dia"])))
    if n > 1:
        v = w["dividing"]["vertical_each"]
        rows.append((v["dia"], 2 * (n - 1) * count(L, c, v["dia"], v["spacing"]), up, ceil5(up + ld(v["dia"], fck, fy) - 2 * v["dia"])))
    dv_s, dv_e = w["side"]["vertical_outer"]["dia"], w["end"]["vertical_outer"]["dia"]
    horizontal = [("side", "horizontal_inner", 2, r["x_in"] + 2 * (to - c - dv_e), "legs"),
                  ("end", "horizontal_inner", 2, L + 2 * (to - c - dv_s), "legs")]
    if n > 1:
        horizontal.append(("dividing", "horizontal_each", 2 * (n - 1), L + 2 * (to - c - dv_s), "legs"))
    horizontal += [("side", "horizontal_outer", 2, r["x_out"] - 2 * (c + dv_s), "round"), ("end", "horizontal_outer", 2, r["y_out"] - 2 * (c + dv_e), "straight")]
    for gr, k, runs, a, shape in horizontal:
        h = w[gr][k]
        dia = h["dia"]
        length = a + 2 * ld(dia, fck, fy) - 4 * dia if shape == "legs" else (a + 2 * lap(dia) - 4 * dia if shape == "round" else a)
        rows.append((dia, runs * count(H, c, dia, h["spacing"]), a, ceil5(run_with_laps(length, lap(dia)))))
    for face_ in ("bottom", "top"):
        m = fl[face_]
        rows.append((m["dia"], count(r["y_f"], c, m["dia"], m["spacing"]), r["x_f"] - 2 * c, ceil5(run_with_laps(r["x_f"] - 2 * c, lap(m["dia"])))))
        rows.append((m["dia"], count(r["x_f"], c, m["dia"], m["spacing"]), r["y_f"] - 2 * c, ceil5(run_with_laps(r["y_f"] - 2 * c, lap(m["dia"])))))
    ex = fl["extra"]
    along = 2.0 * (r["x_in"] + L)
    e = ex.get("outer_top")
    if e:
        a = e["reach"] + to - c - max(dv_s, dv_e)
        rows.append((e["dia"], max(count(along, c, e["dia"], e["spacing"]) - 1, 1), a, ceil5(a + ld(e["dia"], fck, fy) - 2 * e["dia"])))
    e = ex.get("outer_bottom")
    if e:
        a = e["reach"] + to + proj - c
        rows.append((e["dia"], max(count(along, c, e["dia"], e["spacing"]) - 1, 1), a, ceil5(a)))
    for face_ in ("top", "bottom"):
        e = ex.get(f"dividing_{face_}")
        if e and n > 1:
            a = 2.0 * e["reach"] + td
            rows.append((e["dia"], max(count((n - 1) * L, c, e["dia"], e["spacing"]) - 1, 1), a, ceil5(a)))
    return rows


def take_off(name: str, inp: RectangularTankInput, res: dict, t: Tally) -> None:
    r, q, bbs = res["reinforcement"], res["quantities"], res["bbs"]
    want = schedule_by_hand(inp, r)
    items = bbs["items"]
    t.equal(f"{name}: rows in the schedule", len(items), len(want))
    for it, (dia, n, a, length) in zip(items, want, strict=False):
        t.equal(f"{name}: row {it['mark']} bars", (it["dia"], it["count"], it["cutting_length_mm"]), (dia, n, length))
        t.near(f"{name}: row {it['mark']} A", it["dims"]["A"], round(a), 0.5)
        t.rel(f"{name}: row {it['mark']} weight", it["weight_kg"], it["count"] * it["cutting_length_mm"] / 1000.0 * it["dia"] ** 2 / 162.2,
              5e-4, 1.0)
    total = sum(it["weight_kg"] for it in items)
    t.rel(f"{name}: the schedule's total", bbs["total_weight_kg"], total, 1e-6, 1.0)
    t.rel(f"{name}: steel in the take-off", q["steel_kg"], total, 1e-4, 1.0)
    n, B, L = r["n"], r["B"] / 1000.0, r["L"] / 1000.0
    x_out, y_out, x_f, y_f = r["x_out"] / 1000.0, r["y_out"] / 1000.0, r["x_f"] / 1000.0, r["y_f"] / 1000.0
    H, tf = r["H"] / 1000.0, r["tf"] / 1000.0
    walls, floor = (x_out * y_out - n * B * L) * H, x_f * y_f * tf
    t.near(f"{name}: walls' concrete", q["walls_concrete_m3"], walls, 1e-3)
    t.near(f"{name}: floor's concrete", q["floor_concrete_m3"], floor, 1e-3)
    t.near(f"{name}: concrete", q["concrete_m3"], walls + floor, 2e-3)
    t.near(f"{name}: formwork", q["formwork_m2"], n * 2 * (B + L) * H + 2 * (x_out + y_out) * H + 2 * (x_f + y_f) * tf, 2e-3)
    t.near(f"{name}: the member's length, outside across the compartments", q["length_m"], x_out, 5e-4)
    views = [v["id"] for v in res["drawing"]["views"]]
    t.equal(f"{name}: the drawing's views", views, ["plan", "section_aa", "side_foot", "end_foot"] + (["dividing_foot"] if n > 1 else []))


# ------------------------------------------------------------------------------------------------------------- the cases

BOX = dict(compartments=1, width_m=2.75, length_m=2.75, wall_mm=250, floor_mm=300, floor_level_m=100.0, fsl_m=101.75, top_level_m=102.0,
           ground_m=100.0, roof="tied", plan_source="")
LONG = dict(BOX, width_m=40.0, length_m=4.0, fsl_m=101.8, roof="none")

# name, inputs, the finite differences' (a1, a2) or None, the beam ("water" or "earth") or None, search the bars again, checks failing
CASES = [
    ("base", {}, None, None, True, set()),
    ("square tank", BOX, (1.5, 1.5), None, False, set()),
    ("square tank hinged on the floor", dict(BOX, base="hinged"), (1.5, 1.5), None, False, set()),
    ("long tank, roof tied", dict(BOX, width_m=39.75, length_m=3.75), (3.0, 2.0), "water", False, set()),
    ("long open tank", LONG, None, "water", False, set()),
    ("long open tank with the earth", dict(LONG, wall_mm=300, ground_m=101.5, groundwater_m=100.8, surcharge_kn_m2=10.0), None, "earth", False,
     {"floor_uplift"}),
    ("sump buried to its top", dict(compartments=1, length_m=8, width_m=6, floor_level_m=100, fsl_m=103.5, top_level_m=104, ground_m=104,
                                    roof="tied", wall_mm=300, floor_mm=350), None, None, True, set()),
    ("three compartments in groundwater", dict(compartments=3, length_m=20, width_m=12, floor_level_m=100, fsl_m=104, top_level_m=104.5,
                                               ground_m=101, groundwater_m=100.8, roof="none", wall_mm=400, dividing_mm=350, floor_mm=400),
     None, None, False, {"floor_uplift"}),
    ("tight cracks, Fe 415, M 35", dict(compartments=1, width_m=10, length_m=12, floor_level_m=100, fsl_m=103.5, top_level_m=104,
                                        ground_m=100.5, wall_mm=350, floor_mm=350, crack="tight", fy=415, fck=35, cover_mm=50), None, None,
     True, set()),
    ("four compartments, large", dict(compartments=4, length_m=60, width_m=60, floor_level_m=100, fsl_m=101.8, top_level_m=102, ground_m=100.5,
                                      wall_mm=300, dividing_mm=300, floor_mm=300), None, None, False, set()),
]

STOPS = [
    ("full supply level above the walls", dict(fsl_m=610.5), "The full supply level must lie above the floor"),
    ("walls too high", dict(top_level_m=616.0, fsl_m=615.0), "The walls must be 1 m to 10 m high"),
    ("walls too low", dict(top_level_m=606.0, fsl_m=605.9), "The walls must be 1 m to 10 m high"),
    ("ground below the floor's underside", dict(ground_m=604.0), "The tank rests on the ground"),
    ("ground above the walls", dict(ground_m=611.0), "The ground cannot be above the top of the walls"),
    ("groundwater above the ground", dict(groundwater_m=606.5), "The groundwater cannot be above the ground outside"),
    ("saturated soil lighter than dry", dict(groundwater_m=605.5, soil_sat_kn_m3=17.0), "The saturated unit weight of the soil cannot be less"),
]

_ORIG_COUNT, _ORIG_WEIGHTS, _ORIG_EARTH, _ORIG_LD = det.count, rt.weights, rt.earth_pressure, rt.is456.development_length

FAULTS = [
    ("the partial factor 1.4", "app.modules.structural.domain.tank_sections.GAMMA_F", 1.4, "base"),
    ("Poisson's ratio 0.15", "app.modules.structural.domain.tank_sections.NU", 0.15, "long open tank"),
    ("no direct tension in the walls", "app.modules.structural.domain.rectangular_tank.tensions",
     lambda model, rs: [[[0.0] * (model.ny + 1) for _ in range(len(p.lines) - 1)] for p in model.plates], "square tank"),
    ("the least steel of a small tank", "app.engineering.is3370.least_ratio", lambda fy, small: 0.0024, "base"),
    ("the short-term modular ratio", "app.engineering.is3370.long_term_ratio", lambda fck: 2e5 / (5000.0 * math.sqrt(fck)), "base"),
    ("a_cr to the bar's surface", "app.engineering.is3370.a_cr", lambda s, c, d: math.hypot(s / 2.0, c) - d / 2.0, "base"),
    ("k for a thin slab", "app.modules.structural.domain.tank_sections.shear_factor_k", lambda t: 1.3, "base"),
    ("spacing up to 450 mm", "app.modules.structural.domain.tank_sections.LONGEST_SPACING", 450.0, "base"),
    ("the floor's bottom zone half its thickness", "app.engineering.is3370.surface_zones",
     lambda h, on_ground=False: (min(h / 2.0, 250.0), min(h / 2.0, 250.0)), "base"),
    ("the water 5 per cent heavier", "app.modules.structural.domain.rectangular_tank.water_pressure",
     lambda gamma, hw: ((0.0, 1.05 * gamma * hw), (hw, 0.0)), "long open tank"),
    ("the earth a fifth heavier", "app.modules.structural.domain.rectangular_tank.earth_pressure",
     lambda inp, g: (tuple((y, 1.2 * v) for y, v in _ORIG_EARTH(inp, g)[0]), _ORIG_EARTH(inp, g)[1]), "long open tank with the earth"),
    ("the groundwater at 10 kN/m3", "app.modules.structural.domain.tank_sections.GAMMA_GW", 10.0, "three compartments in groundwater"),
    ("flotation's margin 1.0", "app.modules.structural.domain.tank_sections.FLOTATION", 1.0, "three compartments in groundwater"),
    ("the earth on the projection left out", "app.modules.structural.domain.rectangular_tank.weights",
     lambda inp, g: dataclasses.replace(_ORIG_WEIGHTS(inp, g), earth=0.0), "three compartments in groundwater"),
    ("laps of 30 phi", "app.modules.structural.domain.rectangular_tank_detailing.lap", lambda dia, fck, fy: 30.0 * dia, "base"),
    ("a bar too many", "app.modules.structural.domain.rectangular_tank_detailing.count",
     lambda length, cover, dia, spacing: _ORIG_COUNT(length, cover, dia, spacing) + 1, "base"),
    ("L_d halved", "app.engineering.is456.development_length",
     lambda dia, fck, fy, compression=False: 0.5 * _ORIG_LD(dia, fck, fy, compression), "base"),
]


def compare(name: str, s: dict, res: dict, again: bool = False) -> tuple[int, list[str]]:
    case = next((c for c in CASES if c[0] == name), None)
    inp = RectangularTankInput(**s)
    t = Tally()
    if res["status"] == "stopped":
        return 0, [f"{name}: stopped: {res['stop_message']}"]
    fck, fy = float(inp.fck), float(inp.fy)
    c = Ctx(fck, fy, 2.0 * ES / (5000.0 * math.sqrt(fck)), WIDTHS[inp.crack], inp.cover_mm)
    t.rel(f"{name}: modular ratio", res["data"]["m"], c.m, 1e-6)
    want: set[str] = {"grade", "cover"}
    checks = sheet_checks(res)
    for k, lhs, rhs in (("grade", fck, 30.0), ("cover", inp.cover_mm, 45.0)):
        if k in checks:
            t.rel(f"{name}: {k} value", checks[k]["lhs"], lhs, 1e-9)
            t.rel(f"{name}: {k} limit", checks[k]["rhs"], rhs, 1e-9)
    if case is not None and case[2] is not None:
        analysis_fd(name, res, *case[2], inp.base, t)
    if case is not None and case[3] == "water":
        analysis_beam(name, res, t)
    if case is not None and case[3] == "earth":
        earth_beam(name, inp, res, t)
    widest = walls_by_hand(name, inp, res, c, t, again, want)
    widest = max(widest, floor_by_hand(name, inp, res, c, t, want))
    t.rel(f"{name}: the widest crack", res["data"]["widest"], widest, 1e-4, 1e-6)
    statics_by_hand(name, inp, res, t, want)
    take_off(name, inp, res, t)
    t.equal(f"{name}: the checks on the sheet", sorted(checks), sorted(want))
    for k, ch in checks.items():
        ok = {">=": ch["lhs"] >= ch["rhs"] - 1e-9 * max(1.0, abs(ch["rhs"])), "<=": ch["lhs"] <= ch["rhs"] + 1e-9 * max(1.0, abs(ch["rhs"]))}
        t.equal(f"{name}: verdict of {k}", ch["ok"], ok.get(ch["op"], ch["ok"]))
    return t.n, t.bad


def main() -> int:
    bad: list[str] = []
    total = 0
    base = RectangularTankInput().model_dump()
    results = {}
    for name, ov, _fd, _beam, again, must_fail in CASES:
        s = dict(base, **ov)
        res = design_rectangular_tank(RectangularTankInput(**s))
        results[name] = res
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
            RectangularTankInput(**dict(base, **ov))
            bad.append(f"stop '{name}': accepted")
        except ValidationError as e:
            if want not in str(e):
                bad.append(f"stop '{name}': {e}")
    caught = 0
    for label, target, replacement, case in FAULTS:
        s = dict(base, **next(c[1] for c in CASES if c[0] == case))
        with mock.patch(target, replacement):
            res = design_rectangular_tank(RectangularTankInput(**s))
        _, b = compare(case, s, res)
        if b:
            caught += 1
        else:
            bad.append(f"faulty engine not caught: {label}")
    assert ts.GAMMA_F == GAMMA_F and ts.NU == NU and det.count is _ORIG_COUNT and rt.weights is _ORIG_WEIGHTS  # the patches are undone
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {total} values of {len(CASES)} tanks agree with the independent hand check (finite differences, beams, the sections, the "
          f"floor, the statics and the take-off); {len(STOPS)} inputs refused; {caught} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
