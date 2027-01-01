# Module note: the continuous beam's deflection and crack width by calculation (STR-068)

Built 23 December 2026, released in 0.13.0 on 1 January 2027: continuous beam engine 2.1.0, interpretations 222 to 227, decision D83 (as for the beam). The continuous beam, by either method, checked deflection only by the span/depth rule of Cl. 23.2.1. It can now calculate the deflection of every span and cantilever by Annex C, weighting the support and middle sections by Annex C-2 and Table 25, and the crack width over the spans and the supports by Annex F.

| Item | State |
|---|---|
| STR-068 Continuous beam: calculated deflection and crack width | done (23 December 2026) |

## What the engineer sees

* A new group, **Serviceability**, at the end of the continuous beam's properties, for both methods. **Deflection check** is the span/depth rule (the default, so every saved beam designs as before) or **Calculated**. Calculated shows the same four inputs as the beam's: the sustained part of the imposed load (0.3), the age when loaded (28 days), the ultimate shrinkage strain (300 x 10^-6) and whether cracks are harmful.
* Section 7 of the sheet becomes **7. Deflection and crack width by calculation (Annex C, Annex F)**. The span/depth ratios are still printed first, for comparison only; then the materials, the service loads and their arrangements, the sections at mid-span and over each support, and for each span the four loads (total in its worst arrangement, dead, permanent, permanent with E_ce), each with k_2, k_1, the weighted properties, I_eff and the deflection; then shrinkage, creep, the total and the two checks of Cl. 23.2; each cantilever the same way; and the crack widths with their checks.
* The key results add the greatest final deflection and the greatest crack width.

## The calculation

From the service loads (factor 1.0, Table 18), analysed by the three-moment equation without redistribution:

1. **Arrangements.** The imposed load on all spans, alternate spans and adjacent pairs (Cl. 22.4.1), each cantilever's imposed load on and off. The dead and the permanent load (dead plus psi times the imposed) on every span.
2. **Sections.** At mid-span, the span's section sagging (a flange in compression). Over each support, the section of the span beside it hogging (a flange in tension: kept in I_gr and M_r, ignored in the cracked section), a section each side where the spans differ. Each has I_gr, y_t, M_r = f_cr I_gr / y_t and the cracked x, I_r and z with m and with m_ce.
3. **Weighting** (Annex C-2). For each span and load: k_2 = (M_1 + M_2)/(M_F1 + M_F2) from the support moments and the fixed-end moments; k_1 from Table 25; I_r, I_gr and M_r each X_e = k_1 (X_1 + X_2)/2 + (1 - k_1) X_0. A free end takes the middle's values.
4. **I_eff** by the expression of Annex C-2 at the span's greatest sagging moment, with the middle section's z, x and d, between I_r,e and I_gr,e (the upper bound applied last).
5. **Deflection** of the span under its loads and its support moments, I_eff constant, at the point where the total load's deflection is greatest; the dead and permanent loads' deflections at the same point.
6. **Shrinkage** a_cs = k_3 k_4 eps_cs l^2 / D, k_3 = 0.086 with one end continuous, 0.063 with both, k_4 from the middle's steel. **Creep** a_cc = a_i,cc(perm) - a_i(perm) with E_ce.
7. **Checks** for each span: a_i + a_cs + a_cc not above l/250 (Cl. 23.2(a)); a_cs + a_cc + (a_i - a_i,dead) not above l/350 or 20 mm (Cl. 23.2(b)).
8. **Cantilevers.** Their own deflection as fixed at the support, w l^4/8 + P l^3/3 over E I_eff with the support section's I_eff at the cantilever's moment, plus the rotation of the span beside it times l. Shrinkage with k_3 = 0.5. The same two checks on l to the centre of the support.
9. **Crack widths** (Annex F) at the bottom of each span at its greatest sagging, and at the top of each support at its greatest hogging (at the centre line or the faces, as the design takes them), at the corner and midway between bars, against Cl. 35.3.2.

**The worked example** (the elastic defaults, Calculated): 300 x 500 mm, M25 and Fe 500, clear spans 5.0, 6.5 and 4.5 m (effective 5.3, 6.8 and 4.8 m), 25 + 15 kN/m with the self-weight, a point load of 40 + 30 kN in span 2. Five arrangements; 89 of 89 checks pass.

| Quantity | Span 1 | Span 2 | Span 3 |
|---|---|---|---|
| Worst arrangement | odd spans | even spans | odd spans |
| k_2; k_1 (total) | 0.743; 0.115 | 0.803; 0.164 | 0.797; 0.158 |
| I_r,e; I_eff (x 10^6 mm4) | 941.9; 1096.9 | 1764.2; 1764.2 | 745.3; 1013.2 |
| a_i; a_cs; a_cc (mm) | 6.90; 0.58; 0.82 | 13.97; 0.90; 3.97 | 4.55; 0.33; 0.64 |
| Final deflection (limit) | 8.29 (21.2) | 18.84 (27.2) | 5.52 (19.2) |
| After the partitions (limit) | 6.84 (15.1) | 11.64 (19.4) | 5.12 (13.7) |

Crack widths: spans 0.188, 0.205 and 0.186 mm; supports 2 and 3, 0.258 and 0.262 mm; against 0.3 mm.

## Decisions

* **D83 carries over.** The calculation replaces the span/depth rule only when chosen; the rule stays the default and its ratios are printed for comparison on the calculated route. The crack width comes with the calculated route.
* **One shared engine.** The beam's pure functions (`engineering/serviceability.py`) gained Table 25, the weighting, the fixed-end moments and the closed-form deflected shapes of a span with end moments and of a cantilever; the element's calculation is its own module (`continuous_serviceability.py`), called from section 7 of the shared pipeline, so the coefficient method has it too. No new endpoint, table or screen: five inputs in the element's schema.

## Limits

* Temperature effects are not calculated.
* I_eff is constant along each span (as Annex C-2 does), and the service analysis takes the design's gross stiffnesses, not the cracked ones.
* The shrinkage of a span does not rotate the cantilever beside it; a cantilever's own shrinkage is as fixed at the support.
* The crack width is checked on the tension faces, at the corner and between bars; not on the side faces or a flange in tension.

## How it is built

* `engineering/serviceability.py`: `K1_TABLE`, `k1_coefficient`, `weighted`, `fixed_end_moments`, `span_deflection`, `span_end_slopes`, `greatest_span_deflection`, `cantilever_tip_deflection`, `deflection_mm`; `effective_inertia` applies the upper bound last (interpretation 224).
* `engineering/continuous.py`: `greatest_moment`, the exact greatest sagging of a span with end moments.
* `modules/structural/domain/continuous_serviceability.py` (pure): the sections, the span state for each load, the cantilevers and the crack widths, with the sheet's steps and `data.serviceability`.
* `continuous_beam.py`: the five inputs, engine 2.1.0. `continuous_elastic.py`: section 7 on the calculated route, the key results.

## Validation

* **Hand check** `tests/handcheck/check_continuous_serviceability.py`, 16 cases, 4286 values and verdicts. It takes its own route throughout: the support moments by Hardy Cross moment distribution, the sections by strips through the depth, the deflections by virtual work along the span, the greatest by a golden-section search, the faces scanned every 0.25 mm. The cases: the worked example; the coefficient method; cantilevers left, right and both, with tip and point loads, with the moments at the faces; a T-beam floor and an L-beam (a section each side of a support); a deeper middle span; spans that fail; severe exposure with cracks harmful; each age at loading, psi from 0 to 0.6, no shrinkage; two spans; a short middle span; five spans on wide supports; Fe 415 M30. Eleven faults planted in the engine (k_1 nought, Table 25 misread, the weighting's half, an end moment's deflected shape, the fixed-end moments of point loads, k_3, the cantilever's rotation, its tip load, the greatest moment, the stiffening term, creep on the short-term section) are each caught.
* **Unit** `tests/unit/test_continuous_serviceability.py` (12): Table 25 and the weighting; the closed forms (simply supported, fixed, propped, point loads, fixed-end moments, the cantilever); the exact greatest moment; the upper bound last; the default unchanged; two equal spans by hand (k_2 = 0.75, the propped cantilever's shape); the route's section and checks; both methods and a cantilever; a long beam that fails, creep and shrinkage; crack width limits and faces; a section each side; flanged supports.
* **API** (`tests/api/test_structural.py`): the inputs in the schema, the limitation, a saved design with a cantilever, its section 7 and key results, the Word report and the PDF.
