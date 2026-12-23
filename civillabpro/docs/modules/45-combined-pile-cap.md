# Module note: RCC pile cap for two columns (STR-065)

Built 23 December 2026. A new structural element, the **RCC pile cap for two columns** (`combined_pile_cap`, engine 1.0.0). It designs a rectangular cap on 2 to 18 piles in rows under two columns on its long axis:
* the piles' group on the loads' resultant, the layout, the plan and the depth;
* the piles' reactions under a rigid cap;
* the cap along as a beam on the lines of piles, with bottom and top bars, and bands across under each column;
* one-way shear with the other column in the free body, punching round each column or both, round the most loaded pile;
* the development of the bars, bearing, and side-face bars in a deep cap.

It is designed to IS 456:2000 (Section 34, footings on piles). The provisions of IS 2911 (Part 1/Sec 2):2010 for the cap are cited to that standard as a whole, as for the single cap (interpretation 165). It is a domain module and a registry entry: the screens, the endpoints, the report, the schedule, the drawing and the take-off are the shared ones.

| Item | State |
|---|---|
| STR-065 a pile cap for two columns | done |
| STR-072 caps for three or more columns in a line | open (later) |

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

## Limits

* Two rectangular columns on the cap's long axis, one load case of service loads and moments. Lateral loads, negative skin friction and the group's settlement are not covered. Caps for three or more columns are STR-072.
* Rows at one spacing; the cap symmetric about the piles' centroid; uniform depth and no shear reinforcement.
* Rigid cap; the beam along and the bands across (interpretation 237). Deep-beam action (Cl. 29) and strut-and-tie models are not used, so a short, deep cap is designed as a beam.
* No top bars across, so a row of piles in tension under a column is refused.
* Fewest piles governs; enter a layout to compare a wider, shallower cap.

## Tests

* Hand check `tests/handcheck/check_combined_pile_cap.py`: the worked example (175 values) and 21 other cases (3053 values), the take-off of 4 cases (53 values) and 3 stop states, by independent routes: the reactions by Cramer's rule, the moments from the right-hand free body and sampled every 5 mm, the rows' shares by the normal equations, steel by bisection, the shear from the column's side, the punching perimeter as per(A) + per(B) - per(A and B) and J_c in closed form, the arc sampled; the depth, the bar and the layout searched again. 8 planted faults are caught.
* `tests/unit/test_combined_pile_cap.py` (13 tests): the worked example by hand, layouts, reactions, the beam's statics, the outline of two perimeters, punching as one, fewest piles, entered depth and layout, uplift, refusals and stops, the bands' reach, the outputs, and a sweep of 96 caps.
* `tests/api/test_structural.py`: the element's schema, calculate, a stop and a refusal, save, revise, approve, PDF, workbook and DXF.
* The walkthrough opens the element and waits for "8 (4 x 2) at 1500"; the desktop smoke test designs it.
