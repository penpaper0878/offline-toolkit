# Module note: RCC retaining wall (STR-023)

Built 21 December 2026; released in 0.12.0 on 21 December 2026. A new structural element, the **RCC retaining wall** (`retaining_wall`, engine 1.0.0; 1.1.0 since 22 December 2026, STR-053; 1.2.0 the same day, STR-054; 1.3.0 the same day, STR-061; 1.4.0 the same day, STR-062; 1.5.0 the same day, STR-060; 1.6.0 the same day, STR-052; 1.7.0 the same day, STR-063; 1.8.0 the same day, STR-064; 1.10.0 on 23 December 2026, STR-066, after 1.9.0 for EST-011's levelling course; 1.11.0 the same day, STR-067). It designs a cantilever wall, a stem on a base with a toe and a heel, or a counterfort wall, for one metre of its length:

* the earth pressure, level or sloping backfill with a surcharge, of one soil or layers parallel to its surface, cohesive or not, drained or with a water table behind the wall;
* the earthquake: Mononobe and Okabe's pressure and the inertia of the wall, any counterforts and the soil over the heel (IS 1893 (Part 3)), drained or below a water table, of one soil or layers, cohesive or not;
* overturning, sliding (by friction alone, with the passive pressure in front of the base, or with a shear key) and the pressure under the base;
* the stem, with every other bar stopped;
* the heel and the toe;
* with counterforts, the stem and the heel spanning between them and the counterforts as T-beams with their ties;
* the bars developed;
* the least sizes that pass.

IS 456:2000 has no section on retaining walls. The wall is designed from its general clauses (Cl. 20 for stability, the rules for slabs and footings), with Rankine's earth pressure as in the textbooks (interpretations 166 to 172, 193 to 195 for the passive pressure and the key, 199 and 200 for the water table, 201 to 203 for the earthquake, 211 for the earthquake with a water table, 212 for layers and cohesion under a slope and layers in the earthquake, 204 for layered or cohesive soils, 205 for the base's search, 207 to 210 for the counterfort wall, 239 for it in the earthquake and 241 for a cohesive soil in the earthquake).

| Item | State |
|---|---|
| STR-023 retaining wall, the cantilever wall | done |
| STR-052 the counterfort wall | done (engine 1.6.0, 22 December 2026) |
| STR-053 a shear key and the passive pressure in front | done (engine 1.1.0, 22 December 2026) |
| STR-054 a water table behind the wall | done (engine 1.2.0, 22 December 2026) |
| STR-061 the earthquake's pressure (IS 1893 (Part 3)) | done (engine 1.3.0, 22 December 2026) |
| STR-062 layered or cohesive soils | done (engine 1.4.0, 22 December 2026) |
| STR-060 a thinner, wider base where it costs less | done (engine 1.5.0, 22 December 2026) |
| STR-063 the earthquake with a water table | done (engine 1.7.0, 22 December 2026) |
| STR-064 a sloping layered or cohesive backfill, and the earthquake with layers | done (engine 1.8.0, 22 December 2026) |
| STR-066 the counterfort wall in the earthquake | done (engine 1.10.0, 23 December 2026) |
| STR-067 a cohesive soil in the earthquake | done (engine 1.11.0, 23 December 2026) |

## What it does

* **Inputs.**
  * **Member**: the wall's mark, and the panel's length between contraction joints (for the schedule and the take-off).
  * **Earth**:
    * the retained height h_r, from the ground in front to the top of the backfill at the wall;
    * the soil's unit weight gamma and angle of internal friction phi;
    * the slope of the backfill beta, less than phi;
    * the surcharge q on the backfill;
    * the water behind the wall: drained (the default), or a water table h_w below the top of the backfill (0: water to the top), with the soil's saturated unit weight below it (STR-054).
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
    * the levelling course's thickness and margin, a working space and side slopes are inputs (EST-011, interpretation 214): the pit all round the panel widened by the working space and sloping; a key in a course as thick as it or thicker needs no trench, the course left out where it passes.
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

## A water table behind the wall (STR-054)

The defaults again, the water table at four depths below the top of the backfill, gamma_sat 20 kN/m3, so gamma' = 10.19. With the 350 mm base the underside is H = 5250 below the top and D_f = 1250 below the ground in front; the 450 mm bases keep D_f = 1250.

| h_w | 6000 (below the base) | 4500 (below the ground in front) | 2000 | 0 (to the top) |
|---|---|---|---|---|
| Heads h_u at the heel's end, h_f at the toe's | none | 750, 750 | 3250, 1250 | 5250, 1250 |
| Base (toe / stem / heel) | 3500 x 350 (300 / 350 / 2850), as drained | 3850 x 350 (300 / 350 / 3200) | 5850 x 450 (300 / 350 / 5200) | 9200 x 450 (300 / 550 / 8350) |
| P_s, the soil's effective thrust (kN) | 82.69 | 81.96 | 68.94 | 46.81 |
| P_w = 9.81 h_u^2 / 2 (kN) | | 2.76 | 51.81 | 135.19 |
| U = 9.81 (h_f + h_u) B / 2 (kN) | | 28.33 | 129.12 | 293.32 |
| P_H (kN), factor against sliding | 100.19, 1.418 | 102.21, 1.412 | 138.25, 1.412 | 199.50, 1.408 |
| M_u at the stem's base (kN m) | 236.50 | 236.61 | 263.04 | 422.74 |
| Largest pressure (kN/m2) | 167.6 | 147.4 | 119.7 | 111.9 |
| Steel, concrete (one 10 m panel) | 2152.5 kg, 25.725 m3 | 2350.2 kg, 26.950 m3 | 2961.0 kg, 39.525 m3 | 5348.7 kg, 59.400 m3 |

By hand at h_w = 2000:
* On the heel's plane, 5.25 m high, sigma'_v = 18 z for 2 m, then 36 + 10.19 (z - 2): P_s = (1/3)(18 x 2^2/2 + 36 x 3.25 + 10.19 x 3.25^2/2) = (36 + 117 + 53.81) / 3 = 68.94 kN, less than the drained 82.69, but the water's P_w = 9.81 x 3.25^2 / 2 = 51.81 kN more than makes up for it. With the surcharge's P_q = 10 x 5.25 / 3 = 17.50 kN, P_H = 68.94 + 17.50 + 51.81 = 138.25 kN.
* The water in front stands at the ground, 1.25 m over the base's underside; behind, 3.25 m. U = 9.81 x (1.25 + 3.25) x 5.85 / 2 = 129.12 kN, at 5.85 x (1.25 + 6.5) / (3 x 4.5) = 3.358 m from the toe.
* The friction is 0.5 x (0.9 sum W_d - U), so the uplift costs about as much resistance as the water's thrust adds load; sliding sets the width, and the base widens from 3.5 to 5.85 m.

Water up to the top is the case of drainage failing altogether: the base is 9.2 m wide, with 2.5 times the steel. A shear key narrows it to 8.4 m (the key 550 x 600, U-bars T10 @ 110, 5161.6 kg). At h_w = 2000 the key gives 5100 x 450. With the water below the ground in front, the passive pressure there is on gamma' below 500 mm: at h_w = 4500 it is 15.60 kN against 20.32 dry, and the drained wall's base, 3500 x 350, still passes with it.

The water table is drawn in the section, behind the wall and in front where it is below the ground there, and the drawing's note says the design takes it.

## The earthquake (STR-061)

The designer chooses the earthquake ("seismic") and enters alpha_h for the site, from IS 1893 (Part 1)'s zone, importance and response factors; the engine does not derive it. alpha_v is entered, or blank for two-thirds of alpha_h. The safe bearing pressure may be increased in the earthquake by an entered percentage, nought by default. The method is the pseudo-static one (interpretations 201 to 203):
* two cases, gravity times (1 + alpha_v) and (1 - alpha_v), each with the horizontal acceleration towards the front;
* in each, Mononobe and Okabe's C_a on the heel's plane with delta = beta, its increment over K_a at H_v/2 for the soil and 2 H_v/3 for the surcharge, and C_p in front for the passive pressure or the key;
* the inertia alpha_h W of the stem, the base and the soil over the heel, at their centroids, and the weights times (1 +- alpha_v);
* overturning at 1.2 on the earth's static moment and 1.4 on the surcharge's and the earthquake's; sliding at 1.4 on all the forces; the middle third; the bearing pressure;
* the stem with the soil's increment spread uniformly, the surcharge's as a triangle from the top, and its own inertia; the heel and the toe from all six cases; the key loaded by the larger of K_p and C_p.

A slope with beta + lambda not less than phi is refused. Engine 1.3.0 refused a water table with the earthquake; engine 1.7.0 designs it (below).

The defaults with the earthquake, alpha_h 0.1 and alpha_v 0.0667 (blank):

| | Static | Seismic | Seismic, a key, bearing +25 % | Seismic, the passive pressure, alpha_v 0 | alpha_h 0.18, bearing +50 % |
|---|---|---|---|---|---|
| Base (toe / stem / heel) | 3500 x 350 (300 / 350 / 2850) | 6000 x 500 (300 / 400 / 5300) | 4600 x 450 (300 / 400 / 3900), key 400 x 600 T10 @ 160 | 5100 x 450 (300 / 400 / 4400) | 12400 x 900 (300 / 400 / 11700) |
| lambda, (1 + alpha_v) and (1 - alpha_v) (degrees) | | 5.356, 6.116 | 5.356, 6.116 | 5.711, 5.711 | 9.130, 11.560 |
| C_a | 0.3333 | 0.4184, 0.3748 | 0.4184, 0.3748 | 0.3966 | 0.4942, 0.4199 |
| Inertia P_I (kN) | | 56.38 | 42.47 | 47.35 | 220.99 |
| P_H,e (kN), the factor against sliding, (1 - alpha_v) | 100.19, 1.418 | 169.02, 1.401 | 155.11, 1.405 | 166.54, 1.406 | 347.20, 1.400 |
| M_u at the stem's base (kN m) | 236.50 | 309.18 | 318.11 | 296.77 | 307.60 |
| Largest pressure (kN/m2), static and seismic | 167.6 | 119.6, 160.9 | 135.5, 191.2 | 127.9, 167.5 | 109.0, 147.7 |
| Steel, concrete (one 10 m panel) | 2152.5 kg, 25.725 m3 | 4062.3 kg, 44.250 m3 | 3486.5 kg, 37.500 m3 | 3508.8 kg, 37.350 m3 | 8751.3 kg, 124.650 m3 |

By hand for the seismic default (phi 30, H = H_v = 5.25 m, h = 4.75 m):
* (1 + alpha_v): lambda = atan(0.1 / 1.0667) = 5.356 degrees; C_a = 1.0667 cos^2(24.644) / (cos 5.356 cos 5.356 (1 + sqrt(sin 30 sin 24.644 / cos 5.356))^2) = 0.4184. dK = 0.0851, so dP_s = 0.0851 x 18 x 5.25^2 / 2 = 21.10 kN at 2.625 m, and dP_q = 0.0851 x 10 x 5.25 = 4.47 kN at 3.5 m.
* (1 - alpha_v): lambda = 6.116 degrees, C_a = 0.3748, a smaller thrust; but the weights are 6.7 percent less, so this case governs sliding.
* The inertia: the stem 0.1 x 25 x 0.2 x 4.75 = 2.38 kN, its taper 1.19, the base 0.1 x 25 x 6 x 0.5 = 7.50, the soil over the heel 0.1 x 18 x 5.3 x 4.75 = 45.31; P_I = 56.38 kN.
* Sliding, (1 - alpha_v): P_H,e = 0.3748 x (18 x 5.25^2 / 2 + 10 x 5.25) + 56.38 = 112.65 + 56.38 = 169.02 kN. The weights 0.9333 x 563.78 = 526.19 kN; R = 0.5 x 0.9 x 526.19 = 236.79 kN; 236.79 / 169.02 = 1.401.
* The stem, z = h: M = 0.0851 (18 x 4.75^3 / 4 + 10 x 2 x 4.75^2 / 3) + 0.1 x 25 (0.2 x 4.75^2 / 2 + 0.2 x 4.75^2 / 6) = 0.0851 x 632.69 + 7.52 = 61.34 kN m on top of the static (18 x 4.75^3 / 6 + 10 x 4.75^2 / 2) / 3 = 144.78; M_u = 1.5 x 206.12 = 309.18 kN m (the 400 mm stem).

The soil over the heel carries inertia in proportion to its width, so widening the base adds load as well as resistance. Friction alone then needs a wide base: 6.0 m against the static 3.5 m at the default, and 12.4 m at alpha_h 0.18. A key is the economical choice: 4600 x 450 at the default, and 10100 x 800 with a key 400 x 600 at alpha_h 0.18. The base's search took its thickness first, so with a sloping backfill the earthquake gave a thick base: 11000 x 1450 at 15 degrees, 8850 x 1100 with a key. Engine 1.5.0 (STR-060, below) widens these as it thins them: 12950 x 1000 and 10450 x 850; and at alpha_h 0.18 with 50 %, 13600 x 750 (10900 x 700 with a key).

The section's notes and the drawing say the design takes the earthquake, with alpha_h and alpha_v. The pressure chart adds the worst earthquake case and, with an increase, the earthquake's safe bearing pressure.

## The earthquake with a water table (STR-063)

Engine 1.7.0 designs the earthquake with a water table behind the wall, which engine 1.3.0 refused (interpretation 211). Below the water table the soil's water is taken to move with its grains, the reading for a backfill of ordinary permeability:
* the wedge's weight is its buoyant one, (1 +- alpha_v) gamma', but its horizontal inertia is that of its saturated mass, alpha_h gamma_sat; so the seismic inclination there is lambda' = atan(gamma_sat / gamma' x alpha_h / (1 +- alpha_v)), about twice the dry one, and C_a' is Mononobe and Okabe's form with lambda';
* the soil's thrust on the heel's plane is C_a on the effective stress above the water table and C_a' below it; the surcharge's q (C_a h_dry + C_a' h_wet); the increments over K_a at H_v/2 and 2 H_v/3 as before;
* the water's pressure and the uplift stay hydrostatic, with no hydrodynamic pressure (the water is not free) and not scaled by (1 +- alpha_v);
* the soil over the heel carries inertia on its saturated weight below the water table, at the weighted centroid;
* the stem takes each case's increments, C_a above and C_a' below the water table, spread as before, the larger of the two cases;
* the passive pressure in front is on C_p above the water there and C_p' below it, and the key is loaded by the largest of K_p, C_p and C_p'.

beta + lambda' must be less than phi in both cases, which is stricter than the drained limit: at phi 30 and alpha_h 0.08, a slope of 20 degrees is designed and 21 refused. Layers of cohesionless soil are designed since engine 1.8.0, the counterfort wall since engine 1.10.0 and a cohesive soil since engine 1.11.0 (below).

The defaults with the earthquake (alpha_h 0.1, alpha_v 0.0667, gamma_sat 20, so gamma' = 10.19 and gamma_sat / gamma' = 1.9627):

| | Drained | Water 4.5 m down | Water 2 m down | Water 2 m down, a key | Water 2 m down, mu 0.6, alpha_h 0.06, a key |
|---|---|---|---|---|---|
| Base (toe / stem / heel) | 6000 x 500 (300 / 400 / 5300) | 7450 x 500 (400 / 400 / 6650) | 13050 x 700 (300 / 400 / 12350) | 12400 x 650 (600 / 400 / 11400), key 400 x 600 | 6400 x 500 (300 / 400 / 5700), key 400 x 600 |
| lambda, lambda' (1 + alpha_v) (degrees) | 5.356 | 5.356, 10.426 | 5.356, 10.426 | 5.356, 10.426 | 3.302, 6.460 |
| C_a, C_a' (1 + alpha_v); (1 - alpha_v) | 0.4184; 0.3748 | 0.4184, 0.4905; 0.3748, 0.4500 | as 4.5 m | as 4.5 m | 0.3831, 0.4221; 0.3566, 0.3961 |
| Inertia P_I (kN) | 56.38 | 70.07 | 133.70 | 123.92 | 38.06 |
| P_H,e (kN), the factor against sliding, (1 - alpha_v) | 169.02, 1.401 | 189.99, 1.405 | 297.98, 1.401 | 288.20, 1.403 | 190.37, 1.402 |
| M_u at the stem's base (kN m) | 309.18 | 315.28 | 336.73 | 347.79 | 327.59 |
| Steel, concrete (one 10 m panel) | 4062.3 kg, 44.250 m3 | 4995.7 kg, 51.500 m3 | 8560.9 kg, 105.000 m3 | 8148.6 kg, 96.800 m3 | 4252.9 kg, 48.650 m3 |

By hand with the water 4.5 m down (H_v = 5.25 m, 0.75 m of it below the water), the (1 + alpha_v) case:
* lambda' = atan(1.9627 x 0.1 / 1.0667) = 10.426 degrees; C_a' = 1.0667 cos^2(19.574) / (cos 10.426 cos 10.426 (1 + sqrt(sin 30 sin 19.574 / cos 10.426))^2) = 0.4905.
* The effective stress integrated: above the water 18 x 4.5^2 / 2 = 182.25, below it 18 x 4.5 x 0.75 + 10.19 x 0.75^2 / 2 = 63.62 kN/m. dP_s = 0.4184 x 182.25 + 0.4905 x 63.62 - (182.25 + 63.62) / 3 = 76.25 + 31.21 - 81.96 = 25.51 kN at 2.625 m; dP_q = 10 (0.4184 x 4.5 + 0.4905 x 0.75 - 5.25 / 3) = 5.01 kN at 3.5 m.
* The water's pressure on the heel's plane is 9.81 x 0.75^2 / 2 = 2.76 kN, hydrostatic as in the static case.

The water costs more in the earthquake than in the static case. Without it, the wall needs 6.0 m of base; with the water 2 m down, 5.85 m in the static case but 13.05 m in the earthquake. The buoyancy takes away the weight that friction needs, while the saturated soil's inertia and C_a' add to the thrust. A key helps little at mu 0.5 because friction carries most of the resistance; at mu 0.6 and alpha_h 0.06 the key brings the base to 6.4 m. With the water up to the top the defaults find no base up to 15 m. The way out is drainage that keeps the water down, which the drawing's note and the flag say the design does not assume.

The sheet's section on the earthquake adds, where the heel's plane reaches the water table, the ratio gamma_sat / gamma', lambda' and C_a' for each case, the increments split into their dry and wet integrals, the water's thrust in P_H,e and the uplift in the resistance; the stem's section gives each case's increments. The flag adds that the hydrodynamic pressure of a free-draining backfill and liquefaction are not checked.

## Layered or cohesive soils (STR-062)

The soil may be entered in two or three level layers from the top of the backfill, each with gamma, phi, c' and (with a water table) gamma_sat, and a single soil may have cohesion (interpretation 204). The deepest layer goes on below the base and is the soil in front and under it; the others end at or above the ground in front. Engine 1.4.0 kept the backfill level with layers or cohesion and left the earthquake out; engine 1.8.0 designs both (STR-064, below).

The pressure at y below the top is Rankine's with Bell's term, K_a (sigma'_v + q) - 2 c' sqrt(K_a), not less than nought (the tension crack) and, in a cohesive layer, not less than 5 y (an equivalent fluid of 5 kN/m3). The thrusts are the areas of that diagram, layer by layer; the surcharge's share is the thrust with it less the thrust without. The passive pressure and Rankine's least depth are the deepest layer's, without its cohesion.

The defaults with layers or cohesion (the layers' defaults: 19 kN/m3 and 33 degrees below 2 m; 20 and 36 below 3 m):

| | One soil (as 1.3.0) | c' 5 | c' 15 | Two layers, the second from 2 m | Three, c' 6 in the middle, water at 2.5 m | Two, a weak deep layer (17, 24 degrees) from 3 m |
|---|---|---|---|---|---|---|
| D_f,min, D_f (mm) | 1235, 1250 | 1235, 1250 | 1235, 1250 | 915, 950 | 674, 700 | 2092, 2100 |
| Base (toe / stem / heel) | 3500 x 350 (300 / 350 / 2850) | 2600 x 350 (300 / 300 / 2000) | 2550 x 300 (400 / 300 / 1850) | 3000 x 350 (300 / 300 / 2400) | 3800 x 400 (300 / 300 / 3200) | 4650 x 500 (350 / 400 / 3900) |
| Tension crack with q, without (mm) | | 407, 962 | 2331, 2887 | | | |
| P_s, P_q (kN) | 82.69, 17.50 | 68.91, 3.95 | 68.91, 0 | 67.68, 15.36 | 51.03, 11.08 | 132.05, 23.07 |
| Factor against sliding | 1.418 | 1.419 | 1.403 | 1.409 | 1.414 | 1.401 |
| M_u at the stem's base (kN m) | 236.50 | 150.78 | 151.61 | 188.17 | 155.36 | 375.65 |
| Largest pressure (kN/m2) | 167.6 | 176.6 | 163.6 | 170.3 | 123.2 | 177.9 |
| Steel, concrete (one 10 m panel) | 2152.5 kg, 25.725 m3 | 1330.5 kg, 21.350 m3 | 1368.0 kg, 20.025 m3 | 1775.9 kg, 22.000 m3 | 1632.3 kg, 25.950 m3 | 3471.8 kg, 40.050 m3 |

By hand:
* c' 5, phi 30: 2 c' / sqrt(K_a) = 17.32 kN/m2 of vertical stress, so the crack is (17.32 - 10) / 18 = 0.407 m deep with the surcharge and 17.32 / 18 = 0.962 m without. Without the surcharge, Bell's 6 y - 5.77 stays below 5 y down to 5.77 m, so the floor governs the whole 5.25 m plane: P_s = 5 x 5.25^2 / 2 = 68.91 kN. With it, 6 y + 3.33 - 5.77 passes 5 y at y = 2.44 m, and the surcharge's share is the triangle above the floor, (5.25 - 2.44)^2 / 2 = 3.95 kN, at a third of 2.81 m above the foot. The floor makes most of the cohesion's saving: the wall is 2600 wide against 3500, not narrower.
* c' 15: Bell's pressure is below 5 y over the whole wall, with or without the surcharge. The wall is designed for the floor alone, and the surcharge adds nothing.
* Two layers, H = 4.95 m (D_f 950 by the second layer's phi of 33 degrees, K_a2 = 0.2948): P_s = (1/3) 18 x 2^2 / 2 + 0.2948 (36 x 2.95 + 19 x 2.95^2 / 2) = 12.00 + 55.68 = 67.68 kN; the pressure drops from 12.00 to 10.61 kN/m2 at the boundary. P_q = 10 x 2 / 3 + 0.2948 x 10 x 2.95 = 15.36 kN.
* A weak deep layer, 17 kN/m3 and 24 degrees from 3 m, raises the pressure below it (K_a 0.4217) and deepens the base by Rankine's formula to 2.1 m, making the wall 5.65 m high from its underside: 4650 x 500.

Under engine 1.5.0 (STR-060) two of these walls are widened as they are thinned, each a little cheaper at the default ratio: two layers 3100 x 300 (400 / 300 / 2400), 1874.0 kg and 20.925 m3; three layers below the water 3850 x 300 (350 / 300 / 3200), 1842.8 kg and 22.550 m3. The rest are unchanged.

The section draws the boundaries behind the wall and writes each layer's gamma, phi and c'; the drawing's note asks for the layers and the soil's strength to be checked on site. The sheet's flag recommends a free-draining granular backfill where the soil is cohesive.

## Layers and cohesion under a slope, and the earthquake with layers (STR-064)

Engine 1.8.0 lifts the two limits engine 1.4.0 put on layers and cohesion (interpretation 212):
* **Under a slope** the layers run parallel to the backfill's surface: each layer's top is its depth below the surface at every vertical, so on the heel's plane the layers lie at the depths entered below that plane's surface. The water table stays level, z_w plus the rise below the surface there.
* A **cohesionless layer** takes Rankine's K_a for the slope on its vertical stress. A **cohesive layer** takes Rankine's pressure for a cohesive soil under a slope, as commonly published (Mazindrani and Ganjali), parallel to the slope: Mohr's active circle through the stress on a plane parallel to the slope, touching the envelope, its conjugate stress on the vertical plane. It reduces to Bell's on level ground and to Rankine's without cohesion, and its tension crack is as deep as on level ground.
* The **least pressure** of 5 y applies to the pressure parallel to the slope; the horizontal part is cos beta of it and the vertical part sin beta, as for one soil.
* The curved pressure is **integrated in closed form**, between its crossings with the least pressure found from a quadratic; the sheet lists it at the ends of the layers, the water table, the crossings and seven points along each curved part.
* The **soil over the heel** is summed by columns across the heel, each with its layers at their depths below its own surface and the water table at its own depth: exact by Simpson's rule between the points where a boundary meets the base's top or the water table. The counterfort wall's heel takes the same columns strip by strip.
* **In the earthquake**, layers of cohesionless soil each take Mononobe and Okabe's C_a on their own phi, and below the water table their own C_a' at lambda' with their own gamma_sat, on their effective stress; the static on each layer's K_a; the increments at H_v/2 and 2 H_v/3 as for one soil; the stem's increments summed over its layers; the passive pressure in front on C_p and C_p' of the deepest layer. beta + lambda must be less than each layer's phi, and beta + lambda' less than that of each layer below the water table; the refusal names the layer.
* **A cohesive soil in the earthquake** was refused in engine 1.8.0, Mononobe and Okabe's form having no cohesion; it is designed since engine 1.11.0 (STR-067, below).

A level backfill with layers or cohesion gives engine 1.7.0's results to the last value.

The defaults with layers or cohesion, level and under a slope (the layers' defaults: 19 kN/m3 and 33 degrees below 2 m; 20 and 36 below 3 m):

| | Two layers | Two layers, slope 10 | c' 5 | c' 5, slope 10 | c' 15, slope 15, no surcharge | Three, c' 8 in the middle, water at 2.5 m, slope 12 |
|---|---|---|---|---|---|---|
| Base (toe / stem / heel) | 3100 x 300 (400 / 300 / 2400) | 3350 x 350 (350 / 300 / 2700) | 2600 x 350 (300 / 300 / 2000) | 2800 x 400 (300 / 300 / 2200) | 2550 x 300 (350 / 300 / 1900) | 4200 x 350 (300 / 300 / 3600) |
| H_v (mm) | 4950 | 5426 | 5250 | 5638 | 5759 | 5465 |
| P_s, P_q (kN, parallel to the slope) | 67.68, 15.36 | 84.79, 17.52 | 68.91, 3.95 | 79.91, 7.69 | 82.92, 0 | 73.36, 13.91 |
| Tension crack with q, without (mm) | | | 407, 962 | 407, 962 | 2887, 2887 | |
| Factor against sliding | 1.406 | 1.409 | 1.419 | 1.418 | 1.402 | 1.411 |
| M_u at the stem's base (kN m) | 193.68 | 193.78 | 150.78 | 147.20 | 146.44 | 164.97 |
| Steel, concrete (one 10 m panel) | 1874.0 kg, 20.925 m3 | 2134.8 kg, 23.225 m3 | 1330.5 kg, 21.350 m3 | 1445.5 kg, 23.325 m3 | 1539.1 kg, 20.025 m3 | 2269.1 kg, 25.575 m3 |

By hand:
* Two layers under a slope of 10 degrees, the heel 2700 mm and its rise 476 mm, H_v = 5.426 m: K_a for the slope is 0.3495 in the first layer and 0.3074 in the second, and the first is 2 m deep on the heel's plane too. P_s = 0.3495 x 18 x 2^2 / 2 + 0.3074 (36 x 3.426 + 19 x 3.426^2 / 2) = 12.58 + 72.20 = 84.79 kN, parallel to the slope: 83.50 kN horizontal and 14.72 kN down on the heel. P_q = 10 (0.3495 x 2 + 0.3074 x 3.426) = 17.52 kN. The soil over the heel: the first layer a band 2 m deep, 18 x 2.7 x 2 = 97.20 kN, and the second the rest, 19 x 2.7 x (4.6 + 0.476 / 2 - 2) = 145.59 kN.
* c' 5 under a slope of 10 degrees: at a vertical stress of 50 kN/m2 the pressure is 11.31 kN/m2, against Bell's 10.89 on level ground. Without the surcharge it passes the floor 5 y at 4.80 m (on level ground not above 5.77 m) and reaches 29.26 kN/m2 at the plane's foot against the floor's 28.19; with the surcharge at 2.06 m (2.44 m level). The crack stays at 407 mm. The stem's moment is a little less than on level ground: the floor governs most of the stem, and its horizontal part is 5 y cos beta.

The defaults in the earthquake with layers (alpha_h 0.1 unless given):

| | One soil | Two layers | Two layers, slope 8, water 3 m down, a key, mu 0.6, alpha_h 0.06 |
|---|---|---|---|
| Base (toe / stem / heel) | 6000 x 500 (300 / 400 / 5300) | 5250 x 450 (300 / 350 / 4600) | 4850 x 450 (300 / 350 / 4200) |
| C_a (1 + alpha_v), each layer | 0.4184 | 0.4184, 0.3734 | 0.4028, 0.3564; C_a' 0.4539, 0.4023 |
| C_a (1 - alpha_v), each layer | 0.3748 | 0.3748, 0.3348 | 0.3756, 0.3324; C_a' 0.4278, 0.3792 |
| dP_s (1 + alpha_v), (1 - alpha_v) (kN) | 21.10, 10.28 | 17.91, 9.05 | 21.28, 14.92 |
| Inertia P_I (kN) | 56.38 | 47.41 | 27.96 |
| Factor against sliding, (1 + alpha_v), (1 - alpha_v) | 1.486, 1.401 | 1.493, 1.407 | 1.474, 1.405 |
| M_u at the stem's base (kN m) | 309.18 | 253.39 | 253.41 |
| Steel, concrete (one 10 m panel) | 4062.3 kg, 44.250 m3 | 3403.7 kg, 36.000 m3 | 3474.1 kg, 36.300 m3 |

By hand, the two layers in the (1 + alpha_v) case, without the surcharge's part: dP_s = (0.4184 - 0.3333) x 18 x 2^2 / 2 + (0.3734 - 0.2948)(36 x 2.95 + 19 x 2.95^2 / 2) = 3.06 + 14.85 = 17.91 kN at H_v / 2. The stronger second layer takes less of the increment than one soil of 30 degrees would, and founds the base 300 mm higher, so the base is 750 mm narrower.

With counterforts, retaining 6 m: two layers 4800 x 550 (4 x 300, 4-T25; 3127.5 kg, 51.296 m3); the same under a slope of 10 degrees 5200 x 550 (4 x 300, 4-T25; 3379.1 kg, 54.840 m3); c' 6 under a slope of 10 degrees with the water 3 m down 6900 x 450 (4 x 500, 6-T32; 4977.9 kg, 101.430 m3).

The sheet adds the slope and the layers' K_a for it, the inclined pressure's form where a layer is cohesive, and in the earthquake each layer's C_a and C_a' and the increments as sums; the section draws the boundaries parallel to the backfill, and the flag and the drawing's note say so.

## A thinner, wider base (STR-060)

The search takes the least base thickness at which everything passes, at the least width that keeps the wall stable, with the toe of the most even pressure. Where that width is set by overturning or the bearing pressure rather than by sliding (a high mu, a key, a tall wall, the earthquake), the toe of the most even pressure is long, and its bending and shear set the thickness. The bases came out far thicker than practice.

Engine 1.5.0 then walks down from that wall in 50 mm steps, widening the base as it thins (interpretation 205):
* At each thickness, it starts from the width found at the one above and adds 50 mm steps, up to a quarter wider than the first wall.
* It takes the first width at which a toe, tried in order of the most even pressure, gives a wall that is stable and whose bars pass.
* It stops at the first thickness with none.

Of the first wall and these, it takes the cheapest. A panel's cost is counted in cubic metres of concrete: the concrete plus the steel in tonnes times the ratio entered, "the cost of a tonne of steel in m3 of concrete" (default 10, a round market figure; enter your own rates' ratio). At 10, ordinary walls keep their base: the default, the passive pressure, the key, the water tables, the earthquake at the default and the sloping backfill without it. At 0 the least concrete is taken.

| | First wall | Taken | Steel, concrete (first) | Steel, concrete (taken) | Cost at 10 (first, taken) |
|---|---|---|---|---|---|
| Retaining 6 m, mu 0.7 | 4050 x 950 (toe 1300) | 4250 x 550 (toe 1000) | 3749.9 kg, 58.950 m3 | 3816.4 kg, 46.825 m3 | 96.449, 84.989 |
| The same at a ratio of 30 | 4050 x 950 | 4250 x 700 (toe 1050) | 3749.9 kg, 58.950 m3 | 3563.7 kg, 52.675 m3 | 171.447, 159.586 (at 30) |
| Retaining 7 m, mu 0.8 | 4600 x 1250 (toe 2100) | 5150 x 650 (toe 1200) | 4706.4 kg, 83.750 m3 | 5225.8 kg, 63.875 m3 | 130.814, 116.133 |
| Retaining 8 m, a key | 6150 x 1450 (toe 1900) | 6250 x 700 (toe 1300) | 6978.1 kg, 129.375 m3 | 7001.7 kg, 88.900 m3 | 199.156, 158.917 |
| The default at a ratio of 0 | 3500 x 350 (toe 300) | 3950 x 300 (toe 800) | 2152.5 kg, 25.725 m3 | 2321.4 kg, 25.463 m3 | 25.725, 25.463 (at 0) |
| The default at 10 | 3500 x 350 | 3500 x 350 | 2152.5 kg, 25.725 m3 | the same | 47.250 |

By hand, the 6 m wall: 46.825 + 10 x 3.8164 = 84.989 against 58.950 + 10 x 3.7499 = 96.449 m3 of concrete. The 550 mm base is 200 mm wider than the first, with its toe shortened from 1300 to 1000: the pressure under the toe is less even, but the shorter toe bends less, and the base is 400 mm thinner.

A thinner base nearly always needs more steel. In trials of ten ordinary walls, the thinnest base that passed at any width cost more at 10 than the first wall in every case but the tall high-friction ones. The walls that needed a much wider base (2 m and more) to thin by 50 mm cost much more in steel. The quarter bounds the walk there, and bounds the search's time. The sheet gives the first wall, its steel and concrete, and the two costs; the data carries them under "widened".

## The counterfort wall (STR-052)

Engine 1.6.0 adds a second type of wall: **counterforts** behind the stem, tying it to the heel (interpretations 207 to 210). The earth pressure, the stability, the pressure under the base, the toe, the shear key and the base's search are the cantilever wall's. What differs:

* **The panel** (interpretation 207). The fewest counterforts at the greatest spacing entered (default 3000 mm) or less, at even centres s, the panel's ends a = s / sqrt 6 beyond the end ones. The overhang's moment w a^2/2 then equals an interior support's w s^2/12, so every span is an interior one. A 10 m panel takes 4 counterforts at 2620 with ends of 1070; a 4 m panel 2 at 2200 with ends of 900.
* **The stability.** The counterforts' concrete replaces the soil they displace: each a triangle of the heel by the stem's height, bw / s of it per metre, at the concrete's weight less the soil's mean weight, a third of the heel from the stem.
* **The stem** (interpretation 208): uniform, a slab continuous over the counterforts, in three equal bands of its height. Each band is designed for its greatest pressure by Table 12 (-1/12 and -1/9 over the counterforts, 1/16 and 1/12 at mid-span; the earth and the water as dead load, the surcharge as imposed) and its shear by 0.6 w s (Table 13). Each band takes its own smallest bar: the earth face over the counterforts, the front face at mid-span. Within half a spacing of the base (the 45-degree lines of Cl. 24.5) the stem spans to the base, a cantilever with vertical bars on the earth face.
* **The heel** (interpretation 209): a slab spanning between the counterforts. Its load on each strip across the wall is the soil's, the surcharge's and its own weight and the thrust's vertical component (a sloping backfill) down, less the pressure under it and the uplift up, in both cases. The greatest down and up are designed by the dead load's coefficients. Its bars along the wall lie inside those across, top and bottom. The bars across the base carry only the toe's cantilever and the least steel.
* **The counterforts** (interpretation 210): T-beams cantilevered from the base, the stem their flange (b_f by Cl. 23.1.2(a), l_0 the height, at most a spacing), for the pressure on a spacing over the stem's height. The depth is square to the sloping back edge. Their bars lie in one layer along it, bent down at the heel's end and along the bottom. The shear is reduced for the depth growing with the moment, V_u - (M_u / d) tan theta (Cl. 40.1.1). Horizontal ties carry the stem's reaction plus the shear reinforcement, band by band; vertical ties hold the heel's net load down. The thickness is the least from that entered (default 300 mm) at which the bars fit, the shear passes and the ties are practical.
* **The earthquake** was refused with counterforts in engine 1.6.0; engine 1.10.0 designs it (STR-066, below). A battered stem (its base thicker than its top) is refused, and so is a panel shorter than 2500 mm.

The worked example, the defaults with counterforts and 6000 mm of earth retained (h = 6700 mm), by hand:

| Item | Value |
|---|---|
| Panel | 4 counterforts at s = 2620, ends a = 1070 (2620 / sqrt 6 = 1069.6) |
| Base | 5350 x 550, toe 1400, stem 250, heel 3700 (widened from 4750 x 850, interpretation 205) |
| Band 3, at z = 6.7 m | p_d = 18 x 6.7 / 3 = 40.2 kN/m2, p_q = 10 / 3 = 3.33; M_s = 1.5 (40.2 x 2.62^2 / 12 + 3.33 x 2.62^2 / 9) = 38.31 kN m; V = 1.5 x 43.53 x 0.6 x 2.62 = 102.65 kN |
| Stem, horizontal | T10 @ 300 / T10 @ 190 / T20 @ 300 (earth face, top to bottom) |
| Stem's bottom | a_v = 0.5 x 2620 = 1310: M_u = 49.29 kN m, T12 @ 130 on the earth face |
| Counterfort | M_u = 1.5 x 2.62 x (18 x 6.7^3 / 18 + 10 x 6.7^2 / 6) = 1476.0 kN m; V_u = 617.0 kN, net 376.1 kN; theta = 28.9 degrees, D = 3458, b_f = 2620; 3-T32; ties T8 @ 190 / 150 / 120, vertical T8 @ 150 |
| Heel | w_down = 87.37 kN/m2; T10 @ 230 along, top and bottom |
| Take-off | 3374.1 kg of steel, 61.049 m3 of concrete, 254.54 m2 of formwork |

Against the cantilever wall of the same height, at the default ratio of 10 (interpretation 205):

| Retained | Cantilever: base, steel, concrete | Counterfort: base, counterforts, steel, concrete | Cost at 10 (cantilever, counterfort) |
|---|---|---|---|
| 4 m | 3500 x 350; 2152.5 kg, 25.725 m3 | 4050 x 400; 4 x 300, 4-T25; 1836.1 kg, 34.048 m3 | 47.250, 52.409 |
| 6 m | 4850 x 500; 4617.3 kg, 47.875 m3 | 5350 x 550; 4 x 300, 3-T32; 3374.1 kg, 61.049 m3 | 94.048, 94.790 |
| 8 m | 6550 x 650; 7193.2 kg, 85.575 m3 | 6500 x 750; 4 x 350, 4-T32; 5951.6 kg, 101.323 m3 | 157.507, 160.839 |

The counterforts save a quarter of the steel at 6 m, but they add concrete and more than half again the formwork (254.54 against 154.64 m2 at 6 m). At a ratio of 10, the two types of wall cost about the same from 6 m up. A designer whose steel costs more, or whose wall is taller, will find the counterforts cheaper. The engine designs whichever is chosen; it does not choose between them.

## The counterfort wall in the earthquake (STR-066)

Engine 1.10.0 designs the counterfort wall in the earthquake (interpretation 239). The pressures and the inertia are the cantilever wall's (interpretations 201 to 203, 211, 212); what the counterforts change:

* **The stability.** The counterforts' weight, their concrete less the soil it displaces, is times (1 +- alpha_v) in each case, and their inertia, alpha_h times it, acts at their centroid, a third of the stem's height above the base.
* **The stem's bands.** Each of the earthquake's cases on its own: the soil's increment spread evenly over the stem's height (cos beta dP_s / h) and the stem's inertia (alpha_h gamma_c t) added to the earth's pressure as dead load, the surcharge's increment a triangle from 2 cos beta dP_q / h at the top added to the surcharge's as imposed. Each band takes the case whose support moment is greatest, by Table 12's coefficients; the sheet names it.
* **The stem's bottom**, half a spacing a cantilever from the base, with the earthquake's pressure on that height.
* **The counterforts** take the stem's moment and shear at the base on a spacing, the increments at h/2 and 2h/3 and the stem's inertia included, and their own inertia: F_e = alpha_h gamma_c b_w heel h / 2 at h/3. M_u = 1.5 (s M(h) + F_e h/3), V_u = 1.5 (s V(h) + F_e).
* **The heel and the toe** in all six cases, the weights times (1 +- alpha_v), each with its own pressure under the base and its thrust's vertical part.
* **The base's size.** The base is sized with the counterforts' thickness entered. Where the counterforts the members need are thicker and the wall is not stable with them (their inertia outweighing their weight), it is sized again with their thickness, until it is stable.
* At the factor of 1.5 for the dead load with the earthquake (Table 18), the static factor.

The defaults with counterforts, 6000 mm retained, alpha_h 0.1 and alpha_v 0.0667 (blank: two-thirds), by hand:

| Item | Value |
|---|---|
| Base | 8350 x 550, toe 1050, stem 250, heel 7050 (the static wall: 5350 x 550) |
| Increments on the stem, case +alpha_v | C_a = 0.4184, dK = 0.0851; dP_s = 0.0851 x 18 x 6.7^2 / 2 = 34.37 kN/m, dP_q = 0.0851 x 10 x 6.7 = 5.70 kN/m; p_e = 34.37 / 6.7 + 0.1 x 25 x 0.25 = 5.755 kN/m2 |
| Band 3, at z = 6.7 m | p_d = 40.2 + 5.755 = 45.955 kN/m2, p_q = 3.33 (the surcharge's triangle nought at the base); M_s = 1.5 (45.955 x 2.62^2 / 12 + 3.33 x 2.62^2 / 9) = 43.24 kN m |
| Bands | T10 @ 240 / T16 @ 300 / T25 @ 300 on the earth face (the static: T10 @ 300 / T10 @ 190 / T20 @ 300), each governed by the case with +alpha_v |
| Stem's bottom | M_u = 56.98 kN m, T12 @ 100 |
| Counterforts | 4 x 550 at 2620, 7-T32: M_u = 2192.5 kN m, V_u = 839.7 kN, of which their own inertia F_e = 0.1 x 25 x 0.55 x 7.05 x 6.7 / 2 = 32.47 kN at 6.7 / 3 (72.53 kN m) |
| Heel | w_down = 88.82 kN/m2, w_up = 35.22 kN/m2 over the six cases |
| Stability | the least sliding factor 1.418 (case +alpha_v) |
| Take-off | 6170.1 kg of steel, 114.634 m3 of concrete (the static wall: 3374.1 kg, 61.049 m3) |

The earthquake widens the base by more than half and nearly doubles the counterforts' thickness. A static wall's base entered (5350 x 550) fails sliding and the bearing pressure in the earthquake, and the heel's and the toe's shear. At 8 m and the default spacing of 3000 (2620 in a 10 m panel), no counterfort up to 1 m thick carries the pressure with its bars in one layer, and the engine stops, asking for a smaller spacing.

## A cohesive soil in the earthquake (STR-067)

Engine 1.11.0 designs a cohesive soil, one or in layers, level or under a slope, drained or with a water table, cantilever or counterfort, in the earthquake (interpretation 241); engine 1.10.0 refused it. In a trial wedge the cohesion's share of the thrust, c' L cos phi / cos(rho - phi - beta), holds neither alpha_h nor alpha_v, so the earthquake raises the static pressure with cohesion as it raises a cohesionless soil's of the same phi:

* **The pressure.** p_a,e = p_a + (C - K_a)(sigma'_v + q), p_a the static pressure (Bell's, or Mazindrani and Ganjali's under a slope) before its limits, C the layer's C_a, or C_a' below the water table. On a level backfill that is C_a (sigma'_v + q) - 2 c' sqrt(K_a): the weight's part at Mononobe and Okabe's worst wedge and the cohesion's at its own, which bounds the single worst wedge from above (by under 1 % at c' 10 kN/m2 and alpha_h 0.1 in the trials made, about 10 % at c' 20 and alpha_h 0.2).
* **The tension crack.** Nought above its own crack, shallower than the static one; the sheet gives it in each case.
* **The least pressure** 5 y in a cohesive layer is raised in the ratio C / K_a, as the pressure is; kept at 5 y, a soil held at the floor would take no increment at all.
* **Integration** exact as before: the linear pieces and their crossings in closed form; under a slope the term (C - K_a) s folded into the curved pressure's closed forms.
* **The increments.** The soil's earthquake thrust is the integral without the surcharge, the surcharge's that with it less that without; the increments over the static act at H_v/2 and 2 H_v/3; the stem's, and the counterforts', through the same increments.
* A cohesionless soil is designed as before, to the last value.

The defaults with c' = 5 kN/m2 in the earthquake, alpha_h 0.1 and alpha_v 0.0667, by hand:

| Item | Value |
|---|---|
| Base | 4550 x 450, toe 300, stem 350, heel 3900 (the static cohesive wall: 2600 x 350; the cohesionless wall in the earthquake: 6000 x 500) |
| Static, H_v = 5.25 m | Bell's 6 y - 5.77 is below the floor 5 y down to 5.77 m, so the floor throughout: P_s = 5 x 5.25^2 / 2 = 68.91 kN/m; with q, 6 y - 2.44 crosses 5 y at 2.44 m: P_q = 72.85 - 68.91 = 3.95 kN/m |
| Case +alpha_v | C_a = 0.4184: p = 7.531 y - 5.77 against the floor 6.276 y (5 C_a / K_a), crossing at 4.600 m: E_s = 66.39 + 20.37 = 86.76 kN/m, dP_s = 17.85 kN/m; with q, 7.531 y - 1.59 crossing at 1.266 m: E = 96.45 kN/m, dP_q = 96.45 - 86.76 - 3.95 = 5.75 kN/m |
| Tension crack, +alpha_v | (2 x 5 x 0.5774 / 0.4184 - 10) / 18 = 0.211 m with the surcharge, 0.767 m without (the static: 0.407 m) |
| Case -alpha_v | C_a = 0.3748: dP_s = 8.57, dP_q = 2.73 kN/m; the crack 0.300 m |
| Stability | the least sliding factor 1.401 (case -alpha_v) |
| Take-off | 2802.1 kg of steel, 33.675 m3 of concrete (the static: 1330.5 kg, 21.350 m3) |

The cohesion saves a quarter of the base's width against the cohesionless soil in the earthquake, but the earthquake still widens the cohesive wall by three-quarters. A strongly cohesive soil held at the least pressure throughout takes (5 C_a / K_a - 5) H_v^2 / 2 and nothing from the surcharge.

## How it is built

* `structural/domain/retaining_wall.py`:
  * `RetainingWallInput`; `ka_rankine`, `rankine_depth`; `Geometry` (the section, mm);
  * `stem_moment`, `stem_shear`;
  * `_statics` (the loads and thrusts, one place for both paths); `stability` and `Stability`; `Pressure` and `integrate` (the pressure line, within or beyond the middle third);
  * `stable`; `quick`, the same verdict without the dataclasses, for the search's inner loop; `size_base`;
  * `stem_trial`, `curtail`, `with_curtail`, `select_stem`;
  * `heel_toe`, `toe_shear`, `layer_trial`, `select_layer`, `stem_anchorage`;
  * `kp_rankine`, `passive` (the passive thrust counted, by the option); `key_depth`, `key_actions`, `Key`, `key_trial`, `select_key` (STR-053);
  * `water_depth`, `submerged`, `overburden` (the effective stress's integrals over the dry and wet pieces), `heads`, `front_water`, `_water_actions` (the water's thrust and the uplift) (STR-054);
  * `quake_alpha_v`, `quake_lambda`, `ca_quake`, `cp_quake` (cached), `quake_dk`, `_stem_quake`, `signs`, `bearing_of`, `key_coefficient`, `Statics` and the earthquake's cases in `Stability.quakes` (STR-061);
  * `quake_wet_ratio`, `quake_lambda_wet`, `ca_wet`, `cp_wet`, `quake_coefficients`, `stem_increments`, `soil_over_heel`, and `ca_w` and `cp_w` on `Statics` and `Stability` (STR-063);
  * `Soil`, `soils`, `profiled`, `founding_soil`, `_pieces`, `_clipped`, `active_at`, `earth` (the diagram's integrals, exact), `tension_crack`, `pressure_points`, `soil_weight` (STR-062);
  * `active_sloping`, `curved`, `floor_parts`, `curved_integrals`, `column`, `soil_columns`, `cp_dry`, `layer_increments`, and `ca_layers` on `Statics` and `Stability` (STR-064);
  * `toe_at`, `complete`, `take_off`, `trial_key_depth`, `passing_toe`, `wall_cost`, `thinner` and `Design.widened` (STR-060);
  * `quake_raise`, the earthquake's case in `earth` and `tension_crack`, the raise k and the floor fl in `floor_parts` and `curved_integrals`, and the cohesive route in `layer_increments` (STR-067);
  * `search` (the base's thickness), `design_retaining_wall`, `meshes_of`, `reinforcement_of`, `_charts`.
  It reuses `app/engineering` for flexure, Table 19, the factor k, development lengths and bend radii, and `spacing_for` from the slab.
* `structural/domain/retaining_wall_counterfort.py` (STR-052): `Panel` and `panel`; `band_actions`, `Band`, `band_trial`; `vertical_actions`, `Vertical`, `vertical_trial`; `CfStem`, `stem_trial`, `select_stem`; `HeelLoad`, `heel_loads`, `Along`, `along_trial`, `Heel`, `heel_actions`, `select_heel`; `Tie`, `tie_spacing`, `Rib`, `net_shear`, `rib_trial`, `rib_at`, `select_rib`, `vertical_ties`; `Parts` (`Design.cf`), `ends`, `complete`, `dimension_steps`, `finish`, `reinforcement_of` and `_stem_chart`; in the earthquake (STR-066) `increments`, `quake_pressure`, `pressures`, `static_moment`, `rib_inertia` and `heel_cases`. `retaining_wall.with_ribs` sizes the base again with thicker counterforts. `retaining_wall.py` keeps the input, the counterforts' weight (`counterfort_weight`) in `_statics`, and the branches in `select_stem`, `complete` and `take_off`.
* `structural/domain/retaining_wall_detailing.py`: the bar schedule, the quantities (with `earthwork` from the footings) and the two drawings; `key_legs`, `key_along_count` and `_key` for the shear key; `_water` for the water table.
* `_layers` in the detailing draws the layers' boundaries, parallel to a sloping backfill, and their properties. `counterfort_bar_schedule`, `counterfort_quantities` and `counterfort_drawing` (a section through a counterfort and the plan of a panel) serve the counterfort wall.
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
  * The key's least depth by solving K_p gamma (D_f a + a^2/2) = (1.4 P_H - R_friction) / 0.9 for a (the engine searches in 50 mm steps), by bisection on the thrust where the soil in front is wet; its moment and shear by Simpson's rule; its bars as the others'; a key 50 mm narrower fails with every bar, and a smaller bar fails; its schedule and take-off.
  * (STR-054) The effective pressure and the water's by Simpson's rule in two pieces split at the water table, on the stem, the heel's plane and the soil in front; the soil over the heel as a dry and a wet polygon by the shoelace formula; the uplift and its moment by Simpson's rule on its diagram, and in the heel's and toe's strips; a water table below the base gives the drained wall to the last value.
  * (STR-061) C_a and C_p by the trial wedge: the thrust from the wedge's force polygon with the pseudo-static forces, maximised (active) or minimised (passive) over the failure plane's angle by a scan and golden sections, which agree with Mononobe and Okabe's closed forms to 1e-15; the inertia's moment from the centroids of the concrete's and the soil's outlines by the shoelace formula; the increments as the total thrust less the static by Simpson's rule; the stem's increments and inertia by Simpson's rule; each case's statics, pressure, heel and toe strips; the key's depth on each case's coefficient; the base searched again over every case.
  * (STR-063) C_a' and C_p' by the trial wedge of submerged soil, its buoyant weight (1 +- alpha_v) gamma' A down and the inertia of its saturated weight alpha_h gamma_sat A, normalised by gamma'; the thrusts by Simpson's rule in pieces split at the water table with the coefficient switching there; the soil over the heel's inertia from the dry and the wet polygons' centroids at their own weights; each case's increments on the stem by Simpson's rule and the larger moment and shear of the two; the passive thrust in front split at the water there; lambda' written out.
  * (STR-060) The walk written apart: from the first wall (verified as the least thickness at its least width, by hand), down in 50 mm steps, the toes ranked by the hand's pressure and each tried by the hand's statics, base actions and bars; the cost of each wall on the walk from the engine's take-off with that base entered (the take-off itself checked by hand in the entered cases); no wall on it cheaper than the engine's, and the engine's own on it. The base's actions are now integrated by Simpson's rule in pieces split at the kink of a base partly lifted (exact, as the loads are linear), not by 2000 strips, and the thrusts are cached per soil and height.
  * (STR-062) The vertical stress by summing each layer above, wet and dry; Bell's pressure, its crossings with nought and the floor found by scanning and bisection; Simpson's rule between the boundaries, the water table and the crossings (the engine: the crossings and the trapezoids in closed form); the soil over the heel by Simpson's rule on its unit weight; the tension crack's depth by bisection; every point of the engine's listed diagram against the hand's pressure; the soil in front the deepest layer.

  * (STR-064) A cohesive layer's pressure under a slope from Mohr's circle through the stress on a plane parallel to the slope, touching the envelope, the conjugate stress along the chord (the engine: Mazindrani and Ganjali's closed form, integrated in closed form); its crossings with the floor by scanning and bisection, Simpson's rule between them; the soil over the heel as each layer's band parallel to the surface, cut by the level water table, by clipping the polygon (Sutherland and Hodgman) and the shoelace formula (the engine: columns); the heel's strips with the column at each point; each layer's C_a and C_a' by its own trial wedges, the thrusts and the stem's increments by Simpson's rule per layer; C_p of the deepest layer. The counterfort's check takes the inclined pressure's horizontal part on the stem's bands and the column at each strip of the heel, and a tie's length at the band's exact middle.

  * (STR-067) A cohesive layer's pressure in the earthquake: on a level backfill C (sigma'_v + q) less the cohesion's share of a trial wedge, its least over the failure plane found by a scan and golden sections (it holds no seismic coefficient), with C from the layer's own trial wedges; under a slope Mohr's pressure raised by (C - K_a) on the stress; the least pressure 5 z C / K_a; its crossings by scanning and bisection and Simpson's rule between them (the engine: closed forms); the thrusts with and without the surcharge, and the stem's, less the static; the earthquake's tension crack by bisection, in each case with the surcharge and without.

  The results:
  * 264 results of the worked example agree.
  * 28454 values of 99 other walls agree, seven of them failing as expected. Twelve choose the passive pressure or a key; ten have a water table (STR-054): to the top, 2 m down, below the ground in front, below the base, with a sloping backfill, heavy saturated soil, the passive pressure in front, a key, a key in wet soil, and a tall Fe 500 wall. Nine take the earthquake (STR-061): the default, with the bearing pressure increased, with a key, the passive pressure with alpha_v nought, a sloping backfill, alpha_v entered on a strong soil, a short wall without a surcharge, a Fe 500 wall with a key, and the static wall's base entered (failing sliding, the middle third and the bearing pressure in the earthquake). Four test the base's search (STR-060): the 6 m high-friction wall at 10 and at 30, the default at 0, and a key at 0. The high-friction key case now uses mu 0.7 (at 0.8 the widened base needs no key). Thirteen have layers or cohesion (STR-062): c' 5; c' 15, the floor throughout; c' 3 without a surcharge; c' 4 under a heavy surcharge with the passive pressure; c' 6 with a water table; two layers; a weak deep layer; two layers with the passive pressure; a cohesive deep layer with water to the top; three layers with a cohesive middle and a water table; three layers with a key; a cohesive top layer on a tall Fe 500 wall; and three weak layers on the drained wall's base, failing sliding, the middle third and the bearing pressure. Nine take the earthquake with a water table (STR-063): below the ground in front, 2 m down with a key at mu 0.6, below the base, in front of the base with the passive pressure, a tall Fe 500 wall with a key, a sloping backfill, a strong soil, alpha_v nought with a key in wet soil, and the drained wall's base entered (failing sliding). Nine take layers under a slope or the earthquake with layers (STR-064): two layers under a slope; a cohesive soil under a slope; a steeper slope with c' 15 and no surcharge; three layers with a cohesive middle and a water table under a slope; two layers cohesive on top under a slope with a key; the earthquake with two layers; with two layers under a slope, a water table and a key; with three layers, the water in front and the passive pressure; and with a weak deep layer and alpha_v nought. Nine take a cohesive soil in the earthquake (STR-067): c' 5; c' 15, the least pressure throughout; c' 4 without a surcharge and alpha_v nought; c' 4 under a heavy surcharge with a key (at 40 kN/m2 the heel's T25 at 100 lands within 0.03 % of its steel, where the engine's 4.6 for 4 / 0.87 (interpretation 2) and the hand's exact equation part, so the case takes 35); c' 6 with a water table 2 m down; c' 5 under a slope; c' 12 under a steep slope without a surcharge with the passive pressure; two layers cohesive on top; and three layers under a slope with a cohesive middle and a water table.
  * 5 stop states, one of them the uplift under a long toe more than the wall's weight, and one the earthquake with water up to the top, which no base up to 15 m resists.
  * 37 faulty engines are caught: a level backfill's K_a on a slope, the whole dead load resisting, the pressure under the base left out of the heel and the toe, the stem's shear without k; (STR-053) K_a in place of K_p in front, the key's pressure taken from nought at the base's underside, and a factor of 1.3 against sliding; (STR-054) the water's pressure and the uplift left out, gamma_sat in place of gamma' below the water table, the uplift uniform at the heel's head, and the soil in front dry below the water table; and (STR-061) Rankine's K_a in the earthquake, the static K_p in front, the stem without the earthquake, only the (1 + alpha_v) case checked, and the key loaded by the static K_p; and (STR-062) no least pressure in a cohesive layer, the tension crack's negative pressure counted, the top layer's soil throughout, the top layer taken as the soil in front, and the soil over the heel at the top layer's weight; and (STR-060) the base never widened, no width beyond the first, the steel left out of the cost, and only the toe of the most even pressure tried; and (STR-063) the dry inclination below the water table, the soil over the heel's inertia at its mid-height, and the dry C_p below the water in front; and (STR-064) Bell's level pressure for a cohesive soil under a slope, its curved pressure by the midpoint rule, the water table parallel to the slope over the heel, the top layer's C_a for every layer in the earthquake, and the top layer's C_p in front; and (STR-067) no earthquake's increment with cohesion, the least pressure not raised in the earthquake, the dry C_a below the water table with cohesion, and the earthquake's raise left out of the curved pressure. The fault of the soil over the heel at the top layer's weight now falls on the columns.

  The engine's closed form for the steel takes 4.6 for 4 / 0.87, so the steel areas agree within 0.1 percent.
* Hand check `tests/handcheck/check_counterfort_wall.py` (STR-052), by its own routes, reusing the cantilever wall's hand check for the earth pressure, the toe and the key:
  * the panel by trying n = 2, 3, ... until the spacing fits; the counterforts' weight from the triangle's outline by the shoelace formula, each case's statics, resistance and factors of safety recomputed with it;
  * each band's actions by scanning 61 points of its height (and the points where the pressure's pieces change) for the greatest pressure, with Table 12 and Table 13 written out; its moments and shears by Simpson's rule on the pressure; each band's bar chosen again;
  * the stem's bottom from the pressure over half a spacing by Simpson's rule;
  * the heel's load on 41 strips across it and the kink of a base partly lifted, the thrust's vertical component spread; the flanged section by bisection on the neutral axis for the moment of the web's and the flange's forces (Annex G-2.2.2); the counterfort's depth by the cross product of its edges;
  * the ties by band, the vertical ties, the bars' development, every check's verdict, the schedule's counts and cutting lengths, the quantities;
  * the search: the engine's wall passes by hand; a base 50 mm thinner fails at its least width, and a base 50 mm narrower for every toe; where the base widened, the least thickness's base and the walk down from it by hand; a stem and a counterfort 50 mm thinner fail; a smaller bar fails in each band, the vertical bars, the counterfort, its ties and the base's bars.

  The results: 325 results of the 6 m wall agree; 12838 values of 34 other walls (in the earthquake with a cohesive soil (STR-067): c' 8; two layers cohesive on top with a key; and a cohesive soil under a slope with a water table; two layers under a slope and a cohesive soil under a slope with a water table (STR-064); 4 m and 8 m, a short panel with two counterforts, counterforts far apart and close and thick, a water table, a sloping backfill, two layers with cohesion, a key, the passive pressure, Fe 500 with M30, Fe 250, the stem's bar fixed, the stem entered, the base entered, and a base entered too narrow failing sliding, the middle third, the bearing pressure and the heel's shear; and in the earthquake (STR-066) the defaults, 4 m, a key, the passive pressure with alpha_v nought and the bearing pressure up a quarter, a sloping backfill, two layers, water below the base with a key, strong shaking on a strong soil, close counterforts in Fe 500 and M30, 5 m with strong shaking and a key whose base is sized again with thicker counterforts, and the static wall's base entered failing sliding, bearing and the heel's and toe's shear); 3 stop states (a stem too thin; a soil too weak for any base up to 15 m; 8 m in the earthquake, no counterfort up to 1 m thick); 16 faulty engines caught (the panel's ends at 0.3 s, Table 13's 0.5 for the shear, two bands, the stem's bottom a cantilever over a whole spacing, the flange as the web alone, the shear not reduced for the varying depth, the counterforts' weight left out, the slabs' shear without k, Fe 500's full strength in the ties, ties of 10 and 12 only, the counterforts' bars of T32 only; the earthquake left out of the stem's bands and bottom, the counterforts' own inertia left out, the heel in the static cases only, the base never sized again with the counterforts' thickness; and (STR-067) no earthquake's increment with cohesion).
  * (STR-066) in the earthquake, by its own routes: the counterforts' net weight times (1 +- alpha_v) and their inertia at their triangle's centroid (the shoelace formula) added to each case's statics, its resistance, factors and pressures recomputed; each case's increments on the stem from the cantilever check's trial wedges, the bands scanned over 61 levels in every case; the stem's bottom and the counterfort by Simpson's rule over each case's pressure; the counterfort's own inertia from its triangle's area and centroid; the heel over the six cases; the base sized again with the counterforts' thickness written apart.
* Unit tests `tests/unit/test_retaining_wall.py` (73):
  * the worked example; Rankine's K_a and least depth;
  * the pressure within and beyond the middle third; the stability cases; the sloping backfill;
  * the least base with the most even pressure, and the quick verdict equal to `stable`;
  * the curtailment (the theoretical point, a cut raised for shear, every bar to the top on a low wall); the heel and toe actions;
  * entered sizes; validation and stops; the outputs;
  * a sweep of 48 walls;
  * (STR-053) the passive pressure in front; the least key at the least base; the key's design by hand; a key entered, too shallow and not needed; the key's schedule, take-off and drawing; a sweep of 24 walls with the passive pressure or a key.
  * (STR-054) water to the top by closed forms; the effective stress below the table, and a table below the base changing nothing; the water in front and the passive pressure on gamma'; the uplift in the heel and the toe; validation and the uplift's stop; the outputs and the drawing; a sweep of 32 walls with a water table.
  * (STR-061) Mononobe and Okabe's coefficients reducing to Rankine's and against a scanned trial wedge; the earthquake's cases by hand, and a base 50 mm narrower failing for every toe; the stem's moment and shear in closed form and by Simpson's rule, and the cut-off; the heel and the toe in the (1 - alpha_v) case by strips; validation; the outputs, the sheet's sections, the key's load on C_p, the drawing's note and the chart; a sweep of 16 walls.
  * (STR-063) the new limit beta + lambda' < phi (layers, the counterfort wall and a cohesive layer accepted since STR-064, STR-066 and STR-067); water to the top by closed forms (lambda', C_a', the increments on gamma', the horizontal force with the hydrostatic water, the soil's inertia on gamma_sat, the stem's increments); the water 2 m down (the increments split at the water table, the soil over the heel's weighted centroid, the key's coefficient, the sheet's steps and the flag); the water below the base giving the drained wall to the last value; the passive pressure split at the water in front; a sweep of 12 walls.
  * (STR-060) the 6 m high-friction wall (the first wall re-entered gives its steel and concrete, the taken wall re-entered is the same wall, the sheet's steps); the ratio at 30 and 0, ordinary walls unchanged, its bounds; bases entered never widened; the walk by its parts, never narrower as it thins; a sweep of 24 walls.
  * (STR-052) the panel's layout for four lengths and spacings; validation and the thin stem's stop; the 6 m counterfort wall by hand (each band, the stem's bottom, the counterfort, the net shear, the ties, the heel); the counterforts' weight in the stability; the outputs (the schedule's marks, counts and lengths, the quantities, the two views, the charts, the sheet's sections); a key, a water table, two layers and a sloping backfill (the thrust's vertical component on the heel); a sweep of 16 walls.
  * (STR-062) two equal layers giving the one soil's design to the last value; a cohesive soil by hand (the crack, the floor, the surcharge's triangle, the stem); two layers by hand (the depth and K_p by the deeper, the thrusts, the diagram, the moment, the soil's weight); the pieces and the effective stress of three layers below a water table; validation; the outputs, the sheet, the drawing's boundaries and labels, and the note; a sweep of 20 walls with the stem's moment by trapezoids on the listed diagram.
  * (STR-064) the inclined pressure reducing to Bell's and Rankine's and against Mohr's circle found by bisection, nought at the level crack's stress whatever the slope; the closed-form integrals against Simpson's rule and the crossings with the floor; two layers under a slope by closed form (the thrust, its vertical part, each layer's K_a, the soil over the heel, the flag and the note); the columns against the polygons by clipping; a cohesive soil under a slope (the crack, every listed pressure, the sheet's form and the flag); the earthquake with two layers by hand (each layer's C_a, dP_s, dK, the sheet's steps); the validation per layer; a sweep of 42 walls; a counterfort wall with layers under a slope.
  * (STR-066) the 6 m counterfort wall in the earthquake by closed forms (C_a by Mononobe and Okabe, the increments, each band at its foot with the case that governs, the stem's bottom, the counterfort with its own inertia, the counterforts' inertia in the stability, the heel's six cases, the toe's six moments); its outputs (the sheet's steps, the checks in the earthquake, the flag, the drawing's note, the chart's note, the static wall unchanged); a sweep of 16 walls in the earthquake, two heights, two seismic coefficients, friction or a key, drained or with a water table 1 m below the ground in front; the 8 m wall's stop.
  * (STR-067) a level cohesive soil in the earthquake by closed form (the static and the earthquake's thrusts with the floor's crossing, the increments in both cases, the crack, the sheet's steps and the flag); a strongly cohesive soil at the least pressure throughout; slight cohesion meeting the cohesionless soil's increments where the floor does not govern; the curved pressure's closed forms with the raise and the floor against Simpson's rule; acceptance in the validation; a sweep of 15 walls (three cohesions, level, sloping, wet, layered and counterfort), more cohesion never a wider base.
* API test `test_retaining_wall_goes_through_the_same_life_cycle`:
  * the schema and defaults; a calculation;
  * a slope not less than phi refused (422);
  * the shared life cycle: saving, revision, workbook, DXF;
  * the resistance to sliding's labels, the key's depth shown only with a key, and a wall with a key (its key result, section and U-bars);
  * (STR-054) the water's depth and saturated weight shown only with a water table, a wall with the table 2 m down, and a saturated weight below the soil's refused (422).
  * (STR-061) the earthquake's group, its coefficients and the bearing increase shown only with it, IS 1893 in the code basis, a seismic wall ("6000 x 500", the section "6. Earthquake", the sliding factor 1.40), and (STR-063) the earthquake with a water table designed ("7450 x 500", C_a' 0.490549) and a slope too steep for the submerged soil refused (422).
  * (STR-060) the ratio's field in the Size group; the 6 m high-friction wall "4250 x 550", widened from 4050 x 950.
  * (STR-062) the layers' fields shown by their number, the saturated weights only with a water table too; two layers ("3000 x 350") and a cohesive soil ("2600 x 350", the crack 406.695 mm); (STR-064) a cohesive soil on a slope designed ("2800 x 400", the same crack); (STR-067) a cohesive soil in the earthquake designed ("4550 x 450", the cracks [211.052, 766.607] and [300.311, 855.866] mm) in place of its refusal, and interpretation 241 in the limitations.
* API test `test_counterfort_wall_goes_through_the_same_life_cycle` (STR-052): the type of wall's labels, the counterforts' fields shown only with counterforts, the 6 m wall (its key result "4 x 300 at 2620, 3-T32", the two views, the section "8. Counterforts"), the counterfort wall in the earthquake designed (STR-066: 56 checks, "4 x 550 at 2620, 7-T32"), a battered stem refused (422), and a design revised from a cantilever to a counterfort wall through the shared life cycle (its schedule in the workbook, the DXF's layers).
* The browser walkthrough opens a new retaining wall and checks the key result "3500 x 350". It then enters a backfill sloping at 15 degrees, sees "4300 x 450", returns to a level backfill; chooses a water table (to the top, "9200 x 450"), lowers it to 2 m ("5850 x 450") and 4.5 m ("3850 x 350"), chooses the earthquake with it ("7450 x 500", STR-063) and none again, drains it again; chooses the earthquake ("6000 x 500" and the section "6. Earthquake"), returns to none; chooses two layers ("3100 x 300"), slopes them at 10 degrees ("3350 x 350", STR-064) and levels them, chooses the earthquake with them ("5250 x 450") and none again, and one layer again; enters a cohesion of 5 ("2600 x 350"), slopes it at 10 degrees ("2800 x 400") and levels it, and nought again; enters mu 0.7 and 6 m ("4250 x 550") and back; chooses counterforts ("4 x 300 at 2620, 4-T25"), 6 m ("4 x 300 at 2620, 3-T32", the section "8. Counterforts", a screenshot) and the cantilever again, and saves the wall's exports.

## Limits

* A cantilever wall with a vertical earth face, or a counterfort wall (interpretations 207 to 210): its stem uniform, in three bands each designed for its greatest pressure by Table 12; the stem's bottom half a spacing a cantilever from the base; the heel by the dead load's coefficients; each counterfort a T-beam with its bars in one layer; in the earthquake the stem's increments spread as on a cantilever stem and the counterforts' own inertia (interpretation 239), the counterforts up to 1 m thick. Buttresses are not covered.
* Rankine's pressure, drained or with a level water table (interpretations 199, 200): the pressures hydrostatic, no flow through the soil; the water in front not above the ground there and its pressure on the toe left out; the uplift linear between the heads, and under a key the base taken as flat. 
* Layered or cohesive soils (interpretations 204, 212): up to three layers parallel to the backfill's surface, the water table level; in the earthquake a cohesive layer's static pressure raised by (C - K_a)(sigma'_v + q) and its least pressure by C / K_a, the cohesion's share unchanged, on the safe side of the single worst wedge (interpretation 241); the upper layers end at or above the ground in front; the pressure nought above a dry tension crack and not less than 5 kN/m3 of equivalent fluid in a cohesive layer; the soil in front without its cohesion.
* The earthquake by the pseudo-static method (interpretations 201 to 203): alpha_h entered, not derived from the zone; the wall rigid and the soil's amplification not taken; full factors of safety, the thrust and the inertia combined in full, and the middle third kept.
* With a water table in the earthquake (interpretation 211), the soil's water moves with it: no hydrodynamic pressure of free water (a free-draining gravel backfill below the water table is not designed), the water's pressure and the uplift hydrostatic, the wall's friction delta = beta below the water too, beta + lambda' less than phi. Liquefaction is not checked.
* The passive pressure is Rankine's for level ground in front, at 0.9 against sliding, and counts only where the soil in front stays. It is left out of overturning and the pressure under the base. A key lies below the stem, at most 600 mm deep unless entered; its weight is left out of the stability (interpretations 193 to 195).
* The search (interpretation 205) finds the least thickness at the least stable width, then walks down widening the base by up to a quarter, the toe in order of the most even pressure; it takes the cheapest by a ratio of rates entered (default 10, a market figure). It is not a full optimisation: the toe at each width is the first that passes, a narrower base at a thinner thickness is not tried, and the formwork, excavation and backfill are not in the cost. Some earthquake walls with a sloping backfill take 5 to 10 s.
* One uniform surcharge; line and strip loads near the wall are not covered.
* Per metre of a straight wall. The panel's ends, the joints and crack widths (Cl. 35.3.2) are not designed.
* Cl. 20, 26.2.3.1 and 34.2.4.1 are as commonly published, pending a printed copy (see the code register).
