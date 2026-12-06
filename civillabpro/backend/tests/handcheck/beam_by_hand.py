"""Sections of reinforced concrete by hand, for the independent hand checks of the beam engines.

The stress block of IS 456 Cl. 38.1 by bisection on force (a rectangle b_f wide while the neutral axis is in the flange, the
Cl. G-2.2 web case by the closed-form root of its quadratic), compression steel from SP 16 Table A, and tau_c of Table 19 by
the SP 16 closed form. The engines work these by other routes (Annex G-1.1 and Table 19 interpolated).
"""

from __future__ import annotations

import math

SP16_TABLE_A = {
    415: [(0.00144, 288.7), (0.00163, 306.7), (0.00192, 324.8), (0.00241, 342.8), (0.00276, 351.8), (0.00380, 360.9)],
    500: [(0.00174, 347.8), (0.00195, 369.6), (0.00226, 391.3), (0.00277, 413.0), (0.00312, 423.9), (0.00417, 434.8)],
}


def fsc(strain: float, fy: int) -> float:
    if fy == 250:
        return min(2e5 * strain, 217.5)
    pts = SP16_TABLE_A[fy]
    if strain <= pts[0][0]:
        return 2e5 * strain
    for (e0, s0), (e1, s1) in zip(pts, pts[1:], strict=False):
        if strain <= e1:
            return s0 + (s1 - s0) * (strain - e0) / (e1 - e0)
    return pts[-1][1]


def steel(m_knm: float, b: float, d: float, fck: float, fy: float, dc: float, bf: float | None = None, df: float = 0.0) -> tuple[float, float]:
    """(A_st, A_sc) for a moment; a flange of width bf and depth df in compression if given."""
    xmax = 0.0035 / (0.0055 + 0.87 * fy / 2e5) * d

    def comp(x: float) -> tuple[float, float]:
        if bf is None or x <= df:
            w = bf if bf is not None else b
            return 0.36 * fck * w * x, 0.36 * fck * w * x * (d - 0.42 * x) / 1e6
        yf = df if x >= 7 * df / 3 else 0.15 * x + 0.65 * df
        return (0.36 * fck * b * x + 0.45 * fck * (bf - b) * yf,
                (0.36 * fck * b * x * (d - 0.42 * x) + 0.45 * fck * (bf - b) * yf * (d - yf / 2)) / 1e6)

    mlim = comp(xmax)[1]
    if m_knm > mlim:
        f = fsc(0.0035 * (1 - dc / xmax), int(fy)) - 0.446 * fck
        asc = (m_knm - mlim) * 1e6 / (f * (d - dc))
        return (comp(xmax)[0] + asc * f) / (0.87 * fy), asc
    if bf is not None and m_knm > comp(df)[1] and df < xmax:  # web: closed-form root when y_f = D_f
        mw = m_knm * 1e6 - 0.45 * fck * (bf - b) * df * (d - df / 2)
        a2, a1 = 0.1512 * fck * b, 0.36 * fck * b * d
        x = (a1 - math.sqrt(max(a1 * a1 - 4 * a2 * mw, 0.0))) / (2 * a2)
        if x >= 7 * df / 3:
            return comp(x)[0] / (0.87 * fy), 0.0
    lo, hi = 0.0, xmax
    for _ in range(200):
        x = (lo + hi) / 2
        lo, hi = (x, hi) if comp(x)[1] < m_knm else (lo, x)
    return comp(hi)[0] / (0.87 * fy), 0.0


def tau_c(fck: float, pt: float) -> float:
    ptc = min(max(pt, 0.15), 3.0)
    beta = max(0.8 * min(fck, 40) / (6.89 * ptc), 1.0)
    return 0.85 * math.sqrt(0.8 * min(fck, 40)) * (math.sqrt(1 + 5 * beta) - 1) / (6 * beta)


def resistance(fck: float, fy: float, b: float, d: float, ast: float, asc: float, dsc: float, bf: float | None = None, df: float = 0.0) -> float:
    """kN m, by bisection on force; compression steel from SP 16 Table A (left out for Fe 550, which it does not list)."""
    def comp(x: float) -> tuple[float, float]:
        if bf is None or x <= df:
            w = bf or b
            return 0.36 * fck * w * x, 0.36 * fck * w * x * (d - 0.42 * x)
        yf = df if x >= 7 * df / 3 else 0.15 * x + 0.65 * df
        return 0.36 * fck * b * x + 0.45 * fck * (bf - b) * yf, 0.36 * fck * b * x * (d - 0.42 * x) + 0.45 * fck * (bf - b) * yf * (d - yf / 2)

    def sc(x: float) -> float:
        if fy not in SP16_TABLE_A and fy != 250 or x <= dsc:
            return 0.0
        return asc * max(fsc(0.0035 * (x - dsc) / x, int(fy)) - 0.446 * fck, 0.0)

    t, lo, hi = 0.87 * fy * ast, 0.0, d
    for _ in range(200):
        x = (lo + hi) / 2
        lo, hi = (x, hi) if comp(x)[0] + sc(x) < t else (lo, x)
    return (comp(hi)[1] + sc(hi) * (d - dsc)) / 1e6
