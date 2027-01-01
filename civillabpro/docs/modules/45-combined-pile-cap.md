# Module note: RCC pile cap for columns in a line (STR-065, STR-072)

Built 23 December 2026; released in 0.13.0 on 1 January 2027. A new structural element, the **RCC pile cap for two columns** (`combined_pile_cap`, engine 1.0.0), and on the same day extended to three or four columns in a line as the **RCC pile cap for columns in a line** (STR-072, engine 1.1.0; see [Three and four columns](#three-and-four-columns-str-072)). It designs a rectangular cap on 2 to 24 piles in rows under two to four columns on its long axis:
* the piles' group on the loads' resultant, the layout, the plan and the depth;
* the piles' reactions under a rigid cap;
* the cap along as a beam on the lines of piles, with bottom and top bars, and bands across under each column;
* one-way shear with the other column in the free body, punching round each column or both, round the most loaded pile;
* the development of the bars, bearing, and side-face bars in a deep cap.

It is designed to IS 456:2000 (Section 34, footings on piles). The provisions of IS 2911 (Part 1/Sec 2):2010 for the cap are cited to that standard as a whole, as for the single cap (interpretation 165). It is a domain module and a registry entry: the screens, the endpoints, the report, the schedule, the drawing and the take-off are the shared ones.

| Item | State |
|---|---|
| STR-065 a pile cap for two columns | done |
| STR-072 caps for three or four columns in a line | done (engine 1.1.0, interpretation 240) |

## What it does

* **Inputs.**
  * **Column 1 (left)** and **Column 2 (right)**: width (across) and depth (along), bar size, service load, moments along and across.
  * **Columns**: the spacing, centre to centre.
  * **Loading**: the load factor and the unit weight of the cap.
  * **Piles**: the layout ("Fewest piles that carry the load", or one of 14 layouts of 2 to 6 piles in a row in 1 to 3 rows), the diameter, friction or end bearing, the spacing (blank: 3 or 2.5 diameters), the safe load and uplift, the embedment and the piles' bar size.
  * **Size**: the overhang, the depth (blank: the least that passes), the founding depth and the earthwork inputs shared with the other footings (EST-011).
  * **Materials**: grade, steel, exposure, cover (blank: the embedment, 60 mm, 50 mm or Table 16), aggregate, bar size (blank: the smallest that passes).
* **The group and the plan** (interpretation 236). The piles' centroid stands on the resultant of the service loads, e = s_c P_2 / (P_1 + P_2) from column 1, rounded to 25 mm. The cap is symmetric about it: the piles' extent plus a diameter and twice the overhang, and at least 100 mm past the farther column's face, rounded up to 50 mm.
* **The reactions.** Rigid cap: R_i = P/n + M_x x_i / sum x^2 + M_y y_i / sum y^2 about the centroid, with M_x = sum (P_c x_c + M_c). The service reactions, with the cap's weight, are checked against the safe load and uplift.
* **Fewest piles.** By number of piles, 2 to 18; of the layouts with one number that pass, the least concrete. A row along L is passed over under a moment across, and so is a layout where a column's moment across pulls a row under it.
* **Along** (interpretation 237). A beam of the full width on the lines of piles; each column's load and moment spread over its depth. The moments are taken at the columns' faces and at the lines of piles outside them, where the greatest sagging and hogging lie. Bottom bars for the greatest sagging, top bars (the smallest bar that passes) for the greatest hogging, each at least the minimum for slabs, the full length, bent up or down at the ends, and developed beyond every section of their sign for the stress there.
* **Across** (interpretation 237). A band under each column, its depth plus 0.75 d each side (within the bars' reach at the cap's ends and the middle of the gap), carries the column's load and moment across to the rows of piles. Its moment is at the column's face. Outside the bands, the minimum for slabs.
* **Shear** (interpretation 238).
  * Along, at d from each face of each column, from the side away from the column: the piles there shared by Cl. 34.2.4.2, less the other column where it stands on that side; tau_c of the steel in tension. A section within d of the end, or reaching the other column, is not taken. The faces within tau_c,max.
  * Across, in each band at d from the column's face; the face within tau_c,max.
  * Punching at d/2 round each column; where the two perimeters meet, one round both. The load is the columns' less the piles within; on a closed perimeter the moments' share is added (interpretation 133). Round the most heavily stressed pile, the arc within the cap.
* **Other checks**: 300 mm above the piles, the piles' spacing, overhang and embedment, cover, the columns' bars in compression and the piles' in tension within the depth, bearing under each column, and side-face bars in a cap deeper than 750 mm (interpretation 192).
* **Outputs.**
  * The sheet, in nine sections: materials; piles and plan; loads on the piles; bending along; bending across; reinforcement; shear; development; transfer of load.
  * Key results: Piles ("8 (4 x 2) at 1500"), Size L x B x D, Largest pile load, Bars along (bottom and top), Bars across under each column, Punching ratio, Steel, Concrete, Side-face bars.
  * Charts: the moment and shear along the cap.
  * Bar schedule: (a) the bars along, bottom; (b), (c) the bands under columns 1 and 2; (d) the bars across outside the bands, all bent up; (e) the top bars along, bent down; (f), (g) the side-face bars along L and B.
  * Quantities: the concrete of the cap and its formwork; the levelling course, and with a founding depth the excavation and backfill (less both columns below the ground). The piles are measured with the piles.
  * Drawings: the plan with the piles, the columns (C1 and C2, their sizes in the notes), the bars along and the bands; a section along on the line of the columns; a section across through the heavier column, with the side-face bars end on.

## Worked example (the defaults)

* Column 1 500 x 500 with 2500 kN, column 2 600 x 600 with 3500 kN, 3600 apart, no moments.
* Friction piles of 500 mm, safe load 1000 kN; M25, Fe 415, moderate exposure.

The result:
* The resultant is 3600 x 3500 / 6000 = 2100 from column 1, so the columns stand at -2100 and +1500 from the piles' centroid, and the loads have no moment about it.
* Six piles would take 1000 kN each before the cap's weight, so eight: 4 x 2 at 1500. The cap is 3 x 1500 + 800 = 5300 by 1500 + 800 = 2300, and 1100 deep, clear cover 75 (the embedment).
* Each pile takes 791.9 kN in service, with the cap's 335.2 kN; factored, 1125 kN, 2250 kN on each line of two.

| Section along | M (kN m) |
|---|---|
| Left face of column 1 (-2350) | 0 |
| Right face of column 1 (-1850) | -37.5 |
| Line of piles at -750 | -1687.5 (the greatest hogging) |
| Line of piles at +750 | -562.5 |
| Left face of column 2 (+1200) | +787.5 |
| Right face of column 2 (+1800) | +1012.5 (the greatest sagging) |
| Line of piles at +2250 | 0 |

* Bottom bars: 1012.5 kN m at d = 1017 needs less than the minimum, 0.12 percent of 2300 x 1100 = 3036 mm2: 16-T16 @ 140.
* Top bars: 1687.5 kN m at d = 1015 needs 4769 mm2: 16-T20 @ 140, bent down at the ends.
* Bands: under column 1, 3750/2 x (0.75 - 0.25) = 937.5 kN m over 1468 (from the bars' reach at the left end to 0.75 d past the face), 14-T16 @ 110; under column 2, 5250/2 x (0.75 - 0.30) = 1181.25 kN m over 2102, 18-T16 @ 120. Outside them, 10-T16 @ 150.
* One-way shear at d from the inner faces, from the column's side: right of column 1, 0.324 against 0.336 N/mm2 (the top bars); left of column 2, 0.321. The sections at d from the outer faces fall within d of the ends and are not taken.
* Punching: round column 1 the perimeter is cut by the cap's end, 2604.75 kN (3750 less the piles within, 1145.25) over 4118 x 1009, 0.627 against 1.25; round column 2 it is closed, 0.386. Round a pile, 0.550 against 1.25.
* Side-face bars 4-T10 on each face. Bearing 15.0 and 14.6 against 22.5 N/mm2.
* 42 checks pass; the largest utilisation is 0.985 (the minimum steel across). 745.7 kg of steel and 13.409 m3 of concrete.

Other cases:
* **900 and 1100 kN, 2400 apart**: three piles in a row, 3800 x 800 x 1950, 6-T20 along at the bottom and the top. The perimeters meet and lie wholly on the cap's edges, so one-way shear governs. 2 x 2 entered gives 3350 x 2300 x 800, a little more concrete (6.164 against 5.928 m3) on one more pile.
* **Columns 1000 apart, 1500 and 1800 kN**: 2 x 2, 2300 x 2300 x 800, punched as one perimeter round both columns (5910 long, cut by the edges), 0.885 against 1.25.
* **Moments both ways** (300 and -200 kN m along, 150 and 250 across): 4 x 2, 1150 deep; the piles take 717 to 870 kN.
* **Piles pulled** (500 and 700 kN with -800 kN m each, uplift 250, 2 x 2 entered): 1550 deep, the lightest pile -168.7 kN within the uplift, 22-T16 @ 100 top and bottom.
* **4000 and 5000 kN, 4000 apart**: 5 x 2, 6800 x 2300 x 1550; bearing under the 500 x 500 column 1 fails at 1.067, the only check that fails.
* **A moment across on one row** stops the design; **a safe load of 100 kN** stops it with "No layout up to 18 piles carries the loads".

## Three and four columns (STR-072)

Engine 1.1.0, interpretation 240. **Columns** offers two, three or four; columns 3 and 4 have their own groups of inputs, and the spacings 2 to 3 and 3 to 4 appear as they are needed. Every rule of engine 1.0.0 applies to each column, band and pair of neighbours:
* the resultant sum P_k X_k / sum P_k from column 1;
* a band under each column, stopped at the middle of the clear gap to each neighbour, and bars across outside the bands at each end and in each gap;
* one-way shear at d from each face, the loads of every other column on the far side in the free body, a section reaching a column's face not taken;
* punching round each column, or round any chain of columns whose perimeters meet.

Under a long line, rows of six piles fall short of the outer columns, which then stand on cantilevers whose whole load crosses the shear section. So "fewest piles" tries rows of up to min(max(floor(X / s) + 2, 6), 8) piles, X between the outer columns' centres. Two columns closer than 5 s (7500 mm at 1500) try rows of six as before.

* **Three columns** (the defaults with column 3 500 x 500 with 2500 kN, 3600 from column 2): the resultant (3500 x 3600 + 2500 x 7200) / 8500 = 3600, on column 2. 5 x 2 at 1500, 7900 x 2300 x 1550: columns 1 and 3 stand 600 beyond the end lines of piles, so the cap hogs throughout, -2250 kN m over the end lines and -4050 over the lines at +-1500: 17-T25 @ 130 on top, the bottom bars the minimum, 22-T16 @ 100. Bands 17, 28 and 17-T16 @ 100. One-way shear 1200 kN at each of the four inner sections, 0.357 against 0.359 N/mm2. Punching round column 2, 5250 less its two piles within (2550), 0.225 against 1.25. 51 checks pass; 1701 kg of steel, 28.164 m3 of concrete.
* **Four columns** (column 4 also 500 x 500 with 2500 kN, 3600 from column 3): rows of up to eight. Rows of six stop: no depth up to 3 m passes, because one-way shear fails. 7 x 2 at 1500, 11850 x 2300 x 1350, the piles 847 to 856 kN; 19-T16 @ 110 bottom, 22-T32 @ 100 top; bands 16, 21, 20 and 13-T16 @ 120; 61 checks pass.
* **Three columns 1000 apart** (1500, 1800, 1500 kN): 3 x 2, 3800 x 2300 x 800; the three perimeters meet in a chain and are punched as one, 0.862 against 1.25; every one-way section reaches a neighbour's face or lies within d of an end.
* **Four columns at 3000**, all 2500 kN: 6 x 2, 9700 x 2300 x 1100.

## Limits

* Two, three or four rectangular columns on the cap's long axis, one load case of service loads and moments. Lateral loads, negative skin friction and the group's settlement are not covered. Columns off the axis, or more than four, are not covered.
* One group of piles under the whole line, rigid; separate groups under each column joined by a tie beam are not designed (interpretation 240 lists this to cross-check).
* Rows at one spacing; the cap symmetric about the piles' centroid; uniform depth and no shear reinforcement.
* Rigid cap; the beam along and the bands across (interpretation 237). Deep-beam action (Cl. 29) and strut-and-tie models are not used, so a short, deep cap is designed as a beam.
* No top bars across, so a row of piles in tension under a column is refused.
* Fewest piles governs; enter a layout to compare a wider, shallower cap.

## Tests

* Hand check `tests/handcheck/check_combined_pile_cap.py`: the worked example (175 values) and 31 other cases (5235 values, ten of them for three or four columns), the take-off of 4 cases (53 values) and 4 stop states, by independent routes: the reactions by Cramer's rule, the moments from the right-hand free body and sampled every 5 mm, the rows' shares by the normal equations, steel by bisection, the shear from the column's side, the perimeters that meet grouped by testing every pair, the union's perimeter by inclusion and exclusion over every subset of the rectangles and J_c in closed form, the arc sampled; the depth, the bar and the layout searched again, the most piles along by counting those that fit. 12 planted faults are caught, four of them of three or four columns (the bands not stopped at the gaps, the resultant of the first two columns, rows of six only, the far side's shear with two columns only).
* `tests/unit/test_combined_pile_cap.py` (19 tests): the worked examples of two and three columns by hand, layouts, reactions, the beam's statics, the outline of two and of three perimeters, punching as one round two and round three, fewest piles and the most piles along, four columns, entered depth and layout, uplift, refusals and stops, the bands' reach, the outputs, a sweep of 96 caps of two columns and one of 32 of three and four.
* `tests/api/test_structural.py`: the element's schema with the columns' choice, calculate for two, three and four columns, a stop and two refusals, save, revise, approve, PDF, workbook and DXF.
* The walkthrough opens the element and waits for "8 (4 x 2) at 1500"; the desktop smoke test designs it.
