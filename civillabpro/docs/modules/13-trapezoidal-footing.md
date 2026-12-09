# Module note: trapezoidal combined footing (STR-047)

Built 7 December 2026; released in 0.9.0 on 9 December 2026. The trapezoidal footing 1.0.0 carries two columns on one footing, with column 1 at a property line. It is for the case where column 1 is the heavier, so a rectangle centred on the loads would end short of column 2. The plan tapers from the property line, so that its centroid falls on the resultant and the soil pressure is uniform.

| Item | State | Engine |
|---|---|---|
| STR-047 trapezoidal combined footing | done | trapezoidal footing 1.0.0 (new element `trapezoidal_footing`) |

The rules are interpretations 134 to 140 in [CODE_REGISTER.md](../CODE_REGISTER.md). The element is a domain module and a registry entry: it uses the shared endpoints, tables, screens, report, schedule and drawing export, with nothing new outside the domain.

## Inputs

The combined footing's fields for the columns, loads, soil and materials, without its moments across and horizontal shears. The Size group:

| Field | Blank means |
|---|---|
| Left end to column 1 | the property line on the outer face of column 1, a = D_1/2 |
| Length L | the right end on the outer face of column 2, L = a + s + D_2/2: the shortest trapezoid, with the least taper |
| Width at the left end B_1, width at the right end B_2 | the least widths whose centroid is on the resultant and whose pressure is within limits; both or neither |
| Depth D | the least in 50 mm steps that passes |

Validation refuses:

* columns too close;
* a left end that cuts column 1;
* a length that does not reach past column 2;
* one width without the other;
* entered widths not wider than a column under both its faces;
* without entered widths, a resultant outside the middle third of the length (use a strap footing);
* without an entered length, loads a rectangle centred on the resultant would carry past column 2's outer face (use the combined footing).

## How it designs

1. **Plan** (interpretations 134 and 135).
   * The widths whose centroid is on the resultant are B_1 = (2A/L)(2 - 3 x_R/L) and B_2 = (2A/L)(3 x_R/L - 1).
   * The wider end is rounded up in 50 mm steps and the narrower kept in proportion to the nearest 50 mm. The least plan whose service pressure is within the safe bearing pressure, with each column 50 mm inside each side, is taken.
2. **Statics.** The footing is rigid, so the factored pressure is linear about the centroid: q_u = P_u/A + P_u e (x - x_c)/I. The soil's line load q_u B(x) is quadratic, and the shear and moment along are its exact integrals.
3. **Bending along** (interpretation 136).
   * Sagging is designed at the column faces, each over its width. A face whose overhang is shorter than the cover is a plain concrete nib (Cl. 6.2.2).
   * Hogging is designed at every section between the columns over its own width, taking the most steel any section needs.
   * The least steel is that of the widest section, which every bar crosses.
4. **Fanned bars along** (interpretation 137). Bottom and top sets run end to end, spread evenly across every section, and count A_s cos phi along the axis. They are at most s_max apart at the wide end, and at the clear spacing of Cl. 26.3.2(a) at the narrow end, where they converge.
5. **Bands across** (interpretation 138).
   * Each column's load is spread over its band's trapezoid.
   * The moment is taken at the face for the band's widest strip.
   * Each bar is developed at the stress of its own strip, ending c/cos phi inside the sloping side. The first or the last bar of the band governs.
   * Outside the bands, the least steel, each bar cut to the width at its place.
6. **Shear and bearing** (interpretation 139).
   * One-way shear is checked along at d from each face over the width there, and in each band.
   * Punching is at d/2, cut by the ends and the sloping sides, and merged where the two perimeters overlap.
   * Bearing is checked at each column base.
7. **Widening.**
   * Where no depth designs the bearing's plan, the wider end grows in 50 mm steps, the narrower in proportion, up to 3000 mm. A plan fails when the bars across cannot be developed or the bars along are crowded at the narrow end. The sheet and a flag say why.
   * Beyond 3000 mm the engine stops with the reasons. The remedies offered are to enter widths, a shorter entered length, or a strap footing.
8. **Outputs.**
   * **Report:** sections 1 to 6.
   * **Bar schedule:** sets of varying length at their mean, with the shortest and the longest (interpretation 140).
   * **Drawing:** the plan with the fanned bars and the bands; a section along with the property line; a section across under column 1.
   * **Take-off:** concrete, formwork to the ends and sloping sides, steel, and, with a founding depth, the earthwork.

## Examples (hand check cases, M25, Fe 415 unless stated)

| Case | L x B_1/B_2 x D (mm) | q_max (kN/m2) | Bars along, bottom / top | Bands, M_t (kN m) |
|---|---|---|---|---|
| default (1200 and 900 kN, 4.5 m apart) | 4925 x 3300/1500 x 1050 | 195.7 | 22-T16 / 24-T16 | 593.0, 227.6 |
| property line 400 mm from column 1 | 5100 x 2900/1700 x 1000 | 197.0 | 18-T16 / 24-T16 | 492.3, 224.5 |
| a steep taper (1300 and 800 kN) | 4925 x 3850/850 x 1150 | 199.8 | 14-T25 / 14-T25 | 813.6, 174.7 |
| widened for the bars (1300 and 800 kN, 6 m apart) | 6425 x 3250/700 x 1450 | 183.5 | 12-T25 / 12-T25 | 647.0, 115.9 |
| the narrow end held by a 700 mm column, sbc 300 | 4925 x 3500/800 x 1200 | 219.9 | 13-T25 / 13-T25 | 721.7, 81.6 |
| wider at column 2, both ends fixed, M30 | 4925 x 1200/3750 x 1100 | 198.9 | 26-T16 / 26-T16 | 213.9, 794.2 |
| a 35 mm nib past column 2 | 4960 x 3300/1450 x 1100 | 197.0 | 23-T16 / 23-T16 | 595.2, 227.6 |
| columns 1.4 m apart, punching merged, sbc 400 | 2100 x 3300/1700 x 900 | 399.8 | 19-T16 / 19-T16 | 480.8, 231.4 |
| heavy loads (3000 and 2000 kN), M30 | 5575 x 5100/1600 x 1500 | 295.0 | 31-T20 / 31-T20 | 2491.0, 763.4 |

The default is worked by hand in the hand check.

* **Resultant.** x_R = 225 + 900 x 4500/2100 = 2153.6 mm, and A_req = 2310/200 = 11.55 m2. The share of B_2 is 3 x 2153.6/4925 - 1 = 0.3118, giving exact widths of 3227.8 and 1462.6 mm.
* **First try, 3250/1450.** As a rectangle and a triangle, q at the right end = 201.0 kN/m2, over the limit.
* **Second try, 3300/1500.** A = 11.82 m2, x_c = 2154.7 mm and e = -1.1 mm, so q_max = 195.65 kN/m2 at the left end.

In the steep taper, the narrow end, 850 mm wide, holds the 14-T25 bars of each set along at a clear spacing of 30 mm. With 1350 and 800 kN the taper is steeper still. At every width up to 3000 mm beyond the bearing's, either the narrow end cannot hold the bars along or the bars across cannot be developed, and the engine stops.

## Code

* `trapezoidal_footing.py` (1.0.0, new):
  * **Input and plan.** `TrapezoidalFootingInput` with its refusals; `Plan` (width, least and most, area, centroid, inertia, slope); `least_wide`, `widths_for` and `design_plan`, with the widening.
  * **Statics.** `Statics`, the combined footing's with a quadratic line load. Its `grid()` and `greatest_ratio()` serve the sections between the columns.
  * **Bars.** `Fan` and `fan_bars` (fanned bars, spacing at each end); `Band`, `strip_moment`, `band_development` and `bar_places` (bands); `nib_capacity`.
  * **Depth.** `trial`, `passes` and `select_depth`.
  * **Report and data.** `design_trapezoidal_footing`, with the sheet, flags, key results, data and charts.
* `trapezoidal_footing_detailing.py` (new): the reinforcement dict, the schedule of varying sets, the take-off and the three-view drawing.
* `combined_footing.py`, results unchanged:
  * `Statics.up_force` and `up_moment` are hooks the trapezoid overrides.
  * `punching_zones` takes the width as a function of the place.
* Registry entry "RCC trapezoidal footing", and the combined footing's limitations updated.
* The clause index (`cited.py`) lists the trapezoidal footing under the clauses it cites, Cl. 6.2.2 and 26.3.2(a) among them.
* The client's planned list drops the trapezoidal footing, and the module summary names it.

## Validation

* **Hand check** (`tests/handcheck/check_trapezoidal_footing.py`), by its own routes:
  * the plan as a rectangle and a triangle by parallel axes;
  * the statics with point loads and Simpson's rule;
  * steel by the stress block by bisection;
  * the top steel by a 10 mm then 0.05 mm scan of every section between the columns;
  * each band's bars by brute force over every bar;
  * punching by cases;
  * the fanned schedule by the series of the bars' lengths.

  It agrees on 149 results of the worked example and 2941 values over 21 cases, 46 schedule and earthwork values, 3 stop states and 5 refusals.

  A trapezoid of equal ends is run against the rectangular combined footing and agrees on 59 values.

  Four faulty engines are caught every run:
  * the mean width along;
  * the bands at their narrowest section;
  * the fanned bars counted at their whole area;
  * the top designed at the greatest hogging only.
* **Unit tests** (`tests/unit/test_trapezoidal_footing.py`, 14):
  * the worked example;
  * the plan's properties;
  * the statics close at both ends;
  * equal ends are the combined footing;
  * the widths and the depth are the least;
  * the narrow end held by a column;
  * widening, every narrower width failing;
  * the top steel the most any section needs;
  * the band's first or last bar governing;
  * the nib;
  * the refusals and the stops;
  * the outputs;
  * a sweep of 48 combinations.
* **API test.** The element in the list and its schema; a design; two 422 refusals; the life cycle through save, revision, approval and the PDF, workbook and DXF exports.
* **Drawings** of the default, the steep taper and the footing wider at column 2 were rendered and read.

## Limits

* No moments across or horizontal shears: for those, use the rectangular combined footing.
* One load case as entered. The footing is rigid, and settlement is not checked.
* A trapezoid symmetric about the axis, of uniform depth, without shear reinforcement.
* The bars along fan from end to end, uncurtailed, at the least steel of the widest section. A very steep taper crowds them at the narrow end. The engine widens up to 3000 mm and then stops, rather than detailing bars parallel to the axis cut by the sloping sides.
* The moment carried by eccentric shear on the punching perimeter is not added (STR-049; added in 1.1.0, [note 25](25-punching-with-moments.md)).
