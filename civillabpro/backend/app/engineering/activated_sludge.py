"""The activated sludge process: the growth of its cells, the oxygen they use, and the air that carries the oxygen to them.

What the engines take from the literature of the subject rather than from a code, as commonly published: the design by the mean cell
residence time, the sludge age (Lawrence and McCarty), with Monod's kinetics for the soluble BOD the cells leave; the oxygen the BOD
removed needs less what the cells grown hold, and what nitrification needs; the saturation of oxygen in water (Benson and Krause, as
Standard Methods gives it) and its transfer from diffused air in the field against the standard conditions; and the power of a blower
compressing the air adiabatically. The ranges a design is checked against are the manual's, in ``cpheeo_sewerage``.

Concentrations in mg/L (g/m3), flows in m3/day, masses in kg/day, times in days unless named otherwise.

Pure Python: no framework imports are allowed in ``app.engineering``.
"""

from __future__ import annotations

import math

BOD_ULTIMATE = 0.68  # BOD5 over the ultimate BOD of the sewage
O2_PER_CELLS = 1.42  # kg of oxygen a kg of cells (as VSS) would take to oxidise, C5H7NO2
O2_PER_N = 4.57  # kg of oxygen a kg of ammonia nitrogen takes to be nitrified
SOLIDS_BIODEGRADABLE = 0.65  # the share of the effluent's suspended solids, the process's cells, that is biodegradable
BOD_OF_SOLIDS = SOLIDS_BIODEGRADABLE * O2_PER_CELLS * BOD_ULTIMATE  # mg of BOD5 in a mg of the effluent's suspended solids
THETA_KINETICS = 1.04  # the kinetic coefficients' change with the temperature, k_T = k_20 theta^(T - 20)
THETA_TRANSFER = 1.024  # the oxygen transfer's
AIR_DENSITY = 1.204  # kg/m3: air at the standard conditions, 20 degrees C and 101.325 kPa
AIR_OXYGEN = 0.232  # oxygen's share of air by mass
AIR_GAS = 0.287  # kJ/(kg K), the gas constant of air
AIR_EXPONENT = 0.283  # (k - 1) / k for air, as commonly published (k = 1.395)


def at_temperature(value_20: float, t: float, theta: float = THETA_KINETICS) -> float:
    """A coefficient at t degrees C from its value at 20: k_T = k_20 theta^(T - 20)."""
    return value_20 * theta ** (t - 20.0)


def effluent_bod(ks: float, k: float, y: float, kd: float, srt: float) -> float:
    """The soluble BOD the cells leave in the effluent, mg/L, by Monod's kinetics at steady state for a sludge age srt:
    S = K_s (1 + k_d theta_c) / (theta_c (Y k - k_d) - 1)."""
    return ks * (1.0 + kd * srt) / (srt * (y * k - kd) - 1.0)


def washout_srt(ks: float, k: float, y: float, kd: float, s0: float) -> float:
    """The sludge age below which the cells wash out of the tank, days: 1 / theta_c,min = Y k S_0 / (K_s + S_0) - k_d; infinite where
    the cells cannot grow at all on this sewage."""
    rate = y * k * s0 / (ks + s0) - kd
    return 1.0 / rate if rate > 0.0 else math.inf


def aeration_volume(q: float, s0: float, s: float, x_v: float, y: float, kd: float, srt: float) -> float:
    """The aeration tanks' volume that keeps the cells for a sludge age srt at the MLVSS x_v, m3:
    V = theta_c Y Q (S_0 - S) / (X_v (1 + k_d theta_c))."""
    return srt * y * q * (s0 - s) / (x_v * (1.0 + kd * srt))


def cells_grown(q: float, s0: float, s: float, y: float, kd: float, srt: float) -> float:
    """The cells grown in a day, kg of VSS: P_x = Y_obs Q (S_0 - S) / 1000, the observed yield Y_obs = Y / (1 + k_d theta_c)."""
    return y / (1.0 + kd * srt) * q * (s0 - s) / 1000.0


def oxygen_demand(q: float, s0: float, s: float, cells: float, nitrified: float) -> tuple[float, float]:
    """The oxygen the process uses in a day, kg: the BOD removed as ultimate BOD less what the cells grown hold, Q (S_0 - S) / (1000
    f) - 1.42 P_x, f = BOD5 / BOD_u = 0.68; and what the ammonia nitrified takes, 4.57 Q N / 1000."""
    return q * (s0 - s) / (1000.0 * BOD_ULTIMATE) - O2_PER_CELLS * cells, O2_PER_N * q * nitrified / 1000.0


def oxygen_saturation(t: float) -> float:
    """The oxygen dissolved in fresh water in equilibrium with air at 101.325 kPa and t degrees C, mg/L: Benson and Krause's
    ln C_s = -139.34411 + 1.575701 x 10^5 / T - 6.642308 x 10^7 / T^2 + 1.243800 x 10^10 / T^3 - 8.621949 x 10^11 / T^4, T in
    kelvin."""
    k = t + 273.15
    return math.exp(-139.34411 + 1.575701e5 / k - 6.642308e7 / k ** 2 + 1.243800e10 / k ** 3 - 8.621949e11 / k ** 4)


def standard_oxygen(actual: float, cs_20: float, cs_field: float, residual: float, alpha: float, beta: float, t: float) -> float:
    """The oxygen to be transferred at the standard conditions (clean water, 20 degrees C, no oxygen in it) for an actual rate in the
    tanks, in its units: SOTR = AOR C_s,20 / (alpha (beta C_s,T,H - C_L) theta^(T - 20)), theta = 1.024."""
    return actual * cs_20 / (alpha * (beta * cs_field - residual) * THETA_TRANSFER ** (t - 20.0))


def air_for_oxygen(sotr: float, efficiency: float) -> float:
    """The air, m3 at the standard conditions, that carries an oxygen transfer of sotr kg at a standard transfer efficiency (a
    share): Q_air = SOTR / (E rho_air w_O2), rho_air = 1.204 kg/m3, w_O2 = 0.232."""
    return sotr / (efficiency * AIR_DENSITY * AIR_OXYGEN)


def blower_power(mass: float, t_in: float, ratio: float, efficiency: float) -> float:
    """The power a blower takes to compress air adiabatically, kW: P = w R T_1 ((p_2 / p_1)^n - 1) / (n e), w the air in kg/s, R =
    0.287 kJ/(kg K), T_1 the inlet's absolute temperature, n = (k - 1) / k = 0.283 and e the blower's efficiency."""
    return mass * AIR_GAS * (t_in + 273.15) * (ratio ** AIR_EXPONENT - 1.0) / (AIR_EXPONENT * efficiency)
