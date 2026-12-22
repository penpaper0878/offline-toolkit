# Module note: RCC pile cap (STR-021, STR-051)

Built 17 December 2026; released in 0.12.0 on 21 December 2026. Top bars and side-face bars added on 22 December 2026 (STR-051, engine 1.1.0). A new structural element, the **RCC pile cap** (`pile_cap`, engine 1.1.0). It designs a rectangular cap on 2 to 16 piles under one column: the layout, the plan and the depth; the piles' reactions under a rigid cap; bending at the column faces and, on two and four piles, the ties of a truss; one-way shear, the shear at the faces, and punching round the column and round each pile; and the development of the cap's, the column's and the piles' bars. The cap is designed to IS 456:2000 (Section 34, footings on piles). The provisions of IS 2911 (Part 1/Sec 2):2010 for the cap are cited to that standard as a whole (interpretation 165).

| Item | State |
|---|---|
| STR-021 pile cap (truss and bending methods) | done |
| STR-051 top bars where piles in tension bend the cap upward; side-face bars in deep caps | done |

## What it does

* **Inputs.**
  * **Column**: its width b_c (in the plane of B) and depth D_c (in the plane of L), and its bar size.
  * **Loading**: the service axial load, the service moments in the planes of L and B, the load factor, and the unit weight of the cap.
  * **Piles**:
    * **Pile layout**: "Fewest piles that carry the load" (the default), or one of two or three in a row, 2 x 2, five (a square's corners and its centre), 3 x 2, 3 x 3, 4 x 3 and 4 x 4.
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
  * Quantities: the concrete of the cap (the pile heads not deducted) and the formwork to its four sides. The levelling course and, with a founding depth, the excavation and backfill are measured too. The piles are measured with the piles.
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

## How it is built

* `structural/domain/pile_cap.py`:
  * `PileCapInput`;
  * `Layout` and `make_layout` (the piles set out), `default_spacing`, `reactions`;
  * `share` (Cl. 34.2.4.2), `beyond_rectangle` (a pile's distance beyond the punching perimeter), `arc_within` (a pile's punching perimeter within the cap);
  * `bar_positions` and `bars_on_lines` (the bars in each tie);
  * `trial` (one depth and bar: every check), `least_depth`, `select_section`, `design_pile_cap`;
  * `hogging` (the top bars' moment), `Top` (the top bars of a direction, at one bar size), `side_face_bars` and `Side` (STR-051, engine 1.1.0).
  It reuses `app/engineering` for flexure, Table 19, development lengths and punching (`punching.py`, with the moment share of interpretation 133).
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
* Unit tests `tests/unit/test_pile_cap.py` (17):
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
* `tests/api/test_transfer.py` used `pile_cap` as its example of an element with no designer; it now uses `raft`.

## Limits

* One column at the cap's centre. The piles are in rows and columns at one spacing, or five; the cap is rectangular.
* Three piles in a triangle are not covered, nor are caps for two or more columns.
* Vertical load and moments only. Lateral loads on the piles, and the piles themselves, are not designed.
* The bars are uniform across the cap. Top bars are given only where a face hogs, and the punching round a pile in tension is not checked (interpretation 191).
* Side-face bars take the web as at most 500 mm thick (interpretation 192); IS 456 asks them of beams.
* The truss is used on two and four piles only (interpretation 161). The stresses at the struts' ends are not checked; the punching and face-shear checks cover the concrete there.
* IS 2911 and the pile-cap clauses of IS 456 are as commonly published, pending a printed copy (see the code register).
