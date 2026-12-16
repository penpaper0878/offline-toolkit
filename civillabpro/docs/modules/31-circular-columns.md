# Module note: circular columns and helical reinforcement (STR-029)

Built 16 December 2026; released in 0.11.0 on 16 December 2026. A circular column is a new element, `circular_column` (engine 1.0.0): **New RCC circular column** in a project. It carries an axial load and end moments about two axes at right angles, as the rectangular column does, and is reinforced with bars equally spaced round a helix or circular ties. The helix is designed to IS 456:2000 Cl. 39.4.1 and 26.5.3.2(d), and gives the 1.05 of Cl. 39.4 where the axial formula applies.

| Item | State |
|---|---|
| STR-029 circular columns, and helical reinforcement (Cl. 39.4) | done |

## What it does

* **Inputs.** The diameter, the unsupported length (and about y, if different), the end restraints of Table 28 about each axis, materials, cover, the factored load and the end moments about x and y. Under Reinforcement: the main bar size (blank lets the engine choose), the lateral reinforcement (helix or circular ties), its size (8, 10 or 12 mm), the helix's steel grade, the maximum steel and the floor beam's depth.
* **Effective length, slenderness and moments** are the rectangular column's own functions (`column.make_axis`, `column.combine_moments`), with the diameter as the dimension in the plane of bending about both axes: minimum eccentricity about one axis at a time, additional moments of slender columns, the reduction factor k.
* **The section** is a circle in the strain-compatibility kernel (`rc_section.Circle`): the same strain profile of Cl. 39.1, pivoting at 3D/7 once the whole section is compressed. Each bar is its own layer.
* **Bending about two axes.** Each load case's moments are combined into their resultant and checked against the moment of resistance at P_u, taken at the weaker of five orientations of the bars (interpretation 142). P_b is the largest of the five.
* **The helix** is designed to count as helical reinforcement. Its pitch is the least of:
  * the pitch that meets Cl. 39.4.1 (volume of helix over volume of core at least 0.36 (A_g/A_k - 1) f_ck/f_y, the helix's f_y at most 415);
  * 75 mm;
  * a sixth of the core.

  The pitch is rounded down to 5 mm, and must not be less than 25 mm or three helix diameters. A helix that cannot meet the rule fails its check, with the advice to use a larger bar, and loses the 1.05.
* **The 1.05 of Cl. 39.4** multiplies the axial formula of Cl. 39.3, for a short column with no end moments and a minimum eccentricity of 0.05 D or less (interpretation 143). In bending the sheet says the enhancement is not used.
* **Circular ties** follow Cl. 26.5.3.2(c): pitch not more than the diameter, 16 bar diameters or 300 mm.
* **Bar selection.** Rings of six or more bars of one size, in contact with the inside of the helix or ties. They must be:
  * 0.8 percent to the maximum entered;
  * at most 300 mm apart on the bars' circle;
  * clear of each other by the distance of Cl. 26.3.2.

  The lightest ring that passes every check wins, with the helix or ties counted in its mass.
* **Outputs.**
  * The calculation sheet, in six sections.
  * Key results: P_u, the resultant moment, the capacity, the bars, the steel ratio, the helix or ties, the steel.
  * An interaction diagram at the governing orientation, with the resultant design moments.
  * A bar schedule: main bars run through the beam to the lap; the helix's developed length includes one and a half flat turns at each end; circular ties close round a bar with 135 degree hooks.
  * Quantities: concrete pi D^2/4 and formwork pi D per metre.
  * A drawing: the section with the bars on their circle and the helix, and an elevation of the lift with the helix's turns.

Worked example (the defaults): diameter 450, 3.6 m, M25 and Fe 500, P_u = 1800 kN, M_ux = 110, M_uy = 70 kN m (resultant 130.4).
* The helix: T8 at 60 mm pitch (Cl. 39.4.1 allows 65.5, a sixth of the 386 mm core 64.3).
* The bars: 14-T16 (1.77 percent).
* The capacity: 132.2 kN m at 1800 kN, with a bar pi/14 from the plane of bending.

## How it is built

* `app/engineering/rc_section.py`:
  * A `Shape` protocol, with `Rectangle` and `Circle`, and functions on a shape: `section_state`, `section_at_axial_load`, `section_balanced`, `section_squash`, `section_interaction_curve`.
  * The rectangle's functions (`state`, `at_axial_load`, `balanced`, `squash_load`, `interaction_curve`) call them with a `Rectangle`, so the beam, column and footing engines are unchanged.
  * `circle_resultant` writes the depth as y = r(1 - cos t). The plateau of the stress block is a circular segment in closed form; the parabola is integrated by 24-point Gauss-Legendre in t.
* `structural/domain/circular_column.py`:
  * `CircularColumnInput`;
  * `Ring` (the bars and their layers at an orientation);
  * `Lateral` and `lateral_design` (the helix or ties);
  * `candidates`, `evaluate`, `design_circular_column`.
* `structural/domain/circular_column_detailing.py`: the schedule (`helix_length`), quantities and drawing.
* `structural/domain/column.py`: `make_axis` and `combine_moments` split out of `axis_geometry` and `design_moments`, which call them.
* One registry entry. The API, saving, revisions, reports, schedule workbook, DXF, estimate links, design groups and comparisons are the shared ones: no endpoint, table, screen or migration was added.

## Tests

* Hand check `tests/handcheck/check_circular_column.py`, by its own routes:
  * the concrete by 1000 strips of exact area (differences of circular segments);
  * the steel from SP 16 Table A;
  * 17 orientations of the bars;
  * the neutral axis by a grid scan and bisection;
  * the helix's length from the unrolled helix.

  It covers the worked example, 19 other cases, a helix too thin to meet Cl. 39.4.1, and an overloaded column that stops: 46 results and 698 values. The capacity agrees to 0.10 percent (SP 16's rounding). The tolerance, 0.15 percent, is tight enough to catch two faulty engines: one that checks a single orientation of the bars, one that does not cap the helix's grade at 415.
* Unit tests:
  * `tests/unit/test_circular_column.py` (24): the worked example, every lighter ring failing, the orientations, the helix rules, the 1.05, ties, the length limits, validation, the schedule and drawing, the chart, references, and a sweep of 144 inputs.
  * `tests/unit/test_rc_section.py` (+5): the circle against strips of exact area, at uniform strain, its continuity at x_u = D, the rectangle through the shape, a circle solved for a load.
* API test `test_circular_column_goes_through_the_same_life_cycle`: the registry entry, a calculation with each lateral, an input error by field, saving, revision, approval, PDF, workbook and DXF (with its circles).
* The browser walkthrough designs one (`circular-column`) and saves its PDF, workbook and DXF; the desktop smoke test designs one with every export.

## Limits

* One size of bar on one circle; no bundled bars, no second ring.
* The resultant-moment treatment assumes the bars equally spaced (interpretation 142). A hollow or non-circular section (an octagon, say) is not covered.
* The helix or ties stop at the beam soffit; IS 13920 detailing is not applied.
* The helix is scheduled as one length from coil; splices are not listed.
* Effective length from Table 28 or an entered factor, as in the rectangular column.
