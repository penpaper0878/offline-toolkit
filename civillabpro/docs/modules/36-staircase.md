# Module note: RCC staircase (STR-022)

Built 21 December 2026; released in 0.12.0 on 21 December 2026. Engine 1.1.0 (22 December 2026) designs the landings that span across the flight as slabs (STR-056; see the section below). A new structural element, the **RCC staircase** (`staircase`, engine 1.0.0 at 0.12.0, 1.1.0 since). It designs one straight flight of a waist-slab stair, spanning along its length, for one metre of its breadth:

* the geometry and effective span for each of the three supports of Cl. 33.1;
* the loads on plan, with the sides built into walls and the open well of Cl. 33.2;
* bending, shear and deflection;
* the bars into the supports and across the soffit's kink below the top landing;
* the least waist that passes.

The design follows Cl. 33, Stairs, with the rules for slabs (interpretations 173 to 179).

| Item | State |
|---|---|
| STR-022 staircase, one flight spanning along its length | done |
| STR-055 stairs spanning across, and cantilevered treads | done: a separate element, the stair spanning across (note 39) |
| STR-056 the landings that span across the flight, as slabs | done (engine 1.1.0) |
| STR-057 a dog-legged stair as one design | done (module note 37) |
| STR-058 an open-well stair as one design | done (module note 38) |

## What it does

* **Inputs.**
  * **Member**: the flight's mark and its width W.
  * **Steps**: the number of risers n (the flight has n - 1 treads), the riser R and the tread T.
  * **Supports**:
    * how the flight is supported: on beams at the bottom and top risers (Cl. 33.1(a)); on landings spanning across it (Cl. 33.1(b)); or with its landings as one slab spanning with it (Cl. 33.1(c), the default);
    * the width of the beams or walls;
    * the bottom and top landings, from the riser to the support's face or the landing's far edge, at least 600 mm or 0 for none;
    * the sides built into walls (neither, one or both), and whether the landings are common to two flights at right angles (an open well).
  * **Size**: the waist t (blank: the least that passes).
  * **Loading**: finishes and imposed load per square metre of plan, the unit weights of the concrete and of the steps, and the load factor.
  * **Materials and reinforcement**: grade, steel, exposure, clear cover (blank: Table 16), aggregate size, and the main bars (blank: the smallest that passes).
* **Geometry** (Cl. 33.1, 33.3; interpretation 173).
  * The going G = (n - 1) T, the rise H = n R, the slope theta = atan(R / T).
  * The waist is measured perpendicular to the soffit, from the line through the steps' internal corners. The landings are as thick.
  * The span: G plus a beam's width on beams; the going plus, at each end, half the landing or 1 m on landings across; the landings, the going and a support's width with landings along.
* **Loads** (Cl. 33.2; interpretation 174).
  * On plan: the waist gamma t / cos theta, the steps gamma_s R / 2, the finishes and the imposed load; a landing gamma t, the finishes and the imposed load. Factored by 1.5.
  * Each side built in by at least 110 mm: 150 mm of the width unloaded and 75 mm on the breadth, so the load per metre of breadth is multiplied by (W - 150 n_s) / (W + 75 n_s).
  * An open well's landings carry half their load each way.
  * The statics of a simple span under the piecewise loads, in closed form: the reactions, the point of zero shear and the moment there.
* **Flexure** (Annex G-1.1, Cl. 26.5.2, 26.3.3, 26.3.2).
  * The steel for the moment without compression steel, at least the minimum, bars not more than an eighth of the waist, spaced within 3d and 300 mm.
  * Distribution bars of 8 mm, or 10 mm where 8 mm would be closer than 100 mm, at the minimum steel within 5d and 450 mm.
  * Top bars at a beam or wall: half the mid-span steel over 0.1 of the span (Annex D-1.6 applied as practice; interpretation 176).
* **Shear** (Cl. 22.6.2.1, 40.2.1.1, 40.2.3.1; interpretation 175). At d from the faces of beams or walls; at the span's ends on landings across. Without shear reinforcement, with the factor k for slabs.
* **Deflection** (Cl. 23.2.1; interpretation 175). The horizontal span over d against 20 k_t.
* **Detailing** (interpretations 177, 178).
  * The bottom bars run into a beam or wall to its far face less the cover, at least a third of L_d beyond the face, bent down where the straight run is short.
  * On landings across, the bars run a third of L_d beyond the span's end within the landing.
  * At the convex kink below the first riser the bars follow the soffit. At the re-entrant kink below the top landing the flight's bars and the landing's cross, each running L_d past the crossing.
* **The waist and the bars** (interpretation 179).
  * The waist blank: the least, from 100 mm in 10 mm steps, at which the smallest bar 100 mm apart or more, at the spacing its area needs, passes every check.
  * The waist entered (or none passing so): the bars closed up in 10 mm steps for the deflection, not below 100 mm, then not below 75 mm.
  * Nothing passing: the design with the fewest failing checks, with a warning. No bar carrying the moment at 75 mm without compression steel: the design stops.
* **Outputs.**
  * The sheet, in eight sections:
    1. Materials and durability.
    2. Geometry and effective span.
    3. Loads (per square metre of plan).
    4. Moments and shears (simply supported).
    5. Flexure (per metre width).
    6. Shear.
    7. Deflection.
    8. Detailing.
  * Key results: Waist, Effective span, Design moment, Main bars, Distribution, Top bars at supports, Reactions R_A and R_B, Steel, Concrete.
  * Bar schedule for one flight:
    * the main bars from the bottom support, round the convex kink and up the flight, L_d past the kink into the top landing;
    * the top landing's bottom bars, L_d past the kink into the flight;
    * the top bars at each beam or wall, L-bars with a leg down into the support;
    * the distribution bars across the flight under the main bars, and under the top bars.
  * Quantities: the concrete of the waist, the steps and the landings between the supports' faces; the formwork to the soffit, the risers and the open sides; the steel.
  * Drawings: a section along the flight with every bar, the supports, the landings and the dimensions; a section across the waist with the built-in sides.
  * Flags: 2R + T outside 550 to 700 mm; the reactions for the beams or the landings across; the built-in sides' embedment; bars closer than 100 mm.

Worked example (the defaults):
* 10 risers of 150 and 9 treads of 300, 1200 mm wide; landings of 1200 at both ends spanning with the flight on 230 mm walls.
* Finishes 1.0 and imposed 3.0 kN/m2; M25 and Fe 415, moderate exposure.

The result:
* G = 2700, H = 1500, theta = 26.57 degrees; L = 1200 + 2700 + 1200 + 230 = 5330.
* Waist 250 (the least that passes), cover 30, d = 214.
* Loads on plan: the waist 6.99, the steps 1.88, the flight 9.86 dead and 19.29 factored; the landings 7.25 dead and 15.38 factored (kN/m2).
* R_A = R_B = 46.27 kN/m; M_u = 65.13 kN m/m at mid-span; V_u at d from the wall's face 41.21 kN/m.

| | Value | Limit |
|---|---|---|
| A_s for M_u (mm2/m) | 907 | T12 @ 120 gives 942 |
| Distribution (mm2/m) | 300 the least | T8 @ 160 gives 314 |
| Top bars at the walls (mm2/m) | 454 | T12 @ 240 gives 471 |
| tau_v (N/mm2) | 0.193 | k tau_c = 1.1 x 0.459 = 0.505 |
| L / d | 24.91 | 20 x 1.336 = 26.72 |
| Bars into the walls (mm) | 200 straight | L_d / 3 = 161 |
| Past the kink (mm) | 1093 into the landing, 3362 into the flight | L_d = 484 |

* At 240 the T12 bars the area needs, at 120, fail the deflection (L / d = 26.13 against 25.47), so 250 is the least.
* 18 checks pass; the largest utilisation is 0.96.
* One flight: 89.7 kg of steel, 1.906 m3 of concrete, 11.52 m2 of formwork.

Other cases:
* **On beams** at the risers: L = 2930, waist 150, T8 @ 120; 22.9 kg.
* **Landings across**, 1200 each: half of each landing in the span, L = 3900; waist 190, T10 @ 130. With landings of 3000 the 1 m cap applies, L = 4700, waist 220.
* **Both sides built in**: rho = 900 / 1350; waist 230, T10 @ 120.
* **An open well**: the landings at half load; waist 240, T12 @ 130.
* **A waist of 220 entered**: T16 closed up from 190 to 120 for the deflection, the bars bent down at the walls; 145.3 kg against 89.7.
* **A waist of 170 entered**: the deflection fails at T12 @ 80, with warnings.
* **Landings of 600 across**: the flight's bars cannot reach L_d past the kink in the top landing; no waist passes, and the sheet shows the thinnest with the fewest failures.

## Engine 1.1.0: the landings across as slabs (STR-056)

Where the landings span across the flight (Cl. 33.1(b)), each is now designed as a slab, in sections 9 and 10 of the sheet. Before, the sheet gave the flight's reactions and left the landings to the user.

* **The load** (interpretation 184). The flight's reaction R (per metre of its effective breadth) is spread over the landing's span, R' = R b_e / W. It acts at the end of the flight's span, e = min(L_x / 2, 1 m) from the riser, and is spread over a strip e each side, with the landing's own load beyond the span: p = R' + w_0 e and w_x = max(p / 2e, w_0), where w_0 = gamma_f (g_l + q).
* **The slab** (interpretation 185). A one-way slab across the flight's width W, simply supported on the walls or beams at its sides, its span min(W + d, W + w) by Cl. 22.2(a). Its bars across lie on the flight's bars along, which are its distribution bars. The bars are the smallest size that passes every check, 100 mm apart or more, closed up for the deflection.
* **The checks**, 13 for each landing (prefixed `lb_` and `lt_`): the bar size, flexure, the steel and its spacing, the distribution bars, the top bars at the supports (Annex D-1.6 as practice), shear at d from the face, deflection with a basic ratio of 20, and the bars' anchorage into the supports, bent up where the straight run is short. The waist search counts them, so a wide landing can make the waist thicker.
* **The worked example with landings across** (1200 each, W 1200, walls 230). Waist 190, T10 @ 130.
  * The reaction is 30.53 kN/m, w_0 = 1.5 (4.75 + 1 + 3) = 13.13 kN/m², e = 600, p = 38.40 kN/m and w_x = 32.0 kN/m².
  * d = 190 - 30 - 10 - 4 = 146, span = 1346 and M = 7.25 kN m/m, so the least steel governs: T8 @ 220, top T8 @ 300.
  * The walls or beams at the landing's sides carry 21.54 kN/m each (factored).
  * 42 checks; 58.5 kg of steel and 1.737 m³ of concrete, the landings measured across their supports.
* **A 4 m flight**: the landings' deflection makes the waist 220 (210 passes for the flight alone); T16 @ 100 across, bent up into the 230 walls.
* **On 100 mm walls** the landings' bars cannot anchor: no waist passes.
* **The schedule** adds, for each landing: the bars across between the soffit's far edge and its kink, the bars along over its supports beyond the flight's breadth, the top bars at its supports, and their distribution bars. The flight's distribution bars stop at the soffit's kinks.
* **The drawing** adds a section across each landing; the section along shows the landings' bars end on.

## How it is built

* `structural/domain/staircase.py`:
  * `StaircaseInput`; `Geometry` and `geometry` (the flight in its vertical plane, mm); `developed`, `soffit`, `top`, `section_area`;
  * `Analysis`, `analyse`, `shear_at`, `moment_at` (the closed-form statics);
  * `crossing`, `kink_room` (the bars at the re-entrant kink);
  * `distribution`, `deflection_allowance`, `main_bars` (the bars closed up for the deflection);
  * `landing_span`, `landing_load`, `landing_trial`, `landing_of` (the landings across as slabs, 1.1.0);
  * `evaluate` (one waist and bar: the whole sheet), `select` (the waist search), `design_staircase`.
  It reuses `app/engineering` for flexure, Table 19, the factor k, development lengths and the least grade and cover, the slab's `spacing_for` and `Bars`, and the footing's `bent_value`.
* `structural/domain/staircase_detailing.py`: the bar schedule, the quantities and the drawings (a section across each landing that spans across).
* A registry entry, "RCC staircase". No endpoint, table, screen or migration. The desktop smoke test designs the new element.

## Tests

* Hand check `tests/handcheck/check_staircase.py`, by its own routes:
  * the flight from coordinates: the step corners, the waist and soffit lines and their intersections for the kinks;
  * the loads by the shoelace formula on the outline, the statics from 1 mm strips;
  * the steel by bisection on Annex G-1.1(b); Table 19 and 20 written out; k as a straight line; k_t from its expression; L_d from the bond table;
  * the concrete by clipping the outline at the faces (Sutherland-Hodgman) and the shoelace formula; the bars' lengths along polylines;
  * every check's verdict; the schedule's counts and cutting lengths; the quantities;
  * the waist searched again: the smallest bar 100 mm apart passes at the engine's waist, and fails 10 mm thinner;
  * the landings across: the reaction from the strips, the load on the strip 2e, the span, the moment as the reaction's moment less the half-span's load, the steel, shear, deflection and anchorage, at the engine's bars; the bar rule worked again; the landings' bars in the schedule and their concrete and formwork.

  The results:
  * 91 results of the worked example agree.
  * 3804 values of 32 other flights agree, five of them failing as expected (the deflection of a waist entered too thin, with landings across or without; the grade; the bars past the kink; the landings' bars on 100 mm walls).
  * 3 stop states.
  * 7 faulty engines are caught: the landing's part of the span not capped at 1 m, the built-in strips left loaded, the open well's landings at full load, shear without k, the bars measured from the soffit's kink, the flight's reaction left off the landings across, and a landing spanning its clear width alone.

  The engine's closed form for the steel takes 4.6 for 4 / 0.87, so the steel areas, f_s and k_t agree within 0.1 percent. A thinner waist that passes by hand within that margin is not counted against the engine.
* Unit tests `tests/unit/test_staircase.py` (15):
  * the worked example; the geometry for each support; the section's area against strips;
  * the built-in sides and the open well; the statics of an unsymmetric flight;
  * the waist search and the bars closed up; anchorage and the bent bars; the bars at the kink;
  * validation and stops; the flags; the outputs;
  * the landings across: their load and design; a wide landing governing the waist, and anchorage failing on thin walls; their schedule, quantities and drawings;
  * a sweep of 72 flights, the landings' checks included.
* API test `test_staircase_goes_through_the_same_life_cycle`:
  * the schema and defaults; a calculation;
  * landings across without a top landing refused (422); landings across designed as slabs, with a section across each;
  * the shared life cycle: saving, revision, workbook, DXF.
* The browser walkthrough opens a new staircase and checks the key result "T12 @ 120". It then puts the flight on beams, sees "T8 @ 120", on landings across, sees their bars "T8 @ 220, T8 @ 220", returns to the landings along, and saves the exports.

## Limits

* One straight flight spanning along its length, simply supported. Stairs spanning across, between stringers or walls, and cantilevered treads are the stair spanning across (STR-055, note 39). Folded-plate and helical stairs are not covered.
* A landing spanning across is as wide as the flight, between walls or beams at its sides; a landing across a wider stair hall, carrying the flight on part of its span, is not covered. A dog-legged stair is designed whole by its own element (STR-057, module note 37), and so is an open-well stair of three flights (STR-058, module note 38).
* The steps are unreinforced, the landings as thick as the waist, and the flight's load is uniform over the going.
* Uniform imposed load on plan; a concentrated load on a tread, vibration and the earthquake's forces are not covered.
* Cl. 33 and the detailing at the kinks are as commonly published or as practice, pending a printed copy (see the code register).
