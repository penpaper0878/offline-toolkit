"""The extended period kernel (app.engineering.extended_period): pumps' curves by EPANET's rules, and whole simulations against EPANET
2.3's own results (tests/fixtures/epanet_eps, written by generate.py there with the EPANET toolkit), given EPANET's own law of loss:
the times of the steps, the links' states, the heads, the flows and the pumps' power. Then what holds of any simulation (continuity at
every junction, each tank's volume carried at its inflow, the energy), a junction cut off by an empty tank, a pump that cannot lift
the head asked of it, and what is refused."""

import json
import math
import pathlib

import pytest

from app.engineering import extended_period as ep
from app.engineering.network import hazen_williams_law

FIXTURES = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "epanet_eps"


def epanet_hw(length: float, d: float, c: float):
    """EPANET's Hazen-Williams law, worked as EPANET works it in feet and cfs (R = 4.727 L / (C^1.852 d^4.871)) with its least
    gradient, in SI: the network's own law (10.67 with exponents 1.852 and 4.87, by the velocity form) differs by about 0.1%."""
    r = 4.727 * (length / ep.FT) / c ** 1.852 / (d / ep.FT) ** 4.871

    def law(q: float) -> tuple[float, float]:
        qc = abs(q) / ep.CFS
        g = 1.852 * r * qc ** 0.852
        if g < 1e-7:
            g = 1e-7 / 1.852
            h = g * qc
        else:
            h = g * qc / 1.852
        return math.copysign(h * ep.FT, q), g * ep.FT / ep.CFS

    return law


def _seconds(words: list[str]) -> int:
    """A control's time: hours, h:mm, or a clock time with AM or PM."""
    h, _, m = words[0].partition(":")
    t = float(h) * 3600 + (float(m) * 60 if m else 0.0)
    if len(words) > 1 and words[1].upper() in ("AM", "PM"):
        t = t % 43_200 + (43_200 if words[1].upper() == "PM" else 0)
    return int(round(t))


def model_of(net: dict) -> tuple[ep.Model, list[str], list[str]]:
    """The kernel's model of a fixture's network, with EPANET's law of loss; the node and link IDs in the kernel's order."""
    nodes = [j[0] for j in net["junctions"]] + [r[0] for r in net["reservoirs"]] + [t[0] for t in net["tanks"]]
    at = {n: i for i, n in enumerate(nodes)}
    elevation = [j[1] for j in net["junctions"]] + [r[1] for r in net["reservoirs"]] + [t[1] for t in net["tanks"]]
    tanks = [ep.Tank(at[t[0]], t[1], t[3], t[4], t[2], math.pi * t[5] ** 2 / 4) for t in net["tanks"]]
    pats = list(net["patterns"])
    default = net["default_pattern"]
    replaced = {d[0] for d in net["demands"]}  # as EPANET takes them, a junction's [DEMANDS] replace its demand in [JUNCTIONS]
    demands = []
    for j, _, q, pat in net["junctions"]:
        if j not in replaced and q:
            pat = pat or default
            demands.append(ep.Demand(at[j], q / 1000, pats.index(pat) if pat else None))
    demands += [ep.Demand(at[j], q / 1000, pats.index(pat) if pat else None) for j, q, pat in net["demands"]]
    links, ids = [], []
    for p, a, b, L, d, c, st in net["pipes"]:
        links.append(ep.Link(at[a], at[b], "cv" if st == "CV" else "pipe", law=epanet_hw(L, d / 1000, c), diameter=d / 1000,
                             closed=st == "CLOSED"))
        ids.append(p)
    for p, a, b, curve, speed, st in net["pumps"]:
        pts = [(q / 1000, h) for q, h in net["curves"][curve]]
        links.append(ep.Link(at[a], at[b], "pump", curve=ep.pump_curve(pts), efficiency=net["efficiency"] / 100, closed=st == "CLOSED",
                             setting=speed))
        ids.append(p)
    for v, a, b, d, kind, s, minor, fixed in net["valves"]:
        setting = None if fixed else s / 1000 if kind == "FCV" else s
        links.append(ep.Link(at[a], at[b], kind.lower(), diameter=d / 1000, minor=minor, closed=fixed == "CLOSED", setting=setting))
        ids.append(v)
    controls = []
    for text in net["controls"]:
        w = text.split()
        k = ids.index(w[1])
        kind = links[k].kind
        if w[2] in ("OPEN", "CLOSED"):
            status = ep.OPEN if w[2] == "OPEN" else ep.CLOSED
            setting = (1.0 if status == ep.OPEN else 0.0) if kind == "pump" else None
        elif kind == "pump":
            setting = float(w[2])
            status = ep.OPEN if setting > 0 else ep.CLOSED
        else:
            status, setting = ep.ACTIVE, float(w[2]) / (1000 if kind == "fcv" else 1)
        if w[3] == "IF":
            node = at[w[5]]
            controls.append(ep.Control(k, status, setting, w[6].lower(), node, elevation[node] + float(w[7])))
        elif w[4] == "TIME":
            controls.append(ep.Control(k, status, setting, "timer", time=_seconds(w[5:])))
        else:
            controls.append(ep.Control(k, status, setting, "clock", time=_seconds(w[5:]) % 86_400))
    t = net["times"]
    model = ep.Model(len(nodes), elevation, {at[r[0]]: r[1] for r in net["reservoirs"]}, tanks, links, demands,
                     [net["patterns"][p] for p in pats], controls, t["duration"], t["step"], t["pattern_step"], t["start_clock"])
    return model, nodes, ids


def _pump_state(sim_status: int, q: float, link: ep.Link, speed: float | None) -> int:
    """EPANET's state of a pump: 0 unable to deliver the head, 2 closed, 3 open, 5 open beyond the end of its curve."""
    if sim_status == ep.XHEAD:
        return 0
    if sim_status <= ep.CLOSED:
        return 2
    return 5 if abs(q) > (speed or 1.0) * link.curve.q_max * (1 + 1e-9) else 3


@pytest.mark.parametrize("name", ["pumped", "valves"])
def test_a_simulation_against_epanet(name):
    ref = json.loads((FIXTURES / f"{name}.json").read_text())
    model, nodes, ids = model_of(ref["network"])
    sim = ep.simulate(model)
    assert sim.settled and [i.time for i in sim.instants] == [r["time"] for r in ref["instants"]]
    for inst, r in zip(sim.instants, ref["instants"], strict=True):
        assert inst.cut == [] and inst.dropped == []
        for i, n in enumerate(nodes):
            assert inst.heads[i] == pytest.approx(r["heads"][n], abs=1e-3), (inst.time, n)
        for k, lid in enumerate(ids):
            lk = model.links[k]
            assert (inst.status[k] > ep.CLOSED) == r["open"][lid], (inst.time, lid, ep.STATE[inst.status[k]])
            assert inst.flows[k] * 1000 == pytest.approx(r["flows"][lid], abs=2e-3), (inst.time, lid)
            if lk.kind == "pump":
                assert _pump_state(inst.status[k], inst.flows[k], lk, inst.settings[k]) == r["pump_state"][lid], (inst.time, lid)
                # EPANET's power takes the water's weight as 9.80 kN/m3 (8.814 ft-lb/s per horsepower), the kernel 9.81
                assert inst.power[k] == pytest.approx(r["power"][lid], rel=2e-3, abs=1e-3), (inst.time, lid)


def test_tanks_run_empty_and_refilled_against_epanet():
    """A tank run empty and a sump run dry under its pump, each refilled later: the times and every link's state as EPANET gives
    them, and the heads and flows outside the junctions cut off. EPANET forces the demand of the junctions cut off through the
    closed links' slight conductance, their heads millions of metres below the rest; the kernel drops that demand."""
    ref = json.loads((FIXTURES / "empty.json").read_text())
    model, nodes, ids = model_of(ref["network"])
    sim = ep.simulate(model)
    assert sim.settled and [i.time for i in sim.instants] == [r["time"] for r in ref["instants"]]
    cut_off = set()
    for inst, r in zip(sim.instants, ref["instants"], strict=True):
        cut = set(inst.cut)
        cut_off |= {nodes[i] for i in cut}
        assert inst.dropped == sorted(cut)  # every junction here draws water at every hour
        for i, n in enumerate(nodes):
            if i in cut:
                assert r["heads"][n] < -1e5, (inst.time, n)
            else:
                assert inst.heads[i] == pytest.approx(r["heads"][n], abs=1e-3), (inst.time, n)
        for k, lid in enumerate(ids):
            lk = model.links[k]
            assert (inst.status[k] > ep.CLOSED) == r["open"][lid], (inst.time, lid, ep.STATE[inst.status[k]])
            if lk.a not in cut and lk.b not in cut:
                assert inst.flows[k] * 1000 == pytest.approx(r["flows"][lid], abs=2e-3), (inst.time, lid)
    assert cut_off == {"A", "B", "C", "D"}
    tank_events = [(e.index, e.after) for e in sim.events if e.kind == "tank"]
    assert (0, 0.0) in tank_events and (1, 0.0) in tank_events and (0, 1.0) in tank_events  # T empty, S dry, T full


def test_a_curve_of_one_point_is_epanets_power_curve():
    c = ep.pump_curve([(0.03, 42.0)])
    assert c.power and c.h_max == pytest.approx(1.33334 * 42) and c.head(0.03) == pytest.approx(42.0)
    assert c.head(0.06) == pytest.approx(0.0, abs=1e-9) and c.q_max == pytest.approx(0.06) and c.q0 == 0.03
    assert c.head(0.03, 0.9) == pytest.approx(0.81 * c.head(0.03 / 0.9))  # the affinity laws: s^2 h(q / s)


def test_a_curve_of_three_points_from_nought_passes_through_them():
    c = ep.pump_curve([(0.0, 52.0), (0.030, 42.0), (0.045, 30.0)])
    assert c.power and c.c == pytest.approx(math.log(22 / 10) / math.log(1.5))
    assert [c.head(q) for q in (0.0, 0.030, 0.045)] == [pytest.approx(52.0), pytest.approx(42.0), pytest.approx(30.0)]
    h, g = c.law(1.0)(0.030)
    assert h == pytest.approx(-42.0) and g == pytest.approx(c.c * c.b * 0.030 ** (c.c - 1))  # its loss the head given, reversed


def test_a_curve_of_other_points_runs_straight_between_them_and_on_past_the_last():
    c = ep.pump_curve([(0.0, 48.0), (0.002, 46.5), (0.004, 43.0), (0.006, 37.0), (0.008, 28.0)])
    assert not c.power and c.h_max == 48.0 and c.q_max == 0.008 and c.q0 == 0.004
    assert c.head(0.003) == pytest.approx((46.5 + 43.0) / 2) and c.head(0.010) == pytest.approx(28.0 - 9.0)
    assert c.head(0.005, 0.9) == pytest.approx(0.81 * c.head(0.005 / 0.9))


@pytest.mark.parametrize("points, why", [
    ([], "no points"),
    ([(0.0, 40.0)], "heads must fall"),
    ([(0.0, 40.0), (0.01, 45.0), (0.02, 30.0)], "heads must fall"),
    ([(0.01, 40.0), (0.01, 35.0)], "flows must rise"),
    ([(0.01, 40.0), (0.02, 41.0)], "heads must fall"),
])
def test_points_that_make_no_curve_are_refused(points, why):
    with pytest.raises(ep.CurveRefused, match=why):
        ep.pump_curve(points)


def _junction_balance(model: ep.Model, inst: ep.Instant) -> float:
    """The greatest error of continuity at a junction, each closed link given the seepage of its resistance, (H_a - H_b) / CBIG,
    which the instant reports as none."""
    fixed = set(model.reservoirs) | {t.node for t in model.tanks}
    q = [(inst.heads[lk.a] - inst.heads[lk.b]) / ep.CBIG if inst.status[k] <= ep.CLOSED else inst.flows[k]
         for k, lk in enumerate(model.links)]
    worst = 0.0
    for i in range(model.n):
        if i in fixed:
            continue
        net = sum(q[k] if lk.b == i else -q[k] if lk.a == i else 0.0 for k, lk in enumerate(model.links))
        worst = max(worst, abs(net - inst.demand[i]))
    return worst


@pytest.mark.parametrize("name", ["pumped", "valves"])
def test_continuity_at_every_junction_and_each_tank_carried_at_its_inflow(name):
    model, _, _ = model_of(json.loads((FIXTURES / f"{name}.json").read_text())["network"])
    sim = ep.simulate(model)
    for a, b in zip(sim.instants, sim.instants[1:], strict=False):
        # within the round-off of a pipe at rest, its gradient EPANET's least, RQTOL: 1e-14 m of head is 2e-8 m3/s of flow
        assert _junction_balance(model, a) < 5e-8, a.time
        for i, tk in enumerate(model.tanks):
            q = sum(a.flows[k] if lk.b == tk.node else -a.flows[k] if lk.a == tk.node else 0.0
                    for k, lk in enumerate(model.links) if a.status[k] > ep.CLOSED)
            carried = min(max(a.volumes[i] + q * (b.time - a.time), tk.area * tk.least), tk.area * tk.most)
            if abs(q) <= ep.QZERO:  # as EPANET leaves a tank whose net flow is within its tolerance
                carried = a.volumes[i]
            assert b.volumes[i] == pytest.approx(carried, abs=abs(q) * 1.0001 + 1e-9), (a.time, i)  # EPANET's cap within a second
            assert b.heads[tk.node] == pytest.approx(tk.floor + b.volumes[i] / tk.area, abs=1e-9)
    hours = {k: 0.0 for k, lk in enumerate(model.links) if lk.kind == "pump"}
    energy = dict.fromkeys(hours, 0.0)
    for a, b in zip(sim.instants, sim.instants[1:], strict=False):
        for k in hours:
            if a.status[k] > ep.CLOSED:
                hours[k] += (b.time - a.time) / 3600
                energy[k] += a.power[k] * (b.time - a.time) / 3600
    assert all(sim.running[k] == pytest.approx(hours[k]) and sim.energy[k] == pytest.approx(energy[k]) for k in hours)


def test_the_pumped_zone_keeps_its_reservoir_between_the_controls_levels():
    model, _, ids = model_of(json.loads((FIXTURES / "pumped.json").read_text())["network"])
    sim = ep.simulate(model)
    levels = {i.time: i.heads[model.tanks[0].node] - model.tanks[0].floor for i in sim.instants}
    assert levels[9359] == pytest.approx(4.5, abs=1e-3) and levels[31031] == pytest.approx(1.5, abs=1e-3)
    assert min(levels.values()) == pytest.approx(1.492246, abs=1e-5)  # still falling for an hour after the pump starts, as in EPANET
    fired = [(e.time, ids[e.index], ep.STATE[e.after]) for e in sim.events if e.kind == "state"]
    assert fired == [(9359, "P1", "closed"), (31031, "P1", "open"), (73239, "P1", "closed")]
    assert all(e.cause in (0, 1) for e in sim.events if e.kind == "state")  # each set by the level controls
    assert sim.running[ids.index("P1")] == pytest.approx((9359 + 73239 - 31031) / 3600) and sim.running[ids.index("P2")] == 0


def _branch(start: float) -> ep.Model:
    """A tank feeding a junction at the end of a pipe, nothing else."""
    tank = ep.Tank(0, 50.0, 0.5, 4.0, start, 20.0)
    pipe = ep.Link(0, 1, "pipe", law=hazen_williams_law(300, 0.15, 130), diameter=0.15)
    return ep.Model(2, [50.0, 40.0], {}, [tank], [pipe], [ep.Demand(1, 0.005)], [], duration=6 * 3600)


def test_a_junction_cut_off_by_an_empty_tank_draws_nothing():
    sim = ep.simulate(_branch(1.5))
    empty = int(round(20.0 * (1.5 - 0.5) / 0.005))  # 4000 s
    assert [i.time for i in sim.instants[:3]] == [0, 3600, empty]
    for inst in sim.instants[2:]:  # the tank empty: the junction is cut off, its demand dropped, and nothing flows
        assert inst.cut == [1] and inst.dropped == [1] and inst.demand[1] == 0.0 and abs(inst.flows[0]) < 1e-9
        assert inst.volumes[0] == pytest.approx(20.0 * 0.5) and inst.heads[1] == pytest.approx(inst.heads[0], abs=1e-6)
    assert sim.instants[1].cut == [] and sim.instants[1].demand[1] == 0.005
    assert [(e.time, e.kind, e.after) for e in sim.events if e.kind == "tank"] == [(empty, "tank", 0.0)]


def test_a_pump_asked_for_more_head_than_it_can_give_shuts_until_it_can():
    # a pump of 20 m shut-off head asked to lift 25 m into a tank: it cannot, and delivers nothing
    curve = ep.pump_curve([(0.0, 20.0), (0.01, 16.0), (0.02, 8.0)])
    tank = ep.Tank(2, 125.0, 0.0, 5.0, 1.0, 10.0)
    links = [ep.Link(0, 1, "pump", curve=curve), ep.Link(1, 2, "pipe", law=hazen_williams_law(200, 0.1, 130), diameter=0.1)]
    sim = ep.simulate(ep.Model(3, [100.0, 100.0, 125.0], {0: 100.0}, [tank], links, [], [], duration=3600))
    assert all(i.status[0] == ep.XHEAD and abs(i.flows[0]) < 1e-6 for i in sim.instants)
    assert sim.running[0] == 0 and sim.energy[0] == 0


def test_a_check_valve_holds_the_water_in_a_tank_and_lets_it_out():
    # a tank above a junction fed by a reservoir: the check valve lets the tank feed the junction, never the other way
    tank = ep.Tank(2, 60.0, 0.0, 5.0, 4.0, 5.0)
    links = [ep.Link(0, 1, "pipe", law=hazen_williams_law(500, 0.1, 130), diameter=0.1),
             ep.Link(2, 1, "cv", law=hazen_williams_law(100, 0.1, 130), diameter=0.1)]
    model = ep.Model(3, [100.0, 30.0, 60.0], {0: 70.0}, [tank], links, [ep.Demand(1, 0.004)], [], duration=7200)
    sim = ep.simulate(model)
    assert sim.instants[0].status[1] == ep.CLOSED and abs(sim.instants[0].flows[1]) < 1e-6  # the reservoir higher: held shut
    model = ep.Model(3, [100.0, 30.0, 60.0], {0: 60.0}, [ep.Tank(2, 60.0, 0.0, 5.0, 4.0, 5.0)], links, [ep.Demand(1, 0.004)], [],
                     duration=7200)
    first = ep.simulate(model).instants[0]
    assert first.status[1] == ep.OPEN and first.flows[1] > 0.001  # the tank higher: it feeds the junction


@pytest.mark.parametrize("valves, fault", [
    ([("prv", 1, 0)], "joins a reservoir or tank"),
    ([("prv", 1, 2), ("prv", 2, 3)], "run in series"),
    ([("prv", 1, 3), ("prv", 2, 3)], "share an outlet"),
    ([("psv", 1, 2), ("psv", 1, 3)], "share an inlet"),
    ([("prv", 1, 2), ("psv", 2, 3)], "a PSV's inlet at a PRV's outlet"),
])
def test_valves_placed_as_epanet_refuses_are_refused(valves, fault):
    links = [ep.Link(0, 1, "pipe", law=hazen_williams_law(100, 0.1, 130)), ep.Link(1, 2, "pipe", law=hazen_williams_law(100, 0.1, 130)),
             ep.Link(2, 3, "pipe", law=hazen_williams_law(100, 0.1, 130))]
    links += [ep.Link(a, b, kind, diameter=0.1, setting=10.0) for kind, a, b in valves]
    model = ep.Model(4, [50.0, 40.0, 40.0, 40.0], {0: 90.0}, [], links, [ep.Demand(3, 0.002)], [])
    assert any(fault in f for f in ep.valve_faults(model))
    with pytest.raises(ValueError, match="EPANET refuses"):
        ep.simulate(model)


def test_a_node_out_of_reach_of_any_reservoir_or_tank_is_refused():
    links = [ep.Link(0, 1, "pipe", law=hazen_williams_law(100, 0.1, 130)), ep.Link(2, 3, "pipe", law=hazen_williams_law(100, 0.1, 130))]
    with pytest.raises(ValueError, match=r"Nodes \[2, 3\] reach no reservoir or tank"):
        ep.simulate(ep.Model(4, [50.0, 40.0, 40.0, 40.0], {0: 90.0}, [], links, [ep.Demand(3, 0.002)], []))


def test_a_simulation_that_does_not_settle_stops_saying_when(monkeypatch):
    monkeypatch.setattr(ep, "MAX_ITER", 1)
    model, _, _ = model_of(json.loads((FIXTURES / "pumped.json").read_text())["network"])
    sim = ep.simulate(model)
    assert not sim.settled and sim.stop == "at 0 s" and sim.instants == []
