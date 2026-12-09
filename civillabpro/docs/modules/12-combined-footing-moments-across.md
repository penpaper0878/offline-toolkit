# Module note: moments across a combined footing and horizontal shears (STR-046)

Built 6 December 2026; released in 0.9.0 on 9 December 2026. Combined footing 1.3.0 takes what a frame puts on a footing besides loads and moments along:

* a moment across at each column;
* horizontal shears along and across at each column base;
* each column's dead load, and the coefficient of friction at the base.

It checks the soil at the corners and designs each band across for its heavier side. Where the dead loads are given, it checks sliding (Cl. 20.2) and overturning (Cl. 20.1).

| Item | State | Engine |
|---|---|---|
| STR-046 moments across a combined footing and horizontal loads | done | combined footing 1.3.0 |
| STR-049 the moment a column transfers by eccentric shear on the punching perimeter | done later: combined footing 1.4.0 ([note 25](25-punching-with-moments.md)) | isolated, combined and trapezoidal footings |

The rules are interpretations 127 to 133 in [CODE_REGISTER.md](../CODE_REGISTER.md).

## Inputs

All the new fields sit in each column's group, plus one in the Soil group. Blank or nought, they change nothing. The hand check's 26 designs of 1.2.0 were compared field by field (data, bars, schedule, quantities, key results), and all are unchanged.

| Field | Meaning |
|---|---|
| Column 1 / 2 moment across | service, in the plane of the width; positive pushes the top edge of the plan (as drawn) down |
| Column 1 / 2 horizontal shear along | service, at the top of the footing; positive to the right, toward column 2 |
| Column 1 / 2 horizontal shear across | service, at the top of the footing; positive toward the top edge of the plan |
| Column 1 / 2 dead load | the dead part of the service load; both or neither; required with horizontal shears |
| Friction at the base | coefficient between the footing and the soil, 0.5 by default; from the soil investigation |

Validation refuses a dead load larger than its service load, one dead load without the other, and horizontal shears without dead loads ("sliding counts only 0.9 times the dead load").

## How it designs

1. **The shears' moment.** A shear at the top of a footing D deep turns it by H D about the underside.
   * Along, this joins the moments along: e gains (H_x1 + H_x2) D / (P_1 + P_2), and each column's factored couple becomes gamma_f (M + H_x D).
   * Across, M_y = M_y1 + M_y2 + (H_y1 + H_y2) D.
   * The plan is still centred on the loads and moments along, since the shears' share depends on the depth and usually reverses.
2. **The soil at the corners.** q = P (1 + alpha)/(L B) +/- 6 P e/(B L^2) +/- 6 M_y/(L B^2), within the safe bearing pressure, with no loss of contact.
3. **The width at its own depth.** The depth follows the width, and with shears the pressure follows the depth. The engine therefore finds the least width again at each depth the design takes, until a width comes round again, and keeps the narrowest whose pressure is within limits at its own depth (interpretation 128). Without shears the first width is final, as before.
4. **Bands across.** Each band carries its column's factored load and moment across, M_ut = gamma_f (M_y + H_y D), as a pressure across the width:
   * linear while |M_ut|/P_u is at most B/6;
   * beyond that, a triangle from the heavier edge, the soil taking no tension, and the sheet flags it.

   The moment at the column face and the one-way shear at d are taken on the heavier side, and the bars, the same both sides, are designed for it. Where a band could not bear at all (|M_ut|/P_u reaching B/2), an automatic width grows until it can, and an entered width stops with that message.
5. **Bending along** is unchanged by moments across: it takes the pressure integrated across the width. The shears' couples change it like any column moment.
6. **Sliding and overturning** (new section 7 of the sheet), only with the dead loads entered:
   * **Own weight.** W_f = 25 L B D, the concrete only. The backfill and the passive pressure are left out.
   * **Sliding.** R = mu 0.9 (P_d1 + P_d2 + W_f), and R/H must be at least 1.4, with H the resultant of all the shears.
   * **Overturning.** It is checked about the end, or the edge, that the moments push down. 1.4 M_o must be at most 0.9 M_r. The whole overturning moment takes the imposed factor, because the dead and imposed parts of the moments are not entered.
   * **Without the dead loads,** where moments are entered, the sheet says that overturning is not checked.
7. **Punching** is unchanged: the pressure inside a perimeter centred across does not change with the moment across. The sheet notes that the moment carried by eccentric shear at the column is not added, which STR-049 takes up. (Combined footing 1.4.0 adds it, the moment across included: [note 25](25-punching-with-moments.md).)

## Examples (hand check cases, M25, Fe 415 unless stated)

| Case | L x B x D (mm) | q_max (kN/m2) | Bands, M_t (kN m) | Sliding R/H |
|---|---|---|---|---|
| default, nothing across | 6100 x 1950 x 900 | 197.3 | 207.9, 259.6 | - |
| moment across at column 2, 120 kN m | 6100 x 2200 x 850 | 199.3 | 248.5, 376.0 | - |
| opposing moments across, 400 and -400 kN m | 6100 x 1950 x 900 | 197.3 | 426.7 (triangle over 1592 mm), 457.7 | - |
| opposing moments across, 950 and -950 kN m | 6100 x 2150 x 950 | 179.0 | 1155.0 (triangle over 58 mm), 1020.0 | - |
| shears 40/60 along, 25/-10 across | 6100 x 2000 x 900 | 196.9 | 227.9, 274.8 | 7.45 |
| shears 100/150 across | 6100 x 2400 x 850 | 196.6 | 329.2, 425.5 | 3.44 |
| shears 150/150 along, depth 1200 entered | 5950 x 2250 x 1200 | 196.8 | 256.7, 324.0 | 2.70 |
| shears -120/-80 along, 60 across, Fe 500, mu 0.4 | 6100 x 2250 x 900 | 194.4 | 256.7, 352.5 | 3.12 |

The "moment across at column 2" case is worked by hand in the hand check. The corner pressure is 204.5 kN/m2 at 2150 mm and 199.3 at 2200 mm. Band 2 then takes a trapezoid from 863.8 kN/m at the face to 1041.3 at the edge, over 0.875 m: M_t = 0.875^2 (863.8 + 2 x 1041.3)/6 = 376.0 kN m, against 313.2 without the moment.

In the last case the width and the depth alternate: 2200 mm needs 950 mm of depth, whose shears' moment needs 2250 mm; at 2250 mm the depth is 900 mm. The engine keeps 2250 mm, the least that works, and the sheet says it was widened for the pressure at its own depth.

## Code

* `combined_footing.py` (1.3.0):
  * **Inputs.** The new fields, `horizontal()`, `across()`, `dead_loads()` and the validation.
  * **Plan and soil.** `Col` with `my`, `hx`, `hy` and `pd`; `eccentricity(plan, D)`; `moment_across`; `service_pressures(inp, plan, D)` at the corners; `pressure_ok`.
  * **Bands.** `across_pressure`, `across_force` and `across_moment`, giving the band pressure, linear or a triangle, and its integrals.
  * **Depth and width.** `Statics(plan, gamma, D)` with `mb`; `statics()` and `select_depth` build the statics at each depth when there are shears. `least_width(..., D)`, `_widen` and `design_plan` search the width at its own depth.
  * **Stability.** `stability()`, with sheet section 7.
  * **Outputs.** Data `m_across`, `h_along`, `h_across`, `mb1` and `mb2`; each band's `mb`, `q_heavy`, `q_light` and `contact`; `stability`. The key result "Sliding factor of safety".
* The clause index (`cited.py`) now lists Cl. 20.1 and 20.2 and IS 875 (Part 1) for the combined footing.

## Validation

* **Hand check** (`tests/handcheck/check_combined_footing.py`), extended by its own routes:
  * the corner pressures by the middle-third formula, each way;
  * each band's pressure as a shape, a trapezoid or a triangle with its resultant at e, its moment and shear from the resultant and centroid of the part beyond the section (the engine integrates a line pressure);
  * the width checked as the least at its own depth;
  * sliding, and overturning from the centroid of the dead weight (the engine takes each load's moment about the edge).

  It agrees on 86 results of the worked example and 2905 values over 36 cases (11 new), with 2 stop states (1 new: a band that cannot bear on an entered width). Three faulty engines are run on every check and caught: bands without the moments across, the shears' moment left out along, and sliding on the whole service load.
* **Unit tests** (`tests/unit/test_combined_footing.py`, 9 new, 23 in all):
  * nothing new entered changes nothing;
  * the band pressure keeps its resultant and centroid, never pulls, and is continuous at B/6;
  * the moment across widens the footing, the heavier side is designed, and either sign gives the same;
  * bending along and punching are untouched by moments across;
  * opposing moments give a triangle, widen until the band bears, and stop on an entered width;
  * the shears turn the footing about its underside, and the statics close;
  * sliding and overturning by hand, about the right edge, and with failing verdicts;
  * the dead loads' validation;
  * the width the least at its own depth;
  * a sweep of 24 combinations.
* **API test.** The new fields in the schema, a 422 for shears without dead loads, and a design with sliding.
* **The report**, rendered with every new input: the inputs, the band steps (linear and triangle) and section 7 read correctly.

## Limits

* One load case as entered. Moments and shears that reverse need a design for each sense, as the sheet says.
* The bands are the transverse-beam model, each balancing its own column. Where the columns' moments across oppose, the footing also carries them from column to column by torsion along its length, which the model leaves out. That is on the safe side for each band's heavier side. As a band's eccentricity nears half the width, its triangle of pressure shortens (58 mm in the 950 kN m case) and its moment approaches the whole load times the projection. The design stays bounded but heavy.
* The axial force of the shears in the footing is left out of its bending (interpretation 130).
* The share of the column moments carried by eccentric shear on the punching perimeter is not added (STR-049; added in 1.4.0, [note 25](25-punching-with-moments.md)).
* Cl. 20.1 and 20.2 join the cross-check list (STR-009), with the flat slab clauses STR-049 needs.
