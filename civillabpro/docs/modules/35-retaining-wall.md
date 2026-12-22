# Module note: RCC retaining wall (STR-023)

Built 21 December 2026; released in 0.12.0 on 21 December 2026. A new structural element, the **RCC retaining wall** (`retaining_wall`, engine 1.0.0; 1.1.0 since 22 December 2026, STR-053). It designs a cantilever wall, a stem on a base with a toe and a heel, for one metre of its length:

* the earth pressure, level or sloping backfill with a surcharge;
* overturning, sliding (by friction alone, with the passive pressure in front of the base, or with a shear key) and the pressure under the base;
* the stem, with every other bar stopped;
* the heel and the toe;
* the bars developed;
* the least sizes that pass.

IS 456:2000 has no section on retaining walls. The wall is designed from its general clauses (Cl. 20 for stability, the rules for slabs and footings), with Rankine's earth pressure as in the textbooks (interpretations 166 to 172, and 193 to 195 for the passive pressure and the key).

| Item | State |
|---|---|
| STR-023 retaining wall, the cantilever wall | done |
| STR-052 the counterfort wall | later |
| STR-053 a shear key and the passive pressure in front | done (engine 1.1.0, 22 December 2026) |
| STR-054 water pressure, the earthquake's pressure, layered or cohesive soils | later |

## What it does

* **Inputs.**
  * **Member**: the wall's mark, and the panel's length between contraction joints (for the schedule and the take-off).
  * **Earth**:
    * the retained height h_r, from the ground in front to the top of the backfill at the wall;
    * the soil's unit weight gamma and angle of internal friction phi;
    * the slope of the backfill beta, less than phi;
    * the surcharge q on the backfill.
  * **Foundation**: the safe bearing pressure, the coefficient of friction mu under the base, and the depth of the base D_f (blank: Rankine's least depth, and not less than the base's thickness). The resistance to sliding: friction on the base alone (the default), friction and the passive pressure in front of the base, or friction and a shear key below the stem; with a key, its depth below the base (blank: the least that makes the wall safe, up to 600 mm, none where friction suffices).
  * **Size**: the stem's thickness at the top; at the base (blank: the least that passes); the base's thickness D_b (blank: the least that passes); the toe and the heel (both blank, or both entered).
  * **Loading**: the load factor (1.5) and the unit weight of concrete.
  * **Materials and reinforcement**: grade, steel, exposure, clear cover (blank: 50 mm or Table 16), aggregate size, and the stem's and the base's bar sizes (blank: the smallest that passes).
* **Earth pressure** (interpretation 167).
  * Rankine's K_a for a sloping backfill, the pressure parallel to the slope; (1 - sin phi) / (1 + sin phi) when level. The surcharge is an equivalent height q / gamma.
  * The stem takes the pressure on its own back face. The stability takes the thrust on the vertical plane through the heel's end, H_v = H + heel tan beta high, the soil over the heel moving with the wall.
* **Stability** (Cl. 20.1, 20.2; interpretation 168).
  * Overturning about the toe: 1.2 times the earth's moment and 1.4 times the surcharge's, against 0.9 times the restoring moment of the dead loads.
  * Sliding: friction on 0.9 times the dead loads, at least 1.4 times the horizontal thrust. As chosen, 0.9 times the passive thrust on the base's front face or on a shear key adds to it (interpretation 193).
  * The surcharge's weight on the heel is left out of both.
* **The pressure under the base** (interpretation 169). In two cases, with and without the surcharge's weight on the heel: the resultant within the middle third, and the largest pressure within the safe bearing pressure. The soil over the toe is left out.
* **The sizes.**
  * The base's thickness is the least, in 50 mm steps from 300 mm, at which the stem, the base, its bars and the stem's anchorage all pass.
  * The stem's thickness at its base is the least, in 50 mm steps from the top's, that passes in bending, shear and the bars' fit.
  * The base's width is the least, in 50 mm steps, toe and heel at least 300 mm each, that passes overturning, sliding and the pressure. The toe at that width is the one with the most even pressure.
  * With a shear key, the width is the least that passes with a key 600 mm deep (or the depth entered), and the key's depth then the least in 50 mm steps from 150 mm that is safe against sliding there, none where friction suffices. The key's width is the least, in 50 mm steps from the stem's thickness at the base, at which its bars pass (interpretation 194).
  * Rankine's least depth of foundation (q_s / gamma)((1 - sin phi) / (1 + sin phi))^2 sets the founding depth unless one is entered; an entered depth less than it fails check `founding`.
* **The stem** (interpretation 170).
  * Bending at its base by Annex G-1.1, shear with the factor k for slabs (Cl. 40.2.1.1), bars not more than an eighth of the thickness at the top.
  * Every other bar on the earth face stops where the other half suffice (found by bisection, d varying on the batter), plus d or 12 phi, and not less than their development from the base (Cl. 26.2.3.1).
  * The cut is raised until the shear there is within two-thirds of the section's capacity and the least steel is met. No bar stops when twice the spacing would be too wide or the cut would come within 300 mm of the top.
  * Horizontal bars of 0.12 percent of the mean thickness, half on each face; vertical bars on the front face of half the least steel.
* **The heel and the toe** (interpretation 171).
  * The heel at the stem's back face: the soil, the surcharge (first case), its own weight and the thrusts' vertical parts down; the pressure up. Its top bars run across the whole base. The shear is taken at the stem's face.
  * The toe at the stem's front face: the pressure up, its own weight down. Its bottom bars run across the whole base. The one-way shear is taken at d (Cl. 34.2.4.1(a)).
  * Both cases are factored 1.5 and the larger taken. A warning appears if either bends the other way.
* **Development** (interpretation 172).
  * The stem's bars go into the base with a 90 degree bend and a leg along the bottom towards the toe. The leg is the development left after the run down and the bend's 8 phi, at least 12 phi.
  * The base's bars are bent at both ends to the other face. Each is developed beyond the stem's face into the heel or the toe.
* **The shear key** (interpretation 195).
  * A cantilever slab down from the base, under 1.5 times the full passive pressure on its front face: bending by Annex G-1.1, the least steel, the bars' size and spacing, shear against k tau_c at its root.
  * U-bars with a leg on each face, rising into the base to below its top bars. The front leg develops straight within that room, so the area is also at least A_s L_d / (D_b - c - phi_top). Bars along the wall on each face.
* **Outputs.**
  * The sheet, in eight sections, and a ninth for the key:
    1. Materials and durability.
    2. Earth pressure.
    3. Dimensions.
    4. Stability.
    5. Pressure under the base.
    6. Stem.
    7. Heel and toe.
    8. Development of the bars.
    9. Shear key (where there is one).
  * Key results: Base B x D_b, Toe / stem / heel, Stem bars, Heel bars (top), Toe bars (bottom), Shear key w x a (where there is one), Sliding factor, Largest pressure, Steel, Concrete.
  * Charts:
    * the stem's factored moment against the resistance of all the bars and of half of them, with the point where the stopped bars end;
    * the pressure under the base in both cases against the safe bearing pressure.
  * Bar schedule for one panel:
    * the stem's L-bars, to the top and stopped;
    * the front face's vertical bars;
    * the horizontal bars on both faces;
    * the base's bottom and top bars, bent at both ends;
    * the bars along the wall, top and bottom;
    * the shear key's U-bars and its bars along the wall.
  * Quantities for one panel:
    * the concrete of the stem and the base, the formwork, the steel;
    * the levelling course;
    * the excavation from the ground in front to the underside of the levelling course, and its backfill. The fill retained behind the wall is measured with the site's earthwork.
    * with a key: its concrete, and its trench below the levelling course in the excavation; the levelling course less by the key's width.
  * Drawings:
    * a section through the wall with every bar, the cut-off, the ground and the backfill, and the shear key with its bars and depth;
    * an elevation of the earth face over the first 3 m, with the bars stopped.

Worked example (the defaults):
* 4000 mm retained, soil of 18 kN/m3 and phi 30 degrees, level backfill with a surcharge of 10 kN/m2.
* Safe bearing pressure 200 kN/m2, mu 0.5. Stem 200 mm at the top; M25, Fe 415, moderate exposure.

The result:
* K_a = 1/3. Rankine's least depth is 1234.6, so D_f = 1250: H = 5250, and h = 4900 above a 350 base.
* Base 3500 x 350: toe 300, stem 350 at its base, heel 2850. Clear cover 50.
* Stability:
  * P_s = 82.69 and P_q = 17.50 kN, P_H = 100.19 kN.
  * Overturning: 237.96 against 533.10 kN m.
  * Sliding: R = 0.5 x 0.9 x 315.68 = 142.06 kN, factor 1.418 against 1.4. Sliding sets the width.
* The pressure under the base: with the surcharge's weight, 167.6 at the toe and 29.0 at the heel (e = 411, B/6 = 583); without it, 164.0 and 16.4.

| | Stem (earth face) | Heel (top bars) | Toe (bottom bars) |
|---|---|---|---|
| d | 290 | 290 | 295 |
| M_u (kN m) | 236.50 | 246.77 | 10.46 |
| A_s (mm2) | 2667 | 2810 | 99 (420 the least) |
| Bars | T20 @ 110 | T20 @ 110 | T10 @ 180 |
| Shear (N/mm2) | 0.457 against k tau_c 0.636 | 0.317 against 0.636 | 0.004 at d |

* Every other stem bar stops 1350 above the base. Half the bars suffice from 1078; 1078 + d 257 = 1335, rounded up to 1350.
* The stem's bars need 752.6 mm in the base: 360 down to and round the bend, and a leg of 400 (room for 450).
* Horizontal and front-face bars are T8 @ 300; the base's bars along the wall are T8 @ 230, top and bottom.
* 27 checks pass; the largest utilisation is 0.99.
* One panel of 10 m: 2152.5 kg of steel, 25.725 m3 of concrete, 51.861 m3 of excavation.

Other cases:
* **Sloping backfill**, 3000 retained, beta 20 degrees, no surcharge: K_a = 0.4142 (Coulomb's with the wall's friction equal to beta gives the same). Base 3250 x 350 (300 / 250 / 2700), stem T16 @ 110 with alternate bars to 950.
* **7000 retained**, stem 250 at the top: base 5600 x 600 (950 / 650 / 4000), stem T25 @ 110 to 2450; the toe grows to even the pressure (198.3 against 200).
* **Poor soil**, 120 kN/m2, mu 0.4, phi 26 degrees: base 4950 x 350 with a 450 toe; founding depth 1050.
* **A surcharge of 50 kN/m2**: the stopped bars would end at 1700, but the shear there is more than two-thirds of the capacity. They are raised to 2000.
* **A toe and a heel entered** too short (300 and 1500): overturning, sliding, the middle third and the bearing pressure fail. The pressure is the triangle beyond the middle third, and a warning says the dimensions entered fail.

## The passive pressure and the shear key (STR-053)

The defaults again, with each choice of the resistance to sliding. K_p = 3.0 for phi 30 degrees; P_H = 100.19 kN throughout.

| | Friction alone | Passive in front of the base | Shear key (least) | Shear key 300 entered |
|---|---|---|---|---|
| Base (toe / stem / heel) | 3500 x 350 (300 / 350 / 2850) | 3200 x 350 (450 / 350 / 2400) | 3050 x 350 (950 / 350 / 1750) | 3150 x 350 (450 / 350 / 2350) |
| P_p (kN) | | 3 x 18 x 0.35 x (2.5 - 0.35) / 2 = 20.32 | 3 x 18 x 0.6 x (2.5 + 0.6) / 2 = 50.22 | 22.68 |
| R = 0.5 x 0.9 W_d + 0.9 P_p (kN) | 142.06 | 141.30 | 141.82 | 141.25 |
| Factor against sliding | 1.418 | 1.410 | 1.416 | 1.410 |
| Largest pressure (kN/m2) | 167.6 | 168.0 | 136.6 | 170.8 |
| Checks | 27 | 27 | 34 | 34 |
| Steel, concrete (one 10 m panel) | 2152.5 kg, 25.725 m3 | 2007.2 kg, 24.675 m3 | 1963.5 kg, 26.250 m3 | 2053.9 kg, 25.550 m3 |

The least key, 350 x 600:
* The base is the least width that passes with a 600 mm key; at it, 550 mm fails sliding (factor below 1.4), so the key is 600.
* M_u = 1.5 x 3 x 18 x (1.25 x 0.6^2/2 + 0.6^3/3) = 24.06 kN m and V_u = 1.5 x 3 x 18 x (1.25 x 0.6 + 0.6^2/2) = 75.33 kN at its root.
* d = 350 - 50 - 5 = 295; A_s = 229 mm2 for the moment, 420 the least.
* The room straight up into the base to below its T16 top bars is 350 - 50 - 16 = 284, so A_s,dev = 229 x 403 / 284 = 325 mm2.
* U-bars T10 @ 180 (436 mm2), needing 211 of the 284 mm. Shear 0.255 against k tau_c 0.290. Bars along the wall T8 @ 230 on each face, three on each.
* In the schedule: 55 U-bars, A 834 (600 + 350 - 100 - 16) and B 250, cut 1880 long; 6 bars along. In the take-off: 2.1 m3 of the key's concrete; its trench 350 wide and 525 below the levelling course.

Other cases:
* **Toe and heel entered**, 1000 and 2500: friction alone fails sliding (as in "Other cases" above). With a key, the least is 200 mm, and the wall passes.
* **A key entered too shallow**, 150 at the same toe and heel: the factor is 1.379 and check `sliding` fails, with the warning on the dimensions entered.
* **mu 0.6 at the friction design's base** (300 / 2850 entered): friction alone gives 1.70, so no key is provided; the sheet and a flag say so.
* **7000 retained**, stem 250 at the top: with friction, 5600 x 600 and 68.0 m3; with the least key (600 x 600, T10 @ 100), 5150 x 650 and 69.4 m3, 124 kg less steel. A 1000 mm key entered narrows the base to 4800, but the heel's shear then makes it 1250 thick (93.5 m3). That is why the engine stops at 600 mm (interpretation 194).

## How it is built

* `structural/domain/retaining_wall.py`:
  * `RetainingWallInput`; `ka_rankine`, `rankine_depth`; `Geometry` (the section, mm);
  * `stem_moment`, `stem_shear`;
  * `_statics` (the loads and thrusts, one place for both paths); `stability` and `Stability`; `Pressure` and `integrate` (the pressure line, within or beyond the middle third);
  * `stable`; `quick`, the same verdict without the dataclasses, for the search's inner loop; `size_base`;
  * `stem_trial`, `curtail`, `with_curtail`, `select_stem`;
  * `heel_toe`, `toe_shear`, `layer_trial`, `select_layer`, `stem_anchorage`;
  * `kp_rankine`, `passive` (the passive thrust counted, by the option); `key_depth`, `key_actions`, `Key`, `key_trial`, `select_key` (STR-053);
  * `search` (the base's thickness), `design_retaining_wall`, `meshes_of`, `reinforcement_of`, `_charts`.
  It reuses `app/engineering` for flexure, Table 19, the factor k, development lengths and bend radii, and `spacing_for` from the slab.
* `structural/domain/retaining_wall_detailing.py`: the bar schedule, the quantities (with `earthwork` from the footings) and the two drawings; `key_legs`, `key_along_count` and `_key` for the shear key.
* A registry entry, "RCC retaining wall". No endpoint, table, screen or migration. The desktop smoke test opens the new element.

## Tests

* Hand check `tests/handcheck/check_retaining_wall.py`, by its own routes:
  * K_a by Coulomb's formula with the wall's friction equal to the slope; Rankine's depth as (q / gamma) tan^4(45 - phi/2).
  * The thrusts and moments by Simpson's rule; the weights from the outlines by the shoelace formula.
  * The pressure under the base as the line that balances the force and moment, two equations solved.
  * The heel's and toe's moments and shears from 2000 strips.
  * The steel by bisection on Annex G-1.1(b), and within 0.6 percent of the stress block.
  * Table 19 written out; k as a straight line.
  * The cut-off by scanning the stem in 1 mm steps.
  * Every check's verdict.
  * The schedule's counts and cutting lengths; the quantities.
  * The sizes searched again: a base 50 mm thinner fails whatever its stem, width and bars; a base 50 mm narrower fails for every toe; the toe has the least pressure; a stem 50 mm thinner fails; smaller bars fail.
  * K_p by Coulomb's passive formula for a vertical wall without friction, cos^2 phi / (1 - sin phi)^2; the passive thrust by Simpson's rule.
  * The key's least depth by solving K_p gamma (D_f a + a^2/2) = (1.4 P_H - R_friction) / 0.9 for a (the engine searches in 50 mm steps); its moment and shear by Simpson's rule; its bars as the others'; a key 50 mm narrower fails with every bar, and a smaller bar fails; its schedule and take-off.

  The results:
  * 263 results of the worked example agree.
  * 7595 values of 32 other walls agree, four of them failing as expected. Twelve choose the passive pressure or a key.
  * 3 stop states.
  * 7 faulty engines are caught: a level backfill's K_a on a slope, the whole dead load resisting, the pressure under the base left out of the heel and the toe, the stem's shear without k; and (STR-053) K_a in place of K_p in front, the key's pressure taken from nought at the base's underside, and a factor of 1.3 against sliding.

  The engine's closed form for the steel takes 4.6 for 4 / 0.87, so the steel areas agree within 0.1 percent.
* Unit tests `tests/unit/test_retaining_wall.py` (18):
  * the worked example; Rankine's K_a and least depth;
  * the pressure within and beyond the middle third; the stability cases; the sloping backfill;
  * the least base with the most even pressure, and the quick verdict equal to `stable`;
  * the curtailment (the theoretical point, a cut raised for shear, every bar to the top on a low wall); the heel and toe actions;
  * entered sizes; validation and stops; the outputs;
  * a sweep of 48 walls;
  * (STR-053) the passive pressure in front; the least key at the least base; the key's design by hand; a key entered, too shallow and not needed; the key's schedule, take-off and drawing; a sweep of 24 walls with the passive pressure or a key.
* API test `test_retaining_wall_goes_through_the_same_life_cycle`:
  * the schema and defaults; a calculation;
  * a slope not less than phi refused (422);
  * the shared life cycle: saving, revision, workbook, DXF;
  * the resistance to sliding's labels, the key's depth shown only with a key, and a wall with a key (its key result, section and U-bars).
* The browser walkthrough opens a new retaining wall and checks the key result "3500 x 350". It then enters a backfill sloping at 15 degrees, sees "4300 x 450", returns to a level backfill, and saves the wall's exports.

## Limits

* The cantilever wall only, with a vertical earth face. The counterfort wall is STR-052.
* Rankine's pressure of one drained, cohesionless soil. Water pressure behind the wall, layered or cohesive soils and the earthquake's pressure (IS 1893) are STR-054. Provide weep holes and a filter.
* The passive pressure is Rankine's for level ground in front, at 0.9 against sliding, and counts only where the soil in front stays. It is left out of overturning and the pressure under the base. A key lies below the stem, at most 600 mm deep unless entered; its weight is left out of the stability (interpretations 193 to 195).
* The search takes the least base thickness first, then the least width at it. Where the width is set by overturning or bearing rather than sliding (a high mu, or a deep key), the base can come out thick; widening it before thickening it is STR-060.
* One uniform surcharge; line and strip loads near the wall are not covered.
* Per metre of a straight wall. The panel's ends, the joints and crack widths (Cl. 35.3.2) are not designed.
* Cl. 20, 26.2.3.1 and 34.2.4.1 are as commonly published, pending a printed copy (see the code register).
