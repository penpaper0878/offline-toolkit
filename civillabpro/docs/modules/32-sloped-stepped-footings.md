# Module note: sloped and stepped isolated footings (STR-034)

Built 16 December 2026; released in 0.11.0 on 16 December 2026. The isolated footing (engine 1.5.0) takes a new input, **Top**: flat (as before), sloped or stepped. It is the same element, `footing`, with the same plan sizing, pressures and outputs. The sections it designs follow IS 456:2000 Cl. 34.1.1: the concrete in compression is the section's own area above the neutral axis, and the design requirements are met at every section.

| Item | State |
|---|---|
| STR-034 sloped and stepped isolated footings (Cl. 34.1.1) | done |

## What it does

* **Inputs.**
  * **Top**: "Flat, uniform depth", "Sloped" or "Stepped".
  * **Depth** (at the column) and **Edge depth** (the depth at the edge, or the lower step's depth). Either or both may be left blank.
  * For a sloped top, the **level top's margin** round the column, 75 mm by default (for the column's formwork).
  * For a stepped top, the **upper step's offset** beyond the column faces. Blank: half the shorter projection, rounded down to 50 mm.
* **The shapes** (`footing_outline.Outline`).
  * A sloped top is four planes. They run from a level top (D_c + 2m by b_c + 2m) at the full depth D down to the edges at D_e, meeting along the hips.
  * A stepped top is an upper step (D_c + 2o by b_c + 2o) on a lower step of depth D_e.
  * The section across the footing at any vertical plane is a tiered outline: the level top's or upper step's width at the top, widening to the full width where the slope or step ends.
* **Bending at every section** (interpretations 148 and 149).
  * The steel for a moment comes from the stress block of Cl. 38.1, integrated on the section's own width above the neutral axis (`rc_section.Tiered`, exact by Gauss-Legendre between the outline's corners). The neutral axis must stay within x_u,max: otherwise the depth fails, since it would need compression steel.
  * A sloped top is checked at the column face and 19 sections out to the edge. A stepped top is checked at the column face and the face of the step. The bars provided are what the most demanding section needs.
  * The minimum steel is 0.12 percent of the section at the face. The maximum spacing is on d at the face.
* **One-way shear** (interpretation 150).
  * The checks are at d from the column face, then at 19 sections out to the edge (sloped), or also at d_1 from the face of the step (stepped).
  * tau_v is taken on the section's width times its mean effective depth, and tau_c on p for that area.
* **Punching** (interpretation 151).
  * Each perimeter's depth is the least along it: at its corners, under a slope.
  * Across a slope, 19 further perimeters are checked.
  * For a stepped top, a perimeter at d_1/2 round the upper step is checked, with k_s from the step's sides.
* **Development beyond the step** (interpretation 152).
  * The bars must develop, beyond the face of the step, the stress the step's moment needs: L_d A_s,req / A_s,prov within the projection beyond the step, less the cover.
  * End bends are used where the face or the step needs them. Their 12-diameter legs must stand within the edge depth (D for a flat footing).
* **The edge** (Cl. 34.1.2): 150 mm on D_e.
* **Bearing** (Cl. 34.4): the frustum of 1 vertical to 2 horizontal must stay under the top. Under a slope steeper than 1 in 2, or beside a high step, it is limited (interpretation 152).
* **The depths.** With both blank, the engine looks for the least concrete: D in 50 mm steps, at each D the least passing D_e, stopping when D_e reaches 150 mm or after three steps without a saving. With one entered, it finds the least other. With both entered, they are checked as they are.
* **Outputs.**
  * The sheet adds D_e and the shape, the flexure at the most demanding section beyond the face, its x_u,max check, the step's anchorage, the room for the bends, and the shear and punching beyond the face.
  * Key results add "Depth at the edge" or "Depth of the lower step".
  * Two flags: the footing is cast as a unit (Cl. 34.1.1), and a slope steeper than 1 in 2 needs top formwork.
  * Quantities: the concrete by the prismatoid formula (sloped) or the two steps' prisms. The formwork is to the vertical sides of each step, and to sloped faces steeper than 1 in 2.
  * The drawing: the plan with the level top or upper step and the hip lines; the section with the shaped outline and both depths dimensioned; a note on casting as a unit.

Worked example (the defaults): a 450 x 300 column, 800 kN service load (factored 1.5, with 10 percent for the footing's weight), safe bearing capacity 200 kN/m2, M25 and Fe 415, a 2200 x 2050 plan, bars 8-T20 each way.

| Top | D / D_e (mm) | Concrete (m3) | Formwork (m2) | Checks |
|---|---|---|---|---|
| Flat | 450 | 2.03 | 3.83 | 16 |
| Sloped (margin 75) | 550 / 150 | 1.462 | 1.28 | 21 |
| Stepped (upper step 1250 x 1100) | 650 / 250 | 1.678 | 4.01 | 23 |

The sloped top saves 28 percent of the concrete. The steel is the same in all three, governed by the moment at the column face. Under the sloped top, at the face across L, the neutral axis is 86 mm deep in the 450 mm wide level top, against 30 mm across the flat footing's full 2050 mm.

## How it is built

* `app/engineering/rc_section.py`:
  * `Tiered(top, base, depth, rise, stepped)`: a section widening downward from its top, with its width at each depth and the stress block's force and moment (three-point Gauss-Legendre on each piece between the corners, exact for the parabola on a linear width);
  * `flexure_tension_steel(shape, d, M_u, f_ck, f_y)`: the neutral axis by Illinois regula falsi, and the steel, or None beyond x_u,max;
  * `flexure_limiting_moment`.
* `structural/domain/footing_outline.py`: `Outline`, giving the height at a point, the section across at a distance, the least height round a perimeter, the volume, the formwork, and the frustum's reach.
* `structural/domain/footing.py`:
  * the new fields and validation;
  * `outline_for`, `step_offset`, `bending_offsets`, `shear_offsets`;
  * `trial`, which designs one plan, depth pair and bar at every section;
  * `edge_depths` and `select_section`, the least-concrete search.

  A flat footing goes through the same trial with D_e = D: its sheet, checks and results are unchanged, except for two refinements below.
* `structural/domain/footing_detailing.py`: the volume and formwork, and the plan and section drawn to the shape.
* No endpoint, table, screen or migration: the new fields reach the form through the input schema (`show_if` on Top).

**Two changes to flat footings** (engine 1.5.0):

* With the depth entered, the engine now reports a bar that passes every check where one exists. Before, it took the smallest bar that passed bending and anchorage, even when a larger one would have passed shear. For example, depth 500 under 1200 kN on 150 kN/m2 now gives T25, passing, instead of T16 failing shear.
* End bends must stand within the depth (2c + 12 phi <= D).

## Tests

* Hand check `tests/handcheck/check_footing_top.py`, by its own routes:
  * the top as an envelope h(x, y);
  * the stress block in closed form on 240 vertical strips over each half section, split at the level top's or step's side;
  * the neutral axis by bisection;
  * the moments and shears by Simpson's rule;
  * tau_c from SP 16;
  * each perimeter sampled for its least height;
  * the frustum found by sampling, and the volume by decomposition.

  It covers 17 sloped and stepped footings and 2 that fail (a narrow upper step in shear; a thin slope in shear and punching): 5634 values.
  * Every section passes on the hand's own grid of sections, set apart from the engine's.
  * 42 comparisons confirm that no passing pair of depths has less concrete.
  * 2 stop states.
  * It catches three faulty engines: one with compression over the full width, one punching on the full depth, one with an unlimited frustum.
* `check_footing.py` takes the new inputs at their flat values: its 32 results and 602 values are unchanged.
* Unit tests:
  * `tests/unit/test_rc_section.py` (+4): a tiered section against 20000 layers, a tiered rectangle against the rectangle, the Annex G comparison, and a narrow top.
  * `tests/unit/test_footing.py` (+11, some parametrised): the outline's geometry, a flat footing unchanged, the concrete saved, least concrete, own-width compression, entered depths failing beyond the face, an entered depth taking a bar that passes shear, validation and stops, a steep slope's frustum and formwork, bends within the edge, and the drawing, schedule and JSON.
* API test `test_a_sloped_or_stepped_footing_is_the_same_element`: the new fields and their `show_if` in the schema, a sloped calculation with its edge depth, an edge deeper than the column's depth refused, and a stepped footing through the shared life cycle (saving, revision, workbook, DXF).
* The browser walkthrough turns a new isolated footing sloped, then stepped: the fields Top shows, the depths found, the key result for D_e and the shaped section.

## Limits

* One slope on each side, meeting at the hips (no conical or curved tops), and one step (no second step).
* The level top's margin and the step's offset are equal on all four sides.
* The bars are uniform across the width (as in the flat footing); no banding in a sloped top.
* Shear and punching depths across a slope are this engine's reading (interpretations 150 and 151), pending a printed copy of the code.
* A slope steeper than 1 in 2 is allowed, but is flagged for top formwork; a slope steeper than about 1 in 1.5 is hard to cast, and the engine does not limit it.
