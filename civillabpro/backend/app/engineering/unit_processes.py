"""Unit processes of water and sewage treatment: the physics behind the sizes of mixers, flocculators, filters' troughs and
underdrains, screens, grit channels and the proportional weirs that hold their velocity.

What the engines take from the literature of the subject rather than from a code: Camp and Stein's velocity gradient, the drag on a
flocculator's paddles, the flow a wash water trough carries, the number of filters a plant of a given flow commonly has, the nominal
bores of pipes, a grain's settling velocity, the head lost through a bar screen, and the proportional (Sutro) weir. The criteria a
design is checked against (detention, velocity gradients, rates) are the manuals', in ``cpheeo`` and ``cpheeo_sewerage``.

Pure Python: no framework imports are allowed in ``app.engineering``.
"""

from __future__ import annotations

import math

from app.engineering.hydraulics import G

# Nominal bores of pipes, mm (ISO 6708's DN series as commonly made): an underdrain's laterals and manifold are the least of them
# whose area covers what the ratios ask.
BORES_MM: tuple[float, ...] = (
    25, 32, 40, 50, 65, 80, 100, 125, 150, 200, 250, 300, 350, 400, 450, 500, 600, 700, 800, 900, 1000, 1100, 1200, 1400, 1600,
    1800, 2000, 2200, 2400, 2600, 2800, 3000,
)

# Kirschmer's shape factor of a screen's bars, beta in h = beta (t / b)^(4/3) h_v sin(theta), as commonly published
BAR_FACTORS: dict[str, tuple[str, float]] = {
    "rectangular": ("Rectangular, sharp-edged", 2.42),
    "rounded_front": ("Rectangular, rounded upstream", 1.83),
    "circular": ("Circular", 1.79),
    "rounded": ("Rectangular, rounded upstream and downstream", 1.67),
    "teardrop": ("Tear-shaped", 0.76),
}
SCREEN_CLEAN, SCREEN_CLOGGED = 0.7, 0.6  # the discharge coefficient of a screen's openings taken as an orifice, clean and clogged
SUTRO_CD = 0.62  # the discharge coefficient of a proportional (Sutro) weir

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


def settling_velocity(d: float, sg: float, nu: float) -> tuple[float, float, float]:
    """The velocity at which a grain of diameter d (m) and specific gravity sg settles in still water of kinematic viscosity nu
    (m2/s), with its Reynolds number and drag coefficient: v = sqrt(4 g (s - 1) d / (3 C_D)) with C_D = 24 / Re + 3 / sqrt(Re) +
    0.34 for the transitional range (Fair, Geyer and Okun), Re = v d / nu; found by iteration from Stokes' law, g (s - 1) d^2 /
    (18 nu), halving each step's change until it settles."""
    v = G * (sg - 1.0) * d * d / (18.0 * nu)
    for _ in range(2000):
        re = v * d / nu
        cd = 24.0 / re + 3.0 / math.sqrt(re) + 0.34
        nxt = math.sqrt(4.0 * G * (sg - 1.0) * d / (3.0 * cd))
        if abs(nxt - v) <= 1e-13 * nxt:
            v = nxt
            break
        v = 0.5 * (v + nxt)
    re = v * d / nu
    return v, re, 24.0 / re + 3.0 / math.sqrt(re) + 0.34


def kirschmer_loss(beta: float, thickness: float, spacing: float, approach: float, angle_deg: float) -> float:
    """The head lost through a clean bar screen, m: Kirschmer's h = beta (t / b)^(4/3) (u^2 / 2 g) sin(theta), t the bars'
    thickness, b their clear spacing, u the velocity approaching the screen and theta its angle to the horizontal."""
    return beta * (thickness / spacing) ** (4.0 / 3.0) * approach * approach / (2.0 * G) * math.sin(math.radians(angle_deg))


def screen_loss(through: float, approach: float, coefficient: float = SCREEN_CLOGGED) -> float:
    """The head lost through a screen's openings taken as an orifice, m: h = (v^2 - u^2) / (2 g C), v the velocity through the
    openings, u the approach velocity, C = 0.7 for a clean screen and 0.6 for a clogged one."""
    return (through * through - approach * approach) / (2.0 * G * coefficient)


def sutro_base(width: float, velocity: float, a: float) -> float:
    """The base width of a proportional (Sutro) weir that holds the water in a channel of this width at this velocity at every flow,
    m: the weir passes Q = C_d b sqrt(2 g a) (h - a / 3), h the water over its crest, and with the channel's floor a / 3 above the
    crest the channel's depth is y = h - a / 3, so Q = B v y for b = B v / (C_d sqrt(2 g a)); a is the height of its rectangular
    base."""
    return width * velocity / (SUTRO_CD * math.sqrt(2.0 * G * a))


def sutro_width(b: float, a: float, y: float) -> float:
    """The width of a proportional weir's opening at a height y above the top of its rectangular base, m:
    x = b (1 - (2 / pi) atan(sqrt(y / a)))."""
    return b * (1.0 - 2.0 / math.pi * math.atan(math.sqrt(y / a)))


def sutro_flow(b: float, a: float, h: float) -> float:
    """The flow over a proportional weir with the water h above its crest (h not below a), m3/s: Q = C_d b sqrt(2 g a) (h - a / 3)."""
    return SUTRO_CD * b * math.sqrt(2.0 * G * a) * (h - a / 3.0)
