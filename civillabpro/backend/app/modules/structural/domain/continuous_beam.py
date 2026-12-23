"""Continuous reinforced concrete beam to IS 456:2000: the element's input, and the forces of Tables 12 and 13.

The element has two methods (``analysis``), and one design pipeline for both (``continuous_elastic``, STR-043):

* **Tables 12 and 13** (``coefficients``): three or more spans of one clear span and one section under uniformly
  distributed dead and imposed load (Cl. 22.5.1). Each span's moment near its middle and each support's moment come
  from Table 12, the shear at the face of each support from Table 13; no redistribution (Cl. 22.5.1). The moments and
  shears along the spans, for the extents and curtailment of the bars and the stirrup bands, have the shape of the
  elastic envelope of the arrangements of Cl. 22.4.1 and the size of the tables (interpretation 125).
* **Elastic** (``elastic``): any spans, sections, supports and point loads, cantilevers, redistribution (STR-036).

Either way every span and every support is designed, detailed and drawn on its own.

Worked example of the coefficients (the defaults): four spans of 5.0 m clear on 300 mm supports, 300 x 500, M25 / Fe 500,
moderate exposure, DL 25 + LL 15 kN/m plus self-weight. tests/handcheck/check_continuous_beam.py reproduces it
independently.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.engineering import is456
from app.engineering import is456_slabs as tables
from app.engineering import serviceability as svc
from app.engineering.is456 import FlangeKind
from app.engineering.rebar import BarGroup
from app.engineering.trace import CalcSheet
from app.modules.structural.domain.beam import (
    _FLANGED,
    SECTION_LABELS,
    SERVICEABILITY_LABELS,
    Flange,
    _f,
    flange_steps,
    flanged_flexure_steps,
)

ELEMENT_TYPE = "continuous_beam"
ENGINE_VERSION = "2.1.0"
CODE_BASIS = ("IS 456:2000", "SP 16:1980", "IS 2502:1963")
REF = is456.CODE
FIRST_STIRRUP_MM = 50.0


_COEF: dict[str, Any] = {"analysis": "coefficients"}
_ELASTIC: dict[str, Any] = {"analysis": "elastic"}
_CALC: dict[str, Any] = {"serviceability": "calculated"}


class SpanRow(BaseModel):
    """One span of the elastic method, left to right."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    clear_span_mm: float = _f(5000, "Clear span", "Spans", "mm", ge=1000, le=20000)
    dead_load_kn_m: float = _f(25, "Dead load", "Spans", "kN/m", ge=0, le=5000, description="Characteristic, uniform, excluding self-weight")
    live_load_kn_m: float = _f(15, "Imposed load", "Spans", "kN/m", ge=0, le=5000, description="Characteristic, uniform")


class SupportRow(BaseModel):
    """One support of the elastic method, left to right."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    width_mm: float = _f(300, "Width", "Supports", "mm", ge=100, le=2000, description="Along the beam")


class SectionRow(BaseModel):
    """A span of the elastic method whose section differs from the beam's (STR-048)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    span: int = _f(2, "Span", "Sections", ge=1, le=12, description="Counted from the left")
    width_mm: float = _f(300, "Width b", "Sections", "mm", ge=150, le=2000, description="The web width b_w of a T or L beam")
    depth_mm: float = _f(600, "Overall depth D", "Sections", "mm", ge=200, le=3000, description="Including the slab for a T or L beam")


class PointLoad(BaseModel):
    """A point load of the elastic method, on one span."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    span: int = _f(2, "Span", "Point loads", ge=1, le=12, description="Counted from the left")
    distance_mm: float = _f(3000, "From the left face", "Point loads", "mm", ge=0, le=20000, description="From the face of the span's left support")
    dead_kn: float = _f(40, "Dead load", "Point loads", "kN", ge=0, le=5000, description="Characteristic")
    live_kn: float = _f(30, "Imposed load", "Point loads", "kN", ge=0, le=5000, description="Characteristic")


class ContinuousBeamInput(BaseModel):
    """Everything the continuous beam engine reads. Lengths in mm, loads in kN/m and kN."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("CB1", "Member mark", "Member", min_length=1, max_length=40)
    analysis: Literal["coefficients", "elastic"] = _f(
        "coefficients", "Analysis", "Member",
        labels={"coefficients": "Tables 12 and 13 (equal spans, uniform load)", "elastic": "Elastic, with redistribution (any spans, point loads)"})
    spans: int = _f(4, "Number of spans", "Member", "", _COEF, ge=3, le=12, description="Tables 12 and 13 need three or more spans")
    clear_span_mm: float = _f(5000, "Clear span of each span", "Geometry", "mm", _COEF, ge=1000, le=20000,
                              description="Spans may differ by up to 15 percent of the longest (Cl. 22.5.1): enter the longest")
    span_table: list[SpanRow] = _f([SpanRow(clear_span_mm=5000), SpanRow(clear_span_mm=6500), SpanRow(clear_span_mm=4500)], "Spans", "Geometry", "",
                                   _ELASTIC, min_length=2, max_length=12, description="Two to twelve spans, left to right")
    support_moments_at: Literal["centre", "faces"] = _f(
        "centre", "Support moments taken at", "Geometry", "", _ELASTIC,
        labels={"centre": "Centre lines of the supports", "faces": "Faces of the supports (monolithic, Cl. 22.6.2)"},
        description="Faces only where the beam is cast with its supports (columns, monolithic walls)")
    support_width_mm: float = _f(300, "Support width", "Geometry", "mm", ge=100, le=2000, description="Along the beam, each support")
    support_table: list[SupportRow] = _f([], "Supports of different widths", "Geometry", "", _ELASTIC, max_length=13,
                                         description="Blank: every support as above. Otherwise one row per support, left to right: spans + 1 rows")
    section: Literal["rectangular", "t_beam", "l_beam"] = _f("rectangular", "Section", "Geometry", labels=SECTION_LABELS)
    width_mm: float = _f(300, "Width b", "Geometry", "mm", ge=150, le=2000, description="The web width b_w of a T or L beam")
    depth_mm: float = _f(500, "Overall depth D", "Geometry", "mm", ge=200, le=3000, description="Including the slab for a T or L beam")
    section_table: list[SectionRow] = _f([], "Spans of another section", "Geometry", "", _ELASTIC, max_length=12,
                                         description="Blank: every span as above. Otherwise the spans whose width or depth differs; "
                                                     "the flange is common to all")
    flange_thickness_mm: float = _f(120, "Flange thickness D_f", "Geometry", "mm", _FLANGED, ge=50, le=500, description="The slab thickness")
    flange_width_mm: float = _f(3000, "Flange width available", "Geometry", "mm", _FLANGED, ge=150, le=20000,
                                description="T-beam: spacing of the beams; L-beam: web plus half the clear distance to the next beam")
    isolated_flange: bool = _f(False, "Isolated beam", "Geometry", "", _FLANGED, description="The flange is not part of a continuous slab")
    l0_mm: float | None = _f(None, "Distance between points of zero moment l_0", "Geometry", "mm", _FLANGED, gt=0, le=60000,
                             description="Blank: 0.7 times the effective span (Cl. 23.1.2, note)")

    fck: Literal[20, 25, 30, 35, 40, 45, 50, 55] = _f(25, "Concrete grade", "Materials", "N/mm2", labels={str(g): f"M{g}" for g in is456.CONCRETE_GRADES})
    fy: Literal[250, 415, 500, 550] = _f(500, "Main steel", "Materials", "N/mm2", labels={str(g): f"Fe {g}" for g in is456.STEEL_GRADES})
    fy_stirrup: Literal[250, 415, 500, 550] = _f(500, "Stirrup steel", "Materials", "N/mm2", labels={str(g): f"Fe {g}" for g in is456.STEEL_GRADES})
    exposure: Literal["mild", "moderate", "severe", "very_severe", "extreme"] = _f(
        "moderate", "Exposure", "Materials", labels={"mild": "Mild", "moderate": "Moderate", "severe": "Severe", "very_severe": "Very severe", "extreme": "Extreme"})
    clear_cover_mm: float | None = _f(None, "Cover to stirrups", "Materials", "mm", ge=15, le=100, description="Blank takes IS 456 Table 16")
    max_aggregate_mm: float = _f(20, "Aggregate size", "Materials", "mm", ge=10, le=40)

    dead_load_kn_m: float = _f(25, "Dead load", "Loading", "kN/m", _COEF, ge=0, le=5000, description="Characteristic, on every span, excluding self-weight")
    live_load_kn_m: float = _f(15, "Imposed load", "Loading", "kN/m", _COEF, ge=0, le=5000, description="Characteristic, on any span (Table 12, not fixed)")
    point_loads: list[PointLoad] = _f([PointLoad()], "Point loads", "Loading", "", _ELASTIC, max_length=24,
                                      description="Characteristic; the imposed part is placed with the span's imposed load (Cl. 22.4.1)")
    redistribution_pct: float = _f(15, "Redistribution of support moments", "Loading", "%", _ELASTIC, ge=0, le=30,
                                   description="Cl. 37.1.1: at most 30 percent; the sections must then satisfy x_u/d + dM/100 <= 0.6")

    cantilever_left_mm: float = _f(0, "Left cantilever, projection", "Cantilevers", "mm", _ELASTIC, ge=0, le=5000,
                                   description="Clear, beyond the face of support 1; 0 for none")
    cantilever_left_dead_kn_m: float = _f(20, "Left cantilever, dead load", "Cantilevers", "kN/m", _ELASTIC, ge=0, le=5000,
                                          description="Characteristic, uniform, excluding self-weight")
    cantilever_left_live_kn_m: float = _f(10, "Left cantilever, imposed load", "Cantilevers", "kN/m", _ELASTIC, ge=0, le=5000)
    cantilever_left_tip_kn: float = _f(0, "Left cantilever, dead load at the tip", "Cantilevers", "kN", _ELASTIC, ge=0, le=5000,
                                       description="A parapet or wall at the free end, characteristic")
    cantilever_right_mm: float = _f(0, "Right cantilever, projection", "Cantilevers", "mm", _ELASTIC, ge=0, le=5000,
                                    description="Clear, beyond the face of the last support; 0 for none")
    cantilever_right_dead_kn_m: float = _f(20, "Right cantilever, dead load", "Cantilevers", "kN/m", _ELASTIC, ge=0, le=5000,
                                           description="Characteristic, uniform, excluding self-weight")
    cantilever_right_live_kn_m: float = _f(10, "Right cantilever, imposed load", "Cantilevers", "kN/m", _ELASTIC, ge=0, le=5000)
    cantilever_right_tip_kn: float = _f(0, "Right cantilever, dead load at the tip", "Cantilevers", "kN", _ELASTIC, ge=0, le=5000,
                                        description="A parapet or wall at the free end, characteristic")
    include_self_weight: bool = _f(True, "Add self-weight", "Loading")
    unit_weight_kn_m3: float = _f(25, "Unit weight of concrete", "Loading", "kN/m3", ge=20, le=30, description="IS 875 (Part 1)")
    load_factor: float = _f(1.5, "Load factor", "Loading", "", ge=1.0, le=2.0, description="On DL + LL, IS 456 Table 18")

    main_bar_dia_mm: Literal[12, 16, 20, 25, 32] | None = _f(None, "Main bar size", "Reinforcement", "mm", description="Blank lets the engine choose")
    hanger_bar_dia_mm: Literal[10, 12, 16] = _f(12, "Hanger bar size", "Reinforcement", "mm")
    stirrup_dia_mm: Literal[8, 10, 12] = _f(8, "Stirrup size", "Reinforcement", "mm")
    stirrup_legs: Literal[2, 4] = _f(2, "Stirrup legs", "Reinforcement")

    serviceability: Literal["span_depth", "calculated"] = _f(
        "span_depth", "Deflection check", "Serviceability", "", labels=SERVICEABILITY_LABELS,
        description="The span/depth rule is deemed to satisfy Cl. 23.2; or calculate the deflection of every span and cantilever, and the crack widths")
    sustained_live_share: float = _f(0.3, "Sustained part of the imposed load", "Serviceability", "", _CALC, ge=0, le=1,
                                     description="A fraction, for creep: commonly 0.3 for homes and offices, 0.6 for shops and assembly, 0.8 for storage")
    age_at_loading_days: Literal[7, 28, 365] = _f(28, "Age when loaded", "Serviceability", "", _CALC,
                                                  labels={"7": "7 days", "28": "28 days", "365": "1 year"},
                                                  description="Sets the creep coefficient, Cl. 6.2.5.1")
    shrinkage_microstrain: float = _f(svc.SHRINKAGE_STRAIN * 1e6, "Ultimate shrinkage strain", "Serviceability", "x 10^-6", _CALC, ge=0, le=1000,
                                      description="Cl. 6.2.4.1: 300 x 10^-6 (0.0003) without test data")
    cracks_harmful: bool = _f(False, "Cracks harmful: weather, moisture or soil", "Serviceability", "", _CALC,
                              description="Cl. 35.3.2: a crack width of 0.2 mm, not 0.3 mm (severe exposure and above: 0.004 x cover, 0.2 mm at most)")

    @model_validator(mode="after")
    def _consistent(self) -> ContinuousBeamInput:
        if self.section != "rectangular":
            if self.flange_thickness_mm > self.depth_mm - 100:
                raise ValueError("The flange must be at least 100 mm thinner than the overall depth of the beam.")
            if self.flange_width_mm <= self.width_mm:
                raise ValueError("The flange width available must be more than the web width.")
        if self.analysis == "coefficients":
            if self.dead_load_kn_m + self.live_load_kn_m <= 0 and not self.include_self_weight:
                raise ValueError("Enter a dead or imposed load, or include the self-weight.")
            return self
        n = len(self.span_table)
        if self.support_table and len(self.support_table) != n + 1:
            raise ValueError(f"The supports table has {len(self.support_table)} rows: it needs one per support, {n + 1} for {n} spans "
                             "(or none, for every support as wide as the support width).")
        seen: set[int] = set()
        for r in self.section_table:
            if r.span > n:
                raise ValueError(f"The sections table lists span {r.span}, but the beam has {n} spans.")
            if r.span in seen:
                raise ValueError(f"The sections table lists span {r.span} twice.")
            seen.add(r.span)
            if self.section != "rectangular":
                if self.flange_thickness_mm > r.depth_mm - 100:
                    raise ValueError(f"Span {r.span}: the flange must be at least 100 mm thinner than the overall depth of the beam.")
                if self.flange_width_mm <= r.width_mm:
                    raise ValueError(f"Span {r.span}: the flange width available must be more than the web width.")
        for side, proj in (("left", self.cantilever_left_mm), ("right", self.cantilever_right_mm)):
            if 0 < proj < 300:
                raise ValueError(f"The {side} cantilever projects less than 300 mm: enter 0 for none.")
        for k, p in enumerate(self.point_loads, 1):
            if p.span > n:
                raise ValueError(f"Point load {k} is on span {p.span}, but the beam has {n} spans.")
            if p.distance_mm > self.span_table[p.span - 1].clear_span_mm:
                raise ValueError(f"Point load {k} lies beyond the clear span of span {p.span}.")
        if not self.include_self_weight and not any(r.dead_load_kn_m + r.live_load_kn_m > 0 for r in self.span_table) and not any(
                p.dead_kn + p.live_kn > 0 for p in self.point_loads):
            raise ValueError("Enter a load, or include the self-weight.")
        return self


# ----------------------------------------------------------------------------- forces


def design_loads(inp: ContinuousBeamInput) -> tuple[float, float, float]:
    """(self-weight, factored dead, factored imposed) in kN/m."""
    rib = inp.depth_mm - inp.flange_thickness_mm if inp.section != "rectangular" else inp.depth_mm
    w_self = inp.unit_weight_kn_m3 * inp.width_mm * rib * 1e-6 if inp.include_self_weight else 0.0
    g = inp.load_factor
    return w_self, g * (inp.dead_load_kn_m + w_self), g * inp.live_load_kn_m


def span_moment(kind: Literal["end", "interior"], wd: float, wl: float, l_mm: float) -> float:
    """Table 12, kN m: near the middle of the end span, or at the middle of an interior span."""
    cd, cl = tables.TABLE_12["end_span_middle" if kind == "end" else "interior_span_middle"]
    return (cd * wd + cl * wl) * (l_mm / 1000.0) ** 2


def support_moment(kind: Literal["B", "C"], wd: float, wl: float, l1_mm: float, l2_mm: float) -> float:
    """Table 12, kN m, hogging: at the support next to the end support (B) or another interior support (C).

    Where the spans on the two sides differ, the average of the two values (Cl. 22.5.1).
    """
    cd, cl = tables.TABLE_12["support_next_to_end" if kind == "B" else "interior_support"]
    return (cd * wd + cl * wl) * ((l1_mm / 1000.0) ** 2 + (l2_mm / 1000.0) ** 2) / 2.0


def support_shear(kind: str, wd: float, wl: float, l_mm: float) -> float:
    """Table 13, kN: coefficient times the total design load on the span."""
    cd, cl = tables.TABLE_13[kind]
    return (cd * wd + cl * wl) * l_mm / 1000.0


def table_forces(n: int, l_eff: list[float], wd: float, wl: float) -> tuple[list[float], list[float], list[tuple[float, float]]]:
    """Tables 12 and 13 for every span and support of a beam of n spans (effective spans ``l_eff``, mm): (sagging near the middle
    of each span, hogging at each support, the shear at the left and right face of each span), kN m and kN.

    End spans take the end-span coefficients and the supports next to the end supports (B) theirs; the others are interior.
    A support's moment averages the values of the spans on its two sides (Cl. 22.5.1).
    """
    m_span = [span_moment("end" if i in (0, n - 1) else "interior", wd, wl, l_eff[i]) for i in range(n)]
    m_sup = [0.0] + [support_moment("B" if j in (1, n - 1) else "C", wd, wl, l_eff[j - 1], l_eff[j]) for j in range(1, n)] + [0.0]

    def end(i: int, left: bool) -> str:  # the Table 13 position at one end of span i
        far = i == 0 if left else i == n - 1  # at an end support
        if far:
            return "end_support"
        if (i == n - 1) if left else (i == 0):  # an end span, at B
            return "next_to_end_outer"
        if (i == 1) if left else (i == n - 2):  # the span next to an end span, at B
            return "next_to_end_inner"
        return "interior_support"

    shears = [(support_shear(end(i, True), wd, wl, l_eff[i]), support_shear(end(i, False), wd, wl, l_eff[i])) for i in range(n)]
    return m_span, m_sup, shears


def tables_view(inp: ContinuousBeamInput) -> ContinuousBeamInput:
    """The beam of the coefficient method as the per-span pipeline reads it (STR-043): ``spans`` rows of the one clear span and
    loads, every support of the one width, one section, no point loads, cantilevers or redistribution."""
    row = SpanRow(clear_span_mm=inp.clear_span_mm, dead_load_kn_m=inp.dead_load_kn_m, live_load_kn_m=inp.live_load_kn_m)
    return inp.model_copy(update={"span_table": [row] * inp.spans, "support_table": [], "section_table": [], "point_loads": [],
                                  "redistribution_pct": 0.0, "support_moments_at": "centre", "cantilever_left_mm": 0.0,
                                  "cantilever_right_mm": 0.0})


# --------------------------------------------------------------------------- sections


@dataclass(frozen=True)
class SpanSection:
    kind: str  # "end" or "interior"; the elastic method names each span
    bottom: BarGroup
    top: BarGroup  # hangers, or compression steel where the section is doubly reinforced
    d: float
    d_c: float
    ybar: float  # centroid of the bottom bars from the soffit
    clear: float
    gap: float
    l_eff: float
    mu: float  # kN m
    flange: Flange | None
    fl: is456.FlexureDesign
    cap: is456.MomentCapacity


@dataclass(frozen=True)
class SupportSection:
    kind: str  # "B" or "C"; the elastic method numbers each support
    top: BarGroup
    ybar: float  # centroid of the top bars from the top face
    d: float
    clear: float
    gap: float
    mu: float  # kN m, hogging
    compression: BarGroup  # the bottom bars that run into the support
    d_c: float  # their centroid from the soffit
    fl: is456.FlexureDesign
    cap: is456.MomentCapacity


def make_flange(inp: ContinuousBeamInput, l_eff: float) -> Flange | None:
    if inp.section == "rectangular":
        return None
    kind: FlangeKind = "T" if inp.section == "t_beam" else "L"
    l0 = float(inp.l0_mm) if inp.l0_mm else 0.7 * l_eff  # Cl. 23.1.2, note: continuous beams
    bf = is456.effective_flange_width(kind, l0, inp.width_mm, inp.flange_thickness_mm, inp.flange_width_mm, inp.isolated_flange)
    return Flange(kind, inp.flange_thickness_mm, inp.flange_width_mm, l0, bf, True)


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


# ------------------------------------------------------------------------------ design


def design_continuous_beam(inp: ContinuousBeamInput) -> dict[str, Any]:
    from app.modules.structural.domain import continuous_elastic

    return continuous_elastic.design(inp)


def _grp(g: BarGroup) -> dict[str, Any]:
    return {"count": g.count, "dia": g.dia, "layers": list(g.layers), "area": round(g.area, 1), "label": g.label()}


def _span_steps(sheet: CalcSheet, inp: ContinuousBeamInput, sec: SpanSection, label: str, fck: float, fy: float, b: float, as_max: float,
                bw: str) -> None:
    d, fl, kind = sec.d, sec.fl, sec.kind
    sheet.step("Geometry", f"{label}: effective depth to the bottom steel" + (f" ({sec.bottom.layers[0]} + {sec.bottom.layers[1]} bars)"
               if len(sec.bottom.layers) == 2 else ""), "d", "", d, "mm", 1)
    if sec.flange:
        flange_steps(sheet, inp, sec.flange, sec.l_eff, continuous=True)
        flanged_flexure_steps(sheet, sec.flange, fl, sec.mu * 1e6, fck, fy, b, d)
    else:
        sheet.step(f"{REF}, Annex G-1.1(c)", f"{label}: limiting moment of resistance", "M_u,lim = 0.36 f_ck b x_u,max (d - 0.42 x_u,max)",
                   f"x_u,max = {_n(fl.xu_max, 1)}", fl.mu_lim / 1e6, "kN m")
        if fl.doubly:
            sheet.step(f"{REF}, Annex G-1.2", f"{label}: M_u exceeds M_u,lim: compression steel", "A_sc", "", fl.asc_req, "mm2", 0)
            sheet.step(f"{REF}, Annex G-1.2", f"{label}: tension steel", "A_st = A_st1 + A_sc (f_sc - f_cc)/(0.87 f_y)", "", fl.ast_req, "mm2", 0)
        else:
            sheet.step(f"{REF}, Annex G-1.1(b)", f"{label}: tension steel required", "A_st = 0.5 (f_ck/f_y)[1 - sqrt(1 - 4.6 M_u/(f_ck b d^2))] b d",
                       f"M_u = {_n(sec.mu)} kN m", fl.ast_req, "mm2", 0)
    ast_min = is456.min_tension_steel(b, d, fy)
    sheet.step(f"{REF}, Cl. 26.5.1.1(a)", f"{label}: minimum tension steel", f"A_s,min = 0.85 {bw} d / f_y", "", ast_min, "mm2", 0)
    sheet.step("Selected", f"{label}: bottom bars and top bars", "", f"{sec.bottom.label()}; {sec.top.label()}", sec.bottom.area, "mm2", 0)
    sheet.check(f"ast_{kind}", f"{REF}, Annex G", f"{label}: tension steel provided", "A_st,req", max(fl.ast_req, ast_min), "<=", "A_st,prov",
                sec.bottom.area, "mm2", 0)
    if fl.doubly:
        sheet.check(f"asc_{kind}", f"{REF}, Annex G-1.2", f"{label}: compression steel provided", "A_sc,req", fl.asc_req, "<=", "A_sc,prov",
                    sec.top.area, "mm2", 0)
    sheet.check(f"ast_max_{kind}", f"{REF}, Cl. 26.5.1.1(b)", f"{label}: maximum tension steel (0.04 {bw} D)", "A_st,prov", sec.bottom.area, "<=",
                f"0.04 {bw} D", as_max, "mm2", 0)
    sheet.check(f"ductility_{kind}", f"{REF}, Cl. 38.1(f)", f"{label}: under-reinforced as detailed", "x_u", sec.cap.xu, "<=", "x_u,max", fl.xu_max, "mm", 1)
    sheet.check(f"moment_{kind}", f"{REF}, Cl. 38.1", f"{label}: moment of resistance as detailed", "M_u", sec.mu, "<=", "M_u,R", sec.cap.mu / 1e6, "kN m")


def _support_steps(sheet: CalcSheet, sup: SupportSection, label: str, fck: float, fy: float, b: float, as_max: float, bw: str) -> None:
    fl, k = sup.fl, sup.kind.lower()
    sheet.step("Geometry", f"{label}: effective depth to the top steel; bottom bars {sup.compression.label()} at d' from the soffit",
               "d, d'", "", f"{_n(sup.d, 1)}, {_n(sup.d_c, 1)}", "mm")
    sheet.step(f"{REF}, Annex G-1.1(c)", f"{label}: limiting moment of the web", "M_u,lim = 0.36 f_ck b_w x_u,max (d - 0.42 x_u,max)",
               f"x_u,max = {_n(fl.xu_max, 1)}", fl.mu_lim / 1e6, "kN m")
    if fl.doubly:
        sheet.step(f"{REF}, Annex G-1.2", f"{label}: M_u exceeds M_u,lim: the bottom bars act as compression steel", "A_sc,req", "",
                   fl.asc_req, "mm2", 0)
    sheet.step(f"{REF}, Annex G-1.1(b)" if not fl.doubly else f"{REF}, Annex G-1.2", f"{label}: top steel required", "A_st", f"M_u = {_n(sup.mu)} kN m",
               fl.ast_req, "mm2", 0)
    ast_min = is456.min_tension_steel(b, sup.d, fy)
    sheet.step("Selected", f"{label}: top bars", "", sup.top.label(), sup.top.area, "mm2", 0)
    sheet.check(f"ast_{k}", f"{REF}, Annex G", f"{label}: top steel provided", "A_st,req", max(fl.ast_req, ast_min), "<=", "A_st,prov", sup.top.area,
                "mm2", 0)
    if fl.doubly:
        sheet.check(f"asc_{k}", f"{REF}, Annex G-1.2", f"{label}: compression steel (bottom bars)", "A_sc,req", fl.asc_req, "<=", "A_sc,prov",
                    sup.compression.area, "mm2", 0)
    sheet.check(f"ast_max_{k}", f"{REF}, Cl. 26.5.1.1(b)", f"{label}: maximum tension steel (0.04 {bw} D)", "A_st,prov", sup.top.area, "<=",
                f"0.04 {bw} D", as_max, "mm2", 0)
    sheet.check(f"ductility_{k}", f"{REF}, Cl. 38.1(f)", f"{label}: under-reinforced as detailed", "x_u", sup.cap.xu, "<=", "x_u,max", fl.xu_max, "mm", 1)
    sheet.check(f"moment_{k}", f"{REF}, Cl. 38.1", f"{label}: moment of resistance as detailed", "M_u", sup.mu, "<=", "M_u,R", sup.cap.mu / 1e6, "kN m")


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped",
        "stop_message": message, "checks_passed": sum(1 for c in sheet.checks() if c.ok), "checks_total": len(sheet.checks()),
        "max_utilisation": None, "key_results": [], "data": {}, "reinforcement": None, "sheet": sheet.to_dict(),
        "bbs": None, "quantities": None, "drawing": None,
    }


def support_widths(inp: ContinuousBeamInput) -> list[float]:
    """The width of every support of the elastic method, left to right: the supports table, or the one support width for all."""
    if inp.support_table:
        return [r.width_mm for r in inp.support_table]
    return [inp.support_width_mm] * (len(inp.span_table) + 1)


def span_views(inp: ContinuousBeamInput) -> list[ContinuousBeamInput]:
    """The input as each span of the elastic method sees it: the beam's width and depth, or the span's own from the sections table
    (STR-048). Every other field is the beam's."""
    own = {r.span: r for r in inp.section_table}
    out = []
    for i in range(1, len(inp.span_table) + 1):
        r = own.get(i)
        if r is None or (r.width_mm == inp.width_mm and r.depth_mm == inp.depth_mm):
            out.append(inp)
        else:
            out.append(inp.model_copy(update={"width_mm": r.width_mm, "depth_mm": r.depth_mm, "section_table": []}))
    return out

