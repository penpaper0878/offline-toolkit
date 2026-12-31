#!/usr/bin/env python3
"""Independent hand check of the distribution network (WAT-030), by other routes than the engine's:

  * each junction's draw as its share of the population times the rate per head and the peak factor, the factor from its own table
    of population bands for the population drawing by population (the engine takes the peak flow first and shares it), or the draw
    entered for it, a negative draw an inflow (engine 1.1.0);
  * the flows by Hardy Cross's corrections round the loops (the engine solves for the heads by the gradient method): a spanning
    forest grown from the reservoirs, the tree's flows carrying the demand beyond each pipe, a loop for each pipe off the tree, a
    pseudo-loop where that pipe joins two reservoirs' trees, corrected in turn until no correction is left; each pipe's loss by
    Hazen-Williams in the form h = K L Q^1.852 / (C^1.852 D^4.87), K from the velocity form (the engine works the slope from the
    velocity), with the pipe's own C or the network's;
  * the heads walked down the forest from the reservoirs by the losses, and continuity at every junction and the sum round every
    loop of the engine's own flows;
  * the residual heads, the critical junction, the fastest pipe, the least bore, the least size for the town and the residual head
    for the storeys from their own tables;
  * the route the most water takes, walked back from the critical junction by the pipe bringing the most water into each node, its
    distances, the gradient and energy line along it, and the chart, its distance axis's ticks the least round step that gives no more
    than eight intervals;
  * the checks, the status, the key results and the notes.

Cases: the worked example; a second reservoir at the far end; a branched network; three storeys, short of head; a lower velocity
limit; a DN 100 pipe in a large town; a small town, where DN 100 is the least; a peak factor and a residual head entered; plastic
pipes with their internal diameters; an old network's C entered; pipes entered against the flow; a design year too soon; a main laid
twice; the far junction's gradient just below its ground; a large population (peak factors 2.5 and 2.0); a junction at rest on high
ground; a lower reservoir filled through the network; junctions numbered out of order; draws entered at three junctions, one an
inflow; every draw entered; draws entered that take the population drawing by population below a band of the peak factor; pipes of
their own C; nodes and pipes named by text IDs, as an imported network.

Run:  python tests/handcheck/check_distribution.py
"""

from __future__ import annotations

import copy
import math
import pathlib
import sys
from collections import deque

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from app.modules.water.domain.distribution import NetworkInput, design_distribution_network  # noqa: E402

PERIOD = 30  # Table 2.1, the distribution system
REST = 1e-6  # m3/s: a pipe carrying less is at rest, reported in the direction entered and bringing no water on the route
RESIDUAL = {1: 7.0, 2: 12.0, 3: 17.0}  # m, for 1, 2 or 3 storeys
C_TABLE = {"di_cml": 140.0, "ci": 100.0, "ms_lined": 120.0, "psc": 120.0, "pvc": 145.0, "hdpe": 140.0}
G = 9.81
# Hazen-Williams with the flow: Q = 0.849 C (D/4)^0.63 S^0.54 (pi D^2 / 4), so S = K Q^(1/0.54) / (C^(1/0.54) D^(2.63/0.54))
K_HW = (4 ** 1.63 / (0.849 * math.pi)) ** (1 / 0.54)
N_HW = 1 / 0.54


def peak_factor(population: int) -> float:
    if population > 200_000:
        return 2.0
    if population > 50_000:
        return 2.5
    return 3.0


def least_size(town: int) -> int:
    return 150 if town > 50_000 else 100


BASE = NetworkInput().model_dump()


def variant(**changes) -> dict:
    d = copy.deepcopy(BASE)
    d.update(changes)
    return d


def pipes_without(*pairs) -> list[dict]:
    gone = {(str(a), str(b)) for a, b in pairs}
    return [p for p in BASE["pipes"] if (p["from_node"], p["to_node"]) not in gone]


def reversed_pipes(*indices) -> list[dict]:
    out = copy.deepcopy(BASE["pipes"])
    for i in indices:
        out[i]["from_node"], out[i]["to_node"] = out[i]["to_node"], out[i]["from_node"]
    return out


def pipe(a, b, length, dn, internal=None) -> dict:
    return {"from_node": a, "to_node": b, "length_m": float(length), "nominal_mm": dn, "internal_mm": internal}


def junction(node, ground, population, draw=None) -> dict:
    return {"node": node, "ground_m": ground, "population": population, "draw_lps": draw}


def with_draws(draws: dict) -> list[dict]:
    """The worked example's junctions, some with their draws entered (node number: L/s)."""
    return [{**j, "draw_lps": draws.get(int(j["node"]))} for j in BASE["junctions"]]


# The worked example named as an EPANET file names its items: nodes by text, pipes by IDs of their own, two left to their row numbers
NAMES = {"1": "R-Hill", "2": "J-2", "3": "J-3", "4": "Market", "5": "J-5", "6": "J-6", "7": "J-7", "8": "J-8", "9": "School",
         "10": "J-10", "11": "End"}
NAMED = variant(
    sources=[{**s, "node": NAMES[s["node"]]} for s in BASE["sources"]],
    junctions=[{**j, "node": NAMES[j["node"]]} for j in BASE["junctions"]],
    pipes=[{**p, "from_node": NAMES[p["from_node"]], "to_node": NAMES[p["to_node"]], "pipe_id": None if k in (4, 9) else f"P-{100 + k}"}
           for k, p in enumerate(BASE["pipes"])],
    imported="hill.inp, flows in LPS: each junction's draw at the start of the simulation, its only period")


CASES = [
    ("worked example", {}),
    ("a second reservoir at the far end", variant(sources=[{"node": 1, "level_m": 605.5}, {"node": 12, "level_m": 603.0}],
                                                  pipes=BASE["pipes"] + [pipe(12, 11, 800, 200)])),
    ("a branched network", variant(pipes=pipes_without((3, 6), (6, 7), (6, 9), (9, 10)))),
    ("three storeys, short of head", variant(storeys=3)),
    ("a lower velocity limit", variant(v_max=0.5)),
    ("a DN 100 pipe in a large town", variant(pipes=[*BASE["pipes"][:13], pipe(10, 11, 600, 100)])),
    ("a small town, DN 100 the least", variant(town_population=30_000, pipes=[*BASE["pipes"][:13], pipe(10, 11, 600, 100)])),
    ("a peak factor and a residual head entered", variant(peak_factor=2.25, residual_m=10.0)),
    ("plastic pipes with their internal diameters", variant(material="hdpe", pipes=[
        {**p, "nominal_mm": {300: 315, 250: 280, 200: 225, 150: 180}[p["nominal_mm"]],
         "internal_mm": {300: 290.6, 250: 258.4, 200: 207.6, 150: 166.2}[p["nominal_mm"]]} for p in BASE["pipes"]])),
    ("an old network's C entered", variant(c_value=100.0)),
    ("pipes entered against the flow", variant(pipes=reversed_pipes(0, 3, 7, 13))),
    ("a design year too soon", variant(design_year=2050)),
    ("a main laid twice", variant(pipes=[pipe(1, 2, 1500, 250), *BASE["pipes"][1:], pipe(1, 2, 1500, 200)])),
    ("the far junction just below the gradient", variant(junctions=[{**j, "population": round(j["population"] * 2.05)} for j in BASE["junctions"]])),
    ("a large population", variant(junctions=[{**j, "population": j["population"] * 8} for j in BASE["junctions"]], v_max=6.0)),
    ("a larger one still", variant(junctions=[{**j, "population": j["population"] * 25} for j in BASE["junctions"]], v_max=6.0,
                                   pipes=[{**p, "nominal_mm": p["nominal_mm"] * 3} for p in BASE["pipes"]])),
    ("a junction at rest on high ground", variant(junctions=BASE["junctions"] + [junction(12, 591.5, 0)],
                                                  pipes=BASE["pipes"] + [pipe(2, 12, 250, 150)])),
    ("a lower reservoir filled through the network", variant(sources=[{"node": 1, "level_m": 605.5}, {"node": 30, "level_m": 597.0}],
                                                             pipes=BASE["pipes"] + [pipe(10, 30, 500, 150)])),
    ("draws entered at three junctions, one an inflow", variant(junctions=with_draws({5: 8.0, 9: 2.5, 7: -3.0}))),
    ("every draw entered", variant(junctions=[{**j, "population": 0, "draw_lps": round(0.4 + 0.37 * k, 3)}
                                              for k, j in enumerate(BASE["junctions"])])),
    ("draws entered take the population below a band", variant(
        junctions=[{**j, "population": j["population"] * 6, "draw_lps": 20.0 if int(j["node"]) in (6, 9) else None}
                   for j in BASE["junctions"]], v_max=6.0)),
    ("pipes of their own C", variant(pipes=[{**p, "c": (100.0, None, 120.0, 90.0)[k % 4]} for k, p in enumerate(BASE["pipes"])])),
    ("nodes and pipes named by text IDs, imported", NAMED),
    ("junctions numbered out of order", variant(
        sources=[{"node": 40, "level_m": 605.5}],
        junctions=[junction(17, 588.5, 600), junction(3, 588.0, 900), junction(25, 589.0, 600), junction(9, 582.5, 1300), junction(4, 585.5, 1100)],
        pipes=[pipe(40, 25, 1500, 300), pipe(25, 3, 450, 250), pipe(3, 4, 400, 200), pipe(25, 9, 700, 200), pipe(9, 4, 350, 150),
               pipe(4, 17, 600, 150), pipe(9, 17, 800, 150)])),
]


def _smaller_steps(step: float) -> list[float]:
    """The round steps (1, 2, 2.5 and 5 times a power of ten) below a step, down to a tenth of it."""
    out = []
    for e in range(-3, 9):
        for m in (1, 2, 2.5, 5):
            x = m * 10.0**e
            if step / 10 - 1e-9 <= x < step - 1e-9:
                out.append(x)
    return out


def hw_loss(q: float, length: float, d: float, c: float) -> float:
    """Head loss in the pipe's own direction at the flow q (m3/s, signed)."""
    return math.copysign(K_HW * length * abs(q) ** N_HW / (c ** N_HW * d ** (2.63 / 0.54)), q)


def hw_slope(q: float, length: float, d: float, c: float) -> float:
    """dh/dq, held off nought so a loop of pipes at rest still takes a correction."""
    aq = max(abs(q), 1e-7)
    return N_HW * K_HW * length * aq ** (N_HW - 1) / (c ** N_HW * d ** (2.63 / 0.54))


def hardy_cross(ids, sources, demand, pipes, bores):
    """Flows (m3/s, signed in each pipe's direction) and heads by Hardy Cross: bores holds each pipe's length, bore and C."""
    n = len(ids)
    src = set(sources)
    adj = [[] for _ in range(n)]
    for k, (a, b) in enumerate(pipes):
        adj[a].append((k, b))
        adj[b].append((k, a))
    parent = {s: None for s in src}  # node: (pipe, parent node)
    root = {s: s for s in src}
    order = []
    queue = deque(sorted(src))
    while queue:
        x = queue.popleft()
        order.append(x)
        for k, y in adj[x]:
            if y not in parent:
                parent[y] = (k, x)
                root[y] = root[x]
                queue.append(y)
    assert len(parent) == n, "every node reaches a reservoir"
    tree = {parent[x][0] for x in parent if parent[x] is not None}
    q = [0.0] * len(pipes)
    beyond = {x: (0.0 if x in src else demand[x]) for x in range(n)}  # the demand at and beyond each node
    for x in reversed(order):
        if parent[x] is None:
            continue
        k, y = parent[x]
        beyond[y] += beyond[x]
        q[k] = beyond[x] if pipes[k] == (y, x) else -beyond[x]  # the tree pipe carries all beyond x, from y to x

    def up(x):
        """The pipes and signs from x up to its root, each step from a child to its parent."""
        steps = []
        while parent[x] is not None:
            k, y = parent[x]
            steps.append((k, 1 if pipes[k] == (x, y) else -1, y))
            x = y
        return steps

    loops = []  # (pipes with signs, the head the loop must lose)
    for k, (a, b) in enumerate(pipes):
        if k in tree:
            continue
        ua, ub = up(a), up(b)
        path = [(k, 1)]  # a to b along the chord
        if root[a] == root[b]:
            on_a = {a} | {y for _, _, y in ua}
            lca = b if b in on_a else next(y for _, _, y in ub if y in on_a)
            for kk, s, y in ub:  # b up to the common node
                if (lca == b):
                    break
                path.append((kk, s))
                if y == lca:
                    break
            down = []
            for kk, s, y in ua:  # a up to the common node, walked the other way
                if a == lca:
                    break
                down.append((kk, -s))
                if y == lca:
                    break
            path += down[::-1]
            loops.append((path, 0.0))
        else:
            path += [(kk, s) for kk, s, _ in ub]  # b up to its reservoir
            path += [(kk, -s) for kk, s, _ in ua][::-1]  # a's reservoir down to a
            loops.append((path, sources[root[a]] - sources[root[b]]))
    for _ in range(20_000):
        biggest = 0.0
        for path, head in loops:
            f = sum(s * hw_loss(q[k], *bores[k]) for k, s in path) - head
            df = sum(hw_slope(q[k], *bores[k]) for k, _ in path)
            dq = -f / df
            for k, s in path:
                q[k] += s * dq
            biggest = max(biggest, abs(dq))
        if biggest < 1e-15:
            break
    else:
        raise AssertionError("Hardy Cross did not settle")
    heads = [0.0] * n
    for x in order:
        if parent[x] is None:
            heads[x] = sources[x]
        else:
            k, y = parent[x]
            loss = hw_loss(q[k], *bores[k])  # in the pipe's direction
            heads[x] = heads[y] - loss if pipes[k] == (y, x) else heads[y] + loss
    return q, heads, loops


def check_case(name: str, given: dict, near, equal) -> None:
    inp = NetworkInput(**given)
    res = design_distribution_network(inp)
    data = res["data"]
    sheet = res["sheet"]
    srcs, jns, pps = inp.sources, inp.junctions, inp.pipes
    ids = [s.node for s in srcs] + [j.node for j in jns]
    at = {nid: i for i, nid in enumerate(ids)}
    ns = len(srcs)

    # demand: by population, the factor by the population drawing so, or as entered
    pop = sum(j.population for j in jns if j.draw_lps is None)
    k = (peak_factor(pop) if inp.peak_factor is None else inp.peak_factor) if pop else None
    draws = [j.draw_lps if j.draw_lps is not None else k * j.population * inp.rate_lpcd / 86_400.0 for j in jns]  # L/s
    equal(f"{name}: population", data["population"], pop)
    equal(f"{name}: peak factor", data["peak_factor"] is None, k is None)
    if k is not None:
        near(f"{name}: peak factor", data["peak_factor"], k)
    near(f"{name}: peak flow, L/s", data["peak_flow"] * 1000, sum(draws))
    near(f"{name}: inflow, L/s", data["inflow"] * 1000, -sum(d for d in draws if d < 0))
    near(f"{name}: average flow, L/s", data["average_flow"] * 1000, pop * inp.rate_lpcd / 86_400.0)
    for j, want, got in zip(jns, draws, data["junctions"], strict=True):
        near(f"{name}: draw at {j.node}, L/s", got["draw"] * 1000, want)
    lab = [p.pipe_id or str(kk + 1) for kk, p in enumerate(pps)]

    # the solution by Hardy Cross
    c_net = C_TABLE[inp.material] if inp.c_value is None else inp.c_value
    near(f"{name}: C", data["c"], c_net)
    cs = [c_net if p.c is None else p.c for p in pps]
    for kk in range(len(pps)):
        near(f"{name}: C of pipe {lab[kk]}", data["pipes"][kk]["c"], cs[kk])
        equal(f"{name}: data names pipe {lab[kk]}", data["pipes"][kk]["pipe"], lab[kk])
    ends = [(at[p.from_node], at[p.to_node]) for p in pps]
    sizes = [(p.length_m, (p.internal_mm or p.nominal_mm) / 1000.0, cs[kk]) for kk, p in enumerate(pps)]
    demand = [0.0] * ns + [d / 1000.0 for d in draws]
    q, heads, loops = hardy_cross(ids, {i: s.level_m for i, s in enumerate(srcs)}, demand, ends, sizes)
    equal(f"{name}: loops", data["loops"], len(pps) - len(ids) + 1)
    equal(f"{name}: Hardy Cross's loops and pseudo-loops, a pipe off the tree each", len(loops), len(pps) - len(ids) + ns)
    for i, j in enumerate(jns):
        got = data["junctions"][i]
        near(f"{name}: head at {j.node}", got["head"], heads[ns + i])
        near(f"{name}: residual at {j.node}", got["residual"], heads[ns + i] - j.ground_m)
    for kk in range(len(pps)):
        near(f"{name}: flow in pipe {lab[kk]}, L/s", data["pipes"][kk]["flow"] * 1000, q[kk] * 1000)
        v = abs(q[kk]) / (math.pi * sizes[kk][1] ** 2 / 4)
        near(f"{name}: velocity in pipe {lab[kk]}", data["pipes"][kk]["velocity"], v)
        near(f"{name}: loss in pipe {lab[kk]}", data["pipes"][kk]["loss"], abs(hw_loss(q[kk], *sizes[kk])))
    # the engine's own flows: continuity at every junction and nothing left round every loop
    eq = [x["flow"] for x in data["pipes"]]
    for i, j in enumerate(jns):
        net = sum(-eq[kk] if a == ns + i else eq[kk] if b == ns + i else 0.0 for kk, (a, b) in enumerate(ends))
        near(f"{name}: continuity at {j.node}, L/s", net * 1000, draws[i])
    for li, (path, head) in enumerate(loops):
        near(f"{name}: loop {li + 1} closes, m", sum(s * hw_loss(eq[kk], *sizes[kk]) for kk, s in path), head, rel=1e-9)
    supply = [sum(q[kk] if a == i else -q[kk] if b == i else 0.0 for kk, (a, b) in enumerate(ends)) for i in range(ns)]
    near(f"{name}: the reservoirs supply the draw, L/s", sum(supply) * 1000, sum(draws))

    # residual heads and the limits
    residual = [heads[ns + i] - j.ground_m for i, j in enumerate(jns)]
    p_req = RESIDUAL[inp.storeys] if inp.residual_m is None else inp.residual_m
    lo = min(range(len(jns)), key=lambda i: (round(residual[i], 9), i))
    hi = max(range(len(jns)), key=lambda i: (round(residual[i], 9), -i))
    equal(f"{name}: critical junction", data["critical"], jns[lo].node)
    near(f"{name}: least residual", data["least_residual"], residual[lo])
    near(f"{name}: greatest residual", data["greatest_residual"], residual[hi])
    near(f"{name}: residual required", data["residual_required"], p_req)
    vel = [abs(q[kk]) / (math.pi * sizes[kk][1] ** 2 / 4) for kk in range(len(pps))]
    fastest = max(range(len(pps)), key=lambda kk: (round(vel[kk], 9), -kk))
    equal(f"{name}: fastest pipe", data["fastest"], lab[fastest])
    bores = [p.internal_mm or p.nominal_mm for p in pps]
    smallest = min(range(len(pps)), key=lambda kk: (bores[kk], kk))
    d_min = least_size(inp.town_population)
    equal(f"{name}: least size", data["least_size"], d_min)
    near(f"{name}: least bore", data["least_bore"], bores[smallest])

    checks = {ch["id"]: ch for s in sheet["sections"] for ch in s["items"] if ch["kind"] == "check"}
    want = {
        "design_period": (inp.design_year - inp.first_year, PERIOD, inp.design_year - inp.first_year >= PERIOD),
        "residual": (residual[lo], p_req, residual[lo] >= p_req - 1e-9),
        "velocity": (vel[fastest], inp.v_max, vel[fastest] <= inp.v_max * (1 + 1e-9)),
        "least_size": (bores[smallest], d_min, bores[smallest] >= d_min),
    }
    equal(f"{name}: checks", sorted(checks), sorted(want))
    for cid, (lhs, rhs, ok) in want.items():
        near(f"{name}: {cid} lhs", checks[cid]["lhs"], lhs, rel=1e-6)
        near(f"{name}: {cid} rhs", checks[cid]["rhs"], rhs)
        equal(f"{name}: {cid} verdict", checks[cid]["ok"], ok)
    equal(f"{name}: check of the residual names its junction", f"junction {jns[lo].node}" in checks["residual"]["title"], True)
    equal(f"{name}: check of the velocity names its pipe", checks["velocity"]["title"].endswith(f"pipe {lab[fastest]}"), True)
    equal(f"{name}: check of the least bore names its pipe", checks["least_size"]["title"].endswith(f"pipe {lab[smallest]}"), True)
    equal(f"{name}: status", res["status"], "ok" if all(ok for _, _, ok in want.values()) else "not_ok")
    equal(f"{name}: checks passed", (res["checks_passed"], res["checks_total"]), (sum(ok for _, _, ok in want.values()), 4))

    # the tables of the sheet
    tables = {it["title"].split(":")[0].split(",")[0]: it for s in sheet["sections"] for it in s["items"] if it["kind"] == "table"}
    jt = tables["Junctions at the peak"]["rows"]
    for i, j in enumerate(jns):
        row = jt[i]
        equal(f"{name}: junction row {i + 1} names its node", row[0], str(j.node))
        for col, want_v in ((1, j.ground_m), (2, j.population), (3, draws[i]), (4, heads[ns + i]), (5, residual[i])):
            near(f"{name}: junction {j.node}, column {col}", row[col], want_v, rel=1e-6)
    pt = tables["Pipes at the peak"]["rows"]
    for kk, p in enumerate(pps):
        row = pt[kk]
        a, b = (p.from_node, p.to_node) if q[kk] > -REST else (p.to_node, p.from_node)
        equal(f"{name}: pipe {lab[kk]} runs the water's way", row[:3], [lab[kk], str(a), str(b)])
        loss = abs(hw_loss(q[kk], *sizes[kk]))
        for col, want_v in ((3, p.nominal_mm), (4, bores[kk]), (5, cs[kk]), (6, p.length_m), (7, abs(q[kk]) * 1000), (8, vel[kk]),
                            (9, loss), (10, loss / p.length_m * 1000)):
            near(f"{name}: pipe {lab[kk]}, column {col}", row[col], want_v, rel=1e-6)
    steps = {st["title"]: st for s in sheet["sections"] for st in s["items"] if st["kind"] == "step"}
    for i, s in enumerate(srcs):
        title = next(t for t in steps if t.startswith(f"Reservoir at node {s.node} "))
        equal(f"{name}: reservoir {s.node} supplies or takes in", title.endswith("supplies" if supply[i] >= 0 else "takes in"), True)
        near(f"{name}: reservoir {s.node}, L/s", steps[title]["value"], abs(supply[i]) * 1000, rel=1e-6)

    static = max(s_.level_m for s_ in srcs) - min(j.ground_m for j in jns)
    near(f"{name}: greatest head with nothing drawn", steps["Greatest head with nothing drawn: the highest reservoir over the lowest junction"]["value"],
         static, rel=1e-6)
    worked = next(st for t, st in steps.items() if t.startswith(f"Loss in pipe {lab[fastest]}, the fastest"))
    near(f"{name}: the worked loss of the fastest pipe", worked["value"], abs(hw_loss(q[fastest], *sizes[fastest])), rel=1e-6)
    near(f"{name}: the error of continuity left, L/s", steps["Greatest error of continuity left at a junction"]["value"], 0.0)

    # the route the most water takes, walked back from the critical junction
    route, used = [ns + lo], []
    seen = {ns + lo}
    while route[-1] >= ns:
        x = route[-1]
        ways = []
        for kk, (a, b) in enumerate(ends):
            flow = q[kk] if abs(q[kk]) >= REST else 0.0
            if a == x and b not in seen:
                ways.append((-flow, kk, b))
            elif b == x and a not in seen:
                ways.append((flow, kk, a))
        inflow, kk, y = max((w for w in ways if w[0] >= 0), key=lambda w: (w[0], -w[1]))  # the most water in; at rest, the lower pipe
        route.append(y)
        used.append(kk)
        seen.add(y)
    route.reverse()
    used.reverse()
    equal(f"{name}: route", data["route"], [ids[i] for i in route])
    equal(f"{name}: route's pipes", data["route_pipes"], [lab[kk] for kk in used])
    dist = [0.0]
    for kk in used:
        dist.append(dist[-1] + pps[kk].length_m)
    near(f"{name}: head lost on the route", data["lost"], heads[route[0]] - heads[route[-1]])
    rt = tables["Along the route the most water takes"]["rows"]
    equal(f"{name}: route rows", len(rt), len(route))
    for m, x in enumerate(route):
        row = rt[m]
        equal(f"{name}: route row {m + 1} names its node", row[0], str(ids[x]))
        near(f"{name}: route row {m + 1} distance", row[1], dist[m])
        near(f"{name}: route row {m + 1} gradient", row[3], heads[x], rel=1e-6)
        if x < ns:
            equal(f"{name}: route row {m + 1} at a reservoir", (row[2], row[5]), (None, None))
            near(f"{name}: route row {m + 1} energy at the reservoir", row[4], heads[x], rel=1e-6)
        else:
            vh = vel[used[m - 1]] ** 2 / (2 * G)
            near(f"{name}: route row {m + 1} energy", row[4], heads[x] + vh, rel=1e-6)
            near(f"{name}: route row {m + 1} residual", row[5], heads[x] - jns[x - ns].ground_m, rel=1e-6)
    chart = res["charts"][0]
    series = {s_["name"]: s_["points"] for s_ in chart["series"]}
    equal(f"{name}: chart series", list(series), ["Ground", "Hydraulic gradient", "Least head needed"])
    ticks = chart["x"]["ticks"]  # from nought past the route's end, evenly, at most eight intervals of a round step
    step = ticks[1] - ticks[0]
    equal(f"{name}: distance ticks from nought, evenly", ticks[0] == 0 and all(abs(b - a - step) < 1e-6 for a, b in zip(ticks, ticks[1:], strict=False)), True)
    equal(f"{name}: distance ticks span the route", ticks[-2] < dist[-1] - 1e-9 <= ticks[-1] + 1e-9 and len(ticks) - 1 <= 8, True)
    mantissa = step / 10 ** math.floor(math.log10(step) + 1e-12)
    equal(f"{name}: distance ticks' step round", any(abs(mantissa - m) < 1e-9 for m in (1, 2, 2.5, 5)), True)
    equal(f"{name}: distance ticks' step the least round step", (dist[-1] / step <= 8 + 1e-9) and all(
        dist[-1] / smaller > 8 + 1e-9 for smaller in _smaller_steps(step)), True)
    equal(f"{name}: chart gradient's points", len(series["Hydraulic gradient"]), len(route))
    for (x_got, y_got), m, x in zip(series["Hydraulic gradient"], range(len(route)), route, strict=False):
        near(f"{name}: chart gradient at {ids[x]}, distance", x_got, dist[m])
        equal(f"{name}: chart gradient at {ids[x]}, to its 3 decimals", abs(y_got - heads[x]) <= 0.0005 + 1e-6, True)
    gr = [[round(dist[m], 3), jns[x - ns].ground_m] for m, x in enumerate(route) if x >= ns]
    equal(f"{name}: chart ground", [[a, round(b, 3)] for a, b in series["Ground"]], [[a, round(b, 3)] for a, b in gr])
    equal(f"{name}: chart least head", [[a, round(b, 3)] for a, b in series["Least head needed"]], [[a, round(b + p_req, 3)] for a, b in gr])

    # key results, each found by the start of its label, which names its junction or pipe
    keys = res["key_results"]
    for start, label, value in (("Peak flow", "Peak flow", sum(draws)),
                                ("Least residual head", f"Least residual head, junction {jns[lo].node}", residual[lo]),
                                ("Greatest residual head", f"Greatest residual head, junction {jns[hi].node}", residual[hi]),
                                ("Greatest velocity", f"Greatest velocity, pipe {lab[fastest]}", vel[fastest]),
                                ("Head lost", "Head lost to the critical junction", heads[route[0]] - heads[route[-1]])):
        kr = next((k_ for k_ in keys if k_["label"].startswith(start)), None)
        equal(f"{name}: key result {start}", kr is not None and kr["label"], label)
        near(f"{name}: key {start}, to 2 decimals", kr["value"] if kr else None, round(value, 2), rel=0)
        equal(f"{name}: key {start} within its rounding", kr is not None and abs(kr["value"] - value) <= 0.005 + 1e-9, True)

    # notes
    flags = [f["message"] for f in sheet["flags"]]
    short = [j.node for i, j in enumerate(jns) if residual[i] < p_req - 1e-9]
    fast = [lab[kk] for kk in range(len(pps)) if vel[kk] > inp.v_max * (1 + 1e-9)]
    small = [lab[kk] for kk in range(len(pps)) if bores[kk] < d_min]

    def subject(word: str, things: list[str]) -> str:
        if len(things) == 1:
            return f"{word.capitalize()} {things[0]} "
        return f"{word.capitalize()}s " + ", ".join(map(str, things[:-1])) + f" and {things[-1]} "

    below = [j.node for i, j in enumerate(jns) if residual[i] < 0]
    note = next((f for f in flags if "short" in f), "")
    equal(f"{name}: the note says where the gradient falls below the ground", "below the ground" in note, bool(below))
    if below:
        equal(f"{name}: the note names where", f"at {subject('junction', below).lower().strip()} the gradient" in note.lower(), True)
    for word, things, key in (("junction", short, "short"), ("pipe", fast, "faster"), ("pipe", small, "smaller")):
        note = next((f for f in flags if key in f), None)
        equal(f"{name}: a note of {key}", note is not None, bool(things))
        if note and things:
            equal(f"{name}: the note of {key} names them all", note.startswith(subject(word, things)), True)
    equal(f"{name}: a note of a branched network", any("branched" in f for f in flags), len(pps) - len(ids) + 1 == 0)
    equal(f"{name}: the illustrative note, unless imported", any("illustrative" in f for f in flags), inp.imported is None)
    equal(f"{name}: the note of an import repeats it", any(f.startswith(f"The network was imported: {inp.imported}.") for f in flags),
          inp.imported is not None)


def main() -> int:
    bad: list[str] = []
    n_values = 0

    def near(label: str, got: float, want: float, rel: float = 1e-7) -> None:
        nonlocal n_values
        n_values += 1
        if got is None or abs(got - want) > rel * max(abs(want), 1.0) + 1e-6:
            bad.append(f"{label}: {got} against {want}")

    def equal(label: str, got: object, want: object) -> None:
        nonlocal n_values
        n_values += 1
        if got != want:
            bad.append(f"{label}: {got!r} against {want!r}")

    for name, given in CASES:
        check_case(name, given, near, equal)

    for line in bad[:40]:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_values} values of {len(CASES)} distribution networks (draws, flows and heads by Hardy Cross, residual heads, "
          "velocities, sizes, the route to the critical junction) agree with the independent hand check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
