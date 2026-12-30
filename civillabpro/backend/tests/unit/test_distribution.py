"""The distribution network (WAT-030): the worked example, the refusals, the branches, checks and notes, a network at the limits, and a
sweep of random networks. The arithmetic is in the hand check (tests/handcheck/check_distribution.py); the solver's own tests are in
test_network.py."""

import random
import time

import pytest
from pydantic import ValidationError

from app.engineering import network as nw
from app.modules.water.domain import distribution
from app.modules.water.domain.distribution import NetworkInput, design_distribution_network, least_size

BASE = NetworkInput().model_dump()


def _given(**changes):
    d = {**BASE, **changes}
    return NetworkInput.model_validate(d)


def _checks(r):
    return {c["id"]: c for s in r["sheet"]["sections"] for c in s["items"] if c["kind"] == "check"}


def _items(r, kind):
    return [i for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == kind]


def _flags(r):
    return [f["message"] for f in r["sheet"]["flags"]]


def test_the_least_size_by_the_town():
    assert (least_size(1), least_size(50_000), least_size(50_001), least_size(10_000_000)) == (100, 100, 150, 150)


def test_the_worked_example():
    r = design_distribution_network(NetworkInput())
    assert r["status"] == "ok" and (r["checks_passed"], r["checks_total"]) == (4, 4) and r["max_utilisation"] is None
    assert {k["label"]: k["value"] for k in r["key_results"]} == {
        "Peak flow": 56.22, "Least residual head, junction 11": 12.38, "Greatest residual head, junction 10": 21.07,
        "Greatest velocity, pipe 1": 0.8, "Head lost to the critical junction": 4.62}
    d = r["data"]
    assert (d["population"], d["peak_factor"], d["loops"], d["c"], d["iterations"]) == (10_000, 3.0, 4, 140.0, 4)
    assert d["residual"] < 1e-9
    assert (d["critical"], d["fastest"], d["least_size"], d["least_bore"], d["residual_required"]) == (11, 1, 150, 150, 12.0)
    assert d["route"] == [1, 2, 3, 4, 7, 10, 11] and d["route_pipes"] == [1, 2, 3, 6, 11, 14]
    assert d["imbalance"] < 1e-12 and d["peak_flow"] == pytest.approx(3 * 10_000 * 161.9 / 86_400 / 1000)
    assert [s["title"] for s in r["sheet"]["sections"]] == ["Scheme", "Demand", "Solution", "Junctions", "Pipes", "Gradient to the critical junction"]
    assert [c["id"] for c in r["charts"]] == ["gradient"] and r["bbs"] is None and r["drawing"] is None and r["quantities"] is None
    assert r["charts"][0]["x"]["ticks"] == [0, 500, 1000, 1500, 2000, 2500, 3000, 3500, 4000]  # 3,680 m of route in steps of 500 m
    assert "Distribution system" in [i.get("value") for i in _items(r, "step")]
    assert r["charts"][0]["note"].startswith("Along the route the most water takes from the reservoir at node 1 to junction 11, through "
                                             "nodes 2, 3, 4, 7 and 10. The energy line runs the velocity head above the gradient, at most 0.032 m")
    assert _flags(r) == [_flags(r)[0]] and "illustrative" in _flags(r)[0]


def test_the_tables_of_results():
    r = design_distribution_network(NetworkInput())
    junctions, pipes, route = _items(r, "table")
    assert [c["title"] for c in junctions["columns"]] == ["Node", "Ground", "Population", "Draw", "Head", "Residual head"]
    assert [c["title"] for c in pipes["columns"]] == ["Pipe", "From", "To", "Nominal", "Internal", "Length", "Flow", "Velocity", "Loss",
                                                      "Loss a km"]
    assert [c["title"] for c in route["columns"]] == ["Node", "Distance", "Ground", "Hydraulic gradient", "Energy line", "Residual head"]
    assert [row[0] for row in junctions["rows"]] == [str(n) for n in range(2, 12)]  # node numbers as words: no grouping of 1000
    assert len(pipes["rows"]) == 14 and pipes["rows"][0][:3] == ["1", "1", "2"]
    assert route["rows"][0] == ["1", 0.0, None, 605.5, 605.5, None]  # the reservoir: its water at rest, no ground and no residual head
    for row in route["rows"][1:]:
        assert row[4] > row[3]  # the energy line above the gradient
        assert row[5] == pytest.approx(row[3] - row[2], abs=1e-5)


def test_large_node_numbers_are_written_as_entered():
    r = design_distribution_network(_given(
        sources=[{"node": 1000, "level_m": 605.5}],
        junctions=[{"node": 2500, "ground_m": 586.0, "population": 600}, {"node": 9999, "ground_m": 589.5, "population": 900}],
        pipes=[{"from_node": 1000, "to_node": 2500, "length_m": 900, "nominal_mm": 200},
               {"from_node": 2500, "to_node": 9999, "length_m": 500, "nominal_mm": 150}]))
    junctions, pipes, route = _items(r, "table")
    assert [row[0] for row in junctions["rows"]] == ["2500", "9999"] and pipes["rows"][1][1:3] == ["2500", "9999"]
    assert [row[0] for row in route["rows"]] == ["1000", "2500", "9999"] and r["data"]["loops"] == 0


@pytest.mark.parametrize(("changes", "message"), [
    ({"design_year": 2028}, "The design year must come after the first year of the scheme."),
    ({"junctions": BASE["junctions"] + [{"node": 1, "ground_m": 580, "population": 10}]}, "Node 1 is entered more than once: number each"),
    ({"junctions": BASE["junctions"] + [{"node": 3, "ground_m": 580, "population": 10}, {"node": 2, "ground_m": 580, "population": 10}]},
     "Nodes 2 and 3 are entered more than once"),
    ({"pipes": BASE["pipes"] + [{"from_node": 4, "to_node": 4, "length_m": 10, "nominal_mm": 150}]}, "Pipe 15 runs from node 4 to itself."),
    ({"pipes": BASE["pipes"] + [{"from_node": 4, "to_node": 99, "length_m": 10, "nominal_mm": 150}]},
     "Pipe 15 joins node 99, which is neither a reservoir nor a junction."),
    ({"pipes": BASE["pipes"][:13]}, "Node 11 reaches no reservoir: join it to the network by a pipe."),
    ({"pipes": [p for p in BASE["pipes"] if 10 not in (p["from_node"], p["to_node"])]},
     "Nodes 10 and 11 reach no reservoir: join them to the network by a pipe."),
    ({"junctions": [{**j, "population": 0} for j in BASE["junctions"]]}, "Enter the populations the junctions serve"),
    ({"sources": []}, "at least 1"),
    ({"sources": [{"node": 90 + i, "level_m": 600} for i in range(5)]}, "at most 4"),
    ({"junctions": [{"node": 2 + i, "ground_m": 580, "population": 10} for i in range(101)]}, "at most 100"),
    ({"pipes": [{"from_node": 1, "to_node": 2, "length_m": 10, "nominal_mm": 150}] * 151}, "at most 150"),
    ({"pipes": [{**BASE["pipes"][0], "length_m": 0}, *BASE["pipes"][1:]]}, "greater than 0"),
    ({"pipes": [{**BASE["pipes"][0], "internal_mm": 30}, *BASE["pipes"][1:]]}, "greater than or equal to 40"),
    ({"storeys": 4}, "less than or equal to 3"),
    ({"c_value": 200}, "less than or equal to 160"),
    ({"peak_factor": 0.5}, "greater than or equal to 1"),
])
def test_inputs_out_of_bounds_are_refused(changes, message):
    with pytest.raises(ValidationError) as exc:
        NetworkInput.model_validate({**BASE, **changes})
    assert message in str(exc.value)


def test_short_of_head_too_fast_and_too_small_each_fail_and_are_noted():
    short = design_distribution_network(_given(storeys=3))
    assert short["status"] == "not_ok" and not _checks(short)["residual"]["ok"] and _checks(short)["residual"]["rhs"] == 17.0
    assert ("Junctions 2, 3, 4, 5, 6 and 11 fall short of the 17 m residual head at the peak: enlarge the pipes on the way, or feed the far "
            "end from another reservoir.") in _flags(short)
    fast = design_distribution_network(_given(v_max=0.5))
    assert not _checks(fast)["velocity"]["ok"] and _checks(fast)["velocity"]["util"] == pytest.approx(0.795 / 0.5, abs=1e-3)
    assert "Pipes 1, 2 and 4 run faster than 0.5 m/s at the peak: enlarge them, or add a pipe beside them." in _flags(fast)
    small = design_distribution_network(_given(pipes=[*BASE["pipes"][:13], {**BASE["pipes"][13], "nominal_mm": 100}]))
    assert not _checks(small)["least_size"]["ok"] and _checks(small)["least_size"]["title"] == "Least bore, pipe 14"
    assert "Pipe 14 is smaller than the least size of 150 mm for the town." in _flags(small)
    small_town = design_distribution_network(_given(town_population=50_000, pipes=[*BASE["pipes"][:13], {**BASE["pipes"][13], "nominal_mm": 100}]))
    assert _checks(small_town)["least_size"]["ok"] and _checks(small_town)["least_size"]["rhs"] == 100


def test_a_gradient_below_the_ground_says_the_network_cannot_deliver_there():
    r = design_distribution_network(_given(junctions=[{**j, "population": round(j["population"] * 2.05)} for j in BASE["junctions"]]))
    assert r["data"]["least_residual"] < 0
    assert any(f.endswith("At junction 11 the gradient falls below the ground: as entered the network cannot deliver the peak there at all, "
                          "and the heads there are not physical.") for f in _flags(r))


def test_a_design_period_too_short_fails_table_2_1():
    r = design_distribution_network(_given(design_year=2050))
    assert r["status"] == "not_ok" and not _checks(r)["design_period"]["ok"] and _checks(r)["design_period"]["rhs"] == 30


def test_a_branched_network_is_noted():
    pipes = [p for p in BASE["pipes"] if (p["from_node"], p["to_node"]) not in ((3, 6), (6, 7), (6, 9), (9, 10))]
    r = design_distribution_network(_given(pipes=pipes))
    assert r["data"]["loops"] == 0 and "Loops in the network: none, a branched network" in [i["title"] for i in _items(r, "step")]
    assert any(f.startswith("The network is branched: each junction is fed from one side only") for f in _flags(r))


def test_entered_values_are_cited_as_inputs():
    r = design_distribution_network(_given(c_value=110, peak_factor=2.25, residual_m=10))
    steps = {i["title"]: i for i in _items(r, "step")}
    assert steps["Hazen-Williams C for design"]["ref"] == "Input" and steps["Hazen-Williams C for design"]["value"] == 110
    assert steps["Peak factor"]["ref"] == "Input" and steps["Least residual head"]["ref"] == "Input"
    by_default = {i["title"]: i for i in _items(design_distribution_network(NetworkInput()), "step")}
    for title in ("Hazen-Williams C for design", "Peak factor for 10000 persons", "Least residual head, 2 storeys",
                  "Least size of a pipe in a town of 187926 persons"):
        assert by_default[title]["ref"] == distribution.REF


def test_a_second_reservoir_and_one_filled_through_the_network():
    two = design_distribution_network(_given(sources=[{"node": 1, "level_m": 605.5}, {"node": 12, "level_m": 603.0}],
                                             pipes=BASE["pipes"] + [{"from_node": 12, "to_node": 11, "length_m": 800, "nominal_mm": 200}]))
    titles = [i["title"] for i in _items(two, "step")]
    assert "Reservoir at node 1 supplies" in titles and "Reservoir at node 12 supplies" in titles and two["data"]["route"] == [12, 11]
    filled = design_distribution_network(_given(sources=[{"node": 1, "level_m": 605.5}, {"node": 30, "level_m": 597.0}],
                                                pipes=BASE["pipes"] + [{"from_node": 10, "to_node": 30, "length_m": 500, "nominal_mm": 150}]))
    steps = {i["title"]: i["value"] for i in _items(filled, "step")}
    assert steps["Reservoir at node 30 takes in"] == pytest.approx(steps["Reservoir at node 1 supplies"] - 56.22, abs=0.01)


def test_a_solution_that_does_not_settle_stops(monkeypatch):
    real = nw.solve

    def unsettled(*args, **kw):
        s = real(*args, **kw)
        return nw.Solution(s.flows, s.heads, 100, False, 1.0, 1.0)

    monkeypatch.setattr(nw, "solve", unsettled)
    r = design_distribution_network(NetworkInput())
    assert r["status"] == "stopped" and r["stop_message"].startswith("The solution did not settle in 100 iterations")
    assert r["checks_total"] == 0 and r["charts"] == []


def _random_network(rnd, sources, junctions, extra):
    """A connected network: each junction joined to one before it (or to a reservoir), then extra pipes between any two nodes."""
    ids = list(range(1, sources + junctions + 1))
    rnd.shuffle(ids)
    src, jn = ids[:sources], ids[sources:]
    pipes, pairs = [], set()

    def add(a, b):
        pipes.append({"from_node": a, "to_node": b, "length_m": rnd.uniform(50, 1500), "nominal_mm": rnd.choice([100, 150, 200, 250, 300]),
                      "internal_mm": rnd.choice([None, None, rnd.uniform(90, 310)])})
        pairs.add((min(a, b), max(a, b)))

    for i, n in enumerate(jn):
        a = rnd.choice(src + jn[:i])
        add(*rnd.sample([a, n], 2))
    every = src + jn
    while len(pipes) < junctions + extra:
        a, b = rnd.sample(every, 2)
        if (min(a, b), max(a, b)) not in pairs or rnd.random() < 0.05:  # now and then a pipe laid beside another
            add(a, b)
    base = rnd.uniform(400, 600)
    return {
        "sources": [{"node": n, "level_m": base + rnd.uniform(10, 40)} for n in src],
        "junctions": [{"node": n, "ground_m": base + rnd.uniform(-10, 8), "population": rnd.choice([0, rnd.randint(50, 3000)])} for n in jn],
        "pipes": pipes,
    }


def test_a_sweep_of_networks_holds_continuity_energy_and_its_route():
    rnd = random.Random(30)
    for _ in range(120):
        net = _random_network(rnd, rnd.randint(1, 4), rnd.randint(1, 40), rnd.randint(0, 25))
        if not any(j["population"] for j in net["junctions"]):
            net["junctions"][0]["population"] = 500
        inp = NetworkInput.model_validate({**BASE, **net, "storeys": rnd.randint(1, 3), "v_max": rnd.uniform(0.3, 6),
                                           "material": rnd.choice(["di_cml", "ci", "ms_lined", "psc", "pvc", "hdpe"]),
                                           "c_value": rnd.choice([None, rnd.uniform(60, 150)]),
                                           "town_population": rnd.randint(1000, 500_000)})
        r = design_distribution_network(inp)
        assert r["status"] in ("ok", "not_ok")
        d = r["data"]
        ids = [s.node for s in inp.sources] + [j.node for j in inp.junctions]
        head = {s.node: s.level_m for s in inp.sources} | {j.node: x["head"] for j, x in zip(inp.junctions, d["junctions"], strict=True)}
        flow = [x["flow"] for x in d["pipes"]]
        for j, x in zip(inp.junctions, d["junctions"], strict=True):  # continuity at every junction
            net_in = sum(f if p.to_node == j.node else -f if p.from_node == j.node else 0.0 for p, f in zip(inp.pipes, flow, strict=True))
            assert net_in == pytest.approx(x["draw"], abs=1e-9)
        assert sum(x["draw"] for x in d["junctions"]) == pytest.approx(d["peak_flow"], rel=1e-9)
        for p, f in zip(inp.pipes, flow, strict=True):  # every pipe loses its Hazen-Williams head the way the water flows
            bore = (p.internal_mm or p.nominal_mm) / 1000
            law = nw.hazen_williams_law(p.length_m, bore, d["c"])
            assert head[p.from_node] - head[p.to_node] == pytest.approx(law(f)[0], abs=1e-7)
        # the route: from a reservoir to the critical junction, each step along a pipe joining the two, the water flowing on
        route, used = d["route"], d["route_pipes"]
        assert route[0] in {s.node for s in inp.sources} and route[-1] == d["critical"] and len(set(route)) == len(route)
        for a, b, k in zip(route[:-1], route[1:], used, strict=True):
            p = inp.pipes[k - 1]
            assert {p.from_node, p.to_node} == {a, b}
            assert head[a] >= head[b] - 1e-9
        assert d["lost"] == pytest.approx(head[route[0]] - head[route[-1]], abs=1e-8)
        checks = _checks(r)
        assert checks["residual"]["ok"] == (d["least_residual"] >= d["residual_required"] - 1e-9)
        assert checks["velocity"]["ok"] == (d["greatest_velocity"] <= inp.v_max * (1 + 1e-9))
        assert checks["least_size"]["ok"] == (d["least_bore"] >= d["least_size"])
        assert r["status"] == ("ok" if all(c["ok"] for c in checks.values()) else "not_ok")
        assert d["loops"] == len(inp.pipes) - len(ids) + 1
        assert (d["loops"] == 0) == any("branched" in f for f in _flags(r))


def test_a_network_at_the_limits_solves_in_the_request():
    rnd = random.Random(150)
    net = _random_network(rnd, 4, 100, 50)
    assert len(net["pipes"]) == 150
    net["junctions"][0]["population"] = 900
    inp = NetworkInput.model_validate({**BASE, **net})
    start = time.perf_counter()
    r = design_distribution_network(inp)
    took = time.perf_counter() - start
    assert r["status"] in ("ok", "not_ok") and r["data"]["iterations"] <= 20 and r["data"]["imbalance"] < 1e-10
    assert took < 2.0  # about 10 ms here: no job queue is needed for a network of this size (D95)
    assert len(_items(r, "table")[0]["rows"]) == 100 and len(_items(r, "table")[1]["rows"]) == 150
