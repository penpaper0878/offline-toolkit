"""RCC circular water tank resting on the ground, to IS 3370: a ground service reservoir or a sump of a circular plan, its wall, its
floor and its roof. The roof is a spherical dome on a ring beam, designed here; or a slab, designed as a slab, that here holds the
wall's top or rests on it. The diameter, the depth and the levels may be taken from a circular service reservoir saved in the project:
a reservoir of two or more compartments is as many tanks alike, the members of one design (D98, D99).

* The wall as a cylindrical shell (``engineering/shells.py``): fixed at the floor, hinged on it or free to slide, its top free or held
  by a roof tied to it, solved exactly in place of IS 3370 (Part 4)'s tables of the same theory (interpretation 306).
* The cases, each in service and at collapse with the liquid and the earth at 1.5: full with no earth outside, and empty with the earth
  outside at rest, its surcharge and the groundwater (interpretation 300).
* The hoop bars outermost, in bands up the wall, each band's bars for its greatest ring tension with the ring moment nu M_x beside it;
  the vertical bars inside them, for the vertical moment, with extra bars at the foot where its moment needs more than the rest of the
  wall; each face's bars as the rectangular tank's (``tank_sections``): the steel at collapse, the width of the cracks, the stress in
  the bars, the least steel of the surface zones and the spacing; the shear at the foot; the empty wall's ring compression
  (interpretation 307).
* The dome by the membrane theory: its forces against the concrete's strength, against buckling (a quarter of the classical pressure
  with the long-term modulus), its least steel; the ring beam's tension from the dome's thrust, its bars for the tension at collapse
  and the width of the cracks (interpretations 308, 309).
* The floor on the ground: its mesh, the wall's thrust across it as a direct tension, its edge for the wall's base moment with extra
  radial bars as far as the moment spreading into the floor needs them; the uplift; the empty tank against flotation and the full
  tank's net pressure on the ground (interpretations 303, 304, 310).

Worked example (the defaults): Sahyadri Nagar's master balancing reservoir (WAT-020) built as two circular tanks, one of them: 30.2 m
across inside, the floor at 605.2 m, the full supply level at 610.0 m and the wall's top at 610.3 m under a dome rising an eighth of its
span, the ground at 606.0 m; the wall 400 mm fixed at the floor, the floor 400 mm, M 30 and Fe 500, cracks to 0.2 mm.
tests/handcheck/check_circular_tank.py reproduces the analysis by integrating the shell's equation step by step, and the design
independently.

Pure Python: no framework imports.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engineering import is456, is3370
from app.engineering import shells as sh
from app.engineering.rebar import bar_area
from app.engineering.trace import CalcSheet
from app.modules.structural.domain import tank_sections as ts
from app.modules.structural.domain.earthwork import pcc_margin_field, pcc_thickness_field, side_slope_field, working_space_field
from app.modules.structural.domain.tank_sections import CRACK_LABELS, CRACK_WIDTH, Bars, Context, FaceDesign, Point, pareto

ELEMENT_TYPE = "circular_tank"
ENGINE_VERSION = "1.0.0"
REF = is456.CODE
CODE_BASIS = (is3370.PART1, is3370.PART2, is3370.PART4, is456.CODE, "IS 875 (Part 1):1987", "IS 875 (Part 2):1987", "IS 2502:1963")

ROOF_LABELS = {"dome": "A dome on a ring beam (the wall's top free)", "tied": "A slab tied to the wall (its top held)",
               "resting": "A slab resting on the wall (its top free)", "none": "None: an open tank"}
BASE_LABELS = {"fixed": "Fixed: the floor holds it from turning", "hinged": "Hinged: free to turn on the floor, held from sliding",
               "free": "Free to slide on the floor (a flexible joint)"}
IMPORT_PLAN = {
    "element_type": "service_reservoir", "title": "Service reservoir",
    "fields": {"members": "compartments", "diameter_m": "diameter", "floor_level_m": "floor", "fsl_m": "fsl", "top_level_m": "top",
               "ground_m": "ground"},
    "only": {"shape": ["circular"], "kind": ["gsr", "sump"]},
    "only_why": "it is rectangular or elevated, and only a circular tank resting on the ground is designed here",
}

Roof = Literal["dome", "tied", "resting", "none"]
Crack = Literal["normal", "tight"]

_DOME = {"roof": ["dome"]}
_SLAB = {"roof": ["tied", "resting"]}
_ROOFED = {"roof": ["dome", "tied", "resting"]}
MOST_HEIGHT = 10.0  # m, the wall's height
GRID = 120  # parts of the wall's height at which it is read: a multiple of every number of bands
DOME_BUCKLING = 0.25  # the part of the classical critical pressure allowed (interpretation 308)
DOME_LEAST = 0.0012  # IS 456 Cl. 26.5.2.1: 0.12 per cent of the section, deformed bars
DOME_DIAS = (10, 12)
RING_DIAS = (12, 16, 20, 25)
LINK = 10  # mm, the ring beam's links
AGGREGATE = 20.0  # mm, the nominal largest size of the coarse aggregate, for the bars' clear spacing (IS 456 Cl. 26.3.2)


def _f(default: Any, title: str, group: str, unit: str = "", labels: dict[str, str] | None = None,
       show_if: dict[str, Any] | None = None, blank: str | None = None, import_from: dict[str, Any] | None = None, **kw: Any) -> Any:
    """A field with the property grid's metadata."""
    extra: dict[str, Any] = {"group": group, "unit": unit}
    for key, value in (("labels", labels), ("show_if", show_if), ("blank", blank), ("import_from", import_from)):
        if value:
            extra[key] = value
    return Field(default, title=title, json_schema_extra=extra, **kw)


class CircularTankInput(BaseModel):
    """Everything the tank's engine reads. The plan and levels in metres, thicknesses in mm, loads in kN."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("Sahyadri Nagar MBR", "Tank mark", "Member", min_length=1, max_length=40)
    plan_source: str = _f("Service reservoir Sahyadri Nagar MBR", "Source of the plan and levels", "Plan", max_length=120,
                          import_from=IMPORT_PLAN,
                          description="The service reservoir or sump the diameter and levels are from, recorded on the sheet; filled "
                                      "when they are taken from one, its compartments the number of tanks")
    diameter_m: float = _f(30.2, "Diameter", "Plan", "m", ge=2, le=60, description="Inside the wall")
    floor_level_m: float = _f(605.2, "Floor level", "Levels", "m", ge=-500, le=9000, description="The top of the floor")
    fsl_m: float = _f(610.0, "Full supply level", "Levels", "m", ge=-500, le=9000)
    top_level_m: float = _f(610.3, "Top of the wall", "Levels", "m", ge=-500, le=9000,
                            description="Under the roof or its ring beam: the full supply level and the free board")
    ground_m: float = _f(606.0, "Ground outside the tank", "Levels", "m", ge=-500, le=9000,
                         description="The finished ground against the wall; at the top of the wall for a sump buried to its roof")
    groundwater_m: float | None = _f(None, "Groundwater level", "Levels", "m", blank="below the floor", ge=-500, le=9000,
                                     description="The highest expected, not above the ground; blank: below the floor's underside")
    roof: Roof = _f("dome", "Roof", "Roof", labels=ROOF_LABELS,
                    description="A dome is designed here with its ring beam; a slab with the slab elements, here holding the wall's top "
                                "or resting on it")
    dome_rise: float = _f(0.125, "Rise of the dome, of its span", "Roof", show_if=_DOME, ge=0.1, le=0.2,
                          description="An eighth is usual: a tenth to a fifth, its forces compressive throughout")
    dome_mm: float = _f(125, "Dome", "Roof", "mm", show_if=_DOME, ge=100, le=200, description="Its thickness, uniform")
    ring_width_mm: float = _f(600, "Ring beam's width", "Roof", "mm", show_if=_DOME, ge=200, le=2000,
                              description="On the wall's top, centred on it: not narrower than the wall")
    ring_depth_mm: float = _f(500, "Ring beam's depth", "Roof", "mm", show_if=_DOME, ge=200, le=2000)
    roof_mm: float = _f(200, "Roof slab", "Roof", "mm", show_if=_SLAB, ge=100, le=600, description="Its thickness, for its weight")
    roof_finish_kn_m2: float = _f(1.0, "Roof finishes", "Roof", "kN/m2", show_if=_ROOFED, ge=0, le=10,
                                  description="The waterproofing and the screed, over the roof's surface")
    roof_imposed_kn_m2: float = _f(0.75, "Roof imposed load", "Roof", "kN/m2", show_if=_ROOFED, ge=0, le=10,
                                   description="On plan. IS 875 (Part 2), as commonly published: 0.75 for a flat roof without access; "
                                               "for a dome 0.75 - 0.52 (h/l)^2, not less than 0.4")
    wall_mm: float = _f(400, "Wall", "Sections", "mm", ge=150, le=1000, description="Its thickness, uniform over the height")
    floor_mm: float = _f(400, "Floor", "Sections", "mm", ge=150, le=1500, description="Its thickness, uniform")
    projection_mm: float = _f(300, "Floor beyond the wall", "Sections", "mm", ge=0, le=3000, description="Beyond the wall's outer face")
    base: sh.Foot = _f("fixed", "Wall at the floor", "Analysis", labels=BASE_LABELS)
    hoop_bands: int = _f(3, "Bands of hoop bars", "Analysis", ge=1, le=6,
                         description="Up the wall, of equal height, each band's bars for the greatest ring tension in it")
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
                               description="Illustrative in the worked example: for how far the moment at the floor's edge spreads")
    pcc_thickness_mm: float = pcc_thickness_field("the floor")
    pcc_margin_mm: float = pcc_margin_field("the floor")
    working_space_mm: float = working_space_field()
    side_slope: float = side_slope_field()

    @model_validator(mode="after")
    def _consistent(self) -> CircularTankInput:
        floor, fsl, top = self.floor_level_m, self.fsl_m, self.top_level_m
        if not floor < fsl <= top:
            raise ValueError("The full supply level must lie above the floor and not above the top of the wall.")
        if top - floor > MOST_HEIGHT + 1e-9 or top - floor < 1.0 - 1e-9:
            raise ValueError(f"The wall must be 1 m to {MOST_HEIGHT:.0f} m high, from the floor to its top.")
        if self.wall_mm > 100.0 * self.diameter_m + 1e-9:
            raise ValueError("The wall is too thick for its diameter to be analysed as a thin shell: keep it within a tenth of the diameter.")
        underside = floor - self.floor_mm / 1000.0
        if self.ground_m < underside - 1e-9:
            raise ValueError("The tank rests on the ground: the ground outside cannot be below the floor's underside.")
        if self.ground_m > top + 1e-9:
            raise ValueError("The ground cannot be above the top of the wall: earth over the roof is not covered.")
        if self.groundwater_m is not None and self.groundwater_m > self.ground_m + 1e-9:
            raise ValueError("The groundwater cannot be above the ground outside: a tank in flood water is not covered.")
        if self.soil_sat_kn_m3 <= self.soil_kn_m3 - 1e-9 and self.groundwater_m is not None:
            raise ValueError("The saturated unit weight of the soil cannot be less than its unit weight.")
        if self.roof == "dome" and self.ring_width_mm < self.wall_mm - 1e-9:
            raise ValueError("The ring beam must be at least as wide as the wall it sits on.")
        return self


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


@dataclass(frozen=True)
class Geometry:
    """The plan and levels, m: the radii inside, to the wall's mid-surface, outside and of the floor; the heights above the floor."""

    D: float
    t: float
    tf: float
    proj: float
    H: float  # the wall's height, the floor's top to its top
    hw: float  # the depth of the liquid
    he: float  # the earth above the floor's top, outside
    hg: float | None  # the groundwater above the floor's top (negative between it and the underside), None below the underside
    uplift: float  # the groundwater's head on the floor's underside
    r_in: float
    r_mid: float
    r_out: float
    r_floor: float


def geometry(inp: CircularTankInput) -> Geometry:
    t, tf, proj = inp.wall_mm / 1000.0, inp.floor_mm / 1000.0, inp.projection_mm / 1000.0
    underside = inp.floor_level_m - tf
    gw = inp.groundwater_m
    hg = None if gw is None or gw <= underside + 1e-9 else gw - inp.floor_level_m
    r_in = inp.diameter_m / 2.0
    return Geometry(
        D=inp.diameter_m, t=t, tf=tf, proj=proj, H=inp.top_level_m - inp.floor_level_m, hw=inp.fsl_m - inp.floor_level_m,
        he=max(inp.ground_m - inp.floor_level_m, 0.0), hg=hg, uplift=0.0 if hg is None else gw - underside,  # type: ignore[operator]
        r_in=r_in, r_mid=r_in + t / 2.0, r_out=r_in + t, r_floor=r_in + t + proj,
    )


@dataclass(frozen=True)
class Case:
    name: str
    pressures: tuple[sh.Pressure, ...]
    water: bool
    earth: bool


def water_pressure(gamma: float, hw: float) -> sh.Pressure:
    return ts.water_pressure(gamma, hw)


def earth_pressure(inp: CircularTankInput, g: Geometry) -> tuple[sh.Pressure, float]:
    """The pressure on the wall of the empty tank, inward, at rest, with its surcharge and the groundwater (``tank_sections``;
    interpretation 300). Returns the pressure and K_0."""
    return ts.earth_at_rest(inp.phi_deg, inp.soil_kn_m3, inp.soil_sat_kn_m3, inp.surcharge_kn_m2, g.he, g.hg)


def cases_of(inp: CircularTankInput, g: Geometry) -> list[Case]:
    """The cases (interpretation 300): full with no earth outside, as when it is tested before the backfill; empty with the earth."""
    out = [Case("Full, no earth outside", (water_pressure(inp.liquid_kn_m3, g.hw),), True, False)]
    earth, _ = earth_pressure(inp, g)
    if earth:
        out.append(Case("Empty, the earth outside" + (" with the groundwater" if g.hg is not None and g.hg > 0 else ""), (earth,), False, True))
    return out


def heights(g: Geometry) -> list[float]:
    return [g.H * i / GRID for i in range(GRID + 1)]


def bands_of(g: Geometry, n: int) -> list[tuple[float, float]]:
    """The hoop bars' bands up the wall, of equal height, m."""
    return [(g.H * k / n, g.H * (k + 1) / n) for k in range(n)]


@dataclass
class Envelope:
    """The analysis read for the design: the forces of each case up the wall, the points each face's bars are designed for, the
    shear at the foot and the floor's edge."""

    ys: list[float]
    forces: list[sh.Forces]
    vertical: dict[str, list[Point]]  # face -> every case's points up the wall, the face's moment
    hoop: dict[tuple[int, str], list[Point]]  # (band, face) -> the points that can govern
    shear: dict[str, Point]  # face -> the greatest shear at the foot of the cases putting that face in tension there
    floor_edge: dict[str, list[Point]]  # top or bottom -> the points
    floor_tension: float  # kN/m, both ways across the floor
    tie: float  # kN/m: the greatest pull of the wall's top on a roof tied to it
    compression: Point | None  # the greatest ring compression, kN/m (as m)


def _face_m(face: str, m: float) -> float:
    """The moment putting the face named in tension (positive moments put the outer face in tension)."""
    return m if face == "outer" else -m


def tension_face(f: sh.Forces, base: str) -> str:
    """The face in tension at the foot: by the moment there for a fixed foot, just above it for a hinged one."""
    m = f.moment[0] if base == "fixed" else f.moment[1]
    return "outer" if m > 0 else "inner"


def envelope(inp: CircularTankInput, g: Geometry, cyl: sh.Cylinder, cases: list[Case]) -> Envelope:
    ys = heights(g)
    bands = bands_of(g, inp.hoop_bands)
    forces = [sh.solve(cyl, c.pressures, ys) for c in cases]
    vertical: dict[str, list[Point]] = {"inner": [], "outer": []}
    hoop: dict[tuple[int, str], list[Point]] = {(k, f): [] for k in range(len(bands)) for f in ("inner", "outer")}
    edge: dict[str, list[Point]] = {"top": [], "bottom": []}
    shear: dict[str, Point] = {}
    tension = tie = 0.0
    compression: Point | None = None
    for ci, f in enumerate(forces):
        for y, n, m in zip(ys, f.hoop, f.moment, strict=True):
            for face in ("inner", "outer"):
                vertical[face].append(Point(_face_m(face, m), 0.0, ci, 0, 0.0, y))
                for k, (lo, hi) in enumerate(bands):
                    if lo - 1e-9 <= y <= hi + 1e-9:
                        hoop[(k, face)].append(Point(_face_m(face, ts.NU * m), max(n, 0.0), ci, 0, 0.0, y))
            if n < 0 and (compression is None or -n > compression.m):
                compression = Point(-n, 0.0, ci, 0, 0.0, y)
        if inp.base == "free":
            continue
        v0, m0 = f.foot_shear, f.moment[0]
        face = tension_face(f, inp.base)
        if abs(v0) > 0 and (face not in shear or abs(v0) > shear[face].m):
            shear[face] = Point(abs(v0), 0.0, ci, 0, 0.0, 0.0)
        edge["top"].append(Point(-m0, max(v0, 0.0), ci, 0, 0.0, 0.0))
        edge["bottom"].append(Point(m0, max(v0, 0.0), ci, 0, 0.0, 0.0))
        tension = max(tension, v0)
    if cyl.top == "hinged":
        tie = max(f.top_force for f in forces)
    return Envelope(ys, forces, vertical, {key: ts.governing(pts) for key, pts in hoop.items()}, shear,
                    {face: ts.governing(pts) for face, pts in edge.items()}, max(tension, 0.0), max(tie, 0.0), compression)


# ---------------------------------------------------------------------------------------------------------------- the wall


@dataclass(frozen=True)
class Vertical:
    """A face's vertical bars: those up the whole wall, and where the foot's moment needs more than the rest of the wall, extra bars
    between them at the foot (interpretation 307)."""

    face: str
    main: FaceDesign  # for the points above the foot's zone, or every point where the main bars alone pass
    foot: FaceDesign | None  # the section at the foot, the main and the extra bars together
    extra: Bars | None
    reach: float  # mm above the floor's top the extra bars run
    ld: float  # mm, the extra bars' L_d
    zone: float  # m, the height of the foot's zone (where the moment falls from the foot's), 0 where none


def _zone(pts: list[Point]) -> float:
    """The height up to which the face's moment, the greatest of the cases at each height, falls from the foot's where that is the
    greatest on the wall; 0 where the foot's is not the greatest or puts the face in compression."""
    top: dict[float, float] = {}
    for p in pts:
        top[p.y] = max(top.get(p.y, -math.inf), p.m)
    ys = sorted(top)
    env = [top[y] for y in ys]
    if env[0] <= 1e-9 or env[0] < max(env) - 1e-9:
        return 0.0
    i = 0
    while i + 1 < len(env) and env[i + 1] < env[i] - 1e-12:
        i += 1
    return ys[i]


def design_vertical(ctx: Context, t: float, face: str, pts: list[Point], least: float, depth_of: Any, cover_of: Any,
                    far: is3370.Layer, shear: Point | None) -> Vertical:
    """The face's vertical bars (interpretation 307): the main bars for the points above the foot's zone; where they do not pass the
    points below it, extra bars of one size between them, the smallest that passes, running from the floor to the height above which
    the main bars alone pass, on by d or 12 phi, and not less than L_d. The shear at the foot is checked on the bars there."""
    zone = _zone(pts)
    main_pts = pareto([p for p in pts if p.y >= zone - 1e-9]) if zone > 0 else pareto(pts)
    foot_pts = pareto([p for p in pts if p.y < zone - 1e-9]) if zone > 0 else []
    main = ts.design_face(ctx, "wall", "vertical", face, t, main_pts, least, depth_of, cover_of, far,
                          ("base", shear) if shear is not None and not foot_pts else None)

    def section(add: Bars | None, points: list[Point]) -> FaceDesign:
        area = main.area + (add.area if add is not None else 0.0)
        spacing, dia = (main.bars.spacing, main.bars.dia) if add is None else (main.bars.spacing / 2.0, min(main.bars.dia, add.dia))
        depth = main.depth if add is None else min(main.depth, depth_of(add.dia))
        v = ts.verdict(ctx, t, area, depth, is3370.a_cr(spacing, main.cover, dia), main.cover, far, points)
        sh_ = ts.shear_of(ctx, t, "base", face, shear, area, depth) if shear is not None else None
        return FaceDesign("wall", "vertical", face, t, main.bars, area, depth, main.cover, least, main.s_max, v,
                          ts.passes(ctx, v, area, least, main.bars.spacing, main.s_max) and (sh_ is None or sh_.ok), sh_)

    if not foot_pts:
        return Vertical(face, main, None, None, 0.0, 0.0, 0.0)
    alone = section(None, foot_pts)
    if alone.ok:  # the foot needs nothing more: the main bars for every point, with the shear on them
        main = ts.design_face(ctx, "wall", "vertical", face, t, pareto(pts), least, depth_of, cover_of, far,
                              ("base", shear) if shear is not None else None)
        return Vertical(face, main, None, None, 0.0, 0.0, 0.0)
    foot, add = alone, None
    for dia in ts.sizes_for(t):
        add = Bars(dia, main.bars.spacing)
        foot = section(add, foot_pts)
        if foot.ok:
            break
    assert add is not None
    # the highest height at which the main bars alone fail, and the next height read above it
    bad = [p.y for p in pts if p.y < zone + 1e-9 and not ts.passes(ctx, ts.verdict(ctx, t, main.area, main.depth, is3370.a_cr(
        main.bars.spacing, main.cover, main.bars.dia), main.cover, far, [p]), main.area, least, main.bars.spacing, main.s_max)]
    ys = sorted({p.y for p in pts})
    top = max(bad, default=0.0)
    above = next((y for y in ys if y > top + 1e-9), top)
    ld = is456.development_length(add.dia, ctx.fck, ctx.fy)
    reach = max(above * 1000.0 + max(foot.depth, 12.0 * add.dia), ld)
    return Vertical(face, main, foot, add, reach, ld, zone)


def verify_vertical(ctx: Context, vd: Vertical, pts: list[Point], far: is3370.Layer) -> Vertical:
    """The face again with the far face's bars as provided."""
    zone = vd.zone
    main_pts = pareto([p for p in pts if p.y >= zone - 1e-9]) if vd.foot is not None else pareto(pts)
    main = ts.verify(ctx, vd.main, main_pts, far)
    foot = None
    if vd.foot is not None and vd.extra is not None:
        fd = vd.foot
        v = ts.verdict(ctx, fd.t, fd.area, fd.depth, is3370.a_cr(fd.bars.spacing / 2.0, fd.cover, min(fd.bars.dia, vd.extra.dia)),
                       fd.cover, far, pareto([p for p in pts if p.y < zone - 1e-9]))
        foot = FaceDesign(fd.group, fd.direction, fd.face, fd.t, fd.bars, fd.area, fd.depth, fd.cover, fd.least, fd.s_max, v,
                          ts.passes(ctx, v, fd.area, fd.least, fd.bars.spacing, fd.s_max) and (fd.shear is None or fd.shear.ok), fd.shear)
    return Vertical(vd.face, main, foot, vd.extra, vd.reach, vd.ld, vd.zone)


@dataclass(frozen=True)
class WallDesign:
    t: float
    least: float
    zone: float  # mm, the surface zone
    hoops: dict[tuple[int, str], FaceDesign]  # (band, face)
    vertical: dict[str, Vertical]


def design_hoops(ctx: Context, t: float, points: dict[str, list[Point]], least: float) -> dict[str, FaceDesign]:
    """A band's hoop bars, alike on both faces and outermost on each: both share the ring tension, each face against its own points
    with the other's bars as the far layer. Of each size the widest spacing, in 10 mm steps from 100 mm to the most allowed, at which
    both faces pass, and of those the least steel; the largest size at 100 mm where none passes (interpretation 307)."""
    c = ctx.cover

    def trial(bars: Bars) -> dict[str, FaceDesign]:
        depth = t - c - bars.dia / 2.0
        far = is3370.Layer(bars.area, c + bars.dia / 2.0)
        s_max = min(ts.LONGEST_SPACING, 3.0 * depth)
        out = {}
        for f, pts in points.items():
            v = ts.verdict(ctx, t, bars.area, depth, is3370.a_cr(bars.spacing, c, bars.dia), c, far, pts)
            out[f] = FaceDesign("wall", "hoop", f, t, bars, bars.area, depth, c, least, s_max, v,
                                ts.passes(ctx, v, bars.area, least, bars.spacing, s_max))
        return out

    def ok(pair: dict[str, FaceDesign]) -> bool:
        return all(fd.ok for fd in pair.values())

    best: dict[str, FaceDesign] | None = None
    sizes = ts.sizes_for(t)
    for dia in sizes:
        s_max = min(ts.LONGEST_SPACING, 3.0 * (t - c - dia / 2.0))
        steps = [ts.LEAST_SPACING + 10.0 * q for q in range(int((s_max - ts.LEAST_SPACING) / 10.0 + 1e-9) + 1)]
        if not steps or not ok(trial(Bars(dia, steps[0]))):
            continue
        lo, hi = 0, len(steps) - 1
        while lo < hi:  # the widest that passes: passing is monotone in the spacing
            mid = (lo + hi + 1) // 2
            lo, hi = (mid, hi) if ok(trial(Bars(dia, steps[mid]))) else (lo, mid - 1)
        pair = trial(Bars(dia, steps[lo]))
        if best is None or pair["inner"].area < best["inner"].area * (1.0 - 1e-6):
            best = pair
    return best if best is not None else trial(Bars(sizes[-1], ts.LEAST_SPACING))


def design_wall(ctx: Context, inp: CircularTankInput, env: Envelope) -> WallDesign:
    """The hoop bars outermost on each face, band by band, alike on both faces; then the vertical bars inside the largest of them,
    each face first against the far face's least steel at its smallest size, then verified with the far face's bars as provided
    (interpretation 307)."""
    t, c = inp.wall_mm, ctx.cover
    zone = is3370.surface_zones(t)[0]
    least = is3370.least_steel(zone, ctx.fy, ctx.small)
    hoops: dict[tuple[int, str], FaceDesign] = {}
    for k in range(inp.hoop_bands):
        for f, fd in design_hoops(ctx, t, {f: env.hoop[(k, f)] for f in ("inner", "outer")}, least).items():
            hoops[(k, f)] = fd
    dh = {f: max(fd.bars.dia for (_, ff), fd in hoops.items() if ff == f) for f in ("inner", "outer")}
    vertical: dict[str, Vertical] = {}
    for f in ("inner", "outer"):
        other = "outer" if f == "inner" else "inner"
        vertical[f] = design_vertical(ctx, t, f, env.vertical[f], least, lambda dia, f=f: t - c - dh[f] - dia / 2.0,
                                      lambda dia, f=f: c + dh[f], is3370.Layer(least, c + dh[other] + ts.DIAS[0] / 2.0),
                                      env.shear.get(f))
    for f in ("inner", "outer"):
        o = vertical["outer" if f == "inner" else "inner"].main
        vertical[f] = verify_vertical(ctx, vertical[f], env.vertical[f], is3370.Layer(o.area, t - o.depth))
    return WallDesign(t, least, zone, hoops, vertical)


# ---------------------------------------------------------------------------------------------------------------- the roof


@dataclass(frozen=True)
class DomeDesign:
    """The dome by the membrane theory and its single layer of bars at mid-thickness, a mesh both ways: as much steel in every
    direction, the meridians' and the rings' (interpretation 308)."""

    dome: sh.Dome
    t: float  # mm
    g: float  # kN/m2 on its surface: its weight and the finishes
    q: float  # kN/m2 on plan
    q_min: float  # IS 875 (Part 2)'s least for a curved roof
    n_phi: float  # kN/m at the foot, compression negative
    n_theta_foot: float
    n_theta_crown: float
    stress: float  # N/mm2 at collapse, the greatest
    p_cr: float  # kN/m2, the pressure allowed against buckling
    p_u: float  # kN/m2, the factored load
    least: float  # mm2/m each way
    bars: Bars  # an orthogonal mesh, both ways
    s_max: float
    cover: float  # mm, to the bars
    thrust: float  # kN/m on the ring beam, outward
    load: float  # kN/m on the ring beam, down


def design_dome(ctx: Context, inp: CircularTankInput, g: Geometry) -> DomeDesign:
    dome = sh.Dome(2.0 * g.r_mid, inp.dome_rise * 2.0 * g.r_mid)
    t = inp.dome_mm
    gs = t / 1000.0 * inp.concrete_kn_m3 + inp.roof_finish_kn_m2
    q = inp.roof_imposed_kn_m2
    q_min = max(0.75 - 0.52 * (dome.rise / dome.span) ** 2, 0.4)  # IS 875 (Part 2), as commonly published (interpretation 308)
    n_phi, n_theta_foot = sh.dome_forces(dome, gs, q, dome.angle)
    _, n_theta_crown = sh.dome_forces(dome, gs, q, 0.0)
    stress = ts.GAMMA_F * max(abs(n_phi), abs(n_theta_foot), abs(n_theta_crown)) / t  # kN/m over mm: N/mm2
    e_lt = 5000.0 * math.sqrt(ctx.fck) / 2.0 * 1000.0  # kN/m2, the long-term modulus
    p_cr = DOME_BUCKLING * sh.classical_buckling(e_lt, t / 1000.0, dome.radius, ts.NU)
    least = DOME_LEAST * t * 1000.0
    s_max = min(5.0 * t / 2.0, 450.0)
    best: Bars | None = None
    for dia in [d for d in DOME_DIAS if d <= t / 8.0] or [DOME_DIAS[0]]:
        s = math.floor(min(1000.0 * bar_area(dia) / least, s_max) / 10.0 + 1e-9) * 10.0
        b = Bars(dia, max(s, ts.LEAST_SPACING))
        if best is None or b.area < best.area * (1.0 - 1e-6):
            best = b
    assert best is not None
    thrust, load = sh.dome_thrust(dome, gs, q)
    return DomeDesign(dome, t, gs, q, q_min, n_phi, n_theta_foot, n_theta_crown, stress, p_cr, ts.GAMMA_F * (gs + q), least, best, s_max,
                      t / 2.0 - best.dia / 2.0, thrust, load)


@dataclass(frozen=True)
class RingDesign:
    """The ring beam in direct tension from the dome's thrust, its bars round its section (interpretation 309)."""

    b: float  # mm
    h: float
    tension: float  # kN in service
    req: float  # mm2 at collapse
    count: int
    dia: int
    area: float
    gap: float  # mm, the widest between neighbouring bars' centres, for the cracks
    close: float  # mm, the closest
    s_min: float
    a_cr: float
    width: float
    fs: float
    link: Bars
    ok: bool


def ring_layout(b: float, h: float, inset: float, dia: float, n: int) -> tuple[list[tuple[float, float]], float, float]:
    """n bars (even, at least four) round a b x h section, their surfaces inset from its faces: one at each corner, the rest along
    the sides in proportion to their lengths, alike on opposite sides. Returns their centres and the closest and the widest
    distance between neighbours."""
    x0, x1, y0, y1 = inset + dia / 2.0, b - inset - dia / 2.0, inset + dia / 2.0, h - inset - dia / 2.0
    w, d = x1 - x0, y1 - y0
    half = (n - 4) // 2
    kw = int(math.floor(half * w / (w + d) + 0.5))
    kd = half - kw
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for i in range(1, kw + 1):
        pts += [(x0 + w * i / (kw + 1), y0), (x0 + w * i / (kw + 1), y1)]
    for i in range(1, kd + 1):
        pts += [(x0, y0 + d * i / (kd + 1)), (x1, y0 + d * i / (kd + 1))]
    gaps = (w / (kw + 1), d / (kd + 1))
    return pts, min(gaps), max(gaps)


def _ring_trial(ctx: Context, b: float, h: float, tension: float, n: int, dia: int) -> RingDesign:
    inset = ctx.cover + LINK
    _, close, gap = ring_layout(b, h, inset, dia, n)
    area = n * bar_area(dia)
    acr = is3370.a_cr(gap, inset, dia)
    near, far = is3370.Layer(area / 2.0, h - inset - dia / 2.0), is3370.Layer(area / 2.0, inset + dia / 2.0)
    w = is3370.crack_width(b, h, near, far, ctx.m, 0.0, tension * 1e3, acr, inset, ctx.limit)
    req = ts.GAMMA_F * tension * 1e3 / (0.87 * ctx.fy)
    s_min = dia + max(dia, AGGREGATE + 5.0)
    d = h - inset - dia / 2.0
    link = Bars(LINK, math.floor(min(300.0, 0.75 * d) / 10.0 + 1e-9) * 10.0)
    fs = tension * 1e3 / area
    ok = area >= req - 1e-6 and w.width <= ctx.limit + 1e-9 and fs <= is3370.STEEL_STRESS * ctx.fy + 1e-9 and close >= s_min - 1e-9
    return RingDesign(b, h, tension, req, n, dia, area, gap, close, s_min, acr, w.width, fs, link, ok)


def design_ring(ctx: Context, inp: CircularTankInput, g: Geometry, dome: DomeDesign) -> RingDesign:
    """Of each size the fewest bars, an even number and at least four, that pass; of those the least steel. Where none passes, the
    most bars of the largest size that fit."""
    b, h = inp.ring_width_mm, inp.ring_depth_mm
    tension = dome.thrust * g.r_mid
    best: RingDesign | None = None
    for dia in RING_DIAS:
        n = 4
        while True:
            r = _ring_trial(ctx, b, h, tension, n, dia)
            if r.close < r.s_min - 1e-9:
                break
            if r.ok:
                if best is None or r.area < best.area * (1.0 - 1e-6):
                    best = r
                break
            n += 2
    if best is not None:
        return best
    n = 4
    while True:
        more = _ring_trial(ctx, b, h, tension, n + 2, RING_DIAS[-1])
        if more.close < more.s_min - 1e-9:
            return _ring_trial(ctx, b, h, tension, n, RING_DIAS[-1])
        n += 2


# ---------------------------------------------------------------------------------------------------------------- the floor


@dataclass(frozen=True)
class FloorDesign:
    t: float
    zones: tuple[float, float]
    least: tuple[float, float]
    raised: bool  # the meshes more than the least steel, for the wall's thrust
    top: Bars
    bottom: Bars
    d_top: float
    d_bottom: float
    tension: float  # kN/m in service, both ways
    tension_width: float
    edge: dict[str, FaceDesign]  # top or bottom: the section at the wall's foot, the mesh with any extra bars
    extra: dict[str, Bars | None]  # radial bars at the mesh's spacing along the wall's inner face, where the mesh alone does not pass
    reach: dict[str, float]  # mm from the wall's inner face
    lam: float  # 1/m
    ld: dict[str, float]


MESH_STEPS = 25  # the meshes raised by a tenth at a time, for the wall's thrust


def design_floor(ctx: Context, inp: CircularTankInput, env: Envelope) -> FloorDesign:
    """The floor (interpretations 303, 310): each face's mesh the least steel of its surface zone, raised by a tenth at a time where
    the two do not carry the wall's thrust, a direct tension the same both ways across the disc; at the wall's foot its base moment
    with the thrust, extra radial bars where the mesh alone does not pass, as far as the moment spreading into the floor needs them."""
    t, c = inp.floor_mm, ctx.cover
    zones = is3370.surface_zones(t, on_ground=True)
    least = (is3370.least_steel(zones[0], ctx.fy, ctx.small), is3370.least_steel(zones[1], ctx.fy, ctx.small))

    def inner_layer(dia: int) -> float:  # the depth of a mesh's inner layer, the worse of its two directions
        return t - c - 1.5 * dia

    tension = env.floor_tension

    def width_of(top: Bars, bottom: Bars) -> float:
        if tension <= 0:
            return 0.0
        dt, db = inner_layer(top.dia), inner_layer(bottom.dia)
        return max(is3370.crack_width(1000.0, t, is3370.Layer(bottom.area, db), is3370.Layer(top.area, t - dt), ctx.m, 0.0, tension * 1e3,
                                      is3370.a_cr(bottom.spacing, c + bottom.dia, bottom.dia), c + bottom.dia, ctx.limit).width,
                   is3370.crack_width(1000.0, t, is3370.Layer(top.area, dt), is3370.Layer(bottom.area, t - db), ctx.m, 0.0, tension * 1e3,
                                      is3370.a_cr(top.spacing, c + top.dia, top.dia), c + top.dia, ctx.limit).width)

    k, step = 1.0, 0
    while True:
        top, bottom = ts.mesh(k * least[0], inner_layer, t), ts.mesh(k * least[1], inner_layer, t)
        width = width_of(top, bottom)
        strong = 0.87 * ctx.fy * (top.area + bottom.area) / 1e3 >= ts.GAMMA_F * tension - 1e-9 and width <= ctx.limit + 1e-9
        if strong or step >= MESH_STEPS:
            break
        k, step = k * 1.1, step + 1
    d_top, d_bottom = inner_layer(top.dia), inner_layer(bottom.dia)
    lam = ts.floor_lambda(ctx.fck, t, inp.subgrade_kn_m3)
    edge: dict[str, FaceDesign] = {}
    extra: dict[str, Bars | None] = {}
    reach: dict[str, float] = {}
    ld: dict[str, float] = {}
    for face, mesh, other, dpt, other_d, zl in (("top", top, bottom, d_top, d_bottom, least[0]), ("bottom", bottom, top, d_bottom, d_top, least[1])):
        pts = env.floor_edge[face]
        if pts:
            edge[face], extra[face], reach[face], ld[face] = ts.edge_bars(ctx, t, face, mesh, other, dpt, other_d, zl, pts, lam)
    return FloorDesign(t, zones, least, step > 0, top, bottom, d_top, d_bottom, tension, width, edge, extra, reach, lam, ld)


@dataclass(frozen=True)
class Weights:
    wall: float  # kN
    floor: float
    roof: float  # dead: the dome and its ring beam, or the slab
    roof_imposed: float
    water: float
    earth: float  # on the floor's projection
    area: float  # m2, the floor's plan
    volume: float  # m3 of the liquid held


def weights(inp: CircularTankInput, g: Geometry, dome: DomeDesign | None) -> Weights:
    gc = inp.concrete_kn_m3
    wall = math.pi * (g.r_out ** 2 - g.r_in ** 2) * g.H * gc
    area = math.pi * g.r_floor ** 2
    floor = area * g.tf * gc
    if dome is not None:
        roof = dome.dome.surface * dome.g + 2.0 * math.pi * g.r_mid * inp.ring_width_mm * inp.ring_depth_mm * 1e-6 * gc
        imposed = math.pi * g.r_mid ** 2 * dome.q
    elif inp.roof in ("tied", "resting"):
        roof = math.pi * g.r_out ** 2 * (inp.roof_mm / 1000.0 * gc + inp.roof_finish_kn_m2)
        imposed = math.pi * g.r_out ** 2 * inp.roof_imposed_kn_m2
    else:
        roof = imposed = 0.0
    hg = min(max(g.hg, 0.0), g.he) if g.hg is not None else 0.0
    earth = (area - math.pi * g.r_out ** 2) * (inp.soil_kn_m3 * (g.he - hg) + inp.soil_sat_kn_m3 * hg)
    volume = math.pi * g.r_in ** 2 * g.hw
    return Weights(wall, floor, roof, imposed, volume * inp.liquid_kn_m3, earth, area, volume)


# ---------------------------------------------------------------------------------------------------------------- the sheet


def _where(p: Point | None, cases: list[Case], foot: bool = False) -> str:
    if p is None:
        return "-"
    at = "at the foot" if foot or p.y <= 1e-9 else f"{p.y:.2f} m up"
    return f"{cases[p.case].name.lower()}: {at}"


def _band_words(k: int, lo: float, hi: float) -> str:
    return f"band {k + 1}, {lo:.2f} to {hi:.2f} m"


def design_circular_tank(inp: CircularTankInput) -> dict[str, Any]:
    from app.modules.structural.domain import circular_tank_detailing as det

    sheet = CalcSheet()
    g = geometry(inp)
    fck, fy = float(inp.fck), float(inp.fy)
    limit = CRACK_WIDTH[inp.crack]
    m = is3370.long_term_ratio(fck)
    small = max(2.0 * g.r_out, g.H) <= is3370.SMALL_TANK + 1e-9
    ctx = Context(fck, fy, m, limit, inp.cover_mm, small)
    top = "hinged" if inp.roof == "tied" else "free"

    ts.materials(sheet, inp.fck, inp.fy, inp.cover_mm, inp.crack, m, limit)

    sheet.section("2. Plan and levels")
    if inp.plan_source.strip():
        sheet.step("Input", "The diameter and levels taken from", "", "", inp.plan_source.strip(), "")
    sheet.step("Input", "Diameter inside the wall", "D", "", g.D, "m", 2)
    sheet.step("Geometry", "Height of the wall, from the floor to its top", "H = z_top - z_floor",
               f"{_n(inp.top_level_m, 3)} - {_n(inp.floor_level_m, 3)}", g.H, "m", 3)
    sheet.step("Geometry", "Depth of the liquid at the full supply level", "h_w = z_FSL - z_floor", f"{_n(inp.fsl_m, 3)} - {_n(inp.floor_level_m, 3)}",
               g.hw, "m", 3)
    sheet.step("Geometry", "Earth against the wall, above the floor", "h_e = z_ground - z_floor", "not less than 0", g.he, "m", 3)
    if g.hg is not None:
        sheet.step("Geometry", "Groundwater above the floor's underside", "h_u = z_gw - (z_floor - t_f)", "", g.uplift, "m", 3)
    sheet.step("Geometry", "Radius of the wall's mid-surface (interpretation 306)", "R = D / 2 + t / 2", f"{_n(g.D / 2.0, 3)} + {_n(g.t / 2.0, 3)}",
               g.r_mid, "m", 3)
    sheet.step(is3370.PART2, "The greatest dimension, for the least steel (interpretation 299)", "max(D_out, H)",
               f"{_n(2.0 * g.r_out)}, {_n(g.H)} m", max(2.0 * g.r_out, g.H), "m", 2)

    sheet.section("3. Loads and cases")
    sheet.step(f"{is3370.PART1}", "Unit weight of the liquid", "gamma_w", "", inp.liquid_kn_m3, "kN/m3", 2)
    earth, k0 = earth_pressure(inp, g)
    if earth:
        sheet.step("Interpretation 300", "Earth at rest, the ring holding the wall from yielding (Jaky)", "K_0 = 1 - sin phi'",
                   f"phi' = {inp.phi_deg:g} deg", k0, "", 3)
        sheet.step("Interpretation 300", "Pressure of the earth on the wall at the floor", "p_e = K_0 (sigma'_v + q) + gamma_w h_g",
                   f"gamma_w = {ts.GAMMA_GW} kN/m3 for the groundwater", -earth[0][1], "kN/m2", 2)
    sheet.step(f"{REF}, Table 18", "Partial factor at collapse, the liquid and the earth (interpretation 300)", "gamma_f", "", ts.GAMMA_F, "", 1)
    cases = cases_of(inp, g)
    sheet.table("Interpretation 300", "The cases", [("Case", "", 0), ("The liquid and the earth", "", 0)],
                [[k + 1, c.name] for k, c in enumerate(cases)])

    sheet.section("4. The wall analysed as a cylindrical shell")
    cyl = sh.Cylinder(g.r_mid, g.t, g.H, ts.NU, inp.base, top)
    sheet.step(is3370.PART4, f"The wall {'fixed at' if inp.base == 'fixed' else 'hinged on' if inp.base == 'hinged' else 'free to slide on'} "
               f"the floor, its top {'held by the roof' if top == 'hinged' else 'free'}: the shell's parameter of IS 3370 (Part 4)'s "
               "tables, D to the mid-surface (interpretation 306)", "H^2 / (D t)", f"{_n(g.H, 3)}^2 / ({_n(2.0 * g.r_mid, 3)} x {_n(g.t, 3)})",
               g.H ** 2 / (2.0 * g.r_mid * g.t), "", 2)
    sheet.step("Interpretation 306", "The shell's wave number, the foot's disturbance decaying as e^(-beta x)",
               "beta = [3 (1 - nu^2)]^(1/4) / sqrt(R t)", f"[3 x (1 - {ts.NU}^2)]^(1/4) / sqrt({_n(g.r_mid, 3)} x {_n(g.t, 3)})", cyl.beta,
               "1/m", 4)
    sheet.step("Interpretation 306", "The wall's height in waves", "beta H", f"{cyl.beta:.4f} x {_n(g.H, 3)}", cyl.beta * g.H, "", 2)
    env = envelope(inp, g, cyl, cases)
    rows = []
    for k, f in enumerate(env.forces):
        rows.append([k + 1, min(f.hoop), max(f.hoop), min(f.moment), max(f.moment), f.foot_shear, f.top_force if top == "hinged" else 0.0])
    sheet.table("Interpretation 306", "The forces in service in each case numbered above, the moments positive with the outer face in "
                "tension, the shear positive where the floor holds the foot from moving outward",
                [("Case", "", 0), ("N_theta least", "kN/m", 1), ("N_theta most", "kN/m", 1), ("M_x least", "kN m/m", 2),
                 ("M_x most", "kN m/m", 2), ("V at the foot", "kN/m", 2), ("At the top", "kN/m", 2)], rows)
    full = env.forces[0]
    sheet.step("Statics", "For comparison, the ring tension of a wall free at its foot, at the floor", "N_0 = gamma_w h_w R",
               f"{_n(inp.liquid_kn_m3)} x {_n(g.hw, 3)} x {_n(g.r_mid, 3)}", inp.liquid_kn_m3 * g.hw * g.r_mid, "kN/m", 1)
    if top == "hinged":
        sheet.step("Analysis", "The greatest pull of the wall's top on the roof, in service: the roof slab takes it in its plane as a tension "
                   "both ways", "R_top", "", env.tie, "kN/m", 2)

    wall = design_wall(ctx, inp, env)
    bands = bands_of(g, inp.hoop_bands)
    sheet.section(f"5. The wall's hoop bars, {inp.wall_mm:.0f} mm, in {len(bands)} band{'s' if len(bands) > 1 else ''}")
    for (k, f), fd in wall.hoops.items():
        lo, hi = bands[k]
        ts.face_sheet(sheet, ctx, fd, f"hoop{k + 1}_{f}", lambda p: _where(p, cases),
                      what=f"Hoop bars, {ts.FACE_WORDS[f]}, {_band_words(k, lo, hi)}")
    sheet.section("6. The wall's vertical bars")
    for f, vd in wall.vertical.items():
        ts.face_sheet(sheet, ctx, vd.main, f"vertical_{f}", lambda p: _where(p, cases),
                      what=f"Vertical bars, {ts.FACE_WORDS[f]}" + (f", above {vd.zone:.2f} m" if vd.foot is not None else ""))
        if vd.foot is not None and vd.extra is not None:
            what = f"Vertical bars, {ts.FACE_WORDS[f]}, at the foot with {vd.extra.label} between"
            ts.face_sheet(sheet, ctx, vd.foot, f"foot_{f}", lambda p: _where(p, cases, foot=True), what=what)
            sheet.step(f"{REF}, Cl. 26.2.3.1, 26.2.1", f"{what}: the extra bars' reach above the floor, to where the main bars alone pass, "
                       "then d or 12 phi, and not less than L_d (interpretation 307)", "", f"L_d = {vd.ld:.0f} mm", vd.reach, "mm", 0)
    if env.compression is not None:
        cp = env.compression
        sheet.check("ring_compression", f"{REF}, Cl. 39.3", f"The wall in ring compression at collapse, the concrete alone ({_where(cp, cases)}; "
                    "interpretation 307)", "1.5 N / t", ts.GAMMA_F * cp.m / inp.wall_mm, "<=", "0.4 f_ck", 0.4 * fck, "N/mm2", 2)

    no = 7
    dome = ring = None
    if inp.roof == "dome":
        dome = design_dome(ctx, inp, g)
        ring = design_ring(ctx, inp, g, dome)
        d = dome.dome
        sheet.section(f"{no}. The dome and its ring beam")
        no += 1
        sheet.step("Geometry", "Span of the dome, to the wall's mid-surface, and its rise", "l, h = r l", f"r = {inp.dome_rise:g}",
                   f"{d.span:.3f} m, {d.rise:.3f} m", "")
        sheet.step("Geometry", "Radius of the dome", "a = [(l/2)^2 + h^2] / (2 h)", "", d.radius, "m", 3)
        sheet.step("Geometry", "Angle of its foot from the crown", "phi_0 = asin(l / (2 a))", "", math.degrees(d.angle), "deg", 2)
        sheet.step("IS 875 (Part 1):1987", "Its weight and finishes on its surface", "g = gamma_c t_d + g_f",
                   f"{_n(inp.concrete_kn_m3)} x {_n(dome.t / 1000.0, 3)} + {_n(inp.roof_finish_kn_m2)}", dome.g, "kN/m2", 3)
        sheet.step("Input", "Imposed load on its plan", "q", "", dome.q, "kN/m2", 2)
        sheet.check("dome_imposed", "IS 875 (Part 2):1987", "The dome's imposed load, not less than the code's for a curved roof without "
                    "access, as commonly published", "q", dome.q, ">=", "0.75 - 0.52 (h/l)^2, not less than 0.4", dome.q_min, "kN/m2", 2,
                    ratio=False)
        sheet.step("Interpretation 308", "Meridional force at the foot, in service", "N_phi = -g a / (1 + cos phi_0) - q a / 2", "",
                   dome.n_phi, "kN/m", 2)
        sheet.step("Interpretation 308", "Ring force at the crown and at the foot, in service",
                   "N_theta = g a [1 / (1 + cos phi) - cos phi] - (q a / 2) cos 2 phi", "", f"{dome.n_theta_crown:.2f}, {dome.n_theta_foot:.2f} kN/m", "")
        sheet.check("dome_stress", f"{REF}, Cl. 39.3", "The dome's greatest compression at collapse, the concrete alone (interpretation 308)",
                    "1.5 N / t", dome.stress, "<=", "0.4 f_ck", 0.4 * fck, "N/mm2", 2)
        sheet.check("dome_buckling", "Interpretation 308", "The dome against buckling: a quarter of the classical pressure, the long-term "
                    "modulus E_c / 2", "1.5 (g + q)", dome.p_u, "<=", "p_cr / 4", dome.p_cr, "kN/m2", 2)
        sheet.step(f"{REF}, Cl. 26.5.2.1", "The dome's least steel each way, 0.12 per cent", "A_min = 0.0012 t b", f"t = {dome.t:.0f} mm",
                   dome.least, "mm2/m", 0)
        sheet.step("Provided", f"The dome's bars, a mesh both ways curved to it, in one layer at mid-thickness: {dome.bars.label}, as much "
                   "steel meridionally and round the dome", "A_s", "", dome.bars.area, "mm2/m", 0)
        sheet.check("dome_least", f"{REF}, Cl. 26.5.2.1", "The dome's least steel each way", "A_s", dome.bars.area, ">=", "A_min", dome.least,
                    "mm2/m", 0)
        sheet.check("dome_spacing", f"{REF}, Cl. 26.3.3(b)(2)", "The dome's bars' spacing, not more than 5 d (d to mid-thickness) nor 450 mm",
                    "s", dome.bars.spacing, "<=", "s_max", dome.s_max, "mm", 0)
        sheet.check("dome_cover", f"{is3370.PART2}", "Cover to the dome's bars at mid-thickness", "t / 2 - phi / 2", dome.cover, ">=", "c",
                    inp.cover_mm, "mm", 1, ratio=False)
        sheet.step("Statics", "The dome's thrust on the ring beam, outward, in service", "H = -N_phi cos phi_0", "", dome.thrust, "kN/m", 2)
        sheet.step("Statics", "Tension in the ring beam, in service (interpretation 309)", "T = H R", f"R = {_n(g.r_mid, 3)} m", ring.tension, "kN", 1)
        sheet.step(f"{REF}, Cl. 38.1", "Its steel at collapse", "A_req = 1.5 T / (0.87 f_y)", "", ring.req, "mm2", 0)
        sheet.step("Provided", f"The ring beam {ring.b:.0f} x {ring.h:.0f}: {ring.count} T{ring.dia} round its section, one at each corner "
                   f"and the rest along its sides, links {ring.link.label} (Cl. 26.5.1.5)", "A_s",
                   f"{ring.close:.0f} to {ring.gap:.0f} mm apart", ring.area, "mm2", 0)
        sheet.check("ring_collapse", f"{REF}, Cl. 38.1", "Ring beam: steel for the tension at collapse (interpretation 309)", "A_s", ring.area,
                    ">=", "A_req", ring.req, "mm2", 0)
        sheet.check("ring_crack", is3370.PART2, f"Ring beam: width of the cracks in direct tension, midway across the widest gap (a_cr = "
                    f"{ring.a_cr:.1f} mm; interpretation 309)",
                    "W", ring.width, "<=", "W_lim", limit, "mm", 3)
        sheet.check("ring_stress", is3370.PART2, "Ring beam: stress in the bars in service, not above 0.8 f_y", "f_s", ring.fs, "<=", "0.8 f_y",
                    is3370.STEEL_STRESS * fy, "N/mm2", 0)
        sheet.check("ring_spacing", f"{REF}, Cl. 26.3.2", "Ring beam: the closest bars, not less than phi and the aggregate's size and 5 mm "
                    "apart clear", "s", ring.close, ">=", "s_min", ring.s_min, "mm", 0, ratio=False)

    sheet.section(f"{no}. The floor")
    fl = design_floor(ctx, inp, env)
    sheet.step(is3370.PART2, "Surface zones on the ground, top and bottom (interpretation 299)", "z_t, z_b", "", f"{fl.zones[0]:.0f}, {fl.zones[1]:.0f} mm", "")
    for face, mesh, lst, dd in (("top", fl.top, fl.least[0], fl.d_top), ("bottom", fl.bottom, fl.least[1], fl.d_bottom)):
        sheet.step(is3370.PART2, f"The {face} mesh, both ways: the least steel (interpretation 299)", "A_min", "", lst, "mm2/m", 0)
        sheet.step("Provided", f"The {face} mesh: {mesh.label} both ways" + (", more than the least for the wall's thrust (interpretation 310)"
                                                                            if fl.raised else ""), "A_s", f"d = {dd:.0f} mm", mesh.area, "mm2/m", 0)
        sheet.check(f"floor_{face}_least", is3370.PART2, f"Floor, {face} mesh: the least steel (interpretation 299)", "A_s", mesh.area, ">=",
                    "A_min", lst, "mm2/m", 0)
        sheet.check(f"floor_{face}_spacing", f"{REF}, Cl. 26.3.3(b)(1)", f"Floor, {face} mesh: spacing", "s", mesh.spacing, "<=", "s_max",
                    min(ts.LONGEST_SPACING, 3.0 * dd), "mm", 0)
    if fl.tension > 0:
        sheet.step("Analysis", "The wall's thrust at its foot, across the floor as a direct tension both ways (interpretation 310)", "N", "",
                   fl.tension, "kN/m", 2)
        sheet.check("floor_tension", f"{REF}, Cl. 38.1", "Floor: both meshes for the direct tension at collapse (interpretation 310)",
                    "0.87 f_y (A_t + A_b)", 0.87 * fy * (fl.top.area + fl.bottom.area) / 1e3, ">=", "N_u", ts.GAMMA_F * fl.tension, "kN/m", 1)
        sheet.check("floor_tension_crack", is3370.PART2, "Floor: width of the cracks in the direct tension (interpretation 298)", "W",
                    fl.tension_width, "<=", "W_lim", limit, "mm", 3)
    if fl.edge:
        sheet.step("Interpretation 303", "The floor on the ground as a beam on an elastic foundation", "lambda = [k_s / (4 E_c I)]^(1/4)",
                   f"k_s = {inp.subgrade_kn_m3:.0f} kN/m3, t = {fl.t:.0f} mm", fl.lam, "1/m", 3)
    for face, fd in fl.edge.items():
        label = f"Floor, {face}, at the wall's foot"
        key = f"floor_edge_{face}"
        v = fd.v
        add = fl.extra[face]
        if v.req_point is not None:
            sheet.step("Analysis", f"{label}: the wall's moment and its thrust, the pair needing most steel ({_where(v.req_point, cases, foot=True)})",
                       "M, N", "in service", f"{v.req_point.m:.2f} kN m/m, {v.req_point.n:.2f} kN/m", "")
        sheet.step(f"{REF}, Annex G-1.1(b)", f"{label}: steel at collapse (interpretation 297)", "A_req", f"d = {fd.depth:.0f} mm", v.req, "mm2/m", 0)
        sheet.step("Provided", f"{label}: the mesh" + (f" and radial {add.label}, spaced along the wall's inner face" if add is not None else " alone"),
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
            sheet.step(f"{REF}, Cl. 26.2.3.1, 26.2.1", f"{label}: the radial bars' reach from the wall's inner face, to where the mesh "
                       "carries the moment, then d or 12 phi, and not less than L_d (interpretation 303)",
                       "M(x) = M_0 e^(-lambda x) (cos lambda x + sin lambda x)", f"L_d = {fl.ld[face]:.0f} mm", fl.reach[face], "mm", 0)
    w = weights(inp, g, dome)
    gw = ts.GAMMA_GW
    if g.hg is not None:
        p_up = gw * g.uplift
        sheet.step("Interpretation 303", "Uplift on the floor", "p_u = gamma_w h_u", f"{_n(gw)} x {_n(g.uplift, 3)}", p_up, "kN/m2", 2)
        sheet.check("floor_uplift", "Interpretation 303", "The floor's weight against the uplift on it (the floor does not span)",
                    "gamma_c t_f / p_u", inp.concrete_kn_m3 * g.tf / p_up if p_up > 0 else 99.0, ">=", "F_min", ts.FLOTATION, "", 2)

    sheet.section(f"{no + 1}. Flotation and the ground")
    flotation = None
    if g.hg is not None and g.uplift > 0:
        up = gw * g.uplift * w.area
        resist = w.wall + w.floor + w.roof + w.earth
        flotation = resist / up
        sheet.step("Statics", "The empty tank's weight: the wall, the floor, the roof and the earth on the floor's projection", "W", "", resist, "kN", 0)
        sheet.step("Statics", "Uplift on the floor", "U = gamma_w h_u A_f", f"A_f = {_n(w.area)} m2", up, "kN", 0)
        sheet.check("flotation", is3370.PART1, "Flotation of the empty tank, as commonly taken (interpretation 304)", "W / U", flotation, ">=",
                    "F_min", ts.FLOTATION, "", 2)
    total = w.wall + w.floor + w.roof + w.roof_imposed + w.water + w.earth
    depth = inp.ground_m - (inp.floor_level_m - g.tf)
    q_net = total / w.area - inp.soil_kn_m3 * depth
    sheet.step("Statics", "The full tank's weight: the wall, the floor, the roof and its imposed load, the liquid, the earth on the projection",
               "W_full", f"liquid {w.volume:.0f} m3", total, "kN", 0)
    sheet.step("Interpretation 304", "Net pressure on the ground, the earth dug out deducted", "q_net = W_full / A_f - gamma D",
               f"D = {_n(depth, 3)} m", q_net, "kN/m2", 1)
    sheet.check("bearing", "Interpretation 304", "Net pressure on the ground within the safe bearing pressure", "q_net", q_net, "<=", "q_safe",
                inp.sbc_kn_m2, "kN/m2", 1)

    for k in range(len(bands)):
        if not all(wall.hoops[(k, f)].ok for f in ("inner", "outer")):
            sheet.flag("warning", f"The hoop bars of band {k + 1} do not pass even at {wall.hoops[(k, 'inner')].bars.label}: thicken the wall or "
                                  "raise the concrete's grade.")
    for f, vd in wall.vertical.items():
        if not vd.main.ok or (vd.foot is not None and not vd.foot.ok):
            sheet.flag("warning", f"The vertical bars on the {ts.FACE_WORDS[f]} do not pass even with the largest extra bars at the foot: "
                                  "thicken the wall or raise the concrete's grade.")
    if any(not fd.ok for fd in fl.edge.values()):
        sheet.flag("warning", "The floor at the wall's foot does not pass with the largest extra bars: thicken the floor.")
    if fl.tension > 0 and (0.87 * fy * (fl.top.area + fl.bottom.area) / 1e3 < ts.GAMMA_F * fl.tension - 1e-9 or fl.tension_width > limit + 1e-9):
        sheet.flag("warning", "The floor's meshes do not carry the wall's thrust even at their most: thicken the floor.")
    if inp.base == "hinged":
        sheet.flag("info", f"The wall is hinged on the floor: the joint must carry a radial shear of "
                           f"{ts.GAMMA_F * max(abs(f.foot_shear) for f in env.forces):.1f} kN/m at collapse. Detail the joint, its water bars and "
                           "its dowels or key; they are not designed here (interpretation 306).")
    if inp.base == "free":
        sheet.flag("info", "The wall is free to slide on the floor: detail the sliding joint, its bearing strip and its water bars; they "
                           "are not designed here, and the floor takes no thrust from the wall (interpretation 306).")
    if dome is not None and ring is not None:
        if dome.p_u > dome.p_cr or dome.stress > 0.4 * fck or dome.cover < inp.cover_mm - 1e-9:
            sheet.flag("warning", "The dome does not pass: thicken it, or give it more rise.")
        if not ring.ok:
            sheet.flag("warning", "The ring beam does not pass even with the most bars that fit: enlarge its section.")
        sheet.flag("info", "The dome bends near its foot where the ring beam holds it: thicken it towards the ring beam and add bars there, as "
                           "is customary; the bending is not worked here (interpretation 308).")
    if g.hg is not None and g.uplift > 0 and inp.concrete_kn_m3 * g.tf < ts.FLOTATION * gw * g.uplift:
        sheet.flag("warning", "The groundwater's uplift on the floor exceeds its own weight with the margin: the floor must then span "
                              "against it as a raft, or the uplift be relieved by drains or relief valves under the floor; neither is "
                              "designed here (interpretation 303).")
    if flotation is not None and flotation < ts.FLOTATION:
        sheet.flag("warning", "The empty tank would float: widen the floor's projection to carry more earth, thicken the floor, or keep "
                              "the groundwater down by drains (interpretation 304).")
    if q_net > inp.sbc_kn_m2:
        sheet.flag("warning", "The ground is overloaded: widen the floor's projection, or found the tank deeper or on piles.")
    if inp.roof == "tied":
        sheet.flag("info", f"The roof slab holds the wall's top: design it with the slab elements, and for a tension of "
                           f"{ts.GAMMA_F * env.tie:.1f} kN/m at collapse in its plane at its edge (interpretation 306).")
    if inp.roof in ("tied", "resting"):
        sheet.flag("info", "The roof slab, its beams and columns are designed with their own elements; here the roof's weight is on the "
                           "floor and the ground.")
    sheet.flag("info", "The hoop bars are alike over each band's height, designed for its greatest ring tension (interpretation 307).")

    reinforcement = reinforcement_of(inp, g, wall, fl, dome, ring, bands)
    bbs = det.bar_schedule(inp, reinforcement)
    quantities = det.quantities(inp, reinforcement, bbs)
    drawing = det.drawing(inp, reinforcement)

    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    widest = max([fd.v.width for fd in wall.hoops.values()]
                 + [x.v.width for vd in wall.vertical.values() for x in (vd.main, vd.foot) if x is not None]
                 + [fd.v.width for fd in fl.edge.values()] + [fl.tension_width] + ([ring.width] if ring is not None else []))

    def vertical_label(vd: Vertical) -> str:
        return vd.main.bars.label + (f" + {vd.extra.label} at the foot" if vd.extra is not None else "")

    key_results = [
        {"label": "Diameter inside", "sym": "D", "value": round(g.D, 2), "unit": "m", "dp": 2},
        {"label": "Liquid held", "sym": "V", "value": round(w.volume, 0), "unit": "m3", "dp": 0},
        {"label": "Wall / floor", "sym": "", "value": f"{inp.wall_mm:.0f} / {inp.floor_mm:.0f}", "unit": "mm", "dp": 0},
        {"label": "Widest crack", "sym": "W", "value": round(widest, 3), "unit": "mm", "dp": 3},
        {"label": "Net pressure on the ground", "sym": "q_net", "value": round(q_net, 1), "unit": "kN/m2", "dp": 1},
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
        *({"label": f"Hoop bars, {_band_words(k, *bands[k])}, each face", "sym": "", "value": wall.hoops[(k, "inner")].bars.label,
           "unit": "", "dp": 0} for k in range(len(bands))),
        {"label": "Vertical bars (inner / outer)", "sym": "",
         "value": f"{vertical_label(wall.vertical['inner'])} / {vertical_label(wall.vertical['outer'])}", "unit": "", "dp": 0},
        {"label": "Floor mesh (top / bottom)", "sym": "", "value": f"{fl.top.label} / {fl.bottom.label}", "unit": "", "dp": 0},
        *([{"label": "Dome, both ways", "sym": "", "value": dome.bars.label, "unit": "", "dp": 0},
           {"label": "Ring beam", "sym": "", "value": f"{ring.count} T{ring.dia}", "unit": "", "dp": 0}] if dome is not None and ring is not None else []),
        *([{"label": "Against flotation", "sym": "W/U", "value": round(flotation, 2), "unit": "", "dp": 2}] if flotation is not None else []),
        {"label": "Concrete", "sym": "", "value": quantities["concrete_m3"], "unit": "m3", "dp": 3},
    ]
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok), "checks_total": len(checks), "max_utilisation": max(utils) if utils else None,
        "key_results": key_results,
        "data": _data(inp, g, ctx, cyl, cases, env, wall, fl, dome, ring, w, flotation, q_net, k0, widest, bands),
        "reinforcement": reinforcement, "sheet": sheet.to_dict(), "bbs": bbs, "quantities": quantities, "drawing": drawing,
        "charts": _charts(inp, g, cases, env, full),
    }


def _data(inp: CircularTankInput, g: Geometry, ctx: Context, cyl: sh.Cylinder, cases: list[Case], env: Envelope, wall: WallDesign,
          fl: FloorDesign, dome: DomeDesign | None, ring: RingDesign | None, w: Weights, flotation: float | None, q_net: float, k0: float,
          widest: float, bands: list[tuple[float, float]]) -> dict[str, Any]:
    def vertical(vd: Vertical) -> dict[str, Any]:
        return {"main": {**ts.fd_data(vd.main), "points": ts.points_data(pareto([p for p in env.vertical[vd.face]
                                                                                  if vd.foot is None or p.y >= vd.zone - 1e-9]))},
                "foot": None if vd.foot is None else ts.fd_data(vd.foot),
                "extra": None if vd.extra is None else {"dia": vd.extra.dia, "spacing": vd.extra.spacing},
                "reach": round(vd.reach, 3), "ld": round(vd.ld, 3), "zone": round(vd.zone, 6)}

    return {
        "geometry": {"D": g.D, "t": g.t, "tf": g.tf, "proj": g.proj, "H": round(g.H, 6), "hw": round(g.hw, 6), "he": round(g.he, 6),
                     "hg": None if g.hg is None else round(g.hg, 6), "uplift": round(g.uplift, 6), "r_in": round(g.r_in, 6),
                     "r_mid": round(g.r_mid, 6), "r_out": round(g.r_out, 6), "r_floor": round(g.r_floor, 6)},
        "m": round(ctx.m, 6), "limit": ctx.limit, "small": ctx.small, "k0": round(k0, 6), "top": cyl.top, "beta": round(cyl.beta, 9),
        "cases": [c.name for c in cases], "heights": [round(y, 6) for y in env.ys],
        "forces": [{"hoop": [round(x, 6) for x in f.hoop], "moment": [round(x, 6) for x in f.moment], "foot_shear": round(f.foot_shear, 6),
                    "top_force": round(f.top_force, 6)} for f in env.forces],
        "tie": round(env.tie, 6), "compression": None if env.compression is None else round(env.compression.m, 6),
        "bands": [[round(lo, 6), round(hi, 6)] for lo, hi in bands],
        "wall": {"t": wall.t, "least": round(wall.least, 4), "zone": wall.zone,
                 "hoops": {f"{k + 1}_{f}": {**ts.fd_data(fd), "points": ts.points_data(env.hoop[(k, f)])} for (k, f), fd in wall.hoops.items()},
                 "vertical": {f: vertical(vd) for f, vd in wall.vertical.items()}},
        "shear": {f: {"v": round(p.m, 6), "case": p.case} for f, p in sorted(env.shear.items())},
        "floor": {"t": fl.t, "zones": list(fl.zones), "least": [round(x, 4) for x in fl.least], "top": {"dia": fl.top.dia, "spacing": fl.top.spacing},
                  "bottom": {"dia": fl.bottom.dia, "spacing": fl.bottom.spacing}, "tension": round(fl.tension, 6),
                  "tension_width": round(fl.tension_width, 6), "lam": round(fl.lam, 6), "raised": fl.raised,
                  "edge": {fa: {**ts.fd_data(fd), "points": ts.points_data(env.floor_edge[fa]),
                                "extra": None if fl.extra[fa] is None else {"dia": fl.extra[fa].dia, "spacing": fl.extra[fa].spacing},  # type: ignore[union-attr]
                                "reach": round(fl.reach[fa], 3), "ld": round(fl.ld[fa], 3)} for fa, fd in fl.edge.items()}},
        "dome": None if dome is None else {
            "span": round(dome.dome.span, 6), "rise": round(dome.dome.rise, 6), "radius": round(dome.dome.radius, 6),
            "angle": round(dome.dome.angle, 9), "g": round(dome.g, 6), "q": dome.q, "n_phi": round(dome.n_phi, 6),
            "n_theta_foot": round(dome.n_theta_foot, 6), "n_theta_crown": round(dome.n_theta_crown, 6), "stress": round(dome.stress, 6),
            "p_cr": round(dome.p_cr, 6), "p_u": round(dome.p_u, 6), "least": round(dome.least, 4), "dia": dome.bars.dia,
            "spacing": dome.bars.spacing, "s_max": dome.s_max, "cover": dome.cover, "thrust": round(dome.thrust, 6), "load": round(dome.load, 6)},
        "ring": None if ring is None else {
            "b": ring.b, "h": ring.h, "tension": round(ring.tension, 6), "req": round(ring.req, 4), "count": ring.count, "dia": ring.dia,
            "area": round(ring.area, 4), "gap": round(ring.gap, 4), "close": round(ring.close, 4), "s_min": ring.s_min, "a_cr": round(ring.a_cr, 6),
            "width": round(ring.width, 6), "fs": round(ring.fs, 4), "link": {"dia": ring.link.dia, "spacing": ring.link.spacing}, "ok": ring.ok},
        "weights": {"wall": round(w.wall, 4), "floor": round(w.floor, 4), "roof": round(w.roof, 4), "roof_imposed": round(w.roof_imposed, 4),
                    "water": round(w.water, 4), "earth": round(w.earth, 4), "area": round(w.area, 6)},
        "volume": round(w.volume, 4), "flotation": None if flotation is None else round(flotation, 6), "q_net": round(q_net, 6),
        "widest": round(widest, 6),
    }


def reinforcement_of(inp: CircularTankInput, g: Geometry, wall: WallDesign, fl: FloorDesign, dome: DomeDesign | None,
                     ring: RingDesign | None, bands: list[tuple[float, float]]) -> dict[str, Any]:
    """What the schedule, the take-off and the drawing read: the radii and heights in mm, the bars of the wall's faces band by band,
    the floor's mesh and radial bars, the dome's and the ring beam's."""

    def bars(b: Bars) -> dict[str, Any]:
        return {"dia": b.dia, "spacing": b.spacing, "label": b.label, "ld": round(is456.development_length(b.dia, inp.fck, inp.fy), 1)}

    def vertical(vd: Vertical) -> dict[str, Any]:
        return {**bars(vd.main.bars), "extra": None if vd.extra is None else {**bars(vd.extra), "reach": round(vd.reach, 1)}}

    return {
        "mark": inp.mark, "cover": inp.cover_mm, "D": g.D * 1000.0, "t": inp.wall_mm, "tf": inp.floor_mm, "proj": inp.projection_mm,
        "H": g.H * 1000.0, "hw": g.hw * 1000.0, "he": g.he * 1000.0, "r_in": g.r_in * 1000.0, "r_mid": g.r_mid * 1000.0,
        "r_out": g.r_out * 1000.0, "r_floor": g.r_floor * 1000.0,
        "levels": {"floor": inp.floor_level_m, "fsl": inp.fsl_m, "top": inp.top_level_m, "ground": inp.ground_m, "groundwater": inp.groundwater_m},
        "roof": inp.roof, "roof_mm": inp.roof_mm, "base": inp.base, "fy": inp.fy, "fck": inp.fck,
        "bands": [{"lo": lo * 1000.0, "hi": hi * 1000.0, "inner": bars(wall.hoops[(k, "inner")].bars), "outer": bars(wall.hoops[(k, "outer")].bars)}
                  for k, (lo, hi) in enumerate(bands)],
        "vertical": {f: vertical(vd) for f, vd in wall.vertical.items()},
        "floor": {"top": bars(fl.top), "bottom": bars(fl.bottom),
                  "extra": {fa: None if b is None else {**bars(b), "reach": round(fl.reach[fa], 1)} for fa, b in fl.extra.items()}},
        "dome": None if dome is None else {"span": dome.dome.span * 1000.0, "rise": dome.dome.rise * 1000.0, "radius": dome.dome.radius * 1000.0,
                                           "angle": dome.dome.angle, "t": dome.t, **bars(dome.bars)},
        "ring": None if ring is None else {"b": ring.b, "h": ring.h, "count": ring.count, "dia": ring.dia,
                                           "ld": round(is456.development_length(ring.dia, inp.fck, inp.fy), 1),
                                           "link": {"dia": ring.link.dia, "spacing": ring.link.spacing}},
    }


def _charts(inp: CircularTankInput, g: Geometry, cases: list[Case], env: Envelope, full: sh.Forces) -> list[dict[str, Any]]:
    ys = env.ys
    hoop = [{"name": c.name, "kind": "line", **({"ink": "strong"} if k == 0 else {"slot": k}),
             "points": [[round(n, 3), round(y, 3)] for n, y in zip(f.hoop, ys, strict=True)]} for k, (c, f) in enumerate(zip(cases, env.forces, strict=True))]
    ring_alone = [[round(inp.liquid_kn_m3 * max(g.hw - y, 0.0) * g.r_mid, 3), round(y, 3)] for y in ys]
    hoop.append({"name": "Full, the ring alone (a sliding foot)", "kind": "line", "ink": "muted", "dashed": True, "points": ring_alone})
    moment = [{"name": c.name, "kind": "line", **({"ink": "strong"} if k == 0 else {"slot": k}),
               "points": [[round(mm, 3), round(y, 3)] for mm, y in zip(f.moment, ys, strict=True)]} for k, (c, f) in enumerate(zip(cases, env.forces, strict=True))]
    foot = {"fixed": "fixed at the floor", "hinged": "hinged on the floor", "free": "free to slide on the floor"}[inp.base]
    held = "held by the roof" if inp.roof == "tied" else "free"
    return [
        {"id": "hoop", "title": f"Ring tension up the wall, {inp.mark}",
         "x": {"label": "N_theta, tension positive", "unit": "kN/m", "from_zero": False}, "y": {"label": "Height above the floor", "unit": "m"},
         "series": hoop,
         "note": f"The wall {foot}, its top {held}. The dashed line is the ring alone carrying the liquid, gamma_w (h_w - x) R: the floor "
                 "takes the rest near the foot."},
        {"id": "vertical", "title": f"Vertical moment up the wall, {inp.mark}",
         "x": {"label": "M_x, positive with the outer face in tension", "unit": "kN m/m", "from_zero": False},
         "y": {"label": "Height above the floor", "unit": "m"}, "series": moment,
         "note": f"The wall {foot}, its top {held}. The moment at the foot is the floor's."
                 + (f" Greatest at the foot, {full.moment[0]:.1f} kN m/m with the tank full." if inp.base == "fixed" else "")},
    ]
