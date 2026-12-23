"""Isolated rectangular footing under a rectangular column, of uniform depth or with a sloped or stepped top, to IS 456:2000.

Size from the service loads and the safe bearing pressure, with moments in both planes and no
loss of contact; depth from flexure without compression steel, one-way shear at d from the column
faces (Cl. 34.2.4.1(a)) and punching shear at d/2 (Cl. 31.6, 34.2.4.1(b)), with the share of the column's moments carried by
eccentric shear on the perimeter (Cl. 31.3.3, 31.6.2.2; interpretation 133); steel both ways at
the column faces (Cl. 34.2.3), the short-direction steel split by the central band rule
(Cl. 34.3.1(b)); development length within the projection (Cl. 34.2.4.3); bearing at the base
of the column (Cl. 34.4); edge thickness (Cl. 34.1.2); cover for footings (Cl. 26.4.2.2).

A sloped or stepped top (Cl. 34.1.1; interpretations 148 to 152): the concrete in compression is the section's own width above
the neutral axis (``rc_section.Tiered``, the stress block of Cl. 38.1), and bending, one-way shear and punching are checked at
every section: at the faces and the critical sections above, then across the slope or at the step, where the lower step is
checked as a footing under the upper one; development beyond the step (Cl. 34.2.4.3); one-way shear on the section's area above
the bars, punching on the least depth of each perimeter; the frustum of Cl. 34.4 kept under the top; the edge thickness on the
edge depth.

Under moments the factored pressure varies linearly, as under a rigid footing in full contact, and bending and shear take
the forces on one side of each section (Cl. 34.2.3.1; interpretation 35); the largest pressure over the whole footing may be
chosen instead.

Directions: L, the length, is in the plane of the column depth D_c; B, the width, in the plane of
the column width b_c. "Bars along L" span the length and are spread across the width.

Worked example (the defaults): column 300 x 450, service load 800 kN, no moment, safe bearing
pressure 200 kN/m2, 10 percent for the footing's own weight, M25 / Fe 415, cover 50.
tests/handcheck/check_footing.py reproduces the results independently.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engineering import is456, punching
from app.engineering import is456_slabs as sl
from app.engineering import rc_section as rc
from app.engineering.rebar import bar_area, bend_radius
from app.engineering.trace import CalcSheet
from app.modules.structural.domain import earthwork as ew
from app.modules.structural.domain.footing_outline import STEEP_SLOPE, Outline

ELEMENT_TYPE = "footing"
ENGINE_VERSION = "1.6.0"
CODE_BASIS = ("IS 456:2000", "IS 2502:1963")
REF = is456.CODE

FOOTING_BAR_DIAMETERS = (10, 12, 16, 20, 25)
FOOTING_MIN_COVER = 50.0  # Cl. 26.4.2.2
EDGE_MIN = 150.0  # Cl. 34.1.2, footings on soil
STEP = 50.0  # plan dimensions and depth are set out in 50 mm steps
MAX_PROJECTION = 3000.0  # mm, the largest projection tried when the plan grows to anchor the bars
PRACTICAL_MIN_SPACING = 100.0
BEND_90_VALUE = 8.0  # Cl. 26.2.2.1(b): anchorage value of a bend, 4 diameters per 45 degrees
BEND_LEG_DIAMETERS = 12.0  # leg of an end bend: 90 degree bend plus a straight extension (IS 2502 practice)
SLOPE_SECTIONS = 20  # sections across a slope, at equal steps from where it begins (or from d) to the edge (interpretation 149)


def bent_value(straight: float, dia: float, fy: float) -> float:
    """Anchorage of a bar bent up 90 degrees at its end: the straight part, which stops where the bend starts (r + phi inside the
    bar's outer face, IS 2502 radius r), plus the bend's 8 diameters (Cl. 26.2.2.1(b))."""
    return straight - (bend_radius(dia, fy) + dia) + BEND_90_VALUE * dia


def _f(default: Any, title: str, group: str, unit: str = "", show_if: dict[str, Any] | None = None, labels: dict[str, str] | None = None,
       blank: str | None = None, **kw: Any) -> Any:
    """A field with the property grid's metadata; ``blank`` is what an empty optional field means (the grid shows "auto" without it)."""
    extra: dict[str, Any] = {"group": group, "unit": unit}
    if show_if:
        extra["show_if"] = show_if
    if labels:
        extra["labels"] = labels
    if blank:
        extra["blank"] = blank
    return Field(default, title=title, json_schema_extra=extra, **kw)


class FootingInput(BaseModel):
    """Everything the footing engine reads. Lengths in mm, loads in kN, moments in kN m, pressures in kN/m2."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("F1", "Footing mark", "Member", min_length=1, max_length=40)
    column_width_mm: float = _f(300, "Column width b_c", "Column", "mm", ge=150, le=2000, description="In the plane of the footing width B")
    column_depth_mm: float = _f(450, "Column depth D_c", "Column", "mm", ge=150, le=3000, description="In the plane of the footing length L")

    p_service_kn: float = _f(800, "Service axial load", "Loading", "kN", gt=0, le=1e5, description="Dead + imposed, unfactored")
    m_l_service_knm: float = _f(0, "Service moment in the plane of L", "Loading", "kN m", ge=0, le=1e5)
    m_b_service_knm: float = _f(0, "Service moment in the plane of B", "Loading", "kN m", ge=0, le=1e5)
    load_factor: float = _f(1.5, "Load factor", "Loading", "", ge=1.0, le=2.0, description="For design of the concrete, Table 18")
    self_weight_pct: float = _f(10, "Allowance for own weight", "Loading", "%", ge=0, le=40, description="Footing and backfill, for sizing only")
    pressure_for_design: Literal["linear", "uniform"] = _f(
        "linear", "Pressure for bending and shear", "Loading", labels={"linear": "Linear", "uniform": "Largest, uniform"},
        description="With moments: the linear pressure of a rigid footing, or its largest value taken as uniform (on the safe side). The same without moments")

    sbc_kn_m2: float = _f(200, "Safe bearing pressure", "Soil", "kN/m2", gt=0, le=5000, description="Net, from the soil investigation")
    founding_depth_mm: float | None = _f(None, "Founding depth", "Soil", "mm", blank="none", ge=300, le=10000,
                                         description="Ground to the underside of the footing, for the excavation and backfill. Blank: not measured")
    pcc_thickness_mm: float = ew.pcc_thickness_field()
    pcc_margin_mm: float = ew.pcc_margin_field()
    working_space_mm: float = ew.working_space_field()
    side_slope: float = ew.side_slope_field()

    length_mm: float | None = _f(None, "Length L", "Size", "mm", ge=500, le=20000, description="Blank: sized by the engine, equal projections")
    width_mm: float | None = _f(None, "Width B", "Size", "mm", ge=500, le=20000, description="Blank: sized by the engine, equal projections")
    depth_mm: float | None = _f(None, "Depth D", "Size", "mm", ge=200, le=3000, description="At the column. Blank: the least depth that passes")
    top: Literal["flat", "sloped", "stepped"] = _f(
        "flat", "Top of the footing", "Size", labels={"flat": "Flat, uniform depth", "sloped": "Sloped", "stepped": "Stepped"},
        description="Sloped or stepped: thinner towards the edges, checked at every section (Cl. 34.1.1)")
    edge_depth_mm: float | None = _f(None, "Depth at the edge D_e", "Size", "mm", show_if={"top": ["sloped", "stepped"]}, ge=100, le=2950,
                                     description="Sloped: at the edges; stepped: the lower step. Blank: the least that passes")
    top_margin_mm: float = _f(75, "Level top beyond the column", "Size", "mm", show_if={"top": "sloped"}, ge=0, le=1000,
                              description="The flat margin round the column before the slope begins, for the column's formwork")
    step_offset_mm: float | None = _f(None, "Upper step beyond the column", "Size", "mm", show_if={"top": "stepped"}, ge=50, le=5000,
                                      description="On each side. Blank: half the shorter projection, in 50 mm steps")

    fck: Literal[20, 25, 30, 35, 40] = _f(25, "Concrete grade", "Materials", "N/mm2", labels={str(g): f"M{g}" for g in (20, 25, 30, 35, 40)})
    fy: Literal[250, 415, 500, 550] = _f(415, "Steel", "Materials", "N/mm2", labels={str(g): f"Fe {g}" for g in is456.STEEL_GRADES})
    exposure: Literal["mild", "moderate", "severe", "very_severe", "extreme"] = _f(
        "moderate", "Exposure", "Materials", labels={"mild": "Mild", "moderate": "Moderate", "severe": "Severe", "very_severe": "Very severe", "extreme": "Extreme"})
    clear_cover_mm: float | None = _f(None, "Clear cover", "Materials", "mm", ge=40, le=100, description="Blank: 50 mm or Table 16, whichever is more")
    max_aggregate_mm: float = _f(20, "Aggregate size", "Materials", "mm", ge=10, le=40)
    bar_dia_mm: Literal[10, 12, 16, 20, 25] | None = _f(None, "Bar size", "Reinforcement", "mm", description="Blank lets the engine choose")

    @model_validator(mode="after")
    def _consistent(self) -> FootingInput:
        if (self.length_mm is None) != (self.width_mm is None):
            raise ValueError("Enter both the length and the width, or leave both blank for the engine to size the footing.")
        if self.length_mm is not None and self.width_mm is not None:
            if self.length_mm <= self.column_depth_mm or self.width_mm <= self.column_width_mm:
                raise ValueError("The footing must be larger than the column in both directions.")
        if self.top != "flat" and self.depth_mm is not None and self.edge_depth_mm is not None and self.edge_depth_mm >= self.depth_mm:
            raise ValueError("The depth at the edge must be less than the depth at the column.")
        return self


@dataclass(frozen=True)
class Pressures:
    q_max: float
    q_min: float


def service_pressures(inp: FootingInput, L: float, B: float) -> Pressures:
    """Gross service pressures with the own-weight allowance, kN/m2 (L, B in m)."""
    p = inp.p_service_kn * (1 + inp.self_weight_pct / 100.0)
    a = L * B
    var = 6 * inp.m_l_service_knm / (B * L * L) + 6 * inp.m_b_service_knm / (L * B * B)
    return Pressures(p / a + var, p / a - var)


@dataclass(frozen=True)
class FactoredPressure:
    """The factored net upward pressure from the column load (own weight excluded, as it bears on its own reaction), N/mm2:
    q(x, y) = q0 + k_l x + k_b y, with x along L and y along B from the footing's centre, in mm (interpretation 35). The moments
    are not negative, so the larger pressure is on the side of positive x and y. The slopes are nought for a uniform pressure."""

    q0: float
    k_l: float  # N/mm3
    k_b: float
    half_l: float  # mm
    half_b: float

    @property
    def q_max(self) -> float:
        return self.q0 + self.k_l * self.half_l + self.k_b * self.half_b

    @property
    def q_min(self) -> float:
        return self.q0 - self.k_l * self.half_l - self.k_b * self.half_b

    @property
    def uniform(self) -> bool:
        return self.k_l == 0 and self.k_b == 0


def factored_pressure(inp: FootingInput, L: float, B: float) -> FactoredPressure:
    """The factored net pressure on a plan L x B (mm): linear under the moments, P_u/A + M_u x / I, I = B L^3/12 and L B^3/12 (a rigid
    footing in full contact); or, where chosen, its largest value at a corner over the whole footing."""
    pu, ml, mb = inp.load_factor * inp.p_service_kn, inp.load_factor * inp.m_l_service_knm, inp.load_factor * inp.m_b_service_knm
    q0 = pu * 1e3 / (L * B)
    k_l, k_b = 12.0 * ml * 1e6 / (B * L ** 3), 12.0 * mb * 1e6 / (L * B ** 3)
    if inp.pressure_for_design == "uniform":
        return FactoredPressure(q0 + k_l * L / 2 + k_b * B / 2, 0.0, 0.0, L / 2, B / 2)
    return FactoredPressure(q0, k_l, k_b, L / 2, B / 2)


def face_pressures(q0: float, k: float, c: float, a: float, d: float = 0.0) -> tuple[float, float]:
    """The pressure q0 + k x averaged across the footing, at d beyond the face at x = c and at the edge at x = c + a, N/mm2."""
    return q0 + k * (c + d), q0 + k * (c + a)


def face_moment(q0: float, k: float, c: float, a: float, width: float) -> float:
    """Cl. 34.2.3.1: the moment, about the face at x = c, of the pressure q0 + k x over the whole width beyond it to the edge at c + a,
    N mm; the trapezoid of pressure gives width a^2 (q_f + 2 q_e)/6. A pressure varying across the width adds nothing over it."""
    qf, qe = face_pressures(q0, k, c, a)
    return width * a * a * (qf + 2.0 * qe) / 6.0


def face_shear(q0: float, k: float, c: float, a: float, d: float, width: float) -> float:
    """Cl. 34.2.4.1(a): the pressure over the whole width beyond d from the face at x = c, N."""
    if a <= d:
        return 0.0
    qd, qe = face_pressures(q0, k, c, a, d)
    return width * (a - d) * (qd + qe) / 2.0


def size_plan(inp: FootingInput) -> tuple[float, float]:
    """Smallest L x B (mm) with equal projections, in 50 mm steps, that keeps the pressure within limits."""
    bc, dc = inp.column_width_mm, inp.column_depth_mm
    a = STEP
    while a < 20000:
        L, B = dc + 2 * a, bc + 2 * a
        L, B = math.ceil(L / STEP - 1e-9) * STEP, math.ceil(B / STEP - 1e-9) * STEP
        pr = service_pressures(inp, L / 1000, B / 1000)
        if pr.q_max <= inp.sbc_kn_m2 + 1e-9 and pr.q_min >= -1e-9:
            return L, B
        a += STEP / 2
    return math.inf, math.inf


def bars_across(as_req: float, width: float, dia: int, s_max: float, cover: float) -> tuple[float, int, float]:
    """(spacing, count, area provided) for an area spread over a width, spacing in 10 mm steps."""
    a1 = bar_area(dia)
    n = max(math.ceil(as_req / a1 - 1e-9), 2)
    usable = width - 2 * cover - dia
    s = usable / (n - 1)
    if s > s_max:
        n = math.ceil(usable / s_max - 1e-9) + 1
    s = math.floor(usable / (n - 1) / 10.0 + 1e-9) * 10.0
    return s, n, n * a1


def bars_short_direction(as_b: float, L: float, B: float, dia: int, s_max: float, cover: float) -> tuple[int, float, int, float, float]:
    """Bars along B (spanning the width, spread along the length): (n in band, band spacing, n in each outer part, outer spacing, area).

    Cl. 34.3.1(b): the central band of width B takes 2/(beta + 1) of the steel, the rest is spread in
    the outer parts. Where the outer parts are too narrow for bars of their own, the bars are spread
    uniformly over the length, with enough of them inside the band to carry its share.
    """
    a1 = bar_area(dia)
    beta = L / B
    band_req = as_b * 2.0 / (beta + 1.0)
    rest = (as_b - band_req) / 2.0
    outer_usable = (L - B) / 2.0 - cover
    if outer_usable < PRACTICAL_MIN_SPACING:
        usable = L - 2.0 * cover - dia
        n = max(math.ceil(as_b / a1 - 1e-9), 2, math.ceil(usable / s_max - 1e-9) + 1)
        while True:
            s = math.floor(usable / (n - 1) / 10.0 + 1e-9) * 10.0
            start = (L - (n - 1) * s) / 2.0  # the bars are centred on the footing
            in_band = sum(1 for i in range(n) if (L - B) / 2.0 - 1e-6 <= start + i * s <= (L + B) / 2.0 + 1e-6)
            if in_band * a1 >= band_req - 1e-9 and s <= s_max + 1e-9:
                return in_band, s, (n - in_band) // 2, s, n * a1
            n += 1
    n_band = max(math.ceil(band_req / a1 - 1e-9), 2)
    s_band = math.floor((B - dia) / (n_band - 1) / 10.0 + 1e-9) * 10.0
    if s_band > s_max:
        s_band = math.floor(s_max / 10.0) * 10.0
        n_band = math.ceil((B - dia) / s_band - 1e-9) + 1
    n_out = max(math.ceil(rest / a1 - 1e-9), math.ceil(outer_usable / s_max - 1e-9), 1)
    s_out = math.floor(outer_usable / n_out / 10.0 + 1e-9) * 10.0
    return n_band, s_band, n_out, s_out, (n_band + 2 * n_out) * a1


@dataclass(frozen=True)
class Bending:
    """Bending at a vertical section s beyond the column face, square to the bars along L or B (Cl. 34.2.3, 34.1.1)."""

    s: float  # mm beyond the column face
    h: float  # depth of the footing at the section, mm
    top_width: float  # width of the section at its top, mm
    d: float  # effective depth, mm
    m: float  # kN m
    mu_lim: float  # kN m
    as_flex: float  # mm2; inf where the section would need compression steel
    xu: float  # neutral-axis depth, mm


@dataclass(frozen=True)
class OneWay:
    """One-way shear at a vertical section s beyond the column face (Cl. 34.2.4.1(a); interpretation 150)."""

    s: float  # mm
    v: float  # kN
    area: float  # mm2: the section above the bars, its width times the mean effective depth
    tau: float
    tc: float


@dataclass(frozen=True)
class Punch:
    """Punching on a perimeter t beyond the faces of the column or of the upper step (Cl. 31.6; interpretation 151)."""

    around: str  # "column" or "step"
    t: float  # mm
    a1: float  # side along L, mm
    a2: float  # side along B
    d: float  # effective depth: the least on the perimeter
    b0: float
    vp: float  # kN
    tau_direct: float
    tau: float
    allow: float
    ks: float
    inside: bool
    tr_l: punching.Transfer | None
    tr_b: punching.Transfer | None


@dataclass(frozen=True)
class Trial:
    """Everything that depends on the depths and the bar size. The face, d and d/2 values come first in ``bending``,
    ``shear`` and ``punches``; the sections beyond them follow for a sloped or stepped top."""

    D: float
    De: float
    dia: int
    outline: Outline
    d_l: float  # bars along L, outer layer, at the column
    d_b: float  # bars along B, inner layer
    m_l: float  # kN m, at the face, over the width B
    m_b: float  # kN m, over the length L
    as_l: float  # mm2 required (flexure at every section, or the minimum), over B
    as_b: float  # mm2 required, over L
    as_flex_l: float  # at the face
    as_flex_b: float
    s_l: float  # spacing of bars along L
    n_l: int
    n_b_band: int
    n_b_outer: int  # in each outer portion
    s_b_band: float
    s_b_outer: float
    as_prov_l: float
    as_prov_b: float
    v1_l: float  # kN, one-way shear across the width at d from the face
    v1_b: float
    tau1_l: float
    tau1_b: float
    tc_l: float
    tc_b: float
    vp: float  # kN, punching at d/2 from the column
    b0: float
    tau_p: float
    tau_p_allow: float
    ks: float
    ok_flexure: bool
    ok_shear: bool
    ok_spacing: bool
    ok_anchorage: bool
    bent_ends: bool  # bars need a 90 degree bend at each end to develop their stress
    tau_p_direct: float = math.nan  # N/mm2, V_p / (b_0 d)
    inside: bool = True  # the perimeter at d/2 lies within the footing, so the moments' shear share is added
    tr_l: punching.Transfer | None = None  # the moment in the plane of L carried by eccentric shear
    tr_b: punching.Transfer | None = None
    bending: dict[str, tuple[Bending, ...]] = field(default_factory=dict)
    shear: dict[str, tuple[OneWay, ...]] = field(default_factory=dict)
    punches: tuple[Punch, ...] = ()
    step_anchorage: dict[str, tuple[float, float]] = field(default_factory=dict)  # (needed, available) beyond the step, mm
    bend_room: bool = True  # end bends, where used, fit within the edge depth
    gross_l: float = math.nan  # mm2, the section at the column face that bars along L cross
    gross_b: float = math.nan


def step_offset(inp: FootingInput, L: float, B: float) -> float:
    """The upper step's projection beyond the column faces: as entered, or half the shorter projection, down to 50 mm steps."""
    if inp.step_offset_mm is not None:
        return float(inp.step_offset_mm)
    a = min(L - inp.column_depth_mm, B - inp.column_width_mm) / 2.0
    return max(math.floor(a / 2.0 / STEP + 1e-9) * STEP, STEP)


def outline_for(inp: FootingInput, L: float, B: float, D: float, De: float) -> Outline | None:
    """The footing's outline; None where the level top or the upper step does not fit within the plan."""
    if inp.top == "flat":
        return Outline("flat", L, B, D, D, L, B)
    margin = inp.top_margin_mm if inp.top == "sloped" else step_offset(inp, L, B)
    Lt, Bt = inp.column_depth_mm + 2.0 * margin, inp.column_width_mm + 2.0 * margin
    if Lt >= L - 1e-9 or Bt >= B - 1e-9 or De >= D:
        return None
    return Outline(inp.top, L, B, D, De, Lt, Bt)


def _start(out: Outline, along: str, c: float) -> float:
    """Where the slope or the step begins, beyond the column face."""
    return (out.Lt if along == "L" else out.Bt) / 2.0 - c


def bending_offsets(out: Outline, along: str, c: float, a: float) -> list[float]:
    """Sections for bending, beyond the column face: the face (Cl. 34.2.3.2); the step's face; across a slope, at equal steps
    from where it begins to the edge (Cl. 34.1.1, interpretation 149)."""
    if out.top == "flat":
        return [0.0]
    start = _start(out, along, c)
    if out.top == "stepped":
        return [0.0, start]
    return [0.0] + [start + (a - start) * i / SLOPE_SECTIONS for i in range(1, SLOPE_SECTIONS)]


def shear_offsets(out: Outline, along: str, c: float, a: float, d: float, d_low: float) -> list[float]:
    """Sections for one-way shear: d from the column face (Cl. 34.2.4.1(a)); the lower step's d from the step's face; across a
    slope, at equal steps from d to the edge (Cl. 34.1.1)."""
    if out.top == "flat" or a <= d:
        return [d]
    if out.top == "stepped":
        far = _start(out, along, c) + d_low
        return [d] + ([far] if far < a else [])
    return [d] + [d + (a - d) * i / SLOPE_SECTIONS for i in range(1, SLOPE_SECTIONS)]


def trial(inp: FootingInput, L: float, B: float, D: float, dia: int, cover: float, p: FactoredPressure, De: float | None = None) -> Trial | None:
    out = outline_for(inp, L, B, D, D if De is None else De)
    if out is None:
        return None
    fck, fy = float(inp.fck), float(inp.fy)
    bc, dc = inp.column_width_mm, inp.column_depth_mm
    flat = out.top == "flat"
    d_l = D - cover - dia / 2.0
    d_b = D - cover - 1.5 * dia
    a_l, a_b = (L - dc) / 2.0, (B - bc) / 2.0  # projections, mm
    # per direction of the bars: the pressure's slope, the column's half size, the projection, the width across, the height of
    # the bars' centre above the cover
    side = {"L": (p.k_l, dc / 2.0, a_l, B, dia / 2.0), "B": (p.k_b, bc / 2.0, a_b, L, 1.5 * dia)}

    def bending(along: str, s: float) -> Bending:
        k, c, a, width, lay = side[along]
        shape = out.across(along, c + s)
        d = shape.depth - cover - lay
        # N mm, Cl. 34.2.3.1 and 34.2.3.2: the pressure beyond the section, on the side of the larger pressure
        m = face_moment(p.q0, k, c + s, a - s, width)
        if flat:
            mu_lim = is456.limiting_moment(fck, fy, width, d)
            fd = is456.design_rectangular(m, fck, fy, width, d, 0) if m <= mu_lim else None
            as_flex, xu = (fd.ast_req, fd.xu) if fd else (math.inf, math.nan)
        else:  # Cl. 34.1.1: the concrete in compression is the section's own width above the neutral axis
            mu_lim = rc.flexure_limiting_moment(shape, d, fck, fy)
            r = rc.flexure_tension_steel(shape, d, m, fck, fy)
            as_flex, xu = r if r else (math.inf, math.nan)
        return Bending(s, shape.depth, shape.top, d, m / 1e6, mu_lim / 1e6, as_flex, xu)

    face = {a: bending(a, 0.0) for a in side}
    if not all(math.isfinite(b.as_flex) for b in face.values()):
        nan = math.nan
        return Trial(D, out.De, dia, out, d_l, d_b, face["L"].m, face["B"].m, nan, nan, face["L"].as_flex, face["B"].as_flex, nan, 0, 0, 0, nan, nan,
                     0, 0, nan, nan, nan, nan, nan, nan, nan, nan, nan, nan, nan, False, False, False, False, False)
    bend = {a: (face[a], *(bending(a, s) for s in bending_offsets(out, a, side[a][1], side[a][2])[1:])) for a in side}
    ok_flexure = all(math.isfinite(b.as_flex) for cuts in bend.values() for b in cuts)
    gross = {a: out.across(a, side[a][1]).area for a in side}  # the section at the column face
    # Cl. 26.5.2.1: not less than the minimum of the gross section at the face; the bars run the full length, so they are what
    # the most demanding section needs
    as_req = {a: max(max(b.as_flex for b in bend[a]), sl.min_steel(gross[a], 1.0, fy)) for a in side}
    if not ok_flexure:
        nan = math.nan
        return Trial(D, out.De, dia, out, d_l, d_b, face["L"].m, face["B"].m, as_req["L"], as_req["B"], face["L"].as_flex, face["B"].as_flex, nan, 0,
                     0, 0, nan, nan, 0, 0, nan, nan, nan, nan, nan, nan, nan, nan, nan, nan, nan, False, False, False, False, False, bending=bend)
    # Cl. 26.3.3(b): the spacing on the effective depth at the column face, where the bars carry their stress
    s_max_l, s_max_b = sl.max_spacing_main(d_l), sl.max_spacing_main(d_b)
    s_l, n_l, ap_l = bars_across(as_req["L"], B, dia, s_max_l, cover)
    # Cl. 34.3.1(b): in the short direction, 2/(beta + 1) of the steel in a central band of width B
    n_band, s_band, n_out, s_out, ap_b = bars_short_direction(as_req["B"], L, B, dia, s_max_b, cover)
    ap = {"L": ap_l, "B": ap_b}
    ok_spacing = min(s_l, s_band, s_out if n_out else s_band) >= PRACTICAL_MIN_SPACING - 1e-9 and min(s_l, s_band, s_out if n_out else s_band) - dia >= \
        is456.min_clear_bar_spacing_horizontal(dia, inp.max_aggregate_mm) - 1e-9

    def one_way(along: str, s: float) -> OneWay:
        k, c, a, width, lay = side[along]
        area = out.across(along, c + s).area - width * (cover + lay)  # the section above the bars: width x mean effective depth
        v = face_shear(p.q0, k, c, a, s, width)
        return OneWay(s, v / 1e3, area, v / area, is456.tau_c(fck, 100.0 * ap[along] / area))

    # one-way shear at d from the column faces, Cl. 34.2.4.1(a), on the side of the larger pressure, and beyond
    d_at = {"L": d_l, "B": d_b}
    shear = {a: tuple(one_way(a, s) for s in shear_offsets(out, a, side[a][1], side[a][2], d_at[a], out.De - cover - side[a][4])) for a in side}

    def punch(around: str, cx: float, cy: float, t: float, ks: float) -> Punch:
        # the perimeter t beyond the faces of a loaded area cx x cy, on the least depth along it; the load outside it is the
        # pressure over the footing less that within it, which is centred, so the linear part of the pressure sums to nothing
        a1, a2 = cx + 2.0 * t, cy + 2.0 * t
        d = out.least_height(a1 / 2.0, a2 / 2.0) - cover - dia  # the mean of the two layers
        b0 = 2.0 * (a1 + a2)
        vp = p.q0 * (L * B - min(a1, L) * min(a2, B))
        inside = a1 < L - 1e-9 and a2 < B - 1e-9
        # Cl. 31.3.3 and 31.6.2.2 (interpretation 133): the share 1 - alpha of each factored column moment is carried by shear
        # varying linearly about the perimeter's centroid; x along L (the moment in the plane of L), y along B
        section = punching.Section(punching.rectangle(-a1 / 2.0, a1 / 2.0, -a2 / 2.0, a2 / 2.0), d)
        m_ul = inp.load_factor * inp.m_l_service_knm * 1e6 if inside else 0.0
        m_ub = inp.load_factor * inp.m_b_service_knm * 1e6 if inside else 0.0
        _, tr_l, tr_b = punching.stress(section, vp, m_ul, m_ub)
        direct = vp / (b0 * d)
        return Punch(around, t, a1, a2, d, b0, vp / 1e3, direct, direct + tr_l.tau + tr_b.tau, ks * 0.25 * math.sqrt(fck), ks, inside, tr_l, tr_b)

    # punching at d/2 from the column faces, Cl. 31.6.1 with the average effective depth; across a slope, perimeters further out;
    # round the upper step at half the lower step's depth from its faces
    ks_col = min(0.5 + min(bc, dc) / max(bc, dc), 1.0)
    t0 = (d_l + d_b) / 2.0 / 2.0
    punches = [punch("column", dc, bc, t0, ks_col)]
    a_min = min(a_l, a_b)
    if out.top == "sloped" and a_min > t0:
        punches += [punch("column", dc, bc, t0 + (a_min - t0) * i / SLOPE_SECTIONS, ks_col) for i in range(1, SLOPE_SECTIONS)]
    if out.top == "stepped":
        punches.append(punch("step", out.Lt, out.Bt, (out.De - cover - dia) / 2.0, min(0.5 + min(out.Lt, out.Bt) / max(out.Lt, out.Bt), 1.0)))
    ok_shear = all(o.tau <= o.tc + 1e-12 for cuts in shear.values() for o in cuts) and all(pn.tau <= pn.allow + 1e-12 for pn in punches)
    # Cl. 34.2.4.3: the bars develop their stress within the shorter projection beyond the column face,
    # straight or, where that is too short, with a 90 degree bend at the end worth 8 diameters (Cl. 26.2.2.1(b)); the straight
    # length then runs to where the bend starts, r + phi inside the bar's outer face (IS 2502 radius r). Beyond a step, an
    # abrupt change of section, they develop the stress they carry there (Cl. 26.2.1; interpretation 152)
    ld = is456.development_length(dia, fck, fy)
    straight = min(a_l, a_b) - cover
    beyond = {a: (ld * bend[a][1].as_flex / ap[a], side[a][2] - bend[a][1].s - cover) for a in side} if out.top == "stepped" else {}
    bent_ends = ld > straight + 1e-9 or any(need > avail + 1e-9 for need, avail in beyond.values())
    step_anchorage = {a: (need, bent_value(avail, dia, fy) if bent_ends else avail) for a, (need, avail) in beyond.items()}
    # the end bend's leg stands within the edge depth, with the cover above and below it
    bend_room = not bent_ends or 2.0 * cover + BEND_LEG_DIAMETERS * dia <= out.De + 1e-9
    ok_anchorage = ld <= bent_value(straight, dia, fy) + 1e-9 and all(need <= avail + 1e-9 for need, avail in step_anchorage.values()) and bend_room
    at_d, p0 = {a: shear[a][0] for a in side}, punches[0]
    return Trial(D, out.De, dia, out, d_l, d_b, face["L"].m, face["B"].m, as_req["L"], as_req["B"], face["L"].as_flex, face["B"].as_flex, s_l, n_l,
                 n_band, n_out, s_band, s_out, ap_l, ap_b, at_d["L"].v, at_d["B"].v, at_d["L"].tau, at_d["B"].tau, at_d["L"].tc, at_d["B"].tc,
                 p0.vp, p0.b0, p0.tau, p0.allow, ks_col, ok_flexure, ok_shear, ok_spacing, ok_anchorage, bent_ends, p0.tau_direct, p0.inside,
                 p0.tr_l, p0.tr_b, bend, shear, tuple(punches), step_anchorage, bend_room, gross["L"], gross["B"])


def edge_depths(inp: FootingInput, D: float) -> list[float]:
    """Edge depths to try with the depth D at the column: D itself for a flat top; as entered; or from 150 mm, in 50 mm steps,
    to 50 mm less than D."""
    if inp.top == "flat":
        return [D]
    if inp.edge_depth_mm is not None:
        return [float(inp.edge_depth_mm)] if inp.edge_depth_mm < D else []
    return [float(e) for e in range(int(EDGE_MIN), int(math.ceil(D)), int(STEP)) if e < D]


def _at_depth(inp: FootingInput, L: float, B: float, D: float, cover: float, p: FactoredPressure, dias: list[int], allow_bent: bool,
              fixed: bool) -> tuple[Trial | None, Trial | None, bool]:
    """At the depth D: the first trial that passes (the least edge depth, then the smallest bar); for entered depths where none
    does, the trial to report; and whether development length alone blocked a design. A deeper edge only adds concrete, so
    where the deepest edge passes nothing, the shallower ones are not tried."""
    edges = edge_depths(inp, D)
    blocked = False
    if len(edges) > 1:
        probes = [trial(inp, L, B, D, dia, cover, p, edges[-1]) for dia in dias]
        if not any(t is not None and t.ok_flexure and t.ok_spacing and t.ok_shear and t.ok_anchorage and (allow_bent or not t.bent_ends)
                   for t in probes):
            edges = edges[-1:]
    unsheared: Trial | None = None  # entered depths: the first bar that passes all but shear, if no bar passes everything
    for De in edges:
        for dia in dias:
            t = trial(inp, L, B, D, dia, cover, p, De)
            if t is None:
                continue
            anchored = t.ok_anchorage and (allow_bent or not t.bent_ends)
            if t.ok_flexure and t.ok_spacing and anchored:
                if t.ok_shear:
                    return t, None, blocked
                if fixed and unsheared is None:
                    unsheared = t
            if t.ok_flexure and t.ok_spacing and t.ok_shear and not t.ok_anchorage:
                blocked = True
            if inp.depth_mm and allow_bent and t.ok_flexure and dia == dias[-1] and De == edges[-1] and unsheared is None:
                return None, t, blocked
    return unsheared, None, blocked


def select_section(inp: FootingInput, L: float, B: float, cover: float, p: FactoredPressure) -> tuple[Trial | None, bool]:
    """The section that passes, and whether development length alone blocked a design.

    A flat top: the least depth, then the smallest bar. A sloped or stepped top with both depths blank: the least concrete,
    the depth at the column rising in 50 mm steps with the least edge depth that passes at each, until the edge is at its
    150 mm least or three steps bring no saving (interpretation 149); with one depth entered, the least of the other.
    Straight bars at any depth come first; bent ends only where no straight bar can develop within the projection.
    Entered depths are checked as they are: the smallest bar that passes everything, or else the first that fails only in
    shear, or else the trial with the largest bar whatever its result, unless the section needs compression steel; with the depth at the column entered and the edge depth blank, the least edge
    depth that passes is found, or the deepest is reported.
    """
    dias = [inp.bar_dia_mm] if inp.bar_dia_mm else list(FOOTING_BAR_DIAMETERS)
    depths = [float(inp.depth_mm)] if inp.depth_mm else [float(d) for d in range(300, 3001, int(STEP))]
    fixed = bool(inp.depth_mm) and (inp.top == "flat" or inp.edge_depth_mm is not None)
    least_concrete = inp.top != "flat" and not inp.depth_mm and inp.edge_depth_mm is None
    anchorage_blocked = False
    for allow_bent in (False, True):
        best: Trial | None = None
        no_saving = 0
        for D in depths:
            t, report, blocked = _at_depth(inp, L, B, D, cover, p, dias, allow_bent, fixed)
            anchorage_blocked = anchorage_blocked or blocked
            if report is not None:
                return report, anchorage_blocked
            if t is None:
                continue
            if not least_concrete:
                return t, anchorage_blocked
            if best is None or t.outline.volume() < best.outline.volume() * (1.0 - 1e-9):
                best, no_saving = t, 0
            else:
                no_saving += 1
            if t.De <= EDGE_MIN + 1e-9 or no_saving >= 3:
                break
        if best is not None:
            return best, anchorage_blocked
    return None, anchorage_blocked


def enlarge_plan(L: float, B: float, bc: float, dc: float) -> tuple[float, float]:
    """The next plan with equal projections, 25 mm more than the shorter one, rounded up to 50 mm and never smaller."""
    a = min((L - dc) / 2.0, (B - bc) / 2.0) + STEP / 2
    return max(L, math.ceil((dc + 2 * a) / STEP - 1e-9) * STEP), max(B, math.ceil((bc + 2 * a) / STEP - 1e-9) * STEP)


def effective_cover(inp: FootingInput) -> float:
    if inp.clear_cover_mm is not None:
        return inp.clear_cover_mm
    return max(FOOTING_MIN_COVER, is456.nominal_cover(inp.exposure))


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def design_footing(inp: FootingInput) -> dict[str, Any]:
    from app.modules.structural.domain import footing_detailing

    sheet = CalcSheet()
    fck, fy = float(inp.fck), float(inp.fy)
    bc, dc = inp.column_width_mm, inp.column_depth_mm
    cover = effective_cover(inp)

    sheet.section("1. Materials and durability")
    sheet.step("Input", "Concrete grade and steel", "f_ck, f_y", "", f"M{inp.fck}, Fe {inp.fy}", "")
    sheet.check("grade", f"{REF}, Table 5", f"Minimum grade for {inp.exposure.replace('_', ' ')} exposure",
                "f_ck", fck, ">=", "f_ck,min", is456.min_grade(inp.exposure), "N/mm2", 0, ratio=False)
    sheet.step(f"{REF}, Cl. 26.4.2.2 and Table 16" if inp.clear_cover_mm is None else "Input",
               "Clear cover: 50 mm for footings, and not less than Table 16", "c", "", cover, "mm", 0)
    sheet.check("cover", f"{REF}, Cl. 26.4.2.2", "Cover in a footing", "c", cover, ">=", "c_min",
                max(FOOTING_MIN_COVER, is456.nominal_cover(inp.exposure)), "mm", 0, ratio=False)

    # ------------------------------------------------------------------ plan size
    sheet.section("2. Plan size")
    p_gross = inp.p_service_kn * (1 + inp.self_weight_pct / 100.0)
    sheet.step("Input", "Service load and own-weight allowance", "P (1 + alpha)", f"{_n(inp.p_service_kn, 1)} x (1 + {_n(inp.self_weight_pct, 0)}/100)",
               p_gross, "kN", 1)
    sheet.step("Statics", "Area needed for the axial load alone", "A_req = P (1 + alpha) / q_safe", f"{_n(p_gross, 1)} / {_n(inp.sbc_kn_m2, 0)}",
               p_gross / inp.sbc_kn_m2, "m2", 3)
    if inp.length_mm is None:
        L, B = size_plan(inp)
        if math.isinf(L):
            return _stopped(sheet, "No footing up to 20 m keeps the pressure within the safe bearing pressure without losing contact: "
                                   "check the loads, the moments and the bearing pressure.")
        sheet.step("Selected", "Equal projections from the column faces, in 50 mm steps, smallest that keeps the pressure within limits",
                   "L x B", "", f"{_n(L, 0)} x {_n(B, 0)}", "mm")
    else:
        L, B = float(inp.length_mm), float(inp.width_mm or 0)
        sheet.step("Input", "Plan size", "L x B", "", f"{_n(L, 0)} x {_n(B, 0)}", "mm")
    if inp.top != "flat" and outline_for(inp, L, B, 3000.0, EDGE_MIN) is None:
        what = (f"The level top, the column and {_n(inp.top_margin_mm, 0)} mm round it," if inp.top == "sloped" else
                f"The upper step, {_n(step_offset(inp, L, B), 0)} mm beyond the column faces,")
        return _stopped(sheet, f"{what} does not fit within the plan {_n(L, 0)} x {_n(B, 0)} mm: make it smaller or the plan larger.")
    chosen, anchorage_blocked = select_section(inp, L, B, cover, factored_pressure(inp, L, B))
    if chosen is None and anchorage_blocked and inp.length_mm is None:
        # A small footing on strong soil: the bars cannot develop their stress within the projections even with
        # end bends, so the plan grows beyond what the bearing pressure needs (the pressure only falls).
        L0, B0 = L, B
        while chosen is None and anchorage_blocked and min(L - dc, B - bc) / 2 < MAX_PROJECTION:
            L, B = enlarge_plan(L, B, bc, dc)
            chosen, anchorage_blocked = select_section(inp, L, B, cover, factored_pressure(inp, L, B))
        if chosen is not None:
            sheet.step(f"{REF}, Cl. 34.2.4.3 and 26.2.1", "Enlarged, equal projections in 50 mm steps, until the bars can develop "
                       "their stress within the projections (with end bends where needed)", "L x B",
                       f"from {_n(L0, 0)} x {_n(B0, 0)}", f"{_n(L, 0)} x {_n(B, 0)}", "mm")
            sheet.flag("info", f"The plan is {_n(L, 0)} x {_n(B, 0)} mm, larger than the {_n(L0, 0)} x {_n(B0, 0)} mm the bearing pressure "
                               "needs, so that the bars can be anchored within the projections.")
    pr = service_pressures(inp, L / 1000, B / 1000)
    sheet.step("Statics", "Service pressures with the moments", "q = P (1 + alpha)/A +/- 6 M_L/(B L^2) +/- 6 M_B/(L B^2)",
               f"A = {_n(L * B / 1e6, 3)} m2", f"{_n(pr.q_max, 1)}, {_n(pr.q_min, 1)}", "kN/m2")
    sheet.check("bearing_soil", "Soil", "Largest pressure within the safe bearing pressure", "q_max", pr.q_max, "<=", "q_safe", inp.sbc_kn_m2, "kN/m2", 1)
    sheet.check("contact", "Soil", "No loss of contact (smallest pressure not negative)", "q_min", pr.q_min, ">=", "0", 0.0, "kN/m2", 1, ratio=False)
    fp = factored_pressure(inp, L, B)
    qu, qu_min, q0 = fp.q_max * 1e3, fp.q_min * 1e3, fp.q0 * 1e3  # kN/m2
    pu = inp.load_factor * inp.p_service_kn
    linear = not fp.uniform
    if linear:
        sheet.step(f"{REF}, Table 18", "Factored net upward pressure from the column load only, varying linearly under the moments "
                   "(a rigid footing in full contact): largest and least, at the corners",
                   "q_u = gamma_f (P/A +/- 6 M_L/(B L^2) +/- 6 M_B/(L B^2))", f"gamma_f = {_n(inp.load_factor)}", f"{_n(qu, 1)}, {_n(qu_min, 1)}", "kN/m2")
        sheet.step("Statics", "Mean factored pressure", "q_0 = P_u / A", f"{_n(pu, 1)} / {_n(L * B / 1e6, 3)}", q0, "kN/m2", 1)
        if pr.q_min < 0:
            sheet.flag("warning", "Contact is lost under the lighter edge, so the pressure is not linear there: bending and shear hold only "
                                  "once the plan is enlarged.")
    else:
        sheet.step(f"{REF}, Table 18", "Largest factored net upward pressure, from the column load only, taken as uniform",
                   "q_u = gamma_f (P/A + 6 M_L/(B L^2) + 6 M_B/(L B^2))", f"gamma_f = {_n(inp.load_factor)}", qu, "kN/m2", 1)
    q_sym = "q_0" if linear else "q_u"

    # ------------------------------------------------------------------ depth and bars
    if chosen is None:
        if inp.depth_mm and inp.top != "flat":
            message = "The depths entered need compression steel at the column face or at a section beyond it: increase them or leave them blank."
        elif inp.depth_mm:
            message = "The depth entered needs compression steel at the column face: increase it or leave it blank."
        elif anchorage_blocked:
            message = ("The projections beyond the column are too short to develop even 10 mm bars with end bends (Cl. 34.2.4.3): "
                       "enter a larger length and width, or leave them blank.")
        else:
            message = "No depth up to 3 m with bars of 10 to 25 mm carries the moments and shears: check the loads and the plan size."
        return _stopped(sheet, message)
    t = chosen
    D = t.D
    a_l, a_b = (L - dc) / 2.0, (B - bc) / 2.0

    out = t.outline
    flat, sloped = out.top == "flat", out.top == "sloped"
    where = "across the slope" if sloped else "at the step"
    sheet.section("3. Bending at the column faces" if flat else f"3. Bending at the column faces and {where}")
    sheet.step("Selected" if not inp.depth_mm else "Input",
               "Depth: the least in 50 mm steps that needs no compression steel and no shear steel" if not inp.depth_mm else "Depth",
               "D", "" if flat else "at the column", D, "mm", 0)
    if not flat:
        sheet.step("Selected" if inp.edge_depth_mm is None else "Input",
                   ("Depth at the edges" if sloped else "Depth of the lower step") + (
                       ": with the depth at the column, the pair in 50 mm steps that passes with the least concrete" if inp.edge_depth_mm is None and
                       not inp.depth_mm else ": the least in 50 mm steps from 150 mm that passes" if inp.edge_depth_mm is None else ""),
                   "D_e", "", out.De, "mm", 0)
        if sloped:
            m_top = inp.top_margin_mm
            sheet.step("Input", f"Level top round the column, {_n(m_top, 0)} mm beyond its faces for the column's formwork, sloping from it to the edges",
                       "L_t x B_t", f"D_c + 2 x {_n(m_top, 0)}, b_c + 2 x {_n(m_top, 0)}", f"{_n(out.Lt, 0)} x {_n(out.Bt, 0)}", "mm")
            sheet.step("Geometry", "Slope of the top, rise over run, moving along L and along B", "(D - D_e) / ((L - L_t)/2), (D - D_e) / ((B - B_t)/2)",
                       f"{_n(out.rise, 0)} / {_n(out.run('L'), 0)}, {_n(out.rise, 0)} / {_n(out.run('B'), 0)}",
                       f"{_n(out.slope('L'), 3)}, {_n(out.slope('B'), 3)}", "")
        else:
            o = (out.Lt - dc) / 2.0
            sheet.step("Input" if inp.step_offset_mm is not None else "Selected",
                       f"Upper step, {_n(o, 0)} mm beyond the column faces" + ("" if inp.step_offset_mm is not None else
                                                                                ": half the shorter projection, down to 50 mm steps"),
                       "L_t x B_t", f"D_c + 2 x {_n(o, 0)}, b_c + 2 x {_n(o, 0)}", f"{_n(out.Lt, 0)} x {_n(out.Bt, 0)}", "mm")
    sheet.check("edge", f"{REF}, Cl. 34.1.2", "Thickness at the edge of a footing on soil", "D" if flat else "D_e", out.De, ">=", "D_edge,min", EDGE_MIN,
                "mm", 0, ratio=False)
    sheet.step("Geometry", f"Effective depths with T{t.dia}: bars along L (outer), bars along B (inner)", "d_L, d_B",
               f"{_n(D, 0)} - {_n(cover, 0)} - {t.dia}/2; d_L - {t.dia}", f"{_n(t.d_l, 1)}, {_n(t.d_b, 1)}", "mm")
    sides = (("L", "B", "x", "D_c", fp.k_l, dc / 2.0, a_l, B, t.m_l, t.d_l), ("B", "L", "y", "b_c", fp.k_b, bc / 2.0, a_b, L, t.m_b, t.d_b))
    light: dict[str, float] = {}
    for name, across, x, col, k, c, a, width, m, _ in sides:
        over = "over width B" if name == "L" else "over length L"
        if k:
            qf, qe = (v * 1e3 for v in face_pressures(fp.q0, k, c, a))
            sheet.step("Statics", f"Pressure across the footing at the column face and at the edge, on the side of the larger pressure, bars along {name}",
                       f"q({x}) = q_0 + 12 M_u{name} {x} / ({across} {name}^3), {x} = {col}/2 and {name}/2",
                       f"{x} = {_n(c / 1000, 3)} and {_n((c + a) / 1000, 3)} m", f"{_n(qf, 1)}, {_n(qe, 1)}", "kN/m2")
            sheet.step(f"{REF}, Cl. 34.2.3.1, 34.2.3.2", f"Moment at the face of the column, bars along {name} (projection a_{name}, {over}): the trapezoid of pressure "
                       "beyond the face", f"M_{name} = {across} a_{name}^2 (q_f + 2 q_e) / 6",
                       f"{_n(width / 1000, 3)} x {_n(a / 1000, 3)}^2 x ({_n(qf, 1)} + 2 x {_n(qe, 1)}) / 6", m, "kN m", 2)
            light[name] = face_moment(fp.q0, -k, c, a, width) / 1e6
        else:
            sheet.step(f"{REF}, Cl. 34.2.3.2", f"Moment at the face of the column, bars along {name} (projection a_{name}, {over})",
                       f"M_{name} = {q_sym} {across} a_{name}^2 / 2", f"{_n(q0 if linear else qu, 1)} x {_n(width / 1000, 3)} x {_n(a / 1000, 3)}^2 / 2", m, "kN m", 2)
    if light:
        least = min(light, key=lambda n: light[n])
        sheet.check("sagging", f"{REF}, Cl. 34.2.3.1", f"Bending at the column face on the side of the lesser pressure is sagging, as the bottom bars "
                    f"take it (least: bars along {least})", f"M_{least},light", light[least], ">=", "0", 0.0, "kN m", 2, ratio=False)
    pct = "0.15" if fy <= 250 else "0.12"
    for name, b_w, asr, gross in (("L", B, t.as_l, t.gross_l), ("B", L, t.as_b, t.gross_b)):
        face = t.bending[name][0]
        if flat:
            sheet.check(f"mulim_{name}", f"{REF}, Annex G-1.1(c)", f"Bars along {name}: no compression steel needed", "M", face.m, "<=", "M_u,lim", face.mu_lim,
                        "kN m", 2)
            sheet.step(f"{REF}, Annex G-1.1(b)", f"Bars along {name}: steel for the moment, width {_n(b_w, 0)}", "A_s", f"d = {_n(face.d, 1)}", face.as_flex,
                       "mm2", 0)
            sheet.step(f"{REF}, Cl. 26.5.2.1", f"Bars along {name}: steel required, not less than {pct} percent", "A_s,req", "", asr, "mm2", 0)
            continue
        sheet.step(f"{REF}, Cl. 34.1.1", f"Bars along {name}: the section at the column face, {_n(face.top_width, 0)} wide at its top and {_n(b_w, 0)} "
                   f"from {_n(out.rise, 0)} below it", "b_t", "", face.top_width, "mm", 0)
        sheet.check(f"mulim_{name}", f"{REF}, Cl. 38.1(f), 34.1.1", f"Bars along {name}: no compression steel needed, x_u,max on the section's own width",
                    "M", face.m, "<=", "M_u,lim", face.mu_lim, "kN m", 2)
        sheet.step(f"{REF}, Cl. 38.1, 34.1.1", f"Bars along {name}: steel for the moment, the stress block on the section's own width above the "
                   "neutral axis (interpretation 148)", "A_s = C / (0.87 f_y), C (d - y_c) = M", f"d = {_n(face.d, 1)}, x_u = {_n(face.xu, 1)}",
                   face.as_flex, "mm2", 0)
        beyond = t.bending[name][1:]
        g = max(beyond, key=lambda b: b.as_flex)
        worst = max(beyond, key=lambda b: b.m / b.mu_lim)
        sheet.step(f"{REF}, Cl. 34.2.3.1, 34.1.1", f"Bars along {name}: moment {where}" + (
            f", the most demanding of {len(beyond)} sections at equal steps from where the slope begins to the edge (interpretation 149)"
            if sloped else ", at the face of the upper step") + f": s = {_n(g.s, 0)} beyond the column face, where the footing is {_n(g.h, 0)} deep",
            "M(s)", f"b_t = {_n(g.top_width, 0)}", g.m, "kN m", 2)
        sheet.step(f"{REF}, Cl. 38.1, 34.1.1", f"Bars along {name}: steel for that moment", "A_s(s)", f"d = {_n(g.d, 1)}, x_u = {_n(g.xu, 1)}", g.as_flex,
                   "mm2", 0)
        sheet.check(f"mulim_{'slope' if sloped else 'step'}_{name}", f"{REF}, Cl. 38.1(f), 34.1.1",
                    f"Bars along {name}: no compression steel needed {where} (s = {_n(worst.s, 0)})", "M(s)", worst.m, "<=", "M_u,lim(s)", worst.mu_lim,
                    "kN m", 2)
        sheet.step(f"{REF}, Cl. 26.5.2.1", f"Bars along {name}: steel required at the most demanding section, not less than {pct} percent of the "
                   f"section at the column face, {_n(gross / 1e3, 1)} x 10^3 mm2", "A_s,req", "", asr, "mm2", 0)
    sheet.section("4. Reinforcement")
    beta = L / B
    sheet.step("Selected", f"Bars along L, spread uniformly across the width: {t.n_l} T{t.dia} at {t.s_l:.0f}", "A_s,prov", "", t.as_prov_l, "mm2", 0)
    sheet.check("as_l", f"{REF}, Cl. 34.3.1(a)", "Bars along L: steel provided", "A_s,req", t.as_l, "<=", "A_s,prov", t.as_prov_l, "mm2", 0)
    sheet.step(f"{REF}, Cl. 34.3.1(b)", "Bars along B: share in the central band of width B", "2 / (beta + 1)", f"beta = L/B = {_n(beta, 3)}",
               2 / (beta + 1), "", 3)
    sheet.step("Selected", f"Bars along B: {t.n_b_band} T{t.dia} at {t.s_b_band:.0f} in the central band"
               + (f", {t.n_b_outer} T{t.dia} at {t.s_b_outer:.0f} in each outer part" if t.n_b_outer else ""), "A_s,prov", "", t.as_prov_b, "mm2", 0)
    sheet.check("as_b", f"{REF}, Cl. 34.3.1(b)", "Bars along B: steel provided", "A_s,req", t.as_b, "<=", "A_s,prov", t.as_prov_b, "mm2", 0)
    band_req = t.as_b * 2 / (beta + 1)
    sheet.check("band", f"{REF}, Cl. 34.3.1(b)", "Bars along B: steel in the central band", "A_s,band,req", band_req, "<=", "A_s,band",
                t.n_b_band * bar_area(t.dia), "mm2", 0)
    # Cl. 26.3.3(b), for each direction on its effective depth at the column face; the larger ratio reported
    s_max_l, s_max_b = sl.max_spacing_main(t.d_l), sl.max_spacing_main(t.d_b)
    spacings = [(t.s_l, s_max_l), (t.s_b_band, s_max_b)] + ([(t.s_b_outer, s_max_b)] if t.n_b_outer else [])
    s_worst, s_max = max(spacings, key=lambda sm: sm[0] / sm[1])
    sheet.check("spacing", f"{REF}, Cl. 26.3.3(b)", "Spacing of bars", "s", s_worst, "<=", "s_max", s_max, "mm", 0)
    ld = is456.development_length(t.dia, fck, fy)
    avail = min(a_l, a_b) - cover
    sheet.step(f"{REF}, Cl. 26.2.1", f"Development length of T{t.dia}", "L_d", "", ld, "mm", 0)
    if t.bent_ends:
        r_b = bend_radius(t.dia, fy)
        sheet.step(f"{REF}, Cl. 26.2.2.1(b)", "Straight length too short: bars bent up 90 degrees at the ends, the straight part running to "
                   "the start of the bend (radius r, IS 2502) and the bend worth 8 diameters", "a - c - (r + d_b) + 8 d_b",
                   f"{_n(avail, 0)} - ({_n(r_b, 0)} + {t.dia}) + 8 x {t.dia}", bent_value(avail, t.dia, fy), "mm", 0)
        sheet.check("anchorage", f"{REF}, Cl. 34.2.4.3, 26.2.2.1(b)", "Bars developed beyond the face of the column, with end bends",
                    "L_d", ld, "<=", "a - c - (r + d_b) + 8 d_b", bent_value(avail, t.dia, fy), "mm", 0)
    else:
        sheet.check("anchorage", f"{REF}, Cl. 34.2.4.3", "Bars developed beyond the face of the column (shorter projection, less cover)",
                    "L_d", ld, "<=", "a - c", avail, "mm", 0)
    for name, (need, room) in t.step_anchorage.items():
        sheet.check(f"anchorage_step_{name}", f"{REF}, Cl. 34.2.4.3, 26.2.1", f"Bars along {name} developed beyond the face of the step, an abrupt change "
                    "of section, for the stress they carry there (interpretation 152)", "L_d A_s(s) / A_s,prov", need, "<=",
                    "a - o - c" + (", with end bends" if t.bent_ends else ""), room, "mm", 0)
    if t.bent_ends:
        sheet.check("bend_room", f"{REF}, Cl. 26.4.2.2; IS 2502", "End bends stand within the edge depth, with the cover above and below them",
                    f"2 c + {BEND_LEG_DIAMETERS:g} phi", 2 * cover + BEND_LEG_DIAMETERS * t.dia, "<=", "D" if flat else "D_e", out.De, "mm", 0)

    sheet.section("5. Shear")
    for (name, across, x, col, k, c, a, width, _m, d), v, tau, tc in zip(sides, (t.v1_l, t.v1_b), (t.tau1_l, t.tau1_b), (t.tc_l, t.tc_b), strict=True):
        if k and a > d:
            qd, qe = (q * 1e3 for q in face_pressures(fp.q0, k, c, a, d))
            sheet.step(f"{REF}, Cl. 34.2.4.1(a)", f"One-way shear for bars along {name}, at d from the face, on the side of the larger pressure "
                       f"(q_d at {x} = {col}/2 + d)", f"V_{name} = {across} (a - d)(q_d + q_e) / 2",
                       f"{_n(width / 1000, 3)} x ({_n(a / 1000, 3)} - {_n(d / 1000, 3)}) x ({_n(qd, 1)} + {_n(qe, 1)}) / 2", v, "kN", 1)
        else:
            sheet.step(f"{REF}, Cl. 34.2.4.1(a)", f"One-way shear for bars along {name}, at d from the face", f"V_{name} = {q_sym} x {_n(width / 1000, 3)} x (a - d)",
                       f"{_n(q0 if linear else qu, 1)} x {_n(width / 1000, 3)} x ({_n(a / 1000, 3)} - {_n(d / 1000, 3)})", v, "kN", 1)
        if not flat:
            sheet.step("Interpretation 150", f"Section above the bars at d from the face, bars along {name}: its width times the mean effective depth",
                       "A_v", "", t.shear[name][0].area, "mm2", 0)
        sheet.check(f"shear_{name}", f"{REF}, Cl. 34.2.4.1(a), Table 19", f"One-way shear, bars along {name}", "tau_v", tau, "<=", "tau_c", tc, "N/mm2", 3)
        if beyond := t.shear[name][1:]:
            g1 = max(beyond, key=lambda o: o.tau / o.tc)
            sheet.step(f"{REF}, Cl. 34.2.4.1(a), 34.1.1", f"One-way shear for bars along {name} " + (
                f"across the slope, the most demanding of {len(beyond)} sections at equal steps from d to the edge" if sloped else
                "at the lower step's effective depth from the face of the step") + f": s = {_n(g1.s, 0)} beyond the column face",
                "V(s), A_v(s)", "", f"{_n(g1.v, 1)} kN, {_n(g1.area, 0)} mm2", "")
            sheet.check(f"shear_{'slope' if sloped else 'step'}_{name}", f"{REF}, Cl. 34.2.4.1(a), Table 19", f"One-way shear {where}, bars along {name}",
                        "tau_v", g1.tau, "<=", "tau_c", g1.tc, "N/mm2", 3)
    sheet.step(f"{REF}, Cl. 31.6.1", "Punching: perimeter at d/2 from the column faces", "b_0 = 2 [(b_c + d) + (D_c + d)]",
               f"d = {_n((t.d_l + t.d_b) / 2, 1)}", t.b0, "mm", 0)
    p0 = t.punches[0]
    if not flat:
        sheet.step("Interpretation 151", "Effective depth on the perimeter: the least along it, at its corners", "d_p", f"D there {_n(p0.d + cover + t.dia, 0)}",
                   p0.d, "mm", 1)
    sheet.step(f"{REF}, Cl. 31.6.1", "Punching shear: the load outside the perimeter" + (", the linear part of the pressure summing to nothing over the "
               "area within, which is centred on the footing" if linear else "") + ("" if t.inside else "; the area within taken within the footing"),
               f"V_p = {q_sym} [L B - (b_c + d)(D_c + d)]", "", t.vp, "kN", 1)
    moments = [(name, tr) for name, tr in (("L", t.tr_l), ("B", t.tr_b)) if tr is not None and tr.m]
    if moments:
        sheet.step(f"{REF}, Cl. 31.6.2.2", "Punching stress of the load", "tau_V = V_p / (b_0 d)", "", t.tau_p_direct, "N/mm2", 3)
        da = p0.d
        for name, tr in moments:
            a1, a2 = ("D_c + d", "b_c + d") if name == "L" else ("b_c + d", "D_c + d")
            sheet.step(f"{REF}, Cl. 31.3.3", f"Column moment in the plane of {name}, M_u = {_n(abs(tr.m) / 1e6, 1)} kN m: the share carried by shear "
                       f"on the perimeter, a_1 = {a1} = {_n(tr.a1, 0)} in the plane, a_2 = {a2} = {_n(tr.a2, 0)} across",
                       "gamma_v = 1 - 1 / (1 + (2/3) sqrt(a_1/a_2))", f"1 - 1 / (1 + (2/3) sqrt({_n(tr.a1, 0)} / {_n(tr.a2, 0)}))", tr.gamma, "", 3)
            sheet.step("Interpretation 133", f"Polar property of the perimeter for the moment in the plane of {name}",
                       "J_c = d a_1^3/6 + a_1 d^3/6 + d a_2 a_1^2/2",
                       f"{_n(da, 1)} x {_n(tr.a1, 0)}^3/6 + {_n(tr.a1, 0)} x {_n(da, 1)}^3/6 + {_n(da, 1)} x {_n(tr.a2, 0)} x {_n(tr.a1, 0)}^2/2",
                       tr.j / 1e9, "10^9 mm^4", 3)
            sheet.step(f"{REF}, Cl. 31.6.2.2", "Shear stress of that share at the perimeter's side, varying linearly",
                       f"tau_M,{name} = gamma_v M_u (a_1/2) / J_c",
                       f"{_n(tr.gamma, 3)} x {_n(abs(tr.m) / 1e6, 1)} x 10^6 x {_n(tr.a1 / 2, 1)} / ({_n(tr.j / 1e9, 3)} x 10^9)", tr.tau, "N/mm2", 3)
    sheet.step(f"{REF}, Cl. 31.6.3.1", "Allowable punching stress", "k_s 0.25 sqrt(f_ck), k_s = 0.5 + beta_c <= 1",
               f"beta_c = {_n(min(bc, dc) / max(bc, dc), 3)}", t.tau_p_allow, "N/mm2", 3)
    if moments:
        sheet.check("punching", f"{REF}, Cl. 31.6.2.2, 31.6.3", "Punching shear with the moments' share, at the corner of the perimeter",
                    "tau_v = tau_V + " + " + ".join(f"tau_M,{name}" for name, _ in moments), t.tau_p, "<=", "k_s tau_c", t.tau_p_allow, "N/mm2", 3)
    else:
        sheet.check("punching", f"{REF}, Cl. 31.6.3", "Punching shear", "tau_v", t.tau_p, "<=", "k_s tau_c", t.tau_p_allow, "N/mm2", 3)
    if beyond_p := t.punches[1:]:
        g2 = max(beyond_p, key=lambda pn: pn.tau / pn.allow)
        shares = f" + {_n(g2.tau - g2.tau_direct, 3)} of the moments" if g2.tau > g2.tau_direct + 1e-12 else ""
        if g2.around == "step":
            title = (f"Punching round the upper step, at half the lower step's effective depth from its faces: perimeter {_n(g2.a1, 0)} x "
                     f"{_n(g2.a2, 0)}, d = {_n(g2.d, 1)}, k_s = {_n(g2.ks, 3)} for the step's sides")
        else:
            title = (f"Punching across the slope, the most demanding of {len(beyond_p)} perimeters beyond d/2: {_n(g2.t, 0)} from the column faces, "
                     f"d = {_n(g2.d, 1)} (the least on it)")
        sheet.step(f"{REF}, Cl. 31.6.1, 34.1.1", title, "tau_v = V_p / (b_0 d) + tau_M", f"V_p = {_n(g2.vp, 1)} kN, b_0 = {_n(g2.b0, 0)}{shares}", g2.tau,
                   "N/mm2", 3)
        sheet.check(f"punching_{'step' if g2.around == 'step' else 'slope'}", f"{REF}, Cl. 31.6.2.2, 31.6.3", f"Punching shear {where}", "tau_v", g2.tau,
                    "<=", "k_s tau_c", g2.allow, "N/mm2", 3)

    sheet.section("6. Transfer of load at the base of the column")
    # A_1: the lower base of the largest frustum, similar to the column and wholly within the footing, sides 1 vertical
    # to 2 horizontal, so each side grows by at most 2 D; sqrt(A_1/A_2) is then the scale factor of that base.
    ratio = min(L / dc, B / bc, 1.0 + 4.0 * D / max(bc, dc), 2.0)
    reach = {"L": out.frustum_reach("L", dc), "B": out.frustum_reach("B", bc)}  # under a sloped or stepped top (interpretation 152)
    ratio = min(ratio, 1.0 + 2.0 * reach["L"] / dc, 1.0 + 2.0 * reach["B"] / bc)
    bearing_allow = 0.45 * fck * ratio
    sigma = pu * 1e3 / (bc * dc)
    sheet.step(f"{REF}, Cl. 34.4", "Bearing stress on the footing under the column", "sigma = P_u / (b_c D_c)",
               f"{_n(pu, 1)} x 10^3 / ({_n(bc, 0)} x {_n(dc, 0)})", sigma, "N/mm2", 2)
    sheet.step(f"{REF}, Cl. 34.4", "Allowable bearing stress; A_1 within the footing at a slope of 1 in 2, sqrt(A_1/A_2) not more than 2",
               "0.45 f_ck sqrt(A_1/A_2)", f"sqrt(A_1/A_2) = min(L/D_c, B/b_c, 1 + 4 D/max(b_c, D_c), 2) = {_n(ratio, 3)}" if flat else
               f"sqrt(A_1/A_2) = min(L/D_c, B/b_c, 1 + 4 D/max(b_c, D_c), 2, 1 + 2 g_L/D_c, 1 + 2 g_B/b_c) = {_n(ratio, 3)}, the frustum reaching "
               f"g = {_reach(reach['L'])}, {_reach(reach['B'])} beyond the column under the top", bearing_allow, "N/mm2", 2)
    sheet.check("bearing", f"{REF}, Cl. 34.4", "Bearing at the base of the column", "sigma", sigma, "<=", "sigma_allow", bearing_allow, "N/mm2", 2)
    if sigma > bearing_allow:
        excess = (sigma - bearing_allow) * bc * dc / 1e3
        sheet.flag("warning", f"Bearing under the column exceeds the allowable by {excess:.0f} kN: carry the excess on column bars or dowels "
                              "continued into the footing, or raise the concrete grade.", f"{REF}, Cl. 34.4")
    dowels = 0.005 * bc * dc
    sheet.step(f"{REF}, Cl. 34.4.3", "Column bars or dowels continued into the footing, at least 0.5 percent of the column", "A_s,dowel,min", "",
               dowels, "mm2", 0)

    # ------------------------------------------------------------------ flags and outputs
    if linear:
        sheet.flag("info", "The factored pressure varies linearly under the moments, as under a rigid footing in full contact (interpretation 35): "
                           "bending and one-way shear at each face take the side of the larger pressure, and punching the load outside the perimeter.")
    elif inp.m_l_service_knm or inp.m_b_service_knm:
        sheet.flag("info", "The largest factored pressure is applied over the whole footing for bending and shear, which is on the safe side with moments.")
    if inp.m_l_service_knm or inp.m_b_service_knm:
        if t.inside:
            sheet.flag("info", "Punching adds the share of the column's moments carried by shear on the perimeter (Cl. 31.3.3 and 31.6.2.2, "
                               "read for a footing: interpretation 133). The share carried by flexure is within the bending at the column face, "
                               "which takes all the soil pressure beyond it.")
        else:
            sheet.flag("info", "The punching perimeter at d/2 reaches the footing's edge, so no moment is carried across it by eccentric shear; "
                               "one-way shear governs such a footing.")
    sheet.flag("info", "One-way shear uses tau_c of Table 19 without the enhancement for slabs, which is on the safe side.")
    if not flat:
        sheet.flag("info", f"{'Sloped' if sloped else 'Stepped'} top: cast as one unit with the base (Cl. 34.1.1). Bending, one-way shear and punching "
                           f"are checked at the faces and at every section {where}, the concrete in compression the section's own width above the "
                           "neutral axis (interpretations 148 to 152).", f"{REF}, Cl. 34.1.1")
    if sloped and max(out.slope("L"), out.slope("B")) > STEEP_SLOPE + 1e-12:
        sheet.flag("info", "The top slopes more steeply than 1 vertical in 2 horizontal, so its sloped faces are cast against top formwork, "
                           "which the take-off measures.")
    if inp.depth_mm and not t.ok_shear:
        sheet.flag("warning", "The depth entered fails a shear check: increase it, or leave it blank for the engine to choose.")
    reinforcement = {
        "dia": t.dia, "cover": cover, "L": L, "B": B, "D": D, "bent_ends": t.bent_ends, "top": out.top, "De": out.De, "Lt": out.Lt, "Bt": out.Bt,
        "along_l": {"count": t.n_l, "spacing": t.s_l, "area": round(t.as_prov_l, 1), "label": f"{t.n_l}-T{t.dia} @ {t.s_l:.0f}"},
        "along_b": {"band_count": t.n_b_band, "band_spacing": t.s_b_band, "outer_count": t.n_b_outer, "outer_spacing": t.s_b_outer,
                    "area": round(t.as_prov_b, 1), "label": f"{t.n_b_band + 2 * t.n_b_outer}-T{t.dia}" + ("" if t.n_b_outer else f" @ {t.s_b_band:.0f}")},
    }
    founding = inp.founding_depth_mm
    if founding is not None and founding < D:
        sheet.flag("warning", f"The founding depth {founding:.0f} mm is less than the footing's depth {D:.0f} mm: the footing would stand above the "
                              "ground, so the excavation and backfill are not measured.")
        founding = None
    bbs = footing_detailing.bar_schedule(inp, reinforcement)
    quantities = footing_detailing.quantities(inp, reinforcement, bbs, founding)
    drawing = footing_detailing.drawing(inp, reinforcement)

    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    key_results = [
        {"label": "Size L x B x D", "sym": "", "value": f"{L:.0f} x {B:.0f} x {D:.0f}", "unit": "mm", "dp": 0},
        *([] if flat else [{"label": "Depth at the edge" if sloped else "Depth of the lower step", "sym": "D_e", "value": out.De, "unit": "mm", "dp": 0}]),
        {"label": "Largest pressure", "sym": "q_max", "value": round(pr.q_max, 1), "unit": "kN/m2", "dp": 1},
        {"label": "Bars along L", "sym": "", "value": reinforcement["along_l"]["label"], "unit": "", "dp": 0},
        {"label": "Bars along B", "sym": "", "value": (f"{t.n_b_band} @ {t.s_b_band:.0f} in band + {2 * t.n_b_outer} @ {t.s_b_outer:.0f} outside"
                                                     if t.n_b_outer else f"{t.n_b_band}-T{t.dia} @ {t.s_b_band:.0f}"),
         "unit": "", "dp": 0},
        {"label": "Punching ratio", "sym": "", "value": round(t.tau_p / t.tau_p_allow, 3), "unit": "", "dp": 3},
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
        {"label": "Concrete", "sym": "", "value": quantities["concrete_m3"], "unit": "m3", "dp": 3},
    ]
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok), "checks_total": len(checks), "max_utilisation": max(utils) if utils else None,
        "key_results": key_results,
        "data": {
            "cover": cover, "L": L, "B": B, "D": D, "dia": t.dia, "d_l": round(t.d_l, 3), "d_b": round(t.d_b, 3),
            "q_max": round(pr.q_max, 6), "q_min": round(pr.q_min, 6), "qu": round(qu, 6), "qu_min": round(qu_min, 6), "q0": round(q0, 6),
            "m_light": {name: round(m, 6) for name, m in light.items()},
            "m_l": round(t.m_l, 6), "m_b": round(t.m_b, 6), "as_flex_l": round(t.as_flex_l, 4), "as_flex_b": round(t.as_flex_b, 4),
            "as_l": round(t.as_l, 4), "as_b": round(t.as_b, 4), "as_prov_l": round(t.as_prov_l, 4), "as_prov_b": round(t.as_prov_b, 4),
            "n_l": t.n_l, "s_l": t.s_l, "n_b_band": t.n_b_band, "s_b_band": t.s_b_band, "n_b_outer": t.n_b_outer, "s_b_outer": t.s_b_outer,
            "v1_l": round(t.v1_l, 6), "v1_b": round(t.v1_b, 6), "tau1_l": round(t.tau1_l, 6), "tau1_b": round(t.tau1_b, 6),
            "tc_l": round(t.tc_l, 6), "tc_b": round(t.tc_b, 6), "vp": round(t.vp, 6), "b0": round(t.b0, 4), "tau_p": round(t.tau_p, 6),
            "tau_p_allow": round(t.tau_p_allow, 6), "ks": round(t.ks, 6), "tau_p_direct": round(t.tau_p_direct, 6),
            "punching_moments": {name: {"m": round(tr.m / 1e6, 6), "a1": round(tr.a1, 3), "a2": round(tr.a2, 3), "gamma": round(tr.gamma, 6),
                                        "j": round(tr.j, 1), "c": round(tr.c, 3), "tau": round(tr.tau, 6)}
                                 for name, tr in (("L", t.tr_l), ("B", t.tr_b)) if tr is not None and tr.m}, "ld": round(ld, 3), "bearing": round(sigma, 6),
            "bearing_allow": round(bearing_allow, 6), "dowels_min": round(dowels, 3), "bent_ends": t.bent_ends,
            "top": out.top, "D_edge": out.De, "Lt": out.Lt, "Bt": out.Bt, "bearing_ratio": round(ratio, 6), "gross_l": round(t.gross_l, 3),
            "gross_b": round(t.gross_b, 3), "bend_room": t.bend_room,
            "bending": {name: [{"s": round(b.s, 4), "h": round(b.h, 4), "top_width": round(b.top_width, 4), "d": round(b.d, 4), "m": round(b.m, 6),
                                "mu_lim": round(b.mu_lim, 6), "as_flex": round(b.as_flex, 4), "xu": round(b.xu, 4)} for b in cuts]
                        for name, cuts in t.bending.items()},
            "shear": {name: [{"s": round(o.s, 4), "v": round(o.v, 6), "area": round(o.area, 3), "tau": round(o.tau, 6), "tc": round(o.tc, 6)} for o in cuts]
                      for name, cuts in t.shear.items()},
            "punches": [{"around": pn.around, "t": round(pn.t, 4), "a1": round(pn.a1, 4), "a2": round(pn.a2, 4), "d": round(pn.d, 4), "b0": round(pn.b0, 4),
                         "vp": round(pn.vp, 6), "tau_direct": round(pn.tau_direct, 6), "tau": round(pn.tau, 6), "allow": round(pn.allow, 6),
                         "inside": pn.inside} for pn in t.punches],
            "step_anchorage": {name: [round(need, 3), round(room, 3)] for name, (need, room) in t.step_anchorage.items()},
        },
        "reinforcement": reinforcement, "sheet": sheet.to_dict(), "bbs": bbs, "quantities": quantities, "drawing": drawing, "charts": [],
    }


def _reach(g: float) -> str:
    return "unlimited" if math.isinf(g) else f"{g:.0f}"


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped", "stop_message": message,
        "checks_passed": sum(1 for c in sheet.checks() if c.ok), "checks_total": len(sheet.checks()), "max_utilisation": None, "key_results": [],
        "data": {}, "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }
