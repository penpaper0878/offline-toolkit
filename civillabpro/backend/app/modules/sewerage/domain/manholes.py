"""Manhole schedule of a sewer network: each manhole's chamber, its benching, steps and access shaft, the drop connections,
the schedule of manholes, and the network's quantities for its estimate, to IS 4111 (Part 1):1986 and the CPHEEO Manual on Sewerage
and Sewage Treatment Systems (2013).

* the levels: a saved sewer network's manholes and reaches as laid, each reach's bore and inverts (D97); each manhole's invert (the
  sewer leaving it, at an outfall the lowest arriving), its depth, the drop from each sewer arriving, a drop connection where one
  arrives more than 0.6 m above the sewer leaving, and the checks that the sewers fall (interpretation 340);
* the chambers: each the smallest of its shape that IS 4111 (Part 1) gives for the manhole's depth and that leaves the benching
  beside the largest sewer at it, circular or rectangular to 2.5 m deep (interpretation 341);
* the benching at the crown of the sewer leaving, the steps from below the cover down to it, and in a manhole deeper than its
  working chamber the access shaft from the chamber's roof to the cover (interpretation 342);
* the drop connections: a pipe of the arriving sewer's bore down the outside of the manhole, encased in concrete
  (interpretation 343);
* the quantities, lines of the design's own for the estimate (D104): the pipes by bore between the manholes' inner faces, the
  trenches' excavation in stages of depth below the ground, the bedding and the backfill, the manholes by chamber with their depths,
  the drop connections, the covers, the steps and the shafts (interpretations 344, 345).

The code's and the manual's clause numbers are not confirmed: their values are cited to them as a whole (D53).

Worked example (the defaults): the sewers of zone 1 of Sahyadri Nagar as the sewer network lays them (SEW-001), 21 manholes and 20
reaches of 30 m in 200 and 250 mm RCC pipes. Nineteen manholes, 1.20 to 1.59 m deep, are circular chambers of 900 mm; MH8, the
deepest at 1.87 m, and MH9, 1.66 m, are of 1200 mm. Branch B's reach 18 enters MH8 by a drop connection of 0.66 m. The trenches,
0.86 m wide at the bottom for the 200 mm pipes and 0.92 m for the 250 mm, give 763.4 m3 of excavation, 725.6 m3 of it within 1.5 m of
the ground, for 465.3 m of 200 mm pipes and 116.0 m of 250 mm; the manholes have 53 steps. tests/handcheck/check_sewer_manholes.py
reproduces the design independently.

Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.engineering import cpheeo_sewerage as cps
from app.engineering import is4111
from app.engineering.is4111 import Chamber
from app.engineering.trace import CalcSheet
from app.modules.sewerage.domain.network import (
    _MANHOLES,
    ID_PATTERN,
    ID_RULE,
    MOST_MANHOLES,
    MOST_NAMED,
    MOST_REACHES,
    ManholeRow,
    Material,
    _as_id,
    _cap,
    _f,
    _id,
    _things,
    tree_of,
)

ELEMENT_TYPE = "sewer_manholes"
ENGINE_VERSION = "1.0.0"
REF = is4111.CODE
CPS = cps.CODE
CODE_BASIS = (REF, CPS)
TOL = 1e-9
MOST_WALLS = 40

Shape = Literal["circular", "rectangular"]
SHAPE_LABELS = {"circular": "Circular at every depth",
                "rectangular": "Rectangular where the code gives them, to 2.5 m deep; circular deeper"}
Grade = Literal["LD-2.5", "MD-10", "HD-20", "EHD-35"]
GRADE_LABELS = {"LD-2.5": "LD-2.5, light duty", "MD-10": "MD-10, medium duty", "HD-20": "HD-20, heavy duty",
                "EHD-35": "EHD-35, extra heavy duty"}
# the materials by name alone: Manning's n, which the sewer network lays them by, is not read here
PIPE_LABELS = {k: label for k, (label, _n) in cps.MATERIALS.items()}
PIPE_NAMES = {"rcc": "RCC", "vitrified_clay": "Stoneware", "plastic": "Plastic"}

# The manholes and reaches taken from a saved sewer network, as it lays them (D97)
IMPORT_NETWORK = {"element_type": "sewer_network", "title": "Sewer network",
                  "fields": {"material": "material", "manholes": "manhole_rows", "reaches": "reach_rows"}}


class LaidReach(BaseModel):
    """A sewer from one manhole down to the next, as laid: its bore and its inverts at the two manholes."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    reach_id: str | None = _f(None, "Reach", "Network", blank="row number", invalid=f"An ID: {ID_RULE}.", row_label=True,
                              pattern=ID_PATTERN, description="The reach's ID; blank: its row number")
    from_mh: str = _id("MH1", "From")
    to_mh: str = _id("MH2", "To")
    length_m: float = _f(30.0, "Length", "Network", "m", gt=0, le=1000, description="Between the manholes' centres")
    bore_mm: float = _f(200.0, "Bore", "Network", "mm", ge=100, le=3000)
    invert_up_m: float = _f(585.2, "Invert up", "Network", "m", ge=-500, le=9000, description="At the upper manhole")
    invert_down_m: float = _f(584.9, "Invert down", "Network", "m", ge=-500, le=9000, description="At the lower manhole")

    _id_v = field_validator("reach_id", "from_mh", "to_mh", mode="before")(_as_id)


class WallRow(BaseModel):
    """The wall of the pipes of one bore."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    bore_mm: float = _f(200.0, "Bore", "Trenches", "mm", ge=100, le=3000)
    wall_mm: float = _f(30.0, "Wall", "Trenches", "mm", gt=0, le=400)


def illustrative_wall(bore_mm: float) -> float:
    """An illustrative wall for a pipe, one-tenth of its bore and 10 mm, near reinforced concrete pipes' (interpretation 344)."""
    return bore_mm / 10.0 + 10.0


# The worked example: the network of zone 1 of Sahyadri Nagar as the sewer network lays it (SEW-001): reaches of 30 m, their bores
# and their inverts at the upper and lower manholes
_REACHES = (("MH1", "MH2", 200, 585.200, 584.900), ("MH2", "MH3", 200, 584.900, 584.600), ("MH3", "MH4", 200, 584.600, 584.300),
            ("MH4", "MH5", 200, 584.300, 584.097), ("MH5", "MH6", 200, 584.097, 583.917), ("MH6", "MH7", 200, 583.917, 583.754),
            ("MH7", "MH8", 200, 583.754, 583.603), ("MH8", "MH9", 250, 583.553, 583.436), ("MH9", "MH10", 250, 583.436, 583.324),
            ("MH10", "MH11", 250, 583.324, 583.221), ("MH11", "MH12", 250, 583.221, 583.100),
            ("MH13", "MH14", 200, 585.800, 585.300), ("MH14", "MH15", 200, 585.300, 584.800), ("MH15", "MH4", 200, 584.800, 584.300),
            ("MH16", "MH17", 200, 587.200, 586.291), ("MH17", "MH18", 200, 586.291, 585.480), ("MH18", "MH19", 200, 585.480, 584.748),
            ("MH19", "MH8", 200, 584.748, 584.213), ("MH20", "MH21", 200, 584.100, 583.800), ("MH21", "MH10", 200, 583.800, 583.500))


class SewerManholesInput(BaseModel):
    """Everything the manhole schedule reads. Levels and lengths in metres, sizes in millimetres."""

    model_config = ConfigDict(extra="forbid")

    mark: str = _f("Sahyadri Nagar sewer zone 1", "Network", "Scheme", min_length=1, max_length=40)
    network_source: str = _f("Sewer network Sahyadri Nagar sewer zone 1", "Source of the network", "Scheme", max_length=120,
                             import_from=IMPORT_NETWORK,
                             description="The saved sewer network whose manholes and reaches, as laid, fill the tables")
    material: Material = _f("rcc", "Pipe material", "Network", labels=PIPE_LABELS)
    manholes: list[ManholeRow] = _f([ManholeRow(manhole=m, ground_m=g) for m, g in _MANHOLES], "Manholes", "Network", min_length=2,
                                    max_length=MOST_MANHOLES, description="Each manhole's ID and the ground level at its cover")
    reaches: list[LaidReach] = _f([LaidReach(from_mh=a, to_mh=b, length_m=30.0, bore_mm=float(d), invert_up_m=u, invert_down_m=w)
                                   for a, b, d, u, w in _REACHES], "Reaches", "Network", min_length=1, max_length=MOST_REACHES,
                                  description="Each sewer as laid, from its upper manhole to its lower")

    shape: Shape = _f("circular", "Shape of the manholes", "Manholes", labels=SHAPE_LABELS)
    benching_mm: float = _f(300.0, "Least benching", "Manholes", "mm", ge=100, le=1000,
                            description="Each side of the largest sewer at a manhole, across the chamber")
    opening_mm: float = _f(is4111.OPENING_MM, "Clear opening of the cover", "Manholes", "mm", ge=400, le=1500)
    cover_grade: Grade = _f("HD-20", "Grade of the covers and frames", "Manholes", labels=GRADE_LABELS,
                            description="As IS 1726 grades them, by the traffic over the manholes")
    step_spacing_mm: float = _f(is4111.STEP_SPACING_MM, "Spacing of the steps", "Manholes", "mm", ge=150, le=500,
                                description="Vertically")
    first_step_mm: float = _f(450.0, "Top step", "Manholes", "mm", ge=150, le=1000, description="Below the top of the cover")
    working_height_m: float = _f(is4111.WORKING_HEIGHT_M, "Working chamber", "Manholes", "m", ge=1.0, le=5.0,
                                 description="Its height above the benching, where the manhole is deeper; an access shaft rises above it")
    shaft_mm: float = _f(900.0, "Access shaft", "Manholes", "mm", ge=400, le=2000, description="Its internal diameter")

    encasement_mm: float = _f(150.0, "Concrete round a drop pipe", "Drop connections", "mm", ge=0, le=500,
                              description="Its thickness all round the pipe, outside the manhole")

    walls: list[WallRow] = _f([WallRow(bore_mm=float(b), wall_mm=illustrative_wall(b)) for b in cps.RCC_BORES], "Walls of the pipes",
                              "Trenches", min_length=1, max_length=MOST_WALLS,
                              description="Illustrative, one-tenth of the bore and 10 mm: enter the walls of the pipes to be laid")
    working_space_mm: float = _f(300.0, "Working space", "Trenches", "mm", ge=0, le=1500,
                                 description="Each side of the pipe at the bottom of the trench")
    least_width_mm: float = _f(600.0, "Least width of a trench", "Trenches", "mm", ge=300, le=5000, description="At its bottom")
    side_slope: float = _f(0.0, "Side slope", "Trenches", "H : 1 V", ge=0, le=3,
                           description="Of the trenches, horizontal to 1 vertical; 0 for vertical sides")
    bed_mm: float = _f(150.0, "Bedding", "Trenches", "mm", ge=0, le=600, description="Its thickness under the pipes, across the trench")
    stage_m: float = _f(1.5, "Stages of depth", "Trenches", "m", ge=0.5, le=5,
                        description="The excavation measured in stages of this depth below the ground")

    @model_validator(mode="after")
    def _refused(self) -> SewerManholesInput:
        """A wall entered twice, and what no design can be made for (see plan), refused with the inputs."""
        seen: set[float] = set()
        for w in self.walls:
            if w.bore_mm in seen:
                raise ValueError(f"The wall of the {w.bore_mm:g} mm pipes is entered more than once.")
            seen.add(w.bore_mm)
        plan(self)
        return self


@dataclass(frozen=True)
class Level:
    """A manhole as the reaches laid meet it: the invert leaving (at an outfall, the lowest arriving), its depth, the largest bore
    at it, the bore whose crown the benching is at, and its kind."""

    invert: float
    depth: float
    largest: float
    bench_bore: float
    kind: str


@dataclass(frozen=True)
class Fitted:
    """A manhole's chamber and what is built in it: the chamber (None beyond the sizes listed: a circular chamber of the diameter
    ``special``), the size the code gives for its depth, the depth to the top of the benching, the steps, the working chamber's
    height above the benching and the access shaft's height."""

    chamber: Chamber
    listed: bool
    for_depth: Chamber | None
    bench_depth: float
    steps: int
    chamber_height: float
    shaft: float


@dataclass(frozen=True)
class Trench:
    """A reach's pipe and trench: the pipe's length between the manholes' inner faces, its outside diameter, the trench's bottom
    width, its depths at the two faces, the excavation in each stage of depth, the bedding, the pipe's volume and the backfill."""

    pipe: float
    outside: float
    width: float
    depth_up: float
    depth_down: float
    stages: list[float]
    excavation: float
    bedding: float
    pipe_volume: float
    backfill: float


def levels(inp: SewerManholesInput) -> tuple[dict[str, Level], list[tuple[str, int, float]], Any]:
    """Each manhole's level, every drop (the manhole, the arriving reach, the arriving invert less the invert leaving), and the
    network's tree (interpretation 340)."""
    tree = tree_of(inp.manholes, inp.reaches)
    rs = inp.reaches
    out: dict[str, Level] = {}
    drops: list[tuple[str, int, float]] = []
    for row in inp.manholes:
        m = row.manhole
        arr = tree.arriving[m]
        lv = tree.leaving.get(m)
        if lv is not None:
            invert, bench = rs[lv].invert_up_m, rs[lv].bore_mm
            drops += [(m, j, rs[j].invert_down_m - invert) for j in arr]
        else:
            low = min(arr, key=lambda j: (rs[j].invert_down_m, j))
            invert, bench = rs[low].invert_down_m, rs[low].bore_mm
        largest = max(rs[j].bore_mm for j in arr + ([lv] if lv is not None else []))
        worst = max((d for mm, _, d in drops if mm == m), default=None)
        if lv is None:
            kind = "outfall"
        elif not arr:
            kind = "head"
        elif worst is not None and worst > cps.DROP_M + TOL:
            kind = "drop"
        elif len(arr) > 1:
            kind = "junction"
        else:
            kind = "through"
        out[m] = Level(invert, row.ground_m - invert, largest, bench, kind)
    return out, drops, tree


def fit_chamber(inp: SewerManholesInput, lv: Level) -> Fitted:
    """The chamber of a manhole (interpretation 341): the smallest of its shape that serves its depth and is as wide across as its
    largest sewer with the benching each side; beyond the sizes listed, a circular chamber that wide, in whole 100 mm, no smaller
    than the largest listed. Its benching, steps, working chamber and shaft (interpretation 342)."""
    need = lv.largest + 2.0 * inp.benching_mm
    chamber = next((c for c in is4111.chambers(inp.shape) if c.serves(lv.depth) and c.width >= need - TOL), None)
    listed = chamber is not None
    if chamber is None:
        d = max(is4111.CIRCULAR[-1][0], math.ceil(need / 100.0 - TOL) * 100.0)
        chamber = Chamber("circular", d, d, lv.depth)
    bench = lv.depth - lv.bench_bore / 1000.0
    f, s = inp.first_step_mm / 1000.0, inp.step_spacing_mm / 1000.0
    steps = math.floor((bench - f) / s + TOL) + 1 if bench >= f - TOL else 0
    shaft = bench - inp.working_height_m if bench > inp.working_height_m + TOL else 0.0
    return Fitted(chamber, listed, is4111.chamber_for_depth(inp.shape, lv.depth), bench, steps, min(bench, inp.working_height_m), shaft)


@dataclass(frozen=True)
class Plan:
    """The network's levels and drops, its tree, the pipes' walls by bore, each manhole's chamber and the distance from its centre to
    its inner face along the sewers."""

    levels: dict[str, Level]
    drops: list[tuple[str, int, float]]
    tree: Any
    walls: dict[float, float]
    fit: dict[str, Fitted]
    faces: dict[str, float]


def plan(inp: SewerManholesInput) -> Plan:
    """The levels, walls and chambers, refusing (ValueError) what no design can be made for: a network the sewer network would not
    take, a bore without its wall, a reach no longer than the manholes at its ends are wide."""
    lv, drops, tree = levels(inp)
    walls = {w.bore_mm: w.wall_mm for w in inp.walls}
    missing = sorted({r.bore_mm for r in inp.reaches if r.bore_mm not in walls})
    if missing:
        raise ValueError(f"Enter the wall of the {', '.join(f'{b:g}' for b in missing)} mm pipes in the walls of the pipes: the "
                         f"reaches are laid in {'it' if len(missing) == 1 else 'them'}.")
    fit = {m.manhole: fit_chamber(inp, lv[m.manhole]) for m in inp.manholes}
    faces = {m: f.chamber.length / 2000.0 for m, f in fit.items()}
    short = [tree.labels[k] for k, r in enumerate(inp.reaches) if r.length_m - faces[r.from_mh] - faces[r.to_mh] <= TOL]
    if short:
        raise ValueError(f"{_cap(_things('reach', short))} {'is' if len(short) == 1 else 'are'} no longer than the manholes at "
                         f"{'its' if len(short) == 1 else 'their'} ends are wide: check the lengths, or the chambers.")
    return Plan(lv, drops, tree, walls, fit, faces)


def _layer(width: float, slope: float, depth: float, top: float, bottom: float) -> float:
    """The area of a trench's cross-section between the depths ``top`` and ``bottom`` below the ground, where it is ``depth`` deep:
    its width at depth y is the bottom width and twice the slope times the height above the bottom."""
    if depth <= top:
        return 0.0
    low = min(depth, bottom)
    return width * (low - top) + slope * ((depth - top) ** 2 - (depth - low) ** 2)


def _integral(f: Any, x0: float, x1: float, breaks: list[float]) -> float:
    """The integral of f from x0 to x1, f a quadratic between the breaks: Simpson's rule on each piece, exact."""
    pts = sorted({x0, x1, *(b for b in breaks if x0 < b < x1)})
    return sum((b - a) / 6.0 * (f(a) + 4.0 * f((a + b) / 2.0) + f(b)) for a, b in zip(pts, pts[1:], strict=False))


def trench(inp: SewerManholesInput, k: int, ground_up: float, ground_down: float, face_up: float, face_down: float, wall: float,
           stages: int) -> Trench:
    """A reach's pipe between the manholes' inner faces, ``face_up`` and ``face_down`` from their centres, and its trench
    (interpretation 344): the bottom the pipe's outside diameter and the working space each side, not narrower than the least
    width, at the bedding's underside; the ground straight between the manholes; the excavation in each stage of depth."""
    r = inp.reaches[k]
    length = r.length_m
    pipe = length - face_up - face_down
    outside = (r.bore_mm + 2.0 * wall) / 1000.0
    width = max(inp.least_width_mm / 1000.0, outside + 2.0 * inp.working_space_mm / 1000.0)
    below = wall / 1000.0 + inp.bed_mm / 1000.0  # from the invert down to the trench's bottom

    def depth(x: float) -> float:  # x from the upper manhole's centre
        ground = ground_up + (ground_down - ground_up) * x / length
        invert = r.invert_up_m + (r.invert_down_m - r.invert_up_m) * x / length
        return ground - invert + below

    x0, x1 = face_up, length - face_down
    h0, h1 = depth(x0), depth(x1)
    s, st = inp.side_slope, inp.stage_m

    def crossing(y: float) -> list[float]:
        return [x0 + (y - h0) / (h1 - h0) * (x1 - x0)] if abs(h1 - h0) > TOL else []

    volumes = []
    for i in range(stages):
        top, bottom = i * st, (i + 1) * st
        volumes.append(_integral(lambda x, a=top, b=bottom: _layer(width, s, depth(x), a, b), x0, x1, crossing(top) + crossing(bottom)))
    excavation = _integral(lambda x: width * depth(x) + s * depth(x) ** 2, x0, x1, [])
    bedding = width * inp.bed_mm / 1000.0 * pipe
    pipe_volume = math.pi * outside ** 2 / 4.0 * pipe
    return Trench(pipe, outside, width, h0, h1, volumes, excavation, bedding, pipe_volume, excavation - bedding - pipe_volume)


def _key(x: float) -> str:
    return f"{x:g}".replace(".", "_")


def _chamber_key(c: Chamber) -> str:
    return f"c{_key(c.length)}" if c.shape == "circular" else f"r{_key(c.length)}x{_key(c.width)}"


def _chamber_words(c: Chamber) -> str:
    return f"circular {c.length:g} mm dia" if c.shape == "circular" else f"rectangular {c.length:g} x {c.width:g} mm"


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def design_sewer_manholes(inp: SewerManholesInput) -> dict[str, Any]:
    sheet = CalcSheet()
    rs = inp.reaches
    p = plan(inp)
    lv, drops, tree, walls, fit, faces = p.levels, p.drops, p.tree, p.walls, p.fit, p.faces
    lab = tree.labels
    order = [row.manhole for row in inp.manholes]
    deepest_trench = max(tree.ground[r.from_mh] - r.invert_up_m for r in rs)
    deepest_trench = max(deepest_trench, max(tree.ground[r.to_mh] - r.invert_down_m for r in rs))
    deepest_trench += max(walls[r.bore_mm] for r in rs) / 1000.0 + inp.bed_mm / 1000.0
    stages = max(1, math.ceil(deepest_trench / inp.stage_m - TOL))
    tr = [trench(inp, k, tree.ground[r.from_mh], tree.ground[r.to_mh], faces[r.from_mh], faces[r.to_mh], walls[r.bore_mm], stages)
          for k, r in enumerate(rs)]
    connections = [(m, j, d) for m, j, d in drops if d > cps.DROP_M + TOL]
    deep = max(order, key=lambda m: (lv[m].depth, -order.index(m)))

    # The network
    sheet.section("Network")
    if inp.network_source.strip():
        sheet.step("Input", "Source of the manholes and reaches", "", "", inp.network_source.strip(), "")
    sheet.step("Input", "Pipe material", "", "", cps.MATERIALS[inp.material][0], "")
    sheet.step("Input", "Manholes and reaches", "", "", f"{len(order)} and {len(rs)}", "")
    sheet.step("Input", "Length of the sewers, between the manholes' centres", "sum L", "", sum(r.length_m for r in rs), "m", 0)
    kf = min(range(len(rs)), key=lambda k: (rs[k].invert_up_m - rs[k].invert_down_m, k))
    sheet.check("falls", "Interpretation 340", f"Least fall along a reach, reach {lab[kf]}", "IL_u - IL_d",
                rs[kf].invert_up_m - rs[kf].invert_down_m, ">=", "0", 0.0, "m", 3, ratio=False)
    if drops:
        m_r, j_r, d_r = min(drops, key=lambda e: (e[2], order.index(e[0]), e[1]))
        sheet.check("no_rise", "Interpretation 340", f"Least drop from a sewer arriving to the one leaving, reach {lab[j_r]} at {m_r}",
                    "IL_in - IL_out", d_r, ">=", "0", 0.0, "m", 3, ratio=False)
    sheet.table("Interpretation 340", "Manholes: the invert of the sewer leaving (at an outfall, the lowest arriving), the depth to it "
                                      "and the largest sewer at each",
                [("Manhole", "", 0), ("Ground", "m", 2), ("Invert", "m", 3), ("Depth", "m", 2), ("Largest bore", "mm", 0), ("Kind", "", 0)],
                [[m, tree.ground[m], lv[m].invert, lv[m].depth, lv[m].largest, lv[m].kind] for m in order])

    # The manholes
    sheet.section("Manholes")
    sheet.step("Input", "Shape of the manholes", "", "", SHAPE_LABELS[inp.shape], "")
    sheet.step(REF, "Internal sizes by the depth: circular 900 mm dia above 0.9 m and to 1.65 m deep, 1200 mm to 2.30 m, 1500 mm to "
                    "9.0 m, 1800 mm to 14.0 m" + ("; rectangular 900 x 800 mm less than 0.9 m deep, 1200 x 900 mm from 0.9 to 2.5 m"
                                                   if inp.shape == "rectangular" else ""), "", "", "", "")
    sheet.step("Input", "Least benching each side of the largest sewer", "b", "", inp.benching_mm, "mm", 0)
    f_d, l_d = fit[deep], lv[deep]
    sheet.step("Interpretation 340", f"The deepest manhole, {deep}: its depth to the invert", "h", f"{_n(tree.ground[deep])} - "
               f"{l_d.invert:.3f}", l_d.depth, "m", 2)
    if f_d.for_depth is not None:
        sheet.step(REF, f"Chamber for a depth of {l_d.depth:.2f} m", "", "", f_d.for_depth.name(), "")
    sheet.step("Interpretation 341", f"Least width across for its largest sewer, {l_d.largest:g} mm", "D + 2 b",
               f"{l_d.largest:g} + 2 x {inp.benching_mm:g}", l_d.largest + 2.0 * inp.benching_mm, "mm", 0)
    sheet.step("Interpretation 341", "Chamber adopted, the smallest that serves the depth and is as wide", "", "",
               f_d.chamber.name() + ("" if f_d.listed else ", beyond the sizes listed"), "")
    sheet.step("Interpretation 342", f"Depth to the benching, at the crown of the {l_d.bench_bore:g} mm sewer", "h_b = h - D_out",
               f"{l_d.depth:.3f} - {l_d.bench_bore / 1000.0:g}", f_d.bench_depth, "m", 2)
    sheet.step("Interpretation 342", "Steps, from the top step down to the benching", "n = floor((h_b - f) / s) + 1",
               f"floor(({f_d.bench_depth:.3f} - {inp.first_step_mm / 1000.0:g}) / {inp.step_spacing_mm / 1000.0:g}) + 1"
               if f_d.steps else "", f_d.steps, "", 0)
    sheet.step("Interpretation 342", "Access shaft above the working chamber", "h_s = h_b - H_w", f"{f_d.bench_depth:.3f} - "
               f"{inp.working_height_m:g}" if f_d.shaft > 0 else "", f_d.shaft if f_d.shaft > 0 else "none: the chamber rises to the cover",
               "m" if f_d.shaft > 0 else "", 2)
    margins = [(_margin(fit[m]), m) for m in order if fit[m].for_depth is not None]
    if margins:
        mg, mm_ = min(margins, key=lambda e: (e[0], order.index(e[1])))
        sheet.check("chamber_size", REF, f"Least margin of a chamber over the size for its depth, {mm_}", "a - a_h", mg, ">=", "0", 0.0,
                    "mm", 0, ratio=False)
    bench_least = min(order, key=lambda m: ((fit[m].chamber.width - lv[m].largest) / 2.0, order.index(m)))
    sheet.check("benching", "Interpretation 341", f"Least benching beside the largest sewer, {bench_least}", "(a - D) / 2",
                (fit[bench_least].chamber.width - lv[bench_least].largest) / 2.0, ">=", "b", inp.benching_mm, "mm", 0)
    sheet.check("depth_listed", REF, f"Greatest depth of a manhole, {deep}, within the sizes given", "h", l_d.depth, "<=", "h_max",
                is4111.GREATEST_DEPTH_M, "m", 2)
    shallow = min(order, key=lambda m: (fit[m].bench_depth, order.index(m)))
    sheet.check("benching_below", "Interpretation 342", f"Least depth to a benching, {shallow}", "h_b", fit[shallow].bench_depth, ">=",
                "0", 0.0, "m", 2, ratio=False)
    sheet.check("opening", REF, "Clear opening of the covers", "o", inp.opening_mm, ">=", "o_min", is4111.OPENING_MM, "mm", 0)
    sheet.check("step_spacing", REF, "Spacing of the steps", "s", inp.step_spacing_mm, "<=", "s_max", is4111.STEP_SPACING_MM, "mm", 0)
    shafts = [m for m in order if fit[m].shaft > 0]
    if shafts:
        sheet.check("working_height", REF, "Height of a working chamber above its benching", "H_w", inp.working_height_m, ">=", "H_min",
                    is4111.WORKING_HEIGHT_M, "m", 2)
        sheet.check("shaft", "Interpretation 342", "Access shaft as wide as the opening of its cover", "d_s", inp.shaft_mm, ">=", "o",
                    inp.opening_mm, "mm", 0)
    sheet.table("Interpretation 342", "Schedule of manholes: each chamber, the depth to its benching, the working chamber's height above "
                                      "the benching and the access shaft's, the steps, and the drop connection into it",
                [("Manhole", "", 0), ("Kind", "", 0), ("Depth", "m", 2), ("Largest bore", "mm", 0), ("Chamber", "", 0),
                 ("To benching", "m", 2), ("Chamber height", "m", 2), ("Shaft", "m", 2), ("Steps", "", 0), ("Drop in", "m", 2)],
                [[m, lv[m].kind, lv[m].depth, lv[m].largest, fit[m].chamber.name() + ("" if fit[m].listed else " *"), fit[m].bench_depth,
                  fit[m].chamber_height, fit[m].shaft or None, fit[m].steps,
                  max((d for mm, _, d in connections if mm == m), default=None)] for m in order])

    # The drop connections
    sheet.section("Drop connections")
    sheet.step(CPS, "A drop connection where a sewer arrives higher than the one leaving by more than", "", "", cps.DROP_M, "m", 1)
    without = [(d, m, j) for m, j, d in drops if d <= cps.DROP_M + TOL]
    if without:
        d_w, m_w, j_w = max(without, key=lambda e: (e[0], -order.index(e[1]), -e[2]))
        sheet.check("drop_without", CPS, f"Greatest drop without a drop connection, reach {lab[j_w]} at {m_w}", "d", d_w, "<=", "d_drop",
                    cps.DROP_M, "m", 3)
    sheet.step("Interpretation 343", "Drop connections", "", "", len(connections), "", 0)
    if connections:
        m_c, j_c, d_c = max(connections, key=lambda e: (e[2], -order.index(e[0])))
        od = rs[j_c].bore_mm + 2.0 * walls[rs[j_c].bore_mm]
        side = od + 2.0 * inp.encasement_mm
        sheet.step("Interpretation 343", f"The greatest, reach {lab[j_c]} into {m_c}: its drop", "d = IL_in - IL_out",
                   f"{rs[j_c].invert_down_m:.3f} - {lv[m_c].invert:.3f}", d_c, "m", 3)
        sheet.step("Interpretation 343", f"Concrete round its {rs[j_c].bore_mm:g} mm drop pipe, {od:g} mm outside, "
                                         f"{inp.encasement_mm:g} mm thick", "((D_o + 2 e)^2 - pi D_o^2 / 4) d",
                   f"({side / 1000.0:g}^2 - pi x {od / 1000.0:g}^2 / 4) x {d_c:.3f}", _encased(od, inp.encasement_mm, d_c), "m3", 3)
        sheet.table("Interpretation 343", "Drop connections: the sewer arriving, its invert and the invert leaving, the drop, and the "
                                          "drop pipe of its bore down the outside of the manhole",
                    [("Manhole", "", 0), ("Reach", "", 0), ("Bore", "mm", 0), ("Invert in", "m", 3), ("Invert out", "m", 3),
                     ("Drop", "m", 3), ("Concrete", "m3", 3)],
                    [[m, lab[j], rs[j].bore_mm, rs[j].invert_down_m, lv[m].invert, d,
                      _encased(rs[j].bore_mm + 2.0 * walls[rs[j].bore_mm], inp.encasement_mm, d)] for m, j, d in connections])

    # The trenches and pipes
    sheet.section("Trenches")
    used = sorted({r.bore_mm for r in rs})
    sheet.step("Input", "Walls of the pipes", "", "", ", ".join(f"{b:g} mm: {walls[b]:g}" for b in used), "mm")
    sheet.step("Input", "Working space each side, least width, bedding", "", "",
               f"{inp.working_space_mm:g}, {inp.least_width_mm:g}, {inp.bed_mm:g}", "mm")
    sheet.step("Input", "Side slope of the trenches", "s", "", "vertical" if inp.side_slope == 0 else f"{inp.side_slope:g} : 1", "")
    kd = max(range(len(rs)), key=lambda k: (max(tr[k].depth_up, tr[k].depth_down), -k))
    r_d, t_d = rs[kd], tr[kd]
    wall_d = walls[r_d.bore_mm]
    sheet.step("Interpretation 344", f"The deepest trench, reach {lab[kd]}: its pipe between the manholes' inner faces", "L_p = L - a_u / 2 "
               "- a_d / 2", f"{r_d.length_m:g} - {faces[r_d.from_mh]:g} - {faces[r_d.to_mh]:g}", t_d.pipe, "m", 3)
    sheet.step("Interpretation 344", "Outside diameter of the pipe", "D_o = D + 2 t", f"{r_d.bore_mm:g} + 2 x {wall_d:g}",
               t_d.outside * 1000.0, "mm", 0)
    sheet.step("Interpretation 344", "Width of the trench at its bottom", "B = max(B_min, D_o + 2 w)",
               f"max({inp.least_width_mm:g}, {t_d.outside * 1000.0:g} + 2 x {inp.working_space_mm:g})", t_d.width * 1000.0, "mm", 0)
    sheet.step("Interpretation 344", "Depths of the trench at the inner faces, the ground to the bedding's underside", "H = z - IL + t + t_b",
               "", f"{t_d.depth_up:.3f} and {t_d.depth_down:.3f}", "m")
    for i, v in enumerate(t_d.stages):
        if v > 0:
            sheet.step("Interpretation 344", f"Excavation {_stage(inp, i)}", "", "", v, "m3", 3)
    sheet.step("Interpretation 344", "Excavation in all", "V = int (B H + s H^2) dx", "", t_d.excavation, "m3", 3)
    sheet.step("Interpretation 345", "Bedding", "B t_b L_p", f"{t_d.width:g} x {inp.bed_mm / 1000.0:g} x {t_d.pipe:.3f}", t_d.bedding,
               "m3", 3)
    sheet.step("Interpretation 345", "Backfill, less the bedding and the pipe", "V - B t_b L_p - pi D_o^2 L_p / 4",
               f"{t_d.excavation:.3f} - {t_d.bedding:.3f} - {t_d.pipe_volume:.3f}", t_d.backfill, "m3", 3)
    sheet.table("Interpretation 344", "Trenches: each reach's pipe between the manholes' inner faces, the trench's width at its bottom "
                                      "and its depths at the faces, the excavation, the bedding and the backfill",
                [("Reach", "", 0), ("Bore", "mm", 0), ("Pipe", "m", 2), ("Width", "m", 2), ("Depth up", "m", 2), ("Depth down", "m", 2),
                 ("Excavation", "m3", 2), ("Bedding", "m3", 2), ("Backfill", "m3", 2)],
                [[lab[k], rs[k].bore_mm, tr[k].pipe, tr[k].width, tr[k].depth_up, tr[k].depth_down, tr[k].excavation, tr[k].bedding,
                  tr[k].backfill] for k in range(len(rs))])
    stage_totals = [sum(t.stages[i] for t in tr) for i in range(stages)]
    sheet.table("Interpretation 344", "Excavation by the stages of depth below the ground",
                [("Stage", "", 0), ("Excavation", "m3", 3)],
                [[_stage(inp, i), v] for i, v in enumerate(stage_totals) if v > 0])
    excavation = sum(t.excavation for t in tr)
    sheet.step("Interpretation 344", "Excavation of the trenches in all", "sum V", "", excavation, "m3", 3)

    # The quantities, the design's own lines for the estimate (D104)
    name = PIPE_NAMES[inp.material]
    lines: list[dict[str, Any]] = []

    def line(key: str, label: str, unit: str, value: float, dp: int = 3) -> None:
        lines.append({"key": key, "label": label, "unit": unit, "value": round(value, dp) if unit != "no" else int(round(value))})

    for b in used:
        line(f"pipe_{_key(b)}", f"{name} pipes of {b:g} mm bore", "m", sum(tr[k].pipe for k in range(len(rs)) if rs[k].bore_mm == b))
    for i, v in enumerate(stage_totals):
        if v > 0:
            line(f"trench_{_key(i * inp.stage_m * 1000)}_{_key((i + 1) * inp.stage_m * 1000)}", f"Excavation in trenches, {_stage(inp, i)}",
                 "m3", v)
    line("trench", "Excavation in trenches, in all", "m3", excavation)
    if inp.bed_mm > 0:
        line("bedding", f"Bedding under the pipes, {inp.bed_mm:g} mm", "m3", sum(t.bedding for t in tr))
    line("backfill", "Backfill of the trenches", "m3", sum(t.backfill for t in tr))
    by_chamber: dict[tuple[str, float, float], list[str]] = {}
    for m in order:
        c = fit[m].chamber
        by_chamber.setdefault((c.shape, c.length, c.width), []).append(m)
    for (shape, a, w), ms in sorted(by_chamber.items(), key=lambda e: (e[0][0] != "rectangular", e[0][2], e[0][1])):
        c = Chamber(shape, a, w, 0.0)
        line(f"manholes_{_chamber_key(c)}", f"Manholes, {_chamber_words(c)}", "no", len(ms))
        line(f"manhole_depth_{_chamber_key(c)}", f"Manholes, {_chamber_words(c)}: depth in all", "m", sum(lv[m].depth for m in ms))
    by_bore: dict[float, list[float]] = {}
    for _m, j, d in connections:
        by_bore.setdefault(rs[j].bore_mm, []).append(d)
    for b, ds in sorted(by_bore.items()):
        line(f"drops_{_key(b)}", f"Drop connections of {b:g} mm", "no", len(ds))
        line(f"drop_height_{_key(b)}", f"Drop connections of {b:g} mm: drop in all", "m", sum(ds))
    if connections and inp.encasement_mm > 0:
        line("drop_concrete", "Concrete round the drop pipes", "m3",
             sum(_encased(rs[j].bore_mm + 2.0 * walls[rs[j].bore_mm], inp.encasement_mm, d) for _m, j, d in connections))
    line("covers", f"Manhole covers and frames, {inp.cover_grade}, {inp.opening_mm:g} mm clear", "no", len(order))
    line("steps", "Manhole steps", "no", sum(fit[m].steps for m in order))
    if shafts:
        line("shafts", f"Access shafts of {inp.shaft_mm:g} mm: height in all", "m", sum(fit[m].shaft for m in shafts))
    basis = [
        "Pipes measured along each reach between the inner faces of the manholes at its ends; trenches, bedding and backfill over the "
        "same lengths (interpretation 344).",
        f"Trenches {inp.working_space_mm:g} mm beyond each side of the pipe at the bottom and not narrower than {inp.least_width_mm:g} mm, "
        f"dug to the underside of the bedding, {'their sides vertical' if inp.side_slope == 0 else f'their sides at {inp.side_slope:g} : 1'}, "
        f"the ground taken straight between the manholes; the excavation in stages of {inp.stage_m:g} m below the ground.",
        f"Bedding across the trench's bottom, {inp.bed_mm:g} mm thick; backfill the excavation less the bedding and the pipes "
        "(interpretation 345).",
        "Manholes by their chambers, with the depth of each to its invert: their own excavation, concrete, masonry, plaster and "
        "benching are in the estimate's manhole items, priced by the manhole; a cover and frame for each, and the steps in them.",
        f"Drop connections by the bore of the sewer arriving, their pipes down the outside of the manholes encased in "
        f"{inp.encasement_mm:g} mm of concrete (interpretation 343).",
    ]

    # The chart: the chambers against the sizes for the depths
    charts = [_chart(inp, order, lv, fit)]

    # Notes
    sheet.flag("info", "The chambers, the opening, the steps and the working chamber are IS 4111 (Part 1)'s as commonly published: "
                       "confirm them with the code before adopting the schedule (D53).")
    if inp.walls == SewerManholesInput.model_fields["walls"].default:
        sheet.flag("info", "The walls of the pipes are illustrative: enter those of the pipes to be laid, for the trenches' depths and "
                           "the backfill (interpretation 344).")
    beyond = [m for m in order if not fit[m].listed]
    if beyond:
        sheet.flag("warning", f"{_cap(_things('manhole', beyond))} {'needs' if len(beyond) == 1 else 'need'} a chamber beyond the sizes "
                              "IS 4111 (Part 1) gives, for the depth or the sewer: design "
                              f"{'it' if len(beyond) == 1 else 'them'} for the sewer (marked * in the schedule).")
    if connections:
        named = [f"reach {lab[j]} into {m} ({d:.2f} m)" for m, j, d in connections]
        sheet.flag("info", f"Drop connection{'s' if len(named) > 1 else ''}: " + ", ".join(named[:MOST_NAMED]) + (
            f" and {len(named) - MOST_NAMED} more" if len(named) > MOST_NAMED else "") + ".")

    checks = sheet.checks()
    ok = sheet.all_ok()
    counts = ", ".join(f"{len(ms)} {_chamber_words(Chamber(s_, a, w, 0.0))}" for (s_, a, w), ms in
                       sorted(by_chamber.items(), key=lambda e: (e[0][0] != "rectangular", e[0][2], e[0][1])))
    key_results = [
        {"label": "Manholes", "sym": "", "value": counts, "unit": "", "dp": 0},
        {"label": f"Deepest manhole, {deep}", "sym": "h", "value": round(l_d.depth, 2), "unit": "m", "dp": 2},
        {"label": "Drop connections", "sym": "", "value": len(connections), "unit": "", "dp": 0},
        {"label": "Pipes laid", "sym": "", "value": round(sum(t.pipe for t in tr), 2), "unit": "m", "dp": 2},
        {"label": "Excavation of the trenches", "sym": "V", "value": round(excavation, 2), "unit": "m3", "dp": 2},
        {"label": "Steps", "sym": "", "value": sum(fit[m].steps for m in order), "unit": "", "dp": 0},
    ]
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c_ in checks if c_.ok), "checks_total": len(checks), "max_utilisation": None,
        "key_results": key_results,
        "data": {
            "manholes": [{"manhole": m, "depth": round(lv[m].depth, 9), "kind": lv[m].kind, "chamber": fit[m].chamber.name(),
                          "listed": fit[m].listed, "steps": fit[m].steps, "shaft": round(fit[m].shaft, 9)} for m in order],
            "drops": [[m, lab[j], round(d, 9)] for m, j, d in connections], "deepest": deep,
            "pipes_m": round(sum(t.pipe for t in tr), 9), "excavation_m3": round(excavation, 9),
        },
        "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": {"lines": lines, "basis": basis}, "drawing": None,
        "charts": charts,
    }


def _margin(f: Fitted) -> float:
    """How much larger a chamber is than the size for its depth, the lesser of its length and width over the size's, mm."""
    c, h = f.chamber, f.for_depth
    return math.inf if h is None else min(c.length - h.length, c.width - h.width)


def _stage(inp: SewerManholesInput, i: int) -> str:
    return f"{i * inp.stage_m:g} to {(i + 1) * inp.stage_m:g} m deep"


def _encased(outside_mm: float, encasement_mm: float, drop_m: float) -> float:
    """The concrete round a drop pipe, a square of its outside diameter and the encasement each side, over the drop, m3."""
    side = (outside_mm + 2.0 * encasement_mm) / 1000.0
    return (side ** 2 - math.pi * (outside_mm / 1000.0) ** 2 / 4.0) * drop_m


def _chart(inp: SewerManholesInput, order: list[str], lv: dict[str, Level], fit: dict[str, Fitted]) -> dict[str, Any]:
    """Each manhole's chamber, its width across, against its depth, over the sizes the code gives for the depths."""
    deepest = max(lv[m].depth for m in order)
    ends = [c.depth for c in is4111.chambers(inp.shape) if c.depth >= deepest - TOL]
    x_max = ends[0] if ends else deepest
    steps_line: list[list[float]] = []
    x = 0.0
    for c in (is4111.RECTANGULAR_CHAMBERS if inp.shape == "rectangular" else ()) + is4111.CIRCULAR_CHAMBERS:
        if c.depth <= x + TOL:
            continue  # a chamber for depths the one before has served
        end = min(c.depth, x_max)
        steps_line += [[round(x, 3), c.width], [round(end, 3), c.width]]
        x = end
        if x >= x_max - TOL:
            break
    labelled = {max(order, key=lambda m: (lv[m].depth, -order.index(m)))} | {m for m in order if not fit[m].listed}
    pts = [[round(lv[m].depth, 3), fit[m].chamber.width] for m in order]
    return {
        "id": "chambers", "title": f"Chambers of the manholes by their depths, {inp.mark}",
        "x": {"label": "Depth to the invert", "unit": "m", "from_zero": True},
        "y": {"label": "Chamber's width", "unit": "mm", "from_zero": True},
        "series": [
            {"name": f"Size for the depth, {REF}", "kind": "line", "ink": "muted", "points": steps_line},
            {"name": "Manholes", "kind": "point", "slot": 1, "points": pts, "labels": [m if m in labelled else "" for m in order]},
        ],
        "note": "A manhole above the line has a chamber wider than its depth calls for, for the benching beside its largest sewer. The "
                "schedule gives every chamber.",
    }
