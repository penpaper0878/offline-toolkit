"""Pipe flow: friction losses by Hazen-Williams or Darcy-Weisbach (Colebrook-White), water hammer, and the heads of the atmosphere
and of water's vapour.

The formulas are general hydraulics, as the CPHEEO manual and the textbooks of public health engineering present them; the values the
manual gives for design (the Hazen-Williams C of each pipe material, velocity limits) are in ``app.engineering.cpheeo``. SI units:
metres, seconds, cubic metres a second, pascals.

Pure Python: no framework imports are allowed in ``app.engineering``.
"""

from __future__ import annotations

import math

G = 9.81  # m/s2
RHO = 1000.0  # kg/m3, water
NU = 1.0e-6  # m2/s, kinematic viscosity of water at about 20 degrees C
K_WATER = 2.07e9  # Pa, bulk modulus of water
A0 = 1425.0  # m/s, the speed of a pressure wave in water in a rigid pipe, as commonly taken in the wave speed formula
VAPOUR_HEAD = 0.24  # m, the vapour pressure of water at about 20 degrees C as a head
SEA_LEVEL_HEAD = 10.33  # m, the standard atmosphere at sea level as a head of water


def area(d: float) -> float:
    """The bore of a pipe of internal diameter d, m2."""
    return math.pi * d * d / 4.0


def hazen_williams_slope(v: float, d: float, c: float) -> float:
    """The friction slope of a full pipe by Hazen-Williams, V = 0.849 C R^0.63 S^0.54 with R = D / 4, solved for S."""
    return (v / (0.849 * c * (d / 4.0) ** 0.63)) ** (1.0 / 0.54)


def reynolds(v: float, d: float, nu: float = NU) -> float:
    return v * d / nu


def colebrook(re: float, rel_roughness: float) -> float:
    """The Darcy friction factor by Colebrook-White, 1 / sqrt(f) = -2 log10(k / 3.7 D + 2.51 / (Re sqrt(f))), solved by iteration
    from Swamee and Jain's explicit form; 64 / Re in laminar flow (Re below 2000)."""
    if re < 2000:
        return 64.0 / re
    f = 0.25 / math.log10(rel_roughness / 3.7 + 5.74 / re ** 0.9) ** 2
    x = 1.0 / math.sqrt(f)
    for _ in range(100):
        nxt = -2.0 * math.log10(rel_roughness / 3.7 + 2.51 * x / re)
        if abs(nxt - x) < 1e-12:
            x = nxt
            break
        x = nxt
    return 1.0 / (x * x)


def darcy_slope(v: float, d: float, f: float) -> float:
    """The friction slope by Darcy-Weisbach, S = f V^2 / (2 g D)."""
    return f * v * v / (2.0 * G * d)


def wave_speed(d: float, e: float, modulus: float) -> float:
    """The speed of a pressure wave in a full pipe of diameter d and wall e (any one unit) of a material of Young's modulus E (Pa):
    a = 1425 / sqrt(1 + (K / E) (D / e))."""
    return A0 / math.sqrt(1.0 + (K_WATER / modulus) * (d / e))


def surge_head(a: float, v: float, length: float, closure_s: float) -> tuple[float, str]:
    """The rise (and fall) of head when a flow of velocity v is stopped in a main of this length: Joukowsky's a v / g when the flow
    stops within the time of a wave's return, 2 L / a; Michaud's 2 L v / (g T) when it takes longer."""
    if closure_s <= 2.0 * length / a:
        return a * v / G, "joukowsky"
    return 2.0 * length * v / (G * closure_s), "michaud"


def atmospheric_head(z: float) -> float:
    """The head of the standard atmosphere at a level z metres above the sea, as metres of water."""
    return SEA_LEVEL_HEAD * (1.0 - 2.25577e-5 * z) ** 5.25588


def vapour_head(t: float) -> float:
    """The vapour pressure of water at t degrees C as a head of water, m: by Antoine's equation, log10 p = 8.07131 - 1730.63 /
    (233.426 + t), p in millimetres of mercury (133.322 Pa each), fitted from 1 to 100 degrees C."""
    return 10.0 ** (8.07131 - 1730.63 / (233.426 + t)) * 133.322 / (RHO * G)


def dynamic_viscosity(t: float) -> float:
    """The dynamic viscosity of water at t degrees C, Pa s: by Vogel's equation, mu = 2.414 x 10^-5 x 10^(247.8 / (T - 140)), T in
    kelvin, within 0.6 per cent of the tabulated values from 10 to 40 degrees C."""
    return 2.414e-5 * 10.0 ** (247.8 / (t + 273.15 - 140.0))


def lea_diameter(q: float) -> tuple[float, float]:
    """The economical diameter of a pumping main as first estimated by Lea's formula, D = 0.97 to 1.22 sqrt(Q), D in m, Q in m3/s."""
    root = math.sqrt(q)
    return 0.97 * root, 1.22 * root
