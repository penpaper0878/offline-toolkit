"""Earthwork by hand, for the hand checks of the footings, the pile caps and the retaining walls (EST-007, EST-011;
interpretations 121 and 214).

The engines integrate the dug area over the depth by Simpson's rule between the depths where the union of the pits changes
form, the union's area from axis-aligned boxes (app/modules/structural/domain/earthwork.py). Here, another way:

  * one rectangular pit, a x b at its bottom, h deep, its sides sloping s horizontal to 1 vertical: the prismoid in closed form

        V = h a b + s h^2 (a + b) + 4/3 s^2 h^3;

  * a pit whose plan's area at a widening d is a known quadratic in d (a convex plan with mitred corners): the integral of that
    quadratic over the depth, by Simpson's rule on one interval, which is exact for a quadratic;
  * pits and trenches that meet: inclusion and exclusion over the subsets of the rectangles. Each subset's common part is a
    rectangle whose sides all move with the depth at the same rate s, so its area is the product of two linear lengths, nil
    past the depth where either vanishes; integrated exactly piece by piece.

The inputs read here are the design's: the levelling course's thickness t and its margin m (no margin without a course), the
working space w all round and the side slope s.
"""

from __future__ import annotations

from collections.abc import Callable
from itertools import combinations

Rect = tuple[float, float, float, float, float]  # x0, x1, y0, y1 (mm), the depth of its bottom below the ground (mm)


def dig(s: dict) -> tuple[float, float, float, float]:
    """t, m, w and the slope from a hand check's inputs; the defaults are interpretation 121's 75 mm course, 150 mm beyond."""
    t = float(s.get("pcc_thickness_mm", 75.0))
    m = float(s.get("pcc_margin_mm", 150.0)) if t > 0 else 0.0
    return t, m, float(s.get("working_space_mm", 0.0)), float(s.get("side_slope", 0.0))


def prismoid(a: float, b: float, h: float, slope: float) -> float:
    """A rectangular pit a x b at its bottom, h deep, its sides sloping ``slope`` to 1 (mm3)."""
    return h * a * b + slope * h * h * (a + b) + 4.0 / 3.0 * slope * slope * h ** 3


def quadratic_pit(area_at: Callable[[float], float], d0: float, h: float, slope: float) -> float:
    """A pit h deep whose area at its bottom is area_at(d0), widening by ``slope`` per unit of height (mm3); exact when
    area_at is a quadratic."""
    return h / 6.0 * (area_at(d0) + 4.0 * area_at(d0 + slope * h / 2.0) + area_at(d0 + slope * h))


def _piece(lx0: float, ly0: float, rate: float, y0: float, y1: float) -> float:
    """The integral over y0..y1 of max(lx0 - rate y, 0) max(ly0 - rate y, 0)."""
    ends = [y0, y1] + [z for z in ((lx0 / rate, ly0 / rate) if rate > 0 else ()) if y0 < z < y1]
    total = 0.0
    for a, b in zip(sorted(ends), sorted(ends)[1:], strict=False):
        def f(y: float) -> float:
            return max(lx0 - rate * y, 0.0) * max(ly0 - rate * y, 0.0)
        total += (b - a) / 6.0 * (f(a) + 4.0 * f((a + b) / 2.0) + f(b))  # one quadratic on each piece
    return total


def union_of_rectangles(parts: list[Rect], w: float, slope: float) -> float:
    """The volume dug for rectangular pits and trenches, each widened by w at its bottom and by ``slope`` per unit of height
    above it, the ground they share dug once (mm3)."""
    total = 0.0
    for k in range(1, len(parts) + 1):
        for group in combinations(parts, k):
            deep = min(p[4] for p in group)
            # at the ground (y = 0) each part reaches w + slope * bottom beyond its plan; every side moves in at the slope's rate
            x0 = max(p[0] - w - slope * p[4] for p in group)
            x1 = min(p[1] + w + slope * p[4] for p in group)
            y0 = max(p[2] - w - slope * p[4] for p in group)
            y1 = min(p[3] + w + slope * p[4] for p in group)
            total += (-1) ** (k + 1) * _piece(x1 - x0, y1 - y0, 2.0 * slope, 0.0, deep)
    return total
