"""Pumps: a pump's curve published as points, pumps alike in parallel or in series, the operating point against a system's curve, the
shaft power and the standard ratings of the motors that drive them.

A centrifugal pump's maker publishes its curve at its rated speed as points: at each flow, the head the pump gives, its efficiency
and the net positive suction head it requires. Between the points the curve is taken straight (interpretation 288). Pumps alike in
parallel share the flow at one head; in series they add their heads at one flow (interpretation 289). The operating point is where
the pumps' head, less the losses in their own pipework, meets the system's: the pumps' head falls as the flow rises and the system's
rises, so there is one, found by bisection.

Pure Python: no framework imports are allowed in ``app.engineering``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from app.engineering import hydraulics

# The rated outputs of three-phase induction motors as commonly made in India, kW: IEC 60072's series, which IS 325 and IS 12615
# follow as commonly published, with 3.7 and 9.3 kW kept from the horsepower ratings. A pump's motor is the least of them that
# covers the greatest power the pump is asked for, with its margin (interpretation 292).
MOTOR_RATINGS: tuple[float, ...] = (
    0.37, 0.55, 0.75, 1.1, 1.5, 2.2, 3.7, 5.5, 7.5, 9.3, 11.0, 15.0, 18.5, 22.0, 30.0, 37.0, 45.0, 55.0, 75.0, 90.0, 110.0, 132.0,
    160.0, 200.0, 250.0, 315.0, 355.0, 400.0, 450.0, 500.0, 560.0, 630.0, 710.0, 800.0, 900.0, 1000.0,
)


def along(xs: Sequence[float], ys: Sequence[float], x: float) -> float:
    """y at x, straight between the points either side (xs rising). Beyond the first or the last point the end's segment is carried
    on straight, which a caller does only to say how far beyond the curve a point lies."""
    if len(xs) < 2 or len(xs) != len(ys):
        raise ValueError("A curve needs two points or more, a y for each x.")
    i = 0
    while i < len(xs) - 2 and x > xs[i + 1]:
        i += 1
    x0, x1, y0, y1 = xs[i], xs[i + 1], ys[i], ys[i + 1]
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def falling_root(f: Callable[[float], float], lo: float, hi: float, tol: float = 1e-12) -> float:
    """The x between lo and hi at which a falling function crosses zero, f(lo) >= 0 >= f(hi), by bisection to a tolerance in x."""
    f_lo, f_hi = f(lo), f(hi)
    if f_lo < 0 or f_hi > 0:
        raise ValueError("The function does not cross zero between the bounds.")
    for _ in range(200):
        if hi - lo <= tol * max(1.0, abs(hi)):
            break
        mid = 0.5 * (lo + hi)
        if f(mid) >= 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def operating_flow(f: Callable[[float], float], q_end: float) -> tuple[float, bool]:
    """The flow of a pump at which its head, less its pipework's losses, meets the system's: the root of the falling f(q) = (the
    pumps' head) - (the losses) - (the system's head). f(0) must be above zero (the pumps' head at shut-off clears the static head).
    Searched on the curve published, up to q_end; where f is still above zero there the point lies beyond the curve, and is found on
    the curve carried on straight (along), with False for not on the curve."""
    if f(0.0) <= 0:
        raise ValueError("The pumps' head at shut-off does not clear the system's static head.")
    if f(q_end) <= 0:
        return falling_root(f, 0.0, q_end), True
    hi = 2.0 * q_end
    for _ in range(60):
        if f(hi) <= 0:
            return falling_root(f, q_end, hi), False
        hi *= 2.0
    raise ValueError("No operating point: the pumps' head does not fall to the system's.")


def shaft_power(q: float, head: float, efficiency: float) -> float:
    """The power at a pump's shaft, kW: rho g Q H / eta, Q in m3/s, H in m, eta a fraction."""
    return hydraulics.RHO * hydraulics.G * q * head / (1000.0 * efficiency)


def motor_rating(kw: float) -> float | None:
    """The least standard rating not less than kw (kW), a whisker of rounding forgiven; None beyond the largest."""
    return next((r for r in MOTOR_RATINGS if r >= kw * (1 - 1e-9)), None)
