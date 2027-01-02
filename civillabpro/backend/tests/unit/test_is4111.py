"""The IS 4111 (Part 1) kernel: the chambers by the depth at the edges of their ranges, the chambers a shape may have, and the
values the manhole schedule checks against."""

import pytest

from app.engineering import is4111
from app.engineering.is4111 import Chamber, chamber_for_depth, chambers


@pytest.mark.parametrize("depth, size", [(0.5, 900.0), (0.9, 900.0), (1.65, 900.0), (1.651, 1200.0), (2.30, 1200.0), (2.301, 1500.0),
                                         (9.0, 1500.0), (9.001, 1800.0), (14.0, 1800.0)])
def test_circular_chambers_by_the_depth(depth, size):
    c = chamber_for_depth("circular", depth)
    assert c is not None and (c.shape, c.length, c.width) == ("circular", size, size)


@pytest.mark.parametrize("depth, shape, length, width", [
    (0.5, "rectangular", 900.0, 800.0), (0.899, "rectangular", 900.0, 800.0),  # less than 0.9 m
    (0.9, "rectangular", 1200.0, 900.0), (2.5, "rectangular", 1200.0, 900.0),
    (2.501, "circular", 1500.0, 1500.0), (9.5, "circular", 1800.0, 1800.0),  # deeper than the rectangular sizes go: circular
])
def test_rectangular_chambers_by_the_depth(depth, shape, length, width):
    c = chamber_for_depth("rectangular", depth)
    assert c is not None and (c.shape, c.length, c.width) == (shape, length, width)


def test_deeper_than_the_sizes_serve():
    assert chamber_for_depth("circular", 14.001) is None and chamber_for_depth("rectangular", 20.0) is None
    assert is4111.GREATEST_DEPTH_M == 14.0


def test_a_larger_chamber_serves_every_shallower_depth_and_the_shallowest_rectangular_only_below_its_depth():
    big = Chamber("circular", 1500.0, 1500.0, 9.0)
    assert big.serves(0.3) and big.serves(9.0) and not big.serves(9.01)
    shallow = is4111.RECTANGULAR_CHAMBERS[0]
    assert shallow.serves(0.899) and not shallow.serves(0.9)


def test_the_chambers_of_each_shape_smallest_first():
    assert [c.name() for c in chambers("circular")] == ["900 mm dia", "1200 mm dia", "1500 mm dia", "1800 mm dia"]
    # a rectangular manhole's two chambers, then the circular ones wider than them
    assert [c.name() for c in chambers("rectangular")] == ["900 x 800 mm", "1200 x 900 mm", "1200 mm dia", "1500 mm dia", "1800 mm dia"]


def test_the_values_checked_against():
    assert (is4111.OPENING_MM, is4111.STEP_SPACING_MM, is4111.WORKING_HEIGHT_M) == (560.0, 300.0, 2.0)
    assert is4111.CODE == "IS 4111 (Part 1):1986"
