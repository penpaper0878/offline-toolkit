"""RCC rectangular water tank resting on the ground, to IS 3370: a ground service reservoir or a sump of one to four compartments
side by side, its walls and its floor. The plan, the depth and the levels may be taken from a service reservoir saved in the project
(D97); the roof slab is designed as a slab, and here only holds the walls' tops or rests on them.

* The walls analysed together as plates (``engineering/plates.py``): fixed at the floor or hinged on it, their tops free or held by a
  roof tied to them, joined at the corners and where the dividing walls meet the side walls, in place of IS 3370 (Part 4)'s tables,
  which give the same theory's moments for one panel at a time (interpretation 296).
* The cases, each in service and at collapse with the water and the earth at 1.5: every compartment full with no earth outside; each
  compartment full and the others empty; with three or more, each emptied and the others full; and the tank empty with the earth
  outside at rest, its surcharge and the groundwater (interpretation 300).
* The walls in three groups, the side walls (along the compartments' widths, the dividing walls meeting them), the end walls and the
  dividing walls, each face's bars in each direction uniform over the group: at collapse the moment with the direct tension the walls
  meeting it put on it (``engineering/is3370.py``), in service the width of the cracks, the stress in the bars, the least steel of the
  surface zones and the spacing; shear at the base and at the joints without shear reinforcement (interpretations 301, 302).
* The floor on the ground: its mesh for the least steel and the walls' thrust across it; its edges for the walls' base moments, with
  extra bars as far as the moment, spread into the ground as a beam on an elastic foundation, needs them; the uplift of the
  groundwater against its own weight (interpretation 303).
* The empty tank against flotation, and the net pressure on the ground of the full tank against the safe bearing pressure
  (interpretation 304).

Worked example (the defaults): Sahyadri Nagar's master balancing reservoir (WAT-020), two compartments 21.8 m by 32.7 m inside, the
floor at 605.2 m, the full supply level at 610.0 m and the walls' tops at 610.3 m under a roof tied to them, the ground at 606.0 m;
walls 450 mm, the dividing wall 400 mm and the floor 450 mm, M 30 and Fe 500, cracks to 0.2 mm.
tests/handcheck/check_rectangular_tank.py reproduces the analysis by finite differences and the design independently.

Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engineering import is456, is3370
from app.engineering import plates as pl
from app.engineering.is456_slabs import shear_factor_k
from app.engineering.rebar import bar_area
from app.engineering.trace import CalcSheet
from app.modules.structural.domain.earthwork import pcc_margin_field, pcc_thickness_field, side_slope_field, working_space_field

ELEMENT_TYPE = "rectangular_tank"
ENGINE_VERSION = "1.0.0"
REF = is456.CODE
CODE_BASIS = (is3370.PART1, is3370.PART2, is3370.PART4, is456.CODE, "IS 875 (Part 1):1987", "IS 2502:1963")

ROOF_LABELS = {"tied": "A slab tied to the walls (their tops held)", "resting": "A slab resting on the walls (their tops free)",
               "none": "None: an open tank"}
BASE_LABELS = {"fixed": "Fixed: the floor holds them from turning", "hinged": "Hinged: free to turn on the floor (a sliding or pinned joint)"}
CRACK_LABELS = {"normal": "0.2 mm", "tight": "0.1 mm: an aggressive liquid or exposure"}
CRACK_WIDTH = {"normal": 0.2, "tight": 0.1}
IMPORT_PLAN = {
    "element_type": "service_reservoir", "title": "Service reservoir",
    "fields": {"compartments": "compartments", "length_m": "length", "width_m": "width", "floor_level_m": "floor", "fsl_m": "fsl",
               "top_level_m": "top", "ground_m": "ground"},
    "only": {"shape": ["rectangular"], "kind": ["gsr", "sump"]},
    "only_why": "it is circular or elevated, and only a rectangular tank resting on the ground is designed here",
}

Roof = Literal["tied", "resting", "none"]
Crack = Literal["normal", "tight"]

_ROOFED = {"roof": ["tied", "resting"]}
GAMMA_F = 1.5  # IS 456 Table 18 for the dead and imposed loads; the water and the earth alike (interpretation 300)
NU = 0.2  # Poisson's ratio of concrete, as commonly taken
GAMMA_GW = 9.81  # kN/m3, the groundwater, whatever the liquid held
FLOTATION = 1.2  # the least factor against flotation, as commonly taken
DIAS = (10, 12, 16, 20, 25)
LEAST_SPACING = 100.0  # mm, between bars' centres
LONGEST_SPACING = 300.0  # mm: IS 456 Cl. 26.3.3(b)(1), not more than 3 d nor 300 mm
STOCK = 12000.0  # mm, the bars' stock length: longer runs are lapped
MOST_HEIGHT = 10.0  # m, the walls' height


def _f(default: Any, title: str, group: str, unit: str = "", labels: dict[str, str] | None = None,
       show_if: dict[str, Any] | None = None, blank: str | None = None, import_from: dict[str, Any] | None = None, **kw: Any) -> Any:
    """A field with the property grid's metadata."""
    extra: dict[str, Any] = {"group": group, "unit": unit}
    for key, value in (("labels", labels), ("show_if", show_if), ("blank", blank), ("import_from", import_from)):
        if value:
            extra[key] = value
    return Field(default, title=title, json_schema_extra=extra, **kw)


class RectangularTankInput(BaseModel):
    """Everything the tank's engine reads. Plan in metres, levels in metres, thicknesses in mm, loads in kN."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("Sahyadri Nagar MBR", "Tank mark", "Member", min_length=1, max_length=40)
    plan_source: str = _f("Service reservoir Sahyadri Nagar MBR", "Source of the plan and levels", "Plan", max_length=120,
                          import_from=IMPORT_PLAN,
                          description="The service reservoir or sump the compartments and levels are from, recorded on the sheet; "
                                      "filled when they are taken from one")
    compartments: int = _f(2, "Compartments", "Plan", ge=1, le=4,
                           description="Side by side across their widths, the dividing walls along their length")
    length_m: float = _f(32.7, "Length of a compartment", "Plan", "m", ge=2, le=60, description="Inside the walls, along the dividing walls")
    width_m: float = _f(21.8, "Width of a compartment", "Plan", "m", ge=2, le=60, description="Inside the walls, across the compartments")
    floor_level_m: float = _f(605.2, "Floor level", "Levels", "m", ge=-500, le=9000, description="The top of the floor")
    fsl_m: float = _f(610.0, "Full supply level", "Levels", "m", ge=-500, le=9000)
    top_level_m: float = _f(610.3, "Top of the walls", "Levels", "m", ge=-500, le=9000,
                            description="The underside of the roof: the full supply level and the free board")
    ground_m: float = _f(606.0, "Ground outside the tank", "Levels", "m", ge=-500, le=9000,
                         description="The finished ground against the walls; at the top of the walls for a sump buried to its roof")
    groundwater_m: float | None = _f(None, "Groundwater level", "Levels", "m", blank="below the floor", ge=-500, le=9000,
                                     description="The highest expected, not above the ground; blank: below the floor's underside")
    roof: Roof = _f("tied", "Roof", "Roof", labels=ROOF_LABELS,
                    description="The roof slab itself is designed with the slab elements; here it holds the walls' tops or rests on them")
    roof_mm: float = _f(200, "Roof slab", "Roof", "mm", show_if=_ROOFED, ge=100, le=600, description="Its thickness, for its weight")
    roof_finish_kn_m2: float = _f(1.5, "Roof finishes", "Roof", "kN/m2", show_if=_ROOFED, ge=0, le=10,
                                  description="The waterproofing and the screed")
    roof_imposed_kn_m2: float = _f(0.75, "Roof imposed load", "Roof", "kN/m2", show_if=_ROOFED, ge=0, le=10,
                                   description="IS 875 (Part 2): 0.75 for a flat roof without access, 1.5 with")
    wall_mm: float = _f(450, "Outer walls", "Sections", "mm", ge=200, le=1000, description="Their thickness, uniform over the height")
    dividing_mm: float = _f(400, "Dividing walls", "Sections", "mm", show_if={"compartments": [2, 3, 4]}, ge=200, le=1000)
    floor_mm: float = _f(450, "Floor", "Sections", "mm", ge=150, le=1500, description="Its thickness, uniform")
    projection_mm: float = _f(300, "Floor beyond the walls", "Sections", "mm", ge=0, le=3000, description="Beyond the outer walls' outer faces")
    base: pl.Base = _f("fixed", "Walls at the floor", "Analysis", labels=BASE_LABELS)
    fck: Literal[30, 35, 40, 45, 50] = _f(30, "Concrete grade", "Materials", "N/mm2", labels={str(g): f"M{g}" for g in (30, 35, 40, 45, 50)})
    fy: Literal[415, 500, 550] = _f(500, "Steel", "Materials", "N/mm2", labels={str(g): f"Fe {g}" for g in (415, 500, 550)})
    cover_mm: float = _f(45, "Clear cover", "Materials", "mm", ge=20, le=100, description="To every bar, both faces")
    crack: Crack = _f("normal", "Width of the cracks", "Materials", labels=CRACK_LABELS)
    liquid_kn_m3: float = _f(9.81, "Unit weight of the liquid", "Loading", "kN/m3", ge=9, le=15)
    concrete_kn_m3: float = _f(25, "Unit weight of concrete", "Loading", "kN/m3", ge=20, le=30, description="IS 875 (Part 1)")
    soil_kn_m3: float = _f(18, "Unit weight of the soil", "Soil", "kN/m3", ge=14, le=22)
    soil_sat_kn_m3: float = _f(20, "Saturated unit weight of the soil", "Soil", "kN/m3", ge=15, le=24)
    phi_deg: float = _f(30, "Angle of shearing resistance phi'", "Soil", "deg", ge=15, le=45)
    surcharge_kn_m2: float = _f(0, "Surcharge on the ground", "Soil", "kN/m2", ge=0, le=100, description="A road or a stack beside the tank")
    sbc_kn_m2: float = _f(150, "Safe bearing pressure", "Soil", "kN/m2", gt=0, le=5000, description="Net, from the soil investigation")
    subgrade_kn_m3: float = _f(30000, "Modulus of subgrade reaction", "Soil", "kN/m3", ge=2000, le=500000,
                               description="Illustrative in the worked example: for how far the moments at the floor's edges spread")
    pcc_thickness_mm: float = pcc_thickness_field("the floor")
    pcc_margin_mm: float = pcc_margin_field("the floor")
    working_space_mm: float = working_space_field()
    side_slope: float = side_slope_field()

    @model_validator(mode="after")
    def _consistent(self) -> RectangularTankInput:
        floor, fsl, top = self.floor_level_m, self.fsl_m, self.top_level_m
        if not floor < fsl <= top:
            raise ValueError("The full supply level must lie above the floor and not above the top of the walls.")
        if top - floor > MOST_HEIGHT + 1e-9 or top - floor < 1.0 - 1e-9:
            raise ValueError(f"The walls must be 1 m to {MOST_HEIGHT:.0f} m high, from the floor to their top.")
        underside = floor - self.floor_mm / 1000.0
        if self.ground_m < underside - 1e-9:
            raise ValueError("The tank rests on the ground: the ground outside cannot be below the floor's underside.")
        if self.ground_m > top + 1e-9:
            raise ValueError("The ground cannot be above the top of the walls: earth over the roof is not covered.")
        if self.groundwater_m is not None and self.groundwater_m > self.ground_m + 1e-9:
            raise ValueError("The groundwater cannot be above the ground outside: a tank in flood water is not covered.")
        if self.soil_sat_kn_m3 <= self.soil_kn_m3 - 1e-9 and self.groundwater_m is not None:
            raise ValueError("The saturated unit weight of the soil cannot be less than its unit weight.")
        return self


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


@dataclass(frozen=True)
class Geometry:
    """The plan and levels (m): a compartment inside, the walls' thicknesses, the plates' lengths between centrelines, the outlines."""

    n: int
    B: float
    L: float
    to: float
    td: float
    tf: float
    proj: float
    H: float  # the walls' height, the floor's top to their top
    hw: float  # the depth of water
    he: float  # the earth above the floor's top, outside
    hg: float | None  # the groundwater above the floor's top (negative between it and the underside), None below the underside
    uplift: float  # the groundwater's head on the floor's underside
    xc: float  # the side walls' length between the end walls' centrelines
    yc: float  # the end and dividing walls' length between the side walls' centrelines
    x_in: float
    y_in: float
    x_out: float
    y_out: float
    x_f: float
    y_f: float
    junctions: tuple[float, ...]  # the dividing walls' centrelines along the south wall, from the west wall's centreline


def geometry(inp: RectangularTankInput) -> Geometry:
    n = inp.compartments
    to, td, tf, proj = inp.wall_mm / 1000.0, inp.dividing_mm / 1000.0, inp.floor_mm / 1000.0, inp.projection_mm / 1000.0
    if n == 1:
        td = 0.0
    B, L = inp.width_m, inp.length_m
    x_in, y_in = n * B + (n - 1) * td, L
    underside = inp.floor_level_m - tf
    gw = inp.groundwater_m
    hg = None if gw is None or gw <= underside + 1e-9 else gw - inp.floor_level_m
    return Geometry(
        n=n, B=B, L=L, to=to, td=td, tf=tf, proj=proj,
        H=inp.top_level_m - inp.floor_level_m, hw=inp.fsl_m - inp.floor_level_m, he=max(inp.ground_m - inp.floor_level_m, 0.0),
        hg=hg, uplift=0.0 if hg is None else gw - underside,  # type: ignore[operator]
        xc=x_in + to, yc=y_in + to, x_in=x_in, y_in=y_in, x_out=x_in + 2 * to, y_out=y_in + 2 * to,
        x_f=x_in + 2 * to + 2 * proj, y_f=y_in + 2 * to + 2 * proj,
        junctions=tuple(to / 2 + (k + 1) * B + k * td + td / 2 for k in range(n - 1)),
    )


# The plates: 0 the south wall (x east, n south), 1 the east (x north, n east), 2 the north (x west, n north), 3 the west (x south,
# n west), then the dividing walls (x north, n east). Walls anticlockwise, each n outward: s = -1 at every joint. Joints 0 to 3 the
# corners SW, SE, NE, NW; 4 + k the dividing wall k's foot on the south wall, 4 + (n - 1) + k on the north wall.
DIRECTIONS = ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0))
GROUPS = ("side", "end", "dividing")
GROUP_TITLES = {"side": "Side walls", "end": "End walls", "dividing": "Dividing walls"}


def group_plates(g: Geometry) -> dict[str, list[int]]:
    return {"side": [0, 2], "end": [1, 3], "dividing": list(range(4, 4 + g.n - 1))}


def direction(k: int) -> tuple[tuple[float, float], tuple[float, float]]:
    """A plate's direction along it and its normal n (a quarter turn clockwise from it), in plan (x east, y north)."""
    e = DIRECTIONS[k] if k < 4 else (0.0, 1.0)
    return e, (e[1], -e[0])


def rigidity(t: float, fck: float) -> float:
    """D = E t^3 / [12 (1 - nu^2)], kN m, E = 5000 sqrt(f_ck) (IS 456 Cl. 6.2.3.1); only the walls' ratios bear on the moments."""
    return 5000.0 * math.sqrt(fck) * 1000.0 * t ** 3 / (12.0 * (1.0 - NU * NU))


def plates_of(g: Geometry, fck: float) -> tuple[pl.Plate, ...]:
    n, xc, yc = g.n, g.xc, g.yc
    do, dd = rigidity(g.to, fck), rigidity(g.td, fck) if n > 1 else 0.0
    south = pl.Plate(xc, do, (pl.Line(0.0, 0, -1), *(pl.Line(x, 4 + k, -1) for k, x in enumerate(g.junctions)), pl.Line(xc, 1, -1)))
    north = pl.Plate(xc, do, (pl.Line(0.0, 2, -1), *(pl.Line(xc - g.junctions[k], 4 + (n - 1) + k, -1) for k in range(n - 2, -1, -1)),
                              pl.Line(xc, 3, -1)))
    east = pl.Plate(yc, do, (pl.Line(0.0, 1, -1), pl.Line(yc, 2, -1)))
    west = pl.Plate(yc, do, (pl.Line(0.0, 3, -1), pl.Line(yc, 0, -1)))
    dividing = tuple(pl.Plate(yc, dd, (pl.Line(0.0, 4 + k, -1), pl.Line(yc, 4 + (n - 1) + k, -1))) for k in range(n - 1))
    return (south, east, north, west, *dividing)


@dataclass(frozen=True)
class Case:
    name: str
    loads: dict[Any, pl.Pressure]
    water: tuple[int, ...]  # the compartments full
    earth: bool


def water_pressure(gamma: float, hw: float) -> pl.Pressure:
    return ((0.0, gamma * hw), (hw, 0.0))


def earth_pressure(inp: RectangularTankInput, g: Geometry) -> tuple[pl.Pressure, float]:
    """The pressure on an outer wall of the empty tank, inward (negative along n), at rest: K_0 = 1 - sin phi' (Jaky, as commonly
    taken for a wall the corners hold from yielding), on the effective stress, the surcharge's K_0 q to the ground, and the
    groundwater's own pressure below its level (interpretation 300). Returns the pressure and K_0."""
    k0 = 1.0 - math.sin(math.radians(inp.phi_deg))
    he, gw = g.he, GAMMA_GW
    if he <= 0:
        return (), k0
    hg = min(max(g.hg, 0.0), he) if g.hg is not None else 0.0
    gs, gsat, q = inp.soil_kn_m3, inp.soil_sat_kn_m3, inp.surcharge_kn_m2

    def p(y: float) -> float:
        above = gs * (he - max(y, hg)) if y < he else 0.0
        below = (gsat - GAMMA_GW) * (hg - y) if y < hg else 0.0
        water = gw * (hg - y) if y < hg else 0.0
        return -(k0 * (above + below + q) + water)

    pts: list[tuple[float, float]] = [(0.0, p(0.0))]
    if 0 < hg < he:
        pts.append((hg, p(hg)))
    pts.append((he, -k0 * q))
    if q > 0:
        pts.append((he, 0.0))
    return tuple(pts), k0


def cases_of(inp: RectangularTankInput, g: Geometry) -> list[Case]:
    """The cases (interpretation 300): water in the compartments named, no earth outside; and the empty tank with the earth."""
    n = g.n
    water = water_pressure(inp.liquid_kn_m3, g.hw)
    neg = tuple((y, -v) for y, v in water)

    def full(comps: tuple[int, ...], name: str) -> Case:
        loads: dict[Any, pl.Pressure] = {}
        for c in comps:
            loads[(0, c)] = water  # the south wall's part c, west to east
            loads[(2, n - 1 - c)] = water  # the north wall runs west
            if c == 0:
                loads[3] = water
            if c == n - 1:
                loads[1] = water
            if c > 0:  # the dividing wall west of it, its n east: the water pushes it west
                k = 4 + c - 1
                loads[k] = neg if k not in loads else ()
            if c < n - 1:
                k = 4 + c
                loads[k] = water if k not in loads else ()
        return Case(name, {k: v for k, v in loads.items() if v}, comps, False)

    out = [full(tuple(range(n)), "All compartments full" if n > 1 else "Full")]
    if n > 1:
        out += [full((c,), f"Compartment {c + 1} full, the others empty") for c in range(n)]
    if n > 2:
        out += [full(tuple(x for x in range(n) if x != c), f"Compartment {c + 1} empty, the others full") for c in range(n)]
    earth, _ = earth_pressure(inp, g)
    if earth:
        out.append(Case("Empty, the earth outside" + (" with the groundwater" if g.hg is not None and g.hg > 0 else ""),
                        {k: earth for k in range(4)}, (), True))
    return out


@dataclass(frozen=True)
class Point:
    """A moment and the direct tension with it, in service (kN m/m, kN/m), and where: the case, the plate, x and y (m)."""

    m: float
    n: float
    case: int
    plate: int
    x: float
    y: float


def pareto(points: list[Point]) -> list[Point]:
    """The points not exceeded in both the moment and the tension by another: the steel each face needs rises with both."""
    out: list[Point] = []
    best = -math.inf
    for p in sorted(points, key=lambda q: (-q.m, -q.n)):
        if p.n > best + 1e-9:
            out.append(p)
            best = p.n
    return out


@dataclass
class Envelope:
    """The analysis read for the design: each group's points by direction and face, its shears, the floor's edges."""

    points: dict[tuple[str, str, str], list[Point]] = field(default_factory=dict)  # (group, direction, face) -> the points
    base_shear: dict[tuple[str, str], Point] = field(default_factory=dict)  # (group, face in tension) -> the greatest
    joint_shear: dict[tuple[str, str], Point] = field(default_factory=dict)
    floor_edge: dict[tuple[str, str], list[Point]] = field(default_factory=dict)  # (outer or dividing, top or bottom) -> points
    floor_tension: dict[str, float] = field(default_factory=dict)  # "x", "y" -> kN/m across the floor
    tie: float = 0.0  # the greatest pull of the walls' tops on the roof, kN/m (near the corners they push on it)
    table: list[list[float | str | None]] = field(default_factory=list)
    profiles: dict[str, list[tuple[float, float]]] = field(default_factory=dict)  # M_y up each group's first wall, all full (dividing: one)
    profile_x: dict[str, float] = field(default_factory=dict)  # where along the wall: a side wall's first compartment's middle, else its own
    along: list[tuple[float, float]] = field(default_factory=list)  # M_x along the south wall near its mid-height, all full
    along_y: float = 0.0  # the height of that line, m


def _faces(group: str) -> tuple[str, ...]:
    return ("each",) if group == "dividing" else ("inner", "outer")


def _face_m(group: str, face: str, m: float) -> float:
    """The moment putting the face named in tension (positive puts the face on the side of n in tension: the outer face)."""
    if face == "each":
        return abs(m)
    return m if face == "outer" else -m


def tensions(model: pl.Model, rs: list[pl.PlateResult]) -> list[list[list[float]]]:
    """For each plate, each part between two of its lines and each height, the direct tension along it (kN/m): the walls meeting it
    at its joints pull on it with their forces there (the thrust of each, both its sides, along its n), and the tension in a part
    is found by statics from either end, the greater taken; not less than nought (interpretation 301)."""
    plates = model.plates
    at: dict[int, list[tuple[int, int]]] = {}
    for q, p in enumerate(plates):
        for m, ln in enumerate(p.lines):
            at.setdefault(ln.joint, []).append((q, m))
    ny = model.ny
    out: list[list[list[float]]] = []
    for k, p in enumerate(plates):
        e, _ = direction(k)
        forces = []
        for ln in p.lines:
            f = [0.0] * (ny + 1)
            for q, mq in at[ln.joint]:
                if q == k:
                    continue
                nq = direction(q)[1]
                dot = nq[0] * e[0] + nq[1] * e[1]
                if dot:
                    for j in range(ny + 1):
                        f[j] += (rs[q].before[mq][j] + rs[q].after[mq][j]) * dot
            forces.append(f)
        parts = []
        for s in range(len(p.lines) - 1):
            parts.append([max(-sum(forces[m][j] for m in range(s + 1)), sum(forces[m][j] for m in range(s + 1, len(p.lines))), 0.0)
                          for j in range(ny + 1)])
        out.append(parts)
    return out


def envelope(g: Geometry, analysis: pl.Analysis, cases: list[Case]) -> Envelope:
    """Every case solved and read: each group's moments with the direct tension beside them (the points, cut to those that can
    govern), the shears at the base and the joints, the floor's edges, the tie at the roof, and a table of the greatest values."""
    model = analysis.model
    ny = model.ny
    groups = group_plates(g)
    env = Envelope()
    for gr in GROUPS:
        for face in _faces(gr):
            for d in ("vertical", "horizontal"):
                env.points[(gr, d, face)] = []
    env.floor_edge = {(w, f): [] for w in ("outer", "dividing") for f in ("top", "bottom")}
    fx = fy = 0.0
    for ci, case in enumerate(cases):
        rs = analysis.case(case.loads)
        nt = tensions(model, rs)
        for gr, ks in groups.items():
            if not ks:
                continue
            st = {"my_min": 0.0, "my_max": 0.0, "mx_min": 0.0, "mx_max": 0.0, "n": 0.0, "v": 0.0}
            for k in ks:
                r, at, part = rs[k], analysis.on_line[k], analysis.part[k]
                line_x = {m: r.xs[i] for i, m in at.items()}
                for i, x in enumerate(r.xs):
                    if i in at:
                        m = at[i]
                        sides = ([(m - 1, m, "before")] if m > 0 else []) + ([(m, m, "after")] if m < len(r.after) - 1 else [])
                    else:
                        sides = [(part[min(i, len(part) - 1)], None, "")]
                    for j, y in enumerate(r.ys):
                        my = r.my[i][j]
                        st["my_min"], st["my_max"] = min(st["my_min"], my), max(st["my_max"], my)
                        for face in _faces(gr):
                            env.points[(gr, "vertical", face)].append(Point(_face_m(gr, face, my), 0.0, ci, k, x, y))
                        for s, m, side in sides:
                            mx = r.mx[i][j] if m is None else (r.mx_before[m][j] if side == "before" else r.mx_after[m][j])
                            tension = nt[k][s][j]
                            st["mx_min"], st["mx_max"] = min(st["mx_min"], mx), max(st["mx_max"], mx)
                            st["n"] = max(st["n"], tension)
                            for face in _faces(gr):
                                env.points[(gr, "horizontal", face)].append(Point(_face_m(gr, face, mx), tension, ci, k, x, y))
                    v = r.base[i]
                    st["v"] = max(st["v"], abs(v))
                    key = (gr, "each" if gr == "dividing" else ("inner" if v > 0 else "outer"))
                    if abs(v) > 0 and (key not in env.base_shear or abs(v) > env.base_shear[key].m):
                        env.base_shear[key] = Point(abs(v), 0.0, ci, k, x, 0.0)
                    # the floor's edge takes the wall's base moment and its thrust as tension; under a dividing wall each side of the
                    # floor, continuous under it, takes half (interpretation 303)
                    m0 = r.my[i][0]
                    if gr == "dividing":
                        for face in ("top", "bottom"):
                            env.floor_edge[("dividing", face)].append(Point(abs(m0) / 2.0, abs(v), ci, k, x, 0.0))
                        fx = max(fx, abs(v))
                    else:
                        env.floor_edge[("outer", "top")].append(Point(-m0, max(v, 0.0), ci, k, x, 0.0))
                        env.floor_edge[("outer", "bottom")].append(Point(m0, max(v, 0.0), ci, k, x, 0.0))
                        if gr == "side":
                            fy = max(fy, v)
                        else:
                            fx = max(fx, v)
                    if model.top != "free":  # positive: the wall pulls the roof outward
                        env.tie = max(env.tie, r.top[i])
                for m in range(len(r.after)):
                    for j, y in enumerate(r.ys):
                        for t in (r.before[m][j], r.after[m][j]):
                            if t == 0.0:
                                continue
                            key = (gr, "each" if gr == "dividing" else ("inner" if t > 0 else "outer"))
                            if key not in env.joint_shear or abs(t) > env.joint_shear[key].m:
                                env.joint_shear[key] = Point(abs(t), 0.0, ci, k, line_x[m], y)
            env.table.append([case.name, GROUP_TITLES[gr], st["my_min"], st["my_max"], st["mx_min"], st["mx_max"], st["n"], st["v"]])
        if ci == 0:
            for gr in ("side", "end"):
                r = rs[groups[gr][0]]
                target = g.junctions[0] / 2.0 if gr == "side" and g.junctions else r.xs[-1] / 2.0
                i = min(range(len(r.xs)), key=lambda q, r=r, t=target: abs(r.xs[q] - t))
                env.profiles[gr] = [(round(r.my[i][j], 3), round(y, 3)) for j, y in enumerate(r.ys)]
                env.profile_x[gr] = r.xs[i]
            r, at = rs[0], analysis.on_line[0]
            jm = ny // 2
            env.along_y = r.ys[jm]
            for i, x in enumerate(r.xs):
                if i in at:
                    m = at[i]
                    if m > 0:
                        env.along.append((round(x, 3), round(r.mx_before[m][jm], 3)))
                    if m < len(r.after) - 1:
                        env.along.append((round(x, 3), round(r.mx_after[m][jm], 3)))
                else:
                    env.along.append((round(x, 3), round(r.mx[i][jm], 3)))
        if ci == 1 and groups["dividing"]:
            r = rs[groups["dividing"][0]]
            i = min(range(len(r.xs)), key=lambda q, r=r: abs(r.xs[q] - r.xs[-1] / 2.0))
            env.profiles["dividing"] = [(round(r.my[i][j], 3), round(y, 3)) for j, y in enumerate(r.ys)]
            env.profile_x["dividing"] = r.xs[i]
    env.floor_tension = {"x": fx, "y": fy}
    for key, pts in list(env.points.items()):
        env.points[key] = pareto(pts)
    for face, pts in list(env.floor_edge.items()):
        env.floor_edge[face] = pareto(pts)
    return env


# ---------------------------------------------------------------------------------------------------------------- the design


@dataclass(frozen=True)
class Bars:
    dia: int
    spacing: float

    @property
    def area(self) -> float:
        return 1000.0 * bar_area(self.dia) / self.spacing

    @property
    def label(self) -> str:
        return f"T{self.dia} @ {self.spacing:.0f}"


@dataclass(frozen=True)
class Context:
    fck: float
    fy: float
    m: float  # the long-term modular ratio
    limit: float  # mm
    cover: float  # mm
    small: bool  # no dimension above 15 m


@dataclass(frozen=True)
class Verdict:
    """A face's bars against its points: the greatest steel needed at collapse (and where), the greatest moment about the bars there
    against the limiting moment, the widest crack (and where, its kind), the greatest stress in service."""

    req: float
    req_point: Point | None
    m_s: float  # kN m/m
    m_lim: float
    width: float
    width_point: Point | None
    kind: str
    fs: float


def verdict(ctx: Context, t: float, area: float, depth: float, acr: float, c_min: float, far: is3370.Layer, points: list[Point]) -> Verdict:
    near = is3370.Layer(area, depth)
    m_lim = is456.limiting_moment(ctx.fck, ctx.fy, 1000.0, depth)
    req, req_p, ms = 0.0, None, -math.inf
    width, width_p, kind, fs = 0.0, None, "compression", 0.0
    for p in points:
        st = is3370.tension_steel(1000.0, t, depth, far.depth, ctx.fck, ctx.fy, GAMMA_F * p.m * 1e6, GAMMA_F * p.n * 1e3)
        ms = max(ms, st.m_s)
        a = st.area
        if not math.isfinite(a):  # beyond the limiting moment: the steel at it, the check of the moment failing
            a = is3370.tension_steel(1000.0, t, depth, far.depth, ctx.fck, ctx.fy, m_lim + GAMMA_F * p.n * 1e3 * (depth - t / 2.0),
                                     GAMMA_F * p.n * 1e3).area
        if a > req or req_p is None:
            req, req_p = a, p
        w = is3370.crack_width(1000.0, t, near, far, ctx.m, p.m * 1e6, p.n * 1e3, acr, c_min, ctx.limit)
        if w.width > width or width_p is None:
            width, width_p, kind = w.width, p, w.kind
        fs = max(fs, w.fs)
    return Verdict(req, req_p, max(ms, 0.0) / 1e6, m_lim / 1e6, width, width_p, kind, fs)


def passes(ctx: Context, v: Verdict, area: float, least: float, spacing: float, s_max: float) -> bool:
    return (area >= least - 1e-6 and spacing <= s_max + 1e-9 and v.req <= area + 1e-6 and v.m_s <= v.m_lim + 1e-9
            and v.width <= ctx.limit + 1e-9 and v.fs <= is3370.STEEL_STRESS * ctx.fy + 1e-9)


@dataclass(frozen=True)
class Shear:
    """Shear without shear reinforcement (IS 456 Cl. 40.2 with Cl. 40.2.1.1's k for a slab) on a face's bars in tension: at the base
    on the vertical bars, at the joints on the horizontal (interpretation 302)."""

    where: str  # "base" or "joints"
    face: str
    vu: float  # kN/m
    d: float
    pt: float
    k: float
    tc: float
    tau: float
    point: Point

    @property
    def ok(self) -> bool:
        return self.tau <= self.k * self.tc + 1e-9


def shear_of(ctx: Context, t: float, where: str, face: str, p: Point, area: float, depth: float) -> Shear:
    vu = GAMMA_F * p.m
    pt = min(100.0 * area / (1000.0 * depth), 3.0)
    return Shear(where, face, vu, depth, pt, shear_factor_k(t), is456.tau_c(ctx.fck, pt), vu * 1e3 / (1000.0 * depth), p)


@dataclass(frozen=True)
class FaceDesign:
    """One face's bars in one direction of a group of walls, or of the floor's edge, and what governs them."""

    group: str
    direction: str
    face: str
    t: float  # mm
    bars: Bars
    area: float  # mm2/m, with any extra bars
    depth: float  # mm, the bars' centre from the far face
    cover: float  # mm, to the bars' surface
    least: float  # mm2/m
    s_max: float
    v: Verdict
    ok: bool
    shear: Shear | None = None  # the shear on these bars in tension, where they carry one


def design_face(ctx: Context, group: str, direction_: str, face: str, t: float, points: list[Point], least: float,
                depth_of: Any, cover_of: Any, far: is3370.Layer, shear: tuple[str, Point] | None = None) -> FaceDesign:
    """The bars of one face (interpretation 302): of each size the widest spacing, in 10 mm steps from 100 mm to the most allowed,
    that passes every point and the shear on them, and of those the least steel; the largest size at 100 mm where none passes."""

    def trial(bars: Bars) -> FaceDesign:
        depth, cover = depth_of(bars.dia), cover_of(bars.dia)
        s_max = min(LONGEST_SPACING, 3.0 * depth)
        v = verdict(ctx, t, bars.area, depth, is3370.a_cr(bars.spacing, cover, bars.dia), cover, far, points)
        sh = shear_of(ctx, t, shear[0], face, shear[1], bars.area, depth) if shear is not None else None
        return FaceDesign(group, direction_, face, t, bars, bars.area, depth, cover, least, s_max, v,
                          passes(ctx, v, bars.area, least, bars.spacing, s_max) and (sh is None or sh.ok), sh)

    best: FaceDesign | None = None
    sizes = [d for d in DIAS if d <= t / 8.0] or [DIAS[0]]  # IS 456 Cl. 26.5.2.2: not more than an eighth of the thickness
    for dia in sizes:
        s_max = min(LONGEST_SPACING, 3.0 * depth_of(dia))
        steps = [LEAST_SPACING + 10.0 * q for q in range(int((s_max - LEAST_SPACING) / 10.0 + 1e-9) + 1)]
        if not steps or not trial(Bars(dia, steps[0])).ok:
            continue
        lo, hi = 0, len(steps) - 1
        while lo < hi:  # the widest that passes: passing is monotone in the spacing
            mid = (lo + hi + 1) // 2
            lo, hi = (mid, hi) if trial(Bars(dia, steps[mid])).ok else (lo, mid - 1)
        fd = trial(Bars(dia, steps[lo]))
        if best is None or fd.area < best.area * (1.0 - 1e-6):
            best = fd
    return best if best is not None else trial(Bars(sizes[-1], LEAST_SPACING))


def verify(ctx: Context, fd: FaceDesign, points: list[Point], far: is3370.Layer) -> FaceDesign:
    """The face again with the far face's bars as provided."""
    v = verdict(ctx, fd.t, fd.area, fd.depth, is3370.a_cr(fd.bars.spacing, fd.cover, fd.bars.dia), fd.cover, far, points)
    return FaceDesign(fd.group, fd.direction, fd.face, fd.t, fd.bars, fd.area, fd.depth, fd.cover, fd.least, fd.s_max, v,
                      passes(ctx, v, fd.area, fd.least, fd.bars.spacing, fd.s_max) and (fd.shear is None or fd.shear.ok), fd.shear)


OTHER = {"inner": "outer", "outer": "inner", "each": "each"}


@dataclass(frozen=True)
class WallDesign:
    group: str
    t: float
    least: float
    zone: float
    faces: dict[tuple[str, str], FaceDesign]  # (direction, face) -> its design


def design_walls(ctx: Context, group: str, t: float, env: Envelope) -> WallDesign:
    """A group's faces (two, alike, for the dividing walls): the vertical bars outermost, then the horizontal bars inside them; each
    first against the far face's least steel at its smallest size, then verified with the far face's bars as provided
    (interpretation 302)."""
    c = ctx.cover
    zone = is3370.surface_zones(t)[0]
    least = is3370.least_steel(zone, ctx.fy, ctx.small)
    faces = _faces(group)
    out: dict[tuple[str, str], FaceDesign] = {}
    def shear(table: dict[tuple[str, str], Point], where: str, f: str) -> tuple[str, Point] | None:
        p = table.get((group, f))
        return (where, p) if p is not None else None

    for f in faces:
        out[("vertical", f)] = design_face(ctx, group, "vertical", f, t, env.points[(group, "vertical", f)], least,
                                           lambda dia: t - c - dia / 2.0, lambda dia: c, is3370.Layer(least, c + DIAS[0] / 2.0),
                                           shear(env.base_shear, "base", f))
    for f in faces:
        dv, dv_far = out[("vertical", f)].bars.dia, out[("vertical", OTHER[f])].bars.dia
        out[("horizontal", f)] = design_face(ctx, group, "horizontal", f, t, env.points[(group, "horizontal", f)], least,
                                             lambda dia, dv=dv: t - c - dv - dia / 2.0, lambda dia, dv=dv: c + dv,
                                             is3370.Layer(least, c + dv_far + DIAS[0] / 2.0), shear(env.joint_shear, "joints", f))
    for (d, f), fd in list(out.items()):
        o = out[(d, OTHER[f])]
        out[(d, f)] = verify(ctx, fd, env.points[(group, d, f)], is3370.Layer(o.area, t - o.depth))
    return WallDesign(group, t, least, zone, out)


@dataclass(frozen=True)
class FloorDesign:
    t: float
    zones: tuple[float, float]
    least: tuple[float, float]
    top: Bars
    bottom: Bars
    d_top: float
    d_bottom: float
    tension: float  # kN/m in service, the greatest across the floor
    tension_width: float
    edge: dict[tuple[str, str], FaceDesign]  # (outer or dividing, top or bottom): the section at the edge, the mesh with any extra bars
    extra: dict[tuple[str, str], Bars | None]  # the extra bars between the mesh's, where the mesh alone does not pass
    reach: dict[tuple[str, str], float]  # mm from the wall's face the extra bars run
    lam: float  # 1/m
    ld: dict[tuple[str, str], float]


def _mesh(least: float, depth_of: Any, t: float) -> Bars:
    """The least steel of a mesh: of each size the widest spacing in 10 mm steps that gives the area and is within 3 d and 300 mm,
    and of those the least steel."""
    best: Bars | None = None
    for dia in [d for d in DIAS if d <= t / 8.0] or [DIAS[0]]:
        s_max = min(LONGEST_SPACING, 3.0 * depth_of(dia))
        s = math.floor(min(1000.0 * bar_area(dia) / least, s_max) / 10.0 + 1e-9) * 10.0
        if s < LEAST_SPACING:
            continue
        b = Bars(dia, s)
        if best is None or b.area < best.area * (1.0 - 1e-6):
            best = b
    return best or Bars(DIAS[-1], LEAST_SPACING)


def design_floor(ctx: Context, inp: RectangularTankInput, env: Envelope) -> FloorDesign:
    """The floor (interpretation 303): each face's mesh the least steel of its surface zone (the bottom zone 100 mm, the floor on the
    ground), checked for the walls' thrust across the floor as direct tension; at the edges the walls' base moments with their thrust,
    extra bars of one size between the mesh's bars where the mesh alone does not pass, as far as the moment spreading into the floor
    (a beam on an elastic foundation) needs them."""
    t, c = inp.floor_mm, ctx.cover
    zones = is3370.surface_zones(t, on_ground=True)
    least = (is3370.least_steel(zones[0], ctx.fy, ctx.small), is3370.least_steel(zones[1], ctx.fy, ctx.small))

    def inner_layer(dia: int) -> float:  # the depth of a mesh's inner layer, the worse of its two directions
        return t - c - 1.5 * dia

    top, bottom = _mesh(least[0], inner_layer, t), _mesh(least[1], inner_layer, t)
    d_top, d_bottom = inner_layer(top.dia), inner_layer(bottom.dia)
    tension = max(env.floor_tension.values()) if env.floor_tension else 0.0
    width = 0.0
    if tension > 0:
        width = is3370.crack_width(1000.0, t, is3370.Layer(bottom.area, d_bottom), is3370.Layer(top.area, t - d_top), ctx.m, 0.0,
                                   tension * 1e3, is3370.a_cr(bottom.spacing, c + bottom.dia, bottom.dia), c + bottom.dia, ctx.limit).width
    ec = 5000.0 * math.sqrt(ctx.fck) * 1000.0  # kN/m2, short-term
    lam = (inp.subgrade_kn_m3 / (4.0 * ec * (t / 1000.0) ** 3 / 12.0)) ** 0.25
    edge: dict[tuple[str, str], FaceDesign] = {}
    extra: dict[tuple[str, str], Bars | None] = {}
    reach: dict[tuple[str, str], float] = {}
    ld: dict[tuple[str, str], float] = {}
    faces = (("top", top, bottom, d_top, d_bottom, least[0]), ("bottom", bottom, top, d_bottom, d_top, least[1]))
    for (where, face, mesh, other, dpt, other_d, zl) in ((w, *f) for w in ("outer", "dividing") for f in faces):
        pts = env.floor_edge[(where, face)]
        if not pts:
            continue
        key = (where, face)
        far = is3370.Layer(other.area, t - other_d)
        s_max = min(LONGEST_SPACING, 3.0 * dpt)
        cover_to = c + mesh.dia

        def trial(add: Bars | None, mesh: Bars = mesh, dpt: float = dpt, far: is3370.Layer = far, pts: list[Point] = pts,
                  s_max: float = s_max, cover_to: float = cover_to, face: str = face, zl: float = zl) -> FaceDesign:
            area = mesh.area + (add.area if add is not None else 0.0)
            spacing, dia = (mesh.spacing, mesh.dia) if add is None else (mesh.spacing / 2.0, min(mesh.dia, add.dia))
            v = verdict(ctx, t, area, dpt, is3370.a_cr(spacing, cover_to, dia), cover_to, far, pts)
            return FaceDesign("floor", "edge", face, t, mesh, area, dpt, cover_to, zl, s_max, v,
                              passes(ctx, v, area, zl, mesh.spacing, s_max))

        fd = trial(None)
        add: Bars | None = None
        if not fd.ok:
            for dia in [d for d in DIAS if d <= t / 8.0] or [DIAS[0]]:
                add = Bars(dia, mesh.spacing)
                fd = trial(add)
                if fd.ok:
                    break
        edge[key], extra[key] = fd, add
        if add is None:
            reach[key], ld[key] = 0.0, 0.0
            continue
        # M = M_0 e^-lx (cos lx + sin lx) into a beam on an elastic foundation, l = [k_s / (4 E_c I)]^(1/4): the extra bars run to
        # where the mesh carries the moment by its share of the steel, on by d or 12 phi, and not less than L_d
        share = mesh.area / fd.area
        lo, hi = 0.0, 3.0 * math.pi / (4.0 * lam)
        for _ in range(80):
            mid = (lo + hi) / 2.0
            lo, hi = (mid, hi) if math.exp(-lam * mid) * (math.cos(lam * mid) + math.sin(lam * mid)) > share else (lo, mid)
        ld[key] = is456.development_length(add.dia, ctx.fck, ctx.fy)
        reach[key] = max(hi * 1000.0 + max(dpt, 12.0 * add.dia), ld[key])
    return FloorDesign(t, zones, least, top, bottom, d_top, d_bottom, tension, width, edge, extra, reach, lam, ld)


@dataclass(frozen=True)
class Weights:
    walls: float  # kN
    floor: float
    roof: float  # dead
    roof_imposed: float
    water: float
    earth: float  # on the floor's projection
    area: float  # m2, the floor's plan
    volume: float  # m3 of water held


def weights(inp: RectangularTankInput, g: Geometry) -> Weights:
    gc = inp.concrete_kn_m3
    walls = ((2 * g.x_out + 2 * g.y_in) * g.to + (g.n - 1) * g.y_in * g.td) * g.H * gc
    floor = g.x_f * g.y_f * g.tf * gc
    roof_area = g.x_out * g.y_out if inp.roof != "none" else 0.0
    roof = roof_area * (inp.roof_mm / 1000.0 * gc + inp.roof_finish_kn_m2)
    proj_area = g.x_f * g.y_f - g.x_out * g.y_out
    hg = min(max(g.hg, 0.0), g.he) if g.hg is not None else 0.0
    earth = proj_area * (inp.soil_kn_m3 * (g.he - hg) + inp.soil_sat_kn_m3 * hg)
    volume = g.n * g.B * g.L * g.hw
    return Weights(walls, floor, roof, roof_area * inp.roof_imposed_kn_m2, volume * inp.liquid_kn_m3, earth, g.x_f * g.y_f, volume)


# ---------------------------------------------------------------------------------------------------------------- the sheet

FACE_WORDS = {"inner": "inner face", "outer": "outer face", "each": "each face"}
DIRECTION_WORDS = {"vertical": "vertical bars", "horizontal": "horizontal bars"}


WALLS = (("the south wall", "west"), ("the east wall", "south"), ("the north wall", "east"), ("the west wall", "north"))


def _where(p: Point | None, cases: list[Case], foot: bool = False) -> str:
    """Where a point lies, in words: the case, the wall, how far from the end its plate starts at, and how high (or at its foot)."""
    if p is None:
        return "-"
    wall, end = WALLS[p.plate] if p.plate < 4 else (f"dividing wall {p.plate - 3}", "south")
    at = f"at the foot of {wall}" if foot else wall
    return f"{cases[p.case].name.lower()}: {at}, {p.x:.2f} m from its {end} end" + ("" if foot else f", {p.y:.2f} m up")


def _face_sheet(sheet: CalcSheet, ctx: Context, fd: FaceDesign, cases: list[Case], key: str) -> None:
    v = fd.v
    what = f"{DIRECTION_WORDS[fd.direction].capitalize()}, {FACE_WORDS[fd.face]}"
    rp, wp = v.req_point, v.width_point
    if rp is not None:
        sheet.step("Analysis", f"{what}: the moment and the direct tension needing most steel ({_where(rp, cases)})", "M, N",
                   "in service", f"{rp.m:.2f} kN m/m, {rp.n:.2f} kN/m", "")
    sheet.step(f"{REF}, Annex G-1.1(b)", f"{what}: steel at collapse, {fd.bars.dia} mm bars at d = {fd.depth:.0f} mm (interpretation 297)",
               "A_req = A_1(M_u - N_u (d - h/2)) + N_u / 0.87 f_y", f"M_u, N_u = {GAMMA_F} M, {GAMMA_F} N", v.req, "mm2/m", 0)
    zone = min(fd.t / 2.0, is3370.DEEPEST_ZONE)
    sheet.step(is3370.PART2, f"{what}: the least steel, {100.0 * fd.least / (1000.0 * zone):.2f} % of the surface zone (interpretation 299)",
               "A_min = rho_min z b", f"z = {zone:.0f} mm", fd.least, "mm2/m", 0)
    sheet.step("Provided", f"{what}: {fd.bars.label}", "A_s", "", fd.area, "mm2/m", 0)
    sheet.check(f"{key}_collapse", f"{REF}, Annex G-1.1(b)", f"{what}: steel at collapse (interpretation 297)", "A_s", fd.area, ">=", "A_req",
                v.req, "mm2/m", 0)
    sheet.check(f"{key}_mlim", f"{REF}, Annex G-1.1(c)", f"{what}: the moment about the bars within the limiting moment", "M_s", v.m_s, "<=",
                "M_u,lim", v.m_lim, "kN m/m", 1)
    if wp is not None:
        sheet.step(f"{REF}, Annex F",
                   f"{what}: the widest crack ({_where(wp, cases)}; {'the whole section in tension' if v.kind == 'tension' else 'in flexure'}; "
                   "interpretation 298)",
                   "W = 3 a_cr eps_m / [1 + 2 (a_cr - c_min)/(h - x)]" if v.kind != "tension" else "W = 3 a_cr eps_m",
                   f"M = {wp.m:.2f} kN m/m, N = {wp.n:.2f} kN/m, a_cr = {is3370.a_cr(fd.bars.spacing, fd.cover, fd.bars.dia):.1f} mm",
                   v.width, "mm", 3)
    sheet.check(f"{key}_crack", is3370.PART2, f"{what}: width of the cracks (interpretation 298)", "W", v.width, "<=", "W_lim",
                ctx.limit, "mm", 3)
    sheet.check(f"{key}_stress", is3370.PART2, f"{what}: stress in the bars in service, not above 0.8 f_y (interpretation 298)", "f_s",
                v.fs, "<=", "0.8 f_y", is3370.STEEL_STRESS * ctx.fy, "N/mm2", 0)
    sheet.check(f"{key}_least", is3370.PART2, f"{what}: the least steel of the surface zone (interpretation 299)", "A_s", fd.area, ">=",
                "A_min", fd.least, "mm2/m", 0)
    sheet.check(f"{key}_spacing", f"{REF}, Cl. 26.3.3(b)(1)", f"{what}: spacing, not more than 3 d nor 300 mm", "s", fd.bars.spacing, "<=",
                "s_max", fd.s_max, "mm", 0)
    sh = fd.shear
    if sh is not None:
        place = "at the base" if sh.where == "base" else "at the joints"
        sheet.step("Analysis", f"Shear {place} on the {FACE_WORDS[fd.face]} in tension ({_where(sh.point, cases)})", "V_u = 1.5 V",
                   f"V = {sh.point.m:.2f} kN/m", sh.vu, "kN/m", 2)
        sheet.step(f"{REF}, Table 19 and Cl. 40.2.1.1", f"Shear strength {place}, p_t = {sh.pt:.3f} %", "k tau_c", f"k = {sh.k:.2f}",
                   sh.k * sh.tc, "N/mm2", 3)
        sheet.check(f"{key}_shear", f"{REF}, Cl. 40.2.1.1", f"Shear {place} without shear reinforcement (interpretation 302)", "tau_v", sh.tau,
                    "<=", "k tau_c", sh.k * sh.tc, "N/mm2", 3)


def design_rectangular_tank(inp: RectangularTankInput) -> dict[str, Any]:
    from app.modules.structural.domain import rectangular_tank_detailing as det

    sheet = CalcSheet()
    g = geometry(inp)
    fck, fy = float(inp.fck), float(inp.fy)
    limit = CRACK_WIDTH[inp.crack]
    m = is3370.long_term_ratio(fck)
    small = max(g.x_out, g.y_out, g.H) <= is3370.SMALL_TANK + 1e-9
    ctx = Context(fck, fy, m, limit, inp.cover_mm, small)
    top = "hinged" if inp.roof == "tied" else "free"

    sheet.section("1. Materials and durability")
    sheet.step("Input", "Concrete grade and steel", "f_ck, f_y", "", f"M{inp.fck}, Fe {inp.fy}", "")
    sheet.check("grade", f"{is3370.PART1}", "The leanest reinforced concrete retaining a liquid, as commonly published", "f_ck", fck, ">=",
                "f_ck,min", float(is3370.LEAST_GRADE), "N/mm2", 0, ratio=False)
    sheet.check("cover", f"{is3370.PART2}", "Cover to every bar, as commonly published", "c", inp.cover_mm, ">=", "c_min",
                is3370.LEAST_COVER, "mm", 0, ratio=False)
    sheet.step(f"{REF}, Cl. 6.2.3.1", "Modular ratio for the crack widths, the concrete's modulus halved for creep (interpretation 298)",
               "m = E_s / (E_c / 2), E_c = 5000 sqrt(f_ck)", f"E_c = {5000.0 * math.sqrt(fck):.0f} N/mm2", m, "", 2)
    sheet.step(f"{is3370.PART2}", "Width of the cracks allowed", "W_lim", CRACK_LABELS[inp.crack], limit, "mm", 1)

    sheet.section("2. Plan and levels")
    if inp.plan_source.strip():
        sheet.step("Input", "The plan and levels taken from", "", "", inp.plan_source.strip(), "")
    sheet.step("Input", "Compartments, each inside the walls", "n, B x L", "", f"{g.n}, {g.B:.2f} x {g.L:.2f} m", "")
    sheet.step("Geometry", "Height of the walls, from the floor to their top", "H = z_top - z_floor",
               f"{_n(inp.top_level_m, 3)} - {_n(inp.floor_level_m, 3)}", g.H, "m", 3)
    sheet.step("Geometry", "Depth of the liquid at the full supply level", "h_w = z_FSL - z_floor", f"{_n(inp.fsl_m, 3)} - {_n(inp.floor_level_m, 3)}",
               g.hw, "m", 3)
    sheet.step("Geometry", "Earth against the walls, above the floor", "h_e = z_ground - z_floor", "not less than 0", g.he, "m", 3)
    if g.hg is not None:
        sheet.step("Geometry", "Groundwater above the floor's underside", "h_u = z_gw - (z_floor - t_f)", "", g.uplift, "m", 3)
    sheet.step("Geometry", "Side walls' length between the end walls' centrelines", "X = n B + (n - 1) t_d + t_o",
               f"{g.n} x {_n(g.B)} + {g.n - 1} x {_n(g.td, 3)} + {_n(g.to, 3)}", g.xc, "m", 3)
    sheet.step("Geometry", "End and dividing walls' length between the side walls' centrelines", "Y = L + t_o", f"{_n(g.L)} + {_n(g.to, 3)}",
               g.yc, "m", 3)
    sheet.step(is3370.PART2, "The greatest dimension, for the least steel (interpretation 299)", "max(X_out, Y_out, H)",
               f"{_n(g.x_out)}, {_n(g.y_out)}, {_n(g.H)} m", max(g.x_out, g.y_out, g.H), "m", 2)

    sheet.section("3. Loads and cases")
    sheet.step(f"{is3370.PART1}", "Unit weight of the liquid", "gamma_w", "", inp.liquid_kn_m3, "kN/m3", 2)
    earth, k0 = earth_pressure(inp, g)
    if earth:
        sheet.step("Interpretation 300", "Earth at rest, the walls held at their corners (Jaky)", "K_0 = 1 - sin phi'", f"phi' = {inp.phi_deg:g} deg",
                   k0, "", 3)
        sheet.step("Interpretation 300", "Pressure of the earth on the walls at the floor", "p_e = K_0 (sigma'_v + q) + gamma_w h_g",
                   f"gamma_w = {GAMMA_GW} kN/m3 for the groundwater", -earth[0][1], "kN/m2", 2)
    sheet.step(f"{REF}, Table 18", "Partial factor at collapse, the liquid and the earth (interpretation 300)", "gamma_f", "", GAMMA_F, "", 1)
    cases = cases_of(inp, g)
    # numbered, and named in a column wide enough for the longest; the table of forces refers to them by number
    sheet.table("Interpretation 300", "The cases", [("Case", "", 0), ("The liquid and the earth", "", 0)],
                [[k + 1, c.name] for k, c in enumerate(cases)])

    sheet.section("4. The walls analysed as plates")
    try:
        analysis = pl.Analysis(pl.Model(plates_of(g, fck), g.H, NU, inp.base, top))
    except ValueError as e:
        return _stopped(sheet, str(e))
    sheet.step(is3370.PART4,
               f"The walls as plates joined at the corners and the dividing walls' feet, {'fixed at' if inp.base == 'fixed' else 'hinged on'} "
               f"the floor, their tops {'held by the roof' if top == 'hinged' else 'free'}; Poisson's ratio (interpretation 296)",
               "nu", f"{analysis.n} unknowns", NU, "", 1)
    env = envelope(g, analysis, cases)
    number = {c.name: k + 1 for k, c in enumerate(cases)}
    sheet.table("Interpretation 296", "The greatest moments and forces in service in each case numbered above, positive with the outer "
                "face (the east face of a dividing wall) in tension",
                [("Case", "", 0), ("Walls", "", 0), ("M_y least", "kN m/m", 2), ("M_y most", "kN m/m", 2), ("M_x least", "kN m/m", 2),
                 ("M_x most", "kN m/m", 2), ("N most", "kN/m", 2), ("V at the base", "kN/m", 2)],
                [[number[row[0]], str(row[1]).split()[0], *row[2:]] for row in env.table])
    if top == "hinged":
        sheet.step("Analysis", "The greatest pull of the walls' tops on the roof, in service: the roof slab takes it in its plane as a tie",
                   "R_top", "", env.tie, "kN/m", 2)

    walls: dict[str, WallDesign] = {}
    groups = group_plates(g)
    for no, gr in enumerate(GROUPS):
        if not groups[gr]:
            continue
        t = inp.dividing_mm if gr == "dividing" else inp.wall_mm
        wd = design_walls(ctx, gr, t, env)
        walls[gr] = wd
        length = g.yc if gr != "side" else g.xc
        sheet.section(f"{5 + no}. {GROUP_TITLES[gr]}, {t:.0f} mm, {length:.2f} m between centrelines")
        for (d, f), fd in wd.faces.items():
            _face_sheet(sheet, ctx, fd, cases, f"{gr}_{d[0]}_{f}")

    sheet.section("8. The floor")
    fl = design_floor(ctx, inp, env)
    sheet.step(is3370.PART2, "Surface zones on the ground, top and bottom (interpretation 299)", "z_t, z_b", "", f"{fl.zones[0]:.0f}, {fl.zones[1]:.0f} mm", "")
    for face, mesh, lst, dd in (("top", fl.top, fl.least[0], fl.d_top), ("bottom", fl.bottom, fl.least[1], fl.d_bottom)):
        sheet.step(is3370.PART2, f"The {face} mesh, both ways: the least steel (interpretation 299)", "A_min", "", lst, "mm2/m", 0)
        sheet.step("Provided", f"The {face} mesh: {mesh.label} both ways", "A_s", f"d = {dd:.0f} mm", mesh.area, "mm2/m", 0)
        sheet.check(f"floor_{face}_least", is3370.PART2, f"Floor, {face} mesh: the least steel (interpretation 299)", "A_s", mesh.area, ">=",
                    "A_min", lst, "mm2/m", 0)
        sheet.check(f"floor_{face}_spacing", f"{REF}, Cl. 26.3.3(b)(1)", f"Floor, {face} mesh: spacing", "s", mesh.spacing, "<=", "s_max",
                    min(LONGEST_SPACING, 3.0 * dd), "mm", 0)
    if fl.tension > 0:
        sheet.step("Analysis", "The walls' thrust at their base, across the floor as direct tension", "N", "", fl.tension, "kN/m", 2)
        sheet.check("floor_tension", f"{REF}, Cl. 38.1", "Floor: both meshes for the direct tension at collapse (interpretation 303)",
                    "0.87 f_y (A_t + A_b)", 0.87 * fy * (fl.top.area + fl.bottom.area) / 1e3, ">=", "N_u", GAMMA_F * fl.tension, "kN/m", 1)
        sheet.check("floor_tension_crack", is3370.PART2, "Floor: width of the cracks in the direct tension (interpretation 298)", "W",
                    fl.tension_width, "<=", "W_lim", limit, "mm", 3)
    sheet.step("Interpretation 303", "The floor on the ground as a beam on an elastic foundation", "lambda = [k_s / (4 E_c I)]^(1/4)",
               f"k_s = {inp.subgrade_kn_m3:.0f} kN/m3, t = {fl.t:.0f} mm", fl.lam, "1/m", 3)
    for (where, face), fd in fl.edge.items():
        label = f"Floor, {face}, at the outer walls' feet" if where == "outer" else f"Floor, {face}, beside the dividing walls"
        key = f"floor_{where}_{face}"
        v = fd.v
        add = fl.extra[(where, face)]
        if v.req_point is not None:
            what = "the wall's moment and its thrust" if where == "outer" else "half the wall's moment each side, and its thrust"
            sheet.step("Analysis", f"{label}: {what}, the pair needing most steel ({_where(v.req_point, cases, foot=True)})",
                       "M, N", "in service", f"{v.req_point.m:.2f} kN m/m, {v.req_point.n:.2f} kN/m", "")
        sheet.step(f"{REF}, Annex G-1.1(b)", f"{label}: steel at collapse (interpretation 297)", "A_req", f"d = {fd.depth:.0f} mm", v.req, "mm2/m", 0)
        sheet.step("Provided", f"{label}: the mesh" + (f" and {add.label} between its bars" if add is not None else " alone"),
                   "A_s", "", fd.area, "mm2/m", 0)
        sheet.check(f"{key}_collapse", f"{REF}, Annex G-1.1(b)", f"{label}: steel at collapse (interpretation 303)", "A_s",
                    fd.area, ">=", "A_req", v.req, "mm2/m", 0)
        sheet.check(f"{key}_mlim", f"{REF}, Annex G-1.1(c)", f"{label}: the limiting moment", "M_s", v.m_s, "<=", "M_u,lim",
                    v.m_lim, "kN m/m", 1)
        sheet.check(f"{key}_crack", is3370.PART2, f"{label}: width of the cracks (interpretation 298)", "W", v.width,
                    "<=", "W_lim", limit, "mm", 3)
        sheet.check(f"{key}_stress", is3370.PART2, f"{label}: stress in the bars in service (interpretation 298)", "f_s",
                    v.fs, "<=", "0.8 f_y", is3370.STEEL_STRESS * fy, "N/mm2", 0)
        if add is not None:
            sheet.step(f"{REF}, Cl. 26.2.3.3", f"{label}: the extra bars' reach from the wall's face, to where the mesh "
                       "carries the moment, then d or 12 phi, and not less than L_d (interpretation 303)",
                       "M(x) = M_0 e^(-lambda x) (cos lambda x + sin lambda x)", f"L_d = {fl.ld[(where, face)]:.0f} mm", fl.reach[(where, face)],
                       "mm", 0)
    w = weights(inp, g)
    gw = GAMMA_GW
    if g.hg is not None:
        p_up = gw * g.uplift
        sheet.step("Interpretation 303", "Uplift on the floor", "p_u = gamma_w h_u", f"{_n(gw)} x {_n(g.uplift, 3)}", p_up, "kN/m2", 2)
        sheet.check("floor_uplift", "Interpretation 303", "The floor's weight against the uplift on it (the floor does not span)",
                    "gamma_c t_f / p_u", inp.concrete_kn_m3 * g.tf / p_up if p_up > 0 else 99.0, ">=", "F_min", FLOTATION, "", 2)

    sheet.section("9. Flotation and the ground")
    flotation = None
    if g.hg is not None and g.uplift > 0:
        up = gw * g.uplift * w.area
        resist = w.walls + w.floor + w.roof + w.earth
        flotation = resist / up
        sheet.step("Statics", "The empty tank's weight: walls, floor, roof and the earth on the floor's projection", "W", "", resist, "kN", 0)
        sheet.step("Statics", "Uplift on the floor", "U = gamma_w h_u A_f", f"A_f = {_n(w.area)} m2", up, "kN", 0)
        sheet.check("flotation", is3370.PART1, "Flotation of the empty tank, as commonly taken (interpretation 304)", "W / U", flotation, ">=",
                    "F_min", FLOTATION, "", 2)
    total = w.walls + w.floor + w.roof + w.roof_imposed + w.water + w.earth
    depth = inp.ground_m - (inp.floor_level_m - g.tf)
    q_gross = total / w.area
    q_net = q_gross - inp.soil_kn_m3 * depth
    sheet.step("Statics", "The full tank's weight: walls, floor, roof and its imposed load, the liquid, the earth on the projection", "W_full",
               f"liquid {w.volume:.0f} m3", total, "kN", 0)
    sheet.step("Interpretation 304", "Net pressure on the ground, the earth dug out deducted", "q_net = W_full / A_f - gamma D",
               f"D = {_n(depth, 3)} m", q_net, "kN/m2", 1)
    sheet.check("bearing", "Interpretation 304", "Net pressure on the ground within the safe bearing pressure", "q_net", q_net, "<=", "q_safe",
                inp.sbc_kn_m2, "kN/m2", 1)

    for wd in walls.values():
        for (d, f), fd in wd.faces.items():
            if not fd.ok:
                sheet.flag("warning", f"{GROUP_TITLES[wd.group]}: the {DIRECTION_WORDS[d]} on the {FACE_WORDS[f]} do not pass even at "
                                      f"{fd.bars.label}: thicken the walls or raise the concrete's grade.")
    if any(not fd.ok for fd in fl.edge.values()):
        sheet.flag("warning", "The floor at the walls' feet does not pass with the largest extra bars: thicken the floor.")
    if g.hg is not None and g.uplift > 0 and inp.concrete_kn_m3 * g.tf < FLOTATION * gw * g.uplift:
        sheet.flag("warning", "The groundwater's uplift on the floor exceeds its own weight with the margin: the floor must then span "
                              "between the walls against it, as a raft, or the uplift be relieved by drains or relief valves under the "
                              "floor; neither is designed here (interpretation 303).")
    if flotation is not None and flotation < FLOTATION:
        sheet.flag("warning", "The empty tank would float: widen the floor's projection to carry more earth, thicken the floor, or keep "
                              "the groundwater down by drains (interpretation 304).")
    if q_net > inp.sbc_kn_m2:
        sheet.flag("warning", "The ground is overloaded: widen the floor's projection, or found the tank deeper or on piles.")
    if inp.roof == "tied":
        sheet.flag("info", f"The roof slab holds the walls' tops: design it with the slab elements, and as a tie of {GAMMA_F * env.tie:.1f} kN/m "
                           "at collapse along the walls (interpretation 296).")
    if inp.roof != "none":
        sheet.flag("info", "The roof slab, its beams and columns are designed with their own elements; here the roof's weight is on the "
                           "floor and the ground.")
    sheet.flag("info", "The bars of each face are uniform over a group of walls: extra bars at the corners over a lighter mesh are not "
                       "worked (interpretation 302).")

    reinforcement = reinforcement_of(inp, g, walls, fl)
    bbs = det.bar_schedule(inp, reinforcement)
    quantities = det.quantities(inp, reinforcement, bbs)
    drawing = det.drawing(inp, reinforcement)

    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    widest = max([fd.v.width for wd in walls.values() for fd in wd.faces.values()] + [fd.v.width for fd in fl.edge.values()])

    def label(gr: str, d: str) -> str:
        wd = walls[gr]
        return " / ".join(wd.faces[(d, f)].bars.label for f in _faces(gr))

    # the first six, short, head the workspace; the bars of each face follow
    key_results = [
        {"label": "Compartments", "sym": "n, B x L", "value": f"{g.n}, {g.B:g} x {g.L:g} m", "unit": "", "dp": 0},
        {"label": "Liquid held", "sym": "V", "value": round(w.volume, 0), "unit": "m3", "dp": 0},
        {"label": "Walls / dividing / floor", "sym": "", "value": f"{inp.wall_mm:.0f} / {inp.dividing_mm:.0f} / {inp.floor_mm:.0f}" if g.n > 1
         else f"{inp.wall_mm:.0f} / - / {inp.floor_mm:.0f}", "unit": "mm", "dp": 0},
        {"label": "Widest crack", "sym": "W", "value": round(widest, 3), "unit": "mm", "dp": 3},
        {"label": "Net pressure on the ground", "sym": "q_net", "value": round(q_net, 1), "unit": "kN/m2", "dp": 1},
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
        *({"label": f"{GROUP_TITLES[gr]}, {DIRECTION_WORDS[d]}" + (" (inner / outer)" if gr != "dividing" else ""), "sym": "",
           "value": label(gr, d), "unit": "", "dp": 0} for gr in walls for d in ("vertical", "horizontal")),
        {"label": "Floor mesh (top / bottom)", "sym": "", "value": f"{fl.top.label} / {fl.bottom.label}", "unit": "", "dp": 0},
        *([{"label": "Against flotation", "sym": "W/U", "value": round(flotation, 2), "unit": "", "dp": 2}] if flotation is not None else []),
        {"label": "Concrete", "sym": "", "value": quantities["concrete_m3"], "unit": "m3", "dp": 3},
    ]
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok), "checks_total": len(checks), "max_utilisation": max(utils) if utils else None,
        "key_results": key_results,
        "data": _data(inp, g, ctx, analysis, cases, env, walls, fl, w, flotation, q_net, k0, widest),
        "reinforcement": reinforcement, "sheet": sheet.to_dict(), "bbs": bbs, "quantities": quantities, "drawing": drawing,
        "charts": _charts(inp, g, env),
    }


def _fd_data(fd: FaceDesign) -> dict[str, Any]:
    v = fd.v

    def where(p: Point | None) -> dict[str, Any] | None:
        return None if p is None else {"m": round(p.m, 6), "n": round(p.n, 6), "case": p.case, "plate": p.plate, "x": round(p.x, 6),
                                       "y": round(p.y, 6)}

    sh = fd.shear
    return {"dia": fd.bars.dia, "spacing": fd.bars.spacing, "area": round(fd.area, 4), "depth": round(fd.depth, 3), "cover": fd.cover,
            "least": round(fd.least, 4), "s_max": round(fd.s_max, 3), "req": round(v.req, 4), "req_at": where(v.req_point),
            "m_s": round(v.m_s, 6), "m_lim": round(v.m_lim, 6), "width": round(v.width, 6), "width_at": where(v.width_point), "kind": v.kind,
            "fs": round(v.fs, 4), "ok": fd.ok,
            "shear": None if sh is None else {"where": sh.where, "vu": round(sh.vu, 6), "d": round(sh.d, 3), "pt": round(sh.pt, 6),
                                              "k": round(sh.k, 6), "tc": round(sh.tc, 6), "tau": round(sh.tau, 6)}}


def _points(pts: list[Point]) -> list[list[float]]:
    return [[round(p.m, 6), round(p.n, 6)] for p in pts]


def _data(inp: RectangularTankInput, g: Geometry, ctx: Context, analysis: pl.Analysis, cases: list[Case], env: Envelope,
          walls: dict[str, WallDesign], fl: FloorDesign, w: Weights, flotation: float | None, q_net: float, k0: float,
          widest: float) -> dict[str, Any]:
    return {
        "geometry": {"n": g.n, "B": g.B, "L": g.L, "to": g.to, "td": g.td, "tf": g.tf, "proj": g.proj, "H": round(g.H, 6), "hw": round(g.hw, 6),
                     "he": round(g.he, 6), "hg": None if g.hg is None else round(g.hg, 6), "uplift": round(g.uplift, 6), "xc": round(g.xc, 6),
                     "yc": round(g.yc, 6), "x_out": round(g.x_out, 6), "y_out": round(g.y_out, 6), "x_f": round(g.x_f, 6), "y_f": round(g.y_f, 6),
                     "junctions": [round(x, 6) for x in g.junctions]},
        "m": round(ctx.m, 6), "limit": ctx.limit, "small": ctx.small, "k0": round(k0, 6), "top": "hinged" if inp.roof == "tied" else "free",
        "cases": [c.name for c in cases], "unknowns": analysis.n, "table": env.table, "tie": round(env.tie, 6),
        "walls": {gr: {"t": wd.t, "least": round(wd.least, 4), "zone": wd.zone,
                       **{f"{d}_{f}": {**_fd_data(fd), "points": _points(env.points[(gr, d, f)])} for (d, f), fd in wd.faces.items()}}
                  for gr, wd in walls.items()},
        "shears": {f"{where}_{gr}_{face}": {"v": round(p.m, 6), "case": p.case, "plate": p.plate, "x": round(p.x, 6), "y": round(p.y, 6)}
                   for where, table in (("base", env.base_shear), ("joints", env.joint_shear)) for (gr, face), p in sorted(table.items())},
        "profiles": {gr: {"x": round(env.profile_x[gr], 6), "my": [list(q) for q in pts]} for gr, pts in env.profiles.items()},
        "along": {"y": round(env.along_y, 6), "mx": [list(q) for q in env.along]},
        "floor": {"t": fl.t, "zones": list(fl.zones), "least": [round(x, 4) for x in fl.least], "top": {"dia": fl.top.dia, "spacing": fl.top.spacing},
                  "bottom": {"dia": fl.bottom.dia, "spacing": fl.bottom.spacing}, "tension": round(fl.tension, 6),
                  "tension_width": round(fl.tension_width, 6), "lam": round(fl.lam, 6),
                  "edge": {f"{wh}_{fa}": {**_fd_data(fd), "points": _points(env.floor_edge[(wh, fa)]),
                                          "extra": None if fl.extra[(wh, fa)] is None else
                                          {"dia": fl.extra[(wh, fa)].dia, "spacing": fl.extra[(wh, fa)].spacing},  # type: ignore[union-attr]
                                          "reach": round(fl.reach[(wh, fa)], 3), "ld": round(fl.ld[(wh, fa)], 3)}
                           for (wh, fa), fd in fl.edge.items()}},
        "weights": {"walls": round(w.walls, 4), "floor": round(w.floor, 4), "roof": round(w.roof, 4), "roof_imposed": round(w.roof_imposed, 4),
                    "water": round(w.water, 4), "earth": round(w.earth, 4), "area": round(w.area, 6)},
        "volume": round(w.volume, 4), "flotation": None if flotation is None else round(flotation, 6), "q_net": round(q_net, 6),
        "widest": round(widest, 6),
    }


def reinforcement_of(inp: RectangularTankInput, g: Geometry, walls: dict[str, WallDesign], fl: FloorDesign) -> dict[str, Any]:
    """What the schedule, the take-off and the drawing read: the outlines in mm, each group's bars, the floor's mesh and edge bars."""

    def bars(fd: FaceDesign) -> dict[str, Any]:
        return {"dia": fd.bars.dia, "spacing": fd.bars.spacing, "label": fd.bars.label,
                "ld": round(is456.development_length(fd.bars.dia, inp.fck, inp.fy), 1)}

    return {
        "mark": inp.mark, "cover": inp.cover_mm, "n": g.n, "B": g.B * 1000.0, "L": g.L * 1000.0, "to": inp.wall_mm,
        "td": inp.dividing_mm if g.n > 1 else 0.0, "tf": inp.floor_mm, "proj": inp.projection_mm, "H": g.H * 1000.0, "hw": g.hw * 1000.0,
        "he": g.he * 1000.0, "x_in": g.x_in * 1000.0, "y_in": g.y_in * 1000.0, "x_out": g.x_out * 1000.0, "y_out": g.y_out * 1000.0,
        "x_f": g.x_f * 1000.0, "y_f": g.y_f * 1000.0, "levels": {"floor": inp.floor_level_m, "fsl": inp.fsl_m, "top": inp.top_level_m,
                                                               "ground": inp.ground_m, "groundwater": inp.groundwater_m},
        "roof": inp.roof, "fy": inp.fy, "fck": inp.fck,
        "walls": {gr: {f"{d}_{f}": bars(fd) for (d, f), fd in wd.faces.items()} for gr, wd in walls.items()},
        "floor": {"top": {"dia": fl.top.dia, "spacing": fl.top.spacing, "label": fl.top.label},
                  "bottom": {"dia": fl.bottom.dia, "spacing": fl.bottom.spacing, "label": fl.bottom.label},
                  "extra": {f"{wh}_{fa}": None if b is None else {"dia": b.dia, "spacing": b.spacing, "label": b.label,
                                                                  "reach": round(fl.reach[(wh, fa)], 1)}
                            for (wh, fa), b in fl.extra.items()}},
    }


ALIKE = 0.01  # profiles within this part of the greatest moment at every height are drawn as one line


def _profiles(env: Envelope) -> list[tuple[list[str], list[tuple[float, float]]]]:
    """The groups' profiles up the height; those that coincide (the middles of long walls, each bending as a propped cantilever) drawn
    once, for every group they stand for, so that no line hides another."""
    big = max((abs(m) for pts in env.profiles.values() for m, _ in pts), default=0.0)
    kept: list[tuple[list[str], list[tuple[float, float]]]] = []
    for gr, pts in env.profiles.items():
        same = next((groups for groups, other in kept if len(other) == len(pts)
                     and all(abs(a - b) <= ALIKE * big and abs(y - z) < 1e-9 for (a, y), (b, z) in zip(other, pts, strict=True))), None)
        if same is None:
            kept.append(([gr], pts))
        else:
            same.append(gr)
    return kept


def _and(words: list[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def _charts(inp: RectangularTankInput, g: Geometry, env: Envelope) -> list[dict[str, Any]]:
    profiles = _profiles(env)
    series = [{"name": _and(groups).capitalize() + " walls", "kind": "line", **({"ink": "strong"} if no == 0 else {"slot": no}),
               "points": [[mm, y] for mm, y in pts]} for no, (groups, pts) in enumerate(profiles)]
    where = _and([f"the {gr} walls {x:.2f} m along" for gr, x in env.profile_x.items()])
    alike = " Walls whose moments agree within 1 per cent at every height are drawn as one line." if len(profiles) < len(env.profiles) else ""
    return [
        {"id": "vertical", "title": f"Vertical moment up the walls, {inp.mark}",
         "x": {"label": "M_y, positive with the outer face in tension", "unit": "kN m/m", "from_zero": False},
         "y": {"label": "Height above the floor", "unit": "m"}, "series": series,
         "note": "Every compartment full" + (", the dividing walls with compartment 1 full alone" if g.n > 1 else "") + f": {where}. The "
                 "moment at the base is the floor's, the top " + ("held by the roof." if inp.roof == "tied" else "free.") + alike},
        {"id": "horizontal", "title": f"Horizontal moment along the south wall, {env.along_y:.2f} m above the floor, {inp.mark}",
         "x": {"label": "Distance from the south-west corner's centreline", "unit": "m"}, "y": {"label": "M_x", "unit": "kN m/m"},
         "series": [{"name": "Every compartment full", "kind": "line", "ink": "strong", "points": [[x, mm] for x, mm in env.along]}],
         "note": "Negative at the corners and the dividing walls' feet, the inner face in tension; positive between them, the outer."},
    ]


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped",
        "stop_message": message, "checks_passed": sum(1 for c in sheet.checks() if c.ok), "checks_total": len(sheet.checks()),
        "max_utilisation": None, "key_results": [], "data": {}, "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None,
        "quantities": None, "drawing": None, "charts": [],
    }
