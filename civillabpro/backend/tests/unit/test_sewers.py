"""The gravity sewer kernel (SEW-001): a circular pipe part full by Manning's formula, its depth and velocity for a flow, and the slopes
that give a flow a depth or a velocity; the CPHEEO sewerage manual's bands; the ticks of a distance axis. The network engine's own
tests are in test_sewer_network.py; its arithmetic is in the hand check, tests/handcheck/check_sewer_network.py."""

import math

import pytest

from app.engineering import cpheeo_sewerage as cps
from app.engineering import sewers as sw
from app.engineering.charts import distance_ticks


def test_a_pipe_full_and_half_full():
    v, q = sw.full_bore(0.2, 0.01, 0.013)  # 200 mm at 1 in 100
    assert v == pytest.approx(0.05 ** (2 / 3) * 0.1 / 0.013) and v == pytest.approx(1.044007, abs=1e-6)
    assert q == pytest.approx(v * math.pi * 0.04 / 4)
    assert sw.ratios(0.5) == pytest.approx((0.5, 1.0))  # half full: half the area, the full bore's hydraulic radius
    assert (sw.velocity_ratio(0.5), sw.discharge_ratio(0.5)) == pytest.approx((1.0, 0.5))
    assert sw.ratios(1.0) == pytest.approx((1.0, 1.0)) and sw.ratios(0.0) == (0.0, 0.0) and sw.ratios(-0.1) == (0.0, 0.0)
    assert sw.ratios(1e-300) == (0.0, 0.0)  # an angle that rounds to nought is a dry pipe
    assert sw.central_angle(0.5) == pytest.approx(math.pi) and sw.central_angle(1.0) == pytest.approx(2 * math.pi)


def test_the_greatest_discharge_and_velocity_lie_below_the_crown():
    assert sw.Y_PEAK == pytest.approx(0.938182, abs=1e-6) and sw.Q_PEAK == pytest.approx(1.075706, abs=1e-6)
    ys = [k / 10_000 for k in range(1, 10_001)]
    assert max(ys, key=sw.discharge_ratio) == pytest.approx(sw.Y_PEAK, abs=1e-4)
    y_v = max(ys, key=sw.velocity_ratio)  # the velocity is greatest at about 0.81 of the bore, some 1.14 times the full bore's
    assert y_v == pytest.approx(0.8128, abs=1e-3) and sw.velocity_ratio(y_v) == pytest.approx(1.1400, abs=1e-4)
    assert sw.discharge_ratio(0.8) == pytest.approx(0.977467, abs=1e-6)


@pytest.mark.parametrize("y", [0.01, 0.1, 0.25, 0.5, 0.8, 0.9, 0.938])
def test_the_depths_for_a_discharge_and_an_area_invert_the_ratios(y):
    assert sw.depth_for_discharge(sw.discharge_ratio(y)) == pytest.approx(y, abs=1e-12)
    assert sw.depth_for_area(sw.ratios(y)[0]) == pytest.approx(y, abs=1e-12)


def test_a_share_no_depth_carries_is_refused():
    with pytest.raises(ValueError, match="No depth carries"):
        sw.depth_for_discharge(1.08)
    with pytest.raises(ValueError, match="is not a depth"):
        sw.depth_for_area(1.2)
    assert sw.depth_for_discharge(0.0) == pytest.approx(0.0, abs=1e-12) and sw.depth_for_area(1.0) == pytest.approx(1.0)


def test_a_flow_at_a_slope_and_one_that_would_surcharge():
    f = sw.flow(0.00675, 0.2, 1 / 107.76, 0.013)
    assert f is not None and f.y == pytest.approx(0.3138, abs=1e-4) and f.v == pytest.approx(0.8, abs=1e-4)
    full = sw.full_bore(0.2, 0.005, 0.013)[1]
    assert sw.flow(full * 1.08, 0.2, 0.005, 0.013) is None  # beyond what the bore carries at any depth
    near_top = sw.flow(full * 1.07, 0.2, 0.005, 0.013)
    assert near_top is not None and 0.88 < near_top.y < sw.Y_PEAK


def test_the_slopes_for_a_depth_and_for_a_velocity():
    q, d, n = 0.00675, 0.2, 0.013
    s = sw.slope_for_depth(q, d, n, 0.8)
    f = sw.flow(q, d, s, n)
    assert f is not None and f.y == pytest.approx(0.8, abs=1e-9) and 1 / s == pytest.approx(2255.8, abs=0.1)
    for v in (0.6, 0.8, 3.0):
        s_v = sw.slope_at_velocity(q, d, n, v)
        assert s_v is not None
        f = sw.flow(q, d, s_v, n)
        assert f is not None and f.v == pytest.approx(v, rel=1e-9)
    assert 1 / sw.slope_at_velocity(q, d, n, 0.8) == pytest.approx(107.76, abs=0.01)
    # steeper, faster: at a fixed flow the velocity grows with the slope
    vs = [sw.flow(q, d, s_, n).v for s_ in (0.001, 0.005, 0.02, 0.1)]
    assert vs == sorted(vs)
    # a flow too large to run as slowly as 0.3 m/s at any depth below the greatest discharge's
    assert sw.slope_at_velocity(0.04, 0.2, n, 0.3) is None
    with pytest.raises(ValueError, match="needs a flow and a velocity"):
        sw.slope_at_velocity(0.0, d, n, 0.8)
    with pytest.raises(ValueError, match="needs a flow and a velocity"):
        sw.slope_at_velocity(q, d, n, 0.0)


def test_the_manuals_bands():
    assert [cps.peak_factor(p) for p in (1, 20_000, 20_001, 50_000, 50_001, 750_000, 750_001)] == [3.0, 3.0, 2.5, 2.5, 2.25, 2.25, 2.0]
    assert [cps.manhole_spacing(b) for b in (150, 300, 301, 600, 900, 1200, 1500, 1501, 3000)] == [30, 30, 75, 75, 90, 120, 250, 300, 300]
    assert cps.MATERIALS["rcc"][1] == 0.013 and cps.MATERIALS["plastic"][1] == 0.011 and cps.CODE == "CPHEEO Sewerage Manual:2013"
    assert list(cps.RCC_BORES) == sorted(set(cps.RCC_BORES))


def test_the_ticks_of_a_distance():
    assert distance_ticks(330) == [0, 50, 100, 150, 200, 250, 300, 350]
    assert distance_ticks(3680) == [0, 500, 1000, 1500, 2000, 2500, 3000, 3500, 4000]
    assert distance_ticks(80) == [0, 10, 20, 30, 40, 50, 60, 70, 80]
    assert distance_ticks(17) == [0, 2.5, 5, 7.5, 10, 12.5, 15, 17.5]
