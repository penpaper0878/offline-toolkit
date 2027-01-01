# Module note: RCC stair spanning across (STR-055)

Built 22 December 2026; released in 0.13.0 on 1 January 2027. A new structural element, the **RCC stair spanning across** (`stair_across`, engine 1.0.0). It designs one flight whose steps each span across it, the other way from the staircase (STR-022), whose flight spans along its length:

* between walls or stringer beams at both sides, each step simply supported;
* or cantilevered from a wall or beam at one side, each step a cantilever, the other side free.

Each step, with its share of the waist, is designed as a slab spanning across the flight (interpretations 196 to 198).

| Item | State |
|---|---|
| STR-055 stairs spanning across, between walls or stringer beams, and cantilevered treads | done |

## What it does

* **Inputs.**
  * **Member**: the flight's mark and its width W: clear between the walls or beams, or from the support's face to the free end (at most 2000 mm for a cantilever).
  * **Steps**: the risers n, the riser R and the tread T. The flight's n - 1 steps are designed; the last riser is the edge of the landing or floor above.
  * **Supports**: walls or stringer beams at both sides, or a wall or beam at one side; the supports' width.
  * **Size**: the waist t, perpendicular to the soffit (blank: the least that passes, from 80 mm in 10 mm steps).
  * **Loading**: the finishes and the imposed load per square metre of plan, the unit weight of the steps and waist, the load factor.
  * **Materials** and **Reinforcement**: grade, steel, exposure, cover, aggregate size, and the main bars' size (blank: the engine chooses).
* **The step** (interpretation 196).
  * The step's length along the slope, s = sqrt(R^2 + T^2), is its section's width. Its area is the triangle and the waist below it, A = R T / 2 + t s.
  * The vertical load on a step, w per metre across, is resolved. Its part perpendicular to the flight, w cos(theta), bends the step about an axis parallel to the slope. Its part along the slope is carried by the flight in its own plane, as a member as deep as its length, and is not examined.
  * **Between walls** the compression is at the stepped top, in the steps' triangles, which taper to nothing at the nosings. Their strength is left out: the waist alone, s by t, is designed, its bars at the soffit, d = t - c - phi/2. The triangles are carried as load.
  * **A cantilever** has its compression at the soffit across the whole s, and its bars under the treads. Its section is s wide and of the step's mean depth t + R cos(theta) / 2; the depth to the bars is at their centroid, mid-tread: d = t + R cos(theta) / 2 - (c + phi/2) cos(theta).
* **Loads** (interpretation 197): per step, per metre across, the step and its waist gamma A, the finishes and the imposed load on T, factored by the load factor.
* **Span and actions.**
  * Between walls: L = min(W + d, W + w) (Cl. 22.2(a)); M_u = w_p L^2 / 8; the shear at d from a face, V_u = w_p (W/2 - d).
  * A cantilever: L = W + d/2 (Cl. 22.2(c)); M_u = w_p L^2 / 2; the shear at the face, V_u = w_p W.
* **Bending.** No compression steel (Annex G-1.1(c)); the steel for the moment and not less than 0.12 percent (0.15 for Fe 250) of the section designed (Cl. 26.5.2.1).
* **The bars a step** (interpretation 197).
  * The fewest for the area and for the spacing s / n within 3d or 300 mm (Cl. 26.3.3(b)(1)).
  * Then one more at a time while the deflection fails.
  * At most four, and fewer where their clear spacing, max(phi, a_g + 5) (Cl. 26.3.2), over s, or over T under a tread, allows fewer. Under a tread the first bar, half a pitch from the riser below, must also be clear of it by the cover.
* **Checks**, ten in all:
  * the grade and the cover;
  * no compression steel; the steel provided; the spacing; the bar size, at most D / 8;
  * shear without shear reinforcement, k tau_c with the slabs' k on the section's depth;
  * span to effective depth, the basic 20 between walls and 7 for a cantilever, with k_t;
  * the anchorage;
  * the distribution bars.
* **The bars at the supports.**
  * Between walls: L_d / 3 beyond each face (Cl. 26.2.3.3(a)), straight into the support's width less the cover, or bent up with the bend's 8 phi where that is short.
  * A cantilever (interpretation 198): the top bars run into the support to its far face less the cover and are bent down there with a leg of at least 12 phi, in 50 mm steps. The anchorage, the straight part to the bend, the bend's 8 phi and the leg, must be L_d A_s / A_s,prov (Cl. 26.2.1).
* **The distribution bars** (interpretation 198) run along the flight: the least steel of the waist a metre, at most 5d or 450 mm apart; 8 mm, or 10 mm where 8 mm would be closer than 100 mm. Between walls they lie on the main bars at the soffit. For a cantilever they are bent to the steps' profile, under the main bars and behind the risers.
* **The supports** (interpretation 198). The reactions are given per metre along the walls or beams on plan, for their design apart:
  * between walls, w W / 2 per tread;
  * for a cantilever, the shear w W and the moment w W^2 / 2 per tread, the moment taken by a beam as torsion. A masonry wall must hold the steps down by its own weight above them.
* **The waist.** Blank: the least from 80 mm in 10 mm steps at which a bar of 8 to 16 mm, the smallest, passes every check. Entered: the smallest bar that passes at it, else the first that needs no compression steel, with a warning.
* **Stops.**
  * Where no waist up to 250 mm passes, the design stops: shorten the span, support the steps at both sides, or widen the supports for the bars' anchorage.
  * Where the waist entered needs compression steel with every bar, the design stops.
* **Flags.**
  * 2R + T outside 550 to 700 mm.
  * What the design assumes about the supports, by support.
  * The waist entered failing a check.
* **Outputs.**
  * **Key results**: the waist, the main bars ("3-T8 a step"), the distribution bars, the span or cantilever, the moment a step, the reaction on each support per metre, the steel and the concrete.
  * **Bar schedule**:
    * between walls, the main bars across into both supports (bent up where needed) and the distribution bars along the slope;
    * for a cantilever, the main bars with their leg, and the distribution bars bent to the steps (their length along their path, less 2d at each bend).
  * **Quantities**: the steps and the waist between the supports' faces (from the face to the free end for a cantilever), the formwork to the soffit and the risers (and a cantilever's free end), the steel.
  * **Drawing**: a section along the flight (the main bars end on, the distribution bars) and a section across a step at mid-tread (the step on its supports, the main bar and its bends or leg, the distribution bars end on).

### Worked examples

The defaults: 10 risers of 150 and treads of 300, 1200 mm wide, 230 mm supports; finishes 1.0 and imposed 3.0 kN/m2; M25, Fe 415, moderate exposure (cover 30).

* **Between walls**: s = 335.4 mm, cos(theta) = 0.8944. At an 80 mm waist:
  * A = 49 333 mm2;
  * w_u = 1.5 (1.233 + 0.300 + 0.900) = 3.650 kN/m and w_p = 3.265 kN/m;
  * d = 80 - 30 - 4 = 46, L = 1246;
  * M_u = 3.265 x 1.246^2 / 8 = 0.634 kN m a step, against M_u,lim = 2.44;
  * A_s = 39.9 mm2 for the moment (the least 32.2);
  * 3d = 138 needs three bars along s, so 3-T8 a step, 111.8 mm apart;
  * L / d = 27.1 against 20 x 2.0 = 40;
  * L_d / 3 = 107 within 200;
  * distribution T8 @ 190.
  * 0.533 m3 of concrete and 24.1 kg of steel; 7.30 kN/m on each wall.
* **A cantilever**: D = 80 + 150 x 0.8944 / 2 = 147.1 and d = 147.1 - 34 x 0.8944 = 116.7. Then:
  * L = 1258;
  * M_u = 2.585 kN m a step;
  * A_s = 63.1 mm2, so 2-T8 a step;
  * L / d = 10.8 against 7 x 2.0 = 14;
  * shear 0.100 against 0.473 N/mm2;
  * anchorage 202 needed: 160 to the bend, 64 for the bend and a 100 mm leg give 324.
  * 19.0 kg of steel; on the wall 14.60 kN/m and 8.76 kN m/m factored.

| Support | W (mm) | Waist | Main bars | Distribution | L / d (allowed) | Concrete (m3) | Steel (kg) |
|---|---|---|---|---|---|---|---|
| walls | 900 | 80 | 3-T8 a step | T8 @ 190 | 20.6 (40.0) | 0.400 | 19.7 |
| walls | 1200 | 80 | 3-T8 a step | T8 @ 190 | 27.1 (40.0) | 0.533 | 24.1 |
| walls | 1500 | 80 | 3-T8 a step | T8 @ 190 | 33.6 (36.9) | 0.666 | 29.6 |
| walls | 2000 | 100 | 3-T8 a step | T8 @ 290 | 31.3 (36.4) | 1.009 | 33.8 |
| walls | 2500 | 110 | 4-T10 a step | T8 @ 330 | 34.3 (34.4) | 1.336 | 73.7 |
| walls | 3000 | 130 | 4-T10 a step | T8 @ 320 | 32.6 (34.6) | 1.785 | 87.1 |
| cantilever | 900 | 80 | 2-T8 a step | T8 @ 190 | 8.2 (14.0) | 0.400 | 15.4 |
| cantilever | 1200 | 80 | 2-T8 a step | T8 @ 190 | 10.8 (14.0) | 0.533 | 19.0 |
| cantilever | 1500 | 80 | 3-T8 a step | T8 @ 190 | 13.4 (14.0) | 0.666 | 30.3 |
| cantilever | 1800 | 100 | 4-T8 a step | T8 @ 290 | 13.7 (14.0) | 0.908 | 37.9 |
| cantilever | 2000 | 120 | 3-T10 a step | T8 @ 340 | 13.3 (14.0) | 1.129 | 47.0 |

Between walls the deflection governs from about 1.5 m: the waist is the least that passes, and at 2.5 m it takes four T10 a step at 110 mm. For a cantilever the basic ratio of 7 governs from 1.5 m.

## How it is built

* `structural/domain/stair_across.py`:
  * `StairAcrossInput`; `Step` (s, cos, the area, the mean depth);
  * `depth_of`, `effective_depth`, `bar_limit`, `loads`, `span`, `actions`, `distribution`, `cantilever_leg`;
  * `trial` (the step at a waist with a bar size), `select` (the least waist, then the smallest bar), `reactions`, `design_stair_across` with its sheet, flags and results.
* `structural/domain/stair_across_detailing.py`: the schedule (`bar_schedule`), the take-off (`quantities`) and the two views. It reuses the staircase detailing's `count`, `item`, `lettered` and `summary`.
* A registry entry, "RCC stair spanning across". No endpoint, table, screen or migration. The desktop smoke test designs the new element.

## Tests

* Hand check `tests/handcheck/check_stair_across.py`:
  * the step as coordinates: the soffit off the corners' line along its normal, the section by the shoelace formula;
  * the perpendicular load by projecting the vertical load on the soffit's normal;
  * the cantilever's depth to the bars by the point-to-line distance;
  * the moments by 1 mm strips, the shear by statics;
  * the steel by bisection; Table 19, k, k_t and L_d as the staircase hand check writes them;
  * the bars a step by counting up from one, the most from the clear spacing bar by bar;
  * the concrete by the shoelace formula on the whole flight, the profile bars by their segments, the distribution bars counted by stepping;
  * the choice searched again: the engine's bar is the smallest passing at its waist, and no bar passes 10 mm thinner.

  The results:
  * 74 results of the worked example agree;
  * 1658 values of 24 other flights agree, three failing as expected (the grade for severe exposure, a waist entered too thin between walls and as a cantilever);
  * 2 stop states;
  * 6 faulty engines are caught: the whole vertical load bending the step, the cantilever's cover measured square to the slope, the steps' triangles counted between walls, the cantilever's basic ratio taken as 20, shear without k, and the bars' clear spacing not limited.
* Unit tests `tests/unit/test_stair_across.py` (11):
  * the worked example between walls; the distribution bars; the cantilever by hand;
  * the bars a step limited by their clear spacing; the least waist and bar, with more bars for the deflection; bars bent up into narrow walls;
  * validation and stops; the flags; the schedule, quantities and drawing; the outputs; a sweep of 216 flights.
* API test `test_stair_across_goes_through_the_same_life_cycle`:
  * the schema and defaults; a calculation between walls and as a cantilever;
  * a cantilever over 2 m, refused (422);
  * the shared life cycle: saving, a revision to a cantilever, the workbook, the DXF.
* The browser walkthrough opens a new stair spanning across and checks "3-T8 a step". It picks a cantilever ("2-T8 a step") and walls again, saves the exports and opens the section across a step.

## Limits

* One straight flight of equal steps. Winders and spiral or helical stairs are not covered.
* The walls, stringer beams, or the wall or beam the steps cantilever from, are designed apart, for the reactions given. A masonry wall's hold-down of cantilevered steps is not checked.
* The load along the slope is left to the flight in its own plane. Between walls the steps' triangles are left out of the strength; for a cantilever the step's mean depth is taken.
* Uniform imposed load on plan. A concentrated load at a cantilever's free end, vibration and earthquake forces are not covered.
* The clauses are as commonly published, pending a printed copy (see the code register).
