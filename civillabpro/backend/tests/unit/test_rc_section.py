"""Strain-compatibility section kernel (IS 456:2000, Cl. 39.1) against closed-form values."""

import math

import pytest

from app.engineering import is456
from app.engineering import rc_section as rc

B, D, FCK, FY = 300.0, 450.0, 25.0, 500.0
A3T16 = 3 * math.pi * 16**2 / 4
SYM = [rc.Layer(50.0, A3T16), rc.Layer(D - 50.0, A3T16)]


def test_concrete_stress_follows_fig_21():
    fcd = 0.67 * FCK / 1.5
    assert rc.concrete_stress(-0.001, FCK) == 0.0
    assert rc.concrete_stress(0.001, FCK) == pytest.approx(fcd * 0.75)  # 2(0.5) - 0.5^2
    assert rc.concrete_stress(0.002, FCK) == pytest.approx(fcd)
    assert rc.concrete_stress(0.0035, FCK) == pytest.approx(fcd)


@pytest.mark.parametrize("xu", [20.0, 150.0, 449.9])
def test_stress_block_constants_with_the_neutral_axis_in_the_section(xu):
    # The rounded values of Cl. 38.1 are 0.36 and 0.42: these are the exact ones they come from.
    force, yc = rc.concrete_resultant(B, D, xu, FCK)
    assert force / (FCK * B * xu) == pytest.approx(0.67 / 1.5 * (1 - 4 / 21), rel=1e-12)  # 0.36159
    assert yc / xu == pytest.approx(0.41597, abs=1e-5)


def test_strain_profile_is_continuous_at_xu_equal_to_d_and_tends_to_uniform():
    below = rc.concrete_resultant(B, D, D * (1 - 1e-10), FCK)
    above = rc.concrete_resultant(B, D, D * (1 + 1e-10), FCK)
    assert below[0] == pytest.approx(above[0], rel=1e-8) and below[1] == pytest.approx(above[1], rel=1e-7)
    # Cl. 39.1(b): edge strain = 0.0035 - 0.75 x strain at the least compressed edge
    for xu in (1.2 * D, 2 * D, 10 * D):
        top = rc.strain_at(0.0, xu, D)
        bottom = rc.strain_at(D, xu, D)
        assert top == pytest.approx(0.0035 - 0.75 * bottom, rel=1e-12)
    force, yc = rc.concrete_resultant(B, D, math.inf, FCK)
    assert force == pytest.approx(0.67 / 1.5 * FCK * B * D) and yc == D / 2
    far = rc.concrete_resultant(B, D, 1e4 * D, FCK)
    assert far[0] == pytest.approx(force, rel=1e-6)


def test_displaced_concrete_is_deducted_only_in_compression():
    assert rc.bar_stress(0.003, FCK, FY) == pytest.approx(is456.steel_design_stress(0.003, FY) - rc.concrete_stress(0.003, FCK))
    assert rc.bar_stress(-0.003, FCK, FY) == pytest.approx(-is456.steel_design_stress(0.003, FY))


def test_pure_bending_matches_the_beam_capacity():
    s = rc.at_axial_load(B, D, SYM, FCK, FY, 0.0)
    beam = is456.moment_capacity(FCK, FY, B, D - 50.0, A3T16, A3T16, 50.0)
    # The beam formula uses the rounded 0.36 / 0.42 block: within half a percent.
    assert s.m == pytest.approx(beam.mu, rel=5e-3)
    assert abs(s.p) < 1e-3


def test_axial_load_rises_with_the_neutral_axis_depth():
    prev = -math.inf
    for i in range(300):
        p = rc.state(B, D, SYM, FCK, FY, D * 0.01 * 1e5 ** (i / 299)).p
        assert p >= prev - 1e-6
        prev = p


@pytest.mark.parametrize("fraction", [0.0, 0.1, 0.4, 0.8, 0.99])
def test_solving_for_an_axial_load_returns_that_load(fraction):
    p0 = rc.squash_load(B, D, SYM, FCK, FY)
    s = rc.at_axial_load(B, D, SYM, FCK, FY, fraction * p0)
    assert s.p == pytest.approx(fraction * p0, abs=1e-3 * max(fraction * p0, 1.0))
    assert s.m > 0 or fraction > 0.98


def test_loads_outside_the_section_capacity_have_no_moment():
    p0 = rc.squash_load(B, D, SYM, FCK, FY)
    assert rc.at_axial_load(B, D, SYM, FCK, FY, 1.01 * p0) is None
    assert rc.at_axial_load(B, D, SYM, FCK, FY, -1e9) is None
    assert rc.at_axial_load(B, D, SYM, FCK, FY, p0).xu == math.inf


def test_squash_load_uses_the_stresses_at_strain_0_002():
    fcd = 0.67 / 1.5 * FCK
    fs = is456.steel_design_stress(0.002, FY)
    expected = fcd * (B * D - 2 * A3T16) + fs * 2 * A3T16
    assert rc.squash_load(B, D, SYM, FCK, FY) == pytest.approx(expected)


def test_balanced_state_uses_the_limiting_neutral_axis():
    s = rc.balanced(B, D, SYM, FCK, FY)
    assert s.xu == pytest.approx(is456.xu_max_ratio(FY) * (D - 50.0))
    # the extreme tension row is exactly at its design strength
    e = rc.strain_at(D - 50.0, s.xu, D)
    assert is456.steel_design_stress(e, FY) == pytest.approx(0.87 * FY)


def test_interaction_curve_runs_from_pure_bending_to_the_squash_load():
    curve = rc.interaction_curve(B, D, SYM, FCK, FY)
    ps = [p for _, p in curve]
    assert ps == sorted(ps)
    assert ps[0] == 0.0 and curve[0][0] > 0
    assert ps[-1] == pytest.approx(rc.squash_load(B, D, SYM, FCK, FY))
    assert abs(curve[-1][0]) < 1e-6  # symmetric bars: no moment at uniform strain
    assert max(m for m, _ in curve) > curve[0][0]  # the familiar nose above pure bending


# The circle: rc.Circle against the area and first moment of circular segments, and the rectangle's functions through the shape.

DC = 450.0


def _strips(xu: float, n: int = 20000) -> tuple[float, float]:
    """Force and its depth by strips of exact area: the difference of two circular segments."""
    r = DC / 2

    def seg(y: float) -> float:
        y = min(max(y, 0.0), DC)
        return r * r * math.acos(1 - y / r) - (r - y) * math.sqrt(max(2 * r * y - y * y, 0.0))

    top, kappa = rc.strain_profile(xu, DC)
    f = m = 0.0
    for i in range(n):
        y0, y1 = i * DC / n, (i + 1) * DC / n
        dfi = rc.concrete_stress(top - kappa * (y0 + y1) / 2, FCK) * (seg(y1) - seg(y0))
        f += dfi
        m += dfi * (y0 + y1) / 2
    return f, m / f


@pytest.mark.parametrize("xu", [15.0, 120.0, 225.0, 380.0, DC, 1.3 * DC, 4 * DC])
def test_circle_concrete_matches_exact_strips(xu):
    force, yc = rc.Circle(DC).concrete(xu, FCK)
    f2, y2 = _strips(xu)
    assert force == pytest.approx(f2, rel=2e-6) and yc == pytest.approx(y2, abs=2e-3)


def test_circle_under_uniform_strain_and_with_the_plateau_to_the_axis():
    fcd = 0.67 * FCK / 1.5
    force, yc = rc.Circle(DC).concrete(math.inf, FCK)
    assert force == pytest.approx(fcd * math.pi * DC**2 / 4, rel=1e-12) and yc == DC / 2
    # a neutral axis at the centre: the plateau reaches 3/7 of the radius, then the parabola. Half the circle at most.
    half, _ = rc.Circle(DC).concrete(DC / 2, FCK)
    assert 0.5 * fcd * math.pi * DC**2 / 8 < half < fcd * math.pi * DC**2 / 8


def test_circle_is_continuous_at_xu_equal_to_d():
    below = rc.circle_resultant(DC, DC * (1 - 1e-10), FCK)
    above = rc.circle_resultant(DC, DC * (1 + 1e-10), FCK)
    assert below[0] == pytest.approx(above[0], rel=1e-8) and below[1] == pytest.approx(above[1], rel=1e-7)


def test_rectangle_through_the_shape_is_the_rectangle():
    for xu in (40.0, 300.0, 700.0, math.inf):
        assert rc.section_state(rc.Rectangle(B, D), SYM, FCK, FY, xu) == rc.state(B, D, SYM, FCK, FY, xu)
    assert rc.Rectangle(B, D).area == B * D and rc.Circle(DC).area == pytest.approx(math.pi * DC**2 / 4)


def test_circle_with_symmetric_bars_has_no_moment_at_uniform_strain_and_solves_for_a_load():
    a1 = math.pi * 16**2 / 4
    rs = DC / 2 - 56
    bars = [rc.Layer(DC / 2 - rs * math.cos(2 * math.pi * i / 8), a1) for i in range(8)]
    shape = rc.Circle(DC)
    end = rc.section_state(shape, bars, FCK, FY, math.inf)
    assert end.m == pytest.approx(0.0, abs=1e-3)
    assert end.p == pytest.approx(rc.section_squash(shape, bars, FCK, FY))
    for fraction in (0.0, 0.3, 0.7):
        s = rc.section_at_axial_load(shape, bars, FCK, FY, fraction * end.p)
        assert s is not None and s.p == pytest.approx(fraction * end.p, abs=1.0) and s.m > 0
    assert rc.section_at_axial_load(shape, bars, FCK, FY, 1.01 * end.p) is None
    curve = rc.section_interaction_curve(shape, bars, FCK, FY)
    assert curve[0][1] == 0.0 and curve[-1][1] == pytest.approx(end.p)


# ----------------------------------------------------------------------------- an outline widening below its compression edge

def _layers(shape: rc.Tiered, xu: float, fck: float, n: int = 20000) -> tuple[float, float]:
    """Brute force: thin horizontal layers, each at the Fig. 21 stress of its strain, above and below the depth ``rise``."""
    force = moment = 0.0
    for lo, hi in ((0.0, min(shape.rise, xu)), (min(shape.rise, xu), min(xu, shape.depth))):
        h = (hi - lo) / n
        for i in range(n):
            y = lo + (i + 0.5) * h
            f = rc.concrete_stress(rc.EPS_CU * (1 - y / xu), fck) * shape.width(y) * h
            force += f
            moment += f * y
    return force, moment / force


@pytest.mark.parametrize("xu", [30.0, 120.0, 260.0, 400.0])
@pytest.mark.parametrize("stepped", [False, True])
def test_tiered_outline_integrates_its_pieces_exactly(xu, stepped):
    shape = rc.Tiered(450.0, 2000.0, 600.0, 250.0, stepped)
    force, yc = shape.concrete(xu, FCK)
    f2, y2 = _layers(shape, xu, FCK)
    assert force == pytest.approx(f2, rel=1e-6) and yc == pytest.approx(y2, rel=1e-6)
    assert shape.area == pytest.approx(450 * 250 + 2000 * 350 if stepped else (450 + 2000) / 2 * 250 + 2000 * 350)


def test_a_tiered_rectangle_is_the_rectangle():
    for xu in (10.0, 200.0, 449.0, 900.0):
        assert rc.Tiered(B, B, D, 0.0).concrete(xu, FCK) == pytest.approx(rc.concrete_resultant(B, D, xu, FCK), rel=1e-12)


def test_flexure_steel_of_a_rectangle_is_annex_g_with_the_exact_block():
    # Annex G rounds the block to 0.36 fck and 0.42 xu: the exact block differs by a fraction of a percent
    shape, d = rc.Tiered(1000.0, 1000.0, 500.0, 0.0), 442.0
    for mu in (20e6, 200e6, 600e6):
        ast, xu = rc.flexure_tension_steel(shape, d, mu, FCK, 415.0)
        force, yc = shape.concrete(xu, FCK)
        assert force * (d - yc) == pytest.approx(mu, rel=1e-9) and ast == pytest.approx(force / (0.87 * 415), rel=1e-12)
        assert ast == pytest.approx(is456.design_rectangular(mu, FCK, 415.0, 1000, d, 0).ast_req, rel=3e-3)
    assert rc.flexure_limiting_moment(shape, d, FCK, 415.0) == pytest.approx(is456.limiting_moment(FCK, 415.0, 1000, d), rel=1e-2)
    assert rc.flexure_tension_steel(shape, d, 1.01 * rc.flexure_limiting_moment(shape, d, FCK, 415.0), FCK, 415.0) is None
    assert rc.flexure_tension_steel(shape, d, 0.0, FCK, 415.0) == (0.0, 0.0)


def test_a_narrow_top_needs_more_steel_and_a_deeper_neutral_axis():
    wide, narrow, d = rc.Tiered(2000.0, 2000.0, 600.0, 0.0), rc.Tiered(450.0, 2000.0, 600.0, 400.0), 540.0
    a1, x1 = rc.flexure_tension_steel(wide, d, 400e6, FCK, 415.0)
    a2, x2 = rc.flexure_tension_steel(narrow, d, 400e6, FCK, 415.0)
    assert a2 > a1 and x2 > x1
    assert rc.flexure_limiting_moment(narrow, d, FCK, 415.0) < rc.flexure_limiting_moment(wide, d, FCK, 415.0)
