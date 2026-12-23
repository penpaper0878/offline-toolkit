"""Cantilever or counterfort retaining wall: an RCC stem on a base with a toe and a heel, retaining earth, to IS 456:2000.

The wall is designed for one metre of its length (interpretation 166). Its earth face is vertical and its front face battered,
from the stem's thickness at the top to that at the base. The earth pressure is Rankine's for a level or sloping backfill,
a surcharge on the backfill taken as an equivalent height of soil, q / gamma. The backfill is drained (no water pressure), or
holds a level water table: below it the soil is saturated, its effective pressure from gamma' = gamma_sat - gamma_w, and the
water's full pressure is added; the water stands at the same level in front, but not above the ground there, and lifts the
base, its head varying linearly from the heel's end to the toe's (interpretations 199, 200).

* The stem takes the pressure on its own back face, from the top of the backfill down to the top of the base.
* The stability takes the pressure on the vertical plane through the heel's end, from the backfill's surface down to the
  underside of the base, the soil over the heel moving with the wall (interpretation 167).
* Overturning about the toe (Cl. 20.1): 0.9 times the restoring moment of the dead loads, against 1.2 times the earth's
  overturning moment and 1.4 times the surcharge's. Sliding (Cl. 20.2): friction on 0.9 times the dead loads, at least
  1.4 times the horizontal thrust (interpretation 168). As chosen, 0.9 times the passive thrust of the soil in front adds to
  the friction: on the base's front face, or on a shear key below the stem (interpretation 193).
* The shear key's depth is the least in 50 mm steps that makes the wall safe against sliding at the least base, none where
  friction suffices (interpretation 194); the key is a cantilever down from the base under 1.5 times the passive pressure
  on its front face, with U-bars developed into the base (interpretation 195).
* The pressure under the base, a rigid base in full contact: the resultant within the middle third and the largest pressure
  within the safe bearing pressure, with and without the surcharge's weight on the heel (interpretation 169).
* The stem, the heel and the toe are cantilever slabs, the factored loads 1.5 times the service ones (Table 18):
  * the stem at its base: bending (Annex G-1.1), shear with the slab factor k (Cl. 40.2.1.1); every other bar on the earth
    face stopped where the rest suffice, extended by d or 12 diameters (Cl. 26.2.3.1; interpretation 170);
  * the heel at the stem's back face (bending, top bars; shear at the face) and the toe at its front face (bending, bottom
    bars; one-way shear at d, Cl. 34.2.4.1(a)), each from the factored loads and pressures of both cases (interpretation 171);
  * the bars developed: the stem's into the base with a bend towards the toe, the base's beyond the stem's faces with
    their bends and legs (Cl. 26.2.1, 26.2.2.1(b); interpretation 172).
* The base's thickness is the least in 50 mm steps from 300 mm that passes, the stem's the least at that base, then the
  base's width the least in 50 mm steps, and its toe the one, among those that pass, with the most even pressure.

With counterforts (STR-052; interpretations 207 to 210; ``retaining_wall_counterfort``), the stem is of uniform thickness and
spans along the wall between counterforts behind it, the heel spans between them, and each counterfort is a T-beam cantilevered
from the base with the stem its flange, tied to the stem and the heel. The stability, the pressure under the base, the toe and the
shear key are as above, the counterforts' concrete counted in place of the soil they displace. In the earthquake (STR-066,
interpretation 239) the stem's bands, its bottom and the counterforts take the pressure's increments and their own inertia, and the
heel the earthquake's cases.

A cohesive soil, one or in layers, is designed in the earthquake too (STR-067, interpretation 241): the trial wedge's thrust from its
cohesion holds neither alpha_h nor alpha_v, so the earthquake raises the static pressure with cohesion (Bell's, or Mazindrani and
Ganjali's under a slope) by (C_a - K_a)(sigma'_v + q), as it raises a cohesionless soil's of the same phi; the tension crack is then
shallower, and the least pressure 5 y is raised in the ratio C_a / K_a.

Worked example (the defaults): 4000 mm of earth retained above the ground in front, soil of 18 kN/m3 and phi 30 degrees, a
level backfill with 10 kN/m2 of surcharge, safe bearing pressure 200 kN/m2, mu 0.5, stem 200 mm at the top, M25 and Fe 415.
tests/handcheck/check_retaining_wall.py reproduces the results independently.
"""

from __future__ import annotations

import functools
import math
from dataclasses import dataclass, replace
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.engineering import is456
from app.engineering import is456_slabs as sl
from app.engineering.rebar import bend_radius
from app.engineering.trace import CalcSheet
from app.modules.structural.domain import earthwork as ew
from app.modules.structural.domain import footing as iso
from app.modules.structural.domain.footing import BEND_90_VALUE, BEND_LEG_DIAMETERS, FOOTING_MIN_COVER, PRACTICAL_MIN_SPACING
from app.modules.structural.domain.slab import Bars, spacing_for

_f, _n = iso._f, iso._n

ELEMENT_TYPE = "retaining_wall"
ENGINE_VERSION = "1.11.0"
QUAKE = "IS 1893 (Part 3):2014"
QUAKE_GENERAL = "IS 1893 (Part 1):2016"
CODE_BASIS = ("IS 456:2000", "IS 875 (Part 1):1987", "IS 2502:1963", QUAKE, QUAKE_GENERAL)
REF = is456.CODE
RANKINE = "Rankine's theory"

WALL_BAR_DIAMETERS = (10, 12, 16, 20, 25)
MESH_DIAMETERS = (8, 10, 12)
STEP = 50.0  # thicknesses, widths and lengths in 50 mm steps
MIN_BASE = 300.0  # the thinnest base tried
MAX_THICKNESS = 2000.0
MIN_PROJECTION = 300.0  # the shortest toe or heel
MAX_WIDTH = 15000.0
WIDEN = 0.25  # a thinner base widened up to a quarter more than the least thickness's (interpretation 205)
TOP_CLEAR = 300.0  # curtailed bars that would stop within this of the top run to the top instead
DEAD_FACTOR = 0.9  # Cl. 20.1, 20.2: only 0.9 times the dead load resists
OVERTURNING_DEAD = 1.2  # Cl. 20.1
OVERTURNING_IMPOSED = 1.4
SLIDING = 1.4  # Cl. 20.2
MESH_FRACTION = 0.5  # the front face's vertical bars: half the minimum of Cl. 26.5.2.1 (interpretation 170)
KEY_MIN = 150.0  # the shallowest shear key tried, below the base (interpretation 194)
KEY_MAX = 600.0  # and the deepest the engine chooses; an entered key may be deeper
WATER = 9.81  # kN/m3, the unit weight of fresh water, IS 875 (Part 1)
VERTICAL_FRACTION = 2.0 / 3.0  # IS 1893 (Part 1): the vertical seismic coefficient two-thirds of the horizontal, where not entered
QUAKE_SIGNS = (1, -1)  # the earthquake's two cases: gravity times (1 + alpha_v) and (1 - alpha_v) (interpretation 201)


class RetainingWallInput(BaseModel):
    """Everything the retaining wall engine reads. Lengths in mm, unit weights in kN/m3, pressures in kN/m2, angles in degrees."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("RW1", "Wall mark", "Member", min_length=1, max_length=40)
    length_mm: float = _f(10000, "Length of the panel", "Member", "mm", ge=1000, le=12000,
                          description="Between contraction joints; the schedule and quantities are for one panel")
    wall: Literal["cantilever", "counterfort"] = _f(
        "cantilever", "Type of wall", "Member",
        labels={"cantilever": "Cantilever: the stem and the heel cantilevered", "counterfort": "Counterforts: the stem and the heel spanning between them"},
        description="Counterforts behind the stem, tying it to the heel, suit high walls (interpretations 207 to 210; in the earthquake 239)")
    counterfort_spacing_mm: float = _f(3000, "Greatest spacing of the counterforts", "Member", "mm", show_if={"wall": ["counterfort"]}, ge=1500,
                                       le=6000, description="Centre to centre. The fewest counterforts in a panel at this spacing or less, the "
                                                            "panel's ends 0.41 of a spacing beyond the end ones (interpretation 207)")
    counterfort_thickness_mm: float = _f(300, "Least thickness of a counterfort", "Member", "mm", show_if={"wall": ["counterfort"]}, ge=200, le=1000,
                                         description="Thickened in 50 mm steps until its bars fit and its shear passes")

    retained_height_mm: float = _f(4000, "Retained height h_r", "Earth", "mm", ge=1000, le=8000,
                                   description="From the ground in front to the top of the backfill at the wall")
    soil_unit_weight_kn_m3: float = _f(18, "Unit weight of the soil gamma", "Earth", "kN/m3", ge=14, le=22,
                                       description="Backfill and the soil in front; with layers, the top layer's")
    phi_deg: float = _f(30, "Angle of internal friction phi", "Earth", "deg", ge=20, le=45, description="With layers, the top layer's")
    cohesion_kn_m2: float = _f(0, "Effective cohesion c'", "Earth", "kN/m2", ge=0, le=50,
                               description="With layers, the top layer's; 0 for a cohesionless soil. The pressure is nought down to the "
                                           "tension crack; in the earthquake by interpretation 241")
    backfill_slope_deg: float = _f(0, "Slope of the backfill beta", "Earth", "deg", ge=0, le=40, description="Rising from the top of the wall; less than phi")
    surcharge_kn_m2: float = _f(10, "Surcharge on the backfill q", "Earth", "kN/m2", ge=0, le=100, description="Imposed: traffic, stored material")
    water: Literal["drained", "water_table"] = _f(
        "drained", "Water behind the wall", "Earth",
        labels={"drained": "Drained: weep holes and a filter, no water pressure", "water_table": "A water table behind the wall"},
        description="A water table where the drainage may fail or the ground water is high: its pressure on the wall and the uplift "
                    "under the base are designed for")
    water_table_mm: float = _f(0, "Depth of the water table h_w", "Earth", "mm", show_if={"water": ["water_table"]}, ge=0, le=15000,
                               description="Below the top of the backfill at the wall, level; 0 for water up to the top. In front of "
                                           "the wall at the same level, but not above the ground there")
    saturated_unit_weight_kn_m3: float = _f(20, "Saturated unit weight gamma_sat", "Earth", "kN/m3", show_if={"water": ["water_table"]},
                                            ge=15, le=23, description="The soil below the water table, behind the wall and in front; with "
                                                                      "layers, the top layer's")
    layers: Literal["one", "two", "three"] = _f(
        "one", "Layers of the soil", "Earth", labels={"one": "One soil", "two": "Two layers", "three": "Three layers"},
        description="Layers from the top of the backfill at the wall, parallel to its surface. The deepest goes on below the base and is "
                    "the soil in front and under it; the others end at or above the ground in front")
    layer1_mm: float = _f(2000, "Thickness of the top layer", "Earth", "mm", show_if={"layers": ["two", "three"]}, ge=300, le=8000)
    layer2_mm: float = _f(1000, "Thickness of the second layer", "Earth", "mm", show_if={"layers": ["three"]}, ge=300, le=8000)
    layer2_unit_weight_kn_m3: float = _f(19, "Second layer: unit weight", "Earth", "kN/m3", show_if={"layers": ["two", "three"]}, ge=14, le=22)
    layer2_phi_deg: float = _f(33, "Second layer: angle of internal friction", "Earth", "deg", show_if={"layers": ["two", "three"]}, ge=20, le=45)
    layer2_cohesion_kn_m2: float = _f(0, "Second layer: effective cohesion", "Earth", "kN/m2", show_if={"layers": ["two", "three"]}, ge=0, le=50)
    layer2_saturated_unit_weight_kn_m3: float = _f(20, "Second layer: saturated unit weight", "Earth", "kN/m3",
                                                   show_if={"layers": ["two", "three"], "water": ["water_table"]}, ge=15, le=23)
    layer3_unit_weight_kn_m3: float = _f(20, "Third layer: unit weight", "Earth", "kN/m3", show_if={"layers": ["three"]}, ge=14, le=22)
    layer3_phi_deg: float = _f(36, "Third layer: angle of internal friction", "Earth", "deg", show_if={"layers": ["three"]}, ge=20, le=45)
    layer3_cohesion_kn_m2: float = _f(0, "Third layer: effective cohesion", "Earth", "kN/m2", show_if={"layers": ["three"]}, ge=0, le=50)
    layer3_saturated_unit_weight_kn_m3: float = _f(21, "Third layer: saturated unit weight", "Earth", "kN/m3",
                                                   show_if={"layers": ["three"], "water": ["water_table"]}, ge=15, le=23)

    sbc_kn_m2: float = _f(200, "Safe bearing pressure", "Foundation", "kN/m2", gt=0, le=2000,
                          description="Against the largest pressure under the base, the soil over the toe left out")
    friction: float = _f(0.5, "Coefficient of friction mu", "Foundation", "", ge=0.2, le=0.8, description="Between the base and the soil")
    founding_depth_mm: float | None = _f(None, "Depth of the base D_f", "Foundation", "mm", ge=300, le=5000,
                                         description="Ground in front to the underside of the base. Blank: Rankine's least depth, and not "
                                                     "less than the base's thickness, in 50 mm steps")
    sliding_resistance: Literal["friction", "passive", "key"] = _f(
        "friction", "Resistance to sliding", "Foundation",
        labels={"friction": "Friction on the base alone", "passive": "Friction and the passive pressure in front of the base",
                "key": "Friction and a shear key below the stem"},
        description="The passive pressure of the soil in front counts only where that soil will never be dug away")
    key_depth_mm: float | None = _f(None, "Depth of the shear key", "Foundation", "mm", show_if={"sliding_resistance": ["key"]}, ge=150, le=1000,
                                    description="Below the underside of the base. Blank: the least in 50 mm steps up to 600 mm that makes "
                                                "the wall safe against sliding, none where friction suffices")

    earthquake: Literal["none", "seismic"] = _f(
        "none", "Earthquake", "Earthquake",
        labels={"none": "None: the static case alone", "seismic": "The earthquake's pressure and the wall's inertia (IS 1893 (Part 3))"},
        description="The earthquake's case is checked as well as the static one: Mononobe and Okabe's pressure; below a water table on the "
                    "submerged soil, its water moving with it (interpretation 211); with cohesion, the static pressure raised as a "
                    "cohesionless soil's is (interpretation 241)")
    alpha_h: float = _f(0.1, "Horizontal seismic coefficient alpha_h", "Earthquake", "", show_if={"earthquake": ["seismic"]}, ge=0.01, le=0.5,
                        description="The design coefficient for the wall, from IS 1893 for the site's zone")
    alpha_v: float | None = _f(None, "Vertical seismic coefficient alpha_v", "Earthquake", "", show_if={"earthquake": ["seismic"]}, ge=0, le=0.5,
                               description="Blank: two-thirds of alpha_h (IS 1893 (Part 1)). Both senses are checked")
    bearing_increase_pct: float = _f(0, "Increase in the safe bearing pressure", "Earthquake", "%", show_if={"earthquake": ["seismic"]}, ge=0, le=50,
                                     description="In the earthquake's case, where IS 1893 (Part 1) permits it for the soil and the foundation "
                                                 "(commonly 25 or 50); 0: none")

    pcc_thickness_mm: float = ew.pcc_thickness_field("the base")
    pcc_margin_mm: float = ew.pcc_margin_field("the base")
    working_space_mm: float = ew.working_space_field()
    side_slope: float = ew.side_slope_field()

    stem_top_mm: float = _f(200, "Stem thickness at the top", "Size", "mm", ge=150, le=1000)
    stem_base_mm: float | None = _f(None, "Stem thickness at the base", "Size", "mm", ge=150, le=2000, description="Blank: the least that passes")
    base_thickness_mm: float | None = _f(None, "Base thickness D_b", "Size", "mm", ge=200, le=2000, description="Blank: the least that passes")
    toe_mm: float | None = _f(None, "Toe length", "Size", "mm", ge=300, le=15000, description="From the stem's front face. Blank: by the engine")
    heel_mm: float | None = _f(None, "Heel length", "Size", "mm", ge=300, le=15000, description="From the stem's back face. Blank: by the engine")
    steel_cost_ratio: float = _f(10, "Cost of a tonne of steel in m3 of concrete", "Size", "m3/t", ge=0, le=50,
                                 description="To weigh a thinner, wider base against the thinnest at its least width: the cubic metres of "
                                             "concrete, placed with its formwork, that cost as much as a tonne of steel fixed. From your "
                                             "own rates; 0: the least concrete")

    load_factor: float = _f(1.5, "Load factor", "Loading", "", ge=1.0, le=2.0, description="For design of the concrete, Table 18")
    concrete_unit_weight_kn_m3: float = _f(25, "Unit weight of concrete", "Loading", "kN/m3", ge=20, le=30, description="IS 875 (Part 1)")

    fck: Literal[20, 25, 30, 35, 40] = _f(25, "Concrete grade", "Materials", "N/mm2", labels={str(g): f"M{g}" for g in (20, 25, 30, 35, 40)})
    fy: Literal[250, 415, 500, 550] = _f(415, "Steel", "Materials", "N/mm2", labels={str(g): f"Fe {g}" for g in is456.STEEL_GRADES})
    exposure: Literal["mild", "moderate", "severe", "very_severe", "extreme"] = _f(
        "moderate", "Exposure", "Materials", labels={"mild": "Mild", "moderate": "Moderate", "severe": "Severe", "very_severe": "Very severe", "extreme": "Extreme"})
    clear_cover_mm: float | None = _f(None, "Clear cover", "Materials", "mm", ge=40, le=100, description="Blank: 50 mm or Table 16, whichever is more")
    max_aggregate_mm: float = _f(20, "Aggregate size", "Materials", "mm", ge=10, le=40)
    stem_bar_dia_mm: Literal[10, 12, 16, 20, 25] | None = _f(None, "Stem bars", "Reinforcement", "mm", description="On the earth face. Blank lets the engine choose")
    base_bar_dia_mm: Literal[10, 12, 16, 20, 25] | None = _f(None, "Base bars", "Reinforcement", "mm", description="Top and bottom. Blank lets the engine choose each")

    @model_validator(mode="after")
    def _consistent(self) -> RetainingWallInput:
        if self.backfill_slope_deg >= min(ly.phi for ly in soils(self)):
            raise ValueError("The slope of the backfill must be less than its angle of internal friction"
                             + (", in each layer." if self.layers != "one" else "."))
        if self.water == "water_table" and any(ly.gsat < ly.gamma for ly in soils(self)):
            raise ValueError("The soil's saturated unit weight must not be less than its unit weight above the water table"
                             + (", in each layer." if self.layers != "one" else "."))
        if profiled(self):
            upper = sum(ly.thickness for ly in soils(self)[:-1]) * 1000.0
            if upper > self.retained_height_mm + 1e-6:
                raise ValueError(f"The layers above the deepest are {upper:.0f} mm thick, below the ground in front ({self.retained_height_mm:.0f} "
                                 "mm down): they must end at or above it, the deepest layer being the soil in front and under the base.")
        if self.earthquake == "seismic":
            lys = soils(self)
            for i, ly in enumerate(lys):  # each layer: dry above the water table, submerged below it (interpretations 211, 212)
                where = f" in layer {i + 1}" if len(lys) > 1 else ""
                if self.water == "water_table" and ly.bottom > water_depth(self):
                    if self.backfill_slope_deg + math.degrees(quake_lambda_wet(self, -1, ly)) >= ly.phi - 1e-9:
                        raise ValueError("The backfill's slope and the submerged soil's inclination in the earthquake together reach the "
                                         f"soil's angle of friction{where} (beta + lambda' >= phi, interpretation 211): the backfill would not "
                                         "stand below the water table in the earthquake; flatten it.")
                elif self.backfill_slope_deg + math.degrees(quake_lambda(self, -1)) >= ly.phi - 1e-9:
                    raise ValueError("The backfill's slope and the earthquake's inclination together reach the soil's angle of friction"
                                     f"{where} (beta + lambda >= phi): the backfill would not stand in the earthquake; flatten it.")
        if self.wall == "counterfort":
            if self.stem_base_mm is not None and self.stem_base_mm != self.stem_top_mm:
                raise ValueError("A counterfort wall's stem is of uniform thickness: leave its thickness at the base blank, or enter it equal "
                                 "to the top's.")
            if self.length_mm < 2500:
                raise ValueError("A panel with counterforts needs room for two of them: lengthen the panel to at least 2500 mm.")
        if self.stem_base_mm is not None and self.stem_base_mm < self.stem_top_mm:
            raise ValueError("The stem must be at least as thick at its base as at its top.")
        if (self.toe_mm is None) != (self.heel_mm is None):
            raise ValueError("Enter both the toe and the heel, or leave both blank for the engine to size the base.")
        if self.founding_depth_mm is not None and self.base_thickness_mm is not None and self.founding_depth_mm < self.base_thickness_mm:
            raise ValueError("The base must lie below the ground in front: enter a depth of the base not less than its thickness.")
        return self


# ---------------------------------------------------------------------------------------------------------------- the soil's layers

@dataclass(frozen=True)
class Soil:
    """One level layer of the soil behind the wall, from ``top`` m below the top of the backfill at the wall (interpretation 204)."""

    top: float  # m
    thickness: float  # m, infinite for the deepest
    gamma: float
    phi: float
    c: float
    gsat: float

    @property
    def ka(self) -> float:
        return ka_rankine(self.phi, 0.0)

    @property
    def kp(self) -> float:
        return kp_rankine(self.phi)

    @property
    def bottom(self) -> float:
        return self.top + self.thickness


def soils(inp: RetainingWallInput) -> tuple[Soil, ...]:
    """The layers from the top of the backfill: one soil, or two or three, the deepest going on below the base (interpretation 204)."""
    rows = [(inp.soil_unit_weight_kn_m3, inp.phi_deg, inp.cohesion_kn_m2, inp.saturated_unit_weight_kn_m3)]
    thick = []
    if inp.layers in ("two", "three"):
        rows.append((inp.layer2_unit_weight_kn_m3, inp.layer2_phi_deg, inp.layer2_cohesion_kn_m2, inp.layer2_saturated_unit_weight_kn_m3))
        thick.append(inp.layer1_mm / 1000.0)
    if inp.layers == "three":
        rows.append((inp.layer3_unit_weight_kn_m3, inp.layer3_phi_deg, inp.layer3_cohesion_kn_m2, inp.layer3_saturated_unit_weight_kn_m3))
        thick.append(inp.layer2_mm / 1000.0)
    thick.append(math.inf)
    out, top = [], 0.0
    for (g, phi, c, gsat), t in zip(rows, thick, strict=True):
        out.append(Soil(top, t, g, phi, c, gsat))
        top += t
    return tuple(out)


def profiled(inp: RetainingWallInput) -> bool:
    """Whether the soil is layered or cohesive, its pressure then found layer by layer (interpretation 204)."""
    return inp.layers != "one" or inp.cohesion_kn_m2 > 0


def founding_soil(inp: RetainingWallInput) -> Soil:
    """The deepest layer: the soil in front of the wall and under its base (interpretation 204)."""
    return soils(inp)[-1]


MIN_FLUID = 5.0  # kN/m3: in a cohesive layer the earth's pressure is not less than an equivalent fluid's (interpretation 204)


def _pieces(inp: RetainingWallInput, zw: float, y2: float) -> list[tuple[float, float, float, float, Soil]]:
    """The pieces of 0 to y2 m below the top of a level backfill between the layers' boundaries and the water table zw: (a, b, the
    vertical effective stress at a, its rate, the layer)."""
    cuts = sorted({0.0, y2, *(ly.top for ly in soils(inp) if 0 < ly.top < y2), *((zw,) if 0 < zw < y2 else ())})
    out, sv = [], 0.0
    for a, b in zip(cuts, cuts[1:], strict=False):
        ly = next(x for x in reversed(soils(inp)) if x.top <= a + 1e-12)
        g = ly.gamma if a < zw - 1e-12 else ly.gsat - WATER
        out.append((a, b, sv, g, ly))
        sv += g * (b - a)
    return out


def _clipped(p_a: float, p_b: float, a: float, b: float, y0: float) -> tuple[float, float]:
    """(integral of max(p, 0) dy, integral of max(p, 0) (y - y0) dy) over a to b for p linear from p_a to p_b."""
    if p_a <= 0 and p_b <= 0:
        return 0.0, 0.0
    if p_a < 0 or p_b < 0:
        y = a + (b - a) * p_a / (p_a - p_b)
        a, p_a, b, p_b = (y, 0.0, b, p_b) if p_a < 0 else (a, p_a, y, 0.0)
    f = (p_a + p_b) / 2.0 * (b - a)
    if f <= 0:
        return 0.0, 0.0
    return f, f * (a + (b - a) * (p_a + 2.0 * p_b) / (3.0 * (p_a + p_b)) - y0)


def active_sloping(phi_deg: float, c: float, beta_deg: float, sv: float) -> float:
    """Rankine's active pressure of a soil with cohesion c' under a backfill sloping at beta, on a vertical plane and parallel to the
    slope, for the vertical stress sv, kN/m2 (Mazindrani and Ganjali's form, as commonly published; interpretation 212):
    cos beta / cos^2 phi (2 sv cos^2 beta + 2 c' cos phi sin phi - sqrt(4 sv^2 cos^2 beta (cos^2 beta - cos^2 phi) + 4 c'^2 cos^2 phi
    + 8 c' sv cos^2 beta sin phi cos phi)) - sv cos beta. With beta = 0 it is Bell's K_a sv - 2 c' sqrt(K_a); with c' = 0, Rankine's
    K_a sv for the slope. Negative above the tension crack, whose sv = 2 c' / sqrt(K_a) whatever the slope."""
    b, f = math.radians(beta_deg), math.radians(phi_deg)
    cb, cf, sf = math.cos(b), math.cos(f), math.sin(f)
    root = math.sqrt(4.0 * sv * sv * cb * cb * (cb * cb - cf * cf) + 4.0 * c * c * cf * cf + 8.0 * c * sv * cb * cb * sf * cf)
    return cb / (cf * cf) * (2.0 * sv * cb * cb + 2.0 * c * cf * sf - root) - sv * cb


def curved(inp: RetainingWallInput, ly: Soil) -> bool:
    """Whether the layer's pressure is curved in depth: a cohesive soil under a sloping backfill (interpretation 212)."""
    return ly.c > 0 and inp.backfill_slope_deg > 0


def active_at(inp: RetainingWallInput, ly: Soil, sv: float, y: float, q: float) -> float:
    """The earth's active pressure on a vertical plane y m below the top of the backfill, parallel to its surface (horizontal for a level
    backfill), kN/m2 (interpretations 204, 212): Rankine's K_a (sigma'_v + q) for the slope; with cohesion, Bell's K_a (sigma'_v + q) -
    2 c' sqrt(K_a) for a level backfill and Mazindrani and Ganjali's under a slope; not less than nought (the tension crack), and in a
    cohesive layer not less than an equivalent fluid's 5 y."""
    if curved(inp, ly):
        p = active_sloping(ly.phi, ly.c, inp.backfill_slope_deg, sv + q)
    else:
        ka = ka_rankine(ly.phi, inp.backfill_slope_deg)
        p = ka * (sv + q) - 2.0 * ly.c * math.sqrt(ka)
    return max(p, MIN_FLUID * y) if ly.c > 0 else max(p, 0.0)


def floor_parts(ly: Soil, beta_deg: float, s0: float, g: float, a: float, b: float, k: float = 0.0, fl: float | None = None
                ) -> list[tuple[float, float]]:
    """The parts of a to b where a cohesive layer's pressure under a slope, raised by k s in the earthquake (interpretation 241), exceeds
    the least pressure fl y, the vertical stress s = s0 + g y: p + k s - fl y is convex in y, so it is positive outside its two roots at
    most. The roots in closed form: p + k s = fl y squares to a quadratic, sqrt(Q(s)) = L(y), its roots kept where L >= 0
    (interpretation 212). The least pressure 5 y unless fl is given."""
    fl = MIN_FLUID if fl is None else fl
    bb, f = math.radians(beta_deg), math.radians(ly.phi)
    cb, cf, sf, c = math.cos(bb), math.cos(f), math.sin(f), ly.c
    q2, q1, q0 = 4.0 * cb * cb * (cb * cb - cf * cf), 8.0 * c * cb * cb * sf * cf, 4.0 * c * c * cf * cf
    l1, l0, ly_ = 2.0 * cb * cb - cf * cf + k * cf * cf / cb, 2.0 * c * cf * sf, -fl * cf * cf / cb
    qa, qb, qc = q2 * g * g, (2.0 * q2 * s0 + q1) * g, q2 * s0 * s0 + q1 * s0 + q0
    la, lb = l1 * g + ly_, l1 * s0 + l0
    A, B, C = qa - la * la, qb - 2.0 * la * lb, qc - lb * lb
    roots: list[float] = []
    if abs(A) > 1e-12 * max(abs(B), abs(C), 1.0):
        disc = B * B - 4.0 * A * C
        if disc >= 0.0:
            r = math.sqrt(disc)
            roots = [(-B - r) / (2.0 * A), (-B + r) / (2.0 * A)]
    elif abs(B) > 1e-300:
        roots = [-C / B]
    cuts = sorted({a, b, *(y for y in roots if a < y < b and la * y + lb >= 0.0)})

    def over(y: float) -> float:
        return active_sloping(ly.phi, c, beta_deg, s0 + g * y) + k * (s0 + g * y) - fl * y
    return [(u, v) for u, v in zip(cuts, cuts[1:], strict=False) if over((u + v) / 2.0) > 0.0]


def curved_integrals(ly: Soil, beta_deg: float, s0: float, g: float, u: float, v: float, y0: float, k: float = 0.0,
                     fl: float | None = None) -> tuple[float, float]:
    """(the integral of p + k s - fl y dy, of (p + k s - fl y)(y - y0) dy) over u to v for a cohesive layer's pressure under a slope,
    raised by k s in the earthquake (interpretation 241), the vertical stress s = s0 + g y, in closed form: p = K1 s + K0 - K2 sqrt(Q(s)),
    Q = A s^2 + B s + C, with the integrals of sqrt(Q) and s sqrt(Q) as commonly tabulated (interpretation 212). The least pressure 5 y
    unless fl is given."""
    fl = MIN_FLUID if fl is None else fl
    bb, f = math.radians(beta_deg), math.radians(ly.phi)
    cb, cf, sf, c = math.cos(bb), math.cos(f), math.sin(f), ly.c
    k1, k0, k2 = 2.0 * cb ** 3 / (cf * cf) - cb + k, 2.0 * c * cb * sf / cf, cb / (cf * cf)
    A, B, C = 4.0 * cb * cb * (cb * cb - cf * cf), 8.0 * c * cb * cb * sf * cf, 4.0 * c * c * cf * cf
    ra = math.sqrt(A)

    def f1(x: float) -> float:  # the integral of sqrt(Q) ds
        rq = math.sqrt(A * x * x + B * x + C)
        return (2.0 * A * x + B) * rq / (4.0 * A) + (4.0 * A * C - B * B) / (8.0 * A * ra) * math.log(2.0 * A * x + B + 2.0 * ra * rq)

    def f2(x: float) -> float:  # the integral of s sqrt(Q) ds
        return (A * x * x + B * x + C) ** 1.5 / (3.0 * A) - B / (2.0 * A) * f1(x)
    su, sv_ = s0 + g * u, s0 + g * v
    i1 = (f1(sv_) - f1(su)) / g  # the integral of sqrt(Q) dy
    i2 = (f2(sv_) - f2(su)) / (g * g) - (s0 / g + y0) * i1  # of sqrt(Q) (y - y0) dy
    lin = k1 * g - fl  # p + k s - fl y = lin y + (k1 s0 + k0) - k2 sqrt(Q)
    c0 = k1 * s0 + k0
    p1 = lin * (v * v - u * u) / 2.0 + c0 * (v - u)
    p2 = lin * ((v ** 3 - u ** 3) / 3.0 - y0 * (v * v - u * u) / 2.0) + c0 * ((v * v - u * u) / 2.0 - y0 * (v - u))
    return p1 - k2 * i1, p2 - k2 * i2


def quake_raise(inp: RetainingWallInput, ly: Soil, sign: int, wet: bool) -> tuple[float, float]:
    """(k, the floor's ratio) of a layer in an earthquake's case: its pressure raised by k (sigma'_v + q), k = C_a - K_a (C_a' - K_a below
    the water table), as a cohesionless layer's of the same phi is, the cohesion's share of a trial wedge's thrust holding neither alpha_h
    nor alpha_v; and the least pressure 5 y raised in the ratio C_a / K_a (interpretation 241). (0, 1) in the static case."""
    if not sign:
        return 0.0, 1.0
    ca, cw = quake_coefficients(inp, sign, ly)
    c, ka = (cw if wet else ca), ka_rankine(ly.phi, inp.backfill_slope_deg)
    return c - ka, c / ka


def earth(inp: RetainingWallInput, zw: float, y2: float, y0: float, q: float, sign: int = 0) -> tuple[float, float]:
    """(the integral of the earth's active pressure dy, of it times (y - y0) dy) over 0 to y2 m below the top of a layered or cohesive
    backfill, with the surcharge q, the pressure parallel to the backfill's surface (interpretations 204, 212); in an earthquake's case
    (sign +1 or -1) each layer's pressure raised by (C_a - K_a)(sigma'_v + q) and its least pressure by C_a / K_a (interpretation 241).
    Exact: the pressure is linear on each piece but for the tension crack and the least pressure, each a single crossing found in closed
    form; under a slope a cohesive layer's curved pressure is integrated in closed form between its crossings with the least pressure."""
    beta = inp.backfill_slope_deg
    f = mo = 0.0
    for a, b, sv, g, ly in _pieces(inp, zw, y2):
        k, ratio = quake_raise(inp, ly, sign, a >= zw - 1e-12)
        fl = MIN_FLUID * ratio
        if curved(inp, ly):  # max(p, fl y) = fl y + (p - fl y)+, p - fl y convex in y
            s0 = sv - g * a + q
            f += fl * (b * b - a * a) / 2.0
            mo += fl * ((b ** 3 - a ** 3) / 3.0 - y0 * (b * b - a * a) / 2.0)
            for u, v in floor_parts(ly, beta, s0, g, a, b, k, fl):
                fi, mi = curved_integrals(ly, beta, s0, g, u, v, y0, k, fl)
                f, mo = f + fi, mo + mi
            continue
        kr = ka_rankine(ly.phi, beta)
        rc, ka = 2.0 * ly.c * math.sqrt(kr), kr + k  # Bell's term on the static K_a; the earthquake raises the coefficient alone
        p_a, p_b = ka * (sv + q) - rc, ka * (sv + g * (b - a) + q) - rc
        if ly.c > 0:  # max(p, fl y): the part above the floor, plus the floor's own
            fa, fb = fl * a, fl * b
            f1, m1 = _clipped(p_a - fa, p_b - fb, a, b, y0)
            f2, m2 = _clipped(fa, fb, a, b, y0)
            f, mo = f + f1 + f2, mo + m1 + m2
        else:
            f1, m1 = _clipped(p_a, p_b, a, b, y0)
            f, mo = f + f1, mo + m1
    return f, mo


def tension_crack(inp: RetainingWallInput, q: float, sign: int = 0) -> float:
    """The depth of the tension crack, m below the top of the backfill: the least depth below which the Rankine and Bell pressure is
    positive, within the layers down to 30 m; nought where it is positive from the top. Under a slope the crack is where the vertical
    stress is the same, 2 c' / sqrt(K_a) (interpretation 212), so the same depth. In an earthquake's case (sign +1 or -1) the pressure
    raised by (C_a - K_a)(sigma'_v + q) (interpretation 241): shallower, and under a slope where the raised curved pressure meets nought."""
    zw, beta = water_depth(inp), inp.backfill_slope_deg
    for a, b, sv, g, ly in _pieces(inp, zw, 30.0):
        if sign:
            k = quake_raise(inp, ly, sign, a >= zw - 1e-12)[0]
            if curved(inp, ly):
                parts = floor_parts(ly, beta, sv - g * a + q, g, a, b, k, 0.0)
                if parts:
                    return parts[0][0]
                continue
            ka, rc = ka_rankine(ly.phi, beta) + k, 2.0 * ly.c * math.sqrt(ly.ka)
            p_a, p_b = ka * (sv + q) - rc, ka * (sv + g * (b - a) + q) - rc
            if p_a > 0:
                return a
            if p_b > 0:
                return a + (b - a) * (-p_a) / (p_b - p_a)
            continue
        ka, rc = ly.ka, 2.0 * ly.c * math.sqrt(ly.ka)
        p_a, p_b = ka * (sv + q) - rc, ka * (sv + g * (b - a) + q) - rc
        if p_a > 0:
            return a
        if p_b > 0:
            return a + (b - a) * (-p_a) / (p_b - p_a)
    return 30.0


CURVE_POINTS = 8  # the parts of a curved pressure's piece drawn and listed


def pressure_points(inp: RetainingWallInput, y2: float, q: float, zw: float | None = None) -> list[tuple[float, float]]:
    """The earth's active pressure at the ends of each piece of 0 to y2 m (the layers' boundaries and the water table zw below the
    surface, the wall's unless given) and where it meets nought or the least pressure within one, (y m, kN/m2), the pressure just above
    and just below a boundary both listed where they differ (interpretation 204); where a curved pressure exceeds the least, also at seven
    points dividing that part in eight (interpretation 212)."""
    zw = water_depth(inp) if zw is None else zw
    beta = inp.backfill_slope_deg
    out: list[tuple[float, float]] = []
    for a, b, sv, g, ly in _pieces(inp, zw, y2):
        fl = MIN_FLUID if ly.c > 0 else 0.0
        if curved(inp, ly):
            parts = floor_parts(ly, beta, sv - g * a + q, g, a, b)
            ends = sorted({a, b, *(x for u, v in parts for x in (u, v))})
            ys = sorted({*ends, *(u + (v - u) * i / CURVE_POINTS for u, v in parts for i in range(1, CURVE_POINTS))})
        else:
            ka = ka_rankine(ly.phi, beta)
            rc = 2.0 * ly.c * math.sqrt(ka)
            ga = ka * (sv + q) - rc - fl * a
            gb = ka * (sv + g * (b - a) + q) - rc - fl * b
            ys = [a, *([a + (b - a) * ga / (ga - gb)] if ga * gb < 0 else []), b]
        for y in ys:
            pt = (y, active_at(inp, ly, sv + g * (y - a), y, q))
            if not out or abs(out[-1][0] - pt[0]) > 1e-12 or abs(out[-1][1] - pt[1]) > 1e-9:
                out.append(pt)
    return out


def soil_weight(inp: RetainingWallInput, h: float) -> float:
    """The weight of a column of soil 1 m2 in plan and h m high from the top of a level backfill, kN: each layer's gamma, and gamma_sat
    below the water table."""
    return sum((g + (WATER if a >= water_depth(inp) - 1e-12 else 0.0)) * (b - a) for a, b, _, g, _ in _pieces(inp, water_depth(inp), h))


def column(inp: RetainingWallInput, h: float, zw: float) -> tuple[float, float]:
    """(the weight, kN, and its moment about the foot, kN m) of a column of soil 1 m2 in plan and h m high from the backfill's surface,
    the layers parallel to the surface and the water table zw below it: each layer's gamma, and gamma_sat below the water table."""
    w = m = 0.0
    for a, b, _, g, _ in _pieces(inp, zw, h):
        wi = (g + (WATER if a >= zw - 1e-12 else 0.0)) * (b - a)
        w, m = w + wi, m + wi * (h - (a + b) / 2.0)
    return w, m


def soil_columns(inp: RetainingWallInput, h: float, Lh: float, rise: float) -> tuple[float, float, float]:
    """(the weight of the soil over the heel up to the backfill's surface, kN per metre, its centroid's distance from the stem's back
    face and its height above the base's top, m) for a layered or cohesive soil, by columns across the heel (interpretation 212): at u
    from the stem the column is h + s high, s = u tan beta, its layers parallel to the surface and the level water table z_w + s below
    it. The weight and moments are piecewise polynomial in s, so Simpson's rule between their kinks is exact."""
    zw = water_depth(inp)
    if rise <= 0.0 or Lh <= 0.0:
        w, m = column(inp, h, zw)
        return Lh * w, Lh / 2.0, m / w if w > 0 else h / 2.0
    tops = [ly.top for ly in soils(inp)[1:]]
    kinks = sorted({0.0, rise, *(x for t in tops for x in (t - h, t - zw) if 0.0 < x < rise)})
    k = Lh / rise  # du = k ds

    def parts(s: float) -> tuple[float, float, float]:
        w, m = column(inp, h + s, zw + s)
        return w, w * s * k, m  # the weight, its moment about the stem's back face (u = k s), about the base's top

    W = X = Y = 0.0
    for a, b in zip(kinks, kinks[1:], strict=False):
        pa, pm, pb = parts(a), parts((a + b) / 2.0), parts(b)
        W, X, Y = (W + k * (b - a) * (pa[0] + 4.0 * pm[0] + pb[0]) / 6.0, X + k * (b - a) * (pa[1] + 4.0 * pm[1] + pb[1]) / 6.0,
                   Y + k * (b - a) * (pa[2] + 4.0 * pm[2] + pb[2]) / 6.0)
    return W, X / W, Y / W


# ---------------------------------------------------------------------------------------------------------------- earth pressure

def quake_alpha_v(inp: RetainingWallInput) -> float:
    """The vertical seismic coefficient: as entered, else two-thirds of the horizontal (IS 1893 (Part 1), interpretation 201)."""
    return float(inp.alpha_v) if inp.alpha_v is not None else VERTICAL_FRACTION * inp.alpha_h


def quake_lambda(inp: RetainingWallInput, sign: int) -> float:
    """The seismic inclination lambda = atan(alpha_h / (1 + sign alpha_v)), radians (IS 1893 (Part 3), interpretation 201)."""
    return math.atan(inp.alpha_h / (1.0 + sign * quake_alpha_v(inp)))


def quake_wet_ratio(inp: RetainingWallInput, ly: Soil | None = None) -> float:
    """gamma_sat / gamma': below the water table the soil's water moves with it, so the wedge's inertia is that of its saturated weight
    while its weight in the force polygon is the buoyant one (IS 1893 (Part 3), as commonly published; interpretation 211). Of the layer
    given, else of the one soil (the top layer)."""
    ly = ly if ly is not None else soils(inp)[0]
    return ly.gsat / (ly.gsat - WATER)


def quake_lambda_wet(inp: RetainingWallInput, sign: int, ly: Soil | None = None) -> float:
    """The submerged soil's seismic inclination lambda' = atan(gamma_sat / gamma' alpha_h / (1 + sign alpha_v)), radians
    (interpretation 211)."""
    return math.atan(quake_wet_ratio(inp, ly) * inp.alpha_h / (1.0 + sign * quake_alpha_v(inp)))


def ca_wet(inp: RetainingWallInput, sign: int, ly: Soil | None = None) -> float:
    """Mononobe and Okabe's C_a' below the water table: the same form with lambda' (interpretation 211); of the layer given (interpretation
    212), else of the one soil."""
    ly = ly if ly is not None else soils(inp)[0]
    return ca_quake(ly.phi, inp.backfill_slope_deg, quake_wet_ratio(inp, ly) * inp.alpha_h, sign * quake_alpha_v(inp))


def cp_wet(inp: RetainingWallInput, sign: int) -> float:
    """Mononobe and Okabe's C_p' below the water in front: the same form with lambda' (interpretation 211), of the soil in front."""
    front = founding_soil(inp)
    return cp_quake(front.phi, quake_wet_ratio(inp, front) * inp.alpha_h, sign * quake_alpha_v(inp))


def cp_dry(inp: RetainingWallInput, sign: int) -> float:
    """Mononobe and Okabe's C_p of the soil in front, the deepest layer (interpretations 201, 212)."""
    return cp_quake(founding_soil(inp).phi, inp.alpha_h, sign * quake_alpha_v(inp))


def quake_coefficients(inp: RetainingWallInput, sign: int, ly: Soil | None = None) -> tuple[float, float]:
    """(C_a above the water table, C_a' below it) of an earthquake's case; C_a' = C_a for a drained backfill. Of the layer given, each
    layer on its own (interpretation 212), else of the one soil."""
    ly = ly if ly is not None else soils(inp)[0]
    ca = ca_quake(ly.phi, inp.backfill_slope_deg, inp.alpha_h, sign * quake_alpha_v(inp))
    return ca, ca_wet(inp, sign, ly) if inp.water == "water_table" else ca


@functools.lru_cache(maxsize=256)
def ca_quake(phi_deg: float, beta_deg: float, ah: float, av: float) -> float:
    """Mononobe and Okabe's coefficient of active pressure, (1 + av) included, av signed (IS 1893 (Part 3), as commonly published): on a
    vertical plane, the backfill sloping at beta and the wall's friction delta = beta, as Rankine's thrust is inclined (interpretation 201).
    With ah = av = 0 it is Rankine's K_a."""
    lam = math.atan(ah / (1.0 + av))
    p, b = math.radians(phi_deg), math.radians(beta_deg)
    root = math.sqrt(max(math.sin(p + b) * math.sin(p - b - lam), 0.0) / (math.cos(b) * math.cos(b + lam)))
    return (1.0 + av) * math.cos(p - lam) ** 2 / (math.cos(lam) * math.cos(b + lam) * (1.0 + root) ** 2)


@functools.lru_cache(maxsize=256)
def cp_quake(phi_deg: float, ah: float, av: float) -> float:
    """Mononobe and Okabe's coefficient of passive pressure, (1 + av) included, for level ground on a vertical face without friction
    (IS 1893 (Part 3), as commonly published; interpretation 201). With ah = av = 0 it is Rankine's K_p."""
    lam = math.atan(ah / (1.0 + av))
    p = math.radians(phi_deg)
    root = math.sqrt(max(math.sin(p) * math.sin(p - lam), 0.0) / math.cos(lam))
    return (1.0 + av) * math.cos(p - lam) ** 2 / (math.cos(lam) ** 2 * (1.0 - root) ** 2)


def quake_dk(inp: RetainingWallInput, ka: float) -> float:
    """The stem's dynamic increment of the coefficient, the larger of the two senses of alpha_v: C_a - K_a, nought without an earthquake."""
    if inp.earthquake != "seismic":
        return 0.0
    av = quake_alpha_v(inp)
    if profiled(inp):  # the largest of the layers' (interpretation 212)
        return max(max(max(ca_quake(ly.phi, inp.backfill_slope_deg, inp.alpha_h, s * av) for s in QUAKE_SIGNS)
                       - ka_rankine(ly.phi, inp.backfill_slope_deg), 0.0) for ly in soils(inp))
    return max(max(ca_quake(inp.phi_deg, inp.backfill_slope_deg, inp.alpha_h, s * av) for s in QUAKE_SIGNS) - ka, 0.0)


def ka_rankine(phi_deg: float, beta_deg: float) -> float:
    """Rankine's coefficient of active pressure for a backfill sloping at beta, on a vertical plane, parallel to the slope."""
    cb, cp = math.cos(math.radians(beta_deg)), math.cos(math.radians(phi_deg))
    root = math.sqrt(max(cb * cb - cp * cp, 0.0))
    return cb * (cb - root) / (cb + root)


def kp_rankine(phi_deg: float) -> float:
    """Rankine's coefficient of passive pressure for level ground on a vertical plane, (1 + sin phi) / (1 - sin phi)."""
    s = math.sin(math.radians(phi_deg))
    return (1.0 + s) / (1.0 - s)


def rankine_depth(sbc: float, gamma: float, phi_deg: float) -> float:
    """Rankine's least depth of a foundation, (q / gamma) ((1 - sin phi) / (1 + sin phi))^2, in mm."""
    s = math.sin(math.radians(phi_deg))
    return sbc / gamma * ((1.0 - s) / (1.0 + s)) ** 2 * 1000.0


def ceil_step(x: float) -> float:
    return math.ceil(x / STEP - 1e-9) * STEP


@dataclass(frozen=True)
class Geometry:
    """The wall's section, mm. x runs from the toe's end to the heel's; the earth face of the stem is vertical."""

    hr: float  # retained height above the ground in front
    df: float  # the ground in front to the underside of the base
    db: float  # base thickness
    tt: float  # stem at the top
    tb: float  # stem at the base
    toe: float
    heel: float
    beta: float  # degrees
    key: float = 0.0  # the shear key's depth below the base, nought for none
    cf_s: float = 0.0  # counterforts: their spacing centre to centre, nought for a cantilever wall (interpretation 207)
    cf_t: float = 0.0  # and their thickness

    @property
    def H(self) -> float:  # the underside of the base to the backfill at the wall
        return self.hr + self.df

    @property
    def h(self) -> float:  # the stem above the base
        return self.H - self.db

    @property
    def B(self) -> float:
        return self.toe + self.tb + self.heel

    @property
    def rise(self) -> float:  # the backfill's rise over the heel
        return self.heel * math.tan(math.radians(self.beta))

    @property
    def hv(self) -> float:  # the height of the vertical plane through the heel's end
        return self.H + self.rise

    def t(self, z: float) -> float:
        """The stem's thickness z mm below its top."""
        return self.tt + (self.tb - self.tt) * z / self.h


def cf_fields(inp: RetainingWallInput) -> tuple[float, float]:
    """(spacing, least thickness) of the counterforts, mm; nought for a cantilever wall (interpretation 207)."""
    if inp.wall != "counterfort":
        return 0.0, 0.0
    from app.modules.structural.domain import retaining_wall_counterfort as cfw

    return cfw.panel(inp).s, float(inp.counterfort_thickness_mm)


# ---------------------------------------------------------------------------------------------------------------- the water table

def water_depth(inp: RetainingWallInput) -> float:
    """The water table's depth below the top of the backfill at the wall, m; infinite for a drained backfill."""
    return inp.water_table_mm / 1000.0 if inp.water == "water_table" else math.inf


def submerged(inp: RetainingWallInput) -> float:
    """The soil's unit weight below the water table for its effective stress, gamma' = gamma_sat - gamma_w, kN/m3 (interpretation 199)."""
    return inp.saturated_unit_weight_kn_m3 - WATER


def overburden(inp: RetainingWallInput, zw: float, y1: float, y2: float, y0: float, soil: Soil | None = None) -> tuple[float, float]:
    """(the integral of sigma'_v dy, the integral of sigma'_v (y - y0) dy) over y1 to y2 m below a surface, the vertical effective
    stress sigma'_v = gamma y down to the water table zw m below it and gamma zw + gamma' (y - zw) beyond (interpretation 199): of the
    soil given (the soil in front, interpretation 204), else of the one soil."""
    g, gw = (soil.gamma, soil.gsat - WATER) if soil is not None else (inp.soil_unit_weight_kn_m3, submerged(inp))
    f = mo = 0.0
    for a, b, c0, c1 in ((y1, min(y2, zw), 0.0, g), (max(y1, zw), y2, (g - gw) * zw if math.isfinite(zw) else 0.0, gw)):
        if b > a:
            fi = c0 * (b - a) + c1 * (b * b - a * a) / 2.0
            f += fi
            mo += c0 * (b * b - a * a) / 2.0 + c1 * (b ** 3 - a ** 3) / 3.0 - y0 * fi
    return f, mo


def heads(inp: RetainingWallInput, geo: Geometry) -> tuple[float, float]:
    """(the head of water over the base's underside at the toe's end, at the heel's end), m (interpretation 200): the level water table
    behind, and in front the same level but not above the ground there."""
    hu = max(geo.H / 1000.0 - water_depth(inp), 0.0)
    return min(hu, geo.df / 1000.0), hu


def front_water(inp: RetainingWallInput) -> float:
    """The water table's depth below the ground in front, m: level with that behind, and at the ground where that is lower."""
    return max(water_depth(inp) - inp.retained_height_mm / 1000.0, 0.0)


def passive(inp: RetainingWallInput, geo: Geometry, sign: int = 0) -> float:
    """The passive thrust of the soil in front counted against sliding, kN per metre (interpretation 193): K_p times the vertical
    effective stress below the ground in front (gamma' below the water table, interpretation 200), on the base's front face or on the
    shear key's below the base; nought with friction alone. The soil in front is the deepest layer, its cohesion left out
    (interpretation 204). In the earthquake's case (sign +1 or -1), Mononobe and Okabe's C_p in place of K_p (interpretation 201), and
    C_p' below the water in front (interpretation 211)."""
    if inp.sliding_resistance == "friction":
        return 0.0
    front = founding_soil(inp)
    kd = kw = front.kp
    if sign:
        kd = cp_dry(inp, sign)
        kw = cp_wet(inp, sign) if inp.water == "water_table" else kd
    m = 1e-3
    df, db, a = geo.df * m, geo.db * m, geo.key * m
    y1, y2 = (df - db, df) if inp.sliding_resistance == "passive" else (df, df + a)
    zf = front_water(inp)
    return kd * overburden(inp, zf, y1, min(y2, zf), 0.0, front)[0] + kw * overburden(inp, zf, max(y1, zf), y2, 0.0, front)[0]


def layer_increments(inp: RetainingWallInput, zw: float, y2: float, sign: int) -> tuple[float, float, float, float]:
    """(the soil's thrust, the surcharge's, the soil's increment over the static, the surcharge's) in an earthquake's case over 0 to y2 m
    below the top of a layered backfill, the water table zw below it, parallel to the surface: each cohesionless layer's C_a on its
    effective stress, C_a' below the water table, the static on its K_a for the slope (interpretation 212); with cohesion in any layer,
    the earthquake's pressure of interpretation 241 integrated, the surcharge's share the thrust with it less that without, less the
    static; the increments not less than nought."""
    q, beta = inp.surcharge_kn_m2, inp.backfill_slope_deg
    if any(ly.c > 0 for ly in soils(inp)):  # with cohesion: the earthquake's pressure integrated, less the static (interpretation 241)
        e0, e1 = earth(inp, zw, y2, y2, 0.0, sign)[0], earth(inp, zw, y2, y2, q, sign)[0]
        s0, s1 = earth(inp, zw, y2, y2, 0.0)[0], earth(inp, zw, y2, y2, q)[0]
        return e0, e1 - e0, max(e0 - s0, 0.0), max(e1 - e0 - (s1 - s0), 0.0)
    ps = pq = dps = dpq = 0.0
    for a, b, sv, g, ly in _pieces(inp, zw, y2):
        ca, cw = quake_coefficients(inp, sign, ly)
        c = cw if a >= zw - 1e-12 else ca
        ka = ka_rankine(ly.phi, beta)
        fs = sv * (b - a) + g * (b - a) ** 2 / 2.0
        ps, pq = ps + c * fs, pq + c * q * (b - a)
        dps, dpq = dps + (c - ka) * fs, dpq + (c - ka) * q * (b - a)
    return ps, pq, max(dps, 0.0), max(dpq, 0.0)


def stem_increments(inp: RetainingWallInput, ka: float, h: float) -> tuple[tuple[float, float], ...]:
    """(the soil's, the surcharge's) dynamic increment on the stem h m high, kN per metre before cos beta, in each of the earthquake's
    cases: C_a on the effective stress above the water table and C_a' below it, less the static K_a, not less than nought
    (interpretations 203, 211). For a drained backfill (C_a - K_a) gamma h^2/2 and (C_a - K_a) q h."""
    zw, q = water_depth(inp), inp.surcharge_kn_m2
    if profiled(inp):
        return tuple(layer_increments(inp, zw, h, sign)[2:] for sign in QUAKE_SIGNS)
    f, hd = overburden(inp, zw, 0.0, h, 0.0)[0], min(h, zw)
    fd = overburden(inp, zw, 0.0, hd, 0.0)[0]
    out = []
    for sign in QUAKE_SIGNS:
        ca, cw = quake_coefficients(inp, sign)
        out.append((max(ca * fd + cw * (f - fd) - ka * f, 0.0), max(q * (ca * hd + cw * (h - hd) - ka * h), 0.0)))
    return tuple(out)


def _stem_quake(inp: RetainingWallInput, ka: float, z: float, geo: Geometry | None) -> tuple[float, float]:
    """(moment, shear) in the stem z mm below its top from the earthquake, kN m and kN per metre (interpretations 203, 211): the soil's
    dynamic increment dP_s spread evenly over the stem's height h, the surcharge's dP_q as a triangle from 2 dP_q / h at the top to
    nought at the base, both times cos beta, the larger of the two cases; and the stem's own inertia alpha_h gamma_c t along its height."""
    if inp.earthquake != "seismic":
        return 0.0, 0.0
    if geo is None:
        raise ValueError("The stem's shape is needed for its inertia in the earthquake.")
    cb = math.cos(math.radians(inp.backfill_slope_deg))
    zm, h, tt, tb = z / 1000.0, geo.h / 1000.0, geo.tt / 1000.0, geo.tb / 1000.0
    ai = inp.alpha_h * inp.concrete_unit_weight_kn_m3
    m = v = 0.0
    for dp, dq in stem_increments(inp, ka, h):
        m = max(m, cb * (dp * zm ** 2 / (2.0 * h) + dq * (zm ** 2 - zm ** 3 / (3.0 * h)) / h))
        v = max(v, cb * (dp * zm / h + dq * (2.0 * zm - zm ** 2 / h) / h))
    return m + ai * (tt * zm ** 2 / 2.0 + (tb - tt) * zm ** 3 / (6.0 * h)), v + ai * (tt * zm + (tb - tt) * zm ** 2 / (2.0 * h))


def stem_moment(inp: RetainingWallInput, ka: float, z: float, geo: Geometry | None = None) -> float:
    """Service moment in the stem z mm below its top, kN m per metre: the horizontal pressure K_a cos(beta) (sigma'_v + q), the
    water's gamma_w (z - h_w) below the water table, and the earthquake's (the stem's shape ``geo`` needed for its inertia). A layered or
    cohesive soil's pressure layer by layer (interpretation 204)."""
    zm, zw = z / 1000.0, water_depth(inp)
    if profiled(inp):
        cb = math.cos(math.radians(inp.backfill_slope_deg))
        return (-cb * earth(inp, zw, zm, zm, inp.surcharge_kn_m2)[1] + WATER * max(zm - zw, 0.0) ** 3 / 6.0
                + _stem_quake(inp, ka, z, geo)[0])
    soil = -overburden(inp, zw, 0.0, zm, zm)[1]
    return (ka * math.cos(math.radians(inp.backfill_slope_deg)) * (soil + inp.surcharge_kn_m2 * zm ** 2 / 2.0)
            + WATER * max(zm - zw, 0.0) ** 3 / 6.0 + _stem_quake(inp, ka, z, geo)[0])


def stem_shear(inp: RetainingWallInput, ka: float, z: float, geo: Geometry | None = None) -> float:
    zm, zw = z / 1000.0, water_depth(inp)
    if profiled(inp):
        cb = math.cos(math.radians(inp.backfill_slope_deg))
        return (cb * earth(inp, zw, zm, 0.0, inp.surcharge_kn_m2)[0] + WATER * max(zm - zw, 0.0) ** 2 / 2.0
                + _stem_quake(inp, ka, z, geo)[1])
    soil = overburden(inp, zw, 0.0, zm, 0.0)[0]
    return (ka * math.cos(math.radians(inp.backfill_slope_deg)) * (soil + inp.surcharge_kn_m2 * zm) + WATER * max(zm - zw, 0.0) ** 2 / 2.0
            + _stem_quake(inp, ka, z, geo)[1])


# ---------------------------------------------------------------------------------------------------------------- stability

@dataclass(frozen=True)
class Load:
    """A vertical load per metre run, kN, at x m from the toe's end."""

    key: str
    label: str
    w: float
    x: float
    dead: bool
    on_heel: bool


@dataclass(frozen=True)
class Pressure:
    """The pressure under the base of a rigid base: V and its net moment about the toe; full contact while e <= B/6."""

    name: str
    v: float  # kN
    m: float  # kN m about the toe's end
    B: float  # m

    @property
    def xbar(self) -> float:
        return self.m / self.v if self.v > 0 else self.B / 2.0

    @property
    def e(self) -> float:  # towards the toe positive
        return self.B / 2.0 - self.xbar

    @property
    def full(self) -> bool:
        return self.v > 0 and abs(self.e) <= self.B / 6.0 + 1e-9

    @property
    def q_toe(self) -> float:
        return self.v / self.B * (1.0 + 6.0 * self.e / self.B)

    @property
    def q_heel(self) -> float:
        return self.v / self.B * (1.0 - 6.0 * self.e / self.B)

    def line(self) -> tuple[float, float]:
        """(q0, k): the pressure at x m from the toe is max(0, q0 + k x); beyond the middle third, a triangle over 3a."""
        if self.v <= 0:
            return 0.0, 0.0
        if self.full:
            return self.q_toe, (self.q_heel - self.q_toe) / self.B
        if self.e > 0:
            a = max(self.xbar, 1e-6)
            q0 = 2.0 * self.v / (3.0 * a)
            return q0, -q0 / (3.0 * a)
        a = max(self.B - self.xbar, 1e-6)
        qm = 2.0 * self.v / (3.0 * a)
        return -qm * (self.B - 3.0 * a) / (3.0 * a), qm / (3.0 * a)

    @property
    def q_max(self) -> float:
        q0, k = self.line()
        return max(q0, q0 + k * self.B)


def integrate(q0: float, k: float, x1: float, x2: float) -> tuple[float, float]:
    """(the integral of q, the integral of q x) over [x1, x2] m for q = max(0, q0 + k x)."""
    if abs(k) < 1e-15:
        lo, hi = (x1, x2) if q0 > 0 else (x1, x1)
    else:
        r = -q0 / k
        lo, hi = (max(x1, r), x2) if k > 0 else (x1, min(x2, r))
    if hi <= lo:
        return 0.0, 0.0
    return q0 * (hi - lo) + k * (hi ** 2 - lo ** 2) / 2.0, q0 * (hi ** 2 - lo ** 2) / 2.0 + k * (hi ** 3 - lo ** 3) / 3.0


@dataclass(frozen=True)
class Stability:
    loads: tuple[Load, ...]
    ka: float
    p_s: float  # kN, the soil's thrust on the vertical plane through the heel's end, inclined at beta
    p_q: float  # kN, the surcharge's
    hv: float  # m
    ph: float  # kN, horizontal
    mo_d: float  # kN m about the toe
    mo_q: float
    mr_d: float
    w_d: float  # kN, the dead vertical loads
    friction: float
    pp: float = 0.0  # kN, the passive thrust of the soil in front counted against sliding (interpretation 193)
    pw: float = 0.0  # kN, the water's thrust on the vertical plane through the heel's end, horizontal (interpretation 199)
    mo_w: float = 0.0  # its moment about the toe
    u_toe: float = 0.0  # kN/m2, the uplift under the base at the toe's end and at the heel's (interpretation 200)
    u_heel: float = 0.0
    u: float = 0.0  # kN, the uplift
    mo_u: float = 0.0  # its moment about the toe
    sign: int = 0  # 0 static; +1 or -1 the earthquake's case with gravity times (1 + sign alpha_v) (interpretation 201)
    gv: float = 1.0  # that factor on the weights
    ca: float = 0.0  # the coefficient of the thrusts p_s, p_q: K_a, or C_a in the earthquake
    cp: float = 0.0  # the passive coefficient used, C_p in the earthquake
    dp_s: float = 0.0  # kN, the dynamic increments of the soil's and the surcharge's thrusts, inclined at beta
    dp_q: float = 0.0
    pe: float = 0.0  # kN, the inertia of the wall and the soil over the heel, horizontal (included in ph)
    mo_e: float = 0.0  # kN m about the toe: the increments' and the inertia's
    inertia: tuple[tuple[str, float, float], ...] = ()  # (key, alpha_h W kN, its height above the base's underside m)
    bearing: float = 0.0  # kN/m2, the safe bearing pressure in this case
    quakes: tuple[Stability, ...] = ()  # on the static case: the earthquake's two cases, where it is designed for
    ca_w: float = 0.0  # in the earthquake below the water table: C_a', and the passive C_p' below the water in front (interpretation 211)
    cp_w: float = 0.0
    ca_layers: tuple[tuple[float, float], ...] = ()  # in the earthquake, each layer's (C_a, C_a') (interpretation 212)

    @property
    def name(self) -> str:
        return "" if not self.sign else f"in the earthquake, (1 {'+' if self.sign > 0 else '-'} alpha_v)"

    @property
    def mo(self) -> float:
        """The service moment about the toe of the thrusts on the heel's plane, of the uplift and of the earthquake."""
        return self.mo_d + self.mo_q + self.mo_w + self.mo_u + self.mo_e

    @property
    def overturning(self) -> float:
        """1.2 times the earth's, the water's and the uplift's moments; 1.4 times the surcharge's and the earthquake's (interpretations 168,
        200, 202)."""
        return OVERTURNING_DEAD * (self.mo_d + self.mo_w + self.mo_u) + OVERTURNING_IMPOSED * (self.mo_q + self.mo_e)

    @property
    def restoring(self) -> float:
        return DEAD_FACTOR * self.mr_d

    @property
    def resistance(self) -> float:
        return self.friction * max(DEAD_FACTOR * self.w_d - self.u, 0.0) + DEAD_FACTOR * self.pp

    @property
    def fs(self) -> float:
        return self.resistance / self.ph if self.ph > 0 else math.inf

    def uplift(self, B: float) -> tuple[float, float]:
        """(u0, k): the uplift at x m from the toe is u0 + k x."""
        return self.u_toe, (self.u_heel - self.u_toe) / B

    def cases(self, B: float) -> tuple[Pressure, Pressure]:
        """With the surcharge's weight on the heel, and without it (its pressure on the wall in both); the uplift in both."""
        both = (sum(ld.w for ld in self.loads), sum(ld.w * ld.x for ld in self.loads))
        dead = (sum(ld.w for ld in self.loads if ld.dead), sum(ld.w * ld.x for ld in self.loads if ld.dead))
        pre = f"{self.name}, " if self.sign else ""
        return (Pressure(f"{pre}with the surcharge's weight on the heel", both[0] - self.u, both[1] - self.mo, B),
                Pressure(f"{pre}without the surcharge's weight", dead[0] - self.u, dead[1] - self.mo, B))

    @property
    def situations(self) -> tuple[Stability, ...]:
        """The static case and the earthquake's, where it is designed for."""
        return (self, *self.quakes)

    @property
    def fs_least(self) -> float:
        return min(s.fs for s in self.situations)


_LABELS = {
    "stem": "Stem, rectangular part", "stem_taper": "Stem, battered part", "base": "Base", "soil": "Soil over the heel",
    "slope": "Sloping backfill over the heel", "pv": "Vertical part of the soil's thrust, at the heel's end", "surcharge": "Surcharge over the heel",
    "pv_q": "Vertical part of the surcharge's thrust, at the heel's end",
    "counterfort": "Counterforts, their concrete in place of the soil they displace, per metre",
}


@dataclass(frozen=True)
class Statics:
    """The loads and thrusts of one case (``_statics``)."""

    rows: tuple[tuple[str, float, float, bool, bool], ...]  # (key, W kN, x m from the toe, dead, over the heel)
    p_s: float  # kN, the soil's thrust on the vertical plane through the heel's end, inclined at beta: K_a, or C_a in the earthquake
    p_q: float  # kN, the surcharge's
    hv: float  # m, the plane's height
    m_s: float  # kN m, the static K_a sigma'_v's moment about the plane's foot (before cos beta)
    m_q: float  # kN m, the static surcharge's thrust's (before cos beta)
    ca: float
    dp_s: float  # kN, the dynamic increments, inclined at beta
    dp_q: float
    pe: float  # kN, the inertia, horizontal
    mo_e: float  # kN m about the toe, the increments' and the inertia's
    inertia: tuple[tuple[str, float, float], ...]
    gv: float
    ca_w: float = 0.0  # C_a' below the water table in the earthquake (interpretation 211)
    ca_layers: tuple[tuple[float, float], ...] = ()  # each layer's (C_a, C_a') in the earthquake (interpretation 212)


def soil_over_heel(inp: RetainingWallInput, h: float, Lh: float) -> tuple[float, float]:
    """(the weight of the soil over the heel up to the stem's top, kN per metre, its centroid's height above the base's top, m): gamma
    above the water table and gamma_sat below it (interpretation 199), the centroid weighted by the two (interpretation 211)."""
    wet = min(max(h - water_depth(inp), 0.0), h)
    gs, gsat = inp.soil_unit_weight_kn_m3, inp.saturated_unit_weight_kn_m3
    w = gs * (h - wet) + gsat * wet
    return Lh * w, (gs * (h - wet) * (wet + (h - wet) / 2.0) + gsat * wet * wet / 2.0) / w if w > 0 else h / 2.0


def _statics(inp: RetainingWallInput, geo: Geometry, ka: float, sign: int = 0) -> Statics:
    """The vertical loads, the thrusts on the vertical plane through the heel's end and its height. In the earthquake's case (sign +1 or
    -1; interpretations 201, 202) the weights times (1 + sign alpha_v), the thrusts by C_a (C_a' below the water table, interpretation
    211), their dynamic increments at H_v/2 (the soil's) and 2 H_v/3 (the surcharge's), and the inertia alpha_h W of the wall and the soil
    over the heel at their centroids."""
    gc, gs, q = inp.concrete_unit_weight_kn_m3, inp.soil_unit_weight_kn_m3, inp.surcharge_kn_m2
    m = 1e-3
    T, tb, tt, Lh, h, Db, B = geo.toe * m, geo.tb * m, geo.tt * m, geo.heel * m, geo.h * m, geo.db * m, geo.B * m
    beta = math.radians(inp.backfill_slope_deg)
    sb, cb = math.sin(beta), math.cos(beta)
    rise = geo.rise * m
    hv = h + Db + rise
    zw = water_depth(inp)
    zr = zw + rise  # the water table below the surface at the heel's plane
    f_s, m_s = overburden(inp, zr, 0.0, hv, hv)
    ca = ca_w = ka
    gv = 1.0
    if sign:
        ca, ca_w = quake_coefficients(inp, sign)
        gv = 1.0 + sign * quake_alpha_v(inp)
    f_d, h_d = overburden(inp, zr, 0.0, min(hv, zr), hv)[0], min(hv, zr)  # above the water table: C_a; below it: C_a' (interpretation 211)
    p_s = ca * f_d + ca_w * (f_s - f_d)
    p_q = q * (ca * h_d + ca_w * (hv - h_d))
    m_soil, m_q = -ka * m_s, ka * q * hv * hv / 2.0
    static_s, static_q = ka * f_s, ka * q * hv
    w_soil, y_soil = soil_over_heel(inp, h, Lh)
    x_soil, w_slope, area = Lh / 2.0, gs * Lh * rise / 2.0, Lh * h
    ca_layers: tuple[tuple[float, float], ...] = ()
    if profiled(inp):  # layer by layer, the surcharge's share the thrust with it less the thrust without (interpretation 204)
        f0, m0 = earth(inp, zr, hv, hv, 0.0)
        f1, m1 = earth(inp, zr, hv, hv, q)
        p_s, p_q, m_soil, m_q = f0, f1 - f0, -m0, m0 - m1
        static_s, static_q = p_s, p_q
        if sign:  # each layer on its own coefficients (interpretation 212)
            p_s, p_q = layer_increments(inp, zr, hv, sign)[:2]
            ca_layers = tuple(quake_coefficients(inp, sign, ly) for ly in soils(inp))
            ca, ca_w = ca_layers[0]
        # the soil over the heel by columns, with the slope's wedge, its layers parallel to the surface (interpretation 212)
        w_soil, x_soil, y_soil = soil_columns(inp, h, Lh, rise)
        w_slope, area = 0.0, Lh * (h + rise / 2.0)
    masses = (  # (key, W, x, y above the base's underside, over the heel)
        ("stem", gc * tt * h, T + tb - tt / 2.0, Db + h / 2.0, False),
        ("stem_taper", gc * (tb - tt) * h / 2.0, T + 2.0 * (tb - tt) / 3.0, Db + h / 3.0, False),
        ("base", gc * B * Db, B / 2.0, Db / 2.0, False),
        ("soil", w_soil, T + tb + x_soil, Db + y_soil, True),
        ("slope", w_slope, T + tb + 2.0 * Lh / 3.0, Db + h + rise / 3.0, True),
        ("counterfort", counterfort_weight(inp, geo, w_soil, area), T + tb + Lh / 3.0, Db + h / 3.0, False),
    )
    rows = (
        *((key, gv * w, x, True, heel) for key, w, x, _, heel in masses),
        ("pv", p_s * sb, B, True, True),
        ("surcharge", gv * q * Lh, T + tb + Lh / 2.0, False, True),
        ("pv_q", p_q * sb, B, False, True),
    )
    dp_s = dp_q = pe = mo_e = 0.0
    inertia: tuple[tuple[str, float, float], ...] = ()
    if sign:
        dp_s, dp_q = p_s - static_s, p_q - static_q
        inertia = tuple((key, inp.alpha_h * w, y) for key, w, _, y, _ in masses if w > 0)
        pe = sum(f for _, f, _ in inertia)
        mo_e = (dp_s * hv / 2.0 + dp_q * 2.0 * hv / 3.0) * cb + sum(f * y for _, f, y in inertia)
    return Statics(tuple(r for r in rows if r[1] > 0), p_s, p_q, hv, m_soil, m_q, ca, dp_s, dp_q, pe, mo_e, inertia, gv, ca_w, ca_layers)


def counterfort_weight(inp: RetainingWallInput, geo: Geometry, w_soil: float, area: float) -> float:
    """The counterforts' concrete per metre of wall, kN, in place of the soil they displace at the soil's mean weight over the heel
    (w_soil over its area, m2): each a triangle heel x h / 2 by b_w at a spacing s (interpretation 207)."""
    Lh, h = geo.heel / 1000.0, geo.h / 1000.0
    if geo.cf_s <= 0 or Lh * h <= 0 or area <= 0:
        return 0.0
    return (inp.concrete_unit_weight_kn_m3 - w_soil / area) * Lh * h / 2.0 * geo.cf_t / geo.cf_s


def _water_actions(inp: RetainingWallInput, geo: Geometry) -> tuple[float, float, float, float, float, float]:
    """(P_w, its moment about the toe, the uplift at the toe's end and the heel's, the uplift U, its moment about the toe): the water's
    thrust gamma_w h_u^2 / 2 horizontal at h_u / 3 (interpretation 199); the uplift linear between the heads (interpretation 200)."""
    hf, hu = heads(inp, geo)
    B = geo.B / 1000.0
    pw = WATER * hu ** 2 / 2.0
    u = WATER * (hf + hu) * B / 2.0
    xu = B * (hf + 2.0 * hu) / (3.0 * (hf + hu)) if hf + hu > 0 else 0.0
    return pw, pw * hu / 3.0, WATER * hf, WATER * hu, u, u * xu


def signs(inp: RetainingWallInput) -> tuple[int, ...]:
    """The cases checked: the static one (0), and the earthquake's two where it is designed for."""
    return (0, *QUAKE_SIGNS) if inp.earthquake == "seismic" else (0,)


def bearing_of(inp: RetainingWallInput, sign: int) -> float:
    """The safe bearing pressure of a case: increased in the earthquake's by the percentage entered (interpretation 202)."""
    return inp.sbc_kn_m2 * (1.0 + inp.bearing_increase_pct / 100.0) if sign else inp.sbc_kn_m2


def stability(inp: RetainingWallInput, geo: Geometry, ka: float, sign: int = 0) -> Stability:
    """The stability of a case: the static one, carrying the earthquake's two (``quakes``) where it is designed for; or (sign +1, -1) one
    of the earthquake's."""
    s = _statics(inp, geo, ka, sign)
    loads = tuple(Load(key, _LABELS[key], w, x, dead, heel) for key, w, x, dead, heel in s.rows)
    cb = math.cos(math.radians(inp.backfill_slope_deg))
    pw, mo_w, u_toe, u_heel, u, mo_u = _water_actions(inp, geo)
    pp = passive(inp, geo, sign)
    cp = 0.0 if inp.sliding_resistance == "friction" else founding_soil(inp).kp if not sign else \
        cp_dry(inp, sign)
    cp_w = cp_wet(inp, sign) if sign and cp and inp.water == "water_table" else cp
    st = Stability(loads, ka, s.p_s, s.p_q, s.hv, (s.p_s + s.p_q) * cb + pw + s.pe, s.m_s * cb, s.m_q * cb,
                   sum(ld.w * ld.x for ld in loads if ld.dead), sum(ld.w for ld in loads if ld.dead), inp.friction, pp,
                   pw, mo_w, u_toe, u_heel, u, mo_u, sign, s.gv, s.ca, cp, s.dp_s, s.dp_q, s.pe, s.mo_e, s.inertia, bearing_of(inp, sign),
                   ca_w=s.ca_w, cp_w=cp_w, ca_layers=s.ca_layers)
    if sign == 0 and len(signs(inp)) > 1:
        st = replace(st, quakes=tuple(stability(inp, geo, ka, g) for g in QUAKE_SIGNS))
    return st


def _verdict(inp: RetainingWallInput, overturning: float, restoring: float, fs: float, cases: tuple[Pressure, Pressure], allow: float) -> float | None:
    """The largest pressure under the base, scaled to the static safe bearing pressure (q q_s / allow), when the wall is stable:
    overturning, sliding, the middle third and the bearing pressure."""
    if overturning > restoring + 1e-9 or fs < SLIDING - 1e-9 or not all(c.full for c in cases):
        return None
    q = max(c.q_max for c in cases)
    return q * inp.sbc_kn_m2 / allow if q <= allow + 1e-9 else None


def stable(inp: RetainingWallInput, st: Stability, B: float) -> bool:
    """Whether the wall is stable in the case given and in the earthquake's cases it carries."""
    return all(_verdict(inp, s.overturning, s.restoring, s.fs, s.cases(B), s.bearing) is not None for s in st.situations)


def quick(inp: RetainingWallInput, geo: Geometry, ka: float) -> float | None:
    """stable() and the largest pressure (the earthquake's scaled to the static safe bearing pressure) as the search needs them, from the
    same loads without building the Stability."""
    cb = math.cos(math.radians(inp.backfill_slope_deg))
    pw, mo_w, _, _, u, mo_u = _water_actions(inp, geo)
    B = geo.B / 1000.0
    worst: float | None = None
    for sign in reversed(signs(inp)):  # the earthquake's cases first: where they govern, a trial fails at the first
        s = _statics(inp, geo, ka, sign)
        w_a = m_a = w_d = m_d = 0.0
        for _, w, x, dead, _ in s.rows:
            w_a, m_a = w_a + w, m_a + w * x
            if dead:
                w_d, m_d = w_d + w, m_d + w * x
        mo_d, mo_q = s.m_s * cb, s.m_q * cb
        ph = (s.p_s + s.p_q) * cb + pw + s.pe
        mo = mo_d + mo_q + mo_w + mo_u + s.mo_e
        fs = (inp.friction * max(DEAD_FACTOR * w_d - u, 0.0) + DEAD_FACTOR * passive(inp, geo, sign)) / ph if ph > 0 else math.inf
        q = _verdict(inp, OVERTURNING_DEAD * (mo_d + mo_w + mo_u) + OVERTURNING_IMPOSED * (mo_q + s.mo_e), DEAD_FACTOR * m_d, fs,
                     (Pressure("", w_a - u, m_a - mo, B), Pressure("", w_d - u, m_d - mo, B)), bearing_of(inp, sign))
        if q is None:
            return None
        worst = q if worst is None else max(worst, q)
    return worst


def toe_at(inp: RetainingWallInput, ka: float, hr: float, df: float, db: float, tt: float, tb: float, B: float, key: float = 0.0) -> float | None:
    """At this base width, the toe in 50 mm steps (both projections at least 300 mm) with the least pressure among those that keep the
    wall from overturning and sliding with the pressure under it within the safe pressure; None where none does."""
    best: tuple[float, float] | None = None
    toe = MIN_PROJECTION
    while toe <= B - tb - MIN_PROJECTION + 1e-9:
        q = quick(inp, Geometry(hr, df, db, tt, tb, toe, B - tb - toe, inp.backfill_slope_deg, key, *cf_fields(inp)), ka)
        if q is not None and (best is None or (round(q, 9), toe) < best):
            best = (round(q, 9), toe)
        toe += STEP
    return None if best is None else best[1]


def size_base(inp: RetainingWallInput, ka: float, hr: float, df: float, db: float, tt: float, tb: float, key: float = 0.0) -> tuple[float, float] | None:
    """The least base width in 50 mm steps, and at it the toe (both projections at least 300 mm) with the least pressure; with a shear
    key of the depth given (interpretation 194)."""
    B = tb + 2.0 * MIN_PROJECTION
    while B <= MAX_WIDTH + 1e-9:
        toe = toe_at(inp, ka, hr, df, db, tt, tb, B, key)
        if toe is not None:
            return toe, B - tb - toe
        B += STEP
    return None


# ---------------------------------------------------------------------------------------------------------------- the stem

@dataclass(frozen=True)
class Mesh:
    """Bars per metre for a rule: the area required, the bars and the largest spacing."""

    req: float
    bars: Bars
    s_max: float


def mesh(as_req: float, s_max: float, dias: tuple[int, ...] = MESH_DIAMETERS) -> Mesh:
    """The smallest bar whose spacing for the area is at least 100 mm (the largest bar otherwise)."""
    for dia in dias:
        b = spacing_for(as_req, dia, s_max)
        if b.spacing >= PRACTICAL_MIN_SPACING - 1e-9:
            return Mesh(as_req, b, s_max)
    return Mesh(as_req, spacing_for(as_req, dias[-1], s_max), s_max)


@dataclass(frozen=True)
class Curtail:
    """Every other bar on the earth face stopped (heights in mm above the top of the base)."""

    theory: float  # where the other half suffice
    ext: float  # beyond it, the larger of d and 12 phi
    need: float  # and not less than L_d A_s / A_s,prov from the base
    height: float  # where the stopped bars end
    m: float  # factored moment at the theoretical point, kN m
    mr: float  # half the bars' moment of resistance there
    v: float  # factored shear at the cut, kN
    vc: float  # the concrete's shear capacity there with half the bars
    as_min: float  # the least steel at the cut (Cl. 26.5.2.1), mm2


@dataclass(frozen=True)
class Stem:
    tb: float
    dia: int
    d: float
    mu: float
    vu: float
    mu_lim: float
    as_flex: float
    as_min: float
    as_req: float
    bars: Bars
    k: float
    tau: float
    tc: float
    ld: float
    curtail: Curtail | None
    no_curtail: str  # why every bar runs to the top
    ok_flexure: bool
    ok_spacing: bool
    ok_shear: bool

    @property
    def passes(self) -> bool:
        return self.ok_flexure and self.ok_spacing and self.ok_shear


def resistance(as_: float, d: float, fck: float, fy: float) -> float:
    """Annex G-1.1(b): the moment of resistance of a metre of slab, kN m, the steel within the limiting depth."""
    return 0.87 * fy * as_ * d * (1.0 - as_ * fy / (1000.0 * d * fck)) / 1e6


def curtail(inp: RetainingWallInput, geo: Geometry, ka: float, cover: float, dia: int, bars: Bars, as_flex: float, ld: float) -> tuple[Curtail | None, str]:
    """Every other bar stopped (Cl. 26.2.3.1): beyond where the rest suffice by d or 12 phi, and L_d A_s,req/A_s,prov from the base; the
    cut moved up until the shear there is two-thirds of what the section carries, with the least steel; none within 300 mm of the top."""
    fck, fy, gf = float(inp.fck), float(inp.fy), inp.load_factor
    h = geo.h
    half = bars.area / 2.0
    if 2.0 * bars.spacing > sl.max_spacing_main(geo.tt - cover - dia / 2.0) + 1e-9:
        return None, f"every bar runs to the top: twice the spacing, {2 * bars.spacing:.0f} mm, would exceed the largest spacing of Cl. 26.3.3(b)"

    def d_at(z: float) -> float:
        return geo.t(z) - cover - dia / 2.0

    def f(z: float) -> float:
        return gf * stem_moment(inp, ka, z, geo) - resistance(half, d_at(z), fck, fy)

    if f(h) <= 0:
        z_t = h
    else:
        lo, hi = 0.0, h
        for _ in range(100):
            mid = (lo + hi) / 2.0
            lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
        z_t = (lo + hi) / 2.0
    ext = max(d_at(z_t), BEND_LEG_DIAMETERS * dia)
    need = ld * min(as_flex / bars.area, 1.0)
    height = ceil_step(max(h - z_t + ext, need))

    def cut_ok(y: float) -> tuple[bool, float, float, float]:
        z = h - y
        d = d_at(z)
        v = gf * stem_shear(inp, ka, z, geo)
        vc = sl.shear_factor_k(geo.t(z)) * is456.tau_c(fck, 100.0 * half / (1000.0 * d)) * 1000.0 * d / 1e3
        as_min = sl.min_steel(1000.0, geo.t(z), fy)
        return v <= 2.0 / 3.0 * vc + 1e-9 and half >= as_min - 1e-9, v, vc, as_min

    ok, v, vc, as_min = cut_ok(height)
    while not ok and height < h - TOP_CLEAR:
        height += STEP
        ok, v, vc, as_min = cut_ok(height)
    if height > h - TOP_CLEAR + 1e-9:
        return None, "every bar runs to the top: the bars stopped would end within 300 mm of it"
    if not ok:
        return None, "every bar runs to the top: where the bars could stop, the shear or the least steel does not allow it (Cl. 26.2.3.1)"
    z_t_m = gf * stem_moment(inp, ka, z_t, geo)
    return Curtail(h - z_t, ext, need, height, z_t_m, resistance(half, d_at(z_t), fck, fy), v, vc, as_min), ""


def stem_trial(inp: RetainingWallInput, geo: Geometry, ka: float, cover: float, dia: int) -> Stem:
    fck, fy, gf = float(inp.fck), float(inp.fy), inp.load_factor
    tb, h = geo.tb, geo.h
    d = tb - cover - dia / 2.0
    mu = gf * stem_moment(inp, ka, h, geo)
    vu = gf * stem_shear(inp, ka, h, geo)
    mu_lim = is456.limiting_moment(fck, fy, 1000.0, d) / 1e6
    as_flex = is456.design_rectangular(mu * 1e6, fck, fy, 1000.0, d, 0).ast_req if mu <= mu_lim else math.inf
    as_min = sl.min_steel(1000.0, tb, fy)
    as_req = max(as_flex, as_min)
    s_max = sl.max_spacing_main(d)
    bars = spacing_for(as_req, dia, s_max) if math.isfinite(as_req) else Bars(dia, math.nan, math.nan)
    k = sl.shear_factor_k(tb)
    ld = is456.development_length(dia, fck, fy)
    ok_flexure = math.isfinite(as_flex)
    ok_spacing = ok_flexure and bars.spacing >= PRACTICAL_MIN_SPACING - 1e-9 and \
        bars.spacing - dia >= is456.min_clear_bar_spacing_horizontal(dia, inp.max_aggregate_mm) - 1e-9 and dia <= sl.max_bar_diameter(geo.tt) + 1e-9
    tau = vu * 1e3 / (1000.0 * d)
    tc = k * is456.tau_c(fck, 100.0 * bars.area / (1000.0 * d)) if ok_flexure else math.nan
    ok_shear = ok_flexure and tau <= tc + 1e-12
    return Stem(tb, dia, d, mu, vu, mu_lim, as_flex, as_min, as_req, bars, k, tau, tc, ld, None, "", ok_flexure, ok_spacing, ok_shear)


def with_curtail(inp: RetainingWallInput, geo: Geometry, ka: float, cover: float, s: Stem) -> Stem:
    cut, why = curtail(inp, _with(geo, tb=s.tb), ka, cover, s.dia, s.bars, s.as_flex, s.ld)
    return Stem(**{**s.__dict__, "curtail": cut, "no_curtail": why})


def select_stem(inp: RetainingWallInput, geo: Geometry, ka: float, cover: float) -> tuple[Stem | None, Stem | None]:
    """The least thickness at the base in 50 mm steps from the top's, then the smallest bar, that passes; an entered thickness is
    checked as it is (the second value: the first bar that needs no compression steel and fits, to report)."""
    if inp.wall == "counterfort":  # a uniform slab spanning between the counterforts (interpretation 208)
        from app.modules.structural.domain import retaining_wall_counterfort as cfw

        return cfw.select_stem(inp, geo, ka, cover)  # type: ignore[return-value]
    dias = [inp.stem_bar_dia_mm] if inp.stem_bar_dia_mm else list(WALL_BAR_DIAMETERS)
    if inp.stem_base_mm is not None:
        report = None
        for dia in dias:
            s = stem_trial(inp, _with(geo, tb=float(inp.stem_base_mm)), ka, cover, dia)
            if s.passes:
                return with_curtail(inp, geo, ka, cover, s), None
            if report is None and s.ok_flexure and s.ok_spacing:
                report = s
        return None, None if report is None else with_curtail(inp, geo, ka, cover, report)
    tb = ceil_step(inp.stem_top_mm)
    while tb <= MAX_THICKNESS + 1e-9:
        for dia in dias:
            s = stem_trial(inp, _with(geo, tb=tb), ka, cover, dia)
            if s.passes:
                return with_curtail(inp, geo, ka, cover, s), None
        tb += STEP
    return None, None


def _with(geo: Geometry, **kw: float) -> Geometry:
    return Geometry(**{**geo.__dict__, **kw})


# ---------------------------------------------------------------------------------------------------------------- the base

@dataclass(frozen=True)
class Actions:
    """Factored actions on the base, per metre run, the larger of the two cases: moments in kN m, shears in kN."""

    heel_hog: float  # at the stem's back face, tension at the top
    heel_sag: float  # the other way, if any
    heel_v: float  # shear at the stem's back face
    toe_sag: float  # at the stem's front face, tension at the bottom
    toe_hog: float
    heel_by_case: tuple[float, ...]  # by case: the static two, then the earthquake's four
    toe_by_case: tuple[float, ...]


def heel_toe(inp: RetainingWallInput, geo: Geometry, st: Stability) -> Actions:
    gf, gc = inp.load_factor, inp.concrete_unit_weight_kn_m3
    m = 1e-3
    T, x0, B, Db = geo.toe * m, (geo.toe + geo.tb) * m, geo.B * m, geo.db * m
    Lh = B - x0
    heel, heel_v, toe = [], [], []
    for sit in st.situations:  # the static case and the earthquake's, the base's weight times (1 + sign alpha_v) (interpretation 203)
        u0, ku = sit.uplift(B)
        w0, w1 = integrate(u0, ku, x0, B)  # the uplift under the heel and under the toe (interpretation 200)
        v0, v1 = integrate(u0, ku, 0.0, T)
        gb = sit.gv * gc * Db
        for i, case in enumerate(sit.cases(B)):
            q0, k = case.line()
            on = [ld for ld in sit.loads if ld.on_heel and (ld.dead or i == 0)]
            f0, f1 = integrate(q0, k, x0, B)
            heel.append(gf * (sum(ld.w * (ld.x - x0) for ld in on) + gb * Lh ** 2 / 2.0 - (f1 - x0 * f0) - (w1 - x0 * w0)))
            heel_v.append(gf * (sum(ld.w for ld in on) + gb * Lh - f0 - w0))
            g0, g1 = integrate(q0, k, 0.0, T)
            toe.append(gf * (T * g0 - g1 + T * v0 - v1 - gb * T ** 2 / 2.0))
    return Actions(max(max(heel), 0.0), max(-min(heel), 0.0), max(abs(v) for v in heel_v), max(max(toe), 0.0), max(-min(toe), 0.0),
                   tuple(heel), tuple(toe))


def toe_shear(inp: RetainingWallInput, geo: Geometry, st: Stability, d: float) -> float:
    """Factored one-way shear in the toe at d mm from the stem's front face (Cl. 34.2.4.1(a)), kN; nought if d reaches the toe's end."""
    xs = (geo.toe - d) / 1000.0
    if xs <= 0:
        return 0.0
    out = []
    for sit in st.situations:
        u0, ku = sit.uplift(geo.B / 1000.0)
        w0, _ = integrate(u0, ku, 0.0, xs)
        for case in sit.cases(geo.B / 1000.0):
            q0, k = case.line()
            f0, _ = integrate(q0, k, 0.0, xs)
            out.append(inp.load_factor * (f0 + w0 - sit.gv * inp.concrete_unit_weight_kn_m3 * geo.db / 1000.0 * xs))
    return max(max(out), 0.0)


@dataclass(frozen=True)
class Layer:
    """The base's top or bottom bars, across the base from end to end, bent at both ends to the other face."""

    name: str
    dia: int
    d: float
    m: float  # the moment they carry, kN m
    mu_lim: float
    as_flex: float
    as_min: float
    as_req: float
    bars: Bars
    v: float  # the shear their face takes: the heel's at the stem, the toe's at d
    tau: float
    tc: float
    ld: float
    need: float
    room: float
    ok_flexure: bool
    ok_spacing: bool

    @property
    def ok_shear(self) -> bool:
        return self.ok_flexure and self.tau <= self.tc + 1e-12

    @property
    def ok_anchorage(self) -> bool:
        return self.ok_flexure and self.need <= self.room + 1e-9

    @property
    def passes(self) -> bool:
        return self.ok_flexure and self.ok_spacing and self.ok_shear and self.ok_anchorage


def layer_trial(inp: RetainingWallInput, geo: Geometry, st: Stability, act: Actions, cover: float, name: str, dia: int) -> Layer:
    fck, fy = float(inp.fck), float(inp.fy)
    Db = geo.db
    d = Db - cover - dia / 2.0
    m = act.heel_hog if name == "top" else act.toe_sag
    m = max(m, act.toe_hog if name == "top" else act.heel_sag)
    mu_lim = is456.limiting_moment(fck, fy, 1000.0, d) / 1e6
    if m > mu_lim:
        as_flex = math.inf
    elif m > 0:
        as_flex = is456.design_rectangular(m * 1e6, fck, fy, 1000.0, d, 0).ast_req
    else:
        as_flex = 0.0
    as_min = sl.min_steel(1000.0, Db, fy)
    as_req = max(as_flex, as_min)
    bars = spacing_for(as_req, dia, sl.max_spacing_main(d)) if math.isfinite(as_req) else Bars(dia, math.nan, math.nan)
    ok_flexure = math.isfinite(as_flex)
    ok_spacing = ok_flexure and bars.spacing >= PRACTICAL_MIN_SPACING - 1e-9 and \
        bars.spacing - dia >= is456.min_clear_bar_spacing_horizontal(dia, inp.max_aggregate_mm) - 1e-9 and dia <= sl.max_bar_diameter(Db) + 1e-9
    v = act.heel_v if name == "top" else toe_shear(inp, geo, st, d)
    tau = v * 1e3 / (1000.0 * d)
    tc = is456.tau_c(fck, 100.0 * bars.area / (1000.0 * d)) if ok_flexure else math.nan
    ld = is456.development_length(dia, fck, fy)
    r = bend_radius(dia, fy)
    leg = Db - 2.0 * cover - (r + dia)  # the straight leg beyond the bend, to the other face's cover
    run = geo.heel if name == "top" else geo.toe  # beyond the stem's face, to the end
    need = ld * min(as_flex / bars.area, 1.0) if ok_flexure and bars.area else ld
    room = run - cover - (r + dia) + BEND_90_VALUE * dia + leg
    return Layer(name, dia, d, m, mu_lim, as_flex, as_min, as_req, bars, v, tau, tc, ld, need, room, ok_flexure, ok_spacing)


def select_layer(inp: RetainingWallInput, geo: Geometry, st: Stability, act: Actions, cover: float, name: str) -> tuple[Layer | None, Layer | None]:
    dias = [inp.base_bar_dia_mm] if inp.base_bar_dia_mm else list(WALL_BAR_DIAMETERS)
    report = None
    for dia in dias:
        lay = layer_trial(inp, geo, st, act, cover, name, dia)
        if lay.passes:
            return lay, None
        if report is None and lay.ok_flexure and lay.ok_spacing:
            report = lay
    return None, report


def stem_anchorage(inp: RetainingWallInput, geo: Geometry, stem: Stem, cover: float) -> tuple[float, float, float, float]:
    """(need, down: the straight run in the base to the bend plus the bend's 8 phi, the leg provided, the leg that fits): the leg along the
    bottom towards the toe is what the bars need beyond the bend, at least 12 phi, in 50 mm steps, and no longer than fits."""
    return l_anchorage(inp, geo.db, cover, stem.dia, stem.ld, stem.as_flex, stem.bars.area, geo.toe + geo.tb)


def l_anchorage(inp: RetainingWallInput, db: float, cover: float, dia: int, ld: float, as_flex: float, area: float, run: float
                ) -> tuple[float, float, float, float]:
    """Bars standing in the base and bent along its bottom (interpretation 172): (need L_d A_s / A_s,prov, down: the straight run in the
    base to the bend plus the bend's 8 phi, the leg provided, the leg that fits in ``run`` mm of base): the leg is what the bars need
    beyond the bend, at least 12 phi, in 50 mm steps, and no longer than fits."""
    r = bend_radius(dia, float(inp.fy))
    need = ld * min(as_flex / area, 1.0)
    down = db - cover - (r + dia) + BEND_90_VALUE * dia
    leg_max = run - 2.0 * cover - (r + dia)
    leg = ceil_step(max(need - down, BEND_LEG_DIAMETERS * dia))
    return need, down, min(leg, math.floor(leg_max / 5.0 + 1e-9) * 5.0), leg_max


# ---------------------------------------------------------------------------------------------------------------- the shear key

def key_depth(inp: RetainingWallInput, geo: Geometry, ka: float) -> float:
    """The shear key's depth below the base (interpretation 194): as entered; else none where friction alone is safe against sliding,
    or the least in 50 mm steps from 150 mm that is, up to 600 mm (the deepest, to report, where none is)."""
    if inp.key_depth_mm is not None:
        return float(inp.key_depth_mm)
    if stability(inp, _with(geo, key=0.0), ka).fs_least >= SLIDING - 1e-9:
        return 0.0
    a = KEY_MIN
    while a < KEY_MAX - 1e-9 and stability(inp, _with(geo, key=a), ka).fs_least < SLIDING - 1e-9:
        a += STEP
    return a


def key_coefficient(inp: RetainingWallInput) -> float:
    """The coefficient of the passive pressure that loads the key: K_p, or in the earthquake the largest of K_p and the two cases' C_p
    (interpretation 203), and C_p' with a water table (interpretation 211); of the soil in front, the deepest layer (interpretation 204)."""
    kp = founding_soil(inp).kp
    if inp.earthquake != "seismic":
        return kp
    wet = inp.water == "water_table"
    return max(kp, *(cp_dry(inp, g) for g in QUAKE_SIGNS),
               *((cp_wet(inp, g) for g in QUAKE_SIGNS) if wet else ()))


def key_actions(inp: RetainingWallInput, df: float, a: float) -> tuple[float, float]:
    """Factored moment (kN m) and shear (kN) at the key's root, the base's underside, per metre: gamma_f times the full passive pressure
    K_p sigma'_v on its front face (the larger C_p in the earthquake), from D_f to D_f + a below the ground in front (interpretations 195,
    200, 203)."""
    D, A = df / 1000.0, a / 1000.0
    f, m = overburden(inp, front_water(inp), D, D + A, D, founding_soil(inp))
    kp = key_coefficient(inp)
    return inp.load_factor * kp * m, inp.load_factor * kp * f


@dataclass(frozen=True)
class Key:
    """The shear key below the stem, per metre run: a cantilever down from the base, its bars U-shaped with a leg on each face."""

    w: float  # width, mm
    a: float  # depth below the base, mm
    dia: int
    d: float
    mu: float
    vu: float
    mu_lim: float
    as_flex: float
    as_min: float
    as_req: float
    as_dev: float  # the area at which the bars develop their stress within the room: A_s L_d / room
    bars: Bars
    k: float
    tau: float
    tc: float
    ld: float
    need: float
    room: float  # straight up into the base from its underside to below its top bars
    ok_flexure: bool
    ok_spacing: bool

    @property
    def ok_shear(self) -> bool:
        return self.ok_flexure and self.tau <= self.tc + 1e-12

    @property
    def ok_anchorage(self) -> bool:
        return self.ok_flexure and self.need <= self.room + 1e-9

    @property
    def passes(self) -> bool:
        return self.ok_flexure and self.ok_spacing and self.ok_shear and self.ok_anchorage


def key_trial(inp: RetainingWallInput, geo: Geometry, cover: float, w: float, dia: int, top_dia: int) -> Key:
    fck, fy = float(inp.fck), float(inp.fy)
    d = w - cover - dia / 2.0
    mu, vu = key_actions(inp, geo.df, geo.key)
    mu_lim = is456.limiting_moment(fck, fy, 1000.0, d) / 1e6
    as_flex = is456.design_rectangular(mu * 1e6, fck, fy, 1000.0, d, 0).ast_req if mu <= mu_lim else math.inf
    as_min = sl.min_steel(1000.0, w, fy)
    as_req = max(as_flex, as_min)
    ld = is456.development_length(dia, fck, fy)
    room = geo.db - cover - top_dia
    as_dev = as_flex * ld / room if math.isfinite(as_flex) else math.inf
    ok_flexure = math.isfinite(as_flex)
    bars = spacing_for(max(as_req, as_dev), dia, sl.max_spacing_main(d)) if ok_flexure else Bars(dia, math.nan, math.nan)
    ok_spacing = ok_flexure and bars.spacing >= PRACTICAL_MIN_SPACING - 1e-9 and \
        bars.spacing - dia >= is456.min_clear_bar_spacing_horizontal(dia, inp.max_aggregate_mm) - 1e-9 and dia <= sl.max_bar_diameter(w) + 1e-9
    k = sl.shear_factor_k(w)
    tau = vu * 1e3 / (1000.0 * d)
    tc = k * is456.tau_c(fck, 100.0 * bars.area / (1000.0 * d)) if ok_flexure else math.nan
    need = ld * min(as_flex / bars.area, 1.0) if ok_flexure else ld
    return Key(w, geo.key, dia, d, mu, vu, mu_lim, as_flex, as_min, as_req, as_dev, bars, k, tau, tc, ld, need, room, ok_flexure, ok_spacing)


def select_key(inp: RetainingWallInput, geo: Geometry, cover: float, top_dia: int) -> Key:
    """The key's width, the least in 50 mm steps from the stem's thickness at the base, then the smallest bar, that passes; where none
    does, the first that needs no compression steel and fits, to report (interpretation 194)."""
    first: Key | None = None
    w = geo.tb
    while True:
        for dia in WALL_BAR_DIAMETERS:
            kt = key_trial(inp, geo, cover, w, dia, top_dia)
            if kt.passes:
                return kt
            if first is None and kt.ok_flexure and kt.ok_spacing:
                first = kt
        if w + STEP > MAX_THICKNESS + 1e-9:
            return first or kt
        w += STEP


# ---------------------------------------------------------------------------------------------------------------- the design

@dataclass(frozen=True)
class Design:
    geo: Geometry
    df_min: float
    st: Stability
    stem: Stem
    act: Actions
    top: Layer
    bottom: Layer
    anchor: tuple[float, float, float, float]
    key: Key | None
    passes: bool
    # where a thinner, wider base replaced the least thickness's (interpretation 205): that base's width, thickness and toe (mm), and
    # its steel (kg) and concrete (m3) a panel, against this one's
    widened: tuple[float, float, float, float, float, float, float] | None = None
    cf: Any = None  # a counterfort wall's own parts (retaining_wall_counterfort.Parts); None for a cantilever wall


def effective_cover(inp: RetainingWallInput) -> float:
    if inp.clear_cover_mm is not None:
        return inp.clear_cover_mm
    return max(FOOTING_MIN_COVER, is456.nominal_cover(inp.exposure))


def founding(inp: RetainingWallInput, db: float) -> float:
    if inp.founding_depth_mm is not None:
        return float(inp.founding_depth_mm)
    front = founding_soil(inp)
    return max(ceil_step(rankine_depth(inp.sbc_kn_m2, front.gamma, front.phi)), db)


def complete(inp: RetainingWallInput, ka: float, cover: float, geo: Geometry, stem_ok: Stem | None, stem: Stem, df_min: float
             ) -> tuple[Design, bool] | None:
    """The wall of this geometry, its stem, toe and heel set: the key's depth, the stability, the heel's and the toe's bars, the stem's
    anchorage and the key; with whether its members all pass. None where the heel or the toe needs compression steel or its bars do not
    fit."""
    if geo.cf_s > 0:
        from app.modules.structural.domain import retaining_wall_counterfort as cfw

        return cfw.complete(inp, ka, cover, geo, stem_ok, stem, df_min)
    if inp.sliding_resistance == "key":
        geo = _with(geo, key=key_depth(inp, geo, ka))
    st = stability(inp, geo, ka)
    act = heel_toe(inp, geo, st)
    top_ok, top_report = select_layer(inp, geo, st, act, cover, "top")
    bot_ok, bot_report = select_layer(inp, geo, st, act, cover, "bottom")
    top, bottom = top_ok or top_report, bot_ok or bot_report
    if top is None or bottom is None:
        return None
    anchor = stem_anchorage(inp, geo, stem, cover)
    key = select_key(inp, geo, cover, top.dia) if geo.key > 0 else None
    structural = (stem_ok is not None and top_ok is not None and bot_ok is not None and anchor[0] <= anchor[1] + anchor[2] + 1e-9
                  and (key is None or key.passes))
    return Design(geo, df_min, st, stem, act, top, bottom, anchor, key, structural and stable(inp, st, geo.B / 1000.0)), structural


def take_off(inp: RetainingWallInput, dz: Design, cover: float) -> tuple[float, float]:
    """The steel (kg) and the concrete (m3) of one panel of this wall, as its schedule and quantities give them."""
    from app.modules.structural.domain import retaining_wall_detailing as det

    if dz.cf is not None:
        from app.modules.structural.domain import retaining_wall_counterfort as cfw

        r = cfw.reinforcement_of(inp, dz, cover)
        q = det.counterfort_quantities(inp, r, det.counterfort_bar_schedule(inp, r))
        return q["steel_kg"], q["concrete_m3"]
    r = reinforcement_of(inp, dz, cover)
    q = det.quantities(inp, r, det.bar_schedule(inp, r))
    return q["steel_kg"], q["concrete_m3"]


def trial_key_depth(inp: RetainingWallInput) -> float:
    """The key's depth with which the base is sized: the deepest, or that entered (interpretation 194)."""
    return 0.0 if inp.sliding_resistance != "key" else float(inp.key_depth_mm) if inp.key_depth_mm is not None else KEY_MAX


def passing_toe(inp: RetainingWallInput, ka: float, cover: float, geo: Geometry, stem: Stem, B: float, df_min: float) -> Design | None:
    """At this width, the toes in 50 mm steps that keep the wall from overturning and sliding with the pressure under it within the safe
    pressure, in order of the least pressure, and the first at which the wall and its bars all pass; None where none does."""
    key = trial_key_depth(inp)
    ranked: list[tuple[float, float]] = []
    toe = MIN_PROJECTION
    while toe <= B - stem.tb - MIN_PROJECTION + 1e-9:
        q = quick(inp, _with(geo, toe=toe, heel=B - stem.tb - toe, key=key), ka)
        if q is not None:
            ranked.append((round(q, 9), toe))
        toe += STEP
    for _, toe in sorted(ranked):
        done = complete(inp, ka, cover, _with(geo, toe=toe, heel=B - stem.tb - toe), stem, stem, df_min)
        if done is not None and done[0].passes:
            return done[0]
    return None


def with_ribs(inp: RetainingWallInput, bw: float) -> RetainingWallInput:
    """The input with the counterforts' thickness bw, for sizing the base with them (interpretation 239); the input itself where it is the
    thickness entered."""
    return inp if bw == inp.counterfort_thickness_mm else inp.model_copy(update={"counterfort_thickness_mm": bw})


def top_of(inp: RetainingWallInput, stem: Any) -> float:
    """The stem's thickness at the top: as entered, or for a counterfort wall the uniform stem's (interpretation 208)."""
    return float(stem.tb) if inp.wall == "counterfort" else float(inp.stem_top_mm)


def wall_cost(inp: RetainingWallInput, steel_kg: float, concrete_m3: float) -> float:
    """A panel's cost in cubic metres of concrete: its concrete and its steel at the ratio entered (interpretation 205)."""
    return concrete_m3 + inp.steel_cost_ratio * steel_kg / 1000.0


def thinner(inp: RetainingWallInput, ka: float, cover: float, d0: Design) -> Design:
    """Down from d0's thickness in 50 mm steps, the base widened as it thins: at each thickness, from the width found at the one above
    (d0's at first) in 50 mm steps up to a quarter wider than d0, the first width at which a toe, tried in order of the least pressure,
    gives a wall that is stable and whose bars all pass; stopping at the first thickness with none. Of d0 and these walls, the one that
    costs least, its steel weighed against its concrete at the ratio entered; d0 at a tie (interpretation 205)."""
    s0, c0 = take_off(inp, d0, cover)
    best, least_cost = d0, wall_cost(inp, s0, c0)
    hr, tt = inp.retained_height_mm, inp.stem_top_mm
    widest = min(MAX_WIDTH, d0.geo.B * (1.0 + WIDEN))
    B, db = d0.geo.B, d0.geo.db - STEP
    while db >= MIN_BASE - 1e-9:
        df = founding(inp, db)
        if df < db - 1e-9:
            break
        geo = Geometry(hr, df, db, tt, tt, MIN_PROJECTION, MIN_PROJECTION, inp.backfill_slope_deg, 0.0, *cf_fields(inp))
        stem = select_stem(inp, geo, ka, cover)[0]
        if stem is None:
            break
        geo, found = _with(geo, tb=stem.tb, tt=top_of(inp, stem)), None
        while B <= widest + 1e-9:
            found = passing_toe(inp, ka, cover, geo, stem, B, d0.df_min)
            if found is not None:
                break
            B += STEP
        if found is None:
            break
        s, c = take_off(inp, found, cover)
        if wall_cost(inp, s, c) < least_cost - 1e-9:
            best, least_cost = replace(found, widened=(d0.geo.B, d0.geo.db, d0.geo.toe, s0, c0, s, c)), wall_cost(inp, s, c)
        db -= STEP
    return best


def search(inp: RetainingWallInput) -> Design | str:
    """The least base thickness at which the stem, the least base and its bars all pass, or a thinner, wider base that needs less steel
    and concrete (interpretation 205); with an entered thickness, its design as it is. A string is the reason it stops."""
    ka = ka_rankine(inp.phi_deg, inp.backfill_slope_deg)
    cover = effective_cover(inp)
    df_min = rankine_depth(inp.sbc_kn_m2, founding_soil(inp).gamma, founding_soil(inp).phi)
    entered = inp.base_thickness_mm is not None
    db = float(inp.base_thickness_mm) if entered else MIN_BASE
    reported: Design | None = None
    reason = ""
    while db <= MAX_THICKNESS + 1e-9:
        df = founding(inp, db)
        if df < db - 1e-9:
            break
        geo = Geometry(inp.retained_height_mm, df, db, inp.stem_top_mm, inp.stem_top_mm, MIN_PROJECTION, MIN_PROJECTION, inp.backfill_slope_deg,
                       0.0, *cf_fields(inp))
        stem_ok, stem_report = select_stem(inp, geo, ka, cover)
        stem = stem_ok or stem_report
        if stem is None:
            reason = ("The stem's thickness entered needs compression steel, or its bars do not fit: increase it or leave it blank."
                      if inp.stem_base_mm is not None else "No stem up to 2 m thick passes at its base: check the earth's height and the loads.")
            if entered:
                return reason
            db += STEP
            continue
        given = inp.toe_mm is not None and inp.heel_mm is not None
        bw, tried = float(inp.counterfort_thickness_mm), set()
        while True:
            if given:
                toe, heel = float(inp.toe_mm), float(inp.heel_mm)  # type: ignore[arg-type]
            else:
                sized = size_base(with_ribs(inp, bw), ka, inp.retained_height_mm, df, db, top_of(inp, stem), stem.tb, trial_key_depth(inp))
                if sized is None:
                    return (f"No base up to {MAX_WIDTH / 1000:.0f} m wide keeps the wall from overturning and sliding with the pressure under it "
                            "within the safe bearing pressure: check the soil's friction and bearing pressure, or enter the base.")
                toe, heel = sized
            done = complete(inp, ka, cover, _with(geo, tb=stem.tb, tt=top_of(inp, stem), toe=toe, heel=heel), stem_ok, stem, df_min)
            # a counterfort wall sized with counterforts thinner than its own and not stable with them: sized again with theirs, until it is
            # stable or their thickness repeats (interpretation 239)
            if given or done is None or done[0].cf is None or not done[0].cf.rib.passes or stable(inp, done[0].st, done[0].geo.B / 1000.0):
                break
            tried.add(bw)
            bw = done[0].cf.rib.bw
            if bw in tried:
                break
        if done is None:
            reason = ("The base's thickness entered needs compression steel at a face of the stem, or its bars do not fit: increase it or leave it blank."
                      if entered else "No base up to 2 m thick passes: the bars across it need compression steel or do not fit.")
            if entered:
                return reason
            db += STEP
            continue
        design, structural = done
        if entered:
            return design
        if structural:
            free = inp.toe_mm is None and inp.heel_mm is None and design.passes
            return thinner(inp, ka, cover, design) if free else design
        if reported is None:
            reported = design
        reason = ("No counterfort up to 1 m thick carries the pressure on a spacing with its bars in one layer: enter a smaller spacing of "
                  "the counterforts." if design.cf is not None and not design.cf.rib.passes else "")
        db += STEP
    if reported is not None and inp.founding_depth_mm is not None:
        return reported
    return reason or "No base up to 2 m thick passes: check the earth's height, the soil and the loads."


def design_retaining_wall(inp: RetainingWallInput) -> dict[str, Any]:
    from app.modules.structural.domain import retaining_wall_detailing

    sheet = CalcSheet()
    fck, fy = float(inp.fck), float(inp.fy)
    gs, q, phi, beta = inp.soil_unit_weight_kn_m3, inp.surcharge_kn_m2, inp.phi_deg, inp.backfill_slope_deg
    cover = effective_cover(inp)
    ka = ka_rankine(phi, beta)
    prof, lys, front = profiled(inp), soils(inp), founding_soil(inp)

    sheet.section("1. Materials and durability")
    sheet.step("Input", "Concrete grade and steel", "f_ck, f_y", "", f"M{inp.fck}, Fe {inp.fy}", "")
    sheet.check("grade", f"{REF}, Table 5", f"Minimum grade for {inp.exposure.replace('_', ' ')} exposure",
                "f_ck", fck, ">=", "f_ck,min", is456.min_grade(inp.exposure), "N/mm2", 0, ratio=False)
    sheet.step("Input" if inp.clear_cover_mm is not None else f"{REF}, Cl. 26.4.2.2", "Clear cover, every face in contact with the earth "
               "(interpretation 166)", "c", "", cover, "mm", 0)
    sheet.check("cover", f"{REF}, Cl. 26.4.2.2", "Cover in a footing, and not less than Table 16", "c", cover, ">=", "c_min",
                max(FOOTING_MIN_COVER, is456.nominal_cover(inp.exposure)), "mm", 0, ratio=False)

    sheet.section("2. Earth pressure")
    if prof:
        if beta:
            sheet.step("Input", "Slope of the backfill, the layers parallel to its surface and measured down from it (interpretation 212)", "beta",
                       "", beta, "deg", 1)
        for i, ly in enumerate(lys):
            name = f"Layer {i + 1}" if len(lys) > 1 else "Soil"
            where = (f"from {_n(ly.top * 1000, 0)} to {_n(ly.bottom * 1000, 0)} mm below the top of the backfill" if math.isfinite(ly.bottom) else
                     f"from {_n(ly.top * 1000, 0)} mm below the top of the backfill, on below the base: the soil in front and under the base"
                     if len(lys) > 1 else "behind the wall, in front of it and under the base" + ("" if beta else "; the backfill level"))
            sheet.step("Input", f"{name}, {where}: unit weight, angle of internal friction, effective cohesion (interpretation 204)",
                       "gamma, phi, c'", "", f"{_n(ly.gamma, 1)} kN/m3, {_n(ly.phi, 1)} deg, {_n(ly.c, 1)} kN/m2", "")
            if beta:
                sheet.step(RANKINE, f"{name}: coefficient of active pressure for the backfill sloping at beta, parallel to the slope (interpretation "
                           "212)", "K_a = cos beta (cos beta - sqrt(cos^2 beta - cos^2 phi)) / (cos beta + sqrt(cos^2 beta - cos^2 phi))",
                           f"phi = {_n(ly.phi, 1)}, beta = {_n(beta, 1)}", ka_rankine(ly.phi, beta), "", 4)
            else:
                sheet.step(RANKINE, f"{name}: coefficient of active pressure, level backfill", "K_a = (1 - sin phi) / (1 + sin phi)",
                           f"(1 - sin {_n(ly.phi, 1)}) / (1 + sin {_n(ly.phi, 1)})", ly.ka, "", 4)
        if any(ly.c > 0 for ly in lys) and beta:
            sheet.step(RANKINE, "Active pressure y below the top of the backfill, parallel to the slope: in a cohesive layer Rankine's for a "
                       "cohesive soil under a slope (Mazindrani and Ganjali, as commonly published), nought above the tension crack and not less "
                       f"than an equivalent fluid's of {_n(MIN_FLUID, 0)} kN/m3; in a cohesionless layer K_a s (interpretations 204, 212)",
                       "p_a = max(cos beta / cos^2 phi (2 s cos^2 beta + 2 c' cos phi sin phi - sqrt(4 s^2 cos^2 beta (cos^2 beta - cos^2 phi) "
                       f"+ 4 c'^2 cos^2 phi + 8 c' s cos^2 beta sin phi cos phi)) - s cos beta, 0; {_n(MIN_FLUID, 0)} y), s = sigma'_v + q",
                       "", "", "")
            if lys[0].c > 0:
                sheet.step(RANKINE, "Depth of the tension crack, where s = sigma'_v + q = 2 c' / sqrt(K_a), as for a level backfill, with the "
                           "surcharge and without it (interpretation 212)", "z_c", "",
                           f"{_n(tension_crack(inp, q) * 1000, 0)}, {_n(tension_crack(inp, 0.0) * 1000, 0)}", "mm")
        elif any(ly.c > 0 for ly in lys):
            sheet.step(RANKINE, "Active pressure y below the top of the backfill, Rankine and Bell's: nought above the tension crack, and in a "
                       f"cohesive layer not less than an equivalent fluid's of {_n(MIN_FLUID, 0)} kN/m3 (interpretation 204)",
                       f"p_a = max(K_a (sigma'_v + q) - 2 c' sqrt(K_a), 0; {_n(MIN_FLUID, 0)} y where c' > 0)", "", "", "")
            if lys[0].c > 0:
                sheet.step(RANKINE, "Depth of the tension crack, where K_a (sigma'_v + q) = 2 c' sqrt(K_a), with the surcharge and without it "
                           "(interpretation 204)", "z_c", "", f"{_n(tension_crack(inp, q) * 1000, 0)}, {_n(tension_crack(inp, 0.0) * 1000, 0)}", "mm")
        else:
            sheet.step(RANKINE, "Active pressure y below the top of the backfill, each layer's K_a on the vertical stress there"
                       + (", parallel to the slope (interpretations 204, 212)" if beta else " (interpretation 204)"), "p_a = K_a (sigma'_v + q)", "", "", "")
    else:
        sheet.step("Input", "Soil: unit weight, angle of internal friction, slope of the backfill", "gamma, phi, beta", "",
                   f"{_n(gs, 1)} kN/m3, {_n(phi, 1)} deg, {_n(beta, 1)} deg", "")
    if prof:
        pass
    elif beta:
        sheet.step(RANKINE, "Coefficient of active pressure for a backfill sloping at beta, the pressure parallel to the slope",
                   "K_a = cos beta (cos beta - sqrt(cos^2 beta - cos^2 phi)) / (cos beta + sqrt(cos^2 beta - cos^2 phi))", "", ka, "", 4)
    else:
        sheet.step(RANKINE, "Coefficient of active pressure, level backfill", "K_a = (1 - sin phi) / (1 + sin phi)",
                   f"(1 - sin {_n(phi, 1)}) / (1 + sin {_n(phi, 1)})", ka, "", 4)
    if q:
        sheet.step(RANKINE, "Surcharge as an equivalent height of soil (interpretation 167)", "h_s = q / gamma", f"{_n(q, 1)} / {_n(gs, 1)}",
                   q / gs * 1000.0, "mm", 0)
    wet = inp.water == "water_table"
    hw = inp.water_table_mm
    if wet and len(lys) > 1:
        sheet.step("Input", "Water table behind the wall, level, below the top of the backfill at the wall; each layer's unit weight below it",
                   "h_w, gamma_sat", "", f"{_n(hw, 0)} mm; " + ", ".join(f"{_n(ly.gsat, 1)}" for ly in lys) + " kN/m3", "")
        sheet.step("IS 875 (Part 1):1987", "Unit weight of water", "gamma_w", "", WATER, "kN/m3", 2)
        sheet.step(RANKINE, "Submerged unit weight of each layer below the water table, for the soil's effective stress (interpretations 199, 204)",
                   "gamma' = gamma_sat - gamma_w", "", ", ".join(f"{_n(ly.gsat - WATER, 2)}" for ly in lys), "kN/m3")
    elif wet:
        sheet.step("Input", "Water table behind the wall, level, below the top of the backfill at the wall; the soil's unit weight below it",
                   "h_w, gamma_sat", "", f"{_n(hw, 0)} mm, {_n(inp.saturated_unit_weight_kn_m3, 1)} kN/m3", "")
        sheet.step("IS 875 (Part 1):1987", "Unit weight of water", "gamma_w", "", WATER, "kN/m3", 2)
        sheet.step(RANKINE, "Submerged unit weight below the water table, for the soil's effective stress (interpretation 199)",
                   "gamma' = gamma_sat - gamma_w", f"{_n(inp.saturated_unit_weight_kn_m3, 1)} - {_n(WATER, 2)}", submerged(inp), "kN/m3", 2)
    found = search(inp)
    if isinstance(found, str):
        return _stopped(sheet, found)
    dz = found
    geo, st, stem, act, top, bottom = dz.geo, dz.st, dz.stem, dz.act, dz.top, dz.bottom
    B_m = geo.B / 1000.0
    if any(c.v <= 0 for c in st.cases(B_m)):
        return _stopped(sheet, "The uplift under the base is more than the weight of the wall and the soil over its heel: lengthen the heel, thicken the "
                               "base, or lower the water table.")
    s_phi = math.sin(math.radians(front.phi))
    sheet.step(RANKINE, "Least depth of the base below the ground in front" + (", of the deepest layer, its cohesion left out (interpretation 204)"
               if len(lys) > 1 else ", the cohesion left out (interpretation 204)" if prof else ""),
               "D_f,min = (q_s / gamma) ((1 - sin phi) / (1 + sin phi))^2",
               f"({_n(inp.sbc_kn_m2, 0)} / {_n(front.gamma, 1)}) x ((1 - {_n(s_phi, 4)}) / (1 + {_n(s_phi, 4)}))^2", dz.df_min, "mm", 0)
    if inp.founding_depth_mm is None:
        sheet.step("Selected", "Depth of the base: Rankine's least depth and not less than the base's thickness, in 50 mm steps", "D_f", "", geo.df, "mm", 0)
    else:
        sheet.step("Input", "Depth of the base below the ground in front", "D_f", "", geo.df, "mm", 0)
    sheet.check("founding", RANKINE, "Depth of the base below the ground in front, against Rankine's least depth", "D_f", geo.df, ">=", "D_f,min",
                dz.df_min, "mm", 0, ratio=False)
    sheet.step("Geometry", "Height from the underside of the base to the backfill at the wall, and of the stem above the base", "H = h_r + D_f, h = H - D_b",
               f"{_n(inp.retained_height_mm, 0)} + {_n(geo.df, 0)}; H - {_n(geo.db, 0)}", f"{_n(geo.H, 0)}, {_n(geo.h, 0)}", "mm")

    # ------------------------------------------------------------------ dimensions
    sheet.section("3. Dimensions")
    how = "Input" if inp.base_thickness_mm is not None else "Selected"
    wd = dz.widened
    if wd is not None:
        b0, t0, _, s0, c0, s1, c1 = wd
        sheet.step("Selected", "The least base thickness at which the stem, the base and its bars pass, from 300 mm in 50 mm steps, at "
                   "the least width that keeps the wall stable with the toe of the most even pressure: its steel and concrete a panel",
                   "D_b,0, B_0; W_s,0, V_c,0", "",
                   f"{_n(t0, 0)}, {_n(b0, 0)} mm; {_n(s0, 1)} kg, {_n(c0, 3)} m3", "")
        sheet.step("Selected", "Base thickness: each 50 mm thinner while a wall passes, the base widened as it thins up to a quarter wider "
                   "than that, the cheapest with the steel weighed at the ratio entered, r m3 of concrete to the tonne (interpretation "
                   "205)", "V_c + r W_s < V_c,0 + r W_s,0",
                   f"{_n(c1, 3)} + {_n(inp.steel_cost_ratio, 1)} x {_n(s1 / 1000.0, 4)} = {_n(wall_cost(inp, s1, c1), 3)} < "
                   f"{_n(c0, 3)} + {_n(inp.steel_cost_ratio, 1)} x {_n(s0 / 1000.0, 4)} = {_n(wall_cost(inp, s0, c0), 3)}", geo.db, "mm", 0)
    else:
        sheet.step(how, "Base thickness: the least in 50 mm steps from 300 mm at which the stem, the base and its bars pass" if how == "Selected"
                   else "Base thickness", "D_b", "", geo.db, "mm", 0)
    if dz.cf is not None:
        from app.modules.structural.domain import retaining_wall_counterfort as cfw

        cfw.dimension_steps(sheet, inp, dz)
    else:
        sheet.step("Input", "Stem thickness at the top", "t_t", "", geo.tt, "mm", 0)
        sheet.step("Input" if inp.stem_base_mm is not None else "Selected", "Stem thickness at the base: the least in 50 mm steps that passes at "
                   "its base, then the smallest bar" if inp.stem_base_mm is None else "Stem thickness at the base", "t_b", "", geo.tb, "mm", 0)
    if inp.toe_mm is None and wd is not None:
        sheet.step("Selected", "Base: the first width in 50 mm steps, from that found at the thickness above, at which a toe (toe and heel "
                   "at least 300 mm), tried in order of the most even pressure among those that pass overturning, sliding and the pressure "
                   "under the base, gives bars that pass (interpretation 205)", "B = toe + t_b + heel",
                   f"{_n(geo.toe, 0)} + {_n(geo.tb, 0)} + {_n(geo.heel, 0)}", geo.B, "mm", 0)
    elif inp.toe_mm is None:
        sheet.step("Selected", "Base: the least width in 50 mm steps that passes overturning, sliding and the pressure under it, and the toe "
                   "(toe and heel at least 300 mm) with the most even pressure", "B = toe + t_b + heel",
                   f"{_n(geo.toe, 0)} + {_n(geo.tb, 0)} + {_n(geo.heel, 0)}", geo.B, "mm", 0)
    else:
        sheet.step("Input", "Base: toe, stem and heel", "B = toe + t_b + heel", f"{_n(geo.toe, 0)} + {_n(geo.tb, 0)} + {_n(geo.heel, 0)}", geo.B, "mm", 0)

    # ------------------------------------------------------------------ stability
    sheet.section("4. Stability")
    sheet.step(RANKINE, "Height of the vertical plane through the heel's end, from the underside of the base to the backfill (interpretation 167)",
               "H_v = H + heel tan beta", f"{_n(geo.H, 0)} + {_n(geo.heel, 0)} x tan {_n(beta, 1)}", geo.hv, "mm", 0)
    hf, hu = heads(inp, geo)
    zv = hw / 1000.0 + geo.rise / 1000.0
    if prof:
        pts = pressure_points(inp, st.hv, 0.0, water_depth(inp) + geo.rise / 1000.0)
        sheet.step(RANKINE, "Active pressure on that plane without the surcharge" + (", parallel to the slope" if beta else "") + ", at the ends of "
                   "each layer" + (" and at the water table" if wet and hu > 0 else "") + (", and along a curved pressure" if any(curved(inp, ly) for ly in lys)
                   else "") + ": depth y (m) below the surface there and p_a (kN/m2), above and below each boundary (interpretation 204"
                   + (", 212)" if beta else ")"), "p_a(y)", "; ".join(f"{_n(y, 3)}: {_n(v, 2)}" for y, v in pts), pts[-1][1], "kN/m2", 2)
        sheet.step(RANKINE, "Thrust of the soil on that plane" + (", inclined at beta" if beta else "") + ": the area of its pressure diagram without "
                   "the surcharge (interpretation 204)", "P_s = int p_a dy, q = 0", "", st.p_s, "kN", 2)
    elif wet and hu > 0:
        dw = st.hv - zv
        sheet.step(RANKINE, "Effective thrust of the soil on that plane, inclined at beta: gamma above the water table, z_w below the "
                   "surface there, and gamma' below it (interpretation 199)", "P_s = K_a (gamma z_w^2/2 + gamma z_w d_w + gamma' d_w^2/2)",
                   f"z_w = {_n(zv, 3)}, d_w = {_n(dw, 3)}", st.p_s, "kN", 2)
    else:
        sheet.step(RANKINE, "Thrust of the soil on that plane, inclined at beta, at H_v/3", "P_s = K_a gamma H_v^2 / 2",
                   f"{_n(ka, 4)} x {_n(gs, 1)} x {_n(st.hv, 3)}^2 / 2", st.p_s, "kN", 2)
    if q and prof:
        sheet.step(RANKINE, "Thrust of the surcharge: the area of the pressure diagram with it, less that without (interpretation 204)",
                   "P_q = int p_a dy - P_s", "", st.p_q, "kN", 2)
    elif q:
        sheet.step(RANKINE, "Thrust of the surcharge, inclined at beta, at H_v/2", "P_q = K_a q H_v", f"{_n(ka, 4)} x {_n(q, 1)} x {_n(st.hv, 3)}",
                   st.p_q, "kN", 2)
    if wet:
        sheet.step("Statics", "Head of water over the base's underside at the heel's end; at the toe's end the same, but not above the ground "
                   "in front (interpretation 200)", "h_u = H - h_w, h_f = min(h_u, D_f)", f"{_n(geo.H, 0)} - {_n(hw, 0)}",
                   f"{_n(hu * 1000, 0)}, {_n(hf * 1000, 0)}", "mm")
        sheet.step("Statics", "Thrust of the water on that plane, horizontal, at h_u/3 (interpretation 199)", "P_w = gamma_w h_u^2 / 2",
                   f"{_n(WATER, 2)} x {_n(hu, 3)}^2 / 2", st.pw, "kN", 2)
    sheet.step("Statics", "Horizontal thrust", "P_H = (P_s + P_q) cos beta" + (" + P_w" if wet else ""), "", st.ph, "kN", 2)
    for ld in st.loads:
        sheet.step("IS 875 (Part 1):1987" if ld.key in ("stem", "stem_taper", "base", "soil", "slope", "counterfort") else "Statics",
                   f"{ld.label}{'' if ld.dead else ' (imposed)'}", "W, at x from the toe", f"x = {_n(ld.x, 3)} m", ld.w, "kN", 2)
    if wet:
        sheet.step("Statics", "Uplift under the base, linear from h_f at the toe's end to h_u at the heel's (interpretation 200)",
                   "U = gamma_w (h_f + h_u) B / 2", f"{_n(WATER, 2)} x ({_n(hf, 3)} + {_n(hu, 3)}) x {_n(B_m, 3)} / 2", st.u, "kN", 2)
        sheet.step("Statics", "Its distance from the toe", "x_u = B (h_f + 2 h_u) / (3 (h_f + h_u))", "",
                   st.mo_u / st.u * 1000.0 if st.u > 0 else 0.0, "mm", 0)
        sheet.step("Statics", "Overturning moments about the toe: of the soil's thrust, the surcharge's, the water's and the uplift",
                   "M_o,s, M_o,q, M_o,w = P_w h_u/3, M_o,u = U x_u", "",
                   f"{_n(st.mo_d, 2)}, {_n(st.mo_q, 2)}, {_n(st.mo_w, 2)}, {_n(st.mo_u, 2)}", "kN m")
    elif prof:
        sheet.step("Statics", "Overturning moments about the toe: of the soil's thrust, from its diagram, and of the surcharge's, that with it "
                   "less that without (interpretation 204)", "M_o,s = int p_a (H_v - y) dy, M_o,q", "", f"{_n(st.mo_d, 2)}, {_n(st.mo_q, 2)}", "kN m")
    else:
        sheet.step("Statics", "Overturning moments about the toe: of the soil's thrust and of the surcharge's",
                   "M_o,s = P_s cos beta H_v/3, M_o,q = P_q cos beta H_v/2", "", f"{_n(st.mo_d, 2)}, {_n(st.mo_q, 2)}", "kN m")
    sheet.step(f"{REF}, Cl. 20.1", "Restoring moment of the dead loads about the toe; the surcharge's weight left out", "M_r = sum W x", "", st.mr_d, "kN m", 2)
    if wet:
        sheet.check("overturning", f"{REF}, Cl. 20.1", "Overturning: 1.2 times the moments of the earth, the water and the uplift, and 1.4 times "
                    "the surcharge's, against 0.9 times the restoring moment (interpretations 168, 200)", "1.2 (M_o,s + M_o,w + M_o,u) + 1.4 M_o,q",
                    st.overturning, "<=", "0.9 M_r", st.restoring, "kN m", 2)
    else:
        sheet.check("overturning", f"{REF}, Cl. 20.1", "Overturning: 1.2 times the earth's moment and 1.4 times the surcharge's, against 0.9 times "
                    "the restoring moment (interpretation 168)", "1.2 M_o,s + 1.4 M_o,q", st.overturning, "<=", "0.9 M_r", st.restoring, "kN m", 2)
    mode = inp.sliding_resistance
    normal, normal_sub = ("(0.9 sum W_d - U)", f"({_n(0.9 * st.w_d, 2)} - {_n(st.u, 2)})") if wet else ("0.9 sum W_d", f"0.9 x {_n(st.w_d, 2)}")
    front_wet = wet and front_water(inp) < (geo.df + geo.key) / 1000.0
    if mode == "friction":
        sheet.step(f"{REF}, Cl. 20.2", "Resistance to sliding: friction on 0.9 times the dead loads" + (", less the uplift" if wet else "") +
                   "; the passive pressure in front left out (interpretation 168" + (", 200)" if wet else ")"), f"R = mu {normal}",
                   f"{_n(inp.friction, 2)} x {normal_sub}", st.resistance, "kN", 2)
    else:
        kp = front.kp
        df_m, db_m, a_m = geo.df / 1000.0, geo.db / 1000.0, geo.key / 1000.0
        sheet.step(RANKINE, "Coefficient of passive pressure, the ground in front level" + (", of the deepest layer, its cohesion left out "
                   "(interpretation 204)" if len(lys) > 1 else ", the cohesion left out (interpretation 204)" if prof else ""),
                   "K_p = (1 + sin phi) / (1 - sin phi)", f"(1 + {_n(s_phi, 4)}) / (1 - {_n(s_phi, 4)})", kp, "", 4)
        if front_wet:
            sheet.step("Statics", "Water table in front, below the ground there: level with that behind, and not above the ground "
                       "(interpretation 200)", "z_f = max(h_w - h_r, 0)", "", front_water(inp) * 1000.0, "mm", 0)
        if mode == "passive" and front_wet:
            sheet.step(RANKINE, "Passive thrust of the soil in front on the base's front face, from D_f - D_b to D_f below the ground, on its "
                       "effective stress, gamma' below the water table (interpretations 193, 200)", "P_p = K_p int sigma'_v dz", "", st.pp, "kN", 2)
        elif mode == "passive":
            sheet.step(RANKINE, "Passive thrust of the soil in front on the base's front face, from D_f - D_b to D_f below the ground "
                       "(interpretation 193)", "P_p = K_p gamma D_b (2 D_f - D_b) / 2",
                       f"{_n(kp, 4)} x {_n(front.gamma, 1)} x {_n(db_m, 3)} x (2 x {_n(df_m, 3)} - {_n(db_m, 3)}) / 2", st.pp, "kN", 2)
        elif geo.key == 0:
            sheet.step("Selected", "Shear key: none, friction alone being safe against sliding (interpretation 194)", "a", "", "none", "")
        else:
            sheet.step("Input" if inp.key_depth_mm is not None else "Selected", "Shear key below the stem: its depth below the base" +
                       ("" if inp.key_depth_mm is not None else ", the least in 50 mm steps from 150 to 600 mm that makes the wall safe against sliding") +
                       " (interpretation 194)", "a", "", geo.key, "mm", 0)
            if front_wet:
                sheet.step(RANKINE, "Passive thrust of the soil in front on the key's front face, from D_f to D_f + a below the ground, on its "
                           "effective stress, gamma' below the water table (interpretations 193, 200)", "P_p = K_p int sigma'_v dz", "", st.pp, "kN", 2)
            else:
                sheet.step(RANKINE, "Passive thrust of the soil in front on the key's front face, from D_f to D_f + a below the ground "
                           "(interpretation 193)", "P_p = K_p gamma a (2 D_f + a) / 2",
                           f"{_n(kp, 4)} x {_n(front.gamma, 1)} x {_n(a_m, 3)} x (2 x {_n(df_m, 3)} + {_n(a_m, 3)}) / 2", st.pp, "kN", 2)
        sheet.step(f"{REF}, Cl. 20.2", "Resistance to sliding: friction on 0.9 times the dead loads" + (", less the uplift," if wet else ",") +
                   " and 0.9 times the passive thrust (interpretation 193" + (", 200)" if wet else ")"), f"R = mu {normal} + 0.9 P_p",
                   f"{_n(inp.friction, 2)} x {normal_sub} + 0.9 x {_n(st.pp, 2)}", st.resistance, "kN", 2)
    sheet.check("sliding", f"{REF}, Cl. 20.2", "Factor of safety against sliding", "R / P_H", st.fs, ">=", "1.4", SLIDING, "", 2)

    sheet.section("5. Pressure under the base")
    cases = st.cases(B_m)
    for c in cases:
        sheet.step("Statics", f"Resultant, {c.name}: its distance from the toe and its eccentricity",
                   "V = sum W - U, x = (sum W x - M_o) / V, e = B/2 - x" if wet else "x = (sum W x - M_o) / V, e = B/2 - x",
                   f"V = {_n(c.v, 2)} kN, sum W x - M_o = {_n(c.m, 2)} kN m", f"{_n(c.xbar * 1000, 0)}, {_n(c.e * 1000, 0)}", "mm")
        sheet.step("Statics", f"Pressure at the toe and at the heel, {c.name}", "q = V/B (1 +/- 6 e/B)", "", f"{_n(c.q_toe, 2)}, {_n(c.q_heel, 2)}", "kN/m2")
    worst_e = max(cases, key=lambda c: abs(c.e))
    sheet.check("middle_third", "Statics", f"Resultant within the middle third, no tension under the base ({worst_e.name}; interpretation 169)", "|e|",
                abs(worst_e.e) * 1000.0, "<=", "B/6", geo.B / 6.0, "mm", 0)
    worst_q = max(cases, key=lambda c: c.q_max)
    sheet.check("bearing", "Statics", f"Largest pressure under the base within the safe bearing pressure ({worst_q.name})", "q_max", worst_q.q_max, "<=",
                "q_s", inp.sbc_kn_m2, "kN/m2", 2)

    # ------------------------------------------------------------------ the earthquake
    n = 6
    quake = inp.earthquake == "seismic"
    eq_cases: list[Pressure] = []
    if quake:
        sheet.section(f"{n}. Earthquake")
        n += 1
        ah, av = inp.alpha_h, quake_alpha_v(inp)
        sheet.step("Input", "Horizontal seismic coefficient for the wall, from IS 1893 for the site", "alpha_h", "", ah, "", 3)
        if inp.alpha_v is None:
            sheet.step(QUAKE_GENERAL, "Vertical seismic coefficient, two-thirds of the horizontal (interpretation 201)", "alpha_v = (2/3) alpha_h",
                       f"(2/3) x {_n(ah, 3)}", av, "", 4)
        else:
            sheet.step("Input", "Vertical seismic coefficient", "alpha_v", "", av, "", 3)
        sheet.step(QUAKE, "The two cases: gravity times (1 + alpha_v) and (1 - alpha_v), each with the horizontal acceleration towards the front, "
                   "and each checked (interpretation 201)", "", "", "", "")
        for key, f, y in st.quakes[0].inertia:
            sheet.step(QUAKE, f"Inertia of the {_LABELS[key][0].lower()}{_LABELS[key][1:]}, horizontal, at its centroid (interpretation 202)",
                       "alpha_h W, at y above the base's underside", f"y = {_n(y, 3)} m", f, "kN", 2)
        sheet.step("Statics", "Inertia of the wall and the soil over the heel", "P_I = sum alpha_h W", "", st.quakes[0].pe, "kN", 2)
        zr = hw / 1000.0 + geo.rise / 1000.0  # the water table below the surface at the heel's plane
        wet_plane = wet and st.hv > zr
        f_all = overburden(inp, zr, 0.0, st.hv, 0.0)[0]
        f_dry, h_dry = overburden(inp, zr, 0.0, min(st.hv, zr), 0.0)[0], min(st.hv, zr)
        spans_wet = wet and mode != "friction" and front_water(inp) < (geo.df + (geo.key if mode == "key" else 0.0)) / 1000.0
        if wet and prof:
            sheet.step(QUAKE, "Below the water table the soil's water moves with it: the inertia of its saturated weight acts on its buoyant "
                       "weight, and the water has no pressure of its own beyond the hydrostatic; each layer's (interpretations 211, 212)",
                       "gamma_sat / gamma'", "", ", ".join(_n(quake_wet_ratio(inp, ly), 4) for ly in lys), "")
        elif wet:
            gsat, gsub = inp.saturated_unit_weight_kn_m3, submerged(inp)
            sheet.step(QUAKE, "Below the water table the soil's water moves with it: the inertia of its saturated weight acts on its buoyant "
                       "weight, and the water has no pressure of its own beyond the hydrostatic (interpretation 211)", "gamma_sat / gamma'",
                       f"{_n(gsat, 2)} / {_n(gsub, 2)}", quake_wet_ratio(inp), "", 4)
            sheet.step("Statics", "The water's thrust and the uplift in the earthquake's cases: hydrostatic, as in the static case (interpretation "
                       "211)", "P_w, U", "", f"{_n(st.pw, 2)}, {_n(st.u, 2)}", "kN")
        cohesive = prof and any(ly.c > 0 for ly in lys)
        if cohesive:
            sheet.step(QUAKE, "Active pressure with cohesion in the earthquake: a trial wedge's thrust from its cohesion, c' L cos phi / "
                       "cos(alpha - phi - beta) on its plane at alpha, holds neither alpha_h nor alpha_v, so the earthquake raises the pressure "
                       "of interpretations 204 and 212 as it raises a cohesionless layer's of the same phi, by (C_a - K_a) on the effective "
                       f"stress and the surcharge; nought above the tension crack, and in a cohesive layer not less than {_n(MIN_FLUID, 0)} y "
                       "raised in the ratio C_a / K_a (interpretation 241)",
                       f"p_a,e = max(p_a + (C_a - K_a)(sigma'_v + q), 0; {_n(MIN_FLUID, 0)} y C_a / K_a where c' > 0), C_a' below the water table",
                       "", "", "")
        for sit in st.quakes:
            sg = "+" if sit.sign > 0 else "-"
            lam = math.degrees(quake_lambda(inp, sit.sign))
            sheet.step(QUAKE, f"Seismic inclination, (1 {sg} alpha_v)", f"lambda = atan(alpha_h / (1 {sg} alpha_v))",
                       f"atan({_n(ah, 3)} / (1 {sg} {_n(av, 4)}))", lam, "deg", 3)
            ca_form = (f"C_a = (1 {sg} alpha_v) cos^2(phi - lambda) / (cos lambda cos(beta + lambda) (1 + sqrt(sin(phi + beta) sin(phi - beta - "
                       "lambda) / (cos beta cos(beta + lambda))))^2)")
            if prof:  # each layer on its own phi, C_a' below the water table (interpretation 212)
                for i, ly in enumerate(lys):
                    c_d, c_w = sit.ca_layers[i]
                    sheet.step(QUAKE, f"Layer {i + 1}: coefficient of active pressure in the earthquake, (1 {sg} alpha_v), on the heel's plane with "
                               "delta = beta, its own phi (interpretations 201, 212)", ca_form,
                               f"phi = {_n(ly.phi, 1)}, beta = {_n(beta, 1)}, lambda = {_n(lam, 3)}", c_d, "", 4)
                    if wet_plane and ly.bottom > zr and ly.top < st.hv:
                        lam_w = math.degrees(quake_lambda_wet(inp, sit.sign, ly))
                        sheet.step(QUAKE, f"Layer {i + 1}: below the water table, the same form with lambda' = atan(gamma_sat / gamma' alpha_h / "
                                   f"(1 {sg} alpha_v)) (interpretations 211, 212)", "C_a'", f"lambda' = {_n(lam_w, 3)}", c_w, "", 4)
                if cohesive:
                    if lys[0].c > 0:
                        sheet.step(QUAKE, f"Depth of the tension crack in the earthquake, (1 {sg} alpha_v), where p_a,e meets nought, with the "
                                   "surcharge and without it (interpretation 241)", "z_c,e", "",
                                   f"{_n(tension_crack(inp, q, sit.sign) * 1000, 0)}, {_n(tension_crack(inp, 0.0, sit.sign) * 1000, 0)}", "mm")
                    sheet.step(QUAKE, "Dynamic increment of the soil's thrust, inclined at beta, at H_v/2: the earthquake's pressure on the heel's "
                               "plane without the surcharge, less the static (interpretation 241)", "dP_s = int p_a,e dz - int p_a dz (q = 0)", "",
                               sit.dp_s, "kN", 2)
                    if q:
                        sheet.step(QUAKE, "Dynamic increment of the surcharge's thrust, inclined at beta, at 2 H_v/3: the earthquake's share of "
                                   "the surcharge, the thrust with it less that without, less the static's share (interpretations 204, 241)",
                                   "dP_q = (int p_a,e dz)_q - (int p_a,e dz)_0 - P_q", "", sit.dp_q, "kN", 2)
                else:
                    sheet.step(QUAKE, "Dynamic increment of the soil's thrust, inclined at beta, at H_v/2: each layer's C_a on its effective stress"
                               + (", C_a' below the water table" if wet_plane else "") + ", less the static on its K_a (interpretation 212)",
                               "dP_s = sum (C_a - K_a) int sigma'_v dz", "", sit.dp_s, "kN", 2)
                    if q:
                        sheet.step(QUAKE, "Dynamic increment of the surcharge's thrust, inclined at beta, at 2 H_v/3 (interpretation 212)",
                                   "dP_q = q sum (C_a - K_a) dz", "", sit.dp_q, "kN", 2)
            else:
                sheet.step(QUAKE, f"Coefficient of active pressure in the earthquake, (1 {sg} alpha_v), on the heel's plane with delta = beta "
                           "(interpretation 201)", ca_form, f"phi = {_n(phi, 1)}, beta = {_n(beta, 1)}, lambda = {_n(lam, 3)}", sit.ca, "", 4)
            if prof:
                pass
            elif wet_plane:
                lam_w = math.degrees(quake_lambda_wet(inp, sit.sign))
                sheet.step(QUAKE, f"Seismic inclination of the submerged soil, (1 {sg} alpha_v) (interpretation 211)",
                           f"lambda' = atan(gamma_sat / gamma' alpha_h / (1 {sg} alpha_v))",
                           f"atan({_n(quake_wet_ratio(inp), 4)} x {_n(ah, 3)} / (1 {sg} {_n(av, 4)}))", lam_w, "deg", 3)
                sheet.step(QUAKE, f"Coefficient of active pressure below the water table, (1 {sg} alpha_v): the same form with lambda' (interpretation "
                           "211)", "C_a'", f"lambda' = {_n(lam_w, 3)}", sit.ca_w, "", 4)
                sheet.step(QUAKE, "Dynamic increment of the soil's thrust, inclined at beta, at H_v/2: C_a on the effective stress above the water "
                           "table and C_a' below it, less the static (interpretation 211)",
                           "dP_s = C_a int_dry sigma'_v dz + C_a' int_wet sigma'_v dz - K_a int sigma'_v dz",
                           f"int_dry = {_n(f_dry, 2)}, int_wet = {_n(f_all - f_dry, 2)} kN/m", sit.dp_s, "kN", 2)
                if q:
                    sheet.step(QUAKE, "Dynamic increment of the surcharge's thrust, inclined at beta, at 2 H_v/3 (interpretation 211)",
                               "dP_q = q (C_a h_dry + C_a' h_wet - K_a H_v)", f"h_dry = {_n(h_dry, 3)}, h_wet = {_n(sit.hv - h_dry, 3)} m", sit.dp_q, "kN", 2)
            else:
                sheet.step(QUAKE, "Dynamic increment of the soil's thrust, inclined at beta, at H_v/2 (interpretation 201)",
                           "dP_s = (C_a - K_a) gamma H_v^2 / 2", f"({_n(sit.ca, 4)} - {_n(ka, 4)}) x {_n(gs, 1)} x {_n(sit.hv, 3)}^2 / 2", sit.dp_s, "kN", 2)
                if q:
                    sheet.step(QUAKE, "Dynamic increment of the surcharge's thrust, inclined at beta, at 2 H_v/3 (interpretation 201)",
                               "dP_q = (C_a - K_a) q H_v", f"({_n(sit.ca, 4)} - {_n(ka, 4)}) x {_n(q, 1)} x {_n(sit.hv, 3)}", sit.dp_q, "kN", 2)
            sheet.step("Statics", f"Horizontal force in the earthquake, (1 {sg} alpha_v)",
                       "P_H,e = (P_s + P_q + dP_s + dP_q) cos beta + " + ("P_w + " if st.pw > 0 else "") + "P_I", "", sit.ph, "kN", 2)
            sheet.step("Statics", f"Overturning moment about the toe of the increments and the inertia, (1 {sg} alpha_v)",
                       "M_o,e = (dP_s H_v/2 + dP_q 2 H_v/3) cos beta + sum alpha_h W y", "", sit.mo_e, "kN m", 2)
            sheet.step(f"{REF}, Cl. 20.1", f"Restoring moment of the dead loads, the weights times (1 {sg} alpha_v)", "M_r = sum W x", "", sit.mr_d, "kN m", 2)
            if mode == "friction":
                if st.u > 0:
                    sheet.step(f"{REF}, Cl. 20.2", f"Resistance to sliding, (1 {sg} alpha_v): friction on 0.9 times the dead loads less the uplift "
                               "(interpretation 200)", "R = mu (0.9 sum W_d - U)", f"{_n(inp.friction, 2)} x (0.9 x {_n(sit.w_d, 2)} - {_n(st.u, 2)})",
                               sit.resistance, "kN", 2)
                else:
                    sheet.step(f"{REF}, Cl. 20.2", f"Resistance to sliding, (1 {sg} alpha_v): friction on 0.9 times the dead loads", "R = mu 0.9 sum W_d",
                               f"{_n(inp.friction, 2)} x 0.9 x {_n(sit.w_d, 2)}", sit.resistance, "kN", 2)
            else:
                sheet.step(QUAKE, f"Coefficient of passive pressure in the earthquake, (1 {sg} alpha_v), the ground in front level, delta = 0 "
                           "(interpretation 201)", f"C_p = (1 {sg} alpha_v) cos^2(phi - lambda) / (cos^2 lambda (1 - sqrt(sin phi sin(phi - lambda) "
                           "/ cos lambda))^2)", f"phi = {_n(founding_soil(inp).phi, 1)}" + (", the deepest layer's" if len(lys) > 1 else ""), sit.cp, "", 4)
                if spans_wet:
                    sheet.step(QUAKE, f"Coefficient of passive pressure below the water in front, (1 {sg} alpha_v): the same form with lambda' "
                               "(interpretation 211)", "C_p'", "", sit.cp_w, "", 4)
                sheet.step(f"{REF}, Cl. 20.2", f"Resistance to sliding, (1 {sg} alpha_v): friction on 0.9 times the dead loads" + (" less the uplift" if st.u > 0 else "")
                           + " and 0.9 times the passive thrust on C_p" + (" and C_p' below the water in front" if spans_wet else ""),
                           "R = mu (0.9 sum W_d" + (" - U" if st.u > 0 else "") + ") + 0.9 P_p,e", f"P_p,e = {_n(sit.pp, 2)} kN", sit.resistance, "kN", 2)
            for c in sit.cases(B_m):
                eq_cases.append(c)
                sheet.step("Statics", f"Resultant, {c.name}: its distance from the toe and its eccentricity", "x = (sum W x - M_o) / V, e = B/2 - x",
                           f"V = {_n(c.v, 2)} kN, sum W x - M_o = {_n(c.m, 2)} kN m", f"{_n(c.xbar * 1000, 0)}, {_n(c.e * 1000, 0)}", "mm")
                sheet.step("Statics", f"Pressure at the toe and at the heel, {c.name}", "q = V/B (1 +/- 6 e/B)", "",
                           f"{_n(c.q_toe, 2)}, {_n(c.q_heel, 2)}", "kN/m2")
        w_ot = max(st.quakes, key=lambda x: x.overturning / x.restoring)
        sheet.check("overturning_eq", f"{REF}, Cl. 20.1", f"Overturning {w_ot.name}: 1.2 times the earth's static moment, 1.4 times the surcharge's and "
                    "the earthquake's, against 0.9 times the restoring moment (interpretation 202)", "1.2 M_o,s + 1.4 (M_o,q + M_o,e)", w_ot.overturning,
                    "<=", "0.9 M_r", w_ot.restoring, "kN m", 2)
        w_fs = min(st.quakes, key=lambda x: x.fs)
        sheet.check("sliding_eq", f"{REF}, Cl. 20.2", f"Factor of safety against sliding {w_fs.name}, on all the characteristic forces (interpretation 202)",
                    "R / P_H,e", w_fs.fs, ">=", "1.4", SLIDING, "", 2)
        w_e = max(eq_cases, key=lambda c: abs(c.e))
        sheet.check("middle_third_eq", "Statics", f"Resultant within the middle third, {w_e.name} (interpretation 202)", "|e|", abs(w_e.e) * 1000.0, "<=",
                    "B/6", geo.B / 6.0, "mm", 0)
        allow = bearing_of(inp, 1)
        if inp.bearing_increase_pct:
            sheet.step(QUAKE_GENERAL, "Safe bearing pressure in the earthquake, increased by the percentage entered (interpretation 202)",
                       "q_s,e = q_s (1 + p / 100)", f"{_n(inp.sbc_kn_m2, 0)} x (1 + {_n(inp.bearing_increase_pct, 0)} / 100)", allow, "kN/m2", 1)
        w_q = max(eq_cases, key=lambda c: c.q_max)
        sheet.check("bearing_eq", "Statics", f"Largest pressure under the base, {w_q.name}, within the safe bearing pressure"
                    f"{' increased' if inp.bearing_increase_pct else ''}", "q_max", w_q.q_max, "<=", "q_s,e" if inp.bearing_increase_pct else "q_s",
                    allow, "kN/m2", 2)

    if dz.cf is not None:  # the stem, the heel, the toe and the counterforts of a counterfort wall (interpretations 207 to 210)
        from app.modules.structural.domain import retaining_wall_counterfort as cfw

        return cfw.finish(sheet, inp, dz, ka, cover, n, worst_q)

    # ------------------------------------------------------------------ the stem
    sheet.section(f"{n}. Stem")
    n += 1
    if prof:
        wt = wet and geo.h > hw
        cb_ = "cos beta " if beta else ""
        if quake:
            incs = stem_increments(inp, ka, geo.h / 1000.0)
            dps, dpq = max(incs, key=lambda x: x[0] / 2.0 + 2.0 * x[1] / 3.0)
            if any(ly.c > 0 for ly in lys):
                sheet.step(QUAKE, "Dynamic increments on the stem, the larger of the two cases: the earthquake's pressure with cohesion on its back "
                           "face less the static, the soil's spread evenly over h, the surcharge's as a triangle from the top (interpretations 203, "
                           "241)", "dP_s,h = int p_a,e dy - int p_a dy (q = 0); dP_q,h the surcharge's share likewise", f"h = {_n(geo.h, 0)}",
                           f"{_n(dps, 2)}, {_n(dpq, 2)}", "kN")
            else:
                sheet.step(QUAKE, "Dynamic increments on the stem, the larger of the two cases: each layer's C_a" + (" (C_a' below the water "
                           "table)" if wt else "") + " less its K_a, the soil's spread evenly over h, the surcharge's as a triangle from the top "
                           "(interpretations 203, 212)", "dP_s,h = sum (C_a - K_a) int sigma'_v dz; dP_q,h = q sum (C_a - K_a) dz",
                           f"h = {_n(geo.h, 0)}", f"{_n(dps, 2)}, {_n(dpq, 2)}", "kN")
        quake_m = f" + {cb_}(dP_s,h h/2 + dP_q,h 2h/3) + alpha_h gamma_c (t_t h^2/2 + (t_b - t_t) h^2/6)" if quake else ""
        quake_v = f" + {cb_}(dP_s,h + dP_q,h) + alpha_h gamma_c (t_t + t_b) h/2" if quake else ""
        sheet.step(f"{REF}, Table 18", "Factored moment at the base of the stem: the earth's pressure on its back face layer by layer, with the "
                   "surcharge" + (", horizontal" if beta else "") + (", and the water's" if wt else "") + (", the increments and the stem's inertia"
                   if quake else "") + " (interpretation 204" + (", 199" if wt else "") + (", 212" if beta or quake else "") + ")",
                   f"M_u = gamma_f ({cb_}int p_a (h - y) dy" + (" + gamma_w (h - h_w)^3/6" if wt else "") + quake_m + ")", f"h = {_n(geo.h, 0)}",
                   stem.mu, "kN m", 2)
        sheet.step(f"{REF}, Table 18", "Factored shear at the base of the stem", f"V_u = gamma_f ({cb_}int p_a dy"
                   + (" + gamma_w (h - h_w)^2/2" if wt else "") + quake_v + ")", "", stem.vu, "kN", 2)
    elif wet and geo.h > hw and quake:
        incs = stem_increments(inp, ka, geo.h / 1000.0)
        dps, dpq = max(incs, key=lambda x: x[0] / 2.0 + 2.0 * x[1] / 3.0)
        sheet.step(QUAKE, "Dynamic increments on the stem, the larger of the two cases: the soil's on C_a above the water table and C_a' below it, "
                   "less the static, spread evenly over h; the surcharge's as a triangle from the top (interpretations 203, 211)",
                   "dP_s,h = C_a int_dry sigma'_v + C_a' int_wet sigma'_v - K_a int sigma'_v; dP_q,h = q (C_a h_dry + C_a' h_wet - K_a h)",
                   f"h = {_n(geo.h, 0)}, h_w = {_n(hw, 0)}", f"{_n(dps, 2)}, {_n(dpq, 2)}", "kN")
        sheet.step(f"{REF}, Table 18", "Factored moment at the base of the stem: the earth's effective pressure, the surcharge's, the water's, the "
                   "increments and the stem's inertia (interpretations 199, 203, 211)",
                   "M_u = gamma_f (K_a cos beta (int sigma'_v (h - z) dz + q h^2/2) + gamma_w (h - h_w)^3/6 + cos beta (dP_s,h h/2 + dP_q,h 2h/3) "
                   "+ alpha_h gamma_c (t_t h^2/2 + (t_b - t_t) h^2/6))", f"h = {_n(geo.h, 0)}, h_w = {_n(hw, 0)}", stem.mu, "kN m", 2)
        sheet.step(f"{REF}, Table 18", "Factored shear at the base of the stem", "V_u = gamma_f (K_a cos beta (int sigma'_v dz + q h) + "
                   "gamma_w (h - h_w)^2/2 + cos beta (dP_s,h + dP_q,h) + alpha_h gamma_c (t_t + t_b) h/2)", "", stem.vu, "kN", 2)
    elif wet and geo.h > hw:
        sheet.step(f"{REF}, Table 18", "Factored moment at the base of the stem: the earth's effective pressure, gamma' below the water table, "
                   "the surcharge's and the water's on its back face (interpretation 199)",
                   "M_u = gamma_f (K_a cos beta (int sigma'_v (h - z) dz + q h^2/2) + gamma_w (h - h_w)^3/6)",
                   f"h = {_n(geo.h, 0)}, h_w = {_n(hw, 0)}", stem.mu, "kN m", 2)
        sheet.step(f"{REF}, Table 18", "Factored shear at the base of the stem", "V_u = gamma_f (K_a cos beta (int sigma'_v dz + q h) + "
                   "gamma_w (h - h_w)^2/2)", "", stem.vu, "kN", 2)
    elif quake:
        dk = quake_dk(inp, ka)
        sheet.step(QUAKE, "Dynamic increment of the coefficient for the stem, the larger of the two cases", "dK = C_a - K_a",
                   f"{_n(dk + ka, 4)} - {_n(ka, 4)}", dk, "", 4)
        sheet.step(f"{REF}, Table 18", "Factored moment at the base of the stem: the static pressure, the soil's increment spread evenly over h, the "
                   "surcharge's as a triangle from the top, and the stem's inertia (interpretation 203)",
                   "M_u = gamma_f (K_a cos beta (gamma h^3/6 + q h^2/2) + dK cos beta (gamma h^3/4 + 2 q h^2/3) + alpha_h gamma_c (t_t h^2/2 + "
                   "(t_b - t_t) h^2/6))", f"h = {_n(geo.h, 0)}", stem.mu, "kN m", 2)
        sheet.step(f"{REF}, Table 18", "Factored shear at the base of the stem", "V_u = gamma_f (K_a cos beta (gamma h^2/2 + q h) + dK cos beta "
                   "(gamma h^2/2 + q h) + alpha_h gamma_c (t_t + t_b) h/2)", "", stem.vu, "kN", 2)
    else:
        sheet.step(f"{REF}, Table 18", "Factored moment at the base of the stem, the earth's and the surcharge's pressure on its back face",
                   "M_u = gamma_f K_a cos beta (gamma h^3/6 + q h^2/2)", f"h = {_n(geo.h, 0)}", stem.mu, "kN m", 2)
        sheet.step(f"{REF}, Table 18", "Factored shear at the base of the stem", "V_u = gamma_f K_a cos beta (gamma h^2/2 + q h)", "", stem.vu, "kN", 2)
    sheet.step("Geometry", f"Effective depth at the base with T{stem.dia} on the earth face", "d = t_b - c - phi/2",
               f"{_n(geo.tb, 0)} - {_n(cover, 0)} - {stem.dia}/2", stem.d, "mm", 1)
    sheet.check("mulim_stem", f"{REF}, Annex G-1.1(c)", "Stem: no compression steel needed", "M_u", stem.mu, "<=", "M_u,lim", stem.mu_lim, "kN m", 2)
    pct = "0.15" if fy <= 250 else "0.12"
    sheet.step(f"{REF}, Annex G-1.1(b), Cl. 26.5.2.1", f"Stem: steel for the moment, and not less than {pct} percent of the section", "A_s,req",
               f"A_s = {_n(stem.as_flex, 0)}, A_s,min = {_n(stem.as_min, 0)}", stem.as_req, "mm2", 0)
    sheet.step("Selected", f"Stem, earth face: T{stem.dia} at {stem.bars.spacing:.0f}", "A_s,prov", "", stem.bars.area, "mm2", 0)
    sheet.check("as_stem", f"{REF}, Cl. 26.5.2.1", "Stem: steel provided", "A_s,req", stem.as_req, "<=", "A_s,prov", stem.bars.area, "mm2", 0)
    sheet.check("spacing_stem", f"{REF}, Cl. 26.3.3(b)", "Stem: spacing of the bars", "s", stem.bars.spacing, "<=", "s_max",
                sl.max_spacing_main(stem.d), "mm", 0)
    sheet.check("bar_size_stem", f"{REF}, Cl. 26.5.2.2", "Stem: bar diameter not more than one-eighth of the thickness at the top", "phi", stem.dia, "<=",
                "t_t / 8", sl.max_bar_diameter(geo.tt), "mm", 1)
    sheet.step(f"{REF}, Cl. 40.2.1.1", "Factor for solid slabs on tau_c, by the thickness at the base", "k", f"t_b = {_n(geo.tb, 0)}", stem.k, "", 2)
    sheet.check("shear_stem", f"{REF}, Cl. 40.2.1.1, Table 19", "Stem: shear at its base, the slab without shear reinforcement", "tau_v = V_u / (b d)",
                stem.tau, "<=", "k tau_c", stem.tc, "N/mm2", 3)
    cut = stem.curtail
    if cut is not None:
        sheet.step(f"{REF}, Annex G-1.1(b)", "Every other bar stopped: the height above the base where the other half suffice, the battered stem's "
                   "d varying (interpretation 170)", "M_u(y) = M_R,half(y)", f"M_u = {_n(cut.m, 2)}, M_R,half = {_n(cut.mr, 2)} kN m", cut.theory, "mm", 0)
        sheet.step(f"{REF}, Cl. 26.2.3.1", "The stopped bars run beyond that point by the larger of d and 12 phi, and their development length "
                   "beyond the base, in 50 mm steps", "y_c = max(y + max(d, 12 phi), L_d A_s / A_s,prov)",
                   f"{_n(cut.theory, 0)} + {_n(cut.ext, 0)}, {_n(cut.need, 0)}", cut.height, "mm", 0)
        sheet.check("cutoff_shear", f"{REF}, Cl. 26.2.3.1(a)", "Stem: shear where the bars stop, not more than two-thirds of what the section carries",
                    "V_u", cut.v, "<=", "(2/3) k tau_c b d", 2.0 / 3.0 * cut.vc, "kN", 2)
        sheet.check("cutoff_steel", f"{REF}, Cl. 26.5.2.1", "Stem: the bars continuing above the cut, not less than the least steel there",
                    "A_s,min", cut.as_min, "<=", "A_s,prov / 2", stem.bars.area / 2.0, "mm2", 0)
    else:
        sheet.step("Selected", f"No bars stopped: {stem.no_curtail}", "", "", "", "")
    key = dz.key
    hm = meshes_of(inp, geo, stem, top, bottom, cover, key)
    sheet.step(f"{REF}, Cl. 26.5.2.1", f"Stem: horizontal bars, {pct} percent of the mean thickness, half on each face (interpretation 170)",
               "A_s,h per face", f"t_mean = {_n((geo.tt + geo.tb) / 2, 0)}", hm["horizontal"].req, "mm2", 0)
    sheet.check("mesh_stem", f"{REF}, Cl. 26.3.3(b)(2)", f"Stem: horizontal bars T{hm['horizontal'].bars.dia} at {hm['horizontal'].bars.spacing:.0f} each face",
                "s", hm["horizontal"].bars.spacing, "<=", "s_max", hm["horizontal"].s_max, "mm", 0)
    sheet.step("Interpretation 170", f"Stem, front face: vertical bars, half the least steel, T{hm['front'].bars.dia} at {hm['front'].bars.spacing:.0f}",
               "A_s,front", "", hm["front"].bars.area, "mm2", 0)

    # ------------------------------------------------------------------ the base
    sheet.section(f"{n}. Heel and toe")
    n += 1
    every = [(j, c) for sit in st.situations for j, c in enumerate(sit.cases(B_m))]
    eqi = " (interpretation 203)" if quake else ""
    for i, (j, c) in enumerate(every):
        sheet.step(f"{REF}, Table 18", f"Heel, {c.name}: factored moment at the stem's back face, the soil{' and surcharge' if j == 0 and q else ''} "
                   f"and the heel's weight down, the pressure under it{' and the uplift' if st.u > 0 else ''} up (interpretation 171)"
                   + (", the weights times (1 +/- alpha_v)" if i >= 2 else ""), "M_u,heel", "", act.heel_by_case[i], "kN m", 2)
    for i, (_, c) in enumerate(every):
        sheet.step(f"{REF}, Table 18", f"Toe, {c.name}: factored moment at the stem's front face, the pressure{' and the uplift' if st.u > 0 else ''} "
                   "up, the toe's weight down, the soil over it left out" + (eqi if i >= 2 else ""), "M_u,toe", "", act.toe_by_case[i], "kN m", 2)
    for lay, what, face in ((top, "heel", "top"), (bottom, "toe", "bottom")):
        sheet.step("Geometry", f"Effective depth of the {face} bars, T{lay.dia}", "d = D_b - c - phi/2", f"{_n(geo.db, 0)} - {_n(cover, 0)} - {lay.dia}/2",
                   lay.d, "mm", 1)
        sheet.check(f"mulim_{what}", f"{REF}, Annex G-1.1(c)", f"{what.capitalize()}: no compression steel needed", "M_u", lay.m, "<=", "M_u,lim",
                    lay.mu_lim, "kN m", 2)
        sheet.step(f"{REF}, Annex G-1.1(b), Cl. 26.5.2.1", f"{face.capitalize()} bars: steel for the moment, and not less than {pct} percent of the "
                   "base's section", "A_s,req", f"A_s = {_n(lay.as_flex, 0)}, A_s,min = {_n(lay.as_min, 0)}", lay.as_req, "mm2", 0)
        sheet.step("Selected", f"{face.capitalize()} bars across the base: T{lay.dia} at {lay.bars.spacing:.0f}, bent at both ends", "A_s,prov", "",
                   lay.bars.area, "mm2", 0)
        sheet.check(f"as_{face}", f"{REF}, Cl. 26.5.2.1", f"{face.capitalize()} bars: steel provided", "A_s,req", lay.as_req, "<=", "A_s,prov",
                    lay.bars.area, "mm2", 0)
    if act.heel_sag > 0:
        sheet.flag("warning", f"The heel bends upward under the pressure in one case ({act.heel_sag:.1f} kN m): the bottom bars carry it.", f"{REF}, Cl. 34.2.3.1")
    if act.toe_hog > 0:
        sheet.flag("warning", f"The toe bends downward in one case ({act.toe_hog:.1f} kN m): the top bars carry it.", f"{REF}, Cl. 34.2.3.1")
    s_lay = max(((top.bars.spacing, sl.max_spacing_main(top.d)), (bottom.bars.spacing, sl.max_spacing_main(bottom.d))), key=lambda p: p[0] / p[1])
    sheet.check("spacing_base", f"{REF}, Cl. 26.3.3(b)", "Base: spacing of the bars", "s", s_lay[0], "<=", "s_max", s_lay[1], "mm", 0)
    sheet.check("bar_size_base", f"{REF}, Cl. 26.5.2.2", "Base: bar diameter not more than one-eighth of its thickness", "phi", max(top.dia, bottom.dia),
                "<=", "D_b / 8", sl.max_bar_diameter(geo.db), "mm", 1)
    sheet.step(f"{REF}, Table 18", "Heel: factored shear at the stem's back face, where the heel hangs from the stem (interpretation 171)", "V_u,heel", "",
               top.v, "kN", 2)
    sheet.check("shear_heel", f"{REF}, Table 19", "Heel: shear at the stem's back face", "tau_v", top.tau, "<=", "tau_c", top.tc, "N/mm2", 3)
    sheet.step(f"{REF}, Cl. 34.2.4.1(a)", "Toe: factored one-way shear at d from the stem's front face", "V_u,toe",
               f"section at {_n(max(geo.toe - bottom.d, 0.0), 0)} from the toe's end", bottom.v, "kN", 2)
    sheet.check("shear_toe", f"{REF}, Cl. 34.2.4.1(a), Table 19", "Toe: one-way shear at d from the stem", "tau_v", bottom.tau, "<=", "tau_c", bottom.tc,
                "N/mm2", 3)
    bm = hm["base"]
    sheet.step(f"{REF}, Cl. 26.5.2.1", f"Base: bars along the wall, {pct} percent of its section, half at the top and half at the bottom",
               "A_s,l per face", "", bm.req, "mm2", 0)
    sheet.check("mesh_base", f"{REF}, Cl. 26.3.3(b)(2)", f"Base: bars along the wall T{bm.bars.dia} at {bm.bars.spacing:.0f}, top and bottom", "s",
                bm.bars.spacing, "<=", "s_max", bm.s_max, "mm", 0)

    # ------------------------------------------------------------------ development
    sheet.section(f"{n}. Development of the bars")
    n += 1
    need_s, down_s, leg_s, leg_max = dz.anchor
    sheet.step(f"{REF}, Cl. 26.2.1", f"Development length of the stem's T{stem.dia}", "L_d", "", stem.ld, "mm", 0)
    sheet.step("IS 2502:1963", "The stem's bars into the base: down to the bend, the bend's 8 phi, and a leg along the bottom towards the toe, at "
               "least 12 phi, in 50 mm steps (interpretation 172)", "leg", f"room for {_n(leg_max, 0)}", leg_s, "mm", 0)
    sheet.check("anchorage_stem", f"{REF}, Cl. 26.2.1, 26.2.2.1(b)", "Stem bars developed in the base for the stress they carry at its top",
                "L_d A_s / A_s,prov", need_s, "<=", "D_b - c - (r + phi) + 8 phi + leg", down_s + leg_s, "mm", 0)
    for lay, what, face in ((top, "heel", "top"), (bottom, "toe", "bottom")):
        sheet.step(f"{REF}, Cl. 26.2.1", f"Development length of the {face} bars, T{lay.dia}", "L_d", "", lay.ld, "mm", 0)
        sheet.check(f"anchorage_{what}", f"{REF}, Cl. 26.2.1, 26.2.2.1(b)", f"{face.capitalize()} bars developed beyond the stem's face into the {what}, "
                    "with the bend and the leg to the other face (interpretation 172)", "L_d A_s / A_s,prov", lay.need, "<=",
                    f"{what} - c - (r + phi) + 8 phi + leg", lay.room, "mm", 0)

    # ------------------------------------------------------------------ the shear key
    if key is not None:
        key_section(sheet, inp, geo, key, cover, n, hm["key"])

    # ------------------------------------------------------------------ flags and outputs
    common_flags(sheet, inp, key)
    sheet.flag("info", "The span-to-depth rules of Cl. 23.2.1 are not applied to the stem: the active pressure assumes the wall yields "
                       "(interpretation 170).")
    if any(x is not None for x in (inp.stem_base_mm, inp.base_thickness_mm, inp.toe_mm)) and not dz.passes:
        sheet.flag("warning", "The dimensions entered fail a check: change them, or leave them blank for the engine to choose.")

    reinforcement = reinforcement_of(inp, dz, cover)
    bbs = retaining_wall_detailing.bar_schedule(inp, reinforcement)
    quantities = retaining_wall_detailing.quantities(inp, reinforcement, bbs)
    drawing = retaining_wall_detailing.drawing(inp, reinforcement)

    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    key_results = [
        {"label": "Base B x D_b", "sym": "", "value": f"{geo.B:.0f} x {geo.db:.0f}", "unit": "mm", "dp": 0},
        {"label": "Toe / stem / heel", "sym": "", "value": f"{geo.toe:.0f} / {geo.tb:.0f} / {geo.heel:.0f}", "unit": "mm", "dp": 0},
        {"label": "Stem bars", "sym": "", "value": reinforcement["stem"]["label"], "unit": "", "dp": 0},
        {"label": "Heel bars (top)", "sym": "", "value": reinforcement["top"]["label"], "unit": "", "dp": 0},
        {"label": "Toe bars (bottom)", "sym": "", "value": reinforcement["bottom"]["label"], "unit": "", "dp": 0},
        *([{"label": "Shear key w x a", "sym": "", "value": f"{key.w:.0f} x {key.a:.0f}, {reinforcement['key']['label']}", "unit": "mm", "dp": 0}]
          if key is not None else []),
        {"label": "Sliding factor", "sym": "R/P_H", "value": round(st.fs, 2), "unit": "", "dp": 2},
        {"label": "Largest pressure", "sym": "q_max", "value": round(worst_q.q_max, 1), "unit": "kN/m2", "dp": 1},
        *([{"label": "Sliding factor in the earthquake", "sym": "R/P_H,e", "value": round(min(x.fs for x in st.quakes), 2), "unit": "", "dp": 2},
           {"label": "Largest pressure in the earthquake", "sym": "q_max,e", "value": round(max(c.q_max for c in eq_cases), 1), "unit": "kN/m2", "dp": 1}]
          if quake else []),
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
        {"label": "Concrete", "sym": "", "value": quantities["concrete_m3"], "unit": "m3", "dp": 3},
    ]
    meshes = hm
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok), "checks_total": len(checks), "max_utilisation": max(utils) if utils else None,
        "key_results": key_results,
        "data": {
            **common_data(inp, dz, ka, cover),
            "stem": {"dia": stem.dia, "d": stem.d, "mu": round(stem.mu, 6), "vu": round(stem.vu, 6), "mu_lim": round(stem.mu_lim, 6),
                     "as_flex": round(stem.as_flex, 4), "as_min": round(stem.as_min, 4), "s": stem.bars.spacing, "area": round(stem.bars.area, 4),
                     "k": round(stem.k, 6), "tau": round(stem.tau, 6), "tc": round(stem.tc, 6), "ld": round(stem.ld, 3),
                     "cut": None if cut is None else {"theory": round(cut.theory, 3), "ext": round(cut.ext, 3), "need": round(cut.need, 3),
                                                      "height": cut.height, "v": round(cut.v, 6), "vc": round(cut.vc, 6), "as_min": round(cut.as_min, 4)}},
            "heel_actions": {"m": [round(x, 6) for x in act.heel_by_case], "v": round(act.heel_v, 6)},
            "toe_actions": {"m": [round(x, 6) for x in act.toe_by_case], "v": round(bottom.v, 6)},
            **{face: {"dia": lay.dia, "d": lay.d, "m": round(lay.m, 6), "mu_lim": round(lay.mu_lim, 6), "as_flex": round(lay.as_flex, 4),
                      "as_min": round(lay.as_min, 4), "s": lay.bars.spacing, "area": round(lay.bars.area, 4), "tau": round(lay.tau, 6),
                      "tc": round(lay.tc, 6), "ld": round(lay.ld, 3), "need": round(lay.need, 3), "room": round(lay.room, 3)}
               for face, lay in (("top", top), ("bottom", bottom))},
            "anchorage_stem": {"need": round(need_s, 3), "down": round(down_s, 3), "leg": leg_s, "leg_max": round(leg_max, 3)},
            "mesh": {name: {"dia": m.bars.dia, "s": m.bars.spacing, "req": round(m.req, 4)} for name, m in meshes.items()},
        },
        "reinforcement": reinforcement, "sheet": sheet.to_dict(), "bbs": bbs, "quantities": quantities, "drawing": drawing,
        "charts": _charts(inp, dz, ka, cover),
    }


def key_section(sheet: CalcSheet, inp: RetainingWallInput, geo: Geometry, key: Key, cover: float, n: int, key_mesh: Mesh) -> None:
    """The shear key's part of the calculation (interpretations 194, 195), for either type of wall."""
    quake = inp.earthquake == "seismic"
    front = founding_soil(inp)
    front_wet = inp.water == "water_table" and front_water(inp) < (geo.df + geo.key) / 1000.0
    pct = "0.15" if float(inp.fy) <= 250 else "0.12"
    sheet.section(f"{n}. Shear key")
    kp = key_coefficient(inp)
    df_m, a_m = geo.df / 1000.0, key.a / 1000.0
    sheet.step("Geometry", "Key below the stem, its front face in line with the stem's at the base: width the least in 50 mm steps from t_b "
               "at which its bars pass, and depth (interpretation 194)", "w x a", "", f"{_n(key.w, 0)} x {_n(key.a, 0)}", "mm")
    if quake:
        sheet.step(QUAKE, "Coefficient of the passive pressure loading the key in the earthquake, the largest of the static and the two "
                   "cases' (interpretation 203)", "K_p = max(K_p, C_p)", "", kp, "", 4)
    if front_wet:
        sheet.step(f"{REF}, Table 18", "Factored moment at the key's root, the base's underside: the full passive pressure K_p sigma'_v on its "
                   "front face, gamma' below the water table (interpretations 195, 200)", "M_u = gamma_f K_p int sigma'_v y dy", "", key.mu, "kN m", 2)
        sheet.step(f"{REF}, Table 18", "Factored shear at the key's root", "V_u = gamma_f K_p int sigma'_v dy", "", key.vu, "kN", 2)
    else:
        sheet.step(f"{REF}, Table 18", "Factored moment at the key's root, the base's underside: the full passive pressure K_p gamma (D_f + y) on "
                   "its front face (interpretation 195)", "M_u = gamma_f K_p gamma (D_f a^2/2 + a^3/3)",
                   f"{_n(inp.load_factor, 2)} x {_n(kp, 4)} x {_n(front.gamma, 1)} x ({_n(df_m, 3)} x {_n(a_m, 3)}^2/2 + {_n(a_m, 3)}^3/3)", key.mu, "kN m", 2)
        sheet.step(f"{REF}, Table 18", "Factored shear at the key's root", "V_u = gamma_f K_p gamma (D_f a + a^2/2)", "", key.vu, "kN", 2)
    sheet.step("Geometry", f"Effective depth with T{key.dia} on the front face", "d = w - c - phi/2",
               f"{_n(key.w, 0)} - {_n(cover, 0)} - {key.dia}/2", key.d, "mm", 1)
    sheet.check("mulim_key", f"{REF}, Annex G-1.1(c)", "Key: no compression steel needed", "M_u", key.mu, "<=", "M_u,lim", key.mu_lim, "kN m", 2)
    sheet.step(f"{REF}, Annex G-1.1(b), Cl. 26.5.2.1", f"Key: steel for the moment, and not less than {pct} percent of its section", "A_s,req",
               f"A_s = {_n(key.as_flex, 0)}, A_s,min = {_n(key.as_min, 0)}", key.as_req, "mm2", 0)
    sheet.step(f"{REF}, Cl. 26.2.1", "Key: steel at which the bars develop their stress straight up into the base, from its underside to below "
               "its top bars (interpretation 195)", "A_s,dev = A_s L_d / (D_b - c - phi_top)",
               f"{_n(key.as_flex, 0)} x {_n(key.ld, 0)} / {_n(key.room, 0)}", key.as_dev, "mm2", 0)
    sheet.step("Selected", f"Key: U-bars T{key.dia} at {key.bars.spacing:.0f}, a leg on each face, for the larger of A_s,req and A_s,dev",
               "A_s,prov", "", key.bars.area, "mm2", 0)
    sheet.check("as_key", f"{REF}, Cl. 26.5.2.1", "Key: steel provided", "A_s,req", key.as_req, "<=", "A_s,prov", key.bars.area, "mm2", 0)
    sheet.check("spacing_key", f"{REF}, Cl. 26.3.3(b)", "Key: spacing of the bars", "s", key.bars.spacing, "<=", "s_max",
                sl.max_spacing_main(key.d), "mm", 0)
    sheet.check("bar_size_key", f"{REF}, Cl. 26.5.2.2", "Key: bar diameter not more than one-eighth of its width", "phi", key.dia, "<=", "w / 8",
                sl.max_bar_diameter(key.w), "mm", 1)
    sheet.step(f"{REF}, Cl. 40.2.1.1", "Factor for solid slabs on tau_c, by the key's width", "k", f"w = {_n(key.w, 0)}", key.k, "", 2)
    sheet.check("shear_key", f"{REF}, Cl. 40.2.1.1, Table 19", "Key: shear at its root, without shear reinforcement", "tau_v = V_u / (b d)",
                key.tau, "<=", "k tau_c", key.tc, "N/mm2", 3)
    sheet.step(f"{REF}, Cl. 26.2.1", f"Development length of the key's T{key.dia}", "L_d", "", key.ld, "mm", 0)
    sheet.check("anchorage_key", f"{REF}, Cl. 26.2.1", "Key bars developed straight up into the base from its underside, to below its top "
                "bars (interpretation 195)", "L_d A_s / A_s,prov", key.need, "<=", "D_b - c - phi_top", key.room, "mm", 0)
    km = key_mesh
    sheet.step(f"{REF}, Cl. 26.5.2.1", f"Key: bars along the wall, {pct} percent of its width, half on each face", "A_s,l per face", "", km.req,
               "mm2", 0)
    sheet.check("mesh_key", f"{REF}, Cl. 26.3.3(b)(2)", f"Key: bars along the wall T{km.bars.dia} at {km.bars.spacing:.0f}, each face", "s",
                km.bars.spacing, "<=", "s_max", km.s_max, "mm", 0)


def common_data(inp: RetainingWallInput, dz: Design, ka: float, cover: float) -> dict[str, Any]:
    """The result's data shared by both types of wall: the geometry, the stability, the soil, the water, the earthquake, the key and
    the pressure under the base."""
    geo, st, key = dz.geo, dz.st, dz.key
    B_m = geo.B / 1000.0
    mode, front, prof, lys, q = inp.sliding_resistance, founding_soil(inp), profiled(inp), soils(inp), inp.surcharge_kn_m2
    wet, hw, quake = inp.water == "water_table", inp.water_table_mm, inp.earthquake == "seismic"
    hf, hu = heads(inp, geo)
    cases = st.cases(B_m)
    return {
        "ka": round(ka, 6), "df_min": round(dz.df_min, 3), "df": geo.df, "H": geo.H, "h": geo.h, "db": geo.db, "tt": geo.tt, "tb": geo.tb,
        "toe": geo.toe, "heel": geo.heel, "B": geo.B, "hv": round(geo.hv, 3), "cover": cover,
        "widened": None if dz.widened is None else dict(zip(("B0", "db0", "toe0", "steel0", "concrete0", "steel", "concrete"), dz.widened,
                                                            strict=True)) | {"ratio": inp.steel_cost_ratio},
        "loads": [{"key": ld.key, "w": round(ld.w, 6), "x": round(ld.x, 6), "dead": ld.dead} for ld in st.loads],
        "p_s": round(st.p_s, 6), "p_q": round(st.p_q, 6), "ph": round(st.ph, 6), "mo_d": round(st.mo_d, 6), "mo_q": round(st.mo_q, 6),
        "mr_d": round(st.mr_d, 6), "w_d": round(st.w_d, 6), "overturning": round(st.overturning, 6), "restoring": round(st.restoring, 6),
        "resistance": round(st.resistance, 6), "fs": round(st.fs, 6), "sliding_resistance": mode,
        "kp": None if mode == "friction" else round(front.kp, 6), "pp": round(st.pp, 6),
        "soil": None if not prof else {
            "layers": [{"top": round(ly.top * 1000.0, 3), "bottom": round(ly.bottom * 1000.0, 3) if math.isfinite(ly.bottom) else None,
                        "gamma": ly.gamma, "phi": ly.phi, "c": ly.c, "gsat": ly.gsat, "ka": round(ka_rankine(ly.phi, inp.backfill_slope_deg), 6),
                        "kp": round(ly.kp, 6)} for ly in lys],
            "crack": round(tension_crack(inp, q) * 1000.0, 3), "crack_q0": round(tension_crack(inp, 0.0) * 1000.0, 3),
            "pressure": [[round(y * 1000.0, 3), round(v, 6)] for y, v in pressure_points(inp, st.hv, 0.0, water_depth(inp) + geo.rise / 1000.0)],
            "pressure_q": [[round(y * 1000.0, 3), round(v, 6)] for y, v in pressure_points(inp, st.hv, q, water_depth(inp) + geo.rise / 1000.0)],
            "mo_s": round(st.mo_d, 6), "mo_q": round(st.mo_q, 6)},
        "water": None if not wet else {
            "hw": hw, "gsat": inp.saturated_unit_weight_kn_m3, "gsub": round(submerged(inp), 6), "h_heel": round(hu * 1000.0, 3),
            "h_toe": round(hf * 1000.0, 3), "front": round(front_water(inp) * 1000.0, 3), "pw": round(st.pw, 6), "mo_w": round(st.mo_w, 6),
            "u": round(st.u, 6), "mo_u": round(st.mo_u, 6), "u_toe": round(st.u_toe, 6), "u_heel": round(st.u_heel, 6)},
        "quake": None if not quake else {
            "ah": inp.alpha_h, "av": round(quake_alpha_v(inp), 6), "dk": round(quake_dk(inp, ka), 6), "bearing": round(bearing_of(inp, 1), 6),
            "ratio_wet": round(quake_wet_ratio(inp), 6) if wet else None,
            "stem": [[round(a, 6), round(b, 6)] for a, b in stem_increments(inp, ka, geo.h / 1000.0)],
            "cases": [{"sign": x.sign, "lambda": round(math.degrees(quake_lambda(inp, x.sign)), 6), "ca": round(x.ca, 6), "cp": round(x.cp, 6),
                       "lambda_wet": round(math.degrees(quake_lambda_wet(inp, x.sign)), 6) if wet else None,
                       "ca_wet": round(x.ca_w, 6) if wet else None, "cp_wet": round(x.cp_w, 6) if wet and x.cp else None,
                       "ca_layers": [[round(c, 6), round(w, 6) if wet else None] for c, w in x.ca_layers] if x.ca_layers else None,
                       "crack": [round(tension_crack(inp, q, x.sign) * 1000.0, 3), round(tension_crack(inp, 0.0, x.sign) * 1000.0, 3)]
                       if prof and soils(inp)[0].c > 0 else None,
                       "dp_s": round(x.dp_s, 6), "dp_q": round(x.dp_q, 6), "pe": round(x.pe, 6), "mo_e": round(x.mo_e, 6), "ph": round(x.ph, 6),
                       "mr_d": round(x.mr_d, 6), "w_d": round(x.w_d, 6), "pp": round(x.pp, 6), "overturning": round(x.overturning, 6),
                       "restoring": round(x.restoring, 6), "resistance": round(x.resistance, 6), "fs": round(x.fs, 6),
                       "pressure": [{"v": round(c.v, 6), "m": round(c.m, 6), "e": round(c.e * 1000, 3), "q_toe": round(c.q_toe, 6),
                                     "q_heel": round(c.q_heel, 6), "q_max": round(c.q_max, 6)} for c in x.cases(B_m)]}
                      for x in st.quakes],
            "inertia": [{"key": k, "f": round(f, 6), "y": round(y, 6)} for k, f, y in st.quakes[0].inertia]},
        "key": None if key is None else {
            "w": key.w, "a": key.a, "dia": key.dia, "d": key.d, "mu": round(key.mu, 6), "vu": round(key.vu, 6), "mu_lim": round(key.mu_lim, 6),
            "as_flex": round(key.as_flex, 4), "as_min": round(key.as_min, 4), "as_dev": round(key.as_dev, 4), "s": key.bars.spacing,
            "area": round(key.bars.area, 4),
            "k": round(key.k, 6), "tau": round(key.tau, 6), "tc": round(key.tc, 6), "ld": round(key.ld, 3), "need": round(key.need, 3),
            "room": round(key.room, 3)},
        "cases": [{"v": round(c.v, 6), "m": round(c.m, 6), "e": round(c.e * 1000, 3), "q_toe": round(c.q_toe, 6), "q_heel": round(c.q_heel, 6),
                   "q_max": round(c.q_max, 6)} for c in cases],
    }


def common_flags(sheet: CalcSheet, inp: RetainingWallInput, key: Key | None) -> None:
    """The flags on the water, the soil, the resistance to sliding and the earthquake, for either type of wall."""
    wet, hw, q, mode, quake = inp.water == "water_table", inp.water_table_mm, inp.surcharge_kn_m2, inp.sliding_resistance, inp.earthquake == "seismic"
    prof, lys = profiled(inp), soils(inp)
    if wet:
        sheet.flag("info", f"One metre of wall is designed (interpretation 166) with a water table {hw:.0f} mm below the top of the backfill: the "
                           "water's pressure on the wall and the uplift under the base are designed for, and the soil below it is saturated "
                           "(interpretations 199, 200).")
    else:
        sheet.flag("info", "One metre of wall is designed (interpretation 166); the earth pressure is Rankine's for a drained backfill, without "
                           "water pressure: provide weep holes and a filter behind the wall.")
    if prof:
        beta = inp.backfill_slope_deg
        sheet.flag("info", ("The soil is designed in " + {"two": "two", "three": "three"}[inp.layers]
                            + (" layers parallel to the backfill's slope" if beta else " level layers") + ", each with its own pressure"
                            + ("; in the earthquake each on its own coefficients (interpretation 212)" if quake else "")
                            + "; the deepest is the soil in front and under the base" if len(lys) > 1 else "The soil is cohesive")
                   + ("; under the slope a cohesive layer's pressure is Rankine's with cohesion (Mazindrani and Ganjali, interpretation 212)"
                      if beta and any(ly.c > 0 for ly in lys) else "")
                   + ((f"; its cohesion holds the pressure to nought down to the tension crack, {tension_crack(inp, q) * 1000:.0f} mm with the "
                       "surcharge, and" if lys[0].c > 0 and tension_crack(inp, q) > 0 else "; the cohesion lowers the pressure, but")
                      + f" to not less than an equivalent fluid's {MIN_FLUID:.0f} kN/m3 in a cohesive layer. A cohesive backfill can crack, hold "
                      "water and swell: a free-draining granular backfill is better" if any(ly.c > 0 for ly in lys) else "")
                   + ". The passive pressure in front and the least depth leave the cohesion out (interpretation 204).")
    if mode == "friction":
        sheet.flag("info", "Sliding is resisted by friction on the base alone; a shear key and the passive pressure of the soil in front are not "
                           "counted (interpretation 168).")
    elif mode == "passive":
        sheet.flag("info", "Sliding is resisted by friction and the passive pressure of the soil in front of the base: that soil must never be dug "
                           "away (interpretation 193).")
    elif key is None:
        sheet.flag("info", "A shear key was asked for, but friction alone is safe against sliding: none is provided (interpretation 194).")
    else:
        sheet.flag("info", "Sliding is resisted by friction and the passive pressure on a shear key below the stem: the soil in front must never be "
                           "dug away (interpretation 193).")
    if quake:
        sheet.flag("info", f"The earthquake is designed for, alpha_h {inp.alpha_h:g} and alpha_v {quake_alpha_v(inp):.4g}: Mononobe and Okabe's pressure "
                           "on the heel's plane and the inertia of the wall and the soil over the heel, both senses of alpha_v, at the factors of "
                           "Cl. 20 (interpretations 201 to 203)."
                           + (" With cohesion the earthquake raises the static pressure by (C_a - K_a)(sigma'_v + q), the cohesion's share "
                              "unchanged, and the least pressure in the ratio C_a / K_a (interpretation 241)." if any(ly.c > 0 for ly in soils(inp)) else "")
                           + (" Below the water table the soil's pressure is on its buoyant weight with the inclination of its saturated weight, "
                              "its water moving with it; the water's pressure and the uplift stay hydrostatic (interpretation 211). A free-draining backfill's "
                              "hydrodynamic pressure and liquefaction are not checked: establish that the saturated soil will not liquefy."
                              if wet else ""))


def meshes_of(inp: RetainingWallInput, geo: Geometry, stem: Stem, top: Layer, bottom: Layer, cover: float, key: Key | None = None) -> dict[str, Mesh]:
    """The bars set by rule (interpretation 170): the stem's horizontal bars on each face, its front face's vertical bars, the base's
    bars along the wall at the top and the bottom, and the shear key's along the wall on each face (interpretation 195)."""
    fy = float(inp.fy)
    t_mean = (geo.tt + geo.tb) / 2.0
    d_mesh = geo.tt - cover - stem.dia  # the horizontal bars lie inside the vertical ones; the thinnest section
    out = {
        "horizontal": mesh(sl.min_steel(1000.0, t_mean, fy) / 2.0, sl.max_spacing_distribution(d_mesh)),
        "front": mesh(MESH_FRACTION * sl.min_steel(1000.0, t_mean, fy), sl.max_spacing_distribution(d_mesh)),
        "base": mesh(sl.min_steel(1000.0, geo.db, fy) / 2.0, sl.max_spacing_distribution(geo.db - cover - max(top.dia, bottom.dia))),
    }
    if key is not None:
        out["key"] = key_mesh(inp, key, cover)
    return out


def key_mesh(inp: RetainingWallInput, key: Key, cover: float) -> Mesh:
    """The shear key's bars along the wall on each face: half the least steel of its width (interpretation 195)."""
    return mesh(sl.min_steel(1000.0, key.w, float(inp.fy)) / 2.0, sl.max_spacing_distribution(key.w - cover - key.dia))


def reinforcement_of(inp: RetainingWallInput, dz: Design, cover: float) -> dict[str, Any]:
    geo, stem, top, bottom, key = dz.geo, dz.stem, dz.top, dz.bottom, dz.key
    meshes = meshes_of(inp, geo, stem, top, bottom, cover, key)
    key_mesh = meshes.pop("key", None)
    cut = stem.curtail
    label = f"T{stem.dia} @ {stem.bars.spacing:.0f}" + (f", alternate bars to {cut.height:.0f}" if cut is not None else "")
    return {
        "cover": cover, "df": geo.df, "hr": geo.hr, "H": geo.H, "h": geo.h, "db": geo.db, "tt": geo.tt, "tb": geo.tb, "toe": geo.toe, "heel": geo.heel,
        "B": geo.B, "beta": geo.beta, "length": inp.length_mm,
        "water": None if inp.water != "water_table" else inp.water_table_mm,
        "quake": None if inp.earthquake != "seismic" else {"ah": inp.alpha_h, "av": round(quake_alpha_v(inp), 4)},
        "layers": None if not profiled(inp) else [{"top": round(ly.top * 1000.0, 3), "gamma": ly.gamma, "phi": ly.phi, "c": ly.c}
                                                  for ly in soils(inp)],
        "stem": {"dia": stem.dia, "spacing": stem.bars.spacing, "cut": cut.height if cut is not None else None, "leg": dz.anchor[2], "label": label},
        "top": {"dia": top.dia, "spacing": top.bars.spacing, "label": f"T{top.dia} @ {top.bars.spacing:.0f}"},
        "bottom": {"dia": bottom.dia, "spacing": bottom.bars.spacing, "label": f"T{bottom.dia} @ {bottom.bars.spacing:.0f}"},
        **{name: {"dia": m.bars.dia, "spacing": m.bars.spacing, "label": f"T{m.bars.dia} @ {m.bars.spacing:.0f}"} for name, m in meshes.items()},
        "key": None if key is None or key_mesh is None else {
            "w": key.w, "a": key.a, "dia": key.dia, "spacing": key.bars.spacing, "label": f"U-bars T{key.dia} @ {key.bars.spacing:.0f}",
            "along": {"dia": key_mesh.bars.dia, "spacing": key_mesh.bars.spacing, "label": f"T{key_mesh.bars.dia} @ {key_mesh.bars.spacing:.0f}"}},
    }


def _charts(inp: RetainingWallInput, dz: Design, ka: float, cover: float) -> list[dict[str, Any]]:
    geo, stem = dz.geo, dz.stem
    h, fck, fy, gf = geo.h, float(inp.fck), float(inp.fy), inp.load_factor
    ys = [h * i / 60.0 for i in range(61)]
    if stem.curtail is not None:
        ys = sorted({*ys, stem.curtail.height, stem.curtail.theory})

    def d_at(y: float) -> float:
        return geo.t(h - y) - cover - stem.dia / 2.0

    mu = [[round(y / 1000.0, 4), round(gf * stem_moment(inp, ka, h - y, geo), 2)] for y in ys]
    full = [[round(y / 1000.0, 4), round(resistance(stem.bars.area, d_at(y), fck, fy), 2)] for y in ys]
    series = [{"name": "Factored moment", "kind": "line", "points": mu}, {"name": "All the bars", "kind": "line", "points": full}]
    if stem.curtail is not None:
        half = [[round(y / 1000.0, 4), round(resistance(stem.bars.area / 2.0, d_at(y), fck, fy), 2)] for y in ys]
        series.append({"name": "Half the bars", "kind": "line", "points": half})
        series.append({"name": "Where the stopped bars end", "kind": "point",
                       "points": [[round(stem.curtail.height / 1000.0, 4), round(gf * stem_moment(inp, ka, h - stem.curtail.height, geo), 2)]]})
    return [
        {"id": "stem", "title": "Stem: factored moment and moment of resistance", "x": {"label": "height above the base", "unit": "m"},
         "y": {"label": "M", "unit": "kN m"}, "series": series,
         "note": "Per metre of wall, from the top of the base to the top of the stem. The bars stopped end where half the bars carry the moment, "
                 "extended by d or 12 phi."},
        pressure_chart(inp, dz),
    ]


def pressure_chart(inp: RetainingWallInput, dz: Design) -> dict[str, Any]:
    """The pressure under the base in each case, against the safe bearing pressure."""
    B = dz.geo.B / 1000.0
    xs = [B * i / 60.0 for i in range(61)]
    pressure = []
    for c in dz.st.cases(B):
        q0, k = c.line()
        pressure.append({"name": f"Pressure, {c.name}", "kind": "line", "points": [[round(x, 4), round(max(q0 + k * x, 0.0), 2)] for x in xs]})
    if dz.st.quakes:
        c = max((c for x in dz.st.quakes for c in x.cases(B)), key=lambda c: c.q_max)
        q0, k = c.line()
        pressure.append({"name": f"Pressure, {c.name}", "kind": "line", "points": [[round(x, 4), round(max(q0 + k * x, 0.0), 2)] for x in xs]})
        if inp.bearing_increase_pct:
            qe = bearing_of(inp, 1)
            pressure.append({"name": "Safe bearing pressure in the earthquake", "kind": "line", "points": [[0.0, round(qe, 2)], [round(B, 4), round(qe, 2)]]})
    pressure.append({"name": "Safe bearing pressure", "kind": "line", "points": [[0.0, inp.sbc_kn_m2], [round(B, 4), inp.sbc_kn_m2]]})
    return {"id": "pressure", "title": "Pressure under the base (service)", "x": {"label": "x from the toe", "unit": "m"},
            "y": {"label": "q", "unit": "kN/m2"}, "series": pressure,
            "note": "With and without the surcharge's weight on the heel" + ("; the earthquake's case with the largest pressure" if dz.st.quakes else "")
                    + "; the soil over the toe left out" + ("; the contact pressure, the uplift apart." if dz.st.u > 0 else ".")}


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped", "stop_message": message,
        "checks_passed": sum(1 for c in sheet.checks() if c.ok), "checks_total": len(sheet.checks()), "max_utilisation": None, "key_results": [],
        "data": {}, "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }
