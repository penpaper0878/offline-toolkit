# Module note: RCC dog-legged stair (STR-057)

Built 22 December 2026; released in 0.13.0 on 1 January 2027. A new structural element, the **RCC dog-legged stair** (`dog_legged_stair`, engine 1.0.0). It designs a whole dog-legged stair from floor to floor as one design:

* the riser from the floor-to-floor height and the number of risers, and the two flights' risers;
* each flight with its part of the mid landing as one slab spanning with it (Cl. 33.1(c)), designed by the staircase engine (STR-022);
* the landing over the well between the flights, carried half by each;
* one waist for both flights and the landing;
* the landing's bars across its whole breadth, bars along between the flights, and the well's strip checked as a slab.

The design follows Cl. 33, Stairs, through the staircase engine (interpretations 173 to 179), with interpretations 180 to 183 for the stair as a whole.

| Item | State |
|---|---|
| STR-057 a dog-legged stair as one design | done |
| STR-058 an open-well stair as one design, three flights round a well | done (module note 38) |
| STR-055 stairs spanning across, and cantilevered treads | done: a separate element (note 39) |
| STR-056 the landings that span across the flight, as slabs | done (staircase 1.1.0) |

## What it does

* **Inputs.**
  * **Member**: the stair's mark, the width W of each flight and the gap g between the flights, the well (0 for none).
  * **Steps**: the floor-to-floor height H, the number of risers n in the stair, the risers in the first flight n_1 (blank: half, rounded up) and the tread T.
  * **Supports**:
    * the mid landing's length L_m, from the flights' last and first risers to its support's face, at least 600 mm;
    * the width of the beams at the floors and of the wall or beam at the landing's end;
    * the sides built into walls: none, or the outer side of each flight.
  * **Size**: the waist t (blank: the least that passes).
  * **Loading**, **Materials** and **Reinforcement**: as the staircase.
* **The stair** (interpretation 180).
  * R = H / n, from 100 to 250 mm. Flight 1 has n_1 risers, up to the mid landing at n_1 R; flight 2 has n_2 = n - n_1, at least 2, on up to the upper floor. Each flight has at most 25 risers.
  * The stair on plan: across, 2W + g; along, the longer going plus the landing.
  * Flight 1 spans from the beam at the lower floor, up its flight and along the landing to the landing's support; flight 2 from that support along the landing, up its flight to the beam at the upper floor. Each is the staircase engine's flight with its landings spanning along (Cl. 33.1(c)).
* **The landing over the well** (interpretation 180). Each flight carries half of it: its landing's load per metre is that over the loaded width plus g / 2, spread over the effective breadth, so the staircase engine's landing load is multiplied by k_l = (W_l + g / 2) / W_l. The flights' own loads are not changed.
* **One waist** (interpretation 181).
  * The waist blank: the least, from 100 mm in 10 mm steps, at which each flight's smallest bar 100 mm apart or more passes every check and the landing over the well passes too.
  * The waist entered: each flight designed at it, its bars closed up for the deflection as the staircase engine does.
  * Neither passing: each flight designed alone and the thinner again at the thicker's waist, with a warning. A flight whose moment no bar carries: the design stops, naming the flight.
* **The landing's bars** (interpretation 182).
  * Each flight's bars as the staircase engine details them; the landing's bottom bars along are flight 1's landing bars and flight 2's main bars.
  * Between the flights, bottom bars along and top bars at the landing's end, at the denser flight's bars and spacing.
  * The landing's distribution bars across its whole breadth, over the part of it level in every strip; nearer the risers each flight keeps its own. Over a well they are closed up to 3d or 300 mm, as the well strip's main bars.
* **The well's strip** (interpretation 183). A slab across the well between the flights, span g + d (Cl. 22.2(a)), under the landing's factored load: its moment within the bars' moment of resistance (Cl. 38.1), its shear within k tau_c (Cl. 40.2.1.1), the bars within 3d and 300 mm.
* **Outputs.**
  * The sheet, in 17 sections:
    1. Materials and durability.
    2. The stair: the riser, the flights, the landing's level, the goings, the stair on plan, the span (Cl. 33.1(c)), the well's share and the waist.
    3. to 9. Flight 1, as the staircase's sheet: geometry, loads, moments and shears, flexure, shear, deflection, detailing.
    10. to 16. Flight 2, the same.
    17. The landing over the well.
    Each flight's checks are prefixed `f1_` and `f2_`; the well's are `well_flexure`, `well_shear` and `well_spacing`.
  * Key results: Risers, Flights, Waist, Effective spans, Design moments, Main bars of each flight, Distribution, Top bars at supports, On the landing's support, Steel, Concrete.
  * Bar schedule for the whole stair: each flight's bars, "Flight 1: …" and "Flight 2: …", without their distribution bars in the landing's shared part; the landing's bars along over the well, bottom and top; its distribution bars across its whole breadth, bottom and under the top bars.
  * Quantities: the concrete of each flight between its supports' faces and of the landing over the well; the formwork to the soffits, the risers, the flights' open sides (at the well up to the risers' line) and the landing's edge at the well; the steel.
  * Drawings, four views: a plan of the stair with the risers, the way up, the beams, the landing's support and any walls; a section along each flight; a section across the landing through both flights and the well.
  * Flags: 2R + T outside 550 to 700 mm; a landing narrower than the flights; the reactions for the beams at the floors and the landing's support; the built-in sides' embedment; bars closer than 100 mm in either flight; the simply supported note.

Worked example (the defaults):
* H = 3000 with 20 risers; flights 1200 wide, a well of 150; treads of 300; a mid landing of 1200 on a 230 mm wall, the floors' beams 230 wide.
* Finishes 1.0 and imposed 3.0 kN/m2; M25 and Fe 415, moderate exposure.

The result:
* R = 150, n_1 = n_2 = 10, the landing at 1500. The stair on plan 2550 by 3900.
* Each flight: going 2700, L = 115 + 2700 + 1200 + 115 = 4130 from the beam's centre to the wall's.
* The well's half, e = 75: k_l = 1275 / 1200 = 1.0625; the landing 13.95 kN/m2 factored, the flight 16.78.
* Waist 190 (the least that passes), d = 155. At 180 the T10 bars at 110 fail the deflection (L / d = 28.48 against 25.25).
* Flight 1: R_A = 34.05 at the floor's beam, R_B = 31.52 kN/m at the landing's wall; M_u = 34.56 kN m/m. Flight 2 its mirror image.

| | Value | Limit |
|---|---|---|
| A_s for M_u (mm2/m) | 665 | T10 @ 110 gives 714 |
| Distribution (mm2/m) | 228 the least | T8 @ 220 gives 228.5 |
| Top bars at the supports (mm2/m) | 333 | T10 @ 230 gives 341 |
| tau_v (N/mm2) | 0.190 | k tau_c = 1.22 x 0.470 = 0.573 |
| L / d | 26.65 | 20 x 1.357 = 27.15 |
| Bars into the beams and wall (mm) | 200 straight | L_d / 3 = 134 |
| Flight 1 past the kink (mm) | 1093 into the landing, 3362 into the flight | L_d = 403 |
| The well's strip: M_u (kN m/m) | 0.14, span 150 + 146 = 296 | M_R = 11.73 |

* The landing's distribution bars across its whole breadth, 2490 long, over its 1085 mm level part.
* 35 checks pass; the largest utilisation is 0.998 (the least distribution steel).
* 103.9 kg of steel, 2.479 m3 of concrete, 17.57 m2 of formwork; 15 items in the schedule.

Other cases:
* **19 risers**: flights of 10 and 9, the second a tread shorter (L = 3830); waist 190, T10 @ 110 and @ 130.
* **First flight of 7**: the second of 13 governs, waist 230; flight 1 T8 @ 150, flight 2 T12 @ 120.
* **The outer sides built in**: waist 190, T10 @ 140 in both.
* **No well**: waist 190, k_l = 1, no well section; one bar along between the flights.
* **A well of 900**: the well's strip spans 1056; waist 200, T10 @ 110 and T8 @ 200 across.
* **A low stair**, 1000 high with 6 risers: waist 100, T8 @ 190; the bars across closed up from 290 to 170 over the well.
* **A waist of 150 entered**: the deflection fails in both flights, with a warning.
* **A waist of 220 entered**: T10 @ 130 in both.

## How it is built

* `structural/domain/dog_legged_stair.py`:
  * `DogLeggedStairInput`, with the riser and the flights' risers as properties;
  * `flight_input` (each flight as a `StaircaseInput`), `landing_bars`, `well_span`, `well_of` (the well's strip);
  * `choose` (the one waist), `_sheet` (the stair's section, each flight's sections renumbered, the well's), `_flags`, `design_dog_legged_stair`.
  It reuses the staircase engine through `evaluate`, `first_fit`, `select`, `reinforcement_of` and `data_of`, which the staircase now exposes; `evaluate` and `select` take the landing's extra width. Since STR-058 a flight's sections are numbered into the stair's sheet by the staircase's `stair_sections`, which the open-well stair shares.
* `structural/domain/dog_legged_stair_detailing.py`: the flights' schedules from the staircase's with the shared landing region left out, the landing's own bars, the quantities and the four views.
* `structural/domain/staircase_detailing.py`: `bar_schedule` takes the shared landing region; `section_view` is public for the flights' sections.
* A registry entry, "RCC dog-legged stair". No endpoint, table, screen or migration. The desktop smoke test designs the new element.

## Tests

* Hand check `tests/handcheck/check_dog_legged_stair.py`:
  * each flight set up from the stair's inputs and checked by the staircase hand check's own routes (coordinates, shoelace areas, 1 mm strips, bisection);
  * the riser, the flights and the plan written out; the well's half as a further loaded width;
  * the waist searched again: at the engine's waist both flights and the well pass by hand, 10 mm thinner they do not;
  * the well's strip, its moment of resistance from the stress block by bisection;
  * the bars along over the well by stepping across, the landing's bars across from flight 1's coordinates, the concrete and formwork by the shoelace formula.

  The results:
  * 201 results of the worked example agree.
  * 4545 values of 24 other stairs agree, three failing as expected (a waist entered too thin, a narrow support with T12, the grade for severe exposure).
  * 3 stop states.
  * 4 faulty engines are caught: the well's load left off the flights, the well spanning its clear width alone, the bars across left at the flights' spacing, and the bars along over the well left out.
* Unit tests `tests/unit/test_dog_legged_stair.py` (10):
  * the worked example; the flights from the height; the well shared, against the staircase engine alone;
  * one waist for both flights; the bars across the well; the landing's bars across its whole breadth and the schedule;
  * validation and stops; the flags; the outputs; a sweep of 72 stairs.
* API test `test_dog_legged_stair_goes_through_the_same_life_cycle`:
  * the schema and defaults; a calculation;
  * a riser outside 100 to 250 mm refused (422);
  * the shared life cycle: saving, revision, workbook, DXF.
* The browser walkthrough opens a new dog-legged stair and checks "20 x 150". It enters a first flight of 7, sees flight 1's "T8 @ 150", clears it, sees "T10 @ 110" again, saves the exports and picks the section across the landing from the view list.

## Limits

* Two flights side by side with one mid landing between floors, each simply supported. An open-well stair of three flights round a well is its own element (STR-058, module note 38).
* The flights are alike in width and tread, and one waist serves both and the landing. The beams at the floors and the landing's support are of one width.
* The landing over the well is shared equally; its support at the end is neglected for the well's strip.
* The flights' and the landing's own limits are the staircase's.
* Cl. 33 and the sharing of the well's landing are as commonly published or as practice, pending a printed copy (see the code register).
