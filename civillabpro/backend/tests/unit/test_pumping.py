"""The pumps' kernel (app.engineering.pumping) and the water's vapour head (app.engineering.hydraulics): a curve read straight between its
points and carried on beyond them, the root of a falling function, the operating point on and beyond a curve, the shaft power and the
motors' ratings. The pump selection that uses them is tested in test_pumps.py and checked by hand in tests/handcheck/check_pumps.py."""

import math

import pytest

from app.engineering import hydraulics, pumping


def test_a_curve_is_read_straight_between_its_points_and_carried_on_beyond_them():
    xs, ys = [0.0, 1.0, 3.0], [10.0, 8.0, 2.0]
    assert pumping.along(xs, ys, 0.0) == 10.0 and pumping.along(xs, ys, 3.0) == 2.0
    assert pumping.along(xs, ys, 0.5) == pytest.approx(9.0) and pumping.along(xs, ys, 2.0) == pytest.approx(5.0)
    assert pumping.along(xs, ys, 4.0) == pytest.approx(-1.0)  # the last segment carried on
    assert pumping.along(xs, ys, -1.0) == pytest.approx(12.0)  # and the first, backwards
    with pytest.raises(ValueError):
        pumping.along([0.0], [1.0], 0.0)


def test_the_root_of_a_falling_function_is_found_between_its_bounds():
    assert pumping.falling_root(lambda x: 3.0 - 2.0 * x, 0.0, 10.0) == pytest.approx(1.5, abs=1e-10)
    assert pumping.falling_root(lambda x: 1.0 - x ** 3, 0.0, 2.0) == pytest.approx(1.0, abs=1e-10)
    with pytest.raises(ValueError):
        pumping.falling_root(lambda x: 1.0 + x, 0.0, 1.0)


def test_the_operating_point_on_the_curve_and_beyond_it():
    def pump(q):
        return pumping.along([0.0, 0.1, 0.2], [50.0, 45.0, 35.0], q)

    def balance(static):
        return lambda q: pump(q) - (static + 400.0 * q * q)

    q, on = pumping.operating_flow(balance(30.0), 0.2)
    assert on and pump(q) == pytest.approx(30.0 + 400.0 * q * q, abs=1e-9) and 0.1 < q < 0.2
    q, on = pumping.operating_flow(balance(5.0), 0.2)  # a low lift runs the pump out beyond its last point
    assert not on and q > 0.2 and pump(q) == pytest.approx(5.0 + 400.0 * q * q, abs=1e-9)
    with pytest.raises(ValueError, match="shut-off"):
        pumping.operating_flow(balance(55.0), 0.2)


def test_the_shaft_power_and_the_motor_ratings():
    assert pumping.shaft_power(0.2, 60.0, 0.8) == pytest.approx(1000 * 9.81 * 0.2 * 60.0 / 0.8 / 1000)
    ratings = pumping.MOTOR_RATINGS
    assert list(ratings) == sorted(set(ratings)) and ratings[0] == 0.37 and ratings[-1] == 1000.0 and 9.3 in ratings
    assert pumping.motor_rating(160.0) == 160.0 and pumping.motor_rating(160.0 * (1 + 1e-12)) == 160.0  # rounding forgiven
    assert pumping.motor_rating(160.5) == 200.0 and pumping.motor_rating(0.1) == 0.37
    assert pumping.motor_rating(1000.5) is None


def test_the_vapour_head_rises_with_the_temperature_to_the_atmosphere_at_the_boiling_point():
    assert hydraulics.vapour_head(20.0) == pytest.approx(hydraulics.VAPOUR_HEAD, abs=0.005)  # the main's constant at about 20 degrees
    assert hydraulics.vapour_head(30.0) == pytest.approx(4243 / 9810, rel=0.005)  # 4.24 kPa as the steam tables give it
    assert hydraulics.vapour_head(100.0) == pytest.approx(hydraulics.atmospheric_head(0.0), rel=0.001)  # water boils at the sea's level
    heads = [hydraulics.vapour_head(t) for t in range(0, 51, 5)]
    assert all(b > a for a, b in zip(heads, heads[1:], strict=False)) and math.isfinite(heads[0])
