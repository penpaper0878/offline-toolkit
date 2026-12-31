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
        if net.units not in FLOW_UNITS:
            self.refused.append(f"The file's flow units, {net.units}, are none of EPANET's ({', '.join(FLOW_UNITS)}).")
        if net.headloss not in ("H-W", "HW"):
            how = HEADLOSS.get(net.headloss, net.headloss)
            self.refused.append(f"The file works the loss of head by {how}: the network design works it by Hazen-Williams only, with "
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
            else:
                continue
            if t is None or t < 0:
                self.bad(line, f"the {what}, {' '.join(line.fields[1:])!r}, is not a time.")
            elif what == "duration":
                net.duration = t
            elif what == "pattern timestep":
                if t <= 0:
                    self.bad(line, "the pattern timestep must be more than nought.")
                else:
                    net.step = t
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

    def _status(self) -> None:
        pipes = {p.id: p for p in self.net.pipes}
        for line in self.sec.get("STATUS", []):
            p = pipes.get(line.fields[0])
            if p is None or len(line.fields) < 2:
                continue  # a pump's or a valve's, refused with it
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
        return f"The {'pipe' if name == 'pipe_id' else 'node'} ID {value!r} is not one the design takes: {dn.ID_RULE}."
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
                       "file again.")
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


# --- Writing a file ---------------------------------------------------------------------------------------------------------------------

def layout(inp: dn.NetworkInput) -> dict[str, tuple[float, float]]:
    """Each node's place on the map: its coordinates where entered; a node without, placed by its neighbours already placed, around
    their middle; a part of the network with none placed, in rows by the pipes from its reservoirs, beside the rest."""
    ids = [s.node for s in inp.sources] + [j.node for j in inp.junctions]
    known = set(ids)
    placed = {c.node: (c.x, c.y) for c in inp.coordinates if c.node in known}
    nbrs: dict[str, list[str]] = {n: [] for n in ids}
    for p in inp.pipes:
        nbrs[p.from_node].append(p.to_node)
        nbrs[p.to_node].append(p.from_node)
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
        layer = {n: 0 for n in [s.node for s in inp.sources] if n in rest}
        queue = list(layer)
        while queue:  # rows by the number of pipes from a reservoir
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
