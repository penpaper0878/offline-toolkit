# Module note: punching with a column's moment (STR-049)

Built for the next release, 9 December 2026. When a column carries a moment into its footing, part of that moment is carried by shear on the punching perimeter. The shear is greater on one side of the column than the other. Until now the footings checked punching for the column load alone. Isolated footing 1.3.0 now adds the moment's share.

| Item | State | Engine |
|---|---|---|
| STR-049 the moment a column transfers by eccentric shear on the punching perimeter: isolated footing | done | isolated footing 1.3.0 |
| STR-049: combined and trapezoidal footings, on perimeters cut by the ends and merged round two columns | next | combined footing, trapezoidal footing |

The rule is interpretation 133 in [CODE_REGISTER.md](../CODE_REGISTER.md).

## The rule

IS 456 states it for flat slabs, and a footing's punching perimeter is a slab's critical section loaded from below:

* **The split** (Cl. 31.3.3). A fraction alpha = 1/(1 + (2/3) sqrt(a_1/a_2)) of the moment passes by flexure. a_1 is the perimeter's dimension in the plane of the moment, and a_2 the one across it. A square perimeter sends 0.6 through flexure and 0.4 through shear.
* **The shear share** (Cl. 31.6.2.2). The rest, 1 - alpha, passes by shear on the perimeter, varying linearly about its centroid. Its greatest stress is gamma_v M_u c / J_c, at the side the moment turns towards.
* **J_c.** IS 456 gives no expression for the perimeter's polar property, so the one of ACI 318 is used. For the isolated footing's closed rectangle it is d a_1^3/6 + a_1 d^3/6 + d a_2 a_1^2/2.
* **Both planes.** The stresses of the moments in the planes of L and B are added at their greatest, at a corner, to the load's stress V_p/(b_0 d). The sum must not exceed k_s tau_c (Cl. 31.6.3.1).
* **The moment.** It is the factored column moment. The isolated footing designs for its largest pressure applied uniformly (interpretation 35), so the pressure inside the perimeter adds no moment about its centre.
* **The flexure share** needs nothing more: the bending at the column face already carries all the soil pressure beyond the face, over the whole width.
* **A perimeter beyond the footing.** When the perimeter at d/2 reaches beyond the footing, nothing is added. Punching is then not a real failure: one-way shear governs, and the sheet says so.

The depth search counts the share, so a footing with moments may come out deeper than under 1.2.0. A footing without moments is unchanged.

## On the sheet

Under 5. Shear, after the load outside the perimeter, for each moment entered:

* the load's own stress tau_V;
* gamma_v with a_1 and a_2;
* J_c;
* the moment's stress tau_M.

The punching check then reads tau_v = tau_V + tau_M,L + tau_M,B against k_s tau_c. An info line says that the moment's share is added, or that the perimeter reaches the edge. The data carry `tau_p_direct` and, per plane, `punching_moments` (moment, a_1, a_2, gamma, J_c, c, tau).

## Example (the hand check's case)

Column 300 x 300, 900 kN, moments of 100 kN m in the plane of L and 80 kN m in the plane of B, M25, Fe 415, safe bearing pressure 200 kN/m2. The plan is 2650 x 2650 mm. At 550 mm deep, the load alone gives tau_V = 1.218 N/mm2 against k_s tau_c = 1.25, but the moments' shares raise it to 1.478. So the depth is 600 mm. At 600 mm, d = 525 mm and a_1 = a_2 = 825 mm, so gamma_v = 0.4 and J_c = 216.4 x 10^9 mm4. tau_V = 1.022, tau_M,L = 0.114 and tau_M,B = 0.091, a total of 1.228 N/mm2.

## Code

* `backend/app/engineering/punching.py`: pure.
  * A critical section as pieces parallel to the axes, with its b_0, centroid, extent and J_c, summed piece by piece. The same code serves outlines cut by an edge or merged round two columns, for the combined footings next.
  * alpha (Cl. 31.3.3), each moment's share and its stress, and the greatest stress on the section.
* `backend/app/modules/structural/domain/footing.py` 1.3.0: `trial` adds the shares when the perimeter lies within the footing; `design_footing` writes the steps, the check and the data.

## Validation

* **Kernel** (`tests/unit/test_punching.py`, 8 tests):
  * a closed rectangle against the textbook J_c, both ways;
  * a section open at an edge against the textbook edge-column centroid and J_c;
  * alpha of a square;
  * the stress with both moments;
  * the side a moment loads.
* **Hand check** (`tests/handcheck/check_footing.py`). The moments' shares are found independently, from the closed-form J_c of the rectangle: gamma, J_c and tau per plane, the load's stress, and the total.
  * The two earlier cases with moments now check them.
  * Two new cases: the one above, where the share sets the depth; and a deep footing with short projections, whose perimeter reaches beyond the footing, so nothing is added.
  * 30 results and 465 values of 18 cases agree.
* **Unit tests** (`tests/unit/test_footing.py`, 3 more):
  * the shares, the check and the sheet's lines, and that 50 mm less passes on the load alone but fails with the shares;
  * no moment, no change;
  * a perimeter beyond the footing adds nothing.
* **The report** of the example was looked at in the PDF: the steps, their substitutions and the check.

## Not yet

* The combined and trapezoidal footings (next). Their perimeters can be cut by the footing's ends or merged round both columns, and their pressure varies along. So the moment about the perimeter's centroid takes in the column loads' eccentricity and the pressure inside.
* The strap footing takes no column moments, so it has nothing to add.
