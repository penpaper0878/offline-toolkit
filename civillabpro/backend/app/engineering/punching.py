"""Punching shear with a moment transferred by eccentric shear: IS 456:2000 Cl. 31.3.3 and 31.6.2.2.

A critical section for punching is the outline at d/2 from the column faces (Cl. 31.6.1), less any part that would lie
outside the slab or footing. Here it is a set of straight pieces parallel to the axes, each a vertical face of depth d.

Where a moment passes between the column and the slab, Cl. 31.3.3 sends the fraction

    alpha = 1 / (1 + (2/3) sqrt(a1 / a2))

of it through flexure, a1 being the overall dimension of the critical section in the direction of the moment's span and
a2 the one across it. Cl. 31.6.2.2 sends the rest, (1 - alpha), through shear on the critical section, varying linearly
about its centroid. The code gives no expression for the section's property. The one used is the J_c of ACI 318, summed
piece by piece (interpretation 133 in docs/CODE_REGISTER.md):

* a piece along the direction of the moment, from u1 to u2 measured from the centroid, gives d (u2^3 - u1^3)/3 + l d^3/12;
* a piece across it, at u from the centroid, gives l d u^2.

For a closed rectangle a1 x a2 this is d a1^3/6 + a1 d^3/6 + d a2 a1^2/2. The stresses of the moments in the two planes are
added at their greatest, as they meet at a corner of a rectangle.

Pure Python, no framework imports.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

Axis = Literal["x", "y"]


@dataclass(frozen=True)
class Piece:
    """A straight piece of a critical section, parallel to x or to y; coordinates in mm."""

    x1: float
    y1: float
    x2: float
    y2: float

    def __post_init__(self) -> None:
        if abs(self.x1 - self.x2) > 1e-9 and abs(self.y1 - self.y2) > 1e-9:
            raise ValueError("a piece of a critical section runs along x or along y")

    @property
    def length(self) -> float:
        return abs(self.x2 - self.x1) + abs(self.y2 - self.y1)


def rectangle(x_lo: float, x_hi: float, y_lo: float, y_hi: float) -> tuple[Piece, ...]:
    """The four sides of a closed rectangular critical section."""
    return (Piece(x_lo, y_lo, x_hi, y_lo), Piece(x_hi, y_lo, x_hi, y_hi), Piece(x_hi, y_hi, x_lo, y_hi), Piece(x_lo, y_hi, x_lo, y_lo))


def alpha(a1: float, a2: float) -> float:
    """Cl. 31.3.3: the fraction of an unbalanced moment transferred by flexure."""
    return 1.0 / (1.0 + (2.0 / 3.0) * math.sqrt(a1 / a2))


@dataclass(frozen=True)
class Section:
    """A critical section: its pieces and the effective depth d (mm)."""

    pieces: tuple[Piece, ...]
    d: float

    @property
    def length(self) -> float:
        """b_0, mm."""
        return sum(p.length for p in self.pieces if p.length > 0)

    @property
    def area(self) -> float:
        """b_0 d, mm2."""
        return self.length * self.d

    def centroid(self, axis: Axis) -> float:
        """The coordinate of the centroid of the section's faces along an axis."""
        b0 = self.length
        if b0 <= 0:
            return 0.0
        if axis == "x":
            return sum(p.length * (p.x1 + p.x2) / 2 for p in self.pieces) / b0
        return sum(p.length * (p.y1 + p.y2) / 2 for p in self.pieces) / b0

    def extent(self, axis: Axis) -> float:
        """The section's overall dimension along an axis, mm."""
        cs = [c for p in self.pieces if p.length > 0 for c in ((p.x1, p.x2) if axis == "x" else (p.y1, p.y2))]
        return max(cs) - min(cs) if cs else 0.0

    def j(self, axis: Axis) -> float:
        """J_c (mm4) for shear varying linearly along an axis, about the centroid."""
        c, d, total = self.centroid(axis), self.d, 0.0
        for p in self.pieces:
            if p.length <= 0:
                continue
            along = abs(p.y1 - p.y2) < 1e-9 if axis == "x" else abs(p.x1 - p.x2) < 1e-9
            a, b = ((p.x1, p.x2) if axis == "x" else (p.y1, p.y2))
            if along:
                u1, u2 = sorted((a - c, b - c))
                total += d * (u2 ** 3 - u1 ** 3) / 3.0 + p.length * d ** 3 / 12.0
            else:
                total += p.length * d * (a - c) ** 2
        return total

    def reach(self, axis: Axis, sign: float) -> float:
        """The distance from the centroid to the extreme fibre on the side a moment of this sign loads (mm)."""
        c = self.centroid(axis)
        us = [(v - c) * (1.0 if sign >= 0 else -1.0) for p in self.pieces if p.length > 0
              for v in ((p.x1, p.x2) if axis == "x" else (p.y1, p.y2))]
        return max(max(us), 0.0) if us else 0.0


@dataclass(frozen=True)
class Transfer:
    """The share of one unbalanced moment carried by shear on a section, and the stress it adds."""

    axis: Axis
    m: float  # N mm, signed: positive loads the +axis side
    a1: float  # mm, the section along the moment's span
    a2: float  # mm, the section across it
    alpha: float  # by flexure, Cl. 31.3.3
    gamma: float  # 1 - alpha, by shear, Cl. 31.6.2.2
    j: float  # mm4
    c: float  # mm
    tau: float  # N/mm2


def transfer(section: Section, axis: Axis, m_nmm: float) -> Transfer:
    """The stress that the shear share of an unbalanced moment adds at the section's extreme fibre."""
    other: Axis = "y" if axis == "x" else "x"
    a1, a2 = section.extent(axis), section.extent(other)
    al = alpha(a1, a2) if a1 > 0 and a2 > 0 else 1.0
    j, c = section.j(axis), section.reach(axis, m_nmm)
    tau = (1.0 - al) * abs(m_nmm) * c / j if j > 0 and m_nmm else 0.0
    return Transfer(axis, m_nmm, a1, a2, al, 1.0 - al, j, c, tau)


def stress(section: Section, v_n: float, m_x_nmm: float = 0.0, m_y_nmm: float = 0.0) -> tuple[float, Transfer, Transfer]:
    """The greatest shear stress on the section (N/mm2): V / (b_0 d), plus the stresses of the moments' shear shares at their
    greatest (Cl. 31.6.2.2). ``m_x`` varies the stress along x, ``m_y`` along y."""
    tx, ty = transfer(section, "x", m_x_nmm), transfer(section, "y", m_y_nmm)
    direct = v_n / section.area if section.area > 0 else math.inf
    return direct + tx.tau + ty.tau, tx, ty
