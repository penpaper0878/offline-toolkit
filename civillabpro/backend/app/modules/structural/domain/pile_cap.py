"""Pile cap: a rectangular RCC cap on a group of piles under one rectangular column, to IS 456:2000 and IS 2911 (Part 1/Sec 2):2010.

The piles are set out in a layout (two or three in a row along L, three in a triangle, 2 x 2, five with one at the centre,
3 x 2, 3 x 3, 4 x 3 or 4 x 4), at the spacing entered or the code's least spacing for the piles' action, with the overhang
beyond the outer piles' faces. "Fewest piles" tries the layouts in order of their number of piles and takes the first whose
piles carry the service loads with the cap's own weight and whose cap passes. Three piles in a triangle stand under a cap with
its corners cut, designed with bands of bars over each pair of piles (pile_cap_triangle; interpretation 206); the rest under a
rectangular cap, as below.

The cap is rigid (interpretation 160): a pile's reaction is P/n plus the share of each moment, M x_i / sum x^2. The factored
reactions come from the column's load and moments only. The cap is designed as a footing on piles, as IS 2911 directs:

* bending at the column faces from the piles' reactions at their centres (Cl. 34.2.3.1, 34.2.3.2), the steel uniform across
  the cap (Cl. 34.3.1(a)), not less than the minimum for slabs (Cl. 26.5.2.1);
* on two and four piles, the truss method as well (interpretation 161): a strut from the column to each pile and a tie of
  bottom bars between the piles, T = R (l - a/4) / d, the bars within 1.5 pile diameters of the piles counted;
* one-way shear at d from the column faces with the piles' reactions shared by Cl. 34.2.4.2, and at the faces within
  tau_c,max (Table 20; interpretation 162);
* punching round the column at d/2 (Cl. 31.6.1), the piles outside it by the same rule, with the moments' share
  (Cl. 31.3.3, 31.6.2.2), and round the most loaded pile, on the arc of its perimeter within the cap (interpretation 163);
* the bottom bars bent up at both ends to the top of the cap, developed beyond the column faces and the ties beyond the
  piles (Cl. 26.2.1, 26.2.2.1(b)); the column's bars developed in compression and the piles' in tension within the depth
  (interpretation 164);
* where piles in tension bend the cap upward at the lighter column face, top bars for that moment, bent down at both ends,
  with the shear on that side and their development checked (interpretation 191); side-face bars on the four faces of a cap
  deeper than 750 mm (Cl. 26.5.1.3; interpretation 192);
* the edge thickness above the pile tops (Cl. 34.1.2), bearing at the base of the column (Cl. 34.4);
* the provisions of IS 2911 for the cap, cited to the standard as a whole (interpretation 165): the least spacing of the
  piles, the overhang, the embedment of the pile heads, the cover.

Directions: L, the length, is in the plane of the column depth D_c; B, the width, in the plane of the column width b_c.
x runs along L and y along B from the column's centre. "Bars along L" span the length, spread across the width.

Worked example (the defaults): column 500 x 500, service load 3000 kN, piles 500 mm in diameter, 1000 kN safe load, friction
piles at 1500, overhang 150, M25 / Fe 415. tests/handcheck/check_pile_cap.py reproduces the results independently.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.engineering import is456, punching
from app.engineering import is456_slabs as sl
from app.engineering import polygon as pg
from app.engineering.rebar import bar_area, bend_radius
from app.engineering.trace import CalcSheet
from app.modules.structural.domain import earthwork as ew
from app.modules.structural.domain import footing as iso
from app.modules.structural.domain.footing import BEND_90_VALUE, FOOTING_MIN_COVER, PRACTICAL_MIN_SPACING, bars_across

_f, _n = iso._f, iso._n

ELEMENT_TYPE = "pile_cap"
ENGINE_VERSION = "1.3.0"
PILES = "IS 2911 (Part 1/Sec 2):2010"
CODE_BASIS = ("IS 456:2000", PILES, "IS 875 (Part 1):1987", "IS 2502:1963")
REF = is456.CODE

CAP_BAR_DIAMETERS = (12, 16, 20, 25, 32)
STEP = 50.0  # depths in 50 mm steps
MAX_DEPTH = 3000.0
EDGE_ABOVE_PILES = 300.0  # Cl. 34.1.2, footings on piles
PILE_CAP_COVER = 60.0  # IS 2911: clear cover to the main bars of the cap
MIN_EMBEDMENT = 50.0  # IS 2911: the pile projects into the cap
MIN_OVERHANG = 100.0  # IS 2911: normally 100 to 150 mm beyond the outer piles
SPACING_FACTOR = {"friction": 3.0, "end_bearing": 2.5}  # IS 2911: least spacing, in pile diameters
COLUMN_MARGIN = 100.0  # the cap stands at least this far beyond the column's faces (interpretation 160)
TIE_REACH = 1.5  # bars within 1.5 pile diameters of a pile's centre make up its tie (interpretation 161)
SIDE_DEPTH = 750.0  # Cl. 26.5.1.3: side-face bars where the depth exceeds this
SIDE_STRIP = 500.0  # the web's thickness taken for the side-face bars' area, at most (interpretation 192)
SIDE_SPACING = 300.0  # Cl. 26.5.1.3: their spacing, at most
SIDE_DIAMETERS = (10, 12, 16)

LAYOUTS = ("2x1", "3x1", "triangle", "2x2", "five", "3x2", "3x3", "4x3", "4x4")
AUTO_ORDER = ("2x1", "triangle", "2x2", "five", "3x2", "3x3", "4x3", "4x4")
LAYOUT_NAMES = {"2x1": "2 piles in a row along L", "3x1": "3 piles in a row along L", "triangle": "3 piles in a triangle",
                "2x2": "4 piles, 2 x 2", "five": "5 piles, 2 x 2 and one at the centre",
                "3x2": "6 piles, 3 along L by 2", "3x3": "9 piles, 3 x 3", "4x3": "12 piles, 4 along L by 3", "4x4": "16 piles, 4 x 4"}
LAYOUT_SHORT = {"2x1": "2 x 1", "3x1": "3 x 1", "triangle": "triangle", "2x2": "2 x 2", "five": "2 x 2 and centre", "3x2": "3 x 2", "3x3": "3 x 3", "4x3": "4 x 3", "4x4": "4 x 4"}
_ROWS = {"2x1": (2, 1), "3x1": (3, 1), "2x2": (2, 2), "3x2": (3, 2), "3x3": (3, 3), "4x3": (4, 3), "4x4": (4, 4)}
TRUSS_LAYOUTS = ("2x1", "2x2")

LayoutKey = Literal["auto", "2x1", "3x1", "triangle", "2x2", "five", "3x2", "3x3", "4x3", "4x4"]


class PileCapInput(BaseModel):
    """Everything the pile cap engine reads. Lengths in mm, loads in kN, moments in kN m."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("PC1", "Pile cap mark", "Member", min_length=1, max_length=40)
    column_width_mm: float = _f(500, "Column width b_c", "Column", "mm", ge=150, le=2000, description="In the plane of the cap's width B")
    column_depth_mm: float = _f(500, "Column depth D_c", "Column", "mm", ge=150, le=3000, description="In the plane of the cap's length L")
    column_bar_dia_mm: Literal[12, 16, 20, 25, 28, 32] = _f(20, "Column bars", "Column", "mm",
                                                            description="Developed in compression within the cap's depth")

    p_service_kn: float = _f(3000, "Service axial load", "Loading", "kN", gt=0, le=1e5, description="Dead + imposed, unfactored")
    m_l_service_knm: float = _f(0, "Service moment in the plane of L", "Loading", "kN m", ge=0, le=1e5)
    m_b_service_knm: float = _f(0, "Service moment in the plane of B", "Loading", "kN m", ge=0, le=1e5)
    load_factor: float = _f(1.5, "Load factor", "Loading", "", ge=1.0, le=2.0, description="For design of the concrete, Table 18")
    unit_weight_kn_m3: float = _f(25, "Unit weight of concrete", "Loading", "kN/m3", ge=20, le=30,
                                  description="IS 875 (Part 1); the cap's own weight is added to the service load on the piles")

    layout: LayoutKey = _f("auto", "Pile layout", "Piles", labels={"auto": "Fewest piles that carry the load", **LAYOUT_NAMES},
                           description="x along L, y along B. Fewest piles tries 2, 3 (a triangle), 4, 5, 6, 9, 12 and 16 piles in turn")
    pile_dia_mm: float = _f(500, "Pile diameter", "Piles", "mm", ge=250, le=2000)
    pile_action: Literal["friction", "end_bearing"] = _f(
        "friction", "Piles carry their load", "Piles", labels={"friction": "Mainly by friction", "end_bearing": "Mainly in end bearing"},
        description="Sets the least spacing: 3 diameters for friction piles, 2.5 in end bearing")
    pile_spacing_mm: float | None = _f(None, "Pile spacing", "Piles", "mm", ge=500, le=10000,
                                       description="Centre to centre. Blank: the least for the piles' action, up to a 50 mm step")
    safe_load_kn: float = _f(1000, "Safe load on a pile", "Piles", "kN", gt=0, le=1e5, description="In compression, from the pile's design or load test")
    uplift_kn: float = _f(0, "Safe uplift on a pile", "Piles", "kN", ge=0, le=1e5, description="Nought: no pile may be in tension")
    embedment_mm: float = _f(75, "Pile embedded in the cap", "Piles", "mm", ge=25, le=300)
    pile_bar_dia_mm: Literal[10, 12, 16, 20, 25] = _f(16, "Pile bars", "Piles", "mm", description="Developed in tension within the cap's depth")

    overhang_mm: float = _f(150, "Overhang beyond the outer piles", "Size", "mm", ge=50, le=1000, description="From the piles' faces to the cap's edges")
    depth_mm: float | None = _f(None, "Depth D", "Size", "mm", ge=300, le=3000, description="Blank: the least depth that passes")
    founding_depth_mm: float | None = _f(None, "Founding depth", "Size", "mm", blank="none", ge=300, le=10000,
                                         description="Ground to the underside of the cap, for the excavation and backfill. Blank: not measured")
    pcc_thickness_mm: float = ew.pcc_thickness_field("the cap")
    pcc_margin_mm: float = ew.pcc_margin_field("the cap")
    working_space_mm: float = ew.working_space_field()
    side_slope: float = ew.side_slope_field()

    fck: Literal[20, 25, 30, 35, 40] = _f(25, "Concrete grade", "Materials", "N/mm2", labels={str(g): f"M{g}" for g in (20, 25, 30, 35, 40)})
    fy: Literal[250, 415, 500, 550] = _f(415, "Steel", "Materials", "N/mm2", labels={str(g): f"Fe {g}" for g in is456.STEEL_GRADES})
    exposure: Literal["mild", "moderate", "severe", "very_severe", "extreme"] = _f(
        "moderate", "Exposure", "Materials", labels={"mild": "Mild", "moderate": "Moderate", "severe": "Severe", "very_severe": "Very severe", "extreme": "Extreme"})
    clear_cover_mm: float | None = _f(None, "Clear cover", "Materials", "mm", ge=40, le=150,
                                      description="Blank: the embedment, 60 mm or Table 16, whichever is more")
    max_aggregate_mm: float = _f(20, "Aggregate size", "Materials", "mm", ge=10, le=40)
    bar_dia_mm: Literal[12, 16, 20, 25, 32] | None = _f(None, "Bar size", "Reinforcement", "mm", description="Blank lets the engine choose")

    @model_validator(mode="after")
    def _consistent(self) -> PileCapInput:
        if self.pile_spacing_mm is not None and self.pile_spacing_mm <= self.pile_dia_mm:
            raise ValueError("The pile spacing must be more than the pile diameter.")
        return self


@dataclass(frozen=True)
class Layout:
    """The piles' centres (mm from the column's centre, x along L, y along B) and the cap's plan."""

    key: str
    xs: tuple[float, ...]
    ys: tuple[float, ...]
    s: float  # the spacing set out
    L: float  # over all, along x
    B: float  # over all, along y
    outline: pg.Polygon | None = None  # the plan where it is not an L x B rectangle centred on the column (the triangle)
    offset: float = 0.0  # the triangle's sides and corners beyond the piles' centres, mm

    @property
    def area(self) -> float:
        """The cap's plan area, mm2."""
        return pg.area(self.outline) if self.outline is not None else self.L * self.B

    @property
    def n(self) -> int:
        return len(self.xs)

    @property
    def sum_x2(self) -> float:
        return sum(x * x for x in self.xs)

    @property
    def sum_y2(self) -> float:
        return sum(y * y for y in self.ys)

    @property
    def least_spacing(self) -> float:
        return min(math.hypot(self.xs[i] - self.xs[j], self.ys[i] - self.ys[j]) for i in range(self.n) for j in range(i + 1, self.n))

    @property
    def truss(self) -> bool:
        return self.key in TRUSS_LAYOUTS

    def label(self) -> str:
        return LAYOUT_NAMES[self.key]


def default_spacing(inp: PileCapInput) -> float:
    """The least spacing for the piles' action, rounded up to a 50 mm step."""
    return math.ceil(SPACING_FACTOR[inp.pile_action] * inp.pile_dia_mm / STEP - 1e-9) * STEP


def _row(n: int, s: float) -> list[float]:
    return [(i - (n - 1) / 2.0) * s for i in range(n)]


def make_layout(inp: PileCapInput, key: str) -> Layout:
    """The piles of a layout at the spacing, and the plan: the piles' extent plus a diameter and twice the overhang, and not
    less than the column with COLUMN_MARGIN beyond each face. Five piles stand at the corners of a square and its centre,
    the square's side rounded up to 50 mm so that every corner is at least the spacing from the centre."""
    s = float(inp.pile_spacing_mm) if inp.pile_spacing_mm is not None else default_spacing(inp)
    if key == "triangle":
        from app.modules.structural.domain import pile_cap_triangle as tri

        t = tri.offset(s, inp.pile_dia_mm, inp.overhang_mm, inp.column_width_mm, inp.column_depth_mm)
        poly = tri.outline(s, t)
        x0, x1, y0, y1 = pg.extent(poly)
        pts3 = tri.piles(s)
        return Layout(key, tuple(p[0] for p in pts3), tuple(p[1] for p in pts3), s, x1 - x0, y1 - y0, poly, t)
    if key == "five":
        a = math.ceil(s * math.sqrt(2.0) / STEP - 1e-9) * STEP / 2.0
        pts = [(-a, -a), (a, -a), (-a, a), (a, a), (0.0, 0.0)]
    else:
        nx, ny = _ROWS[key]
        pts = [(x, y) for y in _row(ny, s) for x in _row(nx, s)]
    xs, ys = tuple(p[0] for p in pts), tuple(p[1] for p in pts)
    rim = inp.pile_dia_mm + 2.0 * inp.overhang_mm
    L = max(max(xs) - min(xs) + rim, inp.column_depth_mm + 2.0 * COLUMN_MARGIN)
    B = max(max(ys) - min(ys) + rim, inp.column_width_mm + 2.0 * COLUMN_MARGIN)
    return Layout(key, xs, ys, s, L, B)


def reactions(lay: Layout, p: float, m_l: float, m_b: float) -> list[float]:
    """The piles' reactions under a rigid cap, kN: P/n + M_L x_i / sum x^2 + M_B y_i / sum y^2 (moments in kN m, x in mm)."""
    out = []
    for x, y in zip(lay.xs, lay.ys, strict=True):
        r = p / lay.n
        if m_l:
            r += m_l * 1e3 * x / lay.sum_x2
        if m_b:
            r += m_b * 1e3 * y / lay.sum_y2
        out.append(r)
    return out


def share(u: float, dp: float) -> float:
    """Cl. 34.2.4.2: the part of a pile's reaction that shears a section, its centre u beyond the section (negative within):
    all of it from Dp/2 beyond, none from Dp/2 within, straight-line between."""
    if u >= dp / 2.0:
        return 1.0
    if u <= -dp / 2.0:
        return 0.0
    return (u + dp / 2.0) / dp


def beyond_rectangle(x: float, y: float, hx: float, hy: float) -> float:
    """How far a point is beyond a centred rectangle 2 hx x 2 hy: the distance to its outline, negative within (interpretation 163)."""
    ux, uy = abs(x) - hx, abs(y) - hy
    if ux <= 0 and uy <= 0:
        return max(ux, uy)
    return math.hypot(max(ux, 0.0), max(uy, 0.0))


def arc_within(cx: float, cy: float, r: float, half_l: float, half_b: float) -> float:
    """The length of a circle of radius r about (cx, cy) that lies within the centred rectangle 2 half_l x 2 half_b, mm."""
    cuts = [0.0, 2.0 * math.pi]
    for edge, centre, axis in ((half_l, cx, "x"), (-half_l, cx, "x"), (half_b, cy, "y"), (-half_b, cy, "y")):
        u = (edge - centre) / r
        if -1.0 < u < 1.0:
            if axis == "x":
                a = math.acos(u)
                cuts += [a, 2.0 * math.pi - a]
            else:
                a = math.asin(u)
                cuts += [a % (2.0 * math.pi), (math.pi - a) % (2.0 * math.pi)]
    cuts.sort()
    total = 0.0
    for t0, t1 in zip(cuts, cuts[1:], strict=False):
        if t1 - t0 <= 1e-12:
            continue
        tm = (t0 + t1) / 2.0
        if abs(cx + r * math.cos(tm)) <= half_l + 1e-9 and abs(cy + r * math.sin(tm)) <= half_b + 1e-9:
            total += (t1 - t0) * r
    return total


def bar_positions(n: int, s: float) -> list[float]:
    """The bars' positions across the cap, centred on it, mm."""
    return [(i - (n - 1) / 2.0) * s for i in range(n)]


def bars_on_lines(positions: list[float], lines: list[float], reach: float) -> list[int]:
    """How many bars lie within ``reach`` of each tie line, each bar counted once, for the line nearest it."""
    counts = [0] * len(lines)
    for p in positions:
        j = min(range(len(lines)), key=lambda k: abs(p - lines[k]))
        if abs(p - lines[j]) <= reach + 1e-6:
            counts[j] += 1
    return counts


@dataclass(frozen=True)
class Tie:
    """A tie of bottom bars between the piles of one row (the truss method; interpretation 161)."""

    at: float  # the row's position across the cap, mm
    t: float  # N
    bars: int  # bars within reach of the row
    need: float  # mm: the development the tie's stress needs beyond the pile's centre
    room: float  # mm available beyond the pile's centre, with the end bend and leg


@dataclass(frozen=True)
class Top:
    """Top bars across the whole width where piles in tension bend the cap upward at a column face (interpretation 191). The top
    layers mirror the bottom ones, bars along L the outer; one bar size for both."""

    dia: int
    d: float
    m: float  # kN m, hogging, at the lighter face
    mu_lim: float  # kN m
    as_flex: float  # mm2; inf where the section would need compression steel
    n: int
    s: float
    area: float
    v: float  # kN, the shear pulling down at d from that face
    tau: float
    tc: float
    need: float  # development needed beyond the face, mm
    room: float  # available there: the straight run inside the bottom bars' legs, the bend and the leg down, mm
    leg: float  # straight length of the leg down beyond its bend, mm

    def passes(self, spaced: Any) -> bool:
        return math.isfinite(self.as_flex) and spaced(self.s, self.d, self.dia) and self.tau <= self.tc + 1e-12 and self.need <= self.room + 1e-9


@dataclass(frozen=True)
class Direction:
    """The bars along L or along B: bending at the column faces, the truss ties, the bars, shear and development."""

    name: str
    d: float
    m: float  # kN m at the column face, the more heavily loaded side
    m_light: float  # kN m at the other face
    mu_lim: float  # kN m
    as_flex: float  # mm2; inf where the section would need compression steel
    xu: float
    as_min: float
    as_tie: float  # mm2: the ties' force over 0.87 f_y
    as_req: float
    n: int
    s: float
    area: float
    ties: tuple[Tie, ...]
    v_d: float  # kN, one-way shear at d from the face
    tau_d: float
    tc_d: float
    v_face: float  # kN at the face
    tau_face: float
    need: float  # development needed beyond the column face, mm
    room: float  # available there, mm
    leg: float  # straight length of the bent-up leg beyond its bend, mm
    top: Top | None = None  # top bars, where a face hogs


@dataclass(frozen=True)
class Side:
    """Side-face bars on the four faces of a cap deeper than 750 mm (Cl. 26.5.1.3; interpretation 192)."""

    t: float  # the web's thickness taken, mm
    need: float  # mm2 on each face
    dia: int
    per_face: int
    area: float  # mm2 on each face
    s: float  # spacing up the face, mm
    low: float  # the lowest and highest points they span between: the top of the bottom mats, the underside of the top cover or mats
    high: float


@dataclass(frozen=True)
class Trial:
    """Everything that depends on the depth and the bar size."""

    D: float
    dia: int
    d_l: float
    d_b: float
    dirs: dict[str, Direction]
    d_p: float  # the mean effective depth, for punching
    col_section: punching.Section | None
    col_inside: bool
    vp: float  # kN outside the column's perimeter
    tau_p_direct: float
    tau_p: float
    tau_p_allow: float
    ks: float
    tr_l: punching.Transfer | None
    tr_b: punching.Transfer | None
    pile: int  # the pile whose punching governs
    pile_r: float  # radius of its perimeter, mm
    pile_b0: float
    pile_tau: float
    pile_allow: float
    ld: float
    ld_col: float
    room_col: float
    ld_pile: float
    room_pile: float
    tie_strength_ok: bool
    ok_edge: bool
    ok_flexure: bool
    ok_spacing: bool
    ok_shear: bool
    ok_anchorage: bool

    @property
    def passes(self) -> bool:
        return self.ok_flexure and self.ok_spacing and self.ok_shear and self.ok_anchorage and self.tie_strength_ok and self.ok_edge


def hogging(sides: list[float]) -> float:
    """The hogging moment at a column face, kN m: the least of the faces' moments turned upward, where the piles beyond it pull the
    cap down more than they push it up (interpretation 191); nought where every face sags."""
    return max(0.0, -min(sides))


def side_face_bars(L: float, B: float, D: float, cover: float, dia: int, top_mats: float, mats: float | None = None) -> Side | None:
    """Cl. 26.5.1.3 (interpretation 192): 0.1 percent of the web's area, half on each face, the web's thickness taken as the
    cap's least side up to 500 mm; the bars between the bottom mats (2 dia, or ``mats``) and the top cover less the top mats'
    thickness, at most 300 mm apart;
    the bar of 10 to 16 mm that gives the least area, the smaller where two tie."""
    if D <= SIDE_DEPTH + 1e-9:
        return None
    t = min(SIDE_STRIP, L, B)
    need = 0.0005 * t * D
    low, high = cover + (2.0 * dia if mats is None else mats), D - cover - top_mats
    gaps = math.ceil((high - low) / SIDE_SPACING - 1e-9)
    best: Side | None = None
    for sd in SIDE_DIAMETERS:
        n = max(gaps - 1, math.ceil(need / bar_area(sd) - 1e-9), 1)
        if best is None or n * bar_area(sd) < best.area - 1e-9:
            best = Side(t, need, sd, n, n * bar_area(sd), (high - low) / (n + 1), low, high)
    return best


def effective_cover(inp: PileCapInput) -> float:
    if inp.clear_cover_mm is not None:
        return inp.clear_cover_mm
    return max(inp.embedment_mm, PILE_CAP_COVER, FOOTING_MIN_COVER, is456.nominal_cover(inp.exposure))


def trial(inp: PileCapInput, lay: Layout, D: float, dia: int, cover: float, ru: list[float]) -> Trial:
    fck, fy = float(inp.fck), float(inp.fy)
    bc, dc, dp = inp.column_width_mm, inp.column_depth_mm, inp.pile_dia_mm
    L, B = lay.L, lay.B
    a1 = bar_area(dia)
    r_b = bend_radius(dia, fy)
    ld = is456.development_length(dia, fck, fy)
    d_l, d_b = D - cover - dia / 2.0, D - cover - 1.5 * dia
    # per direction of the bars: the piles' coordinates along and across them, the column's half size and full size, the cap's
    # length along the bars and width across them, the effective depth, the height of the layer's underside above the cover
    spec = {"L": (lay.xs, lay.ys, dc / 2.0, dc, L, B, d_l, 0.0), "B": (lay.ys, lay.xs, bc / 2.0, bc, B, L, d_b, float(dia))}
    dirs: dict[str, Direction] = {}
    hog: dict[str, float] = {}
    for name, (along, across, c, col, length, width, d, under) in spec.items():
        # Cl. 34.2.3.1, 34.2.3.2: the moment at the column face of the piles' reactions beyond it, at their centres
        sides = [sum(r * (sg * u - c) for r, u in zip(ru, along, strict=True) if sg * u > c) / 1e3 for sg in (1.0, -1.0)]
        m, m_light = max(sides), min(sides)
        mu_lim = is456.limiting_moment(fck, fy, width, d) / 1e6
        if m > mu_lim:
            as_flex, xu = math.inf, math.nan
        elif m > 0:
            fd = is456.design_rectangular(m * 1e6, fck, fy, width, d, 0)
            as_flex, xu = fd.ast_req, fd.xu
        else:
            as_flex, xu = 0.0, 0.0
        as_min = sl.min_steel(width, D, fy)  # Cl. 26.5.2.1, of the gross section
        # the truss method on two and four piles: a tie along each row of piles, T = R (|u| - a/4) / d, the largest of the row; a
        # strut only to a pile in compression beyond a quarter of the column (a pile in tension on the column's line makes no tie)
        rows: dict[float, float] = {}
        if lay.truss:
            for r, u, v in zip(ru, along, across, strict=True):
                if r > 0 and abs(u) > col / 4.0:
                    rows[round(v, 6)] = max(rows.get(round(v, 6), 0.0), r * 1e3 * (abs(u) - col / 4.0) / d)
        lines = sorted(rows)
        as_tie = sum(rows.values()) / (0.87 * fy)
        as_req = max(as_flex, as_min, as_tie)
        s_max = sl.max_spacing_main(d)
        if math.isfinite(as_req):
            s, n, area = bars_across(as_req, width, dia, s_max, cover)
            usable = width - 2.0 * cover - dia
            counts = bars_on_lines(bar_positions(n, s), lines, TIE_REACH * dp) if lines else []
            while lines and any(k * a1 * 0.87 * fy < rows[v] - 1e-6 for k, v in zip(counts, lines, strict=True)) and s > PRACTICAL_MIN_SPACING / 2:
                n += 1
                s = math.floor(usable / (n - 1) / 10.0 + 1e-9) * 10.0
                area = n * a1
                counts = bars_on_lines(bar_positions(n, s), lines, TIE_REACH * dp)
        else:
            s, n, area, counts = math.nan, 0, math.nan, [0] * len(lines)
        # the bars are bent up at both ends to the top of the cap: the straight run to where the bend starts, r + phi inside the
        # bar's outer face, the bend's 8 diameters (Cl. 26.2.2.1(b)) and the leg's straight length beyond the bend
        leg = D - 2.0 * cover - under - (r_b + dia)

        def room(straight: float, leg: float = leg) -> float:
            return straight - (r_b + dia) + BEND_90_VALUE * dia + leg

        need = ld * min(as_flex / area, 1.0) if area and math.isfinite(as_flex) and math.isfinite(area) else ld
        room_face = room((length - col) / 2.0 - cover)
        room_tie = room(length / 2.0 - max(abs(u) for u in along) - cover)
        ties = tuple(Tie(v, rows[v], k, ld * min(rows[v] / (0.87 * fy * k * a1), 1.0) if k else math.inf, room_tie)
                     for v, k in zip(lines, counts, strict=True))
        # one-way shear at d from the faces (Cl. 34.2.4.1(a)) and at the faces, the piles' reactions shared by Cl. 34.2.4.2
        v_d = max(sum(r * share(sg * u - (c + d), dp) for r, u in zip(ru, along, strict=True)) for sg in (1.0, -1.0))
        v_face = max(sum(r * share(sg * u - c, dp) for r, u in zip(ru, along, strict=True)) for sg in (1.0, -1.0))
        tc = is456.tau_c(fck, 100.0 * area / (width * d)) if math.isfinite(area) else math.nan
        hog[name] = hogging(sides)
        dirs[name] = Direction(name, d, m, m_light, mu_lim, as_flex, xu, as_min, as_tie, as_req, n, s, area, ties, max(v_d, 0.0),
                               max(v_d, 0.0) * 1e3 / (width * d), tc, max(v_face, 0.0), max(v_face, 0.0) * 1e3 / (width * d), need, room_face, leg)

    def spaced(s: float, d: float, bar: int) -> bool:
        return s >= PRACTICAL_MIN_SPACING - 1e-9 and s - bar >= is456.min_clear_bar_spacing_horizontal(bar, inp.max_aggregate_mm) - 1e-9 and \
            s <= sl.max_spacing_main(d) + 1e-9

    # top bars where a face hogs (interpretation 191): designed for that moment across the whole width (the bottom bars give the
    # least steel of Cl. 26.5.2.1), at most s_max apart; the top layers mirroring the bottom ones, bars along L the outer; inside
    # the bottom bars' legs and bent down at both ends to the bottom mats; the shear pulling down at d from that face against
    # tau_c of the top bars. One bar size for both, the smallest that passes (or the bar entered)
    if any(v > 0 for v in hog.values()):
        chosen: dict[str, Top] = {}
        for td in ([inp.bar_dia_mm] if inp.bar_dia_mm else list(CAP_BAR_DIAMETERS)):
            r_t, ld_t = bend_radius(td, fy), is456.development_length(td, fck, fy)
            trial_tops: dict[str, Top] = {}
            for name, (along, _across, c, col, length, width, _d, _under) in spec.items():
                if hog[name] <= 0:
                    continue
                under_t = 0.0 if name == "L" else float(td)
                d_t = D - cover - td / 2.0 - under_t
                mu_t = is456.limiting_moment(fck, fy, width, d_t) / 1e6
                if hog[name] > mu_t:
                    as_t, s_t, n_t, area_t = math.inf, math.nan, 0, math.nan
                else:
                    as_t = is456.design_rectangular(hog[name] * 1e6, fck, fy, width, d_t, 0).ast_req
                    s_t, n_t, area_t = bars_across(as_t, width, td, sl.max_spacing_main(d_t), cover)
                leg_t = D - 2.0 * cover - 2.0 * dia - under_t - (r_t + td)
                room_t = (length - col) / 2.0 - cover - dia - (r_t + td) + BEND_90_VALUE * td + leg_t
                need_t = ld_t * min(as_t / area_t, 1.0) if math.isfinite(as_t) else ld_t
                v_t = max(0.0, -min(sum(r * share(sg * u - (c + d_t), dp) for r, u in zip(ru, along, strict=True)) for sg in (1.0, -1.0)))
                tc_t = is456.tau_c(fck, 100.0 * area_t / (width * d_t)) if math.isfinite(area_t) else math.nan
                trial_tops[name] = Top(td, d_t, hog[name], mu_t, as_t, n_t, s_t, area_t, v_t, v_t * 1e3 / (width * d_t), tc_t, need_t, room_t, leg_t)
            if not chosen or all(tp.passes(spaced) for tp in trial_tops.values()):
                chosen = trial_tops
            if all(tp.passes(spaced) for tp in trial_tops.values()):
                break
        dirs = {name: replace(dr, top=chosen.get(name)) for name, dr in dirs.items()}

    # punching round the column at d/2 from its faces (Cl. 31.6.1), on the mean effective depth; the piles beyond the perimeter
    # by Cl. 34.2.4.2, on their distance beyond it; a perimeter beyond the cap's edges is cut there (interpretation 163)
    d_p = (d_l + d_b) / 2.0
    hx, hy = (dc + d_p) / 2.0, (bc + d_p) / 2.0
    half_l, half_b = L / 2.0, B / 2.0
    pieces: list[punching.Piece] = []
    if hx < half_l - 1e-9:
        y0, y1 = max(-hy, -half_b), min(hy, half_b)
        pieces += [punching.Piece(hx, y0, hx, y1), punching.Piece(-hx, y1, -hx, y0)]
    if hy < half_b - 1e-9:
        x0, x1 = max(-hx, -half_l), min(hx, half_l)
        pieces += [punching.Piece(x1, hy, x0, hy), punching.Piece(x0, -hy, x1, -hy)]
    inside = hx < half_l - 1e-9 and hy < half_b - 1e-9
    ks = min(0.5 + min(bc, dc) / max(bc, dc), 1.0)
    allow = ks * 0.25 * math.sqrt(fck)
    vp = max(sum(r * share(beyond_rectangle(x, y, hx, hy), dp) for r, x, y in zip(ru, lay.xs, lay.ys, strict=True)), 0.0)
    section = punching.Section(tuple(pieces), d_p) if pieces else None
    tr_l = tr_b = None
    tau_direct = tau_p = 0.0
    if section is not None:
        # Cl. 31.3.3, 31.6.2.2 (interpretation 133): the share of each factored column moment carried by shear on a closed perimeter
        m_ul = inp.load_factor * inp.m_l_service_knm * 1e6 if inside else 0.0
        m_ub = inp.load_factor * inp.m_b_service_knm * 1e6 if inside else 0.0
        tau_p, tr_l, tr_b = punching.stress(section, vp * 1e3, m_ul, m_ub)
        tau_direct = vp * 1e3 / section.area
    # punching round each pile at d/2 from its face, on the arc within the cap; k_s = 1 for a round pile
    r_p = (dp + d_p) / 2.0
    pile_allow = 0.25 * math.sqrt(fck)
    best = (0, 0.0, -math.inf)
    for i, (r, x, y) in enumerate(zip(ru, lay.xs, lay.ys, strict=True)):
        b0 = arc_within(x, y, r_p, half_l, half_b)
        tau = r * 1e3 / (b0 * d_p) if b0 > 0 else math.inf
        if tau > best[2]:
            best = (i, b0, tau)
    # the column's bars developed in compression above the bottom mats (Cl. 26.2.1, 26.2.1.1), the piles' in tension above
    # the pile heads, below the top cover (IS 2911: the cap deep enough to anchor both)
    ld_col = is456.development_length(inp.column_bar_dia_mm, fck, fy, compression=True)
    room_col = D - cover - 2.0 * dia
    ld_pile = is456.development_length(inp.pile_bar_dia_mm, fck, fy)
    room_pile = D - inp.embedment_mm - cover

    tops = [dr.top for dr in dirs.values() if dr.top is not None]
    ok_flexure = all(math.isfinite(dr.as_flex) for dr in dirs.values()) and all(math.isfinite(tp.as_flex) for tp in tops)
    ok_spacing = ok_flexure and all(spaced(dr.s, dr.d, dia) for dr in dirs.values()) and all(spaced(tp.s, tp.d, tp.dia) for tp in tops)
    tie_strength_ok = all(t.bars * a1 * 0.87 * fy >= t.t - 1e-6 for dr in dirs.values() for t in dr.ties)
    tc_max = is456.tau_c_max(fck)
    ok_shear = ok_flexure and all(dr.tau_d <= dr.tc_d + 1e-12 and dr.tau_face <= tc_max + 1e-12 for dr in dirs.values()) and \
        all(tp.tau <= tp.tc + 1e-12 for tp in tops) and tau_p <= allow + 1e-12 and best[2] <= pile_allow + 1e-12
    ok_anchorage = ok_flexure and all(dr.need <= dr.room + 1e-9 and all(t.need <= t.room + 1e-9 for t in dr.ties) for dr in dirs.values()) and \
        all(tp.need <= tp.room + 1e-9 for tp in tops) and ld_col <= room_col + 1e-9 and ld_pile <= room_pile + 1e-9
    return Trial(D, dia, d_l, d_b, dirs, d_p, section, inside, vp, tau_direct, tau_p, allow, ks, tr_l, tr_b, best[0], r_p, best[1], best[2], pile_allow,
                 ld, ld_col, room_col, ld_pile, room_pile, tie_strength_ok, D - inp.embedment_mm >= EDGE_ABOVE_PILES - 1e-9, ok_flexure, ok_spacing, ok_shear, ok_anchorage)


def least_depth(inp: PileCapInput) -> float:
    """Cl. 34.1.2: 300 mm above the pile tops, in 50 mm steps."""
    return math.ceil((inp.embedment_mm + EDGE_ABOVE_PILES) / STEP - 1e-9) * STEP


def select_section(inp: PileCapInput, lay: Layout, cover: float, ru: list[float]) -> tuple[Any, Any]:
    """The least depth in 50 mm steps, then the smallest bar, that passes; an entered depth is checked as it is: the smallest bar
    that passes, or else (as the second value) the first that needs no compression steel and whose bars fit, to report. Three
    piles in a triangle are tried by their own trial (interpretation 206)."""
    if lay.key == "triangle":
        from app.modules.structural.domain import pile_cap_triangle as tri

        run: Any = tri.trial
    else:
        run = trial
    dias = [inp.bar_dia_mm] if inp.bar_dia_mm else list(CAP_BAR_DIAMETERS)
    if inp.depth_mm:
        report = None
        for dia in dias:
            t = run(inp, lay, float(inp.depth_mm), dia, cover, ru)
            if t.passes:
                return t, None
            if report is None and t.ok_flexure and t.ok_spacing:
                report = t
        return None, report
    D = least_depth(inp)
    while D <= MAX_DEPTH + 1e-9:
        for dia in dias:
            t = run(inp, lay, D, dia, cover, ru)
            if t.passes:
                return t, None
        D += STEP
    return None, None


def own_weight(inp: PileCapInput, lay: Layout, D: float) -> float:
    """IS 875 (Part 1): the cap's own weight, kN."""
    return inp.unit_weight_kn_m3 * lay.area * D * 1e-9


def _carries(inp: PileCapInput, rs: list[float]) -> bool:
    return max(rs) <= inp.safe_load_kn + 1e-9 and min(rs) >= -inp.uplift_kn - 1e-9


def design_pile_cap(inp: PileCapInput) -> dict[str, Any]:
    from app.modules.structural.domain import pile_cap_detailing

    sheet = CalcSheet()
    fck, fy = float(inp.fck), float(inp.fy)
    bc, dc, dp = inp.column_width_mm, inp.column_depth_mm, inp.pile_dia_mm
    cover = effective_cover(inp)
    gf = inp.load_factor

    sheet.section("1. Materials and durability")
    sheet.step("Input", "Concrete grade and steel", "f_ck, f_y", "", f"M{inp.fck}, Fe {inp.fy}", "")
    sheet.check("grade", f"{REF}, Table 5", f"Minimum grade for {inp.exposure.replace('_', ' ')} exposure",
                "f_ck", fck, ">=", "f_ck,min", is456.min_grade(inp.exposure), "N/mm2", 0, ratio=False)
    sheet.step(PILES if inp.clear_cover_mm is None else "Input", "Clear cover to the cap's bars: the pile heads' embedment, so that the bottom bars "
               "pass above them, and not less than 60 mm, 50 mm for footings or Table 16 (interpretation 165)", "c", "", cover, "mm", 0)
    sheet.check("cover", f"{REF}, Cl. 26.4.2.2", "Cover in a footing, and not less than Table 16", "c", cover, ">=", "c_min",
                max(FOOTING_MIN_COVER, is456.nominal_cover(inp.exposure)), "mm", 0, ratio=False)
    sheet.check("cover_piles", PILES, "Clear cover to the cap's main bars, not less than 60 mm, and the bottom bars above the pile heads",
                "c", cover, ">=", "max(60, e_p)", max(PILE_CAP_COVER, inp.embedment_mm), "mm", 0, ratio=False)

    # ------------------------------------------------------------------ the piles
    sheet.section("2. Piles and plan")
    s_code = SPACING_FACTOR[inp.pile_action] * dp
    action = "friction" if inp.pile_action == "friction" else "end bearing"
    if inp.pile_spacing_mm is None:
        sheet.step(PILES, f"Spacing: the least for piles in {action}, {SPACING_FACTOR[inp.pile_action]:g} diameters, up to a 50 mm step", "s",
                   f"{SPACING_FACTOR[inp.pile_action]:g} x {_n(dp, 0)} = {_n(s_code, 0)}", default_spacing(inp), "mm", 0)
    else:
        sheet.step("Input", "Pile spacing, centre to centre", "s", "", inp.pile_spacing_mm, "mm", 0)
    keys = AUTO_ORDER if inp.layout == "auto" else (inp.layout,)
    chosen: tuple[Layout, Trial | None, Trial | None, list[float], list[float], float] | None = None
    fallback = None
    sections = 0  # layouts for which a section was found
    for key in keys:
        lay = make_layout(inp, key)
        if inp.m_b_service_knm and lay.sum_y2 == 0:
            if inp.layout != "auto":
                return _stopped(sheet, "Piles in a row along L cannot resist a moment in the plane of B: choose a layout with piles across B.")
            continue
        ru = [gf * r for r in reactions(lay, inp.p_service_kn, inp.m_l_service_knm, inp.m_b_service_knm)]
        if key == "triangle" and min(ru) < 0:
            from app.modules.structural.domain import pile_cap_triangle as tri

            if inp.layout != "auto":
                return _stopped(sheet, tri.TENSION)
            continue
        t, report = select_section(inp, lay, cover, ru)
        got = t or report
        if got is None:
            if inp.layout != "auto":
                return _stopped(sheet, _no_section(inp))
            continue
        sections += 1
        w = own_weight(inp, lay, got.D)
        rs = reactions(lay, inp.p_service_kn + w, inp.m_l_service_knm, inp.m_b_service_knm)
        entry = (lay, t, report, ru, rs, w)
        if inp.layout != "auto" or (t is not None and _carries(inp, rs)):
            chosen = entry
            break
        if fallback is None and _carries(inp, rs):
            fallback = entry
    if chosen is None:
        chosen = fallback
    if chosen is None and not sections:
        return _stopped(sheet, _no_section(inp))
    if chosen is None:
        return _stopped(sheet, "No layout up to 16 piles carries the load with a cap that passes: check the loads and the safe load on a pile, "
                               "or use larger piles.")
    lay, t_ok, report, ru, rs, w = chosen
    t = t_ok or report
    assert t is not None
    L, B, D = lay.L, lay.B, t.D
    if inp.layout == "auto":
        sheet.step("Selected", "Layout: the fewest piles, tried in the order 2, 3 (a triangle), 4, 5, 6, 9, 12, 16, whose piles carry the service "
                   "loads and whose cap passes", "n", lay.label(), lay.n, "", 0)
    else:
        sheet.step("Input", f"Layout: {lay.label()}", "n", "", lay.n, "", 0)
    sheet.check("spacing_piles", PILES, f"Least spacing of the piles, centre to centre, for piles in {action}", "s_min", lay.least_spacing, ">=",
                f"{SPACING_FACTOR[inp.pile_action]:g} D_p", s_code, "mm", 0, ratio=False)
    sheet.check("overhang", PILES, "Overhang of the cap beyond the outer piles' faces, normally 100 to 150 mm", "e", inp.overhang_mm, ">=", "e_min",
                MIN_OVERHANG, "mm", 0, ratio=False)
    sheet.check("embedment", PILES, "Pile heads embedded in the cap", "e_p", inp.embedment_mm, ">=", "e_p,min", MIN_EMBEDMENT, "mm", 0, ratio=False)
    ext_x, ext_y = max(lay.xs) - min(lay.xs), max(lay.ys) - min(lay.ys)
    if lay.outline is not None:
        from app.modules.structural.domain import pile_cap_triangle as tri

        tri.plan_step(sheet, inp, lay)
    else:
        sheet.step("Geometry", f"Plan: the piles' extent, one diameter and the overhang each side, and not less than the column and {COLUMN_MARGIN:.0f} mm "
                   "each side (interpretation 160)", "L = max(x_ext + D_p + 2 e, D_c + 200), B = max(y_ext + D_p + 2 e, b_c + 200)",
                   f"x_ext = {_n(ext_x, 0)}, y_ext = {_n(ext_y, 0)}", f"{_n(L, 0)} x {_n(B, 0)}", "mm")

    # ------------------------------------------------------------------ pile loads
    sheet.section("3. Loads on the piles")
    sx2, sy2 = lay.sum_x2, lay.sum_y2
    if lay.outline is not None:
        sheet.step("IS 875 (Part 1):1987", "Own weight of the cap", "W = gamma A D",
                   f"{_n(inp.unit_weight_kn_m3, 0)} x {_n(lay.area / 1e6, 3)} x {_n(D / 1000, 3)}", w, "kN", 1)
    else:
        sheet.step("IS 875 (Part 1):1987", "Own weight of the cap",
                   "W = gamma L B D", f"{_n(inp.unit_weight_kn_m3, 0)} x {_n(L / 1000, 3)} x {_n(B / 1000, 3)} x {_n(D / 1000, 3)}", w, "kN", 1)
    sheet.step("Statics", "Rigid cap (interpretation 160): the service load on each pile", "R_i = (P + W)/n + M_L x_i / sum x^2 + M_B y_i / sum y^2",
               f"sum x^2 = {_n(sx2 / 1e6, 3)} m2, sum y^2 = {_n(sy2 / 1e6, 3)} m2", f"{_n(max(rs), 1)}, {_n(min(rs), 1)}", "kN")
    sheet.check("pile_load", PILES, "Largest load on a pile within its safe load", "R_max", max(rs), "<=", "Q_safe", inp.safe_load_kn, "kN", 1)
    if inp.uplift_kn:
        sheet.check("uplift", PILES, "Least load on a pile: any tension within its safe uplift", "R_min", min(rs), ">=", "-Q_up", -inp.uplift_kn, "kN", 1,
                    ratio=False)
    else:
        sheet.check("uplift", PILES, "No pile in tension", "R_min", min(rs), ">=", "0", 0.0, "kN", 1, ratio=False)
    sheet.step(f"{REF}, Table 18", "Factored reactions from the column's load and moments only, the cap's own weight bearing on the piles directly",
               "R_u,i = gamma_f (P/n + M_L x_i / sum x^2 + M_B y_i / sum y^2)", f"gamma_f = {_n(gf)}", f"{_n(max(ru), 1)}, {_n(min(ru), 1)}", "kN")
    if lay.outline is not None:
        return tri.finish(sheet, inp, lay, t, ru, rs, w, cover, t_ok)

    # ------------------------------------------------------------------ bending and ties
    sheet.section("4. Bending at the column faces" + (" and the truss" if lay.truss else ""))
    sheet.step("Selected" if not inp.depth_mm else "Input",
               "Depth: the least in 50 mm steps from 300 mm above the pile tops that passes every check, then the smallest bar (interpretation 164)"
               if not inp.depth_mm else "Depth", "D", "", D, "mm", 0)
    sheet.check("edge", f"{REF}, Cl. 34.1.2", "Thickness above the tops of the piles", "D - e_p", D - inp.embedment_mm, ">=", "300", EDGE_ABOVE_PILES, "mm", 0,
                ratio=False)
    sheet.step("Geometry", f"Effective depths with T{t.dia}: bars along L (lower layer), bars along B (upper)", "d_L, d_B",
               f"{_n(D, 0)} - {_n(cover, 0)} - {t.dia}/2; d_L - {t.dia}", f"{_n(t.d_l, 1)}, {_n(t.d_b, 1)}", "mm")
    pct = "0.15" if fy <= 250 else "0.12"
    for name, x, col in (("L", "x", "D_c"), ("B", "y", "b_c")):
        dr = t.dirs[name]
        width = B if name == "L" else L
        sheet.step(f"{REF}, Cl. 34.2.3.1, 34.2.3.2(a)", f"Bars along {name}: moment at the column face, of the reactions of the piles beyond it, "
                   f"at their centres, on the more heavily loaded side", f"M_{name} = sum R_u,i (|{x}_i| - {col}/2)", f"{col}/2 = {_n(col_half(inp, name), 0)}",
                   dr.m, "kN m", 2)
        sheet.check(f"mulim_{name}", f"{REF}, Annex G-1.1(c)", f"Bars along {name}: no compression steel needed", "M", dr.m, "<=", "M_u,lim", dr.mu_lim,
                    "kN m", 2)
        sheet.step(f"{REF}, Annex G-1.1(b)", f"Bars along {name}: steel for the moment, width {_n(width, 0)}", "A_s", f"d = {_n(dr.d, 1)}", dr.as_flex,
                   "mm2", 0)
        if dr.ties:
            for tie in dr.ties:
                sheet.step("Interpretation 161", f"Bars along {name}: the tie of the row of piles at {'y' if name == 'L' else 'x'} = {_n(tie.at, 0)}, "
                           "the strut from a quarter of the column to each pile", f"T = R_u (|{x}_i| - {col}/4) / d",
                           f"the larger of the row's piles, d = {_n(dr.d, 1)}", tie.t / 1e3, "kN", 1)
            sheet.step("Interpretation 161", f"Bars along {name}: steel for the ties", "A_s,tie = sum T / (0.87 f_y)", "", dr.as_tie, "mm2", 0)
        sheet.step(f"{REF}, Cl. 26.5.2.1", f"Bars along {name}: steel required, the larger of bending{', the ties' if dr.ties else ''} and {pct} percent "
                   f"of {_n(width, 0)} x {_n(D, 0)}", "A_s,req", "", dr.as_req, "mm2", 0)
    hogs = [dr for dr in t.dirs.values() if dr.top is not None]
    if (inp.m_l_service_knm or inp.m_b_service_knm) and not hogs:
        least = min(t.dirs.values(), key=lambda dr: dr.m_light)
        sheet.step(f"{REF}, Cl. 34.2.3.1", f"Bending at the column face on the lighter side, sagging, so no top bars are needed (least: bars along "
                   f"{least.name})", f"M_{least.name},light", "", least.m_light, "kN m", 2)
    for dr in hogs:
        tp = dr.top
        assert tp is not None
        x, col = ("x", "D_c") if dr.name == "L" else ("y", "b_c")
        width = B if dr.name == "L" else L
        sheet.step(f"{REF}, Cl. 34.2.3.1, 34.2.3.2(a)", f"Top bars along {dr.name}: the moment at the lighter column face, where the piles beyond it "
                   "pull the cap down more than they push it up, of the same factored reactions (interpretation 191)",
                   f"M_{dr.name},top = -sum R_u,i (|{x}_i| - {col}/2)", f"R_u,min = {_n(min(ru), 1)} kN", tp.m, "kN m", 2)
        sheet.check(f"mulim_top_{dr.name}", f"{REF}, Annex G-1.1(c)", f"Top bars along {dr.name}: no compression steel needed", "M_top", tp.m, "<=",
                    "M_u,lim", tp.mu_lim, "kN m", 2)
        sheet.step(f"{REF}, Annex G-1.1(b), Cl. 26.5.2.1", f"Top bars along {dr.name}: steel for the moment, width {_n(width, 0)}, the top layers "
                   f"mirroring the bottom ones, T{tp.dia}; the bottom bars give the least steel for slabs", "A_s,top", f"d = {_n(tp.d, 1)}", tp.as_flex,
                   "mm2", 0)

    sheet.section("5. Reinforcement")
    for name in ("L", "B"):
        dr = t.dirs[name]
        sheet.step("Selected", f"Bars along {name}, uniform across the cap: {dr.n} T{t.dia} at {dr.s:.0f}, bent up at both ends to the top", "A_s,prov", "",
                   dr.area, "mm2", 0)
        sheet.check(f"as_{name.lower()}", f"{REF}, Cl. 34.3.1(a)", f"Bars along {name}: steel provided", "A_s,req", dr.as_req, "<=", "A_s,prov", dr.area,
                    "mm2", 0)
        for k, tie in enumerate(dr.ties):
            sheet.check(f"tie_{name}" + (f"_{k + 1}" if len(dr.ties) > 1 else ""), "Interpretation 161",
                        f"Bars along {name}: the tie at {'x' if name == 'B' else 'y'} = {_n(tie.at, 0)}, the {tie.bars} bars within 1.5 D_p of its piles",
                        "T", tie.t / 1e3, "<=", "0.87 f_y n A_phi", 0.87 * fy * tie.bars * bar_area(t.dia) / 1e3, "kN", 1)
    for dr in hogs:
        tp = dr.top
        assert tp is not None
        sheet.step("Selected", f"Top bars along {dr.name}, uniform across the cap: {tp.n} T{tp.dia} at {tp.s:.0f}, inside the bottom bars' legs and bent "
                   "down at both ends to the bottom mats", "A_s,top,prov", "", tp.area, "mm2", 0)
        sheet.check(f"as_top_{dr.name.lower()}", f"{REF}, Cl. 34.3.1(a)", f"Top bars along {dr.name}: steel provided", "A_s,top", tp.as_flex, "<=",
                    "A_s,top,prov", tp.area, "mm2", 0)
    s_dr = max(t.dirs.values(), key=lambda dr: dr.s / sl.max_spacing_main(dr.d))
    sheet.check("spacing", f"{REF}, Cl. 26.3.3(b)", "Spacing of bars", "s", s_dr.s, "<=", "s_max", sl.max_spacing_main(s_dr.d), "mm", 0)
    if hogs:
        h_tp = max((dr.top for dr in hogs if dr.top is not None), key=lambda tp: tp.s / sl.max_spacing_main(tp.d))
        sheet.check("spacing_top", f"{REF}, Cl. 26.3.3(b)", "Spacing of the top bars", "s_top", h_tp.s, "<=", "s_max", sl.max_spacing_main(h_tp.d), "mm", 0)
    tl, tb = t.dirs["L"].top, t.dirs["B"].top
    top_mats = 2.0 * tb.dia if tb is not None else tl.dia if tl is not None else 0.0
    side = side_face_bars(L, B, D, cover, t.dia, top_mats)
    if side is None:
        sheet.step(f"{REF}, Cl. 26.5.1.3", f"Side-face bars: none, the cap being not more than {SIDE_DEPTH:.0f} mm deep", "D", "", D, "mm", 0)
    else:
        sheet.step(f"{REF}, Cl. 26.5.1.3", f"Side-face bars, the cap being deeper than {SIDE_DEPTH:.0f} mm: 0.1 percent of the web's area, half on each "
                   f"face, the web's thickness taken as the cap's least side up to {SIDE_STRIP:.0f} mm (interpretation 192)", "A_s,side = 0.0005 t D",
                   f"t = min({SIDE_STRIP:.0f}, L, B) = {_n(side.t, 0)}", side.need, "mm2", 0)
        sheet.step("Selected", f"Side-face bars: {side.per_face} T{side.dia} on each of the four faces, spaced {side.s:.0f} up the face from the bottom "
                   "mats to the top " + ("mats" if top_mats else "cover"), "A_s,side,prov", "", side.area, "mm2", 0)
        sheet.check("side_area", f"{REF}, Cl. 26.5.1.3", "Side-face bars on each face", "A_s,side", side.need, "<=", "A_s,side,prov", side.area, "mm2", 0)
        sheet.check("side_spacing", f"{REF}, Cl. 26.5.1.3", "Spacing of the side-face bars, not more than 300 mm or the web's thickness", "s_side", side.s,
                    "<=", "300", SIDE_SPACING, "mm", 0)

    sheet.section("6. Shear")
    tc_max = is456.tau_c_max(fck)
    for name, x, col in (("L", "x", "D_c"), ("B", "y", "b_c")):
        dr = t.dirs[name]
        width = B if name == "L" else L
        sheet.step(f"{REF}, Cl. 34.2.4.1(a), 34.2.4.2", f"One-way shear for bars along {name}, at d from the column face: the piles' reactions, all of a pile "
                   "whose centre is D_p/2 or more beyond the section and none of one D_p/2 or more within, straight-line between",
                   f"V_{name} = sum R_u,i k_i", f"section at {x} = {col}/2 + d = {_n(col_half(inp, name) + dr.d, 0)}", dr.v_d, "kN", 1)
        sheet.check(f"shear_{name}", f"{REF}, Cl. 34.2.4.1(a), Table 19", f"One-way shear, bars along {name}", "tau_v", dr.tau_d, "<=", "tau_c", dr.tc_d,
                    "N/mm2", 3)
        sheet.step(f"{REF}, Cl. 34.2.4.2", f"Shear at the column face for bars along {name}, the piles shared the same way", f"V_{name},face", "",
                   dr.v_face, "kN", 1)
        sheet.check(f"shear_face_{name}", f"{REF}, Cl. 40.2.3, Table 20", f"Shear at the column face within the most any section may carry "
                    f"(interpretation 162), bars along {name}", "tau_v,face", dr.tau_face, "<=", "tau_c,max", tc_max, "N/mm2", 3)
        if dr.top is not None:
            sheet.step(f"{REF}, Cl. 34.2.4.1(a), 34.2.4.2", f"One-way shear on the lighter side for bars along {name}, at d from the column face: the "
                       "piles beyond it pulling the cap down, shared the same way (interpretation 191)", f"V_{name},top = -sum R_u,i k_i", "",
                       dr.top.v, "kN", 1)
            sheet.check(f"shear_top_{name}", f"{REF}, Cl. 34.2.4.1(a), Table 19", f"One-way shear on the lighter side, bars along {name}, tau_c of the "
                        "top bars", "tau_v", dr.top.tau, "<=", "tau_c", dr.top.tc, "N/mm2", 3)
    if t.col_section is not None:
        sheet.step(f"{REF}, Cl. 31.6.1", "Punching: perimeter at d/2 from the column faces" + ("" if t.col_inside else ", cut at the cap's edges"),
                   "b_0", f"d = {_n(t.d_p, 1)}", t.col_section.length, "mm", 0)
        sheet.step(f"{REF}, Cl. 31.6.1, 34.2.4.2", "Punching load: the reactions of the piles beyond the perimeter, shared on their distance beyond it "
                   "(interpretation 163)", "V_p = sum R_u,i k_i", "", t.vp, "kN", 1)
        moments = [(name, tr) for name, tr in (("L", t.tr_l), ("B", t.tr_b)) if tr is not None and tr.m]
        if moments:
            sheet.step(f"{REF}, Cl. 31.6.2.2", "Punching stress of the load", "tau_V = V_p / (b_0 d)", "", t.tau_p_direct, "N/mm2", 3)
            for name, tr in moments:
                sheet.step(f"{REF}, Cl. 31.3.3, 31.6.2.2", f"Column moment in the plane of {name}: the share carried by shear on the perimeter, "
                           "varying linearly (interpretation 133)", f"tau_M,{name} = gamma_v M_u (a_1/2) / J_c",
                           f"gamma_v = {_n(tr.gamma, 3)}, J_c = {_n(tr.j / 1e9, 3)} x 10^9 mm4", tr.tau, "N/mm2", 3)
        sheet.step(f"{REF}, Cl. 31.6.3.1", "Allowable punching stress", "k_s 0.25 sqrt(f_ck), k_s = 0.5 + beta_c <= 1",
                   f"beta_c = {_n(min(bc, dc) / max(bc, dc), 3)}", t.tau_p_allow, "N/mm2", 3)
        sheet.check("punching", f"{REF}, Cl. 31.6.2.2, 31.6.3" if moments else f"{REF}, Cl. 31.6.3", "Punching shear round the column", "tau_v", t.tau_p,
                    "<=", "k_s tau_c", t.tau_p_allow, "N/mm2", 3)
    else:
        sheet.flag("info", "The punching perimeter round the column lies beyond the cap's edges: one-way shear governs.", f"{REF}, Cl. 31.6.1")
    px, py = lay.xs[t.pile], lay.ys[t.pile]
    sheet.step(f"{REF}, Cl. 31.6.1", f"Punching round pile P{t.pile + 1} at ({_n(px, 0)}, {_n(py, 0)}), the most heavily stressed: the circle at d/2 from "
               "its face, the arc within the cap (interpretation 163)", "b_0", f"radius (D_p + d)/2 = {_n(t.pile_r, 1)}", t.pile_b0, "mm", 0)
    sheet.check("punching_pile", f"{REF}, Cl. 31.6.3.1", f"Punching shear round pile P{t.pile + 1}, k_s = 1 for a round pile", "tau_v = R_u / (b_0 d)",
                t.pile_tau, "<=", "0.25 sqrt(f_ck)", t.pile_allow, "N/mm2", 3)

    sheet.section("7. Development of the bars")
    sheet.step(f"{REF}, Cl. 26.2.1", f"Development length of T{t.dia}", "L_d", "", t.ld, "mm", 0)
    r_b = bend_radius(t.dia, fy)
    for name in ("L", "B"):
        dr = t.dirs[name]
        sheet.check(f"anchorage_{name}", f"{REF}, Cl. 34.2.4.3, 26.2.2.1(b)", f"Bars along {name} developed beyond the column face for the stress they carry "
                    "there: the straight run, the bend's 8 diameters and the leg beyond it (interpretation 164)", "L_d A_s / A_s,prov", dr.need, "<=",
                    "a - c - (r + phi) + 8 phi + leg", dr.room, "mm", 0)
        for k, tie in enumerate(dr.ties):
            sheet.check(f"anchorage_tie_{name}" + (f"_{k + 1}" if len(dr.ties) > 1 else ""), f"{REF}, Cl. 26.2.1, 26.2.2.1(b)",
                        f"Bars along {name}: the tie developed beyond the centre of its outer pile (interpretation 161)", "L_d T / (0.87 f_y n A_phi)",
                        tie.need, "<=", "e + D_p/2 - c - (r + phi) + 8 phi + leg", tie.room, "mm", 0)
    for dr in hogs:
        tp = dr.top
        assert tp is not None
        sheet.check(f"anchorage_top_{dr.name}", f"{REF}, Cl. 34.2.4.3, 26.2.2.1(b)", f"Top bars along {dr.name} developed beyond the lighter column face: "
                    "the straight run inside the bottom bars' legs, the bend's 8 diameters and the leg down (interpretation 191)", "L_d A_s,top / A_s,top,prov",
                    tp.need, "<=", "a - c - phi - (r + phi) + 8 phi + leg", tp.room, "mm", 0)
    sheet.step("IS 2502:1963", f"Bend radius of T{t.dia}, and the straight leg beyond the bend of the bars along L, up to the top cover",
               "r, D - 2 c - (r + phi)", "", f"{_n(r_b, 0)}, {_n(t.dirs['L'].leg, 0)}", "mm")
    sheet.step(f"{REF}, Cl. 26.2.1, 26.2.1.1", f"Development length of the column's T{inp.column_bar_dia_mm} in compression", "L_d,c", "", t.ld_col, "mm", 0)
    sheet.step(f"{REF}, Cl. 26.2.1", f"Development length of the piles' T{inp.pile_bar_dia_mm} in tension", "L_d,p", "", t.ld_pile, "mm", 0)
    sheet.step(PILES, "The cap deep enough to anchor the column's bars and the piles' bars: the least depth for both", "D = max(L_d,c + c + 2 phi, "
               "L_d,p + e_p + c)", f"max({_n(t.ld_col, 0)} + {_n(cover, 0)} + {2 * t.dia}, {_n(t.ld_pile, 0)} + {_n(inp.embedment_mm, 0)} + {_n(cover, 0)})",
               max(t.ld_col + cover + 2 * t.dia, t.ld_pile + inp.embedment_mm + cover), "mm", 0)
    sheet.check("anchorage_column", f"{REF}, Cl. 26.2.1", "Column bars developed straight within the cap, standing on the bottom mats",
                "L_d,c", t.ld_col, "<=", "D - c - 2 phi", t.room_col, "mm", 0)
    sheet.check("anchorage_pile", f"{REF}, Cl. 26.2.1", "Pile bars developed straight within the cap, above the pile heads and below the top cover",
                "L_d,p", t.ld_pile, "<=", "D - e_p - c", t.room_pile, "mm", 0)

    sheet.section("8. Transfer of load at the base of the column")
    pu = gf * inp.p_service_kn
    ratio = min(L / dc, B / bc, 1.0 + 4.0 * D / max(bc, dc), 2.0)
    bearing_allow = 0.45 * fck * ratio
    sigma = pu * 1e3 / (bc * dc)
    sheet.step(f"{REF}, Cl. 34.4", "Bearing stress on the cap under the column", "sigma = P_u / (b_c D_c)", f"{_n(pu, 1)} x 10^3 / ({_n(bc, 0)} x {_n(dc, 0)})",
               sigma, "N/mm2", 2)
    sheet.step(f"{REF}, Cl. 34.4", "Allowable bearing stress; A_1 within the cap at a slope of 1 in 2, sqrt(A_1/A_2) not more than 2", "0.45 f_ck sqrt(A_1/A_2)",
               f"sqrt(A_1/A_2) = min(L/D_c, B/b_c, 1 + 4 D/max(b_c, D_c), 2) = {_n(ratio, 3)}", bearing_allow, "N/mm2", 2)
    sheet.check("bearing", f"{REF}, Cl. 34.4", "Bearing at the base of the column", "sigma", sigma, "<=", "sigma_allow", bearing_allow, "N/mm2", 2)
    if sigma > bearing_allow:
        sheet.flag("warning", f"Bearing under the column exceeds the allowable by {(sigma - bearing_allow) * bc * dc / 1e3:.0f} kN: carry the excess on "
                              "column bars or dowels continued into the cap, or raise the concrete grade.", f"{REF}, Cl. 34.4")
    dowels = 0.005 * bc * dc
    sheet.step(f"{REF}, Cl. 34.4.3", "Column bars or dowels continued into the cap, at least 0.5 percent of the column", "A_s,dowel,min", "", dowels, "mm2", 0)

    # ------------------------------------------------------------------ flags and outputs
    sheet.flag("info", "The cap is rigid: each pile takes P/n and its share of the moments, M x_i / sum x^2 (interpretation 160). The factored "
                       "reactions are of the column's load and moments only; lateral loads on the piles are not covered.")
    if lay.truss:
        sheet.flag("info", "On two and four piles the bottom bars are also designed as the ties of a truss, a strut running from a quarter of the "
                           "column to each pile at a lever arm d, and the steel is the larger of bending and the ties (interpretation 161).")
    sheet.flag("info", "One-way shear uses tau_c of Table 19 without the enhancement for slabs or near supports, which is on the safe side; the shear "
                       "at the column faces is held within tau_c,max (interpretation 162).")
    if min(rs) < 0:
        sheet.flag("info", "A pile is in tension: the pile bars are developed in tension in the cap (checked); the pile itself must be designed for it.")
    if hogs:
        sheet.flag("info", "Piles in tension bend the cap upward at the lighter column face: top bars are designed for it, bent down at both ends to the "
                           "bottom mats, with the shear on that side checked against them (interpretation 191).", f"{REF}, Cl. 34.2.3.1")
    if inp.depth_mm and not t.passes:
        sheet.flag("warning", "The depth entered fails a check: increase it, or leave it blank for the engine to choose.")
    if inp.layout == "auto" and t_ok is None:
        sheet.flag("warning", "No layout carries the load with a cap that passes at the depth entered: the first whose piles carry the load is reported.")
    founding = inp.founding_depth_mm
    if founding is not None and founding < D:
        sheet.flag("warning", f"The founding depth {founding:.0f} mm is less than the cap's depth {D:.0f} mm: the cap would stand above the ground, so the "
                              "excavation and backfill are not measured.")
        founding = None
    dl, db = t.dirs["L"], t.dirs["B"]
    reinforcement = {
        "dia": t.dia, "cover": cover, "L": L, "B": B, "D": D, "layout": lay.key, "piles": [[round(x, 3), round(y, 3)] for x, y in zip(lay.xs, lay.ys, strict=True)],
        "pile_dia": dp, "embedment": inp.embedment_mm, "spacing": lay.s,
        "along_l": {"count": dl.n, "spacing": dl.s, "area": round(dl.area, 1), "label": f"{dl.n}-T{t.dia} @ {dl.s:.0f}"},
        "along_b": {"count": db.n, "spacing": db.s, "area": round(db.area, 1), "label": f"{db.n}-T{t.dia} @ {db.s:.0f}"},
        **{f"top_{name.lower()}": ({"dia": dr.top.dia, "count": dr.top.n, "spacing": dr.top.s, "area": round(dr.top.area, 1), "label": f"{dr.top.n}-T{dr.top.dia} @ {dr.top.s:.0f}"}
                                   if dr.top is not None else None) for name, dr in t.dirs.items()},
        "side": ({"dia": side.dia, "per_face": side.per_face, "spacing": round(side.s, 1), "low": round(side.low, 1), "high": round(side.high, 1),
                  "label": f"{side.per_face}-T{side.dia} each face"} if side is not None else None),
    }
    bbs = pile_cap_detailing.bar_schedule(inp, reinforcement)
    quantities = pile_cap_detailing.quantities(inp, reinforcement, bbs, founding)
    drawing = pile_cap_detailing.drawing(inp, reinforcement)

    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    key_results = [
        {"label": "Piles", "sym": "n", "value": f"{lay.n} ({LAYOUT_SHORT[lay.key]}) at {lay.s:.0f}", "unit": "", "dp": 0},
        {"label": "Size L x B x D", "sym": "", "value": f"{L:.0f} x {B:.0f} x {D:.0f}", "unit": "mm", "dp": 0},
        {"label": "Largest pile load", "sym": "R_max", "value": round(max(rs), 1), "unit": "kN", "dp": 1},
        {"label": "Bars along L", "sym": "", "value": reinforcement["along_l"]["label"], "unit": "", "dp": 0},
        {"label": "Bars along B", "sym": "", "value": reinforcement["along_b"]["label"], "unit": "", "dp": 0},
        *([{"label": "Top bars", "sym": "", "value": ", ".join(f"{reinforcement[f'top_{dr.name.lower()}']['label']} along {dr.name}" for dr in hogs),
            "unit": "", "dp": 0}] if hogs else []),
        {"label": "Punching ratio", "sym": "", "value": round(max(t.tau_p / t.tau_p_allow, t.pile_tau / t.pile_allow), 3), "unit": "", "dp": 3},
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
        {"label": "Concrete", "sym": "", "value": quantities["concrete_m3"], "unit": "m3", "dp": 3},
        *([{"label": "Side-face bars", "sym": "", "value": reinforcement["side"]["label"], "unit": "", "dp": 0}] if side is not None else []),
    ]
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok), "checks_total": len(checks), "max_utilisation": max(utils) if utils else None,
        "key_results": key_results,
        "data": {
            "layout": lay.key, "n": lay.n, "spacing": lay.s, "least_spacing": round(lay.least_spacing, 3), "L": L, "B": B, "D": D, "dia": t.dia,
            "cover": cover, "d_l": round(t.d_l, 3), "d_b": round(t.d_b, 3), "own_weight": round(w, 6),
            "piles": [{"x": round(x, 3), "y": round(y, 3), "r": round(r, 6), "r_u": round(q, 6)} for x, y, r, q in zip(lay.xs, lay.ys, rs, ru, strict=True)],
            "r_max": round(max(rs), 6), "r_min": round(min(rs), 6), "r_u_max": round(max(ru), 6),
            "directions": {name: {
                "d": round(dr.d, 3), "m": round(dr.m, 6), "m_light": round(dr.m_light, 6), "mu_lim": round(dr.mu_lim, 6), "as_flex": round(dr.as_flex, 4),
                "as_min": round(dr.as_min, 4), "as_tie": round(dr.as_tie, 4), "as_req": round(dr.as_req, 4), "n": dr.n, "s": dr.s,
                "area": round(dr.area, 4), "v_d": round(dr.v_d, 6), "tau_d": round(dr.tau_d, 6), "tc_d": round(dr.tc_d, 6), "v_face": round(dr.v_face, 6),
                "tau_face": round(dr.tau_face, 6), "need": round(dr.need, 3), "room": round(dr.room, 3), "leg": round(dr.leg, 3),
                "ties": [{"at": round(tie.at, 3), "t": round(tie.t / 1e3, 6), "bars": tie.bars, "need": round(tie.need, 3), "room": round(tie.room, 3)}
                         for tie in dr.ties],
                "top": ({"dia": dr.top.dia, "d": round(dr.top.d, 3), "m": round(dr.top.m, 6), "mu_lim": round(dr.top.mu_lim, 6), "as_flex": round(dr.top.as_flex, 4), "n": dr.top.n, "s": dr.top.s,
                         "area": round(dr.top.area, 4), "v": round(dr.top.v, 6), "tau": round(dr.top.tau, 6), "tc": round(dr.top.tc, 6),
                         "need": round(dr.top.need, 3), "room": round(dr.top.room, 3), "leg": round(dr.top.leg, 3)} if dr.top is not None else None),
            } for name, dr in t.dirs.items()},
            "side": ({"t": side.t, "need": round(side.need, 4), "dia": side.dia, "per_face": side.per_face, "area": round(side.area, 4),
                      "s": round(side.s, 4), "low": round(side.low, 3), "high": round(side.high, 3)} if side is not None else None),
            "tau_c_max": tc_max, "d_p": round(t.d_p, 3), "punching_inside": t.col_inside,
            "b0": round(t.col_section.length, 3) if t.col_section is not None else None, "vp": round(t.vp, 6), "tau_p": round(t.tau_p, 6),
            "tau_p_direct": round(t.tau_p_direct, 6), "tau_p_allow": round(t.tau_p_allow, 6), "ks": round(t.ks, 6),
            "pile_punching": {"pile": t.pile + 1, "r": round(t.pile_r, 3), "b0": round(t.pile_b0, 3), "tau": round(t.pile_tau, 6),
                              "allow": round(t.pile_allow, 6)},
            "ld": round(t.ld, 3), "ld_col": round(t.ld_col, 3), "room_col": round(t.room_col, 3), "ld_pile": round(t.ld_pile, 3),
            "room_pile": round(t.room_pile, 3), "bearing": round(sigma, 6), "bearing_allow": round(bearing_allow, 6), "bearing_ratio": round(ratio, 6),
            "dowels_min": round(dowels, 3),
        },
        "reinforcement": reinforcement, "sheet": sheet.to_dict(), "bbs": bbs, "quantities": quantities, "drawing": drawing, "charts": [],
    }


def col_half(inp: PileCapInput, name: str) -> float:
    return (inp.column_depth_mm if name == "L" else inp.column_width_mm) / 2.0


def _no_section(inp: PileCapInput) -> str:
    if inp.depth_mm:
        return "The depth entered needs compression steel at a column face, or its bars do not fit: increase it or leave it blank."
    return "No depth up to 3 m with bars of 12 to 32 mm passes: check the loads, the column's and piles' bars, and the layout."


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped", "stop_message": message,
        "checks_passed": sum(1 for c in sheet.checks() if c.ok), "checks_total": len(sheet.checks()), "max_utilisation": None, "key_results": [],
        "data": {}, "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }
