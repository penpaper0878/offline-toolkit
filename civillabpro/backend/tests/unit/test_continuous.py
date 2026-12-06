"""Elastic analysis of continuous beams under uniform load against classical results."""

import pytest

from app.engineering import continuous as c


def uniform(spans: list[float], w: list[float]) -> list[float]:
    return c.support_moments_loads(spans, [c.SpanLoad(x) for x in w])


def test_two_equal_spans():
    assert uniform([5.0, 5.0], [10.0, 10.0]) == pytest.approx([0.0, -10 * 25 / 8, 0.0])
    # point of inflection a quarter of the span from the middle support
    env, _, _ = c.envelopes([5.0, 5.0], [[c.SpanLoad(10.0)] * 2], 0.0, 400)
    first = next(x for x, h in zip(reversed(env[0].x), reversed(env[0].hog_elastic), strict=True) if h <= 1e-9)
    assert 5.0 - first == pytest.approx(5.0 / 4, abs=5.0 / 400)


def test_three_equal_spans_classical_coefficients():
    w, span = 12.0, 4.0
    assert uniform([span] * 3, [w] * 3)[1:3] == pytest.approx([-0.1 * w * span**2] * 2)
    # imposed load on the end spans only, and on the middle span only: both give -0.05 w l^2
    assert uniform([span] * 3, [w, 0, w])[1] == pytest.approx(-0.05 * w * span**2)
    assert uniform([span] * 3, [0, w, 0])[1] == pytest.approx(-0.05 * w * span**2)
    # one end span loaded: -w l^2/15 at the near support, +w l^2/60 at the far one
    ms = uniform([span] * 3, [w, 0, 0])
    assert ms[1] == pytest.approx(-w * span**2 / 15) and ms[2] == pytest.approx(w * span**2 / 60)


def test_unequal_spans_satisfy_the_three_moment_equation():
    spans, w = [4.0, 6.5, 5.0, 3.5], [10.0, 20.0, 15.0, 8.0]
    m = uniform(spans, w)
    for i in range(1, len(spans)):
        lhs = m[i - 1] * spans[i - 1] + 2 * m[i] * (spans[i - 1] + spans[i]) + m[i + 1] * spans[i]
        assert lhs == pytest.approx(-(w[i - 1] * spans[i - 1] ** 3 + w[i] * spans[i] ** 3) / 4)


def test_load_arrangements_of_clause_22_4_1():
    names = [n for n, _ in c.load_arrangements(4)]
    assert names == ["all spans", "odd spans", "even spans", "spans 1 and 2", "spans 2 and 3", "spans 3 and 4"]
    assert dict(c.load_arrangements(4))["odd spans"] == [True, False, True, False]


def test_hogging_throughout_an_unloaded_middle_span():
    # heavy imposed load on the end spans keeps the middle span hogging over its whole length
    dead, heavy, light = [c.SpanLoad(10.0)] * 3, [c.SpanLoad(30.0)] * 3, [c.SpanLoad(1.0)] * 3
    env, _, _ = c.envelopes([5.0] * 3, [loads for _, loads in c.arrangements(dead, heavy)], 0.0, 40)
    assert all(h > 0 for h in env[1].hog_elastic)
    # light imposed load: a sagging region remains clear of hogging
    env, _, _ = c.envelopes([5.0] * 3, [loads for _, loads in c.arrangements(dead, light)], 0.0, 40)
    assert min(env[1].hog_elastic) == 0.0


def test_envelope_brackets_every_arrangement():
    spans, wd, wl = [5.0] * 4, 20.0, 15.0
    cases = [loads for _, loads in c.arrangements([c.SpanLoad(wd)] * 4, [c.SpanLoad(wl)] * 4)]
    env, hog_e, _ = c.envelopes(spans, cases, 0.0, 10)
    for loads in cases:
        ms = c.support_moments_loads(spans, loads)
        for i, e in enumerate(env):
            for x, sag, hog, v in zip(e.x, e.sag_elastic, e.hog_elastic, e.shear, strict=True):
                m = c.moment_in(ms[i], ms[i + 1], loads[i], spans[i], x)
                assert -hog - 1e-9 <= m <= sag + 1e-9
                assert abs(c.shear_in(ms[i], ms[i + 1], loads[i], spans[i], x)) <= v + 1e-9
        assert all(max(-m, 0.0) <= h + 1e-9 for m, h in zip(ms, hog_e, strict=True))


def test_shear_envelope():
    # two equal spans, all loaded: 3wL/8 at the end support, 5wL/8 at the middle one
    env, _, _ = c.envelopes([5.0, 5.0], [[c.SpanLoad(10.0)] * 2], 0.0, 10)
    assert env[0].shear[0] == pytest.approx(3 * 10 * 5 / 8) and env[0].shear[-1] == pytest.approx(5 * 10 * 5 / 8)
    # with imposed load on one span only, the unloaded span still carries shear across its middle
    cases = [loads for _, loads in c.arrangements([c.SpanLoad(10.0)] * 3, [c.SpanLoad(20.0)] * 3)]
    env, _, _ = c.envelopes([5.0] * 3, cases, 0.0, 10)
    assert env[1].shear[5] > 0
