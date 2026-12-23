"""Rectangular combined footing of uniform depth under two rectangular columns, to IS 456:2000.

The columns stand on the footing's long axis, column 1 to the left. The plan is centred on the resultant of the
column loads, so the pressure is uniform but for the 50 mm rounding of the length; the left end may be fixed (a
property line). Along the length the footing is a beam on the soil pressure, hogging between the columns and sagging
under them and in the overhangs. Across, each column's load is carried in a band of steel under it.

Design, with the factored net pressure from the column loads (own weight acts against its own reaction):

* bending along the length at the faces of the columns and at the greatest hogging between them (Cl. 34.2.3.2);
  bottom bars and top bars over the whole width, at least the minimum of Cl. 26.5.2.1;
* bending across under each column: the column's load spread over the width, moment at the face of the column, in a
  band the column's length plus 0.75 d each side (interpretation 96), minimum steel elsewhere;
* one-way shear at d from the faces of the columns, along and across (Cl. 34.2.4.1(a)), and punching at d/2 around
  each column (Cl. 31.6, 34.2.4.1(b)), the perimeter cut by the footing's ends or merged where two of them overlap;
  with the share of the moment about each perimeter's centroid carried by eccentric shear (Cl. 31.3.3, 31.6.2.2,
  1.4.0): the columns' moments, their loads' offset from the centroid and the pressure within (interpretation 133);
* development of every bar group beyond its critical sections at the stress there (Cl. 26.2.1, 34.2.4.3), with
  90 degree end bends where straight bars fall short (Cl. 26.2.2.1(b));
* bearing at the base of each column (Cl. 34.4), edge thickness (Cl. 34.1.2), cover (Cl. 26.4.2.2);
* with moments across or horizontal shears at the column bases (1.3.0): the service pressure at the corners, the moment
  of each shear about the underside, each band designed for its heavier side, sliding (Cl. 20.2) and overturning
  (Cl. 20.1) where the dead loads are given.

Worked example (the defaults): columns 400 x 400 (900 kN) and 450 x 450 (1200 kN) at 3.6 m, safe bearing pressure
200 kN/m2, 10 percent for own weight, M25 / Fe 415. tests/handcheck/check_combined_footing.py reproduces it.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engineering import is456, punching
from app.engineering import is456_slabs as sl
from app.engineering.rebar import bar_area, bend_radius
from app.engineering.trace import CalcSheet
from app.modules.structural.domain import earthwork as ew
from app.modules.structural.domain.footing import FOOTING_BAR_DIAMETERS, FOOTING_MIN_COVER, PRACTICAL_MIN_SPACING, bars_across, bent_value

ELEMENT_TYPE = "combined_footing"
ENGINE_VERSION = "1.5.0"
CODE_BASIS = ("IS 456:2000", "IS 875 (Part 1):1987", "IS 2502:1963")
REF = is456.CODE

EDGE_MIN = 150.0  # Cl. 34.1.2, footings on soil
STEP = 50.0  # plan and depth in 50 mm steps
GRID = 25.0  # the left end is set out in 25 mm steps
MIN_GAP = 300.0  # clear distance between the columns
BAND_SPREAD = 0.75  # the band under a column reaches 0.75 d beyond each face (interpretation 96)
MAX_SIZE = 20000.0
CONCRETE_WEIGHT = 25.0  # kN/m3, IS 875 (Part 1): the footing's own weight for sliding and overturning


def _f(default: Any, title: str, group: str, unit: str = "", labels: dict[str, str] | None = None, blank: str | None = None, **kw: Any) -> Any:
    """A field with the property grid's metadata; ``blank`` is what an empty optional field means (the grid shows "auto" without it)."""
    extra: dict[str, Any] = {"group": group, "unit": unit}
    if labels:
        extra["labels"] = labels
    if blank:
        extra["blank"] = blank
    return Field(default, title=title, json_schema_extra=extra, **kw)


class CombinedFootingInput(BaseModel):
    """Everything the combined footing engine reads. Lengths in mm, loads in kN, pressures in kN/m2."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("CF1", "Footing mark", "Member", min_length=1, max_length=40)
    column1_width_mm: float = _f(400, "Column 1 width b_1", "Column 1 (left)", "mm", ge=150, le=2000, description="Across the footing")
    column1_depth_mm: float = _f(400, "Column 1 depth D_1", "Column 1 (left)", "mm", ge=150, le=3000, description="Along the footing")
    p1_service_kn: float = _f(900, "Column 1 service load", "Column 1 (left)", "kN", gt=0, le=1e5, description="Dead + imposed, unfactored")
    m1_service_knm: float = _f(0, "Column 1 moment along", "Column 1 (left)", "kN m", ge=-1e5, le=1e5,
                               description="Service, in the plane of the length; positive clockwise with column 1 on the left (pushes the right side down)")
    m1_across_knm: float = _f(0, "Column 1 moment across", "Column 1 (left)", "kN m", ge=-1e5, le=1e5,
                              description="Service, in the plane of the width; positive pushes the top edge of the plan down")
    h1_along_kn: float = _f(0, "Column 1 shear along", "Column 1 (left)", "kN", ge=-1e5, le=1e5,
                            description="Horizontal, service, at the top of the footing; positive to the right, toward column 2")
    h1_across_kn: float = _f(0, "Column 1 shear across", "Column 1 (left)", "kN", ge=-1e5, le=1e5,
                             description="Horizontal, service, at the top of the footing; positive toward the top edge of the plan")
    pd1_service_kn: float | None = _f(None, "Column 1 dead load", "Column 1 (left)", "kN", blank="none", ge=0, le=1e5,
                                      description="The dead part of the service load, for sliding and overturning (Cl. 20). Blank: not checked")
    column2_width_mm: float = _f(450, "Column 2 width b_2", "Column 2 (right)", "mm", ge=150, le=2000, description="Across the footing")
    column2_depth_mm: float = _f(450, "Column 2 depth D_2", "Column 2 (right)", "mm", ge=150, le=3000, description="Along the footing")
    p2_service_kn: float = _f(1200, "Column 2 service load", "Column 2 (right)", "kN", gt=0, le=1e5, description="Dead + imposed, unfactored")
    m2_service_knm: float = _f(0, "Column 2 moment along", "Column 2 (right)", "kN m", ge=-1e5, le=1e5,
                               description="Service, in the plane of the length; positive clockwise with column 1 on the left (pushes the right side down)")
    m2_across_knm: float = _f(0, "Column 2 moment across", "Column 2 (right)", "kN m", ge=-1e5, le=1e5,
                              description="Service, in the plane of the width; positive pushes the top edge of the plan down")
    h2_along_kn: float = _f(0, "Column 2 shear along", "Column 2 (right)", "kN", ge=-1e5, le=1e5,
                            description="Horizontal, service, at the top of the footing; positive to the right, toward column 2")
    h2_across_kn: float = _f(0, "Column 2 shear across", "Column 2 (right)", "kN", ge=-1e5, le=1e5,
                             description="Horizontal, service, at the top of the footing; positive toward the top edge of the plan")
    pd2_service_kn: float | None = _f(None, "Column 2 dead load", "Column 2 (right)", "kN", blank="none", ge=0, le=1e5,
                                      description="The dead part of the service load, for sliding and overturning (Cl. 20). Blank: not checked")
    spacing_mm: float = _f(3600, "Column spacing", "Columns", "mm", ge=600, le=15000, description="Centre to centre, along the footing")

    load_factor: float = _f(1.5, "Load factor", "Loading", "", ge=1.0, le=2.0, description="For design of the concrete, Table 18")
    self_weight_pct: float = _f(10, "Allowance for own weight", "Loading", "%", ge=0, le=40, description="Footing and backfill, for sizing only")
    sbc_kn_m2: float = _f(200, "Safe bearing pressure", "Soil", "kN/m2", gt=0, le=5000, description="Net, from the soil investigation")
    founding_depth_mm: float | None = _f(None, "Founding depth", "Soil", "mm", blank="none", ge=300, le=10000,
                                         description="Ground to the underside of the footing, for the excavation and backfill. Blank: not measured")
    friction: float = _f(0.5, "Friction at the base", "Soil", "", ge=0.2, le=1.0,
                         description="Coefficient of friction between the footing and the soil, for sliding, from the soil investigation")
    pcc_thickness_mm: float = ew.pcc_thickness_field()
    pcc_margin_mm: float = ew.pcc_margin_field()
    working_space_mm: float = ew.working_space_field()
    side_slope: float = ew.side_slope_field()

    left_end_mm: float | None = _f(None, "Left end to column 1", "Size", "mm", ge=75, le=10000,
                                   description="From the left end to the centre of column 1, e.g. at a property line. Blank: chosen by the engine")
    length_mm: float | None = _f(None, "Length L", "Size", "mm", ge=1000, le=MAX_SIZE, description="Blank: centred on the resultant of the loads")
    width_mm: float | None = _f(None, "Width B", "Size", "mm", ge=500, le=MAX_SIZE, description="Blank: the least the bearing pressure allows")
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

    def horizontal(self) -> bool:
        return any((self.h1_along_kn, self.h1_across_kn, self.h2_along_kn, self.h2_across_kn))

    def across(self) -> bool:
        """Whether anything acts across: a moment or a horizontal shear in the plane of the width."""
        return any((self.m1_across_knm, self.m2_across_knm, self.h1_across_kn, self.h2_across_kn))

    def dead_loads(self) -> bool:
        return self.pd1_service_kn is not None and self.pd2_service_kn is not None

    @model_validator(mode="after")
    def _consistent(self) -> CombinedFootingInput:
        s, d1, d2 = self.spacing_mm, self.column1_depth_mm, self.column2_depth_mm
        for i, (pd, p) in enumerate(((self.pd1_service_kn, self.p1_service_kn), (self.pd2_service_kn, self.p2_service_kn)), start=1):
            if pd is not None and pd > p + 1e-9:
                raise ValueError(f"Column {i}'s dead load cannot be more than its service load.")
        if (self.pd1_service_kn is None) != (self.pd2_service_kn is None):
            raise ValueError("Enter the dead load of both columns, or of neither.")
        if self.horizontal() and not self.dead_loads():
            raise ValueError("With horizontal shears, enter the dead load of each column: sliding counts only 0.9 times the dead load (Cl. 20.2).")
        if s - (d1 + d2) / 2 < MIN_GAP - 1e-9:
            raise ValueError(f"The columns must stand at least {MIN_GAP:.0f} mm apart, face to face: increase the spacing.")
        er = self.resultant_offset()
        a = self.left_end_mm
        if a is not None and a < d1 / 2:
            raise ValueError("The left end cannot cut column 1: the distance to its centre must be at least half its depth.")
        if self.length_mm is not None:
            if a is not None and self.length_mm - a - s < d2 / 2 - 1e-9:
                raise ValueError("The length entered does not reach past column 2.")
            if a is None:
                a = left_end_centred(self.length_mm, er)
                if a < d1 / 2 or self.length_mm - a - s < d2 / 2 - 1e-9:
                    raise ValueError("Centred on the loads, this length would cut a column: enter a longer length, or the left end as well.")
        elif a is not None and length_centred(a, er) - a - s < d2 / 2 - 1e-9:
            raise ValueError("With the left end this close to column 1, no rectangle centred on the loads reaches past column 2: the heavier "
                             "load is at the restricted end. Enter the length as well (the pressure is then not uniform), or use a "
                             "trapezoidal or strap footing.")
        if self.width_mm is not None and self.width_mm <= max(self.column1_width_mm, self.column2_width_mm):
            raise ValueError("The footing must be wider than both columns.")
        return self


def length_centred(a: float, er: float) -> float:
    """The length that puts the footing's centre on the resultant, rounded up to 50 mm."""
    return math.ceil(2.0 * (a + er) / STEP - 1e-9) * STEP


def left_end_centred(L: float, er: float) -> float:
    """The left end that puts the centre of a given length on the resultant, to the nearest 25 mm."""
    return round((L / 2.0 - er) / GRID) * GRID


@dataclass(frozen=True)
class Col:
    x: float  # centre, from the left end, mm
    b: float  # across, mm
    D: float  # along, mm
    p: float  # service load, kN
    m: float = 0.0  # service moment in the plane of the length, kN m, clockwise positive
    my: float = 0.0  # service moment in the plane of the width, kN m, positive pushing the top edge of the plan down
    hx: float = 0.0  # service horizontal shear along at the top of the footing, kN, positive to the right
    hy: float = 0.0  # service horizontal shear across at the top of the footing, kN, positive toward the top edge of the plan
    pd: float | None = None  # dead part of p, kN

    @property
    def lo(self) -> float:
        return self.x - self.D / 2.0

    @property
    def hi(self) -> float:
        return self.x + self.D / 2.0


@dataclass(frozen=True)
class Plan:
    L: float
    B: float
    a: float
    cols: tuple[Col, Col]


def make_plan(inp: CombinedFootingInput, a: float, L: float, B: float) -> Plan:
    c1 = Col(a, inp.column1_width_mm, inp.column1_depth_mm, inp.p1_service_kn, inp.m1_service_knm, inp.m1_across_knm, inp.h1_along_kn,
             inp.h1_across_kn, inp.pd1_service_kn)
    c2 = Col(a + inp.spacing_mm, inp.column2_width_mm, inp.column2_depth_mm, inp.p2_service_kn, inp.m2_service_knm, inp.m2_across_knm,
             inp.h2_along_kn, inp.h2_across_kn, inp.pd2_service_kn)
    return Plan(L, B, a, (c1, c2))


def eccentricity(plan: Plan, D: float = 0.0) -> float:
    """Resultant of the column loads and moments, with the moment of the horizontal shears about the underside of a footing D deep,
    less the footing's centre, mm (positive: to the right)."""
    p = sum(c.p for c in plan.cols)
    return (sum(c.p * c.x for c in plan.cols) + sum(1000.0 * c.m + c.hx * D for c in plan.cols)) / p - plan.L / 2.0


def moment_across(plan: Plan, D: float = 0.0) -> float:
    """Service moment across about the long axis at the underside of a footing D deep, kN m: the columns' moments across and their
    horizontal shears across times D (positive pushes the top edge of the plan down)."""
    return sum(c.my + c.hy * D / 1000.0 for c in plan.cols)


def service_pressures(inp: CombinedFootingInput, plan: Plan, D: float = 0.0) -> tuple[float, float]:
    """Greatest and least gross service pressure, at opposite corners, kN/m2: the own-weight allowance at the centre, the column loads
    and moments along at their resultant, the moment across about the long axis."""
    p = inp.p1_service_kn + inp.p2_service_kn
    Lm, Bm = plan.L / 1000.0, plan.B / 1000.0
    mean = p * (1 + inp.self_weight_pct / 100.0) / (Lm * Bm)
    var = 6.0 * p * abs(eccentricity(plan, D)) / 1000.0 / (Bm * Lm * Lm) + 6.0 * abs(moment_across(plan, D)) / (Lm * Bm * Bm)
    return mean + var, mean - var


def pressure_ok(inp: CombinedFootingInput, plan: Plan, D: float) -> bool:
    q_max, q_min = service_pressures(inp, plan, D)
    return q_max <= inp.sbc_kn_m2 + 1e-9 and q_min >= -1e-9


def across_pressure(pu: float, mu: float, B: float) -> tuple[float, float, float] | None:
    """A column's factored load P_u (kN) and moment across M (kN m) spread across the width B (mm) as a line pressure under its band,
    q(y) = A + K y kN/m with y in m from the long axis toward the heavier side, and nothing below y_0: linear while it stays in
    compression (|M|/P_u at most B/6), otherwise a triangle with the same resultant, the soil taking no tension. Returns (A, K, y_0),
    or None where |M|/P_u reaches half the width."""
    h = B / 2000.0
    e = abs(mu) / pu
    if e <= 2.0 * h / 6.0 + 1e-12:
        return pu / (2.0 * h), 12.0 * abs(mu) / (2.0 * h) ** 3, -h
    if e >= h - 1e-9:
        return None
    contact = 3.0 * (h - e)
    y0 = h - contact
    k = 2.0 * pu / contact ** 2
    return -k * y0, k, y0


def across_force(pr: tuple[float, float, float], y1: float, h: float) -> float:
    """The pressure across from y1 to the edge h (m), kN."""
    a, k, y0 = pr
    u = max(y1, y0)
    if u >= h:
        return 0.0
    return a * (h - u) + k * (h * h - u * u) / 2.0


def across_moment(pr: tuple[float, float, float], c: float, h: float) -> float:
    """Moment at y = c (m) of the pressure across beyond it, to the edge h, kN m."""
    a, k, y0 = pr
    u = max(c, y0)
    if u >= h:
        return 0.0

    def f(y: float) -> float:
        return a * (y - c) ** 2 / 2.0 + k * (y ** 3 / 3.0 - c * y * y / 2.0)

    return f(h) - f(u)


class Statics:
    """Factored net pressure q(x) = q0 + k x (kN/m2, x in m) balancing the factored column loads and moments, and the shear and
    bending along the footing (kN, kN m; sagging, tension at the bottom, positive). Each column's load and moment are spread over
    its depth; outside the columns that is the same as a point load and a couple at the centre. A horizontal shear at the top of a
    footing D deep adds its moment about the underside to its column's couple (interpretation 130); the moments across, with the
    shears across, are kept for the bands (``mb``)."""

    def __init__(self, plan: Plan, gamma: float, D: float = 0.0) -> None:
        self.plan = plan
        self.D = D
        self.pu = [gamma * c.p for c in plan.cols]
        self.mu = [gamma * (c.m + c.hx * D / 1000.0) for c in plan.cols]
        self.mb = [gamma * (c.my + c.hy * D / 1000.0) for c in plan.cols]
        total = sum(self.pu)
        Lm, Bm = plan.L / 1000.0, plan.B / 1000.0
        e = eccentricity(plan, D) / 1000.0
        self.k = 12.0 * total * e / (Bm * Lm ** 3)
        self.q0 = total / (Lm * Bm) - self.k * Lm / 2.0
        self.Bm = Bm
        self._hog: tuple[float, float] | None = None

    def q(self, x: float) -> float:
        return self.q0 + self.k * x / 1000.0

    def up_force(self, t: float) -> float:
        """The soil's factored net pressure from the left end to t (m), kN; a footing whose width varies overrides it."""
        return self.Bm * (self.q0 * t + self.k * t * t / 2.0)

    def up_moment(self, t: float) -> float:
        """The moment of that pressure about the section at t (m), kN m."""
        return self.Bm * (self.q0 * t * t / 2.0 + self.k * t ** 3 / 6.0)

    def shear(self, x: float) -> float:
        v = self.up_force(x / 1000.0)
        for c, pu in zip(self.plan.cols, self.pu, strict=True):
            v -= pu * min(max((x - c.lo) / c.D, 0.0), 1.0)
        return v

    def moment(self, x: float) -> float:
        m = self.up_moment(x / 1000.0)
        for c, pu, mu in zip(self.plan.cols, self.pu, self.mu, strict=True):
            if x >= c.hi:
                m -= pu * (x - c.x) / 1000.0
            elif x > c.lo:
                m -= pu * (x - c.lo) ** 2 / (2.0 * c.D) / 1000.0
            m += mu * min(max((x - c.lo) / c.D, 0.0), 1.0)  # a clockwise couple on the left part sags the section
        return m

    def faces(self) -> list[float]:
        c1, c2 = self.plan.cols
        return [c1.lo, c1.hi, c2.lo, c2.hi]

    def greatest_hogging(self) -> tuple[float, float]:
        """(x, M) of the least moment between the inner faces: where the shear changes sign, or a face."""
        if self._hog is None:
            self._hog = self._hogging()
        return self._hog

    def _hogging(self) -> tuple[float, float]:
        g0, g1 = self.plan.cols[0].hi, self.plan.cols[1].lo
        n = 200
        xs = [g0 + (g1 - g0) * i / n for i in range(n + 1)]
        best = min(xs, key=self.moment)
        for i in range(n):
            a, b = xs[i], xs[i + 1]
            if self.shear(a) <= 0.0 <= self.shear(b):
                for _ in range(60):
                    m = (a + b) / 2.0
                    if self.shear(m) <= 0.0:
                        a = m
                    else:
                        b = m
                x = (a + b) / 2.0
                if self.moment(x) < self.moment(best):
                    best = x
        return best, self.moment(best)


@dataclass
class Group:
    """One set of parallel bars."""

    dia: int
    n: int
    s: float
    area: float
    bent: bool = False


@dataclass
class Band:
    lo: float
    hi: float
    a_t: float  # projection across beyond the column face, mm
    m: float  # kN m, at the face of the column
    as_flex: float
    as_req: float
    bars: Group | None = None
    ld_req: float = 0.0
    avail: float = 0.0
    v: float = 0.0
    tau: float = 0.0
    tc: float = 0.0
    mb: float = 0.0  # factored moment across of the column, kN m, with its shear across times D
    pr: tuple[float, float, float] = (0.0, 0.0, 0.0)  # the pressure across, see across_pressure

    @property
    def w(self) -> float:
        return self.hi - self.lo


@dataclass
class ShearSection:
    x: float
    where: str
    v: float
    m: float
    steel: str  # "bottom" or "top"
    d: float
    tau: float
    tc: float


@dataclass
class Punch:
    """One punching outline, round one column or two, and the stresses on it."""

    cols: tuple[int, ...]
    b0: float
    vp: float
    tau: float  # the greatest stress: the load's, with the moments' shares
    ks: float
    allow: float
    d: float
    tau_v: float = math.nan  # the load's own stress, V_p / (b_0 d)
    carries: bool = True  # False where the outline runs from one edge of the footing to the opposite one
    x_bar: float = math.nan  # the outline's centroid along, mm from the left end
    m_cols: float = 0.0  # the columns' factored moments along, with their shears' H D, kN m clockwise
    m_load: float = 0.0  # the columns' loads about the centroid, sum P_u (x - x_bar), kN m clockwise
    x_area: float = math.nan  # the centroid of the area within the outline, mm from the left end
    m_pressure: float = 0.0  # the pressure within the outline about the centroid, Q (x_A - x_bar), kN m (against the clockwise)
    tr_l: punching.Transfer | None = None  # the moment along, in the plane of L
    tr_b: punching.Transfer | None = None  # the moment across, in the plane of B
    pu: tuple[float, ...] = ()  # the columns' factored loads, kN

    @property
    def m_along(self) -> float:
        """The moment along about the outline's centroid that the shear on it balances, kN m clockwise (loads the right side)."""
        return self.m_cols + self.m_load - self.m_pressure

    @property
    def vp_inside(self) -> float:
        """The pressure within the outline, kN."""
        return sum(self.pu) - self.vp

    @property
    def moments(self) -> list[tuple[str, punching.Transfer]]:
        """The planes whose moment the outline carries by eccentric shear."""
        return [(name, tr) for name, tr in (("L", self.tr_l), ("B", self.tr_b)) if tr is not None and tr.m]


@dataclass
class Trial:
    D: float
    d_t: float
    d_lb: float
    d_top: float
    bands: list[Band]
    dist: Group | None
    m_pos: float
    x_pos: float
    m_hog: float
    x_hog: float
    as_flex_bottom: float
    as_bottom: float
    as_flex_top: float
    as_top: float
    bottom: Group | None
    top: Group | None
    anchor_bottom: list[tuple[float, float, float]] = field(default_factory=list)  # (x, required, available)
    anchor_top: tuple[float, float] = (0.0, 0.0)
    shear: list[ShearSection] = field(default_factory=list)
    punching: list[Punch] = field(default_factory=list)
    ok_flexure: bool = True
    ok_bars: bool = True
    ok_shear: bool = True
    anchorage_blocked: bool = False  # the bars across cannot be developed: a wider footing helps
    along_blocked: bool = False  # the bars along cannot be developed within the overhangs
    uplift: bool = False  # a column's moment across is at least its load times half the width: a wider footing helps


def effective_cover(inp: CombinedFootingInput) -> float:
    if inp.clear_cover_mm is not None:
        return inp.clear_cover_mm
    return max(FOOTING_MIN_COVER, is456.nominal_cover(inp.exposure))


def _as_flex(m_knm: float, fck: float, fy: float, b: float, d: float) -> float:
    return is456.design_rectangular(m_knm * 1e6, fck, fy, b, d, 0).ast_req if m_knm > 0 else 0.0


def _spacing_ok(s: float, dia: int, agg: float) -> bool:
    return s >= PRACTICAL_MIN_SPACING - 1e-9 and s - dia >= is456.min_clear_bar_spacing_horizontal(dia, agg) - 1e-9


def _anchor(req: float, avail: float, dia: int, fy: float) -> tuple[bool, bool]:
    """(develops straight, develops with a 90 degree bend at the end)."""
    return req <= avail + 1e-9, req <= bent_value(avail, dia, fy) + 1e-9


def band_bars(as_req: float, w: float, dia: int, s_max: float) -> Group:
    """Bars at one spacing across a band of width w, each bar serving a strip s wide; spacing in 10 mm steps."""
    a1 = bar_area(dia)
    s = max(math.floor(min(s_max, a1 * w / as_req if as_req > 0 else s_max) / 10.0 + 1e-9) * 10.0, 10.0)  # below 100 fails the spacing check
    n = max(math.ceil(w / s - 1e-9), 2)
    return Group(dia, n, s, n * a1)


def band_limits(plan: Plan, d_t: float) -> list[tuple[float, float]]:
    """The band under each column: its depth plus 0.75 d each side, within the footing and not past the middle of the gap."""
    c1, c2 = plan.cols
    mid = (c1.hi + c2.lo) / 2.0
    out = []
    for i, c in enumerate(plan.cols):
        lo, hi = c.lo - BAND_SPREAD * d_t, c.hi + BAND_SPREAD * d_t
        lo, hi = max(lo, 0.0), min(hi, plan.L)
        if i == 0:
            hi = min(hi, mid)
        else:
            lo = max(lo, mid)
        out.append((lo, hi))
    return out


def punching_zones(plan: Any, st: Statics, d: float, width: Callable[[float, float], float] | None = None) -> list[Punch]:
    """Punching at d/2 from the faces of each column (Cl. 31.6.1), the perimeter cut where it would leave the footing.
    Where the two perimeters overlap, the columns are checked together on the outline of the union. ``width(lo, hi)`` is the
    footing's least width from x = lo to hi: a constant B for this footing, the narrower end of the stretch for a trapezoid.

    Each outline carries by shear the share 1 - alpha of the moment about its centroid (Cl. 31.3.3, 31.6.2.2,
    interpretation 133). Along, that is the columns' moments, the offset of their loads from the centroid (an outline cut
    by an end, or round two columns) and the pressure within it, taken at its mean over the area within and so acting at
    that area's centroid; across, the columns' moments, the outline and the pressure being symmetric about the long axis.
    An outline that runs from one edge of the footing to the opposite one (from side to side, or from end to end) parts the
    footing like a one-way shear section and carries none."""
    least = width or (lambda lo, hi: plan.B)
    rects = []
    for i, c in enumerate(plan.cols):
        lo, hi = max(c.lo - d / 2, 0.0), min(c.hi + d / 2, plan.L)
        rects.append((i, lo, hi, min(c.b + d, least(lo, hi))))
    groups: list[list[tuple[int, float, float, float]]] = []
    for r in sorted(rects, key=lambda r: r[1]):
        if groups and r[1] < groups[-1][-1][2] - 1e-9:
            groups[-1].append(r)
        else:
            groups.append([r])
    out = []
    for g in groups:
        xs = sorted({x for r in g for x in (r[1], r[2])})

        def height(lo: float, hi: float, g: list[tuple[int, float, float, float]] = g) -> float:
            mid = (lo + hi) / 2
            return max((r[3] for r in g if r[1] - 1e-9 <= mid <= r[2] + 1e-9), default=0.0)

        heights = [height(xs[i], xs[i + 1]) for i in range(len(xs) - 1)]
        pieces: list[punching.Piece] = []
        inside = 0.0  # kN of soil pressure within the outline
        area = first = 0.0  # mm2 within the outline, and its first moment about the left end, mm3
        sides = False  # the outline reaches the footing's sides
        for i in range(len(xs) - 1):
            h = heights[i]
            if h < least(xs[i], xs[i + 1]) - 1e-9:  # the two long sides, unless on the footing's edges
                pieces += [punching.Piece(xs[i], -h / 2, xs[i + 1], -h / 2), punching.Piece(xs[i], h / 2, xs[i + 1], h / 2)]
            else:
                sides = True
            inside += st.q((xs[i] + xs[i + 1]) / 2) * (xs[i + 1] - xs[i]) * h / 1e6
            area += (xs[i + 1] - xs[i]) * h
            first += (xs[i + 1] - xs[i]) * h * (xs[i] + xs[i + 1]) / 2
        for j, x in enumerate(xs):  # the ends and the steps between rectangles of different widths
            left = heights[j - 1] if j > 0 else 0.0
            right = heights[j] if j < len(heights) else 0.0
            if 1e-9 < x < plan.L - 1e-9 and abs(left - right) > 1e-9:
                lo, hi = sorted((left, right))
                pieces += [punching.Piece(x, lo / 2, x, hi / 2), punching.Piece(x, -hi / 2, x, -lo / 2)]
        section = punching.Section(tuple(pieces), d)
        b0 = section.length
        cols = tuple(r[0] for r in g)
        vp = sum(st.pu[i] for i in cols) - inside
        cs = [plan.cols[i] for i in cols]
        ks = min(min(0.5 + min(c.b, c.D) / max(c.b, c.D), 1.0) for c in cs)
        tau_v = vp * 1e3 / (b0 * d) if b0 > 0 else math.inf
        pz = Punch(cols, b0, vp, tau_v, ks, 0.0, d, tau_v, pu=tuple(st.pu[i] for i in cols))
        pz.carries = b0 > 0 and not sides and not (xs[0] <= 1e-9 and xs[-1] >= plan.L - 1e-9)
        if pz.carries:
            xb = pz.x_bar = section.centroid("x")
            pz.x_area = first / area
            pz.m_cols = sum(st.mu[i] for i in cols)
            pz.m_load = sum(st.pu[i] * (plan.cols[i].x - xb) / 1000.0 for i in cols)
            pz.m_pressure = inside * (pz.x_area - xb) / 1000.0
            m_l, m_b = pz.m_along, sum(st.mb[i] for i in cols)
            # an outline centred on a column without moments has none: drop the rounding of the centroids
            m_l, m_b = (m if abs(m) > 1e-6 else 0.0 for m in (m_l, m_b))
            _, pz.tr_l, pz.tr_b = punching.stress(section, vp * 1e3, m_l * 1e6, m_b * 1e6)
            pz.tau = tau_v + pz.tr_l.tau + pz.tr_b.tau
        out.append(pz)
    return out


def punching_lines(sheet: CalcSheet, pz: Punch, perimeter: str) -> None:
    """The steps and the check of one punching outline on a footing's sheet; ``perimeter`` describes where it is cut."""
    who = " and ".join(f"column {i + 1}" for i in pz.cols)
    sheet.step(f"{REF}, Cl. 31.6.1", f"Punching around {who}: perimeter at d/2 from the faces, {perimeter}, d = {_n(pz.d, 1)} mm", "b_0", "", pz.b0,
               "mm", 0)
    sheet.step(f"{REF}, Cl. 31.6.1", f"Punching shear around {who}: the load less the pressure within the perimeter", "V_p", "", pz.vp, "kN", 1)
    cid = f"punching_{'_'.join(str(i + 1) for i in pz.cols)}"
    moments = pz.moments
    if not moments:
        sheet.check(cid, f"{REF}, Cl. 31.6.3", f"Punching shear around {who}", "tau_v", pz.tau, "<=", "k_s 0.25 sqrt(f_ck)", pz.allow, "N/mm2", 3)
        return
    sheet.step(f"{REF}, Cl. 31.6.2.2", "Punching stress of the load", "tau_V = V_p / (b_0 d)", f"{_n(pz.vp, 1)} x 10^3 / ({_n(pz.b0, 0)} x {_n(pz.d, 1)})",
               pz.tau_v, "N/mm2", 3)
    for name, tr in moments:
        if name == "L":
            sheet.step("Interpretation 133", f"Moment along about the centroid of the perimeter, x_bar = {_n(pz.x_bar, 0)} mm from the left end: the "
                       f"columns' moments, the offset of their loads from x_bar, and the pressure within, Q = {_n(pz.vp_inside, 1)} kN, at the "
                       f"centroid of the area within, x_A = {_n(pz.x_area, 0)} mm (clockwise positive)",
                       "M_u = sum M_u,i + sum P_u,i (x_i - x_bar) - Q (x_A - x_bar)",
                       f"{_n(pz.m_cols, 1)} + ({_n(pz.m_load, 1)}) - ({_n(pz.m_pressure, 1)})", tr.m / 1e6, "kN m", 1)
        else:
            sheet.step("Interpretation 133", "Moment across: the columns' moments across (the perimeter and the pressure are symmetric about the long "
                       "axis)", "M_u = sum M_ub,i", "", tr.m / 1e6, "kN m", 1)
        plane = "along" if name == "L" else "across"
        sheet.step(f"{REF}, Cl. 31.3.3", f"The share of the moment {plane} carried by shear on the perimeter, a_1 = {_n(tr.a1, 0)} mm in its plane, "
                   f"a_2 = {_n(tr.a2, 0)} mm across", "gamma_v = 1 - 1 / (1 + (2/3) sqrt(a_1/a_2))",
                   f"1 - 1 / (1 + (2/3) sqrt({_n(tr.a1, 0)} / {_n(tr.a2, 0)}))", tr.gamma, "", 3)
        sheet.step("Interpretation 133", f"Polar property of the perimeter for the moment {plane}, about the centroid: each face in the plane of the "
                   "moment, from u_1 to u_2, and each face across it, at u", "J_c = sum [d (u_2^3 - u_1^3)/3 + l d^3/12] + sum l d u^2", "", tr.j / 1e9,
                   "10^9 mm^4", 3)
        sheet.step(f"{REF}, Cl. 31.6.2.2", f"Shear stress of that share, varying linearly, at the side it loads, c = {_n(tr.c, 1)} mm from the centroid",
                   f"tau_M,{name} = gamma_v |M_u| c / J_c",
                   f"{_n(tr.gamma, 3)} x {_n(abs(tr.m) / 1e6, 1)} x 10^6 x {_n(tr.c, 1)} / ({_n(tr.j / 1e9, 3)} x 10^9)", tr.tau, "N/mm2", 3)
    sheet.check(cid, f"{REF}, Cl. 31.6.2.2, 31.6.3", f"Punching shear around {who}, with the moments' share", "tau_v = tau_V + " +
                " + ".join(f"tau_M,{name}" for name, _ in moments), pz.tau, "<=", "k_s 0.25 sqrt(f_ck)", pz.allow, "N/mm2", 3)


def punching_flags(sheet: CalcSheet, zones: list[Punch]) -> None:
    """What the punching checks add for the moments, and the outlines that carry none."""
    if any(pz.moments for pz in zones):
        sheet.flag("info", "Punching adds the share of the moment about each perimeter's centroid carried by shear on it (Cl. 31.3.3 and 31.6.2.2, "
                           "read for a footing: interpretation 133): the columns' moments, the offset of their loads from the centroid where the "
                           "perimeter is cut by an end or merged, and the pressure within. The share carried by flexure is within the bending.")
    for pz in zones:
        if not pz.carries:
            who = " and ".join(f"column {i + 1}" for i in pz.cols)
            sheet.flag("info", f"The punching perimeter around {who} runs from one edge of the footing to the opposite one, so it carries no "
                               "moment by eccentric shear; it is a one-way shear section, checked on the load alone.")


def punching_data(pz: Punch) -> dict[str, Any]:
    return {"cols": [i + 1 for i in pz.cols], "b0": round(pz.b0, 3), "vp": round(pz.vp, 6), "tau": round(pz.tau, 6), "ks": round(pz.ks, 6),
            "allow": round(pz.allow, 6), "d": round(pz.d, 3), "tau_v": round(pz.tau_v, 6), "carries": pz.carries,
            "x_bar": round(pz.x_bar, 3) if pz.carries else None, "x_area": round(pz.x_area, 3) if pz.carries else None,
            "m_cols": round(pz.m_cols, 6), "m_load": round(pz.m_load, 6), "m_pressure": round(pz.m_pressure, 6),
            "moments": {name: {"m": round(tr.m / 1e6, 6), "a1": round(tr.a1, 3), "a2": round(tr.a2, 3), "gamma": round(tr.gamma, 6),
                               "j": round(tr.j, 0), "c": round(tr.c, 3), "tau": round(tr.tau, 6)} for name, tr in pz.moments}}


def trial(inp: CombinedFootingInput, plan: Plan, st: Statics, D: float, cover: float) -> Trial:
    """Every bar set and check at one depth, each set with the smallest bar that fits and develops (straight before bent)."""
    fck, fy, agg = float(inp.fck), float(inp.fy), inp.max_aggregate_mm
    dias = [inp.bar_dia_mm] if inp.bar_dia_mm else list(FOOTING_BAR_DIAMETERS)
    L, B = plan.L, plan.B
    tr_faces = st.faces()
    m_faces = [st.moment(x) for x in tr_faces]
    i_pos = max(range(4), key=lambda i: m_faces[i])
    m_pos, x_pos = max(m_faces[i_pos], 0.0), tr_faces[i_pos]
    x_hog, m_h = st.greatest_hogging()
    m_hog = max(-m_h, 0.0)
    blocked = False

    # ------------------------------------------------------------------ across, under each column (outer layer)
    # each column's load and moment across as a pressure across the width, the moment at the face on the heavier side (interpretation 129)
    prs = [across_pressure(pu, mb, B) for pu, mb in zip(st.pu, st.mb, strict=True)]
    if any(pr is None for pr in prs):
        t = _failed(D, plan, m_pos, x_pos, m_hog, x_hog, blocked)
        t.uplift = True
        return t
    chosen_t: tuple[int, float, list[Band]] | None = None
    for allow_bent in (False, True):
        for dia in dias:
            d_t = D - cover - dia / 2.0
            s_max = sl.max_spacing_main(d_t)
            bands = []
            ok = True
            for (lo, hi), c, mb, pr in zip(band_limits(plan, d_t), plan.cols, st.mb, prs, strict=True):
                assert pr is not None
                a_t = (B - c.b) / 2.0
                m = across_moment(pr, c.b / 2000.0, B / 2000.0)
                w = hi - lo
                if m * 1e6 > is456.limiting_moment(fck, fy, w, d_t):
                    return _failed(D, plan, m_pos, x_pos, m_hog, x_hog, blocked)
                asf = _as_flex(m, fck, fy, w, d_t)
                asr = max(asf, sl.min_steel(w, D, fy))
                g = band_bars(asr, w, dia, s_max)
                avail = a_t - cover
                req = is456.development_length(dia, fck, fy) * min(asf / g.area, 1.0)
                straight, bent = _anchor(req, avail, dia, fy)
                g.bent = not straight
                band = Band(lo, hi, a_t, m, asf, asr, g, req, avail, mb=mb, pr=pr)
                bands.append(band)
                if not _spacing_ok(g.s, dia, agg):
                    ok = False
                if not (straight or (allow_bent and bent)):
                    ok = False
                    if _spacing_ok(g.s, dia, agg) and not bent:
                        blocked = True
            if ok:
                chosen_t = (dia, d_t, bands)
                break
        if chosen_t:
            break
    if chosen_t is None:
        t = _failed(D, plan, m_pos, x_pos, m_hog, x_hog, blocked)
        t.ok_flexure = True
        return t
    dia_t, d_t, bands = chosen_t

    # distribution across, outside the bands: the minimum steel, the smallest bar at a practical spacing
    dist = None
    for dia in FOOTING_BAR_DIAMETERS if not inp.bar_dia_mm else dias:
        need = sl.min_steel(1000.0, D, fy)
        s = math.floor(min(sl.max_spacing_main(D - cover - dia / 2.0), bar_area(dia) * 1000.0 / need) / 10.0 + 1e-9) * 10.0
        if _spacing_ok(s, dia, agg):
            dist = Group(dia, 0, s, bar_area(dia) * 1000.0 / s)
            break
    layer = max(dia_t, dist.dia if dist else dia_t)

    # ------------------------------------------------------------------ along, bottom (inner layer) and top
    def along(m: float, d_of: Any, sections: Any) -> tuple[Group, float, float, Any] | str:
        """The smallest bar that fits and develops (straight before bent), or why none does: "flexure" or "bars"."""
        for allow_bent in (False, True):
            for dia in dias:
                d = d_of(dia)
                if m * 1e6 > is456.limiting_moment(fck, fy, B, d):
                    return "flexure"
                asf = _as_flex(m, fck, fy, B, d)
                asr = max(asf, sl.min_steel(B, D, fy))
                s, n, ap = bars_across(asr, B, dia, sl.max_spacing_main(d), cover)
                g = Group(dia, n, s, ap)
                if not _spacing_ok(s, dia, agg):
                    continue
                anchors = sections(g, d)
                straight = all(_anchor(r, av, dia, fy)[0] for _, r, av in anchors)
                bent = all(_anchor(r, av, dia, fy)[1] for _, r, av in anchors)
                if straight or (allow_bent and bent):
                    g.bent = not straight
                    return g, asf, asr, anchors
        return "bars"

    def bottom_sections(g: Group, d: float) -> list[tuple[float, float, float]]:
        out = []
        for x in tr_faces:
            m = st.moment(x)
            if m <= 1e-9:
                continue  # no sagging there: nothing to develop
            req = is456.development_length(g.dia, fck, fy) * min(_as_flex(m, fck, fy, B, d) / g.area, 1.0)
            out.append((x, req, min(x, L - x) - cover))
        return out

    def top_sections(g: Group, d: float) -> list[tuple[float, float, float]]:
        if m_hog <= 1e-9:
            return []
        req = is456.development_length(g.dia, fck, fy) * min(_as_flex(m_hog, fck, fy, B, d) / g.area, 1.0)
        return [(x_hog, req, min(x_hog, L - x_hog) - cover)]

    bot = along(m_pos, lambda dia: D - cover - layer - dia / 2.0, bottom_sections)
    top = along(m_hog, lambda dia: D - cover - dia / 2.0, top_sections)
    if isinstance(bot, str) or isinstance(top, str):
        t = _failed(D, plan, m_pos, x_pos, m_hog, x_hog, blocked)
        t.ok_flexure = "flexure" not in (bot, top)
        t.along_blocked = t.ok_flexure
        return t
    g_b, asf_b, asr_b, anc_b = bot
    g_t, asf_t, asr_t, anc_t = top
    d_lb = D - cover - layer - g_b.dia / 2.0
    d_top = D - cover - g_t.dia / 2.0

    # ------------------------------------------------------------------ shear along, at d from each face (Cl. 34.2.4.1(a))
    shear: list[ShearSection] = []
    c1, c2 = plan.cols
    for x, where, inner in ((c1.lo - d_lb, "left of column 1", False), (c1.hi + d_top, "right of column 1", True),
                            (c2.lo - d_top, "left of column 2", True), (c2.hi + d_lb, "right of column 2", False)):
        if x <= 0.0 or x >= L or (inner and not (c1.hi < x < c2.lo)):
            continue  # the face is within d of the end, or of the other column
        m, v = st.moment(x), st.shear(x)
        steel = "top" if m < 0 else "bottom"
        g, d = (g_t, d_top) if steel == "top" else (g_b, d_lb)
        tau = abs(v) * 1e3 / (B * d)
        shear.append(ShearSection(x, where, v, m, steel, d, tau, is456.tau_c(fck, 100.0 * g.area / (B * d))))
    # across, in each band, at d from the face of the column
    for band, c in zip(bands, plan.cols, strict=True):
        assert band.bars is not None
        band.v = across_force(band.pr, (c.b / 2.0 + d_t) / 1000.0, B / 2000.0)
        band.tau = band.v * 1e3 / (band.w * d_t)
        band.tc = is456.tau_c(fck, 100.0 * band.bars.area / (band.w * d_t))
    d_p = (d_t + d_lb) / 2.0
    punch = punching_zones(plan, st, d_p)
    for p in punch:
        p.allow = p.ks * 0.25 * math.sqrt(fck)
    ok_shear = all(s.tau <= s.tc + 1e-12 for s in shear) and all(b.tau <= b.tc + 1e-12 for b in bands) and \
        all(p.tau <= p.allow + 1e-12 for p in punch)
    return Trial(D, d_t, d_lb, d_top, bands, dist, m_pos, x_pos, m_hog, x_hog, asf_b, asr_b, asf_t, asr_t, g_b, g_t,
                 anc_b, (anc_t[0][1], anc_t[0][2]) if anc_t else (0.0, 0.0), shear, punch, True, dist is not None, ok_shear, blocked)


def _failed(D: float, plan: Plan, m_pos: float, x_pos: float, m_hog: float, x_hog: float, blocked: bool) -> Trial:
    nan = math.nan
    return Trial(D, nan, nan, nan, [], None, m_pos, x_pos, m_hog, x_hog, nan, nan, nan, nan, None, None, ok_flexure=False, ok_bars=False,
                 ok_shear=False, anchorage_blocked=blocked)


def passes(t: Trial) -> bool:
    return t.ok_flexure and t.ok_bars and t.ok_shear and t.bottom is not None and t.top is not None and bool(t.bands)


@dataclass
class Blocked:
    """Why no depth passed, where the bars' development or a band's uplift was the reason."""

    across: bool = False  # a wider footing helps
    along: bool = False  # longer overhangs would help
    uplift: bool = False  # a column's moment across reaches its load times half the width: a wider footing helps

    def merge(self, other: Blocked) -> None:
        self.across = self.across or other.across
        self.along = self.along or other.along
        self.uplift = self.uplift or other.uplift


def statics(inp: CombinedFootingInput, plan: Plan, D: float) -> Statics:
    """The statics at depth D: the horizontal shears' moments depend on it, nothing else does."""
    return Statics(plan, inp.load_factor, D if inp.horizontal() else 0.0)


def select_depth(inp: CombinedFootingInput, plan: Plan, cover: float) -> tuple[Trial | None, Blocked]:
    """The least depth in 50 mm steps that passes (an entered depth as it is, unless it needs compression steel)."""
    why = Blocked()
    depths = [float(inp.depth_mm)] if inp.depth_mm else [float(d) for d in range(300, 3001, int(STEP))]
    st0 = statics(inp, plan, 0.0)
    for D in depths:
        t = trial(inp, plan, statics(inp, plan, D) if inp.horizontal() else st0, D, cover)
        why.across = why.across or t.anchorage_blocked
        why.along = why.along or t.along_blocked
        why.uplift = why.uplift or t.uplift
        if passes(t):
            return t, why
        if inp.depth_mm and t.ok_flexure and t.bottom is not None and t.top is not None and t.bands:
            return t, why
    return None, why


def least_width(inp: CombinedFootingInput, L: float, a: float, D: float = 0.0) -> float:
    """The least width in 50 mm steps, 50 mm wider than the wider column each side, that keeps the pressure within limits, with the
    horizontal shears' moments for a footing D deep. Above it the pressure only falls, so every wider footing passes too."""
    b_min = max(inp.column1_width_mm, inp.column2_width_mm) + 2 * STEP
    p = (inp.p1_service_kn + inp.p2_service_kn) * (1 + inp.self_weight_pct / 100.0)
    B = max(b_min, math.ceil(p / inp.sbc_kn_m2 / (L / 1000.0) * 1000.0 / STEP - 1e-9) * STEP)
    while B <= MAX_SIZE:
        if pressure_ok(inp, make_plan(inp, a, L, B), D):
            return B
        B += STEP
    return math.inf


@dataclass
class Outcome:
    plan: Plan
    trial: Trial
    B_bearing: float  # the width the bearing pressure needs, at the depth chosen
    candidates: int
    widened: str = ""  # why the footing is wider than B_bearing: "anchorage" (or a band's uplift), "pressure"


def _widen(inp: CombinedFootingInput, a: float, L: float, cover: float, B0: float) -> tuple[Outcome | None, Blocked]:
    """The least depth at width B0, widened in 50 mm steps where the bars across cannot be developed within the projections or a
    band's pressure would leave the soil."""
    B = B0
    seen = Blocked()
    while B <= B0 + 3000.0:
        plan = make_plan(inp, a, L, B)
        t, why = select_depth(inp, plan, cover)
        seen.along = seen.along or why.along
        if t is not None:
            return Outcome(plan, t, B0, 1, ("anchorage" if seen.across else "uplift") if B > B0 else ""), seen
        if not (why.across or why.uplift):
            return None, seen
        seen.across = seen.across or why.across
        seen.uplift = seen.uplift or why.uplift
        B += STEP
    return None, seen


def design_plan(inp: CombinedFootingInput, a: float, L: float, cover: float) -> tuple[Outcome | None, Blocked]:
    """Design at one length and left end: the entered width, or the least the pressure allows, widened in 50 mm steps where the bars
    across cannot be developed within the projections. The horizontal shears' moments depend on the depth, so the width is found again
    at each depth the design takes, until a width comes round again; the narrowest of those tried whose pressure is within limits at its
    own depth is kept, or failing one, the widest is widened in 50 mm steps until it is (interpretation 128). Without horizontal shears
    the first width is the answer."""
    if inp.width_mm is not None:
        plan = make_plan(inp, a, L, float(inp.width_mm))
        t, why = select_depth(inp, plan, cover)
        return (Outcome(plan, t, plan.B, 1) if t else None), why
    seen = Blocked()
    tried: dict[float, Outcome] = {}
    B0 = least_width(inp, L, a, float(inp.depth_mm) if inp.depth_mm else 0.0)
    while B0 not in tried and len(tried) < 6:
        if math.isinf(B0):
            return None, seen
        out, why = _widen(inp, a, L, cover, B0)
        seen.merge(why)
        if out is None:
            return None, seen
        tried[B0] = out
        B0 = least_width(inp, L, a, out.trial.D)
    good = [o for o in tried.values() if pressure_ok(inp, o.plan, o.trial.D)]
    if good:
        out = min(good, key=lambda o: o.plan.B)
    else:
        out = max(tried.values(), key=lambda o: o.plan.B)
        while not pressure_ok(inp, out.plan, out.trial.D):
            if out.plan.B + STEP > MAX_SIZE:
                return None, seen
            nxt, why = _widen(inp, a, L, cover, out.plan.B + STEP)
            seen.merge(why)
            if nxt is None:
                return None, seen
            nxt.widened = "pressure"
            out = nxt
    out.B_bearing = least_width(inp, L, a, out.trial.D)
    if out.plan.B > out.B_bearing and not out.widened:
        out.widened = "pressure"
    return out, seen


def balance(inp: CombinedFootingInput, a: float) -> float:
    """|greatest hogging - greatest sagging| along the footing for a left end a, centred on the resultant, kN m. The moments
    along do not depend on the width (the load per metre is the column loads over the length); the horizontal shears' share, which
    depends on the depth, is taken with the depth entered, or none."""
    L = length_centred(a, inp.resultant_offset())
    st = Statics(make_plan(inp, a, L, 1000.0), inp.load_factor, float(inp.depth_mm or 0.0) if inp.horizontal() else 0.0)
    m_pos = max(max(st.moment(x) for x in st.faces()), 0.0)
    m_hog = max(-st.greatest_hogging()[1], 0.0)
    return abs(m_hog - m_pos)


def left_ends(inp: CombinedFootingInput) -> list[float]:
    """Left ends on the 25 mm grid, from the least that keeps column 2 on a centred footing, over one spacing and the side of
    a square of the area needed (so that close columns can still have a footing longer than it is wide)."""
    er, d1, d2, s = inp.resultant_offset(), inp.column1_depth_mm, inp.column2_depth_mm, inp.spacing_mm
    a_min = math.ceil(max(d1 / 2.0, s - 2.0 * er + d2 / 2.0) / GRID - 1e-9) * GRID
    side = math.sqrt((inp.p1_service_kn + inp.p2_service_kn) * (1 + inp.self_weight_pct / 100.0) / inp.sbc_kn_m2) * 1000.0
    out = []
    a = a_min
    while a <= a_min + s + side + 1e-9:
        if length_centred(a, er) - a - s >= d2 / 2.0 - 1e-9:
            out.append(a)
        a += GRID
    return out


def choose_plan(inp: CombinedFootingInput, cover: float) -> tuple[Outcome | None, Blocked]:
    """The plan: as entered, centred on the resultant, or (left end and length both blank) the centred plan, no wider than it
    is long where one can be, whose greatest hogging and sagging along are nearest equal (the classic economy of a combined
    footing); should that plan not design, the next nearest."""
    er = inp.resultant_offset()
    if inp.length_mm is not None:
        L = float(inp.length_mm)
        a = float(inp.left_end_mm) if inp.left_end_mm is not None else left_end_centred(L, er)
        return design_plan(inp, a, L, cover)
    if inp.left_end_mm is not None:
        a = float(inp.left_end_mm)
        return design_plan(inp, a, length_centred(a, er), cover)
    ends = left_ends(inp)

    def rank(a: float) -> tuple[bool, float, float]:
        L = length_centred(a, er)
        return (least_width(inp, L, a, float(inp.depth_mm or 0.0)) > L, round(balance(inp, a), 6), a)  # a footing longer than it is wide first

    ranked = sorted(ends, key=rank)
    seen = Blocked()
    for a in ranked[:12]:
        out, why = design_plan(inp, a, length_centred(a, er), cover)
        seen.merge(why)
        if out is not None and passes(out.trial):
            out.candidates = len(ends)
            return out, seen
    return None, seen


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


@dataclass
class Overturning:
    id: str
    about: str
    m_o: float  # overturning moment about the edge, kN m
    m_r: float  # restoring moment of the dead loads and the footing about it, kN m
    formula: str


@dataclass
class Stability:
    w_f: float  # own weight of the footing's concrete, kN
    pd: float  # dead loads of the columns, kN
    hx: float  # horizontal shears along, kN
    hy: float  # horizontal shears across, kN
    h: float  # their resultant, kN
    r: float  # resistance to sliding, kN
    overturning: list[Overturning]

    @property
    def fs(self) -> float:
        return self.r / self.h if self.h > 0 else math.inf


def stability(inp: CombinedFootingInput, plan: Plan, D: float) -> Stability | None:
    """Sliding (Cl. 20.2) and overturning (Cl. 20.1) of the footing, from the service loads; None without the dead loads.
    Resisting: 0.9 times the columns' dead loads and the footing's own concrete (backfill and passive pressure left out). Overturning:
    the column moments and the horizontal shears' moments about the underside, all taken as imposed (factor 1.4), about the edge they
    turn the footing over (interpretations 131 and 132)."""
    if not inp.dead_loads():
        return None
    Lm, Bm = plan.L / 1000.0, plan.B / 1000.0
    w_f = CONCRETE_WEIGHT * Lm * Bm * D / 1000.0
    pd = sum(c.pd or 0.0 for c in plan.cols)
    hx, hy = sum(c.hx for c in plan.cols), sum(c.hy for c in plan.cols)
    h = math.hypot(hx, hy)
    out = []
    m_x = sum(c.m + c.hx * D / 1000.0 for c in plan.cols)
    if abs(m_x) > 1e-9:
        if m_x > 0:
            m_r = sum((c.pd or 0.0) * (plan.L - c.x) / 1000.0 for c in plan.cols) + w_f * Lm / 2.0
            out.append(Overturning("overturning_along", "the right end", m_x, m_r, "M_r = P_d1 (L - x_1) + P_d2 (L - x_2) + W_f L/2"))
        else:
            m_r = sum((c.pd or 0.0) * c.x / 1000.0 for c in plan.cols) + w_f * Lm / 2.0
            out.append(Overturning("overturning_along", "the left end", -m_x, m_r, "M_r = P_d1 x_1 + P_d2 x_2 + W_f L/2"))
    m_y = moment_across(plan, D)
    if abs(m_y) > 1e-9:
        out.append(Overturning("overturning_across", "the top edge of the plan" if m_y > 0 else "the bottom edge of the plan", abs(m_y),
                               (pd + w_f) * Bm / 2.0, "M_r = (P_d1 + P_d2 + W_f) B/2"))
    return Stability(w_f, pd, hx, hy, h, inp.friction * 0.9 * (pd + w_f), out)


def design_combined_footing(inp: CombinedFootingInput) -> dict[str, Any]:
    from app.modules.structural.domain import combined_footing_detailing as det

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
    if inp.m1_service_knm or inp.m2_service_knm:
        sheet.step("Statics", "Resultant of the service loads and moments, from the centre of column 1 (clockwise moments move it right)",
                   "x_r = (P_2 s + M_1 + M_2) / (P_1 + P_2)",
                   f"({_n(inp.p2_service_kn, 1)} x {_n(inp.spacing_mm, 0)} + 1000 x ({_n(inp.m1_service_knm, 1)} + {_n(inp.m2_service_knm, 1)})) / "
                   f"{_n(p, 1)}", er, "mm", 0)
    else:
        sheet.step("Statics", "Resultant of the service loads, from the centre of column 1", "x_r = P_2 s / (P_1 + P_2)",
                   f"{_n(inp.p2_service_kn, 1)} x {_n(inp.spacing_mm, 0)} / {_n(p, 1)}", er, "mm", 0)
    p_gross = p * (1 + inp.self_weight_pct / 100.0)
    sheet.step("Input", "Service loads and own-weight allowance", "(P_1 + P_2)(1 + alpha)", f"{_n(p, 1)} x (1 + {_n(inp.self_weight_pct, 0)}/100)",
               p_gross, "kN", 1)
    sheet.step("Statics", "Area needed", "A_req = (P_1 + P_2)(1 + alpha) / q_safe", f"{_n(p_gross, 1)} / {_n(inp.sbc_kn_m2, 0)}",
               p_gross / inp.sbc_kn_m2, "m2", 3)
    out, why = choose_plan(inp, cover)
    if out is None:
        if inp.depth_mm:
            msg = "The depth entered needs compression steel: increase it or leave it blank."
        elif why.across:
            msg = ("The bars across cannot be developed beyond the column faces, even with end bends (Cl. 26.2.1): enter a larger width, "
                   "or leave it blank.")
        elif why.along:
            msg = ("The bottom bars along cannot be developed beyond the column faces within the overhangs, even with end bends (Cl. 26.2.1): "
                   "lengthen the overhangs, or leave the left end and the length blank.")
        elif why.uplift:
            msg = ("A column's moment across is at least its load times half the width, so its band would not bear on the soil: "
                   + ("enter a larger width, or leave it blank." if inp.width_mm is not None else "check the moments and shears across."))
        else:
            msg = "No footing up to 20 m wide and 3 m deep carries these loads within the bearing pressure: check the loads and the soil."
        return _stopped(sheet, msg)
    plan, t = out.plan, out.trial
    L, B, a = plan.L, plan.B, plan.a
    c1, c2 = plan.cols
    if inp.length_mm is None and inp.left_end_mm is None:
        sheet.step("Selected", f"Centred on the resultant, L = 2 (a + x_r) in 50 mm steps; of {out.candidates} left ends a in 25 mm steps, the "
                   "one, no wider than it is long, whose greatest sagging and hogging along are nearest equal", "a, L", "", f"{_n(a, 0)}, {_n(L, 0)}", "mm")
    elif inp.length_mm is None:
        sheet.step("Input", "Left end to the centre of column 1", "a", "", a, "mm", 0)
        sheet.step("Statics", "Length centred on the resultant, in 50 mm steps", "L = 2 (a + x_r)", f"2 x ({_n(a, 0)} + {_n(er, 0)})", L, "mm", 0)
    elif inp.left_end_mm is None:
        sheet.step("Input", "Length", "L", "", L, "mm", 0)
        sheet.step("Statics", "Left end centring the length on the resultant, in 25 mm steps", "a = L/2 - x_r", f"{_n(L, 0)}/2 - {_n(er, 0)}",
                   a, "mm", 0)
    else:
        sheet.step("Input", "Length and left end to the centre of column 1", "L, a", "", f"{_n(L, 0)}, {_n(a, 0)}", "mm")
    sheet.step("Geometry", "Overhangs beyond the outer faces of the columns", "a - D_1/2, L - a - s - D_2/2", "",
               f"{_n(c1.lo, 0)}, {_n(L - c2.hi, 0)}", "mm")
    if inp.width_mm is None:
        sheet.step("Selected", "Width: least in 50 mm steps, at least 50 mm beyond the wider column each side, that keeps the pressure within "
                   "limits" + (" at the depth chosen" if inp.horizontal() else ""), "B", "", out.B_bearing, "mm", 0)
        if B > out.B_bearing:
            if out.widened == "pressure":
                sheet.step("Interpretation 128", "Widened in 50 mm steps until the pressure is within limits at the footing's own depth", "B",
                           f"from {_n(out.B_bearing, 0)}", B, "mm", 0)
            elif out.widened == "uplift":
                sheet.step("Interpretation 129", "Widened in 50 mm steps until each column's moment across is less than its load times half the "
                           "width, so that its band bears on the soil", "B", f"from {_n(out.B_bearing, 0)}", B, "mm", 0)
                sheet.flag("info", f"The footing is {_n(B, 0)} mm wide, more than the {_n(out.B_bearing, 0)} mm the bearing pressure needs, so that "
                                   "each column's band bears on the soil under its moment across.")
            else:
                sheet.step(f"{REF}, Cl. 26.2.1, 34.2.4.3", "Widened in 50 mm steps until the bars across can be developed beyond the column faces",
                           "B", f"from {_n(out.B_bearing, 0)}", B, "mm", 0)
                sheet.flag("info", f"The footing is {_n(B, 0)} mm wide, more than the {_n(out.B_bearing, 0)} mm the bearing pressure needs, so that "
                                   "the bars across can be anchored.")
    else:
        sheet.step("Input", "Width", "B", "", B, "mm", 0)
    hx = [c.hx for c in plan.cols]
    hy = [c.hy for c in plan.cols]
    e = eccentricity(plan, t.D)
    m_y = moment_across(plan, t.D)
    q_max, q_min = service_pressures(inp, plan, t.D)
    if any(hx):
        sheet.step("Interpretation 130", "Moment along of the horizontal shears about the underside, D as chosen in section 3", "(H_x1 + H_x2) D",
                   f"({_n(hx[0], 1)} + {_n(hx[1], 1)}) x {_n(t.D / 1000, 3)}", sum(hx) * t.D / 1000.0, "kN m", 2)
        sheet.step("Statics", "Eccentricity of the loads from the centre of the footing, with the horizontal shears' moment",
                   "e = a + x_r - L/2 + (H_x1 + H_x2) D / (P_1 + P_2)",
                   f"{_n(a, 0)} + {_n(er, 1)} - {_n(L / 2, 0)} + {_n(sum(hx) * t.D / 1000.0, 2)} x 1000 / {_n(p, 1)}", e, "mm", 1)
    else:
        sheet.step("Statics", "Eccentricity of the loads from the centre of the footing", "e = a + x_r - L/2",
                   f"{_n(a, 0)} + {_n(er, 1)} - {_n(L / 2, 0)}", e, "mm", 1)
    if inp.across():
        sheet.step("Statics", "Moment across, about the long axis at the underside: the columns' moments across and their horizontal shears "
                   "across times D", "M_y = M_y1 + M_y2 + (H_y1 + H_y2) D",
                   f"{_n(inp.m1_across_knm, 1)} + {_n(inp.m2_across_knm, 1)} + ({_n(hy[0], 1)} + {_n(hy[1], 1)}) x {_n(t.D / 1000, 3)}", m_y, "kN m", 2)
        sheet.step("Statics", "Service pressures at the corners", "q = (P_1 + P_2)(1 + alpha)/(L B) +/- 6 (P_1 + P_2) e/(B L^2) +/- 6 M_y/(L B^2)",
                   f"L x B = {_n(L / 1000, 3)} x {_n(B / 1000, 3)} m", f"{_n(q_max, 1)}, {_n(q_min, 1)}", "kN/m2")
    else:
        sheet.step("Statics", "Service pressures", "q = (P_1 + P_2)(1 + alpha)/(L B) +/- 6 (P_1 + P_2) e/(B L^2)",
                   f"L x B = {_n(L / 1000, 3)} x {_n(B / 1000, 3)} m", f"{_n(q_max, 1)}, {_n(q_min, 1)}", "kN/m2")
    sheet.check("bearing_soil", "Soil", "Largest pressure within the safe bearing pressure", "q_max", q_max, "<=", "q_safe", inp.sbc_kn_m2, "kN/m2", 1)
    sheet.check("contact", "Soil", "No loss of contact (smallest pressure not negative)", "q_min", q_min, ">=", "0", 0.0, "kN/m2", 1, ratio=False)

    # ------------------------------------------------------------------ along
    st = statics(inp, plan, t.D)
    sheet.section("3. Bending along the footing")
    sheet.step(f"{REF}, Table 18", "Factored column loads", "P_u1, P_u2 = gamma_f P", f"gamma_f = {_n(gamma)}", f"{_n(st.pu[0], 1)}, {_n(st.pu[1], 1)}", "kN")
    if any(hx):
        sheet.step(f"{REF}, Table 18", "Factored column moments along with the horizontal shears' moments about the underside (interpretation "
                   "130), clockwise positive", "M_u1, M_u2 = gamma_f (M + H_x D)", f"gamma_f = {_n(gamma)}, D = {_n(t.D, 0)}",
                   f"{_n(st.mu[0], 1)}, {_n(st.mu[1], 1)}", "kN m")
    elif any(st.mu):
        sheet.step(f"{REF}, Table 18", "Factored column moments along, clockwise positive", "M_u1, M_u2 = gamma_f M", f"gamma_f = {_n(gamma)}",
                   f"{_n(st.mu[0], 1)}, {_n(st.mu[1], 1)}", "kN m")
    sheet.step("Statics", "Factored net pressure at the left and right ends, varying linearly, from the column loads and moments only",
               "q_u = (P_u1 + P_u2)/(L B) -/+ 6 (P_u1 + P_u2) e/(B L^2)", "", f"{_n(st.q(0), 2)}, {_n(st.q(L), 2)}", "kN/m2")
    sheet.step(f"{REF}, Cl. 34.2.3.2", "Moments at the column faces (sagging positive, tension at the bottom)",
               "M_x = int q_u B (x - t) dt - P_u (x - x_c)" + (" + M_u" if any(st.mu) else ""),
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

    for name, m, d, asf, asr, g in (("bottom", t.m_pos, t.d_lb, t.as_flex_bottom, t.as_bottom, gb), ("top", t.m_hog, t.d_top, t.as_flex_top, t.as_top, gt)):
        mu_lim = is456.limiting_moment(fck, fy, B, d) / 1e6
        what = "greatest sagging, at a column face" if name == "bottom" else "greatest hogging, between the columns"
        sheet.check(f"mulim_{name}", f"{REF}, Annex G-1.1(c)", f"Bars along, {name}: no compression steel for the {what}", "M", m, "<=", "M_u,lim",
                    mu_lim, "kN m", 2)
        sheet.step(f"{REF}, Annex G-1.1(b)", f"Bars along, {name}: steel for the moment over the width B", "A_s", f"d = {_n(d, 1)}", asf, "mm2", 0)
        sheet.step(f"{REF}, Cl. 26.5.2.1", f"Bars along, {name}: steel required, not less than {'0.15' if fy <= 250 else '0.12'} percent", "A_s,req", "",
                   asr, "mm2", 0)
        sheet.step("Selected", f"Bars along, {name}: {g.n} T{g.dia} at {g.s:.0f}, the full length", "A_s,prov", "", g.area, "mm2", 0)
        sheet.check(f"as_{name}", f"{REF}, Cl. 26.5.2.1", f"Bars along, {name}: steel provided", "A_s,req", asr, "<=", "A_s,prov", g.area, "mm2", 0)
        sheet.check(f"spacing_{name}", f"{REF}, Cl. 26.3.3(b)", f"Bars along, {name}: spacing", "s", g.s, "<=", "s_max", sl.max_spacing_main(d), "mm", 0)
    sheet.step(f"{REF}, Cl. 26.2.1", "Development lengths at the full design stress", "L_d = phi 0.87 f_y / (4 tau_bd)",
               ", ".join(f"T{dd}" for dd in sorted({gb.dia, gt.dia})), ", ".join(_n(ld(dd), 0) for dd in sorted({gb.dia, gt.dia})), "mm", 0)
    for x, req, avail in t.anchor_bottom:
        bent = gb.bent
        sheet.check(f"anchor_bottom_{x:.0f}", f"{REF}, Cl. 26.2.1" + (", 26.2.2.1(b)" if bent else ""),
                    f"Bottom bars along developed beyond the face at x = {x:.0f}, at the stress there" + (", with end bends" if bent else ""),
                    "L_d sigma_s/(0.87 f_y)", req, "<=", "available", bent_value(avail, gb.dia, fy) if bent else avail, "mm", 0)
    if t.m_hog > 1e-9:
        req, avail = t.anchor_top
        sheet.check("anchor_top", f"{REF}, Cl. 26.2.1" + (", 26.2.2.1(b)" if gt.bent else ""),
                    "Top bars developed each side of the greatest hogging, at the stress there" + (", with end bends" if gt.bent else ""),
                    "L_d sigma_s/(0.87 f_y)", req, "<=", "available", bent_value(avail, gt.dia, fy) if gt.bent else avail, "mm", 0)

    # ------------------------------------------------------------------ across
    sheet.section("4. Bending across, under each column")
    for i, (band, c, pu) in enumerate(zip(t.bands, plan.cols, st.pu, strict=True), start=1):
        g = band.bars
        assert g is not None
        sheet.step("Interpretation 96", f"Band under column {i}: its depth plus 0.75 d_t each side, within the footing and the gap", "w",
                   f"{_n(c.D, 0)} + 1.5 x {_n(t.d_t, 1)}, from x = {_n(band.lo, 0)} to {_n(band.hi, 0)}", band.w, "mm", 0)
        if band.mb:
            side = "top" if band.mb > 0 else "bottom"
            qa, qk, y0 = band.pr
            h = B / 2000.0
            sheet.step(f"{REF}, Table 18", f"Column {i}: factored moment across, with its horizontal shear across times D", "M_ut = gamma_f (M_y + H_y D)",
                       f"{_n(gamma)} x ({_n(c.my, 1)} + {_n(c.hy, 1)} x {_n(t.D / 1000, 3)})", band.mb, "kN m", 2)
            if y0 <= -h + 1e-12:
                sheet.step("Interpretation 129", f"Column {i}: its load and moment across as a pressure across the width, varying linearly, heavier "
                           f"at the {side} edge", "q = P_u/B +/- 6 |M_ut|/B^2", f"{_n(pu, 1)} / {_n(B / 1000, 3)} +/- 6 x {_n(abs(band.mb), 2)} / "
                           f"{_n(B / 1000, 3)}^2", f"{_n(qa + qk * h, 2)}, {_n(qa - qk * h, 2)}", "kN/m")
            else:
                ecc = abs(band.mb) / pu
                sheet.step("Interpretation 129", f"Column {i}: e = |M_ut|/P_u = {_n(ecc * 1000, 0)} mm, more than B/6, so a triangle of pressure "
                           f"from the {side} edge over 3 (B/2 - e) = {_n((h - y0) * 1000, 0)} mm, the soil taking no tension",
                           "q_max = 2 P_u / (3 (B/2 - e))", f"2 x {_n(pu, 1)} / (3 x ({_n(h, 3)} - {_n(ecc, 3)}))", qa + qk * h, "kN/m", 2)
            sheet.step(f"{REF}, Cl. 34.2.3.2", f"Column {i}: moment at its face on the heavier side, the {side}", "M_t = int q (y - b/2) dy, b/2 to B/2",
                       "", band.m, "kN m", 2)
        else:
            sheet.step(f"{REF}, Cl. 34.2.3.2", f"Column {i}: moment at its face, its load spread across the width", "M_t = (P_u / B) a_t^2 / 2",
                       f"{_n(pu, 1)} / {_n(B / 1000, 3)} x {_n(band.a_t / 1000, 3)}^2 / 2", band.m, "kN m", 2)
        sheet.check(f"mulim_band{i}", f"{REF}, Annex G-1.1(c)", f"Band {i}: no compression steel", "M_t", band.m, "<=", "M_u,lim",
                    is456.limiting_moment(fck, fy, band.w, t.d_t) / 1e6, "kN m", 2)
        sheet.step(f"{REF}, Annex G-1.1(b), Cl. 26.5.2.1", f"Band {i}: steel for the moment, not less than the minimum", "A_s,req",
                   f"A_s = {_n(band.as_flex, 0)}", band.as_req, "mm2", 0)
        sheet.check(f"as_band{i}", f"{REF}, Cl. 26.5.2.1", f"Band {i}: {g.n} T{g.dia} at {g.s:.0f}", "A_s,req", band.as_req, "<=", "A_s,prov", g.area, "mm2", 0)
        sheet.check(f"spacing_band{i}", f"{REF}, Cl. 26.3.3(b)", f"Band {i}: spacing", "s", g.s, "<=", "s_max", sl.max_spacing_main(t.d_t), "mm", 0)
        if g.bent:
            r_b = bend_radius(g.dia, fy)
            sheet.check(f"anchor_band{i}", f"{REF}, Cl. 26.2.1, 26.2.2.1(b)", f"Band {i}: bars developed beyond the column face, with end bends "
                        f"(straight part to the start of the bend, r = {r_b:.0f})", "L_d sigma_s/(0.87 f_y)", band.ld_req, "<=",
                        "a_t - c - (r + phi) + 8 phi", bent_value(band.avail, g.dia, fy), "mm", 0)
        else:
            sheet.check(f"anchor_band{i}", f"{REF}, Cl. 26.2.1, 34.2.4.3", f"Band {i}: bars developed beyond the column face, at the stress there",
                        "L_d sigma_s/(0.87 f_y)", band.ld_req, "<=", "a_t - c", band.avail, "mm", 0)
    assert t.dist is not None
    sheet.step(f"{REF}, Cl. 26.5.2.1, 26.3.3(b)", f"Across, outside the bands: the minimum steel, T{t.dist.dia} at {t.dist.s:.0f}", "A_s,min",
               f"{'0.15' if fy <= 250 else '0.12'} percent of 1000 x {_n(t.D, 0)}", sl.min_steel(1000.0, t.D, fy), "mm2/m", 0)

    # ------------------------------------------------------------------ shear
    sheet.section("5. Shear")
    for sc in t.shear:
        sheet.step(f"{REF}, Cl. 34.2.4.1(a)", f"One-way shear along, at d from the face, {sc.where}, x = {sc.x:.0f} ({sc.steel} bars in tension)",
                   "V_u", f"M = {_n(sc.m, 1)} kN m", abs(sc.v), "kN", 1)
        sheet.check(f"shear_{sc.x:.0f}", f"{REF}, Cl. 34.2.4.1(a), Table 19", f"One-way shear, {sc.where}", "tau_v = V_u/(B d)", sc.tau, "<=", "tau_c",
                    sc.tc, "N/mm2", 3)
    for i, band in enumerate(t.bands, start=1):
        if band.a_t > t.d_t:
            sheet.check(f"shear_band{i}", f"{REF}, Cl. 34.2.4.1(a), Table 19",
                        f"One-way shear across, band {i}, at d from the column face" + (" on the heavier side" if band.mb else ""),
                        "tau_v = V_u/(w d), V_u the pressure beyond d" if band.mb else "tau_v = (P_u/B)(a_t - d)/(w d)", band.tau, "<=", "tau_c",
                        band.tc, "N/mm2", 3)
    for pz in t.punching:
        punching_lines(sheet, pz, "within the footing")

    # ------------------------------------------------------------------ bearing
    sheet.section("6. Transfer of load at the base of the columns")
    bearing = []
    for i, (c, pu) in enumerate(zip(plan.cols, st.pu, strict=True), start=1):
        ratio = min(2.0 * min(c.x, L - c.x) / c.D, B / c.b, 1.0 + 4.0 * t.D / max(c.b, c.D), 2.0)
        allow = 0.45 * fck * ratio
        sigma = pu * 1e3 / (c.b * c.D)
        bearing.append((sigma, allow, ratio))
        sheet.step(f"{REF}, Cl. 34.4", f"Column {i}: allowable bearing, A_1 within the footing at 1 in 2, sqrt(A_1/A_2) not more than 2",
                   "0.45 f_ck sqrt(A_1/A_2)", f"sqrt(A_1/A_2) = min(2 min(x, L - x)/D, B/b, 1 + 4 D/max(b, D), 2) = {_n(ratio, 3)}", allow, "N/mm2", 2)
        sheet.check(f"bearing{i}", f"{REF}, Cl. 34.4", f"Bearing at the base of column {i}", "sigma = P_u/(b D)", sigma, "<=", "sigma_allow", allow, "N/mm2", 2)
        if sigma > allow:
            sheet.flag("warning", f"Bearing under column {i} exceeds the allowable by {(sigma - allow) * c.b * c.D / 1e3:.0f} kN: carry the excess on "
                                  "column bars or dowels continued into the footing, or raise the concrete grade.", f"{REF}, Cl. 34.4")
        sheet.step(f"{REF}, Cl. 34.4.3", f"Column {i}: bars or dowels continued into the footing, at least 0.5 percent of the column", "A_s,dowel,min",
                   "", 0.005 * c.b * c.D, "mm2", 0)

    # ------------------------------------------------------------------ stability
    stab = stability(inp, plan, t.D)
    if stab is not None and (stab.h > 0 or stab.overturning):
        sheet.section("7. Sliding and overturning")
        sheet.step("IS 875 (Part 1):1987", "Own weight of the footing, its concrete only (the backfill left out)", "W_f = 25 L B D",
                   f"25 x {_n(L / 1000, 3)} x {_n(B / 1000, 3)} x {_n(t.D / 1000, 3)}", stab.w_f, "kN", 1)
        sheet.step("Input", "Dead loads of the columns", "P_d1 + P_d2", f"{_n(plan.cols[0].pd or 0.0, 1)} + {_n(plan.cols[1].pd or 0.0, 1)}", stab.pd,
                   "kN", 1)
        if stab.h > 0:
            sheet.step("Statics", "Horizontal shears at the column bases, their resultant", "H = sqrt((H_x1 + H_x2)^2 + (H_y1 + H_y2)^2)",
                       f"sqrt({_n(stab.hx, 1)}^2 + {_n(stab.hy, 1)}^2)", stab.h, "kN", 1)
            sheet.step(f"{REF}, Cl. 20.2", "Resistance to sliding: friction on 0.9 times the dead load (interpretation 131)",
                       "R = mu 0.9 (P_d1 + P_d2 + W_f)", f"{_n(inp.friction, 2)} x 0.9 x ({_n(stab.pd, 1)} + {_n(stab.w_f, 1)})", stab.r, "kN", 1)
            sheet.check("sliding", f"{REF}, Cl. 20.2", "Factor of safety against sliding", "R / H", stab.fs, ">=", "1.4", 1.4, "", 2)
        for ot in stab.overturning:
            what = "along" if ot.id.endswith("along") else "across"
            c1, c2 = plan.cols
            sub = (f"|{_n(c1.m, 1)} + {_n(c2.m, 1)} + ({_n(c1.hx, 1)} + {_n(c2.hx, 1)}) x {_n(t.D / 1000, 3)}|" if what == "along" else
                   f"|{_n(c1.my, 1)} + {_n(c2.my, 1)} + ({_n(c1.hy, 1)} + {_n(c2.hy, 1)}) x {_n(t.D / 1000, 3)}|")
            sheet.step("Statics", f"Overturning moment {what}, about {ot.about}: the column moments and the horizontal shears' moments about the "
                       "underside", "M_o = |M_1 + M_2 + (H_x1 + H_x2) D|" if what == "along" else "M_o = |M_y1 + M_y2 + (H_y1 + H_y2) D|", sub,
                       ot.m_o, "kN m", 2)
            sheet.step(f"{REF}, Cl. 20.1", f"Restoring moment of the dead loads and the footing about {ot.about}", ot.formula, "", ot.m_r, "kN m", 2)
            sheet.check(ot.id, f"{REF}, Cl. 20.1", f"Overturning about {ot.about}: the moments taken as imposed (interpretation 132)", "1.4 M_o",
                        1.4 * ot.m_o, "<=", "0.9 M_r", 0.9 * ot.m_r, "kN m", 1)

    # ------------------------------------------------------------------ flags and outputs
    moments = any((inp.m1_service_knm, inp.m2_service_knm, inp.m1_across_knm, inp.m2_across_knm)) or inp.horizontal()
    sheet.flag("info", "The footing is taken as rigid: the soil pressure varies linearly along it and " +
               ("across it." if inp.across() else "is uniform across it."))
    sheet.flag("info", "One-way shear uses tau_c of Table 19 without the enhancement for slabs, which is on the safe side.")
    punching_flags(sheet, t.punching)
    if inp.depth_mm and not t.ok_shear:
        sheet.flag("warning", "The depth entered fails a shear check: increase it, or leave it blank for the engine to choose.")
    if moments:
        what = "moments and horizontal shears" if inp.horizontal() else "moments"
        sheet.flag("info", f"The column {what} are one load case as entered. {what.capitalize()} that reverse (wind, earthquake) need a design for "
                           "each sense.")
        if not inp.dead_loads():
            sheet.flag("info", "Overturning (Cl. 20.1) is not checked: enter the dead load of each column to check it.", f"{REF}, Cl. 20.1")
    for i, band in enumerate(t.bands, start=1):
        if band.pr[2] > -B / 2000.0 + 1e-12:
            sheet.flag("info", f"Column {i}'s moment across is more than its load times B/6: its band is designed for a triangle of pressure over "
                               f"{(B / 2000.0 - band.pr[2]) * 1000.0:.0f} mm from the heavier edge, the soil taking no tension, so the lighter side "
                               "carries no bending.")
    if abs(e) > 1.0:
        sheet.flag("info", f"The resultant is {abs(e):.0f} mm from the centre of the footing, so the pressure varies along it; the design uses that "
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
    charts = _charts(st)

    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    p_ratio = max(pz.tau / pz.allow for pz in t.punching)
    key_results = [
        {"label": "Size L x B x D", "sym": "", "value": f"{L:.0f} x {B:.0f} x {t.D:.0f}", "unit": "mm", "dp": 0},
        {"label": "Left end to column 1", "sym": "a", "value": a, "unit": "mm", "dp": 0},
        {"label": "Largest pressure", "sym": "q_max", "value": round(q_max, 1), "unit": "kN/m2", "dp": 1},
        {"label": "Bottom bars along", "sym": "", "value": reinforcement["bottom"]["label"], "unit": "", "dp": 0},
        {"label": "Top bars along", "sym": "", "value": reinforcement["top"]["label"], "unit": "", "dp": 0},
        {"label": "Bars across, bands", "sym": "", "value": " / ".join(b["label"] for b in reinforcement["bands"]), "unit": "", "dp": 0},
        {"label": "Punching ratio", "sym": "", "value": round(p_ratio, 3), "unit": "", "dp": 3},
        *([{"label": "Sliding factor of safety", "sym": "R/H", "value": round(stab.fs, 2), "unit": "", "dp": 2}] if stab and stab.h > 0 else []),
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
        {"label": "Concrete", "sym": "", "value": quantities["concrete_m3"], "unit": "m3", "dp": 3},
    ]
    data = {
        "cover": cover, "L": L, "B": B, "a": a, "D": t.D, "x1": c1.x, "x2": c2.x, "e": round(e, 6), "x_r": round(er, 6),
        "q_max": round(q_max, 6), "q_min": round(q_min, 6), "q_u_left": round(st.q(0), 6), "q_u_right": round(st.q(L), 6),
        "pu1": round(st.pu[0], 6), "pu2": round(st.pu[1], 6), "mu1": round(st.mu[0], 6), "mu2": round(st.mu[1], 6),
        "mb1": round(st.mb[0], 6), "mb2": round(st.mb[1], 6), "m_across": round(m_y, 6), "h_along": sum(hx), "h_across": sum(hy),
        "faces": st.faces(), "m_faces": [round(st.moment(x), 6) for x in st.faces()], "v_faces": [round(st.shear(x), 6) for x in st.faces()],
        "m_pos": round(t.m_pos, 6), "x_pos": t.x_pos, "m_hog": round(t.m_hog, 6), "x_hog": round(t.x_hog, 3),
        "d_t": round(t.d_t, 3), "d_b": round(t.d_lb, 3), "d_top": round(t.d_top, 3),
        "dia_bottom": gb.dia, "dia_top": gt.dia, "dia_across": dia_t, "dia_dist": t.dist.dia,
        "as_flex_bottom": round(t.as_flex_bottom, 4), "as_bottom": round(t.as_bottom, 4), "as_prov_bottom": round(gb.area, 4),
        "n_bottom": gb.n, "s_bottom": gb.s, "bent_bottom": gb.bent,
        "as_flex_top": round(t.as_flex_top, 4), "as_top": round(t.as_top, 4), "as_prov_top": round(gt.area, 4), "n_top": gt.n, "s_top": gt.s,
        "bent_top": gt.bent,
        "anchor_bottom": [[x, round(r, 3), round(av, 3)] for x, r, av in t.anchor_bottom],
        "anchor_top": [round(t.anchor_top[0], 3), round(t.anchor_top[1], 3)],
        "bands": [{"lo": round(b.lo, 3), "hi": round(b.hi, 3), "w": round(b.w, 3), "a_t": b.a_t, "m": round(b.m, 6), "as_flex": round(b.as_flex, 4),
                   "as_req": round(b.as_req, 4), "as_prov": round(b.bars.area, 4) if b.bars else 0, "n": b.bars.n if b.bars else 0,
                   "s": b.bars.s if b.bars else 0, "bent": b.bars.bent if b.bars else False, "ld_req": round(b.ld_req, 3),
                   "avail": round(b.avail, 3), "v": round(b.v, 6), "tau": round(b.tau, 6), "tc": round(b.tc, 6), "mb": round(b.mb, 6),
                   "q_heavy": round(b.pr[0] + b.pr[1] * B / 2000.0, 6), "q_light": round(max(b.pr[0] - b.pr[1] * B / 2000.0, 0.0), 6),
                   "contact": round(B / 2000.0 * 1000.0 - b.pr[2] * 1000.0, 3)} for b in t.bands],
        "s_dist": t.dist.s,
        "shear": [{"x": round(s.x, 3), "where": s.where, "v": round(s.v, 6), "m": round(s.m, 6), "steel": s.steel, "d": round(s.d, 3),
                   "tau": round(s.tau, 6), "tc": round(s.tc, 6)} for s in t.shear],
        "punching": [punching_data(pz) for pz in t.punching],
        "bearing": [{"sigma": round(s, 6), "allow": round(al, 6), "ratio": round(r, 6)} for s, al, r in bearing],
        "stability": None if stab is None else {
            "w_f": round(stab.w_f, 6), "pd": round(stab.pd, 6), "h": round(stab.h, 6), "r": round(stab.r, 6),
            "fs": round(stab.fs, 6) if stab.h > 0 else None,
            "overturning": [{"id": o.id, "about": o.about, "m_o": round(o.m_o, 6), "m_r": round(o.m_r, 6)} for o in stab.overturning]},
    }
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok), "checks_total": len(checks), "max_utilisation": max(utils) if utils else None,
        "key_results": key_results, "data": data, "reinforcement": reinforcement, "sheet": sheet.to_dict(), "bbs": bbs,
        "quantities": quantities, "drawing": drawing, "charts": charts,
    }


def _charts(st: Statics) -> list[dict[str, Any]]:
    L = st.plan.L
    xs = sorted({*(L * i / 120.0 for i in range(121)), *st.faces(), st.greatest_hogging()[0]})
    m = [[round(x / 1000.0, 4), round(st.moment(x), 2)] for x in xs]
    v = [[round(x / 1000.0, 4), round(st.shear(x), 2)] for x in xs]
    cols = [[round(x / 1000.0, 4), 0.0] for x in (c.x for c in st.plan.cols)]
    return [
        {"id": "moments", "title": "Bending moment along the footing (factored)", "x": {"label": "x", "unit": "m"}, "y": {"label": "M_u", "unit": "kN m"},
         "series": [{"name": "Bending moment", "kind": "line", "points": m}, {"name": "Column centre lines", "kind": "point", "points": cols}],
         "note": "x from the left end. Sagging (tension at the bottom) positive; hogging between the columns negative. Each column's load is spread over "
                 "its depth; the design takes the faces."},
        {"id": "shear", "title": "Shear force along the footing (factored)", "x": {"label": "x", "unit": "m"}, "y": {"label": "V_u", "unit": "kN"},
         "series": [{"name": "Shear force", "kind": "line", "points": v}, {"name": "Column centre lines", "kind": "point", "points": cols}],
         "note": "x from the left end; the net soil pressure up, the column loads down."},
    ]


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped", "stop_message": message,
        "checks_passed": sum(1 for c in sheet.checks() if c.ok), "checks_total": len(sheet.checks()), "max_utilisation": None, "key_results": [],
        "data": {}, "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }
