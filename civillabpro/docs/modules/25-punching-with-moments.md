# Module note: punching with a column's moment (STR-049)

Built 9 December 2026; released in 0.10.0 on 15 December 2026. A column that carries a moment into its footing passes part of it by shear on the punching perimeter. The shear is then greater on one side than the other. A column at the end of a footing does the same with its load alone: the perimeter there has only three sides, so its centroid lies inward of the column. Until now the footings checked punching for the load alone. They now add the moment's share:

| Item | State | Engine |
|---|---|---|
| STR-049: isolated footing | done | isolated footing 1.3.0 |
| STR-049: combined and trapezoidal footings, on perimeters cut by the ends and merged round two columns | done | combined footing 1.4.0, trapezoidal footing 1.1.0 |

The rule is interpretation 133 in [CODE_REGISTER.md](../CODE_REGISTER.md).

## The rule

IS 456 states it for flat slabs, and a footing's punching perimeter is a slab's critical section loaded from below:

* **The split** (Cl. 31.3.3). A fraction alpha = 1/(1 + (2/3) sqrt(a_1/a_2)) of the moment passes by flexure. a_1 is the perimeter's overall dimension in the plane of the moment, and a_2 the one across it. A square perimeter sends 0.6 through flexure and 0.4 through shear.
* **The shear share** (Cl. 31.6.2.2). The rest, 1 - alpha, passes by shear on the perimeter, varying linearly about its centroid. Its greatest stress is gamma_v M_u c / J_c, at the side the moment turns towards, c from the centroid.
* **The moment about the perimeter's centroid.** This is the moment the shear on the perimeter must balance, from the statics of the part within it:
  * the factored column moments (with a horizontal shear's H D, as the bending takes it);
  * the column loads about the centroid, sum P_u (x - x_bar). This is nought for a closed perimeter centred on its column. It is large where the perimeter is cut by an end, as for a column at a property line, or drawn round two columns;
  * less the pressure within the perimeter about the centroid, Q (x_A - x_bar), the pressure taken at its mean over the area within;
  * across, the columns' moments: the perimeter and the pressure are symmetric about the long axis.
* **J_c.** IS 456 gives no expression for the perimeter's polar property, so the one of ACI 318 is used, summed face by face. For a closed rectangle it is d a_1^3/6 + a_1 d^3/6 + d a_2 a_1^2/2.
* **Both planes.** The stresses of the moments along and across are added at their greatest to the load's stress V_p/(b_0 d). The sum must not exceed k_s tau_c (Cl. 31.6.3.1).
* **The flexure share** needs nothing more: the bending at the column face already carries all the soil pressure beyond the face, over the whole width.
* **A perimeter that parts the footing.** Some perimeters run from one edge of the footing to the opposite one: from side to side, from end to end, or beyond an isolated footing's edges. Such a perimeter is in effect a one-way shear section, so nothing is added, and the sheet says so. A perimeter cut by one end only is an edge section, and carries the moment.

The depth search counts the share, so some footings come out deeper. A footing whose perimeters are closed and centred, with no moments, is unchanged.

## On the sheet

Under 5. Shear, for each perimeter that carries a moment:

* the load's own stress tau_V;
* the moment about the centroid, and how it is made up:
  * isolated footing: the column moment;
  * combined and trapezoidal footings: x_bar, the columns' moments, the loads' offset and the pressure within;
* gamma_v, with a_1 and a_2;
* J_c;
* the moment's stress tau_M at its side.

The punching check then reads tau_v = tau_V + tau_M,L + tau_M,B against k_s tau_c. An info line says that the share is added, or that a perimeter parts the footing.

The data carry, per perimeter:

* isolated footing: `tau_p_direct` and `punching_moments`;
* combined and trapezoidal footings: `tau_v`, `carries`, `x_bar`, `x_area`, `m_cols`, `m_load`, `m_pressure` and `moments`.

Each plane's entry gives the moment, a_1, a_2, gamma, J_c, c and tau.

The report renderer now gives a formula line that wraps more room between its lines. Before, a power on the second line could run into a subscript on the first. A formula that fits on one line is unchanged.

## Examples (the hand checks' cases)

**Isolated footing.** Column 300 x 300 with 900 kN, and moments of 100 kN m in the plane of L and 80 kN m in the plane of B. M25, Fe 415, safe bearing pressure 200 kN/m2.

* The plan is 2650 x 2650 mm.
* At 550 mm deep, the load alone gives tau_V = 1.218 N/mm2 against k_s tau_c = 1.25, but the moments' shares raise it to 1.478. So the depth is 600 mm.
* At 600 mm:
  * d = 525 mm and a_1 = a_2 = 825 mm, so gamma_v = 0.4 and J_c = 216.4 x 10^9 mm4;
  * tau_V = 1.022, tau_M,L = 0.114 and tau_M,B = 0.091, a total of 1.228 N/mm2.

**Combined footing at a property line.** Column 1, 400 x 400 with 1200 kN and -100 kN m along, stands with its face on the left end. Column 2, 450 x 450 with 1500 kN, is 2.4 m away. Safe bearing pressure 600 kN/m2, M25, Fe 415.

* The plan is 3000 x 1700 mm, and the depth 850 mm.
* Column 1's perimeter has three sides, open at the left end. With d = 788 mm:
  * its centroid is x_bar = 566.9 mm from the end, and the area within has its centroid at x_A = 397 mm;
  * the moment along is -150.0 (the column) - 660.4 (the load, 1800 kN at 366.9 mm from x_bar) + 128.0 (the pressure within, 753.1 kN at 169.9 mm) = -682.5 kN m;
  * a_1 = 794 and a_2 = 1188 mm, so gamma_v = 0.353 and J_c = 214.9 x 10^9 mm4;
  * the stress is greatest at the ends of the sides on the footing's edge, c = 566.9 mm: tau_M,L = 0.635 N/mm2;
  * with tau_V = 0.479, the total is 1.114 against 1.25.
* Column 2's perimeter is cut by the right end, and its load turns it the other way: +487.6 kN m and 0.825 N/mm2 in all.
* At 800 mm column 1's total would be 1.276, so the depth is 850 mm. On the loads alone 750 mm would pass.

**Trapezoidal footing, the worked example.** Both perimeters are cut by an end: column 1's at the property line, and column 2's at the right end, which is at its outer face. The share takes column 1's stress from 0.441 to 0.816 N/mm2 and column 2's from 0.328 to 0.617, against 1.25. The depth, 1050 mm, is set by other checks. With Fe 250 and M20 the share does set the depth: 900 mm, where the loads alone would take 850.

## Code

* `backend/app/engineering/punching.py`: pure.
  * A critical section as pieces parallel to the axes, with its b_0, centroid, extent and J_c, summed piece by piece.
  * alpha (Cl. 31.3.3), each moment's share and its stress, and the greatest stress on the section.
* `backend/app/modules/structural/domain/footing.py` 1.3.0: `trial` adds the shares when the perimeter lies within the footing; `design_footing` writes the steps, the check and the data.
* `backend/app/modules/structural/domain/combined_footing.py` 1.4.0:
  * `punching_zones` builds each perimeter as pieces from the strips of the union. It finds whether the perimeter parts the footing, and computes the moment about its centroid in three parts and the shares.
  * `punching_lines`, `punching_flags` and `punching_data` write the sheet, the notes and the data, for this footing and the trapezoidal one.
* `backend/app/modules/structural/domain/trapezoidal_footing.py` 1.1.0: uses the same functions, with the width of the trapezoid.
* `backend/app/modules/structural/exports/pdf_report.py`: a formula line that wraps gets the wider leading.

## Validation

* **Kernel** (`tests/unit/test_punching.py`, 8 tests):
  * a closed rectangle against the textbook J_c, both ways;
  * a section open at an edge against the textbook edge-column centroid and J_c;
  * alpha of a square;
  * the stress with both moments;
  * the side a moment loads.
* **Isolated footing hand check** (`tests/handcheck/check_footing.py`). The shares come from the closed-form J_c of the rectangle. 30 results and 465 values of 18 cases agree. Two of the cases are new: the example above, and a deep footing whose perimeter reaches beyond it.
* **Combined and trapezoidal hand checks** (`tests/handcheck/punching_by_hand.py`, used by both). Each perimeter is found another way:
  * every side of every column's rectangle, less what lies within another rectangle, on an end or on an edge;
  * b_0, the centroid and J_c from their definitions by Simpson's rule;
  * the area within by inclusion and exclusion.
* They compare with the engine:
  * per perimeter: tau_V, whether it carries a moment, x_bar, x_A and the moment's three parts;
  * per plane: the moment, a_1, a_2, gamma, J_c, c and tau;
  * the total, and the verdict.
* Their counts:
  * combined footing: 3974 values of 39 cases. Three cases are new: the example above, a merged perimeter with moments both ways, and perimeters from side to side;
  * trapezoidal footing: 3436 values of 21 cases.
* Three new faulty engines are caught:
  * one with the loads' offset left out;
  * one with alpha's a_1 and a_2 swapped;
  * one that checks punching on the load alone.
* **Unit tests:**
  * isolated footing, 3: the shares, the check and the sheet's lines; no moment, no change; a perimeter beyond the footing adds nothing;
  * combined footing, 4:
    * the edge perimeter's parts, side and check, and that 50 mm less passes only on the loads alone;
    * a centred perimeter without moments carries none;
    * a merged perimeter takes both columns about its centroid;
    * perimeters from side to side carry none;
  * trapezoidal footing, 1: both edge perimeters, and the Fe 250 depth with and without the share.
* **The reports** were read in the PDF: the isolated footing's example, and the combined footing's property-line case with a moment across.

## Not yet

* The strap footing takes no column moments, and its pads' punching is unchanged.
* ACI 318's relaxation for an edge column with low shear is not taken, as IS 456 has none.
* The clause text of Cl. 31.3.3 and 31.6.2.2 is as commonly published; it was not compared with a printed copy (STR-009 dropped, D53).
