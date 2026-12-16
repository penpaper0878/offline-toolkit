"""Circular reinforced concrete column to IS 456:2000 (limit state method), with a helix or with circular ties.

Scope of version 1.0: a circular column under a factored axial load with end moments about two
axes at right angles from an external analysis. Covers effective length (Cl. 25.2, Table 28),
slenderness and its limits (Cl. 25.1.2, 25.3), minimum eccentricity about one axis at a time
(Cl. 25.4), additional moments of slender columns with the reduction factor k (Cl. 39.7.1,
39.7.1.1), short columns with only minimum eccentricity (Cl. 39.3) and the 1.05 enhancement
of a helically reinforced column (Cl. 39.4, 39.4.1), and the capacity under axial load and
bending by strain compatibility (Cl. 39.1) on the circular section (``rc_section.Circle``).
Selects the bars and the helix or ties and details them to Cl. 26.4.2.1, 26.5.3.1 and 26.5.3.2.

Biaxial bending: a circle with its bars equally spaced round it has nearly the same strength
about any axis, so the two moments of each load case are combined into their resultant and
checked against the uniaxial capacity, taken at the least favourable orientation of the bars
(the cage can be fixed at any rotation on site): five orientations from a bar in the plane of
bending to the plane midway between two bars. P_b, which sets k, is the largest of the five.
The 1.05 of Cl. 39.4 is applied to the axial formula of Cl. 39.3 only. Both readings are in
docs/CODE_REGISTER.md.

Worked example (the defaults): diameter 450, unsupported length 3.6 m, held in position at both
ends and not restrained against rotation (Table 28, 1.00 l), M25 / Fe 500, moderate exposure,
helix T8 of Fe 500 (taken as 415), Pu = 1800 kN, Mux = 110 kN m (other end -55), Muy = 70 kN m
(other end 35). Cover 32 mm to the helix (Table 16 gives 30; 40 mm to the main bars less the
8 mm helix gives 32). Short both ways (8.0); e_min = 22.2 mm, so Pu e_min = 40.0 kN m is below
both end moments and both cases are (110, 70), resultant 130.4 kN m. Core 386 mm; Cl. 39.4.1
needs a volume ratio of 0.00779, a pitch of 65.5 mm at most; a sixth of the core is 64.3, so
the helix is at 60 mm. 14-T16 carry 132.2 kN m at 1800 kN with a bar pi/14 from the plane of
bending (the weaker orientation). tests/handcheck/check_circular_column.py reproduces the
results independently.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.engineering import is456
from app.engineering import rc_section as rc
from app.engineering.rebar import bar_area
from app.engineering.trace import CalcSheet
from app.modules.structural.domain.column import (
    _END_LABELS,
    COLUMN_BAR_DIAMETERS,
    TABLE_28,
    AxisGeometry,
    EndCondition,
    LoadCase,
    _f,
    combine_moments,
    make_axis,
    tie_pitch_provided,
)

ELEMENT_TYPE = "circular_column"
ENGINE_VERSION = "1.0.0"
CODE_BASIS = ("IS 456:2000", "SP 16:1980", "IS 2502:1963")
REF = is456.CODE

ORIENTATIONS = 5  # angles of the cage checked, from a bar in the plane of bending to midway between two bars
HELIX_FY_MAX = 415.0  # Cl. 39.4.1: the helix's characteristic strength is taken as not more than 415 N/mm2


class CircularColumnInput(BaseModel):
    """Everything the circular column engine reads. Lengths in mm, forces in kN, moments in kN m."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("C1", "Member mark", "Member", min_length=1, max_length=40)
    diameter_mm: float = _f(450, "Diameter D", "Geometry", "mm", ge=200, le=3000)
    unsupported_length_mm: float = _f(3600, "Unsupported length", "Geometry", "mm", ge=500, le=30000,
                                      description="Clear height between restraints (Cl. 25.1.3), for bending about x")
    unsupported_length_y_mm: float | None = _f(None, "Unsupported length about y", "Geometry", "mm", ge=500, le=30000,
                                               description="Blank: same as about x")

    end_x: EndCondition = _f("c", "End restraint about x", "Effective length", labels=_END_LABELS, description="IS 456 Table 28")
    k_x: float = _f(1.0, "Factor about x", "Effective length", "", {"end_x": "custom"}, ge=0.5, le=3.0)
    sway_x: bool = _f(False, "Sway about x", "Effective length", "", {"end_x": "custom"})
    end_y: EndCondition = _f("c", "End restraint about y", "Effective length", labels=_END_LABELS, description="IS 456 Table 28")
    k_y: float = _f(1.0, "Factor about y", "Effective length", "", {"end_y": "custom"}, ge=0.5, le=3.0)
    sway_y: bool = _f(False, "Sway about y", "Effective length", "", {"end_y": "custom"})

    fck: Literal[20, 25, 30, 35, 40, 45, 50, 55] = _f(25, "Concrete grade", "Materials", "N/mm2", labels={str(g): f"M{g}" for g in is456.CONCRETE_GRADES})
    fy: Literal[250, 415, 500, 550] = _f(500, "Main steel", "Materials", "N/mm2", labels={str(g): f"Fe {g}" for g in is456.STEEL_GRADES})
    exposure: Literal["mild", "moderate", "severe", "very_severe", "extreme"] = _f(
        "moderate", "Exposure", "Materials", labels={"mild": "Mild", "moderate": "Moderate", "severe": "Severe", "very_severe": "Very severe", "extreme": "Extreme"})
    clear_cover_mm: float | None = _f(None, "Cover to the helix or ties", "Materials", "mm", ge=15, le=100,
                                      description="Blank: Table 16 and Cl. 26.4.2.1")
    max_aggregate_mm: float = _f(20, "Aggregate size", "Materials", "mm", ge=10, le=40)

    pu_kn: float = _f(1800, "Axial load Pu", "Loading", "kN", gt=0, le=1e5, description="Factored, compression")
    mux_knm: float = _f(110, "Larger end moment M_ux", "Loading", "kN m", ge=0, le=1e5, description="Factored, about x")
    mux_other_knm: float = _f(-55, "Other end moment about x", "Loading", "kN m", ge=-1e5, le=1e5,
                              description="Same sign: single curvature; opposite sign: double curvature")
    muy_knm: float = _f(70, "Larger end moment M_uy", "Loading", "kN m", ge=0, le=1e5, description="Factored, about y, at right angles to x")
    muy_other_knm: float = _f(35, "Other end moment about y", "Loading", "kN m", ge=-1e5, le=1e5,
                              description="Same sign: single curvature; opposite sign: double curvature")

    main_bar_dia_mm: Literal[12, 16, 20, 25, 28, 32] | None = _f(None, "Main bar size", "Reinforcement", "mm", description="Blank lets the engine choose")
    lateral: Literal["helix", "ties"] = _f("helix", "Lateral reinforcement", "Reinforcement",
                                           labels={"helix": "Helix (Cl. 39.4)", "ties": "Circular ties"})
    lateral_dia_mm: Literal[8, 10, 12] = _f(8, "Helix or tie size", "Reinforcement", "mm")
    helix_fy: Literal[250, 415, 500, 550] = _f(500, "Helix steel", "Reinforcement", "N/mm2", {"lateral": "helix"},
                                               labels={str(g): f"Fe {g}" for g in is456.STEEL_GRADES},
                                               description="Cl. 39.4.1 takes it as not more than 415")
    max_steel_pct: float = _f(4.0, "Maximum steel", "Reinforcement", "%", ge=0.8, le=6.0,
                              description="Cl. 26.5.3.1 allows 6 %; 4 % leaves room for laps")
    beam_depth_mm: float = _f(450, "Floor beam depth", "Reinforcement", "mm", ge=0, le=3000,
                              description="At the top of the lift: main bars run through it to the lap above")

    @model_validator(mode="after")
    def _consistent(self) -> CircularColumnInput:
        if abs(self.mux_other_knm) > self.mux_knm + 1e-9:
            raise ValueError("Enter the larger end moment about x as M_ux; the other end moment must not exceed it in size.")
        if abs(self.muy_other_knm) > self.muy_knm + 1e-9:
            raise ValueError("Enter the larger end moment about y as M_uy; the other end moment must not exceed it in size.")
        return self


@dataclass(frozen=True)
class Ring:
    """Bars equally spaced on one circle, in contact with the helix or ties (Cl. 26.5.3.1(f))."""

    dia: int
    n: int
    radius: float  # to the bar centres, mm

    @property
    def area(self) -> float:
        return self.n * bar_area(self.dia)

    def label(self) -> str:
        return f"{self.n}-T{self.dia}"

    @property
    def arc(self) -> float:
        """Centre-to-centre spacing along the circle of the bars, mm."""
        return 2.0 * math.pi * self.radius / self.n

    @property
    def chord(self) -> float:
        """Straight distance between the centres of neighbouring bars, mm."""
        return 2.0 * self.radius * math.sin(math.pi / self.n)

    def angles(self) -> list[float]:
        """The orientations checked: the first bar's angle from the plane of bending, 0 to pi/n."""
        return [k * math.pi / self.n / (ORIENTATIONS - 1) for k in range(ORIENTATIONS)]

    def layers(self, diameter: float, angle: float) -> list[rc.Layer]:
        """One layer per bar, measured from the compression edge, the first bar at ``angle`` from the plane of bending."""
        r = diameter / 2.0
        a1 = bar_area(self.dia)
        return sorted((rc.Layer(r - self.radius * math.cos(angle + 2.0 * math.pi * i / self.n), a1) for i in range(self.n)),
                      key=lambda layer: layer.y)


@dataclass(frozen=True)
class Lateral:
    """The helix or ties, chosen before the bars: neither the helix nor its rules depend on them, except the tie pitch."""

    kind: str  # "helix" or "ties"
    dia: int
    core: float  # D_k, to the outside of the helix or ties, mm
    centre: float  # diameter of the helix's or tie's centre line, mm
    fy_eff: float  # helix: characteristic strength used in Cl. 39.4.1, at most 415
    rho_req: float  # helix: least volume ratio, Cl. 39.4.1
    pitch_req: float  # helix: the largest pitch that gives rho_req, mm
    pitch_max: float  # helix: least of pitch_req, 75 mm and D_k/6, mm
    pitch_min: float  # helix: larger of 25 mm and three helix diameters, mm
    pitch: float  # helix: provided, mm (ties: set per bar size)
    rho: float  # helix: volume ratio provided

    @property
    def ok(self) -> bool:
        """A helix that meets Cl. 39.4.1 and 26.5.3.2(d)(1); ties are always "ok" here, their checks come later."""
        return self.kind == "ties" or (self.pitch >= self.pitch_min - 1e-9 and self.rho >= self.rho_req - 1e-12)


@dataclass(frozen=True)
class Capacity:
    """The checks of one bar arrangement."""

    ring: Ring
    puz: float  # kN
    pb: float  # kN, largest over the orientations
    k_x: float
    k_y: float
    cases: tuple[LoadCase, LoadCase]
    resultants: tuple[float, float]  # kN m
    axial_only: bool  # Cl. 39.3 applies
    pu_cap_393: float  # kN, with the 1.05 of Cl. 39.4 where it applies
    mu1: float  # kN m, least over the orientations
    angle: float  # orientation that gives mu1, radians
    xu: float  # mm, at that orientation
    ratios: tuple[float, float]
    ok: bool


def effective_cover(inp: CircularColumnInput) -> float:
    """Cover to the helix or ties: Table 16, and enough for 40 mm to the main bars (Cl. 26.4.2.1)."""
    if inp.clear_cover_mm is not None:
        return inp.clear_cover_mm
    return max(is456.nominal_cover(inp.exposure), 40.0 - inp.lateral_dia_mm)


def min_longitudinal_cover(inp: CircularColumnInput, dia: float) -> float:
    """Cl. 26.4.2.1: 40 mm and not less than the bar diameter; 25 mm for columns of 200 mm or less with bars of 12 mm or less."""
    if inp.diameter_mm <= 200.0 and dia <= 12.0:
        return 25.0
    return max(40.0, dia)


def axes(inp: CircularColumnInput) -> tuple[AxisGeometry, AxisGeometry]:
    """Both axes with the diameter as the dimension in the plane of bending."""
    D = inp.diameter_mm
    lx = inp.unsupported_length_mm
    ly = inp.unsupported_length_y_mm if inp.unsupported_length_y_mm is not None else lx
    return (make_axis("x", D, D, lx, inp.end_x, inp.k_x, inp.sway_x, inp.mux_knm, inp.mux_other_knm, inp.pu_kn),
            make_axis("y", D, D, ly, inp.end_y, inp.k_y, inp.sway_y, inp.muy_knm, inp.muy_other_knm, inp.pu_kn))


def helix_pitch_provided(allowed: float) -> float:
    """Round the allowed pitch down to 5 mm."""
    return math.floor(allowed / 5.0 + 1e-9) * 5.0


def lateral_design(inp: CircularColumnInput, cover: float) -> Lateral:
    """The helix's pitch from Cl. 39.4.1 and 26.5.3.2(d)(1); for ties, the core only (their pitch needs the bar size)."""
    D, dh = inp.diameter_mm, float(inp.lateral_dia_mm)
    core = D - 2.0 * cover
    centre = core - dh
    if inp.lateral == "ties":
        return Lateral("ties", inp.lateral_dia_mm, core, centre, math.nan, math.nan, math.nan, math.nan, math.nan, math.nan, math.nan)
    ag, ak = math.pi * D * D / 4.0, math.pi * core * core / 4.0
    fyh = min(float(inp.helix_fy), HELIX_FY_MAX)
    rho_req = 0.36 * (ag / ak - 1.0) * inp.fck / fyh  # Cl. 39.4.1
    ash = bar_area(dh)
    pitch_req = ash * math.pi * centre / (ak * rho_req)  # volume of helix per unit length over the core's
    pitch_max = min(pitch_req, 75.0, core / 6.0)  # Cl. 26.5.3.2(d)(1)
    pitch_min = max(25.0, 3.0 * dh)
    pitch = helix_pitch_provided(pitch_max)
    rho = ash * math.pi * centre / (pitch * ak) if pitch > 0 else 0.0
    return Lateral("helix", inp.lateral_dia_mm, core, centre, fyh, rho_req, pitch_req, pitch_max, pitch_min, pitch, rho)


def tie_spacing(inp: CircularColumnInput, dia: float) -> tuple[float, dict[str, float]]:
    """Cl. 26.5.3.2(c)(1): least lateral dimension (the diameter), 16 times the smallest main bar, 300 mm."""
    limits = {"diameter": inp.diameter_mm, "16 times the main bar diameter": 16.0 * dia, "300 mm": 300.0}
    return min(limits.values()), limits


def tie_hook(dia: float) -> float:
    return max(10.0 * dia, 75.0)


def steel_per_metre(inp: CircularColumnInput, ring: Ring, lat: Lateral) -> float:
    """Mass of main bars and of the helix or ties per metre of height, kg/m: the cost the selection minimises."""
    main = ring.area * 1e-6 * 7850.0
    dl = float(lat.dia)
    if lat.kind == "helix":
        per_m = 1000.0 / lat.pitch * math.hypot(math.pi * lat.centre, lat.pitch) if lat.pitch > 0 else 0.0
    else:
        pitch = tie_pitch_provided(tie_spacing(inp, ring.dia)[0])
        per_m = 1000.0 / pitch * (math.pi * lat.centre + 2.0 * tie_hook(dl))
    return main + per_m * 1e-3 * bar_area(dl) * 1e-6 * 7850.0  # mm of bar per metre, as m x m2 x kg/m3


def candidates(inp: CircularColumnInput, cover: float, lat: Lateral) -> list[Ring]:
    """Rings of six or more bars that meet Cl. 26.3.2 and 26.5.3.1, lightest first (helix or ties counted)."""
    D = inp.diameter_mm
    ag = math.pi * D * D / 4.0
    as_min, as_max = 0.008 * ag, inp.max_steel_pct / 100.0 * ag
    dias = (inp.main_bar_dia_mm,) if inp.main_bar_dia_mm else COLUMN_BAR_DIAMETERS
    out: list[Ring] = []
    for dia in dias:
        radius = D / 2.0 - cover - inp.lateral_dia_mm - dia / 2.0
        if radius <= 0:
            continue
        s_clear_min = is456.min_clear_bar_spacing_horizontal(dia, inp.max_aggregate_mm)
        for n in range(6, 200):  # Cl. 26.5.3.1(c) and (e): six bars at least
            ring = Ring(dia, n, radius)
            if ring.chord - dia < s_clear_min - 1e-9:
                break
            if ring.arc > 300.0 + 1e-9:  # Cl. 26.5.3.1(g)
                continue
            if as_min - 1e-9 <= ring.area <= as_max + 1e-9:
                out.append(ring)
    out.sort(key=lambda r: (round(steel_per_metre(inp, r, lat), 6), r.n, r.dia))
    return out


def evaluate(inp: CircularColumnInput, ring: Ring, gx: AxisGeometry, gy: AxisGeometry, lat: Lateral) -> Capacity:
    """Capacity checks of one ring of bars, each factor computed for these bars."""
    D, fck, fy = inp.diameter_mm, float(inp.fck), float(inp.fy)
    shape = rc.Circle(D)
    asc = ring.area
    ac = shape.area - asc
    pu = inp.pu_kn
    puz = (0.45 * fck * ac + 0.75 * fy * asc) / 1000.0  # Cl. 39.6
    angles = ring.angles()
    pb = max(rc.section_balanced(shape, ring.layers(D, a), fck, fy).p for a in angles) / 1000.0

    def k_factor(g: AxisGeometry) -> float:
        if not g.slender or puz <= pb:
            return 1.0
        return min(max((puz - pu) / (puz - pb), 0.0), 1.0)  # Cl. 39.7.1.1

    kx, ky = k_factor(gx), k_factor(gy)
    cases = combine_moments(pu, gx, gy, kx, ky)
    resultants = (math.hypot(cases[0].mx, cases[0].my), math.hypot(cases[1].mx, cases[1].my))
    enhance = 1.05 if lat.kind == "helix" and lat.ok else 1.0  # Cl. 39.4
    pu_393 = enhance * (0.4 * fck * ac + 0.67 * fy * asc) / 1000.0  # Cl. 39.3
    axial_only = (not gx.slender and not gy.slender and inp.mux_knm == 0 and inp.muy_knm == 0
                  and gx.e_min <= 0.05 * D and gy.e_min <= 0.05 * D)
    if axial_only:
        ok = pu <= pu_393 + 1e-9
        return Capacity(ring, puz, pb, kx, ky, cases, resultants, True, pu_393, math.nan, math.nan, math.nan, (math.nan, math.nan), ok)
    best: tuple[float, float, float] | None = None  # (mu1, angle, xu)
    for a in angles:
        s = rc.section_at_axial_load(shape, ring.layers(D, a), fck, fy, pu * 1000.0)
        m = s.m / 1e6 if s is not None else 0.0
        if best is None or m < best[0]:
            best = (m, a, s.xu if s is not None else math.nan)
    assert best is not None
    mu1, angle, xu = best
    ratios = tuple(r / mu1 if mu1 > 0 else math.inf for r in resultants)
    ok = pu < puz and max(ratios) <= 1.0 + 1e-9
    return Capacity(ring, puz, pb, kx, ky, cases, resultants, False, pu_393, mu1, angle, xu, (ratios[0], ratios[1]), ok)


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def design_circular_column(inp: CircularColumnInput) -> dict[str, Any]:
    from app.modules.structural.domain import circular_column_detailing as detailing

    sheet = CalcSheet()
    D, fck, fy = inp.diameter_mm, float(inp.fck), float(inp.fy)
    pu = inp.pu_kn
    cover = effective_cover(inp)
    gx, gy = axes(inp)
    lat = lateral_design(inp, cover)
    ag = math.pi * D * D / 4.0
    word = "helix" if inp.lateral == "helix" else "ties"

    # ------------------------------------------------------------------ durability
    sheet.section("1. Materials and durability")
    sheet.step("Input", "Concrete grade", "f_ck", "", fck, "N/mm2", 0)
    sheet.step("Input", "Steel grade of main bars", "f_y", "", fy, "N/mm2", 0)
    sheet.check("grade", f"{REF}, Table 5", f"Minimum grade for {inp.exposure.replace('_', ' ')} exposure",
                "f_ck", fck, ">=", "f_ck,min", is456.min_grade(inp.exposure), "N/mm2", 0, ratio=False)
    if inp.clear_cover_mm is None:
        sheet.step(f"{REF}, Table 16 and Cl. 26.4.2.1", f"Cover to the {word}: Table 16, and 40 mm to the main bars",
                   "c = max(c_nom, 40 - d_h)", f"max({_n(is456.nominal_cover(inp.exposure), 0)}, 40 - {inp.lateral_dia_mm})", cover, "mm", 0)
    else:
        sheet.step("Input", f"Cover to the {word}", "c", "", cover, "mm", 0)
    sheet.check("cover", f"{REF}, Table 16", "Nominal cover to all reinforcement",
                "c", cover, ">=", "c_nom", is456.nominal_cover(inp.exposure), "mm", 0, ratio=False)
    sheet.step("Geometry", "Gross area of the section", "A_g = pi D^2 / 4", f"pi x {_n(D, 0)}^2 / 4", ag, "mm2", 0)

    # ------------------------------------------------------------------ slenderness
    sheet.section("2. Effective length and slenderness")
    for g in (gx, gy):
        if g.end == "custom":
            sheet.step("Input", f"Effective length factor about {g.name} ({'sway' if g.sway else 'no sway'})", f"k_{g.name}", "", g.k, "", 2)
        else:
            sheet.step(f"{REF}, Cl. 25.2, Table 28", f"End restraint about {g.name}: {TABLE_28[g.end][2]}", f"k_{g.name}", "", g.k, "", 2)
        sheet.step(f"{REF}, Cl. 25.2", f"Effective length about {g.name}", f"l_e{g.name} = k_{g.name} l",
                   f"{_n(g.k)} x {_n(g.length, 0)}", g.le, "mm", 0)
        sheet.step(f"{REF}, Cl. 25.1.2", f"Slenderness about {g.name}: {'slender' if g.slender else 'short'} (short below 12)",
                   f"l_e{g.name} / D", f"{_n(g.le, 0)} / {_n(D, 0)}", g.ratio, "", 2)
    sheet.check("l_max", f"{REF}, Cl. 25.3.1", "Unsupported length not more than 60 times the least lateral dimension (the diameter)",
                "l", max(gx.length, gy.length), "<=", "60 D", 60.0 * D, "mm", 0)
    for g in (gx, gy):
        if g.free_end:
            sheet.check(f"l_cantilever_{g.name}", f"{REF}, Cl. 25.3.2", f"Column free at one end, bending about {g.name}: l not more than "
                        "100 b^2 / D, which is 100 D for a circle", "l", g.length, "<=", "100 D", 100.0 * D, "mm", 0)

    # ------------------------------------------------------------------ forces before the bars
    sheet.section("3. Design forces")
    sheet.step("Input", "Factored axial load", "P_u", "", pu, "kN", 1)
    for g in (gx, gy):
        sheet.step(f"{REF}, Cl. 25.4", f"Minimum eccentricity about {g.name}", f"e_{g.name},min = l/500 + D/30 >= 20",
                   f"{_n(g.length, 0)}/500 + {_n(D, 0)}/30", g.e_min, "mm", 1)
        sheet.step("Input", f"End moments about {g.name}: larger, other (signed)", f"M_u{g.name}2, M_u{g.name}1", "", f"{_n(g.m2)}, {_n(g.m1)}", "kN m")
        if g.slender and not g.sway:
            sheet.step(f"{REF}, Cl. 39.7.1, Note 1", f"Initial moment of a braced slender column about {g.name}",
                       f"M_i{g.name} = max(0.4 M_u{g.name}1 + 0.6 M_u{g.name}2, 0.4 M_u{g.name}2)",
                       f"max(0.4 x {_n(g.m1)} + 0.6 x {_n(g.m2)}, 0.4 x {_n(g.m2)})", g.m_initial, "kN m")
        if g.slender:
            sheet.step(f"{REF}, Cl. 39.7.1", f"Additional moment about {g.name}, before reduction",
                       f"M_a{g.name} = P_u D / 2000 (l_e{g.name} / D)^2",
                       f"{_n(pu, 1)} x {_n(D / 1000, 3)} / 2000 x {_n(g.ratio)}^2", g.ma, "kN m")

    # ------------------------------------------------------------------ bar selection
    selected: Capacity | None = None
    for ring in candidates(inp, cover, lat):
        cap = evaluate(inp, ring, gx, gy, lat)
        if cap.ok:
            selected = cap
            break
    if selected is None:
        return _stopped(sheet, "No ring of bars within the maximum steel percentage carries the design forces: increase the "
                               "diameter, the concrete grade or the maximum steel, or check the loads.")
    cap = selected
    ring = cap.ring
    asc = ring.area
    p_pct = 100.0 * asc / ag

    sheet.section("4. Longitudinal reinforcement")
    sheet.step("Selected", f"Bars equally spaced on a circle, in contact with the {word}", "", ring.label(), asc, "mm2", 0)
    sheet.step(f"{REF}, Cl. 26.5.3.1(f)", f"Radius of the circle of bar centres: inside the {word}",
               "r_s = D/2 - c - d_h - d_b/2", f"{_n(D / 2, 1)} - {_n(cover, 0)} - {inp.lateral_dia_mm} - {ring.dia}/2", ring.radius, "mm", 1)
    sheet.step(f"{REF}, Cl. 26.5.3.1(a)", "Steel percentage of the gross section", "p = 100 A_sc / A_g",
               f"100 x {_n(asc, 0)} / {_n(ag, 0)}", p_pct, "%", 2)
    sheet.check("p_min", f"{REF}, Cl. 26.5.3.1(a)", "Minimum longitudinal steel (0.8 %)", "p", p_pct, ">=", "p_min", 0.8, "%", 2, ratio=False)
    sheet.check("p_max", f"{REF}, Cl. 26.5.3.1(a)", f"Maximum longitudinal steel ({_n(inp.max_steel_pct, 1)} % as entered; the code allows 6 %)",
                "p", p_pct, "<=", "p_max", inp.max_steel_pct, "%", 2)
    sheet.check("n_bars", f"{REF}, Cl. 26.5.3.1(c)", "Number of bars in a circular column", "n", ring.n, ">=", "n_min", 6, "", 0, ratio=False)
    if inp.lateral == "helix":
        sheet.check("n_bars_helix", f"{REF}, Cl. 26.5.3.1(e)", "Number of bars within the helix", "n", ring.n, ">=", "n_min", 6, "", 0, ratio=False)
    sheet.check("dia_min", f"{REF}, Cl. 26.5.3.1(d)", "Main bar diameter", "d_b", ring.dia, ">=", "d_b,min", 12, "mm", 0, ratio=False)
    sheet.check("s_max", f"{REF}, Cl. 26.5.3.1(g)", "Spacing of bars along the periphery (on the circle of bar centres)",
                "s = 2 pi r_s / n", ring.arc, "<=", "s_max", 300, "mm", 0)
    s_min = is456.min_clear_bar_spacing_horizontal(ring.dia, inp.max_aggregate_mm)
    sheet.check("s_min", f"{REF}, Cl. 26.3.2(a)", "Clear distance between neighbouring bars", "2 r_s sin(pi/n) - d_b",
                ring.chord - ring.dia, ">=", "s_min", s_min, "mm", 0, ratio=False)
    sheet.check("cover_bar", f"{REF}, Cl. 26.4.2.1", "Cover to the main bars", "c + d_h", cover + inp.lateral_dia_mm, ">=", "c_min",
                min_longitudinal_cover(inp, ring.dia), "mm", 0, ratio=False)

    # ------------------------------------------------------------------ capacity
    sheet.section("5. Strength")
    ac = ag - asc
    sheet.step(f"{REF}, Cl. 39.6", "Axial capacity without bending", "P_uz = 0.45 f_ck A_c + 0.75 f_y A_sc",
               f"(0.45 x {_n(fck, 0)} x {_n(ac, 0)} + 0.75 x {_n(fy, 0)} x {_n(asc, 0)}) / 10^3", cap.puz, "kN", 1)
    if cap.axial_only:
        if inp.lateral == "helix" and lat.ok:
            sheet.step(f"{REF}, Cl. 39.3 and 39.4", "Short column, no end moments, minimum eccentricity not more than 0.05 D: axial design "
                       "formula, times 1.05 for a helix that meets Cl. 39.4.1", "P_u,R = 1.05 (0.4 f_ck A_c + 0.67 f_y A_sc)",
                       f"1.05 x (0.4 x {_n(fck, 0)} x {_n(ac, 0)} + 0.67 x {_n(fy, 0)} x {_n(asc, 0)}) / 10^3", cap.pu_cap_393, "kN", 1)
        else:
            sheet.step(f"{REF}, Cl. 39.3", "Short column, no end moments, minimum eccentricity not more than 0.05 D: axial design formula",
                       "P_u,R = 0.4 f_ck A_c + 0.67 f_y A_sc",
                       f"(0.4 x {_n(fck, 0)} x {_n(ac, 0)} + 0.67 x {_n(fy, 0)} x {_n(asc, 0)}) / 10^3", cap.pu_cap_393, "kN", 1)
        sheet.check("axial", f"{REF}, Cl. 39.3", "Axial load", "P_u", pu, "<=", "P_u,R", cap.pu_cap_393, "kN", 1)
        governing_ratio = pu / cap.pu_cap_393
    else:
        if gx.slender or gy.slender:
            sheet.step(f"{REF}, Cl. 39.7.1.1", "Axial load at balanced failure (strain compatibility, x_u = x_u,max; the largest over the "
                       "orientations of the bars)", "P_b", "", cap.pb, "kN", 1)
        for g, k in ((gx, cap.k_x), (gy, cap.k_y)):
            if g.slender:
                sheet.step(f"{REF}, Cl. 39.7.1.1", f"Reduction factor for the additional moment about {g.name}",
                           f"k_{g.name} = (P_uz - P_u) / (P_uz - P_b) <= 1",
                           f"({_n(cap.puz, 1)} - {_n(pu, 1)}) / ({_n(cap.puz, 1)} - {_n(cap.pb, 1)})", k, "", 3)
        for i, c in enumerate(cap.cases):
            sheet.step(f"{REF}, Cl. 25.4 and 39.7.1", f"Case {i + 1}, {c.name.lower()}: design moments", "M_ux, M_uy", "",
                       f"{_n(c.mx)}, {_n(c.my)}", "kN m")
            sheet.step("Interpretation 142", f"Case {i + 1}: resultant moment, in the plane of the two", "M_u = sqrt(M_ux^2 + M_uy^2)",
                       f"sqrt({_n(c.mx)}^2 + {_n(c.my)}^2)", cap.resultants[i], "kN m", 2)
        deg = math.degrees(cap.angle)
        sheet.step(f"{REF}, Cl. 39.1", f"Moment capacity at P_u (strain compatibility on the circle, x_u = {_n(cap.xu, 1)} mm), the least "
                   f"of {ORIENTATIONS} orientations of the bars (here a bar at {_n(deg, 1)} deg from the plane of bending)", "M_u1", "", cap.mu1, "kN m", 2)
        sheet.check("puz", f"{REF}, Cl. 39.6", "Axial load below the axial capacity", "P_u", pu, "<=", "P_uz", cap.puz, "kN", 1)
        for i, c in enumerate(cap.cases):
            sheet.check(f"moment_{i + 1}", "Interpretation 142", f"Resultant moment, case {i + 1} ({c.name.lower()})",
                        "M_u", cap.resultants[i], "<=", "M_u1", cap.mu1, "kN m", 2)
        governing_ratio = max(cap.ratios)

    # ------------------------------------------------------------------ helix or ties
    sheet.section("6. Transverse reinforcement")
    dl = float(inp.lateral_dia_mm)
    dl_min = max(ring.dia / 4.0, 6.0)
    if inp.lateral == "helix":
        ak = math.pi * lat.core**2 / 4.0
        sheet.check("helix_dia", f"{REF}, Cl. 26.5.3.2(d)(2) and (c)(2)", "Helix diameter: a quarter of the largest main bar, and 6 mm",
                    "d_h", dl, ">=", "d_h,min", dl_min, "mm", 0, ratio=False)
        sheet.step(f"{REF}, Cl. 39.4.1", "Diameter of the core, to the outside of the helix", "D_k = D - 2c", f"{_n(D, 0)} - 2 x {_n(cover, 0)}",
                   lat.core, "mm", 0)
        sheet.step(f"{REF}, Cl. 39.4.1", "Area of the core", "A_k = pi D_k^2 / 4", f"pi x {_n(lat.core, 0)}^2 / 4", ak, "mm2", 0)
        sheet.step(f"{REF}, Cl. 39.4.1", "Strength of the helix, not more than 415", "f_yh", f"min({inp.helix_fy}, 415)", lat.fy_eff, "N/mm2", 0)
        sheet.step(f"{REF}, Cl. 39.4.1", "Least volume of helix over volume of core", "rho_min = 0.36 (A_g/A_k - 1) f_ck / f_yh",
                   f"0.36 x ({_n(ag, 0)}/{_n(ak, 0)} - 1) x {_n(fck, 0)} / {_n(lat.fy_eff, 0)}", lat.rho_req, "", 5)
        sheet.step(f"{REF}, Cl. 39.4.1", "Largest pitch that gives it, a turn taken as pi times the helix's centre-line diameter",
                   "p_1 = A_sh pi (D_k - d_h) / (A_k rho_min)",
                   f"{_n(bar_area(dl), 1)} x pi x {_n(lat.centre, 0)} / ({_n(ak, 0)} x {_n(lat.rho_req, 5)})", lat.pitch_req, "mm", 1)
        sheet.step(f"{REF}, Cl. 26.5.3.2(d)(1)", "Pitch: not more than p_1, 75 mm or a sixth of the core diameter",
                   "min(p_1, 75, D_k/6)", f"min({_n(lat.pitch_req, 1)}, 75, {_n(lat.core / 6.0, 1)})", lat.pitch_max, "mm", 1)
        sheet.step("Selected", "Pitch provided, rounded down to 5 mm", "p", "", lat.pitch, "mm", 0)
        sheet.check("helix_pitch_max", f"{REF}, Cl. 26.5.3.2(d)(1)", "Helix pitch: not more than 75 mm and a sixth of the core diameter",
                    "p", lat.pitch, "<=", "p_max", min(75.0, lat.core / 6.0), "mm", 0, ratio=False)
        sheet.check("helix_pitch_min", f"{REF}, Cl. 26.5.3.2(d)(1)", "Helix pitch: not less than 25 mm and three times the helix diameter",
                    "p", lat.pitch, ">=", "p_min", lat.pitch_min, "mm", 0, ratio=False)
        sheet.check("helix_volume", f"{REF}, Cl. 39.4.1", "Volume of helix over volume of core",
                    "rho = A_sh pi (D_k - d_h) / (p A_k)", lat.rho, ">=", "rho_min", lat.rho_req, "", 5, ratio=False)
        sheet.step(f"{REF}, Cl. 26.5.3.2(d)(1)", "Anchorage: one and a half extra turns at each end of the helix", "", "", "", "")
        lateral_label = f"T{inp.lateral_dia_mm} helix @ {lat.pitch:.0f} pitch"
        pitch = lat.pitch
        pitch_allow = lat.pitch_max
        if not lat.ok:
            sheet.flag("error", "The helix cannot meet Cl. 39.4.1 at a pitch of 25 mm and three helix diameters or more: use a larger helix bar, "
                                "or circular ties without the enhancement of Cl. 39.4.", f"{REF}, Cl. 39.4.1")
    else:
        sheet.check("tie_dia", f"{REF}, Cl. 26.5.3.2(c)(2)", "Tie diameter: a quarter of the largest main bar, and 6 mm",
                    "d_t", dl, ">=", "d_t,min", dl_min, "mm", 0, ratio=False)
        pitch_allow, limits = tie_spacing(inp, ring.dia)
        governing = min(limits, key=lambda k: limits[k])
        pitch = tie_pitch_provided(pitch_allow)
        sheet.step(f"{REF}, Cl. 26.5.3.2(c)(1)", "Tie pitch: least of the diameter, 16 times the main bar, 300 mm",
                   "min(D, 16 d_b, 300)", f"min({_n(D, 0)}, {_n(16.0 * ring.dia, 0)}, 300)", pitch_allow, "mm", 0)
        sheet.step("Selected", f"Circular ties provided (governed by {governing})", "s_t", "", pitch, "mm", 0)
        sheet.check("pitch", f"{REF}, Cl. 26.5.3.2(c)(1)", "Tie pitch provided", "s_t", pitch, "<=", "s_t,max", pitch_allow, "mm", 0, ratio=False)
        lateral_label = f"T{inp.lateral_dia_mm} circular ties @ {pitch:.0f} c/c"
    ld_c = is456.development_length(ring.dia, fck, fy, compression=True)
    lap = max(ld_c, 24.0 * ring.dia)
    sheet.step(f"{REF}, Cl. 26.2.5.1(d)", "Lap length in compression: development length in compression, not less than 24 d_b",
               "L_lap = max(L_d,c, 24 d_b)", f"max({_n(ld_c, 0)}, {24 * ring.dia})", lap, "mm", 0)

    # ------------------------------------------------------------------ outputs
    sheet.flag("info", "Moments are taken from the analysis as entered; the engine adds minimum eccentricity and, for slender "
                       "columns, the additional moments of Cl. 39.7.1. The moments about x and y are combined into their resultant, "
                       "checked against the capacity at the least favourable orientation of the bars. Ductile detailing to IS 13920 is not applied.")
    if inp.lateral == "helix" and not cap.axial_only:
        sheet.flag("info", "The 1.05 of Cl. 39.4 is applied to the axial formula of Cl. 39.3 only; under bending the capacity is that of "
                           "the section by strain compatibility. The helix still confines the core and meets Cl. 39.4.1.", f"{REF}, Cl. 39.4")
    if not gx.slender and not gy.slender and not cap.axial_only and inp.mux_knm == 0 and inp.muy_knm == 0:
        sheet.flag("info", "Minimum eccentricity exceeds 0.05 times the diameter, so the column is checked for bending "
                           "rather than by the axial formula of Cl. 39.3.", f"{REF}, Cl. 39.3")
    for g in (gx, gy):
        if g.end == "custom" and not g.sway and g.k > 1.0:
            sheet.flag("warning", f"A braced column about {g.name} normally has an effective length factor of 1.0 or less (Table 28).")
        if g.end == "custom" and g.sway and g.k < 1.2:
            sheet.flag("warning", f"A sway column about {g.name} normally has an effective length factor of 1.2 or more (Table 28).")
    if p_pct > 4.0:
        sheet.flag("warning", f"Steel is {p_pct:.1f} % of the section: at laps it doubles. Stagger the laps or use couplers.", f"{REF}, Cl. 26.5.3.1(a)")

    reinforcement = {
        "main": {"count": ring.n, "dia": ring.dia, "radius": round(ring.radius, 2), "area": round(asc, 1), "label": ring.label()},
        "lateral": {"kind": inp.lateral, "dia": inp.lateral_dia_mm, "spacing": pitch, "centre_dia": round(lat.centre, 2),
                    "label": lateral_label},
        "cover": cover,
        "lap": round(lap, 0),
    }
    bbs = detailing.bar_schedule(inp, reinforcement)
    quantities = detailing.quantities(inp, bbs)
    drawing = detailing.drawing(inp, reinforcement)
    charts = [] if cap.axial_only else _charts(inp, cap)

    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    case_i = 0 if cap.axial_only or cap.ratios[0] >= cap.ratios[1] else 1
    key_results = [
        {"label": "Axial load", "sym": "P_u", "value": round(pu, 1), "unit": "kN", "dp": 1},
        {"label": "Resultant design moment" if not cap.axial_only else "Axial capacity", "sym": "M_u" if not cap.axial_only else "P_u,R",
         "value": round(cap.resultants[case_i], 2) if not cap.axial_only else round(cap.pu_cap_393, 1),
         "unit": "kN m" if not cap.axial_only else "kN", "dp": 2 if not cap.axial_only else 1},
        {"label": "Moment capacity at P_u" if not cap.axial_only else "Axial ratio", "sym": "M_u1" if not cap.axial_only else "",
         "value": round(cap.mu1, 2) if not cap.axial_only else round(governing_ratio, 3), "unit": "kN m" if not cap.axial_only else "",
         "dp": 2 if not cap.axial_only else 3},
        {"label": "Main bars", "sym": "", "value": ring.label(), "unit": "", "dp": 0},
        {"label": "Steel ratio", "sym": "p", "value": round(p_pct, 2), "unit": "%", "dp": 2},
        {"label": "Helix" if inp.lateral == "helix" else "Ties", "sym": "", "value": lateral_label, "unit": "", "dp": 0},
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
    ]
    return {
        "element_type": ELEMENT_TYPE,
        "engine_version": ENGINE_VERSION,
        "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok",
        "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok),
        "checks_total": len(checks),
        "max_utilisation": max(utils) if utils else None,
        "key_results": key_results,
        "data": {
            "cover": cover, "ag": round(ag, 3), "radius": round(ring.radius, 3), "asc": round(asc, 3), "p_pct": round(p_pct, 4),
            "lex": round(gx.le, 3), "ley": round(gy.le, 3), "ratio_x": round(gx.ratio, 5), "ratio_y": round(gy.ratio, 5),
            "slender_x": gx.slender, "slender_y": gy.slender, "ex_min": round(gx.e_min, 4), "ey_min": round(gy.e_min, 4),
            "mix": round(gx.m_initial, 5), "miy": round(gy.m_initial, 5), "max": round(gx.ma, 5), "may": round(gy.ma, 5),
            "puz": round(cap.puz, 4), "pb": round(cap.pb, 4), "k_x": round(cap.k_x, 6), "k_y": round(cap.k_y, 6),
            "case1_mx": round(cap.cases[0].mx, 5), "case1_my": round(cap.cases[0].my, 5),
            "case2_mx": round(cap.cases[1].mx, 5), "case2_my": round(cap.cases[1].my, 5),
            "case1_mu": round(cap.resultants[0], 5), "case2_mu": round(cap.resultants[1], 5),
            "axial_only": cap.axial_only, "pu_cap_393": round(cap.pu_cap_393, 4),
            "mu1": None if cap.axial_only else round(cap.mu1, 5),
            "angle_deg": None if cap.axial_only else round(math.degrees(cap.angle), 4),
            "ratio_case1": None if cap.axial_only else round(cap.ratios[0], 6),
            "ratio_case2": None if cap.axial_only else round(cap.ratios[1], 6),
            "core": round(lat.core, 3), "helix_ok": lat.ok if inp.lateral == "helix" else None,
            "rho_req": None if inp.lateral != "helix" else round(lat.rho_req, 9),
            "rho": None if inp.lateral != "helix" else round(lat.rho, 9),
            "helix_pitch_req": None if inp.lateral != "helix" else round(lat.pitch_req, 4),
            "pitch": pitch, "pitch_allow": round(pitch_allow, 4), "lap": round(lap, 1),
        },
        "reinforcement": reinforcement,
        "sheet": sheet.to_dict(),
        "bbs": bbs,
        "quantities": quantities,
        "drawing": drawing,
        "charts": charts,
    }


def _charts(inp: CircularColumnInput, cap: Capacity) -> list[dict[str, Any]]:
    """The interaction diagram at the governing orientation of the bars, with the resultant design moments of both cases."""
    D, fck, fy = inp.diameter_mm, float(inp.fck), float(inp.fy)
    ring = cap.ring
    curve = rc.section_interaction_curve(rc.Circle(D), ring.layers(D, cap.angle), fck, fy)
    design = [[round(m, 2), round(inp.pu_kn, 1)] for m in cap.resultants]
    labels = ["Case 1", "Case 2"]
    if design[0] == design[1]:
        design, labels = design[:1], ["Cases 1 and 2"]
    return [{
        "id": "interaction",
        "title": f"Interaction, {ring.label()} on a {D:.0f} circle",
        "x": {"label": "M_u", "unit": "kN m"},
        "y": {"label": "P_u", "unit": "kN"},
        "series": [
            {"name": "Capacity", "kind": "line", "points": [[round(m / 1e6, 2), round(p / 1e3, 1)] for m, p in curve]},
            {"name": "Design forces", "kind": "point", "points": design, "labels": labels},
        ],
        "note": f"Capacity by strain compatibility on the circle (Cl. 39.1) with the bars at their least favourable orientation "
                f"(a bar at {math.degrees(cap.angle):.1f} deg from the plane of bending); design moments are the resultants of M_ux and M_uy.",
    }]


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE,
        "engine_version": ENGINE_VERSION,
        "code_basis": list(CODE_BASIS),
        "status": "stopped",
        "stop_message": message,
        "checks_passed": sum(1 for c in sheet.checks() if c.ok),
        "checks_total": len(sheet.checks()),
        "max_utilisation": None,
        "key_results": [],
        "data": {},
        "reinforcement": None,
        "sheet": sheet.to_dict(),
        "bbs": None,
        "quantities": None,
        "drawing": None,
        "charts": [],
    }
