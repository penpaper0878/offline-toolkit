"""The distribution network (WAT-030, engine 1.1.0 of WAT-040): the worked example, the refusals, the branches, checks and notes, draws
entered and pipes of their own C, text IDs, a network at the limits, and a sweep of random networks. The arithmetic is in the hand check
(tests/handcheck/check_distribution.py); the solver's own tests are in test_network.py, the EPANET file's in test_epanet.py."""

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
    assert (d["critical"], d["fastest"], d["least_size"], d["least_bore"], d["residual_required"]) == ("11", "1", 150, 150, 12.0)
    assert d["route"] == ["1", "2", "3", "4", "7", "10", "11"] and d["route_pipes"] == ["1", "2", "3", "6", "11", "14"]
    assert d["inflow"] == 0 and {p["c"] for p in d["pipes"]} == {140.0} and d["pipes"][5]["pipe"] == "6"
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
    assert [c["title"] for c in pipes["columns"]] == ["Pipe", "From", "To", "Nominal", "Internal", "C", "Length", "Flow", "Velocity",
                                                      "Loss", "Loss a km"]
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
    ({"junctions": BASE["junctions"] + [{"node": 1, "ground_m": 580, "population": 10}]}, "Node 1 is entered more than once: name each"),
    ({"junctions": BASE["junctions"] + [{"node": 3, "ground_m": 580, "population": 10}, {"node": 2, "ground_m": 580, "population": 10}]},
     "Nodes 2 and 3 are entered more than once"),
    ({"pipes": BASE["pipes"] + [{"from_node": 4, "to_node": 4, "length_m": 10, "nominal_mm": 150}]}, "Pipe 15 runs from node 4 to itself."),
    ({"pipes": BASE["pipes"] + [{"from_node": 4, "to_node": 99, "length_m": 10, "nominal_mm": 150}]},
     "Pipe 15 joins node 99, which is neither a reservoir nor a junction."),
    ({"pipes": BASE["pipes"][:13]}, "Node 11 reaches no reservoir: join it to the network by a pipe."),
    ({"pipes": [p for p in BASE["pipes"] if "10" not in (p["from_node"], p["to_node"])]},
     "Nodes 10 and 11 reach no reservoir: join them to the network by a pipe."),
    ({"junctions": [{**j, "population": 0} for j in BASE["junctions"]]}, "Enter the populations the junctions serve, or their draws"),
    ({"junctions": [{**j, "population": 500, "draw_lps": -1.0 if j["node"] == "2" else 0.0} for j in BASE["junctions"]]},
     "as entered, the network draws no water"),  # inflows and draws of nought draw nothing, populations or not
    ({"pipes": [{**p, "pipe_id": "M"} for p in BASE["pipes"][:2]] + BASE["pipes"][2:]},
     "Pipe M is named more than once: give each pipe an ID of its own"),
    ({"pipes": [{**BASE["pipes"][0], "pipe_id": "3"}] + BASE["pipes"][1:]}, "Pipe 3 is named more than once"),  # an ID a row's number
    ({"pipes": BASE["pipes"] + [{"pipe_id": "Q-1", "from_node": 4, "to_node": 4, "length_m": 10, "nominal_mm": 150}]},
     "Pipe Q-1 runs from node 4 to itself."),
    ({"junctions": [{**BASE["junctions"][0], "node": "J 2"}] + BASE["junctions"][1:]}, "String should match pattern"),
    ({"junctions": [{**BASE["junctions"][0], "node": "[J2"}] + BASE["junctions"][1:]}, "String should match pattern"),
    ({"junctions": [{**BASE["junctions"][0], "node": "J" * 32}] + BASE["junctions"][1:]}, "String should match pattern"),
    ({"pipes": [{**BASE["pipes"][0], "pipe_id": "P;1"}] + BASE["pipes"][1:]}, "String should match pattern"),
    ({"junctions": [{**BASE["junctions"][0], "draw_lps": 10_001}] + BASE["junctions"][1:]}, "less than or equal to 10000"),
    ({"pipes": [{**BASE["pipes"][0], "c": 0.5}] + BASE["pipes"][1:]}, "greater than or equal to 1"),
    ({"sources": []}, "at least 1"),
    ({"sources": [{"node": 90 + i, "level_m": 600} for i in range(21)]}, "at most 20"),
    ({"junctions": [{"node": 2 + i, "ground_m": 580, "population": 10} for i in range(distribution.MOST_JUNCTIONS + 1)]},
     f"at most {distribution.MOST_JUNCTIONS}"),
    ({"pipes": [{"from_node": 1, "to_node": 2, "length_m": 10, "nominal_mm": 150}] * (distribution.MOST_PIPES + 1)},
     f"at most {distribution.MOST_PIPES}"),
    ({"pipes": [{**BASE["pipes"][0], "length_m": 0}, *BASE["pipes"][1:]]}, "greater than 0"),
    ({"pipes": [{**BASE["pipes"][0], "internal_mm": 10}, *BASE["pipes"][1:]]}, "greater than or equal to 15"),
    ({"pipes": [{**BASE["pipes"][0], "nominal_mm": 10}, *BASE["pipes"][1:]]}, "greater than or equal to 15"),
    ({"pipes": [{**BASE["pipes"][0], "nominal_mm": 2250}, *BASE["pipes"][1:]]}, "less than or equal to 2200"),
    ({"imported": "x" * 601}, "at most 600 characters"),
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
    pipes = [p for p in BASE["pipes"] if (p["from_node"], p["to_node"]) not in (("3", "6"), ("6", "7"), ("6", "9"), ("9", "10"))]
    r = design_distribution_network(_given(pipes=pipes))
    assert r["data"]["loops"] == 0 and "Loops in the network: none, a branched network" in [i["title"] for i in _items(r, "step")]
    assert any(f.startswith("The network is branched: each junction is fed from one side only") for f in _flags(r))


def test_entered_values_are_cited_as_inputs():
    r = design_distribution_network(_given(c_value=110, peak_factor=2.25, residual_m=10))
    steps = {i["title"]: i for i in _items(r, "step")}
    assert steps["Hazen-Williams C for design"]["ref"] == "Input" and steps["Hazen-Williams C for design"]["value"] == 110
    assert steps["Peak factor"]["ref"] == "Input" and steps["Least residual head"]["ref"] == "Input"
    by_default = {i["title"]: i for i in _items(design_distribution_network(NetworkInput()), "step")}
    for title in ("Hazen-Williams C for design, by the material", "Peak factor for 10000 persons", "Least residual head, 2 storeys",
                  "Least size of a pipe in a town of 187926 persons"):
        assert by_default[title]["ref"] == distribution.REF


def test_a_second_reservoir_and_one_filled_through_the_network():
    two = design_distribution_network(_given(sources=[{"node": 1, "level_m": 605.5}, {"node": 12, "level_m": 603.0}],
                                             pipes=BASE["pipes"] + [{"from_node": 12, "to_node": 11, "length_m": 800, "nominal_mm": 200}]))
    titles = [i["title"] for i in _items(two, "step")]
    assert "Reservoir at node 1 supplies" in titles and "Reservoir at node 12 supplies" in titles and two["data"]["route"] == ["12", "11"]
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


def test_draws_entered_replace_the_population_share_and_an_inflow_counts_against_them():
    junctions = [{**j, "draw_lps": {"5": 8.0, "9": 2.5, "7": -3.0}.get(j["node"])} for j in BASE["junctions"]]
    r = design_distribution_network(_given(junctions=junctions))
    d = r["data"]
    assert d["population"] == 10_000 - 1000 - 1300 - 1200 and d["peak_factor"] == 3.0
    by_pop = 3.0 * 6500 * 161.9 / 86_400
    assert d["peak_flow"] * 1000 == pytest.approx(by_pop + 8.0 + 2.5 - 3.0) and d["inflow"] * 1000 == pytest.approx(3.0)
    draws = {j["node"]: j["draw"] * 1000 for j in d["junctions"]}
    assert (draws["5"], draws["9"], draws["7"]) == pytest.approx((8.0, 2.5, -3.0))
    assert draws["2"] == pytest.approx(by_pop * 600 / 6500)
    steps = {i["title"]: i for i in _items(r, "step")}
    assert steps["Population served in 2058, the junctions drawing by population, 7 of 10"]["value"] == 6500
    assert steps["Peak flow drawn by population"]["value"] == pytest.approx(by_pop)
    assert steps["Draws at the peak entered at 2 junctions, together"]["value"] == pytest.approx(10.5)
    assert steps["Inflow entered at junction 7"]["value"] == pytest.approx(3.0)
    assert steps["Peak flow, the network's draw less the inflows"]["value"] == pytest.approx(by_pop + 7.5)
    every = design_distribution_network(_given(junctions=[{**j, "population": 0, "draw_lps": 5.0} for j in BASE["junctions"]]))
    assert every["data"]["peak_factor"] is None and every["data"]["population"] == 0 and every["data"]["peak_flow"] == pytest.approx(0.05)
    titles = [i["title"] for i in _items(every, "step")]
    assert not any(t.startswith(("Population served", "Peak factor", "Average flow")) for t in titles)
    assert "Draws at the peak entered at 10 junctions, together" in titles


def test_pipes_of_their_own_c_and_ids_name_them_throughout():
    pipes = [{**p, "pipe_id": f"M-{k}" if k != 2 else None, "c": 100.0 if k in (0, 5) else None} for k, p in enumerate(BASE["pipes"])]
    r = design_distribution_network(_given(pipes=pipes))
    d = r["data"]
    assert [p["pipe"] for p in d["pipes"]][:4] == ["M-0", "M-1", "3", "M-3"] and [p["c"] for p in d["pipes"]][:6] == [100, 140, 140, 140, 140, 100]
    steps = {i["title"]: i for i in _items(r, "step")}
    assert steps["Hazen-Williams C for design, by the material, the pipes without their own"]["value"] == 140
    assert steps["Hazen-Williams C entered for 2 of the 14 pipes"]["value"] == "100"
    assert d["fastest"] == "M-0" and r["key_results"][3]["label"] == "Greatest velocity, pipe M-0"
    _, table, _ = _items(r, "table")
    assert [row[0] for row in table["rows"]][:3] == ["M-0", "M-1", "3"] and table["rows"][0][5] == 100
    own = design_distribution_network(_given(pipes=[{**p, "c": 120.0 + k} for k, p in enumerate(BASE["pipes"])]))
    titles = [i["title"] for i in _items(own, "step")]
    assert "Hazen-Williams C entered for every pipe" in titles and "Pipe material" not in titles
    assert not any(t.startswith("Hazen-Williams C for design") for t in titles)


def test_text_ids_and_an_import_are_shown_as_entered():
    ids = {"1": "R-Hill", "11": "End-11"}
    net = {"sources": [{**s, "node": ids.get(s["node"], s["node"])} for s in BASE["sources"]],
           "junctions": [{**j, "node": ids.get(j["node"], j["node"])} for j in BASE["junctions"]],
           "pipes": [{**p, "from_node": ids.get(p["from_node"], p["from_node"]), "to_node": ids.get(p["to_node"], p["to_node"])}
                     for p in BASE["pipes"]],
           "imported": "zone.inp, flows in LPS: each junction's draw at the start of the simulation, its only period",
           "coordinates": [{"node": "R-Hill", "x": 0, "y": 0}, {"node": "End-11", "x": 1200.5, "y": -40}]}
    r = design_distribution_network(_given(**net))
    assert r["data"]["critical"] == "End-11" and r["data"]["route"][0] == "R-Hill"
    assert r["key_results"][1]["label"] == "Least residual head, junction End-11"
    assert r["charts"][0]["note"].startswith("Along the route the most water takes from the reservoir at node R-Hill to junction End-11")
    flags = _flags(r)
    assert flags[0].startswith("The network was imported: zone.inp, flows in LPS: each junction's draw at the start of the simulation, its "
                               "only period. Check the reservoirs' levels") and not any("illustrative" in f for f in flags)
    assert r["key_results"] == design_distribution_network(_given(**{**net, "coordinates": []}))["key_results"]  # the map: export only


def test_a_long_list_of_items_names_the_first_twenty():
    junctions = [{"node": f"J{k}", "ground_m": 600.0, "population": 100} for k in range(30)]
    pipes = [{"from_node": "1" if k == 0 else f"J{k - 1}", "to_node": f"J{k}", "length_m": 100, "nominal_mm": 150} for k in range(30)]
    r = design_distribution_network(_given(junctions=junctions, pipes=pipes))
    short = next(f for f in _flags(r) if "short" in f)
    assert short.startswith("Junctions J0, J1, J2, J3, J4, J5, J6, J7, J8, J9, J10, J11, J12, J13, J14, J15, J16, J17, J18, J19 and 10 more "
                            "fall short")
    with pytest.raises(ValidationError, match="Nodes J0, J1, .* and 10 more reach no reservoir"):
        NetworkInput.model_validate({**BASE, "junctions": junctions, "pipes": pipes[1:]})  # the first pipe gone, none reaches node 1


def _random_network(rnd, sources, junctions, extra):
    """A connected network: each junction joined to one before it (or to a reservoir), then extra pipes between any two nodes."""
    ids = list(range(1, sources + junctions + 1))
    rnd.shuffle(ids)
    src, jn = ids[:sources], ids[sources:]
    pipes, pairs = [], set()

    def add(a, b):
        pipes.append({"from_node": a, "to_node": b, "length_m": rnd.uniform(50, 1500), "nominal_mm": rnd.choice([100, 150, 200, 250, 300]),
                      "internal_mm": rnd.choice([None, None, rnd.uniform(90, 310)]), "c": rnd.choice([None, None, rnd.uniform(70, 150)]),
                      "pipe_id": rnd.choice([None, f"P{len(pipes) + 1}-{rnd.randint(0, 9)}"])})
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
        "junctions": [{"node": n, "ground_m": base + rnd.uniform(-10, 8), "population": rnd.choice([0, rnd.randint(50, 3000)]),
                       "draw_lps": rnd.choice([None, None, None, rnd.uniform(-2, 8)])} for n in jn],
        "pipes": pipes,
    }


def test_a_sweep_of_networks_holds_continuity_energy_and_its_route():
    rnd = random.Random(30)
    for _ in range(120):
        net = _random_network(rnd, rnd.randint(1, 4), rnd.randint(1, 40), rnd.randint(0, 25))
        labels = [p["pipe_id"] or str(k) for k, p in enumerate(net["pipes"], 1)]
        if len(set(labels)) < len(labels):  # an ID that came out twice, or as another row's number
            for k, p in enumerate(net["pipes"], 1):
                p["pipe_id"] = None if p["pipe_id"] is None else f"P{k}"
        net["junctions"][0].update(population=500, draw_lps=None)  # something drawn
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
        for p, f, x in zip(inp.pipes, flow, d["pipes"], strict=True):  # every pipe loses its Hazen-Williams head the way the water flows
            bore = (p.internal_mm or p.nominal_mm) / 1000
            assert x["c"] == (d["c"] if p.c is None else p.c)
            law = nw.hazen_williams_law(p.length_m, bore, x["c"])
            assert head[p.from_node] - head[p.to_node] == pytest.approx(law(f)[0], abs=1e-7)
        for j, x in zip(inp.junctions, d["junctions"], strict=True):  # an entered draw is drawn as entered
            if j.draw_lps is not None:
                assert x["draw"] == pytest.approx(j.draw_lps / 1000, abs=1e-12)
        by_label = {lab: p for lab, p in zip(distribution.pipe_labels(inp.pipes), inp.pipes, strict=True)}
        inflows = any(x["draw"] < 0 for x in d["junctions"])
        # the route: from a reservoir to the critical junction, each step along a pipe joining the two, the water flowing on
        route, used = d["route"], d["route_pipes"]
        assert route[0] in {s.node for s in inp.sources} and route[-1] == d["critical"] and len(set(route)) == len(route)
        for a, b, k in zip(route[:-1], route[1:], used, strict=True):
            p = by_label[k]
            assert {p.from_node, p.to_node} == {a, b}
            # downhill all the way, unless water flows in at a junction: the route may climb past it (interpretation 280)
            assert inflows or head[a] >= head[b] - 1e-9
        assert d["lost"] == pytest.approx(head[route[0]] - head[route[-1]], abs=1e-8)
        checks = _checks(r)
        assert checks["residual"]["ok"] == (d["least_residual"] >= d["residual_required"] - 1e-9)
        assert checks["velocity"]["ok"] == (d["greatest_velocity"] <= inp.v_max * (1 + 1e-9))
        assert checks["least_size"]["ok"] == (d["least_bore"] >= d["least_size"])
        assert r["status"] == ("ok" if all(c["ok"] for c in checks.values()) else "not_ok")
        assert d["loops"] == len(inp.pipes) - len(ids) + 1
        assert (d["loops"] == 0) == any("branched" in f for f in _flags(r))


def _town(rnd, sources, junctions, pipes):
    """A network laid out as a town: junctions on a grid, a random tree of pipes between neighbours, then more pipes between
    neighbours (short loops) up to the number, each reservoir feeding a junction of its own."""
    side = int(junctions ** 0.5) + 1
    cells = [(i, j) for i in range(side) for j in range(side)][:junctions]
    name = {c: f"J{k + 1}" for k, c in enumerate(cells)}

    def near(c):
        return [o for o in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1), (c[0] + 1, c[1] + 1), (c[0] - 1, c[1] - 1))
                if o in name]

    seen, frontier, ends = {cells[0]}, [cells[0]], []
    while frontier:
        c = frontier.pop(rnd.randrange(len(frontier)))
        for o in near(c):
            if o not in seen:
                seen.add(o)
                frontier.append(o)
                ends.append((name[c], name[o]))
    have = {frozenset(e) for e in ends}
    while len(ends) < pipes - sources:
        c = rnd.choice(cells)
        o = rnd.choice(near(c))
        if frozenset((name[c], name[o])) not in have:
            have.add(frozenset((name[c], name[o])))
            ends.append((name[c], name[o]))
    ends += [(f"R{k + 1}", name[c]) for k, c in enumerate(rnd.sample(cells, sources))]
    return {
        "sources": [{"node": f"R{k + 1}", "level_m": 620.0} for k in range(sources)],
        "junctions": [{"node": name[c], "ground_m": 570 + 0.01 * (c[0] + c[1]) + rnd.uniform(0, 3), "population": rnd.randint(0, 400)}
                      for c in cells],
        "pipes": [{"pipe_id": f"P{k}", "from_node": a, "to_node": b, "length_m": rnd.uniform(60, 250),
                   "nominal_mm": 400 if a.startswith("R") else rnd.choice([100, 150, 200, 250])} for k, (a, b) in enumerate(ends, 1)],
    }


def test_a_network_at_the_limits_solves_in_the_request():
    net = _town(random.Random(150), distribution.MOST_SOURCES, distribution.MOST_JUNCTIONS, distribution.MOST_PIPES)
    assert len(net["pipes"]) == distribution.MOST_PIPES and len(net["junctions"]) == distribution.MOST_JUNCTIONS
    start = time.perf_counter()
    inp = NetworkInput.model_validate({**BASE, **net, "v_max": 3.0})
    r = design_distribution_network(inp)
    took = time.perf_counter() - start
    # continuity to a tenth of a millilitre a second: the round-off of the heads through the pipes at rest, whose gradient is bounded
    assert r["status"] in ("ok", "not_ok") and r["data"]["iterations"] <= 30 and r["data"]["imbalance"] < 1e-7
    assert took < 12.0  # about two seconds here: no job queue is needed for a network of this size (D95, D96)
    assert len(_items(r, "table")[0]["rows"]) == distribution.MOST_JUNCTIONS and len(_items(r, "table")[1]["rows"]) == distribution.MOST_PIPES


def test_a_network_of_many_long_loops_is_refused_before_it_is_solved():
    """Pipes between any two of thousands of junctions close loops across the whole network: the envelope of its equations is
    nearly the whole matrix, and their factorisation would take minutes (D96)."""
    net = _random_network(random.Random(151), 4, 2000, 1000)
    net["junctions"][0].update(population=900, draw_lps=None)
    for k, p in enumerate(net["pipes"], 1):
        p["pipe_id"] = None if p["pipe_id"] is None else f"P{k}"
    start = time.perf_counter()
    with pytest.raises(ValidationError, match=r"The network has too many long loops to solve here: its equations, ordered to keep them "
                                              r"compact, take some [\d,]+ million multiplications to solve, beyond the 8 million the "
                                              r"design allows\. Divide it into zones"):
        NetworkInput.model_validate({**BASE, **net})
    assert time.perf_counter() - start < 3.0
    town = _town(random.Random(152), 4, 2000, 3000)
    ids = [s["node"] for s in town["sources"]] + [j["node"] for j in town["junctions"]]
    index = {n: i for i, n in enumerate(ids)}
    assert nw.envelope_work(len(ids), [(index[p["from_node"]], index[p["to_node"]]) for p in town["pipes"]], set(range(4))) < 3_000_000


def test_the_envelope_work_of_a_chain_a_ring_and_a_star():
    # a chain from a source: each row holds its diagonal and the node before it, a width of one: half of 0 + 1 + 1 + 1
    assert nw.envelope_work(5, [(0, 1), (1, 2), (2, 3), (3, 4)], {0}) == 1
    order, first = nw.envelope(5, [(0, 1), (1, 2), (2, 3), (3, 4)], {0})
    assert sorted(order) == [1, 2, 3, 4] and [k - f for k, f in enumerate(first)] == [0, 1, 1, 1]
    # a ring of six through the source: the free nodes a chain of five
    ring = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0)]
    assert [k - f for k, f in enumerate(nw.envelope(6, ring, {0})[1])] == [0, 1, 1, 1, 1]
    # nodes about a hub: the search starts at a node of the rim, so the hub comes next to last, its row reaching back to the first
    star = [(0, 1)] + [(1, k) for k in range(2, 7)]
    order, first = nw.envelope(7, star, {0})
    assert order == [6, 5, 4, 3, 1, 2] and [k - f for k, f in enumerate(first)] == [0, 0, 0, 0, 4, 1]
    assert nw.envelope_work(7, star, {0}) == 8  # half of 16 + 1


def test_the_report_lists_the_inputs_without_the_map_and_old_numbered_nodes_as_entered():
    """The coordinates are kept for the EPANET file, not printed; a revision saved under engine 1.0.0 numbered its nodes, and its
    numbers read as entered, not as quantities with separators."""
    from app.modules.structural.domain.compare import input_rows
    from app.modules.structural.domain.registry import ELEMENTS

    schema = ELEMENTS["distribution_network"].input_schema()
    old = {**BASE, "sources": [{"node": 1001, "level_m": 600}], "junctions": [{"node": 1002, "ground_m": 570, "population": 900}],
           "pipes": [{"from_node": 1001, "to_node": 1002, "length_m": 1500.5, "nominal_mm": 150}],
           "coordinates": [{"node": "1001", "x": 0, "y": 0}]}
    rows = {r.key: r.lines for r in input_rows(schema, old)}
    assert "coordinates" not in rows and "imported" in rows
    assert rows["sources"] == ["1. node 1001, water level 600 m"]
    assert rows["pipes"][0].startswith("1. pipe 1, from 1001, to 1002, length 1,500.5 m, nominal 150 mm")  # a pipe without an ID by its row
    assert NetworkInput.model_validate(old).pipes[0].from_node == "1001"  # and the engine reads them as their IDs
