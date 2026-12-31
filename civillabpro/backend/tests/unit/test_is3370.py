"""The IS 3370 kernel: a section in flexure with direct tension, at collapse and in service, against IS 456's own functions where they
meet (pure flexure) and against statics where they do not."""

from __future__ import annotations

import math

import pytest

from app.engineering import is456, is3370, serviceability
from app.engineering.is3370 import Layer

B, H = 1000.0, 450.0
NEAR, FAR = Layer(913.9, 397.0), Layer(804.2, 53.0)
M = is3370.long_term_ratio(30)


def _forces(cs: is3370.Cracked, near: Layer, far: Layer, m: float) -> tuple[float, float]:
    """The tension and the moment about the mid-depth the strain plane of a section in flexure gives back (tension positive)."""
    ec = is456.ES / m
    kappa = (cs.eps_near - cs.eps_far) / H

    def eps(z: float) -> float:
        return cs.eps_far + kappa * z

    forces = [(near.area * is456.ES * eps(near.depth), near.depth), (-0.5 * B * cs.x * ec * kappa * cs.x, cs.x / 3.0)]
    far_force = far.area * is456.ES * eps(far.depth) - (far.area * ec * eps(far.depth) if far.depth < cs.x else 0.0)
    forces.append((far_force, far.depth))
    return sum(f for f, _ in forces), sum(f * (z - H / 2.0) for f, z in forces)


def test_pure_flexure_is_the_cracked_section_of_is456():
    cs = is3370.cracked(B, H, NEAR, FAR, M, 77.25e6, 0.0)
    ref = serviceability.cracked_section(B, B, 0.0, NEAR.depth, NEAR.area, FAR.area, FAR.depth, M)
    assert cs.kind == "flexure" and cs.x == pytest.approx(ref.x, rel=1e-9)
    assert cs.fs == pytest.approx(serviceability.steel_stress(M, 77.25e6, NEAR.depth, ref.x, ref.i_r), rel=1e-9)


@pytest.mark.parametrize("moment, tension", [(77.25e6, 0.0), (41.8e6, 59.5e3), (30e6, 150e3), (60e6, 300e3)])
def test_the_strain_plane_in_flexure_carries_the_moment_and_the_tension(moment, tension):
    cs = is3370.cracked(B, H, NEAR, FAR, M, moment, tension)
    assert cs.kind == "flexure" and 0 < cs.x < NEAR.depth
    n, mm = _forces(cs, NEAR, FAR, M)
    assert n == pytest.approx(tension, abs=1e-6 * moment / H + 1e-6) and mm == pytest.approx(moment, rel=1e-6)


def test_direct_tension_with_bars_alike_at_both_faces_shares_it_equally():
    cs = is3370.cracked(B, H, Layer(1000.0, 400.0), Layer(1000.0, 50.0), M, 0.0, 300e3)
    assert cs.kind == "tension" and cs.fs == pytest.approx(150.0) and cs.eps_near == pytest.approx(cs.eps_far)


def test_the_section_turns_from_flexure_to_tension_without_a_step():
    fn0 = M * NEAR.area * NEAR.depth + M * FAR.area * FAR.depth
    fm0 = M * NEAR.area * NEAR.depth * (NEAR.depth - H / 2.0) + M * FAR.area * FAR.depth * (FAR.depth - H / 2.0)
    e = fm0 / fn0  # the eccentricity at which the neutral axis reaches the far face
    n = 200e3
    above, below = is3370.cracked(B, H, NEAR, FAR, M, n * e * (1 + 1e-7), n), is3370.cracked(B, H, NEAR, FAR, M, n * e * (1 - 1e-7), n)
    assert (above.kind, below.kind) == ("flexure", "tension") and above.fs == pytest.approx(below.fs, rel=1e-5)


def test_a_moment_towards_the_far_face_leaves_the_near_face_uncracked():
    assert is3370.cracked(B, H, NEAR, FAR, M, -50e6, 0.0).kind == "compression"
    assert is3370.crack_width(B, H, NEAR, FAR, M, -50e6, 0.0, 120.0, 45.0, 0.2).width == 0.0
    assert is3370.cracked(B, H, NEAR, FAR, M, -50e6, 10e3).kind == "compression"  # the resultant beyond the far bars


def test_the_crack_width_in_flexure_is_annex_f():
    moment, acr, c = 77.25e6, is3370.a_cr(220.0, 45.0, 16.0), 45.0
    w = is3370.crack_width(B, H, NEAR, FAR, M, moment, 0.0, acr, c, 0.2)
    ref = serviceability.cracked_section(B, B, 0.0, NEAR.depth, NEAR.area, FAR.area, FAR.depth, M)
    fs = serviceability.steel_stress(M, moment, NEAR.depth, ref.x, ref.i_r)
    eps1 = fs / is456.ES * (H - ref.x) / (NEAR.depth - ref.x)
    eps_m = serviceability.mean_strain(eps1, B, H, ref.x, H, NEAR.area, NEAR.depth)
    assert w.kind == "flexure" and w.width == pytest.approx(serviceability.crack_width(acr, c, eps_m, H, ref.x), rel=1e-9)
    assert 0 < is3370.crack_width(B, H, NEAR, FAR, M, moment, 0.0, acr, c, 0.1).width < w.width  # the stiffening 1.5 times


def test_the_crack_width_in_direct_tension():
    near, far = Layer(1000.0, 400.0), Layer(1000.0, 50.0)
    acr = is3370.a_cr(200.0, 45.0, 16.0)
    w = is3370.crack_width(B, H, near, far, M, 0.0, 600e3, acr, 45.0, 0.2)
    eps1 = 300.0 / is456.ES
    assert w.kind == "tension" and w.width == pytest.approx(3.0 * acr * (eps1 - 2.0 * B * H / (3.0 * is456.ES * 2000.0)))
    assert is3370.crack_width(B, H, near, far, M, 0.0, 60e3, acr, 45.0, 0.2).width == 0.0  # the stiffening outweighs the strain


def test_a_cr():
    assert is3370.a_cr(250.0, 45.0, 16.0) == pytest.approx(math.hypot(125.0, 53.0) - 8.0)


def test_steel_at_collapse_in_pure_flexure_is_annex_g():
    st = is3370.tension_steel(B, H, 397.0, 53.0, 30, 500, 1.5 * 77.25e6, 0.0)
    assert st.kind == "large" and st.area == pytest.approx(is456.design_rectangular(1.5 * 77.25e6, 30, 500, B, 397.0, 53.0).ast_req, rel=1e-9)


def test_steel_at_collapse_in_direct_tension_and_across_the_eccentricities():
    assert is3370.tension_steel(B, H, 400.0, 50.0, 30, 500, 0.0, 300e3).area == pytest.approx(150e3 / (0.87 * 500))
    nu = 200e3
    mu0 = nu * (400.0 - H / 2.0)  # the resultant at the near bars: the two branches meet
    large = is3370.tension_steel(B, H, 400.0, 50.0, 30, 500, mu0 * (1 + 1e-9), nu)
    small = is3370.tension_steel(B, H, 400.0, 50.0, 30, 500, mu0 * (1 - 1e-9), nu)
    assert (large.kind, small.kind) == ("large", "small") and large.area == pytest.approx(small.area, rel=1e-6)
    assert large.area == pytest.approx(nu / (0.87 * 500), rel=1e-6)


def test_steel_beyond_the_limiting_moment_is_infinite():
    st = is3370.tension_steel(B, 200.0, 155.0, 45.0, 30, 500, 1e9, 0.0)
    assert math.isinf(st.area) and st.m_s > st.m_lim


def test_surface_zones_and_the_least_steel():
    assert is3370.surface_zones(450.0) == (225.0, 225.0) and is3370.surface_zones(600.0) == (250.0, 250.0)
    assert is3370.surface_zones(450.0, on_ground=True) == (225.0, 100.0) and is3370.surface_zones(150.0, on_ground=True) == (75.0, 75.0)
    assert is3370.least_ratio(500, small=False) == 0.0035 and is3370.least_ratio(500, small=True) == 0.0024
    assert is3370.least_ratio(250, small=False) == 0.0064 and is3370.least_ratio(250, small=True) == 0.0040
    assert is3370.least_steel(225.0, 500, small=False) == pytest.approx(787.5)


def test_the_long_term_modular_ratio():
    assert is3370.long_term_ratio(30) == pytest.approx(200000.0 / (2500.0 * math.sqrt(30.0)))


def test_refusals():
    with pytest.raises(ValueError, match="both faces"):
        is3370.cracked(B, H, NEAR, Layer(0.0, 53.0), M, 1e6, 0.0)
    with pytest.raises(ValueError, match="negative"):
        is3370.cracked(B, H, NEAR, FAR, M, 1e6, -1.0)
    with pytest.raises(ValueError, match="negative"):
        is3370.tension_steel(B, H, 397.0, 53.0, 30, 500, 1e6, -1.0)
