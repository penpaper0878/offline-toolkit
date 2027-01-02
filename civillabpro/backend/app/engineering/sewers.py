"""Gravity sewers: a circular pipe running part full, by Manning's formula, and the slopes that give a flow its depth or its velocity.

A sewer of bore D with its water at a depth d above the invert, a depth ratio y = d / D, runs in the segment of the circle below the
chord at the water's surface. With theta = 2 arccos(1 - 2 y), the angle the surface subtends at the centre:
* the wet area A = D^2 (theta - sin theta) / 8, a fraction a = (theta - sin theta) / (2 pi) of the bore's;
* the wet perimeter P = D theta / 2, and the hydraulic radius R = A / P = (D / 4)(1 - sin theta / theta), a fraction
  r = 1 - sin theta / theta of the full bore's, D / 4;
* by Manning's formula, V = R^(2/3) S^(1/2) / n with n the same at every depth, the velocity a fraction r^(2/3) of the full bore's
  and the discharge a fraction a r^(2/3).
The discharge is greatest a little below the crown, at a depth ratio of about 0.938, some 1.076 times the full bore's; a sewer is
designed to run well below it at its peak (0.8 of its bore). Along the rising branch below that depth the velocity and the discharge
both grow with the depth, so a flow's depth and velocity at a slope are found by inverting a ratio, and the slope that gives a flow
a depth, or a velocity, in closed form.

SI units: metres, seconds, cubic metres a second.

Pure Python: no framework imports are allowed in ``app.engineering``.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass


def full_bore(d: float, s: float, n: float) -> tuple[float, float]:
    """The velocity and discharge of a bore d running full at a slope s, by Manning: V_f = (D / 4)^(2/3) S^(1/2) / n, and
    Q_f = V_f pi D^2 / 4."""
    v = (d / 4.0) ** (2.0 / 3.0) * math.sqrt(s) / n
    return v, v * math.pi * d * d / 4.0


def central_angle(y: float) -> float:
    """The angle the water's surface subtends at the centre at a depth ratio y, theta = 2 arccos(1 - 2 y), radians."""
    return 2.0 * math.acos(max(-1.0, min(1.0, 1.0 - 2.0 * y)))


def ratios(y: float) -> tuple[float, float]:
    """The wet area and the hydraulic radius at a depth ratio y as fractions of the full bore's: a = (theta - sin theta) / (2 pi)
    and r = 1 - sin theta / theta; both nought in a dry pipe."""
    t = central_angle(y) if y > 0.0 else 0.0
    if t <= 0.0:  # dry, or a depth so small its angle rounds to nought
        return 0.0, 0.0
    return (t - math.sin(t)) / (2.0 * math.pi), 1.0 - math.sin(t) / t


def velocity_ratio(y: float) -> float:
    """V / V_f = r^(2/3) at a depth ratio y."""
    return ratios(y)[1] ** (2.0 / 3.0)


def discharge_ratio(y: float) -> float:
    """Q / Q_f = a r^(2/3) at a depth ratio y."""
    a, r = ratios(y)
    return a * r ** (2.0 / 3.0)


def _increasing_root(f: Callable[[float], float], target: float, hi: float) -> float:
    """The x in [0, hi] at which an increasing f reaches the target, by bisection to the last bit."""
    lo = 0.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mid in (lo, hi):
            break
        if f(mid) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _peak() -> float:
    """The depth ratio of the greatest discharge, by golden section on (0.5, 1)."""
    g = (math.sqrt(5.0) - 1.0) / 2.0
    lo, hi = 0.5, 1.0
    for _ in range(200):
        a, b = hi - g * (hi - lo), lo + g * (hi - lo)
        if discharge_ratio(a) < discharge_ratio(b):
            lo = a
        else:
            hi = b
        if hi - lo < 1e-15:
            break
    return 0.5 * (lo + hi)


Y_PEAK = _peak()  # about 0.9382
Q_PEAK = discharge_ratio(Y_PEAK)  # about 1.0757


def depth_for_discharge(q_ratio: float) -> float:
    """The depth ratio at which a sewer carries the fraction q_ratio of its full bore's discharge, on the rising branch (at most
    Y_PEAK); ValueError beyond Q_PEAK, which no depth carries."""
    if q_ratio < 0.0 or q_ratio > Q_PEAK * (1.0 + 1e-12):
        raise ValueError(f"No depth carries {q_ratio:.4f} of the full bore's discharge: at most {Q_PEAK:.4f}.")
    return _increasing_root(discharge_ratio, q_ratio, Y_PEAK)


def depth_for_area(a_ratio: float) -> float:
    """The depth ratio whose wet area is the fraction a_ratio (nought to one) of the bore's."""
    if a_ratio < 0.0 or a_ratio > 1.0:
        raise ValueError(f"A wet area of {a_ratio:.4f} of the bore's is not a depth.")
    return _increasing_root(lambda y: ratios(y)[0], a_ratio, 1.0)


@dataclass(frozen=True)
class Flow:
    """A flow in a sewer at a slope: its depth ratio, its velocity (m/s) and its share of the full bore's discharge."""

    y: float
    v: float
    q_ratio: float


def flow(q: float, d: float, s: float, n: float) -> Flow | None:
    """A flow q (m3/s) in a bore d at a slope s: the depth ratio that carries it and its velocity, V = V_f r^(2/3); None where q is
    more than the bore carries at that slope at any depth (it would surcharge)."""
    v_f, q_f = full_bore(d, s, n)
    share = q / q_f
    if share > Q_PEAK:
        return None
    y = depth_for_discharge(share)
    return Flow(y, v_f * velocity_ratio(y), share)


def slope_for_depth(q: float, d: float, n: float, y: float) -> float:
    """The slope at which a flow q fills a bore d to the depth ratio y. The discharge at a depth is Q_f a r^(2/3), Q_f growing with
    S^(1/2), so S = [q n / ((D / 4)^(2/3) (pi D^2 / 4) a r^(2/3))]^2."""
    k = (d / 4.0) ** (2.0 / 3.0) * (math.pi * d * d / 4.0) * discharge_ratio(y) / n  # the discharge at a slope of one
    return (q / k) ** 2


def slope_at_velocity(q: float, d: float, n: float, v: float) -> float | None:
    """The slope at which a flow q in a bore d runs at the velocity v: the wet area it then needs, A = q / v, gives the depth ratio
    and the hydraulic radius R, and Manning the slope, S = (v n / R^(2/3))^2. Steeper, the flow runs faster; flatter, slower. None
    where that area is more than the wet area at the greatest discharge: at every depth a gravity flow of q is faster than v."""
    if q <= 0.0 or v <= 0.0:
        raise ValueError("A slope for a velocity needs a flow and a velocity.")
    share = q / (v * math.pi * d * d / 4.0)
    if share > ratios(Y_PEAK)[0]:
        return None
    y = depth_for_area(share)
    r = ratios(y)[1]
    return (v * n / (d / 4.0 * r) ** (2.0 / 3.0)) ** 2
