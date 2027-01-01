# Module note: the slab's deflection and crack width by calculation (STR-069)

Built 23 December 2026, released in 0.13.0 on 1 January 2027: slab engine 1.1.0, interpretations 228 to 232, decisions D83 (as for the beam) and D84 (the two-way panel's middle strip). The slab checked deflection only by the span/depth rule (Cl. 23.2.1, or Cl. 24.1 note 2). It can now calculate the deflection of a metre strip across the short span by Annex C, and the crack width of each reinforced face by Annex F.

| Item | State |
|---|---|
| STR-069 Slab: calculated deflection and crack width | done (23 December 2026) |

## What the engineer sees

* A new group, **Serviceability**, at the end of the slab's properties. **Deflection check** is the span/depth rule (the default, so every saved slab designs as before) or **Calculated**. Calculated shows the same four inputs as the beam's: the sustained part of the imposed load (0.3), the age when loaded (28 days), the ultimate shrinkage strain (300 x 10^-6) and whether cracks are harmful.
* Section 7 of the sheet becomes **7. Deflection and crack width by calculation (Annex C, Annex F)**. The span/depth rule's ratios are still printed first, for comparison only; then the materials, the service loads, the strip's sections at mid-span and over a continuous long edge, the strip's analysis (the equal spans of a one-way strip and their support moments, or the two-way panel's middle strip load), and for each load (total, dead, permanent, permanent with E_ce) k_2, k_1, the weighted properties, I_eff and the deflection; then shrinkage, creep, the total and the two checks of Cl. 23.2; and the crack width of each reinforced face with its checks.
* The key results add the final deflection and the greatest crack width.

## The calculation

A strip one metre wide across the short span, from the service loads (factor 1.0, Table 18):

1. **The strip.** One-way and simply supported: a simply supported beam of span l_x. One-way and continuous: the end span of three equal spans (one long edge discontinuous) or the middle of five (both continuous), analysed by the three-moment equation without redistribution under the arrangements of Cl. 22.4.1. Two-way: the short span's middle strip, a beam of span l_x with the panel's support moments alpha_x- w l_x^2 at its continuous long edges and the load w_x that gives the panel's span moment, w_x l_x^2/8 = M_x+ + (M_1 + M_2)/2 (Table 26, or Table 27 with no support moments).
2. **Sections.** At mid-span the bottom bars along l_x in tension; over a continuous long edge the top bars in tension and the bottom bars in compression. Each has I_gr = b D^3/12, M_r = f_cr I_gr / (D/2) and the cracked x, I_r and z with m and with m_ce.
3. **Weighting** (Annex C-2, Table 25) where an end is continuous: k_2 = (M_1 + M_2)/(M_F1 + M_F2), k_1 from the table, X_e = k_1 (X_1 + X_2)/2 + (1 - k_1) X_0; a discontinuous edge takes the middle's values. **I_eff** at the greatest sagging, between I_r and I_gr.
4. **Deflection** of the strip under its load and end moments at the point where the total load's deflection is greatest; the dead and permanent loads' deflections at the same point.
5. **Shrinkage** a_cs = k_3 k_4 eps_cs l_x^2 / D, k_3 = 0.125, 0.086 or 0.063 by the strip's continuous ends, k_4 from the mid-span steel. **Creep** a_cc = a_i,cc(perm) - a_i(perm) with E_ce.
6. **Checks**: a_i + a_cs + a_cc not above l_x/250 (Cl. 23.2(a)); a_cs + a_cc + (a_i - a_i,dead) not above l_x/350 or 20 mm (Cl. 23.2(b)).
7. **Crack widths** (Annex F) at the design moments under the service loads, for the bottom bars both ways and the top bars over continuous edges both ways, midway between bars (the bars along l_y the inner layer), against Cl. 35.3.2.

**The worked example** (the slab's defaults, Calculated): a corner panel, 3.3 x 4.5 m clear, 150 mm, M25 and Fe 415, 1.5 kN/m2 finishes and 3 kN/m2 imposed, long edge 2 and short edge 2 continuous (Table 26 case 4, l_y/l_x = 1.349), T8 bars. 34 of 34 checks pass.

| Quantity | Value |
|---|---|
| Effective short span l_x | 3416 mm |
| Middle strip's load w_x under g + q = 8.25 kN/m2 | 5.605 kN/m, with 6.54 kN m/m at long edge 2 |
| k_2; k_1 | 0.600; 0.030 |
| M_r; greatest sagging | 13.13; 5.23 kN m/m: uncracked, I_eff = I_gr = 281.2 x 10^6 mm4/m |
| a_i; a_cs; a_cc | 0.75; 0.58; 0.89 mm |
| Final deflection (limit) | 2.22 mm (13.66) |
| After the partitions (limit) | 1.74 mm (9.76) |
| Crack widths | top over long edge 2, 0.060 mm; bottom along l_x, 0.001 mm; the faces along l_y, nil; against 0.3 mm |

A one-way interior strip (3.6 x 8.0 m clear, 130 mm, 5 kN/m2 imposed, T10 at 160 bottom and 110 top): the middle of five equal spans, worst with the imposed load on alternate spans; k_1 0.084, I_eff 58.3 x 10^6 mm4/m (cracked), a_i 7.08 mm, final 9.39 mm against 14.78, after the partitions 8.78 against 10.56; crack widths 0.144 and 0.154 mm.

## Decisions

* **D83 carries over.** The calculation replaces the span/depth rule only when chosen; the rule stays the default and its ratios are printed for comparison. The crack width comes with the calculated route.
* **D84: a two-way panel by its short span's middle strip.** The engine designs one panel by Table 26's coefficients, without a plate analysis. The middle strip across the short span, loaded so that with the panel's support moments it has the panel's span moment, is the nearest thing to the code's beam method that the panel's own moments give. It overstates the deflection of an elastic plate by about half (the coefficients are ultimate moments with redistribution), which is on the safe side; the register says so (interpretation 230) and lists it for cross-checking.
* **One shared engine.** The continuous beam's span state, weighting and deflection (`continuous_serviceability.py`) serve the strip unchanged: its sections are typed by a protocol that both the beam's and the strip's sections meet. No new endpoint, table or screen: five inputs in the element's schema.

## Limits

* Temperature effects are not calculated, nor the long span's deflection.
* A continuous one-way strip is one of equal spans; the true neighbouring spans are not entered.
* Slab panels (a floor of panels, `slab_panels`) take the same method on each panel's final moments of Cl. 24.4.1 since STR-070 (note 44).
* The crack width is checked midway between bars of each reinforced face; the top bars at discontinuous edges, the edge strips and the torsion steel are not checked.

## How it is built

* `modules/structural/domain/slab_serviceability.py` (pure): the strip's sections, its analysis (one-way equal spans by `continuous.arrangements` and `support_moments_loads`; two-way middle strip), the span state for each load (`continuous_serviceability.span_state`), shrinkage and creep, the checks, the crack widths, the sheet's steps and `data.serviceability`.
* `continuous_serviceability.py`: a `Section` protocol for `span_state`, so a strip's section serves as well as a beam's.
* `slab.py`: the five inputs, engine 1.1.0; section 7 on the calculated route, the key results.
* `tests/handcheck/check_slab_serviceability.py`: 16 cases, 1752 values and verdicts, independent (Hardy Cross for the equal spans, Table 26 typed a second time, Table 27 from Rankine and Grashoff, strips and bisection for the sections, virtual work and golden section for the deflection, the crack width scanned along the face). Twelve planted faults are all caught.
* `tests/unit/test_slab_serviceability.py`, and an API test of the schema, a saved design and both reports.
