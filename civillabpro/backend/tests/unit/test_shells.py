"""The shells of revolution (engineering/shells.py) against classical solutions: the membrane state, Timoshenko's long tank with a
fixed or a hinged foot, the short wall as a beam, the equilibrium of the wall as a whole, superposition, continuity where the
pressure steps, and the dome's statics."""

from __future__ import annotations

import math

import pytest

from app.engineering import shells as sh

GAMMA = 9.81


def water(d: float) -> sh.Pressure:
    return ((0.0, GAMMA * d), (d, 0.0))


def grid(h: float, n: int = 400) -> list[float]:
    return [h * i / n for i in range(n + 1)]


def test_membrane_free_foot_and_top() -> None:
    cyl = sh.Cylinder(8.0, 0.3, 5.0, 0.2, "free", "free")
    xs = grid(5.0, 50)
    f = sh.solve(cyl, [water(5.0)], xs)
    for x, n, m in zip(xs, f.hoop, f.moment, strict=True):
        assert n == pytest.approx(GAMMA * (5.0 - x) * 8.0, abs=1e-6)
        assert m == pytest.approx(0.0, abs=1e-9)
    assert f.foot_shear == pytest.approx(0.0, abs=1e-9)


def test_long_tank_fixed_foot_against_timoshenko() -> None:
    """Timoshenko and Woinowsky-Krieger, the tank with a built-in foot: M_0 = (1 - 1/(beta d)) gamma a d t / sqrt(12 (1 - nu^2)) with
    the liquid's face in tension, Q_0 = gamma a t (2 beta d - 1) / sqrt(12 (1 - nu^2)); the top far enough not to matter."""
    a, t, d, nu = 4.0, 0.2, 12.0, 0.2
    cyl = sh.Cylinder(a, t, d, nu, "fixed", "free")
    assert cyl.beta * d > 12
    f = sh.solve(cyl, [water(d)], [0.0, d / 2.0])
    root = math.sqrt(12.0 * (1.0 - nu * nu))
    bd = cyl.beta * d
    assert f.moment[0] == pytest.approx(-(1.0 - 1.0 / bd) * GAMMA * a * d * t / root, rel=1e-6)
    assert f.foot_shear == pytest.approx(GAMMA * a * t * (2.0 * bd - 1.0) / root, rel=1e-6)
    assert f.shear[0] == pytest.approx(f.foot_shear, rel=1e-9)
    # far from the foot the ring carries the liquid alone
    assert f.hoop[1] == pytest.approx(GAMMA * (d - d / 2.0) * a, rel=1e-4)


def test_long_tank_hinged_foot_against_timoshenko() -> None:
    """A hinged foot: w = gamma a^2 / (E t) [d - x - d e^(-beta x) cos beta x], no moment at the foot, Q_0 = gamma a t beta d /
    sqrt(12 (1 - nu^2)), the greatest moment where tan beta x = 1 ... checked against the closed form at a few heights."""
    a, t, d, nu = 4.0, 0.2, 12.0, 0.2
    cyl = sh.Cylinder(a, t, d, nu, "hinged", "free")
    b = cyl.beta
    xs = [0.0, 0.5, 1.0, 2.0]
    f = sh.solve(cyl, [water(d)], xs)
    root = math.sqrt(12.0 * (1.0 - nu * nu))
    assert f.moment[0] == pytest.approx(0.0, abs=1e-9)
    assert f.foot_shear == pytest.approx(GAMMA * a * t * b * d / root, rel=1e-6)
    for x, n, m in zip(xs, f.hoop, f.moment, strict=True):
        e = math.exp(-b * x)
        assert n == pytest.approx(GAMMA * a * (d - x - d * e * math.cos(b * x)), rel=1e-6, abs=1e-6)
        # M = -D w'' = (D / E) gamma a^2 / t x d 2 beta^2 e^(-beta x) sin beta x: the outer face in tension above the hinge
        assert m == pytest.approx(cyl.rigidity * GAMMA * a * a / t * d * 2.0 * b * b * e * math.sin(b * x), rel=1e-6, abs=1e-9)


def test_short_wall_is_a_cantilever_and_a_propped_cantilever() -> None:
    """A wall too short for its rings to matter: fixed and free, the liquid's moment at the foot gamma d^3 / 6; fixed and held at the
    top, gamma d^3 / 15 (the propped cantilever under a triangular load greatest at the fixed end)."""
    a, t, d = 60.0, 0.6, 1.0
    cyl = sh.Cylinder(a, t, d, 0.2, "fixed", "free")
    assert cyl.beta * d < 0.25
    f = sh.solve(cyl, [water(d)], [0.0])
    assert f.moment[0] == pytest.approx(-GAMMA * d ** 3 / 6.0, rel=2e-3)
    assert f.foot_shear == pytest.approx(GAMMA * d * d / 2.0, rel=2e-3)
    f = sh.solve(sh.Cylinder(a, t, d, 0.2, "fixed", "hinged"), [water(d)], [0.0])
    assert f.moment[0] == pytest.approx(-GAMMA * d ** 3 / 15.0, rel=2e-3)
    assert f.top_force == pytest.approx(GAMMA * d * d / 10.0, rel=2e-3)  # the prop: w L / 10 of the triangle's total w L / 2


def _integrate(fn: object, h: float, n: int = 2000) -> float:
    xs = grid(h, n)
    ys = [fn(x) for x in xs]  # type: ignore[operator]
    step = h / n
    return step / 3.0 * (ys[0] + ys[-1] + 4.0 * sum(ys[1:-1:2]) + 2.0 * sum(ys[2:-1:2]))


@pytest.mark.parametrize("foot,top", [("fixed", "free"), ("hinged", "free"), ("fixed", "hinged"), ("hinged", "hinged"), ("free", "hinged")])
def test_equilibrium_of_the_whole_wall(foot: str, top: str) -> None:
    """The pressure the rings do not carry is carried at the foot and the top: the integral of p - N_theta / R up the wall equals
    the foot's and the top's holds."""
    a, t, h = 10.0, 0.35, 6.0
    earth = ((0.0, -30.0), (2.5, -12.0), (4.0, -4.0), (4.0, 0.0))
    cyl = sh.Cylinder(a, t, h, 0.2, foot, top)  # type: ignore[arg-type]
    xs = grid(h, 2000)
    f = sh.solve(cyl, [water(5.4), earth], xs)
    hoop = dict(zip(xs, f.hoop, strict=True))
    pressure = GAMMA * 5.4 ** 2 / 2.0 - (30.0 + 12.0) / 2.0 * 2.5 - (12.0 + 4.0) / 2.0 * 1.5  # exactly, the pressures' areas
    load = pressure - _integrate(lambda x: hoop[x] / a, h)  # the rings' share is smooth
    assert load == pytest.approx(f.foot_shear + f.top_force, rel=1e-6, abs=1e-6)


def test_superposition_and_continuity_at_a_step() -> None:
    cyl = sh.Cylinder(7.5, 0.3, 5.0, 0.2, "fixed", "free")
    one, two = water(4.6), ((0.0, -20.0), (3.0, -8.0), (3.0, 0.0))  # a pressure that steps at 3 m
    xs = [0.0, 1.0, 2.999999, 3.0, 3.000001, 4.0, 5.0]
    both = sh.solve(cyl, [one, two], xs)
    a, b = sh.solve(cyl, [one], xs), sh.solve(cyl, [two], xs)
    for k in range(len(xs)):
        assert both.hoop[k] == pytest.approx(a.hoop[k] + b.hoop[k], abs=1e-6)
        assert both.moment[k] == pytest.approx(a.moment[k] + b.moment[k], abs=1e-9)
    # the forces do not jump where the pressure does
    assert both.hoop[2] == pytest.approx(both.hoop[4], abs=1e-4)
    assert both.moment[2] == pytest.approx(both.moment[4], abs=1e-6)
    assert both.shear[2] == pytest.approx(both.shear[4], abs=1e-4)


def test_held_top_takes_no_ring_tension() -> None:
    cyl = sh.Cylinder(7.5, 0.3, 5.0, 0.2, "fixed", "hinged")
    f = sh.solve(cyl, [water(4.7)], [5.0])
    assert f.hoop[0] == pytest.approx(0.0, abs=1e-9)
    assert f.moment[0] == pytest.approx(0.0, abs=1e-9)
    # the roof's hold is the shear at the top, either way: the foot's wave may pull the top inward
    assert f.top_force == pytest.approx(-f.shear[0], abs=1e-12)


def test_refusals() -> None:
    with pytest.raises(ValueError, match="radius, a thickness and a height"):
        sh.Cylinder(0.0, 0.3, 5.0, 0.2, "fixed", "free")
    with pytest.raises(ValueError, match="not on the wall"):
        sh.solve(sh.Cylinder(5.0, 0.3, 4.0, 0.2, "fixed", "free"), [water(3.0)], [4.5])
    with pytest.raises(ValueError, match="rise of not more than half"):
        sh.Dome(10.0, 6.0)


def test_dome_statics() -> None:
    dome = sh.Dome(30.0, 4.5)
    assert dome.radius == pytest.approx((15.0 ** 2 + 4.5 ** 2) / 9.0)
    assert math.sin(dome.angle) == pytest.approx(15.0 / dome.radius)
    assert dome.surface == pytest.approx(2.0 * math.pi * dome.radius * 4.5)
    g, q = 3.6, 0.75
    h, v = sh.dome_thrust(dome, g, q)
    # the foot carries the dome's weight on its surface and the load on its plan
    assert v * math.pi * 30.0 == pytest.approx(g * dome.surface + q * math.pi * 15.0 ** 2, rel=1e-12)
    assert h == pytest.approx(v / math.tan(dome.angle), rel=1e-12)
    # at the crown both forces are alike, and the weight's ring force turns to tension at 51.8 deg
    n_phi, n_theta = sh.dome_forces(dome, g, q, 0.0)
    assert n_phi == pytest.approx(n_theta) == pytest.approx(-(g + q) * dome.radius / 2.0)
    turn = math.acos((math.sqrt(5.0) - 1.0) / 2.0)
    assert sh.dome_forces(dome, g, 0.0, turn)[1] == pytest.approx(0.0, abs=1e-9)
    assert sh.dome_forces(dome, g, 0.0, turn + 0.01)[1] > 0
    # Zoelly's critical pressure
    assert sh.classical_buckling(1.0, 0.1, 10.0, 0.0) == pytest.approx(2.0 * 1e-4 / math.sqrt(3.0))
