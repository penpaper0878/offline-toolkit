# Module note: RCC pile cap (STR-021)

Built 17 December 2026; released in 0.12.0 on 21 December 2026. A new structural element, the **RCC pile cap** (`pile_cap`, engine 1.0.0). It designs a rectangular cap on 2 to 16 piles under one column: the layout, the plan and the depth; the piles' reactions under a rigid cap; bending at the column faces and, on two and four piles, the ties of a truss; one-way shear, the shear at the faces, and punching round the column and round each pile; and the development of the cap's, the column's and the piles' bars. The cap is designed to IS 456:2000 (Section 34, footings on piles). The provisions of IS 2911 (Part 1/Sec 2):2010 for the cap are cited to that standard as a whole (interpretation 165).

| Item | State |
|---|---|
| STR-021 pile cap (truss and bending methods) | done |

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
* **Bending** (Cl. 34.2.3). At each column face, from each pile's reaction at its centre. The limiting moment is checked; under moments a pile in tension can bend the cap the other way (check `sagging`), and a warning says top bars are not designed.
* **The truss on two and four piles** (interpretation 161).
  * A strut runs from a quarter of the column's dimension from its centre to each pile, at a lever arm d. The bottom bars of each row are its tie: T = R_u (|x| - a/4) / d.
  * The bars within 1.5 pile diameters of a row make up its tie. The steel is the larger of bending and the ties.
* **Steel** (Cl. 34.3.1, 26.5.2.1, 26.3.3). Uniform across the cap, at least the minimum for slabs, with the spacing checked.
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
  * Key results: Piles ("4 (2 x 2) at 1500"), Size L x B x D, Largest pile load, Bars along L, Bars along B, Punching ratio, Steel, Concrete.
  * Bar schedule: (a) the bars along L, the bottom layer, and (b) the bars along B on them, both bent up at the ends. The column's dowels and the piles' bars are scheduled with those members, and the schedule's notes say so.
  * Quantities: the concrete of the cap (the pile heads not deducted) and the formwork to its four sides. The levelling course and, with a founding depth, the excavation and backfill are measured too. The piles are measured with the piles.
  * Drawings: the plan with the piles and both layers of bars; a section along L and one along B, showing the bars' legs and the piles' embedment.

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
* 33 checks pass; the largest utilisation is 0.992.
* 297.4 kg of steel and 4.232 m3 of concrete.

Other cases:
* **1200 kN**: "fewest piles" takes two piles at 1500. The cap is 2300 x 800 x 950, with 6-T20 along L and 9-T20 @ 260 across; 27 checks pass.
* **300 kN m in the plane of L**: the cap deepens to 850 (its weight 112.4 kN), the piles take 878.1 and 678.1 kN in service, and the bars are 20-T20 @ 110 each way.
* **6000 kN on a 750 column**: nine piles (3 x 3), 3800 x 3800 x 1250, 27-T20 @ 130 each way; one-way shear across B (0.987) sets the depth.
  * On a 600 column the cap passes but bearing fails at 1.111: the column needs to be larger.
* **Five piles, 4200 kN on a 600 column**: the square's side is 2150 (1500 x root 2 rounded up to 50), the cap is 2950 x 2950 x 950, and it is designed by bending alone.

## How it is built

* `structural/domain/pile_cap.py`:
  * `PileCapInput`;
  * `Layout` and `make_layout` (the piles set out), `default_spacing`, `reactions`;
  * `share` (Cl. 34.2.4.2), `beyond_rectangle` (a pile's distance beyond the punching perimeter), `arc_within` (a pile's punching perimeter within the cap);
  * `bar_positions` and `bars_on_lines` (the bars in each tie);
  * `trial` (one depth and bar: every check), `least_depth`, `select_section`, `design_pile_cap`.
  It reuses `app/engineering` for flexure, Table 19, development lengths and punching (`punching.py`, with the moment share of interpretation 133).
* `structural/domain/pile_cap_detailing.py`: the bar schedule, the quantities (with `earthwork` from the footings) and the three drawings.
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
  * The depth, bar and layout searched again: 50 mm less fails with every bar, a smaller bar fails at its depth, and every layout with fewer piles fails.

  The results:
  * 104 results of the worked example agree.
  * 1761 values of 19 other caps agree, two of them failing as expected (a pile in tension bending the cap upward, a cover less than the embedment).
  * 17 take-off values of 3 caps, and 3 stop states.
  * 4 faulty engines are caught: the piles shared by their centres alone, every bar counted in the ties, the whole circle round a corner pile, and the moments left out of the reactions.
* Unit tests `tests/unit/test_pile_cap.py` (16):
  * the worked example; the layouts and plans; the reactions balancing the load and moments;
  * the share and the distance beyond the perimeter; the arc within the cap; the bars in each tie;
  * "fewest piles"; moments; piles in tension; one-way shear governing a 3 x 3 cap; wide spacing;
  * an entered depth and bar; the IS 2911 checks; refusals and stops; the outputs;
  * a sweep of 96 caps.
* API test `test_pile_cap_goes_through_the_same_life_cycle`:
  * the schema and defaults; a calculation, and two piles at 1200 kN;
  * the spacing refused where it is not more than the pile diameter (422);
  * the shared life cycle: saving, revision, workbook, DXF.
* The browser walkthrough opens a new pile cap and checks the key result "4 (2 x 2) at 1500". It then enters 1200 kN, sees "2 (2 x 1) at 1500", and returns to 3000.
* `tests/api/test_transfer.py` used `pile_cap` as its example of an element with no designer; it now uses `raft`.

## Limits

* One column at the cap's centre. The piles are in rows and columns at one spacing, or five; the cap is rectangular.
* Three piles in a triangle are not covered, nor are caps for two or more columns.
* Vertical load and moments only. Lateral loads on the piles, and the piles themselves, are not designed.
* Bottom bars only. Top bars for a cap bent upward by piles in tension, and side-face bars in deep caps, are not designed: a warning says so where piles are in tension.
* The truss is used on two and four piles only (interpretation 161). The stresses at the struts' ends are not checked; the punching and face-shear checks cover the concrete there.
* IS 2911 and the pile-cap clauses of IS 456 are as commonly published, pending a printed copy (see the code register).
