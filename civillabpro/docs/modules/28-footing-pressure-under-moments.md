# Module note: the isolated footing's pressure under moments (STR-035)

Built 15 December 2026; released in 0.11.0 on 16 December 2026: isolated footing 1.4.0. Before this, the isolated footing took the largest factored pressure, at the most loaded corner, and applied it over the whole footing for bending, one-way shear and punching. That is on the safe side, but under a large moment it overstates every one of them, and the footing comes out deeper than it needs to be. The combined and trapezoidal footings already took the pressure as it varies. Now the isolated footing does too.

| Item | State |
|---|---|
| STR-035 footing: pressure distribution with moments for bending | done |

## What it does

* **The pressure varies linearly under the moments**, as under a rigid footing in full contact: q = P_u/A ± 6 M_uL/(B L²) ± 6 M_uB/(L B²) at the corners. The sheet gives the largest and least factored pressure, and the mean q_0 = P_u/A.
* **Bending at each column face** is the moment of the pressure beyond the face, on the side of the larger pressure, taken over a section across the whole footing (Cl. 34.2.3.1). The pressure of the other moment sums to nothing across that section. The sheet shows the pressure at the face and at the edge, then M = width × a² (q_f + 2 q_e)/6. In a direction with no moment, the pressure across the section is the mean: M = q_0 × width × a²/2.
* **One-way shear** at d from each face takes the pressure beyond, on the side of the larger pressure: V = width × (a − d)(q_d + q_e)/2.
* **Punching** takes the load outside the perimeter. The perimeter is centred on the footing, so that load is q_0 (A − A_in). The share of the column's moments carried by eccentric shear is added as before (STR-049, note 25).
* **The lighter face must bend the same way** (check "Bending at the column face on the side of the lesser pressure is sagging"). With a heavy own-weight allowance the net factored pressure can fall below nought at the lighter edge while contact is kept. Where the column is large beside the footing, that face can then bend upward, which the bottom bars do not take. The check fails rather than leaving it unseen. This is rare (a 40 percent own-weight allowance, a 450 mm column on a 2.2 m footing) and slight (−0.16 kN m).
* **The old rule stays available.** The input **Pressure for bending and shear** (in Loading) offers "Linear" (the default) or "Largest, uniform", the largest pressure taken over the whole footing. The second is the rule of footing 1.0.0 to 1.3.0, on the safe side. Without moments the two give the same footing, line for line.
* **Contact lost.** Where contact is lost under the lighter edge (the contact check fails), a warning says that the linear pressure does not hold there, and the bending and shear hold only once the plan is enlarged.

## What changes for a design

A design with moments, worked again, comes out lighter in bending and shear:

| Footing | Under the largest pressure | Under the linear pressure |
|---|---|---|
| The worked example with moments of 80 and 30 kN m | 2500 × 2350 × 550, T12, 76.3 kg | 2500 × 2350 × 500, T16, 73.4 kg |
| The worked example with a moment of 300 kN m in the plane of L | 2850 × 2700 × 650, T12, 113.9 kg; M_B = 572.6 kN m | 2850 × 2700 × 550, T25, 216.2 kg; M_B = 320.0 kN m |

The plan does not change: it comes from the service pressures, as before. The engine still picks the least depth first, then the smallest bar that passes. Under a large moment the shallower footing can therefore take more steel, as the second row shows. An engineer who wants the deeper section can enter the depth.

Saved revisions keep their results as calculated. A design saved before 1.4.0 has no value for the new input. It opens with the default, Linear, as the server would work it again, so it takes the linear pressure unless the old rule is chosen before the revision is saved. The revision comparison (note 26) shows the difference between the two.

## Also corrected

The punching load of a perimeter that reaches beyond the footing (a deep footing with short projections) is now nought. 1.3.0 subtracted the whole perimeter's area from the footing's and so took a negative load. That could only pass a check that one-way shear governs, so no verdict changes. The reported V_p, tau_v and punching ratio, negative before, are now 0.

## How it is built

* `footing.py` (1.4.0):
  * `FactoredPressure` (q_0 and the slopes each way), from `factored_pressure(inp, L, B)`;
  * `face_pressures`, `face_moment` and `face_shear`: the trapezoid's closed forms;
  * `trial` takes the pressure, not one number.
  * The input `pressure_for_design`.
  * The check `sagging`.
  * Data: `qu` (the largest), `qu_min`, `q0`, and `m_light`, the moments at the lighter faces.
* The registry's limitation now reads "Rigid footing in full contact: the pressure varies linearly under the moments, or its largest value is taken over the whole footing where chosen."
* The client needed no change: the new input appears in the Loading group from the schema.
* Interpretation 35 is rewritten in the code register. Interpretation 133 now says the pressure's variation within the perimeter, left out, only lessens the moment.

## Tests

* **The hand check** (`tests/handcheck/check_footing.py`) writes the pressure from the flexure formula, P_u/A + M x/I. It integrates it over the footing on each side of every section by Simpson's rule each way, which is exact for these polynomials, and takes the larger side. The engine uses the trapezoid's closed forms on one side. Three cases are new: the uniform rule with moments both ways, the uniform rule with a large moment, and a large moment in the plane of B on an entered plan. The case where the moments' shear share sets the depth now has a 1000 kN load. All 21 cases agree, 602 values.
* **Unit tests** (`tests/unit/test_footing.py`):
  * the linear pressure's numbers line by line, against the uniform rule, each lighter;
  * the two rules giving the same footing without moments;
  * the lighter face bending upward, failing its check;
  * the perimeter beyond the footing carrying no load.
