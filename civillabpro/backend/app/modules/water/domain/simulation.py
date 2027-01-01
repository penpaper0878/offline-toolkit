"""Extended period simulation of a water supply network (WAT-041): the flows and heads through a day, or up to a week, as the demand
follows its patterns, service reservoirs fill and empty, and pumps and valves change with their controls, to the CPHEEO Manual on
Water Supply and Treatment.

* the network: reservoirs held at their levels (a sump, a lake), tanks whose water rises and falls (service reservoirs, taken as
  cylinders), junctions, pipes open, closed or with a check valve, pumps on their curves and valves (PRV, PSV, FCV, TCV); the network
  is solved at each time by EPANET's method (``app.engineering.extended_period``), each pipe's loss by Hazen-Williams as the
  distribution network takes it, its minor losses neglected (interpretation 324);
* the demand: each junction's base demand, its population's share of the average day's flow at the demand per head or as entered,
  by its pattern's multiplier in each period, and any further demands at it, each by its own pattern (interpretation 325);
* the pumps on curves of one, three or more points by EPANET's rules, at a relative speed; each running pump's power, the water's
  weight times its flow and head over its efficiency, and the energy over the simulation (interpretation 326);
* the tanks filled and drawn at their net inflow, a link into a full tank or out of an empty one shut for the while
  (interpretation 327); the controls open, close or set a link when a tank's level or a junction's pressure head passes a value, at a
  time after the start, or at a time of day (interpretation 328);
* the checks at every time: the residual head at every junction, at least that for the storeys served, as the distribution network
  checks it at the peak; the velocity in every pipe; no junction cut off from every reservoir and tank while it would draw water; no
  tank standing empty; and each pump within its curve and able to lift the head asked of it (interpretation 329). The pipes are no
  smaller than the least size for the town.

The manual's clause numbers for distribution are not confirmed: its values are cited to the manual as a whole (D53).

Worked example (the defaults): zone 1 of Sahyadri Nagar, the distribution network's worked example (WAT-030), 10,000 persons in
2058 at 161.9 lpcd, fed from an elevated service reservoir of 15 m diameter (its floor at 605.0 m, drawn to 0.5 m and full at 5.0 m,
so its lowest water level is the 605.5 m the network was designed from) filled from a sump at 572.0 m by pump P1 through a rising
main of 1.8 km of DN 250, pump P2 standing by. P1 starts when the reservoir falls to 1.5 m and stops when it rises to 4.5 m. The
junctions draw their average flow, 18.74 L/s together, by an illustrative pattern of the day peaking at 2.30 in the morning.
tests/handcheck/check_simulation.py reproduces the day independently, by Newton's method on the junctions' heads with its own
steps.

Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.engineering import cpheeo, hydraulics
from app.engineering import extended_period as ep
from app.engineering import network as nw
from app.engineering.trace import CalcSheet
from app.modules.water.domain.distribution import (
    ID_PATTERN,
    ID_RULE,
    MATERIAL_LABELS,
    MOST_NAMED,
    CoordRow,
    Material,
    PipeRow,
    SourceRow,
    least_size,
)

ELEMENT_TYPE = "network_simulation"
ENGINE_VERSION = "1.0.0"
REF = cpheeo.CODE
CODE_BASIS = (REF,)

# D101: solved in the request, within bounds. A day of the largest network taken, in hourly steps, takes a few seconds; WORK bounds
# the work of the whole simulation, the factorisation of the network's equations and the links' laws at each step.
MOST_SOURCES, MOST_JUNCTIONS, MOST_PIPES = 20, 3000, 4000  # as the distribution network takes them
MOST_PUMPS, MOST_VALVES, MOST_CONTROLS = 20, 50, 100
MOST_CURVE_POINTS, MOST_PATTERN_ROWS, MOST_DEMANDS = 200, 2000, 3000
MOST_PERIODS = 1500  # steps in a simulation: a day at one a minute, a week at one every ten minutes
MOST_WORK = 60_000_000
MOST_EVENTS = 100  # events listed on the sheet; the rest are counted
MOST_ROWS = 400  # times listed on the sheet; past it, every second, third or fourth step
DAY = 86_400

LinkStatus = Literal["open", "closed", "cv"]
STATUS_LABELS = {"open": "Open", "closed": "Closed", "cv": "Check valve"}
PumpStatus = Literal["open", "closed"]
PUMP_LABELS = {"open": "Running", "closed": "Stopped"}
ValveKind = Literal["prv", "psv", "fcv", "tcv"]
VALVE_LABELS = {"prv": "Pressure reducing (PRV)", "psv": "Pressure sustaining (PSV)", "fcv": "Flow control (FCV)",
                "tcv": "Throttle control (TCV)"}
VALVE_NAMES = {"prv": "PRV", "psv": "PSV", "fcv": "FCV", "tcv": "TCV"}
ValveStatus = Literal["active", "open", "closed"]
VALVE_STATUS_LABELS = {"active": "By its setting", "open": "Fixed open", "closed": "Fixed closed"}
Action = Literal["open", "closed", "set"]
ACTION_LABELS = {"open": "Open (a pump at its speed)", "closed": "Close", "set": "Set (a pump's speed, a valve's setting)"}
When = Literal["below", "above", "time", "clock"]
WHEN_LABELS = {"below": "Level falls to", "above": "Level rises to", "time": "At hours from the start", "clock": "At the time of day"}


def _f(default: Any, title: str, group: str, unit: str = "", labels: dict[str, str] | None = None, year: bool = False,
       blank: str | None = None, invalid: str | None = None, row_label: bool = False, report: bool = True, **kw: Any) -> Any:
    """A field with the property grid's metadata, as the distribution network's."""
    extra: dict[str, Any] = {"group": group, "unit": unit}
    for key, value in (("labels", labels), ("blank", blank), ("invalid", invalid)):
        if value:
            extra[key] = value
    if year:
        extra["year"] = True
    if row_label:
        extra["row_label"] = True
    if not report:
        extra["report"] = False
    return Field(default, title=title, json_schema_extra=extra, **kw)


def _as_id(value: Any) -> Any:
    """An ID as text: a whole number typed reads as its digits."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return value.strip() if isinstance(value, str) else value


def _id(default: str | None, title: str, group: str = "Network", blank: str | None = None) -> Any:
    return _f(default, title, group, blank=blank, invalid=f"An ID: {ID_RULE}.", pattern=ID_PATTERN)


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _id_key(ident: str) -> tuple[int, int, str]:
    return (0, int(ident), "") if ident.isdigit() else (1, 0, ident)


def _things(word: str, ids: list[str], plural: str | None = None) -> str:
    """Pipe 3; pipes 3 and 7; junctions 3, 7 and 9; past twenty, the first twenty and how many more."""
    many = plural or word + "s"
    if len(ids) == 1:
        return f"{word} {ids[0]}"
    if len(ids) > MOST_NAMED:
        return f"{many} " + ", ".join(ids[:MOST_NAMED]) + f" and {len(ids) - MOST_NAMED} more"
    return f"{many} " + ", ".join(ids[:-1]) + f" and {ids[-1]}"


def clock(t: float) -> str:
    """Seconds from the start as h:mm, past 24 hours as more hours."""
    m = int(round(t / 60.0))
    return f"{m // 60}:{m % 60:02d}"


def day_clock(t: float) -> str:
    """Seconds after midnight as the time of day, hh:mm."""
    m = int(round(t / 60.0)) % (24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}"


class TankRow(BaseModel):
    """A service reservoir whose water rises and falls: a cylinder."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    node: str = _id("1", "Node")
    floor_m: float = _f(605.0, "Floor", "Network", "m", ge=-500, le=9000, description="The level of its floor (EPANET's elevation)")
    least_m: float = _f(0.5, "Least level", "Network", "m", ge=0, le=100,
                        description="Above the floor: the lowest its water is drawn to, the top of its outlet")
    most_m: float = _f(5.0, "Full level", "Network", "m", gt=0, le=100, description="Above the floor: full, its overflow")
    start_m: float = _f(3.0, "Start level", "Network", "m", ge=0, le=100, description="Above the floor, at the start")
    diameter_m: float = _f(15.0, "Diameter", "Network", "m", gt=0, le=500)

    _ids = field_validator("node", mode="before")(_as_id)


class JunctionRow(BaseModel):
    """A node where water is drawn or pipes meet."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    node: str = _id("2", "Node")
    ground_m: float = _f(585.0, "Ground", "Network", "m", ge=-500, le=9000)
    population: int = _f(1000, "Population", "Network", ge=0, le=1_000_000)
    base_lps: float | None = _f(None, "Base demand", "Network", "L/s", blank="by population", ge=-10_000, le=10_000,
                                description="The average draw, entered (an EPANET file's demand); blank: the population's share of the "
                                            "average day's flow. A negative demand is an inflow")
    pattern: str | None = _id(None, "Pattern", blank="the default")

    _ids = field_validator("node", "pattern", mode="before")(_as_id)


class DemandRow(BaseModel):
    """A further demand at a junction, by a pattern of its own (EPANET's demand categories)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    node: str = _id("2", "Node", "Demand")
    base_lps: float = _f(1.0, "Base demand", "Demand", "L/s", ge=-10_000, le=10_000)
    pattern: str | None = _id(None, "Pattern", "Demand", blank="the default")

    _ids = field_validator("node", "pattern", mode="before")(_as_id)


class SimPipeRow(PipeRow):
    """A pipe between two nodes, open, closed or with a check valve."""

    status: LinkStatus = _f("open", "Status", "Network", labels=STATUS_LABELS,
                            description="At the start; a check valve lets the water flow from the first node to the second only")


class PumpRow(BaseModel):
    """A pump lifting water from one node to another on a curve."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    pump_id: str = _id("P1", "Pump", "Pumps")
    from_node: str = _id("20", "From", "Pumps")
    to_node: str = _id("21", "To", "Pumps")
    curve: str = _id("C1", "Curve", "Pumps")
    speed: float = _f(1.0, "Relative speed", "Pumps", gt=0, le=2, description="Of its rated speed, on which its curve is given")
    status: PumpStatus = _f("open", "At the start", "Pumps", labels=PUMP_LABELS)
    efficiency_pct: float | None = _f(None, "Efficiency", "Pumps", "%", blank="the pumps'", ge=1, le=100,
                                      description="Wire to water, for its power and energy")

    _ids = field_validator("pump_id", "from_node", "to_node", "curve", mode="before")(_as_id)


class CurveRow(BaseModel):
    """A point of a pump's curve at its rated speed: the rows of a curve in order of their flows."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    curve: str = _id("C1", "Curve", "Pumps")
    flow_lps: float = _f(30.0, "Flow", "Pumps", "L/s", ge=0, le=100_000)
    head_m: float = _f(42.0, "Head", "Pumps", "m", ge=0, le=2000)

    _ids = field_validator("curve", mode="before")(_as_id)


class ValveRow(BaseModel):
    """A valve between two junctions."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    valve_id: str = _id("V1", "Valve", "Valves")
    from_node: str = _id("2", "From", "Valves")
    to_node: str = _id("3", "To", "Valves")
    kind: ValveKind = _f("prv", "Kind", "Valves", labels=VALVE_LABELS)
    diameter_mm: float = _f(150.0, "Diameter", "Valves", "mm", ge=15, le=2200)
    setting: float = _f(20.0, "Setting", "Valves", ge=0, le=100_000,
                        description="A PRV's or PSV's pressure head held, m; an FCV's flow, L/s; a TCV's loss coefficient K")
    minor_k: float = _f(0.0, "Loss coefficient open", "Valves", ge=0, le=1000, description="K when fully open: h = K V^2 / 2g")
    status: ValveStatus = _f("active", "At the start", "Valves", labels=VALVE_STATUS_LABELS)

    _ids = field_validator("valve_id", "from_node", "to_node", mode="before")(_as_id)


class PatternRow(BaseModel):
    """A period's multiplier of a pattern: the rows of a pattern in order of its periods."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    pattern: str = _id("DAY", "Pattern", "Demand")
    multiplier: float = _f(1.0, "Multiplier", "Demand", ge=0, le=100)

    _ids = field_validator("pattern", mode="before")(_as_id)


class ControlRow(BaseModel):
    """A link opened, closed or set when a level is reached or at a time."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    link: str = _id("P1", "Link", "Controls")
    action: Action = _f("open", "Action", "Controls", labels=ACTION_LABELS)
    setting: float | None = _f(None, "Setting", "Controls", blank="none", ge=0, le=100_000,
                               description="For Set: a pump's relative speed, or a valve's setting in its units (m, L/s or K)")
    when: When = _f("below", "When", "Controls", labels=WHEN_LABELS)
    node: str | None = _id(None, "Node", "Controls", blank="none")
    value: float = _f(1.5, "Value", "Controls", ge=0, le=10_000,
                      description="A tank's level above its floor or a junction's pressure head, m; or the time, hours")

    _ids = field_validator("link", "node", mode="before")(_as_id)


_JUNCTIONS = ((2, 589.0, 600), (3, 588.0, 900), (4, 585.5, 1100), (5, 587.0, 1000), (6, 585.0, 1400), (7, 583.0, 1200), (8, 584.5, 900),
              (9, 582.5, 1300), (10, 580.0, 1000), (11, 588.5, 600))
_PIPES = ((1, 2, 1500, 300), (2, 3, 450, 250), (3, 4, 400, 200), (2, 5, 380, 250), (3, 6, 380, 150), (4, 7, 380, 150), (5, 6, 450, 150),
          (6, 7, 400, 150), (5, 8, 350, 200), (6, 9, 350, 150), (7, 10, 350, 150), (8, 9, 450, 150), (9, 10, 400, 150), (10, 11, 600, 150))
_DAY = (0.30, 0.25, 0.25, 0.30, 0.55, 1.30, 2.10, 2.30, 1.95, 1.40, 1.05, 0.95, 0.90, 0.85, 0.80, 0.85, 1.00, 1.30, 1.70, 1.45, 1.00,
        0.65, 0.45, 0.35)


class SimulationInput(BaseModel):
    """Everything the simulation reads. Levels and lengths in metres, diameters in millimetres, flows in litres a second."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("Sahyadri Nagar zone 1", "Network", "Scheme", min_length=1, max_length=40)
    first_year: int = _f(2028, "First year of the scheme", "Scheme", year=True, ge=1900, le=2200)
    design_year: int = _f(2058, "Design year", "Scheme", year=True, ge=1900, le=2200,
                          description="The year of the populations and demands: Table 2.1 gives the distribution system 30 years")
    town_population: int = _f(187_926, "Population of the town", "Scheme", ge=1, le=100_000_000,
                              description="In the design year, for the least size of a pipe: 100 mm in a town of up to 50,000, 150 mm above")
    rate_lpcd: float = _f(161.9, "Demand per head", "Demand", "lpcd", gt=0, le=1000,
                          description="The average day's demand on the resident population, the losses included: the water demand's figure "
                                      "for the design year")
    default_pattern: str | None = _id("DAY", "Default pattern", "Demand", blank="none: a steady demand")
    duration_h: float = _f(24.0, "Duration", "Times", "h", ge=1, le=168)
    step_min: float = _f(60.0, "Hydraulic step", "Times", "min", ge=1, le=1440,
                         description="The results are given at each; shortened to the patterns' periods, a tank filling or emptying and a "
                                     "control")
    pattern_step_min: float = _f(60.0, "Pattern step", "Times", "min", ge=1, le=1440, description="Each multiplier of a pattern holds this long")
    start_clock_h: float = _f(0.0, "Start at", "Times", "h", ge=0, lt=24,
                              description="The time of day the simulation starts, hours after midnight; the patterns start with it")
    storeys: int = _f(2, "Storeys served", "Limits", ge=1, le=3, description="For the least residual head: 7, 12 or 17 m for 1, 2 or 3 storeys")
    residual_m: float | None = _f(None, "Residual head", "Limits", "m", blank="by storeys", ge=0, le=100,
                                  description="The least at every junction at every time")
    v_max: float = _f(cpheeo.V_MAX, "Most velocity", "Limits", "m/s", ge=0.3, le=6,
                      description="In any pipe at any time; 3.0 m/s as commonly taken for a lined pressure pipe")
    material: Material = _f("di_cml", "Pipe material", "Network", labels=MATERIAL_LABELS)
    c_value: float | None = _f(None, "Hazen-Williams C", "Network", blank="by material", ge=40, le=160,
                               description="For every pipe without a C of its own")
    efficiency_pct: float = _f(75.0, "Pumps' efficiency", "Pumps", "%", ge=1, le=100,
                               description="Wire to water, for each pump without its own: EPANET's default 75%")
    imported: str | None = _f(None, "Imported from", "Network", blank="entered here", max_length=600,
                              description="The file the network was taken from and what the import left out; the sheet repeats it")
    sources: list[SourceRow] = _f([SourceRow(node="20", level_m=572.0)], "Reservoirs", "Network", min_length=0, max_length=MOST_SOURCES,
                                  description="Each reservoir held at its level: a sump, a lake, or a service reservoir whose level is "
                                              "taken as fixed")
    tanks: list[TankRow] = _f([TankRow()], "Tanks", "Network", min_length=0, max_length=MOST_SOURCES,
                              description="Each service reservoir whose water rises and falls, taken as a cylinder")
    junctions: list[JunctionRow] = _f([JunctionRow(node=str(n), ground_m=z, population=p) for n, z, p in _JUNCTIONS]
                                      + [JunctionRow(node="21", ground_m=574.0, population=0)], "Junctions", "Network", min_length=1,
                                      max_length=MOST_JUNCTIONS,
                                      description="Each node where water is drawn or pipes meet: its ground level, the population it serves, "
                                                  "or its base demand entered, and its pattern")
    demands: list[DemandRow] = _f([], "Further demands", "Demand", min_length=0, max_length=MOST_DEMANDS,
                                  description="More demands at a junction, each by its own pattern, beside its own (EPANET's categories)")
    pipes: list[SimPipeRow] = _f([SimPipeRow(from_node=str(a), to_node=str(b), length_m=L, nominal_mm=d) for a, b, L, d in _PIPES]
                                 + [SimPipeRow(pipe_id="RM", from_node="21", to_node="1", length_m=1800.0, nominal_mm=250)], "Pipes",
                                 "Network", min_length=1, max_length=MOST_PIPES,
                                 description="Each pipe between two nodes: its length, diameters, C (blank: the network's) and status")
    pumps: list[PumpRow] = _f([PumpRow(), PumpRow(pump_id="P2", status="closed")], "Pumps", "Pumps", min_length=0, max_length=MOST_PUMPS,
                              description="Each pump, the nodes it lifts from and to, its curve and its speed")
    curves: list[CurveRow] = _f([CurveRow(flow_lps=0.0, head_m=52.0), CurveRow(), CurveRow(flow_lps=45.0, head_m=30.0)], "Curves", "Pumps",
                                min_length=0, max_length=MOST_CURVE_POINTS,
                                description="Each pump curve's points, flow and head, in order: one point, three from nought flow, or more")
    valves: list[ValveRow] = _f([], "Valves", "Valves", min_length=0, max_length=MOST_VALVES,
                                description="Each valve between two junctions: a PRV or PSV holds a pressure head, an FCV a flow, a TCV "
                                            "throttles")
    patterns: list[PatternRow] = _f([PatternRow(multiplier=x) for x in _DAY], "Patterns", "Demand", min_length=0,
                                    max_length=MOST_PATTERN_ROWS,
                                    description="Each pattern's multipliers in order, one for each pattern step; a pattern repeats")
    controls: list[ControlRow] = _f([ControlRow(node="1"), ControlRow(action="closed", when="above", node="1", value=4.5)], "Controls",
                                    "Controls", min_length=0, max_length=MOST_CONTROLS,
                                    description="Each link opened, closed or set by a tank's level, a junction's pressure head or a time")
    coordinates: list[CoordRow] = _f([], "Coordinates", "Map", min_length=0, max_length=MOST_SOURCES * 2 + MOST_JUNCTIONS, report=False,
                                     description="Where each node lies, for the EPANET file only")

    @model_validator(mode="after")
    def _consistent(self) -> SimulationInput:
        if self.design_year <= self.first_year:
            raise ValueError("The design year must come after the first year of the scheme.")
        if not self.sources and not self.tanks:
            raise ValueError("Enter a reservoir or a tank to feed the network.")
        if len(self.sources) + len(self.tanks) > MOST_SOURCES:
            raise ValueError(f"The network has {len(self.sources) + len(self.tanks)} reservoirs and tanks: the simulation takes at most "
                             f"{MOST_SOURCES}.")
        if self.step_min > self.pattern_step_min:
            raise ValueError("The hydraulic step must be no longer than the pattern step, as EPANET takes it.")
        nodes = [s.node for s in self.sources] + [t.node for t in self.tanks] + [j.node for j in self.junctions]
        _unique(nodes, "node", "name each reservoir, tank and junction apart")
        kinds = {**{s.node: "reservoir" for s in self.sources}, **{t.node: "tank" for t in self.tanks},
                 **{j.node: "junction" for j in self.junctions}}
        for t in self.tanks:
            if not t.least_m < t.most_m:
                raise ValueError(f"Tank {t.node}: its least level must be below its full level.")
            if not t.least_m <= t.start_m <= t.most_m:
                raise ValueError(f"Tank {t.node}: its start level must lie between its least and full levels.")
        pipe_ids = pipe_labels(self.pipes)
        links = pipe_ids + [p.pump_id for p in self.pumps] + [v.valve_id for v in self.valves]
        _unique(links, "link", "give each pipe, pump and valve an ID of its own (a pipe left blank takes its row's number)")
        ends = [(f"Pipe {i}", p.from_node, p.to_node) for i, p in zip(pipe_ids, self.pipes, strict=True)]
        ends += [(f"Pump {p.pump_id}", p.from_node, p.to_node) for p in self.pumps]
        ends += [(f"Valve {v.valve_id}", v.from_node, v.to_node) for v in self.valves]
        for what, a, b in ends:
            if a == b:
                raise ValueError(f"{what} runs from node {a} to itself.")
            for end in (a, b):
                if end not in kinds:
                    raise ValueError(f"{what} joins node {end}, which is none of the reservoirs, tanks and junctions.")
        for v in self.valves:
            if v.kind != "tcv" and (kinds[v.from_node] != "junction" or kinds[v.to_node] != "junction"):
                raise ValueError(f"Valve {v.valve_id}: a {VALVE_NAMES[v.kind]} must join two junctions, as EPANET takes it, not a "
                                 "reservoir or tank: put a short pipe between.")
        curves = curve_points(self)
        for p in self.pumps:
            if p.curve not in curves:
                raise ValueError(f"Pump {p.pump_id} follows curve {p.curve}, which is not among the curves.")
        for cid, pts in curves.items():
            try:
                ep.pump_curve([(q / 1000.0, h) for q, h in pts])
            except ep.CurveRefused as exc:
                raise ValueError(f"Curve {cid}: {exc}.") from None
        patterns = pattern_values(self)
        named = [(f"junction {j.node}", j.pattern) for j in self.junctions] + [(f"a further demand at {d.node}", d.pattern)
                                                                                 for d in self.demands]
        named.append(("the default pattern", self.default_pattern))
        for what, pid in named:
            if pid is not None and pid not in patterns:
                raise ValueError(f"The pattern of {what}, {pid}, is not among the patterns.")
        for d in self.demands:
            if kinds.get(d.node) != "junction":
                raise ValueError(f"A further demand is entered at node {d.node}, which is not a junction.")
        link_kind = {**{i: "pipe" for i in pipe_ids}, **{p.pump_id: "pump" for p in self.pumps},
                     **{v.valve_id: "valve" for v in self.valves}}
        for n, c in enumerate(self.controls, 1):
            kind = link_kind.get(c.link)
            if kind is None:
                raise ValueError(f"Control {n} works link {c.link}, which is none of the pipes, pumps and valves.")
            if c.action == "set" and (kind == "pipe" or c.setting is None):
                raise ValueError(f"Control {n}: Set takes a setting, and works a pump or a valve only.")
            if c.when in ("below", "above"):
                if c.node is None or kinds.get(c.node) not in ("tank", "junction"):
                    raise ValueError(f"Control {n}: a level is a tank's or a junction's: enter the node.")
            elif c.when == "clock" and c.value >= 24:
                raise ValueError(f"Control {n}: a time of day is under 24 hours.")
        index = {n: i for i, n in enumerate(nodes)}
        edges = [(index[a], index[b]) for _, a, b in ends]
        fixed = set(range(len(self.sources) + len(self.tanks)))
        lost = nw.unconnected(len(nodes), edges, fixed)
        if lost:
            names = [nodes[i] for i in lost]
            raise ValueError(f"{_cap(_things('node', names))} {'reaches' if len(names) == 1 else 'reach'} no reservoir or tank: join "
                             f"{'it' if len(names) == 1 else 'them'} to the network.")
        faults = ep.valve_faults(_valve_model(self, index), [f"valve {v.valve_id}" for v in self.valves])
        if faults:
            raise ValueError("The valves are placed as EPANET refuses: " + "; ".join(faults) + ".")
        periods = math.ceil(self.duration_h * 60.0 / self.step_min - 1e-9)
        if periods > MOST_PERIODS:
            raise ValueError(f"The simulation takes {periods:,} steps, beyond the {MOST_PERIODS:,} allowed: lengthen the hydraulic step or "
                             "shorten the duration.")
        work = (nw.envelope_work(len(nodes), edges, fixed) + 20 * len(edges)) * (periods + 1)
        if work > MOST_WORK:
            raise ValueError(f"The simulation is too long for the network to run here: some {work / 1e6:,.0f} million operations, "
                             f"beyond the {MOST_WORK / 1e6:,.0f} million allowed. Shorten the duration, lengthen the step, or divide the "
                             "network into zones.")
        return self


def _unique(ids: list[str], word: str, advice: str) -> None:
    seen: set[str] = set()
    again: set[str] = set()
    for i in ids:
        (again if i in seen else seen).add(i)
    twice = sorted(again, key=_id_key)
    if twice:
        raise ValueError(f"{_cap(_things(word, twice))} {'is' if len(twice) == 1 else 'are'} entered more than once: {advice}.")


def pipe_labels(pipes: list[SimPipeRow]) -> list[str]:
    """Each pipe's name: its ID, or its row's number where it has none."""
    return [p.pipe_id or str(k) for k, p in enumerate(pipes, 1)]


def curve_points(inp: SimulationInput) -> dict[str, list[tuple[float, float]]]:
    """Each curve's points (L/s, m), in the order of its rows."""
    out: dict[str, list[tuple[float, float]]] = {}
    for r in inp.curves:
        out.setdefault(r.curve, []).append((r.flow_lps, r.head_m))
    return out


def pattern_values(inp: SimulationInput) -> dict[str, list[float]]:
    """Each pattern's multipliers, in the order of its rows."""
    out: dict[str, list[float]] = {}
    for r in inp.patterns:
        out.setdefault(r.pattern, []).append(r.multiplier)
    return out


def _valve_model(inp: SimulationInput, index: dict[str, int]) -> ep.Model:
    """The valves alone, for EPANET's rules of where they may go."""
    fixed = {index[s.node]: s.level_m for s in inp.sources}
    tanks = [ep.Tank(index[t.node], t.floor_m, t.least_m, t.most_m, t.start_m, 1.0) for t in inp.tanks]
    links = [ep.Link(index[v.from_node], index[v.to_node], v.kind, diameter=v.diameter_mm / 1000.0) for v in inp.valves]
    return ep.Model(len(index), [0.0] * len(index), fixed, tanks, links, [], [])


def network_c(inp: SimulationInput) -> float:
    return cpheeo.PIPES[inp.material][1] if inp.c_value is None else inp.c_value


def _bore(p: PipeRow) -> float:
    return p.nominal_mm if p.internal_mm is None else p.internal_mm


def base_demands(inp: SimulationInput) -> tuple[int, float, list[float]]:
    """The population drawing by population, its average flow (L/s) and each junction's base demand (L/s): the demand entered, or its
    population's share of the average day's flow, P r / 86 400 (interpretation 325)."""
    pop = sum(j.population for j in inp.junctions if j.base_lps is None)
    q_avg = pop * inp.rate_lpcd / 86_400.0
    bases = [float(j.base_lps) if j.base_lps is not None else j.population * inp.rate_lpcd / 86_400.0 for j in inp.junctions]
    return pop, q_avg, bases


def build(inp: SimulationInput) -> tuple[ep.Model, list[str], list[str]]:
    """The kernel's model of the network: its nodes the reservoirs, tanks and junctions in that order, its links the pipes, pumps and
    valves; with the nodes' and links' names."""
    nodes = [s.node for s in inp.sources] + [t.node for t in inp.tanks] + [j.node for j in inp.junctions]
    index = {n: i for i, n in enumerate(nodes)}
    elevation = [s.level_m for s in inp.sources] + [t.floor_m for t in inp.tanks] + [j.ground_m for j in inp.junctions]
    tanks = [ep.Tank(index[t.node], t.floor_m, t.least_m, t.most_m, t.start_m, math.pi * t.diameter_m ** 2 / 4.0) for t in inp.tanks]
    c_net = network_c(inp)
    links: list[ep.Link] = []
    for p in inp.pipes:
        d = _bore(p) / 1000.0
        links.append(ep.Link(index[p.from_node], index[p.to_node], "cv" if p.status == "cv" else "pipe",
                             law=nw.hazen_williams_law(p.length_m, d, c_net if p.c is None else p.c), diameter=d,
                             closed=p.status == "closed"))
    curves = {cid: ep.pump_curve([(q / 1000.0, h) for q, h in pts]) for cid, pts in curve_points(inp).items()}
    for pu in inp.pumps:
        eff = (inp.efficiency_pct if pu.efficiency_pct is None else pu.efficiency_pct) / 100.0
        links.append(ep.Link(index[pu.from_node], index[pu.to_node], "pump", curve=curves[pu.curve], efficiency=eff,
                             closed=pu.status == "closed", setting=pu.speed))
    for v in inp.valves:
        setting = v.setting / 1000.0 if v.kind == "fcv" else v.setting
        links.append(ep.Link(index[v.from_node], index[v.to_node], v.kind, diameter=v.diameter_mm / 1000.0, minor=v.minor_k,
                             closed=v.status == "closed", setting=setting if v.status == "active" else None))
    pats = pattern_values(inp)
    order = list(pats)
    _, _, bases = base_demands(inp)
    demands = []
    for j, q in zip(inp.junctions, bases, strict=True):
        pid = j.pattern or inp.default_pattern
        if q:
            demands.append(ep.Demand(index[j.node], q / 1000.0, order.index(pid) if pid else None))
    for d in inp.demands:
        pid = d.pattern or inp.default_pattern
        demands.append(ep.Demand(index[d.node], d.base_lps / 1000.0, order.index(pid) if pid else None))
    link_ids = pipe_labels(inp.pipes) + [p.pump_id for p in inp.pumps] + [v.valve_id for v in inp.valves]
    link_at = {lid: k for k, lid in enumerate(link_ids)}
    speed = {p.pump_id: p.speed for p in inp.pumps}
    controls = []
    for c in inp.controls:
        k = link_at[c.link]
        kind = links[k].kind
        if c.action == "closed":
            status, setting = ep.CLOSED, (0.0 if kind == "pump" else None)
        elif c.action == "open":
            status, setting = ep.OPEN, (speed[c.link] if kind == "pump" else None)
        elif kind == "pump":
            setting = float(c.setting)  # type: ignore[arg-type]
            status = ep.OPEN if setting > 0 else ep.CLOSED
        else:
            status, setting = ep.ACTIVE, float(c.setting) / (1000.0 if kind == "fcv" else 1.0)  # type: ignore[arg-type]
        if c.when in ("below", "above"):
            node = index[c.node]  # type: ignore[index]
            controls.append(ep.Control(k, status, setting, c.when, node, elevation[node] + c.value))
        elif c.when == "time":
            controls.append(ep.Control(k, status, setting, "timer", time=int(round(c.value * 3600.0))))
        else:
            controls.append(ep.Control(k, status, setting, "clock", time=int(round(c.value * 3600.0)) % DAY))
    model = ep.Model(len(nodes), elevation, {index[s.node]: s.level_m for s in inp.sources}, tanks, links, demands,
                     [pats[p] for p in order], controls, int(round(inp.duration_h * 3600.0)), int(round(inp.step_min * 60.0)),
                     int(round(inp.pattern_step_min * 60.0)), int(round(inp.start_clock_h * 3600.0)) % DAY)
    return model, nodes, link_ids


def _hour_ticks(hours: float) -> list[float]:
    """Ticks for the hours of the simulation, from nought: every 1, 2, 3, 6, 12 or 24 hours, no more than eight intervals."""
    step = next(s for s in (1, 2, 3, 6, 12, 24) if hours / s <= 8 + 1e-9)
    return [float(i * step) for i in range(math.ceil(hours / step - 1e-9) + 1)]


def _stepped(times: list[float], values: list[float]) -> list[list[float]]:
    """A quantity that holds from one time to the next, as a stepped line."""
    pts: list[list[float]] = []
    for k, (t, v) in enumerate(zip(times, values, strict=True)):
        pts.append([round(t, 4), round(v, 4)])
        if k + 1 < len(times):
            pts.append([round(times[k + 1], 4), round(v, 4)])
    return pts


def design_network_simulation(inp: SimulationInput) -> dict[str, Any]:
    sheet = CalcSheet()
    model, nodes, link_ids = build(inp)
    n_s, n_t, n_j = len(inp.sources), len(inp.tanks), len(inp.junctions)
    n_p, n_pu = len(inp.pipes), len(inp.pumps)
    j0 = n_s + n_t  # the first junction's node
    t0, t = inp.first_year, inp.design_year

    # Scheme
    sheet.section("Scheme")
    sheet.step("Input", "First year of the scheme, and the design year", "t_0, t", "", f"{t0}, {t}", "")
    component, period = cpheeo.DESIGN_PERIODS["distribution"]
    sheet.step(f"{REF}, Table 2.1", "Component designed for", "", "", component, "")
    sheet.check("design_period", f"{REF}, Table 2.1", "Design period not less than Table 2.1's", "t - t_0", t - t0, ">=", "Table 2.1", period,
                "years", 0, ratio=False)
    sheet.step("Input", "Reservoirs, tanks, junctions and pipes", "", "", f"{n_s}, {n_t}, {n_j} and {n_p}", "")
    if n_pu or inp.valves:
        sheet.step("Input", "Pumps and valves", "", "", f"{n_pu} and {len(inp.valves)}", "")
    loops = len(model.links) - len(nodes) + 1
    sheet.step("Interpretation 324", "Loops in the network", "n_l = n_links - n_nodes + 1", f"{len(model.links)} - {len(nodes)} + 1", loops,
               "", 0)

    # Demand (interpretation 325)
    sheet.section("Demand")
    pop, q_avg, bases = base_demands(inp)
    if pop > 0:
        sheet.step("Input", f"Population served in {t}", "P = sum P_i", "", pop, "persons", 0)
        sheet.step("Input", "Demand per head, the losses included", "r", "", inp.rate_lpcd, "lpcd", 1)
        sheet.step("Interpretation 325", "Average flow drawn by population", "Q_a = P r / 86 400", f"{pop} x {inp.rate_lpcd:g} / 86 400",
                   q_avg, "L/s", 2)
    entered = [q for j, q in zip(inp.junctions, bases, strict=True) if j.base_lps is not None]
    if entered:
        sheet.step("Input", f"Base demands entered at {len(entered)} junction{'s' if len(entered) != 1 else ''}, together", "sum q_e", "",
                   sum(entered), "L/s", 2)
    if inp.demands:
        sheet.step("Input", f"Further demands, {len(inp.demands)}, together", "sum q_d", "", sum(d.base_lps for d in inp.demands), "L/s", 2)
    pats = pattern_values(inp)
    for pid, vals in pats.items():
        sheet.step("Input", f"Pattern {pid}: {len(vals)} period{'s' if len(vals) != 1 else ''} of {inp.pattern_step_min:g} min, its mean and "
                   "greatest multiplier", "", "", f"{sum(vals) / len(vals):.3f} and {max(vals):.2f}", "")
    if inp.default_pattern:
        sheet.step("Input", "The default pattern, for a demand without its own", "", "", inp.default_pattern, "")
    kp = cpheeo.peak_factor(pop) if pop > 0 else None
    if kp is not None:
        sheet.step(REF, f"Peak factor for {pop} persons, to compare with the patterns", "k", "", kp, "", 2)

    # The simulation (interpretation 324)
    sheet.section("Simulation")
    sheet.step("Input", "Duration, hydraulic step and pattern step", "", "",
               f"{inp.duration_h:g} h, {inp.step_min:g} min and {inp.pattern_step_min:g} min", "")
    if model.start_clock:
        sheet.step("Input", "Starting at the time of day", "", "", day_clock(model.start_clock), "")
    c_net = network_c(inp)
    own = [p for p in inp.pipes if p.c is not None]
    if len(own) < n_p:
        rest = ", the pipes without their own" if own else ""
        if inp.c_value is None:
            sheet.step(REF, f"Hazen-Williams C, by the material{rest}", "C", "", c_net, "", 0)
        else:
            sheet.step("Input", f"Hazen-Williams C{rest}", "C", "", c_net, "", 0)
    sim = ep.simulate(model)
    if not sim.settled:
        return _stopped(sheet, f"The network did not settle {clock(sim.stopped_at or 0)} into the simulation: look for a pump whose curve "
                               "cannot meet the heads, a valve working against another, or a pipe far longer or smaller than the rest.")
    inst = sim.instants
    times = [i.time for i in inst]
    steps = [b - a for a, b in zip(times, times[1:], strict=False)] + [0]  # each instant holds until the next
    sheet.step("Interpretation 324", "The network settled at each time by EPANET's method, with its links' states and controls", "", "",
               f"{len(inst)} times, at most {max(i.iterations for i in inst)} trials", "")
    demand_total = [sum(i.demand) for i in inst]  # m3/s: reservoirs and tanks draw nothing
    pumped = [sum(abs(i.flows[k]) for k in range(n_p, n_p + n_pu) if i.status[k] > ep.CLOSED) for i in inst]
    volume = sum(q * s_ for q, s_ in zip(demand_total, steps, strict=True))
    sheet.step("Interpretation 325", f"Water drawn over the {clock(model.duration)} h simulated", "V_d = sum Q dt", "", volume, "m3", 1)

    # Junctions (interpretation 329): one pass over the times
    sheet.section("Junctions")
    ground = [j.ground_m for j in inp.junctions]
    least = [math.inf] * n_j
    when_least = [0] * n_j
    most = [-math.inf] * n_j
    cut_hours = [0.0] * n_j
    low_at: list[tuple[float, int] | None] = []  # the least residual head at each time and its junction
    for i, s_ in zip(inst, steps, strict=True):
        cut, dropped, h = set(i.cut), set(i.dropped), i.heads
        best: tuple[float, int] | None = None
        for m in range(n_j):
            node = j0 + m
            if node in cut:
                if node in dropped:
                    cut_hours[m] += s_ / 3600.0
                continue
            pm = h[node] - ground[m]
            if pm < least[m] - 1e-12:
                least[m], when_least[m] = pm, i.time
            if pm > most[m]:
                most[m] = pm
            if best is None or pm < best[0]:
                best = (pm, m)
        low_at.append(best)
    reached = [m for m in range(n_j) if least[m] < math.inf]
    rows = [[j.node, j.ground_m, bases[m], least[m] if m in reached else None, clock(when_least[m]) if m in reached else "cut off",
             most[m] if m in reached else None, cut_hours[m]] for m, j in enumerate(inp.junctions)]
    sheet.table("Interpretation 329", "Junctions through the simulation: the base demand, the least residual head p = H - z and when, the "
                                      "greatest, and the hours cut off from every reservoir and tank while drawing water",
                [("Node", "", 0), ("Ground", "m", 2), ("Base demand", "L/s", 3), ("Least residual head", "m", 2), ("At", "h", 0),
                 ("Greatest residual head", "m", 2), ("Hours cut off", "h", 2)], rows)
    if inp.residual_m is None:
        p_req = cpheeo.residual_head(inp.storeys)
        sheet.step(REF, f"Least residual head, {inp.storeys} storey{'s' if inp.storeys > 1 else ''}", "p_r", "", p_req, "m", 1)
    else:
        p_req = inp.residual_m
        sheet.step("Input", "Least residual head", "p_r", "", p_req, "m", 1)
    if not reached:
        return _stopped(sheet, "Every junction is cut off from every reservoir and tank throughout: open the links that feed them.")
    lo = min(reached, key=lambda m: (least[m], m))
    hi = max(reached, key=lambda m: (most[m], -m))
    crit = inp.junctions[lo].node
    sheet.check("residual", "Interpretation 329", f"Least residual head at any time, at junction {crit} at {clock(when_least[lo])} h", "p_min",
                least[lo], ">=", "p_r", p_req, "m", 2, ratio=False)
    sheet.step("Interpretation 329", f"Greatest residual head at any time, at junction {inp.junctions[hi].node}", "p_max", "", most[hi], "m", 2)
    cut_total = sum(s_ for i, s_ in zip(inst, steps, strict=True) if i.dropped) / 3600.0
    cut_nodes = [inp.junctions[m].node for m in range(n_j) if cut_hours[m] > 0]
    sheet.check("cut_off", "Interpretation 329", "Hours a junction drawing water is cut off from every reservoir and tank"
                + (f" ({_things('junction', cut_nodes)})" if cut_nodes else ""), "t_cut", cut_total, "<=", "none", 0.0, "h", 2, ratio=False)

    # Pipes
    sheet.section("Pipes")
    lab = link_ids[:n_p]
    bores = [_bore(p) / 1000.0 for p in inp.pipes]
    cs = [c_net if p.c is None else p.c for p in inp.pipes]
    q_most = [0.0] * n_p
    when_most = [0] * n_p
    for i in inst:
        f = i.flows
        for k in range(n_p):
            if abs(f[k]) > abs(q_most[k]) + 1e-15:
                q_most[k], when_most[k] = f[k], i.time
    v_most = [abs(q) / hydraulics.area(d) for q, d in zip(q_most, bores, strict=True)]
    loss_km = [abs(lk.law(q)[0]) / p.length_m * 1000.0 for lk, q, p in zip(model.links[:n_p], q_most, inp.pipes, strict=True)]  # type: ignore[misc]
    rows = [[lab[k], p.from_node, p.to_node, STATUS_LABELS[p.status], p.nominal_mm, _bore(p), cs[k], p.length_m, q_most[k] * 1000.0,
             v_most[k], clock(when_most[k]), loss_km[k]] for k, p in enumerate(inp.pipes)]
    sheet.table("Interpretation 324", "Pipes at their greatest flow: the flow from the first node to the second (negative the other way), "
                                      "its velocity and when, and the loss a kilometre then",
                [("Pipe", "", 0), ("From", "", 0), ("To", "", 0), ("Status", "", 0), ("Nominal", "mm", 0), ("Internal", "mm", 1), ("C", "", 0),
                 ("Length", "m", 0), ("Greatest flow", "L/s", 2), ("Velocity", "m/s", 2), ("At", "h", 0), ("Loss a km", "m/km", 2)], rows)
    kv = max(range(n_p), key=lambda k_: (v_most[k_], -k_))
    sheet.step("Input", "Most velocity", "V_max", "", inp.v_max, "m/s", 2)
    sheet.check("velocity", "Interpretation 329", f"Greatest velocity at any time, in pipe {lab[kv]} at {clock(when_most[kv])} h", "V",
                v_most[kv], "<=", "V_max", inp.v_max, "m/s", 2)
    d_least = least_size(inp.town_population)
    kd = min(range(n_p), key=lambda k_: (_bore(inp.pipes[k_]), k_))
    sheet.step(REF, f"Least size of a pipe in a town of {inp.town_population} persons", "d_min", "", d_least, "mm", 0)
    sheet.check("least_size", "Interpretation 329", f"Least bore, pipe {lab[kd]}", "d", _bore(inp.pipes[kd]), ">=", "d_min", d_least, "mm", 1,
                ratio=False)

    # Tanks (interpretation 327)
    touch: dict[int, list[tuple[int, float]]] = {tk.node: [] for tk in model.tanks}
    for k, lk in enumerate(model.links):
        if lk.b in touch:
            touch[lk.b].append((k, 1.0))
        if lk.a in touch:
            touch[lk.a].append((k, -1.0))
    tank_rows: list[dict[str, Any]] = []
    if inp.tanks:
        sheet.section("Tanks")
        rows = []
        for tk, row in zip(model.tanks, inp.tanks, strict=True):
            levels = [i.heads[tk.node] - tk.floor for i in inst]
            net_in = [sum(sign * i.flows[k] for k, sign in touch[tk.node]) for i in inst]
            empty = sum(s_ for lv, q, s_ in zip(levels, net_in, steps, strict=True) if lv <= tk.least + 1e-6 and q <= ep.QZERO) / 3600.0
            full = sum(s_ for lv, q, s_ in zip(levels, net_in, steps, strict=True) if lv >= tk.most - 1e-6 and q >= -ep.QZERO) / 3600.0
            into = sum(q * s_ for q, s_ in zip(net_in, steps, strict=True) if q > 0)
            out = -sum(q * s_ for q, s_ in zip(net_in, steps, strict=True) if q < 0)
            k_lo = min(range(len(inst)), key=lambda k_: (levels[k_], k_))
            k_hi = max(range(len(inst)), key=lambda k_: (levels[k_], -k_))
            sheet.step("Interpretation 327", f"Tank {row.node}: its area, and its volume between its least and full levels",
                       "A = pi D^2 / 4; V = A (h_full - h_least)", f"pi x {row.diameter_m:g}^2 / 4; A x ({row.most_m:g} - {row.least_m:g})",
                       f"{tk.area:.2f} m2; {tk.area * (tk.most - tk.least):.1f} m3", "")
            rows.append([row.node, row.floor_m, row.least_m, row.most_m, row.start_m, levels[k_lo], clock(times[k_lo]), levels[k_hi],
                         clock(times[k_hi]), levels[-1], into, out, empty, full])
            tank_rows.append({"node": row.node, "levels": [round(x, 9) for x in levels], "least": levels[k_lo], "greatest": levels[k_hi],
                              "end": levels[-1], "start": row.start_m, "into": into, "out": out, "empty_hours": empty, "full_hours": full,
                              "volume": tk.area * (tk.most - tk.least)})
        sheet.table("Interpretation 327", "Tanks through the simulation: the levels above the floor, the lowest and highest reached and when, "
                                          "the level at the end, the water taken in and let out, and the hours standing empty and full",
                    [("Tank", "", 0), ("Floor", "m", 2), ("Least", "m", 2), ("Full", "m", 2), ("Start", "m", 2), ("Lowest", "m", 2),
                     ("At", "h", 0), ("Highest", "m", 2), ("At", "h", 0), ("End", "m", 2), ("In", "m3", 1), ("Out", "m3", 1),
                     ("Hours empty", "h", 2), ("Hours full", "h", 2)], rows)
        for m, r in enumerate(tank_rows):
            sheet.check(f"tank_{m + 1}", "Interpretation 327", f"Hours tank {r['node']} stands empty, its outlets shut", "t_empty",
                        r["empty_hours"], "<=", "none", 0.0, "h", 2, ratio=False)

    # Pumps (interpretation 326)
    pump_rows: list[dict[str, Any]] = []
    if inp.pumps:
        sheet.section("Pumps")
        rows = []
        for m, pu in enumerate(inp.pumps):
            k = n_p + m
            lk = model.links[k]
            curve = lk.curve
            assert curve is not None
            on = [i.status[k] > ep.CLOSED for i in inst]
            starts = sum(1 for a, b in zip(on, on[1:], strict=False) if b and not a)
            xhead = sum(s_ for i, s_ in zip(inst, steps, strict=True) if i.status[k] == ep.XHEAD) / 3600.0
            flows = [abs(i.flows[k]) for i, o in zip(inst, on, strict=True) if o]
            heads = [i.heads[lk.b] - i.heads[lk.a] for i, o in zip(inst, on, strict=True) if o]
            beyond = max((abs(i.flows[k]) / ((i.settings[k] or 1.0) * curve.q_max) for i, o in zip(inst, on, strict=True) if o), default=0.0)
            pump_rows.append({"pump": pu.pump_id, "hours": sim.running[k], "starts": starts, "energy": sim.energy[k],
                              "least_flow": min(flows, default=0.0), "greatest_flow": max(flows, default=0.0),
                              "least_head": min(heads, default=0.0), "greatest_head": max(heads, default=0.0), "xhead_hours": xhead,
                              "beyond": beyond, "q_max": curve.q_max, "efficiency": lk.efficiency})
            rows.append([pu.pump_id, pu.from_node, pu.to_node, pu.curve, sim.running[k], starts, min(flows, default=0.0) * 1000.0,
                         max(flows, default=0.0) * 1000.0, min(heads, default=0.0), max(heads, default=0.0), lk.efficiency * 100.0,
                         sim.energy[k], xhead])
        sheet.table("Interpretation 326", "Pumps through the simulation: the hours running and the starts, the flows and heads while running, "
                                          "the efficiency, the energy (P = rho g Q H / eta), and the hours unable to lift the head asked",
                    [("Pump", "", 0), ("From", "", 0), ("To", "", 0), ("Curve", "", 0), ("Hours running", "h", 2), ("Starts", "", 0),
                     ("Least flow", "L/s", 2), ("Greatest flow", "L/s", 2), ("Least head", "m", 2), ("Greatest head", "m", 2),
                     ("Efficiency", "%", 0), ("Energy", "kWh", 1), ("Hours short of head", "h", 2)], rows)
        for m, r in enumerate(pump_rows):
            if r["hours"] <= 0 and r["xhead_hours"] <= 0:
                sheet.step("Interpretation 326", f"Pump {r['pump']} does not run in the simulation: it stands by", "", "", "standby", "")
                continue
            sheet.check(f"pump_curve_{m + 1}", "Interpretation 326", f"Greatest flow of pump {r['pump']} within its curve, a share of the "
                        "curve's last flow at its speed", "Q / Q_end", r["beyond"], "<=", "within", 1.0, "", 3, ratio=False)
            sheet.check(f"pump_head_{m + 1}", "Interpretation 326", f"Hours pump {r['pump']} cannot lift the head asked of it", "t_short",
                        r["xhead_hours"], "<=", "none", 0.0, "h", 2, ratio=False)
        energy = sum(r["energy"] for r in pump_rows)
        pumped_volume = sum(q * s_ for q, s_ in zip(pumped, steps, strict=True))
        sheet.step("Interpretation 326", "Energy of the pumps over the simulation", "E = sum P dt", "", energy, "kWh", 1)
        if pumped_volume > 0:
            sheet.step("Interpretation 326", "Energy for each million litres pumped", "E / V_p", f"{energy:.1f} / {pumped_volume / 1000:.3f}",
                       energy / (pumped_volume / 1000.0), "kWh/ML", 0)

    # Valves (interpretation 328)
    valve_rows: list[dict[str, Any]] = []
    if inp.valves:
        sheet.section("Valves")
        rows = []
        for m, v in enumerate(inp.valves):
            k = n_p + n_pu + m
            hours = {"active": 0.0, "open": 0.0, "closed": 0.0}
            for i, s_ in zip(inst, steps, strict=True):
                st = i.status[k]
                hours["closed" if st <= ep.CLOSED else "active" if st == ep.ACTIVE else "open"] += s_ / 3600.0
            q_v = max((abs(i.flows[k]) for i in inst), default=0.0)
            valve_rows.append({"valve": v.valve_id, **hours, "greatest_flow": q_v})
            rows.append([v.valve_id, VALVE_NAMES[v.kind], v.from_node, v.to_node, v.diameter_mm, v.setting, hours["active"], hours["open"],
                         hours["closed"], q_v * 1000.0])
        sheet.table("Interpretation 328", "Valves through the simulation: the hours active (holding its setting), fully open and closed, and "
                                          "the greatest flow",
                    [("Valve", "", 0), ("Kind", "", 0), ("From", "", 0), ("To", "", 0), ("Diameter", "mm", 0), ("Setting", "", 2),
                     ("Hours active", "h", 2), ("Hours open", "h", 2), ("Hours closed", "h", 2), ("Greatest flow", "L/s", 2)], rows)

    # The network time by time: every time, or past MOST_ROWS every second, third or fourth step
    sheet.section("Through the simulation")
    regular = [k for k, x in enumerate(times) if x % model.step == 0 or x == model.duration]
    stride = max(1, math.ceil(len(regular) / MOST_ROWS))
    shown = range(len(inst)) if stride == 1 else [k for k in regular if times[k] // model.step % stride == 0 or times[k] == model.duration]
    day_cols: list[tuple[str, str, int]] = [("Time", "h", 0), ("Clock", "", 0), ("Demand", "L/s", 2)]
    if inp.pumps:
        day_cols.append(("Pumped", "L/s", 2))
    shown_tanks = list(range(min(n_t, 4)))
    day_cols += [(f"Tank {inp.tanks[m].node}", "m", 2) for m in shown_tanks]
    day_cols += [("Least residual head", "m", 2), ("At junction", "", 0)]
    day = []
    for k in shown:
        i, best = inst[k], low_at[k]
        row: list[Any] = [clock(i.time), day_clock(i.time + model.start_clock), demand_total[k] * 1000.0]
        if inp.pumps:
            row.append(pumped[k] * 1000.0)
        row += [i.heads[model.tanks[m].node] - model.tanks[m].floor for m in shown_tanks]
        row += [best[0], inp.junctions[best[1]].node] if best else [None, "all cut off"]
        day.append(row)
    every = "at each time" if stride == 1 else f"every {stride * inp.step_min:g} min"
    sheet.table("Interpretation 324", f"The network {every}: the demand, the water pumped, the tanks' levels above their floors"
                                      + (f" (the first four of {n_t})" if n_t > 4 else "") + " and the least residual head", day_cols, day)

    # Events
    events = []
    for e in sim.events:
        what = _event(e, inp, model, link_ids)
        events.append([clock(e.time), day_clock(e.time + model.start_clock), what])
    if events:
        more = len(events) - MOST_EVENTS
        sheet.table("Interpretation 328", "What changed and when: the links that changed state or setting, with the control that changed "
                                          "them, and the tanks that filled or emptied"
                    + (f"; the first {MOST_EVENTS} of {len(events)}" if more > 0 else ""),
                    [("Time", "h", 0), ("Clock", "", 0), ("Event", "", 0)], events[:MOST_EVENTS])

    # Charts
    hours = [x / 3600.0 for x in times]
    end = round(hours[-1], 4)
    x_axis = {"label": "Time from the start", "unit": "h", "from_zero": True, "ticks": _hour_ticks(model.duration / 3600.0)}
    charts = []
    if inp.tanks:
        series: list[dict[str, Any]] = [{"name": f"Tank {r['node']}", "kind": "line", "slot": m + 1,
                                         "points": [[round(x, 4), round(lv, 4)] for x, lv in zip(hours, r["levels"], strict=True)]}
                                        for m, r in enumerate(tank_rows[:5])]
        if n_t == 1:
            tk = model.tanks[0]
            series[0].pop("slot")
            series[0]["ink"] = "strong"
            series += [{"name": "Least level", "kind": "line", "ink": "muted", "dashed": True, "points": [[0.0, tk.least], [end, tk.least]]},
                       {"name": "Full level", "kind": "line", "ink": "muted", "dashed": True, "points": [[0.0, tk.most], [end, tk.most]]}]
        charts.append({"id": "tanks", "title": f"Tanks' levels, {inp.mark}", "x": x_axis,
                       "y": {"label": "Level", "unit": "m", "from_zero": True}, "series": series,
                       "note": "Each tank's water above its floor at each time, straight between the times"
                               + (f"; the first five of {n_t} tanks" if n_t > 5 else "") + "."})
    flow_series: list[dict[str, Any]] = [{"name": "Demand", "kind": "line", "ink": "strong",
                                          "points": _stepped(hours, [q * 1000.0 for q in demand_total])}]
    if inp.pumps:
        flow_series.append({"name": "Pumped", "kind": "line", "slot": 1, "points": _stepped(hours, [q * 1000.0 for q in pumped])})
    charts.append({"id": "flows", "title": f"Demand{' and pumping' if inp.pumps else ''}, {inp.mark}", "x": x_axis,
                   "y": {"label": "Flow", "unit": "L/s", "from_zero": True}, "series": flow_series,
                   "note": "Each held from one time to the next: the demand by its patterns"
                           + (", and the pumps' flow as the heads change" if inp.pumps else "") + "."})
    least_line = [b[0] if b else 0.0 for b in low_at]
    charts.append({"id": "residual", "title": f"Least residual head, {inp.mark}", "x": x_axis,
                   "y": {"label": "Residual head", "unit": "m", "from_zero": False},
                   "series": [{"name": "Least at any junction", "kind": "line", "ink": "strong", "points": _stepped(hours, least_line)},
                              {"name": "Least needed", "kind": "line", "slot": 1, "dashed": True, "points": [[0.0, p_req], [end, p_req]]}],
                   "note": "The least residual head among the junctions not cut off at each time, held to the next time."})

    # Notes
    if inp.imported:
        sheet.flag("info", f"The network was imported: {inp.imported}. Check the levels, curves, patterns and controls against the designs "
                           "before adopting it.", "Interpretation 330")
    else:
        sheet.flag("info", "The ground levels, populations, pump curve and pattern of the worked example are illustrative: take them from the "
                           "survey, the zone's plan, the pump offered and the zone's metered demand before adopting the simulation.",
                   "Interpretation 325")
    if kp is not None:
        used = {j.pattern or inp.default_pattern for j in inp.junctions if j.base_lps is None and j.population > 0}
        peaks = [max(pats[p_]) for p_ in used if p_]
        if peaks and max(peaks) < kp - 1e-9:
            sheet.flag("info", f"The patterns peak at {max(peaks):.2f}, below the peak factor {kp:g} for {pop} persons: the distribution "
                               "network at the peak (WAT-030) governs the pipes' sizes; the simulation tests the storage, the pumps and the heads "
                               "through the day.", "Interpretation 325")
    short = [inp.junctions[m].node for m in reached if least[m] < p_req - 1e-9 * max(p_req, 1.0)]
    if short:
        sheet.flag("warning", f"{_cap(_things('junction', short))} {'falls' if len(short) == 1 else 'fall'} short of the {p_req:g} m residual "
                              "head at some time: the junctions' table gives when.")
    if cut_nodes:
        sheet.flag("warning", f"{_cap(_things('junction', cut_nodes))} {'is' if len(cut_nodes) == 1 else 'are'} cut off from every reservoir "
                              "and tank for a while, drawing nothing: a tank standing empty or a link closed upstream.")
    fast = [lab[k] for k in range(n_p) if v_most[k] > inp.v_max * (1 + 1e-9)]
    if fast:
        sheet.flag("warning", f"{_cap(_things('pipe', fast))} {'runs' if len(fast) == 1 else 'run'} faster than {inp.v_max:g} m/s at some time.")
    for r in tank_rows:
        if r["full_hours"] > 0 and inp.pumps:
            sheet.flag("warning", f"Tank {r['node']} stands full for {r['full_hours']:.2f} h, the water sent to it shut off: a control should "
                                  "stop the pumps filling it before it overflows.", "Interpretation 327")
        elif r["full_hours"] > 0:  # filled by gravity alone
            sheet.flag("info", f"Tank {r['node']} stands full for {r['full_hours']:.2f} h, the water sent to it shut off as a float valve "
                               "would shut it.", "Interpretation 327")
        if r["end"] < r["start"] - 0.01:
            sheet.flag("info", f"Tank {r['node']} ends {r['end']:.2f} m above its floor, below the {r['start']:.2f} m it started at: over "
                               "repeated days it may not recover; simulate longer to see.", "Interpretation 327")
    for r, v in zip(valve_rows, inp.valves, strict=True):
        if v.kind in ("prv", "psv") and v.status == "active" and r["active"] <= 0:
            sheet.flag("info", f"Valve {v.valve_id}, a {VALVE_NAMES[v.kind]}, is never active: its setting is never reached, and it stands "
                               f"{'open' if r['open'] > 0 else 'closed'} throughout.", "Interpretation 328")
    small = [lab[k] for k, p in enumerate(inp.pipes) if _bore(p) < d_least - 1e-9]
    if small:
        sheet.flag("warning", f"{_cap(_things('pipe', small))} {'is' if len(small) == 1 else 'are'} smaller than the least size of {d_least} mm "
                              "for the town.")

    checks = sheet.checks()
    key_results = [
        {"label": "Water drawn over the simulation", "sym": "V_d", "value": round(volume, 1), "unit": "m3", "dp": 0},
        {"label": f"Least residual head, junction {crit} at {clock(when_least[lo])} h", "sym": "p_min", "value": round(least[lo], 2),
         "unit": "m", "dp": 2},
        {"label": f"Greatest velocity, pipe {lab[kv]}", "sym": "V", "value": round(v_most[kv], 2), "unit": "m/s", "dp": 2},
    ]
    if tank_rows:
        t_lo = min(tank_rows, key=lambda r: r["least"])
        key_results.append({"label": f"Lowest level, tank {t_lo['node']}", "sym": "h_min", "value": round(t_lo["least"], 2), "unit": "m",
                            "dp": 2})
    if pump_rows:
        key_results.append({"label": "Energy of the pumps", "sym": "E", "value": round(sum(r["energy"] for r in pump_rows), 1), "unit": "kWh",
                            "dp": 0})
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if sheet.all_ok() else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c_ in checks if c_.ok), "checks_total": len(checks), "max_utilisation": None,
        "key_results": key_results,
        "data": {
            "population": pop, "average_flow": round(q_avg / 1000.0, 12), "bases": [round(q / 1000.0, 12) for q in bases],
            "peak_factor": kp, "loops": loops, "c": c_net, "times": times, "volume": round(volume, 9),
            "demand": [round(q, 12) for q in demand_total], "pumped": [round(q, 12) for q in pumped],
            "residual_required": p_req, "critical": crit, "least_residual": round(least[lo], 9), "least_residual_at": when_least[lo],
            "greatest_residual": round(most[hi], 9), "cut_hours": round(cut_total, 9),
            "junctions": [{"node": j.node, "least": round(least[m], 9) if m in reached else None, "at": when_least[m],
                           "greatest": round(most[m], 9) if m in reached else None, "cut_hours": round(cut_hours[m], 9)}
                          for m, j in enumerate(inp.junctions)],
            "pipes": [{"pipe": lab[k], "flow": round(q_most[k], 12), "velocity": round(v_most[k], 9), "at": when_most[k]} for k in range(n_p)],
            "fastest": lab[kv], "greatest_velocity": round(v_most[kv], 9), "least_size": d_least, "least_bore": _bore(inp.pipes[kd]),
            "tanks": tank_rows, "pumps": pump_rows, "valves": valve_rows, "events": len(events),
            "trials": max(i.iterations for i in inst),
        },
        "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": charts,
    }


def _setting(kind: str, value: float) -> str:
    """A link's setting in the units entered."""
    if kind == "fcv":
        return f"{value * 1000.0:g} L/s"
    if kind in ("prv", "psv"):
        return f"{value:g} m"
    if kind == "tcv":
        return f"K {value:g}"
    return f"{value:g} of its speed"


def _event(e: ep.Event, inp: SimulationInput, model: ep.Model, link_ids: list[str]) -> str:
    """An event in words."""
    if e.kind == "tank":
        return f"Tank {inp.tanks[e.index].node} {'full' if e.after == 1.0 else 'empty'}"
    lk = model.links[e.index]
    name = (f"{'Pump' if lk.kind == 'pump' else 'Pipe'} {link_ids[e.index]}" if lk.kind in ("pipe", "cv", "pump")
            else f"Valve {link_ids[e.index]} ({VALVE_NAMES[lk.kind]})")
    if e.kind == "setting":
        what = f"{name} set to {_setting(lk.kind, float(e.after))}" if e.after is not None else f"{name} fixed"
    elif e.after == ep.XHEAD:
        what = f"{name} shut: it cannot lift the head asked of it"
    elif e.after == ep.TEMPCLOSED:
        what = f"{name} shut for the while: a tank it joins full or empty"
    else:
        what = f"{name} {ep.STATE[int(e.after)]}"  # type: ignore[arg-type]
    if e.cause >= 0:
        c = inp.controls[e.cause]
        if c.when in ("below", "above"):
            level = f"tank {c.node}" if any(t.node == c.node for t in inp.tanks) else f"the pressure head at junction {c.node}"
            when = f"{level} at or {c.when} {c.value:g} m"
        else:
            when = f"{c.value:g} h from the start" if c.when == "time" else f"{day_clock(c.value * 3600.0)} of the day"
        what += f": control {e.cause + 1}, {when}"
    return what


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped", "stop_message": message,
        "checks_passed": 0, "checks_total": 0, "max_utilisation": None, "key_results": [],
        "data": {}, "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }
