"""Unit processes of water treatment: the physics behind the sizes of mixers, flocculators, filters' troughs and underdrains.

What the engines take from the literature of the subject rather than from a code: Camp and Stein's velocity gradient, the drag on a
flocculator's paddles, the flow a wash water trough carries, the number of filters a plant of a given flow commonly has, and the
nominal bores of pipes. The criteria a design is checked against (detention, velocity gradients, rates) are the manual's, in
``cpheeo``.

Pure Python: no framework imports are allowed in ``app.engineering``.
"""

from __future__ import annotations

import math

# Nominal bores of pipes, mm (ISO 6708's DN series as commonly made): an underdrain's laterals and manifold are the least of them
# whose area covers what the ratios ask.
BORES_MM: tuple[float, ...] = (
    25, 32, 40, 50, 65, 80, 100, 125, 150, 200, 250, 300, 350, 400, 450, 500, 600, 700, 800, 900, 1000, 1100, 1200, 1400, 1600,
    1800, 2000, 2200, 2400, 2600, 2800, 3000,
)

TROUGH_COEFFICIENT = 1.38  # Q = 1.38 b h^1.5, SI: a level trough of rectangular section discharging freely at its end
FILTERS_COEFFICIENT = 1.22  # N = 1.22 sqrt(Q), Q in megalitres a day: the number of filters as commonly taken


def power_for_gradient(g: float, mu: float, volume: float) -> float:
    """The power a mixer or flocculator puts into the water for a mean velocity gradient G, W: Camp and Stein's G = sqrt(P / (mu V)),
    so P = G^2 mu V (G in 1/s, mu in Pa s, V in m3)."""
    return g * g * mu * volume


def paddle_area(power: float, drag: float, rho: float, v_rel: float) -> float:
    """The area of paddles that puts a power into the water, m2: the drag on a paddle moving at v_rel through the water is
    F = C_D A rho v_rel^2 / 2, and its power F v_rel, so A = 2 P / (C_D rho v_rel^3)."""
    return 2.0 * power / (drag * rho * v_rel ** 3)


def trough_depth(q: float, width: float) -> float:
    """The depth of water at the upper end of a level wash water trough of rectangular section discharging freely, m: from
    Q = 1.38 b h^1.5 (Q in m3/s, b and h in m), h = (Q / (1.38 b))^(2/3)."""
    return (q / (TROUGH_COEFFICIENT * width)) ** (2.0 / 3.0)


def filters_for_flow(q_mld: float) -> float:
    """The number of filters commonly taken for a plant's flow, N = 1.22 sqrt(Q), Q in megalitres a day (before it is rounded up)."""
    return FILTERS_COEFFICIENT * math.sqrt(q_mld)


def next_bore(diameter_m: float) -> float | None:
    """The least nominal bore, m, not less than a diameter (a whisker of rounding forgiven), or None beyond the largest."""
    mm = diameter_m * 1000.0
    return next((b / 1000.0 for b in BORES_MM if b >= mm * (1 - 1e-9)), None)
