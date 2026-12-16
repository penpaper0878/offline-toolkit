"""Reinforced concrete section under axial load and uniaxial bending (IS 456:2000, Cl. 39.1): rectangular or circular; and the
flexure of an outline that widens below its compression edge (the section across a sloped or stepped footing).

Strain compatibility with the assumptions of Cl. 38.1 (a) to (e) and Cl. 39.1:

* plane sections remain plane;
* with the neutral axis within the section, the strain at the highly compressed edge is 0.0035;
* with the neutral axis outside the section (whole section in compression), the strain at the
  highly compressed edge is 0.0035 minus 0.75 times the strain at the least compressed edge.
  This is the same as a strain profile that pivots about the point 3D/7 from the highly
  compressed edge, where the strain is 0.002;
* concrete follows the design curve of Fig. 21 (parabola to 0.002, then constant to 0.0035,
  at 0.67 fck / 1.5) and carries no tension;
* steel follows Fig. 23 (``is456.steel_design_stress``), in tension and in compression.

The concrete block of a rectangle is integrated in closed form. For a circle of radius r the
depth below the compression edge is written y = r (1 - cos t), so the width is 2 r sin t and an
element of area is 2 r^2 sin^2 t dt: the plateau of the stress block (a circular segment at
constant stress) is then in closed form, and the parabola by Gauss-Legendre quadrature in t,
whose integrand is a smooth trigonometric polynomial. "Depth" is the section's extent in the
plane of bending: D for a rectangle, the diameter for a circle; the pivot of Cl. 39.1(b) is at
3D/7 of it. A tiered outline (``Tiered``) is integrated piece by piece by three-point Gauss-Legendre, exact for its
polynomial pieces; ``flexure_tension_steel`` finds the tension steel for a moment by regula falsi on the neutral-axis depth.

A bar in the compressed zone displaces the concrete it occupies, so the concrete stress at its
strain is deducted from the steel stress.

Units: N, mm. Distances are measured from the compression edge for the direction of bending.
Pure Python, no framework imports.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol

from app.engineering import is456

FCD_FACTOR = 0.67 / 1.5  # Fig. 21: design strength 0.67 fck / gamma_m with gamma_m = 1.5
EPS_0 = 0.002  # end of the parabola, and the strain at the pivot when the whole section is in compression
EPS_CU = 0.0035  # ultimate compressive strain


@dataclass(frozen=True)
class Layer:
    """A row of bars parallel to the axis of bending."""

    y: float  # distance of the row from the compression edge, mm
    area: float  # total bar area in the row, mm2


@dataclass(frozen=True)
class SectionState:
    xu: float  # neutral-axis depth, mm (math.inf: uniform strain 0.002)
    p: float  # axial force, N, compression positive
    m: float  # moment about the mid-depth, N mm


def concrete_stress(strain: float, fck: float) -> float:
    """Fig. 21 design curve, N/mm2. No tension."""
    if strain <= 0.0:
        return 0.0
    fcd = FCD_FACTOR * fck
    if strain >= EPS_0:
        return fcd
    r = strain / EPS_0
    return fcd * (2.0 * r - r * r)


def _f0(e: float, fcd: float) -> float:
    """Integral of the stress from 0 to strain e (per unit strain)."""
    if e <= 0.0:
        return 0.0
    if e <= EPS_0:
        return fcd * (e * e / EPS_0 - e**3 / (3.0 * EPS_0**2))
    return fcd * (2.0 * EPS_0 / 3.0 + (e - EPS_0))


def _f1(e: float, fcd: float) -> float:
    """Integral of stress times strain from 0 to strain e."""
    if e <= 0.0:
        return 0.0
    if e <= EPS_0:
        return fcd * (2.0 * e**3 / (3.0 * EPS_0) - e**4 / (4.0 * EPS_0**2))
    return fcd * (5.0 * EPS_0**2 / 12.0 + (e * e - EPS_0 * EPS_0) / 2.0)


def strain_profile(xu: float, depth: float) -> tuple[float, float]:
    """(strain at the compression edge, curvature) for a neutral-axis depth ``xu``. Cl. 39.1."""
    if math.isinf(xu):
        return EPS_0, 0.0
    if xu <= depth:
        return EPS_CU, EPS_CU / xu
    kappa = EPS_0 / (xu - 3.0 * depth / 7.0)
    return EPS_0 * xu / (xu - 3.0 * depth / 7.0), kappa


def strain_at(y: float, xu: float, depth: float) -> float:
    top, kappa = strain_profile(xu, depth)
    return top - kappa * y


def concrete_resultant(width: float, depth: float, xu: float, fck: float) -> tuple[float, float]:
    """Compressive force in the concrete (N) and its distance from the compression edge (mm)."""
    fcd = FCD_FACTOR * fck
    top, kappa = strain_profile(xu, depth)
    if kappa == 0.0:
        return fcd * width * depth, depth / 2.0
    low = max(top - kappa * depth, 0.0)  # strain at the lower end of the compressed zone
    df0 = _f0(top, fcd) - _f0(low, fcd)
    force = width / kappa * df0
    if force <= 0.0:
        return 0.0, 0.0
    moment_about_edge = width / (kappa * kappa) * (top * df0 - (_f1(top, fcd) - _f1(low, fcd)))
    return force, moment_about_edge / force




def _gauss_legendre(n: int) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Nodes and weights on [-1, 1], by Newton's method on the Legendre polynomial."""
    nodes, weights = [], []
    for i in range(1, n + 1):
        x = math.cos(math.pi * (i - 0.25) / (n + 0.5))
        for _ in range(100):
            p0, p1 = 1.0, x
            for k in range(2, n + 1):
                p0, p1 = p1, ((2 * k - 1) * x * p1 - (k - 1) * p0) / k
            dp = n * (x * p1 - p0) / (x * x - 1.0)
            dx = p1 / dp
            x -= dx
            if abs(dx) < 1e-16:
                break
        nodes.append(x)
        weights.append(2.0 / ((1.0 - x * x) * dp * dp))
    return tuple(nodes), tuple(weights)


_GL_NODES, _GL_WEIGHTS = _gauss_legendre(24)


class Shape(Protocol):
    """A concrete outline symmetric about the plane of bending."""

    @property
    def depth(self) -> float: ...  # extent in the plane of bending, mm

    @property
    def area(self) -> float: ...  # gross area, mm2

    def concrete(self, xu: float, fck: float) -> tuple[float, float]: ...  # force (N) and its depth from the compression edge (mm)


@dataclass(frozen=True)
class Rectangle:
    width: float  # perpendicular to the plane of bending, mm
    depth: float  # in the plane of bending, mm

    @property
    def area(self) -> float:
        return self.width * self.depth

    def concrete(self, xu: float, fck: float) -> tuple[float, float]:
        return concrete_resultant(self.width, self.depth, xu, fck)


@dataclass(frozen=True)
class Circle:
    diameter: float  # mm

    @property
    def depth(self) -> float:
        return self.diameter

    @property
    def area(self) -> float:
        return math.pi * self.diameter**2 / 4.0

    def concrete(self, xu: float, fck: float) -> tuple[float, float]:
        return circle_resultant(self.diameter, xu, fck)


_GL3 = ((-math.sqrt(0.6), 5.0 / 9.0), (0.0, 8.0 / 9.0), (math.sqrt(0.6), 5.0 / 9.0))  # three points: exact to the fifth degree


@dataclass(frozen=True)
class Tiered:
    """An outline that widens away from its compression edge: ``top`` wide at the edge, ``base`` wide from the depth ``rise`` to
    the full depth, the width between changing linearly (a sloped top) or at once at ``rise`` (``stepped``, a step).

    The section across a sloped or stepped footing, whose top is in compression. A rectangle is ``Tiered(b, b, D, 0)``. On each
    piece between the depths where the width or the stress law changes, the force is a cubic and its moment a quartic in the
    depth, so three-point Gauss-Legendre integrates them exactly.
    """

    top: float  # width at the compression edge, mm
    base: float  # width from ``rise`` down, mm
    depth: float  # mm
    rise: float  # depth over which the width is ``top`` or changes to ``base``, mm
    stepped: bool = False

    def width(self, y: float) -> float:
        if y >= self.rise:
            return self.base
        return self.top if self.stepped else self.top + (self.base - self.top) * y / self.rise

    @property
    def area(self) -> float:
        upper = self.top * self.rise if self.stepped else (self.top + self.base) / 2.0 * self.rise
        return upper + self.base * (self.depth - self.rise)

    def concrete(self, xu: float, fck: float) -> tuple[float, float]:
        fcd = FCD_FACTOR * fck
        top, kappa = strain_profile(xu, self.depth)
        if kappa == 0.0:
            cuts = sorted({0.0, min(self.rise, self.depth), self.depth})
            stress = lambda y: fcd  # noqa: E731
        else:
            y_zero = min(top / kappa, self.depth)
            y_plateau = min(max((top - EPS_0) / kappa, 0.0), y_zero)
            cuts = sorted({0.0, y_plateau, y_zero} | ({self.rise} if 0.0 < self.rise < y_zero else set()))
            stress = lambda y: concrete_stress(top - kappa * y, fck)  # noqa: E731
        force = moment = 0.0
        for y0, y1 in zip(cuts, cuts[1:], strict=False):
            half, mid = (y1 - y0) / 2.0, (y1 + y0) / 2.0
            for x, w in _GL3:
                y = mid + half * x
                f = stress(y) * self.width(y) * half * w
                force += f
                moment += f * y
        if force <= 0.0:
            return 0.0, 0.0
        return force, moment / force


def flexure_tension_steel(shape: Shape, d: float, mu: float, fck: float, fy: float) -> tuple[float, float] | None:
    """Tension steel at the depth ``d`` for the moment ``mu`` (N mm) without compression steel: (area mm2, neutral-axis depth mm).

    The concrete above the neutral axis takes the stress block of Cl. 38.1(c), whatever the outline's width there; the neutral
    axis is no deeper than xu,max of Cl. 38.1(f), so the steel has yielded and carries 0.87 fy. None where the moment exceeds
    the limiting moment.
    """
    if mu <= 0.0:
        return 0.0, 0.0
    xu_max = is456.xu_max_ratio(fy) * d

    def moment(xu: float) -> tuple[float, float]:
        force, yc = shape.concrete(xu, fck)
        return force * (d - yc), force

    m_hi = moment(xu_max)[0]
    if m_hi < mu:
        return None
    # the moment rises steadily with xu: regula falsi (the Illinois form, which halves the weight of an end that stays put)
    lo, hi, f_lo, f_hi, side = 0.0, xu_max, -mu, m_hi - mu, 0
    xu = hi
    for _ in range(200):
        xu = (lo * f_hi - hi * f_lo) / (f_hi - f_lo)
        f = moment(xu)[0] - mu
        if abs(f) <= 1e-12 * mu or hi - lo <= 1e-12 * d:
            break
        if f < 0.0:
            lo, f_lo = xu, f
            f_hi = f_hi / 2.0 if side == -1 else f_hi
            side = -1
        else:
            hi, f_hi = xu, f
            f_lo = f_lo / 2.0 if side == 1 else f_lo
            side = 1
    return moment(xu)[1] / (0.87 * fy), xu


def flexure_limiting_moment(shape: Shape, d: float, fck: float, fy: float) -> float:
    """The moment at the limiting neutral-axis depth of Cl. 38.1(f), taken by the concrete above it, N mm."""
    force, yc = shape.concrete(is456.xu_max_ratio(fy) * d, fck)
    return force * (d - yc)


def _angle(y: float, r: float) -> float:
    """The angle t with r (1 - cos t) = y, for y clamped to the section."""
    return math.acos(min(max(1.0 - y / r, -1.0), 1.0))


def circle_resultant(diameter: float, xu: float, fck: float) -> tuple[float, float]:
    """Compressive force in the concrete of a circle (N) and its distance from the compression edge (mm)."""
    r = diameter / 2.0
    fcd = FCD_FACTOR * fck
    top, kappa = strain_profile(xu, diameter)
    if kappa == 0.0:
        return fcd * math.pi * r * r, r
    y_zero = top / kappa  # depth of zero strain
    y_plateau = (top - EPS_0) / kappa if top > EPS_0 else 0.0  # depth to which the strain is at least 0.002
    t1 = _angle(min(y_plateau, diameter), r) if y_plateau > 0.0 else 0.0
    t2 = _angle(min(y_zero, diameter), r)
    # plateau: the segment of the circle to t1 at fcd. Area r^2 (t - sin t cos t); first moment about the edge
    # r^3 (t - sin t cos t - 2/3 sin^3 t), from the integrals of 2 sin^2 t and 2 cos t sin^2 t.
    seg = t1 - math.sin(t1) * math.cos(t1)
    force = fcd * r * r * seg
    moment = fcd * r**3 * (seg - 2.0 / 3.0 * math.sin(t1) ** 3)
    if t2 > t1:  # parabola from t1 to t2
        half, mid = (t2 - t1) / 2.0, (t2 + t1) / 2.0
        for x, w in zip(_GL_NODES, _GL_WEIGHTS, strict=True):
            t = mid + half * x
            y = r * (1.0 - math.cos(t))
            da = 2.0 * r * r * math.sin(t) ** 2 * half * w
            f = concrete_stress(top - kappa * y, fck) * da
            force += f
            moment += f * y
    if force <= 0.0:
        return 0.0, 0.0
    return force, moment / force

def bar_stress(strain: float, fck: float, fy: float) -> float:
    """Net stress in a bar, N/mm2, compression positive: steel stress less the concrete it displaces."""
    steel = math.copysign(is456.steel_design_stress(strain, fy), strain)
    return steel - concrete_stress(strain, fck) if strain > 0.0 else steel


def section_state(shape: Shape, layers: list[Layer], fck: float, fy: float, xu: float) -> SectionState:
    """Axial force and moment about mid-depth for a neutral-axis depth."""
    depth = shape.depth
    force, yc = shape.concrete(xu, fck)
    p = force
    m = force * (depth / 2.0 - yc)
    for layer in layers:
        f = layer.area * bar_stress(strain_at(layer.y, xu, depth), fck, fy)
        p += f
        m += f * (depth / 2.0 - layer.y)
    return SectionState(xu, p, m)


def section_squash(shape: Shape, layers: list[Layer], fck: float, fy: float) -> float:
    """Axial capacity by strain compatibility at uniform strain 0.002 (no bending), N."""
    return section_state(shape, layers, fck, fy, math.inf).p


_XU_MIN_RATIO = 1e-6
_XU_MAX_RATIO = 1e4  # beyond this the strain is uniform to within the precision that matters


def section_at_axial_load(shape: Shape, layers: list[Layer], fck: float, fy: float, p: float) -> SectionState | None:
    """Moment of resistance at a given axial load (N), found by bisection on the neutral-axis depth.

    Returns None when the load exceeds the squash load or lies below the tension capacity.
    """
    depth = shape.depth
    lo, hi = _XU_MIN_RATIO * depth, depth
    s_lo = section_state(shape, layers, fck, fy, lo)
    if p < s_lo.p:
        return None
    s_hi = section_state(shape, layers, fck, fy, hi)
    while s_hi.p < p:
        if hi >= _XU_MAX_RATIO * depth:
            p0 = section_squash(shape, layers, fck, fy)
            if p > p0 * (1.0 + 1e-12):
                return None
            return section_state(shape, layers, fck, fy, math.inf)
        lo, hi = hi, min(hi * 2.0, _XU_MAX_RATIO * depth)
        s_hi = section_state(shape, layers, fck, fy, hi)
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        s_mid = section_state(shape, layers, fck, fy, mid)
        if s_mid.p < p:
            lo = mid
        else:
            hi = mid
        if hi - lo <= 1e-10 * depth:
            break
    return section_state(shape, layers, fck, fy, 0.5 * (lo + hi))


def section_balanced(shape: Shape, layers: list[Layer], fck: float, fy: float) -> SectionState:
    """Balanced failure: concrete at 0.0035 as the extreme tension bar reaches the strain of Cl. 38.1(f).

    The neutral-axis depth is the limiting value xu,max of Cl. 38.1(f), measured to the extreme
    tension bar. Its axial force is Pb of Cl. 39.7.1.1.
    """
    d = max(layer.y for layer in layers)
    return section_state(shape, layers, fck, fy, is456.xu_max_ratio(fy) * d)


def section_interaction_curve(shape: Shape, layers: list[Layer], fck: float, fy: float, points: int = 36) -> list[tuple[float, float]]:
    """(M, P) pairs from pure bending to the squash load, compression only, sorted by P. N mm and N."""
    depth = shape.depth
    out: list[tuple[float, float]] = []
    pure = section_at_axial_load(shape, layers, fck, fy, 0.0)
    if pure is not None:
        out.append((pure.m, 0.0))
    for i in range(points):
        # neutral-axis depths spread from shallow to deep, then the uniform-strain end
        xu = depth * 0.04 * (400.0 ** (i / (points - 1)))
        s = section_state(shape, layers, fck, fy, xu)
        if s.p > 0.0:
            out.append((s.m, s.p))
    end = section_state(shape, layers, fck, fy, math.inf)  # zero moment only when the bars are symmetric
    out.append((end.m, end.p))
    out.sort(key=lambda mp: mp[1])
    return out


# The rectangle, by its width and depth: the functions the beam, column and footing engines call.

def state(width: float, depth: float, layers: list[Layer], fck: float, fy: float, xu: float) -> SectionState:
    """Axial force and moment about mid-depth for a neutral-axis depth."""
    return section_state(Rectangle(width, depth), layers, fck, fy, xu)


def squash_load(width: float, depth: float, layers: list[Layer], fck: float, fy: float) -> float:
    """Axial capacity by strain compatibility at uniform strain 0.002 (no bending), N."""
    return section_squash(Rectangle(width, depth), layers, fck, fy)


def at_axial_load(width: float, depth: float, layers: list[Layer], fck: float, fy: float, p: float) -> SectionState | None:
    """Moment of resistance at a given axial load (N); None outside the section's range."""
    return section_at_axial_load(Rectangle(width, depth), layers, fck, fy, p)


def balanced(width: float, depth: float, layers: list[Layer], fck: float, fy: float) -> SectionState:
    """Balanced failure (Cl. 38.1(f), 39.7.1.1)."""
    return section_balanced(Rectangle(width, depth), layers, fck, fy)


def interaction_curve(width: float, depth: float, layers: list[Layer], fck: float, fy: float, points: int = 36) -> list[tuple[float, float]]:
    """(M, P) pairs from pure bending to the squash load, compression only, sorted by P. N mm and N."""
    return section_interaction_curve(Rectangle(width, depth), layers, fck, fy, points)
