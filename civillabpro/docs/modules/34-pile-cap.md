# Module note: RCC pile cap (STR-021, STR-051, STR-050)

Built 17 December 2026; released in 0.12.0 on 21 December 2026. Top bars and side-face bars added on 22 December 2026 (STR-051, engine 1.1.0); three piles in a triangle on 22 December 2026 (STR-050, engine 1.2.0). A new structural element, the **RCC pile cap** (`pile_cap`, engine 1.2.0). It designs a rectangular cap on 2 to 16 piles under one column: the layout, the plan and the depth; the piles' reactions under a rigid cap; bending at the column faces and, on two and four piles, the ties of a truss; one-way shear, the shear at the faces, and punching round the column and round each pile; and the development of the cap's, the column's and the piles' bars. The cap is designed to IS 456:2000 (Section 34, footings on piles). The provisions of IS 2911 (Part 1/Sec 2):2010 for the cap are cited to that standard as a whole (interpretation 165).

| Item | State |
|---|---|
| STR-021 pile cap (truss and bending methods) | done |
| STR-051 top bars where piles in tension bend the cap upward; side-face bars in deep caps | done |
| STR-050 three piles in a triangle, the cap's corners cut | done |
| STR-065 caps for two columns | done: a separate element, the pile cap for two columns ([note 45](45-combined-pile-cap.md)), since STR-072 the pile cap for columns in a line (two to four) |

## What it does

* **Inputs.**
  * **Column**: its width b_c (in the plane of B) and depth D_c (in the plane of L), and its bar size.
  * **Loading**: the service axial load, the service moments in the planes of L and B, the load factor, and the unit weight of the cap.
  * **Piles**:
    * **Pile layout**: "Fewest piles that carry the load" (the default), or one of two or three in a row, three in a triangle, 2 x 2, five (a square's corners and its centre), 3 x 2, 3 x 3, 4 x 3 and 4 x 4.
    * The pile diameter; friction or end-bearing piles; the spacing (blank: 3 diameters for friction piles, 2.5 for end-bearing).
    * The safe load in compression and the safe uplift (nought: no pile may be in tension).
    * How far the piles are embedded in the cap, and the piles' bar size.
  * **Size**: the overhang beyond the outer piles' faces; the depth D (blank: the least that passes); the founding depth (blank: excavation and backfill are not measured).
  * **Materials**: grade, steel, exposure, clear cover (blank: from the rules below), aggregate size, bar size (blank: the smallest that passes).
* **The plan** (interpretation 160). The piles' extent, plus one pile diameter and twice the overhang each way, and not less than the column with 100 mm beyond each face. The column stands at the centre.
* **The piles' reactions** (interpretation 160). The cap is rigid: R = P/n + M_L x / sum x^2 + M_B y / sum y^2. The service reactions include the cap's weight and are checked against the safe load and the uplift. The factored reactions take the column's loads only.
* **Fewest piles.** It tries 2, 4, 5, 6, 9, 12 and 16 piles in turn and takes the first layout that carries the service loads and passes at its least depth. A row of piles along L cannot take a moment in the plane of B, so it is skipped; where it was chosen, the design stops.
* **Bending** (Cl. 34.2.3). At each column face, from each pile's reaction at its centre. The limiting moment is checked. Under moments, piles in tension can bend the cap the other way at the lighter face: top bars are then designed for it (STR-051, below).
* **The truss on two and four piles** (interpretation 161).
  * A strut runs from a quarter of the column's dimension from its centre to each pile, at a lever arm d. The bottom bars of each row are its tie: T = R_u (|x| - a/4) / d.
  * The bars within 1.5 pile diameters of a row make up its tie. The steel is the larger of bending and the ties.
* **Steel** (Cl. 34.3.1, 26.5.2.1, 26.3.3). Uniform across the cap, at least the minimum for slabs, with the spacing checked.
* **Top bars** (interpretation 191; STR-051). Only where a face hogs. They are designed for that moment, uniform across the cap, at one bar size (the smallest that passes). They lie inside the bottom bars' legs and are bent down at both ends to the bottom mats. The shear on that side is checked against tau_c of the top bars, and their development beyond the face is checked.
* **Side-face bars** (Cl. 26.5.1.3; interpretation 192; STR-051). In a cap deeper than 750 mm: 0.05 percent of D times a web taken as the cap's least side, at most 500 mm, on each face. They are at most 300 mm apart, between the bottom mats and the top cover or mats, of 10, 12 or 16 mm, whichever gives the least area.
* **Shear** (interpretations 162 and 163).
  * One-way shear at d from the column faces, the piles' reactions shared by Cl. 34.2.4.2. The shear at the faces themselves is held within tau_c,max (Table 20).
  * Punching round the column at d/2. Where the perimeter reaches past the cap's edges, it is cut there and the moments add no share.
  * Punching round each pile, on the arc of its perimeter within the cap, with k_s = 1. The most heavily stressed pile is reported.
* **Development** (interpretation 164).
  * The bottom bars are bent up at both ends to the top cover. Each bar develops the stress it carries at the face, and each tie its force beyond its outer pile's centre, by the straight run, the bend (8 diameters) and the leg.
  * The column's bars are developed in compression and the piles' bars in tension, within the cap's depth.
* **Other checks.**
  * 300 mm of cap above the piles (Cl. 34.1.2).
  * The spacing of the piles; the overhang beyond them; the piles' embedment.
  * Cover: the greatest of the embedment, 60 mm, 50 mm and Table 16. Check `cover_piles` fails an entered cover that is less than the embedment.
  * Bearing at the column's base (Cl. 34.4), with the dowels at least 0.5 percent of the column's area.
* **Outputs.**
  * The sheet, in eight sections:
    1. Materials and durability.
    2. Piles and plan.
    3. Loads on the piles.
    4. Bending and the truss.
    5. Reinforcement.
    6. Shear.
    7. Development of the bars.
    8. Transfer of load.
  * Key results: Piles ("4 (2 x 2) at 1500"), Size L x B x D, Largest pile load, Bars along L, Bars along B, Top bars (where there are any), Punching ratio, Steel, Concrete, Side-face bars (in a deep cap).
  * Bar schedule:
    * (a) the bars along L, the bottom layer, and (b) the bars along B on them, both bent up at the ends;
    * then, where there are any: the top bars along L and along B, bent down at the ends; and the side-face bars along L and along B, straight, on two faces each.
    The column's dowels and the piles' bars are scheduled with those members, and the schedule's notes say so.
  * Quantities: the concrete of the cap (the pile heads not deducted) and the formwork to its four sides. The levelling course and, with a founding depth, the excavation and backfill are measured too; the course's thickness and margin, a working space and side slopes are inputs (EST-011, interpretation 214), the triangle cap's pit widened with mitred corners. The piles are measured with the piles.
  * Drawings: the plan with the piles and both layers of bars; a section along L and one along B, showing the bars' legs, the top bars and side-face bars where there are any, and the piles' embedment.

Worked example (the defaults):
* A 500 x 500 column with 3000 kN service load and no moments, on friction piles of 500 mm diameter.
* Safe load 1000 kN per pile; M25, Fe 415, moderate exposure.

The result:
* Four piles at 1500 (2 x 2). Cap 2300 x 2300 x 800, clear cover 75 (the embedment).
* Each pile takes 776.5 kN in service, including the cap's 105.8 kN. Factored, each takes 1125 kN.

| | Bars along L (lower) | Bars along B (upper) |
|---|---|---|
| d | 715 | 695 |
| M at the face (kN m) | 1125 | 1125 |
| A_s for bending (mm2) | 4571 | 4717 |
| Tie T (kN), each row | 983.4 | 1011.7 |
| A_s for the ties (mm2) | 5447 | 5604 |
| Bars | 18-T20 @ 120 | 18-T20 @ 120 |

The ties govern.
* Punching round the column: 1.215 against 1.25 N/mm2. Round a pile: 0.876 against 1.25.
* Bearing: 18.0 against 22.5 N/mm2.
* The cap is 800 deep, so it has side-face bars: 0.0005 x 500 x 800 = 200 mm2 on each face. They rise from the bottom mats (115) to the top cover (725), at most 300 apart, so at least two bars are needed: 2-T12 (226 mm2), 203 apart.
* 35 checks pass; the largest utilisation is 0.992.
* 312.4 kg of steel (297.4 of the bottom bars and 15.0 of the side-face bars) and 4.232 m3 of concrete.

Other cases:
* **1200 kN**: "fewest piles" takes two piles at 1500. The cap is 2300 x 800 x 950, with 6-T20 along L, 9-T20 @ 260 across and 4-T10 on each face; 29 checks pass.
* **300 kN m in the plane of L**: the cap deepens to 850 (its weight 112.4 kN), the piles take 878.1 and 678.1 kN in service, and the bars are 20-T20 @ 110 each way.
* **6000 kN on a 750 column**: nine piles (3 x 3), 3800 x 3800 x 1250, 27-T20 @ 130 each way; one-way shear across B (0.987) sets the depth.
  * On a 600 column the cap passes but bearing fails at 1.111: the column needs to be larger.
* **Five piles, 4200 kN on a 600 column**: the square's side is 2150 (1500 x root 2 rounded up to 50), the cap is 2950 x 2950 x 950, and it is designed by bending alone.

## Top and side-face bars (STR-051)

Worked example: the defaults with 1200 kN, 1200 kN m in the plane of L and a safe uplift of 250 kN, on 2 x 2 piles.
* Factored, the piles take 1.5 (300 + 400) = 1050 kN on the heavier side and 1.5 (300 - 400) = -150 kN on the lighter side. In service the lighter piles take -73.6 kN, within the uplift.
* At the lighter face of the column the two piles in tension, 500 mm beyond it, give M_top = 2 x 150 x 0.5 = 150 kN m. That face hogs, so top bars are designed along L.
* The smallest bar that passes is T12, at d = 800 - 75 - 6 = 719. 150 kN m needs 582 mm2, but the spacing is at most 3d or 300, so the bars are 9-T12 @ 260 (1018 mm2).
* They lie inside the bottom bars' legs and are bent down to the bottom mats: A = 2300 - 150 - 40 = 2110, legs 610, cutting length 3285.
* Their development beyond the face needs 276 mm against 1391 available. The shear on that side at d from the face is 18.6 kN (the piles' centres 219 within the section, shared 0.062 each), 0.011 against 0.29 N/mm2.
* The cap stays 2300 x 2300 x 800, with bars along B of 17-T20 @ 130. The side-face bars are 1-T16 on each face (201 mm2, the least area), 299 up the face between the bottom mats and the top mat.
* 38 checks pass, the largest utilisation 0.997. 328.8 kg of steel.

Engine 1.0.0 failed this cap (check `sagging`) and warned that top bars must be designed by hand.

Other cases:
* **Moments both ways** (1300 kN m each, 1200 kN, uplift 600, safe load 1400): one corner pile takes -850 kN factored. Both faces hog by 200 kN m, so there are top bars both ways, 9-T12 @ 260 along L (d 819) and under them along B (d 807). The cap deepens to 900, with 16-T25 @ 140 below and 2-T12 on each face; 44 checks pass.
* **Two piles pulled apart** (600 kN, 700 kN m, 2 x 1, depth 1100 entered): the pile in tension gets top bars along L. Engine 1.0.0 also gave the bars along B a small tie from that pile, its negative reaction times a negative arm. Engine 1.1.0 gives a strut only to a pile in compression beyond a quarter of the column (interpretation 161).

## Three piles in a triangle (STR-050)

Three piles stand at the corners of an equilateral triangle, P1 and P2 along L and P3 on the B axis, the column at the centroid (interpretation 206). "Fewest piles" tries the triangle after two piles. The cap's outline is the practice one: the piles' triangle with its sides moved out by t = D_p/2 + the overhang, and its corners cut square to the medians t beyond the piles, a hexagon. The bottom bars are three bands, one over each pair of piles, bent up at both ends; a mesh at the minimum for slabs lies above them. The truss's ties, and bending on twelve sections every 30 degrees, size the bands; shear is checked on the same twelve sections.

Worked example: the defaults with 2500 kN and three piles in a triangle.
* s = 1500, h = 1299.0; the piles at (-750, -433.0), (750, -433.0) and (0, 866.0). t = 250 + 150 = 400, so the long sides are 1962, the cuts 462, and the cap 2424 x 2099, 3.3285 m2.
* With its own weight, 74.9 kN at 900 deep, each pile takes 858.3 kN in service. Factored, each takes 1250 kN.
* d = 900 - 75 - 2.5 x 20 = 775, to the highest band. Each band is within w = min(1.5 x 500, 400 - 75 - 10) = 315 of its piles' line.
* The truss: at P1 the strut's thrust is 1250 (-625, -308) / 775 kN; resolved onto the sides there, 721.2 kN on P1-P2 and 573.6 kN on P3-P1. At P3 it is radial: 690.1 kN on each side. The largest tie, 721.2 kN on P1-P2, needs 1998 mm2.
* Bending: the section square to 90 degrees, at the column toward P3, carries 1250 x (866.0 - 250) = 770.0 kN m across a chord of 1635. That is 2861 mm2, carried by the bands P2-P3 and P3-P1 at cos 30 degrees each, 1652 mm2 a band. The tie governs.
* The bands are 7-T20 @ 100 (2199 mm2, utilisation 0.91). The mesh is T12 @ 100 each way, 1131 mm2/m against 0.12 percent of 900 (1080).
* One-way shear sets the depth. At 850 it fails on the section square to 90 degrees: P3's reaction lies beyond the section at d, and only the two bands to it cross the section. At 900 that section, 1025 from the centre and 740 long, carries 227.6 kN: 0.397 against 0.542 N/mm2.
* Punching round the column is 0.799 against 1.250 N/mm2, and round a pile 1.053 (0.84). The bands are developed beyond the piles' centres in 732 of the 872 available.
* 25 checks pass; the largest utilisation is 0.995 (the side-face bars, 2-T12 on each of the six faces).
* 239.9 kg of steel and 2.996 m3 of concrete, against 279.4 kg and 4.232 m3 on four piles (2300 x 2300 x 800). Founded at 1500, the levelling course is 0.337 m3 and the excavation 7.083 m3.

Other cases:
* **2000 kN, fewest piles**: three, 850 deep, 6-T20 @ 120 bands and T12 @ 110 mesh; 204.8 kg and 2.829 m3, against 228.0 kg and 4.232 m3 on four.
* **1200 kN with 50 kN m across** (fewest piles): two in a row cannot take a moment across, and four were taken before; now three, 800 deep.
* **A moment loads P2** (1800 kN, 600 kN m along L, safe load 1300): sections square to 0 degrees govern, 1000 deep.
* **A column 1500 x 1500**: t grows so that the column and 100 mm lie within; the cap is 3181 x 2755 x 800.
* **A pile in tension** (1500 kN, 900 kN m, uplift 300): the triangle is refused where chosen; under "fewest piles" four piles are taken.

## How it is built

* `structural/domain/pile_cap.py`:
  * `PileCapInput`;
  * `Layout` and `make_layout` (the piles set out), `default_spacing`, `reactions`;
  * `share` (Cl. 34.2.4.2), `beyond_rectangle` (a pile's distance beyond the punching perimeter), `arc_within` (a pile's punching perimeter within the cap);
  * `bar_positions` and `bars_on_lines` (the bars in each tie);
  * `trial` (one depth and bar: every check), `least_depth`, `select_section`, `design_pile_cap`;
  * `hogging` (the top bars' moment), `Top` (the top bars of a direction, at one bar size), `side_face_bars` and `Side` (STR-051, engine 1.1.0).
  * The triangle's layout and outline in `make_layout`, and `finish` handed to the triangle's module once the reactions are known (engine 1.2.0).
  It reuses `app/engineering` for flexure, Table 19, development lengths and punching (`punching.py`, with the moment share of interpretation 133).
* `structural/domain/pile_cap_triangle.py` (STR-050): `piles`, `outline` and `offset` (the plan); `thrust` and `node_ties` (the truss); `crossing` (the bands between piles either side of a section, for bending) and `bands_across` (the bands whose bars cross it, for shear); `trial` (one depth and bar), `plan_step` and `finish` (the sheet, reinforcement, data and outputs).
* `app/engineering/polygon.py` (STR-050): a convex polygon as half-planes, with its corners, area, perimeter, a line's chord, a segment clipped to it, the arc of a circle within it, and the largest rectangle like a column within it.
* `structural/domain/pile_cap_detailing.py`: the bar schedule (summed by bar size), the quantities (with `earthwork` from the footings) and the three drawings. The sections draw the top bars and the side-face bars where there are any.
* A registry entry, "RCC pile cap", and IS 2911 (Part 1/Sec 2):2010 in the standards catalogue. The clause index (`cited.py`) now reads a module's constants naming a standard, so the steps cited to `PILES` are indexed under IS 2911.
* No endpoint, table, screen or migration.
* The desktop smoke test opens the new element.

## Tests

* Hand check `tests/handcheck/check_pile_cap.py`, by its own routes:
  * The reactions as the plane that balances the load and both moments, solved by Cramer's rule.
  * The moments by integrating the shear diagram from the face.
  * The steel by bisection on the stress block.
  * Table 19 written out, and the SP 16 closed form within 3 percent.
  * The ties from the strut's angle.
  * The share on a clamped distance.
  * Each pile's arc by sampling the circle at 7200 points.
  * The top bars: the hogging moment by integrating the shear diagram from the lighter face, the bar size searched again from 12 mm, the shear and development on that side. The side-face bars by trying each size.
  * The depth, bar and layout searched again: 50 mm less fails with every bar, a smaller bar fails at its depth, and every layout with fewer piles fails.

  The results:
  * 111 results of the worked example agree.
  * 2445 values of 24 other caps agree. Six of them have piles in tension and top bars, and one fails as expected (a cover less than the embedment).
  * 36 take-off values of 4 caps, the schedule's top and side-face bars and the steel included, and 3 stop states.
  * 6 faulty engines are caught: the piles shared by their centres alone, every bar counted in the ties, the whole circle round a corner pile, the moments left out of the reactions, no top bars where a face hogs (engine 1.0.0), and the side-face bars from the cap's whole width.
* Unit tests `tests/unit/test_pile_cap.py` (17 before STR-050):
  * the worked example; the layouts and plans; the reactions balancing the load and moments;
  * the share and the distance beyond the perimeter; the arc within the cap; the bars in each tie;
  * "fewest piles"; moments; piles in tension and their top bars (the moment, the bar, the development and shear by hand, both ways, no tie from a pile in tension); side-face bars only in deep caps, and a narrow cap's web; one-way shear governing a 3 x 3 cap; wide spacing;
  * an entered depth and bar; the IS 2911 checks; refusals and stops; the outputs;
  * a sweep of 96 caps.
* API test `test_pile_cap_goes_through_the_same_life_cycle`:
  * the schema and defaults (engine 1.1.0); a calculation with its side-face bars, two piles at 1200 kN, and a cap with top bars;
  * the spacing refused where it is not more than the pile diameter (422);
  * the shared life cycle: saving, revision, workbook, DXF.
* The browser walkthrough opens a new pile cap and checks the key result "4 (2 x 2) at 1500". It then enters 1200 kN, sees "2 (2 x 1) at 1500", and returns to 3000.
* The triangle (STR-050):
  * Hand check `tests/handcheck/check_pile_cap_triangle.py`, by its own routes: the piles on their circle; the outline built corner by corner from each pile, its area and perimeter in closed form, t for a large column by bisection; a chord by intersecting the six edges; the ties by the sine rule; the bands crossing a section by sampling them; the moments, steel, Table 19, arcs and side-face bars as the rectangular check. 266 results of the worked example agree; 5601 values of 22 other caps (two fail as expected); 39 take-off values of 3 caps; 2 stop states; 5 faulty engines caught: the corners not cut, every band counted on every section, the strut from the column's centre, the column's four faces only, and for shear only the bands between piles either side.
  * `check_pile_cap.py` now tries the triangle, by this check, before four piles under "fewest piles".
  * Unit tests (22 in all): the plan, the worked example by hand (the ties at P1 and P3, the moments and the bands counted on sections at 0, 90 and 270 degrees, the mesh, the schedule, the views), the search and the refusals, the bands crossing a section, and the polygon helpers. The sweep of 96 caps now includes triangles.
  * The API test calculates a triangle and saves one with its PDF, workbook and DXF. The browser walkthrough enters 2000 kN and sees "3 (triangle) at 1500".
* `tests/api/test_transfer.py` used `pile_cap` as its example of an element with no designer; it now uses `raft`.

## Limits

* One column at the cap's centre. The piles are in rows and columns at one spacing, or five, under a rectangular cap; or three in an equilateral triangle, P3 on the B axis, under a cap with its corners cut.
* Caps for two columns are the separate element of [note 45](45-combined-pile-cap.md) (STR-065); three or more columns are STR-072.
* On three piles the bands are alike, sized for the worst, and there are no top bars: a pile in tension is refused (interpretation 206).
* Vertical load and moments only. Lateral loads on the piles, and the piles themselves, are not designed.
* The bars are uniform across the cap. Top bars are given only where a face hogs, and the punching round a pile in tension is not checked (interpretation 191).
* Side-face bars take the web as at most 500 mm thick (interpretation 192); IS 456 asks them of beams.
* The truss is used on two and four piles only (interpretation 161). The stresses at the struts' ends are not checked; the punching and face-shear checks cover the concrete there.
* IS 2911 and the pile-cap clauses of IS 456 are as commonly published, pending a printed copy (see the code register).
