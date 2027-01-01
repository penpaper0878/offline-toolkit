# Module note: the beam's deflection and crack width by calculation (STR-018)

Built 23 December 2026, released in 0.13.0 on 1 January 2027: beam engine 1.5.0, interpretations 216 to 221, decision D83. Until now the beam checked deflection only by the span/depth rule of Cl. 23.2.1, which the code offers as a way of meeting Cl. 23.2 without calculation. A beam that fails the rule, or one that must be shown to meet the limits, can now be checked by calculating its deflection (Annex C) and its crack width (Annex F).

| Item | State |
|---|---|
| STR-018 Beam: calculated deflection and crack width | done (23 December 2026) |

## What the engineer sees

* A new group, **Serviceability**, at the end of the beam's properties. **Deflection check** is the span/depth rule (the default, so every saved beam designs as before) or **Calculated**. With loads entered and Calculated chosen, four more inputs appear:
  * **Sustained part of the imposed load**, a fraction, 0.3 by default, for creep;
  * **Age when loaded**, 7 days, 28 days (the default) or 1 year, which sets the creep coefficient;
  * **Ultimate shrinkage strain** in units of 10^-6, 300 by default (Cl. 6.2.4.1, without test data);
  * **Cracks harmful: weather, moisture or soil**, which makes the crack width limit 0.2 mm in place of 0.3 mm.
* The calculation sheet then has **6. Deflection by calculation (Annex C)** and **7. Crack width (Annex F)** in place of the span/depth section; the later sections move up by one. The span/depth ratio and its allowable value are still printed, for comparison, but are no longer a check.
* The key results add the final deflection and the crack width. The report, the Word report and the revision comparison show the new inputs and sections like any other.
* With forces entered there are no service loads to work from, so the span/depth rule is used and a note says why.

## The calculation

**Deflection (Annex C).** From the service loads (factor 1.0): total (dead with self-weight plus imposed), permanent (dead plus the sustained part of the imposed) and dead.

1. E_c = 5000 sqrt(f_ck), f_cr = 0.7 sqrt(f_ck), m = E_s/E_c.
2. The gross section (with the effective flange) gives I_gr, y_t and the cracking moment M_r = f_cr I_gr / y_t.
3. The elastic cracked section gives x, I_r and the lever arm z (the compression steel counted, the tension concrete ignored).
4. I_eff = I_r / [1.2 - (M_r/M)(z/d)(1 - x/d)(b_w/b)], between I_r and I_gr, for each load.
5. Short-term: a_i = K M l^2 / (E_c I_eff), K = 5/48 for a simply supported span, 1/4 for a cantilever.
6. Shrinkage: a_cs = k_3 k_4 eps_cs l^2 / D.
7. Creep: with E_ce = E_c / (1 + theta) and the cracked section worked out again, a_cc = a_i,cc(perm) - a_i(perm).
8. Checks: the final deflection a_i + a_cs + a_cc not above span/250 (Cl. 23.2(a)); the deflection after the partitions, a_cs + a_cc + (a_i - a_i,dead), not above span/350 or 20 mm (Cl. 23.2(b)).

**Crack width (Annex F).** At the total service moment, on the short-term cracked section:

* the steel stress f_s = m M (d - x)/I_r, its strain not above 0.8 f_y/E_s;
* the strain at the tension face eps_1, less the concrete's stiffening between cracks, gives eps_m;
* W_cr = 3 a_cr eps_m / [1 + 2 (a_cr - C_min)/(h - x)], at the corner of the tension face and midway between bars;
* checked against Cl. 35.3.2: 0.3 mm; 0.2 mm where cracks are harmful; for severe exposure and above, 0.004 times the cover to the main bars, 0.2 mm at most.

**The worked example** (the defaults, Calculated): 230 x 450 mm, effective span 4230 mm, 3-T16 bottom and 2-T12 top, d = 404 mm, w = 22.59 kN/m.

| Quantity | Value |
|---|---|
| m; M; M_r | 8.0; 50.52 kN m; 27.17 kN m |
| x; I_r; z | 107.5 mm; 525.8 x 10^6 mm4; 367.6 mm |
| I_eff (total) | 625.3 x 10^6 mm4 |
| a_i; a_cs; a_cc | 6.02; 0.54; 1.44 mm |
| Final deflection | 8.00 mm against 16.92 |
| After the partitions | 5.02 mm against 12.09 |
| f_s; W_cr | 227.9 N/mm2; 0.164 mm at the corner (0.148 between bars) against 0.3 |

## Decisions

* **D83: calculation in place of the rule, chosen per beam.** Cl. 23.2.1's ratios are a way of meeting Cl. 23.2 without calculating, so a beam whose deflection is calculated meets Cl. 23.2 by the calculation, and the ratio is no longer a check on it. The rule stays the default: a saved beam designs as before (engine 1.5.0 gives the same result for the same inputs), and calculation needs inputs (the sustained load, the age at loading) that only the engineer can judge. The crack width, which Cl. 43.1 asks for only where the bar spacing rules are not met, comes with the calculated route, and the spacing check stays.
* **One engine for later elements.** `engineering/serviceability.py` holds Annex C and F as pure functions on a section (rectangle, T or L), so the continuous beam and the slabs can take them up (STR-068, STR-069) without another copy.

## Limits

* Simply supported spans and cantilevers under a uniform load, as the beam element is. Continuous beams need Annex C-2's weighting of the support and span values (STR-068); slabs are STR-069.
* Temperature effects (Cl. 23.2(a), "including the effects of temperature") are not calculated.
* One I_eff for the whole span, from the maximum moment, as Annex C-2 does for a simple span.
* The crack width is checked on the tension face, at its corner and between bars; not on the side faces or the flange.

## How it is built

* `backend/app/engineering/serviceability.py` (pure): E_c, f_cr, the gross and the cracked section (closed forms in each case of the axis in the flange or the web and the other-face steel above or below it), I_eff with its bounds, the short-term, shrinkage and creep deflections, the mean strain and crack width, the limit of Cl. 35.3.2.
* `beam.py`: five inputs, `calculated_serviceability` (sections 6 and 7), the section numbers moved by one on this route, the key results and `data.serviceability`.
* The client is unchanged apart from a negative power in the formula markup (10^-6), in the PDF's and the screen's formatter alike: the property grid and the calculation sheet are generated from the engine.

## Validation

* **Hand check** `tests/handcheck/check_beam_serviceability.py`, 16 cases, 688 values and verdicts, by other routes: the sections by strips through the depth, the cracked axis by bisection, z from the resultant of the elastic compression, every deflection by virtual work (Simpson's rule along the span), the shrinkage deflection by integrating its curvature (which checks k_3), and the crack width scanned along the whole tension face against every bar. The cases cover a rectangle, doubly reinforced, two layers, cantilevers, a T with the axis in the flange and one with it in the web, an L, a cantilever T with its flange in tension, a section that stays uncracked (I_gr governs), a beam that fails by calculation, each age at loading, no sustained load and all of it, no shrinkage, severe exposure, cover entered, and cracks harmful. Eight faults planted in the engine (k_3, k_4, b_w/b, the crack width's denominator, the stiffening term, theta, the limit, the compression steel's m - 1) are each caught.
* **Unit** `tests/unit/test_beam_serviceability.py` (12): the worked example by hand; the default unchanged; the route's sections and checks; a long span that passes the rule and fails the calculation; forces entered; creep, the sustained load and shrinkage; the limits; the cracked section against the closed form of a rectangle and the first moments of a T; the gross section and I_eff's bounds; k_4; an uncracked section; the negative power in the report.
* **API** (`tests/api/test_structural.py`): the new inputs' groups and conditions in the schema; a saved design's sections and key results; the Word report's inputs and sections; the PDF.
* **Walkthrough**: on the beam, Calculated is chosen, the two sections appear (screenshot 07c), and the rule is put back.
