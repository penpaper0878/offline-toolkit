"""The plate kernel (app/engineering/plates.py) against the classical solutions and statics."""

import math

import pytest

from app.engineering import plates as pl

UNIFORM = ((0.0, 1.0), (1.0, 1.0))


def square(base: str, top: str, held: frozenset[int], nu: float = 0.3, ny: int = 8) -> pl.PlateResult:
    plate = pl.Plate(1.0, 1.0, (pl.Line(0.0, 0, 1), pl.Line(1.0, 1, 1)))
    return pl.Analysis(pl.Model((plate,), 1.0, nu, base, top, held, ny=ny, grow=1.0, longest=1.0)).case({0: UNIFORM})[0]


def navier(x: float, y: float, nu: float, terms: int = 199) -> tuple[float, float, float]:
    """A simply supported unit square under a unit pressure, D = 1: w, M_x and M_y by Navier's double series."""
    w = mx = my = 0.0
    for m in range(1, terms + 1, 2):
        for n in range(1, terms + 1, 2):
            s = math.sin(m * math.pi * x) * math.sin(n * math.pi * y)
            k = m * m + n * n
            w += s / (m * n * k * k)
            mx += (m * m + nu * n * n) * s / (m * n * k * k)
            my += (n * n + nu * m * m) * s / (m * n * k * k)
    return 16 / math.pi ** 6 * w, 16 / math.pi ** 4 * mx, 16 / math.pi ** 4 * my


def test_a_simply_supported_square_plate_matches_navier():
    r = square("hinged", "hinged", frozenset())  # a joint of one plate is a hinge
    w, mx, my = navier(0.5, 0.5, 0.3)
    assert w == pytest.approx(0.004062, abs=2e-6)  # Timoshenko's coefficient
    assert r.w[4][4] == pytest.approx(w, rel=2e-3)
    assert r.mx[4][4] == pytest.approx(mx, rel=6e-3)
    assert r.my[4][4] == pytest.approx(my, rel=6e-3)
    w2, mx2, _ = navier(0.25, 0.75, 0.3)
    assert r.w[2][6] == pytest.approx(w2, rel=2e-3)
    assert r.mx[2][6] == pytest.approx(mx2, rel=2e-2)  # 0.4 % at 16 elements, 0.2 % at 24: converging as h^2
    assert r.mx[0][4] == pytest.approx(0.0, abs=1e-12) and r.my[4][0] == 0.0  # a hinge carries no moment


def test_a_clamped_square_plate_matches_timoshenko():
    r = square("fixed", "fixed", frozenset({0, 1}))  # joints held from turning: clamped sides
    assert r.w[4][4] == pytest.approx(0.00126, rel=5e-3)
    assert r.mx[4][4] == pytest.approx(0.0231, rel=1.5e-2)
    for edge in (r.my[4][0], r.my[4][8], r.mx_after[0][4], r.mx_before[1][4]):  # the middle of each edge, by equilibrium
        assert edge == pytest.approx(-0.0513, rel=2e-3)
    assert r.mx[4][0] == pytest.approx(0.3 * r.my[4][0])  # w_xx = 0 along the base
    assert r.mx[0][0] == r.my[0][0] == 0.0  # where two edges meet


def test_the_edge_moment_converges_faster_by_equilibrium_than_by_curvature():
    coarse = square("fixed", "fixed", frozenset({0, 1}), ny=4)
    assert coarse.my[2][0] == pytest.approx(-0.0513, rel=1e-2)


def test_a_long_wall_bends_as_a_cantilever_at_its_middle():
    h, length, gamma = 4.0, 48.0, 10.0
    plate = pl.Plate(length, 1000.0, (pl.Line(0.0, 0, 1), pl.Line(length, 1, 1)))
    r = pl.Analysis(pl.Model((plate,), h, 0.2, "fixed", "free")).case({0: ((0.0, gamma * h), (h, 0.0))})[0]
    i = min(range(len(r.xs)), key=lambda q: abs(r.xs[q] - length / 2))
    assert r.my[i][0] == pytest.approx(-gamma * h ** 3 / 6, rel=5e-4)
    assert r.mx[i][0] == pytest.approx(0.2 * r.my[i][0])
    assert r.base[i] == pytest.approx(gamma * h ** 2 / 2, rel=5e-4)  # the shear at the base: the pressure's whole force
    assert r.my[i][8] == 0.0  # a free top
    assert r.load == pytest.approx(gamma * h ** 2 / 2 * length) and r.reaction == pytest.approx(r.load)


def box(lengths: list[float], rigidity: float = 1000.0) -> tuple[pl.Plate, ...]:
    """Walls anticlockwise round a box, each wall's normal outward: s = -1 at every joint."""
    n = len(lengths)
    return tuple(pl.Plate(a, rigidity, (pl.Line(0.0, k, -1), pl.Line(a, (k + 1) % n, -1))) for k, a in enumerate(lengths))


def test_the_corners_of_a_square_box_do_not_turn():
    water = ((0.0, 40.0), (4.0, 0.0))
    walls = pl.Analysis(pl.Model(box([6.0] * 4), 4.0, 0.2, "fixed", "free")).case({k: water for k in range(4)})
    held = pl.Plate(6.0, 1000.0, (pl.Line(0.0, 0, 1), pl.Line(6.0, 1, 1)))
    alone = pl.Analysis(pl.Model((held,), 4.0, 0.2, "fixed", "free", frozenset({0, 1}))).case({0: water})[0]
    for r in walls:
        assert r.my[len(r.xs) // 2][0] == pytest.approx(alone.my[len(r.xs) // 2][0], rel=1e-9)
        assert r.mx_after[0] == pytest.approx(alone.mx_after[0], rel=1e-9, abs=1e-9)


def two_compartments(xj: float = 6.0) -> tuple[pl.Plate, ...]:
    """Two compartments side by side: south and north walls past a dividing wall xj from the west, east and west walls, the
    dividing wall."""
    x, y = 14.0, 8.0
    return (pl.Plate(x, 1.0, (pl.Line(0.0, 0, -1), pl.Line(xj, 4, -1), pl.Line(x, 1, -1))),  # south: x east, n south
            pl.Plate(y, 1.0, (pl.Line(0.0, 1, -1), pl.Line(y, 2, -1))),  # east: x north, n east
            pl.Plate(x, 1.0, (pl.Line(0.0, 2, -1), pl.Line(x - xj, 5, -1), pl.Line(x, 3, -1))),  # north: x west, n north
            pl.Plate(y, 1.0, (pl.Line(0.0, 3, -1), pl.Line(y, 0, -1))),  # west: x south, n west
            pl.Plate(y, 0.6, (pl.Line(0.0, 4, -1), pl.Line(y, 5, -1))))  # dividing: x north, n east


def test_a_box_is_in_equilibrium_and_its_joints_balance():
    plates = two_compartments()
    an = pl.Analysis(pl.Model(plates, 3.0, 0.2, "fixed", "free"))
    water = ((0.0, 29.43), (3.0, 0.0))
    rs = an.case({(0, 0): water, (2, 1): water, 3: water, 4: water})  # the west compartment full: the side walls' west parts too
    for r in rs:
        assert r.reaction == pytest.approx(r.load, rel=1e-9, abs=1e-9)
    assert rs[4].load == pytest.approx(29.43 * 3.0 / 2 * 8.0)
    assert rs[0].load == pytest.approx(29.43 * 3.0 / 2 * 6.0)  # the south wall loaded west of the junction only
    assert rs[1].load == 0.0 and rs[1].reaction == pytest.approx(0.0, abs=1e-9)  # the east wall bends with the corners, unloaded
    # at each joint and height, the walls' moments balance: the sum of s (M after - M before) over the walls is nought
    for joint in range(6):
        for j in range(9):
            total = 0.0
            for p, r in zip(plates, rs, strict=True):
                for m, ln in enumerate(p.lines):
                    if ln.joint == joint:
                        total += ln.sign * (r.mx_after[m][j] - r.mx_before[m][j])
            assert total == pytest.approx(0.0, abs=1e-6)


def test_a_box_mirrored_gives_the_results_mirrored():
    plates = two_compartments()
    an = pl.Analysis(pl.Model(plates, 3.0, 0.2, "fixed", "free"))
    full = an.case({k: ((0.0, 29.43), (3.0, 0.0)) for k in range(4)})
    south, north = full[0], full[2]
    assert [south.my[i][0] for i in range(len(south.xs))] == pytest.approx([north.my[i][0] for i in range(len(north.xs))][::-1], abs=1e-6)
    assert max(abs(v) for col in full[4].my for v in col) > 0.1  # compartments unequal: the junction turns and bends the dividing wall
    equal = pl.Analysis(pl.Model(two_compartments(7.0), 3.0, 0.2, "fixed", "free")).case({k: ((0.0, 29.43), (3.0, 0.0)) for k in range(4)})
    assert max(abs(v) for col in equal[4].my for v in col) == pytest.approx(0.0, abs=1e-6)  # equal and both full: it carries nothing


def test_edge_values_recover_a_parabola_exactly():
    gaps = [0.5, 0.75, 1.0, 1.25, 0.6]
    pos = [0.0]
    for g in gaps:
        pos.append(pos[-1] + g)

    def m(s: float) -> float:
        return 3.0 - 2.0 * s + 0.7 * s * s

    forces = []  # each node's force: the integral of m times the node's cubic over the elements either side
    for i in range(len(pos)):
        total = 0.0
        for side in (-1, 1):
            if (side < 0 and i == 0) or (side > 0 and i == len(gaps)):
                continue
            h = gaps[i - 1] if side < 0 else gaps[i]
            for t, wt in pl.GAUSS5:
                s = t * h  # distance from the node
                v = 1 - 3 * t * t + 2 * t ** 3  # the node's cubic
                total += wt * h * v * m(pos[i] + side * s)
        forces.append(total)
    assert pl.edge_values(forces, gaps, {}) == pytest.approx([m(s) for s in pos], abs=1e-9)
    assert pl.edge_values(forces, gaps, {0: 9.0})[0] == 9.0


def test_the_elements_grow_from_the_lines_and_are_capped_in_number():
    sizes = pl.segment(20.0, 0.5, 1.5, 2.0)
    assert sum(sizes) == pytest.approx(20.0)
    assert sizes[0] == pytest.approx(sizes[-1]) and sizes[0] <= 0.5
    assert max(sizes) <= 2.0 + 1e-9
    many = pl.segment(200.0, 0.25, 1.5, 1.0, most=24)
    assert len(many) <= 24 and sum(many) == pytest.approx(200.0)
    assert pl.segment(0.3, 0.5, 1.5, 2.0) == pytest.approx([0.15, 0.15])


def test_the_largest_tank_stays_within_its_work():
    n, b, length, t = 4, 60.0, 60.0, 0.4
    x, y = n * b + n * t, length + t
    xs = [t / 2 + b * k + t * (k - 0.5) for k in range(1, n)]
    south = pl.Plate(x, 1.0, tuple([pl.Line(0.0, 0, -1)] + [pl.Line(v, 4 + k, -1) for k, v in enumerate(xs)] + [pl.Line(x, 1, -1)]))
    north = pl.Plate(x, 1.0, tuple([pl.Line(0.0, 2, -1)] + [pl.Line(x - v, 9 - k, -1) for k, v in enumerate(reversed(xs))]
                                   + [pl.Line(x, 3, -1)]))  # running west, past the dividing walls from the east
    walls = (south, pl.Plate(y, 1.0, (pl.Line(0.0, 1, -1), pl.Line(y, 2, -1))), north,
             pl.Plate(y, 1.0, (pl.Line(0.0, 3, -1), pl.Line(y, 0, -1))),
             *(pl.Plate(y, 1.0, (pl.Line(0.0, 4 + k, -1), pl.Line(y, 7 + k, -1))) for k in range(n - 1)))
    an = pl.Analysis(pl.Model(walls, 2.0, 0.2, "fixed", "free"))
    assert an.work < 60_000_000


@pytest.mark.parametrize(("plates", "held", "message"), [
    ((pl.Plate(2.0, 1.0, (pl.Line(0.1, 0, 1), pl.Line(2.0, 1, 1))),), frozenset(), "from 0 to its length"),
    ((pl.Plate(2.0, 1.0, (pl.Line(0.0, 0, 2), pl.Line(2.0, 1, 1))),), frozenset(), "must be \\+1 or -1"),
    ((pl.Plate(2.0, 0.0, (pl.Line(0.0, 0, 1), pl.Line(2.0, 1, 1))),), frozenset(), "rigidity must be positive"),
    ((pl.Plate(2.0, 1.0, (pl.Line(0.0, 0, 1), pl.Line(2.0, 1, 1))),), frozenset({7}), "not a joint of any plate"),
])
def test_a_model_that_cannot_be_analysed_is_refused(plates, held, message):
    with pytest.raises(ValueError, match=message):
        pl.Analysis(pl.Model(plates, 1.0, 0.2, "fixed", "free", held))
