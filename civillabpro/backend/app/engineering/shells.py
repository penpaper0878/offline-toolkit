"""Shells of revolution for tanks: a cylindrical wall bending under an axisymmetric pressure, and a spherical dome by the membrane
theory.

* The cylinder (``solve``). The thin shell's outward displacement w at a height x above its foot obeys
  D w'''' + (E t / R^2) w = p(x), D = E t^3 / [12 (1 - nu^2)], R to the wall's mid-surface and p the pressure on it, outward
  (Timoshenko and Woinowsky-Krieger, Theory of plates and shells, chapter 15; the theory of IS 3370 (Part 4)'s tables for circular
  tanks, as commonly published: interpretation 306). It is solved exactly. The height is cut where the pressure steps or its slope
  changes; in each part w is the pressure over E t / R^2 and four waves, two decaying from each of the part's ends,
  e^(-beta s) (A cos beta s + B sin beta s), beta^4 = 3 (1 - nu^2) / (R t)^2; their constants follow from the ends' conditions and
  from w, w', w'' and w''' continuous between the parts. The foot fixed (w = w' = 0), hinged (w = M = 0) or free to slide
  (M = Q = 0); the top free (M = Q = 0) or held (w = M = 0).
  The forces from w: the ring tension N_theta = E t w / R; the vertical moment M_x = -D w'', positive with the outer face in tension;
  the shear Q_x = dM_x / dx; the ring moment nu M_x. With one material and one thickness they do not depend on E, taken as 1.
* The spherical dome (``dome_forces``). Its membrane forces under its weight g per unit of its surface and an imposed load q per unit
  of its plan, phi from the crown and compression negative: N_phi = -g a / (1 + cos phi) - q a / 2 and
  N_theta = g a [1 / (1 + cos phi) - cos phi] - (q a / 2) cos 2 phi, a its radius; at its foot the thrust on a ring beam.

Units: m and kN (pressures kN/m2, forces kN/m, moments kN m/m). Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

Foot = Literal["fixed", "hinged", "free"]
Top = Literal["free", "hinged"]
Pressure = tuple[tuple[float, float], ...]  # (height m, pressure kN/m2) up the wall, linear between, a step where two share a height
_EPS = 1e-9


@dataclass(frozen=True)
class Cylinder:
    """A cylindrical wall: its mid-surface's radius, thickness and height (m), Poisson's ratio, how its foot and top are held."""

    radius: float
    thickness: float
    height: float
    nu: float
    foot: Foot
    top: Top

    def __post_init__(self) -> None:
        if not (self.radius > 0 and self.thickness > 0 and self.height > 0 and 0 <= self.nu < 0.5):
            raise ValueError("A cylinder needs a radius, a thickness and a height, and a Poisson's ratio from 0 to 0.5.")

    @property
    def beta(self) -> float:
        """beta = [3 (1 - nu^2)]^(1/4) / sqrt(R t), 1/m."""
        return (3.0 * (1.0 - self.nu ** 2)) ** 0.25 / math.sqrt(self.radius * self.thickness)

    @property
    def rigidity(self) -> float:
        """D / E = t^3 / [12 (1 - nu^2)]."""
        return self.thickness ** 3 / (12.0 * (1.0 - self.nu ** 2))

    @property
    def stiffness(self) -> float:
        """The rings' stiffness over E, t / R^2."""
        return self.thickness / self.radius ** 2


@dataclass(frozen=True)
class Forces:
    """The forces at the heights asked for, and where the wall is held."""

    xs: tuple[float, ...]
    hoop: tuple[float, ...]  # N_theta, kN/m, tension positive
    moment: tuple[float, ...]  # M_x, kN m/m, positive with the outer face in tension
    shear: tuple[float, ...]  # Q_x = dM_x/dx, kN/m
    foot_shear: float  # the floor's hold on the foot, kN/m, positive inward: the wall pushing the floor outward
    top_force: float  # the roof's hold on the top, kN/m, positive inward: the wall pulling the roof outward


def _breaks(height: float, pressures: Sequence[Pressure]) -> list[float]:
    xs = sorted({0.0, height, *(x for p in pressures for x, _ in p if _EPS < x < height - _EPS)})
    out = [xs[0]]
    for x in xs[1:]:
        if x - out[-1] > 1e-7:
            out.append(x)
    out[-1] = height
    return out


def _interior(p: Pressure, x: float) -> float:
    """A pressure at a height between its points (never on one): linear between them, nought outside."""
    for (x0, p0), (x1, p1) in zip(p, p[1:], strict=False):
        if x0 < x < x1:
            return p0 + (p1 - p0) * (x - x0) / (x1 - x0)
    return 0.0


def _linear(pressures: Sequence[Pressure], a: float, b: float) -> tuple[float, float]:
    """The pressures' sum over a part with no break inside it, as its value at a and its slope."""
    x1, x2 = a + (b - a) / 3.0, a + 2.0 * (b - a) / 3.0
    p1 = sum(_interior(p, x1) for p in pressures)
    p2 = sum(_interior(p, x2) for p in pressures)
    slope = (p2 - p1) / (x2 - x1)
    return p1 - slope * (x1 - a), slope


def _waves(beta: float, s: float) -> tuple[tuple[float, float, float, float], tuple[float, float, float, float]]:
    """e^(-beta s) cos beta s and e^(-beta s) sin beta s, each with its first three derivatives in s."""
    e = math.exp(-beta * s)
    c, n = math.cos(beta * s), math.sin(beta * s)
    b2, b3 = beta * beta, beta ** 3
    return ((e * c, -beta * e * (c + n), 2.0 * b2 * e * n, 2.0 * b3 * e * (c - n)),
            (e * n, beta * e * (c - n), -2.0 * b2 * e * c, 2.0 * b3 * e * (c + n)))


def _row(beta: float, a: float, b: float, x: float, k: int) -> list[float]:
    """The k-th derivative in x of a part's four waves at x: two from its foot a, two from its top b (d/dx = -d/ds there)."""
    f, g = _waves(beta, x - a)
    f2, g2 = _waves(beta, b - x)
    sign = -1.0 if k % 2 else 1.0
    return [f[k], g[k], sign * f2[k], sign * g2[k]]


def _solve_linear(m: list[list[float]], r: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting."""
    n = len(r)
    a = [row[:] + [r[i]] for i, row in enumerate(m)]
    for col in range(n):
        piv = max(range(col, n), key=lambda i: abs(a[i][col]))
        if abs(a[piv][col]) < 1e-300:
            raise ValueError("The wall's equations are singular: check how its foot and top are held.")
        a[col], a[piv] = a[piv], a[col]
        for i in range(col + 1, n):
            f = a[i][col] / a[col][col]
            if f:
                for j in range(col, n + 1):
                    a[i][j] -= f * a[col][j]
    out = [0.0] * n
    for i in range(n - 1, -1, -1):
        out[i] = (a[i][n] - sum(a[i][j] * out[j] for j in range(i + 1, n))) / a[i][i]
    return out


def solve(cyl: Cylinder, pressures: Sequence[Pressure], xs: Sequence[float]) -> Forces:
    """The wall under the sum of the pressures (outward positive), its forces at the heights xs (0 to the height)."""
    beta, d, k = cyl.beta, cyl.rigidity, cyl.stiffness
    h = cyl.height
    cuts = _breaks(h, pressures)
    parts = list(zip(cuts, cuts[1:], strict=False))
    lin = [_linear(pressures, a, b) for a, b in parts]
    n = 4 * len(parts)
    m: list[list[float]] = []
    r: list[float] = []

    def particular(j: int, x: float, order: int) -> float:
        p0, s = lin[j]
        a = parts[j][0]
        return ((p0 + s * (x - a)) / k, s / k, 0.0, 0.0)[order]

    def condition(j: int, x: float, order: int) -> None:
        row = [0.0] * n
        row[4 * j:4 * j + 4] = _row(beta, *parts[j], x, order)
        m.append(row)
        r.append(-particular(j, x, order))

    for order in {"fixed": (0, 1), "hinged": (0, 2), "free": (2, 3)}[cyl.foot]:
        condition(0, 0.0, order)
    for j in range(len(parts) - 1):
        x = parts[j][1]
        for order in range(4):
            row = [0.0] * n
            row[4 * j:4 * j + 4] = _row(beta, *parts[j], x, order)
            row[4 * j + 4:4 * j + 8] = [-v for v in _row(beta, *parts[j + 1], x, order)]
            m.append(row)
            r.append(particular(j + 1, x, order) - particular(j, x, order))
    for order in {"free": (2, 3), "hinged": (0, 2)}[cyl.top]:
        condition(len(parts) - 1, h, order)
    c = _solve_linear(m, r)

    def w(x: float, order: int) -> float:
        j = next((q for q, (a, b) in enumerate(parts) if a - _EPS <= x <= b + _EPS), None)
        if j is None:
            raise ValueError(f"The height {x:g} m is not on the wall, 0 to {h:g} m.")
        row = _row(beta, *parts[j], x, order)
        return sum(c[4 * j + q] * row[q] for q in range(4)) + particular(j, x, order)

    hoop = tuple(cyl.thickness * w(x, 0) / cyl.radius for x in xs)
    moment = tuple(-d * w(x, 2) for x in xs)
    shear = tuple(-d * w(x, 3) for x in xs)
    return Forces(tuple(xs), hoop, moment, shear, -d * w(0.0, 3), d * w(h, 3))


def classical_buckling(e: float, t: float, a: float, nu: float) -> float:
    """The classical critical pressure of a complete spherical shell, 2 E (t / a)^2 / sqrt[3 (1 - nu^2)] (Zoelly), in E's units."""
    return 2.0 * e * (t / a) ** 2 / math.sqrt(3.0 * (1.0 - nu * nu))


@dataclass(frozen=True)
class Dome:
    """A spherical dome: the diameter of its foot (its span) and its rise, m."""

    span: float
    rise: float

    def __post_init__(self) -> None:
        if not (self.span > 0 and 0 < self.rise <= self.span / 2.0):
            raise ValueError("A dome needs a span and a rise of not more than half of it.")

    @property
    def radius(self) -> float:
        """a = (r^2 + h^2) / (2 h), r half the span."""
        r = self.span / 2.0
        return (r * r + self.rise ** 2) / (2.0 * self.rise)

    @property
    def angle(self) -> float:
        """phi_0, radians: the foot's angle from the crown, sin phi_0 = r / a."""
        return math.asin(min(self.span / 2.0 / self.radius, 1.0))

    @property
    def surface(self) -> float:
        """The cap's area, 2 pi a h, m2."""
        return 2.0 * math.pi * self.radius * self.rise

    @property
    def meridian(self) -> float:
        """The arc from the crown to the foot, a phi_0, m."""
        return self.radius * self.angle


def dome_forces(dome: Dome, g: float, q: float, phi: float) -> tuple[float, float]:
    """N_phi and N_theta, kN/m, compression negative, at phi from the crown, under g per unit of the surface and q per unit of plan."""
    a, c = dome.radius, math.cos(phi)
    n_phi = -g * a / (1.0 + c) - q * a / 2.0
    n_theta = g * a * (1.0 / (1.0 + c) - c) - q * a / 2.0 * math.cos(2.0 * phi)
    return n_phi, n_theta


def dome_thrust(dome: Dome, g: float, q: float) -> tuple[float, float]:
    """At the foot, per metre of its circumference: the thrust outward on the ring beam and the load down on it, kN/m."""
    n_phi, _ = dome_forces(dome, g, q, dome.angle)
    return -n_phi * math.cos(dome.angle), -n_phi * math.sin(dome.angle)
