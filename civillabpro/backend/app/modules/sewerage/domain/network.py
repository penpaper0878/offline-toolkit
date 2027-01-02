"""Sewer network of a sewerage scheme: the gravity sewers of a branched network, designed reach by reach from its heads down to its
outfalls, to the CPHEEO Manual on Sewerage and Sewage Treatment Systems (2013).

* the flows: each reach carries the sewage of the population it takes in and of every reach above it, the water supplied per head
  times the share that reaches the sewers, at the peak factor for the population it serves, with the infiltration into the sewers
  at and above it and any other flow entered, in the design year and in the first year of the scheme (interpretations 332, 333);
* the sewers: each reach the least bore offered, not smaller than the least bore or a sewer arriving, that carries its design peak
  within the depth of flow allowed (0.8 of the bore) at a velocity within the greatest (3.0 m/s), by Manning's formula for a pipe
  running part full, in the kernel ``engineering/sewers.py`` (interpretations 334, 336);
* the slopes: the least that gives the self-cleansing velocities, 0.6 m/s at the present peak and 0.8 m/s at the design peak, keeps
  the least cover at the reach's lower end and carries the flow, following steeper ground; a reach whose flow is too small for the
  self-cleansing velocities within the steepest slope sought for them (1 in 100) is laid no steeper than that, or the ground, asks,
  and flushed (interpretations 335, 336);
* the levels: the inverts down the network, each sewer leaving a manhole with its crown at or below the lowest crown arriving (or
  its invert at or below the lowest invert), the drops at the manholes, and a drop connection where an arriving sewer's invert is
  more than 0.6 m above the one leaving; the cover, the depth to the invert at every manhole and the spacing of the manholes checked
  (interpretations 337, 338);
* the main sewer, from the outfall up the arriving sewer of the greatest flow to its head, and its longitudinal section
  (interpretation 339).

The manual's clause and table numbers are not confirmed: its values are cited to the manual as a whole (D53).

Worked example (the defaults): the main and branch sewers of zone 1 of Sahyadri Nagar, a trunk of eleven reaches from MH1 to the
outfall at MH12 with three branches joining it, twenty reaches of 30 m serving 8,850 persons in 2058, 30 years after 2028, at 80 per
cent of 135 lpcd (illustrative ground levels and populations). The outfall's reach carries 33.22 L/s at the design peak in a 250 mm
reinforced concrete sewer at 1 in 247, the slope that brings it to the least cover at MH12; eight reaches at the heads of the trunk
and the branches, too small a flow for the self-cleansing velocities, are flushed. Across the flat ground from MH4 to MH8 the trunk is laid at its self-cleansing
slopes and deepens, to 1.87 m at MH8, where branch B, coming down steeper ground, enters by a drop connection of 0.66 m.
tests/handcheck/check_sewer_network.py reproduces the design independently.

Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.engineering import cpheeo_sewerage as cps
from app.engineering import sewers as sw
from app.engineering.charts import distance_ticks
from app.engineering.trace import CalcSheet

ELEMENT_TYPE = "sewer_network"
ENGINE_VERSION = "1.0.0"
REF = cps.CODE
CODE_BASIS = (REF,)

MOST_MANHOLES, MOST_REACHES, MOST_BORES = 600, 500, 40
MOST_NAMED = 20  # a note names at most this many manholes or reaches, then counts the rest
SECONDS_A_DAY = 86_400.0
TOL = 1e-9
# An ID as EPANET and SWMM take one: up to 31 printable characters, none of them a space, a double quote or a semicolon, and not
# starting with "["
ID_PATTERN = r'^[!#-:<-Z\\-~][!#-:<-~]{0,30}$'
ID_RULE = 'up to 31 letters, digits or signs, with no space, double quote or semicolon, and not starting with "["'

Material = Literal["rcc", "vitrified_clay", "plastic"]
MATERIAL_LABELS = {k: f"{label} (n {n:g})" for k, (label, n) in cps.MATERIALS.items()}
Match = Literal["crowns", "inverts"]
MATCH_LABELS = {"crowns": "Crowns: the crown leaving at or below the lowest crown arriving",
                "inverts": "Inverts: the invert leaving at or below the lowest invert arriving"}
Infiltration = Literal["length", "share"]
INFILTRATION_LABELS = {"length": "Per kilometre of sewer", "share": "A share of the average flow"}

# The supply per head and the years taken from a saved water demand (D97)
IMPORT_WATER = {"element_type": "water_demand", "title": "Water demand",
                "fields": {"water_supply_lpcd": "per_capita", "first_year": "first_year", "design_year": "last_year",
                           "present_pct": "first_share_pct"}}


def _f(default: Any, title: str, group: str, unit: str = "", labels: dict[str, str] | None = None, year: bool = False,
       show_if: dict[str, Any] | None = None, blank: str | None = None, invalid: str | None = None, row_label: bool = False,
       import_from: dict[str, Any] | None = None, **kw: Any) -> Any:
    """A field with the property grid's metadata."""
    extra: dict[str, Any] = {"group": group, "unit": unit}
    for key, value in (("labels", labels), ("show_if", show_if), ("blank", blank), ("invalid", invalid), ("import_from", import_from)):
        if value:
            extra[key] = value
    if year:
        extra["year"] = True
    if row_label:
        extra["row_label"] = True
    return Field(default, title=title, json_schema_extra=extra, **kw)


def _as_id(value: Any) -> Any:
    """An ID as text: a whole number typed reads as its digits."""
    if isinstance(value, bool):
        return value  # refused as it stands
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return value.strip() if isinstance(value, str) else value


def _cap(text: str) -> str:
    """The first letter raised and the rest as written."""
    return text[:1].upper() + text[1:]


def _id_key(name: str) -> tuple[int, int, str]:
    """IDs in a note in their natural order: 2 before 10, numbers before names."""
    return (0, int(name), "") if name.isdigit() else (1, 0, name)


def _things(word: str, ids: list[str], most: int | None = MOST_NAMED) -> str:
    """Reach 3; reaches 3 and 7; manholes MH3, MH7 and MH9; past ``most``, the first of them and how many more."""
    plural = word + ("es" if word.endswith("h") else "s")
    if len(ids) == 1:
        return f"{word} {ids[0]}"
    if most is not None and len(ids) > most:
        return f"{plural} " + ", ".join(ids[:most]) + f" and {len(ids) - most} more"
    return f"{plural} " + ", ".join(ids[:-1]) + f" and {ids[-1]}"


def _id(default: str, title: str) -> Any:
    return _f(default, title, "Network", invalid=f"An ID: {ID_RULE}.", pattern=ID_PATTERN)


class ManholeRow(BaseModel):
    """A manhole: at the head of a sewer, where sewers meet or change, and at an outfall."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    manhole: str = _id("MH1", "Manhole")
    ground_m: float = _f(586.0, "Ground", "Network", "m", ge=-500, le=9000)

    _id_v = field_validator("manhole", mode="before")(_as_id)


class ReachRow(BaseModel):
    """A sewer from one manhole down to the next."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    reach_id: str | None = _f(None, "Reach", "Network", blank="row number", invalid=f"An ID: {ID_RULE}.", row_label=True,
                              pattern=ID_PATTERN, description="The reach's ID; blank: its row number")
    from_mh: str = _id("MH1", "From")
    to_mh: str = _id("MH2", "To")
    length_m: float = _f(30.0, "Length", "Network", "m", gt=0, le=1000)
    population: int = _f(300, "Population", "Network", ge=0, le=10_000_000,
                         description="Taken in along the reach in the design year, from the houses and lanes draining to it")
    flow_lps: float | None = _f(None, "Other flow", "Network", "L/s", blank="none", ge=0, le=10_000,
                                description="At its peak, taken in at the reach's head besides the population's: an institution's, an "
                                            "industry's, or a sewer's from beyond the network")
    bore_mm: float | None = _f(None, "Bore", "Network", "mm", blank="designed", ge=100, le=3000,
                               description="The bore the reach is laid in, where it is not to be designed: it is checked instead")

    _id_v = field_validator("reach_id", "from_mh", "to_mh", mode="before")(_as_id)


class BoreRow(BaseModel):
    """An internal diameter the pipes are made in."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    bore_mm: float = _f(200.0, "Bore", "Sewers", "mm", ge=100, le=3000)


_MANHOLES = (("MH1", 586.40), ("MH2", 586.10), ("MH3", 585.80), ("MH4", 585.50), ("MH5", 585.44), ("MH6", 585.38), ("MH7", 585.34),
             ("MH8", 585.42), ("MH9", 585.10), ("MH10", 584.80), ("MH11", 584.55), ("MH12", 584.35),
             ("MH13", 587.00), ("MH14", 586.50), ("MH15", 586.00),
             ("MH16", 588.40), ("MH17", 587.50), ("MH18", 586.70), ("MH19", 585.95),
             ("MH20", 585.30), ("MH21", 585.05))
_REACHES = (("MH1", "MH2", 350), ("MH2", "MH3", 400), ("MH3", "MH4", 450), ("MH4", "MH5", 500), ("MH5", "MH6", 500), ("MH6", "MH7", 550),
            ("MH7", "MH8", 550), ("MH8", "MH9", 600), ("MH9", "MH10", 600), ("MH10", "MH11", 650), ("MH11", "MH12", 700),
            ("MH13", "MH14", 300), ("MH14", "MH15", 350), ("MH15", "MH4", 400),
            ("MH16", "MH17", 250), ("MH17", "MH18", 300), ("MH18", "MH19", 350), ("MH19", "MH8", 400),
            ("MH20", "MH21", 300), ("MH21", "MH10", 350))


class SewerNetworkInput(BaseModel):
    """Everything the sewer network reads. Levels and lengths in metres, bores in millimetres."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("Sahyadri Nagar sewer zone 1", "Network", "Scheme", min_length=1, max_length=40)
    first_year: int = _f(2028, "First year of the scheme", "Scheme", year=True, ge=1900, le=2200,
                         description="The year the sewers are commissioned: the present flows, for the self-cleansing velocity")
    design_year: int = _f(2058, "Design year", "Scheme", year=True, ge=1900, le=2200,
                          description="The year of the populations taken in: the manual designs sewers for 30 years")
    water_source: str = _f("Water demand Sahyadri Nagar", "Source of the supply", "Flow", max_length=120, import_from=IMPORT_WATER,
                           description="The water demand the supply per head, the years and the share of the population are from, "
                                       "recorded on the sheet; filled when they are taken from one")
    water_supply_lpcd: float = _f(135.0, "Water supplied per head", "Flow", "lpcd", gt=0, le=1000,
                                  description="The supply to the consumers, the losses excluded: the water demand's per capita supply")
    return_pct: float = _f(cps.RETURN_PCT, "Sewage", "Flow", "% of the water", gt=0, le=100,
                           description="The share of the water supplied that reaches the sewers: 80 per cent as commonly published")
    present_pct: float = _f(64.44, "Population in the first year", "Flow", "% of the design year's", gt=0, le=100,
                            description="Of each reach's population in the design year: the forecast's figure for the first year over "
                                        "that for the design year")
    peak_factor: float | None = _f(None, "Peak factor", "Flow", blank="by population", ge=1, le=6,
                                   description="Of the average flow; blank: for the population each reach serves, 3.0 up to 20,000, 2.5 "
                                               "to 50,000, 2.25 to 7,50,000, 2.0 above")
    infiltration: Infiltration = _f("length", "Infiltration", "Flow", labels=INFILTRATION_LABELS,
                                    description="The ground water entering the sewers through their joints and the manholes")
    infiltration_lkmd: float = _f(5000.0, "Infiltration per kilometre", "Flow", "L/km/d", show_if={"infiltration": "length"},
                                  ge=0, le=100_000, description="Of the sewers at and above a reach, for the ground water expected")
    infiltration_pct: float = _f(10.0, "Infiltration, share", "Flow", "% of the average", show_if={"infiltration": "share"},
                                 ge=0, le=100, description="Of the average flow of the design year, the same in the first year")
    material: Material = _f("rcc", "Pipe material", "Sewers", labels=MATERIAL_LABELS)
    manning_n: float | None = _f(None, "Manning's n", "Sewers", blank="by material", ge=0.008, le=0.03,
                                 description="For every sewer, at every depth; blank: the material's")
    bores: list[BoreRow] = _f([BoreRow(bore_mm=float(b)) for b in cps.RCC_BORES], "Bores offered", "Sewers", min_length=1,
                              max_length=MOST_BORES, description="The internal diameters the pipes are made in, smallest first")
    least_bore_mm: float = _f(200.0, "Least bore", "Sewers", "mm", ge=100, le=3000,
                              description="Of a public sewer, as the authority takes it for the town")
    depth_ratio: float = _f(cps.DEPTH_RATIO, "Depth of flow at the design peak", "Sewers", "of the bore", ge=0.3, le=0.9,
                            description="The most, as a fraction of the bore: 0.8 as commonly published")
    v_present: float = _f(cps.V_SELF_PRESENT, "Self-cleansing velocity at the present peak", "Sewers", "m/s", ge=0.3, le=1.5)
    v_design: float = _f(cps.V_SELF_DESIGN, "Self-cleansing velocity at the design peak", "Sewers", "m/s", ge=0.3, le=1.5)
    v_max: float = _f(cps.V_MAX, "Greatest velocity", "Sewers", "m/s", ge=1.0, le=6.0, description="At the design peak")
    flush_one_in: float = _f(100.0, "Steepest slope for self-cleansing, 1 in", "Sewers", ge=5, le=5000,
                             description="A reach needing a steeper slope for the self-cleansing velocities, its flow too small, is "
                                         "laid at this one and flushed")
    cover_m: float = _f(1.0, "Least cover", "Levels", "m", ge=0.3, le=5,
                        description="From the ground to the crown of the bore, at both ends of every reach")
    max_depth_m: float = _f(6.0, "Greatest depth to the invert", "Levels", "m", ge=1, le=20,
                            description="At a manhole: beyond it a pumping station, or tunnelling, is considered")
    match: Match = _f("crowns", "Sewers at a manhole", "Levels", labels=MATCH_LABELS)
    fall_mm: float = _f(0.0, "Fall through a manhole", "Levels", "mm", ge=0, le=500,
                        description="Of the invert leaving below that matched, for the losses at a manhole")
    manholes: list[ManholeRow] = _f([ManholeRow(manhole=m, ground_m=g) for m, g in _MANHOLES], "Manholes", "Network", min_length=2,
                                    max_length=MOST_MANHOLES, description="Each manhole: its ID and its ground level")
    reaches: list[ReachRow] = _f([ReachRow(from_mh=a, to_mh=b, length_m=30.0, population=p) for a, b, p in _REACHES], "Reaches", "Network",
                                 min_length=1, max_length=MOST_REACHES,
                                 description="Each sewer from a manhole down to the next, by their IDs: its length, the population it "
                                             "takes in, any other flow, and its bore where it is not to be designed")

    @model_validator(mode="after")
    def _consistent(self) -> SewerNetworkInput:
        if self.design_year <= self.first_year:
            raise ValueError("The design year must come after the first year of the scheme.")
        if max(self.v_present, self.v_design) >= self.v_max:
            raise ValueError("The self-cleansing velocities must be less than the greatest velocity.")
        bores = [b.bore_mm for b in self.bores]
        if any(b >= c for b, c in zip(bores, bores[1:], strict=False)):
            raise ValueError("Enter the bores offered smallest first, each once.")
        if self.least_bore_mm > bores[-1]:
            raise ValueError(f"None of the bores offered is as large as the least bore, {self.least_bore_mm:g} mm.")
        tree = network_tree(self)
        flows = reach_flows(self, tree)
        dry = [tree.labels[k] for k, q in enumerate(flows.design) if q <= 0.0]
        if dry:
            raise ValueError(f"{_cap(_things('reach', dry))} {'carries' if len(dry) == 1 else 'carry'} no sewage at the design peak: enter "
                             "the population taken in above, another flow, or the infiltration.")
        return self


@dataclass(frozen=True)
class Tree:
    """The network's reaches in order from its heads down, each after every reach arriving at its upper manhole; the reaches arriving
    at each manhole and the one leaving it; the manholes' ground levels; and each reach's name."""

    order: list[int]
    arriving: dict[str, list[int]]
    leaving: dict[str, int]
    ground: dict[str, float]
    labels: list[str]


def reach_labels(reaches: Sequence[Any]) -> list[str]:
    """Each reach's name: its ID, or its row's number where it has none."""
    return [r.reach_id or str(k) for k, r in enumerate(reaches, 1)]


def network_tree(inp: SewerNetworkInput) -> Tree:
    """The network as a tree draining to its outfalls; ValueError where it is not one."""
    return tree_of(inp.manholes, inp.reaches)


def tree_of(manholes: Sequence[ManholeRow], reaches: Sequence[Any]) -> Tree:
    """Manholes and the reaches between them (rows with a reach_id, from_mh and to_mh, a network's or the manholes' element's) as a
    tree draining to its outfalls; ValueError where they are not one."""
    ids = [m.manhole for m in manholes]
    seen: set[str] = set()
    twice = sorted({i for i in ids if i in seen or seen.add(i)}, key=_id_key)  # type: ignore[func-returns-value]
    if twice:
        raise ValueError(f"{_cap(_things('manhole', twice))} {'is' if len(twice) == 1 else 'are'} entered more than once: name each "
                         "manhole apart.")
    labels = reach_labels(reaches)
    named: set[str] = set()
    again = sorted({lab for lab in labels if lab in named or named.add(lab)}, key=_id_key)  # type: ignore[func-returns-value]
    if again:
        raise ValueError(f"{_cap(_things('reach', again))} {'is' if len(again) == 1 else 'are'} named more than once: give each reach "
                         "an ID of its own, or leave it blank for the row's number.")
    known = set(ids)
    arriving: dict[str, list[int]] = {m: [] for m in ids}
    leaving: dict[str, int] = {}
    for k, (lab, r) in enumerate(zip(labels, reaches, strict=True)):
        if r.from_mh == r.to_mh:
            raise ValueError(f"Reach {lab} runs from manhole {r.from_mh} to itself.")
        for end in (r.from_mh, r.to_mh):
            if end not in known:
                raise ValueError(f"Reach {lab} joins {end}, which is not a manhole entered.")
        if r.from_mh in leaving:
            raise ValueError(f"Two reaches leave manhole {r.from_mh}, {labels[leaving[r.from_mh]]} and {lab}: a manhole drains by one sewer.")
        leaving[r.from_mh] = k
        arriving[r.to_mh].append(k)
    idle = sorted((m for m in ids if m not in leaving and not arriving[m]), key=_id_key)
    if idle:
        raise ValueError(f"{_cap(_things('manhole', idle))} {'joins' if len(idle) == 1 else 'join'} no reach: join "
                         f"{'it' if len(idle) == 1 else 'them'} to the network or take {'it' if len(idle) == 1 else 'them'} out.")
    pending = {k: len(arriving[r.from_mh]) for k, r in enumerate(reaches)}
    ready = deque(k for k in range(len(reaches)) if pending[k] == 0)
    order: list[int] = []
    while ready:
        k = ready.popleft()
        order.append(k)
        nxt = leaving.get(reaches[k].to_mh)
        if nxt is not None:
            pending[nxt] -= 1
            if pending[nxt] == 0:
                ready.append(nxt)
    if len(order) < len(reaches):
        done = set(order)
        k = next(k for k in range(len(reaches)) if k not in done)
        loop: list[int] = []
        while k not in loop:  # follow the sewers down from a reach never reached: they come round to a reach already passed
            loop.append(k)
            k = leaving[reaches[k].to_mh]
        ring = [labels[j] for j in loop[loop.index(k):]]
        raise ValueError(f"{_cap(_things('reach', ring))} form a loop: sewage must flow down to an outfall, a manhole no sewer leaves.")
    return Tree(order, arriving, leaving, {m.manhole: m.ground_m for m in manholes}, labels)


def manning_n(inp: SewerNetworkInput) -> float:
    """Manning's n: as entered, or by the material."""
    return cps.MATERIALS[inp.material][1] if inp.manning_n is None else inp.manning_n


@dataclass(frozen=True)
class Flows:
    """Each reach's flows (interpretations 332, 333): the population it serves in the design year, the length of sewer at and above it
    (m), the other flows taken in above it (L/s); the sewage per head (lpcd); the peak factors, average and peak flows in the design
    year and the first year, and the infiltration (L/s)."""

    served: list[float]
    length_up: list[float]
    other: list[float]
    per_head: float
    factor: list[float | None]
    average: list[float]
    present_served: list[float]
    present_factor: list[float | None]
    present_average: list[float]
    infiltration: list[float]
    design: list[float]
    present: list[float]


def reach_flows(inp: SewerNetworkInput, tree: Tree) -> Flows:
    """The flows down the network, reach by reach: P the population served, Q_a = P q / 86 400 with q the sewage per head, the peak
    factor k for P, the infiltration Q_i and the other flows Q_o, the design peak Q_d = k Q_a + Q_i + Q_o; the same at the first
    year for P_0, the share entered of P, with the same Q_i and Q_o."""
    rs = inp.reaches
    m = len(rs)
    served, length_up, other = [0.0] * m, [0.0] * m, [0.0] * m
    for k in tree.order:
        r = rs[k]
        up = tree.arriving[r.from_mh]
        served[k] = r.population + sum(served[j] for j in up)
        length_up[k] = r.length_m + sum(length_up[j] for j in up)
        other[k] = (r.flow_lps or 0.0) + sum(other[j] for j in up)
    q = inp.water_supply_lpcd * inp.return_pct / 100.0
    share = inp.present_pct / 100.0

    def factor(p: float) -> float | None:
        if p <= 0.0:
            return None
        return cps.peak_factor(p) if inp.peak_factor is None else inp.peak_factor

    factors = [factor(p) for p in served]
    average = [p * q / SECONDS_A_DAY for p in served]
    p0 = [p * share for p in served]
    factors0 = [factor(p) for p in p0]
    average0 = [p * q / SECONDS_A_DAY for p in p0]
    if inp.infiltration == "length":
        infil = [inp.infiltration_lkmd * L / 1000.0 / SECONDS_A_DAY for L in length_up]
    else:
        infil = [inp.infiltration_pct / 100.0 * a for a in average]
    design = [(f or 0.0) * a + i + o for f, a, i, o in zip(factors, average, infil, other, strict=True)]
    present = [(f or 0.0) * a + i + o for f, a, i, o in zip(factors0, average0, infil, other, strict=True)]
    return Flows(served, length_up, other, q, factors, average, p0, factors0, average0, infil, design, present)


def lay(s: float, lo: float, hi: float) -> float:
    """A slope laid as 1 in a whole number (interpretation 336): the nearest at or steeper than s within hi, or else the nearest at or
    flatter than s within lo; s itself where neither lies within them, or where it is steeper than 1 in 2."""
    if s >= 0.5:
        return s
    steep = math.floor(1.0 / s + TOL)
    if steep >= 1 and 1.0 / steep <= hi * (1.0 + TOL):
        return 1.0 / steep
    flat = math.ceil(1.0 / s - TOL)
    if 1.0 / flat >= lo * (1.0 - TOL):
        return 1.0 / flat
    return s


@dataclass(frozen=True)
class Laid:
    """A reach as designed: its bore (mm), the slope laid, its inverts at the upper and lower manholes, the slope its self-cleansing
    velocities need, whether it is flushed, whether its bore carries its peak within the depth of flow at a velocity within the
    greatest, and its flows at the design and the present peaks."""

    bore: float
    slope: float
    invert_up: float
    invert_down: float
    self_slope: float
    flushed: bool
    fits: bool
    design: sw.Flow
    present: sw.Flow


@dataclass(frozen=True)
class Option:
    """A bore tried for a reach (interpretation 336): the slopes that carry its peak, the greater of the design and the present
    peaks, within the depth of flow (s_cap) and that give that peak the greatest velocity (s_hi, None where every depth is faster),
    that keep the least cover at the lower end from the highest invert the upper manhole allows (s_cover, from il_max), and that give
    the self-cleansing velocities (s_self), sought up to the steepest slope for them (s_seek)."""

    bore: float
    s_cap: float
    s_hi: float | None
    il_max: float
    s_cover: float
    s_self: float
    s_seek: float

    @property
    def fits(self) -> bool:
        """It carries the peak within the depth of flow at a velocity within the greatest."""
        return self.s_hi is not None and self.s_cap <= self.s_hi * (1.0 + TOL)

    @property
    def wanted(self) -> float:
        """The slope the ground and the self-cleansing velocities give: the least cover at the lower end, the velocities up to the
        steepest slope for them."""
        return max(self.s_cover, self.s_seek)


def reach_option(inp: SewerNetworkInput, tree: Tree, flows: Flows, k: int, laid: dict[int, Laid], bore: float) -> Option:
    r = inp.reaches[k]
    n = manning_n(inp)
    q_d, q_0 = flows.design[k] / 1000.0, flows.present[k] / 1000.0  # m3/s
    q_top = max(q_d, q_0)  # the present peak the greater where the peak factor steps up at the smaller population
    d = bore / 1000.0
    fall = inp.fall_mm / 1000.0
    limits = [tree.ground[r.from_mh] - inp.cover_m - d]
    for j in tree.arriving[r.from_mh]:
        a = laid[j]  # crowns matched, never the invert leaving above one arriving (a bore entered smaller than one arriving)
        limits.append(a.invert_down + (min(0.0, a.bore / 1000.0 - d) if inp.match == "crowns" else 0.0) - fall)
    il_max = min(limits)
    s_self = max(sw.slope_at_velocity(q_d, d, n, inp.v_design) or 0.0, sw.slope_at_velocity(q_0, d, n, inp.v_present) or 0.0)
    return Option(bore, sw.slope_for_depth(q_top, d, n, inp.depth_ratio), sw.slope_at_velocity(q_top, d, n, inp.v_max), il_max,
                  (il_max - (tree.ground[r.to_mh] - inp.cover_m - d)) / r.length_m, s_self, min(s_self, 1.0 / inp.flush_one_in))


def design_reach(inp: SewerNetworkInput, tree: Tree, flows: Flows, k: int, laid: dict[int, Laid]) -> Laid:
    """One reach, its arriving reaches designed (interpretations 336, 337). Its bore is the least offered, no smaller than the least
    bore or a sewer arriving, that carries the peak within the depth of flow at the slope the ground and the self-cleansing velocities
    give, within the greatest velocity; where none does, the largest that fits, steepened to carry the peak; where none fits, the
    largest. Its slope is the steepest of those three, no steeper than the greatest velocity allows, laid as 1 in a whole number; the
    upper invert the highest the manhole allows, or lower where the slope must be flatter than the ground."""
    r = inp.reaches[k]
    n = manning_n(inp)
    q_d, q_0 = flows.design[k] / 1000.0, flows.present[k] / 1000.0  # m3/s
    d_up = max((laid[j].bore for j in tree.arriving[r.from_mh]), default=0.0)
    offered = [b.bore_mm for b in inp.bores]
    if r.bore_mm is not None:
        candidates = [r.bore_mm]
    else:
        least = max(inp.least_bore_mm, d_up)
        candidates = [b for b in offered if b >= least - TOL] or [offered[-1]]
    op: Option | None = None
    last: Option | None = None  # the largest tried that fits
    for b in candidates:  # smallest first, to the first that serves
        o = reach_option(inp, tree, flows, k, laid, b)
        if o.fits:
            last = o
            if o.s_cap <= o.wanted * (1.0 + TOL):
                op = o
                break
    if op is None:
        op = last if last is not None else reach_option(inp, tree, flows, k, laid, candidates[-1])
    d = op.bore / 1000.0
    hi = op.s_hi if op.fits and op.s_hi is not None else op.s_cap  # a bore too small is laid where it carries its flow within the depth
    s = min(max(op.s_cap, op.wanted), hi)
    s = lay(s, max(op.s_cap, min(op.s_seek, hi)), hi)
    il_up = min(op.il_max, tree.ground[r.to_mh] - inp.cover_m - d + s * r.length_m)
    f_d, f_0 = sw.flow(q_d, d, s, n), sw.flow(q_0, d, s, n)
    if f_d is None or f_0 is None:  # not reached: the slope carries the peak within the depth
        raise ValueError(f"Reach {tree.labels[k]} cannot carry its flow.")
    return Laid(op.bore, s, il_up, il_up - s * r.length_m, op.s_self, s < op.s_self * (1.0 - TOL), op.fits, f_d, f_0)


def design_reaches(inp: SewerNetworkInput, tree: Tree, flows: Flows) -> list[Laid]:
    """Every reach, from the heads down."""
    laid: dict[int, Laid] = {}
    for k in tree.order:
        laid[k] = design_reach(inp, tree, flows, k, laid)
    return [laid[k] for k in range(len(inp.reaches))]


@dataclass(frozen=True)
class Manhole:
    """A manhole as the sewers leave it: the invert leaving (at an outfall, the lowest arriving), the lowest invert arriving, the
    greatest drop from a sewer arriving to the one leaving, the depth to the lowest invert, and its kind."""

    invert: float
    lowest_in: float | None
    drop: float | None
    depth: float
    kind: str


def manhole_levels(inp: SewerNetworkInput, tree: Tree, laid: list[Laid]) -> dict[str, Manhole]:
    out: dict[str, Manhole] = {}
    for m in (row.manhole for row in inp.manholes):
        arr = [laid[j].invert_down for j in tree.arriving[m]]
        lv = tree.leaving.get(m)
        invert = laid[lv].invert_up if lv is not None else min(arr)
        drop = max(a - invert for a in arr) if arr and lv is not None else None
        if lv is None:
            kind = "outfall"
        elif not arr:
            kind = "head"
        elif drop is not None and drop > cps.DROP_M + TOL:
            kind = "drop"
        elif len(arr) > 1:
            kind = "junction"
        else:
            kind = "through"
        out[m] = Manhole(invert, min(arr) if arr else None, drop, tree.ground[m] - invert, kind)
    return out


def main_sewer(inp: SewerNetworkInput, tree: Tree, flows: Flows) -> list[int]:
    """The main sewer (interpretation 339): from the outfall taking the greatest flow, up the arriving reach of the greatest design
    flow (then the longest sewer above it, then the first entered) to a head; its reaches from the head down."""
    outfalls = [m.manhole for m in inp.manholes if m.manhole not in tree.leaving]

    def best(ks: list[int]) -> int:
        return max(ks, key=lambda j: (flows.design[j], flows.length_up[j], -j))

    m = max(outfalls, key=lambda o: (sum(flows.design[j] for j in tree.arriving[o]), -outfalls.index(o)))
    route: list[int] = []
    while tree.arriving[m]:
        j = best(tree.arriving[m])
        route.append(j)
        m = inp.reaches[j].from_mh
    return route[::-1]


def _one_in(s: float) -> float:
    return 1.0 / s


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def design_sewer_network(inp: SewerNetworkInput) -> dict[str, Any]:
    sheet = CalcSheet()
    rs = inp.reaches
    tree = network_tree(inp)
    lab = tree.labels
    fl = reach_flows(inp, tree)
    laid = design_reaches(inp, tree, fl)
    mh = manhole_levels(inp, tree, laid)
    n = manning_n(inp)
    t0, t = inp.first_year, inp.design_year
    route = main_sewer(inp, tree, fl)
    w = route[-1]  # the worked reach: the main sewer's last, into the outfall
    rw, lw = rs[w], laid[w]
    outfalls = [m.manhole for m in inp.manholes if m.manhole not in tree.leaving]
    heads = [m.manhole for m in inp.manholes if not tree.arriving[m.manhole]]
    total_length = sum(r.length_m for r in rs)

    # Scheme
    sheet.section("Scheme")
    sheet.step("Input", "First year of the scheme, and the design year", "t_0, t", "", f"{t0}, {t}", "")
    sheet.check("design_period", REF, "Design period of the sewers not less than the manual's", "t - t_0", t - t0, ">=", "30 years",
                cps.DESIGN_PERIOD_SEWERS, "years", 0, ratio=False)
    sheet.step("Input", "Manholes and reaches", "", "", f"{len(inp.manholes)} and {len(rs)}", "")
    sheet.step("Input", "Heads of sewers, the manholes no sewer arrives at", "", "", len(heads), "", 0)
    named_out = sorted(outfalls, key=_id_key)
    sheet.step("Input", "Outfalls, the manholes no sewer leaves", "", "", ", ".join(named_out[:MOST_NAMED]) + (
        f" and {len(named_out) - MOST_NAMED} more" if len(named_out) > MOST_NAMED else ""), "")
    sheet.step("Input", "Length of the sewers", "sum L", "", total_length, "m", 0)

    # Flows
    sheet.section("Flows")
    if inp.water_source.strip():
        sheet.step("Input", "The supply per head from", "", "", inp.water_source.strip(), "")
    sheet.step("Input", "Water supplied per head, the losses excluded", "w", "", inp.water_supply_lpcd, "lpcd", 1)
    sheet.step(REF, "Sewage per head, the share of the water reaching the sewers", "q = r w",
               f"{inp.return_pct / 100:g} x {inp.water_supply_lpcd:g}", fl.per_head, "lpcd", 1)
    sheet.step("Input", f"Population in {t0} as a share of {t}'s", "s_0", "", inp.present_pct, "%", 2)
    if inp.infiltration == "length":
        sheet.step("Input", "Infiltration per kilometre of sewer at and above a reach", "I", "", inp.infiltration_lkmd, "L/km/d", 0)
    else:
        sheet.step("Input", f"Infiltration, as a share of the average flow of {t}", "i", "", inp.infiltration_pct, "%", 1)
    sheet.step("Interpretation 332", f"Population served by reach {lab[w]} in {t}, its own and the reaches' above", "P", "",
               fl.served[w], "persons", 0)
    sheet.step("Interpretation 332", "Average flow", "Q_a = P q / 86 400", f"{fl.served[w]:.0f} x {_n(fl.per_head, 1)} / 86 400",
               fl.average[w], "L/s", 3)
    fw = fl.factor[w]
    if fw is not None:
        sheet.step(REF if inp.peak_factor is None else "Input", f"Peak factor for {fl.served[w]:.0f} persons", "k", "", fw, "", 2)
    if inp.infiltration == "length":
        sheet.step("Interpretation 333", f"Infiltration, {fl.length_up[w]:.0f} m of sewer at and above the reach", "Q_i = I L / 86 400",
                   f"{inp.infiltration_lkmd:g} x {fl.length_up[w] / 1000:.3f} / 86 400", fl.infiltration[w], "L/s", 3)
    else:
        sheet.step("Interpretation 333", "Infiltration", "Q_i = i Q_a", f"{inp.infiltration_pct / 100:g} x {_n(fl.average[w], 3)}",
                   fl.infiltration[w], "L/s", 3)
    if fl.other[w] > 0:
        sheet.step("Input", "Other flows taken in at and above the reach", "Q_o", "", fl.other[w], "L/s", 3)
    parts = ([f"{fw:g} x {_n(fl.average[w], 3)}"] if fw is not None else []) + [_n(fl.infiltration[w], 3)] + (
        [_n(fl.other[w], 3)] if fl.other[w] > 0 else [])
    sheet.step("Interpretation 333", f"Design peak flow of reach {lab[w]}", "Q_d = k Q_a + Q_i" + (" + Q_o" if fl.other[w] > 0 else ""),
               " + ".join(parts), fl.design[w], "L/s", 2)
    sheet.step("Interpretation 332", f"Population served in {t0}", "P_0 = s_0 P", f"{inp.present_pct / 100:g} x {fl.served[w]:.0f}",
               fl.present_served[w], "persons", 0)
    f0 = fl.present_factor[w]
    if f0 is not None:
        sheet.step(REF if inp.peak_factor is None else "Input", f"Peak factor for {fl.present_served[w]:.0f} persons", "k_0", "", f0, "", 2)
    parts0 = ([f"{f0:g} x {_n(fl.present_average[w], 3)}"] if f0 is not None else []) + [_n(fl.infiltration[w], 3)] + (
        [_n(fl.other[w], 3)] if fl.other[w] > 0 else [])
    sheet.step("Interpretation 333", f"Present peak flow of reach {lab[w]}", "Q_0 = k_0 P_0 q / 86 400 + Q_i" + (" + Q_o" if fl.other[w] > 0 else ""),
               " + ".join(parts0), fl.present[w], "L/s", 2)

    sheet.table("Interpretation 333", f"Flows down the network: each reach's population its own and the reaches' above; the design "
                                      f"peak in {t}, the present peak in {t0}",
                [("Reach", "", 0), ("Length", "m", 0), ("Taken in", "", 0), ("Served", "", 0), ("Peak factor", "", 2),
                 ("Average", "L/s", 3), ("Infiltration", "L/s", 3), ("Other", "L/s", 3), ("Design peak", "L/s", 2),
                 (f"Peak factor {t0}", "", 2), ("Present peak", "L/s", 2)],
                [[lab[k], rs[k].length_m, rs[k].population, fl.served[k], fl.factor[k], fl.average[k], fl.infiltration[k],
                  fl.other[k], fl.design[k], fl.present_factor[k], fl.present[k]] for k in range(len(rs))])

    # Sewers
    sheet.section("Sewers")
    if inp.manning_n is None:
        sheet.step("Input", "Pipe material", "", "", cps.MATERIALS[inp.material][0], "")
        sheet.step(REF, "Manning's n for design, by the material", "n", "", n, "", 3)
    else:
        sheet.step("Input", "Manning's n for design", "n", "", n, "", 3)
    sheet.step("Input", "Bores offered", "", "", ", ".join(f"{b.bore_mm:g}" for b in inp.bores), "mm")
    sheet.step("Input", "Least bore of a sewer", "D_min", "", inp.least_bore_mm, "mm", 0)
    sheet.step(REF, "Greatest depth of flow at a peak", "y_max", "", inp.depth_ratio, "of the bore", 2)
    sheet.step(REF, "Self-cleansing velocities at the present and the design peaks", "V_0, V_s", "",
               f"{inp.v_present:g}, {inp.v_design:g}", "m/s")
    sheet.step(REF, "Greatest velocity", "V_max", "", inp.v_max, "m/s", 1)
    sheet.step("Interpretation 335", "Steepest slope laid for a self-cleansing velocity", "S_f", "", f"1 in {inp.flush_one_in:g}", "")
    sheet.step("Interpretation 336", "Each reach's bore: the least offered, no smaller than the least bore or a sewer arriving, that "
                                     "carries its peak, the greater of the two, within y_max at a velocity within V_max", "", "", "", "")
    sheet.step("Interpretation 336", "Its slope, as 1 in a whole number: the least that gives V_0 and V_s up to S_f, keeps the least "
                                     "cover at its lower end and carries its peak within y_max, and no steeper than V_max allows", "",
               "", "", "")
    d_w = lw.bore / 1000.0
    v_f, q_f = sw.full_bore(d_w, lw.slope, n)
    sheet.step("Input" if rw.bore_mm is not None else "Interpretation 336", f"Reach {lab[w]}: bore and slope", "D, S", "",
               f"{lw.bore:g} mm, 1 in {_one_in(lw.slope):g}", "")
    sheet.step("Interpretation 334", "Velocity running full, by Manning", "V_f = (D/4)^(2/3) S^(1/2) / n",
               f"({d_w:g}/4)^(2/3) x (1/{_one_in(lw.slope):g})^(1/2) / {n:g}", v_f, "m/s", 3)
    sheet.step("Interpretation 334", "Discharge running full", "Q_f = V_f pi D^2 / 4", f"{v_f:.3f} x pi x {d_w:g}^2 / 4",
               q_f * 1000.0, "L/s", 2)
    fd = lw.design
    th = sw.central_angle(fd.y)
    sheet.step("Interpretation 334", "Share of the full discharge at the design peak", "q / Q_f",
               f"{_n(fl.design[w])} / {_n(q_f * 1000.0)}", fd.q_ratio, "", 4)
    sheet.step("Interpretation 334", "Depth of flow: a r^(2/3) = q / Q_f, a = (theta - sin theta) / (2 pi), r = 1 - sin theta / theta, "
                                     "theta = 2 arccos(1 - 2 y)", "y = d / D", f"theta = {th:.4f} rad", fd.y, "", 3)
    sheet.step("Interpretation 334", "Velocity at the design peak", "V = V_f r^(2/3)", f"{v_f:.3f} x {sw.velocity_ratio(fd.y):.4f}",
               fd.v, "m/s", 3)
    sheet.step("Interpretation 334", "Depth of flow and velocity at the present peak", "y_0, V_0", "",
               f"{lw.present.y:.3f}, {lw.present.v:.3f} m/s", "")
    rows = []
    for k in range(len(rs)):
        a = laid[k]
        vf, qf = sw.full_bore(a.bore / 1000.0, a.slope, n)
        rows.append([lab[k], a.bore, _one_in(a.slope), vf, qf * 1000.0, a.design.q_ratio, a.design.y, a.design.v,
                     a.present.y, a.present.v, "flushed" if a.flushed else "yes"])
    sheet.table("Interpretation 336", "Sewers: each reach's bore and slope, running full, and at the design and present peaks",
                [("Reach", "", 0), ("Bore", "mm", 0), ("Slope 1 in", "", 0), ("Full V", "m/s", 2), ("Full Q", "L/s", 1),
                 ("q / Q_f", "", 3), ("d / D", "", 3), ("V", "m/s", 2), (f"d / D {t0}", "", 3), (f"V {t0}", "m/s", 2),
                 ("Self-cleansing", "", 0)], rows)
    by_bore: dict[float, list[int]] = {}
    for k in range(len(rs)):
        by_bore.setdefault(laid[k].bore, []).append(k)
    sheet.table("Interpretation 336", "Lengths of sewer by bore",
                [("Bore", "mm", 0), ("Reaches", "", 0), ("Length", "m", 0)],
                [[b, len(ks_), sum(rs[k].length_m for k in ks_)] for b, ks_ in sorted(by_bore.items())])
    def peak(k: int) -> tuple[sw.Flow, str]:
        """A reach's flow at its greater peak, and which peak that is."""
        a = laid[k]
        return (a.present, "present") if fl.present[k] > fl.design[k] else (a.design, "design")

    ky = max(range(len(rs)), key=lambda k: (peak(k)[0].y, -k))
    sheet.check("depth_of_flow", REF, f"Greatest depth of flow, reach {lab[ky]} at the {peak(ky)[1]} peak", "y", peak(ky)[0].y, "<=",
                "y_max", inp.depth_ratio, "", 3)
    cleaning = [k for k in range(len(rs)) if not laid[k].flushed]
    if cleaning:
        kd = min(cleaning, key=lambda k: (laid[k].design.v, k))
        sheet.check("self_design", REF, f"Least velocity at the design peak, reach {lab[kd]}" + (
            ", of the reaches not flushed" if len(cleaning) < len(rs) else ""), "V", laid[kd].design.v, ">=", "V_s", inp.v_design, "m/s", 2)
        k0 = min(cleaning, key=lambda k: (laid[k].present.v, k))
        sheet.check("self_present", REF, f"Least velocity at the present peak, reach {lab[k0]}" + (
            ", of the reaches not flushed" if len(cleaning) < len(rs) else ""), "V", laid[k0].present.v, ">=", "V_0", inp.v_present, "m/s",
            2)
    kv = max(range(len(rs)), key=lambda k: (peak(k)[0].v, -k))
    sheet.check("velocity", REF, f"Greatest velocity, reach {lab[kv]} at the {peak(kv)[1]} peak", "V", peak(kv)[0].v, "<=", "V_max",
                inp.v_max, "m/s", 2)
    kb = min(range(len(rs)), key=lambda k: (laid[k].bore, k))
    sheet.check("least_bore", "Interpretation 336", f"Least bore, reach {lab[kb]}", "D", laid[kb].bore, ">=", "D_min", inp.least_bore_mm,
                "mm", 0, ratio=False)
    joined = [k for k in range(len(rs)) if tree.arriving[rs[k].from_mh]]
    if joined:
        def narrowing(k: int) -> float:
            return laid[k].bore - max(laid[j].bore for j in tree.arriving[rs[k].from_mh])

        kn = min(joined, key=lambda k: (narrowing(k), k))
        sheet.check("bore_down", "Interpretation 336", f"No sewer smaller than one arriving: the least difference, reach {lab[kn]}",
                    "D - D_in", narrowing(kn), ">=", "0", 0.0, "mm", 0, ratio=False)
    ks = max(range(len(rs)), key=lambda k: (rs[k].length_m / cps.manhole_spacing(laid[k].bore), -k))
    sheet.check("spacing", REF, f"Length of reach {lab[ks]}, against the greatest spacing of manholes for a {laid[ks].bore:g} mm sewer",
                "L", rs[ks].length_m, "<=", "L_max", cps.manhole_spacing(laid[ks].bore), "m", 0)

    # Levels
    sheet.section("Levels")
    sheet.step("Input", "Least cover over the crown of the bore", "c", "", inp.cover_m, "m", 2)
    sheet.step("Interpretation 337", "Sewers at a manhole", "", "", MATCH_LABELS[inp.match].split(":")[0] + " matched" + (
        f", less a fall of {inp.fall_mm:g} mm" if inp.fall_mm > 0 else ""), "")
    gl_d = tree.ground[rw.to_mh]
    sheet.step("Interpretation 337", f"Reach {lab[w]}: invert at {rw.from_mh}", "IL_u", "", lw.invert_up, "m", 3)
    sheet.step("Interpretation 337", f"Invert at {rw.to_mh}", "IL_d = IL_u - S L", f"{lw.invert_up:.3f} - {rw.length_m:g} / {_one_in(lw.slope):g}",
               lw.invert_down, "m", 3)
    sheet.step("Interpretation 337", f"Cover at {rw.to_mh}", "z_d - IL_d - D", f"{_n(gl_d)} - {lw.invert_down:.3f} - {d_w:g}",
               gl_d - lw.invert_down - d_w, "m", 3)
    covers_up = [tree.ground[r.from_mh] - laid[k].invert_up - laid[k].bore / 1000.0 for k, r in enumerate(rs)]
    covers_dn = [tree.ground[r.to_mh] - laid[k].invert_down - laid[k].bore / 1000.0 for k, r in enumerate(rs)]
    sheet.table("Interpretation 337", "Levels: each reach's inverts at its upper and lower manholes, and the cover over the crown of its bore",
                [("Reach", "", 0), ("From", "", 0), ("To", "", 0), ("Length", "m", 0), ("Ground up", "m", 2), ("Ground down", "m", 2),
                 ("Invert up", "m", 3), ("Invert down", "m", 3), ("Cover up", "m", 2), ("Cover down", "m", 2)],
                [[lab[k], rs[k].from_mh, rs[k].to_mh, rs[k].length_m, tree.ground[rs[k].from_mh], tree.ground[rs[k].to_mh],
                  laid[k].invert_up, laid[k].invert_down, covers_up[k], covers_dn[k]] for k in range(len(rs))])
    ends = [(covers_up[k], k, rs[k].from_mh) for k in range(len(rs))] + [(covers_dn[k], k, rs[k].to_mh) for k in range(len(rs))]
    c_lo, kc, mc = min(ends, key=lambda e: (e[0], e[1]))
    sheet.check("cover", "Interpretation 337", f"Least cover over a crown, reach {lab[kc]} at {mc}", "c_min", c_lo, ">=", "c", inp.cover_m,
                "m", 2, ratio=False)

    # Manholes
    sheet.section("Manholes")
    order_mh = [row.manhole for row in inp.manholes]
    sheet.table("Interpretation 337", "Manholes: the invert of the sewer leaving (at an outfall, the lowest arriving), the greatest drop "
                                      "from a sewer arriving, and the depth to the invert",
                [("Manhole", "", 0), ("Ground", "m", 2), ("Invert", "m", 3), ("Lowest in", "m", 3), ("Drop", "m", 3), ("Depth", "m", 2),
                 ("Kind", "", 0)],
                [[m, tree.ground[m], mh[m].invert, mh[m].lowest_in, mh[m].drop, mh[m].depth, mh[m].kind] for m in order_mh])
    deep = max(order_mh, key=lambda m: (mh[m].depth, -order_mh.index(m)))
    sheet.check("depth", "Interpretation 338", f"Greatest depth to an invert, at {deep}", "h_max", mh[deep].depth, "<=", "h_lim",
                inp.max_depth_m, "m", 2)
    connections = [(m, j, laid[j].invert_down - mh[m].invert) for m in order_mh if tree.leaving.get(m) is not None
                   for j in tree.arriving[m] if laid[j].invert_down - mh[m].invert > cps.DROP_M + TOL]
    sheet.step(REF, "Drop connection where a sewer arrives higher than the one leaving by more than", "", "", cps.DROP_M, "m", 1)
    sheet.step("Interpretation 337", "Drop connections", "", "", len(connections), "", 0)

    # The main sewer
    sheet.section("Main sewer")
    dist = [0.0]
    for k in route:
        dist.append(dist[-1] + rs[k].length_m)
    head = rs[route[0]].from_mh
    along = [[head, 0.0, tree.ground[head], None, laid[route[0]].invert_up, laid[route[0]].bore, mh[head].depth]]
    for i, k in enumerate(route):
        m = rs[k].to_mh
        nxt = route[i + 1] if i + 1 < len(route) else None
        along.append([m, dist[i + 1], tree.ground[m], laid[k].invert_down, laid[nxt].invert_up if nxt is not None else None,
                      laid[nxt].bore if nxt is not None else None, mh[m].depth])
    sheet.table("Interpretation 339", f"Along the main sewer, from its head at {head} to the outfall at {rs[route[-1]].to_mh}: the inverts "
                                      "arriving and leaving each manhole",
                [("Manhole", "", 0), ("Distance", "m", 0), ("Ground", "m", 2), ("Invert in", "m", 3), ("Invert out", "m", 3),
                 ("Bore out", "mm", 0), ("Depth", "m", 2)], along)

    # The chart: the main sewer's longitudinal section
    ground_pts = [[0.0, tree.ground[head]]] + [[dist[i + 1], tree.ground[rs[k].to_mh]] for i, k in enumerate(route)]
    invert_pts: list[list[float]] = []
    crown_pts: list[list[float]] = []
    water_pts: list[list[float]] = []
    for i, k in enumerate(route):
        a = laid[k]
        d = a.bore / 1000.0
        for x, il in ((dist[i], a.invert_up), (dist[i + 1], a.invert_down)):
            invert_pts.append([round(x, 3), round(il, 3)])
            crown_pts.append([round(x, 3), round(il + d, 3)])
            water_pts.append([round(x, 3), round(il + a.design.y * d, 3)])
    charts = [{
        "id": "section", "title": f"Longitudinal section of the main sewer, {inp.mark}",
        "x": {"label": f"Distance from {head}", "unit": "m", "from_zero": True, "ticks": distance_ticks(dist[-1])},
        "y": {"label": "Level", "unit": "m", "from_zero": False},
        "series": [
            {"name": "Ground", "kind": "line", "ink": "muted", "points": [[round(x, 3), round(z, 3)] for x, z in ground_pts]},
            {"name": "Crown", "kind": "line", "slot": 2, "points": crown_pts},
            {"name": f"Water at the design peak ({t})", "kind": "line", "slot": 1, "dashed": True, "points": water_pts},
            {"name": "Invert", "kind": "line", "ink": "strong", "points": invert_pts},
        ],
        "note": f"The main sewer from its head at {head} down to the outfall at {rs[route[-1]].to_mh}, through "
                f"{len(route) - 1} manhole{'s' if len(route) != 2 else ''}; a step in the invert is a drop at a manhole. The tables give "
                "every level.",
    }]

    # Notes
    flushed = [lab[k] for k in range(len(rs)) if laid[k].flushed]
    sheet.flag("info", "The ground levels and the populations of the worked example are illustrative: take them from the survey and the "
                       "zone's plan before adopting the network (interpretation 332).")
    if flushed:
        one = len(flushed) == 1
        sheet.flag("warning", f"{_cap(_things('reach', flushed))} {'carries' if one else 'carry'} too little flow for the self-cleansing "
                              f"velocities at the slope{'' if one else 's'} laid, the velocities sought no steeper than 1 in "
                              f"{inp.flush_one_in:g}: {'it is' if one else 'they are'} to be flushed (interpretation 335).")
    if connections:
        named = [f"reach {lab[j]} into {m} ({drop:.2f} m)" for m, j, drop in connections]
        sheet.flag("info", f"Drop connection{'s' if len(named) > 1 else ''}: " + ", ".join(named[:MOST_NAMED]) + (
            f" and {len(named) - MOST_NAMED} more" if len(named) > MOST_NAMED else "") + ".")
    for fixed, words in ((False, "no bore offered carries"), (True, "the bore entered does not carry")):
        tight = [lab[k] for k in range(len(rs)) if not laid[k].fits and (rs[k].bore_mm is not None) == fixed]
        if tight:
            sheet.flag("warning", f"{_cap(_things('reach', tight))}: {words} the design peak within the depth of flow at a velocity "
                                  "within the greatest. A larger bore is needed, or the flow divided (interpretation 336).")
    deep_ms = [m for m in order_mh if mh[m].depth > inp.max_depth_m + TOL]
    if deep_ms:
        sheet.flag("warning", f"{_cap(_things('manhole', deep_ms))} {'is' if len(deep_ms) == 1 else 'are'} deeper than "
                              f"{inp.max_depth_m:g} m: consider a pumping station to lift the sewage, or a route on lower ground.")
    long_rs = [lab[k] for k in range(len(rs)) if rs[k].length_m > cps.manhole_spacing(laid[k].bore) + TOL]
    if long_rs:
        sheet.flag("warning", f"{_cap(_things('reach', long_rs))} {'is' if len(long_rs) == 1 else 'are'} longer than the spacing of "
                              f"manholes for the bore: add manholes along {'it' if len(long_rs) == 1 else 'them'} (interpretation 338).")

    checks = sheet.checks()
    ok = sheet.all_ok()
    o = rs[route[-1]].to_mh
    into = tree.arriving[o]
    q_out, q_out0 = sum(fl.design[j] for j in into), sum(fl.present[j] for j in into)
    key_results = [
        {"label": f"Design peak flow at the outfall {o}, {t}", "sym": "Q_d", "value": round(q_out, 2), "unit": "L/s", "dp": 2},
        {"label": f"Present peak flow at the outfall, {t0}", "sym": "Q_0", "value": round(q_out0, 2), "unit": "L/s", "dp": 2},
        {"label": "Largest bore", "sym": "D", "value": max(a.bore for a in laid), "unit": "mm", "dp": 0},
        {"label": f"Greatest depth to an invert, {deep}", "sym": "h", "value": round(mh[deep].depth, 2), "unit": "m", "dp": 2},
        {"label": "Reaches flushed", "sym": "", "value": f"{len(flushed)} of {len(rs)}", "unit": "", "dp": 0},
        {"label": "Drop connections", "sym": "", "value": len(connections), "unit": "", "dp": 0},
    ]
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c_ in checks if c_.ok), "checks_total": len(checks), "max_utilisation": None,
        "key_results": key_results,
        "data": {
            # the main outfall's figures, offered to the sewage pumping station and treatment works that follow (D97)
            "per_head": fl.per_head, "n": n, "length": total_length, "outfall": o, "outfall_ground": tree.ground[o],
            "outfall_invert": round(mh[o].invert, 9), "population": sum(fl.served[j] for j in into),
            "average_lps": round(sum(fl.average[j] for j in into), 9), "design_peak_lps": round(q_out, 9),
            "present_peak_lps": round(q_out0, 9),
            "outfalls": [{"manhole": m, "ground": tree.ground[m], "invert": round(mh[m].invert, 9),
                          "population": sum(fl.served[j] for j in tree.arriving[m]),
                          "design_peak": round(sum(fl.design[j] for j in tree.arriving[m]), 9),
                          "present_peak": round(sum(fl.present[j] for j in tree.arriving[m]), 9)} for m in outfalls],
            "reaches": [{"reach": lab[k], "bore": laid[k].bore, "slope": round(laid[k].slope, 12), "invert_up": round(laid[k].invert_up, 9),
                         "invert_down": round(laid[k].invert_down, 9), "design": round(fl.design[k], 9), "present": round(fl.present[k], 9),
                         "flushed": laid[k].flushed} for k in range(len(rs))],
            "manholes": [{"manhole": m, "invert": round(mh[m].invert, 9), "depth": round(mh[m].depth, 9), "kind": mh[m].kind} for m in order_mh],
            "main": [lab[k] for k in route], "flushed": flushed, "drops": [[m, lab[j], round(dr, 9)] for m, j, dr in connections],
            "deepest": deep, "greatest_depth": round(mh[deep].depth, 9),
            # the main outfall's inflow, the infiltration and other flows with the sewage, and its invert, rounded as the sewage pumping
            # station's fields take them (D97)
            "first_year": t0, "design_year": t, "outfall_invert_m": round(mh[o].invert, 3),
            "inflow_present_average_lps": round(sum(fl.present_average[j] + fl.infiltration[j] + fl.other[j] for j in into), 3),
            "inflow_present_peak_lps": round(q_out0, 3),
            "inflow_design_average_lps": round(sum(fl.average[j] + fl.infiltration[j] + fl.other[j] for j in into), 3),
            "inflow_design_peak_lps": round(q_out, 3),
            # the population the main outfall serves in the first year, a whole number as the treatment plant's field takes it (D97)
            "first_population": round(inp.present_pct / 100.0 * sum(fl.served[j] for j in into)),
            # the network as laid, in the rows of the manholes' element's tables, the inverts to the millimetre (D97)
            "material": inp.material,
            "manhole_rows": [{"manhole": m.manhole, "ground_m": m.ground_m} for m in inp.manholes],
            "reach_rows": [{"reach_id": r.reach_id, "from_mh": r.from_mh, "to_mh": r.to_mh, "length_m": r.length_m, "bore_mm": laid[k].bore,
                            "invert_up_m": round(laid[k].invert_up, 3), "invert_down_m": round(laid[k].invert_down, 3)}
                           for k, r in enumerate(rs)],
        },
        "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": charts,
    }
