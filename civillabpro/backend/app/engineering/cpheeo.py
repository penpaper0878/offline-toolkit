"""Rules of the CPHEEO Manual on Water Supply and Treatment (third edition, 1999), as commonly published.

The Central Public Health and Environmental Engineering Organisation's manual is the reference for water supply schemes in India.
This module holds what the engines take from it: the design periods of the components of a scheme (Table 2.1), the methods of
forecasting a town's population from its census figures (Cl. 2.2.7), and the demand: the per capita supply (Table 2.2), floating
population and institutions (Cl. 2.2.8, Table 2.3), losses, fire demand and the peak factors of the distribution system. One function per method, named for what it computes, with
the clause in its docstring. The clause numbers are as commonly published and have not been compared with a printed copy of the
manual (see docs/CODE_REGISTER.md).

The census figures are taken at equal intervals (the decennial census: ten years). Each method projects from the latest census
figure by n intervals, n = (t - t_last) / T, which need not be whole (interpretation 247).

Pure Python: no framework imports are allowed in ``app.engineering``.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

CODE = "CPHEEO Water Supply Manual:1999"

# Table 2.1: design periods of the components of a water supply scheme, in years
DESIGN_PERIODS: dict[str, tuple[str, int]] = {
    "dams": ("Storage by dams", 50),
    "infiltration": ("Infiltration works", 30),
    "pump_house": ("Pumping: pump house (civil works)", 30),
    "pumps": ("Pumping: electric motors and pumps", 15),
    "treatment": ("Water treatment units", 15),
    "connections": ("Pipe connections to the several treatment units and other small appurtenances", 30),
    "mains": ("Raw water and clear water conveying mains", 30),
    "reservoirs": ("Clear water reservoirs at the head works, balancing tanks and service reservoirs", 15),
    "distribution": ("Distribution system", 30),
}

METHODS = ("arithmetic", "incremental", "geometric", "decreasing_rate", "logistic")
METHOD_LABELS = {
    "arithmetic": "Arithmetical increase",
    "incremental": "Incremental increase",
    "geometric": "Geometrical increase",
    "decreasing_rate": "Decreasing rate of growth",
    "logistic": "Logistic curve",
}
METHOD_CLAUSES = {
    "arithmetic": "Cl. 2.2.7.1",
    "incremental": "Cl. 2.2.7.2",
    "geometric": "Cl. 2.2.7.3",
    "decreasing_rate": "Cl. 2.2.7.4",
    "logistic": "Cl. 2.2.7.8",
}


def design_period(component: str) -> int:
    """The design period of a component of the scheme, in years (Table 2.1)."""
    return DESIGN_PERIODS[component][1]


def increases(pops: Sequence[float]) -> list[float]:
    """The increase over each census interval, x_i = P_(i+1) - P_i (Cl. 2.2.7.1)."""
    return [b - a for a, b in zip(pops, pops[1:], strict=False)]


def incremental_increases(pops: Sequence[float]) -> list[float]:
    """The change of the increase from one interval to the next, y_i = x_(i+1) - x_i (Cl. 2.2.7.2)."""
    return increases(increases(pops))


def growth_rates(pops: Sequence[float]) -> list[float]:
    """The rate of growth over each interval as a fraction of the population at its start, r_i = x_i / P_i (Cl. 2.2.7.3)."""
    return [x / p for x, p in zip(increases(pops), pops, strict=False)]


def arithmetic(p_last: float, mean_increase: float, n: float) -> float:
    """Arithmetical increase, P_n = P + n x (Cl. 2.2.7.1): the population grows by the mean increase of the census intervals in
    each interval."""
    return p_last + n * mean_increase


def incremental(p_last: float, mean_increase: float, mean_incremental: float, n: float) -> float:
    """Incremental increase, P_n = P + n x + n (n + 1) / 2 y (Cl. 2.2.7.2): the increase itself changes by the mean incremental
    increase y in each interval."""
    return p_last + n * mean_increase + n * (n + 1) / 2 * mean_incremental


def geometric_mean_rate(rates: Sequence[float]) -> float:
    """The geometric mean of the rates of growth per interval, r = (r_1 r_2 ... r_k)^(1/k) (Cl. 2.2.7.3). Every rate must be positive
    (interpretation 248)."""
    if not rates or any(r <= 0 for r in rates):
        raise ValueError("The geometric mean needs a positive rate of growth in every interval.")
    return math.exp(sum(math.log(r) for r in rates) / len(rates))


def geometric(p_last: float, rate: float, n: float) -> float:
    """Geometrical increase, P_n = P (1 + r)^n (Cl. 2.2.7.3): the population grows by the same fraction in each interval."""
    return p_last * (1 + rate) ** n


@dataclass(frozen=True)
class RateStep:
    """One interval of the decreasing rate of growth method."""

    start: float  # the year it starts
    rate: float  # the rate of growth over the interval, a fraction
    population: float  # at its end


def decreasing_rate_steps(p_last: float, t_last: float, interval: float, last_rate: float, mean_decrease: float, intervals: int) -> list[RateStep]:
    """Decreasing rate of growth (Cl. 2.2.7.4): the rate of growth falls in each interval by the mean fall of the census intervals'
    rates, and the population grows by the rate in its interval. The rate is not taken below nothing: the population then stays
    as it is (interpretation 249)."""
    steps: list[RateStep] = []
    p, r = p_last, last_rate
    for i in range(intervals):
        r = max(r - mean_decrease, 0.0)
        p = p * (1 + r)
        steps.append(RateStep(t_last + i * interval, r, p))
    return steps


def decreasing_rate(p_last: float, last_rate: float, mean_decrease: float, n: float) -> float:
    """The population n intervals after the last census by the decreasing rate of growth (Cl. 2.2.7.4); a part interval grows at
    its interval's rate, compounded over the part (interpretation 247)."""
    whole = math.floor(n + 1e-9)
    steps = decreasing_rate_steps(p_last, 0.0, 1.0, last_rate, mean_decrease, whole + 1)
    p = steps[whole - 1].population if whole >= 1 else p_last
    part = n - whole
    return p * (1 + steps[whole].rate) ** part if part > 1e-9 else p


@dataclass(frozen=True)
class Logistic:
    """The logistic curve through three census figures at equal intervals, P = P_s / (1 + m e^(n (t - t_0))) (Cl. 2.2.7.8)."""

    t0: float
    p0: float
    p1: float
    p2: float
    interval: float  # t_1 - t_0 = t_2 - t_1, years
    saturation: float  # P_s
    m: float
    n: float  # per year; negative

    def at(self, t: float) -> float:
        return self.saturation / (1 + self.m * math.exp(self.n * (t - self.t0)))


def logistic_fit(t0: float, p0: float, p1: float, p2: float, interval: float) -> Logistic | None:
    """The logistic curve through P_0, P_1 and P_2 at t_0, t_0 + t_1 and t_0 + 2 t_1 (Cl. 2.2.7.8):

    P_s = (2 P_0 P_1 P_2 - P_1^2 (P_0 + P_2)) / (P_0 P_2 - P_1^2),  m = (P_s - P_0) / P_0,
    n = (1 / t_1) ln[P_0 (P_s - P_1) / (P_1 (P_s - P_0))].

    None where no such curve rises to a saturation above P_2: the figures must increase and P_1^2 exceed P_0 P_2, the growth slowing
    against a geometrical progression (interpretation 250)."""
    if not (0 < p0 < p1 < p2) or p1 * p1 <= p0 * p2:
        return None
    ps = (2 * p0 * p1 * p2 - p1 * p1 * (p0 + p2)) / (p0 * p2 - p1 * p1)
    if not math.isfinite(ps) or ps <= p2:
        return None
    m = (ps - p0) / p0
    n = math.log(p0 * (ps - p1) / (p1 * (ps - p0))) / interval
    return Logistic(t0, p0, p1, p2, interval, ps, m, n)


# Table 2.2: per capita water supply for designing schemes, litres per head per day. The figures exclude losses (unaccounted-for
# water), which the note to the table allows in addition, up to 15 per cent (interpretations 252, 253).
PER_CAPITA: dict[str, tuple[str, float]] = {
    "stand_posts": ("Towns supplied through public stand posts", 40.0),
    "piped_no_sewers": ("Towns with piped water supply but no sewerage system", 70.0),
    "piped_sewers": ("Cities with piped water supply and a sewerage system, existing or planned", 135.0),
    "metro_sewers": ("Metropolitan and mega cities with piped water supply and a sewerage system, existing or planned", 150.0),
}
LOSSES_ALLOWED = 0.15  # Table 2.2, note

# Cl. 2.2.8: a floating population's supply, litres per head per day
FLOATING: dict[str, tuple[str, float]] = {
    "bathing": ("Bathing facilities provided", 45.0),
    "no_bathing": ("Bathing facilities not provided", 25.0),
    "public_only": ("Using only public facilities (market traders, hawkers, visitors who do not stay)", 15.0),
}

# Table 2.3: institutional demand, litres a day per unit, beyond the per capita supply of the town (interpretation 254)
INSTITUTIONS: dict[str, tuple[str, float, str]] = {
    "hospital_large": ("Hospitals with more than 100 beds, laundry included", 450.0, "bed"),
    "hospital_small": ("Hospitals with 100 beds or fewer, laundry included", 340.0, "bed"),
    "hotel": ("Hotels", 180.0, "bed"),
    "hostel": ("Hostels", 135.0, "resident"),
    "nurses_home": ("Nurses' homes and medical quarters", 135.0, "resident"),
    "boarding_school": ("Boarding schools and colleges", 135.0, "resident"),
    "restaurant": ("Restaurants", 70.0, "seat"),
    "airport": ("Airports and seaports", 70.0, "person a day"),
    "junction_station": ("Junction stations, and stations where mail or express trains or buses stop", 70.0, "person a day"),
    "terminal_station": ("Terminal stations", 45.0, "person a day"),
    "intermediate_station": ("Intermediate stations (no mail or express stop)", 45.0, "person a day"),
    "day_school": ("Day schools and colleges", 45.0, "person"),
    "office": ("Offices", 45.0, "person"),
    "factory": ("Factories", 45.0, "person"),
    "cinema": ("Cinemas, concert halls and theatres", 15.0, "seat"),
}

FIRE_POPULATION = 50_000  # Cl. 2.2.8: the fire provision is for communities larger than this


def per_capita(kind: str) -> float:
    """The per capita supply for designing a scheme in a town of this kind, litres per head per day (Table 2.2)."""
    return PER_CAPITA[kind][1]


def fire_demand(population: float) -> float:
    """The fire demand, kilolitres a day: 100 sqrt(P), P the population in thousands (Cl. 2.2.8; interpretation 255)."""
    return 100.0 * math.sqrt(population / 1000.0)


def peak_factor(population: float) -> float:
    """The peak factor of the distribution system for the population it serves, as commonly published from the manual: 3.0 up to
    50,000; 2.5 from 50,000 to 2,00,000; 2.0 above 2,00,000 (interpretation 256)."""
    if population <= 50_000:
        return 3.0
    if population <= 200_000:
        return 2.5
    return 2.0

# Pipe materials for transmission mains: the Hazen-Williams C for design, the roughness k for Darcy-Weisbach (mm) and Young's modulus
# for the wave speed (Pa). The C values are as commonly published from the manual, its clause not confirmed; k and E are common
# values for design (interpretations 259, 262).
PIPES: dict[str, tuple[str, float, float, float]] = {
    "di_cml": ("Ductile iron, cement mortar lined", 140.0, 0.1, 1.7e11),
    "ci": ("Cast iron, unlined", 100.0, 0.5, 1.0e11),
    "ms_lined": ("Mild steel, welded, cement mortar or epoxy lined", 120.0, 0.1, 2.07e11),
    "psc": ("Prestressed concrete", 120.0, 0.3, 3.5e10),
    "pvc": ("Unplasticised PVC", 145.0, 0.003, 3.0e9),
    "hdpe": ("High density polyethylene", 140.0, 0.003, 0.9e9),
}
V_MIN = 0.6  # m/s: the least velocity to keep a main clear of deposits, as commonly taken (interpretation 260)
V_MAX = 3.0  # m/s: the most for a lined pressure main, as commonly taken (interpretation 260)

# Service reservoirs. The least residual head in the distribution system for the storeys served, as commonly published from the manual
# (7 m for one storey, 12 m for two, 17 m for three; higher buildings boost their own supply), its clause not confirmed (interpretation
# 269). The share of the day's fire provision held in the service reservoirs, a third, as the fire flow for 8 hours; and the balancing
# storage where no mass curve is drawn, a third of the day's demand, as 8 hours of it: both as commonly taken (interpretations 266, 267).
RESIDUAL_HEAD: dict[int, float] = {1: 7.0, 2: 12.0, 3: 17.0}
FIRE_RESERVE_HOURS = 8.0
BALANCING_HOURS = 8.0


def residual_head(storeys: int) -> float:
    """The least residual head for buildings of 1 to 3 storeys, m (interpretation 269)."""
    return RESIDUAL_HEAD[storeys]
