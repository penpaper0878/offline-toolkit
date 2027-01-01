# Module note: the slab panels' deflection and crack width by calculation (STR-070)

Built 23 December 2026, released in 0.13.0 on 1 January 2027: slab panels engine 1.2.0, interpretations 234 and 235, decisions D83 (as for the beam) and D84 (a panel's middle strip). A floor of slab panels checked deflection only by the span/depth rule (Cl. 23.2.1, or Cl. 24.1 note 2), panel by panel. It can now calculate each panel's deflection by Annex C, on the moments the floor was designed for, and the crack width of every reinforced face of the floor by Annex F.

| Item | State |
|---|---|
| STR-070 Slab panels: calculated deflection and crack width | done (23 December 2026) |

## What the engineer sees

* A new group, **Serviceability**, at the end of the floor's properties, the same as the slab's. **Deflection check** is the span/depth rule (the default, so every saved floor designs as before) or **Calculated**, with four more inputs: the sustained part of the imposed load (0.3), the age when loaded (28 days), the ultimate shrinkage strain (300 x 10^-6) and whether cracks are harmful.
* Section 8 of the sheet becomes **8. Deflection and crack width by calculation (Annex C, Annex F)**. Each panel's span/depth ratio is still printed first, for comparison only; then the materials and the service loads, and for each panel: its sections (the middle, and the top bars over each continuous long edge), its middle strip's load and support moments under the total, dead and permanent loads, the weighting of Table 25, I_eff and the deflection for each load, shrinkage, creep, the total and the two checks of Cl. 23.2. Then the crack width of each panel's bottom bars both ways, of the top bars over each edge between panels and over each continuous side of the floor, with their checks.
* The key results add the greatest final deflection of the panels and the greatest crack width.

## The calculation

1. **Service moments.** Every moment of Table 26 and of the distribution of Cl. 24.4.1 is proportional to the load on the floor, so the moments under a service load w are the design moments times w / w_u, for w = g + q (total), g (dead) and g + psi q (permanent).
2. **Each panel's middle strip** across its short span: a beam of span l_x with the final support moments at its long edges (distributed over a common edge, or the larger with that option; the panel's own Table 26 moment over a continuous side of the floor; 0 at a discontinuous edge) and the load that gives it the adjusted span moment, w_x l_x^2/8 = M_x+ + (M_1 + M_2)/2.
3. **Sections**: the middle with the panel's short-span bottom bars at d_out; at a continuous long edge the top bars over it, at the depth of their layer, with the panel's bottom bars in compression. A discontinuous edge takes the middle's values.
4. **As for one slab panel** (note 43): Table 25's weighting, I_eff at the greatest sagging, the deflection at the point of greatest total deflection; shrinkage with k_3 by the panel's continuous long edges and k_4 by its mid-span steel; creep with E_ce; checks l_x/250 and l_x/350 or 20 mm, one pair for each panel (`deflection_P1`, `deflection_after_P1`).
5. **Crack widths** at the design moments times (g + q)/w_u, midway between bars, against Cl. 35.3.2: each panel's bottom bars both ways (`P1_bottom_x`, `P1_bottom_y`, the long-span bars in the inner layer); the top bars over each edge between panels (`P1-P2_top`) and over each continuous side of the floor (`P1_top_x_cont`). The top faces' compression steel is left out (the bottom bars either side of an edge differ): on the safe side.

**The worked example** (the floor's defaults, Calculated): six panels, 3 x 2 bays (3.6, 4.2, 3.6 m along x by 4.8, 3.6 m along y clear, beams 230 mm wide), 150 mm, M25 and Fe 415, 1.5 kN/m2 finishes and 3 kN/m2 imposed, every side discontinuous, T8 bars; w_u = 12.375 kN/m2 and g + q = 8.25. 160 of 160 checks pass.

| Panel | l_x | Strip load w_x (g + q) | Support moments | k_1 | Final deflection (limit) | After the partitions (limit) |
|---|---|---|---|---|---|---|
| P1, P3 (corners, 3.7 x 4.9 m) | 3716 mm | 5.475 kN/m | 0, 7.24 kN m/m | 0.022 | 3.07 mm (14.86) | 2.39 mm (10.62) |
| P2 (the middle of the long side) | 4316 mm | 5.171 kN/m | 7.24, 7.24 | 0.305 | 2.70 mm (17.26) | 2.12 mm (12.33) |
| P4, P6 (corners, 3.7 x 3.7 m) | 3716 mm | 3.861 kN/m | 0, 4.82 | 0.013 | 2.40 mm (14.86) | 1.90 mm (10.62) |
| P5 (short along y) | 3716 mm | 4.021 kN/m | 5.63, 0 | 0.034 | 2.31 mm (14.86) | 1.84 mm (10.62) |

The 150 mm slab stays uncracked at mid-span in every panel (I_eff = I_gr = 281.2 x 10^6 mm4/m); the widest crack is over the edges P1-P2 and P2-P3, 0.080 mm against 0.3 mm. A floor of large thin panels (5.5 and 6.0 m by 6.5 and 6.0 m clear, 160 mm, 4 kN/m2 imposed and 2 kN/m2 finishes) cracks at mid-span (I_eff 0.27 to 0.33 of I_gr) and fails: 33.1 mm against 24.5 in its largest panel.

## Decisions

* **D83 and D84 carry over**: the calculation replaces the rule only when chosen, and a panel's deflection is its short span's middle strip on its own moments. What is new is that the moments are the floor's, after Cl. 24.4.1 (interpretation 234).
* **One shared calculation.** The slab's calculation was split into pieces (`slab_serviceability`: the materials, the sections, the deflection of a strip, the crack width of a face), which serve both elements; the slab's results and sheet are unchanged by the split (compared item by item on six panels of every kind). No new endpoint, table or screen: five inputs in the element's schema.

## Limits

* The imposed load is on the whole floor at once, as Table 26 assumes (interpretation 159); a panel loaded with its neighbours unloaded can deflect more and is not calculated.
* Temperature effects are not calculated, nor any panel's long-span deflection.
* The top bars at discontinuous edges, the edge strips and the torsion steel are not checked for crack width.

## How it is built

* `modules/structural/domain/slab_panels_serviceability.py` (pure): the service moments, each panel's strip and sections, the deflection by `slab_serviceability.deflection`, the crack widths by `slab_serviceability.crack`, `data.serviceability` with every panel's states and every face's crack width.
* `slab_serviceability.py`: split into `materials`, `strip`, `section_steps`, `deflection` and `crack`, used by the slab's `calculated` and the panels'.
* `slab_panels.py`: the five inputs, engine 1.2.0; section 8 on the calculated route (the ratios for comparison only), the key results, a registry limitation.
* `tests/handcheck/check_slab_panels_serviceability.py`: 12 floors, 6832 values and verdicts, independent (the panels' moments after Cl. 24.4.1 from check_slab_panels' own working, strips and bisection for the sections, virtual work and golden section for the deflection, the crack width scanned along the face). Ten planted faults are all caught: Table 26 support moments for the final ones, the Table 26 span moment for the adjusted, the wrong load ratio, the top bars' depth, no compression steel at the edges, the inner layer's C_min, the long span's d, k_3 from the short edges, the edge's moment from one panel, an outer side's moment halved.
* `tests/unit/test_slab_panels_serviceability.py` (7), an API test of the schema, a saved floor and both reports, and a walkthrough step with its screenshot (`slab-panels-1b-deflection-calculated`).
