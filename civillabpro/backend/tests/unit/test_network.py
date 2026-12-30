"""The network solver (app.engineering.network): the gradient method against flows and heads known otherwise, the envelope's Cholesky
against a dense solve, the node order, the reach of the reservoirs and the route the most water takes; and the calculation sheet's
tables of results."""

import math
import random

import pytest

from app.engineering import hydraulics
from app.engineering import network as nw
from app.engineering.trace import CalcSheet


def _hw(length, d, c=130.0):
    return nw.hazen_williams_law(length, d, c)


def test_one_pipe_loses_what_hazen_williams_gives():
    s = nw.solve(2, [nw.Link(0, 1, _hw(1000, 0.2))], {0: 100.0}, [0.0, 0.03], [0.01])
    assert s.converged and s.flows == [pytest.approx(0.03)]
    assert s.heads[1] == pytest.approx(100 - 1000 * hydraulics.hazen_williams_slope(0.03 / hydraulics.area(0.2), 0.2, 130), abs=1e-9)


def test_a_pipe_entered_against_the_flow_carries_it_backwards():
    s = nw.solve(2, [nw.Link(1, 0, _hw(1000, 0.2))], {0: 100.0}, [0.0, 0.03], [0.01])
    assert s.flows == [pytest.approx(-0.03)]


def test_two_reservoirs_feeding_one_node_balance_heads_and_flows():
    # the node's head where the two pipes' flows add to its draw, found by bisection
    a, b = _hw(1000, 0.2), _hw(500, 0.15)

    def inflow(h):
        qa = (100 - h) / abs(100 - h) * (abs(100 - h) / a(1.0)[0]) ** 0.54 if h != 100 else 0.0
        qb = (98 - h) / abs(98 - h) * (abs(98 - h) / b(1.0)[0]) ** 0.54 if h != 98 else 0.0
        return qa + qb - 0.04

    lo, hi = 50.0, 98.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if inflow(mid) > 0 else (lo, mid)
    s = nw.solve(3, [nw.Link(0, 2, a), nw.Link(1, 2, b)], {0: 100.0, 1: 98.0}, [0.0, 0.0, 0.04], [0.01, 0.01])
    assert s.converged and s.heads[2] == pytest.approx(lo, abs=1e-8) and sum(s.flows) == pytest.approx(0.04)
    assert s.imbalance < 1e-12


def test_a_loop_closes_and_continuity_holds_at_every_node():
    links = [nw.Link(0, 1, _hw(800, 0.3)), nw.Link(1, 2, _hw(400, 0.2)), nw.Link(1, 3, _hw(450, 0.2)), nw.Link(2, 4, _hw(300, 0.15)),
             nw.Link(3, 4, _hw(350, 0.15)), nw.Link(2, 3, _hw(500, 0.1))]
    demand = [0.0, 0.01, 0.015, 0.012, 0.02]
    s = nw.solve(5, links, {0: 120.0}, demand, [0.02] * 6)
    q, h = s.flows, s.heads
    for node in range(1, 5):
        net = sum(q[k] if lk.b == node else -q[k] if lk.a == node else 0.0 for k, lk in enumerate(links))
        assert net == pytest.approx(demand[node], abs=1e-12)
    for k, lk in enumerate(links):  # each pipe's loss is its law at its flow
        assert h[lk.a] - h[lk.b] == pytest.approx(lk.loss(q[k])[0], abs=1e-9)


def test_a_part_out_of_reach_of_any_reservoir_is_named():
    links = [nw.Link(0, 1, _hw(500, 0.2)), nw.Link(2, 3, _hw(500, 0.2))]
    assert nw.unconnected(4, [(0, 1), (2, 3)], {0}) == [2, 3]
    with pytest.raises(nw.Unconnected) as exc:
        nw.solve(4, links, {0: 100.0}, [0, 0.01, 0.01, 0.01], [0.01, 0.01])
    assert exc.value.nodes == [2, 3]


def test_a_short_wide_pipe_at_rest_keeps_the_round_off_of_the_heads_out_of_the_flows():
    # a 5 m stub of DN 600 at rest, off a main at 8000 m: its slope at rest is held at the floor, as EPANET holds it
    stub = _hw(5, 0.6)
    assert stub(0.0)[1] == pytest.approx(1e-6) and stub(1e-7) == (pytest.approx(1e-13), pytest.approx(1e-6))
    s = nw.solve(3, [nw.Link(0, 1, _hw(1500, 0.3)), nw.Link(1, 2, stub)], {0: 8000.0}, [0.0, 0.05, 0.0], [0.02, 0.01])
    assert s.converged and abs(s.flows[1]) < 1e-9 and s.heads[2] == pytest.approx(s.heads[1], abs=1e-9)
    assert s.residual < 1e-9 and s.heads[0] == 8000.0


def test_a_network_at_rest_stays_at_rest():
    s = nw.solve(3, [nw.Link(0, 1, _hw(500, 0.2)), nw.Link(1, 2, _hw(500, 0.2))], {0: 90.0}, [0.0, 0.0, 0.0], [0.01, 0.01])
    assert s.converged and s.heads == [pytest.approx(90.0)] * 3 and max(map(abs, s.flows)) < 1e-9


def test_the_envelope_cholesky_solves_as_a_dense_elimination_does():
    rnd = random.Random(7)
    for _ in range(30):
        n = rnd.randint(1, 14)
        first = [rnd.randint(max(0, i - 4), i) for i in range(n)]
        a = [[0.0] * n for _ in range(n)]
        for i in range(n):
            for j in range(first[i], i):
                a[i][j] = a[j][i] = rnd.uniform(-1, 1)
        for i in range(n):
            a[i][i] = sum(abs(x) for x in a[i]) + rnd.uniform(0.5, 2)  # diagonally dominant, so positive definite
        env = nw.Envelope(first)
        for i in range(n):
            for j in range(first[i], i + 1):
                env.add(i, j, a[i][j])
        b = [rnd.uniform(-5, 5) for _ in range(n)]
        env.factorise()
        x = env.solve(b)
        for i in range(n):
            assert sum(a[i][j] * x[j] for j in range(n)) == pytest.approx(b[i], abs=1e-9)


def test_a_matrix_not_positive_definite_is_refused():
    env = nw.Envelope([0, 0])
    env.add(0, 0, 1.0)
    env.add(1, 0, 2.0)
    env.add(1, 1, 1.0)
    with pytest.raises(ValueError, match="not positive definite"):
        env.factorise()


def test_the_node_order_is_a_permutation_that_keeps_neighbours_close():
    side = 6
    nodes = list(range(side * side))
    adj = {i: set() for i in nodes}
    for r in range(side):
        for c in range(side):
            i = r * side + c
            for j in ((i + 1) if c + 1 < side else None, (i + side) if r + 1 < side else None):
                if j is not None:
                    adj[i].add(j)
                    adj[j].add(i)
    order = nw.rcm_order(nodes, adj)
    assert sorted(order) == nodes
    pos = {node: k for k, node in enumerate(order)}
    assert max(abs(pos[i] - pos[j]) for i in nodes for j in adj[i]) <= side + 1  # the bandwidth of a grid: about its side


def test_the_route_follows_the_most_water_and_backs_out_of_a_dead_end_at_rest():
    # reservoir 0 feeds 1; 1 feeds 2 and 3; 3 takes more from 2 than from 1; 4 hangs off 1 at rest, and 5 off 4 at rest
    links = [(0, 1), (1, 2), (1, 3), (2, 3), (1, 4), (4, 5)]
    flows = [0.05, 0.03, 0.004, 0.012, 0.0, 0.0]
    assert nw.supply_route(links, flows, {0}, 3) == ([0, 1, 2, 3], [0, 1, 3])
    assert nw.supply_route(links, flows, {0}, 2) == ([0, 1, 2], [0, 1])
    assert nw.supply_route(links, flows, {0}, 5) == ([0, 1, 4, 5], [0, 4, 5])
    # a pipe entered against its flow is walked by the water's way: the same network with pipe 3 entered from 3 to 2
    turned = [(0, 1), (1, 2), (1, 3), (3, 2), (1, 4), (4, 5)]
    assert nw.supply_route(turned, [0.05, 0.03, 0.004, -0.012, 0.0, 0.0], {0}, 3) == ([0, 1, 2, 3], [0, 1, 3])
    # a dead end at rest tried first (the lower index of two ties) is backed out of: from 6, the way to 7 and then the way to 1
    links2 = [(6, 7), (0, 1), (1, 6)]
    assert nw.supply_route(links2, [0.0, 0.01, 0.0], {0}, 6) == ([0, 1, 6], [1, 2])
    # round-off at rest does not choose the way: two pipes at rest into node 3, the lower taken whatever the signs of their noise
    assert nw.supply_route([(0, 1), (1, 3), (1, 3)], [0.01, -3e-10, 2e-10], {0}, 3) == ([0, 1, 3], [0, 1])
    # a pipe carrying water away is taken only where nothing else reaches a source, so a route is always found
    assert nw.supply_route([(0, 1), (1, 3)], [0.01, -0.01], {0}, 3) == ([0, 1, 3], [0, 1])
    assert nw.supply_route([(0, 1)], [0.01], {0}, 0) == ([0], [])
    with pytest.raises(ValueError, match="No source reaches node index 3"):
        nw.supply_route([(0, 1), (2, 3)], [0.01, 0.0], {0}, 3)


def test_the_gradient_method_is_quick_on_a_large_grid():
    rnd = random.Random(1)
    side = 17
    links = [nw.Link(0, 1, _hw(1000, 0.6))]
    for r in range(side):
        for c in range(side):
            i = 1 + r * side + c
            if c + 1 < side:
                links.append(nw.Link(i, i + 1, _hw(rnd.uniform(200, 500), rnd.choice([0.15, 0.2, 0.25]))))
            if r + 1 < side:
                links.append(nw.Link(i, i + side, _hw(rnd.uniform(200, 500), rnd.choice([0.15, 0.2, 0.25]))))
    s = nw.solve(1 + side * side, links, {0: 150.0}, [0.0] + [0.002] * side * side, [0.01] * len(links))
    assert s.converged and s.iterations <= 15 and s.imbalance < 1e-10 and len(links) == 545


def test_a_table_of_results_on_the_sheet():
    sheet = CalcSheet()
    sheet.section("Nodes")
    sheet.table("Interpretation 278", "Nodes", [("Node", "", 0), ("Head", "m", 2)], [["1", 101.123456789], ["2", math.inf]])
    item = sheet.to_dict()["sections"][0]["items"][0]
    assert item == {"ref": "Interpretation 278", "title": "Nodes", "columns": [{"title": "Node", "unit": "", "dp": 0}, {"title": "Head", "unit": "m", "dp": 2}],
                    "rows": [["1", 101.123457], ["2", None]], "kind": "table"}
    assert sheet.checks() == []
    with pytest.raises(ValueError, match="A row of 1 cells in a table of 2 columns"):
        sheet.table("Input", "Bad", [("A", "", 0), ("B", "", 0)], [[1]])
