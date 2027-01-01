#!/usr/bin/env python3
"""Independent hand check of the extended period simulation (WAT-041), by other routes than the engine's:

  * each junction's demand at each time: its base demand, its population's share of the average day's flow P r / 86 400 or as
    entered, by its pattern's multiplier in the period the time falls in, the default pattern for a demand without its own, with any
    further demands at it, each by its own pattern;
  * the network at each time by Newton's method on the junctions' heads alone (the engine solves for the flows and heads together by
    EPANET's gradient method): each pipe's flow from the fall of head along it, Q = (h / r)^0.54 with r from the Hazen-Williams
    velocity form and the engine's straight line through nought below a millilitre a second, each running pump's flow from the lift
    asked of it by its curve turned round, the Jacobian dense and solved by Gaussian elimination, the tanks' and reservoirs' heads held;
    a closed link (a pump stopped, a pipe closed) lets through the seepage of EPANET's resistance for a closed link, as the engine's
    does, reported as none;
  * the pump curves from their points by their own algebra: through three points from nought flow the curve h = a - b Q^c, c from the
    ratio of the falls of head, b from the first; through one point the same curve from the point, 4/3 of its head at nought flow and
    nought head at twice its flow; through more, straight between the points and on beyond them; at a relative speed s, the head s^2
    times the curve's at Q / s;
  * the times from its own rules: each hour of the hydraulic step, each period of the patterns, the time a tank reaches a control's
    level at its inflow then (to the second), a control's time after the start or of the day, and the end; a control fired when its
    tank is within a second's flow of its level, or at its time, where it changes the pump;
  * each tank carried at its net inflow over each step, its level the volume over its area;
  * each pump's power rho g Q H / eta at each time, its energy over the steps, its hours running and starts;
  * the least and greatest residual heads at the junctions and when, each pipe's greatest flow and velocity and when, each tank's
    lowest and highest levels, the water drawn, taken in and let out, the least size for the town, the residual head for the storeys
    and the design period from their own tables;
  * the checks, the status, the key results and the notes.

Cases (each keeping its tanks within their levels: a link shut by a full or empty tank is the kernel's tests' against EPANET): the
worked example; the standby pump run by timers through the morning's peak; a smaller tank that cycles its pump more often; a steady
demand over two days at half-hour steps; starting at 6 in the morning with the standby pump run by the clock; demands entered at
junctions, with further demands by a second pattern; three storeys, short of head; a lower velocity limit; pipes of their own C; an
old network's C entered; a pump curve of one point; a pump curve of five points; the pump at 0.95 of its speed; a design year too
soon; a DN 100 pipe in a large town; a second tank at the far end; a pipe closed.

Run:  python tests/handcheck/check_simulation.py
"""

from __future__ import annotations

import copy
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from app.modules.water.domain.simulation import SimulationInput, design_network_simulation  # noqa: E402

PERIOD = 30  # Table 2.1, the distribution system
RESIDUAL = {1: 7.0, 2: 12.0, 3: 17.0}  # m, for 1, 2 or 3 storeys
C_TABLE = {"di_cml": 140.0, "ci": 100.0, "ms_lined": 120.0, "psc": 120.0, "pvc": 145.0, "hdpe": 140.0}
RHO_G = 1000.0 * 9.81 / 1000.0  # kN/m3: water's weight
# Hazen-Williams with the flow: Q = 0.849 C (D/4)^0.63 S^0.54 (pi D^2 / 4), so h = K L Q^(1/0.54) / (C^(1/0.54) D^(2.63/0.54))
K_HW = (4 ** 1.63 / (0.849 * math.pi)) ** (1 / 0.54)
N_HW = 1 / 0.54
Q_LINE, G_LEAST = 1e-6, 1e-6  # the engine's straight line through nought: below a millilitre a second, its slope at least 1e-6
QZERO = 1e-6 * 0.3048 ** 3  # m3/s: a tank whose net flow is within this is left as it is
CBIG = 1e8 * 0.3048 / 0.3048 ** 3  # m per m3/s: a closed link's resistance in EPANET's method, 10^8 ft per cfs: it lets through
# (H_a - H_b) / CBIG, a few hundredths of a millilitre a second, which the junctions' continuity counts and the results report as none


def peak_factor(population: int) -> float:
    if population > 200_000:
        return 2.0
    if population > 50_000:
        return 2.5
    return 3.0


def least_size(town: int) -> int:
    return 150 if town > 50_000 else 100


BASE = SimulationInput().model_dump()


def variant(**changes) -> dict:
    d = copy.deepcopy(BASE)
    d.update(changes)
    return d


def ctrl(link, action, when, value, node=None, setting=None) -> dict:
    return {"link": link, "action": action, "setting": setting, "when": when, "node": node, "value": value}


def pipe(a, b, length, dn, pid=None, status="open") -> dict:
    return {"pipe_id": pid, "from_node": str(a), "to_node": str(b), "length_m": float(length), "nominal_mm": dn, "internal_mm": None, "c": None,
            "status": status}


def curve(cid, pts) -> list[dict]:
    return [{"curve": cid, "flow_lps": q, "head_m": h} for q, h in pts]


STANDBY_TIMERS = [*BASE["controls"], ctrl("P2", "open", "time", 6.0), ctrl("P2", "closed", "time", 9.0)]
CLOCK = [*BASE["controls"], ctrl("P2", "open", "clock", 7.0), ctrl("P2", "closed", "clock", 8.0)]
EVENING = [0.6, 1.0, 1.4, 1.8, 1.2, 0.8]

CASES = [
    ("worked example", {}),
    ("the standby pump run by timers", variant(controls=STANDBY_TIMERS)),
    ("a smaller tank cycling its pump", variant(tanks=[{**BASE["tanks"][0], "diameter_m": 9.0}])),
    ("a steady demand over two days", variant(default_pattern=None, duration_h=48.0, step_min=30.0, pattern_step_min=30.0)),
    ("starting at 6 in the morning, the clock", variant(start_clock_h=6.0, controls=CLOCK)),
    ("demands entered, further demands", variant(
        junctions=[{**j, "base_lps": {"5": 3.0, "9": 2.5, "11": 0.0}.get(j["node"]), "pattern": "EVE" if j["node"] == "9" else None}
                   for j in BASE["junctions"]],
        demands=[{"node": "6", "base_lps": 1.5, "pattern": "EVE"}, {"node": "6", "base_lps": 0.8, "pattern": None},
                 {"node": "10", "base_lps": 1.2, "pattern": None}],
        patterns=BASE["patterns"] + [{"pattern": "EVE", "multiplier": x} for x in EVENING],
        pattern_step_min=60.0)),
    ("three storeys, short of head", variant(storeys=3)),
    ("a lower velocity limit", variant(v_max=0.6)),
    ("pipes of their own C", variant(pipes=[{**p, "c": (100.0, None, 120.0, 90.0)[k % 4]} for k, p in enumerate(BASE["pipes"])])),
    ("an old network's C entered", variant(c_value=110.0)),
    ("a pump curve of one point", variant(curves=curve("C1", [(36.0, 42.0)]))),
    ("a pump curve of five points", variant(curves=curve("C1", [(10.0, 50.0), (20.0, 47.0), (30.0, 42.0), (40.0, 35.0), (50.0, 25.0)]))),
    ("the pump at 0.95 of its speed", variant(pumps=[{**BASE["pumps"][0], "speed": 0.95}, BASE["pumps"][1]])),
    ("a design year too soon", variant(design_year=2050)),
    ("a DN 100 pipe in a large town", variant(pipes=[*BASE["pipes"][:13], pipe(10, 11, 600, 100), BASE["pipes"][14]])),
    ("a second tank at the far end", variant(
        tanks=[*BASE["tanks"], {"node": "12", "floor_m": 604.0, "least_m": 0.5, "most_m": 6.0, "start_m": 3.0, "diameter_m": 10.0}],
        pipes=[*BASE["pipes"], pipe(12, 11, 700, 150, "T2")])),
    ("a pipe closed", variant(pipes=[*BASE["pipes"][:6], {**BASE["pipes"][6], "status": "closed"}, *BASE["pipes"][7:]])),
]


# --- The links' laws ---------------------------------------------------------------------------------------------------------------

def pipe_law(length: float, d: float, c: float):
    """Each pipe's flow from the fall of head along it (m3/s for m), and the flow's rate of change with the fall."""
    r = K_HW * length / (c ** N_HW * d ** (2.63 / 0.54))
    q0 = max(Q_LINE, (G_LEAST / r) ** (1 / (N_HW - 1)))
    g0 = r * q0 ** (N_HW - 1)  # the straight line's slope, m per m3/s
    h0 = g0 * q0

    def flow(dh: float) -> tuple[float, float]:
        if abs(dh) < h0:
            return dh / g0, 1 / g0
        q = math.copysign((abs(dh) / r) ** (1 / N_HW), dh)
        return q, q / (N_HW * dh)

    return flow, r


def pump_curve(points: list[tuple[float, float]]):
    """The pump's head h(x) at its rated speed, x in m3/s, and its flow for a head, from the curve's points (L/s, m)."""
    pts = [(q / 1000.0, h) for q, h in points]
    if len(pts) == 1:
        q1, h1 = pts[0]
        pts = [(0.0, 1.33334 * h1), (q1, h1), (2 * q1, 0.0)]
    if len(pts) == 3 and pts[0][0] == 0.0:
        a = pts[0][1]
        c = math.log((a - pts[2][1]) / (a - pts[1][1])) / math.log(pts[2][0] / pts[1][0])
        b = (a - pts[1][1]) / pts[1][0] ** c

        def head(x: float) -> float:
            return a - b * x ** c

        def flow(h: float) -> float:
            return ((a - h) / b) ** (1 / c) if h < a else 0.0

        return head, flow, a
    # straight between the points, and on beyond the first and the last
    def seg(k: int, x: float) -> float:
        (x1, y1), (x2, y2) = pts[k], pts[k + 1]
        return y1 + (y2 - y1) * (x - x1) / (x2 - x1)

    def head(x: float) -> float:
        k = next((i for i in range(len(pts) - 2) if x <= pts[i + 1][0]), len(pts) - 2)
        return seg(k, x)

    def flow(h: float) -> float:
        k = next((i for i in range(len(pts) - 2) if h >= pts[i + 1][1]), len(pts) - 2)
        (x1, y1), (x2, y2) = pts[k], pts[k + 1]
        return max(x1 + (x2 - x1) * (h - y1) / (y2 - y1), 0.0)

    return head, flow, head(0.0)


def pump_flow(curve_fns, speed: float, lift: float) -> tuple[float, float]:
    """A running pump's flow at the lift asked of it, at its speed: s^2 h(Q / s) = lift, and the flow's rate of change with the
    lift, by a small difference."""
    _, flow, _ = curve_fns
    q = speed * flow(lift / speed ** 2)
    e = 1e-7
    dq = (speed * flow((lift + e) / speed ** 2) - speed * flow((lift - e) / speed ** 2)) / (2 * e)
    return q, dq


# --- The network at a time ---------------------------------------------------------------------------------------------------------

def gauss(a: list[list[float]], b: list[float]) -> list[float]:
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        m[col], m[piv] = m[piv], m[col]
        p = m[col][col]
        for r in range(col + 1, n):
            f = m[r][col] / p
            if f:
                for k in range(col, n + 1):
                    m[r][k] -= f * m[col][k]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (m[r][n] - sum(m[r][k] * x[k] for k in range(r + 1, n))) / m[r][r]
    return x


def settle(heads: list[float], fixed: dict[int, float], links: list[dict], demand: list[float]) -> tuple[list[float], list[float]]:
    """Newton's method on the junctions' heads: continuity at each junction, inflow less outflow less demand nought."""
    h = list(heads)
    for i, v in fixed.items():
        h[i] = v
    free = [i for i in range(len(h)) if i not in fixed]
    row = {i: k for k, i in enumerate(free)}
    for _ in range(300):
        f = [-demand[i] for i in free]
        jac = [[0.0] * len(free) for _ in free]
        flows = []
        for lk in links:
            a, b = lk["a"], lk["b"]
            if not lk["on"]:
                q, da, db = (h[a] - h[b]) / CBIG, 1 / CBIG, -1 / CBIG
            elif lk["kind"] == "pump":
                q, dq_lift = pump_flow(lk["curve"], lk["speed"], h[b] - h[a])
                da, db = -dq_lift, dq_lift  # dQ/dH_a, dQ/dH_b
            else:
                q, dq = lk["law"](h[a] - h[b])
                da, db = dq, -dq
            flows.append(q)  # a closed link's seepage among them
            for node, sign in ((a, -1.0), (b, 1.0)):
                if node in row:
                    f[row[node]] += sign * q
                    if a in row:
                        jac[row[node]][row[a]] += sign * da
                    if b in row:
                        jac[row[node]][row[b]] += sign * db
        step = gauss(jac, [-x for x in f])
        big = max((abs(x) for x in step), default=0.0)
        scale = min(1.0, 20.0 / big) if big > 0 else 1.0
        for i, dx in zip(free, step, strict=True):
            h[i] += scale * dx
        # settled: no head moves by more than 1e-10 m, and continuity holds within 1e-10 m3/s, above the round-off of a head of
        # some 600 m (1e-13 m) through a pipe at rest on its straight line (some 100 m3/s a metre)
        if big < 1e-10 and max((abs(x) for x in f), default=0.0) < 1e-10:
            return h, flows
    raise RuntimeError("the hand check's network did not settle")


# --- The simulation ---------------------------------------------------------------------------------------------------------------

def simulate(inp: SimulationInput) -> dict:
    nodes = [s.node for s in inp.sources] + [t.node for t in inp.tanks] + [j.node for j in inp.junctions]
    at = {n: i for i, n in enumerate(nodes)}
    n_s, n_t = len(inp.sources), len(inp.tanks)
    c_net = C_TABLE[inp.material] if inp.c_value is None else inp.c_value
    curves: dict[str, list[tuple[float, float]]] = {}
    for r in inp.curves:
        curves.setdefault(r.curve, []).append((r.flow_lps, r.head_m))
    pats: dict[str, list[float]] = {}
    for r in inp.patterns:
        pats.setdefault(r.pattern, []).append(r.multiplier)
    links: list[dict] = []
    for k, p in enumerate(inp.pipes, 1):
        d = (p.internal_mm or p.nominal_mm) / 1000.0
        law, _ = pipe_law(p.length_m, d, c_net if p.c is None else p.c)
        links.append({"id": p.pipe_id or str(k), "kind": "pipe", "a": at[p.from_node], "b": at[p.to_node], "law": law, "on": p.status != "closed",
                      "d": d})
    for pu in inp.pumps:
        links.append({"id": pu.pump_id, "kind": "pump", "a": at[pu.from_node], "b": at[pu.to_node], "curve": pump_curve(curves[pu.curve]),
                      "speed": pu.speed, "on": pu.status == "open", "eff": (pu.efficiency_pct or inp.efficiency_pct) / 100.0})
    link_at = {lk["id"]: k for k, lk in enumerate(links)}
    rated = {pu.pump_id: pu.speed for pu in inp.pumps}
    tank_nodes = [at[t.node] for t in inp.tanks]
    area = [math.pi * t.diameter_m ** 2 / 4 for t in inp.tanks]
    level = [t.start_m for t in inp.tanks]

    # each demand: node, base (m3/s), pattern
    draws = []
    for j in inp.junctions:
        base = j.base_lps if j.base_lps is not None else j.population * inp.rate_lpcd / 86_400.0
        draws.append((at[j.node], base / 1000.0, j.pattern or inp.default_pattern))
    draws += [(at[d.node], d.base_lps / 1000.0, d.pattern or inp.default_pattern) for d in inp.demands]

    dur, hstep, pstep = round(inp.duration_h * 3600), round(inp.step_min * 60), round(inp.pattern_step_min * 60)
    start = round(inp.start_clock_h * 3600) % 86_400
    t, next_report = 0, hstep
    heads = [0.0] * len(nodes)
    top = max([s.level_m for s in inp.sources] + [t_.floor_m + t_.start_m for t_ in inp.tanks])
    for i in range(n_s + n_t, len(nodes)):
        heads[i] = top
    tank_q = [0.0] * n_t
    out: dict = {"times": [], "heads": [], "flows": [], "on": [], "levels": [], "demand": [], "speed": []}
    energy = [0.0] * len(links)
    running = [0.0] * len(links)
    events: list[tuple[int, str, bool, int]] = []  # time, link, on, control

    def changes(c, k: int) -> tuple[bool, float]:
        """Whether a control would change its pump or pipe, and the speed it sets."""
        lk = links[k]
        on = c.action != "closed"
        speed = (c.setting if c.action == "set" else rated[c.link]) if lk["kind"] == "pump" else 1.0
        if lk["kind"] == "pump" and on:
            return (not lk["on"]) or lk["speed"] != speed, speed
        return lk["on"] != on, lk.get("speed", 1.0)

    while True:
        period = t // pstep
        demand = [0.0] * len(nodes)
        for node, base, pid in draws:
            demand[node] += base * (pats[pid][period % len(pats[pid])] if pid else 1.0)
        # the controls
        for ci, c in enumerate(inp.controls):
            k = link_at[c.link]
            if c.when in ("below", "above"):
                m = [t_.node for t_ in inp.tanks].index(c.node)
                tol = abs(tank_q[m]) / area[m]  # a second's rise or fall
                fire = level[m] <= c.value + tol if c.when == "below" else level[m] >= c.value - tol
            elif c.when == "time":
                fire = t == round(c.value * 3600)
            else:
                fire = (t + start) % 86_400 == round(c.value * 3600) % 86_400
            change, speed = changes(c, k)
            if fire and change:
                links[k]["on"] = c.action != "closed"
                links[k]["speed"] = speed
                events.append((t, c.link, links[k]["on"], ci))
        fixed = {at[s.node]: s.level_m for s in inp.sources}
        fixed.update({tank_nodes[m]: inp.tanks[m].floor_m + level[m] for m in range(n_t)})
        heads, seeping = settle(heads, fixed, links, demand)
        flows = [q if lk["on"] else 0.0 for q, lk in zip(seeping, links, strict=True)]  # a closed link's seepage reported as none
        out["times"].append(t)
        out["heads"].append(list(heads))
        out["flows"].append(list(flows))
        out["on"].append([lk["on"] for lk in links])
        out["speed"].append([lk.get("speed", 1.0) for lk in links])
        out["levels"].append(list(level))
        out["demand"].append(sum(demand))
        tank_q = [sum(q if lk["b"] == tn else -q if lk["a"] == tn else 0.0 for lk, q in zip(links, flows, strict=True)) for tn in tank_nodes]
        if t >= dur:
            break
        # the next step
        step = hstep
        for dt in ((period + 1) * pstep - t, next_report - t, dur - t):
            if 0 < dt < step:
                step = dt
        for m, tk in enumerate(inp.tanks):
            q = tank_q[m]
            if abs(q) <= QZERO:
                continue
            target = tk.most_m if q > 0 else tk.least_m
            if (q > 0 and level[m] < target) or (q < 0 and level[m] > target):
                x = area[m] * (target - level[m]) / q
                dt = int(x + 0.5) if abs(x) <= step + 1 else 0
                if 0 < dt < step:
                    step = dt
        for c in inp.controls:
            k = link_at[c.link]
            dt = 0
            if c.when in ("below", "above"):
                m = [t_.node for t_ in inp.tanks].index(c.node)
                q = tank_q[m]
                if abs(q) > QZERO and ((c.when == "above" and level[m] < c.value and q > 0) or (c.when == "below" and level[m] > c.value and q < 0)):
                    x = area[m] * (c.value - level[m]) / q
                    dt = int(x + 0.5)
            elif c.when == "time" and round(c.value * 3600) > t:
                dt = round(c.value * 3600) - t
            elif c.when == "clock":
                t1, t2 = (t + start) % 86_400, round(c.value * 3600) % 86_400
                dt = t2 - t1 if t2 >= t1 else 86_400 - t1 + t2
            if 0 < dt < step and changes(c, k)[0]:
                step = dt
        for k, lk in enumerate(links):
            if lk["kind"] == "pump" and lk["on"]:
                lift = heads[lk["b"]] - heads[lk["a"]]
                energy[k] += RHO_G * abs(flows[k]) * abs(lift) / lk["eff"] * step / 3600.0
                running[k] += step / 3600.0
        for m in range(n_t):
            if abs(tank_q[m]) > QZERO:
                level[m] = min(max(level[m] + tank_q[m] * step / area[m], inp.tanks[m].least_m), inp.tanks[m].most_m)
        t += step
        if t >= next_report:
            next_report += hstep
    out.update(links=links, energy=energy, running=running, events=events, nodes=nodes, n_s=n_s, n_t=n_t, c=c_net)
    return out


def clock(t: float) -> str:
    m = int(round(t / 60.0))
    return f"{m // 60}:{m % 60:02d}"


def first_max(values: list[float]) -> tuple[int, bool]:
    """The first index of the greatest value, and whether the greatest stands clear of the next by more than round-off."""
    k = max(range(len(values)), key=lambda i: (values[i], -i))
    rest = [v for i, v in enumerate(values) if i != k]
    clear = not rest or values[k] - max(rest) > 1e-7 * max(abs(values[k]), 1.0)
    return k, clear


def check_case(name: str, given: dict, near, equal) -> None:
    inp = SimulationInput.model_validate(given) if given else SimulationInput()
    res = design_network_simulation(inp)
    data, sheet = res["data"], res["sheet"]
    hand = simulate(inp)
    times = hand["times"]
    steps = [b - a for a, b in zip(times, times[1:], strict=False)] + [0]
    links, n_s, n_t = hand["links"], hand["n_s"], hand["n_t"]
    j0 = n_s + n_t
    n_p = len(inp.pipes)

    equal(f"{name}: the times", data["times"], times)
    if data["times"] != times:
        return
    for k, t in enumerate(times):
        near(f"{name}: demand at {t}", data["demand"][k], hand["demand"][k], rel=1e-9)
        pumped = sum(abs(q) for q, lk, on in zip(hand["flows"][k], links, hand["on"][k], strict=True) if lk["kind"] == "pump" and on)
        near(f"{name}: pumped at {t}", data["pumped"][k], pumped, rel=1e-6)
    volume = sum(q * s for q, s in zip(hand["demand"], steps, strict=True))
    near(f"{name}: water drawn", data["volume"], volume, rel=1e-9)

    # junctions
    ground = [j.ground_m for j in inp.junctions]
    p_req = RESIDUAL[inp.storeys] if inp.residual_m is None else inp.residual_m
    least_all = []
    for m, j in enumerate(inp.junctions):
        pres = [h[j0 + m] - ground[m] for h in hand["heads"]]
        k_lo, clear_lo = first_max([-p for p in pres])
        got = data["junctions"][m]
        near(f"{name}: junction {j.node}'s least residual head", got["least"], pres[k_lo], rel=1e-6)
        near(f"{name}: junction {j.node}'s greatest residual head", got["greatest"], max(pres), rel=1e-6)
        if clear_lo:
            equal(f"{name}: junction {j.node}'s least when", got["at"], times[k_lo])
        least_all.append((pres[k_lo], m, times[k_lo]))
    lo = min(least_all)
    near(f"{name}: the least residual head", data["least_residual"], lo[0], rel=1e-6)
    equal(f"{name}: the critical junction", data["critical"], inp.junctions[lo[1]].node)
    equal(f"{name}: the residual head needed", data["residual_required"], p_req)

    # pipes
    vel, lab = [], []
    for k, p in enumerate(inp.pipes):
        lab.append(p.pipe_id or str(k + 1))
        qs = [f[k] for f in hand["flows"]]
        kk, clear = first_max([abs(q) for q in qs])
        got = data["pipes"][k]
        near(f"{name}: pipe {lab[-1]}'s greatest flow", got["flow"], qs[kk], rel=1e-6)
        v = abs(qs[kk]) / (math.pi * links[k]["d"] ** 2 / 4)
        vel.append(v)
        near(f"{name}: pipe {lab[-1]}'s greatest velocity", got["velocity"], v, rel=1e-6)
        if clear:
            equal(f"{name}: pipe {lab[-1]}'s greatest when", got["at"], times[kk])
    kv = max(range(n_p), key=lambda i: (vel[i], -i))
    equal(f"{name}: the fastest pipe", data["fastest"], lab[kv])
    bores = [(p.internal_mm or p.nominal_mm) for p in inp.pipes]
    d_min = least_size(inp.town_population)
    equal(f"{name}: the least size", data["least_size"], d_min)

    # tanks
    for m, tk in enumerate(inp.tanks):
        levels = [lv[m] for lv in hand["levels"]]
        got = data["tanks"][m]
        for k, t in enumerate(times):
            near(f"{name}: tank {tk.node}'s level at {t}", got["levels"][k], levels[k], rel=1e-7)
        near(f"{name}: tank {tk.node}'s lowest", got["least"], min(levels), rel=1e-7)
        near(f"{name}: tank {tk.node}'s highest", got["greatest"], max(levels), rel=1e-7)
        near(f"{name}: tank {tk.node}'s end", got["end"], levels[-1], rel=1e-7)
        tn = hand["nodes"].index(tk.node)
        net = [sum(q if lk["b"] == tn else -q if lk["a"] == tn else 0.0 for lk, q in zip(links, f, strict=True)) for f in hand["flows"]]
        near(f"{name}: tank {tk.node}'s water in", got["into"], sum(q * s for q, s in zip(net, steps, strict=True) if q > 0), rel=1e-6)
        near(f"{name}: tank {tk.node}'s water out", got["out"], -sum(q * s for q, s in zip(net, steps, strict=True) if q < 0), rel=1e-6)
        equal(f"{name}: tank {tk.node} never empty", got["empty_hours"], 0.0)

    # pumps
    for m, pu in enumerate(inp.pumps):
        k = n_p + m
        on = [o[k] for o in hand["on"]]
        got = data["pumps"][m]
        near(f"{name}: pump {pu.pump_id}'s hours", got["hours"], hand["running"][k], rel=1e-12)
        near(f"{name}: pump {pu.pump_id}'s energy", got["energy"], hand["energy"][k], rel=1e-6)
        equal(f"{name}: pump {pu.pump_id}'s starts", got["starts"], sum(1 for a, b in zip(on, on[1:], strict=False) if b and not a))
        flows = [abs(f[k]) for f, o in zip(hand["flows"], on, strict=True) if o]
        lifts = [h[links[k]["b"]] - h[links[k]["a"]] for h, o in zip(hand["heads"], on, strict=True) if o]
        near(f"{name}: pump {pu.pump_id}'s greatest flow", got["greatest_flow"], max(flows, default=0.0), rel=1e-6)
        near(f"{name}: pump {pu.pump_id}'s least flow", got["least_flow"], min(flows, default=0.0), rel=1e-6)
        near(f"{name}: pump {pu.pump_id}'s greatest head", got["greatest_head"], max(lifts, default=0.0), rel=1e-6)

    # events: each control that changed a pump or pipe, in words
    rows = next((it["rows"] for s in sheet["sections"] for it in s["items"] if it.get("title", "").startswith("What changed")), [])
    tanks = {t_.node for t_ in inp.tanks}
    for t, link, on, ci in hand["events"]:
        c = inp.controls[ci]
        kind = "Pump" if link in {pu.pump_id for pu in inp.pumps} else "Pipe"
        if c.when in ("below", "above"):
            what = f"tank {c.node}" if c.node in tanks else f"the pressure head at junction {c.node}"
            why = f"{what} at or {c.when} {c.value:g} m"
        elif c.when == "time":
            why = f"{c.value:g} h from the start"
        else:
            hh = round(c.value * 60) % 1440
            why = f"{hh // 60:02d}:{hh % 60:02d} of the day"
        text = f"{kind} {link} {'open' if on else 'closed'}: control {ci + 1}, {why}"
        if c.action == "set":
            text = f"{kind} {link} set to {c.setting:g} of its speed: control {ci + 1}, {why}"
        equal(f"{name}: the event at {t}", any(r[0] == clock(t) and r[2] == text for r in rows), True)

    # checks
    checks = {it["id"]: it for s in sheet["sections"] for it in s["items"] if "op" in it}
    tol = 1e-9
    expect = {
        "design_period": inp.design_year - inp.first_year >= PERIOD,
        "residual": lo[0] >= p_req - tol * max(p_req, 1.0),
        "cut_off": True,
        "velocity": vel[kv] <= inp.v_max * (1 + tol),
        "least_size": min(bores) >= d_min - tol,
    }
    for m in range(n_t):
        expect[f"tank_{m + 1}"] = True
    for m, pu in enumerate(inp.pumps):
        k = n_p + m
        if hand["running"][k] > 0:
            head, flow, _ = links[k]["curve"]
            pts = curves_of(inp)[pu.curve]
            q_end = (2 * pts[0][0] if len(pts) == 1 else pts[-1][0]) / 1000.0
            if len(pts) in (1, 3) and (len(pts) == 1 or pts[0][0] == 0.0):  # a power curve: its end where its head falls to nought
                q_end = flow(0.0)
            share = max(abs(f[k]) / (sp[k] * q_end) for f, o, sp in zip(hand["flows"], hand["on"], hand["speed"], strict=True) if o[k])
            near(f"{name}: pump {pu.pump_id}'s share of its curve", checks[f"pump_curve_{m + 1}"]["lhs"], round(share, 6), rel=1e-5)
            expect[f"pump_curve_{m + 1}"] = share <= 1.0
            expect[f"pump_head_{m + 1}"] = True
    equal(f"{name}: the checks made", sorted(checks), sorted(expect))
    for cid, ok in expect.items():
        if cid in checks:
            equal(f"{name}: check {cid}", checks[cid]["ok"], ok)
    near(f"{name}: residual check's value", checks["residual"]["lhs"], round(lo[0], 6), rel=1e-6)
    near(f"{name}: velocity check's value", checks["velocity"]["lhs"], round(vel[kv], 6), rel=1e-6)
    equal(f"{name}: the status", res["status"], "ok" if all(expect.values()) else "not_ok")
    equal(f"{name}: checks passed", res["checks_passed"], sum(expect.values()))

    # key results
    keys = {kr["sym"]: kr for kr in res["key_results"]}
    near(f"{name}: key V_d", keys["V_d"]["value"], round(volume, 1), rel=1e-9)
    near(f"{name}: key p_min", keys["p_min"]["value"], round(lo[0], 2), rel=0)
    near(f"{name}: key V", keys["V"]["value"], round(vel[kv], 2), rel=0)
    if n_t:
        near(f"{name}: key h_min", keys["h_min"]["value"], round(min(min(lv) for lv in hand["levels"]), 2), rel=0)
    if inp.pumps:
        near(f"{name}: key E", keys["E"]["value"], round(sum(hand["energy"]), 1), rel=0)

    # notes
    flags = [f["message"] for f in sheet["flags"]]
    short = [j.node for m, j in enumerate(inp.junctions) if least_all[m][0] < p_req - 1e-9 * max(p_req, 1.0)]
    fast = [lab[k] for k in range(n_p) if vel[k] > inp.v_max * (1 + 1e-9)]
    small = [lab[k] for k in range(n_p) if bores[k] < d_min - 1e-9]
    for key, things in (("short of the", short), ("faster than", fast), ("smaller than the least size", small)):
        equal(f"{name}: a note {key}", any(key in f for f in flags), bool(things))
    equal(f"{name}: the illustrative note", any("illustrative" in f for f in flags), inp.imported is None)
    pop = sum(j.population for j in inp.junctions if j.base_lps is None)
    used = {j.pattern or inp.default_pattern for j in inp.junctions if j.base_lps is None and j.population > 0} - {None}
    peaks = [max(m.multiplier for m in inp.patterns if m.pattern == p) for p in used]
    equal(f"{name}: the note of the patterns' peak", any("governs the pipes' sizes" in f for f in flags),
          bool(peaks) and pop > 0 and max(peaks) < peak_factor(pop) - 1e-9)
    for m, tk in enumerate(inp.tanks):
        end = hand["levels"][-1][m]
        equal(f"{name}: tank {tk.node}'s note of its end", any(f.startswith(f"Tank {tk.node} ends") for f in flags), end < tk.start_m - 0.01)


def curves_of(inp: SimulationInput) -> dict[str, list[tuple[float, float]]]:
    out: dict[str, list[tuple[float, float]]] = {}
    for r in inp.curves:
        out.setdefault(r.curve, []).append((r.flow_lps, r.head_m))
    return out


def main() -> int:
    bad: list[str] = []
    n_values = 0

    def near(label: str, got: float, want: float, rel: float = 1e-7) -> None:
        nonlocal n_values
        n_values += 1
        if got is None or abs(got - want) > rel * max(abs(want), 1.0) + 1e-9:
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
    print(f"OK: {n_values} values of {len(CASES)} extended period simulations (demands, heads by Newton on the junctions, pump curves, "
          "the times, the tanks, the pumps' energy, residual heads, velocities) agree with the independent hand check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
