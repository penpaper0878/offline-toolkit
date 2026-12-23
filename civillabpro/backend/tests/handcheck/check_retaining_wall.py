#!/usr/bin/env python3
"""Independent hand check of the cantilever retaining wall engine.

From the clauses of IS 456:2000 and the classical theory of earth pressure, by a different route where one exists:

  * K_a by Coulomb's formula for a vertical back with the wall's friction equal to the backfill's slope, which is Rankine's case
    (engine: Rankine's formula for a sloping backfill); Rankine's least depth as (q / gamma) tan^4(45 - phi/2);
  * the thrusts and their moments by Simpson's rule on the pressure diagrams (engine: closed forms);
  * the weights and their moments from the outlines of the concrete and of the soil over the heel by the shoelace formula
    (engine: rectangles and triangles);
  * the pressure under the base as the line a + b x whose force and moment balance the loads, two equations solved
    (engine: V/B (1 +/- 6 e/B)); the middle third as no negative pressure; beyond it, the triangle that balances them;
  * the heel's and the toe's moments and shears by summing 2000 strips of load and pressure (engine: integrals in closed form);
  * steel areas by bisection on the moment of Annex G-1.1(b) (engine: its closed-form root, with 4.6 for 4 / 0.87, so within
    0.1 percent), each within 0.6 percent of the stress block of Cl. 38.1 solved by bisection too;
  * tau_c from Table 19 written out here; k of Cl. 40.2.1.1 as the straight line 1.3 - 0.002 (D - 150) between 1.0 and 1.3;
  * where half the stem's bars suffice by scanning up the stem in 1 mm steps (engine: bisection);
  * the sizes searched again with all of the above: the engine's wall passes by hand; a base 50 mm thinner fails whatever its
    stem, width and bars; a base 50 mm narrower fails for every toe, and the engine's toe has the least pressure of those that
    pass; a stem 50 mm thinner fails with every bar; a smaller bar fails where the engine's passes;
  * K_p by Coulomb's passive formula for a vertical wall without friction on level ground, cos^2 phi / (1 - sin phi)^2 (engine:
    (1 + sin phi) / (1 - sin phi)); the passive thrust on the base's front face or the key's by Simpson's rule on its pressure;
  * the shear key's least depth by solving K_p gamma (D_f a + a^2/2) = P_p,needed for a, rounded up to 50 mm (engine: a search
    in 50 mm steps), by bisection on the thrust where the soil in front is wet; its moment and shear by Simpson's rule on the
    pressure times the arm; its bars as above, the area also enough to develop them within the base; a key 50 mm narrower fails
    with every bar, and a smaller bar fails at its width;
  * a water table (STR-054): the effective pressure and the water's by Simpson's rule in two pieces split at the water table, on
    the stem, the heel's plane and the soil in front (engine: closed forms over the pieces); the soil over the heel as a dry and a
    wet polygon by the shoelace formula; the uplift and its moment by Simpson's rule on its diagram under the base, and in the
    strips of the heel and the toe (engine: a trapezoid and integrals in closed form);
  * the earthquake (STR-061): C_a and C_p by the trial wedge, the thrust on the wedge's force polygon with the pseudo-static
    accelerations maximised (active) or minimised (passive) over the failure plane's angle (engine: Mononobe and Okabe's closed
    forms); the inertia from the centroids of the concrete's and the soil's outlines by the shoelace formula (engine: rectangles
    and triangles); the increments and the inertia on the stem by Simpson's rule (engine: closed forms); both senses of alpha_v;
  * layered or cohesive soils (STR-062): the vertical stress by summing the layers above, wet and dry; the pressure's kinks (the
    tension crack, the least pressure) found by bisection; Simpson's rule between the boundaries, the water table and the kinks
    (engine: the crossings and the trapezoids in closed form); the soil over the heel by Simpson's rule on its unit weight;
  * layers parallel to a sloping backfill and a cohesive soil under it (STR-064): a cohesive layer's pressure from Mohr's circle
    through the stress on a plane parallel to the slope and touching the envelope, the conjugate stress on the vertical plane along
    the chord (engine: Mazindrani and Ganjali's closed form, integrated in closed form); the kinks with the least pressure by
    bisection, Simpson's rule between them; the soil over the heel as each layer's band, parallel to the surface, cut by the level
    water table, by clipping the polygon (Sutherland and Hodgman) and the shoelace formula (engine: columns across the heel); the
    heel's strips with the column at each point; the earthquake with layers, each layer's C_a and C_a' by its own trial wedges.

Run:  python tests/handcheck/check_retaining_wall.py
"""

from __future__ import annotations

import functools
import math
import pathlib
import sys
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from earthwork_by_hand import dig, prismoid  # noqa: E402  (earthwork by hand)

from app.modules.structural.domain.retaining_wall import RetainingWallInput, design_retaining_wall  # noqa: E402
from app.modules.structural.domain.retaining_wall import _with as _WITH  # noqa: E402
from app.modules.structural.domain.retaining_wall import active_sloping as _ASL  # noqa: E402
from app.modules.structural.domain.retaining_wall import column as _COL  # noqa: E402
from app.modules.structural.domain.retaining_wall import complete as _COMPLETE  # noqa: E402
from app.modules.structural.domain.retaining_wall import cp_quake as _CPQ  # noqa: E402
from app.modules.structural.domain.retaining_wall import curved_integrals as _CI  # noqa: E402
from app.modules.structural.domain.retaining_wall import heads as _HEADS  # noqa: E402
from app.modules.structural.domain.retaining_wall import ka_rankine as _KA  # noqa: E402
from app.modules.structural.domain.retaining_wall import key_actions as _KEY_ACTIONS  # noqa: E402  (to build faulty engines from)
from app.modules.structural.domain.retaining_wall import kp_rankine as _KP  # noqa: E402
from app.modules.structural.domain.retaining_wall import quake_alpha_v as _AV  # noqa: E402
from app.modules.structural.domain.retaining_wall import quake_coefficients as _QC  # noqa: E402
from app.modules.structural.domain.retaining_wall import quake_raise as _QR  # noqa: E402
from app.modules.structural.domain.retaining_wall import soil_over_heel as _SOH  # noqa: E402
from app.modules.structural.domain.retaining_wall import soils as _SOILS  # noqa: E402
from app.modules.structural.domain.retaining_wall import toe_at as _TOE_AT  # noqa: E402
from app.modules.structural.domain.retaining_wall import trial_key_depth as _TKD  # noqa: E402
from app.modules.structural.domain.retaining_wall import water_depth as _WD  # noqa: E402

BASE = dict(
    mark="RW1", length_mm=10000, wall="cantilever", counterfort_spacing_mm=3000, counterfort_thickness_mm=300, retained_height_mm=4000, soil_unit_weight_kn_m3=18, phi_deg=30, backfill_slope_deg=0, surcharge_kn_m2=10,
    sbc_kn_m2=200, friction=0.5, founding_depth_mm=None, pcc_thickness_mm=75, pcc_margin_mm=150, working_space_mm=0,
    side_slope=0, stem_top_mm=200, stem_base_mm=None, base_thickness_mm=None, toe_mm=None,
    heel_mm=None, steel_cost_ratio=10, load_factor=1.5, concrete_unit_weight_kn_m3=25, fck=25, fy=415, exposure="moderate", clear_cover_mm=None,
    max_aggregate_mm=20, stem_bar_dia_mm=None, base_bar_dia_mm=None, sliding_resistance="friction", key_depth_mm=None,
    water="drained", water_table_mm=0, saturated_unit_weight_kn_m3=20, earthquake="none", alpha_h=0.1, alpha_v=None, bearing_increase_pct=0,
    cohesion_kn_m2=0, layers="one", layer1_mm=2000, layer2_mm=1000, layer2_unit_weight_kn_m3=19, layer2_phi_deg=33, layer2_cohesion_kn_m2=0,
    layer2_saturated_unit_weight_kn_m3=20, layer3_unit_weight_kn_m3=20, layer3_phi_deg=36, layer3_cohesion_kn_m2=0, layer3_saturated_unit_weight_kn_m3=21,
)

# By hand for the defaults: K_a = 1/3; D_f,min = (200 / 18)(1/3)^2 = 1.235 m, so 1250; H = 5250 and, under a 350 base, h = 4900;
# M_u at the stem's base = 1.5 x (1/3)(18 x 4.9^3 / 6 + 10 x 4.9^2 / 2) = 1.5 x (1/3)(352.95 + 120.05) = 236.5 kN m.
BASE_EXPECTED = dict(db=350.0, tb=350.0, toe=300.0, heel=2850.0, B=3500.0, df=1250.0)

# name, inputs, and the checks the engine must fail (and the hand check with it)
CASES: list[tuple[str, dict] | tuple[str, dict, set[str]]] = [
    ("level, no surcharge", dict(surcharge_kn_m2=0)),
    ("sloping backfill", dict(retained_height_mm=3000, backfill_slope_deg=20, surcharge_kn_m2=0)),
    ("slope with a surcharge", dict(backfill_slope_deg=15, surcharge_kn_m2=10)),
    ("tall wall", dict(retained_height_mm=7000, stem_top_mm=250)),
    ("short wall", dict(retained_height_mm=1500)),
    ("low wall: every bar to the top", dict(retained_height_mm=1000)),
    ("founded too shallow", dict(retained_height_mm=1000, founding_depth_mm=600), {"founding"}),
    ("heavy surcharge", dict(surcharge_kn_m2=50)),
    ("poor soil", dict(sbc_kn_m2=120, friction=0.4, phi_deg=26)),
    ("strong soil", dict(sbc_kn_m2=400, phi_deg=36, soil_unit_weight_kn_m3=20)),
    ("Fe500 M30", dict(fy=500, fck=30)),
    ("Fe250 M20, mild", dict(fy=250, fck=20, exposure="mild")),
    ("founding depth entered", dict(founding_depth_mm=2000)),
    ("severe exposure, cover entered", dict(exposure="severe", fck=30, clear_cover_mm=75)),
    ("fixed T16 stem bars", dict(stem_bar_dia_mm=16)),
    ("fixed T12 base bars", dict(base_bar_dia_mm=12)),
    ("stem's base entered", dict(stem_base_mm=450)),
    ("base entered", dict(base_thickness_mm=500)),
    ("toe and heel entered", dict(toe_mm=1000, heel_mm=2500), {"sliding"}),
    ("passive pressure in front", dict(sliding_resistance="passive")),
    ("passive pressure, sloping backfill", dict(sliding_resistance="passive", retained_height_mm=3000, backfill_slope_deg=20, surcharge_kn_m2=0)),
    ("shear key, the least depth", dict(sliding_resistance="key")),
    ("shear key entered, 300 deep", dict(sliding_resistance="key", key_depth_mm=300)),
    ("shear key, low friction", dict(sliding_resistance="key", friction=0.4)),
    ("shear key, high friction: the shallowest", dict(sliding_resistance="key", friction=0.7)),
    ("shear key not needed", dict(sliding_resistance="key", friction=0.6, toe_mm=300, heel_mm=2850)),
    ("shear key, toe and heel entered", dict(sliding_resistance="key", toe_mm=1000, heel_mm=2500)),
    ("shear key entered too shallow", dict(sliding_resistance="key", key_depth_mm=150, toe_mm=1000, heel_mm=2500), {"sliding"}),
    ("shear key, tall wall", dict(sliding_resistance="key", retained_height_mm=7000, stem_top_mm=250)),
    ("shear key, Fe250 M20", dict(sliding_resistance="key", fy=250, fck=20, exposure="mild")),
    ("shear key, poor soil founded deep", dict(sliding_resistance="key", sbc_kn_m2=120, friction=0.4, phi_deg=26, founding_depth_mm=1800)),
    ("a working space and sloping sides", dict(founding_depth_mm=2000, working_space_mm=600, side_slope=0.5)),
    ("shear key under a thick levelling course, steep sides", dict(sliding_resistance="key", key_depth_mm=400, pcc_thickness_mm=150, pcc_margin_mm=300,
                                                                  side_slope=1.0)),
    ("shear key within the levelling course", dict(sliding_resistance="key", key_depth_mm=300, pcc_thickness_mm=300)),
    ("shear key, no levelling course", dict(sliding_resistance="key", pcc_thickness_mm=0, working_space_mm=300, side_slope=0.25)),
    ("base too narrow entered", dict(toe_mm=300, heel_mm=1500), {"overturning", "sliding", "middle_third", "bearing"}),
    ("water up to the top", dict(water="water_table", water_table_mm=0)),
    ("water table 2 m down", dict(water="water_table", water_table_mm=2000)),
    ("water table below the ground in front", dict(water="water_table", water_table_mm=4500)),
    ("water table below the base", dict(water="water_table", water_table_mm=6000)),
    ("water, sloping backfill", dict(water="water_table", water_table_mm=1500, retained_height_mm=3000, backfill_slope_deg=15)),
    ("water, heavy saturated soil", dict(water="water_table", water_table_mm=1000, saturated_unit_weight_kn_m3=22, phi_deg=34)),
    ("water, passive pressure in front", dict(water="water_table", water_table_mm=4500, sliding_resistance="passive")),
    ("water, shear key", dict(water="water_table", water_table_mm=1500, sliding_resistance="key")),
    ("water in front, shear key in wet soil", dict(water="water_table", water_table_mm=4400, sliding_resistance="key", friction=0.4)),
    ("water, Fe500 tall wall", dict(water="water_table", water_table_mm=3000, retained_height_mm=6000, stem_top_mm=250, fy=500, fck=30)),
    ("earthquake", dict(earthquake="seismic")),
    ("earthquake, bearing increased", dict(earthquake="seismic", bearing_increase_pct=25, sbc_kn_m2=150)),
    ("earthquake, shear key", dict(earthquake="seismic", sliding_resistance="key")),
    ("earthquake, passive pressure, alpha_v nought", dict(earthquake="seismic", sliding_resistance="passive", alpha_v=0.0)),
    ("earthquake, sloping backfill", dict(earthquake="seismic", alpha_h=0.08, retained_height_mm=3000, backfill_slope_deg=10)),
    ("earthquake, alpha_v entered, strong soil", dict(earthquake="seismic", alpha_h=0.16, alpha_v=0.05, phi_deg=36, soil_unit_weight_kn_m3=20,
                                                      sbc_kn_m2=400, bearing_increase_pct=50, friction=0.6)),
    ("earthquake, short wall, no surcharge", dict(earthquake="seismic", retained_height_mm=2000, surcharge_kn_m2=0, alpha_h=0.12)),
    ("earthquake, Fe500 with a key", dict(earthquake="seismic", sliding_resistance="key", fy=500, fck=30, retained_height_mm=5000, stem_top_mm=250)),
    ("earthquake, the static wall's base entered", dict(earthquake="seismic", toe_mm=300, heel_mm=2850),
     {"sliding_eq", "middle_third_eq", "bearing_eq"}),
    # the earthquake with a water table (STR-063, interpretation 211)
    ("earthquake, water below the ground in front", dict(earthquake="seismic", water="water_table", water_table_mm=4500)),
    ("earthquake, water 2 m down, a key, mu 0.6", dict(earthquake="seismic", water="water_table", water_table_mm=2000, sliding_resistance="key",
                                                       friction=0.6, alpha_h=0.06)),
    ("earthquake, water below the base", dict(earthquake="seismic", water="water_table", water_table_mm=9000)),
    ("earthquake, water in front, passive pressure", dict(earthquake="seismic", water="water_table", water_table_mm=4400,
                                                          sliding_resistance="passive", friction=0.6)),
    ("earthquake, water, Fe500 tall wall with a key", dict(earthquake="seismic", water="water_table", water_table_mm=4000, retained_height_mm=6000,
                                                           stem_top_mm=250, fy=500, fck=30, sliding_resistance="key", friction=0.6, alpha_h=0.06)),
    ("earthquake, water, sloping backfill", dict(earthquake="seismic", water="water_table", water_table_mm=2500, retained_height_mm=3000,
                                                 backfill_slope_deg=8, alpha_h=0.06, friction=0.6)),
    ("earthquake, water 3 m down, strong soil", dict(earthquake="seismic", water="water_table", water_table_mm=3000, phi_deg=36,
                                                     soil_unit_weight_kn_m3=19, saturated_unit_weight_kn_m3=21, alpha_h=0.08, friction=0.6)),
    ("earthquake, water 1.5 m down, alpha_v nought, key in wet soil", dict(earthquake="seismic", water="water_table", water_table_mm=1500,
                                                                           alpha_v=0.0, alpha_h=0.05, sliding_resistance="key", friction=0.65)),
    ("earthquake, water 3 m down, the drained wall's base entered", dict(earthquake="seismic", water="water_table", water_table_mm=3000, toe_mm=750,
                                                                        heel_mm=4750), {"sliding_eq"}),
    ("cohesive soil", dict(cohesion_kn_m2=5)),
    ("cohesive soil, the least pressure throughout", dict(cohesion_kn_m2=15)),
    ("cohesive soil, no surcharge", dict(cohesion_kn_m2=3, surcharge_kn_m2=0)),
    ("cohesive soil, heavy surcharge, passive pressure", dict(cohesion_kn_m2=4, surcharge_kn_m2=40, sliding_resistance="passive")),
    ("cohesive soil, water table", dict(cohesion_kn_m2=6, water="water_table", water_table_mm=2000)),
    ("two layers", dict(layers="two")),
    ("two layers, a weak deep layer", dict(layers="two", layer1_mm=3000, layer2_unit_weight_kn_m3=17, layer2_phi_deg=24)),
    ("two layers, passive pressure in front", dict(layers="two", sliding_resistance="passive")),
    ("two layers, cohesive deep layer, water to the top", dict(layers="two", layer2_cohesion_kn_m2=10, water="water_table", water_table_mm=0)),
    ("three layers, cohesive middle, water table", dict(layers="three", layer2_cohesion_kn_m2=8, water="water_table", water_table_mm=2500)),
    ("three layers, a key", dict(layers="three", sliding_resistance="key", layer3_phi_deg=28, layer3_unit_weight_kn_m3=18)),
    ("two layers cohesive on top, Fe500 tall wall", dict(layers="two", layer1_mm=3000, cohesion_kn_m2=4, retained_height_mm=6000, stem_top_mm=250,
                                                         fy=500, fck=30)),
    ("three layers, the drained wall's base entered", dict(layers="three", layer2_phi_deg=26, layer3_phi_deg=25, layer2_unit_weight_kn_m3=20,
                                                          layer3_unit_weight_kn_m3=20, toe_mm=300, heel_mm=2850),
     {"sliding", "middle_third", "bearing"}),
    # STR-064: layers parallel to a sloping backfill, a cohesive soil under a slope, the earthquake with layers
    ("two layers under a slope", dict(layers="two", backfill_slope_deg=10)),
    ("cohesive soil under a slope", dict(cohesion_kn_m2=5, backfill_slope_deg=10)),
    ("cohesive soil under a steep slope, no surcharge", dict(cohesion_kn_m2=15, backfill_slope_deg=15, surcharge_kn_m2=0)),
    ("three layers under a slope, cohesive middle, water table", dict(layers="three", layer2_cohesion_kn_m2=8, backfill_slope_deg=12,
                                                                     water="water_table", water_table_mm=2500)),
    ("two layers under a slope cohesive on top, a key", dict(layers="two", cohesion_kn_m2=4, backfill_slope_deg=12, sliding_resistance="key",
                                                             layer2_phi_deg=28)),
    ("earthquake, two layers", dict(layers="two", earthquake="seismic")),
    ("earthquake, two layers under a slope, water, a key", dict(layers="two", earthquake="seismic", backfill_slope_deg=8, water="water_table",
                                                                water_table_mm=3000, sliding_resistance="key", friction=0.6, alpha_h=0.06)),
    ("earthquake, three layers, water in front, passive pressure", dict(layers="three", earthquake="seismic", water="water_table",
                                                                       water_table_mm=4400, sliding_resistance="passive", friction=0.6,
                                                                       layer3_phi_deg=28)),
    ("earthquake, two layers, a weak deep layer, alpha_v nought", dict(layers="two", earthquake="seismic", layer1_mm=3000, layer2_phi_deg=26,
                                                                      layer2_unit_weight_kn_m3=17, alpha_v=0)),
    # STR-067: a cohesive soil in the earthquake (interpretation 241)
    ("earthquake, cohesive soil", dict(earthquake="seismic", cohesion_kn_m2=5)),
    ("earthquake, cohesive soil, the least pressure throughout", dict(earthquake="seismic", cohesion_kn_m2=15)),
    ("earthquake, cohesive soil, no surcharge, alpha_v nought", dict(earthquake="seismic", cohesion_kn_m2=4, surcharge_kn_m2=0, alpha_v=0)),
    ("earthquake, cohesive soil, heavy surcharge, a key", dict(earthquake="seismic", cohesion_kn_m2=4, surcharge_kn_m2=35,
                                                              sliding_resistance="key")),  # 40: the heel's T25 at 100 within 0.03 % (interpretation 2)
    ("earthquake, cohesive soil, water 2 m down", dict(earthquake="seismic", cohesion_kn_m2=6, water="water_table", water_table_mm=2000,
                                                       alpha_h=0.06, friction=0.6)),
    ("earthquake, cohesive soil under a slope", dict(earthquake="seismic", cohesion_kn_m2=5, backfill_slope_deg=10)),
    ("earthquake, cohesive soil under a steep slope, no surcharge, passive pressure", dict(earthquake="seismic", cohesion_kn_m2=12,
                                                                                         backfill_slope_deg=15, surcharge_kn_m2=0,
                                                                                         sliding_resistance="passive", alpha_h=0.08)),
    ("earthquake, two layers cohesive on top", dict(layers="two", earthquake="seismic", cohesion_kn_m2=5)),
    ("earthquake, three layers under a slope, cohesive middle, water", dict(layers="three", earthquake="seismic", layer2_cohesion_kn_m2=8,
                                                                           backfill_slope_deg=8, water="water_table", water_table_mm=2500,
                                                                           alpha_h=0.06, friction=0.6)),
    # STR-060: a thinner, wider base where it costs less
    ("high friction, tall wall: a thinner, wider base", dict(friction=0.7, retained_height_mm=6000)),
    ("high friction, tall wall, steel dear: widened less", dict(friction=0.7, retained_height_mm=6000, steel_cost_ratio=30)),
    ("the least concrete", dict(steel_cost_ratio=0)),
    ("the least concrete, with a key", dict(steel_cost_ratio=0, sliding_resistance="key")),
]

STOPS: list[tuple[str, dict, str]] = [
    ("the stem entered far too thin", dict(retained_height_mm=6000, stem_base_mm=200), "The stem's thickness entered needs compression steel"),
    ("the base entered far too thin", dict(base_thickness_mm=200, toe_mm=300, heel_mm=4000), "The base's thickness entered needs compression steel"),
    ("soil too weak for any base", dict(retained_height_mm=8000, sbc_kn_m2=60), "No base up to 15 m wide"),
    ("earthquake, water up to the top", dict(earthquake="seismic", water="water_table", water_table_mm=0), "No base up to 15 m wide"),
    ("the uplift under a long toe more than the weight", dict(water="water_table", water_table_mm=0, retained_height_mm=1000, founding_depth_mm=3000,
                                                             base_thickness_mm=1000, toe_mm=4000, heel_mm=300), "The uplift under the base is more"),
]

# Table 19, tau_c in N/mm2, as commonly published
_PT = (0.15, 0.25, 0.50, 0.75, 1.00, 1.25, 1.50, 1.75, 2.00, 2.25, 2.50, 2.75, 3.00)
_TABLE19 = {
    20: (0.28, 0.36, 0.48, 0.56, 0.62, 0.67, 0.72, 0.75, 0.79, 0.81, 0.82, 0.82, 0.82),
    25: (0.29, 0.36, 0.49, 0.57, 0.64, 0.70, 0.74, 0.78, 0.82, 0.85, 0.88, 0.90, 0.92),
    30: (0.29, 0.37, 0.50, 0.59, 0.66, 0.71, 0.76, 0.80, 0.84, 0.88, 0.91, 0.94, 0.96),
    35: (0.29, 0.37, 0.50, 0.59, 0.67, 0.73, 0.78, 0.82, 0.86, 0.90, 0.93, 0.96, 0.99),
    40: (0.30, 0.38, 0.51, 0.60, 0.68, 0.74, 0.79, 0.84, 0.88, 0.92, 0.95, 0.98, 1.01),
}
_BOND = {20: 1.2, 25: 1.4, 30: 1.5, 35: 1.7, 40: 1.9}  # Cl. 26.2.1.1, plain bars in tension
_COVER = {"mild": 20, "moderate": 30, "severe": 45, "very_severe": 50, "extreme": 75}  # Table 16
_GRADE = {"mild": 20, "moderate": 25, "severe": 30, "very_severe": 35, "extreme": 40}  # Table 5
DIAS = (10, 12, 16, 20, 25)
GW = 9.81  # kN/m3, fresh water
AS_TOL = 1e-3  # the closed form of Annex G-1.1(b) takes 4.6 for 4 / 0.87
MESH = (8, 10, 12)


def table19(fck: float, pt: float) -> float:
    row = _TABLE19[int(fck)]
    if pt <= _PT[0]:
        return row[0]
    if pt >= _PT[-1]:
        return row[-1]
    k = next(i for i in range(1, len(_PT)) if pt <= _PT[i])
    return row[k - 1] + (row[k] - row[k - 1]) * (pt - _PT[k - 1]) / (_PT[k] - _PT[k - 1])


def k_slab(D: float) -> float:
    """Cl. 40.2.1.1: 1.30 at 150 mm or less falling by 0.05 every 25 mm to 1.00 at 300 mm or more."""
    return min(max(1.3 - 0.002 * (D - 150.0), 1.0), 1.3)


def steel(m_knm: float, b: float, d: float, fck: float, fy: float) -> float:
    """By bisection on Annex G-1.1(b), M = 0.87 f_y A_s d (1 - A_s f_y / (b d f_ck)), below the parabola's turning point."""
    if m_knm <= 0:
        return 0.0
    lo, hi = 0.0, 0.5 * fck * b * d / fy
    for _ in range(200):
        a = (lo + hi) / 2
        if moment_of(a, d, fck, fy, b) < m_knm:
            lo = a
        else:
            hi = a
    return (lo + hi) / 2


def steel_block(m_knm: float, b: float, d: float, fck: float, fy: float) -> float:
    """By bisection on the stress block of Cl. 38.1: 0.36 f_ck b x (d - 0.42 x) = M, A_s = 0.36 f_ck b x / (0.87 f_y)."""
    lo, hi = 0.0, d
    for _ in range(200):
        x = (lo + hi) / 2
        if 0.36 * fck * b * x * (d - 0.42 * x) / 1e6 < m_knm:
            lo = x
        else:
            hi = x
    return 0.36 * fck * b * x / (0.87 * fy)


def moment_of(as_: float, d: float, fck: float, fy: float, b: float = 1000.0) -> float:
    """Annex G-1.1(b): the moment of resistance with A_s, kN m."""
    return 0.87 * fy * as_ * d * (1 - as_ * fy / (b * d * fck)) / 1e6


def mu_lim(fck: float, fy: float, b: float, d: float) -> float:
    xm = 0.0035 / (0.0055 + 0.87 * fy / 2e5) * d
    return 0.36 * fck * b * xm * (d - 0.42 * xm) / 1e6


def ld(dia: float, fck: float, fy: float) -> float:
    tbd = _BOND[int(min(fck, 40))] * (1.6 if fy >= 415 else 1.0)
    return dia * 0.87 * fy / (4 * tbd)


def ceil_to(x: float, step: float) -> float:
    return math.ceil(x / step - 1e-9) * step


def floor_to(x: float, step: float) -> float:
    return math.floor(x / step + 1e-9) * step


def pct(fy: float) -> float:
    """Cl. 26.5.2.1: the least steel, a fraction of the gross section."""
    return 0.0015 if fy <= 250 else 0.0012


def bars(as_req: float, dia: float, s_max: float) -> tuple[float, float]:
    """(spacing, area per metre): the area at a spacing in 10 mm steps, not more than the maximum."""
    a = math.pi * dia * dia / 4
    s = floor_to(min(1000 * a / as_req if as_req > 0 else s_max, s_max), 10)
    return s, 1000 * a / s


def simpson(f, a: float, b: float, n: int = 20) -> float:
    if b <= a:
        return 0.0
    h = (b - a) / n
    return h / 3 * (f(a) + f(b) + sum((4 if i % 2 else 2) * f(a + i * h) for i in range(1, n)))


def simpson2(f, a: float, b: float, kink: float, n: int = 20) -> float:
    """Simpson's rule in two pieces, split where the integrand bends (the water table), each exact for a cubic."""
    if kink <= a or kink >= b:
        return simpson(f, a, b, n)
    return simpson(f, a, kink, n) + simpson(f, kink, b, n)


def hw_of(s: dict) -> float:
    """The water table's depth below the top of the backfill at the wall, m; infinite when drained."""
    return s["water_table_mm"] / 1000 if s["water"] == "water_table" else math.inf


def sigma(s: dict, z: float, zw: float) -> float:
    """The vertical effective stress z m below a surface with the water table zw m below it."""
    g, gsub = s["soil_unit_weight_kn_m3"], s["saturated_unit_weight_kn_m3"] - GW
    return g * z if z <= zw else g * zw + gsub * (z - zw)


def layers_of(s: dict) -> list[tuple[float, float, float, float, float, float]]:
    """(top, bottom, gamma, phi, c', gamma_sat) of each layer, m below the top of the backfill; the deepest on without end."""
    rows = [(s["soil_unit_weight_kn_m3"], s["phi_deg"], s["cohesion_kn_m2"], s["saturated_unit_weight_kn_m3"])]
    tops = [0.0]
    if s["layers"] in ("two", "three"):
        rows.append((s["layer2_unit_weight_kn_m3"], s["layer2_phi_deg"], s["layer2_cohesion_kn_m2"], s["layer2_saturated_unit_weight_kn_m3"]))
        tops.append(s["layer1_mm"] / 1000)
    if s["layers"] == "three":
        rows.append((s["layer3_unit_weight_kn_m3"], s["layer3_phi_deg"], s["layer3_cohesion_kn_m2"], s["layer3_saturated_unit_weight_kn_m3"]))
        tops.append(tops[-1] + s["layer2_mm"] / 1000)
    bottoms = [*tops[1:], math.inf]
    return [(t, b, *r) for t, b, r in zip(tops, bottoms, rows, strict=True)]


def profiled_h(s: dict) -> bool:
    return s["layers"] != "one" or s["cohesion_kn_m2"] > 0


def front_soil(s: dict) -> dict:
    """The soil in front and under the base: the deepest layer."""
    _, _, g, phi, c, gsat = layers_of(s)[-1]
    return dict(s, soil_unit_weight_kn_m3=g, phi_deg=phi, saturated_unit_weight_kn_m3=gsat)


def sigma_l(s: dict, z: float, zw: float) -> float:
    """The vertical effective stress z m below the top of a level layered backfill: each layer's share above z, dry above the water
    table and submerged below it."""
    out = 0.0
    for top, bot, g, _, _, gsat in layers_of(s):
        a, b = top, min(bot, z)
        if b <= a:
            continue
        dry = max(min(b, zw) - a, 0.0)
        out += g * dry + (gsat - GW) * (b - a - dry)
    return out


def layer_at(s: dict, z: float) -> tuple:
    """The layer at z, the lower one at a boundary."""
    return [ly for ly in layers_of(s) if ly[0] <= z][-1]


def mohr_active(phi: float, c: float, beta: float, sv: float) -> float:
    """The active pressure on a vertical plane under a backfill sloping at beta, parallel to the slope, with the vertical stress sv, from
    Mohr's circle: the stress on a plane parallel to the slope is (sv cos^2 beta, sv cos beta sin beta); the active circle passes through
    it and touches the envelope c' + sigma tan phi, its centre s the smaller root of (x_A - s)^2 + y_A^2 = (s sin phi + c' cos phi)^2;
    the stress on the vertical plane, conjugate, lies on the same line through the origin at beta, at the chord's other end, 2 s cos beta
    less sv cos beta (negative where the soil would be in tension)."""
    b, f = math.radians(beta), math.radians(phi)
    xa, ya = sv * math.cos(b) ** 2, sv * math.cos(b) * math.sin(b)
    qa, qb, qc = math.cos(f) ** 2, -2 * (xa + c * math.sin(f) * math.cos(f)), xa * xa + ya * ya - (c * math.cos(f)) ** 2
    centre = (-qb - math.sqrt(qb * qb - 4 * qa * qc)) / (2 * qa)
    return 2 * centre * math.cos(b) - sv * math.cos(b)


def bell(s: dict, z: float, zw: float, q: float, sign: int = 0) -> tuple[float, float]:
    """(the active pressure on the vertical plane, inclined at the backfill's slope, the least pressure) at z below the surface there,
    the layers parallel to it: Rankine and Bell's K_a (sigma'_v + q) - 2 c' sqrt(K_a) for a level backfill, Coulomb's K_a with
    delta = beta for a cohesionless layer under a slope, Mohr's circle for a cohesive one; the least pressure 5 z in a cohesive layer,
    else nought. In an earthquake's case (sign +1 or -1, s holding QUAKE_KEYS) the layer's C by the trial wedges (C_a' below the water
    table) on the stress, less on a level backfill the least of a trial wedge's thrust from its cohesion, and under a slope Mohr's
    pressure raised by (C - K_a) on the stress; the least pressure 5 z C / K_a (interpretation 241)."""
    ly = layer_at(s, z)
    _, _, _, phi, c, _ = ly
    beta = s["backfill_slope_deg"]
    if sign:
        cq = layer_coefficients(s, sign)[layers_of(s).index(ly)][0 if z < zw else 1]
        ka, sv = ka_coulomb(phi, beta), sigma_l(s, z, zw) + q
        p = mohr_active(phi, c, beta, sv) + (cq - ka) * sv if c > 0 and beta > 0 else cq * sv - c * kc_wedge(phi)
        return p, (5.0 * z * cq / ka if c > 0 else 0.0)
    if c > 0 and beta > 0:
        return mohr_active(phi, c, beta, sigma_l(s, z, zw) + q), 5.0 * z
    ka = ka_coulomb(phi, beta)
    return ka * (sigma_l(s, z, zw) + q) - 2 * c * math.sqrt(ka), (5.0 * z if c > 0 else 0.0)


def pa(s: dict, z: float, zw: float, q: float, sign: int = 0) -> float:
    b, floor = bell(s, z, zw, q, sign)
    return max(b, floor)


SOIL_KEYS = ("soil_unit_weight_kn_m3", "phi_deg", "cohesion_kn_m2", "saturated_unit_weight_kn_m3", "layers", "layer1_mm", "layer2_mm",
             "layer2_unit_weight_kn_m3", "layer2_phi_deg", "layer2_cohesion_kn_m2", "layer2_saturated_unit_weight_kn_m3", "layer3_unit_weight_kn_m3",
             "layer3_phi_deg", "layer3_cohesion_kn_m2", "layer3_saturated_unit_weight_kn_m3", "backfill_slope_deg")
QUAKE_KEYS = (*SOIL_KEYS, "alpha_h", "alpha_v", "water")


def soil_of(s: dict, sign: int = 0) -> tuple:
    """The inputs the pressure depends on, the earthquake's too in an earthquake's case, as a key for the caches."""
    return tuple((k, s[k]) for k in (QUAKE_KEYS if sign else SOIL_KEYS))


def breaks(s: dict, zw: float, q: float, a: float, b: float, sign: int = 0) -> list[float]:
    """The points over a to b where the pressure jumps or bends: the layers' boundaries, the water table, and where Bell's pressure
    meets the least pressure, found once for the soil over 0 to 30 m (in an earthquake's case, the earthquake's pressure)."""
    every = _breaks(soil_of(s, sign), zw, q, sign)
    return [a, *(x for x in every if a + 1e-12 < x < b - 1e-12), b]


@functools.cache
def _breaks(soil: tuple, zw: float, q: float, sign: int = 0) -> tuple[float, ...]:
    s = dict(soil)
    pts = sorted({0.0, 30.0, *(ly[0] for ly in layers_of(s) if 0 < ly[0] < 30), *((zw,) if 0 < zw < 30 else ())})
    out = [pts[0]]
    for u, v in zip(pts, pts[1:], strict=False):
        def g(z: float, u: float = u, v: float = v) -> float:
            bz, fz = bell(s, min(max(z, u + 1e-12), v - 1e-12), zw, q, sign)
            return bz - fz
        xs = [u + (v - u) * i / 400 for i in range(401)]
        for x0, x1 in zip(xs, xs[1:], strict=False):
            if g(x0) * g(x1) < 0:
                lo, hi = x0, x1
                for _ in range(100):
                    mid = (lo + hi) / 2
                    lo, hi = (mid, hi) if g(lo) * g(mid) > 0 else (lo, mid)
                out.append((lo + hi) / 2)
        out.append(v)
    return tuple(out)


def crack(s: dict, zw: float, q: float, sign: int = 0) -> float:
    """The tension crack's depth, m: the first depth below which the pressure (the earthquake's in its case) is positive, by bisection,
    nought where it is positive from the top."""
    lo, hi = 0.0, 30.0
    if bell(s, 1e-9, zw, q, sign)[0] > 0:
        return 0.0
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if all(bell(s, mid * f, zw, q, sign)[0] <= 0 for f in (0.25, 0.5, 0.75, 1.0)) else (lo, mid)
    return hi


def integ(f, pts: list[float], n: int = 8) -> float:
    """Simpson's rule on each piece between the points, each piece shrunk by a hair so a jump is taken from its own side."""
    return sum(simpson(lambda z, u=u, v=v: f(min(max(z, u + 1e-12), v - 1e-12)), u, v, n) for u, v in zip(pts, pts[1:], strict=False))


@functools.cache
def _earth(items: tuple, ka: float, ca: float, zw: float, hv: float, ca_w: float | None = None, sign: int = 0) -> tuple[float, ...]:
    """The thrusts on the heel's plane hv m high and their moments about its foot, by Simpson's rule (cached: they do not depend on the
    toe or the heel but through hv): the soil's and the surcharge's at the coefficient ca (ca_w below the water table), their increments
    over the static, the soil's and the surcharge's static moments, and the water's thrust and moment."""
    s, q = dict(items), dict(items)["surcharge_kn_m2"]
    cw = ca if ca_w is None else ca_w
    p_s = integ(lambda z: (ca if z < zw else cw) * sigma(s, z, zw), cuts(0, hv, zw))
    p_q = integ(lambda z: (ca if z < zw else cw) * q, cuts(0, hv, zw))
    dp_s = p_s - simpson2(lambda z: ka * sigma(s, z, zw), 0, hv, zw)  # the dynamic increments: the thrusts less the static
    dp_q = p_q - simpson(lambda z: ka * q, 0, hv)
    m_s = simpson2(lambda z: ka * sigma(s, z, zw) * (hv - z), 0, hv, zw)
    m_q = simpson(lambda z: ka * q * (hv - z), 0, hv)
    p_w = simpson2(lambda z: u_water(z, zw), 0, hv, zw)
    m_w = simpson2(lambda z: u_water(z, zw) * (hv - z), 0, hv, zw)
    if profiled_h(s):  # layer by layer; the surcharge's share the thrust with it less that without
        p_s, m_s, p_q, m_q = _thrusts(soil_of(s), zw, q, hv)
        dp_s = dp_q = 0.0
        if sign and any(ly[4] > 0 for ly in layers_of(s)):  # with cohesion: the earthquake's pressure, less the static (interpretation 241)
            e_s, _, e_q, _ = _thrusts(soil_of(s, sign), zw, q, hv, sign)
            dp_s, dp_q, p_s, p_q = e_s - p_s, e_q - p_q, e_s, e_q
        elif sign:  # in the earthquake each layer on its own C_a, C_a' below the water table, less the static (interpretation 212)
            cs = layer_coefficients(s, sign)
            pts = sorted({0.0, hv, *(ly[0] for ly in layers_of(s) if 0 < ly[0] < hv), *((zw,) if 0 < zw < hv else ())})

            def c(z: float) -> float:
                return cs[layers_of(s).index(layer_at(s, z))][0 if z < zw else 1]
            e_s, e_q = integ(lambda z: c(z) * sigma_l(s, z, zw), pts), integ(lambda z: c(z) * q, pts)
            dp_s, dp_q, p_s, p_q = e_s - p_s, e_q - p_q, e_s, e_q
    return p_s, p_q, dp_s, dp_q, m_s, m_q, p_w, m_w


def layer_coefficients(s: dict, sign: int) -> list[tuple[float, float]]:
    """Each layer's (C_a, C_a') in an earthquake's case by the trial wedges on its own phi and gamma_sat (interpretation 212)."""
    return _layer_coefficients(tuple((k, s[k]) for k in (*SOIL_KEYS, "alpha_h", "alpha_v", "water")), sign)


@functools.cache
def _layer_coefficients(items: tuple, sign: int) -> list[tuple[float, float]]:
    s = dict(items)
    out = []
    for _, _, _, phi, _, gsat in layers_of(s):
        ca = ca_wedge(phi, s["backfill_slope_deg"], s["alpha_h"], sign * alpha_v(s))
        out.append((ca, ca_wedge_wet(phi, s["backfill_slope_deg"], s["alpha_h"], sign * alpha_v(s), gsat) if s["water"] == "water_table" else ca))
    return out


@functools.cache
def _thrusts(soil: tuple, zw: float, q: float, hv: float, sign: int = 0) -> tuple[float, float, float, float]:
    """(P_s, its moment about the plane's foot, P_q, its moment) of a layered or cohesive soil on a plane hv m high, by Simpson's
    rule between the breaks; the surcharge's the thrust with it less that without; in an earthquake's case the earthquake's pressure."""
    s = dict(soil)
    b0, b1 = breaks(s, zw, 0.0, 0, hv, sign), breaks(s, zw, q, 0, hv, sign)
    p_s, m_s = integ(lambda z: pa(s, z, zw, 0.0, sign), b0), integ(lambda z: pa(s, z, zw, 0.0, sign) * (hv - z), b0)
    return p_s, m_s, integ(lambda z: pa(s, z, zw, q, sign), b1) - p_s, integ(lambda z: pa(s, z, zw, q, sign) * (hv - z), b1) - m_s


@functools.cache
def _column(items: tuple, h: float) -> float:
    return column(dict(items), h)


def column(s: dict, h: float, zw: float | None = None) -> float:
    """The weight of a column of soil h m high from the backfill's surface, 1 m2 in plan, the water table zw below it (at the wall where
    not given): Simpson on its unit weight, gamma above the water table and gamma_sat below, each layer's."""
    zw = hw_of(s) if zw is None else zw

    def g(z: float) -> float:
        _, _, gd, _, _, gsat = layer_at(s, z)
        return gd if z < zw else gsat
    return integ(g, sorted({0.0, h, *(ly[0] for ly in layers_of(s) if 0 < ly[0] < h), *((zw,) if 0 < zw < h else ())}), 2)


def u_water(z: float, zw: float) -> float:
    return GW * max(z - zw, 0.0)


def front_zw(s: dict) -> float:
    """The water's depth below the ground in front: the same level as behind, or the ground where that is lower."""
    return max(hw_of(s) - s["retained_height_mm"] / 1000, 0.0)


def shoelace(pts: list[tuple[float, float]]) -> tuple[float, float]:
    """(area, x of the centroid) of a polygon."""
    a, cx, _ = centroid(pts)
    return a, cx


def centroid(pts: list[tuple[float, float]]) -> tuple[float, float, float]:
    """(area, x and y of the centroid) of a polygon, by the shoelace formula."""
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1], strict=True):
        cr = x1 * y2 - x2 * y1
        a += cr
        cx += (x1 + x2) * cr
        cy += (y1 + y2) * cr
    return abs(a) / 2, cx / (3 * a), cy / (3 * a)


def clip(poly: list[tuple[float, float]], a: float, b: float, c: float) -> list[tuple[float, float]]:
    """The part of a convex polygon where a x + b y <= c (Sutherland and Hodgman)."""
    out: list[tuple[float, float]] = []
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1], strict=True):
        f1, f2 = a * x1 + b * y1 - c, a * x2 + b * y2 - c
        if f1 <= 0:
            out.append((x1, y1))
        if f1 * f2 < 0:
            t = f1 / (f1 - f2)
            out.append((x1 + t * (x2 - x1), y1 + t * (y2 - y1)))
    return out


def soil_regions(s: dict, x0: float, B: float, Db: float, H: float, rise: float) -> list[tuple[float, float, float, float]]:
    """(unit weight, area, x and y of the centroid) of each part of the soil over the heel: the polygon from the base's top to the
    backfill's surface, each layer the band between its top and bottom measured down from the surface (parallel to it), cut by the level
    water table, gamma above it and gamma_sat below."""
    tanb = rise / (B - x0) if B > x0 else 0.0
    poly = [(x0, Db), (B, Db), (B, H + rise), (x0, H)]
    yw = H - hw_of(s)
    out = []
    for top, bot, g, _, _, gsat in layers_of(s):
        band = clip(poly, -tanb, 1.0, H - top - tanb * x0)  # y <= surface - top
        if math.isfinite(bot):
            band = clip(band, tanb, -1.0, bot - H + tanb * x0)  # y >= surface - bottom
        for gam, part in ((g, clip(band, 0.0, -1.0, -yw) if math.isfinite(yw) else band),
                          (gsat, clip(band, 0.0, 1.0, yw) if math.isfinite(yw) else [])):
            if len(part) >= 3:
                a_, cx_, cy_ = centroid(part)
                if a_ > 1e-15:
                    out.append((gam, a_, cx_, cy_))
    return out


def _extreme(f, lo: float, hi: float, top: bool) -> float:
    """The largest (or least) value of a one-humped f on (lo, hi): a scan in 4000 steps, then golden sections about the best."""
    sgn = 1.0 if top else -1.0
    xs = [lo + (hi - lo) * i / 4000 for i in range(1, 4000)]
    k = max(range(len(xs)), key=lambda i: sgn * f(xs[i]))
    a, b = xs[max(k - 1, 0)], xs[min(k + 1, len(xs) - 1)]
    g = (math.sqrt(5) - 1) / 2
    for _ in range(200):
        c, d = b - g * (b - a), a + g * (b - a)
        if sgn * f(c) > sgn * f(d):
            b = d
        else:
            a = c
    return f((a + b) / 2)


@functools.cache
def ca_wedge(phi: float, beta: float, ah: float, av: float) -> float:
    """C_a by the trial wedge behind a vertical plane 1 high, the backfill rising at beta, the thrust inclined at delta = beta: the
    wedge's weight W (1 + av) down and ah W towards the wall, the reaction on the failure plane (angle rho) at phi to its normal;
    P = W (ah cos(rho - phi) + (1 + av) sin(rho - phi)) / cos(rho - phi - delta), the largest over rho; C_a = 2 P."""
    p, b = math.radians(phi), math.radians(beta)

    def thrust(rho: float) -> float:
        w = 0.5 / (math.tan(rho) - math.tan(b))
        return w * (ah * math.cos(rho - p) + (1 + av) * math.sin(rho - p)) / math.cos(rho - p - b)
    return 2 * _extreme(thrust, b + 1e-7, math.pi / 2 - 1e-7, True)


@functools.cache
def kc_wedge(phi: float) -> float:
    """The least thrust a trial wedge's cohesion takes off, per c' and per metre of height, behind a vertical plane with a level backfill:
    c' L cos phi / cos(rho - phi) along the plane L = 1 / sin rho, the least over rho. It holds neither alpha_h nor alpha_v, so the
    earthquake leaves it unchanged (interpretation 241)."""
    p = math.radians(phi)
    return _extreme(lambda rho: math.cos(p) / (math.sin(rho) * math.cos(rho - p)), 1e-7, math.pi / 2 - 1e-7, False)


@functools.cache
def cp_wedge(phi: float, ah: float, av: float) -> float:
    """C_p by the trial wedge in front of a vertical face 1 deep without friction, the ground level: the wedge's weight W (1 + av)
    down and ah W away from the wall, P = (1 + av) W tan(rho + phi) - ah W, the least over rho; C_p = 2 P."""
    p = math.radians(phi)

    def thrust(rho: float) -> float:
        w = 0.5 / math.tan(rho)
        return (1 + av) * w * math.tan(rho + p) - ah * w
    return 2 * _extreme(thrust, 1e-7, math.pi / 2 - p - 1e-7, False)


@functools.cache
def ca_wedge_wet(phi: float, beta: float, ah: float, av: float, gsat: float) -> float:
    """C_a' by the trial wedge of submerged soil, its water moving with it (interpretation 211): its buoyant weight gamma' A (1 + av)
    down and the inertia of its saturated weight ah gamma_sat A towards the wall; C_a' = 2 P / gamma'."""
    p, b, gb = math.radians(phi), math.radians(beta), gsat - GW

    def thrust(rho: float) -> float:
        a = 0.5 / (math.tan(rho) - math.tan(b))
        return a * (ah * gsat * math.cos(rho - p) + (1 + av) * gb * math.sin(rho - p)) / math.cos(rho - p - b)
    return 2 * _extreme(thrust, b + 1e-7, math.pi / 2 - 1e-7, True) / gb


@functools.cache
def cp_wedge_wet(phi: float, ah: float, av: float, gsat: float) -> float:
    """C_p' by the trial wedge of submerged soil in front: (1 + av) gamma' A tan(rho + phi) - ah gamma_sat A, the least; C_p' = 2 P /
    gamma'."""
    p, gb = math.radians(phi), gsat - GW

    def thrust(rho: float) -> float:
        a = 0.5 / math.tan(rho)
        return (1 + av) * gb * a * math.tan(rho + p) - ah * gsat * a
    return 2 * _extreme(thrust, 1e-7, math.pi / 2 - p - 1e-7, False) / gb


def coefficients(s: dict, sign: int) -> tuple[float, float]:
    """(C_a above the water table, C_a' below it) of an earthquake's case by the trial wedges; K_a both in the static case."""
    ka = ka_coulomb(s["phi_deg"], s["backfill_slope_deg"])
    if not sign:
        return ka, ka
    ca = ca_wedge(s["phi_deg"], s["backfill_slope_deg"], s["alpha_h"], sign * alpha_v(s))
    if s["water"] != "water_table":
        return ca, ca
    return ca, ca_wedge_wet(s["phi_deg"], s["backfill_slope_deg"], s["alpha_h"], sign * alpha_v(s), s["saturated_unit_weight_kn_m3"])


def cuts(a: float, b: float, zw: float) -> list[float]:
    return [a, *((zw,) if a < zw < b else ()), b]


def alpha_v(s: dict) -> float:
    """IS 1893 (Part 1): two-thirds of alpha_h where not entered."""
    return s["alpha_v"] if s["alpha_v"] is not None else 2 / 3 * s["alpha_h"]


def quake_signs(s: dict) -> tuple[int, ...]:
    return (1, -1) if s["earthquake"] == "seismic" else ()


def stem_increments(s: dict, hs: float) -> list[tuple[float, float]]:
    """(the soil's, the surcharge's) increment on the stem hs m high in each case: Simpson on (C - K_a) sigma'_v and (C - K_a) q, C the
    coefficient above or below the water table, not less than nought."""
    ka, zw, q = ka_coulomb(s["phi_deg"], s["backfill_slope_deg"]), hw_of(s), s["surcharge_kn_m2"]
    out = []
    if profiled_h(s) and any(ly[4] > 0 for ly in layers_of(s)):  # with cohesion: the earthquake's thrust less the static (interpretation 241)
        st_s, _, st_q, _ = _thrusts(soil_of(s), zw, q, hs)
        for g in quake_signs(s):
            e_s, _, e_q, _ = _thrusts(soil_of(s, g), zw, q, hs, g)
            out.append((max(e_s - st_s, 0.0), max(e_q - st_q, 0.0)))
        return out
    if profiled_h(s):  # each layer's C_a (C_a' below the water table) less its own K_a (interpretation 212)
        pts = sorted({0.0, hs, *(ly[0] for ly in layers_of(s) if 0 < ly[0] < hs), *((zw,) if 0 < zw < hs else ())})
        for g in quake_signs(s):
            cs = layer_coefficients(s, g)

            def dc(z: float, cs: list = cs) -> float:
                ly = layer_at(s, z)
                return cs[layers_of(s).index(ly)][0 if z < zw else 1] - ka_coulomb(ly[3], s["backfill_slope_deg"])
            out.append((max(integ(lambda z, dc=dc: dc(z) * sigma_l(s, z, zw), pts), 0.0), max(integ(lambda z, dc=dc: dc(z) * q, pts), 0.0)))
        return out
    for g in quake_signs(s):
        ca, cw = coefficients(s, g)

        def c(z: float, ca: float = ca, cw: float = cw) -> float:
            return ca if z < zw else cw
        out.append((max(integ(lambda z, c=c: (c(z) - ka) * sigma(s, z, zw), cuts(0, hs, zw)), 0.0),
                    max(integ(lambda z, c=c: (c(z) - ka) * q, cuts(0, hs, zw)), 0.0)))
    return out


def dk_stem(s: dict) -> float:
    """The stem's increment of the coefficient, the larger of the two senses."""
    if s["earthquake"] != "seismic":
        return 0.0
    phis = [ly[3] for ly in layers_of(s)] if profiled_h(s) else [s["phi_deg"]]  # the largest of the layers' (interpretation 212)
    return max(max(max(ca_wedge(phi, s["backfill_slope_deg"], s["alpha_h"], g * alpha_v(s)) for g in (1, -1))
                   - ka_coulomb(phi, s["backfill_slope_deg"]), 0.0) for phi in phis)


def ka_coulomb(phi: float, beta: float) -> float:
    """Coulomb's K_a for a vertical back, the wall's friction equal to the slope of the backfill."""
    p, b = math.radians(phi), math.radians(beta)
    root = math.sqrt(max(math.sin(p + b) * math.sin(p - b), 0.0) / (math.cos(b) * math.cos(b)))
    return math.cos(p) ** 2 / (math.cos(b) * (1 + root) ** 2)


def kp_coulomb(phi: float) -> float:
    """Coulomb's K_p for a vertical wall without friction and level ground: cos^2 phi / (1 - sin phi)^2."""
    p = math.radians(phi)
    return math.cos(p) ** 2 / (1 - math.sin(p)) ** 2


def cover_of(s: dict) -> float:
    return s["clear_cover_mm"] if s["clear_cover_mm"] is not None else max(50.0, _COVER[s["exposure"]])


def df_min(s: dict) -> float:
    f = front_soil(s)
    return s["sbc_kn_m2"] / f["soil_unit_weight_kn_m3"] * math.tan(math.radians(45 - f["phi_deg"] / 2)) ** 4 * 1000


def founding(s: dict, db: float) -> float:
    if s["founding_depth_mm"] is not None:
        return float(s["founding_depth_mm"])
    return max(ceil_to(df_min(s), 50), db)


# ------------------------------------------------------------------------------------------------------------ statics by hand

def passive_thrust(s: dict, df: float, db: float, key: float, sign: int = 0) -> float:
    """The passive thrust counted against sliding, kN: Simpson on K_p sigma'_v (C_p in the earthquake) over the base's front face
    or the key's."""
    fs = front_soil(s)  # the deepest layer, its own phi and gamma_sat (interpretation 212)
    kp = kw = kp_coulomb(fs["phi_deg"])
    if sign:
        kp = kw = cp_wedge(fs["phi_deg"], s["alpha_h"], sign * alpha_v(s))
        if s["water"] == "water_table":  # below the water in front, the submerged soil's (interpretation 211)
            kw = cp_wedge_wet(fs["phi_deg"], s["alpha_h"], sign * alpha_v(s), fs["saturated_unit_weight_kn_m3"])
    zf, s = front_zw(s), fs

    def p(z: float) -> float:
        return (kp if z < zf else kw) * sigma(s, z, zf)
    if s["sliding_resistance"] == "passive":
        return integ(p, cuts((df - db) / 1000, df / 1000, zf))
    if s["sliding_resistance"] == "key" and key > 0:
        return integ(p, cuts(df / 1000, (df + key) / 1000, zf))
    return 0.0


def statics(s: dict, df: float, db: float, tb: float, toe: float, heel: float, key: float = 0.0, sign: int = 0, quakes: bool = True) -> dict:
    """One case's statics: the static (sign 0, carrying the earthquake's two under "quakes" unless told not to), or the earthquake's
    with gravity times (1 + sign alpha_v)."""
    gc, gs, q = s["concrete_unit_weight_kn_m3"], s["soil_unit_weight_kn_m3"], s["surcharge_kn_m2"]
    beta = math.radians(s["backfill_slope_deg"])
    m = 1e-3
    T, tb_, tt, Lh, Db = toe * m, tb * m, s["stem_top_mm"] * m, heel * m, db * m
    H = (s["retained_height_mm"] + df) * m
    B = T + tb_ + Lh
    rise = Lh * math.tan(beta)
    hv = H + rise
    ka = ka_coulomb(s["phi_deg"], s["backfill_slope_deg"])
    ah = s["alpha_h"] if sign else 0.0
    ca, ca_w = coefficients(s, sign)
    gv = 1 + sign * alpha_v(s) if sign else 1.0
    zw = hw_of(s) + rise  # the water's depth below the surface at the heel's plane
    p_s, p_q, dp_s, dp_q, m_s, m_q, p_w, m_w = _earth(tuple(sorted(s.items())), ka, ca, zw, hv, ca_w, sign)
    cb, sb = math.cos(beta), math.sin(beta)
    concrete = [(0, 0), (B, 0), (B, Db), (T + tb_, Db), (T + tb_, H), (T + tb_ - tt, H), (T, Db), (0, Db)]
    soil = [(T + tb_, Db), (B, Db), (B, H + rise), (T + tb_, H)]
    ac, xc, yc = centroid(concrete)
    asl, xs, ys = centroid(soil)
    yw = H - hw_of(s)  # the water's level above the base's underside
    if Db < yw:  # the soil over the heel below it, saturated
        aw, xw, yw_c = centroid([(T + tb_, Db), (B, Db), (B, yw), (T + tb_, yw)])
    else:
        aw, xw, yw_c = 0.0, 0.0, 0.0
    gsat = s["saturated_unit_weight_kn_m3"]
    w_soil = gs * (asl - aw) + gsat * aw
    m_soil = gs * (asl * xs - aw * xw) + gsat * aw * xw
    my_soil = gs * (asl * ys - aw * yw_c) + gsat * aw * yw_c
    if profiled_h(s):  # each layer's band, parallel to the slope, cut by the level water table: weights and centroids by clipping
        w_soil = m_soil = my_soil = 0.0
        for gam, a_, cx_, cy_ in soil_regions(s, T + tb_, B, Db, H, rise):
            w_soil, m_soil, my_soil = w_soil + gam * a_, m_soil + gam * a_ * cx_, my_soil + gam * a_ * cy_
    w_d = gv * (gc * ac + w_soil) + p_s * sb
    mr_d = gv * (gc * ac * xc + m_soil) + p_s * sb * B
    pe = ah * (gc * ac + w_soil)  # the inertia, at the centroids: the soil's saturated weight below the water table (interpretation 211)
    mo_e = (dp_s * hv / 2 + dp_q * 2 * hv / 3) * math.cos(beta) + ah * (gc * ac * yc + my_soil)
    # the uplift: the head over the base's underside behind, and in front the same level but not above the ground there
    hu = max(yw, 0.0)
    hf = min(hu, df / 1000)

    def up(x: float) -> float:
        return GW * (hf + (hu - hf) * x / B)
    U = simpson(up, 0, B, 4)
    m_u = simpson(lambda x: up(x) * x, 0, B, 4)
    w_q, pv_q = gv * q * Lh, p_q * sb
    mo_s, mo_q = m_s * cb, m_q * cb
    mo = mo_s + mo_q + m_w + m_u + mo_e
    cases = (pressure(w_d + w_q + pv_q - U, mr_d + w_q * (T + tb_ + Lh / 2) + pv_q * B - mo, B), pressure(w_d - U, mr_d - mo, B))
    ph = (p_s + p_q) * cb + p_w + pe
    pp = passive_thrust(s, df, db, key, sign)
    resistance = s["friction"] * max(0.9 * w_d - U, 0.0) + 0.9 * pp
    out = dict(ka=ka, H=H * 1000, h=(H - Db) * 1000, B=B * 1000, hv=hv * 1000, p_s=p_s, p_q=p_q, ph=ph, mo_d=mo_s, mo_q=mo_q, mr_d=mr_d, w_d=w_d,
               pv_s=p_s * sb, pv_q=pv_q, overturning=1.2 * (mo_s + m_w + m_u) + 1.4 * (mo_q + mo_e), restoring=0.9 * mr_d, resistance=resistance,
               pp=pp, fs=resistance / ph if ph > 0 else math.inf, cases=cases, w_c=gc * ac, w_soil=w_soil, pw=p_w, mo_w=m_w, u=U, mo_u=m_u,
               h_heel=hu * 1000, h_toe=hf * 1000, up=up, sign=sign, gv=gv, ca=ca, ca_w=ca_w, dp_s=dp_s, dp_q=dp_q, pe=pe, mo_e=mo_e,
               allow=s["sbc_kn_m2"] * (1 + s["bearing_increase_pct"] / 100) if sign else s["sbc_kn_m2"],
               cp=0.0 if s["sliding_resistance"] == "friction" else kp_coulomb(front_soil(s)["phi_deg"]) if not sign else
               cp_wedge(front_soil(s)["phi_deg"], s["alpha_h"], sign * alpha_v(s)),
               cp_w=cp_wedge_wet(front_soil(s)["phi_deg"], s["alpha_h"], sign * alpha_v(s), front_soil(s)["saturated_unit_weight_kn_m3"])
               if sign and s["water"] == "water_table" and s["sliding_resistance"] != "friction" else None,
               ca_layers=layer_coefficients(s, sign) if sign and profiled_h(s) else None)
    out["quakes"] = [statics(s, df, db, tb, toe, heel, key, g) for g in quake_signs(s)] if sign == 0 and quakes else []
    return out


def pressure(V: float, M: float, B: float) -> dict:
    """The line a + b x over the base with force V and moment M about the toe: B a + B^2/2 b = V, B^2/2 a + B^3/3 b = M."""
    if V <= 0:
        return dict(v=V, m=M, e=0.0, q_toe=0.0, q_heel=0.0, q_max=0.0, f=lambda x: 0.0, full=False, kink=None)
    det = B * B ** 3 / 3 - (B ** 2 / 2) ** 2
    a = (V * B ** 3 / 3 - M * B ** 2 / 2) / det
    b = (B * M - B ** 2 / 2 * V) / det
    q_toe, q_heel = a, a + b * B
    full = min(q_toe, q_heel) >= -1e-9
    kink = None  # where the pressure under a base partly lifted falls to nought
    if full:
        def f(x: float) -> float:
            return a + b * x
    else:
        xbar = M / V
        L = 3 * (xbar if q_heel < 0 else B - xbar)
        qm = 2 * V / L

        def f(x: float) -> float:
            u = x if q_heel < 0 else B - x
            return max(qm * (1 - u / L), 0.0)
        kink = L if q_heel < 0 else B - L
    return dict(v=V, m=M, e=(B / 2 - M / V) * 1000, q_toe=q_toe, q_heel=q_heel, q_max=max(f(0), f(B)), f=f, full=full, kink=kink)


def pieces(g, a: float, b: float, kink: float | None, more: list[float] | tuple = ()) -> float:
    """The integral of g from a to b by Simpson's rule in pieces split at the kink and any more bends: exact where g is a quadratic in
    each."""
    pts = sorted({a, b, *(x for x in (kink, *more) if x is not None and a < x < b)})
    return sum(simpson(g, u, v, 2) for u, v in zip(pts, pts[1:], strict=False))


def stable_one(st: dict) -> bool:
    return (st["overturning"] <= st["restoring"] + 1e-9 and st["fs"] >= 1.4 - 1e-9
            and all(c["full"] and c["q_max"] <= st["allow"] + 1e-9 for c in st["cases"]))


def stable(s: dict, st: dict) -> bool:
    """Stable in the static case and in the earthquake's it carries."""
    return all(stable_one(x) for x in (st, *st["quakes"]))


def stable_at(s: dict, df: float, db: float, tb: float, toe: float, heel: float, key: float) -> dict | None:
    """The statics where the wall is stable in every case, the earthquake's tried first (they fail first where they govern); None
    where it is not."""
    for g in quake_signs(s):
        if not stable_one(statics(s, df, db, tb, toe, heel, key, g)):
            return None
    st = statics(s, df, db, tb, toe, heel, key)
    return st if stable(s, st) else None


def rank(st: dict) -> float:
    """The largest pressure of every case, each scaled to the static safe bearing pressure (the engine's measure of the most even)."""
    return max(max(c["q_max"] for c in x["cases"]) * st["allow"] / x["allow"] for x in (st, *st["quakes"]))


def base_actions(s: dict, st: dict, db: float, tb: float, toe: float, heel: float) -> dict:
    """Factored moments and shears of the heel at the stem's back face and of the toe at its front face, by strips."""
    gc, gs, q, gf = s["concrete_unit_weight_kn_m3"], s["soil_unit_weight_kn_m3"], s["surcharge_kn_m2"], s["load_factor"]
    tanb = math.tan(math.radians(s["backfill_slope_deg"]))
    T, x0, Lh, Db, h = toe / 1000, (toe + tb) / 1000, heel / 1000, db / 1000, st["h"] / 1000
    gsat = s["saturated_unit_weight_kn_m3"]
    wet = min(max(h - hw_of(s), 0.0), h)  # the depth of saturated soil over the heel
    prof = profiled_h(s)  # a layered or cohesive soil: the column at x, h + s high, its layers parallel to the slope, the water z_w + s down
    bends = [x0 + (ly[0] - d) / tanb for ly in layers_of(s)[1:] for d in (h, hw_of(s)) if prof and tanb > 0 and math.isfinite(d)]

    def col(x: float) -> float:
        sx = (x - x0) * tanb
        return column(s, h + sx, hw_of(s) + sx)
    heel_m, heel_v, toe_m = [], [], []
    for sit in (st, *st["quakes"]):  # the net loads are linear but for the kink of a base partly lifted: Simpson's rule exact
        gv = sit["gv"]
        for i, c in enumerate(sit["cases"]):
            def net(x: float, c: dict = c, i: int = i, sit: dict = sit, gv: float = gv) -> float:
                soil = col(x) if prof else gs * (h + (x - x0) * tanb) + (gsat - gs) * wet
                return gv * (gc * Db + soil + (q if i == 0 else 0.0)) - c["f"](x) - sit["up"](x)
            mm = pieces(lambda x, net=net: net(x) * (x - x0), x0, x0 + Lh, c["kink"], bends)
            vv = pieces(net, x0, x0 + Lh, c["kink"], bends)
            pv = sit["pv_s"] + (sit["pv_q"] if i == 0 else 0.0)
            heel_m.append(gf * (mm + pv * Lh))
            heel_v.append(gf * (vv + pv))
            mt = pieces(lambda x, c=c, sit=sit, gv=gv: (c["f"](x) + sit["up"](x) - gv * gc * Db) * (T - x), 0.0, T, c["kink"])
            toe_m.append(gf * mt)
    return dict(heel_m=heel_m, heel_v=max(abs(v) for v in heel_v), toe_m=toe_m, heel_hog=max(max(heel_m), 0.0), heel_sag=max(-min(heel_m), 0.0),
                toe_sag=max(max(toe_m), 0.0), toe_hog=max(-min(toe_m), 0.0))


def toe_shear(s: dict, st: dict, db: float, toe: float, d: float) -> float:
    xs = (toe - d) / 1000
    if xs <= 0:
        return 0.0
    gc, gf = s["concrete_unit_weight_kn_m3"], s["load_factor"]
    out = []
    for sit in (st, *st["quakes"]):
        for c in sit["cases"]:
            out.append(gf * pieces(lambda x, c=c, sit=sit: c["f"](x) + sit["up"](x) - sit["gv"] * gc * db / 1000, 0.0, xs, c["kink"]))
    return max(max(out), 0.0)


# ------------------------------------------------------------------------------------------------------------ members by hand

def stem_forces(s: dict, h_mm: float, tb: float, y: float = 0.0) -> tuple[float, float]:
    """Factored moment and shear in the stem y mm above the base, Simpson on the horizontal pressure on its back face; in the
    earthquake, the soil's increment spread evenly over the stem, the surcharge's a triangle from the top, and the stem's inertia."""
    ka = ka_coulomb(s["phi_deg"], s["backfill_slope_deg"])
    cb, q, gf = math.cos(math.radians(s["backfill_slope_deg"])), s["surcharge_kn_m2"], s["load_factor"]
    z = (h_mm - y) / 1000
    zw = hw_of(s)
    hs, tt = h_mm / 1000, s["stem_top_mm"] / 1000
    ai = s["alpha_h"] * s["concrete_unit_weight_kn_m3"] if s["earthquake"] == "seismic" else 0.0
    if s["earthquake"] == "seismic":  # each case's increments spread as interpretation 203; the larger of the two
        outs = []
        prof = profiled_h(s)
        pts = breaks(s, zw, q, 0, z) if prof else cuts(0, z, zw)
        for dps, dpq in stem_increments(s, hs):
            def pc(u: float, dps: float = dps, dpq: float = dpq) -> float:
                static = cb * pa(s, u, zw, q) if prof else ka * cb * (sigma(s, u, zw) + q)  # the layers' pressure inclined at beta
                return (static + u_water(u, zw) + cb * (dps / hs + 2 * dpq / hs * (1 - u / hs))
                        + ai * (tt + (tb / 1000 - tt) * u / hs))
            outs.append((gf * integ(lambda u, pc=pc: pc(u) * (z - u), pts), gf * integ(pc, pts)))
        return max(o[0] for o in outs), max(o[1] for o in outs)

    def p(u: float) -> float:
        return ka * cb * (sigma(s, u, zw) + q) + u_water(u, zw)
    if profiled_h(s):
        pts = breaks(s, zw, q, 0, z)

        def pl(u: float) -> float:  # the pressure inclined at the slope: its horizontal part
            return cb * pa(s, u, zw, q) + u_water(u, zw)
        return gf * integ(lambda u: pl(u) * (z - u), pts), gf * integ(pl, pts)
    return gf * simpson2(lambda u: p(u) * (z - u), 0, z, zw, 8), gf * simpson2(p, 0, z, zw, 8)


def stem_trial(s: dict, h: float, tb: float, dia: int, cover: float) -> dict:
    fck, fy, tt = float(s["fck"]), float(s["fy"]), s["stem_top_mm"]
    mu, vu = stem_forces(s, h, tb)
    d = tb - cover - dia / 2
    lim = mu_lim(fck, fy, 1000, d)
    out = dict(dia=dia, d=d, mu=mu, vu=vu, mu_lim=lim, k=k_slab(tb), ld=ld(dia, fck, fy), tb=tb, as_min=pct(fy) * 1000 * tb, ok=False)
    if mu > lim:
        return out | dict(flex=False)
    as_flex = steel(mu, 1000, d, fck, fy)
    sp, area = bars(max(as_flex, out["as_min"]), dia, min(3 * d, 300))
    tau = vu * 1e3 / (1000 * d)
    tc = k_slab(tb) * table19(fck, 100 * area / (1000 * d))
    fit = sp >= 100 and sp - dia >= max(dia, s["max_aggregate_mm"] + 5) and dia <= tt / 8
    return out | dict(flex=True, as_flex=as_flex, s=sp, area=area, tau=tau, tc=tc, fit=fit, ok=fit and tau <= tc)


def select_stem(s: dict, h: float, cover: float) -> dict | None:
    dias = [s["stem_bar_dia_mm"]] if s["stem_bar_dia_mm"] else list(DIAS)
    tbs = [float(s["stem_base_mm"])] if s["stem_base_mm"] is not None else [ceil_to(s["stem_top_mm"], 50) + 50 * i for i in range(80)]
    for tb in tbs:
        if tb > 2000:
            break
        for dia in dias:
            t = stem_trial(s, h, tb, dia, cover)
            if t["ok"]:
                return t
    return None


def curtail(s: dict, h: float, tb: float, cover: float, t: dict) -> dict | None:
    """Every other bar stopped: the lowest point where half suffice, scanned in 1 mm steps; then the rules of Cl. 26.2.3.1."""
    fck, fy, tt, dia = float(s["fck"]), float(s["fy"]), s["stem_top_mm"], t["dia"]
    half = t["area"] / 2
    if 2 * t["s"] > min(3 * (tt - cover - dia / 2), 300) + 1e-9:
        return None

    def d_at(y: float) -> float:
        return tt + (tb - tt) * (h - y) / h - cover - dia / 2

    def over(y: float) -> float:
        return stem_forces(s, h, tb, y)[0] - moment_of(half, d_at(y), fck, fy)

    if over(0) <= 0:
        theory = 0.0
    else:
        y = 0.0
        while over(y + 1) > 0:
            y += 1
        a, b = over(y), over(y + 1)
        theory = y + a / (a - b)
    ext = max(d_at(theory), 12 * dia)
    need = t["ld"] * min(t["as_flex"] / t["area"], 1)
    raw = max(theory + ext, need)
    height = ceil_to(raw, 50)

    def at(y: float) -> tuple[bool, float, float, float]:
        tz = tt + (tb - tt) * (h - y) / h
        d = tz - cover - dia / 2
        v = stem_forces(s, h, tb, y)[1]
        vc = k_slab(tz) * table19(fck, 100 * half / (1000 * d)) * d
        amin = pct(fy) * 1000 * tz
        return v <= 2 / 3 * vc + 1e-9 and half >= amin - 1e-9, v, vc, amin

    ok, v, vc, amin = at(height)
    while not ok and height < h - 300:
        height += 50
        ok, v, vc, amin = at(height)
    if height > h - 300 + 1e-9 or not ok:
        return None
    return dict(theory=theory, ext=ext, need=need, raw=raw, height=height, v=v, vc=vc, as_min=amin)


def layer(s: dict, st: dict, act: dict, db: float, toe: float, heel: float, cover: float, name: str, dia: int) -> dict:
    fck, fy = float(s["fck"]), float(s["fy"])
    d = db - cover - dia / 2
    m = max(act["heel_hog"], act["toe_hog"]) if name == "top" else max(act["toe_sag"], act["heel_sag"])
    lim = mu_lim(fck, fy, 1000, d)
    out = dict(dia=dia, d=d, m=m, mu_lim=lim, as_min=pct(fy) * 1000 * db, ld=ld(dia, fck, fy), ok=False, flex=m <= lim)
    if m > lim:
        return out
    as_flex = steel(m, 1000, d, fck, fy)
    sp, area = bars(max(as_flex, out["as_min"]), dia, min(3 * d, 300))
    v = act["heel_v"] if name == "top" else toe_shear(s, st, db, toe, d)
    tau = v * 1e3 / (1000 * d)
    tc = table19(fck, 100 * area / (1000 * d))
    r = (2 if fy <= 250 else 4) * dia
    need = out["ld"] * min(as_flex / area, 1)
    room = (heel if name == "top" else toe) - cover - (r + dia) + 8 * dia + (db - 2 * cover - (r + dia))
    fit = sp >= 100 and sp - dia >= max(dia, s["max_aggregate_mm"] + 5) and dia <= db / 8
    return out | dict(as_flex=as_flex, s=sp, area=area, v=v, tau=tau, tc=tc, need=need, room=room, fit=fit,
                      ok=fit and tau <= tc and need <= room + 1e-9)


def select_layer(s: dict, st: dict, act: dict, db: float, toe: float, heel: float, cover: float, name: str) -> dict | None:
    for dia in ([s["base_bar_dia_mm"]] if s["base_bar_dia_mm"] else DIAS):
        lay = layer(s, st, act, db, toe, heel, cover, name, dia)
        if lay["ok"]:
            return lay
    return None


def anchorage(s: dict, t: dict, db: float, tb: float, toe: float, cover: float) -> dict:
    dia = t["dia"]
    r = (2 if s["fy"] <= 250 else 4) * dia
    need = t["ld"] * min(t["as_flex"] / t["area"], 1)
    down = db - cover - (r + dia) + 8 * dia
    leg_max = toe + tb - 2 * cover - (r + dia)
    leg = min(ceil_to(max(need - down, 12 * dia), 50), floor_to(leg_max, 5))
    return dict(need=need, down=down, leg=leg, leg_max=leg_max, ok=need <= down + leg + 1e-9)


def trial_key(s: dict) -> float:
    """The key the base is sized with: as entered, else the deepest the engine chooses."""
    if s["sliding_resistance"] != "key":
        return 0.0
    return float(s["key_depth_mm"]) if s["key_depth_mm"] is not None else 600.0


def key_depth(s: dict, df: float, db: float, tb: float, toe: float, heel: float) -> tuple[float, float]:
    """(the key's depth, the raw depth before rounding): as entered; none where friction suffices; else a from
    K_p gamma (D_f a + a^2/2) = (1.4 P_H - mu 0.9 W_d) / 0.9, rounded up to 50 mm, between 150 and 600."""
    if s["key_depth_mm"] is not None:
        return float(s["key_depth_mm"]), float(s["key_depth_mm"])
    st0 = statics(s, df, db, tb, toe, heel, 0.0)
    sits = (st0, *st0["quakes"])
    if min(x["fs"] for x in sits) >= 1.4 - 1e-9:
        return 0.0, 0.0
    D, raw = df / 1000, 0.0
    for x in sits:  # each case's passive thrust needed, on its own coefficient; the deepest key
        need = (1.4 * x["ph"] - x["resistance"]) / 0.9
        if need <= 0:
            continue
        if front_zw(s) < D + 0.6:  # the soil in front wet within the key's reach: bisection on the thrust
            lo, hi = 0.0, 5.0
            for _ in range(100):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if passive_thrust(dict(s, sliding_resistance="key"), df, db, mid * 1000, x["sign"]) < need else (lo, mid)
            raw = max(raw, (lo + hi) / 2 * 1000)
        else:
            c = x["cp"] * front_soil(s)["soil_unit_weight_kn_m3"]
            raw = max(raw, (-D + math.sqrt(D * D + 2 * need / c)) * 1000)
    return min(max(ceil_to(raw, 50), 150.0), 600.0), raw


def key_trial(s: dict, df: float, db: float, a: float, w: float, dia: int, top_dia: int, cover: float) -> dict:
    fck, fy, gf = float(s["fck"]), float(s["fy"]), s["load_factor"]
    fs = front_soil(s)
    kp = max([kp_coulomb(fs["phi_deg"]), *(cp_wedge(fs["phi_deg"], s["alpha_h"], g * alpha_v(s)) for g in quake_signs(s)),
              *(cp_wedge_wet(fs["phi_deg"], s["alpha_h"], g * alpha_v(s), fs["saturated_unit_weight_kn_m3"]) for g in quake_signs(s)
                if s["water"] == "water_table")])
    zf, D, A, s = front_zw(s), df / 1000, a / 1000, front_soil(s)
    mu = gf * simpson2(lambda y: kp * sigma(s, D + y, zf) * y, 0, A, zf - D, 8)
    vu = gf * simpson2(lambda y: kp * sigma(s, D + y, zf), 0, A, zf - D, 8)
    d = w - cover - dia / 2
    lim = mu_lim(fck, fy, 1000, d)
    out = dict(w=w, a=a, dia=dia, d=d, mu=mu, vu=vu, mu_lim=lim, k=k_slab(w), ld=ld(dia, fck, fy), as_min=pct(fy) * 1000 * w,
               room=db - cover - top_dia, ok=False, flex=mu <= lim)
    if mu > lim:
        return out
    as_flex = steel(mu, 1000, d, fck, fy)
    as_dev = as_flex * out["ld"] / out["room"]
    sp, area = bars(max(as_flex, out["as_min"], as_dev), dia, min(3 * d, 300))
    tau = vu * 1e3 / (1000 * d)
    tc = k_slab(w) * table19(fck, 100 * area / (1000 * d))
    need = out["ld"] * min(as_flex / area, 1)
    fit = sp >= 100 and sp - dia >= max(dia, s["max_aggregate_mm"] + 5) and dia <= w / 8
    return out | dict(as_flex=as_flex, as_dev=as_dev, s=sp, area=area, tau=tau, tc=tc, need=need, fit=fit,
                      ok=fit and tau <= tc and need <= out["room"] + 1e-9)


def select_key(s: dict, df: float, db: float, a: float, tb: float, top_dia: int, cover: float) -> dict | None:
    w = tb
    while w <= 2000:
        for dia in DIAS:
            k = key_trial(s, df, db, a, w, dia, top_dia, cover)
            if k["ok"]:
                return k
        w += 50
    return None


def size_base(s: dict, df: float, db: float, tb: float) -> tuple[float, float] | None:
    B = tb + 600
    while B <= 15000:
        best = None
        for toe in [300 + 50 * i for i in range(int((B - tb - 600) / 50 + 1e-9) + 1)]:
            st = stable_at(s, df, db, tb, toe, B - tb - toe, trial_key(s))
            if st is not None:
                key = (round(rank(st), 9), toe)
                best = key if best is None or key < best else best
        if best is not None:
            return best[1], B - tb - best[1]
        B += 50
    return None


def passes_at(s: dict, db: float) -> bool:
    """The engine's search, written apart: at this base thickness, a stem, a base and its bars that all pass."""
    cover = cover_of(s)
    df = founding(s, db)
    if df < db:
        return False
    h = s["retained_height_mm"] + df - db
    t = select_stem(s, h, cover)
    if t is None:
        return False
    sized = (s["toe_mm"], s["heel_mm"]) if s["toe_mm"] is not None else size_base(s, df, db, t["tb"])
    if sized is None:
        return False
    return passes_with(s, db, df, t, *sized, cover)


def passes_with(s: dict, db: float, df: float, t: dict, toe: float, heel: float, cover: float) -> bool:
    """At this thickness, with this stem, toe and heel: the key's depth, the wall stable, the base's bars, the key and the stem's
    anchorage all pass."""
    a = key_depth(s, df, db, t["tb"], toe, heel)[0] if s["sliding_resistance"] == "key" else 0.0
    if stable_at(s, df, db, t["tb"], toe, heel, a) is None:
        return False
    st = statics(s, df, db, t["tb"], toe, heel, a)
    act = base_actions(s, st, db, t["tb"], toe, heel)
    top = select_layer(s, st, act, db, toe, heel, cover, "top")
    if top is None or select_layer(s, st, act, db, toe, heel, cover, "bottom") is None:
        return False
    if a > 0 and select_key(s, df, db, a, t["tb"], top["dia"], cover) is None:
        return False
    return anchorage(s, t, db, t["tb"], toe, cover)["ok"]


def walk(s: dict, db0: float, B0: float) -> list[tuple[float, float, float, float]]:
    """The engine's walk (interpretation 205), written apart: down from the least thickness's base in 50 mm steps, at each thickness
    from the width found at the one above in 50 mm steps up to a quarter wider than the first, the first width at which a toe, in order
    of the least pressure, gives a wall that passes; stopping at the first thickness with none. Each (D_b, B, toe, t_b)."""
    cover, out = cover_of(s), []
    B, widest, db = B0, min(15000, B0 * 1.25), db0 - 50
    while db >= 300:
        df = founding(s, db)
        t = select_stem(s, s["retained_height_mm"] + df - db, cover) if df >= db else None
        if t is None:
            break
        tb, a_t, hit = t["tb"], trial_key(s), None
        while B <= widest + 1e-9:
            ranked = sorted((round(rank(st), 9), tq) for tq in (300 + 50 * i for i in range(int((B - tb - 600) / 50 + 1e-9) + 1))
                            if (st := stable_at(s, df, db, tb, tq, B - tb - tq, a_t)) is not None)
            hit = next((tq for _, tq in ranked if passes_with(s, db, df, t, tq, B - tb - tq, cover)), None)
            if hit is not None:
                break
            B += 50
        if hit is None:
            break
        out.append((db, B, hit, tb))
        db -= 50
    return out


def entered_cost(s: dict, db: float, toe: float, heel: float) -> tuple[float, float, float]:
    """The steel (kg) and concrete (m3) of a panel of the wall with this base entered, as the engine's take-off gives them (checked by
    hand in the cases with the base entered), and its cost in m3 of concrete at the ratio entered."""
    q = design_retaining_wall(RetainingWallInput(**(s | {"base_thickness_mm": db, "toe_mm": toe, "heel_mm": heel})))["quantities"]
    return q["steel_kg"], q["concrete_m3"], q["concrete_m3"] + s["steel_cost_ratio"] * q["steel_kg"] / 1000


# ------------------------------------------------------------------------------------------------------------ comparison

def compare(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    d = res["data"]
    bad: list[str] = []
    n = 0
    fck, fy = float(s["fck"]), float(s["fy"])

    def same(what: str, ev: float, hv: float, tol: float = 1e-4) -> None:
        nonlocal n
        n += 1
        if not (abs(ev - hv) <= tol * max(abs(hv), 1e-9) + 1e-6):
            bad.append(f"{name}: {what} engine {ev} hand {hv:.6g}")

    def step(what: str, ev: float, raw: float, stp: float = 50, slack: float = 3.0) -> None:
        """A value rounded up to a step from a hand figure that may differ by a little from the engine's: either neighbour near a step."""
        nonlocal n
        n += 1
        if ev != ceil_to(raw, stp) and not any(ev == ceil_to(raw + e, stp) for e in (-slack, slack)):
            bad.append(f"{name}: {what} engine {ev} hand {ceil_to(raw, stp)} (from {raw:.2f})")

    cover = cover_of(s)
    db, tb, toe, heel = d["db"], d["tb"], d["toe"], d["heel"]
    same("cover", d["cover"], cover)
    same("K_a", d["ka"], ka_coulomb(s["phi_deg"], s["backfill_slope_deg"]))
    same("D_f,min", d["df_min"], df_min(s))
    same("D_f", d["df"], founding(s, db))
    ek = d["key"]
    a = ek["a"] if ek is not None else 0.0
    if s["sliding_resistance"] == "key":
        n += 1
        want, raw = key_depth(s, d["df"], db, tb, toe, heel)
        near = {min(max(ceil_to(raw + e, 50), 150.0), 600.0) if raw > 0 else 0.0 for e in (-3.0, 0.0, 3.0)}
        if s["key_depth_mm"] is None and a not in near:
            bad.append(f"{name}: key depth engine {a} hand {want} (from {raw:.2f})")
    elif ek is not None:
        bad.append(f"{name}: a key without the key's option")
    st = statics(s, d["df"], db, tb, toe, heel, a)
    for k in ("H", "h", "B", "hv", "p_s", "p_q", "ph", "mo_d", "mo_q", "mr_d", "w_d", "overturning", "restoring", "resistance", "fs", "pp"):
        same(k, d[k], st[k])
    if s["water"] == "water_table":
        ew = d["water"]
        for k in ("pw", "mo_w", "u", "mo_u", "h_heel", "h_toe"):
            same(f"water {k}", ew[k], st[k])
        same("water in front", ew["front"], front_zw(s) * 1000)
        same("gamma'", ew["gsub"], s["saturated_unit_weight_kn_m3"] - GW)
    elif d["water"] is not None:
        bad.append(f"{name}: water without the water's option")
    if s["sliding_resistance"] != "friction":
        same("K_p", d["kp"], kp_coulomb(front_soil(s)["phi_deg"]))
    if profiled_h(s):
        es, zw, H_ = d["soil"], hw_of(s), st["hv"] / 1000
        zr = zw + (st["hv"] - st["H"]) / 1000  # the water's depth below the surface at the heel's plane
        lys = layers_of(s)
        if len(es["layers"]) != len(lys):
            bad.append(f"{name}: {len(es['layers'])} layers, hand {len(lys)}")
        for i, (el, ly) in enumerate(zip(es["layers"], lys, strict=False)):
            same(f"layer {i + 1} top", el["top"], ly[0] * 1000)
            same(f"layer {i + 1} K_a", el["ka"], ka_coulomb(ly[3], s["backfill_slope_deg"]))
            same(f"layer {i + 1} K_p", el["kp"], kp_coulomb(ly[3]))
        for key_, q_ in (("crack", s["surcharge_kn_m2"]), ("crack_q0", 0.0)):  # the first depth with a positive Bell pressure
            if lys[0][4] > 0:
                same(f"tension crack {key_}", es[key_], crack(s, zw, q_) * 1000, 1e-4)
        for key_, q_ in (("pressure", 0.0), ("pressure_q", s["surcharge_kn_m2"])):
            n += 1
            for y, v in es[key_]:
                z = y / 1000
                hand = [pa(s, min(max(z + e, 0.0), H_), zr, q_) for e in (-1e-9, 1e-9)]
                if min(abs(v - x) for x in hand) > 1e-5 * max(1.0, abs(v)):
                    bad.append(f"{name}: {key_} at {y} engine {v} hand {hand}")
            if abs(es[key_][-1][0] - st["hv"]) > 1e-3 or es[key_][0][0] != 0:
                bad.append(f"{name}: {key_} does not span the plane")
    elif d["soil"] is not None:
        bad.append(f"{name}: layers without the layers' option")
    if s["earthquake"] == "seismic":
        eq = d["quake"]
        same("alpha_v", eq["av"], alpha_v(s))
        same("dK of the stem", eq["dk"], dk_stem(s))
        incs = stem_increments(s, d["h"] / 1000)
        if len(incs) != len(eq["stem"]):
            bad.append(f"{name}: the stem's increments in {len(eq['stem'])} cases, hand {len(incs)}")
        for g_, (ei, hi) in enumerate(zip(eq["stem"], incs, strict=False)):
            same(f"the stem's increments, case {g_}", ei[0], hi[0])
            same(f"the stem's surcharge increment, case {g_}", ei[1], hi[1])
        if s["water"] == "water_table":
            same("gamma_sat / gamma'", eq["ratio_wet"], s["saturated_unit_weight_kn_m3"] / (s["saturated_unit_weight_kn_m3"] - GW))
        same("safe bearing pressure in the earthquake", eq["bearing"], s["sbc_kn_m2"] * (1 + s["bearing_increase_pct"] / 100))
        same("the inertia", sum(x["f"] for x in eq["inertia"]), st["quakes"][0]["pe"])
        if len(eq["cases"]) != len(st["quakes"]):
            bad.append(f"{name}: {len(eq['cases'])} earthquake cases, hand {len(st['quakes'])}")
        for ec, hq in zip(eq["cases"], st["quakes"], strict=False):
            g = ec["sign"]
            same(f"earthquake {g:+d} lambda", ec["lambda"], math.degrees(math.atan(s["alpha_h"] / (1 + hq["sign"] * alpha_v(s)))))
            for k in ("ca", "dp_s", "dp_q", "pe", "mo_e", "ph", "mr_d", "w_d", "pp", "overturning", "restoring", "resistance", "fs"):
                same(f"earthquake {g:+d} {k}", ec[k], hq[k])
            if profiled_h(s) and layers_of(s)[0][4] > 0:  # the tension crack in the earthquake (interpretation 241)
                zw0 = hw_of(s)
                if ec["crack"] is None:
                    bad.append(f"{name}: earthquake {g:+d} no tension crack")
                else:
                    same(f"earthquake {g:+d} tension crack", ec["crack"][0], crack(s, zw0, s["surcharge_kn_m2"], g) * 1000, 1e-4)
                    same(f"earthquake {g:+d} tension crack, q = 0", ec["crack"][1], crack(s, zw0, 0.0, g) * 1000, 1e-4)
                    n += 2
            elif ec.get("crack") is not None:
                bad.append(f"{name}: earthquake {g:+d} a tension crack without cohesion on top")
            if hq["ca_layers"] is not None:  # each layer's (interpretation 212)
                if ec["ca_layers"] is None or len(ec["ca_layers"]) != len(hq["ca_layers"]):
                    bad.append(f"{name}: earthquake {g:+d} the layers' coefficients {ec['ca_layers']}, hand {hq['ca_layers']}")
                else:
                    for i, (el, hl) in enumerate(zip(ec["ca_layers"], hq["ca_layers"], strict=True)):
                        same(f"earthquake {g:+d} layer {i + 1} C_a", el[0], hl[0])
                        if s["water"] == "water_table":
                            same(f"earthquake {g:+d} layer {i + 1} C_a'", el[1], hl[1])
            elif ec.get("ca_layers") is not None:
                bad.append(f"{name}: the layers' coefficients without layers")
            if s["sliding_resistance"] != "friction":
                same(f"earthquake {g:+d} C_p", ec["cp"], hq["cp"])
            if s["water"] == "water_table":  # the submerged soil (interpretation 211)
                gsat = s["saturated_unit_weight_kn_m3"]
                same(f"earthquake {g:+d} lambda'", ec["lambda_wet"],
                     math.degrees(math.atan(gsat / (gsat - GW) * s["alpha_h"] / (1 + hq["sign"] * alpha_v(s)))))
                same(f"earthquake {g:+d} C_a'", ec["ca_wet"], hq["ca_w"])
                if s["sliding_resistance"] != "friction":
                    same(f"earthquake {g:+d} C_p'", ec["cp_wet"], hq["cp_w"])
            elif ec.get("ca_wet") is not None:
                bad.append(f"{name}: C_a' without a water table")
            for i, (ep, hp) in enumerate(zip(ec["pressure"], hq["cases"], strict=True)):
                for k in ("v", "m", "q_toe", "q_heel", "q_max", "e"):
                    same(f"earthquake {g:+d} case {i} {k}", ep[k], hp[k])
    elif d["quake"] is not None:
        bad.append(f"{name}: an earthquake without the earthquake's option")
    weights = {ld_["key"]: ld_["w"] for ld_ in d["loads"]}
    same("concrete's weight", sum(weights.get(k, 0.0) for k in ("stem", "stem_taper", "base")), st["w_c"])
    same("soil's weight", sum(weights.get(k, 0.0) for k in ("soil", "slope")), st["w_soil"])
    for i, (ec, hc) in enumerate(zip(d["cases"], st["cases"], strict=True)):
        for k in ("v", "m", "q_toe", "q_heel", "q_max"):
            same(f"case {i} {k}", ec[k], hc[k])
        same(f"case {i} e", ec["e"], hc["e"], 1e-4)

    # the stem
    es = d["stem"]
    h = st["h"]
    t = stem_trial(s, h, tb, es["dia"], cover)
    for k in ("d", "mu", "vu", "mu_lim", "k", "ld"):
        same(f"stem {k}", es[k], t[k])
    same("stem A_s,min", es["as_min"], t["as_min"])
    if t["flex"]:
        same("stem A_s", es["as_flex"], t["as_flex"], AS_TOL)
        same("stem A_s by the stress block", es["as_flex"], steel_block(t["mu"], 1000, t["d"], fck, fy), 6e-3)
        same("stem spacing", es["s"], t["s"])
        same("stem area", es["area"], t["area"])
        same("stem tau", es["tau"], t["tau"])
        same("stem tau_c", es["tc"], t["tc"], 1e-3)
        cut = curtail(s, h, tb, cover, t)
        ec = es["cut"]
        if (cut is None) != (ec is None):
            bad.append(f"{name}: bars stopped engine {ec} hand {cut}")
        elif cut is not None:
            same("theoretical cut-off", ec["theory"], cut["theory"], 1e-3)
            same("extension", ec["ext"], cut["ext"], 1e-3)
            same("development from the base", ec["need"], cut["need"], AS_TOL)
            if cut["height"] == ceil_to(cut["raw"], 50):
                step("bars stopped at", ec["height"], cut["raw"])
            else:
                same("bars stopped at, raised for the shear or the least steel", ec["height"], cut["height"])
            if ec["height"] == cut["height"]:
                same("shear at the cut", ec["v"], cut["v"])
                same("capacity at the cut", ec["vc"], cut["vc"], 1e-3)
                same("least steel at the cut", ec["as_min"], cut["as_min"])
    # the heel and the toe
    act = base_actions(s, st, db, tb, toe, heel)
    if len(d["heel_actions"]["m"]) != len(act["heel_m"]):
        bad.append(f"{name}: {len(d['heel_actions']['m'])} cases of the heel, hand {len(act['heel_m'])}")
    for i in range(min(len(act["heel_m"]), len(d["heel_actions"]["m"]))):
        same(f"heel moment {i}", d["heel_actions"]["m"][i], act["heel_m"][i], 1e-5)
        same(f"toe moment {i}", d["toe_actions"]["m"][i], act["toe_m"][i], 1e-5)
    same("heel shear", d["heel_actions"]["v"], act["heel_v"], 1e-5)
    lays = {}
    for face in ("top", "bottom"):
        e = d[face]
        lay = lays[face] = layer(s, st, act, db, toe, heel, cover, face, e["dia"])
        for k in ("d", "m", "mu_lim", "as_min", "ld"):
            same(f"{face} {k}", e[k], lay[k], 1e-5)
        if lay["flex"]:
            same(f"{face} A_s", e["as_flex"], lay["as_flex"], AS_TOL)
            if lay["m"] > 0:
                same(f"{face} A_s by the stress block", e["as_flex"], steel_block(lay["m"], 1000, lay["d"], fck, fy), 6e-3)
            same(f"{face} spacing", e["s"], lay["s"])
            same(f"{face} area", e["area"], lay["area"])
            same(f"{face} tau", e["tau"], lay["tau"], 1e-4)
            same(f"{face} tau_c", e["tc"], lay["tc"], 1e-3)
            same(f"{face} development", e["need"], lay["need"], AS_TOL)
            same(f"{face} room", e["room"], lay["room"])
    same("toe shear", d["toe_actions"]["v"], lays["bottom"].get("v", 0.0), 1e-4)
    an = anchorage(s, t, db, tb, toe, cover) if t["flex"] else None
    if an:
        ea = d["anchorage_stem"]
        same("stem development", ea["need"], an["need"], AS_TOL)
        same("stem: down to the bend", ea["down"], an["down"])
        same("stem: room for the leg", ea["leg_max"], an["leg_max"])
        if an["leg"] < floor_to(an["leg_max"], 5):
            step("stem: leg", ea["leg"], max(an["need"] - an["down"], 12 * es["dia"]))
        else:  # a short toe: the leg held to the room along the bottom
            same("stem: leg, held to its room", ea["leg"], an["leg"])
    # the bars set by rule
    t_mean = (s["stem_top_mm"] + tb) / 2
    mesh_want = {
        "horizontal": (pct(fy) * 1000 * t_mean / 2, min(5 * (s["stem_top_mm"] - cover - es["dia"]), 450)),
        "front": (0.5 * pct(fy) * 1000 * t_mean, min(5 * (s["stem_top_mm"] - cover - es["dia"]), 450)),
        "base": (pct(fy) * 1000 * db / 2, min(5 * (db - cover - max(d["top"]["dia"], d["bottom"]["dia"])), 450)),
    }
    hk = None
    if ek is not None:
        hk = key_trial(s, d["df"], db, a, ek["w"], ek["dia"], d["top"]["dia"], cover)
        for k in ("d", "mu", "vu", "mu_lim", "k", "ld", "as_min", "room"):
            same(f"key {k}", ek[k], hk[k], 1e-5)
        if hk["flex"]:
            same("key A_s", ek["as_flex"], hk["as_flex"], AS_TOL)
            same("key A_s by the stress block", ek["as_flex"], steel_block(hk["mu"], 1000, hk["d"], fck, fy), 6e-3)
            same("key A_s,dev", ek["as_dev"], hk["as_dev"], AS_TOL)
            same("key spacing", ek["s"], hk["s"])
            same("key area", ek["area"], hk["area"])
            same("key tau", ek["tau"], hk["tau"])
            same("key tau_c", ek["tc"], hk["tc"], 1e-3)
            same("key development", ek["need"], hk["need"], AS_TOL)
        mesh_want["key"] = (pct(fy) * 1000 * ek["w"] / 2, min(5 * (ek["w"] - cover - ek["dia"]), 450))
    elif "key" in d["mesh"]:
        bad.append(f"{name}: bars along a key that is not there")
    for key, (req, smax) in mesh_want.items():
        dia = next((m for m in MESH if bars(req, m, smax)[0] >= 100), MESH[-1])
        same(f"{key} bars, area", d["mesh"][key]["req"], req)
        same(f"{key} bars, size", d["mesh"][key]["dia"], dia)
        same(f"{key} bars, spacing", d["mesh"][key]["s"], bars(req, dia, smax)[0])

    # every check's verdict
    c0, c1 = st["cases"]
    cut = curtail(s, h, tb, cover, t) if t["flex"] else None
    top, bot = lays["top"], lays["bottom"]
    verdict = {
        "grade": fck >= _GRADE[s["exposure"]], "cover": cover >= max(50.0, _COVER[s["exposure"]]), "founding": d["df"] >= df_min(s) - 1e-9,
        "overturning": st["overturning"] <= st["restoring"], "sliding": st["fs"] >= 1.4, "middle_third": c0["full"] and c1["full"],
        "bearing": max(c0["q_max"], c1["q_max"]) <= s["sbc_kn_m2"], "mulim_stem": t["flex"], "as_stem": t["flex"], "spacing_stem": t["flex"],
        "bar_size_stem": es["dia"] <= s["stem_top_mm"] / 8, "shear_stem": t["flex"] and t["tau"] <= t["tc"], "mesh_stem": True,
        "mulim_heel": top["flex"], "as_top": top["flex"], "mulim_toe": bot["flex"], "as_bottom": bot["flex"], "spacing_base": True,
        "bar_size_base": max(top["dia"], bot["dia"]) <= db / 8, "shear_heel": top["flex"] and top["tau"] <= top["tc"],
        "shear_toe": bot["flex"] and bot["tau"] <= bot["tc"], "mesh_base": True, "anchorage_stem": an is not None and an["ok"],
        "anchorage_heel": top["flex"] and top["need"] <= top["room"] + 1e-9, "anchorage_toe": bot["flex"] and bot["need"] <= bot["room"] + 1e-9,
    }
    if cut is not None:
        verdict |= {"cutoff_shear": True, "cutoff_steel": True}
    if st["quakes"]:
        qs = st["quakes"]
        eqc = [c for x in qs for c in x["cases"]]
        verdict |= {"overturning_eq": all(x["overturning"] <= x["restoring"] for x in qs), "sliding_eq": min(x["fs"] for x in qs) >= 1.4 - 1e-9,
                    "middle_third_eq": all(c["full"] for c in eqc), "bearing_eq": max(c["q_max"] for c in eqc) <= qs[0]["allow"] + 1e-9}
    if hk is not None:
        verdict |= {"mulim_key": hk["flex"], "as_key": hk["flex"], "spacing_key": True, "bar_size_key": hk["dia"] <= hk["w"] / 8,
                    "shear_key": hk["flex"] and hk["tau"] <= hk["tc"], "anchorage_key": hk["flex"] and hk["need"] <= hk["room"] + 1e-9,
                    "mesh_key": True}
    for item in (i for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check"):
        n += 1
        if item["id"] not in verdict:
            bad.append(f"{name}: check {item['id']} not in the hand check")
        elif item["ok"] != verdict[item["id"]]:
            bad.append(f"{name}: check {item['id']} engine {item['ok']} hand {verdict[item['id']]}")

    # the search, unless the dimensions were entered: the engine's wall passes by hand; a base 50 mm thinner fails; at its
    # base, a stem 50 mm thinner fails with every bar and a smaller bar fails; a base 50 mm narrower fails for every toe and
    # the toe has the least pressure; a smaller bar fails top or bottom
    entered = any(s[k] is not None for k in ("stem_base_mm", "base_thickness_mm", "toe_mm"))
    if not entered:
        fails = [k for k, v in verdict.items() if not v and k not in ("grade", "cover", "founding")]  # not the search's to change
        if fails:
            bad.append(f"{name}: the engine's wall fails by hand: {fails}")
        wd, qt = d["widened"], res["quantities"]
        cost = qt["concrete_m3"] + s["steel_cost_ratio"] * qt["steel_kg"] / 1000
        n += 1
        db0 = db if wd is None else wd["db0"]
        if db0 - 50 >= 300 and passes_at(s, db0 - 50):
            bad.append(f"{name}: a base {db0 - 50:.0f} thick passes by hand at its least width")
        if wd is not None:  # the least thickness at its least width, by hand, and its take-off as the engine gives it entered
            n += 1
            df0 = founding(s, db0)
            t0 = select_stem(s, s["retained_height_mm"] + df0 - db0, cover)
            sized0 = size_base(s, df0, db0, t0["tb"]) if t0 is not None else None
            if sized0 is None or not passes_at(s, db0) or (sized0[0], sum(sized0) + t0["tb"]) != (wd["toe0"], wd["B0"]):
                bad.append(f"{name}: the least thickness's base {wd['B0']} x {db0} toe {wd['toe0']}, hand {sized0}")
            else:
                s0, c0, k0 = entered_cost(s, db0, wd["toe0"], wd["B0"] - t0["tb"] - wd["toe0"])
                same("steel of the least thickness", wd["steel0"], s0)
                same("concrete of the least thickness", wd["concrete0"], c0)
                same("steel of the widened", wd["steel"], qt["steel_kg"])
                same("concrete of the widened", wd["concrete"], qt["concrete_m3"])
                if not cost < k0 - 1e-9:
                    bad.append(f"{name}: the widened base costs {cost:.3f}, the least thickness's {k0:.3f}")
        # the walk down from the least thickness (interpretation 205): no wall on it cheaper than the engine's, and the engine's own
        # on it where it widened
        on = False
        for wdb, wB, wt, wtb in walk(s, db0, st["B"] if wd is None else wd["B0"]):
            n += 1
            if wd is not None and abs(wdb - db) < 1e-6:
                on = abs(wB - st["B"]) < 1e-6 and abs(wt - toe) < 1e-6
                if not on:
                    bad.append(f"{name}: the walk at {db:.0f}: engine {st['B']:.0f} toe {toe:.0f}, hand {wB:.0f} toe {wt:.0f}")
                continue
            kw = entered_cost(s, wdb, wt, wB - wtb - wt)[2]
            if kw < cost - 1e-9:
                bad.append(f"{name}: a base {wB:.0f} x {wdb:.0f} with a toe of {wt:.0f} costs {kw:.3f}, less than {cost:.3f}")
        if wd is not None and not on:
            bad.append(f"{name}: the walk does not reach the engine's base {st['B']:.0f} x {db:.0f}")
        dias = [s["stem_bar_dia_mm"]] if s["stem_bar_dia_mm"] else list(DIAS)
        if tb - 50 >= ceil_to(s["stem_top_mm"], 50):
            for dia in dias:
                n += 1
                if stem_trial(s, h, tb - 50, dia, cover)["ok"]:
                    bad.append(f"{name}: a stem {tb - 50:.0f} thick with T{dia} passes by hand")
        for dia in (x for x in dias if x < es["dia"]):
            n += 1
            if stem_trial(s, h, tb, dia, cover)["ok"]:
                bad.append(f"{name}: T{dia} in the stem passes by hand")
        B, a_t = st["B"], trial_key(s)
        if wd is None and B - 50 >= tb + 600:
            for tq in range(300, int(B - 50 - tb - 300) + 1, 50):
                n += 1
                if stable_at(s, d["df"], db, tb, tq, B - 50 - tb - tq, a_t) is not None:
                    bad.append(f"{name}: a base {B - 50:.0f} wide with a toe of {tq} passes by hand")
        q_here = rank(statics(s, d["df"], db, tb, toe, heel, a_t))
        for tq in range(300, int(B - tb - 300) + 1, 50) if wd is None else ():
            sq = stable_at(s, d["df"], db, tb, tq, B - tb - tq, a_t)
            n += 1
            if sq is not None and rank(sq) < q_here - 1e-6:
                bad.append(f"{name}: a toe of {tq} gives a smaller pressure by hand")
        for face in ("top", "bottom"):
            for dia in ([s["base_bar_dia_mm"]] if s["base_bar_dia_mm"] else DIAS):
                if dia < d[face]["dia"]:
                    n += 1
                    if layer(s, st, act, db, toe, heel, cover, face, dia)["ok"]:
                        bad.append(f"{name}: T{dia} as the {face} bars passes by hand")
    if hk is not None:  # the key: its width the least from the stem's at which a bar passes, its bar the smallest there
        if not hk["ok"]:
            bad.append(f"{name}: the engine's key fails by hand")
        if ek["w"] - 50 >= tb:
            for dia in DIAS:
                n += 1
                if key_trial(s, d["df"], db, a, ek["w"] - 50, dia, d["top"]["dia"], cover)["ok"]:
                    bad.append(f"{name}: a key {ek['w'] - 50:.0f} wide with T{dia} passes by hand")
        for dia in (x for x in DIAS if x < ek["dia"]):
            n += 1
            if key_trial(s, d["df"], db, a, ek["w"], dia, d["top"]["dia"], cover)["ok"]:
                bad.append(f"{name}: T{dia} in the key passes by hand")
    return n, bad


def take_off(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    """The schedule's counts and cutting lengths, the steel, the concrete, the formwork and the earthwork, by hand."""
    d, r, q = res["data"], res["reinforcement"], res["quantities"]
    c, Lw, db, tb, tt, B, h, df = d["cover"], s["length_mm"], d["db"], d["tb"], d["tt"], d["B"], d["h"], d["df"]
    hr = s["retained_height_mm"]
    rb = 2 if s["fy"] <= 250 else 4

    def n_across(length: float, dia: float, sp: float) -> int:
        return int((length - 2 * c - dia) // sp + 1e-9) + 1

    def kg(dia: float, n: int, cut: float) -> float:
        return n * cut / 1000 * math.pi * dia * dia / 4 * 7850e-6

    want: list[tuple[int, float, float]] = []  # (dia, count, cutting length)
    sd, ss, cut = r["stem"]["dia"], r["stem"]["spacing"], r["stem"]["cut"]
    ns = n_across(Lw, sd, ss)
    leg = r["stem"]["leg"] + (rb + 1) * sd
    full = ceil_to(db + h - 2 * c + leg - 2 * sd, 5)
    if cut is None:
        want.append((sd, ns, full))
    else:
        want += [(sd, (ns + 1) // 2, full), (sd, ns // 2, ceil_to(db - c + cut + leg - 2 * sd, 5))]
    fr = r["front"]
    want.append((fr["dia"], n_across(Lw, fr["dia"], fr["spacing"]), ceil_to(db - 2 * c - r["bottom"]["dia"] + math.hypot(h, tb - tt), 5)))
    hz = r["horizontal"]
    want += [(hz["dia"], int((h - c) // hz["spacing"]) + 1, ceil_to(Lw - 2 * c, 5))] * 2
    for face in ("bottom", "top"):
        dia, sp = r[face]["dia"], r[face]["spacing"]
        want.append((dia, n_across(Lw, dia, sp), ceil_to(B - 2 * c + 2 * (db - 2 * c) - 4 * dia, 5)))
    bs = r["base"]
    want += [(bs["dia"], n_across(B, bs["dia"], bs["spacing"]), ceil_to(Lw - 2 * c, 5))] * 2
    ky = r["key"]
    kw = ka = 0.0
    if ky is not None:
        kw, ka, kd = ky["w"], ky["a"], ky["dia"]
        want.append((kd, n_across(Lw, kd, ky["spacing"]), ceil_to(2 * (ka + db - 2 * c - r["top"]["dia"]) + kw - 2 * c - 4 * kd, 5)))
        al = ky["along"]
        want.append((al["dia"], 2 * max(2, int((ka - c) // al["spacing"]) + 1), ceil_to(Lw - 2 * c, 5)))
    bad = []
    items = res["bbs"]["items"]
    if len(items) != len(want):
        return 1, [f"{name}: schedule has {len(items)} items, hand {len(want)}"]
    for it, (dia, n, cl) in zip(items, want, strict=True):
        if (it["dia"], it["count"], it["cutting_length_mm"]) != (dia, n, cl):
            bad.append(f"{name}: schedule {it['mark']} engine T{it['dia']} {it['count']} x {it['cutting_length_mm']} hand T{dia} {n} x {cl}")
    steel = sum(kg(dia, n, cl) for dia, n, cl in want)
    section = (tt + tb) / 2 * h + B * db + kw * ka
    tg = tt + (tb - tt) * hr / h
    pt, pm, pw, slope = dig(s)
    plan = (B + 2 * pm) * (Lw + 2 * pm)
    pit = prismoid(B + 2 * pm + 2 * pw, Lw + 2 * pm + 2 * pw, df + pt, slope)  # one pit all round the panel
    exc = (pit + kw * Lw * max(ka - pt, 0.0)) / 1e9  # the key's trench below the levelling course
    pcc = (plan * pt - kw * Lw * min(ka, pt)) / 1e9  # the key passes through the levelling course
    below = (B * db + kw * ka + (tb + tg) / 2 * (df - db)) * Lw / 1e9  # the concrete below the ground in front
    figures = {
        "steel_kg": (steel, 0.05 + 1e-3 * steel),
        "concrete_m3": (section * Lw / 1e9, 0.0006),
        "formwork_m2": ((math.hypot(h, tb - tt) + h + 2 * db) * Lw / 1e6 + 2 * section / 1e6, 0.0006),
        "pcc_m3": (pcc, 0.0006),
        "excavation_m3": (exc, 0.0006),
        "backfill_m3": (exc - pcc - below, 0.0006),
    }
    for k, (v, tol) in figures.items():
        if q.get(k) is None or abs(q[k] - v) > tol:
            bad.append(f"{name}: {k} engine {q.get(k)} hand {v:.4f}")
    return len(want) + len(figures), bad


RW = "app.modules.structural.domain.retaining_wall"
def _midpoint(ly, beta_deg, s0, g, u, v, y0, k=0.0, fl=None):
    """A faulty integral of a cohesive layer's curved pressure under a slope, less the least pressure: the midpoint rule."""
    mid = (u + v) / 2
    f = (v - u) * (_ASL(ly.phi, ly.c, beta_deg, s0 + g * mid) + k * (s0 + g * mid) - (5.0 if fl is None else fl) * mid)
    return f, f * (mid - y0)


def _one_toe(inp, ka, cover, geo, stem, B, df_min):
    """A faulty widening: at each width, only the toe of the least pressure."""
    toe = _TOE_AT(inp, ka, geo.hr, geo.df, geo.db, geo.tt, stem.tb, B, _TKD(inp))
    done = _COMPLETE(inp, ka, cover, _WITH(geo, toe=toe, heel=B - stem.tb - toe), stem, stem, df_min) if toe is not None else None
    return done[0] if done is not None and done[0].passes else None


FAULTS = [
    ("a level backfill's K_a on a slope", f"{RW}.ka_rankine", lambda phi, beta: (1 - math.sin(math.radians(phi))) / (1 + math.sin(math.radians(phi))),
     "sloping backfill"),
    ("the whole dead load resisting overturning and sliding", f"{RW}.DEAD_FACTOR", 1.0, "base"),
    ("the pressure under the base left out of the heel and the toe", f"{RW}.integrate", lambda q0, k, x1, x2: (0.0, 0.0), "base"),
    ("the stem's shear without the slab factor k", "app.engineering.is456_slabs.shear_factor_k", lambda D: 1.0, "sloping backfill"),
    ("K_a in place of K_p in front", f"{RW}.kp_rankine", lambda phi: (1 - math.sin(math.radians(phi))) / (1 + math.sin(math.radians(phi))),
     "shear key, the least depth"),
    ("the key's pressure from nought at the base's underside", f"{RW}.key_actions", lambda inp, df, a: _KEY_ACTIONS(inp, 0.0, a),
     "shear key, low friction"),
    ("a factor of 1.3 against sliding", f"{RW}.SLIDING", 1.3, "shear key, the least depth"),
    ("the water's pressure and the uplift left out", f"{RW}.WATER", 0.0, "water table 2 m down"),
    ("gamma_sat in place of gamma' below the water table", f"{RW}.submerged", lambda inp: inp.saturated_unit_weight_kn_m3, "water table 2 m down"),
    ("the uplift uniform at the heel's head", f"{RW}.heads", lambda inp, geo: (_HEADS(inp, geo)[1], _HEADS(inp, geo)[1]), "water up to the top"),
    ("the soil in front dry below the water table", f"{RW}.front_water", lambda inp: math.inf, "water, passive pressure in front"),
    ("Rankine's K_a in the earthquake, no dynamic increment", f"{RW}.ca_quake", lambda phi, beta, ah, av: _KA(phi, beta), "earthquake"),
    ("the static K_p in front in the earthquake", f"{RW}.cp_quake", lambda phi, ah, av: _KP(phi), "earthquake, passive pressure, alpha_v nought"),
    ("the stem without the earthquake", f"{RW}._stem_quake", lambda inp, ka, z, geo: (0.0, 0.0), "earthquake, short wall, no surcharge"),
    ("only gravity times (1 + alpha_v) checked", f"{RW}.QUAKE_SIGNS", (1,), "earthquake"),
    ("the key loaded by the static K_p in the earthquake", f"{RW}.key_coefficient", lambda inp: _KP(inp.phi_deg), "earthquake, shear key"),
    ("the dry soil's inclination below the water table in the earthquake", f"{RW}.quake_wet_ratio", lambda inp, ly=None: 1.0,
     "earthquake, water below the ground in front"),
    ("the soil over the heel's inertia at its mid-height, wet or dry", f"{RW}.soil_over_heel", lambda inp, h, Lh: (_SOH(inp, h, Lh)[0], h / 2),
     "earthquake, water, Fe500 tall wall with a key"),
    ("the dry C_p below the water in front in the earthquake", f"{RW}.cp_wet", lambda inp, sign: _CPQ(inp.phi_deg, inp.alpha_h, sign * _AV(inp)),
     "earthquake, water in front, passive pressure"),
    ("no least pressure in a cohesive layer", f"{RW}.MIN_FLUID", 0.0, "cohesive soil"),
    ("the tension crack's negative pressure counted", f"{RW}._clipped", lambda pa_, pb_, a, b, y0: ((pa_ + pb_) / 2 * (b - a),
     (pa_ + pb_) / 2 * (b - a) * (a + (b - a) * (pa_ + 2 * pb_) / (3 * (pa_ + pb_)) - y0) if pa_ + pb_ else 0.0), "cohesive soil, no surcharge"),
    ("the top layer's soil throughout", f"{RW}.soils", lambda inp: (_SOILS(inp)[0].__class__(0.0, math.inf, *[getattr(_SOILS(inp)[0], k) for k in
     ("gamma", "phi", "c", "gsat")]),), "two layers"),
    ("the top layer taken as the soil in front", f"{RW}.founding_soil", lambda inp: _SOILS(inp)[0], "two layers, passive pressure in front"),
    ("the soil over the heel at the top layer's weight", f"{RW}.column", lambda inp, h, zw: (inp.soil_unit_weight_kn_m3 * h,
     inp.soil_unit_weight_kn_m3 * h * h / 2), "two layers, a weak deep layer"),
    ("Bell's level pressure for a cohesive soil under a slope", f"{RW}.active_sloping", lambda phi_deg, c, beta_deg, sv: _KA(phi_deg, 0) * sv
     - 2 * c * math.sqrt(_KA(phi_deg, 0)), "cohesive soil under a slope"),
    ("the curved pressure under a slope by the midpoint rule", f"{RW}.curved_integrals", _midpoint, "cohesive soil under a slope"),
    ("the water table parallel to the slope over the heel", f"{RW}.column", lambda inp, h, zw: _COL(inp, h, _WD(inp)),
     "three layers under a slope, cohesive middle, water table"),
    ("the top layer's C_a for every layer in the earthquake", f"{RW}.quake_coefficients", lambda inp, sign, ly=None: _QC(inp, sign),
     "earthquake, two layers"),
    ("the top layer's C_p in front in the earthquake", f"{RW}.cp_dry", lambda inp, sign: _CPQ(inp.phi_deg, inp.alpha_h, sign * _AV(inp)),
     "earthquake, three layers, water in front, passive pressure"),
    ("no earthquake's increment with cohesion", f"{RW}.quake_raise", lambda inp, ly, sign, wet: (0.0, 1.0), "earthquake, cohesive soil"),
    ("the least pressure not raised in the earthquake", f"{RW}.quake_raise", lambda inp, ly, sign, wet: (_QR(inp, ly, sign, wet)[0], 1.0),
     "earthquake, cohesive soil, the least pressure throughout"),
    ("the dry C_a below the water table with cohesion", f"{RW}.quake_raise", lambda inp, ly, sign, wet: _QR(inp, ly, sign, False),
     "earthquake, cohesive soil, water 2 m down"),
    ("the earthquake's raise left out of the curved pressure", f"{RW}.curved_integrals", lambda ly, b, s0, g, u, v, y0, k=0.0, fl=None:
     _CI(ly, b, s0, g, u, v, y0, 0.0, fl), "earthquake, cohesive soil under a slope"),
    ("the base never widened", f"{RW}.thinner", lambda inp, ka, cover, d0: d0, "high friction, tall wall: a thinner, wider base"),
    ("no width beyond the least", f"{RW}.WIDEN", 0.0, "high friction, tall wall: a thinner, wider base"),
    ("the steel left out of the cost", f"{RW}.wall_cost", lambda inp, s_, c: c, "high friction, tall wall, steel dear: widened less"),
    ("only the toe of the least pressure tried", f"{RW}.passing_toe", _one_toe, "high friction, tall wall: a thinner, wider base"),
]


def main() -> int:
    bad: list[str] = []
    defaults = RetainingWallInput().model_dump()
    if defaults != BASE:
        bad.append(f"engine defaults differ from BASE: { {k: (defaults.get(k), BASE.get(k)) for k in set(defaults) | set(BASE) if defaults.get(k) != BASE.get(k)} }")
    base = design_retaining_wall(RetainingWallInput(**BASE))
    for key, want in BASE_EXPECTED.items():
        if base["data"].get(key) != want:
            bad.append(f"base: {key} engine {base['data'].get(key)} expected {want}")
    if abs(base["data"]["stem"]["mu"] - 236.5) > 0.05:
        bad.append(f"base: M_u engine {base['data']['stem']['mu']} worked 236.5")
    n_base, b0 = compare("base", BASE, base)
    n_take, bt = take_off("base", BASE, base)
    bad += b0 + bt
    if base["status"] != "ok":
        bad.append("base: engine reports Not OK")
    n_cases = 0
    for name, ov, *expect in CASES:
        must_fail = expect[0] if expect else set()
        s = dict(BASE, **ov)
        res = design_retaining_wall(RetainingWallInput(**s))
        if res["status"] == "stopped":
            bad.append(f"{name}: stopped unexpectedly: {res['stop_message']}")
            continue
        n, b1 = compare(name, s, res)
        n2, b2 = take_off(name, s, res)
        n_cases += n + n2
        bad += b1 + b2
        failed = {i["id"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check" and not i["ok"]}
        if failed != must_fail:
            bad.append(f"{name}: engine fails {sorted(failed)}, expected {sorted(must_fail)}")
        if "shear key" in name and (res["data"]["key"] is None) != ("not needed" in name):
            bad.append(f"{name}: key {res['data']['key']}")
        entered = any(s[k] is not None for k in ("stem_base_mm", "base_thickness_mm", "toe_mm"))
        warned = any("dimensions entered" in f["message"] for f in res["sheet"]["flags"])
        if warned != (entered and bool(failed - {"grade", "cover", "founding"})):
            bad.append(f"{name}: the warning on the dimensions entered {'given' if warned else 'missing'}")
    # a water table below the base and the key changes nothing: the drained wall's design to the last value
    deep = design_retaining_wall(RetainingWallInput(**dict(BASE, water="water_table", water_table_mm=6000)))
    for k in ("key_results", "bbs", "quantities"):
        if deep[k] != base[k]:
            bad.append(f"water below the base: {k} differ from the drained wall's")
    for name, ov, want in STOPS:
        res = design_retaining_wall(RetainingWallInput(**dict(BASE, **ov)))
        if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
            bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
    caught = 0
    for label, target, replacement, case in FAULTS:
        s = dict(BASE, **(next(c[1] for c in CASES if c[0] == case) if case != "base" else {}))
        with mock.patch(target, replacement):
            res = design_retaining_wall(RetainingWallInput(**s))
        _, b = compare(label, s, res) if res["status"] != "stopped" else (0, ["stopped"])
        if b:
            caught += 1
        else:
            bad.append(f"faulty engine not caught: {label}")
    from app.modules.structural.domain import retaining_wall
    assert retaining_wall.DEAD_FACTOR == 0.9  # the patches are undone
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_base + n_take + len(BASE_EXPECTED) + 1} results agree with the independent hand check; {n_cases} values of {len(CASES)} "
          f"alternative-input cases and {len(STOPS)} stop states correct; {caught} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
