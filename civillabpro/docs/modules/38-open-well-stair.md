# Module note: RCC open-well stair (STR-058)

Built 22 December 2026. A new structural element, the **RCC open-well stair** (`open_well_stair`, engine 1.0.0). It designs a whole open-well stair from floor to floor as one design:

* the riser from the floor-to-floor height and the number of risers, and the three flights' risers;
* three flights round a well, turning a right angle at each of two quarter landings W square;
* each flight with its landings as one slab spanning with it (Cl. 33.1(c)), designed by the staircase engine (STR-022);
* each quarter landing common to two flights at right angles, carrying half its load on each (Cl. 33.2);
* one waist for the three flights and the landings;
* in each landing the two flights' main bars crossing: the larger moment's outermost, the other's checked on them.

The design follows Cl. 33, Stairs, through the staircase engine (interpretations 173 to 179), with interpretations 186 to 189 for the stair as a whole.

| Item | State |
|---|---|
| STR-058 an open-well stair as one design, three flights round a well | done |
| STR-059 two flights at right angles (a quarter-turn stair), and four flights round a well | later |
| STR-055 stairs spanning across, and cantilevered treads | later |

## What it does

* **Inputs.**
  * **Member**: the stair's mark and the width W of each flight; the quarter landings are W square.
  * **Steps**: the floor-to-floor height H, the number of risers n in the stair, the risers in the middle flight n_2 (it sets the well), the risers in the first flight n_1 (blank: half the rest, rounded up) and the tread T.
  * **Supports**:
    * the width of the beams at the floors and of the walls or beams round the stair hall at the landings;
    * the sides built into walls: none, or the outer side of each flight.
  * **Size**: the waist t (blank: the least that passes).
  * **Loading**, **Materials** and **Reinforcement**: as the staircase.
* **The stair** (interpretation 186).
  * R = H / n, from 100 to 250 mm. Flight 1 has n_1 risers, up to landing 1 at n_1 R; flight 2 has n_2, across the stair hall to landing 2 at (n_1 + n_2) R; flight 3 has n_3 = n - n_1 - n_2, on up to the upper floor. Each flight has at least 2 and at most 25 risers.
  * The well is as wide as the middle flight's going, g = (n_2 - 1) T. The stair hall: across, 2W + g; along, the longer of flights 1 and 3's goings plus W.
  * Flight 1 spans from the beam at the lower floor, up its flight and across landing 1 to the wall or beam at the landings' end (E). Flight 2 spans across the hall between the walls or beams at the landings' sides (S1, S2), over landing 1, up its flight and over landing 2. Flight 3 spans from E over landing 2 and up its flight to the beam at the upper floor. Each is the staircase engine's flight with its landings spanning along (Cl. 33.1(c)).
* **The landings' load** (interpretation 187). Each quarter landing is common to two flights spanning at right angles, so each flight carries half its load: the staircase engine's open-well share of 0.5 on the landings. The flights' own loads are not changed.
* **One waist** (interpretation 187).
  * The waist blank: the least, from 100 mm in 10 mm steps, at which each flight's smallest bar 100 mm apart or more passes every check, and both landings' crossing bars pass.
  * The waist entered: each flight designed at it, its bars closed up for the deflection as the staircase engine does.
  * Neither passing: each flight designed alone and the thinner again at the thickest's waist, with a warning. A flight whose moment no bar carries: the design stops, naming the flight.
* **The bars crossing in the landings** (interpretation 188).
  * Each flight's moment over the landing's level soffit is the largest of its own statics there: at its zero shear where that lies over the landing, otherwise at the nearer end.
  * The bars of the larger moment lie outermost; the other flight's lie on them, at d_i = t - c - d_outer - d_inner / 2, and their moment of resistance there (Cl. 38.1, the neutral axis not below x_u,max) must carry their flight's moment over the landing.
  * Each flight's main bars stand in for the other's distribution bars there: the lesser area at least the minimum (Cl. 26.5.2.1), the wider spacing within 5d_i or 450 mm (Cl. 26.3.3(b)(2)).
* **Outputs.**
  * The sheet, in 24 sections:
    1. Materials and durability.
    2. The stair: the riser, the flights, the landings' levels, the goings, the well, the stair hall on plan, the spans (Cl. 33.1(c)), the landings' share (Cl. 33.2) and the waist.
    3. to 9. Flight 1, as the staircase's sheet: geometry, loads, moments and shears, flexure, shear, deflection, detailing.
    10. to 16. Flight 2, the same.
    17. to 23. Flight 3, the same.
    24. The quarter landings: the flights' bars crossing.
    Each flight's checks are prefixed `f1_`, `f2_` and `f3_`; the landings' are `l1_inner`, `l1_dist`, `l1_s_dist` and the same for `l2_`.
  * Key results: Risers, Flights, Waist, Effective spans, Design moments, Main bars of flights 1 to 3 (the six the workspace shows), Well, Distribution, Top bars at supports, Outermost in the landings, Steel, Concrete.
  * Bar schedule for the whole stair: each flight's bars, "Flight 1: …" to "Flight 3: …", its landings named "landing 1" and "landing 2", without its distribution bars over the landings' level soffits, where the other flight's main bars run across.
  * Quantities (interpretation 189): the concrete of each flight between its supports' faces, each quarter landing once, with the flight arriving at it; the formwork to the soffits, the risers and the flights' open sides between the landings' risers and the floors' beams; the steel.
  * Drawings, four views: a plan of the stair with the risers, the way up, the beams, the walls round the stair hall, the landings and the well; a section along each flight, showing in each landing the other flight's bars end on.
  * Flags: 2R + T outside 550 to 700 mm; the reactions for the beams at the floors and the walls or beams round the hall; the built-in sides' embedment; bars closer than 100 mm in any flight; the simply supported note.

Worked example (the defaults):
* H = 3000 with 20 risers, 4 in the middle flight; flights 1200 wide; treads of 300; the floors' beams and the walls round the hall 230 wide.
* Finishes 1.0 and imposed 3.0 kN/m2; M25 and Fe 415, moderate exposure.

The result:
* R = 150, flights of 8, 4 and 8 risers, the landings at 1200 and 1800. The well 900; the stair hall 3300 by 3300.
* Each flight: L = 3530. Flight 1: 115 + 2100 + 1200 + 115; flight 2: 115 + 1200 + 900 + 1200 + 115.
* The landings at half load: 6.00 kN/m2 factored, the flight 15.52.
* Waist 160 (the least that passes), d = 126. At 150 the flights' bars fail the deflection (flight 1's T10 @ 150: L / d = 30.70 against 26.00).
* Flight 1: R_A = 25.06 at the floor's beam, R_B = 17.21 kN/m at the landings' end; M_u = 20.23 kN m/m. Flight 3 its mirror image.
* Flight 2: R = 14.87 kN/m at each side wall; M_u = 15.94 kN m/m.

| | Value | Limit |
|---|---|---|
| A_s for M_u, flights 1 and 3 (mm2/m) | 475 | T8 @ 100 gives 503 |
| A_s for M_u, flight 2 (mm2/m) | 369 | T8 @ 130 gives 387 |
| Distribution (mm2/m) | 192 the least | T8 @ 260 gives 193 |
| Top bars at the supports, flight 1 (mm2/m) | 237 | T8 @ 210 gives 239 |
| tau_v, flight 1 (N/mm2) | 0.169 | k tau_c = 1.28 x 0.437 = 0.559 |
| L / d, flight 1 | 28.02 | 28.27 |
| Landing 1: moments over its level soffit (kN m/m) | flight 1 13.95, flight 2 14.62 | flight 2's bars outermost |
| Landing 1: flight 1's bars on them | d_i = 160 - 30 - 8 - 4 = 118 | M_R = 19.88 |
| Landing 2: moments (kN m/m) | flight 2 11.67, flight 3 17.78 | flight 3's outermost; flight 2's M_R = 15.56 |

* 54 checks pass; the largest utilisation is 0.993 (the least distribution steel).
* 82.8 kg of steel, 2.082 m3 of concrete, 16.00 m2 of formwork; 17 items in the schedule.

Other cases:
* **21 risers**: flights of 9, 4 and 8; waist 180, T10 @ 150, T8 @ 150, T8 @ 110.
* **First flight of 10**: flights of 10, 4 and 6; waist 190.
* **A middle flight of 2** (22 risers): a well of 300; waist 190, the outer flights' bars outermost.
* **A middle flight of 3**: the flights alone pass at 180, but landing 1's inner bars need 200.
* **A middle flight of 7**: a well of 1800; flight 2, spanning 4430, has the larger moment in both landings.
* **The outer sides built in**: waist 160, T8 @ 130, T8 @ 160, T8 @ 130.
* **Flights 1800 wide**: waist 200.
* **A waist of 130 entered**: the deflection fails in the three flights, with a warning.
* **A waist of 170 with T10 entered, a middle flight of 3**: landing 1's inner bars fail (11.82 against 11.78 kN m/m).

## How it is built

* `structural/domain/open_well_stair.py`:
  * `OpenWellStairInput`, with the riser and the flights' risers as properties;
  * `flight_input` (each flight as a `StaircaseInput` with its landings along and the open well's share);
  * `landing_moment`, `crossing_of` (the bars crossing in a landing);
  * `choose` (the one waist), `_sheet` (the stair's section, each flight's sections renumbered, the landings'), `_flags`, `design_open_well_stair`.
  It reuses the staircase engine through `first_fit`, `select`, `moment_at`, `reinforcement_of`, `data_of` and `stair_sections`, which numbers a flight's sections of the staircase's sheet in a stair's; the dog-legged stair now uses it too.
* `structural/domain/open_well_stair_detailing.py`: the flights' schedules from the staircase's with the distribution bars left out over the landings' level soffits, the quantities, the plan and the three sections.
* `structural/domain/staircase_detailing.py`:
  * `bar_schedule` takes the shared regions at either end, and whether the top bars' distribution bars are cut there too;
  * `section_view` draws another flight's bars end on in a landing, with a label under it.
* A registry entry, "RCC open-well stair". No endpoint, table, screen or migration. The desktop smoke test designs the new element.

## Tests

* Hand check `tests/handcheck/check_open_well_stair.py`:
  * each flight set up from the stair's inputs and checked by the staircase hand check's own routes (coordinates, shoelace areas, 1 mm strips, bisection);
  * the riser, the flights, the landings' levels, the well and the hall written out;
  * the moments over each landing's level soffit by stepping along the 1 mm strips' moment curve; the inner bars' moment of resistance by bisection;
  * the reactions in the supports' flag;
  * the waist searched again: at the engine's waist the three flights and both landings pass by hand, 10 mm thinner they do not;
  * the schedule from each flight's coordinates, the concrete and formwork by the shoelace formula on each flight's clipped section.

  The results:
  * 297 results of the worked example agree.
  * 7503 values of 27 other stairs agree, five failing as expected (a waist entered too thin, a narrow support with T12, the grade for severe exposure, landing 1's inner bars at a waist entered).
  * 3 stop states.
  * 4 faulty engines are caught: the landings at full load, the flight's largest moment taken for the landing's, the inner bars at the outer bars' depth, and the other flight's bars left out of the distribution count.
* Unit tests `tests/unit/test_open_well_stair.py` (10):
  * the worked example; the flights from the height; validation and stops; one waist for the three flights;
  * the bars crossing in the landings; the crossing setting the waist; the schedule and quantities, against the staircase engine alone;
  * the flags; the outputs; a sweep of 48 stairs.
* API test `test_open_well_stair_goes_through_the_same_life_cycle`:
  * the schema and defaults; a calculation;
  * a first flight that leaves the third fewer than 2 risers, refused (422);
  * the shared life cycle: saving, revision, workbook, DXF.
* The browser walkthrough opens a new open-well stair and checks "T8 @ 100, T8 @ 130, T8 @ 100". It enters 6 risers in the middle flight, sees "T8 @ 150, T10 @ 150, T8 @ 150", returns to 4, saves the exports and picks the section along flight 2 from the view list.

## Limits

* Three straight flights of one width round a well, turning a right angle at each of two square quarter landings. Two flights at right angles, four flights round a well, winders and a landing longer than the flights' width are not covered (STR-059).
* Each flight simply supported, with each landing at half its load; the landings' two-way action and the corners' torsion are not counted.
* One waist serves the three flights and the landings. The beams at the floors and the walls round the hall are of one width.
* The flights' own limits are the staircase's: unreinforced steps, uniform load on plan, headroom not checked.
* Cl. 33 and the landings' half share are as commonly published or as practice, pending a printed copy (see the code register).
