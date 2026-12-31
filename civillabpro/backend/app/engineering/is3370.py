"""Concrete structures retaining a liquid, to IS 3370: a wall's or a floor's section in flexure with direct tension at the limit
state of collapse (IS 456's assumptions) and of serviceability (the width of its cracks), and the least steel of its surface zones.

* Collapse (``tension_steel``): the tension acts at the mid-depth with the moment. Where their resultant lies outside the bars (a
  large eccentricity) the section is designed for the moment about the bars in tension by IS 456 Annex G-1.1(b) and the tension is
  added at 0.87 f_y; where it lies between them, both faces are in tension and share it by statics (interpretation 297).
* Serviceability (``cracked``, ``crack_width``): the elastic cracked section under the moment and the tension, the concrete's tension
  neglected: the neutral axis from the ratio of the moment to the tension, or the whole section in tension. In flexure IS 456 Annex
  F's width with the stiffening of the concrete between the cracks eps_2 = b (h - x)(a' - x) / [3 E_s A_s (d - x)] for a width of
  0.2 mm and 1.5 times it for 0.1 mm; with the whole section in tension W = 3 a_cr eps_m, eps_2 = 2 b h / (3 E_s A_s) for 0.2 mm and
  b h / (E_s A_s) for 0.1 mm, A_s all the bars: IS 3370 (Part 2)'s method, as commonly published (interpretation 298).
* The least steel (``surface_zones``, ``least_steel``): in each surface zone and each direction 0.35 per cent of the zone for deformed
  bars, 0.24 per cent where no dimension of the structure exceeds 15 m; a zone is half the thickness, not more than 250 mm, and the
  bottom zone of a slab on the ground 100 mm, as commonly published (interpretation 299).

The section's breadth b, its faces "near" (the face whose cracks or steel are worked) and "far"; a layer's depth is from the far
face. Units N and mm: moments in N mm and tensions in N on the breadth b. Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from app.engineering import is456

PART1 = "IS 3370 (Part 1):2009"
PART2 = "IS 3370 (Part 2):2009"
PART4 = "IS 3370 (Part 4):1967"
ES = is456.ES
LEAST_GRADE = 30  # M 30 the leanest reinforced concrete retaining a liquid, as commonly published
LEAST_COVER = 45.0  # mm to any bar, as commonly published
STEEL_STRESS = 0.8  # the bars' stress in service not above 0.8 f_y, where the crack widths' expressions hold (as commonly applied)
SMALL_TANK = 15.0  # m: no dimension greater, the least steel is the lower ratio
GROUND_ZONE = 100.0  # mm, the bottom surface zone of a slab on the ground
DEEPEST_ZONE = 250.0  # mm


@dataclass(frozen=True)
class Layer:
    """Bars across the breadth: their area (mm2) and their centre's depth from the far face (mm)."""

    area: float
    depth: float


@dataclass(frozen=True)
class Cracked:
    """The elastic cracked section: a neutral axis within it ("flexure", x its depth from the far face), the whole section in tension
    ("tension"), or the near face in compression ("compression", no crack there); the strains at the two faces and the stress in the
    near face's bars (tension positive)."""

    kind: Literal["flexure", "tension", "compression"]
    x: float
    eps_near: float
    eps_far: float
    fs: float


def _steel_only(b: float, h: float, near: Layer, far: Layer, moment: float, tension: float) -> tuple[float, float]:
    """The strain plane e0 + k z (z from the far face) of the bars alone carrying the tension and the moment about the mid-depth."""
    sn, sf = ES * near.area, ES * far.area
    an, af = near.depth - h / 2.0, far.depth - h / 2.0
    a11, a12 = sn + sf, sn * near.depth + sf * far.depth
    a21, a22 = sn * an + sf * af, sn * near.depth * an + sf * far.depth * af
    det = a11 * a22 - a12 * a21
    e0 = (tension * a22 - a12 * moment) / det
    k = (a11 * moment - a21 * tension) / det
    return e0, k


def cracked(b: float, h: float, near: Layer, far: Layer, m: float, moment: float, tension: float) -> Cracked:
    """The elastic cracked section under a moment (positive puts the near face in tension) and a tension (not negative) at the
    mid-depth, the concrete's tension neglected, m = E_s / E_c; the bars in compression displace their area of concrete."""
    if near.area <= 0 or far.area <= 0 or not 0 < far.depth < near.depth < h:
        raise ValueError("A section needs bars at both faces, the near face's below the far face's.")
    if tension < 0:
        raise ValueError("The tension cannot be negative: a compression is not worked.")
    ec = ES / m

    def f_n(x: float) -> float:
        mf = m - 1.0 if far.depth < x else m
        return -b * x * x / 2.0 + m * near.area * (near.depth - x) + mf * far.area * (far.depth - x)

    def f_m(x: float) -> float:
        mf = m - 1.0 if far.depth < x else m
        return (-b * x * x / 2.0 * (x / 3.0 - h / 2.0) + m * near.area * (near.depth - x) * (near.depth - h / 2.0)
                + mf * far.area * (far.depth - x) * (far.depth - h / 2.0))

    if moment > 0 and (tension == 0 or moment / tension > f_m(0.0) / f_n(0.0)):
        lo, hi = 0.0, near.depth  # the neutral axis of pure flexure, where f_n changes sign
        for _ in range(100):
            mid = (lo + hi) / 2.0
            lo, hi = (mid, hi) if f_n(mid) > 0 else (lo, mid)
        x0 = (lo + hi) / 2.0
        if tension > 0:  # between the far face and x0: N f_M - M f_N rises through nought
            lo, hi = 0.0, x0
            for _ in range(100):
                mid = (lo + hi) / 2.0
                lo, hi = (mid, hi) if tension * f_m(mid) - moment * f_n(mid) < 0 else (lo, mid)
            x = (lo + hi) / 2.0
        else:
            x = x0
        kappa = moment / (ec * f_m(x))  # the internal moment about the mid-depth equals the moment applied
        return Cracked("flexure", x, kappa * (h - x), -kappa * x, ES * kappa * (near.depth - x))
    if tension == 0:  # a moment putting the near face in compression, or nothing
        return Cracked("compression", 0.0, 0.0, 0.0, 0.0)
    e0, k = _steel_only(b, h, near, far, moment, tension)
    if e0 + k * h < 0:  # the tension's resultant towards the far face's bars: the near face in compression
        return Cracked("compression", 0.0, 0.0, 0.0, 0.0)
    return Cracked("tension", 0.0, e0 + k * h, e0, ES * (e0 + k * near.depth))


def a_cr(spacing: float, cover: float, dia: float) -> float:
    """IS 456 Annex F: the distance from the surface midway between two bars to the nearest bar's surface,
    sqrt((s/2)^2 + (c + phi/2)^2) - phi/2, c the cover to the bars."""
    return math.hypot(spacing / 2.0, cover + dia / 2.0) - dia / 2.0


@dataclass(frozen=True)
class Width:
    width: float  # mm
    kind: Literal["flexure", "tension", "compression"]
    x: float
    eps1: float  # the strain at the near face, the concrete's tension neglected
    eps2: float  # the stiffening of the concrete between the cracks
    fs: float  # N/mm2 in the near face's bars


def crack_width(b: float, h: float, near: Layer, far: Layer, m: float, moment: float, tension: float, acr: float, c_min: float,
                limit: float) -> Width:
    """The width of the cracks at the near face (interpretation 298): in flexure W = 3 a_cr eps_m / [1 + 2 (a_cr - C_min)/(h - x)]
    with eps_2 = k b (h - x)^2 / [3 E_s A_s (d - x)] at the surface (a' = h), k = 1 for a limit of 0.2 mm and 1.5 for 0.1 mm; with
    the whole section in tension W = 3 a_cr eps_m, eps_2 = 2 b h / (3 E_s A_s) for 0.2 mm and b h / (E_s A_s) for 0.1 mm; nought where
    eps_m is not positive or the face is in compression."""
    cs = cracked(b, h, near, far, m, moment, tension)
    tight = limit < 0.15
    if cs.kind == "compression":
        return Width(0.0, cs.kind, 0.0, cs.eps_near, 0.0, cs.fs)
    if cs.kind == "flexure":
        x = cs.x
        eps2 = (1.5 if tight else 1.0) * b * (h - x) * (h - x) / (3.0 * ES * near.area * (near.depth - x))
        eps_m = cs.eps_near - eps2
        w = 3.0 * acr * eps_m / (1.0 + 2.0 * (acr - c_min) / (h - x)) if eps_m > 0 else 0.0
        return Width(w, cs.kind, x, cs.eps_near, eps2, cs.fs)
    eps2 = (1.0 if tight else 2.0 / 3.0) * b * h / (ES * (near.area + far.area))
    eps_m = cs.eps_near - eps2
    return Width(3.0 * acr * eps_m if eps_m > 0 else 0.0, cs.kind, 0.0, cs.eps_near, eps2, cs.fs)


@dataclass(frozen=True)
class Steel:
    area: float  # mm2 on the breadth, the near face's; infinite where the section is too thin
    kind: Literal["large", "small"]  # the eccentricity: a compression zone at the far face, or both faces in tension
    m_s: float  # the moment about the near face's bars, N mm (large eccentricity)
    m_lim: float  # IS 456 Annex G-1.1(c)'s limiting moment, N mm


def tension_steel(b: float, h: float, d: float, d_far: float, fck: float, fy: float, mu: float, nu: float) -> Steel:
    """The near face's steel for a factored moment mu (positive puts the near face in tension) and a factored tension nu at the
    mid-depth (interpretation 297). M_s = M_u - N_u (d - h/2) about the near bars: where positive, a compression zone at the far face,
    A = A_1(M_s) + N_u / (0.87 f_y), A_1 by Annex G-1.1(b), infinite above M_u,lim; otherwise both faces in tension, the near face's
    share T = [M_u + N_u (h/2 - d')] / (d - d') at 0.87 f_y, d' the far bars' depth."""
    if nu < 0:
        raise ValueError("The tension cannot be negative: a compression is not worked.")
    m_s = mu - nu * (d - h / 2.0)
    m_lim = is456.limiting_moment(fck, fy, b, d)
    if m_s > 0:
        if m_s > m_lim:
            return Steel(math.inf, "large", m_s, m_lim)
        r = 4.6 * m_s / (fck * b * d * d)
        a1 = 0.5 * fck / fy * (1.0 - math.sqrt(max(0.0, 1.0 - r))) * b * d
        return Steel(a1 + nu / (0.87 * fy), "large", m_s, m_lim)
    t = (mu + nu * (h / 2.0 - d_far)) / (d - d_far)
    return Steel(max(t, 0.0) / (0.87 * fy), "small", m_s, m_lim)


def surface_zones(h: float, on_ground: bool = False) -> tuple[float, float]:
    """The surface zones of a section h thick (interpretation 299): each half the thickness, not more than 250 mm; a slab on the
    ground's bottom zone 100 mm (not more than half). Returns (the top or near face's, the bottom or far face's)."""
    zone = min(h / 2.0, DEEPEST_ZONE)
    return zone, (min(GROUND_ZONE, h / 2.0) if on_ground else zone)


def least_ratio(fy: float, small: bool) -> float:
    """The least steel in a surface zone, each direction, as commonly published for IS 3370 (Part 2): deformed bars 0.35 per cent
    (0.24 where no dimension exceeds 15 m), plain bars 0.64 (0.40)."""
    if fy <= 250:
        return 0.0040 if small else 0.0064
    return 0.0024 if small else 0.0035


def least_steel(zone: float, fy: float, small: bool, b: float = 1000.0) -> float:
    """mm2 on the breadth b in one surface zone and one direction."""
    return least_ratio(fy, small) * zone * b


def long_term_ratio(fck: float) -> float:
    """m = E_s / (E_c / 2): the concrete's modulus halved for its creep under the lasting load, E_c = 5000 sqrt(f_ck) (IS 456
    Cl. 6.2.3.1), as commonly taken for the crack widths of liquid-retaining structures (interpretation 298)."""
    return ES / (5000.0 * math.sqrt(fck) / 2.0)
