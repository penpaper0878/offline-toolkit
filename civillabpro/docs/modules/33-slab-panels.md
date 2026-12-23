# Module note: RCC slab panels (STR-033)

Built 16 December 2026; released in 0.11.0 on 16 December 2026. A new structural element, **RCC slab panels** (`slab_panels`, engine 1.0.0): a floor of two-way panels on a rectangular grid of beams. Each panel takes its Table 26 moments from its edges, as the slab element does. Where two panels share a beam and their support moments there differ, the difference is distributed by the panels' stiffness and their span moments are adjusted (IS 456:2000 Cl. 24.4.1). Where a support moment rises, the top bars are run past the point of contraflexure. The slab element (one panel) is unchanged; its flag on unequal support moments now points to this element.

| Item | State |
|---|---|
| STR-033 adjacent slab panels (Cl. 24.4.1) | done |
| STR-071 top bars over a continuous side of the floor | done (23 December 2026), engine 1.1.0 |
| STR-070 deflection and crack width by calculation | done (23 December 2026), engine 1.2.0, [note 44](44-slab-panels-serviceability.md) |

## What it does

* **Inputs.**
  * **Bays along x** and **Bays along y**: tables of clear spans, two bays or more in all, up to 6 each way. The panels are numbered P1, P2… along x from the south-west corner, row by row.
  * **Beam width** (one for every grid line), **Thickness D**.
  * **West, East, South and North edge**: the perimeter, continuous or discontinuous. Every internal edge is continuous.
  * **Unequal support moments of adjacent panels**: "Distributed by stiffness (Cl. 24.4.1)" (default) or "The larger of the two, spans as Table 26" (practice, for comparison).
  * Materials, cover, loads and bar size as in the slab element.
* **Each panel** (interpretations 25, 28 to 34): effective spans (Cl. 22.2), the Table 26 case from its edges, its moments; a bay with effective l_y/l_x more than 2 stops the design and names the panel (interpretation 159).
* **Each common edge** (interpretations 153 and 154).
  * The two panels' Table 26 support moments are fixed-end moments. Each panel's stiffness across the edge is 1/l, three-quarters of it where its far edge is discontinuous.
  * M = M_a - k_a/(k_a + k_b) (M_a - M_b): one distribution, no carry-over.
  * Each panel's span moments are adjusted so that the span moment plus the average support moment stays as Table 26 gave it (a discontinuous edge counts 0). A span moment of 0 or less stops the design (interpretation 155).
* **Top bars over a common edge** (interpretation 156): 0.3 l into each panel (Annex D-1.5). Where the distributed moment is larger than the panel's own Table 26 value, the moment over that panel is taken as a parabola through the two support moments with the adjusted span moment as its peak; the bars run to its point of contraflexure plus the larger of d and 12 bar diameters, if that is further.
* **A continuous side of the floor** (interpretation 233, STR-071, engine 1.1.0): the slab beyond is designed separately. Each panel along the side keeps its own Table 26 support moment there, not distributed, and gets top bars for it (locations `P1_top_x_cont` over its long edges, `P1_top_y_cont` over its short ones), 0.3 l into the panel and as far beyond the beam. They are scheduled with the panel ("P1: top bars over continuous long edges of the floor"), with distribution bars, and drawn in the plan and the sections; the schedule's notes say to leave them out of the slab beyond's. Engine 1.0.0 left these bars out, though the moment was in the panel's sums.
* **Layers** (interpretation 158). Bottom: each panel's short span outer. Top: the bars along the way most panels' short spans run are outer throughout the floor.
* **Every panel is checked**: flexure at each location, spacing, minimum steel, shear (a strip, w_u (l_x/2 - d)), deflection (Cl. 24.1 note 2 or Cl. 23.2.1; or calculated by Annex C on each panel's middle strip, with Annex F's crack widths, STR-070, note 44), plus discontinuous-edge top steel (half the adjusted mid-span steel), edge strips at the minimum, and torsion steel at corners with a discontinuous edge (from the larger of the adjusted and the Table 26 short-span moment).
* **One bar size** for the floor (interpretation 159).
* **Outputs.**
  * The sheet: materials; the panels and their edges; loads; each panel's Table 26 moments; the distribution at each common edge, the adjusted spans and the extents; flexure; shear; deflection; detailing.
  * Key results: Panels ("6 (3 x 2)"), Design load, Largest span moment, Largest support moment, Bar size, Steel, Concrete. The labels are fixed, so revisions compare.
  * Flags: one uniform load on the whole floor; shear as a strip; the beams designed separately (Cl. 24.5).
  * Bar schedule: each panel's bars lettered by panel (P1a, P1b…, "P1: short span bottom"…), each edge's top bars as T1, T2… (the two extents plus the beam width) with their distribution bars T1d, T2d….
  * Quantities: the concrete and soffit formwork over the clear panels (the slab over the beams is measured with the beams), the steel from the schedule with each edge's top bars once.
  * Drawings: the plan (each panel's bottom bars, the top bars over each beam with their extents, the top bars at discontinuous edges and the torsion mats), a section along x through the first row and one along y through the first column, with the extents dimensioned.

Worked example (the defaults): bays along x 3600, 4200, 3600; along y 4800, 3600; beams 230 wide; D 150; all four perimeter edges discontinuous; M25, Fe 415; finishes 1.0 and imposed 3.0 kN/m2, w_u = 12.38 kN/m2; T8 throughout. Six panels, cases 4, 2, 4, 4, 3, 4.

| Common edge | Table 26 moments (kN m/m) | Distributed | Larger |
|---|---|---|---|
| P1-P2 | 11.32, 10.34 | 10.86 | 11.32 |
| P2-P5 | 8.53, 8.33 | 8.44 | 8.53 |
| P4-P5 | 8.03, 6.32 | 7.24 | 8.03 |
| P1-P4 | 8.03, 8.03 | 8.03 | 8.03 |

P1's short span moment rises from 8.52 to 8.74 and P2's falls from 7.72 to 7.20. Distributed: 116 checks pass, 702.1 kg of steel; the larger option: 710.4 kg. Concrete 14.364 m3, 62 items in the schedule.

A narrow bay beside a wide one (bays along x 2400 and 4800, along y 4800, D 170): at P1-P2 the moments 8.07 and 18.23 become 14.78. In P1, which had 8.07, the point of contraflexure is 1100 mm from the face; the top bars run 1236 mm into P1, against 0.3 l = 761 mm.

## How it is built

* `app/engineering/is456_slabs.py`: `FAR_EDGE_DISCONTINUOUS`, `panel_stiffness`, `distributed_support_moment`, `adjusted_span_moment`, `parabolic_span` (the parabola's free moment and both points of contraflexure).
* `structural/domain/slab_panels.py`:
  * `SlabPanelsInput` (bays as tables of `BayRow`, the four perimeter edges, the option);
  * `grid` (the panels, their edges and the common edges), `primary_direction`, `panel_state` (spans, case, Table 26 moments; the one-way stop);
  * `trial` (one bar size: distribution, adjusted spans, every location's steel; the stops), `extents`, `design_slab_panels`.
  It reuses the slab element's `Location`, `Bars`, `spacing_for` and constants.
* `structural/domain/slab_panels_detailing.py`: the bar schedule, quantities and the three drawings.
* A registry entry, "RCC slab panels". No endpoint, table, screen or migration: the bay tables come from the input schema's list items, as other list inputs do.
* The desktop smoke test opens the new element.

## Tests

* Hand check `tests/handcheck/check_slab_panels.py`, by its own routes: Table 26 entered by its own interpolation (from `check_slab`); the joint moment by rotation equilibrium at the edge (theta = (M_a - M_b)/(k_a + k_b)); the adjusted spans by the sum; the point of contraflexure by bisection on H and then on the root; the steel, spacing, shear and deflection by the slab hand check's helpers. 368 results of the worked example and 3801 values of 15 other floors agree (2 with top bars extended past a point of contraflexure); 2 stop states; 4 faulty engines caught (the three-quarters to a discontinuous far edge left out, the spans not adjusted, no point of contraflexure, no top bars over a continuous side of the floor). Since STR-071 it works out the steel, length and count of the top bars over the continuous sides itself, and a row of three panels with a slab beyond north and south was added.
* Unit tests:
  * `tests/unit/test_is456_slabs.py` (+6): the stiffness, the distribution, the span sum kept, the parabola's points, equal ends, a hogging span refused.
  * `tests/unit/test_slab_panels.py` (107 with the parametrised cases): the grid, the worked example's moments and 116 checks, the span sum, the larger option, mirrored panels matching the slab element, the contraflexure extents, the top layer when most short spans run along y, refusals and stops (one bay, one-way bays, a span left hogging), the schedule, quantities and drawings, the check ids, a sweep of floors, and (STR-071) a floor with two continuous sides: their top bars, moments, schedule, notes and drawing.
* API test `test_slab_panels_go_through_the_same_life_cycle`: the schema, a calculation with both options, the one-bay refusal (422), and the shared life cycle (saving, revision, workbook, DXF) for a floor of three panels.
* The browser walkthrough opens a new floor of panels: the bay tables, the largest support moment 10.86, then 11.32 with the larger option, and back.

## Limits

* A rectangular grid; beams of one width on every grid line; one thickness; no openings, cantilevers or missing panels.
* The same uniform load on every panel; no patterned imposed load, concentrated loads or partitions.
* One distribution at each edge with no carry-over (interpretation 153). A floor with very unequal panels could see the difference carried further in a full analysis.
* Every panel two-way with corners held down (Table 26). A one-way bay stops the design: design it as a one-way slab or a continuous slab strip.
* The beams are not designed here (Cl. 24.5).
* Cl. 24.4.1 is as commonly published, pending a printed copy of the code (see the code register).
