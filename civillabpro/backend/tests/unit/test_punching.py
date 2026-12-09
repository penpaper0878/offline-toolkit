"""The critical section's properties for a moment carried by eccentric shear (Cl. 31.3.3, 31.6.2.2; STR-049)."""

from __future__ import annotations

import math

import pytest

from app.engineering.punching import Piece, Section, alpha, rectangle, stress, transfer


def test_a_square_section_sends_six_tenths_through_flexure():
    assert alpha(1000, 1000) == pytest.approx(0.6)
    assert alpha(800, 1200) == pytest.approx(1 / (1 + 2 / 3 * math.sqrt(800 / 1200)))


@pytest.mark.parametrize(("a1", "a2", "d"), [(750, 600, 450), (1200, 900, 600), (500, 1500, 300)])
def test_a_closed_rectangle_has_the_textbook_j(a1, a2, d):
    s = Section(rectangle(-a1 / 2, a1 / 2, -a2 / 2, a2 / 2), d)
    assert s.length == pytest.approx(2 * (a1 + a2))
    assert s.centroid("x") == pytest.approx(0) and s.centroid("y") == pytest.approx(0)
    assert s.j("x") == pytest.approx(d * a1 ** 3 / 6 + a1 * d ** 3 / 6 + d * a2 * a1 ** 2 / 2)
    assert s.j("y") == pytest.approx(d * a2 ** 3 / 6 + a2 * d ** 3 / 6 + d * a1 * a2 ** 2 / 2)
    assert s.extent("x") == a1 and s.reach("x", 1) == pytest.approx(a1 / 2) and s.reach("x", -1) == pytest.approx(a1 / 2)


def test_a_section_open_at_an_edge_has_the_textbook_edge_properties():
    """Three sides: open along the edge at x = 0, b1 deep into the slab, b2 along the edge."""
    b1, b2, d = 700.0, 900.0, 400.0
    s = Section((Piece(0, -b2 / 2, b1, -b2 / 2), Piece(b1, -b2 / 2, b1, b2 / 2), Piece(b1, b2 / 2, 0, b2 / 2)), d)
    c_ab = b1 ** 2 / (2 * b1 + b2)  # from the inner face to the centroid
    assert s.length == pytest.approx(2 * b1 + b2)
    assert s.centroid("x") == pytest.approx(b1 - c_ab)
    j = 2 * (d * b1 ** 3 / 12 + b1 * d ** 3 / 12 + b1 * d * (b1 / 2 - c_ab) ** 2) + b2 * d * c_ab ** 2
    assert s.j("x") == pytest.approx(j)
    assert s.reach("x", 1) == pytest.approx(c_ab)  # the inner face
    assert s.reach("x", -1) == pytest.approx(b1 - c_ab)  # the open ends at the edge
    assert s.extent("x") == b1 and s.extent("y") == b2


def test_the_stress_adds_the_shear_shares_of_both_moments():
    a1, a2, d = 900.0, 750.0, 450.0
    s = Section(rectangle(0, a1, 0, a2), d)
    v, mx, my = 600e3, 150e6, -80e6
    tau, tx, ty = stress(s, v, mx, my)
    gx = 1 - 1 / (1 + 2 / 3 * math.sqrt(a1 / a2))
    gy = 1 - 1 / (1 + 2 / 3 * math.sqrt(a2 / a1))
    jx = d * a1 ** 3 / 6 + a1 * d ** 3 / 6 + d * a2 * a1 ** 2 / 2
    jy = d * a2 ** 3 / 6 + a2 * d ** 3 / 6 + d * a1 * a2 ** 2 / 2
    assert tx.gamma == pytest.approx(gx) and ty.gamma == pytest.approx(gy)
    assert tau == pytest.approx(v / (2 * (a1 + a2) * d) + gx * mx * (a1 / 2) / jx + gy * abs(my) * (a2 / 2) / jy)
    assert stress(s, v)[0] == pytest.approx(v / (2 * (a1 + a2) * d))  # no moment, no change


def test_an_unbalanced_moment_loads_the_side_it_turns_towards():
    b1, b2, d = 700.0, 900.0, 400.0
    s = Section((Piece(0, -b2 / 2, b1, -b2 / 2), Piece(b1, -b2 / 2, b1, b2 / 2), Piece(b1, b2 / 2, 0, b2 / 2)), d)
    towards_inner, towards_edge = transfer(s, "x", 100e6), transfer(s, "x", -100e6)
    assert towards_inner.c < towards_edge.c and towards_inner.tau < towards_edge.tau
    assert transfer(s, "x", 0.0).tau == 0.0


def test_a_piece_runs_along_an_axis():
    with pytest.raises(ValueError, match="along x or along y"):
        Piece(0, 0, 100, 100)
