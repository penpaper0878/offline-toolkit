"""EPANET's network file, the INP, read into a distribution network and written from one (WAT-040).

EPANET (US EPA) keeps a network as a text file in sections, [JUNCTIONS], [RESERVOIRS], [TANKS], [PIPES] and so on; a semicolon starts
a comment, the fields of a line are separated by blanks, and text in double quotes is one field. ``read_inp`` takes a file into the
inputs of the distribution network (engine 1.1.0), ``write_inp`` writes a network's inputs as a file EPANET opens.

Read (interpretations 281 to 284):

* the flows in the file's units (its UNITS, GPM where it gives none) are taken in L/s; its lengths and levels in feet with US flow
  units, else in metres; its diameters in inches with US flow units, else in millimetres;
* each junction draws its demand at the period of the greatest demand: each of its base demands by its pattern's multiplier at that
  period, and by the DEMAND MULTIPLIER; the periods are the simulation's, its start to its DURATION, a period each PATTERN TIMESTEP
  from the PATTERN START; an inflow, a negative demand, counts against the draws (interpretation 281);
* a tank is taken as a reservoir at its lowest water level, its elevation and its least level (interpretation 282);
* a pipe's diameter is its bore: its nominal diameter the bore to the millimetre, its internal diameter the bore where not a whole
  millimetre (interpretation 283);
* what the design cannot take (pumps, valves, check valves, a head loss other than Hazen-Williams, more items than it takes) is
  refused, naming them; what it does without (closed pipes, minor losses, emitters, controls and rules, the reservoirs' patterns) is
  left out, with a note; an item the design's limits refuse is named by its ID (interpretation 284).

Written (interpretation 285): the junctions with their draws at the peak in L/s, the reservoirs at their lowest water levels, the
pipes with their bores and C, one period, Hazen-Williams, and the nodes' coordinates: those of the map, a node without one placed by
its neighbours.

Pure: no framework imports.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ValidationError

from app.modules.water.domain import distribution as dn
from app.modules.water.domain import simulation as sm

# L/s in one unit of each of EPANET's flow units
FLOW_UNITS: dict[str, float] = {
    "CFS": 0.3048 ** 3 * 1000.0, "GPM": 3.785411784 / 60.0, "MGD": 3785.411784 / 86.4, "IMGD": 4546.09 / 86.4,
    "AFD": 43_560 * 0.3048 ** 3 * 1000.0 / 86_400.0, "LPS": 1.0, "LPM": 1.0 / 60.0, "MLD": 1e6 / 86_400.0, "CMH": 1000.0 / 3600.0,
    "CMD": 1000.0 / 86_400.0, "CMS": 1000.0,
}
US_UNITS = frozenset({"CFS", "GPM", "MGD", "IMGD", "AFD"})  # with these, feet and inches; with the rest, metres and millimetres
FOOT, INCH = 0.3048, 25.4  # m, mm
MOST_PERIODS = 100_000  # the periods searched for the greatest demand, the patterns' cycle at most
MOST_TEXT = 20_000_000  # characters: a file of the largest network the design takes runs to well under a megabyte
NOTE_LENGTH = 600  # the import note kept with the network, at most (the input's own limit)

HEADLOSS = {"H-W": "Hazen-Williams", "D-W": "Darcy-Weisbach", "C-M": "Chezy-Manning"}


class ImportRefused(ValueError):
    """The file cannot be taken as a distribution network: each message says what, naming the items."""

    def __init__(self, messages: list[str]):
        super().__init__(messages[0])
        self.messages = messages


# --- Reading the file ------------------------------------------------------------------------------------------------------------------

def tokens(line: str) -> list[str]:
    """A line's fields, as EPANET reads them: the line cut at a semicolon, the fields separated by blanks, text from a double quote to
    the next one field."""
    line = line.split(";", 1)[0]
    out: list[str] = []
    i, n = 0, len(line)
    while i < n:
        if line[i].isspace():
            i += 1
        elif line[i] == '"':
            j = line.find('"', i + 1)
            j = n if j < 0 else j
            out.append(line[i + 1:j])
            i = j + 1
        else:
            j = i
            while j < n and not line[j].isspace():
                j += 1
            out.append(line[i:j])
            i = j
    return out


@dataclass
class _Line:
    no: int  # the line's number in the file
    fields: list[str]
    text: str  # as written, for a title


def sections(text: str) -> dict[str, list[_Line]]:
    """The file's lines with fields, by section (its name in capitals, without brackets), up to [END]. Lines before the first section
    are dropped, as EPANET drops them."""
    out: dict[str, list[_Line]] = {}
    current: list[_Line] | None = None
    for no, raw in enumerate(text.splitlines(), 1):
        f = tokens(raw)
        if not f:
            continue
        if f[0].startswith("["):
            name = f[0][1:].split("]", 1)[0].strip().upper()
            if name == "END":
                break
            current = out.setdefault(name, [])
            continue
        if current is not None:
            current.append(_Line(no, f, raw.strip()))
    return out


def _number(text: str) -> float | None:
    try:
        x = float(text)
    except ValueError:
        return None
    return x if math.isfinite(x) else None


def seconds(fields: list[str]) -> float | None:
    """A time as EPANET writes one: hours, or h:mm or h:mm:ss, or a number with SEC, MIN, HOURS or DAYS after it."""
    if not fields:
        return None
    value = fields[0]
    if ":" in value:
        parts = value.split(":")
        if len(parts) > 3 or any(_number(p) is None for p in parts):
            return None
        total = 0.0
        for p, scale in zip(parts, (3600.0, 60.0, 1.0), strict=False):
            total += float(p) * scale
        return total
    x = _number(value)
    if x is None:
        return None
    unit = fields[1].upper() if len(fields) > 1 else ""
    for prefix, scale in (("SEC", 1.0), ("MIN", 60.0), ("HOU", 3600.0), ("DAY", 86_400.0)):
        if unit.startswith(prefix):
            return x * scale
    return x * 3600.0


def hours(fields: list[str]) -> float | None:
    """A time in hours as EPANET reads one after AT TIME, AT CLOCKTIME and START CLOCKTIME: hours, or h:mm or h:mm:ss, with SEC, MIN,
    HOURS or DAYS after a number, or AM or PM after a time of day (12 AM midnight, 12 PM noon); None if it is none of these."""
    if not fields:
        return None
    parts = fields[0].split(":")
    if len(parts) > 3 or any(_number(x) is None for x in parts):
        return None
    y = [float(x) for x in parts] + [0.0] * (3 - len(parts))
    unit = fields[1].upper() if len(fields) > 1 else ""
    if len(parts) == 1 and unit:
        for prefix, scale in (("SEC", 1 / 3600.0), ("MIN", 1 / 60.0), ("HOU", 1.0), ("DAY", 24.0)):
            if unit.startswith(prefix):
                return y[0] * scale
    h = y[0] + y[1] / 60.0 + y[2] / 3600.0
    if not unit:
        return h
    if unit.startswith(("AM", "PM")):
        if h >= 13.0:
            return None
        if unit.startswith("AM"):
            return h - 12.0 if h >= 12.0 else h
        return h if h >= 12.0 else h + 12.0
    return None


def clock(t: float) -> str:
    """Seconds as h:mm."""
    m = int(round(t / 60.0))
    return f"{m // 60}:{m % 60:02d}"


def _names(word: str, ids: list[str], plural: str | None = None) -> str:
    """Pipe 3; pipes 3 and 7; pipes 3, 7 and 9; past twenty, the first twenty and how many more."""
    many = plural or word + "s"
    if len(ids) == 1:
        return f"{word} {ids[0]}"
    if len(ids) > dn.MOST_NAMED:
        return f"{many} " + ", ".join(ids[:dn.MOST_NAMED]) + f" and {len(ids) - dn.MOST_NAMED} more"
    return f"{many} " + ", ".join(ids[:-1]) + f" and {ids[-1]}"


def _count(n: int, word: str, plural: str | None = None) -> str:
    return f"{n:,} {word if n == 1 else plural or word + 's'}"


def _some(n: int, word: str) -> str:
    """A count in words, none as 'no'."""
    return f"no {word}s" if n == 0 else _count(n, word)


def _fmt(x: float, dp: int) -> str:
    """A number to dp decimals, its trailing noughts dropped."""
    s = f"{x:.{dp}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


@dataclass
class _Demand:
    base: float  # in the file's flow units
    pattern: str | None  # its own pattern; None: the default


@dataclass
class _Junction:
    id: str
    elevation: float
    demands: list[_Demand] = field(default_factory=list)


@dataclass
class _Pipe:
    id: str
    a: str
    b: str
    length: float
    diameter: float
    c: float
    minor: float
    status: str  # OPEN, CLOSED or CV


@dataclass
class _Tank:
    id: str
    elevation: float
    start: float  # the levels above the elevation
    least: float
    most: float
    diameter: float
    curve: str | None  # a volume curve
    overflow: bool


@dataclass
class _Pump:
    id: str
    a: str
    b: str
    curve: str | None = None
    power: float | None = None
    speed: float = 1.0
    pattern: str | None = None
    line: int = 0


@dataclass
class _Valve:
    id: str
    a: str
    b: str
    diameter: float
    kind: str  # PRV, PSV, FCV, TCV, GPV, PBV or PCV
    setting: str  # as written: a number, or a GPV's curve
    minor: float
    line: int = 0


@dataclass
class _Network:
    """The file as read, in its own units."""

    title: list[str] = field(default_factory=list)
    units: str = "GPM"
    headloss: str = "H-W"
    default_pattern: str = "1"
    pattern_given: bool = False
    multiplier: float = 1.0
    model: str = "DDA"
    duration: float = 0.0
    step: float = 3600.0
    start: float = 0.0
    junctions: list[_Junction] = field(default_factory=list)
    reservoirs: list[tuple[str, float, str | None]] = field(default_factory=list)  # ID, head, head pattern
    tanks: list[tuple[str, float, float]] = field(default_factory=list)  # ID, elevation, least level
    pipes: list[_Pipe] = field(default_factory=list)
    pumps: list[str] = field(default_factory=list)
    valves: list[str] = field(default_factory=list)
    patterns: dict[str, list[float]] = field(default_factory=dict)
    emitters: list[str] = field(default_factory=list)
    controls: int = 0
    rules: int = 0
    vertices: set[str] = field(default_factory=set)
    coordinates: dict[str, tuple[float, float]] = field(default_factory=dict)
    # for the extended period simulation (WAT-041)
    hstep: float = 3600.0
    rstep: float | None = None
    clock: float = 0.0  # s after midnight the simulation starts
    pressure: str | None = None  # the PRESSURE option: PSI, KPA, METERS, BAR or FEET
    gravity: float = 1.0  # the SPECIFIC GRAVITY option
    tank_list: list[_Tank] = field(default_factory=list)
    pump_list: list[_Pump] = field(default_factory=list)
    valve_list: list[_Valve] = field(default_factory=list)
    curves: dict[str, list[tuple[float, float]]] = field(default_factory=dict)
    link_status: dict[str, str] = field(default_factory=dict)  # [STATUS] of the pumps and valves, as written
    control_lines: list[_Line] = field(default_factory=list)
    efficiency: float | None = None  # [ENERGY] GLOBAL EFFIC, %
    pump_effic: list[str] = field(default_factory=list)  # pumps with an efficiency curve of their own


class _Reader:
    """Reads the sections into a _Network, collecting what it refuses."""

    def __init__(self, text: str):
        self.sec = sections(text)
        self.refused: list[str] = []
        self.net = _Network()
        self.kinds: dict[str, str] = {}  # node ID: junction, reservoir or tank
        self.pipe_ids: set[str] = set()

    def bad(self, line: _Line, what: str) -> None:
        self.refused.append(f"Line {line.no}: {what}")

    def num(self, line: _Line, k: int, what: str, default: float | None = None) -> float | None:
        if k >= len(line.fields):
            if default is None:
                self.bad(line, f"{what} is missing.")
            return default
        x = _number(line.fields[k])
        if x is None:
            self.bad(line, f"{what}, {line.fields[k]!r}, is not a number.")
        return x

    def node(self, line: _Line, kind: str) -> str | None:
        nid = line.fields[0]
        if nid in self.kinds:
            self.bad(line, f"node {nid} is entered more than once.")
            return None
        self.kinds[nid] = kind
        return nid

    def read(self) -> _Network:
        net = self.net
        for line in self.sec.get("TITLE", [])[:3]:
            net.title.append(line.text)
        self._options()
        self._times()
        for line in self.sec.get("PATTERNS", []):
            pid = line.fields[0]
            values = [self.num(line, k, f"pattern {pid}'s multiplier") for k in range(1, len(line.fields))]
            net.patterns.setdefault(pid, []).extend(v for v in values if v is not None)
        for line in self.sec.get("JUNCTIONS", []):
            self._junction(line)
        for name in ("RESERVOIRS", "TANKS"):
            for line in self.sec.get(name, []):
                self._storage(line)
        for line in self.sec.get("PIPES", []):
            self._pipe(line)
        net.pumps = [line.fields[0] for line in self.sec.get("PUMPS", [])]
        net.valves = [line.fields[0] for line in self.sec.get("VALVES", [])]
        for line in self.sec.get("PUMPS", []):
            self._pump(line)
        for line in self.sec.get("VALVES", []):
            self._valve(line)
        for line in self.sec.get("CURVES", []):
            x, y = self.num(line, 1, f"curve {line.fields[0]}'s X"), self.num(line, 2, f"curve {line.fields[0]}'s Y")
            if x is not None and y is not None:
                net.curves.setdefault(line.fields[0], []).append((x, y))
        net.control_lines = list(self.sec.get("CONTROLS", []))
        self._energy()
        self._status()
        self._demands()
        for line in self.sec.get("EMITTERS", []):
            k = self.num(line, 1, f"the emitter coefficient of junction {line.fields[0]}")
            if k:
                net.emitters.append(line.fields[0])
        net.controls = len(self.sec.get("CONTROLS", []))
        net.rules = len(self.sec.get("RULES", []))
        net.vertices = {line.fields[0] for line in self.sec.get("VERTICES", [])}
        for line in self.sec.get("COORDINATES", []):
            x, y = self.num(line, 1, f"node {line.fields[0]}'s X"), self.num(line, 2, f"node {line.fields[0]}'s Y")
            if x is not None and y is not None:
                net.coordinates[line.fields[0]] = (x, y)
        return net

    def _options(self) -> None:
        net = self.net
        for line in self.sec.get("OPTIONS", []):
            f = [w.upper() for w in line.fields]
            if f[0].startswith("UNIT") and len(f) > 1:
                net.units = f[1]
            elif f[0].startswith("HEADL") and len(f) > 1:
                net.headloss = f[1]
            elif f[0].startswith("PATT") and len(f) > 1:
                net.default_pattern, net.pattern_given = line.fields[1], True
            elif f[0].startswith("DEMA") and len(f) > 2 and f[1].startswith("MULT"):
                x = self.num(line, 2, "the demand multiplier")
                net.multiplier = net.multiplier if x is None else x
            elif f[0].startswith("DEMA") and len(f) > 2 and f[1].startswith("MODEL"):
                net.model = f[2]
            elif f[0].startswith("PRES") and len(f) > 1 and not f[1].startswith("EXPO"):
                net.pressure = f[1]
            elif f[0].startswith("SPEC") and len(f) > 2:
                x = self.num(line, 2, "the specific gravity")
                net.gravity = net.gravity if x is None or x <= 0 else x
        if net.units not in FLOW_UNITS:
            self.refused.append(f"The file's flow units, {net.units}, are none of EPANET's ({', '.join(FLOW_UNITS)}).")
        if net.headloss not in ("H-W", "HW"):
            how = HEADLOSS.get(net.headloss, net.headloss)
            self.refused.append(f"The file works the loss of head by {how}: the design works it by Hazen-Williams only, with "
                                "each pipe's C. Change the file's headloss formula to H-W in EPANET, entering each pipe's C, and import "
                                "it again.")

    def _times(self) -> None:
        net = self.net
        for line in self.sec.get("TIMES", []):
            f = [w.upper() for w in line.fields]
            if f[0].startswith("DURA"):
                t, what = seconds(line.fields[1:]), "duration"
            elif f[0].startswith("PATT") and len(f) > 1 and f[1].startswith("TIME"):
                t, what = seconds(line.fields[2:]), "pattern timestep"
            elif f[0].startswith("PATT") and len(f) > 1 and f[1].startswith("STAR"):
                t, what = seconds(line.fields[2:]), "pattern start"
            elif f[0].startswith("HYDR") and len(f) > 1:
                t, what = seconds(line.fields[2:]), "hydraulic timestep"
            elif f[0].startswith("REPO") and len(f) > 1 and f[1].startswith("TIME"):
                t, what = seconds(line.fields[2:]), "report timestep"
            elif f[0].startswith("STAR") and len(f) > 1 and f[1].startswith("CLOCK"):
                h = hours(line.fields[2:])
                t, what = (None if h is None else h * 3600.0), "start clocktime"
            else:
                continue
            if t is None or t < 0:
                self.bad(line, f"the {what}, {' '.join(line.fields[1:])!r}, is not a time.")
            elif what == "duration":
                net.duration = t
            elif what in ("pattern timestep", "hydraulic timestep", "report timestep"):
                if t <= 0:
                    self.bad(line, f"the {what} must be more than nought.")
                elif what == "pattern timestep":
                    net.step = t
                elif what == "hydraulic timestep":
                    net.hstep = t
                else:
                    net.rstep = t
            elif what == "start clocktime":
                net.clock = t % 86_400.0
            else:
                net.start = t

    def _junction(self, line: _Line) -> None:
        nid = self.node(line, "junction")
        elev = self.num(line, 1, f"junction {line.fields[0]}'s elevation")
        base = self.num(line, 2, f"junction {line.fields[0]}'s demand", 0.0)
        if nid is None or elev is None or base is None:
            return
        pattern = (line.fields[3] or None) if len(line.fields) > 3 else None
        self.net.junctions.append(_Junction(nid, elev, [_Demand(base, pattern)] if base else []))

    def _storage(self, line: _Line) -> None:
        n = len(line.fields)
        if 3 < n < 6:
            self.bad(line, f"tank {line.fields[0]} needs its elevation, initial, least and greatest levels and diameter.")
            return
        kind = "reservoir" if n <= 3 else "tank"
        nid = self.node(line, kind)
        level = self.num(line, 1, f"{kind} {line.fields[0]}'s {'head' if kind == 'reservoir' else 'elevation'}")
        if nid is None or level is None:
            return
        if kind == "reservoir":
            self.net.reservoirs.append((nid, level, line.fields[2] if n == 3 else None))
            return
        least = self.num(line, 3, f"tank {nid}'s least level")
        if least is not None:
            self.net.tanks.append((nid, level, least))
        start = self.num(line, 2, f"tank {nid}'s initial level")
        most = self.num(line, 4, f"tank {nid}'s greatest level")
        diameter = self.num(line, 5, f"tank {nid}'s diameter")
        f = line.fields
        curve = f[7] if n > 7 and f[7] and not f[7].startswith("*") else None
        overflow = n > 8 and f[8].upper().startswith("YES")
        if None not in (start, least, most, diameter):
            self.net.tank_list.append(_Tank(nid, level, start, least, most, diameter, curve, overflow))  # type: ignore[arg-type]

    def _pipe(self, line: _Line) -> None:
        f = line.fields
        if len(f) < 6:
            self.bad(line, f"pipe {f[0]} needs its two nodes, length, diameter and roughness.")
            return
        pid = f[0]
        length = self.num(line, 3, f"pipe {pid}'s length")
        diameter = self.num(line, 4, f"pipe {pid}'s diameter")
        c = self.num(line, 5, f"pipe {pid}'s roughness")
        minor, status = 0.0, "OPEN"
        word = ""
        if len(f) == 7:
            if f[6].upper().startswith(("CV", "CLOSED", "OPEN")):
                word = f[6].upper()
            else:
                minor = self.num(line, 6, f"pipe {pid}'s minor loss") or 0.0
        elif len(f) >= 8:
            minor = self.num(line, 6, f"pipe {pid}'s minor loss") or 0.0
            word = f[7].upper()
            if not word.startswith(("CV", "CLOSED", "OPEN")):
                self.bad(line, f"pipe {pid}'s status, {f[7]!r}, is none of OPEN, CLOSED and CV.")
        if word.startswith("CV"):
            status = "CV"
        elif word.startswith("CLOSED"):
            status = "CLOSED"
        if length is None or diameter is None or c is None:
            return
        if pid in self.pipe_ids:
            self.bad(line, f"pipe {pid} is entered more than once.")
            return
        self.pipe_ids.add(pid)
        self.net.pipes.append(_Pipe(pid, f[1], f[2], length, diameter, c, minor, status))

    def _pump(self, line: _Line) -> None:
        f = line.fields
        if len(f) < 4:
            self.bad(line, f"pump {f[0]} needs its two nodes and its curve.")
            return
        pump = _Pump(f[0], f[1], f[2], line=line.no)
        if _number(f[3]) is not None:
            self.bad(line, f"pump {f[0]} is written in an old form, with numbers after its nodes: give it a head curve, HEAD and the curve's ID.")
            return
        k = 3
        while k < len(f):
            word = f[k].upper()
            value = f[k + 1] if k + 1 < len(f) else None
            if value is None:
                self.bad(line, f"pump {f[0]}'s {word} has no value.")
                return
            if word.startswith("HEAD"):
                pump.curve = value
            elif word.startswith("POWER"):
                pump.power = _number(value)
            elif word.startswith("SPEED"):
                x = _number(value)
                if x is None or x < 0:
                    self.bad(line, f"pump {f[0]}'s speed, {value!r}, is not a number of nought or more.")
                    return
                pump.speed = x
            elif word.startswith("PATT"):
                pump.pattern = value
            else:
                self.bad(line, f"pump {f[0]}'s {f[k]!r} is none of HEAD, POWER, SPEED and PATTERN.")
                return
            k += 2
        self.net.pump_list.append(pump)

    def _valve(self, line: _Line) -> None:
        f = line.fields
        if len(f) < 6:
            self.bad(line, f"valve {f[0]} needs its two nodes, diameter, type and setting.")
            return
        diameter = self.num(line, 3, f"valve {f[0]}'s diameter")
        minor = self.num(line, 6, f"valve {f[0]}'s minor loss", 0.0)
        if diameter is None or minor is None:
            return
        self.net.valve_list.append(_Valve(f[0], f[1], f[2], diameter, f[4].upper(), f[5], minor, line.no))

    def _energy(self) -> None:
        for line in self.sec.get("ENERGY", []):
            f = [w.upper() for w in line.fields]
            if f[0].startswith("GLOB") and len(f) > 2 and f[1].startswith("EFFI"):
                self.net.efficiency = self.num(line, 2, "the pumps' global efficiency")
            elif f[0].startswith("PUMP") and len(f) > 3 and f[2].startswith("EFFI"):
                self.net.pump_effic.append(line.fields[1])

    def _status(self) -> None:
        pipes = {p.id: p for p in self.net.pipes}
        for line in self.sec.get("STATUS", []):
            p = pipes.get(line.fields[0])
            if p is None and len(line.fields) >= 2:
                self.net.link_status[line.fields[0]] = line.fields[1]
            if p is None or len(line.fields) < 2:
                continue  # a pump's or a valve's
            word = line.fields[1].upper()
            if word.startswith("CLOSED"):
                p.status = "CLOSED" if p.status != "CV" else p.status
            elif word.startswith("OPEN"):
                p.status = "OPEN" if p.status != "CV" else p.status

    def _demands(self) -> None:
        by_id = {j.id: j for j in self.net.junctions}
        replaced: set[str] = set()
        for line in self.sec.get("DEMANDS", []):
            nid = line.fields[0]
            j = by_id.get(nid)
            if j is None:
                self.bad(line, f"a demand is entered for {nid}, which is not a junction.")
                continue
            base = self.num(line, 1, f"junction {nid}'s demand")
            if base is None:
                continue
            if nid not in replaced:  # as EPANET takes it, the [DEMANDS] of a junction replace its demand in [JUNCTIONS]
                replaced.add(nid)
                j.demands = []
            j.demands.append(_Demand(base, (line.fields[2] or None) if len(line.fields) > 2 else None))


# --- The period of the greatest demand (interpretation 281) ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Peak:
    period: int  # the pattern period, counted from the pattern's start
    time: float  # s into the simulation the period starts
    draws: list[float]  # each junction's draw then, L/s
    periods: int  # how many periods were searched


def _lcm(values: Iterable[int]) -> int:
    out = 1
    for v in values:
        out = out * v // math.gcd(out, v)
        if out > MOST_PERIODS:
            return out
    return out


def greatest_demand(net: _Network, refused: list[str]) -> Peak | None:
    """The period of the simulation at which the junctions together draw the most, inflows counted against draws, and each junction's
    draw then: each base demand by its pattern's multiplier and by the demand multiplier, in L/s. The patterns repeat, so the periods
    searched are the simulation's up to one cycle of all of them."""
    to_lps = FLOW_UNITS.get(net.units, 1.0)
    default = net.default_pattern if net.default_pattern in net.patterns else None
    patterns = {pid: (vals or [1.0]) for pid, vals in net.patterns.items()}
    missing: list[str] = []
    for j in net.junctions:
        for d in j.demands:
            if d.pattern is not None and d.pattern not in patterns:
                missing.append(f"{j.id} ({d.pattern})")
    if missing:
        refused.append(f"The demands of {_names('junction', missing)} follow patterns the file does not define.")
        return None
    used = {d.pattern or default for j in net.junctions for d in j.demands} - {None}
    first = int(net.start // net.step)
    last = int((net.duration + net.start) // net.step)
    cycle = _lcm(len(patterns[p]) for p in sorted(used))  # type: ignore[index]
    count = min(last - first + 1, cycle)
    if count > MOST_PERIODS:
        refused.append(f"The file's demand patterns repeat only after {cycle:,} periods: too many to search for the greatest demand. "
                       "Shorten the duration in EPANET to the periods of interest.")
        return None
    # the base demands by pattern, so each period sums a few totals rather than every demand
    by_pattern: dict[str | None, float] = {}
    for j in net.junctions:
        for d in j.demands:
            key = d.pattern or default
            by_pattern[key] = by_pattern.get(key, 0.0) + d.base

    def factor(pid: str | None, period: int) -> float:
        if pid is None:
            return 1.0
        vals = patterns[pid]
        return vals[period % len(vals)]

    def total(period: int) -> float:
        return sum(base * factor(pid, period) for pid, base in by_pattern.items())

    best, best_total = first, total(first)
    for period in range(first + 1, first + count):  # the first of equal periods
        t = total(period)
        if t > best_total + 1e-12 * max(1.0, abs(best_total)):
            best, best_total = period, t
    draws = [sum(d.base * factor(d.pattern or default, best) for d in j.demands) * net.multiplier * to_lps for j in net.junctions]
    return Peak(best, max(0.0, best * net.step - net.start), draws, count)


# --- From the file to the network's inputs ---------------------------------------------------------------------------------------------

def _field_message(model: type[BaseModel], kind: str, ident: str, err: dict[str, Any]) -> str:
    """A limit of the design that an item breaks, named by the item's ID (interpretation 284)."""
    name = str(err["loc"][0]) if err.get("loc") else ""
    info = model.model_fields.get(name)
    title = (info.title or name).lower() if info else name
    unit = ((info.json_schema_extra or {}).get("unit") if info and isinstance(info.json_schema_extra, dict) else "") or ""
    value = err.get("input")
    shown = f"{_fmt(value, 3)} {unit}".strip() if isinstance(value, (int, float)) and not isinstance(value, bool) else repr(value)
    kind_err = err.get("type", "")
    ctx = err.get("ctx") or {}
    if kind_err == "string_pattern_mismatch":
        word = {"pipe_id": "pipe", "pump_id": "pump", "valve_id": "valve", "curve": "curve", "pattern": "pattern", "link": "link"}.get(name, "node")
        return f"The {word} ID {value!r} is not one the design takes: {dn.ID_RULE}."
    limits = {"greater_than_equal": "at least", "greater_than": "more than", "less_than_equal": "at most", "less_than": "less than"}
    if kind_err in limits:
        bound = next(iter(ctx.values()), "")
        bound_s = _fmt(bound, 3) if isinstance(bound, (int, float)) else str(bound)
        return f"{kind[:1].upper() + kind[1:]} {ident}: its {title}, {shown}, must be {limits[kind_err]} {bound_s} {unit}".rstrip() + "."
    return f"{kind[:1].upper() + kind[1:]} {ident}: its {title}, {shown}: {str(err.get('msg', '')).removeprefix('Value error, ')}."


def _rows(model: type[BaseModel], kind: str, items: list[tuple[str, dict[str, Any]]], refused: list[str]) -> list[dict[str, Any]]:
    out = []
    for ident, row in items:
        try:
            out.append(model.model_validate(row).model_dump(mode="json"))
        except ValidationError as exc:
            refused.extend(_field_message(model, kind, ident, e) for e in exc.errors(include_url=False))  # type: ignore[arg-type]
    return out


def read_inp(text: str, name: str = "") -> dict[str, Any]:
    """The distribution network an EPANET file holds, as inputs for engine 1.1.0: {"values": the inputs to merge into a design's,
    "summary": lines saying what was read, "notes": what was left out or taken otherwise}. Raises ImportRefused, naming the items, if
    the file cannot be taken."""
    if len(text) > MOST_TEXT:
        raise ImportRefused([f"The file runs to {len(text):,} characters: more than any network the design takes."])
    reader = _Reader(text)
    net = reader.read()
    refused = reader.refused
    file = (name.replace("\\", "/").rsplit("/", 1)[-1] or "The file")[:120]
    if not reader.sec:
        raise ImportRefused([f"{file} has no sections such as [JUNCTIONS] or [PIPES]: it is not an EPANET network file."])
    if net.pumps or net.valves:
        what = " and ".join(s for s in (_names("pump", net.pumps) if net.pumps else "", _names("valve", net.valves) if net.valves else "")
                            if s)
        refused.append(f"The file has {what}: the network design takes a network fed by gravity from its reservoirs, without pumps or "
                       "valves. Remove them in EPANET, putting a reservoir at a pump's outlet at the head it delivers, and import the "
                       "file again; or import it into an extended period simulation, which takes pumps, valves and tanks.")
    cv = [p.id for p in net.pipes if p.status == "CV"]
    if cv:
        refused.append(f"The file has check valves in {_names('pipe', cv)}: the network design lets water flow either way in a pipe. "
                       "Open them in EPANET, where the flow keeps its direction, and import the file again.")
    pipes = [p for p in net.pipes if p.status != "CLOSED"]
    closed = [p.id for p in net.pipes if p.status == "CLOSED"]
    n_src = len(net.reservoirs) + len(net.tanks)
    for count, most, word in ((n_src, dn.MOST_SOURCES, "reservoirs and tanks"), (len(net.junctions), dn.MOST_JUNCTIONS, "junctions"),
                              (len(pipes), dn.MOST_PIPES, "open pipes")):
        if count > most:
            refused.append(f"The file has {count:,} {word}: the network design takes at most {most:,}.")
    if not n_src:
        refused.append("The file has no reservoir or tank to feed the network.")
    if not net.junctions:
        refused.append("The file has no junctions.")
    peak = greatest_demand(net, refused) if net.junctions else None
    if refused:
        raise ImportRefused(_closed_hint(refused, closed))

    us = net.units in US_UNITS
    length = FOOT if us else 1.0  # m in the file's unit of length
    bore = INCH if us else 1.0  # mm in the file's unit of diameter
    assert peak is not None
    sources = [(r[0], {"node": r[0], "level_m": round(r[1] * length, 3)}) for r in net.reservoirs]
    sources += [(t[0], {"node": t[0], "level_m": round((t[1] + t[2]) * length, 3)}) for t in net.tanks]
    junctions = [(j.id, {"node": j.id, "ground_m": round(j.elevation * length, 3), "population": 0, "draw_lps": round(q, 3)})
                 for j, q in zip(net.junctions, peak.draws, strict=True)]
    cs = {p.c for p in pipes}
    common = next(iter(cs)) if len(cs) == 1 else None
    c_value = common if common is not None and 40 <= common <= 160 else None
    pipe_rows = []
    lo, hi = dn.PipeRow.model_fields["internal_mm"].metadata[0].ge, dn.PipeRow.model_fields["internal_mm"].metadata[1].le
    for p in pipes:
        d = p.diameter * bore
        if not lo <= d <= hi:
            refused.append(f"Pipe {p.id}: its diameter, {_fmt(d, 1)} mm, is beyond the {lo:g} to {hi:,g} mm the design takes.")
            continue
        whole = abs(d - round(d)) < 0.005
        pipe_rows.append((p.id, {"pipe_id": p.id, "from_node": p.a, "to_node": p.b, "length_m": round(p.length * length, 3),
                                 "nominal_mm": int(round(d)), "internal_mm": None if whole else round(d, 2),
                                 "c": None if c_value is not None else p.c}))
    order = {nid: k for k, nid in enumerate([s[0] for s in sources] + [j[0] for j in junctions])}
    coords = sorted(((nid, {"node": nid, "x": xy[0], "y": xy[1]}) for nid, xy in net.coordinates.items() if nid in order),
                    key=lambda r: order[r[0]])

    src_rows = _rows(dn.SourceRow, "reservoir", sources, refused)
    jn_rows = _rows(dn.JunctionRow, "junction", junctions, refused)
    pp_rows = _rows(dn.PipeRow, "pipe", pipe_rows, refused)
    xy_rows = _rows(dn.CoordRow, "node", coords, refused)
    if refused:
        raise ImportRefused(_closed_hint(refused, closed))

    left = _left_out(net, closed, pipes)
    total = sum(q for q in peak.draws if q > 0)
    inflow = -sum(q for q in peak.draws if q < 0)
    when = (f"at {clock(peak.time)} into the {clock(net.duration)} simulation, the period of greatest demand" if net.duration > 0 else
            "at the start of the simulation, its only period")
    title = net.title[0][:120] if net.title else ""
    note = f"{file}{', ' + title if title else ''}, flows in {net.units}: each junction's draw {when}"
    if net.multiplier != 1:
        note += f", by the demand multiplier {net.multiplier:g}"
    if net.tanks:
        one = len(net.tanks) == 1
        note += (f"; {_names('tank', [t[0] for t in net.tanks])} taken as {'a reservoir at its' if one else 'reservoirs at their'} lowest "
                 f"water level{'' if one else 's'}")
    if left:
        note += "; left out: " + ", ".join(left)
    if len(note) > NOTE_LENGTH:
        note = note[:NOTE_LENGTH - 1].rstrip() + "\u2026"
    values: dict[str, Any] = {
        "sources": src_rows, "junctions": jn_rows, "pipes": pp_rows, "coordinates": xy_rows, "c_value": c_value, "imported": note,
    }
    # The network as a whole: each limit of the design across the items (a node joined to nothing, a pipe to a node not in the file)
    try:
        dn.NetworkInput.model_validate({**dn.NetworkInput().model_dump(mode="json"), **values})
    except ValidationError as exc:
        messages = [str(e.get("msg", "")).removeprefix("Value error, ") for e in exc.errors(include_url=False)]
        raise ImportRefused(_closed_hint(messages, closed)) from exc

    summary = [f"{file}: {title}" if title else file,
               f"{_count(len(jn_rows), 'junction')}, {_count(len(src_rows), 'reservoir')}"
               + (f" ({_count(len(net.tanks), 'tank')} among them)" if net.tanks else "") + f" and {_count(len(pp_rows), 'pipe')}",
               f"Flows in {net.units}, " + ("lengths and levels in feet, diameters in inches" if us else
                                            "lengths and levels in metres, diameters in millimetres") + ": taken in L/s, m and mm",
               f"Each junction's draw {when}: {total:,.2f} L/s together" + (f", less {inflow:,.2f} L/s flowing in" if inflow > 0 else ""),
               f"Coordinates for {len(xy_rows):,} of the {len(src_rows) + len(jn_rows):,} nodes"]
    notes = []
    if net.duration > 0:
        notes.append(f"The draws are those at {clock(peak.time)}, the period of greatest demand of the {_count(peak.periods, 'period')} "
                     "searched: each base demand by its pattern's multiplier then" + (f" and by the demand multiplier {net.multiplier:g}"
                                                                                      if net.multiplier != 1 else "")
                     + " (interpretation 281).")
    if inflow > 0:
        into = [j.id for j, q in zip(net.junctions, peak.draws, strict=True) if q < 0]
        notes.append(f"Water flows in at {_names('junction', into)} then, {inflow:,.2f} L/s: taken as a negative draw.")
    if net.tanks:
        one = len(net.tanks) == 1
        notes.append(f"{_names('Tank', [t[0] for t in net.tanks])} {'is taken as a reservoir at its' if one else 'are taken as reservoirs at their'} "
                     f"lowest water level{'' if one else 's'}, the elevation and least level: the design holds each reservoir at one "
                     "level, and the lowest is the worst for the heads (interpretation 282).")
    part = sum(1 for r in pp_rows if r["internal_mm"] is not None)
    notes.append("Each pipe's diameter in the file is its bore: the nominal diameter is the bore to the millimetre, and the internal "
                 "diameter the bore where not a whole millimetre" + (f", in {_count(part, 'pipe')}" if part else ", in none of them")
                 + " (interpretation 283).")
    if c_value is None:
        notes.append("Each pipe keeps its own C, the file's roughness" + (f": its C, {common:g}, is beyond the network's 40 to 160" if
                                                                          common is not None else "") + ".")
    else:
        notes.append(f"Every pipe has C = {c_value:g}: taken as the network's C.")
    notes.extend(f"Left out: {item}." for item in left)
    return {"values": values, "summary": summary, "notes": notes}


def _closed_hint(messages: list[str], closed: list[str]) -> list[str]:
    if closed and any("reach" in m for m in messages):
        messages = [*messages, f"{_names('Pipe', closed)}, closed in the file, {'is' if len(closed) == 1 else 'are'} left out."]
    return messages


def _left_out(net: _Network, closed: list[str], pipes: list[_Pipe]) -> list[str]:
    """What the design does without, said briefly (interpretation 284)."""
    left = []
    if closed:
        left.append(f"{_names('pipe', closed)}, closed")
    minor = [p.id for p in pipes if p.minor]
    if minor:
        left.append(f"the minor losses of {_names('pipe', minor)}")
    if net.emitters:
        left.append(f"the emitters at {_names('junction', net.emitters)}")
    patterned = [r[0] for r in net.reservoirs if r[2]]
    if patterned:
        left.append(f"the head pattern of {_names('reservoir', patterned)}")
    if net.controls or net.rules:
        left.append("the " + " and ".join(w for w, n in (("controls", net.controls), ("rules", net.rules)) if n))
    if net.vertices:
        left.append(f"the bends drawn in {_count(len(net.vertices), 'pipe')}")
    if net.model.startswith("PDA"):
        left.append("the pressure-driven demand model, the draws taken as entered whatever the pressure")
    if net.pattern_given and net.default_pattern not in net.patterns:
        left.append(f"the default pattern {net.default_pattern}, which the file does not define")
    return left


# --- From the file to the simulation's inputs (WAT-041, interpretation 330) -----------------------------------------------------------

# m of head in one unit of each of EPANET's pressure units, water's specific gravity 1: EPANET's 0.4333 psi a foot, 6.895 kPa and
# 0.068948 bar a psi
PRESSURE_M: dict[str, float] = {"PSI": FOOT / 0.4333, "KPA": FOOT / (6.895 * 0.4333), "METERS": 1.0, "BAR": FOOT / (0.068948 * 0.4333),
                                "FEET": FOOT}
VALVE_KINDS = ("PRV", "PSV", "FCV", "TCV")
WEEK = 168 * 3600.0


def _rotate(values: list[float], k: int) -> list[float]:
    """A pattern started k periods on: its period p the file's period p + k."""
    n = len(values)
    return [values[(p + k) % n] for p in range(n)]


def read_eps_inp(text: str, name: str = "") -> dict[str, Any]:
    """The network an EPANET file holds, as inputs for the extended period simulation (engine 1.0.0), as read_inp gives them for the
    distribution network: {"values", "summary", "notes"}. Raises ImportRefused, naming the items, if the file cannot be taken
    (interpretation 330)."""
    if len(text) > MOST_TEXT:
        raise ImportRefused([f"The file runs to {len(text):,} characters: more than any network the simulation takes."])
    reader = _Reader(text)
    net = reader.read()
    refused = reader.refused
    file = (name.replace("\\", "/").rsplit("/", 1)[-1] or "The file")[:120]
    if not reader.sec:
        raise ImportRefused([f"{file} has no sections such as [JUNCTIONS] or [PIPES]: it is not an EPANET network file."])
    us = net.units in US_UNITS
    length = FOOT if us else 1.0  # m in the file's unit of length
    bore = INCH if us else 1.0  # mm in the file's unit of diameter
    to_lps = FLOW_UNITS.get(net.units, 1.0)
    pressure = net.pressure or ("PSI" if us else "METERS")
    if pressure not in PRESSURE_M:
        refused.append(f"The file's pressure units, {pressure}, are none of EPANET's ({', '.join(PRESSURE_M)}).")
    head_m = PRESSURE_M.get(pressure, 1.0) / (net.gravity if pressure in ("PSI", "KPA", "BAR") else 1.0)  # m of head in a unit of pressure

    # What the simulation cannot take
    if net.rules:
        refused.append("The file has rule-based controls ([RULES]): the simulation takes simple controls only ([CONTROLS]). Write them "
                       "as simple controls in EPANET, or remove them, and import the file again.")
    power = [pu.id for pu in net.pump_list if pu.curve is None and pu.power is not None]
    if power:
        refused.append(f"{_names('Pump', power)} {'works' if len(power) == 1 else 'work'} at a constant power: the simulation takes a pump "
                       "on its head curve. Give it a curve in EPANET, HEAD and the curve's ID, and import the file again.")
    no_curve = [pu.id for pu in net.pump_list if pu.curve is None and pu.power is None]
    if no_curve:
        refused.append(f"{_names('Pump', no_curve)} {'has' if len(no_curve) == 1 else 'have'} no head curve.")
    undefined = [f"{pu.id} ({pu.curve})" for pu in net.pump_list if pu.curve is not None and pu.curve not in net.curves]
    if undefined:
        refused.append(f"{_names('Pump', undefined)} {'follows a curve' if len(undefined) == 1 else 'follow curves'} the file does not "
                       "define.")
    patterned = [pu.id for pu in net.pump_list if pu.pattern]
    if patterned:
        refused.append(f"The speed of {_names('pump', patterned)} follows a pattern: the simulation takes a pump at one speed, changed by "
                       "controls. Replace the pattern with controls at the times the speed changes, and import the file again.")
    other = [f"{v.id} ({v.kind})" for v in net.valve_list if v.kind not in VALVE_KINDS]
    if other:
        refused.append(f"The file has {_names('valve', other)} of a kind the simulation does not take: it takes pressure reducing, "
                       "pressure sustaining, flow control and throttle control valves (PRV, PSV, FCV and TCV). Replace "
                       f"{'it' if len(other) == 1 else 'them'} in EPANET and import the file again.")
    for v in net.valve_list:
        if v.kind in VALVE_KINDS and _number(v.setting) is None:
            refused.append(f"Line {v.line}: valve {v.id}'s setting, {v.setting!r}, is not a number.")
    curved = [t.id for t in net.tank_list if t.curve]
    if curved:
        refused.append(f"{_names('Tank', curved)} {'has a volume curve' if len(curved) == 1 else 'have volume curves'}: the simulation "
                       "takes each tank as a cylinder. Give the diameter of a cylinder of the same volume in EPANET, without the curve, "
                       "and import the file again.")
    default = net.default_pattern if net.default_pattern in net.patterns else None
    missing = [f"{j.id} ({d.pattern})" for j in net.junctions for d in j.demands if d.pattern is not None and d.pattern not in net.patterns]
    if missing:
        refused.append(f"The demands of {_names('junction', missing)} follow patterns the file does not define.")
    k_start = 0
    if net.start:
        k = net.start / net.step
        if abs(k - round(k)) > 1e-9:
            refused.append(f"The file's pattern start, {clock(net.start)}, is not a whole number of its pattern timesteps of "
                           f"{clock(net.step)}: the simulation starts its patterns with it. Make it a whole number of timesteps in EPANET "
                           "and import the file again.")
        k_start = int(round(k))
    if net.duration > WEEK:
        refused.append(f"The file's duration, {clock(net.duration)}, is beyond the week, 168 h, the simulation takes: shorten it in EPANET "
                       "and import the file again.")
    rstep = net.rstep if net.rstep is not None else 3600.0
    step = min(net.hstep, net.step, rstep)  # as EPANET takes its hydraulic timestep

    # The controls
    link_kind = {p.id: ("cv" if p.status == "CV" else "pipe") for p in net.pipes}
    link_kind.update({pu.id: "pump" for pu in net.pump_list})
    link_kind.update({v.id: v.kind.lower() for v in net.valve_list})
    node_kind = {**{r[0]: "reservoir" for r in net.reservoirs}, **{t.id: "tank" for t in net.tank_list},
                 **{j.id: "junction" for j in net.junctions}}
    speed: dict[str, float] = {}
    pump_open: dict[str, bool] = {}
    for pu in net.pump_list:
        word = net.link_status.get(pu.id, "")
        x = _number(word)
        speed[pu.id] = x if x is not None and x > 0 else pu.speed
        pump_open[pu.id] = not (word.upper().startswith("CLOSED") or (x is not None and x <= 0) or pu.speed == 0)
        if pu.speed == 0 and x is None:
            speed[pu.id] = 1.0

    def valve_setting(kind: str, x: float) -> float:
        return x * head_m if kind in ("prv", "psv") else x * to_lps if kind == "fcv" else x

    controls: list[tuple[str, dict[str, Any]]] = []
    disabled = 0
    for line in net.control_lines:
        f = line.fields
        if f[-1].upper().startswith("DISABLED"):
            disabled += 1
            continue
        if len(f) < 6 or not f[0].upper().startswith("LINK"):
            reader.bad(line, "is not a simple control: LINK, its ID, its setting, then IF NODE, AT TIME or AT CLOCKTIME.")
            continue
        lid, kind = f[1], link_kind.get(f[1])
        if kind is None:
            reader.bad(line, f"a control works link {lid}, which the file does not have.")
            continue
        if kind == "cv":
            reader.bad(line, f"a control works pipe {lid}, a check valve, which EPANET does not control.")
            continue
        word = f[2].upper()
        setting: float | None = None
        if word.startswith("OPEN"):
            action = "open"
        elif word.startswith("CLOSED"):
            action = "closed"
        else:
            x = _number(f[2])
            if x is None or x < 0:
                reader.bad(line, f"a control's setting, {f[2]!r}, is none of OPEN, CLOSED and a number of nought or more.")
                continue
            if kind in ("pipe", "pump"):
                action = "closed" if x == 0 else "open" if kind == "pipe" else "set"
                setting = x if kind == "pump" and x > 0 else None
            else:
                action, setting = "set", round(valve_setting(kind, x), 6)
        if kind == "pump" and action == "open" and speed[lid] != 1.0:
            action, setting = "set", 1.0  # EPANET opens a pump at its rated speed
        elif kind == "pump" and action == "set" and setting == speed[lid]:
            action, setting = "open", None  # a pump set to its own speed: opened, as the simulation opens one
        when = f[4].upper()
        if when.startswith(("TIME", "CLOCK")):
            h = hours(f[5:7])
            if h is None or h < 0:
                reader.bad(line, f"a control's time, {' '.join(f[5:7])!r}, is not a time.")
                continue
            clock_time = when.startswith("CLOCK")
            row = {"link": lid, "action": action, "setting": setting, "when": "clock" if clock_time else "time", "node": None,
                   "value": round(h % 24.0 if clock_time else h, 6)}
        else:
            nid = f[5]
            nk = node_kind.get(nid)
            if len(f) < 8 or nk is None or not f[6].upper().startswith(("BELOW", "ABOVE")):
                reader.bad(line, "a control on a level needs IF NODE, the node in the file, BELOW or ABOVE, and the level.")
                continue
            if nk == "reservoir":
                reader.bad(line, f"a control on reservoir {nid}'s head: the simulation holds a reservoir at its head.")
                continue
            x = _number(f[7])
            if x is None:
                reader.bad(line, f"a control's level, {f[7]!r}, is not a number.")
                continue
            row = {"link": lid, "action": action, "setting": setting, "when": "below" if f[6].upper().startswith("BELOW") else "above",
                   "node": nid, "value": round(x * (length if nk == "tank" else head_m), 6)}
        controls.append((f"{len(controls) + 1} (line {line.no})", row))

    n_src = len(net.reservoirs) + len(net.tank_list)
    demands_count = sum(max(len(j.demands) - 1, 0) for j in net.junctions)
    for count, most, word in ((n_src, sm.MOST_SOURCES, "reservoirs and tanks"), (len(net.junctions), sm.MOST_JUNCTIONS, "junctions"),
                              (len(net.pipes), sm.MOST_PIPES, "pipes"), (len(net.pump_list), sm.MOST_PUMPS, "pumps"),
                              (len(net.valve_list), sm.MOST_VALVES, "valves"), (len(controls), sm.MOST_CONTROLS, "controls"),
                              (demands_count, sm.MOST_DEMANDS, "further demands")):
        if count > most:
            refused.append(f"The file has {count:,} {word}: the simulation takes at most {most:,}.")
    if not n_src:
        refused.append("The file has no reservoir or tank to feed the network.")
    if not net.junctions:
        refused.append("The file has no junctions.")
    if refused:
        raise ImportRefused(refused)

    # The rows
    sources = [(r[0], {"node": r[0], "level_m": round(r[1] * length, 4)}) for r in net.reservoirs]
    tanks = [(t.id, {"node": t.id, "floor_m": round(t.elevation * length, 4), "least_m": round(t.least * length, 4),
                     "most_m": round(t.most * length, 4), "start_m": round(t.start * length, 4), "diameter_m": round(t.diameter * length, 4)})
             for t in net.tank_list]
    junctions, further = [], []
    for j in net.junctions:
        first = j.demands[0] if j.demands else None
        junctions.append((j.id, {"node": j.id, "ground_m": round(j.elevation * length, 4), "population": 0,
                                 "base_lps": round(first.base * net.multiplier * to_lps, 6) if first else 0.0,
                                 "pattern": first.pattern if first else None}))
        further += [(j.id, {"node": j.id, "base_lps": round(d.base * net.multiplier * to_lps, 6), "pattern": d.pattern})
                    for d in j.demands[1:]]
    used = ({d.pattern or default for j in net.junctions for d in j.demands} | {default}) - {None}
    patterns = [(pid, {"pattern": pid, "multiplier": x}) for pid in net.patterns if pid in used
                for x in _rotate(net.patterns[pid] or [1.0], k_start)]
    cs = {p.c for p in net.pipes}
    common = next(iter(cs)) if len(cs) == 1 else None
    c_value = common if common is not None and 40 <= common <= 160 else None
    lo, hi = dn.PipeRow.model_fields["internal_mm"].metadata[0].ge, dn.PipeRow.model_fields["internal_mm"].metadata[1].le
    pipes = []
    for p in net.pipes:
        d = p.diameter * bore
        if not lo <= d <= hi:
            refused.append(f"Pipe {p.id}: its diameter, {_fmt(d, 1)} mm, is beyond the {lo:g} to {hi:,g} mm the simulation takes.")
            continue
        whole = abs(d - round(d)) < 0.005
        pipes.append((p.id, {"pipe_id": p.id, "from_node": p.a, "to_node": p.b, "length_m": round(p.length * length, 4),
                             "nominal_mm": int(round(d)), "internal_mm": None if whole else round(d, 2), "c": None if c_value is not None else p.c,
                             "status": p.status.lower()}))
    pumps = [(pu.id, {"pump_id": pu.id, "from_node": pu.a, "to_node": pu.b, "curve": pu.curve, "speed": speed[pu.id],
                      "status": "open" if pump_open[pu.id] else "closed", "efficiency_pct": None}) for pu in net.pump_list]
    curve_ids = list(dict.fromkeys(pu.curve for pu in net.pump_list if pu.curve))
    curves = [(cid, {"curve": cid, "flow_lps": round(x * to_lps, 6), "head_m": round(y * length, 4)}) for cid in curve_ids
              for x, y in net.curves[cid]]
    valves = []
    for v in net.valve_list:
        kind = v.kind.lower()
        word = net.link_status.get(v.id, "")
        x = _number(word)
        status = "closed" if word.upper().startswith("CLOSED") else "open" if word.upper().startswith("OPEN") else "active"
        value = x if x is not None else float(v.setting)
        valves.append((v.id, {"valve_id": v.id, "from_node": v.a, "to_node": v.b, "kind": kind, "diameter_mm": round(v.diameter * bore, 2),
                              "setting": round(valve_setting(kind, value), 6), "minor_k": v.minor, "status": status}))
    order = {nid: k for k, nid in enumerate([r[0] for r in net.reservoirs] + [t.id for t in net.tank_list] + [j.id for j in net.junctions])}
    coords = sorted(((nid, {"node": nid, "x": xy[0], "y": xy[1]}) for nid, xy in net.coordinates.items() if nid in order),
                    key=lambda r: order[r[0]])
    values: dict[str, Any] = {
        "sources": _rows(dn.SourceRow, "reservoir", sources, refused), "tanks": _rows(sm.TankRow, "tank", tanks, refused),
        "junctions": _rows(sm.JunctionRow, "junction", junctions, refused), "demands": _rows(sm.DemandRow, "demand at", further, refused),
        "pipes": _rows(sm.SimPipeRow, "pipe", pipes, refused), "pumps": _rows(sm.PumpRow, "pump", pumps, refused),
        "curves": _rows(sm.CurveRow, "curve", curves, refused), "valves": _rows(sm.ValveRow, "valve", valves, refused),
        "patterns": _rows(sm.PatternRow, "pattern", patterns, refused), "controls": _rows(sm.ControlRow, "control", controls, refused),
        "coordinates": _rows(dn.CoordRow, "node", coords, refused),
    }
    if refused:
        raise ImportRefused(refused)
    duration = net.duration if net.duration > 0 else 86_400.0
    title = net.title[0][:120] if net.title else ""
    left = _eps_left_out(net, default)
    note = f"{file}{', ' + title if title else ''}, flows in {net.units}"
    if net.multiplier != 1:
        note += f", the demands by the demand multiplier {net.multiplier:g}"
    if k_start:
        note += f", the patterns started {k_start} period{'s' if k_start != 1 else ''} on"
    if left:
        note += "; left out: " + ", ".join(left)
    if len(note) > NOTE_LENGTH:
        note = note[:NOTE_LENGTH - 1].rstrip() + "\u2026"
    values.update({"default_pattern": default, "duration_h": round(duration / 3600.0, 6), "step_min": round(step / 60.0, 6),
                   "pattern_step_min": round(net.step / 60.0, 6), "start_clock_h": round(net.clock / 3600.0, 6),
                   "efficiency_pct": net.efficiency if net.efficiency is not None else 75.0, "c_value": c_value, "imported": note})
    try:
        sm.SimulationInput.model_validate({**sm.SimulationInput().model_dump(mode="json"), **values})
    except ValidationError as exc:
        raise ImportRefused([str(e.get("msg", "")).removeprefix("Value error, ") for e in exc.errors(include_url=False)]) from exc

    n_j, n_t = len(values["junctions"]), len(values["tanks"])
    summary = [f"{file}: {title}" if title else file,
               f"{_count(n_j, 'junction')}, {_count(len(values['sources']), 'reservoir')}, {_count(n_t, 'tank')} and "
               f"{_count(len(values['pipes']), 'pipe')}; " + (f"{_some(len(values['pumps']), 'pump')} and {_some(len(values['valves']), 'valve')}"
                                                              if values["pumps"] or values["valves"] else "no pumps or valves"),
               f"Flows in {net.units}, " + ("lengths and levels in feet, diameters in inches" if us else
                                            "lengths and levels in metres, diameters in millimetres")
               + f", pressures in {pressure}: taken in L/s, m and mm",
               f"{clock(duration)} h at steps of {_fmt(step / 60.0, 2)} min, the patterns' {_fmt(net.step / 60.0, 2)} min, from "
               f"{clock(net.clock)} of the day",
               f"{_some(len({r[0] for r in patterns}), 'pattern')}, {_some(len(curve_ids), 'pump curve')} and "
               f"{_some(len(controls), 'control')}",
               f"Coordinates for {len(values['coordinates']):,} of the {len(order):,} nodes"]
    notes = ["Each demand is its base demand by its pattern's multiplier in each period" + (f", and by the demand multiplier "
             f"{net.multiplier:g}" if net.multiplier != 1 else "") + (f"; a demand without a pattern follows the default, {default}" if default
                                                                      else "; a demand without a pattern is steady") + " (interpretation 330)."]
    if net.duration <= 0:
        notes.append("The file's duration is nought, a single period: the simulation runs a day, 24 h.")
    if step < net.hstep:
        notes.append(f"The hydraulic step is {_fmt(step / 60.0, 2)} min, the least of the file's hydraulic, pattern and report timesteps, "
                     "as EPANET takes it.")
    if k_start:
        notes.append(f"The patterns start {clock(net.start)} on, {k_start} period{'s' if k_start != 1 else ''}: each is taken from that "
                     "period round to it again.")
    if pressure != "METERS" and any(v.kind in ("PRV", "PSV") for v in net.valve_list):
        notes.append(f"The pressure valves' settings and the junctions' levels in controls are taken from {pressure} to metres of head, "
                     f"{_fmt(head_m, 5)} m each.")
    if disabled:
        notes.append(f"{_count(disabled, 'control')} marked DISABLED {'is' if disabled == 1 else 'are'} left out.")
    if c_value is None:
        notes.append("Each pipe keeps its own C, the file's roughness" + (f": its C, {common:g}, is beyond the network's 40 to 160" if
                                                                          common is not None else "") + ".")
    else:
        notes.append(f"Every pipe has C = {c_value:g}: taken as the network's C.")
    notes.extend(f"Left out: {item}." for item in left)
    return {"values": values, "summary": summary, "notes": notes}


def _eps_left_out(net: _Network, default: str | None) -> list[str]:
    """What the simulation does without, said briefly (interpretation 330)."""
    left = []
    minor = [p.id for p in net.pipes if p.minor]
    if minor:
        left.append(f"the minor losses of {_names('pipe', minor)}")
    if net.emitters:
        left.append(f"the emitters at {_names('junction', net.emitters)}")
    patterned = [r[0] for r in net.reservoirs if r[2]]
    if patterned:
        left.append(f"the head pattern of {_names('reservoir', patterned)}, held at {'its head' if len(patterned) == 1 else 'their heads'}")
    overflow = [t.id for t in net.tank_list if t.overflow]
    if overflow:
        left.append(f"the overflow of {_names('tank', overflow)}, shut when full instead")
    if net.pump_effic:
        left.append(f"the efficiency curves of {_names('pump', net.pump_effic)}, at the pumps' efficiency instead")
    if net.vertices:
        left.append(f"the bends drawn in {_count(len(net.vertices), 'pipe')}")
    if net.model.startswith("PDA"):
        left.append("the pressure-driven demand model, the demands drawn as entered whatever the pressure")
    if net.gravity != 1:
        left.append(f"the specific gravity {net.gravity:g}, the heads taken in water")
    if net.pattern_given and default is None and net.default_pattern.upper() not in ("1", "NONE"):
        left.append(f"the default pattern {net.default_pattern}, which the file does not define")
    return left


# --- Writing a file ---------------------------------------------------------------------------------------------------------------------

def layout(inp: dn.NetworkInput | sm.SimulationInput) -> dict[str, tuple[float, float]]:
    """Each node's place on the map: its coordinates where entered; a node without, placed by its neighbours already placed, around
    their middle; a part of the network with none placed, in rows by the links from its reservoirs and tanks, beside the rest."""
    tanks = inp.tanks if isinstance(inp, sm.SimulationInput) else []
    roots = [s.node for s in inp.sources] + [t.node for t in tanks]
    ids = roots + [j.node for j in inp.junctions]
    known = set(ids)
    placed = {c.node: (c.x, c.y) for c in inp.coordinates if c.node in known}
    nbrs: dict[str, list[str]] = {n: [] for n in ids}
    links: list[tuple[str, str]] = [(p.from_node, p.to_node) for p in inp.pipes]
    if isinstance(inp, sm.SimulationInput):
        links += [(x.from_node, x.to_node) for x in [*inp.pumps, *inp.valves]]
    for a, b in links:
        nbrs[a].append(b)
        nbrs[b].append(a)
    if placed:
        xs, ys = [v[0] for v in placed.values()], [v[1] for v in placed.values()]
        span = max(max(xs) - min(xs), max(ys) - min(ys))
        step = span / max(math.sqrt(len(ids)), 1.0) if span > 0 else 100.0
    else:
        step = 100.0
    k = 0
    while True:
        todo = [n for n in ids if n not in placed and any(m in placed for m in nbrs[n])]
        if not todo:
            break
        for n in todo:
            near = [placed[m] for m in nbrs[n] if m in placed]
            cx, cy = sum(v[0] for v in near) / len(near), sum(v[1] for v in near) / len(near)
            k += 1
            angle = k * 2.399963229728653  # the golden angle, so nodes placed about one point spread round it
            placed[n] = (cx + step * math.cos(angle), cy + step * math.sin(angle))
    rest = [n for n in ids if n not in placed]
    if rest:
        x0 = max((v[0] for v in placed.values()), default=-step) + step
        y0 = max((v[1] for v in placed.values()), default=0.0)
        layer = {n: 0 for n in roots if n in rest}
        queue = list(layer)
        while queue:  # rows by the number of links from a reservoir or tank
            n = queue.pop(0)
            for m in nbrs[n]:
                if m not in layer and m in rest:
                    layer[m] = layer[n] + 1
                    queue.append(m)
        rows: dict[int, int] = {}
        for n in rest:
            d = layer.get(n, 0)
            placed[n] = (x0 + d * step, y0 - rows.get(d, 0) * step)
            rows[d] = rows.get(d, 0) + 1
    return placed


def write_inp(inp: dn.NetworkInput, title: str = "") -> str:
    """The network as an EPANET file (interpretation 285): the junctions with their draws at the peak in L/s, the reservoirs at their
    lowest water levels, the pipes with their bores and C, one period, Hazen-Williams, and the nodes' places on the map."""
    draws = dn.junction_draws(inp).draws
    cs = dn.pipe_cs(inp)
    labels = dn.pipe_labels(inp.pipes)
    places = layout(inp)

    def clean(text: str) -> str:
        """A title line as EPANET keeps one, as written: not a section, not a comment, and at most 79 characters, cut at a word."""
        line = " ".join(text.replace(";", ",").split()).lstrip("[ ")
        return line if len(line) <= 79 else line[:79].rsplit(" ", 1)[0]

    lines = ["[TITLE]", clean(title or f"Distribution network {inp.mark}"),
             clean("The draws at the peak, each reservoir at its lowest water level"),
             clean(f"From CivilLabPro OS, distribution network engine {dn.ENGINE_VERSION}"), ""]
    lines += ["[JUNCTIONS]", f";{'ID':<16} {'Elev':>12} {'Demand':>14} Pattern"]
    lines += [f" {j.node:<16} {_fmt(j.ground_m, 3):>12} {_fmt(q, 6):>14}" for j, q in zip(inp.junctions, draws, strict=True)]
    lines += ["", "[RESERVOIRS]", f";{'ID':<16} {'Head':>12} Pattern"]
    lines += [f" {s.node:<16} {_fmt(s.level_m, 3):>12}" for s in inp.sources]
    lines += ["", "[PIPES]", f";{'ID':<16} {'Node1':<16} {'Node2':<16} {'Length':>12} {'Diameter':>10} {'Roughness':>10} MinorLoss Status"]
    for lab, p, c in zip(labels, inp.pipes, cs, strict=True):
        bore = p.internal_mm if p.internal_mm is not None else float(p.nominal_mm)
        lines.append(f" {lab:<16} {p.from_node:<16} {p.to_node:<16} {_fmt(p.length_m, 3):>12} {_fmt(bore, 3):>10} {_fmt(c, 3):>10} "
                     "0         Open")
    lines += ["", "[TIMES]", " Duration           0:00", " Hydraulic Timestep 1:00", " Pattern Timestep   1:00", " Report Timestep    1:00",
              " Start ClockTime    12 am", "", "[REPORT]", " Status             No", " Summary            No", " Page               0", "",
              "[OPTIONS]", " Units              LPS", " Headloss           H-W", " Specific Gravity   1.0", " Viscosity          1.0",
              " Trials             200", " Accuracy           0.0001", " Unbalanced         Stop", " Demand Multiplier  1.0",
              " Quality            None", "", "[COORDINATES]", f";{'Node':<16} {'X-Coord':>16} {'Y-Coord':>16}"]
    for n in [s.node for s in inp.sources] + [j.node for j in inp.junctions]:
        x, y = places[n]
        lines.append(f" {n:<16} {_fmt(x, 3):>16} {_fmt(y, 3):>16}")
    lines += ["", "[END]", ""]
    return "\n".join(lines)


def _hms(t: float) -> str:
    """Seconds as EPANET reads a time: h:mm, or h:mm:ss where not a whole minute."""
    t = int(round(t))
    h, m, sec = t // 3600, t % 3600 // 60, t % 60
    return f"{h}:{m:02d}" + (f":{sec:02d}" if sec else "")


def _ampm(hours_of_day: float) -> str:
    """A time of day as EPANET reads one with AM or PM: 12:00 AM midnight, 12:00 PM noon."""
    m = int(round(hours_of_day * 60.0)) % (24 * 60)
    h = m // 60
    return f"{(h % 12) or 12}:{m % 60:02d} {'AM' if h < 12 else 'PM'}"


def _unused(base: str, taken: set[str]) -> str:
    """An ID like base that none of taken is, at most 31 characters."""
    ident, k = base[:31], 1
    while ident in taken:
        k += 1
        ident = f"{base[:31 - len(str(k)) - 1]}-{k}"
    return ident


def write_eps_inp(inp: sm.SimulationInput, title: str = "") -> str:
    """The simulation as an EPANET file (interpretation 331): the junctions with their base demands in L/s and their patterns, the
    further demands, the reservoirs, the tanks as cylinders, the pipes with their bores, C and status, the pumps on their curves, the
    valves, the patterns, the controls, the pumps' efficiency, the times, Hazen-Williams, and the nodes' places on the map."""
    _, _, bases = sm.base_demands(inp)
    c_net = sm.network_c(inp)
    labels = sm.pipe_labels(inp.pipes)
    places = layout(inp)
    pats = sm.pattern_values(inp)
    curves = sm.curve_points(inp)
    speed = {pu.pump_id: pu.speed for pu in inp.pumps}
    kind = {**{i: "pipe" for i in labels}, **{pu.pump_id: "pump" for pu in inp.pumps}, **{v.valve_id: v.kind for v in inp.valves}}

    def clean(text: str) -> str:
        line = " ".join(text.replace(";", ",").split()).lstrip("[ ")
        return line if len(line) <= 79 else line[:79].rsplit(" ", 1)[0]

    lines = ["[TITLE]", clean(title or f"Extended period simulation {inp.mark}"),
             clean("Each junction's base demand by its pattern; the tanks as cylinders; the pumps on their curves"),
             clean(f"From CivilLabPro OS, extended period simulation engine {sm.ENGINE_VERSION}"), ""]
    lines += ["[JUNCTIONS]", f";{'ID':<16} {'Elev':>12} {'Demand':>14} Pattern"]
    lines += [f" {j.node:<16} {_fmt(j.ground_m, 4):>12} {_fmt(q, 6):>14} {j.pattern or ''}".rstrip()
              for j, q in zip(inp.junctions, bases, strict=True)]
    if inp.demands:  # as EPANET takes them, a junction's [DEMANDS] replace its demand, so its own comes first
        own = {j.node: (q, j.pattern) for j, q in zip(inp.junctions, bases, strict=True)}
        lines += ["", "[DEMANDS]", f";{'Junction':<16} {'Demand':>14} Pattern"]
        done: set[str] = set()
        for d in inp.demands:
            if d.node not in done:
                done.add(d.node)
                q, pid = own[d.node]
                lines.append(f" {d.node:<16} {_fmt(q, 6):>14} {pid or ''}".rstrip())
            lines.append(f" {d.node:<16} {_fmt(d.base_lps, 6):>14} {d.pattern or ''}".rstrip())
    lines += ["", "[RESERVOIRS]", f";{'ID':<16} {'Head':>12} Pattern"]
    lines += [f" {r.node:<16} {_fmt(r.level_m, 4):>12}" for r in inp.sources]
    lines += ["", "[TANKS]", f";{'ID':<16} {'Elevation':>12} {'InitLevel':>10} {'MinLevel':>10} {'MaxLevel':>10} {'Diameter':>10} MinVol"]
    lines += [f" {t.node:<16} {_fmt(t.floor_m, 4):>12} {_fmt(t.start_m, 4):>10} {_fmt(t.least_m, 4):>10} {_fmt(t.most_m, 4):>10} "
              f"{_fmt(t.diameter_m, 4):>10} 0" for t in inp.tanks]
    lines += ["", "[PIPES]", f";{'ID':<16} {'Node1':<16} {'Node2':<16} {'Length':>12} {'Diameter':>10} {'Roughness':>10} MinorLoss Status"]
    for lab, p in zip(labels, inp.pipes, strict=True):
        bore = p.internal_mm if p.internal_mm is not None else float(p.nominal_mm)
        status = {"open": "Open", "closed": "Closed", "cv": "CV"}[p.status]
        lines.append(f" {lab:<16} {p.from_node:<16} {p.to_node:<16} {_fmt(p.length_m, 4):>12} {_fmt(bore, 3):>10} "
                     f"{_fmt(c_net if p.c is None else p.c, 3):>10} 0         {status}")
    if inp.pumps:
        lines += ["", "[PUMPS]", f";{'ID':<16} {'Node1':<16} {'Node2':<16} Parameters"]
        lines += [f" {pu.pump_id:<16} {pu.from_node:<16} {pu.to_node:<16} HEAD {pu.curve}" + (f" SPEED {_fmt(pu.speed, 6)}" if pu.speed != 1 else "")
                  for pu in inp.pumps]
    if inp.valves:
        lines += ["", "[VALVES]", f";{'ID':<16} {'Node1':<16} {'Node2':<16} {'Diameter':>10} Type {'Setting':>12} MinorLoss"]
        lines += [f" {v.valve_id:<16} {v.from_node:<16} {v.to_node:<16} {_fmt(v.diameter_mm, 3):>10} {v.kind.upper():<4} "
                  f"{_fmt(v.setting, 6):>12} {_fmt(v.minor_k, 6)}" for v in inp.valves]
    status_lines = [f" {pu.pump_id:<16} Closed" for pu in inp.pumps if pu.status == "closed"]
    status_lines += [f" {v.valve_id:<16} {v.status.capitalize()}" for v in inp.valves if v.status != "active"]
    if status_lines:
        lines += ["", "[STATUS]", f";{'ID':<16} Status/Setting", *status_lines]
    if pats:
        lines += ["", "[PATTERNS]", f";{'ID':<16} Multipliers"]
        for pid, vals in pats.items():
            lines += [f" {pid:<16} " + " ".join(f"{_fmt(x, 6):>10}" for x in vals[k:k + 6]) for k in range(0, len(vals), 6)]
    own_eff = {pu.pump_id: _unused(f"{pu.pump_id}-EFF", set(curves)) for pu in inp.pumps if pu.efficiency_pct is not None}
    if curves or own_eff:
        lines += ["", "[CURVES]", f";{'ID':<16} {'X-Value':>12} {'Y-Value':>12}"]
        lines += [f" {cid:<16} {_fmt(x, 6):>12} {_fmt(y, 6):>12}" for cid, pts in curves.items() for x, y in pts]
        lines += [f" {own_eff[pu.pump_id]:<16} {1:>12} {_fmt(pu.efficiency_pct or 0.0, 3):>12}" for pu in inp.pumps if pu.pump_id in own_eff]
    if inp.controls:
        lines += ["", "[CONTROLS]"]
        for c in inp.controls:
            k = kind[c.link]
            if c.action == "closed":
                word = "CLOSED"
            elif c.action == "open":
                word = "OPEN" if k != "pump" or speed[c.link] == 1 else _fmt(speed[c.link], 6)  # EPANET opens a pump at its rated speed
            else:
                word = _fmt(float(c.setting or 0.0), 6)
            if c.when in ("below", "above"):
                lines.append(f" LINK {c.link} {word} IF NODE {c.node} {c.when.upper()} {_fmt(c.value, 6)}")
            elif c.when == "time":
                lines.append(f" LINK {c.link} {word} AT TIME {_fmt(c.value, 6)}")
            else:
                lines.append(f" LINK {c.link} {word} AT CLOCKTIME {_ampm(c.value)}")
    lines += ["", "[ENERGY]", f" Global Efficiency  {_fmt(inp.efficiency_pct, 3)}"]
    lines += [f" Pump {pid} Efficiency {cid}" for pid, cid in own_eff.items()]
    step = inp.step_min * 60.0
    lines += ["", "[TIMES]", f" Duration           {_hms(inp.duration_h * 3600.0)}", f" Hydraulic Timestep {_hms(step)}",
              f" Pattern Timestep   {_hms(inp.pattern_step_min * 60.0)}", f" Report Timestep    {_hms(step)}",
              f" Start ClockTime    {_ampm(inp.start_clock_h)}", "", "[REPORT]", " Status             No", " Summary            No",
              " Page               0", "", "[OPTIONS]", " Units              LPS", " Headloss           H-W"]
    if inp.default_pattern:
        lines.append(f" Pattern            {inp.default_pattern}")
    elif "1" in pats:  # EPANET's default pattern is 1: name one the file lacks, so a demand without a pattern stays steady
        lines.append(f" Pattern            {_unused('NONE', set(pats))}")
    lines += [" Specific Gravity   1.0", " Viscosity          1.0", " Trials             200", " Accuracy           0.0001",
              " Unbalanced         Stop", " Demand Multiplier  1.0", " Quality            None", "", "[COORDINATES]",
              f";{'Node':<16} {'X-Coord':>16} {'Y-Coord':>16}"]
    for n in [r.node for r in inp.sources] + [t.node for t in inp.tanks] + [j.node for j in inp.junctions]:
        x, y = places[n]
        lines.append(f" {n:<16} {_fmt(x, 3):>16} {_fmt(y, 3):>16}")
    lines += ["", "[END]", ""]
    return "\n".join(lines)
