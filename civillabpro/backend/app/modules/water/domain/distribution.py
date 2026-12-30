"""Distribution network of a water supply scheme: the flows and heads of a looped (or branched) network of pipes fed by one or more
service reservoirs, at the peak of the design year, to the CPHEEO Manual on Water Supply and Treatment.

* the demand: each junction draws its population's share of the peak flow, the population at the demand per head (the water
  demand's figure, losses included) times the peak factor for the network's population; Table 2.1 designs the distribution system
  for 30 years (interpretation 276);
* the solution: the heads at the junctions and the flows in the pipes by the gradient method (Todini and Pilati), each pipe's loss
  by Hazen-Williams, the minor losses and the velocity heads neglected, the reservoirs at their lowest water levels (interpretation
  277);
* the residual head at every junction at the peak, at least that for the storeys served (7, 12 or 17 m) (interpretation 278); the
  pipes no smaller than the least size for the town (100 mm up to 50,000 persons, 150 mm above), and their velocity within the
  limit (interpretation 279);
* the hydraulic gradient and the energy line along the route the most water takes from a reservoir to the critical junction, the
  one of the least residual head (interpretation 280).

The manual's clause numbers for distribution are not confirmed: its values are cited to the manual as a whole (D53).

Worked example (the defaults): zone 1 of Sahyadri Nagar, 10,000 persons in 2058, 30 years after 2028, fed from the master balancing
reservoir at its lowest water level, 605.5 m (WAT-020), by a 1.5 km main of DN 300 into four loops of ductile iron pipes of DN 150
to 250 (illustrative ground levels and populations). At 161.9 lpcd, the water demand's figure for 2058, and a peak factor of 3.0 the
network draws 56.22 L/s at the peak. The gradient method settles in 4 iterations. The least residual head is 12.38 m, at junction
11, the far end on higher ground, 4.62 m of head lost on the way, against 12 m for two storeys; the greatest velocity is 0.80 m/s in
the main, and the least bore 150 mm, the least for a town of 1,87,926. tests/handcheck/check_distribution.py reproduces the results
independently, by Hardy Cross's corrections round the loops.

Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engineering import cpheeo, hydraulics
from app.engineering import network as nw
from app.engineering.trace import CalcSheet

ELEMENT_TYPE = "distribution_network"
ENGINE_VERSION = "1.0.0"
REF = cpheeo.CODE
CODE_BASIS = (REF,)

MATERIAL_LABELS = {k: f"{label} (C {c:g})" for k, (label, c, _, _) in cpheeo.PIPES.items()}
Material = Literal["di_cml", "ci", "ms_lined", "psc", "pvc", "hdpe"]

LEAST_SIZE_TOWN = 50_000  # persons: the least size of a distribution pipe is 100 mm up to this population, 150 mm above (interpretation 279)
START_VELOCITY = 0.3048  # m/s: each pipe's flow for the first iteration, a foot a second as EPANET takes
REST = 1e-6  # m3/s, a millilitre a second: a pipe carrying less is at rest, in the direction it is entered, and brings no water


def least_size(town_population: int) -> int:
    """The least size of a pipe in the distribution system of a town of this population, mm, as commonly published from the manual
    (interpretation 279)."""
    return 100 if town_population <= LEAST_SIZE_TOWN else 150


def _f(default: Any, title: str, group: str, unit: str = "", labels: dict[str, str] | None = None, year: bool = False,
       blank: str | None = None, **kw: Any) -> Any:
    """A field with the property grid's metadata."""
    extra: dict[str, Any] = {"group": group, "unit": unit}
    for key, value in (("labels", labels), ("blank", blank)):
        if value:
            extra[key] = value
    if year:
        extra["year"] = True
    return Field(default, title=title, json_schema_extra=extra, **kw)


class SourceRow(BaseModel):
    """A service reservoir feeding the network at a node."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    node: int = _f(1, "Node", "Network", ge=1, le=9999)
    level_m: float = _f(605.5, "Water level", "Network", "m", ge=-500, le=9000)


class JunctionRow(BaseModel):
    """A node where water is drawn or pipes meet."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    node: int = _f(2, "Node", "Network", ge=1, le=9999)
    ground_m: float = _f(585.0, "Ground", "Network", "m", ge=-500, le=9000)
    population: int = _f(1000, "Population", "Network", ge=0, le=1_000_000)


class PipeRow(BaseModel):
    """A pipe between two nodes."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    from_node: int = _f(1, "From", "Network", ge=1, le=9999)
    to_node: int = _f(2, "To", "Network", ge=1, le=9999)
    length_m: float = _f(400.0, "Length", "Network", "m", gt=0, le=50_000)
    nominal_mm: int = _f(150, "Nominal", "Network", "mm", ge=50, le=2000)
    internal_mm: float | None = _f(None, "Internal", "Network", "mm", blank="nominal", ge=40, le=2200,
                                   description="The bore the water flows in; blank: the nominal diameter")


_JUNCTIONS = ((2, 589.0, 600), (3, 588.0, 900), (4, 585.5, 1100), (5, 587.0, 1000), (6, 585.0, 1400), (7, 583.0, 1200), (8, 584.5, 900),
              (9, 582.5, 1300), (10, 580.0, 1000), (11, 588.5, 600))
_PIPES = ((1, 2, 1500, 300), (2, 3, 450, 250), (3, 4, 400, 200), (2, 5, 380, 250), (3, 6, 380, 150), (4, 7, 380, 150), (5, 6, 450, 150),
          (6, 7, 400, 150), (5, 8, 350, 200), (6, 9, 350, 150), (7, 10, 350, 150), (8, 9, 450, 150), (9, 10, 400, 150), (10, 11, 600, 150))


def _nodes(ids: list[int]) -> str:
    """Node 3; nodes 3 and 7; nodes 3, 7 and 9."""
    if len(ids) == 1:
        return f"node {ids[0]}"
    return "nodes " + ", ".join(str(i) for i in ids[:-1]) + f" and {ids[-1]}"


def _things(word: str, ids: list[int]) -> str:
    """Pipe 3; pipes 3 and 7; junctions 3, 7 and 9."""
    return _nodes(ids).replace("node", word, 1)


class NetworkInput(BaseModel):
    """Everything the distribution network reads. Levels and lengths in metres, diameters in millimetres."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("Sahyadri Nagar zone 1", "Network", "Scheme", min_length=1, max_length=40)
    first_year: int = _f(2028, "First year of the scheme", "Scheme", year=True, ge=1900, le=2200)
    design_year: int = _f(2058, "Design year", "Scheme", year=True, ge=1900, le=2200,
                          description="The year of the populations at the junctions: Table 2.1 gives the distribution system 30 years")
    town_population: int = _f(187_926, "Population of the town", "Scheme", ge=1, le=100_000_000,
                              description="In the design year, for the least size of a pipe: 100 mm in a town of up to 50,000, 150 mm above")
    rate_lpcd: float = _f(161.9, "Demand per head", "Demand", "lpcd", gt=0, le=1000,
                          description="The average day's demand on the resident population, the losses included: the water demand's figure "
                                      "for the design year")
    peak_factor: float | None = _f(None, "Peak factor", "Demand", blank="by population", ge=1, le=6,
                                   description="Of the average flow; blank: for the network's population, 3.0 up to 50,000, 2.5 to 2,00,000, 2.0 above")
    storeys: int = _f(2, "Storeys served", "Limits", ge=1, le=3, description="For the least residual head: 7, 12 or 17 m for 1, 2 or 3 storeys")
    residual_m: float | None = _f(None, "Residual head", "Limits", "m", blank="by storeys", ge=0, le=100,
                                  description="The least at every junction at the peak")
    v_max: float = _f(cpheeo.V_MAX, "Most velocity", "Limits", "m/s", ge=0.3, le=6,
                      description="In any pipe at the peak; 3.0 m/s as commonly taken for a lined pressure pipe")
    material: Material = _f("di_cml", "Pipe material", "Network", labels=MATERIAL_LABELS)
    c_value: float | None = _f(None, "Hazen-Williams C", "Network", blank="by material", ge=40, le=160,
                               description="For every pipe; a lower C for an old or unlined network")
    sources: list[SourceRow] = _f([SourceRow()], "Reservoirs", "Network", min_length=1, max_length=4,
                                  description="Each service reservoir feeding the network: the node it feeds and its lowest water level")
    junctions: list[JunctionRow] = _f([JunctionRow(node=n, ground_m=z, population=p) for n, z, p in _JUNCTIONS], "Junctions", "Network",
                                      min_length=1, max_length=100,
                                      description="Each node where water is drawn or pipes meet, numbered apart from the reservoirs: its ground "
                                                  "level and the population it serves in the design year")
    pipes: list[PipeRow] = _f([PipeRow(from_node=a, to_node=b, length_m=L, nominal_mm=d) for a, b, L, d in _PIPES], "Pipes", "Network",
                              min_length=1, max_length=150,
                              description="Each pipe between two nodes, by their numbers: its length, and its nominal and internal diameters "
                                          "(blank: the nominal)")

    @model_validator(mode="after")
    def _consistent(self) -> NetworkInput:
        if self.design_year <= self.first_year:
            raise ValueError("The design year must come after the first year of the scheme.")
        ids = [s.node for s in self.sources] + [j.node for j in self.junctions]
        twice = sorted({i for i in ids if ids.count(i) > 1})
        if twice:
            raise ValueError(f"{_nodes(twice).capitalize()} {'is' if len(twice) == 1 else 'are'} entered more than once: number each "
                             "reservoir and junction apart.")
        known = set(ids)
        for k, p in enumerate(self.pipes, 1):
            if p.from_node == p.to_node:
                raise ValueError(f"Pipe {k} runs from node {p.from_node} to itself.")
            for end in (p.from_node, p.to_node):
                if end not in known:
                    raise ValueError(f"Pipe {k} joins node {end}, which is neither a reservoir nor a junction.")
        index = {n: i for i, n in enumerate(ids)}
        lost = nw.unconnected(len(ids), [(index[p.from_node], index[p.to_node]) for p in self.pipes], set(range(len(self.sources))))
        if lost:
            names = [ids[i] for i in lost]
            raise ValueError(f"{_nodes(names).capitalize()} {'reaches' if len(names) == 1 else 'reach'} no reservoir: join "
                             f"{'it' if len(names) == 1 else 'them'} to the network by a pipe.")
        if not any(j.population for j in self.junctions):
            raise ValueError("Enter the populations the junctions serve: as entered, the network draws no water.")
        return self


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def _distance_ticks(length: float) -> list[float]:
    """Ticks for the distance along the route, from nought: the first round step (1, 2, 2.5 or 5 times a power of ten metres) that
    gives no more than eight intervals, to the first tick at or past the route's end."""
    k = math.floor(math.log10(length / 8.0))
    step = next(m * 10.0**e for e in (k, k + 1) for m in (1, 2, 2.5, 5) if length / (m * 10.0**e) <= 8 + 1e-9)
    return [round(i * step, 3) for i in range(math.ceil(length / step - 1e-9) + 1)]


def _bore(p: PipeRow) -> float:
    """The bore of a pipe, mm: its internal diameter, or its nominal diameter where none is entered."""
    return p.nominal_mm if p.internal_mm is None else p.internal_mm


def design_distribution_network(inp: NetworkInput) -> dict[str, Any]:
    sheet = CalcSheet()
    src, jn, pp = inp.sources, inp.junctions, inp.pipes
    ids = [s.node for s in src] + [j.node for j in jn]
    index = {n: i for i, n in enumerate(ids)}
    n_s = len(src)
    t0, t = inp.first_year, inp.design_year

    # Scheme
    sheet.section("Scheme")
    sheet.step("Input", "First year of the scheme, and the design year", "t_0, t", "", f"{t0}, {t}", "")
    component, period = cpheeo.DESIGN_PERIODS["distribution"]
    sheet.step(f"{REF}, Table 2.1", "Component designed for", "", "", component, "")
    sheet.check("design_period", f"{REF}, Table 2.1", "Design period not less than Table 2.1's", "t - t_0", t - t0, ">=", "Table 2.1", period,
                "years", 0, ratio=False)
    loops = len(pp) - len(ids) + 1
    sheet.step("Input", "Reservoirs, junctions and pipes", "", "", f"{n_s}, {len(jn)} and {len(pp)}", "")
    sheet.step("Interpretation 277", "Loops in the network" + (": none, a branched network" if loops == 0 else ""), "n_l = n_p - n_n + 1",
               f"{len(pp)} - {len(ids)} + 1", loops, "", 0)

    # Demand
    sheet.section("Demand")
    pop = sum(j.population for j in jn)
    sheet.step("Input", f"Population served in {t}, the junctions' together", "P = sum P_i", "", pop, "persons", 0)
    sheet.step("Input", "Demand per head, the losses included", "r", "", inp.rate_lpcd, "lpcd", 1)
    if inp.peak_factor is None:
        kp = cpheeo.peak_factor(pop)
        sheet.step(REF, f"Peak factor for {pop} persons", "k", "", kp, "", 2)
    else:
        kp = inp.peak_factor
        sheet.step("Input", "Peak factor", "k", "", kp, "", 2)
    q_avg = pop * inp.rate_lpcd / 86_400.0  # L/s
    q_peak = kp * q_avg
    sheet.step("Interpretation 276", "Average flow", "Q_a = P r / 86 400", f"{pop} x {inp.rate_lpcd:g} / 86 400", q_avg, "L/s", 2)
    sheet.step("Interpretation 276", "Peak flow, the network's draw", "Q_p = k Q_a", f"{kp:g} x {_n(q_avg)}", q_peak, "L/s", 2)
    draws = [q_peak * j.population / pop / 1000.0 for j in jn]  # m3/s

    # Solution
    sheet.section("Solution")
    label, c_table, _, _ = cpheeo.PIPES[inp.material]
    c = c_table if inp.c_value is None else inp.c_value
    sheet.step("Input", "Pipe material", "", "", label, "")
    sheet.step(REF if inp.c_value is None else "Input", "Hazen-Williams C for design", "C", "", c, "", 0)
    bores = [_bore(p) / 1000.0 for p in pp]  # m
    links = [nw.Link(index[p.from_node], index[p.to_node], nw.hazen_williams_law(p.length_m, d, c)) for p, d in zip(pp, bores, strict=True)]
    demands = [0.0] * n_s + draws
    heads_at = {index[s.node]: s.level_m for s in src}
    sol = nw.solve(len(ids), links, heads_at, demands, [START_VELOCITY * hydraulics.area(d) for d in bores])
    if not sol.converged:
        return _stopped(sheet, f"The solution did not settle in {sol.iterations} iterations: look for a pipe far longer or smaller than "
                               "the rest, or reservoirs at levels far apart joined by a short pipe.")
    q = sol.flows
    h = sol.heads
    sheet.step("Interpretation 277", "Heads and flows by the gradient method (Todini and Pilati), each reservoir at its lowest water level",
               "", "", f"{sol.iterations} iterations", "")
    sheet.step("Interpretation 277", "Greatest error of continuity left at a junction", "max |sum Q - q_i|", "", sol.imbalance * 1000.0, "L/s", 6)
    sheet.step("Interpretation 277", "Greatest error of energy left in a pipe", "max |h_f - (H_a - H_b)|", "", sol.residual, "m", 6)
    for i, s in enumerate(src):
        out = sum(-q[k] if lk.b == i else q[k] if lk.a == i else 0.0 for k, lk in enumerate(links))
        sheet.step("Interpretation 277", f"Reservoir at node {s.node} {'supplies' if out >= 0 else 'takes in'}", "Q_s", "", abs(out) * 1000.0,
                   "L/s", 2)

    # Pipes: the water's direction, velocity and loss
    v = [abs(qk) / hydraulics.area(d) for qk, d in zip(q, bores, strict=True)]
    loss = [abs(h[lk.a] - h[lk.b]) for lk in links]
    kv = max(range(len(pp)), key=lambda k_: (v[k_], -k_))  # the fastest, the first of equals
    p_fast = pp[kv]
    sheet.step("Interpretation 277", f"Loss in pipe {kv + 1}, the fastest, by Hazen-Williams", "h_f = L [V / (0.849 C (D/4)^0.63)]^1.852",
               f"{p_fast.length_m:g} x [{v[kv]:.3f} / (0.849 x {c:g} x {bores[kv] / 4:.4f}^0.63)]^1.852",
               p_fast.length_m * hydraulics.hazen_williams_slope(v[kv], bores[kv], c), "m", 3)

    # Junctions
    sheet.section("Junctions")
    residual = [h[n_s + i] - j.ground_m for i, j in enumerate(jn)]
    # the numbers that name nodes and pipes go in the tables as words, so node 1000 does not read "1,000"
    sheet.table("Interpretation 278", "Junctions at the peak: each draws its population's share, q_i = Q_p P_i / P; its residual head "
                                      "p_i = H_i - z_i",
                [("Node", "", 0), ("Ground", "m", 2), ("Population", "", 0), ("Draw", "L/s", 2), ("Head", "m", 2), ("Residual head", "m", 2)],
                [[str(j.node), j.ground_m, j.population, draws[i] * 1000.0, h[n_s + i], residual[i]] for i, j in enumerate(jn)])
    if inp.residual_m is None:
        p_req = cpheeo.residual_head(inp.storeys)
        sheet.step(REF, f"Least residual head, {inp.storeys} storey{'s' if inp.storeys > 1 else ''}", "p_r", "", p_req, "m", 1)
    else:
        p_req = inp.residual_m
        sheet.step("Input", "Least residual head", "p_r", "", p_req, "m", 1)
    lo = min(range(len(jn)), key=lambda i: (residual[i], i))
    hi = max(range(len(jn)), key=lambda i: (residual[i], -i))
    crit = jn[lo].node
    sheet.check("residual", "Interpretation 278", f"Least residual head at the peak, at junction {crit}", "p_min", residual[lo], ">=", "p_r",
                p_req, "m", 2, ratio=False)
    sheet.step("Interpretation 278", f"Greatest residual head at the peak, at junction {jn[hi].node}", "p_max", "", residual[hi], "m", 2)
    top = max(s.level_m for s in src)
    low = min(jn, key=lambda j: j.ground_m)
    sheet.step("Interpretation 278", "Greatest head with nothing drawn: the highest reservoir over the lowest junction", "H_s - z_min",
               f"{_n(top)} - {_n(low.ground_m)}", top - low.ground_m, "m", 2)

    # Pipes
    sheet.section("Pipes")
    rows = []
    for k, p in enumerate(pp):
        a, b = (p.from_node, p.to_node) if q[k] >= -REST else (p.to_node, p.from_node)
        rows.append([str(k + 1), str(a), str(b), p.nominal_mm, _bore(p), p.length_m, abs(q[k]) * 1000.0, v[k], loss[k], loss[k] / p.length_m * 1000.0])
    sheet.table("Interpretation 277", "Pipes at the peak, the water flowing from the first node to the second",
                [("Pipe", "", 0), ("From", "", 0), ("To", "", 0), ("Nominal", "mm", 0), ("Internal", "mm", 1), ("Length", "m", 0), ("Flow", "L/s", 2),
                 ("Velocity", "m/s", 2), ("Loss", "m", 3), ("Loss a km", "m/km", 2)], rows)
    sheet.step("Input", "Most velocity at the peak", "V_max", "", inp.v_max, "m/s", 2)
    sheet.check("velocity", "Interpretation 279", f"Greatest velocity at the peak, in pipe {kv + 1}", "V", v[kv], "<=", "V_max", inp.v_max, "m/s", 2)
    d_least = least_size(inp.town_population)
    kd = min(range(len(pp)), key=lambda k_: (_bore(pp[k_]), k_))
    sheet.step(REF, f"Least size of a pipe in a town of {inp.town_population} persons", "d_min", "", d_least, "mm", 0)
    sheet.check("least_size", "Interpretation 279", f"Least bore, pipe {kd + 1}", "d", _bore(pp[kd]), ">=", "d_min", d_least, "mm", 1, ratio=False)

    # The gradient along the route the most water takes to the critical junction
    sheet.section("Gradient to the critical junction")
    route, used = nw.supply_route([(lk.a, lk.b) for lk in links], q, set(range(n_s)), n_s + lo, REST)
    dist = [0.0]
    for k in used:
        dist.append(dist[-1] + pp[k].length_m)
    vh = [v[k] ** 2 / (2 * hydraulics.G) for k in used]  # the velocity head of each pipe on the route
    ground = {n_s + i: j.ground_m for i, j in enumerate(jn)}
    along = []
    for m, i in enumerate(route):
        if i < n_s:
            along.append([str(ids[i]), dist[m], None, h[i], h[i], None])  # a reservoir: its water at rest
        else:
            along.append([str(ids[i]), dist[m], ground[i], h[i], h[i] + vh[m - 1], h[i] - ground[i]])
    sheet.table("Interpretation 280", "Along the route the most water takes, the reservoir to the critical junction: the energy line the "
                                      "gradient plus the velocity head of the pipe arriving",
                [("Node", "", 0), ("Distance", "m", 0), ("Ground", "m", 2), ("Hydraulic gradient", "m", 2), ("Energy line", "m", 2),
                 ("Residual head", "m", 2)], along)
    lost = h[route[0]] - h[route[-1]]
    sheet.step("Interpretation 280", f"Head lost from the reservoir at node {ids[route[0]]} to junction {crit}", "H_s - H_c",
               f"{_n(h[route[0]])} - {_n(h[route[-1]])}", lost, "m", 2)

    points = [(dist[m], i) for m, i in enumerate(route)]
    charts = [{
        "id": "gradient", "title": f"Gradient to the critical junction, {inp.mark}",
        "x": {"label": "Distance from the reservoir", "unit": "m", "from_zero": True, "ticks": _distance_ticks(dist[-1])},
        "y": {"label": "Level", "unit": "m", "from_zero": False},
        "series": [
            {"name": "Ground", "kind": "line", "ink": "muted", "points": [[round(x, 3), round(ground[i], 3)] for x, i in points if i >= n_s]},
            {"name": "Hydraulic gradient", "kind": "line", "ink": "strong", "points": [[round(x, 3), round(h[i], 3)] for x, i in points]},
            {"name": "Least head needed", "kind": "line", "slot": 1, "dashed": True,
             "points": [[round(x, 3), round(ground[i] + p_req, 3)] for x, i in points if i >= n_s]},
        ],
        "note": (f"Along the route the most water takes from the reservoir at node {ids[route[0]]} to junction {crit}, through "
                 f"{_nodes([ids[i] for i in route[1:-1]])}." if len(route) > 2 else
                 f"From the reservoir at node {ids[route[0]]} to junction {crit}.")
                + f" The energy line runs the velocity head above the gradient, at most {max(vh):.3f} m here, too close to draw apart: the "
                  "table gives it (interpretation 280).",
    }]

    # Notes
    sheet.flag("info", "The ground levels and the populations of the worked example are illustrative: take them from the survey and the "
                       "zone's plan, and the reservoirs' levels from their designs, before adopting the network (interpretation 276).")
    short = [j.node for i, j in enumerate(jn) if residual[i] < p_req - 1e-9 * max(p_req, 1.0)]
    if short:
        below = [j.node for i, j in enumerate(jn) if residual[i] < 0]
        dry = (f" At {_things('junction', below)} the gradient falls below the ground: as entered the network cannot deliver the peak there "
               "at all, and the heads there are not physical." if below else "")
        sheet.flag("warning", f"{_things('junction', short).capitalize()} {'falls' if len(short) == 1 else 'fall'} short of the {p_req:g} m "
                              "residual head at the peak: enlarge the pipes on the way, or feed the far end from another reservoir." + dry)
    fast = [k + 1 for k in range(len(pp)) if v[k] > inp.v_max * (1 + 1e-9)]
    if fast:
        sheet.flag("warning", f"{_things('pipe', fast).capitalize()} {'runs' if len(fast) == 1 else 'run'} faster than {inp.v_max:g} m/s at the "
                              "peak: enlarge {0}, or add a pipe beside {0}.".format("it" if len(fast) == 1 else "them"))
    small = [k + 1 for k, p in enumerate(pp) if _bore(p) < d_least - 1e-9]
    if small:
        sheet.flag("warning", f"{_things('pipe', small).capitalize()} {'is' if len(small) == 1 else 'are'} smaller than the least size of "
                              f"{d_least} mm for the town.")
    if loops == 0:
        sheet.flag("info", "The network is branched: each junction is fed from one side only, so a break or a closed valve cuts off "
                           "everything beyond it. Loops feed a junction from more than one side.")

    checks = sheet.checks()
    ok = sheet.all_ok()
    key_results = [
        {"label": "Peak flow", "sym": "Q_p", "value": round(q_peak, 2), "unit": "L/s", "dp": 1},
        {"label": f"Least residual head, junction {crit}", "sym": "p_min", "value": round(residual[lo], 2), "unit": "m", "dp": 2},
        {"label": f"Greatest residual head, junction {jn[hi].node}", "sym": "p_max", "value": round(residual[hi], 2), "unit": "m", "dp": 1},
        {"label": f"Greatest velocity, pipe {kv + 1}", "sym": "V", "value": round(v[kv], 2), "unit": "m/s", "dp": 2},
        {"label": "Head lost to the critical junction", "sym": "H_s - H_c", "value": round(lost, 2), "unit": "m", "dp": 2},
    ]
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c_ in checks if c_.ok), "checks_total": len(checks), "max_utilisation": None,
        "key_results": key_results,
        "data": {
            "population": pop, "peak_factor": kp, "average_flow": round(q_avg / 1000.0, 12), "peak_flow": round(q_peak / 1000.0, 12),
            "loops": loops, "c": c, "iterations": sol.iterations, "imbalance": sol.imbalance, "residual": sol.residual,
            "sources": [{"node": s.node, "level": s.level_m} for s in src],
            "junctions": [{"node": j.node, "draw": round(draws[i], 12), "head": round(h[n_s + i], 9), "residual": round(residual[i], 9)}
                          for i, j in enumerate(jn)],
            "pipes": [{"pipe": k + 1, "flow": round(q[k], 12), "velocity": round(v[k], 9), "loss": round(loss[k], 9)} for k in range(len(pp))],
            "residual_required": p_req, "critical": crit, "least_residual": round(residual[lo], 9), "greatest_residual": round(residual[hi], 9),
            "fastest": kv + 1, "greatest_velocity": round(v[kv], 9), "least_size": d_least, "least_bore": _bore(pp[kd]),
            "route": [ids[i] for i in route], "route_pipes": [k + 1 for k in used], "lost": round(lost, 9),
        },
        "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": charts,
    }


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped", "stop_message": message,
        "checks_passed": 0, "checks_total": 0, "max_utilisation": None, "key_results": [],
        "data": {}, "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }
