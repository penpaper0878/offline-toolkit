"""Extended period simulation of a water network: the flows and heads through a day as the demand follows its patterns, tanks fill
and empty, and pumps and valves change with their controls. The method is EPANET's (L. A. Rossman, EPANET 2 Users Manual, US EPA,
2000; the OWA EPANET 2.2 toolkit as commonly published), taken here in SI units.

Each instant is a steady state solved by the gradient method (Todini and Pilati), as ``network.solve`` solves the distribution
network, with the reservoirs and tanks as nodes of known head: a reservoir at its level, a tank at the level of its water then.
Between instants the tanks' levels change with the flow into them, the demand with its patterns, and the links with the controls:

* the links: a pipe by its own law (Hazen-Williams, ``network.hazen_williams_law``), open, closed or with a check valve; a pump by
  its curve at a relative speed; a valve reducing the pressure below it (PRV), sustaining the pressure above it (PSV), holding a
  flow (FCV) or throttling (TCV), or fixed open or closed; a closed link as a resistance of 10^8 ft per cfs, as EPANET takes it;
* a pump's curve: a single point, a power curve h = a - b q^c through it with the shut-off head 4/3 of the point's and the head
  nought at twice its flow; three points from nought flow, a power curve through them; otherwise straight between the points, their
  heads falling; at a relative speed s the head is s^2 h(q / s);
* the states EPANET gives the links, checked as the solution settles: a check valve shuts on reverse flow; a pump that cannot lift
  the head asked of it shuts (XHEAD) until it can; a PRV or PSV is active (holding its setting), fully open or closed by the heads
  either side; an FCV that cannot pass its flow opens fully (XFCV); a link into a full tank or out of an empty one shuts for the
  while. An active PRV holds the head at its outlet, an active PSV that at its inlet: the node is taken out of the equations at that
  head, and the valve passes the flow its node lacks (or has over), as EPANET takes it, a step behind the heads until they settle;
* a junction cut off from every reservoir and tank by closed links draws nothing: EPANET forces its demand through the closed links'
  slight conductance, its head millions of metres below the rest; here its demand is dropped for the instant, the links that cut it
  off are kept shut as EPANET keeps them, and it is reported cut off, its head meaningless and left out of the tests of settling;
* the time steps: the hydraulic step, shortened to the next period of the patterns, the next report, the moment a tank fills or
  empties and the moment a control fires, each to the nearest second; a tank's volume is carried at its flow over the step;
* the controls: a link opened, closed or set when a tank's level (or a junction's pressure) rises above or falls below a value, at
  a time after the start, or at a time of day.

Units: m, m3/s, seconds, and the heads of the nodes. The tolerances of the states are EPANET's, converted: 0.0005 ft of head and
0.0001 cfs of flow. Each instant is settled more tightly than EPANET settles it: the loss of every open link at its flow is the fall
of head along it within 10^-9 m, and the flow of an active PRV or PSV changes by no more than 10^-9 m3/s from one trial to the
next, or the instant is reported as not settling. (The other flows follow from the heads: a pipe at rest, whose loss is taken
straight through nought with a slight slope, moves by the round-off of the heads divided by that slope, so its flow is not tested.)

Pure Python: no framework imports are allowed in ``app.engineering``.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from app.engineering import hydraulics
from app.engineering.envelope import Envelope, first_columns, rcm_order
from app.engineering.network import LossLaw, unconnected

FT, CFS = 0.3048, 0.3048 ** 3  # m, m3/s
HTOL = 0.0005 * FT  # m: heads closer than this are equal in the states
QTOL = 0.0001 * CFS  # m3/s: a flow within this of nought is none in the states
QZERO = 1e-6 * CFS  # m3/s: a tank's net flow taken as none
RQTOL = 1e-7 * FT / CFS  # m per m3/s: the least gradient of a loss
CBIG = 1e8 * FT / CFS  # m per m3/s: a closed link's resistance
CSMALL = 1e-6 * FT / CFS  # m per m3/s: the resistance of an open valve without a minor loss
VALVE_K = 0.02517 / FT  # a valve's loss h = K V^2 / 2g = (8 K / (g pi^2 d^4)) q^2, 8 / (g pi^2) as EPANET takes it: 0.02517 in
# feet (g = 32.2 ft/s2), 0.0826 in metres
TOL_H, TOL_Q = 1e-9, 1e-9  # m, m3/s: an instant is settled within these
SETTLING = 1e-5  # m: the energy is tested once no head moves by more than this in a trial
CHECK_FREQ, MAX_CHECK, MAX_ITER = 2, 10, 200  # EPANET's: the states of pumps, check valves and tanks' links are checked every
# second trial up to the tenth, and at every settled solution; a valve's at every trial
DAY = 86_400

# The links' states, in EPANET's order: a state at or below CLOSED is closed
XHEAD, TEMPCLOSED, CLOSED, OPEN, ACTIVE, XFCV, XPRESSURE = 0, 1, 2, 3, 4, 6, 7
STATE = {XHEAD: "cannot deliver the head", TEMPCLOSED: "closed for the while", CLOSED: "closed", OPEN: "open", ACTIVE: "active",
         XFCV: "open, short of its flow", XPRESSURE: "open, short of its pressure"}


def _round(x: float) -> int:
    """EPANET's rounding to a whole second: half away from nought."""
    return int(x + 0.5) if x >= 0 else int(x - 0.5)


# --- Pumps -----------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class PumpCurve:
    """A pump's head against its flow at its rated speed, by EPANET's rules: a power curve h = a - b q^c through one point or
    three points from nought flow, or straight between more points, their heads falling."""

    power: bool
    a: float  # m: a power curve's shut-off head
    b: float  # a power curve's factor, m per (m3/s)^c
    c: float  # a power curve's exponent
    flows: tuple[float, ...]  # m3/s: the points' flows (the points given)
    heads: tuple[float, ...]  # m
    q0: float  # m3/s: the flow a pump is started at: the point's (power), the middle of the curve's flows (points)
    q_max: float  # m3/s: where the head falls to nought (power), or the last point's flow
    h_max: float  # m: the shut-off head: a (power), or the first point's head

    def head(self, q: float, speed: float = 1.0) -> float:
        """The head it gives at the flow q (m3/s) at a relative speed: s^2 h(q / s); between points on a straight line, beyond the
        last point the last line carried on, as EPANET carries it."""
        if speed <= 0:
            return 0.0
        x = abs(q) / speed
        if self.power:
            return speed * speed * (self.a - self.b * x ** self.c)
        h0, r = self.segment(x)
        return speed * speed * (h0 + r * x)

    def segment(self, x: float) -> tuple[float, float]:
        """The intercept and slope of the straight line of a curve of points that holds the flow x: EPANET's choice, the first
        point at or past x ends the line, the first line below the first point, the last beyond the last."""
        xs, ys = self.flows, self.heads
        k2 = 0
        while k2 < len(xs) and xs[k2] < x:
            k2 += 1
        k2 = 1 if k2 == 0 else len(xs) - 1 if k2 == len(xs) else k2
        k1 = k2 - 1
        r = (ys[k2] - ys[k1]) / (xs[k2] - xs[k1])
        return ys[k1] - r * xs[k1], r

    def law(self, speed: float) -> LossLaw:
        """The pump's loss from its inlet to its outlet at a flow, the head it gives with its sign changed, and its gradient: EPANET's,
        the gradient of a power curve no less than RQTOL near nought flow."""
        if self.power:
            h0 = -speed * speed * self.a
            r = self.b * speed ** (2.0 - self.c)
            n = 1.0 if abs(self.c - 1.0) < 1e-6 else self.c

            def power_law(q: float) -> tuple[float, float]:
                if n == 1.0:
                    return h0 + r * q, r
                g = n * r * abs(q) ** (n - 1.0)
                if g < RQTOL:
                    return h0 + RQTOL * q, RQTOL
                return h0 + g * q / n, g

            return power_law

        def points_law(q: float) -> tuple[float, float]:
            h0, r = self.segment(abs(q) / speed)
            g = -r * speed
            return -h0 * speed * speed + g * q, g

        return points_law


class CurveRefused(ValueError):
    """The points do not make a pump's curve."""


def pump_curve(points: Sequence[tuple[float, float]]) -> PumpCurve:
    """A pump's curve from its points (m3/s, m), by EPANET's rules. Raises CurveRefused, saying why, for points that make none."""
    pts = [(float(q), float(h)) for q, h in points]
    if not pts:
        raise CurveRefused("it has no points")
    if len(pts) == 1 or (len(pts) == 3 and pts[0][0] == 0.0):
        if len(pts) == 1:
            (q1, h1), h0, q2, h2 = pts[0], 1.33334 * pts[0][1], 2.0 * pts[0][0], 0.0
        else:
            h0, (q1, h1), (q2, h2) = pts[0][1], pts[1], pts[2]
        tiny = 1e-9
        if h0 < tiny or h0 - h1 < tiny or h1 - h2 < tiny or q1 < tiny or q2 - q1 < tiny:
            raise CurveRefused("its heads must fall as its flows rise, from a head above nought at nought flow")
        c = math.log((h0 - h2) / (h0 - h1)) / math.log(q2 / q1)
        if not 0.0 < c <= 20.0:
            raise CurveRefused("no power curve passes through its points")
        b = (h0 - h1) / q1 ** c
        return PumpCurve(True, h0, b, c, tuple(q for q, _ in pts), tuple(h for _, h in pts), q1, (h0 / b) ** (1.0 / c), h0)
    flows, heads = tuple(q for q, _ in pts), tuple(h for _, h in pts)
    if any(flows[k] <= flows[k - 1] for k in range(1, len(flows))):
        raise CurveRefused("its flows must rise from point to point")
    if any(heads[k] >= heads[k - 1] for k in range(1, len(heads))):
        raise CurveRefused("its heads must fall from point to point")
    return PumpCurve(False, 0.0, 0.0, 1.0, flows, heads, (flows[0] + flows[-1]) / 2.0, flows[-1], heads[0])


# --- The network -----------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Tank:
    """A tank whose water rises and falls: a cylinder."""

    node: int
    floor: float  # m: the level of its floor (EPANET's elevation)
    least: float  # m above the floor: the lowest its water is drawn to
    most: float  # m above the floor: full
    start: float  # m above the floor at the start
    area: float  # m2


@dataclass(frozen=True)
class Link:
    """A pipe, pump or valve from node a to node b."""

    a: int
    b: int
    kind: str  # "pipe", "cv" (a pipe with a check valve, the water from a to b only), "pump", "prv", "psv", "fcv", "tcv"
    law: LossLaw | None = None  # a pipe's loss
    curve: PumpCurve | None = None  # a pump's
    efficiency: float = 0.75  # a pump's, wire to water
    diameter: float = 0.0  # m: a pipe's bore (its first guess of flow) or a valve's
    minor: float = 0.0  # a valve's loss coefficient when fully open, K
    closed: bool = False  # at the start; a valve with a setting starts active
    setting: float | None = None  # a pump's speed (None: 1); a valve's pressure head held (PRV, PSV, m), flow (FCV, m3/s) or loss
    # coefficient (TCV); None for a valve fixed open or closed


@dataclass(frozen=True)
class Control:
    """A link opened, closed or set when a node's head passes a grade, or at a time."""

    link: int
    status: int  # OPEN, CLOSED or ACTIVE (a valve given a setting)
    setting: float | None  # a pump's speed (1 to open it, 0 to close it) or a valve's setting; None: a valve fixed open or closed
    kind: str  # "below" or "above" a node's head, "timer" (seconds after the start) or "clock" (seconds of the day)
    node: int = -1
    grade: float = 0.0  # m: a tank's floor plus the level, a junction's ground plus the pressure
    time: int = 0  # s


@dataclass(frozen=True)
class Demand:
    node: int
    base: float  # m3/s
    pattern: int | None = None  # into the patterns; None: a multiplier of 1 throughout


@dataclass(frozen=True)
class Model:
    n: int  # nodes
    elevation: Sequence[float]  # m: each node's ground (a junction's), the level of a reservoir, a tank's floor
    reservoirs: dict[int, float]  # node: head, m
    tanks: Sequence[Tank]
    links: Sequence[Link]
    demands: Sequence[Demand]
    patterns: Sequence[Sequence[float]]
    controls: Sequence[Control] = ()
    duration: int = DAY  # s
    step: int = 3600  # s: the hydraulic step, the results given at each
    pattern_step: int = 3600  # s
    start_clock: int = 0  # s of the day the simulation starts at
    multiplier: float = 1.0  # on every demand


@dataclass
class Instant:
    """The network settled at a time."""

    time: int  # s from the start
    heads: list[float]  # m, every node's
    flows: list[float]  # m3/s, each link's from a to b; a closed link's as none, as EPANET gives it
    status: list[int]  # each link's state
    settings: list[float | None]  # each pump's speed and each valve's setting (None: a valve fixed open or closed, or a pipe)
    demand: list[float]  # m3/s drawn at each node (nought at a reservoir or tank)
    volumes: list[float]  # m3 in each tank
    power: list[float]  # kW drawn by each pump (nought for other links)
    iterations: int
    cut: list[int] = field(default_factory=list)  # the junctions cut off: those no reservoir or tank reaches through open links,
    # their heads meaningless, and those whose demand was dropped
    dropped: list[int] = field(default_factory=list)  # those among them whose demand was dropped


@dataclass
class Event:
    time: int
    kind: str  # "control", "state", "tank"
    index: int  # the link's (control, state) or the tank's
    before: int | float | None = None
    after: int | float | None = None
    cause: int = -1  # the control that fired


@dataclass
class Simulation:
    instants: list[Instant] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)
    energy: list[float] = field(default_factory=list)  # kWh used by each link (pumps)
    running: list[float] = field(default_factory=list)  # h each pump ran
    settled: bool = True
    stop: str | None = None
    stopped_at: int | None = None  # s from the start, the instant that did not settle


class Unsettled(RuntimeError):
    """An instant did not settle."""


def valve_faults(model: Model, names: Sequence[str] | None = None) -> list[str]:
    """What EPANET refuses of the valves' places: a PRV, PSV or FCV beside a reservoir or tank; two PRVs sharing an outlet or in
    series; two PSVs sharing an inlet or in series; a PSV's inlet at a PRV's outlet. Each fault names the links by their names, or
    by index."""
    def one(k: int) -> str:
        return names[k] if names else f"link {k}"

    def two(k: int, j: int) -> str:
        return f"{names[k]} and {names[j]}" if names else f"links {k} and {j}"

    fixed = set(model.reservoirs) | {t.node for t in model.tanks}
    faults = []
    valves = [(k, lk) for k, lk in enumerate(model.links) if lk.kind in ("prv", "psv", "fcv")]
    for k, lk in valves:
        if lk.a in fixed or lk.b in fixed:
            faults.append(f"{one(k)} joins a reservoir or tank")
    for i, (k, v) in enumerate(valves):
        for j, w in valves[i + 1:]:
            if v.kind == w.kind == "prv" and (v.b == w.b or v.b == w.a or v.a == w.b):
                faults.append(f"{two(k, j)} share an outlet or run in series")
            if v.kind == w.kind == "psv" and (v.a == w.a or v.a == w.b or v.b == w.a):
                faults.append(f"{two(k, j)} share an inlet or run in series")
            if (v.kind, w.kind) == ("prv", "psv") and w.a == v.b or (v.kind, w.kind) == ("psv", "prv") and v.a == w.b:
                faults.append(f"{two(k, j)}: a PSV's inlet at a PRV's outlet")
    return faults


# --- The simulation ----------------------------------------------------------------------------------------------------------------

class _Run:
    """The state of a simulation as it runs: the flows, heads, links' states and settings, and the tanks' volumes."""

    def __init__(self, model: Model):
        self.m = model
        links = model.links
        self.fixed = set(model.reservoirs) | {t.node for t in model.tanks}
        lost = unconnected(model.n, [(lk.a, lk.b) for lk in links], self.fixed)
        if lost:
            raise ValueError(f"Nodes {lost} reach no reservoir or tank.")
        faults = valve_faults(model)
        if faults:
            raise ValueError("The valves are placed as EPANET refuses: " + "; ".join(faults) + ".")
        free = [i for i in range(model.n) if i not in self.fixed]
        adj: dict[int, set[int]] = {i: set() for i in free}
        for lk in links:
            if lk.a in adj and lk.b in adj and lk.a != lk.b:
                adj[lk.a].add(lk.b)
                adj[lk.b].add(lk.a)
        self.order = rcm_order(free, adj)
        self.pos = {node: k for k, node in enumerate(self.order)}
        self.mat = Envelope(first_columns(self.order, adj), "The network's matrix")
        self.tank_at = {t.node: i for i, t in enumerate(model.tanks)}
        self.vol = [t.area * t.start for t in model.tanks]
        self.vmin = [t.area * t.least for t in model.tanks]
        self.vmax = [t.area * t.most for t in model.tanks]
        self.heads = [0.0] * model.n
        for node, level in model.reservoirs.items():
            self.heads[node] = level
        for t in model.tanks:
            self.heads[t.node] = t.floor + t.start
        self.net_in = [0.0] * model.n  # the net inflow of each reservoir or tank at the last solution, m3/s
        self.status: list[int] = []
        self.setting: list[float | None] = []
        self.flows: list[float] = []
        for lk in links:
            if lk.kind == "pump":
                s: float | None = 1.0 if lk.setting is None else lk.setting
                st = CLOSED if lk.closed or s == 0 else OPEN
            elif lk.kind in ("prv", "psv", "fcv", "tcv"):
                s = lk.setting
                st = CLOSED if lk.closed and s is None else (ACTIVE if s is not None and lk.kind != "tcv" else OPEN)
            else:
                s = None
                st = CLOSED if lk.closed else OPEN
            self.status.append(st)
            self.setting.append(s)
            if st <= CLOSED:
                q = QZERO
            elif lk.kind == "pump":
                q = (s or 1.0) * lk.curve.q0  # type: ignore[union-attr]
            else:
                d = lk.diameter if lk.kind in ("prv", "psv", "fcv", "tcv") else _pipe_bore(lk)
                q = math.pi * d * d / 4.0 * FT  # a foot a second, as EPANET starts a link
            self.flows.append(q)
        self.demand = [0.0] * model.n
        self.fired: dict[int, int] = {}  # link: the control that set it at this instant
        self.cut: list[int] = []
        self.dropped: list[int] = []
        self.kept: set[int] = set()  # the links that cut off junctions whose demand was dropped, kept shut for the instant
        self._open: tuple[bool, ...] = ()  # the links open when the junctions cut off were last found, and those junctions
        self._island: frozenset[int] = frozenset()
        self.p = [0.0] * len(links)
        self.y = [0.0] * len(links)

    # The laws ---------------------------------------------------------------------------------------------------------------
    def coefficients(self) -> None:
        """Each link's p = 1 / (the gradient of its loss) and y = p (its loss), at its present flow and state; p = 0 for an active
        PRV or PSV, whose flow is set by its node's balance instead."""
        for k, lk in enumerate(self.m.links):
            q, st, s = self.flows[k], self.status[k], self.setting[k]
            if st <= CLOSED or (lk.kind == "pump" and s == 0):
                h, g = CBIG * q, CBIG
            elif lk.kind in ("pipe", "cv"):
                h, g = lk.law(q)  # type: ignore[misc]
            elif lk.kind == "pump":
                h, g = lk.curve.law(s or 0.0)(q)  # type: ignore[union-attr]
            elif lk.kind in ("prv", "psv") and s is not None and st == ACTIVE:
                self.p[k], self.y[k] = 0.0, 0.0
                continue
            elif lk.kind == "fcv" and s is not None and st == ACTIVE:
                self.p[k], self.y[k] = 1.0 / CBIG, q - s
                continue
            else:  # an open valve, a TCV at its setting, a PRV, PSV or FCV open or short of its setting
                k_res = VALVE_K * (s if lk.kind == "tcv" and s is not None else lk.minor) / lk.diameter ** 4
                if k_res > 0:
                    g = 2.0 * k_res * abs(q)
                    if g < RQTOL:
                        g = RQTOL / 2.0
                        h = q * g
                    else:
                        h = q * g / 2.0
                else:
                    h, g = CSMALL * q, CSMALL
            self.p[k] = 1.0 / g
            self.y[k] = h / g

    # One instant ------------------------------------------------------------------------------------------------------------
    def balance(self, t: int) -> int:
        """Settle the network at time t: the gradient method with the links' states checked as EPANET checks them, and a junction
        that no reservoir or tank reaches through links that are open given no water. The junctions cut off are left out of the tests
        of settling: joined to the rest only through closed links' slight conductance, their heads are the demand forced through it,
        millions of metres below the rest and moved by the round-off of so ill-conditioned a part, which settles to nothing
        meaningful. Returns the trials taken; raises Unsettled if it does not settle in MAX_ITER."""
        top = max(self.heads[i] for i in self.fixed)
        next_check = CHECK_FREQ
        fresh = False  # the links' coefficients are those of the present flows and states
        self.cut = []
        self.dropped = []
        self.kept = set()
        for it in range(1, MAX_ITER + 1):
            if not fresh:
                self.coefficients()
            island = self.island()
            moved, dq_valve = self.trial(top, island)
            change = self.valve_states()
            fresh = False
            if moved <= SETTLING and dq_valve <= TOL_Q:
                err = self.energy_error(island)  # the coefficients at the new flows and states, kept for the next trial
                fresh = True
                if err <= TOL_H:
                    if self.link_states() | self.pressure_controls():
                        change, fresh = True, False
                    if not change:
                        cut = self.cut_off()
                        drop = [i for i in cut if self.demand[i] != 0.0]
                        if not drop:  # cut off: those no reservoir or tank reaches now, and those whose demand was dropped
                            self.cut = sorted(set(cut) | set(self.dropped))
                            self.valve_flows()
                            self.tank_flows()
                            return it
                        for i in drop:  # a junction cut off draws nothing: its demand is dropped and the network settled again
                            self.demand[i] = 0.0
                        self.dropped.extend(drop)
                        # the links that cut them off kept shut, as EPANET keeps them with the demand forced through: drawing
                        # nothing, the junctions would stand level with the links' far ends, and a pipe out of an empty tank open
                        off = set(cut)
                        self.kept |= {k for k, lk in enumerate(self.m.links)
                                      if self.status[k] <= CLOSED and (lk.a in off or lk.b in off)}
                    next_check = it + CHECK_FREQ
                    continue
            if it <= MAX_CHECK and it == next_check:
                if self.link_states():
                    fresh = False
                next_check += CHECK_FREQ
        raise Unsettled(f"The network did not settle at {t} s.")

    def trial(self, top: float, island: frozenset[int] = frozenset()) -> tuple[float, float]:
        """One trial of the gradient method from the present coefficients: the heads solved for and the flows moved to them. Returns
        the greatest change of a head, but those of the junctions in the island, and that of an active PRV's or PSV's flow, which
        follows the heads a trial behind."""
        links, n = self.m.links, self.m.n
        p, y, q, status, setting = self.p, self.y, self.flows, self.status, self.setting
        # the excess of water at each node from the links that are not active PRVs or PSVs, an active FCV by its setting
        x = [0.0] * n
        for k, lk in enumerate(links):
            if p[k] == 0.0:
                continue
            qk = setting[k] if lk.kind == "fcv" and status[k] == ACTIVE else q[k]
            x[lk.a] -= qk  # type: ignore[operator]
            x[lk.b] += qk  # type: ignore[operator]
        for i in range(n):
            if i not in self.fixed:
                x[i] -= self.demand[i]
        # nodes whose heads an active valve holds: a PRV's outlet, a PSV's inlet
        held: dict[int, float] = {}
        for k, lk in enumerate(links):
            if p[k] == 0.0:
                node = lk.b if lk.kind == "prv" else lk.a
                held[node] = self.m.elevation[node] + setting[k]  # type: ignore[operator]
        mat, pos = self.mat, self.pos
        mat.zero()
        f = [x[node] for node in self.order]
        known = {i: self.heads[i] - top for i in self.fixed}
        known.update({i: h - top for i, h in held.items()})
        for k, lk in enumerate(links):
            pk = p[k]
            if pk == 0.0:
                continue
            # an active FCV passes its setting, counted in the excess; its own flow enters only through the slight conductance
            yk = 0.0 if lk.kind == "fcv" and status[k] == ACTIVE else y[k]
            ha, hb = known.get(lk.a), known.get(lk.b)
            if ha is None:
                ra = pos[lk.a]
                f[ra] += yk
                mat.add(ra, ra, pk)
            if hb is None:
                rb = pos[lk.b]
                f[rb] -= yk
                mat.add(rb, rb, pk)
            if ha is None and hb is None:
                if lk.a != lk.b:
                    mat.add(pos[lk.a], pos[lk.b], -pk)
            elif ha is None:
                f[pos[lk.a]] += pk * hb  # type: ignore[operator]
            elif hb is None:
                f[pos[lk.b]] += pk * ha
        for k, lk in enumerate(links):
            if p[k] != 0.0:
                continue
            if lk.kind == "prv" and x[lk.b] < 0.0 and lk.a not in known:
                f[pos[lk.a]] += x[lk.b]  # its inlet gives what its outlet lacks
            if lk.kind == "psv" and lk.b not in known:
                if x[lk.a] > 0.0:
                    f[pos[lk.b]] += x[lk.a]  # its outlet takes what its inlet has over
                mat.add(pos[lk.b], pos[lk.b], 1.0 / CBIG)  # a thread to its inlet, so a part beyond it stays joined
                f[pos[lk.b]] += known[lk.a] / CBIG
        for node, h in held.items():
            r = pos[node]
            mat.add(r, r, 1.0)
            f[r] = h - top
        try:
            mat.factorise()
        except ValueError:
            if self.bad_valve(held):
                self.coefficients()
                return math.inf, math.inf
            raise Unsettled("The network's equations cannot be solved: some nodes are joined to no reservoir or tank.") from None
        sol = mat.solve(f)
        moved = 0.0
        heads = self.heads
        for r, node in enumerate(self.order):
            h = sol[r] + top
            if node not in island:
                moved = max(moved, abs(h - heads[node]))
            heads[node] = h
        for node, h in held.items():
            heads[node] = h
        dq_valve = 0.0  # the greatest change of an active PRV's or PSV's flow
        for k, lk in enumerate(links):
            if p[k] == 0.0:
                new = -x[lk.b] if lk.kind == "prv" else x[lk.a]
                dq_valve = max(dq_valve, abs(new - q[k]))
            else:
                new = q[k] - y[k] + p[k] * (heads[lk.a] - heads[lk.b])
            q[k] = new
        return moved, dq_valve

    def valve_flows(self) -> None:
        """Each active PRV's or PSV's flow, which follows the heads a trial behind, brought up to the settled flows: what its outlet
        (PRV) lacks or its inlet (PSV) has over, so continuity holds at it as at every other junction."""
        held = [k for k, lk in enumerate(self.m.links) if self.p[k] == 0.0]
        if not held:
            return
        nodes = {self.m.links[k].b if self.m.links[k].kind == "prv" else self.m.links[k].a for k in held}
        x = dict.fromkeys(nodes, 0.0)
        for k, lk in enumerate(self.m.links):
            if self.p[k] == 0.0:
                continue
            qk = self.setting[k] if lk.kind == "fcv" and self.status[k] == ACTIVE else self.flows[k]
            if lk.a in x:
                x[lk.a] -= qk  # type: ignore[operator]
            if lk.b in x:
                x[lk.b] += qk  # type: ignore[operator]
        for i in nodes:
            x[i] -= self.demand[i]
        for k in held:
            lk = self.m.links[k]
            self.flows[k] = -x[lk.b] if lk.kind == "prv" else x[lk.a]

    def island(self) -> frozenset[int]:
        """The junctions cut off by the links' present states, found again only when a link has opened or closed."""
        now = tuple(s > CLOSED for s in self.status)
        if now != self._open:
            self._open = now
            self._island = frozenset(self.cut_off())
        return self._island

    def cut_off(self) -> list[int]:
        """The junctions that no reservoir or tank reaches through the links that are not closed."""
        adj: dict[int, list[int]] = {}
        for k, lk in enumerate(self.m.links):
            if self.status[k] > CLOSED:
                adj.setdefault(lk.a, []).append(lk.b)
                adj.setdefault(lk.b, []).append(lk.a)
        seen, stack = set(self.fixed), list(self.fixed)
        while stack:
            for j in adj.get(stack.pop(), ()):
                if j not in seen:
                    seen.add(j)
                    stack.append(j)
        return [i for i in range(self.m.n) if i not in seen]

    def bad_valve(self, held: dict[int, float]) -> bool:
        """An active PRV, PSV or FCV beside nodes that no known head reaches, through links that are not active PRVs or PSVs, is
        opened fully (XPRESSURE, XFCV) as EPANET opens one that leaves its equations unsolvable; True if one is."""
        known = set(self.fixed) | set(held)
        adj: dict[int, list[int]] = {}
        for k, lk in enumerate(self.m.links):
            if self.p[k] != 0.0:
                adj.setdefault(lk.a, []).append(lk.b)
                adj.setdefault(lk.b, []).append(lk.a)
        seen, stack = set(known), list(known)
        while stack:
            for j in adj.get(stack.pop(), []):
                if j not in seen:
                    seen.add(j)
                    stack.append(j)
        for k, lk in enumerate(self.m.links):
            if lk.kind in ("prv", "psv", "fcv") and self.status[k] == ACTIVE and (lk.a not in seen or lk.b not in seen):
                self.status[k] = XFCV if lk.kind == "fcv" else XPRESSURE
                return True
        return False

    def energy_error(self, island: frozenset[int] = frozenset()) -> float:
        """The greatest error of energy left in an open link that follows a law, |h(Q) - (H_a - H_b)|, from the coefficients at the
        present flows (worked here, and kept for the next trial); the links within the island left out."""
        self.coefficients()
        worst = 0.0
        for k, lk in enumerate(self.m.links):
            if self.status[k] <= CLOSED or self.p[k] == 0.0 or lk.a in island or lk.b in island:
                continue
            worst = max(worst, abs(self.y[k] / self.p[k] - (self.heads[lk.a] - self.heads[lk.b])))
        return worst

    def tank_flows(self) -> None:
        """The net inflow of each reservoir and tank, from the links that are not closed."""
        self.net_in = [0.0] * self.m.n
        for k, lk in enumerate(self.m.links):
            if self.status[k] > CLOSED:
                if lk.a in self.fixed:
                    self.net_in[lk.a] -= self.flows[k]
                if lk.b in self.fixed:
                    self.net_in[lk.b] += self.flows[k]

    # The states ---------------------------------------------------------------------------------------------------------------
    def valve_states(self) -> bool:
        """EPANET's states of the PRVs and PSVs given settings, from the heads either side; True if any changes."""
        change = False
        for k, lk in enumerate(self.m.links):
            s = self.setting[k]
            if lk.kind not in ("prv", "psv") or s is None:
                continue
            st, q = self.status[k], self.flows[k]
            h1, h2 = self.heads[lk.a], self.heads[lk.b]
            hml = VALVE_K * lk.minor / lk.diameter ** 4 * q * q
            new = st
            if lk.kind == "prv":
                hset = self.m.elevation[lk.b] + s
                if st == ACTIVE:
                    new = CLOSED if q < -QTOL else OPEN if h1 - hml < hset - HTOL else ACTIVE
                elif st == OPEN:
                    new = CLOSED if q < -QTOL else ACTIVE if h2 >= hset + HTOL else OPEN
                elif st == CLOSED:
                    new = ACTIVE if h1 >= hset + HTOL and h2 < hset - HTOL else OPEN if h1 < hset - HTOL and h1 > h2 + HTOL else CLOSED
                elif st == XPRESSURE and q < -QTOL:
                    new = CLOSED
            else:
                hset = self.m.elevation[lk.a] + s
                if st == ACTIVE:
                    new = CLOSED if q < -QTOL else OPEN if h2 + hml > hset + HTOL else ACTIVE
                elif st == OPEN:
                    new = CLOSED if q < -QTOL else ACTIVE if h1 < hset - HTOL else OPEN
                elif st == CLOSED:
                    new = OPEN if h2 > hset + HTOL and h1 > h2 + HTOL else ACTIVE if h1 >= hset + HTOL and h1 > h2 + HTOL else CLOSED
                elif st == XPRESSURE and q < -QTOL:
                    new = CLOSED
            if new != st:
                self.status[k] = new
                change = True
        return change

    def link_states(self) -> bool:
        """EPANET's states of check valves, pumps, FCVs and the links of full or empty tanks, but the links kept shut; True if any
        changes."""
        change = False
        for k, lk in enumerate(self.m.links):
            if k in self.kept:
                continue
            st0 = self.status[k]
            st = OPEN if st0 in (XHEAD, TEMPCLOSED) else st0
            q = self.flows[k]
            dh = self.heads[lk.a] - self.heads[lk.b]
            if lk.kind == "cv":
                if abs(dh) > HTOL:
                    st = CLOSED if dh < -HTOL or q < -QTOL else OPEN
                elif q < -QTOL:
                    st = CLOSED
            s = self.setting[k]
            if lk.kind == "pump" and st >= OPEN and s is not None and s > 0:
                st = XHEAD if -dh > s * s * lk.curve.h_max + HTOL else OPEN  # type: ignore[union-attr]
            if lk.kind == "fcv" and s is not None:
                if dh < -HTOL or q < -QTOL:
                    st = XFCV
                elif st == XFCV and q >= s:
                    st = ACTIVE
                elif st == ACTIVE and q != 0 and dh / (q * q) < VALVE_K * lk.minor / lk.diameter ** 4:
                    st = XFCV
            self.status[k] = st
            for node, out in ((lk.a, q), (lk.b, -q)):
                i = self.tank_at.get(node)
                if i is None or self.status[k] <= CLOSED:
                    continue
                if (self.vol[i] >= self.vmax[i] and out < 0.0) or (self.vol[i] <= self.vmin[i] and out > 0.0):
                    self.status[k] = TEMPCLOSED
            if self.status[k] != st0:
                change = True
        return change

    def pressure_controls(self) -> bool:
        """The controls on junctions' pressures, applied at a settled solution as EPANET applies them; True if any changes."""
        change = False
        for c in self.m.controls:
            if c.kind not in ("below", "above") or c.node in self.fixed:
                continue
            h = self.heads[c.node]
            if (c.kind == "below" and h <= c.grade + HTOL) or (c.kind == "above" and h >= c.grade - HTOL):
                if self.apply(c, pressure=True):
                    change = True
        return change

    def apply(self, c: Control, pressure: bool = False) -> bool:
        """Set a control's link as EPANET sets it; True if it sets anything. A control on a tank's level or a time sets the link
        whenever its state (closed or not) or setting differs from the control's; one on a junction's pressure as EPANET's switch."""
        k = c.link
        lk = self.m.links[k]
        st, s = self.status[k], self.setting[k]
        pipe = lk.kind in ("pipe", "cv")
        if pressure:
            if lk.kind == "cv":
                return False  # EPANET's switch leaves a check valve as it is
            changed = st != c.status if pipe else s != c.setting if lk.kind == "pump" else s != c.setting or (s is None and st != c.status)
        else:
            changed = (CLOSED if st <= CLOSED else OPEN) != c.status or (not pipe and s != c.setting)
        if not changed:
            return False
        self.status[k] = c.status
        if not pipe:
            self.setting[k] = c.setting
        self.fired[k] = self.m.controls.index(c)
        return True

    def controls(self, t: int) -> None:
        """EPANET's controls at time t: those on tanks' levels and on times."""
        for c in self.m.controls:
            fire = False
            if c.kind in ("below", "above") and c.node in self.fixed:
                i = self.tank_at.get(c.node)
                h = self.heads[c.node]
                if i is None:  # a reservoir: its head against the grade
                    v1, v2, plus = h, c.grade, 0.0
                else:
                    tk = self.m.tanks[i]
                    v1, v2, plus = self.vol[i], tk.area * (c.grade - tk.floor), abs(self.net_in[c.node])
                fire = (c.kind == "below" and v1 <= v2 + plus) or (c.kind == "above" and v1 >= v2 - plus)
            elif c.kind == "timer":
                fire = c.time == t
            elif c.kind == "clock":
                fire = (t + self.m.start_clock) % DAY == c.time
            if fire:
                self.apply(c)

    def demands(self, t: int) -> None:
        m = self.m
        period = t // m.pattern_step
        self.demand = [0.0] * m.n
        for d in m.demands:
            f = 1.0 if d.pattern is None else m.patterns[d.pattern][period % len(m.patterns[d.pattern])]
            self.demand[d.node] += d.base * f * m.multiplier

    def timestep(self, t: int, next_report: int) -> int:
        """EPANET's next step from t: the hydraulic step, shortened to the next period of the patterns, the next report, the end, a
        tank's filling or emptying and a control's firing."""
        m = self.m
        step = m.step
        for dt in ((t // m.pattern_step + 1) * m.pattern_step - t, next_report - t, m.duration - t):
            if 0 < dt < step:
                step = dt
        for i, tk in enumerate(m.tanks):
            q = self.net_in[tk.node]
            if abs(q) <= QZERO:
                continue
            h = self.heads[tk.node]
            if q > 0.0 and h < tk.floor + tk.most:
                v = self.vmax[i] - self.vol[i]
            elif q < 0.0 and h > tk.floor + tk.least:
                v = self.vmin[i] - self.vol[i]
            else:
                continue
            xt = v / q
            if abs(xt) > step + 1:
                continue
            dt = _round(xt)
            if 0 < dt < step:
                step = dt
        for c in m.controls:
            dt = 0
            if c.kind in ("below", "above") and c.node in self.tank_at:
                i = self.tank_at[c.node]
                tk = m.tanks[i]
                q, h = self.net_in[c.node], self.heads[c.node]
                if abs(q) > QZERO and ((h < c.grade and c.kind == "above" and q > 0.0) or (h > c.grade and c.kind == "below" and q < 0.0)):
                    dt = _round((tk.area * (c.grade - tk.floor) - self.vol[i]) / q)
            elif c.kind == "timer" and c.time > t:
                dt = c.time - t
            elif c.kind == "clock":
                t1 = (t + m.start_clock) % DAY
                dt = c.time - t1 if c.time >= t1 else DAY - t1 + c.time
            if 0 < dt < step:
                lk = m.links[c.link]
                if (lk.kind not in ("pipe", "cv") and self.setting[c.link] != c.setting) or self.status[c.link] != c.status:
                    step = dt
        return step

    def carry_tanks(self, step: int) -> None:
        """Each tank's volume carried at its net flow over the step, held within its least and most as EPANET holds it."""
        for i, tk in enumerate(self.m.tanks):
            q = self.net_in[tk.node]
            if abs(q) <= QZERO:
                continue
            self.vol[i] += q * step
            if self.vol[i] + q >= self.vmax[i]:
                self.vol[i] = self.vmax[i]
            elif self.vol[i] + q <= self.vmin[i]:
                self.vol[i] = self.vmin[i]
            self.heads[tk.node] = tk.floor + tk.least + (self.vol[i] - self.vmin[i]) / tk.area

    def power(self) -> list[float]:
        """The power each running pump draws, kW: rho g Q H / efficiency."""
        out = [0.0] * len(self.m.links)
        for k, lk in enumerate(self.m.links):
            if lk.kind == "pump" and self.status[k] > CLOSED:
                out[k] = hydraulics.G * abs(self.flows[k]) * abs(self.heads[lk.a] - self.heads[lk.b]) / lk.efficiency
        return out


def _pipe_bore(lk: Link) -> float:
    """A pipe's bore for its first guess of flow: as given, or a foot where none is."""
    return lk.diameter if lk.diameter > 0 else FT


def simulate(model: Model) -> Simulation:
    """Run the network from the start to the end of its duration, EPANET's way: at each time the demands and the controls, the
    network settled, then the next step and the tanks carried over it. Returns every instant settled, the events, and each pump's
    energy and hours running; a simulation that does not settle at some instant stops there, saying when."""
    run = _Run(model)
    sim = Simulation(energy=[0.0] * len(model.links), running=[0.0] * len(model.links))
    events = sim.events
    t = 0
    next_report = model.step
    prev: tuple[list[int], list[float | None]] | None = None
    while True:
        run.fired = {}
        run.demands(t)
        run.controls(t)
        try:
            iterations = run.balance(t)
        except Unsettled:
            sim.settled = False
            sim.stop, sim.stopped_at = f"at {t} s", t
            break
        if prev is not None:
            for k in range(len(model.links)):
                a, b = prev[0][k], run.status[k]
                if a != b or prev[1][k] != run.setting[k]:
                    events.append(Event(t, "state" if a != b else "setting", k, a if a != b else prev[1][k], b if a != b else run.setting[k],
                                        run.fired.get(k, -1)))
        prev = (list(run.status), list(run.setting))
        power = run.power()
        flows = [0.0 if st <= CLOSED else q for q, st in zip(run.flows, run.status, strict=True)]  # a closed link's seepage as none
        sim.instants.append(Instant(t, list(run.heads), flows, list(run.status), list(run.setting), list(run.demand), list(run.vol),
                                    power, iterations, list(run.cut), sorted(run.dropped)))
        if t >= model.duration:
            break
        step = run.timestep(t, next_report)
        for k, lk in enumerate(model.links):
            if lk.kind == "pump" and run.status[k] > CLOSED:
                sim.energy[k] += power[k] * step / 3600.0
                sim.running[k] += step / 3600.0
        before = [run.vol[i] >= run.vmax[i] or run.vol[i] <= run.vmin[i] for i in range(len(model.tanks))]
        run.carry_tanks(step)
        for i in range(len(model.tanks)):
            full, empty = run.vol[i] >= run.vmax[i], run.vol[i] <= run.vmin[i]
            if (full or empty) and not before[i]:
                events.append(Event(t + step, "tank", i, None, 1.0 if full else 0.0))
        t += step
        if t >= next_report:
            next_report += model.step
    return sim
