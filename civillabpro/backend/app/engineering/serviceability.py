"""Deflection and crack width by calculation, IS 456:2000 Annex C and Annex F.

Pure: lengths in mm, forces in N, moments in N mm, stresses in N/mm2; the deflections of a
continuous span with its support moments (``span_deflection`` and its kin) in m, kN and kN m,
returning E I times the deflection or slope.

* Annex C-2: the short-term deflection with the effective moment of inertia
  I_eff = I_r / [1.2 - (M_r/M)(z/d)(1 - x/d)(b_w/b)], within I_r and I_gr; for a
  continuous span, I_r, I_gr and M_r weighted between the supports and the middle,
  X_e = k_1 (X_1 + X_2)/2 + (1 - k_1) X_0, k_1 by Table 25.
* Annex C-3: the deflection from shrinkage, a_cs = k_3 psi_cs l^2.
* Annex C-4: the deflection from creep, the difference between the deflection
  under the permanent load with E_ce = E_c / (1 + theta) and with E_c.
* Annex F-1: the surface crack width of a flexural member,
  W_cr = 3 a_cr eps_m / [1 + 2 (a_cr - C_min)/(h - x)].

The cracked section is elastic: the concrete in tension is ignored, the steel
in compression displaces concrete ((m - 1) A_sc), and the steel in tension is
m A_st (interpretation 216).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from app.engineering.is456 import ES  # Cl. 5.6.3

__all__ = ["ES"]
SHRINKAGE_STRAIN = 0.0003  # Cl. 6.2.4.1, in the absence of test data
CREEP_COEFFICIENT = {7: 2.2, 28: 1.6, 365: 1.1}  # Cl. 6.2.5.1, by age at loading in days
K3 = {"cantilever": 0.5, "simply_supported": 0.125, "one_end_continuous": 0.086, "both_ends_continuous": 0.063}  # Annex C-3.1
K_UDL = {"simply_supported": 5.0 / 48.0, "cantilever": 1.0 / 4.0}  # a = K M l^2 / (E I) under a uniform load
# Annex C-2, Table 25: (k_2, k_1), k_2 = (M_1 + M_2) / (M_F1 + M_F2); k_1 = 0 at 0.5 or less, 1.0 at 1.4 or more
K1_TABLE = ((0.5, 0.0), (0.6, 0.03), (0.7, 0.08), (0.8, 0.16), (0.9, 0.30), (1.0, 0.50), (1.1, 0.73), (1.2, 0.91), (1.3, 0.97), (1.4, 1.0))

Governs = Literal["formula", "I_r", "I_gr"]


def ec_short(fck: float) -> float:
    """Short-term static modulus of elasticity, Cl. 6.2.3.1: E_c = 5000 sqrt(f_ck)."""
    return 5000.0 * math.sqrt(fck)


def flexural_strength(fck: float) -> float:
    """Modulus of rupture, Cl. 6.2.2: f_cr = 0.7 sqrt(f_ck)."""
    return 0.7 * math.sqrt(fck)


@dataclass(frozen=True)
class Gross:
    area: float  # mm2
    y_flange: float  # depth of the centroid from the face with the flange (the top of a rectangle), mm
    i_gr: float  # mm4, about the centroid, reinforcement neglected
    y_t: float  # centroid to the extreme fibre in tension, mm


def gross_section(bw: float, D: float, bf: float, df: float, flange_in_compression: bool) -> Gross:
    """The gross concrete section of a rectangle (bf = bw, df = 0) or a T or L, reinforcement neglected (Annex C-2)."""
    over = max(bf - bw, 0.0) if df > 0 else 0.0
    area = bw * D + over * df
    y = (bw * D * D / 2.0 + over * df * df / 2.0) / area
    i = bw * D ** 3 / 12.0 + bw * D * (D / 2.0 - y) ** 2 + over * df ** 3 / 12.0 + over * df * (y - df / 2.0) ** 2
    return Gross(area, y, i, D - y if flange_in_compression else y)


def cracking_moment(fcr: float, i_gr: float, y_t: float) -> float:
    """Annex C-2: M_r = f_cr I_gr / y_t (N mm)."""
    return fcr * i_gr / y_t


@dataclass(frozen=True)
class Cracked:
    x: float  # neutral-axis depth from the compression face, mm
    i_r: float  # mm4, in units of the concrete (steel transformed by m)
    z: float  # lever arm, mm
    flange_only: bool  # the compressed concrete lies within the flange (always so for a rectangle)
    asc_compressed: bool  # the other-face steel is on the compression side of the axis


def cracked_section(bc: float, bw: float, df: float, d: float, ast: float, asc: float, d_c: float, m: float) -> Cracked:
    """The elastic cracked section: x from the first moments of area about the axis, then I_r and z.

    ``bc`` is the breadth of the compression face (the flange's when it is in compression),
    ``df`` the flange thickness on the compression side (0 for a rectangle or a flange in tension).
    The first moment is continuous and rises with x, so exactly one case is consistent.
    """
    over = max(bc - bw, 0.0) if df > 0 else 0.0
    for flange_only in (True, False):
        if not flange_only and over == 0.0:
            continue
        for compressed in (True, False):
            k = (m - 1.0) if compressed else m
            if flange_only:
                a2, a1, a0 = bc / 2.0, k * asc + m * ast, k * asc * d_c + m * ast * d
            else:
                a2, a1, a0 = bw / 2.0, over * df + k * asc + m * ast, over * df * df / 2.0 + k * asc * d_c + m * ast * d
            x = (-a1 + math.sqrt(a1 * a1 + 4.0 * a2 * a0)) / (2.0 * a2)
            tol = 1e-9 * d
            if flange_only and over > 0.0 and x > df + tol:
                continue
            if not flange_only and x < df - tol:
                continue
            if asc > 0 and compressed != (x > d_c):
                if abs(x - d_c) > tol:
                    continue
            if flange_only:
                ic = bc * x ** 3 / 3.0
            else:
                ic = bw * x ** 3 / 3.0 + over * (df ** 3 / 12.0 + df * (x - df / 2.0) ** 2)
            i_r = ic + k * asc * (x - d_c) ** 2 + m * ast * (d - x) ** 2
            return Cracked(x, i_r, i_r / (m * ast * (d - x)), flange_only or over == 0.0, compressed)
    raise ValueError("no consistent neutral axis")  # unreachable for positive areas and d > d_c


def effective_inertia(i_r: float, i_gr: float, m_r: float, m: float, z: float, d: float, x: float, bw: float, b: float) -> tuple[float, float, Governs]:
    """Annex C-2: I_eff = I_r / [1.2 - (M_r/M)(z/d)(1 - x/d)(b_w/b)], not less than I_r nor more than I_gr.

    Returns (I_eff, the denominator, which bound governs). A denominator at or below nought
    (a section far from cracking) takes I_gr. The upper bound is applied last: where the cracked section's I_r exceeds
    I_gr, which neglects the steel (a heavily reinforced section with the long-term m_ce), I_gr is taken (interpretation 224).
    """
    if m <= 0:
        return i_gr, math.inf, "I_gr"
    den = 1.2 - (m_r / m) * (z / d) * (1.0 - x / d) * (bw / b)
    if den <= 0 or i_r / den >= i_gr or i_r >= i_gr:
        return i_gr, den, "I_gr"
    if i_r / den <= i_r:
        return i_r, den, "I_r"
    return i_r / den, den, "formula"


def k1_coefficient(k2: float) -> float:
    """Annex C-2, Table 25: k_1 for k_2 = (M_1 + M_2)/(M_F1 + M_F2), straight-line between the tabulated values (interpretation 223)."""
    if k2 <= K1_TABLE[0][0]:
        return 0.0
    for (x0, y0), (x1, y1) in zip(K1_TABLE, K1_TABLE[1:], strict=False):
        if k2 <= x1:
            return y0 + (y1 - y0) * (k2 - x0) / (x1 - x0)
    return 1.0


def weighted(k1: float, x1: float, x2: float, x0: float) -> float:
    """Annex C-2: a property of a continuous span, X_e = k_1 (X_1 + X_2)/2 + (1 - k_1) X_0 (supports 1 and 2, the middle 0)."""
    return k1 * (x1 + x2) / 2.0 + (1.0 - k1) * x0


Points = tuple[tuple[float, float], ...]  # point loads: (distance from the left support, m; load, kN)


def fixed_end_moments(udl: float, points: Points, span: float) -> tuple[float, float]:
    """The span's moments with both ends fixed, as magnitudes (kN m): w l^2/12 + sum P a b^2/l^2 at the left,
    w l^2/12 + sum P a^2 b/l^2 at the right (a from the left, b = l - a)."""
    left = right = udl * span * span / 12.0
    for a, p in points:
        b = span - a
        left += p * a * b * b / (span * span)
        right += p * a * a * b / (span * span)
    return left, right


def span_deflection(udl: float, points: Points, span: float, m_left: float, m_right: float, x: float) -> float:
    """E I times the deflection (down positive, kN m3) at x (m from the left support) of a span between knife edges carrying
    its loads and its support moments (sagging positive, so a hogging moment is negative): the closed forms of a simply
    supported span, w x (l^3 - 2 l x^2 + x^3)/24, P b x (l^2 - b^2 - x^2)/(6 l) left of the load (and its mirror right of it),
    M_1 x (l - x)(2 l - x)/(6 l) and M_2 x (l^2 - x^2)/(6 l), superposed."""
    L = span
    y = udl * x * (L ** 3 - 2.0 * L * x * x + x ** 3) / 24.0
    for a, p in points:
        b = L - a
        if x <= a:
            y += p * b * x * (L * L - b * b - x * x) / (6.0 * L)
        else:
            u = L - x
            y += p * a * u * (L * L - a * a - u * u) / (6.0 * L)
    y += m_left * x * (L - x) * (2.0 * L - x) / (6.0 * L)
    y += m_right * x * (L * L - x * x) / (6.0 * L)
    return y


def span_end_slopes(udl: float, points: Points, span: float, m_left: float, m_right: float) -> tuple[float, float]:
    """E I times the slope dy/dx (y down positive, x to the right; kN m2) at the left and right supports of the span of
    ``span_deflection``: w l^3/24 and -w l^3/24; P b (l^2 - b^2)/(6 l) and -P a (l^2 - a^2)/(6 l); M_1 l/3 and -M_1 l/6;
    M_2 l/6 and -M_2 l/3."""
    L = span
    left, right = udl * L ** 3 / 24.0, -udl * L ** 3 / 24.0
    for a, p in points:
        b = L - a
        left += p * b * (L * L - b * b) / (6.0 * L)
        right -= p * a * (L * L - a * a) / (6.0 * L)
    left += m_left * L / 3.0 + m_right * L / 6.0
    right -= m_left * L / 6.0 + m_right * L / 3.0
    return left, right


def greatest_span_deflection(udl: float, points: Points, span: float, m_left: float, m_right: float, steps: int = 400) -> tuple[float, float]:
    """(E I times the greatest downward deflection, kN m3; where it occurs, m): a scan of ``steps`` stations refined by
    ternary search between the neighbours of the greatest (the deflected shape is smooth there)."""
    best_k = max(range(steps + 1), key=lambda k: span_deflection(udl, points, span, m_left, m_right, span * k / steps))
    lo, hi = span * max(best_k - 1, 0) / steps, span * min(best_k + 1, steps) / steps
    for _ in range(100):
        m1, m2 = lo + (hi - lo) / 3.0, hi - (hi - lo) / 3.0
        if span_deflection(udl, points, span, m_left, m_right, m1) < span_deflection(udl, points, span, m_left, m_right, m2):
            lo = m1
        else:
            hi = m2
    x = (lo + hi) / 2.0
    return span_deflection(udl, points, span, m_left, m_right, x), x


def cantilever_tip_deflection(udl: float, tip: float, length: float) -> float:
    """E I times the tip deflection of a cantilever fixed at its support (kN m3): w l^4/8 + P l^3/3."""
    return udl * length ** 4 / 8.0 + tip * length ** 3 / 3.0


def deflection_mm(ei_y: float, e: float, i: float) -> float:
    """A deflection in mm from E I y in kN m3, E in N/mm2 and I in mm4 (1 kN m3 = 10^12 N mm3)."""
    return ei_y * 1e12 / (e * i)


def short_term_deflection(k: float, m: float, span: float, e: float, i: float) -> float:
    """a = K M l^2 / (E I), mm (K: 5/48 for a simply supported span, 1/4 for a cantilever, under a uniform load)."""
    return k * m * span * span / (e * i)


def shrinkage_k4(pt: float, pc: float) -> float:
    """Annex C-3.1: k_4 = 0.72 (p_t - p_c)/sqrt(p_t) below p_t - p_c = 1.0, 0.65 (p_t - p_c)/sqrt(p_t) from 1.0; not above 1.0.

    Nought where the compression steel is not less than the tension steel (interpretation 217).
    """
    p = pt - pc
    if p <= 0 or pt <= 0:
        return 0.0
    return min((0.72 if p < 1.0 else 0.65) * p / math.sqrt(pt), 1.0)


def shrinkage_deflection(k3: float, k4: float, eps_cs: float, D: float, span: float) -> tuple[float, float]:
    """Annex C-3: psi_cs = k_4 eps_cs / D, a_cs = k_3 psi_cs l^2. Returns (psi_cs per mm, a_cs mm)."""
    psi = k4 * eps_cs / D
    return psi, k3 * psi * span * span


def steel_stress(m: float, moment: float, d: float, x: float, i_r: float) -> float:
    """Stress in the tension steel of the cracked section: f_s = m M (d - x) / I_r."""
    return m * moment * (d - x) / i_r


def mean_strain(eps1: float, b: float, h: float, x: float, a: float, ast: float, d: float) -> float:
    """Annex F-1: eps_m = eps_1 - b (h - x)(a - x) / [3 E_s A_s (d - x)] (the stiffening of the concrete between cracks)."""
    return eps1 - b * (h - x) * (a - x) / (3.0 * ES * ast * (d - x))


def crack_width(a_cr: float, c_min: float, eps_m: float, h: float, x: float) -> float:
    """Annex F-1: W_cr = 3 a_cr eps_m / [1 + 2 (a_cr - C_min)/(h - x)], mm; nought where eps_m is not positive (uncracked)."""
    if eps_m <= 0:
        return 0.0
    return 3.0 * a_cr * eps_m / (1.0 + 2.0 * (a_cr - c_min) / (h - x))


def crack_width_limit(exposure: str, harmful: bool, cover_main: float) -> tuple[float, str]:
    """Cl. 35.3.2: 0.3 mm in general; 0.2 mm where cracks are harmful (weather, moisture, soil);
    for severe exposure and above, 0.004 times the cover to the main bars, and not above 0.2 mm (interpretation 221).
    Returns (limit, the reason)."""
    if exposure in ("severe", "very_severe", "extreme"):
        v = min(0.004 * cover_main, 0.2)
        return v, f"{exposure.replace('_', ' ')} exposure: 0.004 x the cover to the main bars, not above 0.2 mm"
    if harmful:
        return 0.2, "cracks harmful (weather, moisture or soil): 0.2 mm"
    return 0.3, "in general: 0.3 mm"
