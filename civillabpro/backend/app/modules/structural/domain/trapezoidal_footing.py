"""Trapezoidal combined footing of uniform depth under two rectangular columns, to IS 456:2000.

For a heavier column at a property line, where no rectangle centred on the loads reaches past the lighter column (the
combined footing refuses that case) and a strap does not suit. The columns stand on the footing's long axis, column 1 near
the left end, which is the property line. The plan is a trapezoid symmetric about that axis, its two parallel ends square
to it: B_1 wide at the left end, B_2 at the right. Its area carries the loads within the safe bearing pressure and its
centroid stands on their resultant, so the pressure is uniform but for the 50 mm rounding of the widths:

    A = (B_1 + B_2) L / 2,   x_c = L (B_1 + 2 B_2) / (3 (B_1 + B_2))   (the centroid, from the left end)
    B_1 = (2 A / L)(2 - 3 x_c / L),   B_2 = (2 A / L)(3 x_c / L - 1),   possible for L/3 < x_c < 2 L/3

Design follows the combined footing (interpretations 95 to 104), with the width of each section (interpretations 134 to 140):

* bending along at the column faces and the greatest hogging (Cl. 34.2.3.2), the soil's line load q(x) B(x) varying with the
  width; bars along fanned from end to end, evenly spread across every section, at least the minimum of Cl. 26.5.2.1 on the
  widest section, which they all cross;
* bending across in a band under each column, for the widest section of the band, its bars developed in the narrowest;
* one-way shear at d from the column faces over the width there, and in the bands (Cl. 34.2.4.1(a)); punching at d/2 from
  the column faces (Cl. 31.6, 34.2.4.1(b)), the perimeter cut by the ends and the sloping sides;
* development at the stress of each section (Cl. 26.2.1, 34.2.4.3) with end bends where needed (Cl. 26.2.2.1(b)); bearing
  at the base of each column (Cl. 34.4); edge thickness (Cl. 34.1.2); cover (Cl. 26.4.2.2).

Worked example (the defaults): column 1, 450 x 450 with 1200 kN, its face on the property line; column 2, 400 x 400 with
900 kN, 4.5 m away; safe bearing pressure 200 kN/m2, 10 percent for own weight, M25 / Fe 415. The footing is 4950 mm long,
3250 mm wide at the property line and 1450 mm at the right end. tests/handcheck/check_trapezoidal_footing.py reproduces it.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engineering import is456
from app.engineering import is456_slabs as sl
from app.engineering.rebar import bar_area, bend_radius
from app.engineering.trace import CalcSheet
from app.modules.structural.domain import combined_footing as cf
from app.modules.structural.domain.footing import FOOTING_BAR_DIAMETERS, FOOTING_MIN_COVER, bent_value

ELEMENT_TYPE = "trapezoidal_footing"
ENGINE_VERSION = "1.0.0"
CODE_BASIS = ("IS 456:2000", "IS 2502:1963")
REF = is456.CODE

EDGE_MIN = cf.EDGE_MIN
STEP = cf.STEP  # plan and depth in 50 mm steps
MIN_GAP = cf.MIN_GAP
MAX_SIZE = cf.MAX_SIZE
WIDEN_MAX = 3000.0  # automatic widths grow at most this much at the wider end for the bars
GRID = 200  # sections between the inner faces scanned for the top steel, each refined
SIDE_MIN = 50.0  # each column at least 50 mm inside each sloping side, at both its faces (as the combined footing's least width)


def _f(default: Any, title: str, group: str, unit: str = "", labels: dict[str, str] | None = None, blank: str | None = None, **kw: Any) -> Any:
    """A field with the property grid's metadata; ``blank`` is what an empty optional field means (the grid shows "auto" without it)."""
    extra: dict[str, Any] = {"group": group, "unit": unit}
    if labels:
        extra["labels"] = labels
    if blank:
        extra["blank"] = blank
    return Field(default, title=title, json_schema_extra=extra, **kw)


C1 = "Column 1 (at the property line)"
C2 = "Column 2"


class TrapezoidalFootingInput(BaseModel):
    """Everything the trapezoidal footing engine reads. Lengths in mm, loads in kN, pressures in kN/m2."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("TF1", "Footing mark", "Member", min_length=1, max_length=40)
    column1_width_mm: float = _f(450, "Column 1 width b_1", C1, "mm", ge=150, le=2000, description="Across the footing")
    column1_depth_mm: float = _f(450, "Column 1 depth D_1", C1, "mm", ge=150, le=3000, description="Along the footing")
    p1_service_kn: float = _f(1200, "Column 1 service load", C1, "kN", gt=0, le=1e5, description="Dead + imposed, unfactored")
    m1_service_knm: float = _f(0, "Column 1 moment along", C1, "kN m", ge=-1e5, le=1e5,
                               description="Service, in the plane of the length; positive clockwise with column 1 on the left (pushes the right side down)")
    column2_width_mm: float = _f(400, "Column 2 width b_2", C2, "mm", ge=150, le=2000, description="Across the footing")
    column2_depth_mm: float = _f(400, "Column 2 depth D_2", C2, "mm", ge=150, le=3000, description="Along the footing")
    p2_service_kn: float = _f(900, "Column 2 service load", C2, "kN", gt=0, le=1e5, description="Dead + imposed, unfactored")
    m2_service_knm: float = _f(0, "Column 2 moment along", C2, "kN m", ge=-1e5, le=1e5,
                               description="Service, in the plane of the length; positive clockwise with column 1 on the left (pushes the right side down)")
    spacing_mm: float = _f(4500, "Column spacing", "Columns", "mm", ge=600, le=15000, description="Centre to centre, along the footing")

    load_factor: float = _f(1.5, "Load factor", "Loading", "", ge=1.0, le=2.0, description="For design of the concrete, Table 18")
    self_weight_pct: float = _f(10, "Allowance for own weight", "Loading", "%", ge=0, le=40, description="Footing and backfill, for sizing only")
    sbc_kn_m2: float = _f(200, "Safe bearing pressure", "Soil", "kN/m2", gt=0, le=5000, description="Net, from the soil investigation")
    founding_depth_mm: float | None = _f(None, "Founding depth", "Soil", "mm", blank="none", ge=300, le=10000,
                                         description="Ground to the underside of the footing, for the excavation and backfill. Blank: not measured")

    left_end_mm: float | None = _f(None, "Left end to column 1", "Size", "mm", ge=75, le=10000,
                                   description="From the left end, at the property line, to the centre of column 1. Blank: the column's face on the line")
    length_mm: float | None = _f(None, "Length L", "Size", "mm", ge=1000, le=MAX_SIZE,
                                 description="Blank: the right end at the outer face of column 2, the least taper")
    width_left_mm: float | None = _f(None, "Width at the left end B_1", "Size", "mm", ge=300, le=MAX_SIZE,
                                     description="Enter both widths or neither. Blank: the area and centroid the loads need")
    width_right_mm: float | None = _f(None, "Width at the right end B_2", "Size", "mm", ge=300, le=MAX_SIZE,
                                      description="Enter both widths or neither. Blank: the area and centroid the loads need")
    depth_mm: float | None = _f(None, "Depth D", "Size", "mm", ge=200, le=3000, description="Blank: the least depth that passes")

    fck: Literal[20, 25, 30, 35, 40] = _f(25, "Concrete grade", "Materials", "N/mm2", labels={str(g): f"M{g}" for g in (20, 25, 30, 35, 40)})
    fy: Literal[250, 415, 500, 550] = _f(415, "Steel", "Materials", "N/mm2", labels={str(g): f"Fe {g}" for g in is456.STEEL_GRADES})
    exposure: Literal["mild", "moderate", "severe", "very_severe", "extreme"] = _f(
        "moderate", "Exposure", "Materials", labels={"mild": "Mild", "moderate": "Moderate", "severe": "Severe", "very_severe": "Very severe", "extreme": "Extreme"})
    clear_cover_mm: float | None = _f(None, "Clear cover", "Materials", "mm", ge=40, le=100, description="Blank: 50 mm or Table 16, whichever is more")
    max_aggregate_mm: float = _f(20, "Aggregate size", "Materials", "mm", ge=10, le=40)
    bar_dia_mm: Literal[10, 12, 16, 20, 25] | None = _f(None, "Bar size", "Reinforcement", "mm", description="Blank lets the engine choose for each set")

    def resultant_offset(self) -> float:
        """Distance from the centre of column 1 to the resultant of the service loads and moments, mm (a clockwise moment moves it right)."""
        return (self.spacing_mm * self.p2_service_kn + 1000.0 * (self.m1_service_knm + self.m2_service_knm)) / (self.p1_service_kn + self.p2_service_kn)

    def left_end(self) -> float:
        return float(self.left_end_mm) if self.left_end_mm is not None else self.column1_depth_mm / 2.0

    def length(self) -> float:
        return float(self.length_mm) if self.length_mm is not None else least_length(self.left_end(), self.spacing_mm, self.column2_depth_mm)

    def widths(self) -> bool:
        return self.width_left_mm is not None and self.width_right_mm is not None

    @model_validator(mode="after")
    def _consistent(self) -> TrapezoidalFootingInput:
        s, d1, d2 = self.spacing_mm, self.column1_depth_mm, self.column2_depth_mm
        if s - (d1 + d2) / 2 < MIN_GAP - 1e-9:
            raise ValueError(f"The columns must stand at least {MIN_GAP:.0f} mm apart, face to face: increase the spacing.")
        a = self.left_end()
        if a < d1 / 2 - 1e-9:
            raise ValueError("The left end cannot cut column 1: the distance to its centre must be at least half its depth.")
        er = self.resultant_offset()
        if self.length_mm is None:
            if cf.length_centred(a, er) - a - s >= d2 / 2 - 1e-9:
                raise ValueError("A rectangle centred on the loads reaches past column 2, so its pressure is uniform: use the combined footing. "
                                 "A trapezoid is for a heavier column at the property line, which no centred rectangle can carry; enter the length "
                                 "as well to fix the right end.")
        elif self.length_mm - a - s < d2 / 2 - 1e-9:
            raise ValueError("The length entered does not reach past column 2.")
        L, xr = self.length(), a + er
        if (self.width_left_mm is None) != (self.width_right_mm is None):
            raise ValueError("Enter both widths, or neither.")
        if self.widths():
            plan = make_plan(self, a, L, float(self.width_left_mm or 0.0), float(self.width_right_mm or 0.0))
            for i, c in enumerate(plan.cols, start=1):
                if plan.least(c.lo, c.hi) <= c.b + 1e-9:
                    raise ValueError(f"The footing must be wider than column {i} under both its faces.")
        elif not L / 3.0 + 1e-6 < xr < 2.0 * L / 3.0 - 1e-6:
            raise ValueError(f"The resultant of the loads is {xr:.0f} mm from the left end, outside the middle third of the {L:.0f} mm length: "
                             "a trapezoid centred on it would be nought wide at one end. Use a strap footing.")
        return self


def least_length(a: float, s: float, d2: float) -> float:
    """The right end on the outer face of column 2: the shortest trapezoid, whose ends are the least unequal (interpretation 134)."""
    return a + s + d2 / 2.0


@dataclass(frozen=True)
class Plan:
    L: float
    B1: float  # width at the left end, mm
    B2: float  # width at the right end, mm
    a: float
    cols: tuple[cf.Col, cf.Col]

    def width(self, x: float) -> float:
        return self.B1 + (self.B2 - self.B1) * x / self.L

    def least(self, lo: float, hi: float) -> float:
        """The least width from x = lo to hi (the width is linear, so at one of them)."""
        return min(self.width(lo), self.width(hi))

    def most(self, lo: float, hi: float) -> float:
        return max(self.width(lo), self.width(hi))

    @property
    def area(self) -> float:
        """mm2"""
        return (self.B1 + self.B2) * self.L / 2.0

    @property
    def centroid(self) -> float:
        """From the left end, mm."""
        return self.L * (self.B1 + 2.0 * self.B2) / (3.0 * (self.B1 + self.B2))

    @property
    def inertia(self) -> float:
        """Second moment of the plan about the axis across through its centroid, mm4."""
        return self.L ** 3 * (self.B1 ** 2 + 4.0 * self.B1 * self.B2 + self.B2 ** 2) / (36.0 * (self.B1 + self.B2))

    @property
    def tan(self) -> float:
        """Slope of each side to the long axis."""
        return abs(self.B1 - self.B2) / (2.0 * self.L)

    @property
    def cos(self) -> float:
        return 1.0 / math.sqrt(1.0 + self.tan ** 2)

    @property
    def side(self) -> float:
        """Length of each sloping side, mm."""
        return math.hypot(self.L, (self.B1 - self.B2) / 2.0)


def make_plan(inp: TrapezoidalFootingInput, a: float, L: float, B1: float, B2: float) -> Plan:
    c1 = cf.Col(a, inp.column1_width_mm, inp.column1_depth_mm, inp.p1_service_kn, inp.m1_service_knm)
    c2 = cf.Col(a + inp.spacing_mm, inp.column2_width_mm, inp.column2_depth_mm, inp.p2_service_kn, inp.m2_service_knm)
    return Plan(L, B1, B2, a, (c1, c2))


def eccentricity(plan: Plan) -> float:
    """Resultant of the column loads and moments less the plan's centroid, mm (positive: to the right)."""
    p = sum(c.p for c in plan.cols)
    return (sum(c.p * c.x for c in plan.cols) + sum(1000.0 * c.m for c in plan.cols)) / p - plan.centroid


def service_pressures(inp: TrapezoidalFootingInput, plan: Plan) -> tuple[float, float]:
    """Gross service pressure at the left and right ends, kN/m2: the own-weight allowance over the area, the column loads and
    moments at their resultant, q = P (1 + alpha)/A + P e (x - x_c)/I."""
    p = inp.p1_service_kn + inp.p2_service_kn
    A, i_m4 = plan.area * 1e-6, plan.inertia * 1e-12
    mean = p * (1 + inp.self_weight_pct / 100.0) / A
    k = p * eccentricity(plan) / 1000.0 / i_m4
    xc = plan.centroid / 1000.0
    return mean - k * xc, mean + k * (plan.L / 1000.0 - xc)


def pressure_ok(inp: TrapezoidalFootingInput, plan: Plan) -> bool:
    q = service_pressures(inp, plan)
    return max(q) <= inp.sbc_kn_m2 + 1e-9 and min(q) >= -1e-9


def fits(plan: Plan) -> bool:
    """Each column at least 50 mm inside each side, under both its faces."""
    return all(plan.least(c.lo, c.hi) >= c.b + 2.0 * SIDE_MIN - 1e-9 for c in plan.cols)


class Statics(cf.Statics):
    """The combined footing's statics with the width varying along: the factored net pressure q(x) = q0 + k x (kN/m2) balancing the
    factored column loads and moments, linear about the plan's centroid, q = P_u/A + P_u e (x - x_c)/I; the soil's line load
    q(x) B(x), quadratic in x, gives the shear and bending along (sagging positive)."""

    def __init__(self, plan: Plan, gamma: float) -> None:  # the parent's statics are for a constant width, so not called
        self.plan = plan  # type: ignore[assignment]
        self.D = 0.0
        self.pu = [gamma * c.p for c in plan.cols]
        self.mu = [gamma * c.m for c in plan.cols]
        self.mb = [0.0, 0.0]
        total = sum(self.pu)
        A, i_m4 = plan.area * 1e-6, plan.inertia * 1e-12
        self.k = total * eccentricity(plan) / 1000.0 / i_m4
        self.q0 = total / A - self.k * plan.centroid / 1000.0
        b1, g = plan.B1 / 1000.0, (plan.B2 - plan.B1) / plan.L
        self.c0, self.c1, self.c2 = self.q0 * b1, self.q0 * g + self.k * b1, self.k * g  # line load c0 + c1 t + c2 t^2, kN/m
        self.Bm = b1
        self._hog = None
        self._grid: list[float] | None = None
        self._ratio: Section | None = None

    def hogging(self, x: float) -> float:
        """The hogging moment at x (mm), nought where the footing sags, kN m."""
        return max(-self.moment(x), 0.0)

    def grid(self) -> list[float]:
        """GRID equal steps between the inner faces of the columns, and the greatest hogging."""
        if self._grid is None:
            g0, g1 = self.plan.cols[0].hi, self.plan.cols[1].lo  # type: ignore[attr-defined]
            self._grid = sorted({g0 + (g1 - g0) * i / GRID for i in range(GRID + 1)} | {self.greatest_hogging()[0]})
        return self._grid

    def greatest_ratio(self) -> Section:
        """The section between the columns where the hogging moment per unit width, M/B, is greatest: the one that decides whether
        the top needs compression steel (interpretation 136)."""
        if self._ratio is None:
            width = self.plan.width  # type: ignore[attr-defined]
            x = grid_max(lambda x: self.hogging(x) / width(x), self.grid())
            self._ratio = Section(x, self.hogging(x), width(x))
        return self._ratio

    def line(self, x: float) -> float:
        """The soil's line load at x (mm), kN/m."""
        return self.q(x) * self.plan.width(x) / 1000.0  # type: ignore[attr-defined]

    def up_force(self, t: float) -> float:
        return self.c0 * t + self.c1 * t * t / 2.0 + self.c2 * t ** 3 / 3.0

    def up_moment(self, t: float) -> float:
        return self.c0 * t * t / 2.0 + self.c1 * t ** 3 / 6.0 + self.c2 * t ** 4 / 12.0


@dataclass
class Section:
    """A section along the footing: its place, moment and width."""

    x: float
    m: float
    b: float


def golden_max(f: Callable[[float], float], lo: float, hi: float) -> float:
    """x of the greatest f in [lo, hi], where f has a single peak: golden-section search to a millionth of a millimetre."""
    r = (math.sqrt(5.0) - 1.0) / 2.0
    a, b = lo, hi
    c, d = b - r * (b - a), a + r * (b - a)
    fc, fd = f(c), f(d)
    while b - a > 1e-6:
        if fc >= fd:
            b, d, fd = d, c, fc
            c = b - r * (b - a)
            fc = f(c)
        else:
            a, c, fc = c, d, fd
            d = a + r * (b - a)
            fd = f(d)
    return (a + b) / 2.0


def grid_max(f: Callable[[float], float], xs: list[float]) -> float:
    """x of the greatest f over the sections xs, refined between the neighbours of the best one."""
    vals = [f(x) for x in xs]
    i = max(range(len(xs)), key=vals.__getitem__)
    x = golden_max(f, xs[max(i - 1, 0)], xs[min(i + 1, len(xs) - 1)])
    return x if f(x) > vals[i] else xs[i]


@dataclass
class Blocked:
    """Why no depth passed, where a wider footing would help."""

    across: bool = False  # the bars across cannot be developed within the projections
    along: bool = False  # the bars along cannot be developed within the overhangs (a longer footing helps)
    crowded: bool = False  # the bars along cannot pass the narrow end at the clear spacing

    def merge(self, other: Blocked) -> None:
        self.across = self.across or other.across
        self.along = self.along or other.along
        self.crowded = self.crowded or other.crowded


@dataclass
class Fan:
    """Bars along, fanned from end to end: n bars evenly spread across every section."""

    dia: int
    n: int
    area: float  # n bars, mm2
    eff: float  # area times cos phi: the part along the axis of the outermost, most inclined bar (interpretation 137)
    s_wide: float  # centre to centre, across, at the wide end
    s_narrow: float
    bent: bool = False

    @property
    def label(self) -> str:
        if abs(self.s_wide - self.s_narrow) < 0.5:
            return f"{self.n}-T{self.dia} @ {self.s_wide:.0f}"
        return f"{self.n}-T{self.dia} @ {self.s_wide:.0f} to {self.s_narrow:.0f}"


@dataclass
class Band:
    lo: float
    hi: float
    b_wide: float  # the widest section of the band, mm
    b_narrow: float
    q: float  # the column's factored load over the band's area, kN/m2 (interpretation 138)
    a_t: float  # projection beyond the column face at the widest, mm
    m: float  # kN m, at the face of the column, for the band's widest strip
    as_flex: float
    as_req: float
    bars: cf.Group | None = None
    ld_req: float = 0.0  # of the governing bar: the one with the least margin over its development
    avail: float = 0.0
    x_dev: float = 0.0  # its place along the footing
    v: float = 0.0
    tau: float = 0.0
    tc: float = 0.0

    @property
    def w(self) -> float:
        return self.hi - self.lo


@dataclass
class Sag:
    """A column face where the footing sags: designed with the bars along, or, where its overhang is shorter than the cover so that no
    bar reaches it, checked as a plain concrete nib (interpretation 136)."""

    x: float
    m: float
    b: float  # width there
    as_flex: float = 0.0


@dataclass
class ShearSection:
    x: float
    where: str
    v: float
    m: float
    steel: str
    d: float
    b: float
    tau: float
    tc: float


@dataclass
class Trial:
    D: float
    d_t: float
    d_lb: float
    d_top: float
    bands: list[Band]
    dist: cf.Group | None
    sag: list[Sag]
    nib: list[Sag]
    m_pos: float
    x_pos: float
    m_hog: float
    x_hog: float
    as_flex_bottom: float
    as_bottom: float
    as_flex_top: float
    as_top: float
    bottom: Fan | None
    top: Fan | None
    anchor_bottom: list[tuple[float, float, float]] = field(default_factory=list)
    anchor_top: tuple[float, float, float] = (0.0, 0.0, 0.0)  # (x, required, available) where the margin is least
    top_at: Section | None = None  # the section between the columns needing the most top steel (interpretation 136)
    shear: list[ShearSection] = field(default_factory=list)
    punching: list[cf.Punch] = field(default_factory=list)
    ok_flexure: bool = True
    ok_bars: bool = True
    ok_shear: bool = True
    anchorage_blocked: bool = False
    along_blocked: bool = False
    ok_nib: bool = True  # every nib shorter than the cover within the plain section's cracking moment
    crowded: bool = False  # the bars along do not pass the narrow end at the clear spacing, in any size


def effective_cover(inp: TrapezoidalFootingInput) -> float:
    if inp.clear_cover_mm is not None:
        return inp.clear_cover_mm
    return max(FOOTING_MIN_COVER, is456.nominal_cover(inp.exposure))


def nib_capacity(fck: float, b: float, D: float) -> float:
    """Cracking moment of the plain section, f_cr b D^2 / 6 with f_cr = 0.7 sqrt(f_ck) (Cl. 6.2.2), kN m."""
    return 0.7 * math.sqrt(fck) * b * D * D / 6.0 / 1e6


def fan_spacing(plan: Plan, cover: float, dia: int, n: int) -> tuple[float, float]:
    """Centre-to-centre spacing across of n fanned bars at the wide and the narrow end: each end's width less the outer bars' offset
    from the sides, (c + phi/2)/cos phi each, so that the outer bars run parallel to the sides at the cover square to them."""
    k = 2.0 * (cover + dia / 2.0) / plan.cos
    ends = (plan.width(cover) - k, plan.width(plan.L - cover) - k)
    return max(ends) / (n - 1), min(ends) / (n - 1)


def strip_moment(qb: float, w: float, a: float) -> float:
    """Moment at the column face of a strip of the band w wide (mm) projecting a (mm) beyond it, under the band's pressure qb, kN m."""
    return qb * (w / 1000.0) * (a / 1000.0) ** 2 / 2.0


def band_development(plan: Plan, c: cf.Col, qb: float, lo: float, hi: float, g: cf.Group, d_t: float, cover: float, fck: float,
                     fy: float) -> tuple[float, float, float]:
    """(x, required, available) of the band's governing bar. Each bar is developed beyond the column face at the stress of its own
    strip: the band's steel under the moment of a strip as wide as the band projecting as far as that bar does, its end c/cos(phi)
    inside the sloping side (interpretation 138). The governing bar has the least margin; a bend adds the same to every bar's. The
    margin is concave in the projection (the steel grows faster than the moment, which grows as its square, and no strip projects
    further than the widest the steel is for), and the projection is linear along, so the first or the last bar governs."""
    ld = is456.development_length(g.dia, fck, fy)
    best: tuple[float, float, float] | None = None
    places = bar_places(lo, hi, g.n, g.s, g.dia, plan.L, cover)
    for x in (places[0], places[-1]):
        a = (plan.width(x) - c.b) / 2.0
        req = ld * min(cf._as_flex(strip_moment(qb, hi - lo, a), fck, fy, hi - lo, d_t) / g.area, 1.0)
        avail = a - cover / plan.cos
        if best is None or avail - req < best[2] - best[1] - 1e-9:
            best = (x, req, avail)
    assert best is not None
    return best


def bar_places(lo: float, hi: float, n: int, s: float, dia: int, L: float, cover: float) -> list[float]:
    """The places of a band's n bars at spacing s, centred in it and within the cover of the ends (as the drawing sets them out)."""
    mid = (lo + hi) / 2.0
    return [min(max(mid + (i - (n - 1) / 2.0) * s, cover + dia / 2.0), L - cover - dia / 2.0) for i in range(n)]


def narrow_ok(g: Fan, agg: float, cos: float) -> bool:
    """The clear spacing of Cl. 26.3.2(a) at the narrow end, square to the bars."""
    return g.s_narrow * cos - g.dia >= is456.min_clear_bar_spacing_horizontal(g.dia, agg) - 1e-9


def fan_bars(plan: Plan, cover: float, as_req: float, dia: int, s_max: float) -> Fan:
    """The fewest bars whose area along the axis carries as_req, no further apart than s_max at the wide end."""
    a1 = bar_area(dia)
    n = max(math.ceil(as_req / (a1 * plan.cos) - 1e-9), 2)
    s_w, s_n = fan_spacing(plan, cover, dia, n)
    if s_w > s_max:
        n = math.ceil(s_w * (n - 1) / s_max - 1e-9) + 1
        s_w, s_n = fan_spacing(plan, cover, dia, n)
    return Fan(dia, n, n * a1, n * a1 * plan.cos, s_w, s_n)


def _failed(D: float, m_pos: float, x_pos: float, m_hog: float, x_hog: float, blocked: bool) -> Trial:
    nan = math.nan
    return Trial(D, nan, nan, nan, [], None, [], [], m_pos, x_pos, m_hog, x_hog, nan, nan, nan, nan, None, None, ok_flexure=False,
                 ok_bars=False, ok_shear=False, anchorage_blocked=blocked)


def trial(inp: TrapezoidalFootingInput, plan: Plan, st: Statics, D: float, cover: float) -> Trial:
    """Every bar set and check at one depth, each set with the smallest bar that fits and develops (straight before bent)."""
    fck, fy, agg = float(inp.fck), float(inp.fy), inp.max_aggregate_mm
    dias = [inp.bar_dia_mm] if inp.bar_dia_mm else list(FOOTING_BAR_DIAMETERS)
    L, cos = plan.L, plan.cos
    faces = st.faces()
    m_faces = [st.moment(x) for x in faces]
    i_pos = max(range(4), key=lambda i: m_faces[i])
    m_pos, x_pos = max(m_faces[i_pos], 0.0), faces[i_pos]
    x_hog, m_h = st.greatest_hogging()
    m_hog = max(-m_h, 0.0)
    c1, c2 = plan.cols
    sag: list[Sag] = []
    nib: list[Sag] = []
    for x, m in zip(faces, m_faces, strict=True):
        o = min(x, L - x)  # the overhang beyond the face; nought at an end, where the moment is nought
        if m > 1e-9 and o > 1e-6:
            (sag if o >= cover - 1e-9 else nib).append(Sag(x, m, plan.width(x)))
    blocked = False

    # ------------------------------------------------------------------ across, under each column (outer layer)
    chosen: tuple[int, float, list[Band]] | None = None
    for allow_bent in (False, True):
        for dia in dias:
            d_t = D - cover - dia / 2.0
            s_max = sl.max_spacing_main(d_t)
            bands = []
            ok = True
            for (lo, hi), c, pu in zip(cf.band_limits(plan, d_t), plan.cols, st.pu, strict=True):  # type: ignore[arg-type]
                bw, bn = plan.most(lo, hi), plan.least(lo, hi)
                w = hi - lo
                qb = pu / (w * (plan.width(lo) + plan.width(hi)) / 2.0 * 1e-6)  # the column's load over the band's area (interpretation 138)
                a_t = (bw - c.b) / 2.0
                m = strip_moment(qb, w, a_t)  # for the band's widest strip
                if m * 1e6 > is456.limiting_moment(fck, fy, w, d_t):
                    return _failed(D, m_pos, x_pos, m_hog, x_hog, blocked)
                asf = cf._as_flex(m, fck, fy, w, d_t)
                asr = max(asf, sl.min_steel(w, D, fy))
                g = cf.band_bars(asr, w, dia, s_max)
                x_dev, req, avail = band_development(plan, c, qb, lo, hi, g, d_t, cover, fck, fy)
                straight, bent = cf._anchor(req, avail, dia, fy)
                g.bent = not straight
                bands.append(Band(lo, hi, bw, bn, qb, a_t, m, asf, asr, g, req, avail, x_dev))
                if not cf._spacing_ok(g.s, dia, agg):
                    ok = False
                if not (straight or (allow_bent and bent)):
                    ok = False
                    if cf._spacing_ok(g.s, dia, agg) and not bent:
                        blocked = True
            if ok:
                chosen = (dia, d_t, bands)
                break
        if chosen:
            break
    if chosen is None:
        t = _failed(D, m_pos, x_pos, m_hog, x_hog, blocked)
        t.ok_flexure = True
        return t
    dia_t, d_t, bands = chosen

    dist = None
    for dia in FOOTING_BAR_DIAMETERS if not inp.bar_dia_mm else dias:
        need = sl.min_steel(1000.0, D, fy)
        s = math.floor(min(sl.max_spacing_main(D - cover - dia / 2.0), bar_area(dia) * 1000.0 / need) / 10.0 + 1e-9) * 10.0
        if cf._spacing_ok(s, dia, agg):
            dist = cf.Group(dia, 0, s, bar_area(dia) * 1000.0 / s)
            break
    layer = max(dia_t, dist.dia if dist else dia_t)

    # ------------------------------------------------------------------ along, bottom (inner layer) and top, fanned
    b_widest = max(plan.B1, plan.B2)

    def along(sections: Callable[[float], list[Section]], d_of: Any, anchors_of: Any) -> tuple[Fan, float, float, Any] | str:
        """The smallest bar that fits and develops (straight before bent), or why none does: "flexure", "anchor" or "crowded". The
        sections for an effective depth are those the steel is designed for: its moment over the width there, the greatest steel
        governing. The bars are at least 100 mm apart at the wide end, where they are set out; at the narrow end, where they
        converge, at the clear spacing of Cl. 26.3.2(a) square to them (interpretation 137)."""
        why = "crowded"
        for allow_bent in (False, True):
            for dia in dias:
                d = d_of(dia)
                if any(sc.m * 1e6 > is456.limiting_moment(fck, fy, sc.b, d) for sc in sections(-1.0)):
                    return "flexure"
                if not narrow_ok(fan_bars(plan, cover, sl.min_steel(b_widest, D, fy), dia, sl.max_spacing_main(d)), agg, cos):
                    continue  # the least steel is already crowded at the narrow end; more is more so
                asf = max((cf._as_flex(sc.m, fck, fy, sc.b, d) for sc in sections(d)), default=0.0)
                asr = max(asf, sl.min_steel(b_widest, D, fy))
                g = fan_bars(plan, cover, asr, dia, sl.max_spacing_main(d))
                if not (cf._spacing_ok(g.s_wide, dia, agg) and narrow_ok(g, agg, cos)):
                    continue
                anchors = anchors_of(g, d)
                straight = all(cf._anchor(r, av, dia, fy)[0] for _, r, av in anchors)
                bent = all(cf._anchor(r, av, dia, fy)[1] for _, r, av in anchors)
                if straight or (allow_bent and bent):
                    g.bent = not straight
                    return g, asf, asr, anchors
                why = "anchor"
        return why

    def bottom_anchors(g: Fan, d: float) -> list[tuple[float, float, float]]:
        return [(s.x, is456.development_length(g.dia, fck, fy) * min(cf._as_flex(s.m, fck, fy, s.b, d) / g.eff, 1.0), min(s.x, L - s.x) - cover)
                for s in sag]

    def top_steel(x: float, d: float) -> float:
        return cf._as_flex(st.hogging(x), fck, fy, plan.width(x), d)

    top_cache: dict[float, Section] = {}

    def top_at(d: float) -> Section:
        """The section between the columns needing the most top steel at the effective depth d (interpretation 136)."""
        if d not in top_cache:
            x = grid_max(lambda x: top_steel(x, d), st.grid())
            top_cache[d] = Section(x, st.hogging(x), plan.width(x))
        return top_cache[d]

    def top_sections(d: float) -> list[Section]:
        """For the limit (d < 0), the section of the greatest M/B; for the steel, the section needing the most."""
        return [st.greatest_ratio() if d < 0 else top_at(d)]

    def top_anchors(g: Fan, d: float) -> list[tuple[float, float, float]]:
        """Developed beyond every section between the columns at the stress there: the least margin governs (a bend adds the same
        to every section's)."""
        if m_hog <= 1e-9:
            return []
        ld = is456.development_length(g.dia, fck, fy)

        def req(x: float) -> float:
            return ld * min(top_steel(x, d) / g.eff, 1.0)

        x = grid_max(lambda x: req(x) - (min(x, L - x) - cover), st.grid())
        return [(x, req(x), min(x, L - x) - cover)]

    bot = along(lambda d: [Section(s.x, s.m, s.b) for s in sag], lambda dia: D - cover - layer - dia / 2.0, bottom_anchors)
    top = along(top_sections, lambda dia: D - cover - dia / 2.0, top_anchors)
    if isinstance(bot, str) or isinstance(top, str):
        t = _failed(D, m_pos, x_pos, m_hog, x_hog, blocked)
        t.ok_flexure = "flexure" not in (bot, top)
        t.along_blocked = "anchor" in (bot, top) and t.ok_flexure
        t.crowded = "crowded" in (bot, top) and t.ok_flexure
        return t
    g_b, asf_b, asr_b, anc_b = bot
    g_t, asf_t, asr_t, anc_t = top
    d_lb = D - cover - layer - g_b.dia / 2.0
    d_top = D - cover - g_t.dia / 2.0
    for s in sag:
        s.as_flex = cf._as_flex(s.m, fck, fy, s.b, d_lb)

    # ------------------------------------------------------------------ shear along, at d from each face, over the width there
    shear: list[ShearSection] = []
    for x, where, inner in ((c1.lo - d_lb, "left of column 1", False), (c1.hi + d_top, "right of column 1", True),
                            (c2.lo - d_top, "left of column 2", True), (c2.hi + d_lb, "right of column 2", False)):
        if x <= 0.0 or x >= L or (inner and not (c1.hi < x < c2.lo)):
            continue
        m, v = st.moment(x), st.shear(x)
        steel = "top" if m < 0 else "bottom"
        g, d = (g_t, d_top) if steel == "top" else (g_b, d_lb)
        b = plan.width(x)
        tau = abs(v) * 1e3 / (b * d)
        shear.append(ShearSection(x, where, v, m, steel, d, b, tau, is456.tau_c(fck, 100.0 * g.eff / (b * d))))
    for band in bands:
        assert band.bars is not None
        band.v = band.q * band.w / 1000.0 * max(band.a_t - d_t, 0.0) / 1000.0
        band.tau = band.v * 1e3 / (band.w * d_t)
        band.tc = is456.tau_c(fck, 100.0 * band.bars.area / (band.w * d_t))
    d_p = (d_t + d_lb) / 2.0
    punch = cf.punching_zones(plan, st, d_p, plan.least)
    for p in punch:
        p.allow = p.ks * 0.25 * math.sqrt(fck)
    ok_shear = all(s.tau <= s.tc + 1e-12 for s in shear) and all(b.tau <= b.tc + 1e-12 for b in bands) and \
        all(p.tau <= p.allow + 1e-12 for p in punch)
    ok_nib = all(s.m <= nib_capacity(fck, s.b, D) + 1e-9 for s in nib)
    return Trial(D, d_t, d_lb, d_top, bands, dist, sag, nib, m_pos, x_pos, m_hog, x_hog, asf_b, asr_b, asf_t, asr_t, g_b, g_t, anc_b,
                 anc_t[0] if anc_t else (0.0, 0.0, 0.0), top_at(d_top), shear, punch, True, dist is not None, ok_shear, blocked, ok_nib=ok_nib)


def passes(t: Trial) -> bool:
    return t.ok_flexure and t.ok_bars and t.ok_shear and t.ok_nib and t.bottom is not None and t.top is not None and bool(t.bands)


def select_depth(inp: TrapezoidalFootingInput, plan: Plan, cover: float) -> tuple[Trial | None, Blocked]:
    """The least depth in 50 mm steps that passes (an entered depth as it is, unless it needs compression steel)."""
    why = Blocked()
    depths = [float(inp.depth_mm)] if inp.depth_mm else [float(d) for d in range(300, 3001, int(STEP))]
    st = Statics(plan, inp.load_factor)
    for D in depths:
        t = trial(inp, plan, st, D, cover)
        why.across = why.across or t.anchorage_blocked
        why.along = why.along or t.along_blocked
        why.crowded = why.crowded or t.crowded
        if passes(t):
            return t, why
        if inp.depth_mm and t.ok_flexure and t.bottom is not None and t.top is not None and t.bands:
            return t, why
    return None, why


def share(inp: TrapezoidalFootingInput, L: float) -> float:
    """B_2 / (B_1 + B_2) for the centroid on the resultant: 3 x_c / L - 1."""
    return 3.0 * (inp.left_end() + inp.resultant_offset()) / L - 1.0


def widths_for(inp: TrapezoidalFootingInput, L: float, W: float) -> tuple[float, float]:
    """(B_1, B_2) with the wider end W and the narrower in proportion, to the nearest 50 mm (half up)."""
    u = share(inp, L)
    narrow = max(math.floor(W * min(u, 1.0 - u) / max(u, 1.0 - u) / STEP + 0.5) * STEP, STEP)
    return (W, narrow) if u <= 0.5 else (narrow, W)


def exact_widths(inp: TrapezoidalFootingInput, L: float) -> tuple[float, float]:
    """B_1 and B_2 of the area needed with the centroid on the resultant, mm, unrounded."""
    A = (inp.p1_service_kn + inp.p2_service_kn) * (1 + inp.self_weight_pct / 100.0) / inp.sbc_kn_m2 * 1e6
    u = share(inp, L)
    return 2.0 * A / L * (1.0 - u), 2.0 * A / L * u


def least_wide(inp: TrapezoidalFootingInput, a: float, L: float) -> float:
    """The wider end in 50 mm steps from its exact value, the narrower in proportion: the first whose pressure is within limits with
    each column 50 mm inside each side (interpretation 134); infinite where none up to 20 m is."""
    W = math.ceil(max(exact_widths(inp, L)) / STEP - 1e-9) * STEP
    while W <= MAX_SIZE:
        plan = make_plan(inp, a, L, *widths_for(inp, L, W))
        if pressure_ok(inp, plan) and fits(plan):
            return W
        W += STEP
    return math.inf


@dataclass
class Outcome:
    plan: Plan
    trial: Trial
    W_bearing: float  # the wider end the bearing pressure needs
    widened: str = ""  # why it is wider than that: "anchorage" (the bars across), "crowded" (the bars along at the narrow end) or "both"


def design_plan(inp: TrapezoidalFootingInput, cover: float) -> tuple[Outcome | None, Blocked, bool]:
    """(outcome, why not, whether a plan within the pressure exists). The entered widths, or the least for the bearing pressure,
    widened in 50 mm steps (both ends in proportion) where the bars across cannot be developed within the projections or the bars
    along cannot pass the narrow end (interpretation 134)."""
    a, L = inp.left_end(), inp.length()
    if inp.widths():
        plan = make_plan(inp, a, L, float(inp.width_left_mm or 0.0), float(inp.width_right_mm or 0.0))
        t, why = select_depth(inp, plan, cover)
        return (Outcome(plan, t, max(plan.B1, plan.B2)) if t else None), why, True
    W0 = least_wide(inp, a, L)
    if math.isinf(W0):
        return None, Blocked(), False
    seen = Blocked()
    W = W0
    while W <= min(W0 + WIDEN_MAX, MAX_SIZE):
        plan = make_plan(inp, a, L, *widths_for(inp, L, W))
        if pressure_ok(inp, plan) and fits(plan):
            t, why = select_depth(inp, plan, cover)
            if t is not None:
                reason = "both" if seen.across and seen.crowded else "crowded" if seen.crowded else "anchorage"
                return Outcome(plan, t, W0, reason if W > W0 else ""), seen, True
            seen.merge(why)
            if not (why.across or why.crowded):
                return None, seen, True
        W += STEP
    return None, seen, True


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def design_trapezoidal_footing(inp: TrapezoidalFootingInput) -> dict[str, Any]:
    from app.modules.structural.domain import trapezoidal_footing_detailing as det

    sheet = CalcSheet()
    fck, fy = float(inp.fck), float(inp.fy)
    cover = effective_cover(inp)
    gamma = inp.load_factor

    sheet.section("1. Materials and durability")
    sheet.step("Input", "Concrete grade and steel", "f_ck, f_y", "", f"M{inp.fck}, Fe {inp.fy}", "")
    sheet.check("grade", f"{REF}, Table 5", f"Minimum grade for {inp.exposure.replace('_', ' ')} exposure",
                "f_ck", fck, ">=", "f_ck,min", is456.min_grade(inp.exposure), "N/mm2", 0, ratio=False)
    sheet.step(f"{REF}, Cl. 26.4.2.2 and Table 16" if inp.clear_cover_mm is None else "Input",
               "Clear cover: 50 mm for footings, and not less than Table 16", "c", "", cover, "mm", 0)
    sheet.check("cover", f"{REF}, Cl. 26.4.2.2", "Cover in a footing", "c", cover, ">=", "c_min",
                max(FOOTING_MIN_COVER, is456.nominal_cover(inp.exposure)), "mm", 0, ratio=False)

    # ------------------------------------------------------------------ plan
    sheet.section("2. Plan size")
    p = inp.p1_service_kn + inp.p2_service_kn
    er = inp.resultant_offset()
    a, L = inp.left_end(), inp.length()
    if inp.m1_service_knm or inp.m2_service_knm:
        sheet.step("Statics", "Resultant of the service loads and moments, from the centre of column 1 (clockwise moments move it right)",
                   "x_r = (P_2 s + M_1 + M_2) / (P_1 + P_2)",
                   f"({_n(inp.p2_service_kn, 1)} x {_n(inp.spacing_mm, 0)} + 1000 x ({_n(inp.m1_service_knm, 1)} + {_n(inp.m2_service_knm, 1)})) / "
                   f"{_n(p, 1)}", er, "mm", 0)
    else:
        sheet.step("Statics", "Resultant of the service loads, from the centre of column 1", "x_r = P_2 s / (P_1 + P_2)",
                   f"{_n(inp.p2_service_kn, 1)} x {_n(inp.spacing_mm, 0)} / {_n(p, 1)}", er, "mm", 0)
    if inp.left_end_mm is None:
        sheet.step("Interpretation 134", "Left end at the property line, on the outer face of column 1", "a = D_1/2", f"{_n(inp.column1_depth_mm, 0)}/2",
                   a, "mm", 0)
    else:
        sheet.step("Input", "Left end, at the property line, to the centre of column 1", "a", "", a, "mm", 0)
    x_res = a + er
    sheet.step("Statics", "Resultant from the left end", "x_R = a + x_r", f"{_n(a, 0)} + {_n(er, 1)}", x_res, "mm", 1)
    if inp.length_mm is None:
        sheet.step("Statics", "A rectangle centred on the resultant would end short of column 2's outer face", "2 x_R < a + s + D_2/2",
                   f"{_n(2 * x_res, 0)} < {_n(a + inp.spacing_mm + inp.column2_depth_mm / 2, 0)}", 2 * x_res, "mm", 0)
        sheet.step("Interpretation 134", "Length: the right end on the outer face of column 2, the shortest trapezoid and the least taper", "L = a + s + D_2/2",
                   f"{_n(a, 0)} + {_n(inp.spacing_mm, 0)} + {_n(inp.column2_depth_mm, 0)}/2", L, "mm", 0)
    else:
        sheet.step("Input", "Length", "L", "", L, "mm", 0)
    p_gross = p * (1 + inp.self_weight_pct / 100.0)
    sheet.step("Input", "Service loads and own-weight allowance", "(P_1 + P_2)(1 + alpha)", f"{_n(p, 1)} x (1 + {_n(inp.self_weight_pct, 0)}/100)",
               p_gross, "kN", 1)
    sheet.step("Statics", "Area needed", "A_req = (P_1 + P_2)(1 + alpha) / q_safe", f"{_n(p_gross, 1)} / {_n(inp.sbc_kn_m2, 0)}",
               p_gross / inp.sbc_kn_m2, "m2", 3)
    out, why, exists = design_plan(inp, cover)
    if out is None:
        if not exists:
            msg = ("No trapezoid up to 20 m wide carries these loads within the bearing pressure with each column 50 mm inside its sides: check "
                   "the loads, the soil and the length.")
        elif why.across or why.crowded:
            what = ", or ".join(text for seen, text in (
                (why.across, "the bars across cannot be developed beyond the column faces, even with end bends (Cl. 26.2.1)"),
                (why.crowded, "the bars along cannot pass the narrow end at the clear spacing of Cl. 26.3.2(a), in any size")) if seen)
            longer = L > least_length(a, inp.spacing_mm, inp.column2_depth_mm) + 1e-6
            msg = what[0].upper() + what[1:] + (": enter larger widths" + (" or a greater depth" if inp.depth_mm else "") + ", or leave them blank." if inp.widths() else
                                                f", in every footing up to {WIDEN_MAX:.0f} mm wider than the bearing needs: enter widths"
                                                + (", a shorter length for a gentler taper" if longer else "") + ", or use a strap footing.")
        elif why.along:
            msg = ("The bottom bars along cannot be developed beyond the column faces within the overhangs, even with end bends (Cl. 26.2.1): "
                   "enter a longer length.")
        elif inp.depth_mm:  # the reasons above are flagged only where the depth needs no compression steel
            msg = "The depth entered needs compression steel: increase it or leave it blank."
        else:
            msg = "No footing up to 3 m deep carries these loads: check the loads and the soil."
        return _stopped(sheet, msg)
    plan, t = out.plan, out.trial
    B1, B2 = plan.B1, plan.B2
    c1, c2 = plan.cols
    if inp.widths():
        sheet.step("Input", "Widths at the left and right ends", "B_1, B_2", "", f"{_n(B1, 0)}, {_n(B2, 0)}", "mm")
    else:
        e1, e2 = exact_widths(inp, L)
        u = share(inp, L)
        sheet.step("Interpretation 135", "Widths with the centroid on the resultant: B_1 + B_2 = 2 A_req / L, B_2/(B_1 + B_2) = 3 x_R/L - 1",
                   "B_1 = (2 A/L)(2 - 3 x_R/L), B_2 = (2 A/L)(3 x_R/L - 1)", f"2 A/L = {_n(e1 + e2, 1)}, 3 x_R/L - 1 = {_n(u, 4)}",
                   f"{_n(e1, 1)}, {_n(e2, 1)}", "mm")
        sheet.step("Selected", "Widths: the wider end in 50 mm steps, the narrower in proportion to the nearest 50 mm, the least whose pressure is "
                   "within limits with each column 50 mm inside each side", "B_1, B_2", "",
                   ", ".join(_n(w, 0) for w in widths_for(inp, L, out.W_bearing)), "mm")
        if out.widened:
            across, along = out.widened in ("anchorage", "both"), out.widened in ("crowded", "both")
            refs = ", ".join(r for ok, r in ((across, "Cl. 26.2.1, 34.2.4.3"), (along, "Cl. 26.3.2(a)")) if ok)
            whys = " and ".join(w for ok, w in ((across, "the bars across can be developed beyond the column faces"),
                                                (along, "the bars along pass the narrow end at the clear spacing")) if ok)
            sheet.step(f"{REF}, {refs}", f"Widened in 50 mm steps, both ends in proportion, until {whys}", "B_1, B_2",
                       f"wider end from {_n(out.W_bearing, 0)}", f"{_n(B1, 0)}, {_n(B2, 0)}", "mm")
            sheet.flag("info", f"The footing is {_n(max(B1, B2), 0)} mm wide at its wider end, more than the {_n(out.W_bearing, 0)} mm the bearing "
                               f"pressure needs, so that {whys}.")
    A_m2, xc, I_m4 = plan.area * 1e-6, plan.centroid, plan.inertia * 1e-12
    sheet.step("Geometry", "Area of the trapezoid", "A = (B_1 + B_2) L / 2", f"({_n(B1, 0)} + {_n(B2, 0)}) x {_n(L, 0)} / 2", A_m2, "m2", 3)
    sheet.step("Geometry", "Centroid from the left end", "x_c = L (B_1 + 2 B_2) / (3 (B_1 + B_2))",
               f"{_n(L, 0)} x ({_n(B1, 0)} + 2 x {_n(B2, 0)}) / (3 x {_n(B1 + B2, 0)})", xc, "mm", 1)
    sheet.step("Geometry", "Second moment of the plan about its centroid, across", "I = L^3 (B_1^2 + 4 B_1 B_2 + B_2^2) / (36 (B_1 + B_2))",
               f"L = {_n(L / 1000, 3)}, B_1 = {_n(B1 / 1000, 3)}, B_2 = {_n(B2 / 1000, 3)} m", I_m4, "m4", 4)
    e = eccentricity(plan)
    sheet.step("Statics", "Eccentricity of the loads from the centroid", "e = x_R - x_c", f"{_n(x_res, 1)} - {_n(xc, 1)}", e, "mm", 1)
    q_left, q_right = service_pressures(inp, plan)
    q_max, q_min = max(q_left, q_right), min(q_left, q_right)
    sheet.step("Statics", "Service pressures at the left and right ends", "q = (P_1 + P_2)(1 + alpha)/A -/+ (P_1 + P_2) e x_c/I, ... (L - x_c)",
               f"A = {_n(A_m2, 3)} m2, I = {_n(I_m4, 4)} m4", f"{_n(q_left, 1)}, {_n(q_right, 1)}", "kN/m2")
    sheet.check("bearing_soil", "Soil", "Largest pressure within the safe bearing pressure", "q_max", q_max, "<=", "q_safe", inp.sbc_kn_m2, "kN/m2", 1)
    sheet.check("contact", "Soil", "No loss of contact (smallest pressure not negative)", "q_min", q_min, ">=", "0", 0.0, "kN/m2", 1, ratio=False)
    sheet.step("Geometry", "Width under the outer and inner faces of each column", "B(x) = B_1 + (B_2 - B_1) x / L",
               f"x = {_n(c1.lo, 0)}, {_n(c1.hi, 0)}; {_n(c2.lo, 0)}, {_n(c2.hi, 0)}",
               ", ".join(_n(plan.width(x), 0) for x in (c1.lo, c1.hi, c2.lo, c2.hi)), "mm")
    sheet.step("Geometry", "Slope of each side to the long axis, and its cosine", "tan phi = |B_1 - B_2| / (2 L)",
               f"|{_n(B1, 0)} - {_n(B2, 0)}| / (2 x {_n(L, 0)})", f"{_n(plan.tan, 4)}, {_n(plan.cos, 4)}", "")

    # ------------------------------------------------------------------ along
    st = Statics(plan, gamma)
    sheet.section("3. Bending along the footing")
    sheet.step(f"{REF}, Table 18", "Factored column loads", "P_u1, P_u2 = gamma_f P", f"gamma_f = {_n(gamma)}", f"{_n(st.pu[0], 1)}, {_n(st.pu[1], 1)}", "kN")
    if any(st.mu):
        sheet.step(f"{REF}, Table 18", "Factored column moments along, clockwise positive", "M_u1, M_u2 = gamma_f M", f"gamma_f = {_n(gamma)}",
                   f"{_n(st.mu[0], 1)}, {_n(st.mu[1], 1)}", "kN m")
    sheet.step("Interpretation 135", "Factored net pressure at the left and right ends, varying linearly, from the column loads and moments only",
               "q_u = P_u/A + P_u e (x - x_c)/I", f"P_u = {_n(sum(st.pu), 1)} kN", f"{_n(st.q(0), 2)}, {_n(st.q(L), 2)}", "kN/m2")
    sheet.step("Interpretation 135", "The soil's line load at the left and right ends", "w = q_u B(x)", "",
               f"{_n(st.line(0), 1)}, {_n(st.line(L), 1)}", "kN/m")
    sheet.step(f"{REF}, Cl. 34.2.3.2", "Moments at the column faces (sagging positive, tension at the bottom)",
               "M_x = int w(t) (x - t) dt - P_u (x - x_c)" + (" + M_u" if any(st.mu) else ""),
               f"x = {', '.join(_n(x, 0) for x in st.faces())} mm", ", ".join(_n(st.moment(x), 1) for x in st.faces()), "kN m")
    sheet.step("Statics", "Greatest hogging between the columns, where the shear is nil", "M_hog at V = 0", f"x = {_n(t.x_hog, 0)} mm", -t.m_hog, "kN m", 1)
    sheet.step("Selected" if not inp.depth_mm else "Input",
               "Depth: the least in 50 mm steps that needs no compression steel and no shear steel" if not inp.depth_mm else "Depth", "D", "", t.D, "mm", 0)
    sheet.check("edge", f"{REF}, Cl. 34.1.2", "Thickness at the edge of a footing on soil", "D", t.D, ">=", "D_edge,min", EDGE_MIN, "mm", 0, ratio=False)
    assert t.bottom is not None and t.top is not None
    gb, gt = t.bottom, t.top
    dia_t = t.bands[0].bars.dia if t.bands[0].bars else 0
    sheet.step("Geometry", f"Effective depths: bars across (bottom, outer, T{dia_t}), along (bottom, inner, T{gb.dia}), along (top, T{gt.dia})",
               "d_t, d_b, d_top", f"D = {_n(t.D, 0)}, c = {_n(cover, 0)}", f"{_n(t.d_t, 1)}, {_n(t.d_lb, 1)}, {_n(t.d_top, 1)}", "mm")
    ld_cache: dict[int, float] = {}

    def ld(dia: int) -> float:
        ld_cache.setdefault(dia, is456.development_length(dia, fck, fy))
        return ld_cache[dia]

    b_widest = max(B1, B2)
    for sg in t.sag:
        sheet.check(f"mulim_bottom_{sg.x:.0f}", f"{REF}, Annex G-1.1(c)", f"Bars along, bottom: no compression steel at the face x = {sg.x:.0f}, "
                    f"B = {sg.b:.0f}", "M", sg.m, "<=", "M_u,lim", is456.limiting_moment(fck, fy, sg.b, t.d_lb) / 1e6, "kN m", 2)
        sheet.step(f"{REF}, Annex G-1.1(b)", f"Bars along, bottom: steel for the moment at x = {sg.x:.0f} over the width there", "A_s",
                   f"M = {_n(sg.m, 1)}, B = {_n(sg.b, 0)}, d = {_n(t.d_lb, 1)}", sg.as_flex, "mm2", 0)
    for sg in t.nib:
        sheet.check(f"nib_{sg.x:.0f}", f"{REF}, Cl. 6.2.2", f"The nib beyond the face at x = {sg.x:.0f}, shorter than the cover so that no bar "
                    "reaches it: its moment within the cracking moment of the plain section (interpretation 136)", "M", sg.m, "<=",
                    "0.7 sqrt(f_ck) B D^2/6", nib_capacity(fck, sg.b, t.D), "kN m", 2)
    lim, top = st.greatest_ratio(), t.top_at
    assert top is not None
    sheet.check("mulim_top", f"{REF}, Annex G-1.1(c)", "Bars along, top: no compression steel at any section between the columns, each over its "
                f"width; the greatest M/B at x = {lim.x:.0f}, B = {lim.b:.0f} (interpretation 136)", "M", lim.m, "<=", "M_u,lim",
                is456.limiting_moment(fck, fy, lim.b, t.d_top) / 1e6, "kN m", 2)
    sheet.step(f"{REF}, Annex G-1.1(b)", "Bars along, top: steel for the moment at every section between the columns over the width there; the most "
               f"at x = {top.x:.0f} (interpretation 136)", "A_s", f"M = {_n(top.m, 1)}, B = {_n(top.b, 0)}, d = {_n(t.d_top, 1)}", t.as_flex_top,
               "mm2", 0)
    rmin = "0.15" if fy <= 250 else "0.12"
    for name, asr, g, d in (("bottom", t.as_bottom, gb, t.d_lb), ("top", t.as_top, gt, t.d_top)):
        sheet.step(f"{REF}, Cl. 26.5.2.1", f"Bars along, {name}: steel required, not less than {rmin} percent of the widest section, which every bar "
                   "crosses (interpretation 136)", "A_s,req", f"B = {_n(b_widest, 0)}", asr, "mm2", 0)
        sheet.step("Interpretation 137", f"Bars along, {name}: {g.n} T{g.dia}, fanned from end to end, evenly spread across every section; the part "
                   "along the axis, A_s cos phi", "A_s,prov cos phi", f"{g.n} x {_n(bar_area(g.dia), 1)} x {_n(plan.cos, 4)}", g.eff, "mm2", 0)
        sheet.check(f"as_{name}", f"{REF}, Cl. 26.5.2.1", f"Bars along, {name}: steel provided", "A_s,req", asr, "<=", "A_s,prov cos phi", g.eff, "mm2", 0)
        sheet.check(f"spacing_{name}", f"{REF}, Cl. 26.3.3(b)", f"Bars along, {name}: spacing at the wide end", "s", g.s_wide, "<=", "s_max",
                    sl.max_spacing_main(d), "mm", 0)
        sheet.check(f"clear_{name}", f"{REF}, Cl. 26.3.2(a)", f"Bars along, {name}: clear spacing at the narrow end, square to the bars",
                    "s cos phi - phi", g.s_narrow * plan.cos - g.dia, ">=", "s_clear,min", is456.min_clear_bar_spacing_horizontal(g.dia, inp.max_aggregate_mm),
                    "mm", 0, ratio=False)
    sheet.step(f"{REF}, Cl. 26.2.1", "Development lengths at the full design stress", "L_d = phi 0.87 f_y / (4 tau_bd)",
               ", ".join(f"T{dd}" for dd in sorted({gb.dia, gt.dia})), ", ".join(_n(ld(dd), 0) for dd in sorted({gb.dia, gt.dia})), "mm", 0)
    for x, req, avail in t.anchor_bottom:
        sheet.check(f"anchor_bottom_{x:.0f}", f"{REF}, Cl. 26.2.1" + (", 26.2.2.1(b)" if gb.bent else ""),
                    f"Bottom bars along developed beyond the face at x = {x:.0f}, at the stress there" + (", with end bends" if gb.bent else ""),
                    "L_d sigma_s/(0.87 f_y)", req, "<=", "available", bent_value(avail, gb.dia, fy) if gb.bent else avail, "mm", 0)
    if t.m_hog > 1e-9:
        x_a, req, avail = t.anchor_top
        sheet.check("anchor_top", f"{REF}, Cl. 26.2.1" + (", 26.2.2.1(b)" if gt.bent else ""),
                    "Top bars developed each side of every section between the columns, at the stress there; the least margin at "
                    f"x = {x_a:.0f}" + (", with end bends" if gt.bent else ""),
                    "L_d sigma_s/(0.87 f_y)", req, "<=", "available", bent_value(avail, gt.dia, fy) if gt.bent else avail, "mm", 0)

    # ------------------------------------------------------------------ across
    sheet.section("4. Bending across, under each column")
    for i, (band, c, pu) in enumerate(zip(t.bands, plan.cols, st.pu, strict=True), start=1):
        g = band.bars
        assert g is not None
        sheet.step("Interpretation 96", f"Band under column {i}: its depth plus 0.75 d_t each side, within the footing and the gap", "w",
                   f"{_n(c.D, 0)} + 1.5 x {_n(t.d_t, 1)}, from x = {_n(band.lo, 0)} to {_n(band.hi, 0)}", band.w, "mm", 0)
        sheet.step("Geometry", f"Band {i}: its widest and narrowest sections", "B_w, B_n", f"x = {_n(band.lo, 0)}, {_n(band.hi, 0)}",
                   f"{_n(band.b_wide, 0)}, {_n(band.b_narrow, 0)}", "mm")
        sheet.step("Interpretation 138", f"Column {i}: its load over the band's area", "q_b = P_u / (w (B_w + B_n)/2)",
                   f"{_n(pu, 1)} / ({_n(band.w / 1000, 3)} x {_n((band.b_wide + band.b_narrow) / 2000, 3)})", band.q, "kN/m2", 2)
        sheet.step(f"{REF}, Cl. 34.2.3.2", f"Column {i}: moment at its face, for the band's widest strip (interpretation 138)",
                   "M_t = q_b w a_t^2 / 2, a_t = (B_w - b)/2", f"{_n(band.q, 2)} x {_n(band.w / 1000, 3)} x {_n(band.a_t / 1000, 3)}^2 / 2",
                   band.m, "kN m", 2)
        sheet.check(f"mulim_band{i}", f"{REF}, Annex G-1.1(c)", f"Band {i}: no compression steel", "M_t", band.m, "<=", "M_u,lim",
                    is456.limiting_moment(fck, fy, band.w, t.d_t) / 1e6, "kN m", 2)
        sheet.step(f"{REF}, Annex G-1.1(b), Cl. 26.5.2.1", f"Band {i}: steel for the moment, not less than the minimum", "A_s,req",
                   f"A_s = {_n(band.as_flex, 0)}", band.as_req, "mm2", 0)
        sheet.check(f"as_band{i}", f"{REF}, Cl. 26.5.2.1", f"Band {i}: {g.n} T{g.dia} at {g.s:.0f}", "A_s,req", band.as_req, "<=", "A_s,prov", g.area, "mm2", 0)
        sheet.check(f"spacing_band{i}", f"{REF}, Cl. 26.3.3(b)", f"Band {i}: spacing", "s", g.s, "<=", "s_max", sl.max_spacing_main(t.d_t), "mm", 0)
        what = (f"Band {i}: each bar developed beyond the column face at the stress of its own strip, ending c/cos phi inside the sloping side "
                f"(interpretation 138); the least margin at x = {band.x_dev:.0f}")
        if g.bent:
            r_b = bend_radius(g.dia, fy)
            sheet.check(f"anchor_band{i}", f"{REF}, Cl. 26.2.1, 26.2.2.1(b)", f"{what}, with end bends (r = {r_b:.0f})", "L_d sigma_s/(0.87 f_y)",
                        band.ld_req, "<=", "(B(x) - b)/2 - c/cos phi - (r + phi) + 8 phi", bent_value(band.avail, g.dia, fy), "mm", 0)
        else:
            sheet.check(f"anchor_band{i}", f"{REF}, Cl. 26.2.1, 34.2.4.3", what, "L_d sigma_s/(0.87 f_y)", band.ld_req, "<=",
                        "(B(x) - b)/2 - c/cos phi", band.avail, "mm", 0)
    assert t.dist is not None
    sheet.step(f"{REF}, Cl. 26.5.2.1, 26.3.3(b)", f"Across, outside the bands: the minimum steel, T{t.dist.dia} at {t.dist.s:.0f}", "A_s,min",
               f"{rmin} percent of 1000 x {_n(t.D, 0)}", sl.min_steel(1000.0, t.D, fy), "mm2/m", 0)

    # ------------------------------------------------------------------ shear
    sheet.section("5. Shear")
    for sc in t.shear:
        sheet.step(f"{REF}, Cl. 34.2.4.1(a)", f"One-way shear along, at d from the face, {sc.where}, x = {sc.x:.0f} ({sc.steel} bars in tension), over the "
                   f"width there", "V_u", f"M = {_n(sc.m, 1)} kN m, B = {_n(sc.b, 0)}", abs(sc.v), "kN", 1)
        sheet.check(f"shear_{sc.x:.0f}", f"{REF}, Cl. 34.2.4.1(a), Table 19", f"One-way shear, {sc.where}", "tau_v = V_u/(B d)", sc.tau, "<=", "tau_c",
                    sc.tc, "N/mm2", 3)
    for i, band in enumerate(t.bands, start=1):
        if band.a_t > t.d_t:
            sheet.check(f"shear_band{i}", f"{REF}, Cl. 34.2.4.1(a), Table 19", f"One-way shear across, band {i}, at d from the column face",
                        "tau_v = q_b (a_t - d)/d", band.tau, "<=", "tau_c", band.tc, "N/mm2", 3)
    for pz in t.punching:
        who = " and ".join(f"column {i + 1}" for i in pz.cols)
        sheet.step(f"{REF}, Cl. 31.6.1", f"Punching around {who}: perimeter at d/2 from the faces, within the ends and the sloping sides "
                   "(interpretation 139)", "b_0", f"d = {_n(pz.d, 1)}", pz.b0, "mm", 0)
        sheet.step(f"{REF}, Cl. 31.6.1", f"Punching shear around {who}: the load less the pressure within the perimeter", "V_p", "", pz.vp, "kN", 1)
        sheet.check(f"punching_{'_'.join(str(i + 1) for i in pz.cols)}", f"{REF}, Cl. 31.6.3", f"Punching shear around {who}", "tau_v", pz.tau, "<=",
                    "k_s 0.25 sqrt(f_ck)", pz.allow, "N/mm2", 3)

    # ------------------------------------------------------------------ bearing
    sheet.section("6. Transfer of load at the base of the columns")
    bearing = []
    for i, (c, pu) in enumerate(zip(plan.cols, st.pu, strict=True), start=1):
        bc = plan.least(c.lo, c.hi)
        ratio = min(2.0 * min(c.x, L - c.x) / c.D, bc / c.b, 1.0 + 4.0 * t.D / max(c.b, c.D), 2.0)
        allow = 0.45 * fck * ratio
        sigma = pu * 1e3 / (c.b * c.D)
        bearing.append((sigma, allow, ratio))
        sheet.step(f"{REF}, Cl. 34.4", f"Column {i}: allowable bearing, A_1 within the footing at 1 in 2, sqrt(A_1/A_2) not more than 2 "
                   "(interpretation 139)", "0.45 f_ck sqrt(A_1/A_2)",
                   f"sqrt(A_1/A_2) = min(2 min(x, L - x)/D, B_c/b, 1 + 4 D/max(b, D), 2) = {_n(ratio, 3)}, B_c = {_n(bc, 0)}", allow, "N/mm2", 2)
        sheet.check(f"bearing{i}", f"{REF}, Cl. 34.4", f"Bearing at the base of column {i}", "sigma = P_u/(b D)", sigma, "<=", "sigma_allow", allow, "N/mm2", 2)
        if sigma > allow:
            sheet.flag("warning", f"Bearing under column {i} exceeds the allowable by {(sigma - allow) * c.b * c.D / 1e3:.0f} kN: carry the excess on "
                                  "column bars or dowels continued into the footing, or raise the concrete grade.", f"{REF}, Cl. 34.4")
        sheet.step(f"{REF}, Cl. 34.4.3", f"Column {i}: bars or dowels continued into the footing, at least 0.5 percent of the column", "A_s,dowel,min",
                   "", 0.005 * c.b * c.D, "mm2", 0)

    # ------------------------------------------------------------------ flags and outputs
    sheet.flag("info", "The footing is taken as rigid: the soil pressure varies linearly along it and is uniform across it.")
    sheet.flag("info", "One-way shear uses tau_c of Table 19 without the enhancement for slabs, which is on the safe side.")
    sheet.flag("info", f"The sides slope at {math.degrees(math.atan(plan.tan)):.1f} degrees to the axis. The bars along fan from end to end, evenly "
                       "spread across each section; the bars across are cut to the width at their place.")
    if inp.depth_mm and not t.ok_shear:
        sheet.flag("warning", "The depth entered fails a shear check: increase it, or leave it blank for the engine to choose.")
    if inp.m1_service_knm or inp.m2_service_knm:
        sheet.flag("info", "The column moments are one load case as entered. Moments that reverse (wind, earthquake) need a design for each sense.")
        sheet.flag("info", "Punching is checked for the column loads: the part of a column's moment that the joint carries by eccentric shear on "
                           "the perimeter is not added (interpretation 133).")
    if abs(e) > 1.0:
        sheet.flag("info", f"The resultant is {abs(e):.0f} mm from the centroid of the footing, so the pressure varies along it; the design uses that "
                           "variation.")
    reinforcement = det.reinforcement(inp, plan, t, cover)
    founding = inp.founding_depth_mm
    if founding is not None and founding < reinforcement["D"]:
        sheet.flag("warning", f"The founding depth {founding:.0f} mm is less than the footing's depth {reinforcement['D']:.0f} mm: the footing would "
                              "stand above the ground, so the excavation and backfill are not measured.")
        founding = None
    bbs = det.bar_schedule(inp, reinforcement)
    quantities = det.quantities(inp, reinforcement, bbs, founding)
    drawing = det.drawing(inp, reinforcement)
    charts = cf._charts(st)
    charts[0]["note"] = charts[0]["note"].replace("Sagging", "The soil's line load follows the width. Sagging")

    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    p_ratio = max(pz.tau / pz.allow for pz in t.punching)
    key_results = [
        {"label": "Size L x B_1/B_2 x D", "sym": "", "value": f"{L:.0f} x {B1:.0f}/{B2:.0f} x {t.D:.0f}", "unit": "mm", "dp": 0},
        {"label": "Left end to column 1", "sym": "a", "value": a, "unit": "mm", "dp": 0},
        {"label": "Largest pressure", "sym": "q_max", "value": round(q_max, 1), "unit": "kN/m2", "dp": 1},
        {"label": "Bottom bars along", "sym": "", "value": reinforcement["bottom"]["label"], "unit": "", "dp": 0},
        {"label": "Top bars along", "sym": "", "value": reinforcement["top"]["label"], "unit": "", "dp": 0},
        {"label": "Bars across, bands", "sym": "", "value": " / ".join(b["label"] for b in reinforcement["bands"]), "unit": "", "dp": 0},
        {"label": "Punching ratio", "sym": "", "value": round(p_ratio, 3), "unit": "", "dp": 3},
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
        {"label": "Concrete", "sym": "", "value": quantities["concrete_m3"], "unit": "m3", "dp": 3},
    ]

    def fan(g: Fan) -> dict[str, Any]:
        return {"dia": g.dia, "n": g.n, "as_prov": round(g.area, 4), "as_eff": round(g.eff, 4), "s_wide": round(g.s_wide, 3),
                "s_narrow": round(g.s_narrow, 3), "bent": g.bent}

    data = {
        "cover": cover, "L": L, "B1": B1, "B2": B2, "a": a, "D": t.D, "x1": c1.x, "x2": c2.x, "x_r": round(er, 6), "x_res": round(x_res, 6),
        "area": round(A_m2, 9), "x_c": round(xc, 6), "inertia": round(I_m4, 9), "e": round(e, 6), "tan_phi": round(plan.tan, 9),
        "cos_phi": round(plan.cos, 9), "W_bearing": out.W_bearing, "widened": out.widened,
        "q_left": round(q_left, 6), "q_right": round(q_right, 6), "q_max": round(q_max, 6), "q_min": round(q_min, 6),
        "q_u_left": round(st.q(0), 6), "q_u_right": round(st.q(L), 6), "w_left": round(st.line(0), 6), "w_right": round(st.line(L), 6),
        "pu1": round(st.pu[0], 6), "pu2": round(st.pu[1], 6), "mu1": round(st.mu[0], 6), "mu2": round(st.mu[1], 6),
        "faces": st.faces(), "b_faces": [round(plan.width(x), 6) for x in st.faces()], "m_faces": [round(st.moment(x), 6) for x in st.faces()],
        "v_faces": [round(st.shear(x), 6) for x in st.faces()],
        "m_pos": round(t.m_pos, 6), "x_pos": t.x_pos, "m_hog": round(t.m_hog, 6), "x_hog": round(t.x_hog, 3),
        "top_at": {"x": round(top.x, 6), "m": round(top.m, 6), "b": round(top.b, 6)},
        "lim_top": {"x": round(lim.x, 6), "m": round(lim.m, 6), "b": round(lim.b, 6)},
        "sag": [{"x": s.x, "m": round(s.m, 6), "b": round(s.b, 6), "as_flex": round(s.as_flex, 4)} for s in t.sag],
        "d_t": round(t.d_t, 3), "d_b": round(t.d_lb, 3), "d_top": round(t.d_top, 3),
        "dia_bottom": gb.dia, "dia_top": gt.dia, "dia_across": dia_t, "dia_dist": t.dist.dia,
        "as_flex_bottom": round(t.as_flex_bottom, 4), "as_bottom": round(t.as_bottom, 4), "bottom": fan(gb),
        "as_flex_top": round(t.as_flex_top, 4), "as_top": round(t.as_top, 4), "top": fan(gt),
        "anchor_bottom": [[x, round(r, 3), round(av, 3)] for x, r, av in t.anchor_bottom],
        "anchor_top": [round(t.anchor_top[0], 6), round(t.anchor_top[1], 3), round(t.anchor_top[2], 3)],
        "bands": [{"lo": round(b.lo, 3), "hi": round(b.hi, 3), "w": round(b.w, 3), "b_wide": round(b.b_wide, 6), "b_narrow": round(b.b_narrow, 6),
                   "q": round(b.q, 6), "a_t": round(b.a_t, 6), "x_dev": round(b.x_dev, 3), "m": round(b.m, 6), "as_flex": round(b.as_flex, 4), "as_req": round(b.as_req, 4),
                   "as_prov": round(b.bars.area, 4) if b.bars else 0, "n": b.bars.n if b.bars else 0, "s": b.bars.s if b.bars else 0,
                   "bent": b.bars.bent if b.bars else False, "ld_req": round(b.ld_req, 3), "avail": round(b.avail, 3), "v": round(b.v, 6),
                   "tau": round(b.tau, 6), "tc": round(b.tc, 6)} for b in t.bands],
        "s_dist": t.dist.s,
        "shear": [{"x": round(s.x, 3), "where": s.where, "v": round(s.v, 6), "m": round(s.m, 6), "steel": s.steel, "d": round(s.d, 3),
                   "b": round(s.b, 6), "tau": round(s.tau, 6), "tc": round(s.tc, 6)} for s in t.shear],
        "punching": [{"cols": [i + 1 for i in pz.cols], "b0": round(pz.b0, 3), "vp": round(pz.vp, 6), "tau": round(pz.tau, 6), "ks": round(pz.ks, 6),
                      "allow": round(pz.allow, 6), "d": round(pz.d, 3)} for pz in t.punching],
        "bearing": [{"sigma": round(s, 6), "allow": round(al, 6), "ratio": round(r, 6)} for s, al, r in bearing],
    }
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok), "checks_total": len(checks), "max_utilisation": max(utils) if utils else None,
        "key_results": key_results, "data": data, "reinforcement": reinforcement, "sheet": sheet.to_dict(), "bbs": bbs,
        "quantities": quantities, "drawing": drawing, "charts": charts,
    }


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped", "stop_message": message,
        "checks_passed": sum(1 for c in sheet.checks() if c.ok), "checks_total": len(sheet.checks()), "max_utilisation": None, "key_results": [],
        "data": {}, "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }
