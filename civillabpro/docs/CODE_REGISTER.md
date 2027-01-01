# Code register

The standards the engines implement: their status, the clauses taken, every place where the text was interpreted, and what still has to be cross-checked against a printed copy. An engine is not released until its codes are entered here.

**The comparison with a printed copy is not required** (decision D53, 9 December 2026: STR-009 dropped). The "To cross-check" lists stay as the record of which values rest on the text as commonly published and on secondary sources; nothing in them has been compared with a printed, amended copy.

Status last checked: 16 November 2026. Column clauses added 17 November 2026; slab and footing clauses 18 November 2026; estimation rules 21 November 2026; the standards library's reading of references 6 December 2026; the CPHEEO manual's population forecast and water demand 26 December 2026; IS 3370 31 December 2026.

## IS 456:2000, Plain and reinforced concrete: code of practice (fourth revision)

| | |
|---|---|
| Publisher | Bureau of Indian Standards, CED 2 |
| Status | Current. Reaffirmed 2021. |
| Amendments | Nos. 1 to 6. Amendment No. 6 is dated April 2024 (published August 2024); the excerpt consulted changes Cl. 5.1 (cement references, including composite cement to IS 16415) and deletes Cl. 17.5 in favour of a load test under Cl. 17.6. None of the clauses listed below is touched by that excerpt. |
| Revision | A fifth revision ("Structural concrete") has been in draft; secondary sources report it was circulated for comment in 2025 and was still being processed in early 2026. IS 456:2000 remains the enforceable standard. Review this entry when the revision is published. |
| Used by | beam engine 1.5.0, continuous beam engine 1.3.0, column engine 1.0.0, slab engine 1.0.0, footing engine 1.0.0 |

### Clauses taken

| Clause | Subject | Where |
|---|---|---|
| Table 2, Cl. 6.1 | concrete grades; design rules hold to M55 | `is456.CONCRETE_GRADES` |
| Cl. 5.6.3 | Es = 200 000 N/mm2 | `is456.ES` |
| Table 5 | minimum grade for exposure | `min_grade` |
| Table 16, Cl. 26.4.1 | nominal cover; not less than the bar diameter | `nominal_cover`, beam check `cover_bar` |
| Table 18 | load factor 1.5 on DL + LL | beam input default |
| Cl. 22.2(a), (c) | effective span of simply supported beams and cantilevers | `beam.compute_forces` |
| Cl. 22.6.2.1 | critical section for shear at d from the face of the support | `beam.compute_forces` |
| Cl. 23.2.1, Fig. 4, Fig. 5 | span to effective depth ratios and modification factors | `tension_modification_factor`, `compression_modification_factor` |
| Cl. 23.3 | lateral stability limits | beam check `lateral` |
| Cl. 26.2.1, 26.2.1.1 | development length, design bond stress | `development_length`, `bond_stress` |
| Cl. 26.2.3.3(a) | one third of Ld into a simple support | bar schedule |
| Cl. 26.3.2 | minimum clear distance between bars | `min_clear_bar_spacing_*` |
| Cl. 26.3.3, Table 15 | maximum clear distance between tension bars | `max_clear_bar_spacing` |
| Cl. 26.5.1.1 | minimum and maximum tension steel | `min_tension_steel`, `max_steel` |
| Cl. 26.5.1.3, 26.5.1.7(b) | side face reinforcement | `beam_detailing.side_face_bars` |
| Cl. 26.5.1.5, 26.5.1.6, 26.5.1.7(a) | stirrup spacing limits, minimum shear steel | beam shear section |
| Cl. 29 | deep beams (definition only: the engine stops) | beam stop state |
| Cl. 38.1, Fig. 21, Fig. 23 | assumptions for flexure, stress block, steel stress-strain curves | `xu_max_ratio`, `steel_design_stress`, `moment_capacity` |
| Cl. 40.1 to 40.4, Table 19, Table 20 | shear | `tau_c`, `tau_c_max`, `stirrup_spacing_for_shear` |
| Cl. 41.3, 41.4 | torsion: equivalent shear and moment, transverse steel | `beam.compute_forces`, beam shear section |
| Annex G-1.1, G-1.2 | moments of resistance of rectangular sections | `limiting_moment`, `design_rectangular` |

### Interpretations

1. **Neutral-axis limit, Cl. 38.1(f).** The engine uses the strain condition itself, xu,max/d = 0.0035 / (0.0055 + 0.87 fy/Es), unrounded (0.531, 0.479, 0.456 for Fe 250, 415, 500). The note to the clause prints 0.53, 0.48, 0.46. The unrounded value holds for every grade, reproduces the limiting-moment factors of SP 16 Table E (0.149, 0.138, 0.133) and is lower than the rounded value for Fe 415 and Fe 500.
2. **Singly reinforced steel, Annex G-1.1(b).** Solved in the form printed in SP 16, with 4.6 for 4/0.87. The provided bars are then checked independently against the stress block of Cl. 38.1 (lever arm d - 0.42 xu). The code's two expressions differ by up to 0.4 % because G-1.1(b) rounds the lever-arm factor 1.015 to 1; the bars are selected to satisfy both.
3. **Compression steel, Annex G-1.2.** The concrete displaced by the compression bars is deducted (fsc - 0.446 fck), following SP 16 Cl. 2.3.2. The code's expression omits the deduction; deducting is on the safe side.
4. **Steel curve for HYSD bars.** Fig. 23A is generated from 0.87 fy at the stress levels 0.80 to 1.0 with inelastic strains 0, 0.0001, 0.0003, 0.0007, 0.0010, 0.0020, interpolated linearly. Used for Fe 415, Fe 500 and Fe 550.
5. **Table 19 between rows and columns.** Linear interpolation in pt; grades above M40 take the M40 column; grades between columns take the lower column.
6. **Table 15 for Fe 550.** The table lists Fe 250, 415 and 500 (300, 180, 150 mm), which equal 75 000 / fy. That relation is used for Fe 550 (136 mm).
7. **Fig. 4 and Fig. 5.** Taken as the expressions in SP 24: kt = 1 / (0.225 + 0.00322 fs + 0.625 log10 pt) not above 2.0; kc = 1 + pc / (3 + pc) not above 1.5. Hanger bars are not counted as compression steel.
8. **Shear in cantilevers.** The face shear is used without the reduction of Cl. 22.6.2.1, because the support may be indirect.
9. **Torsion stirrups.** Only the outer closed hoop (two legs) is counted in Cl. 41.4.3; x1 and y1 are taken to the stirrup centre line.
10. **Table 16 notes.** The reductions in cover allowed by the notes to the table are not taken.
11. **Fe 550.** Designed with the same rules as Fe 500 (IS 1786 grades; Cl. 40.4 still limits stirrup strength to 415 N/mm2).

### To cross-check against a printed copy of the code with all six amendments

The values below were transcribed from the 2000 text as commonly published. Each is guarded by a test, but a printed, amended copy is the authority.

* Table 19, all 78 values (test: each within 0.011 N/mm2 of the SP 16 closed form).
* Table 20; Table 16; Table 5; Table 15.
* Cl. 26.2.1.1 bond stresses for M20 to M40 (test: the familiar multiples 47d, 40d, 57d, 45d).
* Whether Amendments 1 to 5 alter any clause in the table above. Their text was not read when this entry was written; Table 16 and Table 5 (durability) are the first to confirm.
* Cl. 23.3 limits (60 b or 250 b^2/d; 25 b or 100 b^2/d).

### Beam engine 1.1.0: flanged sections (T and L)

The code text was not read (as for the column); the effective-width formulas, Annex G-2 and the 60 percent rule of Cl. 23.1.1 were corroborated by secondary sources.

| Clause | Subject | Where |
|---|---|---|
| Cl. 23.1.1(b) | transverse reinforcement over the beam when the slab spans parallel to it | flag |
| Cl. 23.1.2(a) to (d) | effective width of T, L, isolated T and isolated L flanges, not more than the width available | `is456.effective_flange_width` |
| Annex G-2.1 | neutral axis in the flange: a rectangle b_f wide | `is456.design_flanged` |
| Annex G-2.2, G-2.2.1, G-2.2.2 | neutral axis in the web: web rectangle plus outstands at 0.45 f_ck over y_f; x_u for x_u,max below the limit | `is456.flanged_concrete`, `design_flanged`, `moment_capacity_flanged` |
| Cl. 23.2.1(e), Fig. 6 | span/depth reduction for flanged beams; percentages on b_f d | `is456.flanged_reduction_factor`, beam deflection section |
| Cl. 40.1 | shear on the web width | beam shear section |
| Cl. 26.5.1.1 | minimum and maximum steel on the web width | beam flexure section |
| Cl. 23.3 | lateral stability with b the breadth of the compression face (the flange) | beam check `lateral` |

### Beam engine: flanged interpretations

42. **y_f in the web range.** y_f = min(0.15 x_u + 0.65 D_f, D_f) is used for every neutral axis below the flange. It equals D_f exactly when D_f <= 3/7 x_u, the condition the code states as D_f/d <= 0.2 at x_u,max. With x_u below x_u,max (G-2.2 lets x_u replace x_u,max) the literal G-2.2.1 would keep D_f even where the flange reaches below the uniform part of the stress block; using y_f there is on the safe side and keeps the compression continuous at x_u = D_f (0.45 x 0.8 = 0.36). Same reading as Pillai and Menon.
43. **Neutral axis in the flange** when M_u <= 0.36 f_ck b_f D_f (d - 0.42 D_f), or when D_f >= x_u,max; then G-1.1(b) with b = b_f.
44. **Compression steel in a flanged section** carries M_u - M_u,lim with M_u,lim from G-2.2 at x_u,max, as in G-1.2 (concrete displaced deducted, interpretation 3).
45. **l_0** is the effective span unless entered; for continuous beams the user enters it (about 0.7 l, Cl. 23.1.2 note).
46. **Flange in tension** (a cantilever's support): the web is designed as a rectangle; Fig. 6 still reduces the span/depth ratio, with p_t on b_w d (on the safe side).
47. **Self-weight** of a flanged beam is the rib below the slab, b_w (D - D_f); the slab is part of the dead load entered. Quantities measure the rib, and an L-beam's outer face is formed to the full depth.
48. **Maximum steel** 0.04 b_w D (Cl. 26.5.1.1(b) printed as 0.04 b D).

### Beam engine: flanged, to cross-check against a printed copy

* Fig. 6: the curve's end points (0.8 up to b_w/b_f = 0.3, linear to 1.0). One handbook tabulates 0.82 at 0.3 and 0.80 at 0.1, which no straight line through those points matches; BS 8110 Table 3.9, from which the figure appears to derive, gives 0.8 up to 0.3 with linear interpolation.
* Cl. 23.1.2(c), (d): the isolated-beam expressions, and whether b is the actual flange width (as used).
* Cl. 23.1.1(b): the extent of the transverse bars (the corroborating sources give the 60 percent but not the extent).
* Annex G-2.2: the wording that lets x_u replace x_u,max.

### Beam engine 1.2.0: curtailment and stirrup zones (STR-016)

| Clause | Subject | Where |
|---|---|---|
| Cl. 26.2.3.1 | bars extend beyond the point where they are no longer needed by the greater of d and 12 phi | `beam.curtail_and_zones` |
| Cl. 26.2.1 | development length either side of the section of maximum stress | the same |
| Cl. 26.2.3.2(a), (b), (c) | bars stopped in a tension zone: shear at most 2/3 of the resistance; or closer stirrups along the stopped bars; or twice the steel needed and shear at most 3/4 | the same |
| Cl. 26.2.3.3(a) | a third of the positive steel to the supports of simple members | `beam.split_for_curtailment` |
| Cl. 40.4, 26.5.1.5, 26.5.1.6 | stirrup spacing by the shear diagram; minimum shear steel, 0.75 d, 300 mm | stirrup zones |

### Beam engine: curtailment interpretations

59. **Which bars stop.** The second layer, or alternate bars of a single layer; at least two bars (the corners, which carry the stirrups) and a third of the area continue. A single layer of two bars is not curtailed.
60. **Where.** From the factored load's moment diagram (simple span w x (l - x)/2 between centre lines, cantilever w (l - x)^2/2), the resistance of the continuing bars with the other face's bars as compression steel. Cut-offs are set out in 50 mm steps towards the supports (away from the support on a cantilever).
61. **Condition (b)** takes the excess as the stirrup area above the larger of the shear demand at the cut-off and the minimum of Cl. 26.5.1.6, over 3/4 d along each stopped bar, at no more than d/(8 beta_b); f_y in 0.4 b s/f_y is that of the stirrups.
62. **Not worth it.** No curtailment when the cut-off falls within d of a support, or when the closer stirrups of condition (b) weigh as much as the steel the stopped bars save. The sheet says which.
63. **Stirrup zones.** The spacing designed at the critical section is kept from each support to where the shear falls to the resistance at the wider spacing (minimum shear steel, 0.75 d or 300 mm), with tau_c of the bars that run to the support. Every gap between stirrups is the least spacing required anywhere over it.
64. **Forces entered** give no diagram: no curtailment and one spacing, as before.

### Beam engine 1.5.0: deflection and crack width by calculation (STR-018)

Chosen with the input **Deflection check**, in place of the span/depth rule (D83). The code text was not read; the clauses below are as commonly published. The calculation is in `engineering/serviceability.py` (pure) and `beam.calculated_serviceability`.

| Clause | Subject | Where |
|---|---|---|
| Cl. 5.6.3 | E_s = 200 000 N/mm2; the modular ratio m = E_s/E_c | `serviceability.ES` |
| Cl. 6.2.2 | flexural strength f_cr = 0.7 sqrt(f_ck) | `serviceability.flexural_strength` |
| Cl. 6.2.3.1 | short-term modulus E_c = 5000 sqrt(f_ck) | `serviceability.ec_short` |
| Cl. 6.2.4.1 | ultimate shrinkage strain 0.0003 without test data (the input's default) | `serviceability.SHRINKAGE_STRAIN` |
| Cl. 6.2.5.1 | creep coefficient 2.2, 1.6 and 1.1 for loading at 7 days, 28 days and 1 year | `serviceability.CREEP_COEFFICIENT` |
| Table 18 | the partial safety factor 1.0 on dead and imposed load at the serviceability limit state | the service moments |
| Annex C-1 | the final deflection is the short-term plus the long-term (shrinkage and creep) | the total |
| Annex C-2 | I_eff = I_r / [1.2 - (M_r/M)(z/d)(1 - x/d)(b_w/b)], I_r <= I_eff <= I_gr; M_r = f_cr I_gr / y_t | `serviceability.effective_inertia`, `cracking_moment` |
| Annex C-3 | a_cs = k_3 psi_cs l^2, psi_cs = k_4 eps_cs / D; k_3 0.125 simply supported, 0.5 cantilever; k_4 0.72 or 0.65 (p_t - p_c)/sqrt(p_t), not above 1.0 | `serviceability.shrinkage_k4`, `shrinkage_deflection` |
| Annex C-4 | a_cc(perm) = a_i,cc(perm) - a_i(perm), a_i,cc with E_ce = E_c/(1 + theta) | `beam.calculated_serviceability` |
| Cl. 23.2(a), (b) | final deflection not above span/250; after the partitions and finishes not above span/350 or 20 mm, whichever is less | beam checks `deflection`, `deflection_after` |
| Annex F-1 | W_cr = 3 a_cr eps_m / [1 + 2 (a_cr - C_min)/(h - x)]; eps_m = eps_1 - b (h - x)(a - x) / [3 E_s A_s (d - x)]; the steel strain not above 0.8 f_y/E_s; eps_m not positive: uncracked | `serviceability.crack_width`, `mean_strain`; checks `steel_strain`, `crack_width` |
| Cl. 35.3.2 | crack width 0.3 mm in general; 0.2 mm where cracks are harmful (weather, moisture, soil); 0.004 times the nominal cover to the main bars for particularly aggressive exposure | `serviceability.crack_width_limit` |

### Beam engine 1.5.0: interpretations

216. **The cracked section** is elastic: the concrete in tension is ignored, the steel in tension counts m A_st and the steel in compression (m - 1) A_sc, the concrete it displaces deducted; a bar of the other face that falls below the axis counts m A_sc, in tension. Every bar on each face is counted, the hangers too: the calculation is of the section as built (the span/depth rule's Fig. 5 still ignores hangers, as before). A T or L beam's flange in compression is the effective width b_f of Cl. 23.1.2, with the axis in the flange or in the web; a flange in tension (a cantilever's) is ignored in the cracked section but kept in the gross section, which sets M_r. The lever arm z is that of the elastic stresses, I_r / [m A_st (d - x)], the compression steel included. One I_eff serves the whole span, from the moment where it is greatest (mid-span, or a cantilever's support), and the deflection is K M l^2 / (E I_eff) on the effective span, K = 5/48 or 1/4 for a uniform load. I_r/den above I_gr, or a denominator not above nought (a section far from cracking), takes I_gr; below I_r takes I_r.
217. **Shrinkage.** p_t and p_c are on the web, b_w d, which for a T or L beam gives larger percentages and a larger k_4 than the flange (on the safe side). The text gives k_4 from p_t - p_c = 0.25; below 0.25 the same 0.72 expression is used, which tends to nought; where p_c is not less than p_t, k_4 is nought. The shrinkage strain is an input in units of 10^-6, 300 (Cl. 6.2.4.1) by default; 0 leaves shrinkage out.
218. **Creep and the permanent load.** The permanent load is the dead load, with the self-weight, plus a sustained part psi of the imposed load, an input (0.3 by default; IS 456 gives no value, and the quasi-permanent factors commonly used, as in EN 1990, are about 0.3 for homes and offices, 0.6 for shops and assembly and 0.8 for storage). theta is Cl. 6.2.5.1's value for the age chosen (7 days, 28 days, 1 year; no other age, no interpolation). With E_ce the cracked section is worked out again with m_ce = E_s / E_ce, and I_eff from it with the same M_r; each load's I_eff (total, permanent, dead) is from that load's own moment.
219. **The limits of Cl. 23.2.** (a) The final deflection is a_i under the total service load plus a_cs plus a_cc, against span/250. (b) The deflection after the partitions and finishes takes all the shrinkage and creep as occurring after them (partitions built soon after the props come out, on the safe side) and the short-term deflection of the whole imposed load, a_cs + a_cc + (a_i,total - a_i,dead), against span/350 or 20 mm. The span is the effective span, a cantilever's effective length. Temperature effects are not calculated (there is no input for them); the sheet says so. On this route the span/depth ratio of Cl. 23.2.1 is shown for comparison but is not a check (D83).
220. **The crack width** is worked out at the total service moment (load factor 1.0) with the short-term modulus, on the cracked section of interpretation 216, at the tension face (a = h). b in eps_m is the web width; for a flange in tension the width at the tension steel would be the flange's, and the web is taken, giving less stiffening (on the safe side). It is worked out at two points of the tension face: its corner (a_cr from the corner bar, whose centre is c + d_st + d_b/2 from both faces) and midway between adjacent bars of the outer layer; the hand check scans the whole face, every bar of both layers, and finds the greatest at one of them. The side faces are not checked (the side-face bars of Cl. 26.5.1.3 control cracking up a deep web), nor the flange beyond the web when it is in tension (the slab's own bars control cracking there). The bar spacing check of Cl. 26.3.3 (Table 15) stays, as Cl. 43.1 relies on it.
221. **Crack width limits.** 0.3 mm in general; 0.2 mm where the engineer marks cracks as harmful (an input: exposed to weather, continuously to moisture, or in contact with soil); for severe, very severe and extreme exposure, 0.004 times the cover to the main bars (c + d_st), and not above 0.2 mm, since those exposures are moist or aggressive too. With forces entered there are no service loads: the span/depth rule is used, with a note saying so.

### Beam engine 1.5.0: to cross-check against a printed copy

* Annex C-2: the I_eff expression, its bounds and the definitions (b the breadth of the compression face; M the maximum service moment).
* Annex C-3: k_3 (0.5, 0.125, 0.086, 0.063) and k_4 (0.72, 0.65; the 0.25 and 1.0 thresholds; the cap of 1.0).
* Annex C-4: E_ce = E_c / (1 + theta) and a_cc(perm) = a_i,cc(perm) - a_i(perm).
* Cl. 6.2.2 (0.7), Cl. 6.2.3.1 (5000), Cl. 6.2.4.1 (0.0003), Cl. 6.2.5.1 (2.2, 1.6, 1.1).
* Cl. 23.2(a) and (b): span/250; span/350 or 20 mm.
* Annex F-1: the two expressions, the strain limit 0.8 f_y/E_s, and whether E_c is the short-term modulus (as used) or one reduced for long-term effects.
* Cl. 35.3.2: 0.3 mm, 0.2 mm and 0.004 times the nominal cover, and the exposures each applies to.

### Continuous beam engine 1.1.0: curtailment and stirrup zones (STR-016)

65. **Diagrams.** The moment and shear along each span are the elastic envelope of the Cl. 22.4.1 arrangements (`engineering/continuous.py`), scaled up per span (sagging) and per support end (hogging, shear) wherever their peaks fall below the Table 12 and 13 values the sections were designed for; never scaled down. *Superseded in continuous beam 2.0.0 (STR-043) by interpretation 125: the envelope is fitted to the tables exactly, scaled down as well as up.*
66. **Top bars over a support.** As for the simple beam, a third of the area and at least two bars (the long bars) run to the point of inflection and beyond (Cl. 26.2.3.4, interpretation 54); the others stop beyond the point where the long bars suffice by the greater of d and 12 phi, and at least L_d from the face. Cl. 26.2.3.2 is applied at each cut-off. Over the C supports every distinct side is checked (span 2's end, span 3's start, a span between two C supports) and the farthest cut-off governs.
67. **Bottom bars.** A third of the area and the corner bars run into the supports (the code asks a quarter at continuous supports, Cl. 26.2.3.3(b); a third is used throughout). The others stop the greater of d and 12 phi short of where the continuing bars suffice, and at least L_d either side of the section of greatest moment, taken as the whole region within 0.5 percent of the peak (pattern loading moves the peak off mid-span and flattens it).
68. **One schedule for every interior span.** The governing cut-offs (the longest stopped bars) and the longest stirrup zones over all interior spans, made symmetric; condition (b) bands on both sides. *Superseded in continuous beam 2.0.0 (STR-043): each span has its own cut-offs and stirrup bands (interpretations 86, 90), and the schedule merges alike spans.*
69. **Stirrup zones** use tau_c with the least tension steel and the least d among the span's mid-span and support sections. *Superseded in continuous beam 2.0.0 (STR-043) by interpretation 86: tau_c at each end with the bars certain to reach that section.*
70. **Not worth it** as for the simple beam: no curtailment within d of a support, or where (b)'s stirrups weigh as much as the steel saved.
70a. **Compression steel at the supports.** A support section designed with the bottom bars as compression steel counts only the bars that reach it. Bottom bars are not curtailed where the continuing bars alone would leave a neighbouring support short of A_sc,req, over-reinforced, or below its moment. *Added in continuous beam 1.5.0: until then curtailment could stop bars the support relied on (found in 66 of 193 sampled designs, the T-beam floor case of the hand check among them).*

### Anchorage at simple supports and points of inflection (STR-017)

| Clause | Subject | Where |
|---|---|---|
| Cl. 26.2.3.3(c) | L_d <= M_1/V + L_0, M_1/V raised 30 percent where a compressive reaction confines the bar ends; at a point of inflection L_0 is the greater of d and 12 phi | `beam.anchorage_ok`, `anchorage_check` |
| Cl. 26.2.2.1(b) | anchorage value of a 90 degree bend, 8 phi; of a standard U-type hook, 16 phi | `beam.BEND_90_ANCHORAGE`, `beam.HOOK_ANCHORAGE` |
| IS 2502 | internal radius of bends and hooks, 2 phi (mild steel) and 4 phi (deformed bars); a U-hook's 4 phi straight tail | `rebar.bend_radius`, `beam_detailing.hook_allowance` |

71. **M_1** is computed with all the bars that reach the point at f_d and the neutral axis from equilibrium, without the x_u,max limit ("assuming all reinforcement at the section to be stressed to f_d"); a compression flange counts where there is one, compression steel does not (on the safe side).
72. **V** at a simple support is the shear at the face (the simple beam's w_u l_c/2, the continuous beam's Table 13 value at the end support); at a point of inflection, the scaled shear envelope there (the envelope fitted to the tables since continuous beam 2.0.0, interpretation 125).
73. **L_0** at a simple support is the straight bar beyond the centre of the support, plus the anchorage value of a bend or hook at its end. A straight bar ends at cover from the far face: w_s/2 - cover. A bent or hooked bar's straight part ends where the bend starts, r + phi inside the bar's outer face (r the IS 2502 radius): w_s/2 - cover - (r + phi), plus 8 phi for a 90 degree bend or 16 phi for a U-hook. *Corrected in beam 1.4.0 and continuous beam 1.4.0 (STR-037): until then the bend's 8 phi was added to the full w_s/2 - cover, which counted the r + phi of bar inside the bend twice (5 phi for deformed bars, 3 phi for mild steel, on the unsafe side).* The 1.3 factor is taken at every simple support (the beam bears on a wall or column); not at points of inflection.
74. **Enforced, not only checked.** Both beams' bar selection rejects bottom bars that fail the clause even with a U-hook (the continuous beam at its end supports and its points of inflection, with a 2 percent margin on the shears because the final check uses the spans of the bars chosen); curtailment is withdrawn where the continuing bars alone would fail. If nothing passes, the design stops with that reason.
76. **End detail, the least that serves.** Straight, then a 90 degree bend, then a standard U-hook, the first that meets Cl. 26.2.3.3(c); bars that Cl. 26.2.3.3(a) already bends (the support shorter than L_d/3) start from the bend. The sheet states each step up. The hook is scheduled as "U-hook both ends" (simple beam) or "U-hook at the end support" (continuous beam's end spans), cutting length A plus the hook allowance per hook, pi (r + phi/2) + 4 phi - (r + phi), rounded up to 5 mm: about 13 phi for deformed bars and 9 phi for mild steel (the arc on the centre line and the tail, less the straight part the hook replaces, measured to the outside of the bar).
77. **A hook must fit.** Its outside height is 2 r + 2 phi (10 phi for deformed bars). As with the 90 degree bend's leg, the engine does not check that it clears the top bars; with the bar sizes the selection reaches (up to T32) and beams deep enough to carry them this holds, and the drawing shows it.
75. **Points of inflection of the bottom bars** in a continuous beam: where the greatest moment of the scaled envelope (fitted to the tables since 2.0.0, interpretation 125) turns positive next to an interior support; the check uses the larger shear of the span sides concerned.

### Continuous beam engine 1.0.0: clauses taken

The code text was not read. Table 12 and the end-support value of Table 13 were corroborated; the rest of Table 13 and the wording of Cl. 22.2(b), 22.4.1 and 26.2.3.4 are as commonly published.

| Clause | Subject | Where |
|---|---|---|
| Cl. 22.2(b) | effective span of continuous beams: narrow supports as 22.2(a); wide supports: end span l_c + min(d/2, w_s/2), interior spans l_c | `continuous_elastic.effective_spans` (both methods since 2.0.0) |
| Cl. 22.4.1 | arrangements of imposed load: on adjacent spans, on alternate spans | `engineering/continuous.load_arrangements` |
| Cl. 22.5.1, Table 12 | moments of continuous beams over three or more spans within 15 percent; average of the two values at a support between unequal spans; no redistribution | `span_moment`, `support_moment`, `table_forces` |
| Cl. 22.5.1, Table 13 | shears at the end support, either side of the support next to the end, and other interior supports | `support_shear`, `table_forces` |
| Cl. 22.6.2.1 | shear at d from the face | shear section |
| Cl. 23.1.2, note | l_0 = 0.7 l for continuous beams | `make_flange` |
| Cl. 23.2.1(a) | basic span/depth 26 for continuous beams | deflection section |
| Cl. 26.2.3.3 | positive steel into the end supports (one third of L_d) | schedule |
| Cl. 26.2.3.4 | negative steel beyond the point of inflection by the greatest of d, 12 phi, l_n/16 | extents of the top bars |
| Cl. 26.2.5.1(c), (d) | laps in tension (L_d, at least 30 phi) and in compression (L_d,c, at least 24 phi) | `continuous_elastic_detailing.layout` |
| Cl. 29 | deep beams: a continuous beam with l/D below 2.5 stops | stop state |

### Continuous beam engine: interpretations

49. **One design for the whole beam.** Equal spans and one section; the end spans and the interior spans, the supports next to the ends (B) and the other interior supports (C) are designed separately. Spans that differ within 15 percent are entered as the longest, on the safe side. *Superseded in continuous beam 2.0.0 (STR-043): each span and each interior support is designed for its own Table 12 moment on the per-span pipeline (interpretation 124); with equal spans the end spans, the interior spans and the B and C supports still come out alike.*
50. **Dead load fixed, imposed load not fixed** (the two columns of Tables 12 and 13), each factored by the entered load factor.
51. **Table 13 shear** is taken at the face of the support and reduced to d from the face by (w_d + w_l) d (Cl. 22.6.2.1), as for the simple beam. Each span type takes the worse of its two ends, each with its own tension steel for tau_c (bottom steel at the end support, top steel at the interior supports). *Superseded in continuous beam 2.0.0 (STR-043): each end of each span takes its own Table 13 value, and tau_c the bars certain to reach that section (interpretations 86, 124, 125). The shear at d from the face is still the table's less (w_d + w_l) d.*
52. **Support sections** are rectangles of the web width (the flange is in tension) with the lighter of the two adjacent spans' bottom bars as compression steel; where it is needed, those bars continue past the far face of the support by the development length in compression.
53. **Points of inflection** come from an elastic analysis (three-moment equation, knife-edge supports, the end supports free) of every arrangement of Cl. 22.4.1 (imposed load on all spans, on alternate spans, on each pair of adjacent spans); the design moments stay those of Table 12. The analysis runs between centre lines and the extents are set out from the faces.
54. **All top bars over a support** run beyond the furthest point of inflection by the greatest of d, 12 phi and l_c/16, and at least L_d from the face; the code asks this of one third of them (Cl. 26.2.3.4). Partial curtailment is STR-016.
55. **Support bars that meet** (no room for a hanger lapped at both ends) run to mid-span and lap there in tension; the hogging there under the elastic envelope is checked against the weaker of the two sets, their compression steel ignored. In an end span they run on to the end support instead. *Superseded in continuous beam 2.0.0 (STR-043) by interpretations 88 and 126: each set runs at least past mid-span, overlapping the other by a tension lap, and the hogging at every section of the span is checked against the bars developed there.*
56. **Hangers** lap with the support bars in compression (they lie beyond the point of inflection).
57. **The end spans** take the continuous basic ratio 26 (Cl. 23.2.1(a) lists only simply supported, continuous and cantilever).
58. **Cl. 29** for continuous beams: deep when the effective span is less than 2.5 D (2.0 for a simple span).

### Continuous beam engine: to cross-check against a printed copy

* Table 13: every value except the 0.40 at the end support; whether the coefficient multiplies the total load on the effective or the clear span (the effective span is used).
* Cl. 22.2(b): the 1/12 and 600 mm thresholds and the end-span rule.
* Cl. 22.4.1: the two arrangements of imposed load.
* Cl. 26.2.3.4: d, 12 phi, l_n/16, and the one third.
* Cl. 29: 2.5 for continuous beams.
* Cl. 26.2.3.2: the three conditions, and whether f_y in 0.4 b s/f_y is that of the stirrups (as used).
* Cl. 26.2.3.3(b): a quarter of the positive steel into continuous supports (a third is used).
* Cl. 26.2.3.3(c): the wording of M_1 ("all reinforcement at the section stressed to f_d"), the 30 percent increase, and L_0 at a point of inflection.

### Continuous beam engine 1.5.0: elastic analysis with redistribution (STR-036)

The second method of the continuous beam element (`analysis = "elastic"`). The code text was not read; the wording of Cl. 37.1.1 below is as commonly published.

| Clause | Subject | Where |
|---|---|---|
| Cl. 22.2(b) | effective span of each span: narrow supports as 22.2(a); wide supports: end spans l_c + min(d/2, w_s/2), interior spans l_c | `continuous_elastic.effective_spans` |
| Cl. 22.4.1 | arrangements of imposed load with any loads: all spans, alternate spans, each pair of adjacent spans | `engineering/continuous.arrangements` |
| Cl. 22.6.2 | moments at the face of monolithic supports: an option (`support_moments_at`); otherwise the centre line, on the safe side | `continuous_elastic.design` |
| Cl. 22.6.2.1 | shear at d from the face; at the face where a point load lies within d of it | shear section, stirrup bands |
| Cl. 22.7 | redistribution with an elastic analysis by 37.1.1; none with the coefficients | the two methods |
| Cl. 37.1.1(a) | equilibrium: the span moments of every arrangement follow by statics from the modified support moments | `engineering/continuous.redistribute`, `envelopes` |
| Cl. 37.1.1(b) | resistance nowhere below 70 percent of the elastic envelope | `continuous_elastic.Beam` (design envelope) |
| Cl. 37.1.1(c) | no moment reduced by more than 30 percent of the numerically largest elastic moment in the member | check `redistribution_<support>` |
| Cl. 37.1.1(d) | x_u/d + dM/100 <= 0.6 where the resistance is below the elastic moment | bar selection, check `xu_redistribution_<section>` |
| Cl. 26.2.1, 26.2.5.1(c) | top bars of two supports that meet within a span: tension lap, and each set developed in proportion to its embedment | `continuous_elastic_detailing.layout`, `meet_resistance` |

### Continuous beam engine: elastic interpretations

78. **One element, two methods.** The continuous beam element takes `analysis`: Tables 12 and 13 (equal spans, uniform load, unchanged) or elastic analysis. The elastic method takes a table of spans (clear span, dead and imposed uniform load each), a table of point loads (span, distance from the left face, dead and imposed), and a redistribution percentage.
79. **The model.** Knife-edge supports, the end supports free, one EI (or each span's own, interpretation 94b). Each span runs between the ends of its effective span (Cl. 22.2(b)), worked out with the greatest effective depth the bars allow (one layer of T12, or of the bar size entered); that gives the longest spans, on the safe side. The faces lie (l - l_c)/2 inside each end, and point loads are placed from the left face. Point loads lie within the clear span.
80. **Loads.** Dead loads (uniform and point, with the self-weight) on every span; each span's imposed loads (uniform and point together) placed by the arrangements of interpretation 53. Everything is factored by the one load factor entered.
81. **Redistribution.** In every arrangement the hogging at each interior support is held to (1 - r) of the greatest elastic hogging there; moments below that are left as they are. The span moments follow by statics. The value entered is the most applied. Where a support's section cannot meet it (its moment, or Cl. 37.1.1(d)), the engine first gives it more compression steel, raising the bottom bars of the lighter span beside it to their next arrangement (continuous beam 1.6.0). Only where no heavier bars help does that support take 5 percent less redistribution, with the envelope worked out again. The sheet and the summary say which.
82. **Design envelope** = max(redistributed, 0.7 x elastic) at every section, for sagging and hogging (37.1.1(b)). A support's design moment is therefore (1 - r) M_e, never below 0.7 M_e; a span's is the greatest of its design envelope.
83. **Condition (c)** is checked at each support as r M_e <= 0.3 x the largest elastic moment anywhere in the beam; with r <= 30 percent it always holds, and the check states it.
84. **Condition (d).** dM = 100 (1 - M_d / M_e) for the section's design moment against its greatest elastic moment. It applies where the resistance provided is below M_e, with x_u of the bars provided (the compression steel counted). The bar selection passes over arrangements that fail it.
85. **Support moments at the centre lines** of the supports (the analysis nodes) by default: on the safe side, and right where the supports are walls. With `support_moments_at = "faces"` (monolithic construction, Cl. 22.6.2, continuous beam 1.6.0) each support is designed for the greater of the design envelope's hogging at its two faces, and Cl. 37.1.1(d) compares that with the elastic envelope at the same face. The redistribution itself is still worked at the nodes (interpretation 81), and the extents and cut-offs of the top bars come from the envelope as before.
86. **Shear.** V from the redistributed envelope (equilibrium), at d from the face, or at the face where a point load lies within d of it. At each end, tau_c takes the bars certain to reach that section: the first layer, or the continuing part of a single layer. Along the span, closer stirrups go wherever the shear needs a spacing below that of minimum shear steel (0.75 d, 300 mm), with tau_c of the least such steel and the least d of the span and its supports. Every gap between stirrups is the least spacing required anywhere over it.
87. **Sections.** Each span is designed for its own greatest sagging, each interior support for its own hogging. The support takes the lighter of its two spans' bottom bars as compression steel; curtailment keeps those bars (interpretation 70a).
88. **Top bars that meet within a span** (no room for a hanger lapped at both ends) each run at least past mid-span, overlapping by a tension lap. At every section of that span the hogging is checked against the bars developed there, each set in proportion to its embedment beyond the section up to L_d, at the centroid of those bars, with the continuing bottom bars as compression steel.
89. **Deflection** for each span with its own l/d, basic ratio 26. A span with no sagging takes k_t = 2 (Fig. 4 tops out there).
90. **The schedule** merges alike rows (same role, shape, size, lengths and count) across spans and supports. The drawing has an elevation of every span and cross-sections of the heaviest span and support. The workspace's drawing panels pick among the views when there are more than two.

91. **Cantilevers at the ends** (continuous beam 1.6.0, the elastic method). A cantilever's length is taken to the centre of its support (Cl. 22.2(c), the end of a continuous beam), and its moment there, (w_d + w_l) l^2/2 + P l, is a known end moment in the three-moment equation. Each cantilever is loaded and unloaded with every arrangement of Cl. 22.4.1 (dead load always, at the same factor). Its moment is statically determinate, so it is never redistributed.
92. **The cantilever's support** is designed like an interior support: top bars for the greater moment (the centre line, or the faces where monolithic), the bottom bars of the end span as compression steel. Every top bar runs to the tip less cover and is bent down there to the bottom bars. Its L_d must fit between the face and the start of the bend, plus 8 phi; the bar selection passes over bars that would not. The bars run into the span to their extent, uncurtailed. The cantilever's bottom bars are two of the hanger size, from the tip into the support.
93. **The cantilever's checks.** Shear at d from the face, with tau_c of its top bars, sets one stirrup spacing along it; tau_c,max is checked there too. Deflection uses the basic ratio 7 (Cl. 23.2.1), with the length to the centre of the support over d, k_t of the top bars, and no flange factor (the flange is in tension). Next to a cantilever, the end span's bottom bars meet no simple support: no end detail, and Cl. 26.2.3.3(c) is checked at the point of inflection instead.
94. **Uplift.** Every support's reaction is worked out in every arrangement. Where one turns downward (a long cantilever beside a light span), a warning says the beam must be held down there; the analysis assumes it is.
94a. **Supports of their own widths** (continuous beam 1.7.0, STR-041, the elastic method). A table gives each support its width; left empty, every support takes the one support width. A span follows Cl. 22.2(a) only where both its supports are narrower than l_c/12 and 600 mm: l_c + d, not more than its centre-to-centre distance l_c + (w_left + w_right)/2. An end span's allowance l_c + min(d/2, w/2) takes the width of its discontinuous support, and a cantilever's length runs to the centre of its own support. The faces still lie (l - l_c)/2 inside each end of the analysis span (interpretation 79). The bars' lengths, the anchorage at each end support, the quantities and the drawing take each support's width.

94b. **Spans of their own sections** (continuous beam 1.8.0, STR-048, the elastic method). A table lists the spans whose web width or overall depth differs from the beam's; the flange (slab thickness and available width), the materials and the bars are common to all. The analysis takes each span's relative stiffness from the gross section of its web, I = b D^3/12, constant along the span (Cl. 22.3.1(a), the same definition for every span, as the clause requires). The flange is left out of I: it is common to all spans, and the effective flange width of Cl. 23.1.2 varies with each span's l_0, which would make a beam of one section look non-uniform. In the three-moment equation each span's flexibility is l/I; with one section the results are exactly those of 1.7.0. Each span takes its own self-weight, its own d in Cl. 22.2, and is designed, sheared, checked for deflection and curtailed in its own section. A cantilever has the section of the span next to it.

Over an interior support (94b), the top bars are chosen to fit the narrower web, spread across each web (Cl. 26.3.2 and Table 15 checked in each), and checked as the section of each span beside the support (b, and d = that span's D less the bars' centroid) for the support's design moment, with Cl. 37.1.1(d) in each. The compression steel is the lighter bottom bars of the two spans, as before, at their centroid above the soffit. Where the sections differ the sheet gives the steps for each side; the side of least resistance is recorded as the support's section. Shear at each end of a span, the extents of the top bars (d of that span's side) and the cut-offs over a support (the long bars' resistance in each span's section) take each span's own section.

The top is flush and the soffit steps (94b) at the supports: over a support the deeper (or, for quantities, the larger) section beside it runs through. The quantities take each span's section, each support's larger one, and the formwork of the step's face (the larger section less the overlap of the two). The drawing draws each span at its own depth with the step, and section B-B at the face of the span that governs. These are reasonable modelling choices, not clauses: the stiffness of a haunch or of a step within the support is not modelled.

### Continuous beam engine: elastic, to cross-check against a printed copy

* Cl. 37.1.1: the 30 percent and its base ("the numerically largest moment given anywhere by the elastic maximum moments diagram for the particular member"); (b) 70 percent; (d) x_u/d + dM/100 <= 0.6 and the meaning of dM.
* Cl. 22.7: redistribution by 37.1.1 with an elastic analysis; none with the coefficients.
* Cl. 22.6.2: the face moments for monolithic construction, and whether the greater of the two faces is meant where they differ (used).
* Cl. 22.4.1, note: the arrangement of imposed load on all spans where it does not exceed three quarters of the dead load (all arrangements are used regardless).
* Cl. 22.2(c): the effective length of a cantilever at the end of a continuous beam (to the centre of the support, as used).
* Cl. 23.2.1(a): the basic ratio 7 for cantilevers, and whether the length is the effective one (used).
* Cl. 22.3.1: the definitions of relative stiffness, and whether a T or L beam's gross section must include the flange (the web alone is used, interpretation 94b).

### Continuous beam engine 2.0.0: the coefficient method on the per-span pipeline (STR-043)

The two methods share one pipeline (`continuous_elastic.design`). The coefficient method keeps its clauses (the table of continuous beam 1.0.0 above) and takes the elastic method's sections and detailing; `continuous_beam_detailing.py` and `continuous_curtailment.py` are gone. Superseded: interpretations 49, 51, 55, 65, 68 and 69, each marked.

124. **The tables' beam.** The coefficient method designs the beam Tables 12 and 13 describe (`continuous_beam.tables_view`): `spans` spans of the one clear span and loads on supports of the one width, one section, and no point loads, cantilevers or redistribution; the elastic method's inputs are left out. Its effective spans take the greatest effective depth, one layer of T12 or of the bar size entered (interpretation 79): a little longer than with the bars chosen, on the safe side. Each span is designed for its own Table 12 moment (end spans 1/12 and 1/10, interior spans 1/16 and 1/12 of w l^2), each interior support for its own (next to an end support 1/10 and 1/9, the others 1/12 and 1/9), averaged between the spans either side (Cl. 22.5.1); each end of each span takes its Table 13 shear, on the total load over the effective span (`table_forces`). Nothing is redistributed (Cl. 22.5.1), so Cl. 37.1.1(d) does not arise. From there the sections, the bars, tau_c with the bars certain to reach each section, the extents, cut-offs, anchorage, laps, deflection and schedule follow interpretations 86 to 90, span by span and support by support. With tau_c from the certain bars rather than all of them, the stirrups come out closer than in 1.x (125 and 150 mm against 150 and 175 mm in the default beam); the main bars of the hand check's 16 cases are those of 1.x.
125. **The envelope fitted to the tables.** The tables give moments and shears at a few sections; the extents, cut-offs, anchorage and stirrup bands need them along the spans. The elastic envelope of the Cl. 22.4.1 arrangements (interpretation 53) gives the shape and the tables the size. In each span the sagging is scaled by k_s so that its peak is the span's Table 12 moment; the hogging of each half by k_h so that at the support's centre line it is that support's Table 12 moment; the shear of each half moved by dV so that at the face it is that of Table 13, never below nothing (`continuous_elastic.fit_to_tables`). Scaling moves no point of inflection, and the shear at d from the face is the table's less (w_d + w_l) d, as before (interpretation 51). The sheet states k_s, k_h and dV for each span. *Replaces interpretation 65, which only scaled up. Where the elastic hogging at a support exceeds Table 12 (in the default beam by about 6 percent at B), that left the envelope above the moment the section was designed for, and the hand check's wide-support case failed its lap checks.*
126. **Top bars over a span with no point of inflection** (both methods). Where a support's hogging runs the whole span (no point of inflection short of the far support, as in the middle span of three under heavy imposed load), its bars do not run to the far support. They are continued by the tension lap with the far support's set (Cl. 26.2.5.1(c)) and stop half a lap past mid-span, provided that the far set's bars certain to run through to the lap (the first layer, or the continuing part of a single layer) carry at least a third of this set's steel (Cl. 26.2.3.4). Otherwise they run to the extent of interpretation 54. The hogging at every section of the span is checked against both sets, each counted in proportion to its embedment (interpretation 88). *Until 2.0.0 the elastic method ran such bars the whole span from both supports, doubling the top steel there; 1.x of the coefficient method lapped them at mid-span whatever the far set (interpretation 55). On the shared pipeline without this rule the hand check's three-span coefficient case took 305 kg of steel; with it 239 kg (1.x: 237 kg).*

### Continuous beam engine 2.0.0: to cross-check against a printed copy

* Cl. 22.5.1: whether the moments of Table 12 may be taken as the peaks of an envelope of elastic shape along the span (interpretation 125); the code gives them at sections only, and says nothing of where they change sign.
* Cl. 26.2.3.4 with Cl. 26.2.5.1(c): whether bars over a span with no point of inflection may stop at a tension lap with the far support's bars (interpretation 126).

### Continuous beam engine 2.1.0: deflection and crack width by calculation (STR-068)

Chosen with the input **Deflection check** in place of the span/depth rule, for both methods (D83, as for the beam). The code text was not read; the clauses below are as commonly published. The general functions are in `engineering/serviceability.py` (pure, shared with the beam: interpretations 216 to 221 hold here too), the exact greatest sagging in `engineering/continuous.greatest_moment`, and the element's calculation in `continuous_serviceability.py`, called from section 7 of `continuous_elastic.design`.

| Clause | Subject | Where |
|---|---|---|
| Table 18 | the partial safety factor 1.0 on dead and imposed load for the serviceability limit state | the service loads |
| Cl. 22.4.1 | the imposed load on the arrangements that give the greatest moments (all spans, alternate spans, adjacent pairs) | `continuous.arrangements`, the service cases |
| Annex C-2 | for a continuous span, I_r, I_gr and M_r weighted: X_e = k_1 (X_1 + X_2)/2 + (1 - k_1) X_0, X_1 and X_2 at the supports and X_0 at mid-span | `serviceability.weighted`, `continuous_serviceability.span_state` |
| Annex C-2, Table 25 | k_1 from k_2 = (M_1 + M_2)/(M_F1 + M_F2): 0.5 or less 0; 0.6 0.03; 0.7 0.08; 0.8 0.16; 0.9 0.30; 1.0 0.50; 1.1 0.73; 1.2 0.91; 1.3 0.97; 1.4 or more 1.0 | `serviceability.K1_TABLE`, `k1_coefficient` |
| Annex C-3 | k_3 0.086 for a span continuous at one end, 0.063 at both, 0.5 for a cantilever | `serviceability.K3` |
| Annex C-4 | the creep deflection with E_ce, on the permanent load | `continuous_serviceability.calculated` |
| Cl. 22.6.2 | the support moment at the face where the construction is monolithic, for the crack width over the support | `continuous_serviceability.calculated` (`hogging`) |
| Cl. 23.2(a), (b) | span/250; span/350 or 20 mm, for each span and each cantilever | checks `deflection_{i}`, `deflection_after_{i}`, `deflection_cl`, `deflection_cr` and their `_after_` |
| Annex F-1, Cl. 35.3.2 | crack width at the bottom of each span and the top over each support | checks `steel_strain_span_{i}`, `crack_width_span_{i}`, `steel_strain_s{j}`, `crack_width_s{j}` (`_s{j}_span_{k}` where the webs either side differ) |

### Continuous beam engine 2.1.0: interpretations

222. **The sections.** The middle of each span is that span's section with its bottom bars in tension and its top bars (hangers or the bars run through) in compression, a flange in compression at the effective width of Cl. 23.1.2. A support is the section of the span beside it with the support's top bars in tension and, in compression, the bottom bars that reach the support (the lighter set where the two spans' differ, as in the design); a flange is then in tension, kept in the gross section (so in I_gr, y_t and M_r, the centroid moving towards the top) and ignored in the cracked one (interpretation 216). Where the spans either side differ in width, depth or effective flange (l_0 of Cl. 23.1.2 differs with the span), the support has a section on each side, each used for its own span. d and d' are those of the design (the bars' layers).
223. **The weighting.** For each span and each load (the total in its worst arrangement, the dead, the permanent with E_c and with E_ce), M_1 and M_2 are the hogging moments at its supports under that load and M_F1, M_F2 the fixed-end moments of the same loads (a uniform load and point loads), as magnitudes. k_1 is read from Table 25 straight-line between the values given; k_2 at or below 0.5 gives 0 and at or above 1.4 gives 1. A free end (an end support without a cantilever) has no hogging section: its X takes the middle's value, so that X_e = X_0 when both ends are free. A support with a cantilever is continuous. I_eff is worked out by the expression of Annex C-2 with the weighted I_r, I_gr and M_r, at the span's greatest sagging moment under that load (exact, at the ends, the point loads or where the shear is nil), with z, x, d and the breadths of the middle section; with no sagging I_eff is I_gr,e. The span then deflects with I_eff constant along it, as a simply supported span under its loads and its two support moments (closed forms in `serviceability.span_deflection`, end moments taken as the analysis gives them). The total load's arrangement is the one that gives the span its greatest short-term deflection, and every deflection of the span (dead, permanent, with E_ce) is taken at the point where that one is greatest, so that they add up at one point; the sheet gives the point.
224. **I_gr bound applied last.** Where I_r exceeds I_gr (I_gr neglects the steel, and a heavily reinforced section with m_ce can exceed it) or the expression gives more than I_gr, I_eff is I_gr; otherwise it is not less than I_r. With I_r > I_gr the bounds of Annex C-2 conflict; taking I_gr keeps I_eff within the gross section's stiffness. The beam's hand check gives the same results with this order as before.
225. **The service analysis.** The service loads are those of the design with the factor 1.0 (Table 18): the dead load with the self-weight on every span and every cantilever, and the imposed load. The support moments are from the three-moment equation with the design's stiffnesses (each span's web, b D^3/12, when the sections differ, interpretation 94b), without redistribution (redistribution is an ultimate-limit-state device, Cl. 37.1.1) and with the support moments at the centre lines; the coefficient method's beam is analysed the same way (the tables are for ultimate moments and say nothing of deflection). The total load's arrangements are those of Cl. 22.4.1, each with each cantilever's imposed load on and off. The dead and the permanent loads are on every span and cantilever at once: the permanent load is the dead load plus the sustained share psi of the imposed load (interpretation 218), applied as a whole. The creep deflection is a_i,cc(perm) - a_i(perm) of Annex C-4, both with that load's own support moments and its own weighting, the first with E_ce and the cracked sections with m_ce; it can come out upward in a span that the loads beside it lift (a short span between long ones, or the span next to a heavy cantilever), and is then taken as it comes, reducing the total.
226. **Cantilevers.** A cantilever's own deflection is that of a cantilever fixed at the support, w l^4/8 + P l^3/3 over E I_eff, l to the centre of the support, I_eff of the support section (the side of the span beside it) at the cantilever's own moment there, with no weighting (Table 25 is for spans between supports). To it is added the rotation of the span beside it at that support, from the same arrangement, times l: the span's deflected shape carries the cantilever round. Each component (total, dead, permanent, with E_ce) is worked out so; the total's arrangement is the one that gives the greatest tip deflection. Shrinkage is that of a cantilever fixed at the support, k_3 = 0.5 with k_4 from the support section's steel; the rotation the span's shrinkage gives at the support is ignored. The limits of Cl. 23.2 are on l to the centre of the support.
227. **Crack widths.** At the bottom of each span, at its greatest sagging in any arrangement, on the middle section; at the top over each support, at its greatest hogging in any arrangement, at the centre line or, where the support moments are taken at the faces, at the faces (the face of the cantilever too), on the support section. Over a support whose spans differ in web width or depth, each side is checked with its own section and moment; where only the flange differs the web is the same and one check serves (the flange in tension being ignored in the cracked section). The width is worked out by interpretation 220 at the corner and midway between the outer layer's bars, b the web: over a flanged support the corner is that of the web, at the side of the web, and the slab's own bars control cracking in the flange.

### Continuous beam engine 2.1.0: to cross-check against a printed copy

* Annex C-2 and Table 25: the weighting X_e = k_1 (X_1 + X_2)/2 + (1 - k_1) X_0, the definition of k_2 (support moments and fixed-end moments, both as magnitudes), and the ten values of k_1.
* Annex C-3: k_3 = 0.086 for one end continuous and 0.063 for both.
* Whether the code intends I_eff at the mid-span moment or the span's greatest sagging (interpretation 223 takes the greatest, the same where the loads are symmetrical).
* Whether a cantilever's deflection may be taken with the support section's I_eff unweighted, and the span's rotation added (interpretation 226).

### Column engine 1.0.0: clauses taken

**Read this first.** The text of IS 456:2000 could not be read while the column engine was built. The public copy at law.resource.org was outside the reach of the session's page-fetching tool, and a direct download was declined by the session's permission check. The clauses below are implemented from the code as commonly published, and the key rules were corroborated against secondary sources (listed at the end). No printed, fully amended copy has been compared (the comparison was dropped, D53), so every item in "To cross-check" below remains uncompared.

| Clause | Subject | Where |
|---|---|---|
| Cl. 25.1.2 | short when both effective-length ratios are less than 12 | `column.axis_geometry` |
| Cl. 25.2, Table 28 | effective length from end restraint (recommended values) | `column.TABLE_28` |
| Cl. 25.3.1 | unsupported length not more than 60 times the least lateral dimension | check `l_max` |
| Cl. 25.3.2 | one end unrestrained: l not more than 100 b^2/D | check `l_cantilever_*` |
| Cl. 25.4 and note | minimum eccentricity l/500 + D/30, at least 20 mm; about one axis at a time | `column.design_moments` |
| Cl. 26.2.5.1(d) | lap in compression: development length in compression, not less than 24 d | lap length |
| Cl. 26.3.2(a) | minimum clear distance between bars | `column.candidates` |
| Cl. 26.4.2.1 | cover to longitudinal bars 40 mm and not less than the bar; 25 mm for small columns with small bars | `column.min_longitudinal_cover` |
| Cl. 26.5.3.1 (a), (c), (d), (g) | 0.8 to 6 percent; at least four bars; at least 12 mm; at most 300 mm along the periphery | `column.candidates`, checks |
| Cl. 26.5.3.2 (b), (c) | tie arrangement (corner and alternate bars, 75 mm); tie pitch and diameter | `column.restrained_bars`, `column.tie_spacing` |
| Cl. 32.1 | a member longer than four times its thickness is a wall | input validation |
| Cl. 38.1(f) | limiting neutral-axis depth, used for the balanced load P_b | `rc_section.balanced` |
| Cl. 39.1, Fig. 21, Fig. 23 | strain compatibility, including the rule for a neutral axis outside the section | `app/engineering/rc_section.py` |
| Cl. 39.3 | short column with only minimum eccentricity: 0.4 fck Ac + 0.67 fy Asc | `column.evaluate` |
| Cl. 39.6 | biaxial interaction, P_uz = 0.45 fck Ac + 0.75 fy Asc, alpha_n from P_u/P_uz | `column.evaluate`, `column.alpha_n` |
| Cl. 39.7.1 and note 1 | additional moments; initial moment of braced columns | `column.axis_geometry` |
| Cl. 39.7.1.1 | reduction factor k = (P_uz - P_u)/(P_uz - P_b), not more than 1 | `column.evaluate` |

### Column engine: interpretations

12. **Stress block in the section analysis.** The column analysis integrates Fig. 21 exactly (0.67 fck / 1.5 = 0.4467 fck; resultant 0.3616 fck b x_u at 0.416 x_u). The beam engine uses the code-rounded 0.36 and 0.42 of Annex G. The two differ by less than 0.5 percent; a test pins the difference. SP 16's column charts use the exact block.
13. **Displaced concrete.** A bar in the compressed concrete is credited with its steel stress less the concrete stress at its strain, as in SP 16.
14. **Balanced load P_b.** Computed by strain compatibility at the limiting neutral-axis depth of Cl. 38.1(f), measured to the extreme tension row of the actual bars, not from the coefficients of SP 16 Table 60.
15. **Additional moments** are applied only about an axis whose ratio is 12 or more. A ratio of exactly 12 is slender ("short" needs less than 12).
16. **Minimum eccentricity with slenderness.** Per axis: the initial moment, raised to P_u e_min on the axis that takes the minimum eccentricity in that load case, plus k M_a, and never less than the larger end moment. Two load cases, minimum eccentricity about x and then about y (Cl. 25.4, note).
17. **Cl. 39.3** is used only when both axes are short, there are no end moments, and e_min is not more than 0.05 times the dimension on both axes. Otherwise the column is checked for bending, and the sheet says why.
18. **Table 28** is offered as its seven rows with the recommended factors, plus an entered factor. Rows (d) to (g) are treated as sway, (a) to (c) as braced; an entered factor states sway or not. Cl. 25.3.2 is applied to row (g) only, the one end neither held in position nor restrained.
19. **Ties.** Corner bars are held by the perimeter tie. Where bars on a face are 75 mm or less apart, centre to centre, alternate intermediate bars get a cross-tie; otherwise every intermediate bar does. Cross-ties are single legs with 135 degree hooks. The rule allowing open ties between bars tied in two directions at not more than 48 tie diameters is not used, which gives more ties, not fewer. Tie diameter at least a quarter of the largest bar and 6 mm; pitch the least of the least lateral dimension, 16 times the smallest bar and 300 mm, rounded down to 25 mm.
20. **Cover.** With no entry, cover to the ties is the larger of Table 16 and 40 mm less the tie diameter, so the main bars get the 40 mm of Cl. 26.4.2.1.
21. **Two values of the axial capacity.** P_uz of Cl. 39.6 (0.45 and 0.75) is used for alpha_n, for k and for the check P_u <= P_uz. The uniaxial capacities and the interaction diagrams use strain compatibility, whose squash load (0.4467 fck and the steel stress at 0.002) differs slightly.
22. **Bar selection** minimises the mass of main bars, ties and cross-ties per metre of height among symmetric arrangements that meet the detailing rules and pass every strength check. Main steel alone favours many small bars, which tighten the tie pitch and add cross-ties.
23. **Scope**: rectangular tied columns; forces from an external analysis; one lift. Circular columns, tied or helical, are the circular column engine (STR-029, interpretations 142 to 147). Annex E stiffness-based effective lengths and IS 13920 detailing are not covered.

### Column engine: to cross-check against a printed copy

* Table 28: every row's wording and recommended factor (0.65, 0.80, 1.00, 1.20, 1.50, 2.00, 2.00). No secondary source found confirmed all seven.
* Cl. 39.7.1, note 1 (initial moment 0.4 M_u1 + 0.6 M_u2, not less than 0.4 M_u2; total not less than M_u2): corroborated by two secondary sources; confirm the wording and the sign convention.
* Whether Cl. 39.7.1 intends additional moments about both axes once either ratio reaches 12 (interpretation 15).
* Cl. 26.5.3.2(b): whether "spaced not more than 75 mm" is clear or centre to centre, and the exact wording of the 48 tie-diameter rule.
* Cl. 26.4.2.1: the small-column exception (25 mm where the column is 200 mm or less and the bars 12 mm or less).
* Cl. 26.2.5.1(d): 24 diameters as the minimum lap in compression.
* Cl. 25.3.2: 100 b^2/D for an unrestrained end.
* Cl. 39.3: the condition for using the axial formula.
* Whether Amendments 1 to 6 change any of the clauses above.

### Slab engine 1.0.0: clauses taken

The code text was not read for the slab either (same reason as the column). Table 27 was verified by derivation; the other values are as commonly published and the corroborated ones are listed under "Sources consulted".

| Clause | Subject | Where |
|---|---|---|
| Cl. 22.2 | effective span: clear span plus d, not more than centre to centre of supports | `slab._plan` |
| Cl. 22.5.1, Table 12, Table 13 | moment and shear coefficients for continuous one-way strips | `is456_slabs.TABLE_12`, `TABLE_13` |
| Cl. 22.6.2.1 | shear at d from the face of the support | `slab._plan` |
| Cl. 23.2.1, Fig. 4 | span to effective depth with the tension steel factor | slab check `deflection` |
| Cl. 24.1, note 2 | span to overall depth for two-way slabs (l_x up to 3.5 m, imposed load up to 3 kN/m2) | `two_way_span_depth_note2` |
| Cl. 24.4, Annex D-1.1, Table 26 | two-way panels with corners held down | `TABLE_26`, `case_26`, `coefficients_26` |
| Annex D-2, Table 27 | simply supported panels with corners free to lift | `rankine_grashoff`, `TABLE_27_X`, `TABLE_27_Y` |
| Annex D-1.2 to D-1.7 | middle and edge strips; moments to the middle strips; bottom and top steel extents; top steel at discontinuous edges; edge strip steel | `slab_detailing` |
| Annex D-1.8 to D-1.10 | torsion steel at corners: 3/4 of the mid-span steel over l_x/5; half where one edge is continuous; none where both are | `slab._plan`, `TORSION_*` |
| Annex D-1.11 | one-way when l_y/l_x is more than 2 | `slab._plan` |
| Cl. 26.3.3(b) | spacing: main bars 3d or 300 mm; distribution bars 5d or 450 mm | `max_spacing_main`, `max_spacing_distribution` |
| Cl. 26.5.2.1, 26.5.2.2 | minimum steel 0.15 / 0.12 percent; bar not larger than D/8 | `min_steel`, `max_bar_diameter` |
| Cl. 40.2.1.1 | k for solid slabs by overall depth (1.30 at 150 mm or less to 1.00 at 300 mm or more) | `shear_factor_k` |
| Cl. 40.2.3.1 | nominal shear in slabs not more than half of Table 20 | slab check `shear_max` |

### Slab engine: interpretations

24. **Table 27 by formula.** Generated from alpha_x = r^4 / (8 (1 + r^4)) and alpha_y = r^2 / (8 (1 + r^4)) and rounded to three decimals; a test compares the result with the printed values for r up to 2.
25. **Table 26 case from the edges.** The case follows from the number of discontinuous long and short edges (`case_26`); with three discontinuous edges, cases 7 and 8 are told apart by which edge is continuous. Linear interpolation in l_y/l_x; the end values beyond 1.0 and 2.0.
26. **Table 27 is used only** when all four edges are discontinuous and the corners are free. A panel with any continuous edge, or held-down corners, uses Table 26. Corners free with a continuous edge are designed as held down, and the sheet says so.
27. **One-way continuous strips.** An end span (one long edge discontinuous) takes the end-span coefficients of Table 12; an interior span the interior-span ones (1/16 dead, 1/12 imposed). The support moment is the "support next to the end support" value (1/10, 1/9) for both, the larger of the two support rows; shear is the next-to-end value for the side of the support concerned. Tables 12 and 13 assume three or more nearly equal spans (Cl. 22.5.1); the registry entry says so.
28. **Shear in two-way panels.** A strip spanning the short way: V_u = w_u (l_x/2 - d) per metre, on the safe side of the load-sharing of Table 26.
29. **Deflection.** Note 2 of Cl. 24.1 is used where it applies (Fe 415 or mild steel, two-way, l_x up to 3.5 m, imposed load up to 3 kN/m2). Otherwise Cl. 23.2.1 on the short span: basic 20 when both long edges are discontinuous, 26 when either is continuous.
30. **Top steel over continuous edges** extends 0.3 l on each side of the support, where l is the span in the bars' direction (l_x for bars over the long edges). The code lets half the bars stop at 0.15 l; all bars are scheduled to 0.3 l. Bars over a shared support are scheduled whole with this panel: the adjacent panel's schedule must leave them out (the schedule notes say so).
31. **Top steel at discontinuous edges** is half the mid-span steel, 0.1 l into the span, an L-bar down into the support (Annex D-1.6, applied whatever the restraint the support gives).
32. **Bottom bars** run the full span to the far face of the supports less cover, more than the 0.25 l / 0.15 l of Annex D-1.4 asks.
33. **Torsion steel** is detailed as four mats per corner (top and bottom, both ways) of l_x/5; half the area at corners with one continuous edge. Distribution bars under top bars are at the minimum steel.
34. **One bar size per panel**: the smallest that gives spacings of at least 100 mm everywhere (75 mm if none does).

### Slab engine: to cross-check against a printed copy

* Table 26: every row other than those corroborated (case 1 both rows; case 2 negative; case 7 positive; case 9; the first four values of case 5 positive and the first six of case 6 positive). Tests hold the structure (rising with l_y/l_x; negative over positive between 1.27 and 1.40; a negative coefficient exactly where an edge is continuous) and the hand check enters the table independently.
* Table 13: no secondary source reproduced all eight values.
* Annex D-1.4 to D-1.6: the 0.25 l / 0.15 l bottom extents, the 0.15 l / 0.3 l top extents and the 0.1 l at discontinuous edges; whether l is the span in the bars' direction (interpretation 30).
* Cl. 24.1, note 2: the values 35 and 40 and the factor 0.8 for Fe 415.

### Slab engine 1.1.0: deflection and crack width by calculation (STR-069)

Chosen with the input **Deflection check** in place of the span/depth rule (Cl. 23.2.1, or Cl. 24.1 note 2), as for the beam and the continuous beam (D83). The code text was not read; the clauses below are as commonly published. The general functions are those of the beam (`engineering/serviceability.py`: interpretations 216 to 221 hold here too) and the continuous beam's span state and deflection (`continuous_serviceability.span_state`, `greatest`, `deflection_at`: interpretations 223 and 224 hold); the slab's calculation is in `slab_serviceability.py`, called from section 7 of `slab.design_slab`. The method for the two-way panel is decision D84.

| Clause | Subject | Where |
|---|---|---|
| Table 18 | the partial safety factor 1.0 on dead and imposed load for the serviceability limit state | the service loads |
| Cl. 22.4.1 | the imposed load on the arrangements that give the greatest moments, for a continuous one-way strip | `continuous.arrangements`, `slab_serviceability.calculated` |
| Annex D-1.1, Table 26; Annex D-2, Table 27 | the span and support moments of a two-way panel, from which the middle strip's load is found | `slab_serviceability.calculated` (`two_way_load`) |
| Annex C-2, Table 25 | I_r, I_gr and M_r weighted between the continuous edges and mid-span by k_1 from k_2 | `continuous_serviceability.span_state` |
| Annex C-3 | k_3 0.125 simply supported, 0.086 continuous at one end, 0.063 at both; k_4 from p_t at mid-span | `serviceability.K3`, `shrinkage_k4` |
| Annex C-4 | the creep deflection with E_ce, on the permanent load | `slab_serviceability.calculated` |
| Cl. 23.2(a), (b) | l_x/250; l_x/350 or 20 mm | checks `deflection`, `deflection_after` |
| Annex F-1, Cl. 35.3.2 | crack width midway between the bars of each reinforced face | checks `steel_strain_{location}`, `crack_width_{location}` for `bottom_x`, `top_x_cont`, `bottom_y`, `top_y_cont` |

### Slab engine 1.1.0: interpretations

228. **The strip and its sections.** A strip one metre wide across the short span, b = b_w = 1000 mm, no flange. At mid-span its section has the bottom bars along l_x in tension at d_x and no compression steel (the top bars do not reach mid-span); over a continuous long edge, the top bars there in tension at d_x and the bottom bars along l_x in compression at cover + diameter/2 (the bottom bars run into the supports, interpretation 32). The areas are those of the bars detailed, per metre (pi phi^2/4 x 1000/s). The gross section is the plain rectangle (I_gr = b D^3/12, y_t = D/2), its cracking moment M_r = f_cr I_gr / y_t. A discontinuous long edge has no hogging section and takes the middle's values in the weighting (interpretation 223); the half steel of Annex D-1.6 there and the torsion steel at the corners are ignored. The long span is not calculated: the panel has one deflection, and the short span, which carries the larger share of the load, gives it.
229. **A continuous one-way strip as equal spans.** Tables 12 and 13 assume three or more nearly equal spans and the engine designs one panel, so the strip is taken as one of a row of equal spans, each the panel's l_x and section: an end span (one long edge discontinuous) as the first of three spans, an interior span (both long edges continuous) as the middle of five, the span among them least restrained by its neighbours (support moments 3 w l^2/38 under a uniform load, against w l^2/10 for the end span of three). The support moments come from the three-moment equation, without redistribution (Cl. 37.1.1 is an ultimate device), under the arrangements of Cl. 22.4.1 (all spans, alternate spans, each adjacent pair) for the total load; the dead and the permanent loads are on every span. The arrangement taken is the one that gives the strip its greatest short-term deflection, and every deflection is taken at that point (interpretation 223). k_1 is then read from Table 25 as for the continuous beam.
230. **A two-way panel by its short span's middle strip (D84).** The middle strip across the short span is a beam of span l_x that carries the panel's moments M_x+ = alpha_x+ w l_x^2 at mid-span and M_x- = alpha_x- w l_x^2 at each continuous long edge (Table 26; Table 27 has no support moments). Its load is the one that, with those end moments, gives that span moment: w_x l_x^2/8 = M_x+ + (M_1 + M_2)/2, M_1 and M_2 the magnitudes at the left (long edge 1) and right (long edge 2) edges, 0 where discontinuous. It is worked out for each load (total, dead, permanent) from the same coefficients. The strip then deflects as a beam of span l_x under w_x and its end moments, with I_eff weighted by Table 25 (k_2 = (M_1 + M_2)/(2 w_x l_x^2/12)) and at the greatest sagging, as for the continuous beam. The coefficients of Table 26 are ultimate moments with redistribution and some allowance for the load the long span carries at the edges; taking them under service load makes the strip's deflection roughly one and a half times that of an elastic plate of the same stiffness (for the square interior panel, 0.00183 w l^4/EI against plate theory's 0.00126 w l^4/D, D = EI/(1 - nu^2); for the square panel simply supported, 0.00651 against 0.00406), on the safe side. The imposed load is on the whole panel: Table 26 assumes so.
231. **Shrinkage, creep and the limits on the short span.** Shrinkage is a_cs = k_3 psi_cs l_x^2, psi_cs = k_4 eps_cs / D, k_3 by the strip's continuous ends (0.125, 0.086 or 0.063, whatever Table 26 case), k_4 from p_t of the mid-span section (p_c = 0: the strip has no compression steel at mid-span). Creep is a_i,cc(perm) - a_i(perm) on the permanent load g + psi q, each with its own support moments, the first with E_ce and the cracked sections with m_ce. The limits of Cl. 23.2 are on l_x, the effective short span: l_x/250 for the total, and l_x/350 or 20 mm, the lesser, for the deflection after the partitions and finishes (shrinkage, creep and the imposed load's part: a_total - a_i(dead)), as for the beam.
232. **Crack widths at the design moments under service loads.** Each reinforced face is checked at the moment the design took for it, from the service loads g + q (factor 1.0): simply supported, w l_x^2/8; continuous one-way, Table 12, (c_d g + c_l q) l_x^2 at mid-span and the next-to-end support's (g/10 + q/9) l_x^2 over a continuous edge (interpretation 27); two-way, alpha w l_x^2 by Table 26 or 27 for the bottom bars both ways and the top bars over continuous edges both ways. The bars along l_y are the inner layer: their d is d_y and C_min = cover + the outer bar's diameter; at the top over a continuous short edge the bottom bars along l_y are in compression at cover + 1.5 diameters. The section is the metre strip's (interpretation 228), cracked, with m. The width is that of Annex F-1 at the point midway between two bars on the tension face, a_cr = sqrt((s/2)^2 + c_b^2) - phi/2 with c_b = D - d, the greatest on the face (a slab has no corner bar); the limit is that of Cl. 35.3.2 (interpretation 220): 0.3 mm, 0.2 mm where cracking is harmful, and 0.004 x the clear cover to the outer bars, not more than 0.2 mm, in severe exposure or worse.

### Slab engine 1.1.0: to cross-check against a printed copy

* Annex C-3: k_3 = 0.125 for a simply supported member, and whether k_3 for a two-way panel goes by the short span's continuous long edges (interpretation 231).
* Whether the code, or the commentary SP 24, intends the two-way panel's deflection from Table 26's moments under service load, or a plate analysis (interpretation 230 and D84).
* Annex F-1: a_cr midway between bars of the tension face, for a slab, and C_min of the inner layer (interpretation 232).

### Slab panels engine 1.0.0: clauses taken (STR-033)

A floor of two-way panels on a rectangular grid of beams (`slab_panels`). Each panel takes the clauses of the slab engine above; what is new is Cl. 24.4.1, for adjacent panels whose Table 26 support moments differ. The code text was not read (same reason as the column and the slab). The clause is taken as commonly published: where the support moments on either side of a common support differ, (a) the sum of each span moment and the average of its support moments (signs neglected) is kept; (b) the Table 26 support moments are treated as fixed-end moments; (c) the difference is distributed in proportion to the relative stiffness of the panels; (d) the span moments are adjusted to keep (a); and where the support moment rises above its Table 26 value, (1) to (4): the moment over the span is taken as parabolic, and the top bars run beyond its point of contraflexure.

| Clause | Subject | Where |
|---|---|---|
| Cl. 24.4.1 (a), (b), (c) | the sum kept; Table 26 support moments as fixed-end moments; the difference distributed by the relative stiffness | `is456_slabs.panel_stiffness`, `distributed_support_moment`, `slab_panels.trial` |
| Cl. 24.4.1 (d) | the span moments adjusted to keep the sum | `is456_slabs.adjusted_span_moment`; a stop where a span moment is no longer sagging |
| Cl. 24.4.1 (1) to (4) | the moment over the span parabolic; the top bars beyond its point of contraflexure, at least d or 12 bar diameters | `is456_slabs.parabolic_span`, `slab_panels.extents` |
| Cl. 24.5 | the beams carry the load of the panels on either side of them; designed separately | a flag |
| Annex D-1.1, Table 26 | each panel's moments from its edges, continuous or discontinuous; internal edges are continuous | `slab_panels.grid`, `panel_state` |
| Annex D-1.5 | top bars over continuous edges, at least 0.3 l into each panel | `slab_panels.extents` |
| Annex D-1.6 to D-1.11, Cl. 22.2, 22.6.2.1, 23.2.1, 24.1 note 2, 26.3.3(b), 26.5.2.1, 26.5.2.2, 40.2.1.1, 40.2.3.1, Annex G | as in the slab engine, panel by panel | `slab_panels.trial`, `design_slab_panels` |

### Slab panels engine: interpretations

153. **Distribution at each common edge** (Cl. 24.4.1 (b), (c)).
    * The stiffness of a panel across a common edge is 1/l, l its effective span at right angles to the edge (the span of the top bars over it). It is three-quarters of that where the panel's far edge is discontinuous, as for a member pinned at its far end. The thickness and the concrete are the same throughout the floor, so they drop out.
    * The difference is distributed once at each edge, with no carry-over to the panels' other edges: M = M_a - k_a/(k_a + k_b) (M_a - M_b), the same moment on both sides. This is the procedure of the clause as commonly worked: one distribution at each support, from the Table 26 values, each edge on its own.
    * Each edge is distributed from the Table 26 moments, not from moments already changed at another edge of the same panel.
154. **A discontinuous edge in the sums** (Cl. 24.4.1 (a), (d)). Table 26 gives no negative moment at a discontinuous edge, so it enters the average as 0. The top bars of Annex D-1.6 there are detailing, not a moment. For each panel and each way, M+ = S - (M_1 + M_2)/2 with S = M+_26 + (M_1,26 + M_2,26)/2: the sum is the same before and after.
155. **Adjusted span moments.**
    * The bottom steel of each middle strip is for the adjusted span moment. Where distribution leaves a span moment of 0 or less (a small panel between much larger ones), the design stops: the parabola of (1) would then be hogging over the whole span, which Table 26 and Cl. 24.4.1 do not cover. The sheet suggests the larger of the two support moments, or a change of the layout.
    * The torsion steel of Annex D-1.8 is three-quarters of the steel for the larger of the adjusted and the Table 26 short-span moment, as the corners' twisting does not fall with the span moment.
    * The top steel at a discontinuous edge (Annex D-1.6) is half the adjusted mid-span steel (not less than half the minimum).
156. **Top bars beyond the point of contraflexure** (Cl. 24.4.1 (1) to (4), Annex D-1.5).
    * Where a common edge's distributed moment is larger than a panel's own Table 26 value there, the point of contraflexure in that panel moves further from the edge than Table 26's detailing assumes. The moment over the panel's span at right angles to the edge is taken as a parabola, M(t) = -m_1 (1 - t) - m_2 t + 4 H t (1 - t): m_1 the edge's moment, m_2 the far edge's (after distribution; 0 when discontinuous), and H such that its largest value is the adjusted span moment.
    * The top bars run beyond the point of contraflexure by the larger of d and 12 bar diameters, and not less than 0.3 l. All the bars go the full length: the half that Annex D-1.5 lets stop at 0.15 l is not used.
    * Distances are measured from the face of the beam, over the effective span l (as interpretation 30): the point of contraflexure is t l from the face.
    * Where the moment does not rise, or with the larger moment taken, the bars run 0.3 l (Annex D-1.5).
157. **The larger of the two moments** (practice). As an option, each common edge takes the larger of the two Table 26 support moments and the spans keep their Table 26 moments. This is a common office practice, on the safe side at the supports, and is offered for comparison. It is not Cl. 24.4.1; the sheet cites it as practice.
158. **Layers.**
    * At the bottom, each panel's short-span bars are in the outer layer (d_out = D - c - phi/2); the long-span bars are inside them (d_in = d_out - phi). Panels on the same beam may have their short spans at right angles, so the bottom layers change from panel to panel.
    * At the top, the bars over the edges continue across the floor, so one direction is outer throughout: the direction of most panels' short spans (x where as many run each way). Its top bars have d_out, the others d_in.
159. **One bar size and one-way bays.**
    * The floor takes one bar size: the smallest (not larger than D/8) for which every location's spacing is at least 100 mm, or failing that 75 mm, as the slab engine.
    * A bay whose effective l_y/l_x is more than 2 spans one way (Annex D-1.11), outside Table 26 and Cl. 24.4.1: the design stops and names the panel.
    * Every panel carries the same uniform load. Patterned imposed load is not considered; Table 26 assumes it is not significant.
233. **A continuous side of the floor** (slab panels 1.1.0, STR-071). A side of the floor entered as continuous has a slab beyond it that this design does not include. Each panel along it takes its own Table 26 support moment there (the coefficient for that edge as continuous), not distributed, since the slab beyond and its stiffness are unknown; the span moments keep the sums of Cl. 24.4.1 (a) with that moment unchanged. The panel's top bars across that edge are designed for it at the depth of their layer (interpretation 158), with no minimum (as over a common edge), and run 0.3 of the panel's span at right angles to the edge into the panel (Annex D-1.5) and as far beyond the beam, the same rule as one panel's continuous edge (interpretation 30); they are scheduled with this floor, with distribution bars under them, and the schedule says the slab beyond must leave them out. Engine 1.0.0 designed and scheduled no top bars there, though the moment was in the panel's sums: the fix of STR-071. Where the slab beyond has a larger support moment, its own design governs the bars over that beam.

### Slab panels engine: to cross-check against a printed copy

* Cl. 24.4.1: the wording of (a) to (d) and of (1) to (4); whether the stiffness is 1/l of the span at right angles to the edge, and whether the clause asks for three-quarters to a discontinuous far edge (interpretation 153) or for carry-over.
* Whether the clause asks for the parabola's point of contraflexure from the face or from the centre of the support (interpretation 156).
* SP 24 on Cl. 24.4.1: a worked example to compare with the engine's.

### Slab panels engine 1.2.0: deflection and crack width by calculation (STR-070)

Chosen with the input **Deflection check**, as for the slab (D83). The clauses are those of the slab engine 1.1.0 above, as commonly published, and its interpretations 228 to 232 hold panel by panel; the calculation is in `slab_panels_serviceability.py`, called from section 8 of `slab_panels.design_slab_panels`, and uses the pieces of `slab_serviceability.py` (the materials, the sections, the deflection of a strip, the crack width of a face). What is new is the moments: those after Cl. 24.4.1.

| Clause | Subject | Where |
|---|---|---|
| Table 18 | the factor 1.0 on dead and imposed load; each design moment times w / w_u | `slab_panels_serviceability.calculated` |
| Cl. 24.4.1, Annex D-1.1, Table 26 | each panel's adjusted short-span moment and the final moments at its long edges, from which its middle strip's load is found | `strip_load` |
| Annex C-2, Table 25; Annex C-3; Annex C-4 | as for the slab, panel by panel | `slab_serviceability.deflection` |
| Cl. 23.2(a), (b) | l_x/250; l_x/350 or 20 mm, for each panel | checks `deflection_{panel}`, `deflection_after_{panel}` |
| Annex F-1, Cl. 35.3.2 | crack width midway between the bars of each reinforced face of the floor | checks `steel_strain_{location}`, `crack_width_{location}` for each panel's `bottom_x`, `bottom_y`, `top_x_cont`, `top_y_cont` and each edge's `top` |

### Slab panels engine 1.2.0: interpretations

234. **Each panel's middle strip on the floor's moments** (STR-070). Each panel is calculated as one panel is (interpretations 228 to 231, D84), on the moments the floor was designed for. Every moment of Table 26, and of the distribution of Cl. 24.4.1, is proportional to the load on the floor (each is a coefficient times w l_x^2, and the distribution's factors depend only on the spans), so the moments under a service load w are the design moments times w / w_u: the adjusted span moment, and at each long edge the final support moment (distributed over a common edge, the larger of the two with that option, the panel's own Table 26 value over a continuous side of the floor, interpretation 233, and 0 where discontinuous). The strip's load is then w_x = 8 (M_x+ + (M_1 + M_2)/2) / l_x^2, M_1 at the west (or south) edge and M_2 at the east (or north), for the total, the dead and the permanent loads. Its sections: the middle with the panel's own short-span bottom bars at d_out; at a continuous long edge the top bars over it in tension, at the depth of their layer (interpretation 158: d_out if they run in the floor's outer top direction, else d_in), with the panel's short-span bottom bars in compression at cover + diameter/2; a discontinuous edge takes the middle's values. k_3 goes by the panel's continuous long edges, k_4 by its mid-span steel. The bars over a common edge are the same on both sides, so the two panels share that end section. The imposed load is on every panel at once (interpretation 159): a panel's deflection under the imposed load on it alone, with its neighbours unloaded, can be larger and is not calculated.
235. **Crack widths over the floor** (STR-070). Each reinforced face is checked at the moment it was designed for, times (g + q) / w_u: each panel's short-span bottom bars (the adjusted span moment, d_out, C_min = cover) and long-span bottom bars (the adjusted long-span moment, d_in, C_min = cover + diameter); the top bars over each common edge (its final moment, d of their layer, C_min = cover in the outer top direction, cover + diameter in the inner); the top bars over a continuous side of the floor (the panel's Table 26 moment). The sections are short-term cracked metre strips with m, as for the slab (interpretation 232), but with no compression steel at the top faces: the bottom bars either side of a common edge differ, and leaving them out raises the steel stress a little, on the safe side. The width is taken midway between two bars of the face.

### Slab panels engine 1.2.0: to cross-check against a printed copy

* Whether the code or SP 24 takes the deflection of a panel of a continuous floor from its moments after Cl. 24.4.1 under service load (interpretation 234), and whether the imposed load should be patterned for deflection.

### Footing engine 1.0.0: clauses taken

As for the slab, the code text was not read; Cl. 34.1.2, 34.3.1, 34.4 and 26.4.2.2 were corroborated by secondary sources.

| Clause | Subject | Where |
|---|---|---|
| Cl. 26.4.2.2 | cover in footings at least 50 mm | `effective_cover`, check `cover` |
| Cl. 34.1.2 | thickness at the edge at least 150 mm on soil | check `edge` |
| Cl. 34.2.3.1, 34.2.3.2 | bending moment at the face of the column: the moment of the forces over the whole footing on one side of a vertical plane across it; footing 1.4.0 (STR-035): from the linear pressure under the moments, the lighter face checked to be sagging (interpretation 35) | `face_moment`, check `sagging` |
| Cl. 34.2.4.1(a), Table 19 | one-way shear at d from the face, from the forces beyond it | `face_shear`, checks `shear_L`, `shear_B` |
| Cl. 34.2.4.1(b), Cl. 31.6 | punching at d/2; k_s tau_c with k_s = 0.5 + beta_c not more than 1 and tau_c = 0.25 sqrt(f_ck) | `trial`, check `punching` |
| Cl. 31.3.3, 31.6.2.2 | footing 1.3.0 (STR-049): the share 1 - alpha of each column moment carried by shear on the punching perimeter, varying linearly (interpretation 133) | `trial` with `app/engineering/punching.py`, check `punching` |
| Cl. 34.2.4.3, Cl. 26.2.1 | development length within the projection | `trial` (`ok_anchorage`) |
| Cl. 26.2.2.1(b) | anchorage value of a 90 degree bend: 8 diameters | `BEND_90_VALUE` |
| Cl. 34.3.1(a), (b) | steel uniform across the width; in the short direction 2/(beta + 1) of it in the central band | `bars_short_direction`, check `band` |
| Cl. 34.4 | bearing 0.45 f_ck sqrt(A_1/A_2), not more than twice; A_1 within a 1 in 2 frustum | check `bearing` |
| Cl. 34.4.3 | column bars or dowels at least 0.5 percent of the column area | step `dowels` |
| Cl. 26.5.2.1 | minimum steel in each direction, as for slabs | `trial` |

### Footing engine: interpretations

35. **Pressure for design.** *Rewritten in footing 1.4.0 (STR-035); 1.0.0 to 1.3.0 applied the largest factored pressure uniformly over the whole footing.* The factored net pressure is that of the column's load and moments only: the own weight and backfill bear on their own reaction and bend nothing. IS 456 does not say how the pressure varies. The footing is taken as rigid and in full contact, so under the moments the pressure varies linearly: q = P_u/A + M_uL x/I_L + M_uB y/I_B, with I_L = B L^3/12 and I_B = L B^3/12, x and y measured from the centre. The service pressures are worked the same way (interpretation 36).
    * **Bending** at each column face (Cl. 34.2.3.1, 34.2.3.2) is the moment of the pressure on the side of the larger pressure, about a vertical plane at the face across the whole footing. The other moment's pressure varies across that plane and sums to nothing over it. So the moment is width x a^2 (q_f + 2 q_e)/6, with q_f and q_e the pressure at the face and at the edge. The bars are laid out as before (Cl. 34.3.1).
    * **The lighter face** must bend the same way (check `sagging`), because the bottom bars take only that. A heavy own-weight allowance can bring the net factored pressure below nought at the lighter edge while contact is kept. Where the column is also large beside the footing, the face there can bend upward. The check then fails, rather than leaving that unseen. This is rare, and slight where it happens.
    * **One-way shear** (Cl. 34.2.4.1(a)) is the pressure beyond d from the face, on the side of the larger pressure: width x (a - d)(q_d + q_e)/2.
    * **Punching** takes the load outside the perimeter. The perimeter is centred on the footing, so the linear part of the pressure sums to nothing within it, and the load is q_0 (A - A_in), with q_0 = P_u/A. The moments' share carried by eccentric shear is added as before (interpretation 133). The area within a perimeter that reaches beyond the footing is taken within the footing, so such a perimeter carries no load. 1.3.0 took a negative load there, which could only pass a check that one-way shear governs.
    * **The largest pressure over the whole footing** may be chosen instead (`pressure_for_design`): it is on the safe side, and the same as the linear pressure without moments.
    * **Contact lost.** Where contact is lost (check `contact` fails), the pressure is not linear. A warning says that the bending and shear hold only once the plan is enlarged.
    * **Why.** Cl. 34.2.3.1 asks for the moment of the forces acting over the area on one side of the section, and under moments those forces vary. The uniform maximum overstated the bending: the worked example with a 300 kN m moment needs 650 mm under it, 550 mm under the linear pressure. The combined and trapezoidal footings already take the linear pressure.
36. **Plan size** with equal projections from the column faces, in 25 mm steps of projection and 50 mm steps of plan, smallest that keeps the service pressure within the safe bearing pressure and the least pressure not negative. The own weight is an entered percentage of the column load.
37. **Development length.** Straight bars at any depth are preferred; bars with a 90 degree bend at each end (anchorage value 8 diameters, leg 12 diameters) are used only when no straight bar develops within the projection at any depth. With a bend, the straight part runs from the column face to where the bend starts, r + phi inside the bar's outer face (IS 2502 radius r): L_d <= a - c - (r + phi) + 8 phi. *Corrected in footing 1.1.0, as interpretation 73: 1.0.0 added the 8 phi to the full a - c.* From footing 1.5.0 the bends' legs must also stand within the edge depth (interpretation 152). When even 10 mm bars with bends cannot develop, an automatically sized plan grows in 50 mm steps until they can (a flag gives the bearing size and the larger one); an entered plan stops with that remedy.
38. **One-way shear** uses tau_c of Table 19 without the slab factor k of Cl. 40.2.1.1, on the safe side.
39. **Bearing area A_1.** The lower base of the largest frustum similar to the column, wholly within the footing, sides 1 vertical to 2 horizontal: each side grows by at most 2 D. sqrt(A_1/A_2) is then min(L/D_c, B/b_c, 1 + 4 D / max(b_c, D_c), 2). Under a sloped or stepped top (footing 1.5.0), the frustum is also kept under the top (interpretation 152).
40. **Central band.** When the band spacing already covers the whole length (nearly square footings), the bars are spread uniformly; otherwise band and outer parts have their own spacings.
41. **Cover** at least 50 mm whatever Table 16 gives for the exposure (larger values from Table 16 govern, 75 mm for extreme).

### Footing engine: to cross-check against a printed copy

* Cl. 34.2.4.3 wording on development length at the face and the use of bends.
* Cl. 34.4 wording on A_1 for footings of uniform depth (the frustum is printed for sloped and stepped footings).
* Cl. 31.6.3.1: k_s and 0.25 sqrt(f_ck).
* Cl. 31.3.3 and 31.6.2.2 (footing 1.3.0, interpretation 133): the expression for alpha, what a_1 and a_2 measure, and the linear variation; and whether the clauses are meant for a footing's punching perimeter.
* Whether Amendments 1 to 6 change any of the clauses above.

### Footing engine 1.5.0: sloped and stepped tops (STR-034)

The isolated footing may have a sloped top (four planes from a level top round the column down to the edges, meeting along the hips) or a stepped one (one upper step, with equal offsets beyond the column faces, on a lower step). The flat footing is unchanged. The geometry is `footing_outline.Outline`; the section across the footing at any vertical plane is an outline widening downward from its top (`rc_section.Tiered`). As for the other clauses of the footing, the code text was not read; Cl. 34.1.1 is quoted in secondary sources ("in sloped or stepped footings the effective cross-section in compression shall be limited by the area above the neutral plane, and the angle of slope or depth and location of steps shall be such that the design requirements are satisfied at every section; sloped and stepped footings designed as a unit shall be constructed to assure action as a unit").

| Clause | Subject | Where |
|---|---|---|
| Cl. 34.1.1 | the concrete in compression is the section's own area above the neutral axis; the requirements met at every section; the footing cast as a unit | `rc_section.Tiered`, `rc_section.flexure_tension_steel`, `footing.bending_offsets`, `shear_offsets`, checks `mulim_slope_*`, `mulim_step_*`, `shear_slope_*`, `shear_step_*`, `punching_slope`, `punching_step`; a flag and a drawing note |
| Cl. 38.1 (c), (f) | the stress block on the section's width at each depth; x_u not more than x_u,max | `rc_section.flexure_tension_steel`, `flexure_limiting_moment` |
| Cl. 34.1.2 | 150 mm at the edge: on the edge depth D_e (the lower step's depth for a stepped top) | check `edge` |
| Cl. 34.2.4.3 | development length also at the other vertical planes where the section changes abruptly: the face of the step | checks `anchorage_step_L`, `anchorage_step_B` |
| Cl. 34.4, note | A_1 for sloped or stepped footings: the lower base of the largest frustum, at 1 vertical in 2 horizontal, contained wholly within the footing | `Outline.frustum_reach`, check `bearing` |

### Footing engine 1.5.0: interpretations

148. **Compression on the section's own width** (Cl. 34.1.1).
    * At any vertical section, the concrete in compression is the section's width at each depth above the neutral axis. It is integrated with the stress block of Cl. 38.1 (Fig. 21) and the strain of 0.0035 at the top: `rc_section.Tiered`, a width that is the level top's (or the upper step's) at the top and grows to the full width where the slope (or the step) ends. Annex G's closed forms are for rectangles and are not used for these sections; for a flat footing they still are. The exact block differs from Annex G's 0.36 and 0.42 by a fraction of a percent.
    * The steel for a moment follows from the neutral-axis depth at which the concrete's moment about the bars equals it. The bars carry 0.87 f_y, since the neutral axis is not deeper than x_u,max of Cl. 38.1(f). Beyond x_u,max the section would need compression steel, and the depth fails.
    * The minimum steel of Cl. 26.5.2.1 is taken on the gross area of the section at the column face, the largest the bars cross. The spacing of Cl. 26.3.3(b) is on the effective depth at the column face, where the bars carry their stress; near the edge, where the depth is least, they carry little.
149. **Every section** (Cl. 34.1.1).
    * **Bending** is checked at the column face; for a stepped top, also at the face of the step; for a sloped top, also at 19 sections at equal steps from where the slope begins to the edge. **One-way shear** is checked at d from the column face (d at the column); for a sloped top, at 19 sections from there to the edge; for a stepped top, also at the lower step's effective depth from the face of the step. **Punching** is checked at d/2 from the column; for a sloped top, on 19 perimeters from there out to the shorter projection; for a stepped top, round the upper step (interpretation 151).
    * The bars run the full length, so they are what the most demanding section needs; the sheet shows the face and the most demanding section beyond it. The hand check confirms that its own sections, set apart from the engine's, also pass.
    * **The depths.** Where both are blank, the engine looks for the least concrete. The depth at the column rises in 50 mm steps. At each depth, the least edge depth (from 150 mm, in 50 mm steps, below the depth at the column) that passes everything is found. The search stops once the edge is at 150 mm, or after three steps without saving concrete. Where the deepest edge passes nothing at a depth, the shallower ones are not tried there, since a deeper edge only adds concrete.
    * With the depth at the column entered, the least edge depth that passes. With the edge entered, the least depth at the column.
    * With both entered, they are checked as they are: the smallest bar that passes everything, or else the first that fails only in shear, or else the largest bar. *Footing 1.5.0 applies this also to a flat footing's entered depth. Before, the smallest bar that passed bending, spacing and anchorage was reported even when a larger bar's steel would have lifted tau_c enough for shear.*
    * The level top's margin round the column is entered (75 mm by default, for the column's formwork). The upper step's offset is entered, or half the shorter projection rounded down to 50 mm.
150. **One-way shear across a sloped or stepped section.** The section above the bars, its width times the mean effective depth, carries tau_v = V / A_v. tau_c is that of Table 19 for p = 100 A_s / A_v. Each strip of the section's width has its own depth, so the section's capacity is the sum of tau_c times the strips' depths. This is that sum, with p averaged.
151. **Punching on a shaped top.**
    * A perimeter's effective depth is the least along it: the depth of the top at its corners, less the cover and a bar (the mean of the two layers).
    * The perimeter at d/2 from the column is placed with d at the column, as for a flat footing.
    * Round the upper step of a stepped top, the step is the loaded area. The perimeter is at half the lower step's effective depth from the step's faces. k_s uses the step's sides. The column's moments are shared between flexure and shear as for a column of the step's size (interpretation 133).
    * Across a slope, the perimeters further out take the same moments' shares, for their own sizes, while they lie within the footing.
152. **Development, bearing and the edge, under a shaped top.**
    * **Beyond the face of a step**, an abrupt change of section (Cl. 34.2.4.3), the bars develop the stress they carry there: L_d times the steel the moment at the step needs, over the steel provided (Cl. 26.2.1). That length must fit in the projection beyond the step, less the cover, or with end bends as at the column face (interpretation 37). End bends are used where either the column face or the step needs them.
    * **The frustum of Cl. 34.4.** A side of the frustum g beyond the column's face lies g/2 below the column's base. It must not rise above the top there.
      * Under a slope s (rise over run) steeper than 1 in 2 that begins m beyond the column, the frustum may reach s m / (s - 1/2).
      * Beside a step of rise h with a tread of m beyond the column: unlimited where m/2 >= h, otherwise m.
      * sqrt(A_1/A_2) is limited by 1 + 2 g/D_c and 1 + 2 g/b_c, besides the limits of interpretation 39.
    * **End bends**, where used, must stand within the edge depth: twice the cover plus the 12-diameter leg, not more than D_e (D for a flat footing). Otherwise the trial fails anchorage and the engine tries another bar, depth or plan. *This applies to flat footings from 1.5.0 too.*
    * **Take-off.** The concrete is the prismatoid h/6 (A_1 + A_2 + 4 A_m) over the box under D_e for a sloped top, or the two steps' prisms. The formwork is to the vertical sides of the base, and of the upper step. Sloped faces steeper than 1 vertical in 2 horizontal are measured too, as they are cast against top formwork; shallower ones are finished without (practice).

### Footing engine 1.5.0: to cross-check against a printed copy

* Cl. 34.1.1: the wording on the effective cross-section in compression, on every section, and on action as a unit.
* Cl. 34.2.4.3: "development length shall be checked at all other vertical planes where abrupt changes of section occur".
* Cl. 34.4, note: the frustum "contained wholly within the footing" for sloped or stepped footings, at one vertical to two horizontal.
* Whether the code or SP 24 says where one-way shear and punching are checked in a sloped footing, or what depth they use (interpretations 150 and 151).

### Combined footing engine 1.0.0: clauses taken (STR-020)

IS 456 has no clause for combined footings as such. Section 34 is applied to them as to any footing, and the gaps are interpretations 95 to 103.

| Clause | Subject | Where |
|---|---|---|
| Cl. 26.4.2.2 | cover in footings at least 50 mm | `effective_cover`, check `cover` |
| Cl. 34.1.2 | thickness at the edge at least 150 mm on soil | check `edge` |
| Cl. 34.2.3.2 | bending at the faces of the columns, along and across | `Statics`, `trial`, checks `mulim_*` |
| Cl. 34.2.4.1(a), Table 19 | one-way shear at d from the faces of the columns, along and in the bands across | `trial`, checks `shear_<x>`, `shear_band<i>` |
| Cl. 34.2.4.1(b), Cl. 31.6.1, 31.6.3.1 | punching at d/2; k_s 0.25 sqrt(f_ck) | `punching_zones`, checks `punching_<columns>` |
| Cl. 31.3.3, 31.6.2.2 | combined footing 1.4.0 (STR-049): the share 1 - alpha of the moment about each perimeter's centroid carried by shear on it (interpretation 133) | `punching_zones` with `app/engineering/punching.py`, `punching_lines`, checks `punching_<columns>` |
| Cl. 26.2.1, 34.2.4.3 | development of every set at the stress of its critical sections | checks `anchor_bottom_<x>`, `anchor_top`, `anchor_band<i>` |
| Cl. 26.2.2.1(b) | anchorage value of a 90 degree bend: 8 diameters | `footing.bent_value` |
| Cl. 26.5.2.1, 26.3.3(b), 26.3.2(a) | minimum steel each way; spacing at most 3 d and 300 mm; clear spacing | `trial`, checks `as_*`, `spacing_*` |
| Cl. 34.4, 34.4.3 | bearing at the base of each column; dowels at least 0.5 percent | checks `bearing<i>`, steps |
| Table 18 | the load factor for the design of the concrete | `Statics` |

### Combined footing engine: interpretations

95. **Rigid footing.** The net factored pressure, from the column loads only (the own weight acts against its own reaction), varies linearly along the footing so that it balances them, and is uniform across. The service pressures add the own-weight allowance at the centre. Along, the footing is a beam carrying that pressure up and each column's load down, spread over the column's depth (outside the columns this is the same as a point load at the centre).
96. **Bands across.** IS 456 sets no width for the steel across under a column. The engine takes the column's depth along the footing plus 0.75 d each side, cut at the footing's ends and at the middle of the gap between the columns. References use from b + d to b + 2d; this is the middle of that range. The column's factored load is spread across the width, giving M = (P_u / B) a^2 / 2 at the face of the column. Outside the bands the steel across is the minimum of Cl. 26.5.2.1, at the spacing for main bars.
97. **Plan.**
    * The left end may be entered, for example at a property line; the length is then centred on the resultant, rounded up to 50 mm.
    * With the length entered, the left end centres it, to 25 mm. With both entered they are kept, and the pressure varies as it must.
    * With neither, the engine takes the left end, on a 25 mm grid, whose greatest sagging and hogging along are nearest equal (the classic economy). It first keeps to plans no wider than they are long, so that close columns still get a footing along their line.
    * The width is the least, in 50 mm steps and at least 50 mm beyond the wider column each side, that keeps the service pressure within the safe bearing pressure with no loss of contact. It grows in 50 mm steps where the bars across cannot be developed. A heavier column at a restricted end, which no centred rectangle can carry, is refused with the remedy (STR-044).
98. **Development at the stress of the section.** Each set is developed at its critical sections at the stress there: L_d x A_s for the moment / A_s provided (Cl. 26.2.1 defines L_d with sigma_s at the section). The sections are:
    * for the bottom bars along, each column face where the footing sags, to the nearer end;
    * for the top bars, each side of the greatest hogging;
    * for the bars across, the column faces.

    Bends of 8 diameters are used where straight bars fall short. This differs from the isolated footing, which takes the full stress (interpretation 37): at a property line the full stress would ask for anchorage of bars that carry no moment there.
99. **Bars.**
    * Every set takes the smallest bar size that fits at a practical spacing (100 mm or more) and develops, straight bars before bent ones.
    * The bars along run the full length, uncurtailed, bottom and top, each at least the minimum of Cl. 26.5.2.1 over B x D.
    * Layers: the bars across lowest, the bars along the bottom resting on them, the top bars at the cover.
100. **One-way shear along** at d from each column face: outer faces with d of the bottom bars, inner faces with d of the top bars. tau_c is that of the bars in tension at the section, found by the sign of the moment there. A section beyond the footing's end, or past the other column's face where the gap is less than d, is not checked. **Across**, in each band at d from the column face, over the band's width.
101. **Punching** on the perimeter at d/2 from the column faces, with d the mean of the two bottom layers. Sides that would fall on or outside the footing's edges are dropped, so a column at a property line has three. Where the two columns' perimeters overlap, they are checked as one outline round both, with both loads, the pressure within the outline and the lesser k_s.
102. **Bearing** A_1 at each column: the base of the largest frustum concentric and similar to the column within the footing at 1 in 2. sqrt(A_1/A_2) = min(2 min(x, L - x)/D_c, B/b_c, 1 + 4 D/max(b_c, D_c), 2).
103. **Depth**: the least in 50 mm steps that needs no compression steel and no shear reinforcement. An entered depth is checked as it is.
104. **Column moments along** (combined footing 1.1.0, STR-045).
    * Each column may carry a service moment in the plane of the footing's length, clockwise positive with column 1 on the left. It moves the resultant: x_r = (P_2 s + M_1 + M_2) / (P_1 + P_2). The plan is centred on that, so a constant moment gives uniform pressure again.
    * For design, each moment is factored by the one load factor and enters the statics as a couple at its column, spread over the column's depth (outside the column, the same as at its centre). The pressure that balances the loads and couples varies linearly.
    * One load case: moments that reverse, as wind and earthquake do, need a design for each sense, and the sheet says so. Moments across the footing and horizontal shears are interpretations 127 to 133 (STR-046, 1.3.0).

### Combined footing engine 1.3.0: moments across and horizontal shears (STR-046)

Each column may also carry a service moment across, horizontal shears along and across at the top of the footing, and its dead load; the soil a coefficient of friction. With none of them entered, the design is that of 1.2.0: the hand check's 26 designs were compared field by field (data, bars, schedule, quantities, key results). The code basis now lists IS 875 (Part 1), and a design with moments along gains two notes, on punching and on overturning.

| Clause | Subject | Where |
|---|---|---|
| Cl. 20.1 | overturning: the restoring moment of 0.9 times the dead load not less than 1.2 times the dead load's and 1.4 times the imposed loads' overturning moments | `stability`, checks `overturning_along`, `overturning_across` |
| Cl. 20.2 | sliding: a factor of safety of at least 1.4, with 0.9 times the dead load | `stability`, check `sliding` |
| IS 875 (Part 1) | reinforced concrete at 25 kN/m3, for the footing's own weight in sliding and overturning | `CONCRETE_WEIGHT` |

127. **Inputs and signs.**
    * Moment across: in the plane of the width, positive pushing the top edge of the plan (as drawn) down.
    * Horizontal shears: at the column base, which is the top of the footing; along positive to the right (toward column 2), across positive toward the top edge.
    * Dead load: the dead part of each column's service load, for sliding and overturning only; both columns or neither. Horizontal shears are refused without them, since sliding cannot be checked otherwise.
    * Coefficient of friction between the footing and the soil: an input (0.5 by default), from the soil investigation; IS 456 gives none.
    * Like the moments along (interpretation 104), all of these are one load case as entered.
128. **The shears' moment and the plan.**
    * A shear H at the top of a footing D deep turns it by H D about its underside. Along, that joins the moments along in the pressure: e = a + x_r - L/2 + (H_x1 + H_x2) D / (P_1 + P_2). Across, M_y = M_y1 + M_y2 + (H_y1 + H_y2) D about the long axis.
    * The plan is still centred on the loads and the moments along (interpretation 104), not on the shears' moment: that depends on the depth, and shears usually reverse. The left end that balances the moments along is chosen with the shears' share at the depth entered, or none.
    * The service pressure is checked at the corners: q = P (1 + alpha)/(L B) +/- 6 P e/(B L^2) +/- 6 M_y/(L B^2), within the safe bearing pressure, with no loss of contact.
    * The width is the least in 50 mm steps for that pressure at the depth the design takes. Since the depth follows the width, the width is found again at each depth taken until one comes round again. The narrowest width tried whose pressure is within limits at its own depth is kept; failing one, the widest is widened in 50 mm steps until it is. In the hand check's "shears along to the left" case, 2200 mm takes a depth of 950 mm, whose moment needs 2250 mm, and 2250 mm takes 900 mm: 2250 mm is the least that works, and the sheet says it was widened for the pressure at its own depth.
129. **Bands across with moments across.** Each band carries its own column's factored load P_u and factored moment across M_ut = gamma_f (M_y + H_y D), as a line pressure across the width (the band model of interpretation 96, extended).
    * The pressure is linear, P_u/B +/- 12 M_ut y/B^3, while |M_ut|/P_u is at most B/6.
    * Beyond that, it is a triangle from the heavier edge over 3 (B/2 - e), with the same resultant, the soil taking no tension; the sheet flags it.
    * Where |M_ut|/P_u reaches B/2, the band cannot bear. An automatic width grows in 50 mm steps until it can. An entered width stops, saying so.
    * The moment at the column face on the heavier side, the band's one-way shear at d from that face, and the bars' development all take the heavier side. The bars are the same both sides, the full width.

    This is the transverse-beam model, each band balancing its own column. Where the columns' moments across oppose, the footing also carries them from one column to the other by torsion along its length, which the model ignores: on the safe side for the heavier side of each band. The lighter side is given no bending.
130. **Horizontal shears in the bending along.** Each shear's moment about the underside, H_x D, joins its column's couple along, factored by the one load factor (`Statics.mu`). The axial force the shear puts into the footing, resisted by friction along the base, is not added to its bending: it is at most H, small beside the bending of a footing. Moments across leave the bending along unchanged, since the bending along takes the pressure integrated across the width.
131. **Sliding** (Cl. 20.2).
    * The resistance is friction on 0.9 times the dead loads and the footing's own concrete, mu 0.9 (P_d1 + P_d2 + 25 L B D). The backfill over the footing and the passive pressure of the soil in front of it are left out, on the safe side.
    * The resultant of the shears along and across, H, needs R/H at least 1.4.
    * The imposed loads add no friction, as the clause counts only the dead load.
132. **Overturning** (Cl. 20.1). About the edge the moments turn the footing over:
    * along: about the right end if M_1 + M_2 + (H_x1 + H_x2) D is positive, the left end if negative;
    * across: about the edge the moment across pushes down.

    The restoring moment is that of the columns' dead loads at their positions and the footing's concrete at its centre. The imposed loads are left out, as the clause says. The dead and imposed parts of the moments are not entered, so the whole overturning moment takes the imposed factor, 1.4 (the dead factor is 1.2): 1.4 M_o is at most 0.9 M_r. Without the dead loads, overturning is not checked, and the sheet says so where moments are entered. A footing in full contact under the service loads may still fail this, since only 0.9 times the dead load restores (a unit test shows one).
133. **Punching with a column's moment** (STR-049: isolated footing 1.3.0, combined footing 1.4.0, trapezoidal footing 1.1.0). IS 456 gives its rules for the moment a column passes to a slab in the flat slab clauses, read here as applying to a footing's punching perimeter, which is a slab's critical section loaded from below:
    * **The split.** Cl. 31.3.3 sends the fraction alpha = 1/(1 + (2/3) sqrt(a_1/a_2)) through flexure, a_1 being the critical section's overall dimension in the plane of the moment and a_2 the one across it. Cl. 31.6.2.2 sends the rest, 1 - alpha, through shear on the critical section, varying linearly about its centroid.
    * **The moment** is the one about the perimeter's centroid that the shear on the perimeter must balance, from the statics of the part within it:
      * the factored column moments, as the bending takes them (with a horizontal shear's H D, interpretation 130);
      * the column loads about the centroid, sum P_u (x - x_bar). This is nought for a closed perimeter centred on its column. It is large where the perimeter is cut by an end (a column at a property line) or drawn round two columns;
      * less the pressure within the perimeter about the centroid. The pressure is taken at its mean over the area within, so it acts at that area's centroid: Q (x_A - x_bar). Its variation over the perimeter is left out: it is small. For the isolated footing, whose perimeter is centred on it, that variation only lessens the moment, so leaving it out is on the safe side (interpretation 35);
      * across, the perimeter, the loads and the pressure as designed are symmetric about the long axis, so the moment is the columns' moments across (with their shears').
    * ACI 318 takes the moment about the centroid in the same way for an edge column. Its relaxation of gamma_f for an edge or corner column with low shear is not taken: IS 456 has none.
    * **The section's property.** IS 456 gives no expression; J_c of ACI 318 is used, summed face by face over the outline (`app/engineering/punching.py`). A face in the plane of the moment, from u_1 to u_2 measured from the centroid, gives d (u_2^3 - u_1^3)/3 + l d^3/12. A face across it, at u, gives l d u^2. For a closed rectangle the sum is d a_1^3/6 + a_1 d^3/6 + d a_2 a_1^2/2. a_1 and a_2 are the outline's overall extents.
    * **The check.** The stresses of the moments in the two planes are added at their greatest to the load's stress V_p/(b_0 d). On a rectangle they meet at a corner. On a perimeter merged round two columns, with steps, the sum may overstate the stress at any one point, which is on the safe side. The total is checked against k_s tau_c (Cl. 31.6.3.1), with no shear reinforcement.
    * **The flexure share** needs no band of its own: the bending at the column face already takes all the soil pressure beyond the face, over the whole width.
    * **A perimeter that parts the footing.** Some perimeters run from one edge of the footing to the opposite one: from side to side, from end to end, or, for the isolated footing, beyond its edges. Such a perimeter is in effect a one-way shear section. It carries no moment by eccentric shear, and the sheet says so. A perimeter cut by one end only is an edge section and does carry it.

### Strap footing engine 1.0.0: clauses taken (STR-044)

IS 456 has no clause for strap footings; the statics are the standard ones, and Section 34 and the beam clauses apply to the parts.

| Clause | Subject | Where |
|---|---|---|
| Cl. 26.4.2.2 | cover in footings at least 50 mm, for the strap too | `effective_cover`, check `cover` |
| Cl. 34.1.2 | edge thickness of the pads | checks `edge_1`, `pad2_edge` |
| Cl. 34.2.3.2, Annex G | bending of pad 1 at the faces of the strap; the strap's hogging | checks `mulim_pad1`, `mulim_strap`, `as_*` |
| Cl. 34.2.4.1(a), Table 19 | one-way shear in pad 1 at d from the strap | check `shear_pad1` |
| Cl. 40.1, 40.2.3, Table 20, 40.4(a), 26.5.1.5, 26.5.1.6 | the strap's shear, tau_c,max at the face of column 1, stirrups, their spacing and minimum | checks `tcmax_strap`, `sv_pad`, `sv_span` |
| Cl. 26.5.1.1, 26.5.1.3 | the strap's least and most tension steel; side-face bars where deeper than 750 mm | checks `as_strap`, `asmax_strap`, step |
| Cl. 26.2.1, 26.2.2.1(b), 26.2.3.1 | development of the strap's top bars and of pad 1's bars at the stress of the section, bends; the top bars past column 2 by d or 12 phi | checks `anchor_strap`, `anchor_pad1`, `extend_strap` |
| Cl. 34.4, 34.4.3 | bearing at both columns with their whole loads; dowels | checks `bearing1`, `bearing2` |
| Section 34 (the isolated footing engine) | pad 2 | checks `pad2_*` |

### Strap footing engine: interpretations

105. **Pad 1's plan.** Pad 1 starts at the property line. The engine takes the least length along the strap, in 50 mm steps from 100 mm beyond the inner face of column 1, whose width across (the least in 50 mm steps for the bearing pressure, and at least 100 mm beyond the column and the strap each side) is no more than twice the length. Without a limit on its shape the least eccentricity always wants the shortest and widest pad; twice is a common proportion, and an entered size is kept.
106. **Statics.** The strap is rigid, so each pad bears uniformly. With e = L_1/2 - a, the reactions are R_1 = P_1 s / (s - e) (moments about column 2) and R_2 = P_1 + P_2 - R_1. A light interior column that would be pulled up (R_2 not positive) is refused. Pads that would meet are refused too, with a combined footing as the remedy. The strap is kept off the soil between the pads. Its own weight is within the sizing allowance and left out of its design, which is on the safe side for its hogging.
107. **The strap's section.**
    * Width: column 1's, at least 300 mm. Where that suits no depth, the widest pad 1 allows less 100 mm each side, in 50 mm steps, and of those the width with the least cross-section, so the section stays in proportion.
    * Depth: the least in 50 mm steps, not less than either pad, that needs no compression steel.
    * The section is the strap alone, rectangular: pad 1 as a flange is ignored, on the safe side.
    * One layer of top bars, the effective depth allowing for a 12 mm stirrup. The top bars are developed toward the property line at the stress of the section (bent down at the end where needed), and run past column 2 by d or 12 phi.
108. **The strap's shear.** Over pad 1, the design shear is taken at d from the inner face of column 1, whose load introduces compression into the strap as a support reaction would (the reasoning of Cl. 22.6.2.1). tau_c,max is checked at the face itself. Between the pads the shear is constant. Two-legged stirrups for each zone follow Cl. 40.4(a) where tau_v exceeds tau_c, the minimum of Cl. 26.5.1.6 otherwise, and Cl. 26.5.1.5, with tau_c from the top bars (in tension everywhere the strap hogs).
109. **Pad 1** is a slab cantilevering across from the faces of the strap under its uniform factored pressure, over its whole length. Its one-way shear is at d from the strap's faces; it carries the strap along its length, so punching does not apply. Its bars along are the minimum of Cl. 26.5.2.1.
110. **Pad 2** is designed by the isolated footing engine for R_2, centred under column 2 (interpretations 35 to 41). The bearing at each column takes the column's whole factored load: column 2 on pad 2 by the isolated footing's frustum, and column 1 on the strap's top with sqrt(A_1/A_2) = min(2a/D_1, b_s/b_1, 1 + 4 D_s/max(b_1, D_1), 2), not less than 1.

### Strap footing engine: to cross-check against a printed copy

* That IS 456 has no clause for strap footings (the statics and the parts' clauses are used).
* Whether the strap's critical shear may be taken at d from the column face over pad 1 (Cl. 22.6.2.1 is written for supports).

### Combined footing engine: to cross-check against a printed copy

* That IS 456 indeed has no rule for the width of the band across under a column of a combined footing (Cl. 34.3.1 covers isolated footings).
* Cl. 26.2.1: sigma_s "at the section considered" for the development length, as used for the stress at each section.
* Cl. 34.2.4.1(b) applied to a perimeter cut by the footing's edge.
* Cl. 20.1 and 20.2 (combined footing 1.3.0, interpretations 131 and 132): the factors 1.2, 1.4 and 0.9 and the sliding factor of 1.4 as used, and whether the clauses read on the dead load of the structure as a whole or allow the footing's own weight as here.
* Cl. 31.3.3 and 31.6.2.2 (combined footing 1.4.0, interpretation 133): the clause numbers and text for the moment a slab transfers to a column by eccentric shear, and whether they apply to a footing's punching perimeter, also one cut by an end or drawn round two columns, about its centroid.

### Trapezoidal footing engine 1.0.0: clauses taken (STR-047)

IS 456 has no clause for trapezoidal footings. The plan follows from statics (the centroid on the resultant), and Section 34 and the slab clauses apply to the parts, as for the rectangular combined footing.

| Clause | Subject | Where |
|---|---|---|
| Table 5, Cl. 26.4.2.2, Table 16 | grade for the exposure; cover in footings at least 50 mm | checks `grade`, `cover` |
| Cl. 34.1.2 | edge thickness | check `edge` |
| Cl. 6.2.2 | flexural strength of plain concrete, 0.7 sqrt(f_ck), for a nib past a column shorter than the cover, which no bar reaches | check `nib_<x>` |
| Cl. 34.2.3.2, Annex G-1.1 | bending along at the column faces and at every section between the columns; across at the column faces, in bands | checks `mulim_*`, steps |
| Cl. 26.5.2.1 | the least steel, 0.12 percent (0.15 for Fe 250), of the widest section for the fanned bars, of the band for the bars across | checks `as_*`, step outside the bands |
| Cl. 26.3.3(b) | spacing of the bars along at the wide end, and of the bands | checks `spacing_*` |
| Cl. 26.3.2(a) | clear spacing of the bars along at the narrow end, where they converge, square to them | checks `clear_bottom`, `clear_top` |
| Cl. 26.2.1, 26.2.2.1(b), 34.2.4.3 | development at the stress of each section; end bends | checks `anchor_bottom_<x>`, `anchor_top`, `anchor_band<i>` |
| Cl. 34.2.4.1(a), Table 19 | one-way shear along at d from each face over the width there, and in each band | checks `shear_<x>`, `shear_band<i>` |
| Cl. 31.6.1, 31.6.3 | punching at d/2 from the column faces, cut by the ends and the sloping sides, merged where the perimeters overlap | checks `punching_<i>` |
| Cl. 31.3.3, 31.6.2.2 | trapezoidal footing 1.1.0 (STR-049): the share of the moment about each perimeter's centroid carried by shear on it, as for the combined footing (interpretation 133) | `combined_footing.punching_zones`, checks `punching_<i>` |
| Cl. 34.4, 34.4.3 | bearing at the base of each column; dowels | checks `bearing1`, `bearing2` |
| IS 2502 | the schedule of the fanned and the cut bars | `trapezoidal_footing_detailing.bar_schedule` |

### Trapezoidal footing engine: interpretations

134. **The plan.**
    * The left end is the property line: by default on the outer face of column 1 (a = D_1/2), or entered.
    * The length, left blank, puts the right end on the outer face of column 2, L = a + s + D_2/2: the shortest trapezoid, whose ends are the least unequal. Where a rectangle centred on the resultant would reach past column 2's outer face, the input is refused with the rectangular combined footing as the remedy. An entered length must reach past column 2.
    * The widths, left blank, are the exact widths of interpretation 135 rounded: the wider end in 50 mm steps up from its exact value, the narrower in proportion to the nearest 50 mm. The least that keeps the service pressure within the safe bearing pressure, with no loss of contact, and each column at least 50 mm inside each side under both its faces is taken. The rounding moves the centroid slightly off the resultant, and the pressure is checked with that eccentricity.
    * Where no depth designs that plan, because the bars across cannot be developed (interpretation 138) or the bars along cannot pass the narrow end (interpretation 137), the wider end grows in 50 mm steps, the narrower in proportion, up to 3000 mm beyond what the bearing needs. The sheet says why. Beyond that the engine stops, naming the reasons, with entered widths, a shorter entered length or a strap footing as the remedy.
    * Entered widths are kept as they are. The resultant may then be off the centroid, and the pressure is linear along.
135. **Widths and statics.**
    * With the centroid on the resultant at x_R from the left end, B_1 + B_2 = 2 A/L and B_2/(B_1 + B_2) = 3 x_R/L - 1, so B_1 = (2 A/L)(2 - 3 x_R/L) and B_2 = (2 A/L)(3 x_R/L - 1). Both are positive only for L/3 < x_R < 2L/3. Without entered widths, a resultant outside the middle third is refused with the strap footing as the remedy.
    * The footing is rigid. The factored net pressure, from the column loads and moments only, is linear about the plan's centroid: q_u = P_u/A + P_u e (x - x_c)/I, with A = (B_1 + B_2) L/2, x_c = L (B_1 + 2 B_2)/(3 (B_1 + B_2)) and I = L^3 (B_1^2 + 4 B_1 B_2 + B_2^2)/(36 (B_1 + B_2)). It is uniform across.
    * The soil's line load q_u(x) B(x) is quadratic along. Its shear and moment are exact integrals. Each column's load is spread over its depth along, as in the combined footing.
136. **Bending along.**
    * Sagging is designed at the column faces, each over the width there. Where the overhang beyond a face is shorter than the cover, no bar reaches it: the nib is checked as plain concrete, its moment within 0.7 sqrt(f_ck) B D^2/6 (the flexural strength of Cl. 6.2.2 on the gross section).
    * Hogging is designed at every section between the inner faces, each for its moment over its own width: the top steel is the most any section needs. The sections are scanned in 200 steps, and the best refined by golden sections. Whether the top needs compression steel is decided at the section where M/B is greatest. The greatest hogging over the least width between the columns would be on the safe side, but on a steep taper it crowds the narrow end for no reason.
    * Every fanned bar crosses every section with the same area along the axis, so the least steel of Cl. 26.5.2.1 is that of the widest section.
    * The bottom bars are developed beyond each sagging face at the stress there, within the overhang to the end less the cover. The top bars are developed each side of every section between the columns at the stress there. The section with the least margin governs, and a bend adds the same to every section's.
137. **Fanned bars along.**
    * Each set runs from end to end, evenly spread across every section. The outer bars run parallel to the sloping sides, at the cover square to them.
    * Their area along the axis is A_s cos phi, with tan phi = |B_1 - B_2|/(2 L).
    * They are set out at the wide end, at most s_max (Cl. 26.3.3(b)) and at least 100 mm apart. At the narrow end, where they converge, their clear spacing square to the bars, s cos phi - phi, is at least that of Cl. 26.3.2(a). The fewest bars are taken, then more where the wide end's spacing exceeds s_max.
    * Bars of each set are of varying length. The schedule gives each set at the mean of its lengths, with the shortest and the longest (interpretation 140).
138. **Bars across, in bands.**
    * The band under each column is the column's depth plus 0.75 d_t each side, within the footing and the gap (interpretation 96).
    * The column's factored load is spread over the band's area: q_b = P_u/(w (B_lo + B_hi)/2), a trapezoid w long.
    * The moment at the column face is that of the band's widest strip: M_t = q_b w a_t^2/2, with a_t = (B_w - b)/2. The band's steel is designed for it, not less than the minimum.
    * Each bar is developed beyond the column face at the stress of its own strip: the band's steel under the moment of a strip as wide as the band, projecting as far as that bar does. Its end is c/cos phi inside the sloping side. The margin is concave in the projection: the steel grows faster than the moment, which grows as its square, and no strip projects further than the widest the steel is designed for. Since the projection is linear along, the first or the last bar of the band governs. Taking every bar at the band's narrowest section instead would stop steep tapers whose bars there carry almost nothing.
    * The band's one-way shear is q_b w (a_t - d) at d from the face on the widest strip.
    * Outside the bands, the least steel, each bar cut to the width at its place.
139. **Shear, punching and bearing.**
    * One-way shear along is taken at d from each face, over the width there, with tau_c from the bars in tension there.
    * The punching perimeter is at d/2 from the column faces, d the mean of the two layers. Across, it reaches b + d, but no more than the least width over its length: where a sloping side comes within it, that side is not counted. It is cut by the ends and merged where two perimeters overlap, as in the combined footing. The pressure within is taken at its middle. From 1.1.0 the perimeter also carries the share of the moment about its centroid (interpretation 133).
    * Bearing at each column base (Cl. 34.4) takes sqrt(A_1/A_2) = min(2 min(x, L - x)/D, B_c/b, 1 + 4 D/max(b, D), 2), not less than 1, with B_c the least width under the column.
140. **Schedule and take-off.**
    * A set of varying bars (the fanned bars, and the bars across cut to the width) is scheduled at the mean of its cutting lengths, each rounded up to 5 mm, with the shortest and the longest.
    * Concrete is (B_1 + B_2) L D/2. Formwork covers the two ends and the two sloping sides.
    * The levelling course and the excavation are measured on the mean width, 150 mm beyond each end and each side measured across.

### Trapezoidal footing engine: to cross-check against a printed copy

* That IS 456 has no clause for trapezoidal footings (the statics and Section 34 are used).
* Cl. 6.2.2: the flexural strength 0.7 sqrt(f_ck) as used for a nib that no bar reaches.
* Cl. 26.3.2(a): the clear spacing taken square to converging bars.
* Cl. 26.2.1: sigma_s "at the section considered", as used for each bar of a band at the stress of its own strip.
* Cl. 31.3.3 and 31.6.2.2 (trapezoidal footing 1.1.0, interpretation 133): as for the combined footing.

### Circular column engine 1.0.0: clauses taken (STR-029)

The circular column reuses the rectangular column's effective length, slenderness, minimum eccentricity and moments (`column.make_axis`, `column.combine_moments`) with the diameter as the dimension in the plane of bending, and the strain-compatibility kernel with a circular outline (`rc_section.Circle`). The clauses below are those it adds or reads differently. As with the column engine, the text of IS 456 could not be read while it was built; the clauses are implemented from the code as commonly quoted and are listed for cross-checking below.

| Clause | Subject | Where |
|---|---|---|
| Cl. 25.1.2, 25.2, Table 28, 25.4, 39.7.1, 39.7.1.1 | as in the column engine, with D the diameter about both axes | `circular_column.axes` |
| Cl. 25.3.1 | unsupported length not more than 60 times the diameter | check `l_max` |
| Cl. 25.3.2 | one end unrestrained: 100 b^2/D, which is 100 D for a circle | check `l_cantilever_*` |
| Cl. 26.3.2(a) | clear distance between neighbouring bars, on the chord | `circular_column.candidates`, check `s_min` |
| Cl. 26.4.2.1 | 40 mm to the main bars, not less than the bar; 25 mm where D is 200 mm or less with bars of 12 mm or less | `circular_column.min_longitudinal_cover` |
| Cl. 26.5.3.1 (a), (c), (d), (e), (f), (g) | 0.8 to 6 percent; at least six bars in a circular column, and six within a helix; at least 12 mm; bars in contact with the helix and equidistant round it; at most 300 mm along the periphery | `circular_column.candidates`, `Ring`, checks |
| Cl. 26.5.3.2(c) | circular ties: pitch not more than the diameter, 16 bar diameters or 300 mm; tie diameter a quarter of the bar, at least 6 mm | `circular_column.tie_spacing`, check `tie_dia` |
| Cl. 26.5.3.2(d)(1) | helix: regular turns; one and a half extra turns at each end; pitch not more than 75 mm or a sixth of the core diameter, not less than 25 mm or three helix diameters | `circular_column.lateral_design`, checks `helix_pitch_*`, `circular_column_detailing.helix_length` |
| Cl. 26.5.3.2(d)(2) | helix diameter as (c)(2) | check `helix_dia` |
| Cl. 39.1 | strain compatibility on a circle, the pivot at 3D/7 with D the diameter | `rc_section.circle_resultant` |
| Cl. 39.3, 39.4 | the axial formula, times 1.05 with a helix that meets Cl. 39.4.1 | `circular_column.evaluate` |
| Cl. 39.4.1 | volume of helix over volume of core at least 0.36 (A_g/A_k - 1) f_ck/f_y, A_k to the outside of the helix, f_y of the helix not more than 415 | `circular_column.lateral_design`, check `helix_volume` |
| Cl. 39.6 | P_uz = 0.45 f_ck A_c + 0.75 f_y A_sc, for k and the check P_u <= P_uz | `circular_column.evaluate` |

### Circular column engine: interpretations

142. **Bending about two axes.**
    * The moments about x and y of each load case (Cl. 25.4, note, as in the column engine) are combined into their resultant, sqrt(M_ux^2 + M_uy^2), and checked against the uniaxial capacity at P_u. The interaction formula of Cl. 39.6 is not used: a circle with its bars equally spaced has nearly the same strength about any axis, so the resultant is the closer reading. With alpha_n = 2 the two agree; with alpha_n below 2, Cl. 39.6 would be more conservative.
    * The capacity is taken at the least favourable orientation of the bars, since the cage can be fixed at any rotation on site: five orientations from a bar in the plane of bending to the plane midway between two bars, the least moment of resistance at P_u. In the hand check's cases the spread between orientations is 0.01 to 1.3 percent, and the least has always been at one end of the range; the hand check scans 17 orientations.
    * P_b of Cl. 39.7.1.1 is the largest of the five, which gives the largest k (the conservative side). It is computed at the limiting neutral-axis depth of Cl. 38.1(f) measured to the extreme tension bar, as in the column engine (interpretation 14).
143. **The 1.05 of Cl. 39.4.** It is applied to the axial formula of Cl. 39.3 only, for a short column with no end moments whose minimum eccentricity is not more than 0.05 D. Under bending, the capacity is that of the section by strain compatibility, without the enhancement. The sheet says so whenever the lateral reinforcement is a helix and the column is checked in bending.
144. **The helix.**
    * Chosen with "helix", the engine designs it to count as helical reinforcement: the pitch is the least of the pitch that gives the volume ratio of Cl. 39.4.1, 75 mm and a sixth of the core diameter, rounded down to 5 mm, and must not be less than 25 mm or three helix diameters. Where it would be, the design is reported Not OK with the advice to use a larger helix bar or circular ties, and the 1.05 is not applied.
    * The volume of the helix per turn is its bar area times pi times its centre-line diameter (D_k less the helix diameter), the slope of the turn neglected (the conservative side). The core diameter D_k is to the outside of the helix, D - 2c.
    * The helix's characteristic strength in Cl. 39.4.1 is the grade entered, taken as not more than 415 N/mm2.
    * Chosen with "ties", the lateral reinforcement is circular ties to Cl. 26.5.3.2(c), and there is no enhancement.
145. **Bars on a circle.**
    * One size of bar, equally spaced on the circle that touches the inside of the helix or ties: radius D/2 - c - d_h - d_b/2 (Cl. 26.5.3.1(f)). Odd numbers of bars are allowed.
    * The spacing along the periphery of Cl. 26.5.3.1(g) is measured on the circle of bar centres, 2 pi r_s / n; the clear distance of Cl. 26.3.2 on the chord between neighbouring bars, 2 r_s sin(pi/n) - d_b.
    * Six bars at least (Cl. 26.5.3.1(c) and (e)). The selection minimises the mass of main bars and helix or ties per metre of height among the rings that pass every check.
146. **The least lateral dimension of a circle** is its diameter: in Cl. 25.3.1 (60 D), in the tie pitch of Cl. 26.5.3.2(c)(1), and in Cl. 25.3.2, where 100 b^2/D becomes 100 D.
147. **Schedule of a helix.**
    * The helix rises over the clear height at its pitch and ends in one and a half flat turns at the floor and at the beam soffit. Its developed length is turns x sqrt((pi D_c)^2 + p^2) plus 2 x 1.5 x pi D_c, with D_c the centre-line diameter and turns the clear height over the pitch. It is listed as one length, formed from coil; a splice is not included.
    * Circular ties are closed round a main bar with 135 degree hooks: pi D_c + 2 hooks - 2 x 3d, the hook 10d and at least 75 mm, as for the rectangular column's cross-ties.
    * Neither the helix nor the ties are carried through the beam-column joint (IS 13920 is not applied), as in the rectangular column.

### Circular column engine: to cross-check against a printed copy

* Cl. 39.4 and 39.4.1: the wording of the 1.05 enhancement, whether it is meant for the axial formula only (interpretation 143), the expression 0.36 (A_g/A_k - 1) f_ck/f_y and the 415 N/mm2 limit on the helix.
* Cl. 26.5.3.2(d)(1): the limits on the pitch (75 mm, a sixth of the core, 25 mm, three helix diameters), whether they apply only where the enhanced load is used, and "one and a half extra turns" at each end.
* Cl. 26.5.3.1(c), (e) and (f): six bars in a circular column and within a helix; bars in contact with the helix and equidistant.
* Cl. 26.5.3.1(g): whether the spacing "along the periphery" is meant on the bars' circle or the column's face (interpretation 145).
* Whether the code or SP 16 states the resultant-moment treatment of circular columns (interpretation 142); SP 16 gives interaction charts for circular sections.

### Pile cap engine 1.0.0: clauses taken (STR-021)

A rectangular cap on 2 to 16 piles under one column (`pile_cap`). IS 2911 refers the design of the cap to IS 456, which treats a pile cap as a footing on piles (Section 34). The code text was not read (D53); the clauses are taken as commonly published. The provisions of IS 2911 itself are under that standard below.

| Clause | Subject | Where |
|---|---|---|
| Cl. 34.1.2 | thickness above the tops of the piles at least 300 mm | `least_depth`, check `edge` |
| Cl. 34.2.3.1, 34.2.3.2(a) | bending at the column faces: the moment of the piles' reactions beyond the face, at their centres; at a face the piles in tension bend upward, the top bars' moment (interpretation 191) | `trial`, `hogging`, checks `mulim_L`, `mulim_B`, `mulim_top_L`, `mulim_top_B` |
| Cl. 34.2.4.1(a), Table 19 | one-way shear at d from the column faces; on a hogging side, against tau_c of the top bars (interpretation 191) | `trial`, checks `shear_L`, `shear_B`, `shear_top_L`, `shear_top_B` |
| Cl. 34.2.4.2 | the part of a pile's reaction that shears a section: all of it from D_p/2 beyond, none from D_p/2 within, straight-line between | `share`; one-way shear, the shear at the faces, the punching load |
| Cl. 40.2.3, Table 20 | the shear at the column faces within tau_c,max (interpretation 162) | checks `shear_face_L`, `shear_face_B` |
| Cl. 31.6.1, 31.6.3.1 | punching at d/2 from the column faces, k_s tau_c; round the most heavily stressed pile with k_s = 1 (interpretation 163) | checks `punching`, `punching_pile` |
| Cl. 31.3.3, 31.6.2.2 | the share of the column's moments carried by shear on a closed perimeter (interpretation 133) | `trial` with `app/engineering/punching.py` |
| Cl. 34.3.1(a), 26.5.2.1, 26.3.3(b) | the steel uniform across the cap, not less than the minimum for slabs, spacing; the top bars the same way | `trial`, checks `as_l`, `as_b`, `spacing`, `as_top_l`, `as_top_b`, `spacing_top` |
| Cl. 26.5.1.3 | side-face bars where the cap is deeper than 750 mm (interpretation 192) | `side_face_bars`, checks `side_area`, `side_spacing` |
| Cl. 26.2.1, 26.2.1.1, 26.2.2.1(b) | development of the bottom bars with their bends and legs, and of the top bars; the column's bars in compression; the piles' in tension (interpretations 164, 191) | checks `anchorage_L`, `anchorage_B`, `anchorage_tie_*`, `anchorage_top_*`, `anchorage_column`, `anchorage_pile` |
| Cl. 26.4.2.2, Table 16 | cover in a footing | check `cover` |
| Cl. 34.4, 34.4.3 | bearing at the base of the column; dowels at least 0.5 percent | check `bearing`, step |
| Table 18 | the factored reactions | `design_pile_cap` |

### Pile cap engine: interpretations

160. **Layouts, plan and reactions.**
    * The piles stand in rows and columns at one spacing (2 or 3 in a row along L, 2 x 2, 3 x 2, 3 x 3, 4 x 3, 4 x 4), or five: a square's corners and its centre, the square's side rounded up to 50 mm so that every corner is at least the spacing from the centre. The column stands at the centre; x runs along L, in the plane of the column depth.
    * The plan is the piles' extent, one pile diameter and twice the overhang each way, and not less than the column with 100 mm beyond each face (practice: the column's formwork stands on the cap).
    * The cap is rigid, so a pile's reaction is P/n + M_L x_i / sum x^2 + M_B y_i / sum y^2. The service reactions include the cap's own weight (an input unit weight, IS 875 (Part 1)); backfill on the cap is not added. The factored reactions are those of the column's load and moments only, the cap's weight bearing on the piles directly, as the isolated footing leaves out its own weight (interpretation 35).
    * "Fewest piles" tries 2, 4, 5, 6, 9, 12 and 16 piles in turn and takes the first layout whose cap passes at its least depth and whose piles carry the service loads, the safe load and any uplift. A row along L cannot take a moment across it and is skipped, or stops the design where chosen. Three in a row is offered only when chosen. Engine 1.2.0 tries three in a triangle after two (interpretation 206).
    * In bending, each pile's reaction acts at its centre. A pile straddling a column face adds nothing to the moment there unless its centre is beyond the face.
161. **The truss method on two and four piles** (practice; IS 456 has no clause for it).
    * A strut runs from a quarter of the column's dimension from its centre (the centroid of half the column) at the top to each pile's centre, at a lever arm d. A tie of bottom bars joins the piles of each row: T = R_u (|x| - a/4) / d, the largest of the row's piles where they differ under moments.
    * Only a pile in compression whose centre is beyond a quarter of the column takes a strut. Engine 1.0.0 also counted a pile in tension on the column's own line (its negative reaction times a negative arm), which gave a small tie that does not exist; 1.1.0 drops it.
    * The bars within 1.5 pile diameters of a row's centre line make up its tie, each bar counted once, for the row nearest it. Where the spacing is more than three diameters the bars midway are not counted, and the engine adds bars until each tie is carried.
    * The steel is the larger of bending at the column faces and the ties. Each tie is developed beyond the centre of its outer pile, for its stress, with the bend and leg (interpretation 164). The stresses at the struts' ends are not checked: the punching and face-shear checks cover the concrete there.
    * The method follows the handbooks' strut and tie for two- and four-pile caps; five or more piles are designed by bending alone.
162. **Shear.**
    * One-way shear at d from the column faces (Cl. 34.2.4.1(a)) takes the piles' reactions shared by Cl. 34.2.4.2. tau_c is that of Table 19 without the factor for slabs (Cl. 40.2.1.1) or the enhancement near supports (Cl. 40.5), on the safe side.
    * In a deep cap the piles may lie within d of the column face, so the section at d carries little or nothing. The shear at the face itself, shared the same way, is therefore held within tau_c,max of Table 20 (Cl. 40.2.3), the most any section may carry. The full value is used, not the half of Cl. 40.2.3.1 for solid slabs: the cap is a deep member carrying the load by struts to the piles. This is a judgement, recorded here.
163. **Punching.**
    * Round the column at d/2 from its faces (Cl. 31.6.1), d the mean of the two layers. A pile's reaction counts by Cl. 34.2.4.2 on its centre's distance beyond the perimeter: the shortest distance to the rectangle, and beyond a corner the distance to the corner. Negative within.
    * Where the perimeter reaches beyond the cap's edges, its sides there are dropped and the rest is cut at the edges. The column's moments then add no share (as interpretation 35); one-way shear governs such a cap.
    * Round each pile, a circle at d/2 from its face, the arc within the cap, carries the pile's factored reaction, with k_s = 1 for a round pile; the most heavily stressed pile is reported. The perimeters of adjacent piles are not combined where they overlap.
164. **Development and depth.**
    * The bottom bars are bent up at both ends to the top cover, the bars along L in the lower layer. A bar's development is the straight run to where its bend starts (r + phi inside its outer face), the bend's 8 diameters (Cl. 26.2.2.1(b)), and the leg's straight length beyond the bend.
    * Beyond the column face each bar develops the stress it carries there, L_d A_s / A_s,prov (Cl. 26.2.1), not the full L_d the isolated footing asks for. A tie develops T / (0.87 f_y n A_phi) of L_d beyond its outer pile's centre.
    * The column's bars stand on the bottom mats and are developed straight in compression within D - c - 2 phi, with the bond 25 percent higher (Cl. 26.2.1.1); their bends count nothing in compression. The piles' bars are developed straight in tension from the pile heads to the top cover, D - e_p - c. Both are what IS 2911 asks of the cap's depth, and the column's and the piles' grade of steel is the cap's.
    * The depth is the least in 50 mm steps from 300 mm above the pile tops (Cl. 34.1.2) that passes every check, then the smallest bar of 12 to 32 mm. An entered depth is checked as it is, with the smallest bar that passes or else the first whose bars fit.
    * Under the factored loads a pile in tension can bend the cap upward at a face. Engine 1.0.0 failed check `sagging` and warned; engine 1.1.0 designs top bars for it (interpretation 191).
165. **IS 2911 and the cover.** IS 2911 (Part 1/Sec 2) is cited to the standard as a whole, because its clause numbers were not compared with a printed copy. Its provisions for the cap are taken as commonly published (see that standard below). The clear cover is, unless entered, the greatest of the pile heads' embedment (so that the bottom bars pass over them), 60 mm (IS 2911), 50 mm (Cl. 26.4.2.2) and Table 16. A cover less than the embedment fails check `cover_piles`.

### Pile cap engine 1.1.0: top and side-face bars (STR-051)

191. **Top bars where piles in tension bend the cap upward.**
    * At each column face the moment of the piles beyond it is taken as in interpretation 160, from the same factored reactions of the column's load and moments (the cap's weight left out). Where the lighter face's moment is negative, piles in tension there pull the cap down more than the others push it up, and the cap hogs. Its magnitude is the top bars' moment, M_top = -sum R_u,i (|x_i| - a/2).
    * The top bars run across the whole width, uniform, as the bottom bars do (Cl. 34.3.1(a)). Their area is that for M_top alone. The minimum for slabs (Cl. 26.5.2.1) is a total in each direction, already given by the bottom bars, so it is not asked of the top bars again; their spacing is at most 3d or 300 mm (Cl. 26.3.3(b)).
    * The top layers mirror the bottom ones: the bars along L are the outer, those along B lie under them. Both use one bar size, the smallest of 12 to 32 mm with which every top layer passes, or the bar entered.
    * They lie inside the bottom bars' bent-up legs and are bent down at both ends to the top of the bottom mats. Their development beyond the lighter face is the straight run to where the bend starts, inside the legs, then the bend's 8 diameters and the leg's straight length (as interpretation 164).
    * One-way shear on that side, at d from the face, takes the piles beyond pulling the cap down, shared by Cl. 34.2.4.2, against tau_c of the top bars (Table 19). With a positive load it is less than the shear on the heavier side, but tau_c of the lighter top steel can be less too, so it is checked.
    * Punching round a pile in tension is not checked: the punching checks take the column and the most heavily loaded pile in compression. The pile's bars are developed in the cap (interpretation 164), and the pile itself is designed for the tension elsewhere.
192. **Side-face bars in a deep cap.**
    * IS 456 asks for side-face bars in a beam whose web is deeper than 750 mm (Cl. 26.5.1.3): 0.1 percent of the web's area, half on each face, at most 300 mm or the web's thickness apart. Section 34 asks nothing of footings, but a cap deeper than 750 mm has the same deep faces to crack, so the engine provides them.
    * Taken literally, the web's area of a cap 2.3 m wide and 800 mm deep would put about 900 mm2 on each face, far more than practice puts on a cap's sides. The web's thickness is therefore taken as the cap's least side, up to 500 mm, the breadth that British practice uses for side bars in a wide section. Each face needs 0.0005 t D.
    * The bars run straight along each of the four faces, between the bottom bars' legs. They rise from the top of the bottom mats to the top cover (or the top mats), at most 300 mm apart. The size is whichever of 10, 12 and 16 mm gives the least area, the smaller where two tie, as for beams (`beam_detailing.side_face_bars`).

### Pile cap engine 1.2.0: three piles in a triangle (STR-050)

The same clauses as the rectangular cap, applied on sections square to every 30 degrees (`pile_cap_triangle.py`, with `app/engineering/polygon.py` for the cap's outline):

| Clause | Subject | Where |
|---|---|---|
| Cl. 34.1.2 | thickness above the tops of the piles at least 300 mm | check `edge` |
| Cl. 34.2.3.1, 34.2.3.2(a), Annex G-1.1 | bending on the 12 sections at the column, the compression across the cap's chord there | `trial`, check `mulim` |
| Cl. 26.5.2.1, 26.3.3(b) | the bands' steel and spacing; the mesh at the minimum for slabs each way | checks `as_bands`, `spacing`, `as_mesh`, `spacing_mesh` |
| Cl. 34.2.4.1(a), 34.2.4.2, 40.2.1, Table 19 | one-way shear on the 12 sections at d from the column, the piles shared, tau_c from the bands that cross the section | checks `shear` |
| Cl. 40.2.3, Table 20 | the shear at the column within tau_c,max (interpretation 162) | check `shear_face` |
| Cl. 31.6.1, 31.6.3.1, 31.3.3 | punching round the column, the perimeter cut at the cap's edges; round each pile, the arc within the cap | checks `punching`, `punching_pile` |
| Cl. 26.2.1, 26.2.1.1, 26.2.2.1(b) | the bands developed beyond the piles' centres; the column's and piles' bars | checks `anchorage_bands`, `anchorage_column`, `anchorage_pile` |
| Cl. 26.5.1.3 | side-face bars on the six faces (interpretation 192) | checks `side_area`, `side_spacing` |
| Cl. 34.4 | bearing, A_1 the largest rectangle like the column within the cap | check `bearing` |

206. **Three piles in a triangle.**
    * **The layout.** The piles stand at the corners of an equilateral triangle of side s, the column at its centroid: P1 and P2 along L at y = -h/3, P3 on the B axis at y = 2h/3, h = s sqrt(3)/2. Every pile is s / sqrt(3) from the centre, so sum x^2 = sum y^2 = s^2/2 and the rigid cap's reactions follow interpretation 160 unchanged. One orientation is offered: P3 towards +B. "Fewest piles" tries the triangle after two piles and before four; a moment that puts a pile in tension passes it by, and where the triangle is chosen such a moment stops the design, since the cap has no top bars.
    * **The plan.** The practice outline: the piles' triangle with each side moved out by t, and each corner cut square to its median t beyond the pile's centre, a hexagon of three long sides and three short cuts. t = D_p/2 + the overhang, so every pile's face is at least the overhang within every edge, or more where needed for the column and 100 mm beyond each face to lie within (interpretation 160). Area 3 sqrt(3) (r + t)^2 - sqrt(3) t^2, r = s / (2 sqrt 3); perimeter 3 s + 4 sqrt(3) t; L = s + 4 t / sqrt(3), B = h + 2 t.
    * **The bars.** A band of bars over each pair of piles, parallel to the line of their centres and symmetric about it, within w = 1.5 D_p of it (the width of interpretation 161), and within the cover of the cap's side. The three bands are alike, sized for the worst, in three layers: P1-P2 the lowest, P2-P3 on it, P3-P1 the highest; each bent up at both ends to the top cover. Above the bands a mesh each way, at the minimum for slabs on the gross section (Cl. 26.5.2.1), the smallest bar that fits within 3 d and 300 mm, straight and cut to the outline. The effective depth d is to the highest band, D - c - 2.5 phi, for every check, on the safe side.
    * **The truss.** From a quarter of the column, the centroid of the half nearer each pile, measured each way (interpretation 161), a strut runs to each pile at a lever arm d. Its horizontal thrust H = R_u a / d is balanced at the pile by the ties of the two bands that meet there, T_1 g_1 + T_2 g_2 = -H, g along each band away from the pile. A band's tie is the larger of its two ends', not less than zero. Under a concentric load each band carries R_u (s/sqrt 3 - c_q) / (d sqrt 3), c_q the quarter of the column along the pile's radius.
    * **Bending.** On sections square to every 30 degrees, at the column (its projection |u_x| D_c/2 + |u_y| b_c/2 from the centre), the moment of the piles beyond at their centres, as interpretation 160 does on the column's faces; the compression is across the cap's chord along the section (Annex G-1.1(c)). Twelve directions catch every pile's line to the centre and every side's normal: on a square cap the four faces would do, but on a triangle a pile's line is never square to a column face. A band whose two piles lie on opposite sides of a section crosses it at an angle alpha to the section's normal and resists its moment with A cos alpha, the work its yield line does. The band's steel is the larger of the ties' and, on each section, A_s / sum |cos alpha|.
    * **Shear.** On the same twelve sections, at d from the column, the reactions shared by Cl. 34.2.4.2; a cap deeper than the piles' distance from the column carries little there, so the shear at the column itself is held within tau_c,max as interpretation 162. tau_c (Table 19) counts the bands whose bars cross the section within the cap, each at cos alpha; a band's bars cross a section beyond its piles and are anchored past them, at the support (Cl. 40.2.1). The bands' middle bar is taken, the others being alike.
    * **Punching.** Round the column at d/2 from its faces (Cl. 31.6.1), the perimeter cut at the cap's edges, and its moments' share only where it lies wholly within (interpretations 133, 163). Round each pile, the arc of the circle at d/2 from its face within the cap.
    * **Development.** Each band's every bar, at both ends, develops beyond its pile's centre L_d A_s,req / A_s,band (the larger of the tie and bending): the straight run to the bend, the bend's 8 diameters and the leg up to the top cover, the least over all the bars, which reach the cut corners at different lengths. The column's bars stand on the mesh: D - c - 3 phi - 2 phi_mesh.
    * **Side-face bars, bearing, take-off.** Side-face bars as interpretation 192, the cap's least width (h + 2 t) taken for its web, on the six faces. A_1 for bearing is the largest rectangle like the column within the cap. The concrete is the outline's area times D, the formwork its perimeter times D; the levelling course and the excavation the same shape 150 mm beyond (interpretation 121).
    * **Not covered.** The bands differ in a cap under moments, but are made alike; a pile in tension (no top bars); other orientations or an isosceles triangle; the struts' and nodes' stresses (as interpretation 161).

### Pile cap engine: to cross-check against a printed copy

* Whether SP 34, SP 24 or a handbook in Indian use states the bands over the piles of a three-pile cap, their width, the mesh between them, or the outline with its corners cut (interpretation 206, where 1.5 D_p, the minimum for slabs, and t beyond the piles are this engine's choices).
* Whether a code or handbook resolves the truss of a three-pile cap from a quarter of the column, and counts a band at the cosine of its angle in bending and in tau_c (interpretation 206).
* Cl. 34.2.4.2: the wording of the straight-line interpolation, and whether it is meant for punching perimeters as well as straight sections (interpretation 163).
* Cl. 34.1.2: 300 mm above the tops of the piles.
* Whether IS 456 or SP 24 says more on pile caps, the truss method or the shear at the column face (interpretations 161, 162).
* Cl. 26.5.1.3: whether it is meant for footings and pile caps at all, and whether the web's thickness of a wide section has any limit (interpretation 192, where 500 mm is this engine's choice).
* Whether IS 456 or IS 2911 says anything of top bars in a cap with piles in tension (interpretation 191).

### Pile cap for two columns, engine 1.0.0: clauses taken (STR-065)

A rectangular cap on 2 to 18 piles in rows under two columns on its long axis (`combined_pile_cap`). As for the cap under one column, IS 2911 refers the cap's design to IS 456, Section 34, and the clauses are taken as commonly published (D53). The single cap's helpers are reused for the piles' share in shear (`pile_cap.share`), the distance beyond a perimeter (`beyond_rectangle`), the arc of a pile's perimeter within the cap (`arc_within`) and the side-face bars (`side_face_bars`).

| Clause | Subject | Where |
|---|---|---|
| Cl. 34.1.2 | thickness above the tops of the piles at least 300 mm | `least_depth`, check `edge` |
| Cl. 34.2.3.1, 34.2.3.2(a), Annex G-1.1(c) | bending along at the columns' faces and over the lines of piles outside them, the greatest sagging and hogging (interpretation 237) | `Beam`, `_along`, checks `mulim_bottom`, `mulim_top` |
| Cl. 34.2.3.1, Annex G-1.1(c) | bending across at each column's face in its band, from the rows of piles beyond (interpretation 237) | `trial`, checks `mulim_band_1` to `mulim_band_4` |
| Cl. 34.3.1, 26.5.2.1, 26.3.3(b) | the bars along uniform across the width, not less than the minimum for slabs; the bands' steel; the minimum across outside the bands; spacing | checks `as_bottom`, `as_top`, `as_band_*`, `as_across`, `spacing_*` |
| Cl. 34.2.4.1(a), 34.2.4.2, Table 19 | one-way shear along at d from each column's face, from the side away from the column, the piles shared; across in each band (interpretation 238) | `Beam.far_shear`, checks `shear_left_*`, `shear_right_*`, `shear_band_*` |
| Cl. 40.2.3, Table 20 | the shear at the columns' faces, along and across, within tau_c,max (interpretation 162) | checks `shear_face`, `shear_band_face_*` |
| Cl. 31.6.1, 31.6.3, 31.6.3.1 | punching round each column, or both as one where their perimeters meet, cut at the cap's edges; round the most heavily stressed pile (interpretations 163, 238) | `outline`, `punch_zones`, checks `punching_*`, `punching_pile` |
| Cl. 31.3.3, 31.6.2.2 | the share of the moments carried by shear on a closed perimeter (interpretation 133) | `punch_zones` with `app/engineering/punching.py` |
| Cl. 26.2.1, 26.2.1.1, 26.2.2.1(b), 34.2.4.3 | the bars along developed beyond every section of their sign for the stress there; the bands beyond the columns' faces; the columns' bars in compression; the piles' in tension (interpretation 164) | checks `anchorage_bottom`, `anchorage_top`, `anchorage_band_*`, `anchorage_column`, `anchorage_pile` |
| Cl. 26.5.1.3 | side-face bars where the cap is deeper than 750 mm (interpretation 192) | checks `side_area`, `side_spacing` |
| Cl. 26.4.2.2, Table 16, Table 5 | cover in a footing; the grade for the exposure | checks `cover`, `grade` |
| Cl. 34.4 | bearing at the base of each column | checks `bearing_1` to `bearing_4` |
| Table 18; IS 875 (Part 1) | the factored reactions; the cap's own weight on the piles | `reactions`, `own_weight` |
| IS 2911 (Part 1/Sec 2) | the least spacing, the overhang, the embedment, the cover of 60 mm, the safe load and uplift (interpretation 165) | checks `spacing_piles`, `overhang`, `embedment`, `cover_piles`, `pile_load`, `uplift` |

### Pile cap for two columns: interpretations

236. **The layout and the plan.**
    * **The piles.** In rows along L, the line of the columns, at one spacing both ways: 2 to 6 in a row, in 1 to 3 rows (14 layouts, 2 to 18 piles). The spacing is the least for the piles' action unless entered, as the single cap (interpretation 160).
    * **The group on the loads.** The piles' centroid stands on the resultant of the two columns' service loads, e = s_c P_2 / (P_1 + P_2) from column 1, rounded half up to 25 mm as a set-out dimension. The columns' moments are left out of the set-out, since they may act either way; they are taken in the reactions. The cap is symmetric about the centroid, so its weight adds nothing to the moment on the group.
    * **The plan.** Each way, the piles' extent plus one pile diameter and twice the overhang, and not less than twice the farther column's reach from the centroid with 100 mm beyond its face (along) or the wider column with 100 mm beyond each face (across); rounded up to 50 mm.
    * **The reactions.** The cap is rigid: R_i = P/n + M_x x_i / sum x^2 + M_y y_i / sum y^2 about the centroid, M_x = sum (P_c x_c + M_c), M_y = sum M_b,c. As the single cap, the service reactions include the cap's weight and the factored ones do not (interpretation 160).
    * **Fewest piles.** The layouts are tried by number of piles, 2 to 18. A layout whose piles cannot carry the service loads before the cap's weight is passed over. Of the layouts with one number of piles whose cap passes at its least depth and whose piles carry the loads with its weight, the one with the least concrete is taken. A row along L cannot take a moment across it and is passed over (where chosen, the design stops), as is a layout where a column's moment across puts a row under it in tension (interpretation 237). Where no layout passes, the first whose piles carry the loads is reported with its failing checks. Fewest piles can give a deep, narrow cap on one row where four piles in two rows would be shallower; the limitations say to enter a layout to compare.
237. **The cap along as a beam, across as bands.**
    * **Along.** The cap is a beam of the full width B on the lines of piles across it, each line's factored reactions a point load at its x. Each column's factored load and moment are spread over its depth, so the moment is continuous at its faces. Between sections the moment is linear, or parabolic under a column, so the greatest sagging and hogging outside the columns lie at a column's face or a line of piles; those are the sections taken (Cl. 34.2.3.2(a) takes the face; the lines of piles add the spans between and beyond the columns). A section within a column is not taken: the column stiffens the cap there.
    * **The bars along.** The bottom bars for the greatest sagging; top bars for the greatest hogging, the smallest bar of 12 to 32 mm that passes. Each takes at least the minimum for slabs on B D (Cl. 26.5.2.1): between two columns the hogging is a main moment of the cap, not the incidental hogging of piles in tension under one column, where the single cap asks no minimum of the top bars (interpretation 191). Both run the full length, bent up (the top bars down) at the ends as interpretation 164 and 191, and each is developed beyond every section of its sign for the stress there, L_d A_s,req / A_s,prov, to the cap's nearer end.
    * **Across.** A band under each column carries its factored load and moment across to the rows of piles as a rigid cross beam: each row takes q_j = P/n_r + M_b y_j / sum y^2 (the normal equations of a line through the rows). The band's width is the column's depth plus 0.75 d each side, as the combined footing (interpretation 96), not past the middle of the gap between the columns, and within the bars' reach from the cap's ends (the cover and half a bar), so that a band at an end keeps its spacing. Its moment at the column's face is that of the rows beyond, at their centres, on the heavier side; its bars are sized as the band of a combined footing (minimum for slabs on w D, spacing within 3 d and 300 mm) and lie on the bars along. Outside the bands the bars across are the minimum for slabs. There are no top bars across, so a row in tension under a column is refused.
    * The cap's own torsion between the bands, and any redistribution between the two directions, is not modelled. Deep-beam action (Cl. 29) and strut-and-tie models are not used: a short, deep cap is designed as a beam, which in practice gives more steel than a strut and tie.
238. **Shear with two columns, and punching less the piles within.**
    * **One-way shear along** at d from each face of each column (Cl. 34.2.4.1(a)), over the whole width, d of the steel in tension there (the top bars where the section hogs). The free body is on the side away from the column: the piles there, each shared by Cl. 34.2.4.2 on its centre's distance beyond the section, less the other column's load where it stands wholly on that side. A section within d of the cap's end, or reaching the other column's face, is not taken; the shear at the face itself is held within tau_c,max (interpretation 162). tau_c of Table 19 is that of the steel in tension at the section.
    * **Shear across** in each band at d from the column's face, from the rows beyond shared by Cl. 34.2.4.2, against tau_c of the band; at the face within tau_c,max.
    * **Punching** at d/2 from each column's faces, d the mean of the two layers. Where the two perimeters meet they are taken as one round both columns: the outline of the union, its pieces cut at the cap's edges. The punching load is the columns' factored loads less the piles within, each pile's reaction counted within by 1 - k, k its share beyond the perimeter by Cl. 34.2.4.2 (interpretation 163, the shortest distance to the nearer rectangle). On a closed perimeter the moment about its centroid of the columns' moments, their loads' offsets and the piles within is shared by shear as interpretation 133; on a perimeter cut by the cap's edges it adds no share. k_s is the lesser of the columns'.
    * **Round a pile,** the arc within the cap at d/2 from its face carries its factored reaction (interpretation 163).

### Pile cap for two columns: to cross-check against a printed copy

* Whether IS 456, SP 24 or SP 34 says how to design a cap under two or more columns: the beam along and bands across, or another model (interpretation 237).
* Whether the band width under a column (D + 1.5 d) is stated for a pile cap, as for combined footings (interpretations 96, 237).
* Cl. 34.2.4.2: whether the straight-line share is meant for a free body with a second column on it, and for counting piles within a punching perimeter (interpretation 238).
* Whether a handbook takes two columns' punching perimeters as one where they meet, and how it sets the punching load (interpretation 238).
* Whether IS 2911 or a handbook in Indian use asks that the piles' group stand on the loads' resultant, and to what tolerance (interpretation 236).

### Pile cap for columns in a line, engine 1.1.0: three or four columns (STR-072)

The element is renamed the pile cap for columns in a line. It takes two, three or four columns on the cap's long axis; the clauses taken are those of engine 1.0.0 above, each applied to every column, band and pair of neighbours. The checks of the bands and the columns' bearing run to `_3` and `_4`.

240. **Three or four columns in a line.**
    * **The columns.** Two, three or four on the cap's long axis, numbered from the left, each with its own size, bars, load and moments, spaced s_12, s_23 and s_34 centre to centre and at least 300 mm apart face to face. Columns off the axis are not covered.
    * **The group on the loads.** The resultant of the service loads from column 1 is e = sum P_k X_k / sum P_k, X_k being column k's centre from column 1's; rounded to 25 mm and the cap set out on it as interpretation 236, which it reduces to for two columns. The reactions are interpretation 236's, the loads and moments summed over every column.
    * **The most piles along.** Fewest piles tries rows of up to n_x,max = min(max(floor(X / s) + 2, 6), 8) piles, X being the distance between the outer columns' centres and s the piles' spacing. That is, as many piles as fit between the outer columns' centres at the spacing, plus one more so that the row reaches under them; not fewer than engine 1.0.0's six nor more than eight, so up to 24 piles in three rows. The reason: under a long line, a row of six falls short of the outer columns. They then stand on cantilevers, and each one's whole load crosses the shear section inside it. The four-column default (three spacings of 3600 mm) fails in one-way shear with rows of six at every depth up to 3 m, and designs on 7 x 2. For two columns n_x,max is six while X is less than 5 s (7500 mm with piles at 1500), so engine 1.0.0's designs stand. Two columns farther apart may now take a row of seven or eight where that gives the fewest piles. An entered layout may be any of the twenty.
    * **The bands across.** Each column's band (interpretation 237) stops at the middle of the clear gap to each neighbour, so no two bands overlap. The bars across outside the bands run outwards at their spacing from the end bands' outer edges, and lie evenly in each gap between neighbouring bands.
    * **One-way shear along.** The section is at d from each face of each column. The free body on the side away from the column holds the piles there, less the loads of every other column standing wholly on that side (interpretation 238). A section that reaches the face of any column on that side is not taken; the nearest such column is named.
    * **Punching.** The perimeters at d/2 are grouped wherever two of them meet, through a chain: three columns punch as one where column 1's perimeter meets column 2's and column 2's meets column 3's, even if column 1's and column 3's are apart. The union's outline and the piles within it are as interpretation 238. k_s is the least of the group's columns'.
    * **The drawing** dimensions each of the columns' spacings and cuts the section across through the largest column.

### Pile cap for columns in a line: to cross-check against a printed copy

* Whether a handbook in Indian use limits the number of piles in a row, or the length of a cap, under a line of columns. Also, whether it would rather design separate groups under each column joined by a tie beam than one long cap (interpretation 240).
* Whether the bands under neighbouring columns should stop at the middle of the gap between them, or overlap and be added (interpretations 237, 240).
* Whether a long cap under several columns is designed as a continuous beam on the piles' lines with its stiffness against the piles' settlement, rather than as rigid (interpretations 236, 240).

### Retaining wall engine 1.0.0: clauses taken (STR-023)

A cantilever retaining wall (`retaining_wall`): a stem on a base with a toe and a heel. IS 456 has no section on retaining walls. The wall is designed from its general clauses: the stability of Cl. 20, the rules for slabs for the stem and the base, and those for footings for the base's shear and cover. The earth pressure is Rankine's, as in the textbooks. The code text was not read (D53); the clauses are taken as commonly published.

| Clause | Subject | Where |
|---|---|---|
| Rankine's theory | K_a for a level or sloping backfill; the least depth of a foundation; K_p for level ground in front (interpretation 193) | `ka_rankine`, `rankine_depth`, `kp_rankine`, `passive`, check `founding` |
| Cl. 20.1 | overturning: 0.9 times the dead loads' restoring moment, at least 1.2 times the earth's and 1.4 times the surcharge's overturning moment (interpretation 168) | `stability`, check `overturning` |
| Cl. 20.2 | sliding: a factor of 1.4, on 0.9 times the dead loads (interpretation 168), and 0.9 times the passive thrust in front of the base or of a shear key (interpretation 193); the key's least depth (interpretation 194) | check `sliding`, `key_depth` |
| Table 5, Cl. 26.4.2.2, Table 16 | the least grade; the cover in contact with the earth (interpretation 166) | checks `grade`, `cover` |
| Table 18 | the factored loads, 1.5 times the earth's pressure and the surcharge's | `stem_trial`, `heel_toe` |
| Annex G-1.1(b), (c) | steel for the moment; no compression steel | checks `mulim_stem`, `mulim_heel`, `mulim_toe` |
| Cl. 26.5.2.1, 26.5.2.2 | the least steel; bars not more than an eighth of the thickness | checks `as_stem`, `as_top`, `as_bottom`, `cutoff_steel`, `bar_size_stem`, `bar_size_base` |
| Cl. 26.3.3(b), 26.3.2(a) | spacing of the main bars (3d, 300 mm) and the distribution bars (5d, 450 mm); clear spacing | checks `spacing_stem`, `spacing_base`, `mesh_stem`, `mesh_base`; the bars' selection |
| Cl. 40.2.1.1, Table 19 | the stem's shear at its base, tau_c with the factor k for slabs | check `shear_stem` |
| Table 19, Cl. 34.2.4.1(a) | the heel's shear at the stem's face; the toe's one-way shear at d from it (interpretation 171) | checks `shear_heel`, `shear_toe` |
| Cl. 26.2.3.1 | every other bar of the stem stopped: the extension of d or 12 phi, the shear at the cut within two-thirds (interpretation 170) | `curtail`, checks `cutoff_shear`, `cutoff_steel` |
| Cl. 26.2.1, 26.2.1.1, 26.2.2.1(b) | development of the stem's bars into the base and of the base's bars beyond the stem's faces, with their bends (interpretation 172); of the shear key's bars straight up into the base (interpretation 195) | checks `anchorage_stem`, `anchorage_heel`, `anchorage_toe`, `anchorage_key` |
| Table 18, Annex G-1.1, Cl. 26.5.2.1, 26.5.2.2, 26.3.3(b), 40.2.1.1, Table 19 | the shear key as a cantilever slab from the base: bending, the least steel, the bars' size and spacing, shear with the factor k, the bars along the wall (interpretation 195) | checks `mulim_key`, `as_key`, `spacing_key`, `bar_size_key`, `shear_key`, `mesh_key` |
| Cl. 34.2.3.1 | the heel or the toe bending the other way in one case | warnings |
| IS 875 (Part 1) | the unit weight of fresh water, 9.81 kN/m3, for a water table behind the wall (interpretation 199) | `WATER` |
| Cl. 20.1, 20.2, Table 18 | a water table: the water's pressure and the uplift in overturning at 1.2, the uplift taken off the friction, both factored by 1.5 in the stem, the heel and the toe (interpretations 199, 200) | `stability`, `heel_toe`, `stem_moment` |
| IS 1893 (Part 3), Mononobe and Okabe | the earthquake: the seismic inclination lambda, C_a on the heel's plane and C_p in front, the dynamic increments and their points of action, the inertia of the wall and the soil over the heel, both senses of alpha_v (interpretations 201, 202) | `quake_lambda`, `ca_quake`, `cp_quake`, `_statics`, the sheet's section 6 |
| IS 1893 (Part 1) | alpha_v two-thirds of alpha_h where it is not entered; the safe bearing pressure increased in the earthquake by the percentage entered (interpretations 201, 202) | `quake_alpha_v`, `bearing_of` |
| the base's search | the least thickness at the least stable width, then down in 50 mm steps, the base widened as it thins up to a quarter, a toe in order of the most even pressure; the cheapest of these, the steel at a ratio of rates entered (interpretation 205) | `search`, `thinner`, `passing_toe`, `complete`, `take_off`, `wall_cost` |
| Rankine's theory, Bell's form | a layered or cohesive soil, level (under a slope since engine 1.8.0, interpretation 212): each layer's K_a on the vertical effective stress, less 2 c' sqrt(K_a); nought above the tension crack and not less than an equivalent fluid's 5 kN/m3 in a cohesive layer; the surcharge's share, the thrust with it less that without; the deepest layer the soil in front and under the base, without its cohesion (interpretation 204) | `soils`, `earth`, `active_at`, `tension_crack`, `pressure_points`, `soil_weight`, `founding_soil` |
| Cl. 20.1, 20.2, Table 18 | the earthquake: overturning at 1.2 on the earth's static moment and 1.4 on the surcharge's and the earthquake's; sliding at 1.4 on all the forces; the members at 1.5 with the increments and the stem's inertia (interpretations 202, 203) | checks `overturning_eq`, `sliding_eq`, `middle_third_eq`, `bearing_eq`; `_stem_quake`, `heel_toe` |

### Retaining wall engine: interpretations

166. **One metre of wall; the cover.**
    * The wall is designed for one metre of its length: the stem as a slab spanning up from the base, the heel and the toe as slabs spanning out from the stem's faces. The panel's length, between contraction joints, sets only the schedule and the take-off.
    * The clear cover, unless entered, is the greater of 50 mm and Table 16 on every face. Cl. 26.4.2.2 asks 50 mm of a footing; the stem's earth face and the base are in contact with the earth, and one cover keeps the front face's bars in line with the base's.
167. **Earth pressure.**
    * Rankine's active pressure acts on a vertical plane, parallel to the backfill's surface: K_a = cos beta (cos beta - sqrt(cos^2 beta - cos^2 phi)) / (cos beta + sqrt(cos^2 beta - cos^2 phi)), which for a level backfill is (1 - sin phi) / (1 + sin phi). The slope must be less than phi.
    * A uniform surcharge q on the backfill is an equivalent height of soil q / gamma. Its pressure K_a q is uniform with depth and, on a slope, parallel to it as well; q is per square metre on plan.
    * The stem takes the horizontal part of the pressure on its own back face, from its top, where the backfill meets it, down to the top of the base.
    * The stability takes the thrust on the vertical plane through the heel's end, H_v = H + heel tan beta high, from the backfill's surface to the underside of the base. The soil over the heel moves with the wall and adds to its weight. The thrusts' vertical parts, P sin beta, act down at the heel's end.
    * Rankine's theory counts no friction on the wall. The soil is cohesionless, of one unit weight above and below the ground in front, unless it is entered in layers or with cohesion (engine 1.4.0, interpretation 204). The backfill is drained, with no water pressure, unless a water table is entered (engine 1.2.0, interpretations 199 and 200).
168. **Overturning and sliding.**
    * Cl. 20.1 asks that 0.9 times the restoring moment of the dead loads be at least 1.2 times the overturning moment from the dead loads and 1.4 times that from the imposed loads. The earth's pressure is taken as from a dead load and the surcharge's as from an imposed load. The dead loads restoring are the concrete, the soil over the heel and the vertical part of the soil's thrust.
    * The surcharge's weight on the heel, and the vertical part of its thrust, are left out of the restoring moment and of the friction: the surcharge may lie beyond the heel while its pressure still reaches the wall.
    * Cl. 20.2 asks a factor of 1.4 against sliding, with only 0.9 times the dead loads. The resistance is the friction mu on 0.9 times the dead vertical loads; the thrust is the horizontal part of the soil's and the surcharge's.
    * With the default, friction alone, the passive pressure of the soil in front of the toe is not counted, since that soil may be dug away. Engine 1.1.0 can count it, on the base's front face or on a shear key, where the designer chooses (interpretations 193 to 195).
169. **The pressure under the base.**
    * The base is rigid and in full contact, the pressure V/B (1 +/- 6e/B). The resultant must lie within the middle third (no tension) and the largest pressure within the safe bearing pressure.
    * Two cases: with the surcharge's weight on the heel (the most load), and without it (the most eccentricity). The surcharge's pressure on the wall acts in both.
    * The soil over the toe is left out of the loads. That is on the safe side for overturning, sliding and the toe's bending. For the bearing pressure it is small, the safe bearing pressure being taken as net of the soil above the founding level.
    * The base's width is the least in 50 mm steps, toe and heel each at least 300 mm, that passes overturning, sliding and the pressure. At that width the toe is the one, among those that pass, with the least of the larger pressure. An entered toe and heel are checked as they are.
    * The founding depth, unless entered, is Rankine's least depth (q / gamma)((1 - sin phi) / (1 + sin phi))^2, rounded up to 50 mm, and not less than the base's thickness. An entered depth less than Rankine's fails check `founding`.
170. **The stem.**
    * A cantilever slab from the base, its earth face vertical and its front face battered. The factored moment and shear at its base are 1.5 times those of the pressure on its back. It is designed in bending by Annex G-1.1 and in shear with the factor k for slabs (Cl. 40.2.1.1) on its thickness at the base.
    * The thickness at the base is the least, in 50 mm steps from the top's, that passes at the base with one of the bars from 10 to 25 mm, the smallest that passes. The bars may not exceed an eighth of the thickness at the top (Cl. 26.5.2.2).
    * Every other bar on the earth face stops where the other half suffice. On the battered stem, with d varying, that point is found by bisection. The bars run beyond it by the larger of d and 12 phi (Cl. 26.2.3.1), and at least L_d A_s,req / A_s,prov from the base, rounded up to 50 mm.
    * The cut is raised in 50 mm steps until the shear there is within two-thirds of what the section carries with half the bars (Cl. 26.2.3.1(a)), and the half meets the least steel there. No bar stops when twice the spacing would exceed the largest spacing at the top, or when the cut would come within 300 mm of the top.
    * The horizontal bars are 0.12 percent of the mean thickness (0.15 for mild steel), half on each face, spaced within 5d or 450 mm on the thinnest section (Cl. 26.3.3(b)(2)).
    * The front face's vertical bars are half the least steel. IS 456 has no rule for them; they hold the horizontal bars and limit the cracking of the exposed face (practice).
    * The span-to-depth rules of Cl. 23.2.1 are not applied. The active pressure itself assumes the wall yields a little, and a cantilever stem's deflection is governed by its thickness for strength.
171. **The heel and the toe.**
    * The heel, at the stem's back face, carries down the soil over it with the slope's wedge, the surcharge in the first case, its own weight and the thrusts' vertical parts at its end. The pressure under it acts up. The net moment hogs and takes the top bars.
    * The toe, at the stem's front face, carries the pressure up and its own weight down, the soil over it left out. Its moment sags and takes the bottom bars.
    * Each is factored by 1.5 from the service loads and pressures of both cases, the larger taken. Where one case bends the heel or the toe the other way, the other face's bars, which run across the whole base, are designed for it as well and a warning says so.
    * The heel's load hangs from the stem, its support not in compression, so its shear is taken at the stem's face. The toe's one-way shear is at d from the face (Cl. 34.2.4.1(a)), as for a footing. tau_c is that of Table 19 without k; the base is at least 300 mm thick unless entered.
    * The base's thickness is the least in 50 mm steps from 300 mm at which the stem, the least base, its bars and the stem's anchorage all pass. Overturning, sliding and the pressure do not make it thicker; they make it wider.
172. **Development.**
    * The stem's bars stand in the base with a 90 degree bend at its bottom and a leg along it towards the toe. They are developed by the straight run down to the bend, D_b - c - (r + phi), the bend's 8 diameters (Cl. 26.2.2.1(b)) and the leg.
    * The leg is what remains of L_d A_s,req / A_s,prov, and at least 12 phi, in 50 mm steps. It is no longer than the toe and the stem allow, toe + t_b - 2c - (r + phi). The stopped bars have the same leg.
    * The base's top and bottom bars run from end to end, bent at both ends to the other face. Each develops its stress beyond the stem's face, into the heel (top) or the toe (bottom), by the straight run to its bend, the bend's 8 diameters and the leg D_b - 2c - (r + phi).
    * The bars along the wall are distribution bars and stop at the contraction joints.

### Retaining wall engine 1.1.0: the passive pressure in front and the shear key (STR-053)

193. **The passive pressure in front, against sliding.**
    * The designer chooses how sliding is resisted: friction alone (the default, as engine 1.0.0), friction and the passive pressure of the soil in front of the base, or friction and a shear key below the stem. The passive pressure counts only where the soil in front will never be dug away; the sheet and the drawing say so.
    * The pressure is Rankine's for level ground in front, K_p gamma z at the depth z below the ground in front, with K_p = (1 + sin phi) / (1 - sin phi). The ground in front is taken as level whatever the backfill's slope, and the soil is the backfill's, cohesionless, of one unit weight.
    * Without a key it acts on the base's front face, from D_f - D_b to D_f below the ground: P_p = K_p gamma D_b (2 D_f - D_b) / 2. The soil over the toe, pushed by the stem, is not counted: its weight is left out of the loads too (interpretation 169).
    * With a key it acts on the key's front face only, from D_f to D_f + a: P_p = K_p gamma a (2 D_f + a) / 2. The base's front face is not counted as well, and the friction is still on the whole base, as commonly taught; the failure surface of the soil below the toe, in front of the key, is not examined.
    * Cl. 20.2 counts only 0.9 times the dead loads against sliding. The passive thrust comes of the soil's weight, so it too counts at 0.9: R = mu 0.9 sum W_d + 0.9 P_p, at least 1.4 P_H.
    * The full passive pressure needs the wall to move further than the active pressure does. No further reduction is made beyond the 0.9; a designer who wants one can enter a shallower key or use friction alone.
    * The passive thrust is left out of overturning and of the pressure under the base, as is commonly done: it is a reaction that grows only as the wall begins to slide, and it acts at or just below the base's underside near the toe, where its moment is small. Its moment about the toe's lower edge is not examined.
194. **The shear key's size.**
    * The key lies below the stem, its front face in line with the stem's front face at the base, so that the stem's thrust passes straight down into it. It runs the length of the panel.
    * Its depth below the base, unless entered, is chosen with the base: the base's width is the least that passes with the deepest key the engine chooses, 600 mm, and the toe is chosen as before. At that width the depth is the least in 50 mm steps from 150 mm that makes the wall safe against sliding. Where friction alone is safe there, no key is provided and the sheet says so. A deeper key, up to 1000 mm, may be entered; a key entered is checked as it is.
    * The 600 mm limit is the engine's choice. Practice keeps keys shallow, and a deeper key lets the base narrow until the heel's shear makes it much thicker (the tall wall of note 35: 650 mm thick with a 600 mm key, 1250 mm with a 1000 mm key).
    * Its width is the least, in 50 mm steps from the stem's thickness at the base, at which its bars pass with the smallest bar of 10 to 25 mm.
    * The key's own weight is left out of the stability and of the pressure under the base. It is small, it bears on the soil below the base, and it would make the choice of the depth circular. Leaving it out is on the safe side for overturning and sliding.
195. **The shear key's design.**
    * The key is a cantilever slab, one metre of it, down from the base's underside. Its load is the full passive pressure on its front face, K_p gamma (D_f + y) at y below the root, without the 0.9 that the stability takes, factored by 1.5 (Table 18): M_u = 1.5 K_p gamma (D_f a^2/2 + a^3/3), V_u = 1.5 K_p gamma (D_f a + a^2/2).
    * Its front face is in tension. It is designed as the stem is: bending by Annex G-1.1, the least steel 0.12 percent (0.15 for mild steel) of its width, bars at most 3d or 300 mm apart and at most an eighth of its width, shear at the root without shear reinforcement against k tau_c (Cl. 40.2.1.1).
    * The bars are U-bars: a leg on each face, joined round the key's bottom, rising into the base between its bottom bars to below its top bars. The leg on the front face is developed straight, from the base's underside to below the top bars, D_b - c - phi_top. Its area is therefore also at least A_s L_d / (D_b - c - phi_top), so that the bars carry less stress and develop within that room. The smallest bar that passes at that area is taken.
    * The bars along the wall are 0.12 percent of the key's width (0.15 for mild steel), half on each face, at most 5d or 450 mm apart, at least two on each face.
    * The key is cast against the undisturbed soil of its trench. The take-off adds its concrete and the trench below the levelling course, which its concrete fills. The levelling course is less by the key's width.

### Retaining wall engine 1.2.0: a water table behind the wall (STR-054)

199. **The water table and the pressures.**
    * The designer chooses a drained backfill (the default, as engine 1.1.0) or a water table behind the wall, for a site where the ground water is high or the drainage may fail. The table is level, h_w below the top of the backfill at the wall; 0 puts the water at the top. Water flowing through the soil is not considered: the pressures are hydrostatic.
    * Below the table the soil is saturated, of unit weight gamma_sat, entered (20 kN/m3 by default, and not less than the soil's gamma above the table). Its pressure is Rankine's on the effective stress: sigma'_v = gamma z above the table and gamma z_w + gamma' (z - z_w) below, with gamma' = gamma_sat - gamma_w and gamma_w = 9.81 kN/m3 (IS 875 (Part 1), as commonly published). The coefficient K_a is the same, the soil's angle of friction being taken as unchanged when wet.
    * The water's own pressure, gamma_w (z - z_w), is added in full, horizontal, on the stem's back face and on the vertical plane through the heel's end. On a sloping backfill, z is measured on each plane from the backfill's surface there, and the table stays level, so it lies deeper below the surface at the heel's plane by the rise over the heel.
    * The soil over the heel weighs gamma above the table and gamma_sat below it. With the uplift taken apart (interpretation 200), total weights are used throughout and the concrete keeps its full weight.
    * In the stem, the heel and the toe, the water's pressure and the uplift are factored by 1.5, like the earth's (Table 18). In overturning, the water's moment is taken with the earth's at 1.2 (Cl. 20.1, interpretation 168). In sliding, the water's thrust adds to the horizontal thrust P_H.
200. **The water in front, the uplift and the passive pressure.**
    * In front of the wall the water stands at the same level, but not above the ground there: where the table behind is higher, the water in front is taken at the ground. The head over the base's underside is h_u = H - h_w at the heel's end, and h_f = min(h_u, D_f) at the toe's end, neither less than nought.
    * The uplift under the base varies linearly from gamma_w h_f at the toe's end to gamma_w h_u at the heel's: U = gamma_w (h_f + h_u) B / 2, at B (h_f + 2 h_u) / (3 (h_f + h_u)) from the toe. Where the levels are equal it is uniform. Under a shear key the base's underside is taken as flat; the longer path round the key is not counted.
    * The uplift is an overturning action, its moment about the toe taken at 1.2 with the earth's. It reduces the normal force on the base, so the friction is mu (0.9 sum W_d - U), not less than nought. The pressure under the base is the contact pressure, V = sum W - U, checked against the safe bearing pressure. Where the uplift is more than the weight in either case, the engine stops.
    * The water's pressure in front of the toe is left out, as the soil over the toe is (interpretation 169). Where the levels are equal this leaves a net horizontal thrust of gamma_w h_u^2 / 2 that a hydrostatic balance would cancel; it is small, and on the safe side.
    * The passive pressure in front (interpretation 193) and the key's load (interpretation 195) are on the effective stress of the soil in front, gamma' below the water there. The water's pressure in front is not counted with them.
    * In the heel, the uplift under it acts up with the pressure; in the toe, the uplift under it bends it up with the pressure. The base's thickness and width are searched as before with these loads, and the founding depth by Rankine's formula on gamma, unchanged.

### Retaining wall engine 1.3.0: the earthquake (STR-061)

201. **The earthquake's pressures.**
    * The designer chooses no earthquake (the default, as engine 1.2.0) or the seismic case, entering the horizontal seismic coefficient alpha_h for the site and the wall (from IS 1893 (Part 1)'s zone, importance and response factors, as the designer finds them; the engine does not derive it). The vertical coefficient alpha_v is entered, or blank for two-thirds of alpha_h (IS 1893 (Part 1), as commonly published). The method is the pseudo-static one of IS 1893 (Part 3), as commonly published: Mononobe and Okabe's active pressure, the horizontal acceleration towards the front.
    * Both senses of the vertical acceleration are checked: one case with gravity times (1 + alpha_v), one with (1 - alpha_v). In each the seismic inclination is lambda = atan(alpha_h / (1 +- alpha_v)).
    * C_a is on the vertical plane through the heel's end, as the static thrust is, with the wall's friction delta = beta, so the thrust is inclined at the backfill's slope as Rankine's is: C_a = (1 +- alpha_v) cos^2(phi - lambda) / (cos lambda cos(beta + lambda) (1 + sqrt(sin(phi + beta) sin(phi - beta - lambda) / (cos beta cos(beta + lambda))))^2). With alpha_h = alpha_v = 0 it is Rankine's K_a. The hand check finds the same C_a by the trial wedge, maximising the thrust over the failure plane.
    * The total thrust C_a gamma H_v^2 / 2 is split into the static part, at H_v/3, and the dynamic increment dP_s = (C_a - K_a) gamma H_v^2 / 2, at H_v/2 (IS 1893 (Part 3) as commonly published). The surcharge's thrust is C_a q H_v, its static part at H_v/2 and its increment (C_a - K_a) q H_v at 2 H_v/3, rather than the published 0.66 H_v, which is slightly lower; 2/3 is a little on the safe side. Both increments are inclined at beta, like the static thrusts, and their vertical parts act at the heel's end. Of the two cases, each is checked with its own C_a.
    * The passive pressure in front of the base or the key (interpretation 193) is taken by Mononobe and Okabe's passive form for level ground and no friction: C_p = (1 +- alpha_v) cos^2(phi - lambda) / (cos^2 lambda (1 - sqrt(sin phi sin(phi - lambda) / cos lambda))^2), each case on its own. With alpha_h = alpha_v = 0 it is Rankine's K_p; the horizontal acceleration lowers it, and (1 + alpha_v) can raise it a little above K_p (interpretation 203).
    * Engine 1.3.0 designed the earthquake for a drained backfill only and refused it with a water table; since engine 1.7.0 the two are designed together by interpretation 211. beta + lambda must be less than phi in both cases, or the active wedge has no solution; the input is refused otherwise.
202. **The checks in the earthquake.**
    * The inertia is alpha_h times the weight of the stem, its taper, the base and the soil over the heel (with its sloping wedge), horizontal, at each one's centroid. The key's weight and the surcharge carry none; the surcharge is a load in the earth's thrust, not a mass on the wall. In each case every weight is multiplied by (1 +- alpha_v).
    * Overturning (Cl. 20.1, interpretation 168): 1.2 times the earth's static moment, and 1.4 times the surcharge's moment and the earthquake's (the increments and the inertia), against 0.9 times the restoring moment of that case.
    * Sliding (Cl. 20.2): the factor of 1.4 on all the forces, the full dynamic thrust and the full inertia together, with mu times 0.9 times that case's weights, and 0.9 times the passive thrust on C_p. That is the literal and conservative reading; codes elsewhere allow lower factors for the earthquake, or combine the thrust and the inertia at less than their sum.
    * The resultant must lie within the middle third in every case of the earthquake, as in the static, and the contact pressure is within the safe bearing pressure increased by the percentage entered, nought by default (IS 1893 (Part 1) tabulates the increase by soil type and foundation, as commonly published; the designer enters it).
    * The base is searched as before, the least width that passes every case, static and seismic, with the toe giving the most even pressure, each case's largest pressure scaled to its allowable. The key's least depth is that which every case needs, each on its own coefficient.
203. **The members in the earthquake.**
    * The members are designed at the factor of 1.5 (Table 18, the dead load with the earthquake), on the larger of the static and the seismic actions.
    * In the stem, dK = C_a - K_a is the larger of the two cases'. The soil's increment dK gamma h^2 / 2 cos beta is spread uniformly over the stem's height, putting its resultant at h/2; the surcharge's dK q h cos beta as a triangle from 2 dK q cos beta at the top to nought at the base, putting it at 2h/3 above the base. The stem's own inertia, alpha_h gamma_c t(z), acts along its height. In closed form, z below the top: M = dK cos beta (gamma h z^2 / 4 + q (z^2 - z^3 / (3h))) + alpha_h gamma_c (t_t z^2 / 2 + (t_b - t_t) z^3 / (6h)), and V its derivative. The curtailment and the chart use the same.
    * The heel and the toe are designed for all six cases: the static two and two in each sense of the earthquake, each with its pressure under the base, the soil and the base's own weight times (1 +- alpha_v). The heel's and the toe's inertia, horizontal, is not taken in their bending.
    * The key is loaded as in interpretation 195 by the full passive pressure on its front face, on the largest of K_p and the two cases' C_p. With gravity times (1 + alpha_v), C_p can be a little above K_p (3.022 against 3 at phi 30 degrees, alpha_h 0.1 and alpha_v 0.0667), because the larger vertical stress outweighs the inclination. The key's inertia is not taken.

### Retaining wall engine 1.4.0: layered or cohesive soils (STR-062)

204. **Layers and cohesion.**
    * The soil may be one soil (as engine 1.3.0) or two or three level layers from the top of the backfill at the wall, each with its unit weight, angle of internal friction, effective cohesion c' and, with a water table, saturated unit weight. The top layer's are the existing fields. The deepest layer goes on below the base; the others must end at or above the ground in front, so that the deepest is the soil in front of the wall and under its base. A single soil may have cohesion.
    * With layers or cohesion the backfill had to be level, and the earthquake was not designed for. Since engine 1.8.0 (interpretation 212) the layers run parallel to a sloping backfill and a cohesive soil takes Rankine's pressure for a slope, and layers of cohesionless soil are designed in the earthquake; since engine 1.11.0 a cohesive soil in the earthquake too (interpretation 241).
    * At a depth y below the top of the backfill, in a layer with K_a = (1 - sin phi) / (1 + sin phi), the active pressure is Rankine's with Bell's term for cohesion: K_a (sigma'_v + q) - 2 c' sqrt(K_a), where sigma'_v sums each layer above with its gamma above the water table and gamma' = gamma_sat - gamma_w below it. It is not less than nought: above the tension crack the soil is taken to stand without pressing on the wall, and the crack is taken dry (the backfill drained, or the water table below it). In a layer with cohesion it is also not less than an equivalent fluid's 5 y kN/m2, a floor from practice so that the design does not rest on a cohesion that softening, swelling or a wet season can lose. The pressure jumps at each boundary, where K_a and c' change.
    * Each layer's pressure is linear in y between the boundaries and the water table, but for the crossings with nought and with the floor; the engine finds each crossing in closed form and integrates the trapezoids exactly, on the stem (from its top) and on the vertical plane through the heel's end. The surcharge's share of the thrust, and of its moment, is the thrust with the surcharge less that without, so that the factor of 1.4 in overturning (interpretation 168) falls on what the surcharge adds; with cohesion that is less than K_a q H, and with the floor governing it can be nought. Without cohesion it is K_a q over each layer, as before.
    * The soil over the heel weighs each layer's gamma, and gamma_sat below the water table.
    * The soil in front and under the base is the deepest layer: Rankine's least depth of the base and the passive pressure in front of the base or the key (interpretation 193) use its gamma and phi, and leave its cohesion out, on the safe side: the soil in front is shallow and is the first to dry, crack or be disturbed. The friction under the base is the coefficient entered.
    * The sheet lists each layer and its K_a, the tension crack's depth where the top layer is cohesive, and the pressure on the heel's plane at each boundary, the water table and each crossing; the drawing draws the boundaries and writes each layer's properties.

### Retaining wall engine 1.5.0: a thinner, wider base (STR-060)

205. **The base's search.**
    * The search first finds, as before, the least base thickness, from 300 mm in 50 mm steps, at which the stem, the base at the least width that keeps the wall stable (with the toe of the most even pressure) and its bars all pass. Where that width is set by overturning or the pressure under the base rather than by sliding (a high coefficient of friction, a key, a tall wall or the earthquake), the toe of the most even pressure is long, its bending and shear set the thickness, and the base came out far thicker than practice: 950 mm for a wall retaining 6 m with mu 0.7, 1250 mm for 7 m with mu 0.8, 1450 mm for 8 m with a key.
    * From that wall (the first), the search walks down in 50 mm steps, the base widened as it thins: at each thickness, from the width found at the thickness above (the first's at first) in 50 mm steps up to a quarter wider than the first, the first width at which a toe, tried in order of the most even pressure among those that keep the wall stable, gives a wall whose bars all pass (the key designed at it as before). The walk stops at the first thickness with none, or at 300 mm.
    * Of the first wall and those of the walk, it takes the one that costs least, a panel's cost counted in cubic metres of concrete: its concrete plus its steel in tonnes times a ratio entered, the cubic metres of concrete (placed, with its formwork) that cost as much as a tonne of steel (fixed). At a tie it keeps the thicker. The default ratio, 10, is a round figure from market prices, not a schedule's rates; the designer enters the ratio of their own. With 0 it takes the least concrete.
    * Steel and concrete are the panel's take-off (the schedule's steel and the stem's, base's and key's concrete), as reported.
    * The walk never narrows the base, since a thinner base is lighter and its bars want a more even pressure; the quarter bounds how far it widens, beyond which the heel's bars cost more than the thickness saves (note 35), and the search's time.
    * A base entered (its thickness, or its toe and heel) is designed as it is. The sheet gives the first wall, its steel and concrete, and the two costs; the data carries them.

### Retaining wall engine 1.6.0: the counterfort wall (STR-052)

A wall with counterforts behind the stem (`wall` = "counterfort", `retaining_wall_counterfort.py`). The earth pressure, the stability, the pressure under the base, the toe and the shear key are the cantilever wall's; the stem and the heel span along the wall between the counterforts, and each counterfort is a T-beam cantilevered from the base. IS 456 has no clause for the wall; the members are designed by its rules for continuous slabs and flanged beams, as the textbooks in Indian use do. The code text was not read (D53); the clauses are taken as commonly published.

| Clause | Subject | Where |
|---|---|---|
| Cl. 22.5.1, Table 12, Table 13 | the stem's bands and the heel as slabs continuous over the counterforts: the moments over them and at mid-span, the shear at them (interpretations 208, 209) | `band_actions`, `heel_actions`; the sheet's sections 6 and 7 |
| Cl. 24.5 | the stem's bottom within half a spacing of the base carried by the base, by the 45-degree lines of a slab on three sides (interpretation 208) | `vertical_actions`, `CANTILEVER_SPAN` |
| Annex G-1.1(b), (c), Cl. 26.5.2.1, 26.5.2.2, 26.3.3(b) | the stem's and the heel's steel, half the least for slabs on each face; bar sizes and spacing | checks `mulim_band*`, `as_back*`, `as_front*`, `as_vertical`, `as_heel_*`, `spacing_*`, `bar_size_*` |
| Cl. 40.2.1.1, Table 19 | the stem's and the heel's shear without shear reinforcement, with the factor k for slabs | checks `shear_band*`, `shear_vertical`, `shear_heel` |
| Cl. 23.1.2(a), Annex G-2.2 | the counterfort a T-beam, the stem its flange, l_0 its height (interpretation 210) | `rib_trial`, check `mulim_counterfort` |
| Cl. 26.5.1.1(a), (b), Cl. 26.3.2 | the counterfort's least and greatest steel; its bars in one layer | checks `as_counterfort`, `as_max_counterfort`, `fit_counterfort` |
| Cl. 40.1.1, 40.2.3, Table 20, Cl. 40.4(a), 26.5.1.6 | the shear of a member of varying depth, V_u - (M_u / d) tan theta; within tau_c,max; the shear reinforcement and its least (interpretation 210) | `net_shear`; check `shear_max_counterfort`; the ties |
| Cl. 26.5.1.5 | the ties' spacing, 0.75 d and 300 mm | `tie_spacing`; checks `ties_horizontal`, `ties_spacing`, `ties_vertical` |
| Cl. 26.2.1, 26.2.2.1(b) | the counterfort's bars developed in the base; the stem's and the heel's bars run on to the panel's ends | checks `anchorage_counterfort`, `anchorage_end_stem`, `anchorage_end_heel` |

207. **The counterfort wall's panel and stability.**
    * **The panel.** The counterforts stand at even centres s in each panel of length L, the panel's ends a beyond the end ones: the fewest at the greatest spacing entered or less, n = ceil(L / s_max - 2/sqrt 6 + 1), at least two, s = L / (n - 1 + 2/sqrt 6) in 10 mm steps down, a = (L - (n - 1) s) / 2. With a = s / sqrt 6 the overhang's moment w a^2 / 2 equals an interior support's w s^2 / 12, so every span of the stem and the heel is designed as an interior one (Table 12) and the end spans need nothing more; the spacing rounded down leaves a a little more, and the larger moment is taken. The panel must hold two counterforts: L at least 2500 mm.
    * **The stem** is of uniform thickness (its thickness at the base blank or equal to the top's): a counterfort wall's stem spans along the wall, so a batter saves little and the counterfort's depth would vary on two faces.
    * **The stability** is the cantilever wall's (Cl. 20, interpretations 167 and 168), per metre run, with the counterforts' concrete in place of the soil they displace: each a triangle of the heel by the stem's height, bw / s of it per metre, at (gamma_c - gamma_s) where gamma_s is the soil's mean weight over the heel (its weight over the heel divided by the heel's area), acting at its centroid, a third of the heel from the stem's back. The base's search is the cantilever wall's (interpretation 205), each trial wall's stem, heel and counterforts designed as below; the base is sized with the counterforts' thickness entered.
    * **The static case only** in engine 1.6.0: the earthquake was refused for a counterfort wall. Since engine 1.10.0 it is designed by interpretation 239.

208. **The stem between the counterforts.**
    * The stem is a slab spanning along the wall, continuous over the counterforts. Its height is taken in three equal bands, each designed for the pressure where its moment is greatest (the band's foot in a single soil) as a uniform load on the spans, by Table 12 for three or more nearly equal spans: over the counterforts -1/12 of the dead load's and -1/9 of the imposed load's w s^2, at mid-span 1/16 and 1/12, the earth's and the water's pressure taken as dead load and the surcharge's as imposed (as interpretation 168 does for overturning). The shear at the counterforts takes 0.6 w s, the largest of Table 13 at an interior support for either load, at the support's centre line without the enhancement near a support, on the safe side.
    * Each band's horizontal bars, outermost on both faces, are the smallest bar that passes at the widest spacing that does; the earth face carries the support moment and the front face the span moment, each at least half the least steel for slabs (Cl. 26.5.2.1), the two faces together the whole of it.
    * **The bottom of the stem.** Near the base the stem spans to the base rather than along the wall: within half a spacing of it, by the 45-degree lines that divide the load of a slab supported on three sides (Cl. 24.5), it is taken as a cantilever from the base, the pressure on that height, with vertical bars on the earth face (the smallest that pass, inside the bottom band's bars), developed into the base with a bend and a leg towards the toe (interpretation 172), at least half the least steel for slabs. They run the stem's full height, the vertical bars of the earth face; the front face's are half the least steel (interpretation 170).
    * The stem's thickness is the least in 50 mm steps from that entered at which every band, the bottom's cantilever and their bars pass; a thickness entered is designed as it is.

209. **The heel between the counterforts.**
    * The heel is a slab spanning along the wall between the counterforts, its other edges joined to the stem and free at the heel's end. Its load on a strip across the wall varies across the heel: down, the soil's, the surcharge's and its own weight and, where the backfill slopes, the vertical component of the thrust on the heel's plane spread evenly across the heel; up, the pressure under the base and the uplift. At each point both cases are taken (with and without the surcharge, as interpretation 169), and the strip with the greatest net load down, and the greatest up, are designed: the load down by its moment over the counterforts with tension at the top, by -1/12 w s^2 (the dead load's coefficients of Table 12, the soil's weight governing), and at mid-span by 1/16 w s^2 with tension at the bottom, and the load up in reverse.
    * The bars along the wall lie inside those across, at the top and the bottom, over the full width of the base, at least half the least steel for slabs each face. The shear at the counterforts is 0.6 w s on the bars in tension there, without shear reinforcement.
    * The bars across the base carry the toe's cantilever (the bottom bars) and at least the least steel (the top bars); the heel does not cantilever from the stem, so its moment across is not designed.

210. **The counterforts.**
    * Each counterfort is a T-beam cantilevered from the base, carrying the pressure on a spacing of the stem over its height: M_u = gamma_f s M(h) and V_u = gamma_f s V(h) at the base, from the stem's own moment and shear per metre. The stem is its flange, b_f by Cl. 23.1.2(a) with l_0 the height, not more than a spacing. The depth D is square to the sloping back edge at the base: (t + heel) cos theta, tan theta = heel / h; d = D - c - link - phi/2.
    * Its bars, in one layer along the back edge, are the smallest size whose count fits; at least 0.85 b_w d / f_y and at most 4 percent of b_w D (Cl. 26.5.1.1). They are bent down at the heel's end to the bottom and run along it towards the toe, at least 12 phi in 50 mm steps, developed for the stress they carry at the base (as interpretation 172).
    * **Shear.** The depth grows with the moment, so the inclined compression carries a share of the shear: V_u,net = V_u - (M_u / d) tan theta (Cl. 40.1.1), not less than nought, within tau_c,max (Table 20). The shear reinforcement for V_u,net beyond tau_c b_w d, not less than 0.4 b_w / (0.87 f_y) (Cl. 26.5.1.6), is provided by the horizontal ties.
    * **Horizontal ties** tie the stem to the counterfort: two-legged, per metre of height in each band, for the stem's reaction on the counterfort, gamma_f p s at the band's greatest pressure p, at 0.87 f_y, plus the shear reinforcement; the smallest size whose spacing is practical (100 mm or more) in every band, within 0.75 d at the band's foot and 300 mm. **Vertical ties** hold the heel to the counterfort: per metre of heel, for the heel's greatest net load down over a spacing, not less than the least shear reinforcement, within 300 mm. The ties' area for the reaction is practice in the textbooks, not a clause.
    * The counterfort's thickness is the least in 50 mm steps from that entered, up to 1000 mm, at which its bars fit in one layer, its shear passes and its ties are practical.

### Retaining wall engine 1.7.0: the earthquake with a water table (STR-063)

The earthquake (interpretations 201 to 203) with a water table behind the wall (interpretations 199, 200). No new clause is taken: the treatment is IS 1893 (Part 3)'s pseudo-static method, as commonly published, with the submerged soil's weight and mass told apart, the reading the textbooks give for a soil whose pores are fine enough to carry their water with them.

| Clause | Subject | Where |
|---|---|---|
| IS 1893 (Part 3), as commonly published | Mononobe and Okabe's C_a' and C_p' below the water table, at the submerged soil's inclination lambda' (interpretation 211) | `quake_lambda_wet`, `ca_wet`, `cp_wet`; the sheet's section on the earthquake |
| IS 1893 (Part 3), as commonly published | the thrust on the heel's plane above and below the water table, its increments at H_v/2 and 2 H_v/3 as before; the soil's inertia on its saturated weight | `_statics`, `soil_over_heel` |
| Cl. 20.1, 20.2 | the water's pressure and the uplift in the earthquake's cases, as in the static (interpretation 200) | `stability`; checks `overturning_eq`, `sliding_eq` |

211. **The earthquake with a water table.**
    * **The restrained water.** Below the water table the soil's water is taken to move with its grains, as in a soil of low permeability: the wedge's weight in the force polygon is its buoyant one, (1 +- alpha_v) gamma' A, while its horizontal inertia is that of its whole saturated mass, alpha_h gamma_sat A. The seismic inclination there is therefore lambda' = atan(gamma_sat / gamma' x alpha_h / (1 +- alpha_v)), about twice the dry one, and C_a' is Mononobe and Okabe's form with lambda' in place of lambda (the (1 +- alpha_v) factor kept), on the effective vertical stress. Above the water table C_a is the dry one. The hand check finds C_a' by the trial wedge with the two weights told apart, and C_p' likewise.
    * **The thrust on the heel's plane**, from the backfill's surface there down to the base's underside: the soil's C_a times the effective vertical stress integrated above the water table plus C_a' times it below, and the surcharge's q (C_a h_dry + C_a' h_wet). Their increments over the static thrusts on K_a act at H_v/2 and 2 H_v/3 as in interpretation 201, inclined at beta. Below the water the wall's friction is kept at delta = beta, as above.
    * **The water.** The water's pressure on the heel's plane and the uplift under the base are hydrostatic in the earthquake's cases, as in the static (interpretation 200): restrained in the pores, the water adds no hydrodynamic pressure of its own (Westergaard's applies only to free water, which a backfill does not hold), and its pressure is not scaled by (1 +- alpha_v), the vertical acceleration of a fluid at rest being left out as the uplift's is. A free-draining backfill below the water table (a coarse gravel), whose water stays behind as the grains move, would carry less soil inertia but a hydrodynamic pressure of 7/12 alpha_h gamma_w H_w^2 in addition; that case is not designed.
    * **The inertia** of the soil over the heel is alpha_h times its saturated weight below the water table and its moist weight above, at the centroid weighted by the two; the wall's own inertia is as before.
    * **The stem.** Each case's increments on the stem, the soil's (C - K_a) times the effective vertical stress and the surcharge's (C - K_a) q integrated over its height, C being C_a above the water table and C_a' below, each not less than nought, are spread as interpretation 203 does: the soil's uniformly, the surcharge's as a triangle from the top. Of the two cases, the larger moment and the larger shear at each level.
    * **The passive pressure** in front of the base or on a key is on C_p above the water in front and C_p' below it, each case on its own. The key is loaded by the largest of K_p, C_p and C_p' of the two cases.
    * **The limit.** beta + lambda' must be less than phi in both cases below the water table, or the submerged wedge has no solution; that is stricter than beta + lambda < phi, and the input is refused otherwise. Layers of cohesionless soil are designed in the earthquake since engine 1.8.0 (interpretation 212), a counterfort wall since engine 1.10.0 (interpretation 239), and a cohesive soil since engine 1.11.0 (interpretation 241).
    * A loose saturated sand can liquefy in the earthquake; the engine does not check for it, and the designer must establish that the backfill and the soil under the base do not.

### Retaining wall engine 1.8.0: layers and cohesion under a slope, and the earthquake with layers (STR-064)

The layered or cohesive soil of interpretation 204 under a sloping backfill, and layers of cohesionless soil in the earthquake (interpretations 201, 211). No new clause of IS 456 is taken. The pressure of a cohesive soil under a slope is Rankine's theory extended to cohesion, as commonly published (Mazindrani and Ganjali); the earthquake's is IS 1893 (Part 3)'s pseudo-static method, as commonly published, applied layer by layer.

| Clause | Subject | Where |
|---|---|---|
| Rankine's theory for a sloping backfill, with cohesion (Mazindrani and Ganjali, as commonly published) | a cohesive layer's active pressure on a vertical plane under a slope, parallel to the slope; the tension crack; the least pressure on the inclined pressure | `active_sloping`, `curved`, `floor_parts`, `curved_integrals`, `earth`, `active_at`, `pressure_points`, `tension_crack` |
| Rankine's theory for a sloping backfill | each cohesionless layer's K_a for the slope on the vertical stress there | `ka_rankine`, `earth`, `layer_increments` |
| Statics | the soil over the heel by columns, its layers parallel to the slope and the water table level; the counterfort's heel by the same columns | `column`, `soil_columns`, `_statics`; `retaining_wall_counterfort.heel_loads` |
| IS 1893 (Part 3), as commonly published | each layer's C_a and C_a' on its own phi and gamma_sat; the increments; the stem's; the limits per layer; C_p of the deepest layer | `quake_coefficients`, `ca_wet`, `cp_dry`, `cp_wet`, `layer_increments`, `stem_increments`, `quake_dk`; the validator; the sheet's section on the earthquake |

212. **Layers and cohesion under a slope, and the earthquake with layers.**
    * **Layers parallel to the slope.** Under a backfill sloping at beta, each layer's top is entered as its depth below the surface, measured on a vertical, and is taken at that depth below the surface at every vertical: the boundaries run parallel to the slope, as in Rankine's infinite slope. On the heel's plane, whose surface is the backfill's rise above the top at the wall, the layers are therefore at the depths entered below that surface. The water table stays level: it lies z_w below the top at the wall and z_w plus the rise below the surface on the heel's plane. The vertical effective stress at a depth y sums each layer above with gamma above the water table and gamma' below it. A level backfill gives engine 1.7.0's results to the last value.
    * **A cohesionless layer** under the slope takes Rankine's K_a for the slope, cos beta (cos beta - sqrt(cos^2 beta - cos^2 phi)) / (cos beta + sqrt(cos^2 beta - cos^2 phi)), on its vertical stress plus the surcharge, as one soil does; the pressure is parallel to the slope.
    * **A cohesive layer** under the slope takes Rankine's pressure for a cohesive soil under a slope, as commonly published (Mazindrani and Ganjali): with s = sigma'_v + q, p = cos beta / cos^2 phi (2 s cos^2 beta + 2 c' cos phi sin phi - sqrt(4 s^2 cos^2 beta (cos^2 beta - cos^2 phi) + 4 c'^2 cos^2 phi + 8 c' s cos^2 beta sin phi cos phi)) - s cos beta, parallel to the slope. It is Mohr's construction: the active circle passes through the stress on a plane parallel to the slope, (s cos^2 beta, s cos beta sin beta), and touches the envelope c' + sigma tan phi; the stress on the vertical plane is its conjugate, on the same line through the origin at beta. It reduces to Bell's at beta = 0 and to Rankine's K_a s at c' = 0. It is nought where s = 2 c' / sqrt(K_a) with the level K_a, whatever beta, so the tension crack is as deep as under a level backfill. It is convex in s.
    * **The least pressure** in a cohesive layer, 5 y kN/m2 (interpretation 204), applies to the pressure parallel to the slope: the pressure is max(p, 5 y), y the depth below the surface at that plane. Its horizontal part is the pressure times cos beta and its vertical part times sin beta, as for one soil under a slope.
    * **Integration.** On each piece between the boundaries and the water table the vertical stress is linear in y, so p - 5 y is convex in y and exceeds nought outside at most two roots. Squaring p = 5 y gives a quadratic, whose roots are kept where the side without the root is not negative. Over the parts where p exceeds 5 y, the integrals of p and of p times its arm are taken in closed form, from the tabulated integrals of sqrt(A s^2 + B s + C) and s sqrt(A s^2 + B s + C); below them the floor's triangle. The sheet lists the pressure at the ends of each layer, at the water table, at the crossings and at seven points dividing each curved part in eight.
    * **The soil over the heel** is integrated by columns across the heel: at u from the stem's back face the column is h + u tan beta high, its layers at their depths below its own surface and the water table z_w + u tan beta below it. Its weight and its moments are polynomials in u between the points where a layer's boundary meets the base's top or the water table, so Simpson's rule between those points is exact. The soil's inertia in the earthquake acts at the centroid so found. A cohesive layer without slope, or one soil under a slope, is integrated as before.
    * **The stem** takes the horizontal part of the layers' pressure from the top of the backfill at the wall, at the depths entered.
    * **Counterforts** (interpretations 207 to 210): each band of the stem takes the horizontal part of the pressure; the heel's load on each strip takes the column at that point, its net load linear between the points where a boundary meets the base's top or the water table, which are added to those it is designed at; the counterforts displace the soil over the heel at its mean weight, the weight of the whole soil over the heel up to its sloping surface over that area.
    * **The earthquake with layers.** Each layer of cohesionless soil takes Mononobe and Okabe's C_a on its own phi (interpretation 201), and below the water table its own C_a' at lambda' = atan(gamma_sat / gamma' x alpha_h / (1 +- alpha_v)) with its own gamma_sat (interpretation 211), on its effective vertical stress; the surcharge likewise. The static thrust is each layer's on its own K_a. The increments, the earthquake's thrusts less the static, act at H_v/2 and 2 H_v/3 of the heel's plane, inclined at beta, as for one soil. The stem's increments, the sum over its layers of (C - K_a) times the effective stress and times q, each case's not less than nought, are spread as interpretation 203 does. The passive pressure in front and on a key takes C_p and C_p' of the deepest layer, its phi and gamma_sat. The stem's dK reported is the largest of the layers'.
    * **The limits.** beta must be less than every layer's phi. In the earthquake beta + lambda must be less than each layer's phi, and beta + lambda' less than the phi of each layer that reaches below the water table at the wall (lambda' with that layer's gamma_sat). The input is refused otherwise, naming the layer.
    * **A cohesive soil in the earthquake** was refused in engine 1.8.0: Mononobe and Okabe's form has no cohesion. Since engine 1.11.0 it is designed by interpretation 241.

### Retaining wall engine 1.10.0: the counterfort wall in the earthquake (STR-066)

The counterfort wall (interpretations 207 to 210) in the earthquake (interpretations 201 to 203, 211, 212). No new clause is taken: the stem's bands, its bottom and the heel are still Table 12's and Table 13's slabs and Cl. 24.5's cantilever, and the counterforts Cl. 23.1.2's T-beams, at the factor of Table 18 for the dead load with the earthquake, 1.5, which is the static one. The earthquake's pressures and inertia are IS 1893 (Part 3)'s pseudo-static method, as commonly published.

| Clause | Subject | Where |
|---|---|---|
| IS 1893 (Part 3), as commonly published; Cl. 22.5.1, Table 12, Table 13 | the stem's bands in each of the earthquake's cases: the soil's increment uniform over the height and the stem's inertia as dead load, the surcharge's a triangle as imposed (interpretation 239) | `increments`, `quake_pressure`, `pressures`, `band_actions`; the sheet's section 6 |
| Cl. 24.5 | the stem's bottom as a cantilever with the earthquake's pressure within half a spacing of the base | `vertical_actions` |
| Cl. 23.1.2(a), Annex G-2.2, Cl. 40.1.1 | the counterfort with the stem's earthquake moment and shear on a spacing, and its own inertia | `rib_inertia`, `rib_trial`; the sheet's section 8 |
| Cl. 22.5.1, Table 12 | the heel in the earthquake's four cases, the weights times (1 +- alpha_v) | `heel_cases`, `heel_loads` |
| Cl. 20.1, 20.2 | the counterforts' weight times (1 +- alpha_v) and their inertia in the stability | `_statics`; checks `overturning_eq`, `sliding_eq`, `middle_third_eq`, `bearing_eq` |

239. **The counterfort wall in the earthquake.**
    * **The stability** is the cantilever wall's in the earthquake (interpretation 202), with the counterforts as in interpretation 207: their weight, the concrete less the soil it displaces, times (1 +- alpha_v) in each case, and their inertia, alpha_h times that weight, horizontal, at the centroid of their triangle, a third of the stem's height above the base's top. Their inertia is on the net weight, as the soil they displace is already counted in the soil over the heel's inertia; the concrete's own mass less that soil's is what the counterforts add.
    * **The stem's bands.** Each of the earthquake's cases is taken on its own, as interpretation 203 spreads its increments over the stem: the soil's increment cos beta dP_s uniformly over the stem's height, cos beta dP_s / h at every level, and the stem's own inertia alpha_h gamma_c t, are added to the earth's and the water's pressure as dead load; the surcharge's increment as a triangle from 2 cos beta dP_q / h at the top to nought at the base is added to the surcharge's as imposed load. Each band is designed for the pressure where its support moment is greatest in any case, the static or either of the earthquake's, by Table 12's coefficients for dead and imposed loads (-1/12 and -1/9 over the counterforts, 1/16 and 1/12 at mid-span) and Table 13's 0.6 w s for the shear; the sheet names the case that governs. dP_s and dP_q are those of interpretation 203 and, below a water table or with layers, of interpretations 211 and 212: (C - K_a) on the effective stress and on q, integrated over the stem's height, not less than nought.
    * **The stem's bottom**, a cantilever from the base within half a spacing a_v of it (interpretation 208): the static moment and shear there, plus the earthquake's at the base of that cantilever, p_e a_v^2 / 2 + 2 cos beta dP_q a_v^3 / (3 h^2) and p_e a_v + cos beta dP_q a_v^2 / h^2, with p_e = cos beta dP_s / h + alpha_h gamma_c t, the larger case's each.
    * **The counterforts** carry the stem's moment and shear at the base on a spacing in the earthquake as in the static (interpretation 210), with the increments at h/2 and 2h/3 and the stem's inertia, the larger case's (interpretation 203), and their own inertia: F_e = alpha_h gamma_c b_w x heel x h / 2 at h/3 above the base, on the whole concrete, the soil beside it moving with the stem it bears on. M_u = gamma_f (s M(h) + F_e h / 3) and V_u = gamma_f (s V(h) + F_e); the shear's reduction for the varying depth, the ties and the bars as before. The horizontal ties take the band's greatest pressure in any case.
    * **The heel** is designed for all six cases (as interpretation 203 does the cantilever wall's): the static two and two in each sense of the earthquake, each with its own pressure under the base and uplift, the soil's, the surcharge's (in the first case of each) and the heel's own weight times (1 +- alpha_v), and the vertical part of that case's thrust on the heel's plane spread across the heel. The heel's inertia, horizontal, is not taken in its bending. The toe likewise.
    * **The base's size.** The base is sized with the counterforts' thickness entered (interpretation 207); where the counterforts the members need are thicker and the wall is not stable with them (their inertia, in the earthquake, outweighing their weight), the base is sized again with their thickness, and so on until it is stable or the thickness repeats. A wall that is still not stable goes on to the next thickness of the base as before.
    * gamma_f is 1.5 for the members, Table 18's factor for the dead load with the earthquake, the same as the static (interpretation 203). The stem's thickness is uniform, as interpretation 207 requires; a stem too thin for the earthquake's pressure is thickened by the search as before.
    * **Limits.** A cohesive soil in the earthquake was refused in engine 1.10.0; since engine 1.11.0 it is designed (interpretation 241), the bands and the counterforts taking its increments as above. At large heights the counterforts need more than 1 m of thickness at the spacing entered and the search stops, saying so: a smaller spacing is then needed.

### Retaining wall engine 1.11.0: a cohesive soil in the earthquake (STR-067)

A cohesive soil, one or in layers, level or under a slope, drained or with a water table, cantilever or counterfort, in the earthquake (interpretations 201 to 203, 211, 212, 239). No new clause is taken: the earthquake's pressure is IS 1893 (Part 3)'s pseudo-static method, as commonly published, and the static pressure with cohesion is interpretation 204's (Rankine and Bell) and 212's (Mazindrani and Ganjali). The code text was not read (D53).

| Clause | Subject | Where |
|---|---|---|
| IS 1893 (Part 3), as commonly published; Rankine and Bell, Mazindrani and Ganjali, as commonly published | a cohesive layer's pressure in each of the earthquake's cases: the static raised by (C - K_a)(sigma'_v + q), held to nought above its own tension crack and to the least pressure raised in the ratio C / K_a (interpretation 241) | `quake_raise`, `earth`, `floor_parts`, `curved_integrals`, `tension_crack`; the sheet's section on the earthquake |
| IS 1893 (Part 3), as commonly published | the thrusts on the heel's plane and their increments at H_v/2 and 2 H_v/3; the stem's increments; the counterfort wall's through the same | `layer_increments`, `stem_increments`, `_statics`; `retaining_wall_counterfort.increments` |

241. **A cohesive soil in the earthquake.**
    * **The basis.** In a trial wedge behind a vertical plane H high, the backfill rising at beta and the thrust inclined at delta = beta, the failure plane at rho to the horizontal and L = H cos beta / sin(rho - beta) long, P = {W [(1 +- alpha_v) sin(rho - phi) + alpha_h cos(rho - phi)] - c' L cos phi} / cos(rho - phi - beta). The cohesion's term holds neither alpha_h nor alpha_v: the earthquake changes only the weight's term, which with c' = 0 is Mononobe and Okabe's C_a gamma H^2/2 (interpretation 201). On a level backfill the cohesion's term is least at rho = 45 + phi/2, where it takes off 2 c' H sqrt(K_a), Bell's; the weight's is greatest at Mononobe and Okabe's angle. Taking each at its own extreme bounds the single worst wedge from above, on the safe side, and gives the pressure C_a (sigma'_v + q) - 2 c' sqrt(K_a): Bell's with K_a raised to C_a in its first term alone. In the trials made the bound exceeded the single worst wedge's thrust by under 1 % at phi 30 degrees, c' 10 kN/m2 and alpha_h 0.1, and by about 10 % at c' 20 kN/m2 and alpha_h 0.2.
    * **The pressure.** In each of the earthquake's cases, p_a,e = p_a + (C - K_a)(sigma'_v + q), where p_a is the static pressure of interpretations 204 (Bell's, level) and 212 (Mazindrani and Ganjali's, under a slope) before it is held to nought and to the least pressure, C the layer's C_a above the water table and C_a' below it (interpretations 201, 211, 212), and K_a the layer's for the slope. Under a slope the static pressure with cohesion is Mohr's construction, not a wedge's, and the earthquake raises it as it raises a cohesionless soil's of the same phi, the cohesion's share unchanged as on the level. A cohesionless layer in the profile takes C (sigma'_v + q), as before.
    * **The tension crack.** p_a,e is not less than nought. Its crack is shallower than the static one: on a level backfill where sigma'_v + q = 2 c' sqrt(K_a) / C_a; under a slope where the raised curved pressure meets nought, found in closed form. The sheet gives it in each case where the top layer is cohesive, with the surcharge and without, and the data carries it. The crack is taken dry, as in the static case.
    * **The least pressure** in a cohesive layer, 5 y in the static case (interpretation 204), is raised in the ratio C / K_a in the earthquake, as a cohesionless soil's pressure is: 5 y C / K_a. Kept at 5 y, a soil whose cohesion holds the static pressure at the floor would take no increment at all, though the floor stands for a cohesion that cannot be relied on.
    * **Integration.** On a level backfill the pressure stays linear on each piece between the boundaries and the water table, and its crossings with nought and with the raised floor are found in closed form (interpretation 204). Under a slope the term k s, k = C - K_a, is linear in the vertical stress and folds into interpretation 212's closed forms: p + k s - fl y is still convex in y, its crossings with the floor fl y the roots of a quadratic, and its integrals the tabulated ones with K1 + k in place of K1.
    * **The thrusts and increments.** The soil's earthquake thrust on the heel's plane is the integral of p_a,e without the surcharge, the surcharge's the integral with it less that without, as interpretation 204 splits the static; the increments over the static act at H_v/2 and 2 H_v/3, inclined at beta (interpretation 201), and the vertical part is the earthquake thrust's. On the stem likewise over its height, each case's not less than nought, spread as interpretation 203 does; the counterfort wall's bands and counterforts take the same increments (interpretation 239). A cohesionless soil, one or in layers, is designed as before, to the last value.
    * **The passive pressure** in front still leaves the cohesion out (interpretation 204).
    * **Continuity.** As c' tends to nought the pressure tends to the cohesionless soil's where the least pressure does not govern. Where it does (below a water table K_a gamma' is often under 5 kN/m3), the least pressure applies to the slightest cohesion, in the static case as in the earthquake, as interpretation 204 intends.

### Retaining wall engine: to cross-check against a printed copy

* Cl. 20.1 and 20.2: the wording, and whether the earth's pressure counts as from a dead load (1.2) and the surcharge's as from an imposed load (1.4) (interpretation 168).
* Cl. 26.2.3.1: the extension of d or 12 phi, and the conditions at a cut in a member in flexure (interpretation 170).
* Cl. 34.2.4.1(a) for the toe, and whether a code or handbook places the heel's critical section for shear at the stem's face (interpretation 171).
* Whether IS 456 or SP 34 states the cover of a retaining wall (interpretation 166) or the bars on the front face (interpretation 170).
* Cl. 20.2: whether the passive pressure in front may be counted against sliding, and at what factor (interpretation 193, where 0.9 times it is this engine's reading).
* Whether a code or handbook limits a shear key's depth, or states where the key should lie and how its bars are developed (interpretations 194, 195, where 600 mm and a key below the stem are this engine's choices).
* IS 875 (Part 1): the unit weight of fresh water, 9.81 kN/m3 (interpretation 199).
* Cl. 20.1 and 20.2: whether the water's pressure and the uplift count as from a dead load (1.2) in overturning, and whether the uplift is taken off the normal force unfactored (interpretation 200, where both are this engine's reading).
* Whether a code or handbook states the water level in front of a wall, or the uplift's distribution under its base (interpretation 200, where a level table not above the ground in front, and a linear uplift, are this engine's choices).
* IS 1893 (Part 3): the form of C_a and C_p, the wall's friction taken, and the points of action of the dynamic increments, 0.5 H for the soil's and 0.66 H for the surcharge's (interpretation 201, where delta = beta on the heel's plane and 2/3 are this engine's).
* IS 1893 (Part 1): the vertical coefficient as two-thirds of the horizontal, and the table of increases in the safe bearing pressure in the earthquake (interpretations 201, 202).
* Cl. 20.1, 20.2, and IS 1893: whether lower factors of safety are allowed in the earthquake, and whether the dynamic thrust and the inertia combine in full (interpretation 202, where 1.2, 1.4 and the full sum are this engine's reading).
* Whether the middle third is required in the earthquake, or a part of the base may lift (interpretation 202, where it is required).
* Whether an Indian code or handbook states a least earth pressure where the soil's cohesion is counted, or whether cohesion should be counted at all in a backfill (interpretation 204, where 5 kN/m3 of equivalent fluid, a figure from practice, is this engine's floor).
* Whether a tension crack should be taken as full of water where the backfill may not drain (interpretation 204, where it is taken dry).
* Cl. 22.5.1, Table 12 and Table 13: the coefficients, and whether a stem or heel spanning between counterforts may be designed with them, three equal bands of the stem each for its greatest pressure (interpretations 208, 209, where the bands, the ends at a = s / sqrt 6 and 0.6 for the shear are this engine's choices).
* Cl. 24.5: whether a code or handbook in Indian use states the height of the stem carried by the base as a cantilever (interpretation 208, where half a spacing is this engine's reading of the 45-degree lines).
* Cl. 23.1.2(a): the effective width of a counterfort's flange, and whether l_0 for a cantilever is its height (interpretation 210).
* Cl. 40.1.1: the reduction of the shear for a member of varying depth, V_u - (M_u / d) tan beta, and whether it applies to a counterfort (interpretation 210).
* IS 1893 (Part 3): whether it treats a submerged backfill, and by what method: the restrained water (the buoyant weight with the saturated mass, lambda' = atan(gamma_sat / gamma' alpha_h / (1 +- alpha_v))) or the free water with a hydrodynamic pressure (interpretation 211, where the restrained water is this engine's reading).
* IS 1893 (Part 3): whether the water's pressure and the uplift are scaled by (1 +- alpha_v) in the earthquake (interpretation 211, where they are hydrostatic).
* Whether the wall's friction below the water table should be taken as below the backfill's slope, nought for a level backfill (interpretation 211, where delta = beta throughout).
* Whether a code or handbook in Indian use requires a check of the backfill against liquefaction for a wall in the earthquake (interpretation 211, where it is left to the designer).
* Mazindrani and Ganjali's form for the active pressure of a cohesive soil under a sloping backfill, its direction parallel to the slope, and whether a code or handbook in Indian use gives another (interpretation 212).
* Whether layers under a sloping backfill should be taken parallel to its surface, and the water table level (interpretation 212, where both are this engine's reading).
* Whether the least pressure of 5 kN/m3 of equivalent fluid in a cohesive layer applies to the pressure parallel to a slope or to its horizontal part (interpretation 212, where it applies to the pressure parallel to the slope).
* IS 1893 (Part 3): whether a layered backfill takes each layer's coefficient on its own effective stress, and where the increments of a layered backfill act (interpretation 212, where each layer's and at H_v/2 and 2 H_v/3 of the whole).
* Whether SP 34, SP 24 or a handbook in Indian use states the ties between a counterfort and the stem and heel, their area for the reaction and the shear together, or the counterforts' bars bent down at the heel's end (interpretation 210, where all are this engine's choices from the textbooks).
* IS 1893 (Part 3): whether the earthquake's increments on a stem spanning between counterforts are spread as on a cantilever stem (the soil's uniformly, the surcharge's as a triangle), and whether they count as dead or imposed load in Table 12's coefficients (interpretation 239, where the soil's increment and the stem's inertia are dead load and the surcharge's imposed).
* Whether a counterfort's own inertia is taken on its whole concrete in its design and on its weight less the soil it displaces in the stability (interpretation 239, where both are this engine's reading).
* IS 1893 (Part 3), or a handbook in Indian use: whether it treats a cohesive backfill in the earthquake, and by what method; whether a trial wedge's cohesion (as Prakash and Saran's N_ac, as commonly published) is independent of the seismic coefficients, and whether the weight's and the cohesion's parts may be taken at their own extreme angles (interpretation 241, where both are this engine's reading, on the safe side).
* Whether the least pressure in a cohesive layer is raised in the earthquake, and by what (interpretation 241, where in the ratio C_a / K_a).
* Whether a tension crack is counted in the earthquake, or the pressure is taken from the top of the backfill (interpretation 241, where p_a,e is held to nought above its own, shallower crack).

### Staircase engine 1.0.0: clauses taken (STR-022)

One flight of a waist-slab stair spanning along its length (`staircase`), with its landings where they span with it. The clauses are those of Cl. 33, Stairs, with the rules for slabs for its bending, shear, deflection and bars. The code text was not read (D53); the clauses are taken as commonly published.

| Clause | Subject | Where |
|---|---|---|
| Cl. 33.1(a), (b), (c) | the effective span: between the beams' centres; the going plus half of each landing, or 1 m, where the landings span across; between the supports' centres where they span with the flight (interpretation 173) | `geometry`, the sheet's section 2 |
| Cl. 33.2 | the loads on the flight per square metre of plan; sides built in by at least 110 mm: a 150 mm strip off the loaded width and 75 mm on the breadth; the landings of an open well, half each way (interpretation 174) | `evaluate`, section 3; the flag on the embedment |
| Cl. 33.3 | the waist, the least thickness perpendicular to the soffit; the depth of the section normal to it (interpretation 173) | `geometry`, the effective depth |
| Table 5, Table 16, Table 18 | the least grade; the cover; the factored loads | checks `grade`, `cover`; section 3 |
| Annex G-1.1(b), (c) | steel for the moment; no compression steel | checks `flexure`, `as_main` |
| Cl. 26.5.2.1, 26.5.2.2 | the least steel; bars not more than an eighth of the waist | checks `as_dist`, `dia_max` |
| Cl. 26.3.3(b), 26.3.2(a) | spacing of the main bars (3d, 300 mm) and the distribution bars (5d, 450 mm); clear spacing | checks `s_main`, `s_dist`, `s_top`, `s_min` |
| Cl. 22.6.2.1, Cl. 40.1, 40.2.1.1, 40.2.3.1, Tables 19, 20 | shear at d from the face of a support, without shear reinforcement, with the factor k for slabs; not more than half of Table 20 (interpretation 175) | checks `shear`, `shear_max` |
| Cl. 23.2.1, Fig. 4 | span to effective depth, 20 for a simple span, on the horizontal span (interpretation 175) | check `deflection` |
| Annex D-1.6, applied as practice | top bars at a beam or wall: half the mid-span steel, 0.1 of the span from the face (interpretation 176) | checks `as_top`, `s_top` |
| Cl. 26.2.1, 26.2.1.1 | development length; the bars crossing below the top landing (interpretation 177) | checks `kink_flight`, `kink_landing` |
| Cl. 26.2.3.3(a), 26.2.2.1(b) | the bottom bars a third of L_d beyond the face of a simple support, with a bend's 8 diameters where bent (interpretation 178) | checks `anchor_bottom`, `anchor_top` |

### Staircase engine: interpretations

173. **The flight's geometry and its span.**
    * The flight has n risers and n - 1 treads; its going is G = (n - 1) T and its rise H = n R. The top face is stepped; the waist's top line runs through the steps' internal corners, at theta = atan(R / T). The soffit lies t / cos theta below that line, parallel to it. The waist t is the least thickness perpendicular to the soffit (Cl. 33.3), and the effective depth is measured the same way.
    * The landings are as thick as the waist. Their soffits are level, t below their tops. The soffit kinks where the waist's soffit meets a landing's: t tan(theta / 2) beyond the first riser at the bottom (a convex kink), and beyond the last riser's tread at the top (a re-entrant kink).
    * On beams at the bottom and top risers (Cl. 33.1(a)), the span is G plus the width of one beam, centre to centre, and the whole span carries the flight's load. Landings spanning with the flight (Cl. 33.1(c)) make one slab with it, the span between the centres of the walls or beams at its ends. Where the landings span across the flight (Cl. 33.1(b)), the span is the going plus, at each end, half the landing's length or 1 m, whichever is less.
    * A landing is at least 600 mm long, or none. Where the landings span across, both must be.
174. **The loads, the built-in sides and the open well.**
    * The loads are per square metre of plan. The waist weighs gamma t / cos theta; the steps, triangles R high on the waist's line, gamma_s R / 2; the finishes and the imposed load as entered. A landing weighs gamma t plus the finishes. Each is factored by the load factor (Table 18).
    * The flight's load acts over the going, and over the whole span on beams; a landing's over its part of the span. The statics are those of a simply supported beam under piecewise uniform loads, closed form: the reactions, the point of zero shear and the moment there.
    * Cl. 33.2: where a side is built into a wall by at least 110 mm, 150 mm of the width carries no load and the breadth resisting is 75 mm wider. The engine carries the load per metre of the effective breadth, so each load is multiplied by rho = (W - 150 n_s) / (W + 75 n_s). The schedule's bars across run into the walls by 110 mm.
    * An open-well stair's landings, common to two flights at right angles, carry half their load in each direction (Cl. 33.2). The flight's load is not shared.
175. **Shear and deflection.**
    * On beams or walls, the shear is taken at d from each face (Cl. 22.6.2.1), the supports being in compression. On landings spanning across, the flight bears on a slab, not a support in compression, so the shear is the larger reaction itself.
    * tau_c is that of Table 19 for the main bars' p_t, with the factor k for a solid slab of the waist's thickness (Cl. 40.2.1.1). No shear reinforcement is provided; tau_v must also be within half of Table 20's maximum (Cl. 40.2.3.1).
    * Deflection is checked by Cl. 23.2.1 on the horizontal span, with a basic ratio of 20 for a simple span, reduced by 10 / L above 10 m, and the tension steel's factor of Fig. 4, from the expression in SP 24 at f_s = 0.58 f_y A_s,req / A_s,prov. Many designers take the sloping span; the horizontal is the code's span and the usual practice.
176. **Top bars at the supports.** IS 456 has no rule for the top of a stair at a beam or wall it is cast into. The rule of Annex D-1.6 for the discontinuous edge of a slab is applied as practice: half the mid-span steel, over 0.1 of the span from the face, as L-bars with a leg down into the support. Where the landings span across, the flight's ends lie on them with no top bars.
177. **The bars at the soffit's kinks.**
    * At the convex kink below the first riser, the bottom bars run on round it, bent to follow the soffit. The bend's pull is towards the concrete, so it needs no more.
    * At the re-entrant kink below the top landing, a bar bent to follow the soffit would pull out through the cover. So the flight's bars and the top landing's cross: the flight's run on straight up to the landing's top cover, then level along it; the landing's run on level to the waist's top cover, then down along it. Each must reach L_d past the point where they cross, a cover above the two soffits, c tan(theta / 2) before the soffit's kink.
    * The room for each is measured within the slab: the straight run of (t - 2c) / sin theta, then along the other face to the slab's end or the first riser. A landing too short for L_d fails the check; the engine does not hook the bars.
178. **Anchorage at the ends.**
    * On beams or walls, the bottom bars run into the support to its far face less the cover. Cl. 26.2.3.3(a) asks a third of L_d beyond the face of a simple support. Where the straight run is short of it, the bars are bent down with a 90 degree bend, counting the bend's 8 diameters (Cl. 26.2.2.1(b)): (w - c) - (r + phi) + 8 phi, with r = 2 phi for mild steel and 4 phi for deformed bars.
    * Where the landings span across, the span ends within them: the bars must run a third of L_d beyond the span's end, to the landing's far edge less the cover.
179. **The bars and the waist.**
    * The main bars are 8, 10, 12 or 16 mm, not more than an eighth of the waist, at the spacing the area needs in 10 mm steps within 3d and 300 mm. The distribution bars are 8 mm, or 10 mm where 8 mm would be closer than 100 mm, at the least steel within 5d and 450 mm; they lie on the main bars, so their d is less by half of each bar.
    * With the waist blank, it is the least, from 100 mm in 10 mm steps, at which the smallest bar 100 mm apart or more, at the spacing its area needs, passes every check. That keeps the steel at what the moment needs rather than closing it up to meet the deflection on a thinner waist.
    * With the waist entered, or where no waist passes so, the bars are closed up in 10 mm steps from the area's spacing until the deflection passes, first not below 100 mm, then not below 75 mm; the least waist and the smallest bar that pass are taken.
    * Where nothing passes, the sheet shows the design with the fewest failing checks, the thinnest first, and says so. Where no bar carries the moment without compression steel at 75 mm or more, the design stops.

### Staircase engine: to cross-check against a printed copy

* Cl. 33.1(b): the half of the landing or 1 m, and whether it applies to each end separately (interpretation 173).
* Cl. 33.2: the embedment of 110 mm, the strip of 150 mm and the added 75 mm; and the open well's half load, and whether it applies to the flight as well (interpretation 174).
* Cl. 33.3: the depth of the section, normal to the soffit, and whether the landings may be designed thinner (interpretation 173).
* Whether IS 456, SP 34 or a handbook states the shear section and the span for the deflection of a stair (interpretation 175), or the detailing at the soffit's kinks (interpretation 177).

### Staircase engine 1.1.0: the landings across as slabs (STR-056)

Where the flight spans on to landings across it (Cl. 33.1(b)), each landing is now designed as a slab spanning across between the walls or beams at its sides, carrying the flight's reaction and its own load. Its checks are prefixed `lb_` (the bottom landing) and `lt_` (the top), and the waist search counts them, so a wide landing can make the waist thicker. Flights on beams or with their landings spanning along are unchanged.

| Clause | Subject | Where |
|---|---|---|
| Cl. 33.1(b) | the landing spanning across, as wide as the flight; its part e in the flight's span (interpretation 184) | `landing_trial`, the sheet's sections 9 and 10 |
| Cl. 22.2(a) | the landing's effective span: the clear span plus d, or between the supports' centres, whichever is less | `landing_span` |
| Table 18 | the landing's own factored load | `landing_load` |
| Annex G-1.1(b), (c) | the bars across for the moment; no compression steel | checks `lb_flexure`, `lb_as` |
| Cl. 26.5.2.1, 26.5.2.2 | the least steel; the bars not more than an eighth of the slab; the flight's bars along as the distribution bars (interpretation 185) | checks `lb_dia_max`, `lb_dist` |
| Cl. 26.3.3(b), 26.3.2(a) | spacing of the bars across (3d, 300 mm) and along (5d, 450 mm); clear spacing | checks `lb_s`, `lb_s_dist`, `lb_s_min` |
| Annex D-1.6, applied as practice | top bars at each support: half the steel, 0.1 of the span from the face (interpretation 176) | checks `lb_as_top`, `lb_s_top` |
| Cl. 22.6.2.1, 40.2.1.1, 40.2.3.1, Tables 19, 20 | shear at d from the face, without shear reinforcement, with k; not more than half of Table 20 | checks `lb_shear`, `lb_shear_max` |
| Cl. 23.2.1, Fig. 4 | span to effective depth, 20 for a simple span | check `lb_deflection` |
| Cl. 26.2.3.3(a), 26.2.2.1(b) | the bars across a third of L_d beyond the face, bent up where the straight run is short (interpretation 178) | check `lb_anchor` |

### Staircase engine 1.1.0: interpretations

184. **The load on a landing spanning across.**
    * The landing spans across the flight between the walls or beams at its sides; it is as wide as the flight, W, and L_x long along it. Its part in the flight's span is e = min(L_x / 2, 1 m) (Cl. 33.1(b)), and the flight's reaction acts at the span's end, e from the riser.
    * The reaction, per metre of the flight's effective breadth, is R'(per metre of the landing's span) = R b_e / W, the flight's whole reaction spread over the landing's span.
    * The reaction is spread over a strip of the landing e each side of the span's end: from the riser to 2e, the whole landing where it is up to 2 m long. On that strip the landing carries the reaction and its own load beyond the flight's span, p = R' + w_0 e per metre of its span, where w_0 = gamma_f (g_l + q). The load in the span's part e reaches the landing through the reaction, so it is not counted twice.
    * The design load is w_x = max(p / 2e, w_0) per square metre, uniform over the span. On a landing longer than 2 m, the part beyond the strip carries w_0 only; the larger is taken for the whole landing.
185. **The landing as a slab.**
    * The landing is a one-way slab simply supported at its sides, its span by Cl. 22.2(a). Its bars across lie on the flight's bars along, which are its distribution bars, so their effective depth is d_x = t - c - d_b - d_x,b / 2.
    * Its bars across are the smallest of 8, 10, 12 and 16 mm, not more than t / 8, whose spacing for the area is 100 mm or more and that pass every check of the landing. They are closed up in 10 mm steps, not below 100 mm, for the deflection. Where none passes, the first 100 mm apart is shown; where none is, the largest at its area's spacing. The waist search counts the landing's checks with the flight's (interpretation 179).
    * The moment above the limit of a singly reinforced section fails the check `lb_flexure`; the steel shown is then that of the limit.
    * Shear is taken at d from the face of each support, deflection by Cl. 23.2.1 with a basic ratio of 20. Top bars at each support are half the steel, 0.1 of the span from the face, as L-bars with a leg down (Annex D-1.6 as practice, interpretation 176), with distribution bars along under them.
    * In the schedule, the bars across run over the landing's level soffit, from its far edge's cover to the soffit's kink; the flight's distribution bars stop there. Over the supports, beyond the flight's breadth, the landing has bars along at the flight's spacing. The take-off measures each landing from its far edge to the riser, across its supports (W + 2w), and forms its soffit between the supports and its far edge.

### Staircase engine 1.1.0: to cross-check against a printed copy

* Whether IS 456, SP 34 or a handbook states how the flight's reaction is spread over a landing spanning across it, and over what breadth (interpretation 184).
* Cl. 22.2(a) for a landing carried by walls or beams at its sides, and whether the landing may be taken as wider than the flight (interpretation 185).

### Dog-legged stair engine 1.0.0: clauses taken (STR-057)

A whole dog-legged stair from floor to floor (`dog_legged_stair`): two flights side by side, the second returning above the first, and the mid landing between them. Each flight spans with its part of the landing as one slab (Cl. 33.1(c)) and is designed by the staircase engine as it stands, so the clauses of the staircase above apply to each, its checks prefixed `f1_` and `f2_`. Besides them, the landing over the well is checked as a slab. The code text was not read (D53); the clauses are taken as commonly published.

| Clause | Subject | Where |
|---|---|---|
| Cl. 33.1(c) | each flight with its part of the mid landing, from the beam at its floor to the wall or beam at the landing's end (interpretation 180) | `flight_input`, the sheet's section 2 |
| Cl. 33.2 | the outer sides built in; the well's landing shared (interpretation 180) | `flight_input`; the staircase engine's loads |
| Cl. 33.3 | one waist for both flights and the landing (interpretation 181) | `choose`, the sheet's section 2 |
| Cl. 22.2(a) | the well's strip spanning across the well: the clear span plus the effective depth (interpretation 183) | `well_span`, the last section |
| Cl. 38.1, Table 18 | the moment of resistance of the bars across the well; the factored load on the landing | check `well_flexure` |
| Cl. 40.2.1.1, Table 19 | shear across the well, without shear reinforcement, with the factor k for slabs | check `well_shear` |
| Cl. 26.3.3(b)(1) | the bars across the well as its main bars: 3d or 300 mm (interpretation 182) | check `well_spacing` |

### Dog-legged stair engine: interpretations

180. **The flights and the landing over the well.**
    * The riser is H / n for the n risers of the storey. Flight 1 has n_1 of them, half of n rounded up unless entered, from the beam at the lower floor to the mid landing; flight 2 has the rest, from the mid landing to the beam at the upper floor. The treads are alike, so flight 2's first riser stands over flight 1's last, and with an odd n its last riser is a tread short of flight 1's first.
    * Each flight spans with its part of the mid landing as one slab (Cl. 33.1(c)): flight 1 with the landing at its top, flight 2 with it at its bottom, both onto one wall or beam across the landing's far end. The beams at the floors and that support are of one width.
    * The landing over the well, between the flights, is held by them along its sides and by the support at its end. Each flight carries half of it: its landing's load per metre is that over the loaded width plus half the well, spread over the effective breadth, w_l = gamma_f (g_l + q) (W_l + g / 2) / b_e. The flights' own loads are not changed. A dog-legged stair's landing is not an open well's area common to two spans at right angles, so Cl. 33.2's half each way does not apply.
    * With the outer sides built in, each flight's outer side is built into the wall of the stair hall (Cl. 33.2 for one side); the sides at the well are free.
181. **One waist.** The landing is one slab, so both flights and it have one waist. With the waist blank, it is the least, from 100 mm in 10 mm steps, at which each flight's smallest bar 100 mm apart or more, at the spacing its area needs, passes every check and the landing over the well passes too (the staircase engine's rule, interpretation 179, applied to the two together). With the waist entered, each flight is designed at it as the staircase engine designs it. Where no waist passes so, each flight is designed alone and the thinner again at the thicker one's waist, and the sheet says so. Each flight takes its own bars.
182. **The landing's bars.**
    * Each flight's bars are as the staircase engine details them. In the landing, flight 1's landing bars and flight 2's main bars are its bottom bars along, each over its flight's breadth, with the flights' top bars at the landing's end.
    * Between the flights the landing has bars along, bottom and top, at the denser flight's bars and spacing, as many as keep the gap between the flights' bars nearest the well within that spacing; with no well there may still be one.
    * The landing's distribution bars run across its whole breadth, 2B + g, over the part of it level in every strip: from its far end to flight 1's soffit kink, where flight 1's waist meets the landing. Nearer the risers each flight keeps its own. The bars across are the denser of the flights' distribution bars, on the larger of their main bars; over a well they are closed up to the main bars' spacing of Cl. 26.3.3(b)(1), being the main bars of the well's strip (interpretation 183).
    * The take-off measures each flight between the faces of its supports and the landing over the well as a block L_m by g by t. It forms the flights' open sides, at the well up to the line of the risers, and the landing's edge at the well; it neglects the flight 1 waist's small triangle below the landing's level beside the well.
183. **The well's strip.** The landing over the well is checked as a slab simply supported across the well between the flights' strips: span the well plus the effective depth of the bars across (Cl. 22.2(a)), under the landing's factored load. Its moment must be within the moment of resistance of the bars across (Cl. 38.1), its shear within k tau_c (Cl. 40.2.1.1), and the bars no further apart than 3d or 300 mm. The strip is also held by the support at the landing's end; that is neglected.

### Dog-legged stair engine: to cross-check against a printed copy

* Whether IS 456, SP 34 or a handbook states how the landing of a dog-legged stair over its well is shared between the flights (interpretation 180).
* Cl. 33.2: whether the half each way of an open well's common area is meant to cover a dog-legged stair's landing as well (interpretation 180).
* Cl. 22.2(a) for the well's strip, a slab supported by slabs rather than beams or walls (interpretation 183).

### Open-well stair engine 1.0.0: clauses taken (STR-058)

A whole open-well stair from floor to floor (`open_well_stair`): three flights round a well, turning a right angle at each of two quarter landings. Each flight spans with its landings as one slab (Cl. 33.1(c)) and is designed by the staircase engine as it stands, so the clauses of the staircase above apply to each, its checks prefixed `f1_`, `f2_` and `f3_`. Besides them, the flights' bars crossing in each landing are checked, prefixed `l1_` and `l2_`. The code text was not read (D53); the clauses are taken as commonly published.

| Clause | Subject | Where |
|---|---|---|
| Cl. 33.1(c) | each flight with its quarter landings: flight 1 from the beam at the lower floor to the wall or beam at the landings' end, flight 2 between the walls or beams at the landings' sides, flight 3 from the landings' end to the beam at the upper floor (interpretation 186) | `flight_input`, the sheet's section 2 |
| Cl. 33.2 | a landing common to two flights at right angles: half its load on each (interpretation 187); the outer sides built in | `flight_input` (the staircase engine's open well), the sheet's section 2 |
| Cl. 33.3 | one waist for the three flights and the landings (interpretation 187) | `choose`, the sheet's section 2 |
| Cl. 38.1, Cl. 38.1(f) | the moment of resistance of the inner layer of bars in a landing, at its smaller depth, the neutral axis not below x_u,max (interpretation 188) | `crossing_of`, check `l1_inner`, `l2_inner` (`l3_inner` of four flights) |
| Cl. 26.5.2.1 | each flight's main bars as the other's distribution bars over the landing: the lesser area not below the minimum (interpretation 188) | checks `l1_dist`, `l2_dist` |
| Cl. 26.3.3(b)(2) | their spacing, the wider, within 5d or 450 mm at the inner layer's depth | checks `l1_s_dist`, `l2_s_dist` |

### Open-well stair engine: interpretations

186. **The flights and the quarter landings.**
    * The riser is H / n for the n risers of the storey. The middle flight has n_2, entered; the first has n_1, half of the rest rounded up unless entered; the third the rest. Each flight has at least 2 and at most 25. The treads are alike; each landing begins at its arriving flight's last riser, and the leaving flight's first riser stands at its edge.
    * The quarter landings are W square, W the flights' width. So the well is as wide as the middle flight's going, g = G_2 = (n_2 - 1) T, and the stair hall is 2W + G_2 across and max(G_1, G_3) + W along.
    * Each flight spans along its length with its landings as one slab (Cl. 33.1(c)): flight 1 from the beam at the lower floor to the wall or beam at the landings' end (E), with landing 1 at its top; flight 2 across the hall, between the walls or beams at the landings' sides (S1 and S2), with a landing at each end; flight 3 from E to the beam at the upper floor, with landing 2 at its bottom. The supports are of one width. Each flight is the staircase engine's flight with its landings along, as it stands (interpretation 179 and the staircase's interpretations).
    * With the outer sides built in, each flight's outer side is built into the wall of the stair hall (Cl. 33.2 for one side); the sides at the well are free.
187. **The landings' load, and one waist.** Each quarter landing is common to two flights spanning at right angles, so each flight carries half its load (Cl. 33.2 as commonly read for open wells; the staircase engine's open-well share, 0.5). The flights' own loads are not changed. The landings are part of the flights' slabs, so the stair has one waist. With the waist blank, it is the least, from 100 mm in 10 mm steps, at which each flight's smallest bar 100 mm apart or more, at the spacing its area needs, passes every check, and both landings' crossing bars pass (interpretation 188). With the waist entered, each flight is designed at it as the staircase engine designs it. Where no waist passes so, each flight is designed alone and the thinner again at the thickest one's waist, and the sheet says so. Each flight takes its own bars.
188. **The bars crossing in the landings.**
    * In each landing two flights' main bars cross at right angles. Each flight's moment over the landing's level soffit (from its soffit kink to its support for the arriving flight, from its support to its soffit kink for the leaving one) is the largest of its own statics there: at its point of zero shear where that lies over the landing, otherwise at the nearer end.
    * The bars of the larger moment lie outermost, at the flight's own effective depth; the leaving flight's where the moments are equal. The other flight's bars lie on them, at d_i = t - c - d_outer - d_inner / 2, and their moment of resistance there (Cl. 38.1, not below x_u,max) must carry their flight's moment over the landing.
    * Each flight's main bars stand in for the other's distribution bars over the landing: the lesser of the two areas must be at least the minimum of Cl. 26.5.2.1, and the wider spacing within 5d_i or 450 mm. So each flight's distribution bars stop a spacing short of the landing's level soffit, as over a landing across (interpretation 185); its top bars and their distribution bars at the supports are kept.
    * The landings' two-way action and the corners' torsion are not counted; each flight is simply supported (the staircase engine's interpretation 179).
189. **The take-off.** Each flight is measured between the faces of its supports, as the staircase measures it, and each quarter landing once, with the flight arriving at it: the leaving flight's part over the landing, from its support's face to its first riser, is left out. The slab over the beams and walls is measured with them, and with the outer sides built in so are the built-in strips beside the landings, which lie over the walls carrying the other flight's end. The formwork is to the soffits and the risers, and to the flights' open sides between the lines of the landings' risers and the floors' beams.

### Open-well stair engine: to cross-check against a printed copy

* Cl. 33.2: the half each way of the area common to two spans at right angles, as applied to an open well's quarter landings (interpretation 187).
* Whether IS 456, SP 34 or a handbook states which layer of the crossing bars in a quarter landing should lie outermost (interpretation 188).
* Cl. 26.5.2.1 and Cl. 26.3.3(b)(2) for one flight's main bars counted as the other's distribution bars (interpretation 188).
* Cl. 33.2 for a quarter-turn stair's landing, common to two flights at right angles but beside no well: whether the half each way, stated for open wells, may be taken there (interpretation 190).

### Quarter-turn and four-flight stairs, engine 1.1.0 (STR-059)

The same element (`open_well_stair`) takes two or four flights as well as three (`flights`, default three, so a design saved before is unchanged). The clauses are those of the table above, applied to each flight and each landing; the flights' checks are prefixed `f1_` to `f4_` and the landings' `l1_` to `l3_`.

190. **Two flights at right angles, and four round a well.**
    * Two flights, a quarter-turn stair, turn at one quarter landing W square. Flight 1 has n_1, half of n rounded up unless entered; flight 2 the rest (n_2's input is not used). Flight 1 spans from the beam at the lower floor to the wall or beam beyond the landing's far end, with the landing at its top; flight 2 from the wall or beam beyond the landing's outer side (along flight 1's outer side) to the beam at the upper floor, with the landing at its bottom. There is no well; the stair hall is G_1 + W along flight 1 and W + G_2 along flight 2. The landing carries half its load on each flight as an open well's does (Cl. 33.2 taken beyond its open wells; to cross-check).
    * Four flights go round a well, turning left at three quarter landings. Flight 2, across the hall, has n_2, entered; flights 1 and 3 have n_1 each, half of n - 2 n_2 rounded up unless entered, so flight 3 ends level on plan with flight 1's foot and landing 3 lies at the hall's fourth corner; flight 4 has the rest and comes back along the hall's fourth side, over the floor at flight 1's foot, to the beam at the upper floor. Its going may be at most the well's and a landing's, G_4 <= G_2 + W, so that it ends within the hall; an input that breaks this is refused. The well is G_2 across by G_1 along; the hall 2W + G_2 by 2W + G_1.
    * Each flight between the first and the last spans across the hall from the wall or beam beyond the landing at its bottom to the one beyond the landing at its top, with a landing at each end, as flight 2 of three does (interpretation 186). The waist, the landings' load, the bars crossing in each landing and the take-off are as interpretations 187 to 189, at each landing.
    * The reactions are given for the beams at the floors and, at each landing, for the wall or beam beyond its far end (the arriving flight's) and the one beyond its outer side (the leaving flight's).

### Stair spanning across, engine 1.0.0: clauses taken (STR-055)

A flight whose steps each span across it (`stair_across`): between walls or stringer beams at both sides, or cantilevered from a wall or beam at one side. Each step, with its share of the waist, is designed as a slab spanning across the flight. The code text was not read (D53); the clauses are taken as commonly published.

| Clause | Subject | Where |
|---|---|---|
| Table 5, Cl. 26.4.2, Table 16 | the grade and the cover for the exposure | checks `grade`, `cover` |
| Cl. 22.2(a) | between walls, the effective span: the clear width plus d, or between the supports' centres, whichever is less | `span` |
| Cl. 22.2(c) | a cantilever's effective length: its length to the support's face plus d/2 | `span` |
| Table 18 | the load factor on dead and imposed load (interpretation 197) | `loads` |
| Annex G-1.1(b), (c) | the steel for the moment, and no compression steel, on the section s wide (interpretation 196) | `trial`, check `mulim` |
| Cl. 26.5.2.1 | the least steel of the section designed; the distribution bars, the least of the waist a metre | checks `as`, `distribution` |
| Cl. 26.3.2 | the bars' clear spacing, max(phi, a_g + 5), limiting the bars a step (interpretation 197) | `bar_limit` |
| Cl. 26.3.3(b)(1), (2) | the main bars along the flight within 3d or 300 mm; the distribution bars within 5d or 450 mm | checks `spacing`, `distribution` |
| Cl. 26.5.2.2 | a bar not more than one-eighth of the section's depth | check `bar_size` |
| Cl. 22.6.2.1, Cl. 40.2.1, Cl. 40.2.1.1, Table 19 | shear without shear reinforcement, with the slabs' factor k, at d from a support's face or at a cantilever's face (interpretation 197) | check `shear` |
| Cl. 23.2.1, Fig. 4 | span to effective depth, the basic 20 simply supported and 7 for a cantilever, with k_t | check `deflection` |
| Cl. 26.2.3.3(a), Cl. 26.2.2.1(b) | between walls, L_d / 3 of the bottom bars beyond each support's face, bent up where the support is narrow | check `anchorage` |
| Cl. 26.2.1, Cl. 26.2.2.1(b) | a cantilever's top bars developed beyond the face for their stress, into the support and bent down with a leg (interpretation 198) | check `anchorage` |

### Stair spanning across: interpretations

196. **Each step a slab across the flight.**
    * The flight has n risers of R and n - 1 treads of T; its n - 1 steps are designed, the last riser being the edge of the landing or floor above. Each step, with the waist below its tread, spans across the flight: simply supported between walls or stringer beams at both sides, or as a cantilever from a wall or beam at one side.
    * The flight is a slab inclined at theta spanning across, horizontally. Each step's vertical load w is resolved: w cos(theta), perpendicular to the flight, bends the step about an axis parallel to the slope; w sin(theta), in the flight's plane, is carried by the flight as a member as deep as its whole length along the slope and is not examined. The step's section is s = sqrt(R^2 + T^2) wide along the slope. For rectangles this gives the same moment of resistance as taking the whole load about a horizontal axis on a section T wide of the mean vertical depth, the cover measured vertically.
    * Between walls the compression is at the stepped top, in the steps' triangles, which taper to nothing at the nosings. Their strength is left out: the waist alone, s by t, is designed, its bars at the soffit (d = t - c - phi/2), and the triangles are carried as load.
    * For a cantilever the compression is at the soffit, across the whole s, and the bars are under the treads. The section is the rectangle s wide of the step's mean depth perpendicular to the slope, t + R cos(theta) / 2 (its area over s). The depth to the bars is taken at their centroid, mid-tread, (c + phi/2) below the tread: d = t + R cos(theta) / 2 - (c + phi/2) cos(theta).
197. **Loads, bars a step, shear and deflection.**
    * The loads per step, per metre across: the step and its waist, gamma (R T / 2 + t s); the finishes and the imposed load on the tread, q T. All are factored by the load factor (1.5 by default).
    * The bars a step are the fewest for the area (Cl. 26.5.2.1) and for the spacing s / n within 3d or 300 mm; then one more at a time, up to the most, while the deflection fails, as the staircase closes its bars up (interpretation 179). The most are four, and fewer where their clear spacing, max(phi, a_g + 5) (Cl. 26.3.2), over s between walls or over T under a tread, allows fewer; under a tread, each bar has T / n and the first, half a pitch from the riser below, must be clear of it by the cover.
    * Shear is examined as for a slab, with k on the section's depth (Cl. 40.2.1.1): between walls at d from a support's face, V = w_p (W / 2 - d); for a cantilever at the face, V = w_p W, the whole load beyond it.
    * The span is horizontal; the deflection by Cl. 23.2.1 on it, the basic 20 between walls and 7 for a cantilever.
198. **The supports, the cantilever's bars and the distribution bars.**
    * The reactions on the walls or beams are given per metre along them on plan, from the whole vertical load: between walls half of each step, w W / 2 per T; for a cantilever the shear w W and the moment w W^2 / 2 per T, which a beam takes as torsion. The supports are designed apart. A masonry wall must hold cantilevered steps down by its own weight above them; that is not checked. No concentrated load at a cantilever's free end is taken.
    * A cantilever's top bars run from the free end into the support to its far face less the cover, and are bent down there with a leg of at least 12 phi in 50 mm steps (IS 2502 practice): the anchorage beyond the face is the straight part to the bend, the bend's 8 phi and the leg (Cl. 26.2.2.1(b)), and must be L_d for the stress the bars carry, L_d A_s / A_s,prov (Cl. 26.2.1).
    * The distribution bars run along the flight, the least steel of the waist a metre, at most 5d or 450 mm apart with d to them in the waist; 8 mm, or 10 mm where 8 mm would be closer than 100 mm. Between walls they lie on the main bars at the soffit; for a cantilever they are bent to the steps' profile, under the main bars and behind the risers.
    * The concrete is the steps and the waist between the supports' faces (from the face to the free end for a cantilever); their bearing on the supports is measured with the supports.

### Stair spanning across: to cross-check against a printed copy

* Whether IS 456, SP 34 or a handbook prescribes the section of a step spanning across: the waist alone, the mean depth, or the trapezoid about a horizontal axis (interpretation 196).
* Cl. 26.5.2.1 for the least steel of a step's section and of the waist, and Cl. 26.3.3(b)(1) for the main bars' spacing measured along the slope (interpretations 196, 197).
* Cl. 23.2.1 applied to a step spanning across, with the span horizontal (interpretation 197).
* SP 34's detailing of cantilevered steps: the top bars' anchorage into the support and the distribution bars bent to the steps (interpretation 198).

## SP 16:1980, Design aids for reinforced concrete to IS 456:1978

Handbook, not a code; still the standard reference for IS 456:2000 flexure and shear aids. Used for: Table A (steel stress at strain, in both hand checks), Table E (limiting moment factors, in tests), Table F (compression steel stress, in tests), Cl. 2.3.2 (doubly reinforced sections), Cl. 4.1 (closed form behind Table 19, in tests and the hand check).

## SP 24:1983, Explanatory handbook on IS 456:1978

Used for the expressions behind Fig. 4 and Fig. 5.

## IS 2502:1963, Code of practice for bending and fixing of bars for concrete reinforcement

Used for the bar schedule conventions: outside dimensions, deduction of 2d per 90 degree bend and 3d per 135 degree bend, lengths rounded up to 5 mm; internal radii of bends and hooks 2 phi for mild steel and 4 phi for deformed bars; the standard U-hook with a 4 phi straight tail (interpretation 76). These deductions are site practice consistent with the code's bending radii; the schedule states them in its notes so a fixer can adjust to the organisation's own rule. To cross-check: the code's tabulated bend and hook allowances against these deductions.

### Bar schedule: interpretations

141. **A design for several members** (STR-028). The calculation is one member's, done once for members alike in every input; the engineer confirms that each member named carries no more than the design. The schedule gives, for each bar, the number in one member, the number of members and the total number, the usual layout of a bar bending schedule, and the total length and mass for all the members. The total length is one member's (its number times the cutting length, to 0.001 m) times the members, so it equals the total number times the cutting length; the mass likewise. The reinforcement among the quantities is the schedule's total mass rounded to 0.1 kg, as for one member, not n times one member's rounded figure.

## IS 1786:2008, High strength deformed steel bars and wires for concrete reinforcement

Used for nominal bar sizes and unit mass (7850 kg/m3).

## IS 875 (Part 1):1987, Dead loads

Used for the default unit weight of reinforced concrete, 25 kN/m3 (an input in the beams, slabs, the pile cap's own weight on the piles, the retaining wall's weight and the waist and landings of the staircase and the dog-legged stair; a constant for the combined footing's own weight in sliding and overturning), and for the stairs' steps, 25 kN/m3 of concrete or about 20 of brickwork (an input); and for the water tanks' concrete, 25 kN/m3, and earth, 18 kN/m3 dry and 20 saturated (inputs), with the circular tank's dome and its finishes.

## IS 875 (Part 2):1987, Imposed loads

Used by the circular water tank (STR-073), as commonly published (D53): the dome's imposed load, an input, is checked to be not less than a curved roof's without access, (0.75 - 0.52 (h/l)^2) kN/m2 with h/l the rise over the span, and not less than 0.4 (check `dome_imposed`, interpretation 308; to be cross-checked against a printed copy). The slabs', the stairs' and the tanks' roofs' imposed loads are inputs whose descriptions name this Part; no engine takes a figure from it but the dome's.

## IS 2911 (Part 1/Sec 2):2010, Design and construction of pile foundations, Part 1 Concrete piles, Section 2 Bored cast in-situ concrete piles

| | |
|---|---|
| Publisher | Bureau of Indian Standards |
| Status | not checked with the Bureau's catalogue |
| Used by | pile cap engine (`app/modules/structural/domain/pile_cap.py`), cited to the standard as a whole (interpretation 165) |

The provisions for the pile cap, as commonly published; the other sections of Part 1 are published with the same provisions:

* The least spacing of piles: 3 shaft diameters for piles mainly in friction, 2.5 for piles mainly in end bearing on a hard stratum. Check `spacing_piles`, on the least centre-to-centre distance.
* The cap may be designed by dispersing the column's load and the piles' reactions at 45 degrees to its mid-depth, the method of analysis and the stresses to IS 456. The engine takes the critical sections of IS 456 Section 34 at the column faces, which the clause allows.
* The cap deep enough to anchor the column's and the piles' bars (interpretation 164).
* The cap rigid (interpretation 160).
* The clear overhang beyond the outer piles normally 100 to 150 mm, depending on the pile's size. Check `overhang`: at least 100 mm.
* The cap cast on a 75 mm levelling course (the take-off's levelling course, interpretation 121); clear cover to the cap's main bars at least 60 mm. Check `cover_piles`.
* The pile projecting 50 mm into the cap. Check `embedment`: at least 50 mm.

To cross-check against a printed copy: the clause numbers of each of the above (commonly given in the clause on the design of the pile cap and the one on spacing); whether the 2010 revision keeps 2.5 and 3 diameters; whether the projection is "50 mm" or "not less than 50 mm"; the cover of 60 mm.

## IS 1893 (Part 1):2016, Criteria for earthquake resistant design of structures, Part 1: General provisions and buildings

Cited as a whole, as commonly published, by the retaining wall (STR-061): the vertical seismic coefficient taken as two-thirds of the horizontal where it is not entered, and the increase in the safe bearing pressure in the earthquake, which the designer enters from its table (interpretations 201, 202). The engine does not compute the horizontal coefficient from the zone, importance and response factors; the designer enters it. To cross-check against a printed copy: the clause numbers of the vertical coefficient's two-thirds and of the bearing pressure's table.

## IS 1893 (Part 3):2014, Criteria for earthquake resistant design of structures, Part 3: Bridges and retaining walls

Cited as a whole, as commonly published, by the retaining wall (STR-061): the pseudo-static active and passive pressures of a cohesionless backfill in the earthquake by Mononobe and Okabe's forms, with the seismic inclination lambda = atan(alpha_h / (1 +- alpha_v)), both senses of the vertical acceleration, and the dynamic increments' points of action (interpretation 201). To cross-check against a printed copy: the forms of C_a and C_p as printed, the wall friction they assume, the points of action (0.5 H and 0.66 H), and the clause numbers.

## IS 3370:2009 (Parts 1 and 2) and IS 3370 (Part 4):1967, Concrete structures for the storage of liquids (STR-024, STR-073)

| | |
|---|---|
| Publisher | Bureau of Indian Standards, CED 2 |
| Status | Parts 1 (general requirements) and 2 (reinforced concrete structures), second revision, 2009; Part 4 (design tables), 1967. Not checked with the Bureau's catalogue. |
| Used by | rectangular water tank engine 1.0.1 (`app/modules/structural/domain/rectangular_tank.py`), with the kernels `app/engineering/is3370.py` and `app/engineering/plates.py`; circular water tank engine 1.0.0 (`app/modules/structural/domain/circular_tank.py`), with `app/engineering/is3370.py` and `app/engineering/shells.py`; both with the tanks' sections, `app/modules/structural/domain/tank_sections.py` |

The code text was not read (D53). Parts 1 and 2 are cited as a whole, as commonly published, because their clause numbers are not confirmed. IS 456's clauses are cited by number where the engine applies them.

### Rectangular water tank, engine 1.0.1: clauses taken

A tank resting on the ground (`rectangular_tank`): a ground service reservoir or a sump of one to four compartments side by side. It designs the walls and the floor. The roof slab is designed with the slab elements; here it only holds the walls' tops or rests on them.

| Clause | Subject | Where |
|---|---|---|
| IS 3370 (Part 1) | M 30, the leanest reinforced concrete retaining a liquid | `is3370.LEAST_GRADE`, check `grade` |
| IS 3370 (Part 1) | the unit weight of the liquid, 9.81 kN/m3 for water (entered) | input `liquid_kn_m3` |
| IS 3370 (Part 1) | safety against flotation of the empty tank, at least 1.2, as commonly taken (interpretation 304) | `FLOTATION`, check `flotation` |
| IS 3370 (Part 2) | the cover to every bar, 45 mm | `is3370.LEAST_COVER`, check `cover` |
| IS 3370 (Part 2) | the width of the cracks allowed: 0.2 mm, or 0.1 mm for an aggressive liquid or exposure | `CRACK_WIDTH`, checks `*_crack` |
| IS 3370 (Part 2), its annex on crack widths | the concrete's stiffening between the cracks in flexure and in direct tension (interpretation 298) | `is3370.crack_width` |
| IS 3370 (Part 2) | the bars' stress in service not above 0.8 f_y, where the widths' expressions hold | `is3370.STEEL_STRESS`, checks `*_stress` |
| IS 3370 (Part 2) | the least steel of each surface zone in each direction, and the zones (interpretation 299) | `is3370.surface_zones`, `least_steel`, checks `*_least` |
| IS 3370 (Part 4) | the walls as plates, fixed or hinged at the base, their tops free or held; its tables are not read (interpretation 296) | `plates.Analysis` |
| IS 456 Cl. 6.2.3.1 | E_c = 5000 sqrt(f_ck), halved for the crack widths (interpretation 298) | `is3370.long_term_ratio` |
| IS 456 Table 18 | gamma_f = 1.5 on the liquid and the earth at collapse (interpretation 300) | `GAMMA_F` |
| IS 456 Cl. 38.1, Annex G-1.1(b), (c) | flexure with direct tension at collapse; the moment about the bars within the limiting moment (interpretation 297) | `is3370.tension_steel`, checks `*_collapse`, `*_mlim` |
| IS 456 Annex F | a_cr and the width's form (interpretation 298) | `is3370.a_cr`, `crack_width` |
| IS 456 Cl. 40.2.1.1, Table 19 | shear without shear reinforcement, with the slabs' factor k (interpretation 302) | `shear_of`, checks `*_shear` |
| IS 456 Cl. 26.3.3(b)(1) | the bars not more than 3 d nor 300 mm apart | `LONGEST_SPACING`, checks `*_spacing` |
| IS 456 Cl. 26.5.2.2 | no bar larger than an eighth of the thickness | `design_face`, `_mesh` |
| IS 456 Cl. 26.2.3.1, 26.2.1 | the floor's extra bars carried d or 12 phi beyond where they are no longer needed, and not less than L_d (interpretation 303) | `tank_sections.edge_bars` |
| IS 456 Cl. 26.2.5.1(c) | laps of bars in direct tension, 2 L_d and not less than 30 phi (interpretation 305) | `rectangular_tank_detailing` |
| IS 2502 | the schedule's bends and cutting lengths (interpretation 76) | `rectangular_tank_detailing.bar_schedule` |
| IS 875 (Part 1) | the unit weights of the concrete and the earth (entered) | inputs |

### Rectangular water tank: interpretations

296. **The walls analysed together as plates.**
    * IS 3370 (Part 4)'s tables give the moments in one rectangular panel at a time, by the classical theory of thin plates: for a few edge conditions, at points of a grid, over a range of ratios of length to height. Where two panels of unequal stiffness or load meet at a corner, the designer then balances their moments.
    * The engine solves the same theory for all the walls together, by finite elements (`engineering/plates.py`). This is Kirchhoff's theory, D nabla^4 w = p, with Poisson's ratio 0.2. The elements are the conforming rectangles of Bogner, Fox and Schmit.
    * The walls are joined at the corners, and where the dividing walls meet the side walls. Each joint holds the walls meeting there in their planes and turns them alike, so the moments at the corners are found, not balanced by hand.
    * The base is fixed or hinged (an input). The tops are free, or held by a roof tied to the walls; a roof resting on the walls holds nothing.
    * The walls' rigidity is that of their uncracked sections with E_c = 5000 sqrt(f_ck), one grade for every wall, so only the walls' thicknesses bear on the moments.
    * A fixed base is taken as fixed by a rigid floor. The floor's own rotation under the base moment is not worked back into the walls, which gives the greater base moment.
    * The moments are taken at the nodes. Within a plate they are averaged over the elements meeting at a node. Along a fixed edge and at a joint they are found by equilibrium, from the elements' forces, which converge faster there than the curvatures do.
    * A roof tied to the walls takes their tops' reaction. The greatest reaction along the top is given, in service and at collapse, for designing the slab as a tie.
    * The kernel is tested against classical solutions (Navier's simply supported plate, Timoshenko's clamped plate, a long wall's middle as a cantilever). The engine's moments are compared with the hand check's finite differences, an independent method.
297. **Flexure with direct tension at collapse.**
    * The walls meeting a wall pull on it (interpretation 301). At collapse (IS 456 Cl. 38.1's assumptions), the tension N_u acts at mid-depth together with the moment M_u. M_s = M_u - N_u (d - h/2) is the moment about the near bars.
    * Where M_s > 0, the resultant lies outside the bars. The section is designed for M_s by Annex G-1.1(b), in SP 16's form with 4.6 for 4/0.87 (interpretation 2), and N_u / (0.87 f_y) is added. M_s is checked within M_u,lim (Annex G-1.1(c)); no compression steel is designed.
    * Where M_s <= 0, the resultant lies between the bars, and both faces are in tension. They share N_u by statics about the far bars: the near face's T = [M_u + N_u (h/2 - d')] / (d - d') at 0.87 f_y.
    * Each point of the walls (each case, height and place along a wall) is checked with its own moment and tension, not with the greatest of each taken apart. Only the points that can govern are kept (`tank_sections.governing`):
      - those that no other point exceeds in both moment and tension, for the steel, the width of the cracks and the stress, which rise with both;
      - and those that no other point exceeds in moment with no more tension, for M_s, which falls as the tension rises.
    * Engine 1.0.0 kept the first set alone. Its bars and verdicts stand, but where a point of less tension had the larger M_s, it printed M_s too low: on the horizontal faces of 8 of the hand check's 10 tanks (in the worked example 3.79 kN m/m printed as 2.86 on the side walls, 4.08 as 3.02 on the end walls), all far within M_u,lim.
298. **The widths of the cracks and the stress in service.**
    * In service, the loads are unfactored. The section is elastic and cracked, and the concrete's tension is neglected.
    * The modular ratio is m = E_s / (E_c / 2), with E_c = 5000 sqrt(f_ck) halved for the creep under the liquid's lasting load, as commonly taken for structures retaining a liquid.
    * Under a moment with tension, the neutral axis is found from the ratio of the moment to the tension, or else the whole section is in tension.
    * In flexure: W = 3 a_cr eps_m / [1 + 2 (a_cr - C_min) / (h - x)], with eps_m = eps_1 - eps_2.
      * eps_2 = b (h - x)^2 / [3 E_s A_s (d - x)] at the surface for a limit of 0.2 mm, and 1.5 times that for 0.1 mm.
    * In direct tension: W = 3 a_cr eps_m, where A_s is all the bars.
      * eps_2 = 2 b h / (3 E_s A_s) for 0.2 mm, and b h / (E_s A_s) for 0.1 mm.
    * a_cr is the distance from the surface midway between two bars to the nearest bar's surface (IS 456 Annex F).
    * The stress in the bars in service is checked against 0.8 f_y, the range in which the expressions hold. These expressions are IS 3370 (Part 2)'s method as commonly published.
299. **The least steel.**
    * Each surface zone takes, in each direction:
      * deformed bars: 0.35 per cent of the zone, or 0.24 per cent where no dimension of the tank exceeds 15 m;
      * plain bars: 0.64 and 0.40 per cent.
    * The dimensions compared with 15 m are the tank's outside length and width and its walls' height.
    * A face's zone is half the section's thickness, not more than 250 mm. The bottom zone of a floor on the ground is 100 mm.
    * The least steel of a zone is laid at that face.
300. **The cases and their loads.**
    * The liquid's pressure is hydrostatic to the full supply level, gamma_w h, where gamma_w is entered (9.81 kN/m3 for water).
    * Every case is worked in service and at collapse. At collapse, gamma_f = 1.5 applies to the liquid and the earth alike: IS 456 Table 18's factor for dead and imposed loads.
    * The cases are:
      * every compartment full, with no earth outside: the tank tested for watertightness before it is backfilled;
      * with two or more compartments, each full and the others empty, which loads the dividing walls from one side;
      * with three or more, each empty and the others full;
      * the tank empty, with the earth outside.
    * The earth's pressure is at rest, K_0 = 1 - sin phi' (Jaky's), since the corners and the floor hold the walls from yielding:
      * it acts on the effective stress, with the groundwater's own pressure below its level, gamma_w = 9.81 kN/m3 whatever the liquid held;
      * a surcharge q on the ground adds K_0 q.
    * The liquid and the earth are not combined: a full tank's earth outside relieves the walls.
    * The roof's weight bears on the walls' tops in their plane. It does not enter their bending.
301. **The direct tension in the walls.**
    * Each wall puts a force on its joints, along the wall's normal: the reaction at its edge there.
    * Along a wall, the tension in each part between two of its joints is found by statics from either end, and the greater is taken. It is taken as not less than nought: a compression, which helps, is not worked.
    * The tension is found at each height, and pairs with that height's moments (interpretation 297).
302. **The bars of each face.**
    * The walls fall into three groups: the side walls (which the dividing walls meet), the end walls and the dividing walls.
    * Each face's bars in each direction are uniform over a group, and the greatest demand of any point in the group governs them. Extra bars at the corners over a lighter field are not worked (a note says so).
    * The vertical bars are outermost, the horizontal bars inside them.
    * Each face's bars are chosen as follows:
      * the sizes are 10 to 25 mm, none larger than an eighth of the thickness (IS 456 Cl. 26.5.2.2);
      * for each size, the widest spacing is taken, in 10 mm steps from 100 mm to 3 d or 300 mm (Cl. 26.3.3(b)(1)), that passes every point at collapse and in service, the least steel and the shear;
      * of those, the one with the least steel is taken.
    * Each face is first designed against the far face's least steel, then checked again with the far face's bars as chosen.
    * Shear is checked at the base, on the vertical bars in tension there, and at the joints, on the horizontal bars. It is checked without shear reinforcement by IS 456 Cl. 40.2, with Table 19 and Cl. 40.2.1.1's k for a slab: tau_v = V_u / (b d) <= k tau_c. The direct tension's effect on tau_c is not worked.
303. **The floor.**
    * The floor rests on the ground. Its weight and the liquid's go straight to the ground, and it is not designed as a slab spanning between the walls.
    * It has two meshes, top and bottom, both ways. Each is the least steel of its surface zone, in the lightest size and spacing within 3 d and 300 mm.
    * The two meshes together are checked for the walls' thrust across the floor as direct tension, at collapse and for the crack width.
    * At the walls' feet, the floor's edge takes the wall's base moment, with its shear as tension. Under a dividing wall, the floor is continuous and takes half the moment on each side.
    * Where the mesh alone does not pass, extra bars of one size go between the mesh's bars. Their run is found as follows:
      * the moment spreads into the floor as into a beam on an elastic foundation: M = M_0 e^(-lambda x) (cos lambda x + sin lambda x), with lambda = [k_s / (4 E_c I)]^(1/4), k_s entered and E_c the short-term modulus;
      * the bars run from the wall's face to where that moment falls to the mesh's share, then on by d or 12 phi, and not less than L_d (IS 456 Cl. 26.2.3.1 with 26.2.1, the general rule for curtailment).
    * Against the groundwater's uplift, the floor's own weight must exceed the uplift on it by 1.2: gamma_c t_f / (gamma_w h_u) >= 1.2. The floor does not span against the uplift. Where its weight falls short, a warning asks for a raft or for relief under the floor; neither is designed.
304. **Flotation and the ground.**
    * Flotation: the empty tank's weight, against the uplift on the floor gamma_w h_u A_f with the groundwater at its highest (entered), at least 1.2, as commonly taken.
      * The weight counts the walls, the floor, the roof and the earth on the floor's projection beyond the walls.
      * The earth's friction on the walls is not counted.
    * The net pressure on the ground of the full tank is checked against the safe bearing pressure (entered).
      * The whole weight counts the walls, the floor, the roof with its imposed load, the liquid and the earth on the projection.
      * It is taken over the floor's plan, less the weight of the earth dug out, gamma D, with D from the ground to the floor's underside.
      * The pressure is taken as uniform under the rigid floor. The groundwater's relief of the full tank is not taken.
305. **The detailing and the take-off.**
    * The bars are arranged as the detailing module describes:
      * the vertical bars stand on the floor's bottom mesh with their feet along it: an outer wall's inner bars outward to the floor's edge, its outer bars inward by L_d, and a dividing wall's away from it on each side by L_d;
      * at the corners, the inner horizontal bars cross the meeting wall and turn along its outer face by L_d, and the side walls' outer bars turn round the corners and lap with the end walls';
      * the floor's extra bars under an outer wall are turned up its outer face.
    * Runs longer than the 12 m stock are lapped by 2 L_d, not less than 30 phi (IS 456 Cl. 26.2.5.1(c), the bars being in direct tension), and the laps are staggered.
    * The schedule is the whole tank's walls and floor.
    * The quantities are:
      * the concrete of the walls and the floor;
      * the formwork of both faces of every wall and of the floor's edges;
      * the steel from the schedule;
      * the levelling course, excavation and backfill (interpretation 121).
    * The member's length is the tank's outside length across the compartments.

### Rectangular water tank: to cross-check against a printed copy

* The clause numbers of IS 3370 (Parts 1 and 2):2009 for each provision cited to a Part as a whole: the leanest grade M 30, the cover of 45 mm, the widths of the cracks, the stress limit, the least steel and its zones, flotation, and the testing for watertightness before backfilling.
* The least steel (interpretation 299):
  * the ratios 0.35 and 0.24 per cent for deformed bars, and 0.64 and 0.40 for plain bars;
  * the 15 m limit, and which of the tank's dimensions it applies to;
  * the zones: half the thickness, not more than 250 mm, and 100 mm at the bottom of a floor on the ground;
  * whether a thin section takes its least steel in one layer.
* Part 2's annex on crack widths: the stiffening in flexure and in direct tension, the factor 1.5 for a limit of 0.1 mm, and the steel's stress limit 0.8 f_y (interpretation 298).
* The modular ratio for the crack widths (interpretation 298): E_c halved for creep, against E_c / (1 + theta) with a creep coefficient.
* The partial factor on the liquid at collapse: 1.5 as for an imposed load, against 1.4 or 1.2 that some texts take for a liquid's pressure known closely (interpretation 300).
* The earth at rest on a wall held at its corners, and whether a backfill compacted against the wall should take a higher coefficient (interpretation 300).
* The factor against flotation, 1.2 as commonly taken, and whether the earth's friction on the walls may be counted (interpretation 304).
* Shear with direct tension: whether tau_c is to be reduced for the tension. IS 456 Cl. 40.2.2 gives an increase for compression only (interpretation 302).
* A fixed base on a floor taken as rigid, and the floor's rotation left out of the walls (interpretations 296, 303).
* Part 4's tables against the walls solved together, for a single panel. The kernel's tests compare a long wall's middle and a square box with classical solutions (interpretation 296).

### Circular water tank, engine 1.0.0: clauses taken

A tank resting on the ground (`circular_tank`): a ground service reservoir or a sump of a circular plan. A reservoir of two or more compartments is as many tanks alike, the members of one design (D99). It designs the wall, the floor, and a dome with its ring beam. A flat roof is designed with the slab elements; here it only holds the wall's top or rests on it. The provisions the tank shares with the rectangular tank are the same code (`tank_sections.py`), and their interpretations (297 to 300, 302 to 304) hold for both.

| Clause | Subject | Where |
|---|---|---|
| IS 3370 (Part 1) | M 30, the leanest reinforced concrete retaining a liquid | `is3370.LEAST_GRADE`, check `grade` |
| IS 3370 (Part 1) | the unit weight of the liquid, 9.81 kN/m3 for water (entered) | input `liquid_kn_m3` |
| IS 3370 (Part 1) | safety against flotation of the empty tank, at least 1.2, as commonly taken (interpretation 304) | `tank_sections.FLOTATION`, check `flotation` |
| IS 3370 (Part 2) | the cover to every bar, 45 mm, the dome's bars at mid-thickness within it | `is3370.LEAST_COVER`, checks `cover`, `dome_cover` |
| IS 3370 (Part 2) | the width of the cracks allowed: 0.2 mm, or 0.1 mm for an aggressive liquid or exposure | checks `*_crack`, `ring_crack`, `floor_tension_crack` |
| IS 3370 (Part 2), its annex on crack widths | the concrete's stiffening between the cracks in flexure and in direct tension (interpretation 298) | `is3370.crack_width` |
| IS 3370 (Part 2) | the bars' stress in service not above 0.8 f_y | `is3370.STEEL_STRESS`, checks `*_stress`, `ring_stress` |
| IS 3370 (Part 2) | the least steel of each surface zone in each direction, and the zones (interpretation 299) | `is3370.surface_zones`, `least_steel`, checks `*_least` |
| IS 3370 (Part 4) | the wall as a cylindrical shell, fixed or hinged at the base, by the theory of its tables for circular tanks; its tables are not read (interpretation 306) | `shells.solve` |
| IS 456 Cl. 6.2.3.1 | E_c = 5000 sqrt(f_ck), halved for the crack widths (interpretation 298) and the dome's buckling (interpretation 308) | `is3370.long_term_ratio`, `design_dome` |
| IS 456 Table 18 | gamma_f = 1.5 on the liquid, the earth and the roof's loads at collapse (interpretation 300) | `tank_sections.GAMMA_F` |
| IS 456 Cl. 38.1, Annex G-1.1(b), (c) | flexure with direct tension at collapse, the moment about the bars within the limiting moment (interpretation 297); the ring beam's and the floor's direct tension at 0.87 f_y (interpretations 309, 310) | `is3370.tension_steel`, checks `*_collapse`, `*_mlim`, `ring_collapse`, `floor_tension` |
| IS 456 Cl. 39.3 | the concrete alone in compression, 0.4 f_ck: the wall in ring compression and the dome (interpretations 307, 308) | checks `ring_compression`, `dome_stress` |
| IS 456 Annex F | a_cr and the width's form (interpretation 298) | `is3370.a_cr`, `crack_width` |
| IS 456 Cl. 40.2.1.1, Table 19 | shear at the wall's foot without shear reinforcement, with the slabs' factor k (interpretation 302) | `tank_sections.shear_of`, checks `*_shear` |
| IS 456 Cl. 26.3.3(b)(1) | the wall's and the floor's bars not more than 3 d nor 300 mm apart | `tank_sections.LONGEST_SPACING`, checks `*_spacing` |
| IS 456 Cl. 26.3.3(b)(2) | the dome's bars not more than 5 d nor 450 mm apart, d to its mid-thickness (interpretation 308) | check `dome_spacing` |
| IS 456 Cl. 26.3.2 | the ring beam's bars at least phi, and the aggregate's size and 5 mm, apart clear (interpretation 309) | check `ring_spacing` |
| IS 456 Cl. 26.5.2.1 | the dome's least steel, 0.12 per cent of its section each way (interpretation 308) | `DOME_LEAST`, check `dome_least` |
| IS 456 Cl. 26.5.2.2 | no bar larger than an eighth of the thickness | `tank_sections.sizes_for`, `design_dome` |
| IS 456 Cl. 26.5.1.5 | the ring beam's links (interpretation 309) | `design_ring` |
| IS 456 Cl. 26.2.3.1, 26.2.1 | the extra bars at the wall's foot and the floor's edge carried d or 12 phi beyond where they are no longer needed, and not less than L_d (interpretations 303, 307) | `design_vertical`, `tank_sections.edge_bars` |
| IS 456 Cl. 26.2.5.1(c) | laps of bars in direct tension, 2 L_d and not less than 30 phi (interpretation 311) | `circular_tank_detailing` |
| IS 2502 | the schedule's bends and cutting lengths (interpretation 76) | `circular_tank_detailing.bar_schedule` |
| IS 875 (Part 1) | the unit weights of the concrete and the earth (entered) | inputs |
| IS 875 (Part 2) | the dome's imposed load not less than a curved roof's without access, as commonly published (interpretation 308) | `design_dome`, check `dome_imposed` |

### Circular water tank: interpretations

306. **The wall analysed as a cylindrical shell.**
    * IS 3370 (Part 4)'s tables give a circular wall's ring tension and vertical moment at tenths of its height, for a fixed or hinged base and a free top, by the parameter H^2 / (D t). They come from the classical theory of thin cylindrical shells under an axisymmetric pressure. The engine solves the same theory exactly (`engineering/shells.py`) for any height and pressure, rather than reading the tables or interpolating in them.
    * The equation is D w'''' + (E t / R^2) w = p, with D = E t^3 / [12 (1 - nu^2)] and Poisson's ratio 0.2. R is the radius of the wall's mid-surface, and the pressures are taken on it. With one material and one thickness, the forces do not depend on E.
    * The height is cut where a pressure steps or bends: the liquid's surface, the ground and the groundwater. In each part, w is the pressure carried by the rings alone, p R^2 / (E t), plus four waves, two decaying from each end of the part, e^(-beta s) (A cos beta s + B sin beta s), with beta^4 = 3 (1 - nu^2) / (R t)^2. Their constants follow from the conditions at the foot and the top and from w, w', w'' and w''' continuous between the parts, solved as one set of equations.
    * The foot is fixed (w = w' = 0) by a floor taken as rigid, hinged on it (w = M = 0), or free to slide on it (M = Q = 0). The floor's own turning under a fixed foot's moment is not worked back into the wall, which gives the greater moment at the foot.
    * The top is free (M = Q = 0) under a dome on its ring beam, under a roof slab resting on the wall, or with no roof. A roof slab tied to the wall holds its top from moving, but not from turning (w = M = 0). The tie's greatest pull is given, in service and at collapse, for the slab's design.
    * The forces follow from w:
      * the ring tension N = E t w / R;
      * the vertical moment M = -D w'', positive with the outer face in tension;
      * the shear Q = dM/dx;
      * the ring moment nu M, which puts the same face in tension as the vertical moment.
    * The forces are read at 120 equal parts of the wall's height, a multiple of every number of bands.
    * The joint of a hinged or sliding foot is not designed. A note gives a hinged joint's radial shear at collapse, for its dowels or key. A sliding joint's floor takes no thrust from the wall.
    * The kernel is tested against Timoshenko's long tank with a fixed and with a hinged foot, the short wall as a cantilever and as a propped cantilever, the whole wall's equilibrium, and superposition and continuity at a step. The hand check integrates the equation step by step by Runge-Kutta, an independent method.
307. **The wall's bars.**
    * The hoop bars are outermost on both faces, in one to six bands of equal height up the wall. A band's bars are alike on both faces and over its height.
    * A band is designed for every point within it, in each case and at each height read: the ring tension N with the ring moment nu M on each face. A ring compression is taken as no tension.
    * Both faces share the ring tension. Each face is checked with its own moment and the other face's bars as the far layer, so the far face's bars count in the width of the cracks in direct tension (interpretations 297, 298).
    * For each size, the widest spacing at which both faces pass is taken, in 10 mm steps from 100 mm to 3 d or 300 mm; of those, the one with the least steel. Where none passes, the largest size at 100 mm is taken, with a warning.
    * The vertical bars are inside the hoops, uniform round each face. They are designed for the vertical moment alone: the wall's own weight, a compression, is not counted.
    * Where a face's moment at the foot is the greatest on the wall, the foot's zone is the height up to which the moment falls from it. The main bars are designed for the points above the zone.
    * Where the main bars do not pass the points within the zone, extra bars of one size go between them, the smallest that passes. They run from the floor to the height above which the main bars alone pass, the next height read, then on by d or 12 phi, and not less than L_d (IS 456 Cl. 26.2.3.1, 26.2.1).
    * The shear at the foot is checked on the face in tension there (by the moment at the foot for a fixed foot, just above it for a hinged one), without shear reinforcement, as in interpretation 302. A sliding foot takes no shear.
    * Each face's vertical bars are designed against the far face's least steel, then checked again with the far face's bars as chosen.
    * Where the empty tank's earth puts the wall in ring compression, the concrete alone is checked at collapse: 1.5 N / t within 0.4 f_ck, IS 456 Cl. 39.3's share of the concrete in a short column, as commonly taken. The steel is not counted, and the wall's buckling under the ring compression is not worked.
308. **The dome.**
    * The dome is a spherical cap springing from the wall's mid-surface. Its rise is a tenth to a fifth of its span (entered). Its radius a = [(l/2)^2 + h^2] / (2 h) and the angle of its foot from the crown follow.
    * Its forces are by the membrane theory, under its weight and finishes g per unit of its surface and an imposed load q per unit of its plan, compression negative:
      * N_phi = -g a / (1 + cos phi) - q a / 2;
      * N_theta = g a [1 / (1 + cos phi) - cos phi] - (q a / 2) cos 2 phi.
    * With its foot at no more than 44 degrees from the crown, the dome is in compression both ways throughout, and no tension is worked in it.
    * The bending near its foot, where the ring beam holds it, is not worked. A note asks for the dome to be thickened there and given bars, as is customary.
    * The greatest of N_phi at the foot and N_theta at the foot and the crown is checked at collapse on the concrete alone, within 0.4 f_ck (IS 456 Cl. 39.3).
    * Buckling: the pressure at collapse 1.5 (g + q) must be within a quarter of the classical critical pressure of a sphere (Zoelly's), p_cr = 2 E t^2 / [a^2 sqrt(3 (1 - nu^2))]. E is the long-term modulus E_c / 2, for the creep. The quarter allows for the shell's imperfections, as commonly taken for concrete domes.
    * The imposed load is entered. It is checked to be not less than IS 875 (Part 2)'s for a curved roof without access, as commonly published: (0.75 - 0.52 gamma^2) kN/m2 with gamma = h / l, the rise over the span, and not less than 0.4. For the domes allowed (the chord from the springing to the crown sloping 11 to 22 degrees), this is 0.73 to 0.74 kN/m2.
      * The engine as first built took 52 for 0.52, which gives the 0.4 for every dome allowed. It was corrected before the engine was released.
    * The bars are one mesh both ways at mid-thickness, with as much steel meridionally as round the dome:
      * the least steel of a slab, 0.12 per cent of the section each way (IS 456 Cl. 26.5.2.1);
      * in T10 or T12, not more than an eighth of the thickness;
      * at the widest spacing within 5 d and 450 mm (Cl. 26.3.3(b)(2)), with d to mid-thickness;
      * with the cover to the bars at mid-thickness at least IS 3370's 45 mm.
309. **The ring beam.**
    * The dome's thrust at its foot, H = -N_phi cos phi_0, pulls the ring beam outward all round. The ring beam takes it alone, as a tie: T = H R in service, R being the wall's mid-surface radius. The wall's top beneath it is free, and the ring beam's hold on the dome's foot and the wall's top is not worked.
    * Its bars go round its section, an even number and at least four. One is at each corner and the rest along its sides in proportion to their lengths, alike on opposite sides, inset by the cover and the links.
    * They are checked for:
      * the tension at collapse at 0.87 f_y (IS 456 Cl. 38.1);
      * the width of the cracks in direct tension, with IS 3370's stiffening, and a_cr midway across the widest gap between neighbouring bars;
      * the stress in service, within 0.8 f_y;
      * the clear spacing (Cl. 26.3.2): at least phi, and the aggregate's size (20 mm) and 5 mm.
    * For each size, 12 to 25 mm, the fewest bars that pass are taken; of those, the least steel. Where none passes, the most bars of the largest size that fit are taken, with a warning.
    * The links are 10 mm at 0.75 d or 300 mm, whichever is less (Cl. 26.5.1.5), as for a beam. No shear is worked in the ring.
    * The ring beam's own weight and the dome's bear on the wall and the floor.
310. **The floor's tension.**
    * A fixed or hinged foot pulls the floor's edge outward all round by the wall's shear there, V_0. Across the disc, this is a uniform direct tension, the same both ways: N = V_0, the plane stress of a disc pulled evenly at its edge.
    * The greatest outward V_0 of the cases is taken. An inward thrust, a compression, is not worked, and a sliding foot puts no thrust in the floor.
    * The two meshes together must carry the tension at collapse, at 0.87 f_y. Its cracks in direct tension are checked at each mesh's inner layer, the other mesh counting.
    * Where the meshes do not pass at the least steel, both are raised by a tenth at a time, up to 25 times. A warning is given where even that does not pass.
    * At the wall's foot, the floor's edge takes the base moment with this tension (interpretation 303).
311. **The detailing and the take-off.**
    * The hoop bars are outermost on each face: rings at the band's spacing or closer, the first half a spacing above the band's foot.
      * A ring is in as many lengths of the 12 m stock as it needs, each joint lapped by 2 L_d and not less than 30 phi (IS 456 Cl. 26.2.5.1(c), the bars being in direct tension).
      * The laps of neighbouring rings are staggered round the wall.
    * The vertical bars are inside the hoops, spaced round each face at their spacing or closer.
      * With the wall fixed at the floor, they stand on its bottom mesh: the inner face's with their feet outward to the floor's edge, and the outer face's with their feet inward along it by L_d, as at a rectangular tank's outer wall. Any extra bars at the foot are alike.
      * Hinged on the floor or free to slide on it, they stop at the joint.
      * Under a dome, they run on into the ring beam.
    * The floor's meshes are straight chords both ways with the cover at the floor's edge, scheduled at their mean length. Any radial extra bars at the wall's foot are spaced along its inner face at the mesh's spacing: the top ones turned up the wall's outer face by L_d, the bottom ones run to the floor's edge.
    * The dome's mesh is at mid-thickness. Each bar is an arc across the dome at its offset, its ends run into the ring beam by L_d, and it is scheduled at its mean length. Where longer than the stock, the bars are lapped by L_d and not less than 30 phi, since they carry no tension that is worked.
    * The ring beam's bars are rings at its mean radius, lapped as the hoops, with closed links.
    * The quantities are:
      * the concrete of the wall, the floor, the dome and the ring beam;
      * the formwork of both faces of the wall, the floor's edge, the dome's soffit, and the ring beam's sides and its soffit beyond the wall;
      * the steel from the schedule;
      * the levelling course, a disc wider than the floor by its margin;
      * the excavation from the ground to the levelling course's underside, an exact frustum of a cone with the working space and the side slope;
      * the backfill: the pit less the levelling course, the floor, and the wall with the space it encloses up to the ground (interpretation 121).
    * The member's length is the tank's outside diameter.

### Circular water tank: to cross-check against a printed copy

* The clause numbers of IS 3370 (Parts 1 and 2) for each provision cited to a Part as a whole, as for the rectangular tank.
* IS 3370 (Part 4)'s tables for circular tanks against the shell solved exactly (interpretation 306):
  * the ring tension and the moment at tenths of the height, for a fixed and a hinged base with a free top, at the tabulated values of H^2 / (D t);
  * whether the tables take D to the inside face or to the mid-surface (the sheet gives the parameter with D to the mid-surface), and the Poisson's ratio they assume.
* IS 875 (Part 2)'s imposed load on a curved roof (interpretation 308): the form (0.75 - 0.52 gamma^2) kN/m2, the coefficient 0.52, gamma = h / l for a dome, and the least of 0.4.
* The dome's buckling: a quarter of the classical pressure, with the long-term modulus E_c / 2, against the factors that texts on concrete shells give (interpretation 308).
* The dome's least steel as a slab's, 0.12 per cent, rather than IS 3370 (Part 2)'s least steel of its surface zones: the dome holds no liquid (interpretation 308).
* The ring beam's cracks in direct tension by the expression for a wall's section, with a_cr midway across the widest gap; and whether the limit of 0.2 mm applies to a member that does not retain the liquid (interpretation 309).
* The hoop bars alike on both faces, the ring tension shared, rather than each face designed apart (interpretation 307).
* The wall in ring compression on the concrete alone at 0.4 f_ck, with its buckling not worked (interpretation 307).
* The earth at rest on the wall, K_0 = 1 - sin phi': a ring held by its hoops does not yield (interpretation 300).
* IS 456 Cl. 26.2.3.2's conditions for stopping bars in a tension zone are not checked where the extra bars at the wall's foot and at the floor's edge stop. They are: the shear there within two-thirds of the section's, more stirrups, or the continuing bars twice the area needed (interpretations 303, 307). The same holds for the rectangular tank's floor.
* The floor's thrust as a uniform tension across the disc: the floor is taken as rigid in its plane, and the ground's friction under it is not counted (interpretation 310).

## IS 1200, Method of measurement of building and civil engineering works; CPWD analysis of rates (estimation, EST-001 to EST-003)

| | |
|---|---|
| Publisher | IS 1200: Bureau of Indian Standards, in parts by trade (Part 1 earthwork, Part 2 concrete work, Part 5 formwork, and so on). Analysis of rates: Central Public Works Department (Delhi Analysis of Rates, published with the Delhi Schedule of Rates); state departments publish their own schedules and analyses in the same form. |
| Status | IS 1200 parts are current in their latest revisions; the edition of each part was not checked. Schedules of rates are revised every year or two by each department. |
| Used by | estimation module (`app/modules/estimation/domain/`): measurement, rate analysis, abstract of cost; the footings' earthwork (`app/modules/structural/domain/earthwork.py`) |
| Not shipped | No schedule of rates and no analysis is shipped: schedules are copyright of their departments and go out of date. An organisation imports its own (CSV or Excel, format in `docs/modules/08-estimation.md`); the test and walkthrough schedules are made up and say so. |

### Estimation: interpretations

111. **Measurement.** Each line is number x length x breadth x depth, a blank dimension not entering the product, so one form serves numbers, lengths, areas and volumes. Each line's quantity is rounded to 0.01 of the item's unit, half up, and the item's quantity is the sum of its lines; a deduction is a negative line. Dimensions are taken as entered. This follows the general rules repeated in the parts of IS 1200 (dimensions to the nearest 0.01 m; areas and cubic contents worked out to the nearest 0.01 m2 and 0.01 m3), applied to every unit alike.
112. **Rate analysis**, in the CPWD form: cost = materials + labour + plant and carriage + sundries; water charges are a percentage of the cost (default 1); overheads and profit a percentage of cost plus water charges (default 15); the rate is the total divided by the quantity of the item the lines produce, rounded to 0.01 (a paisa). Each line's amount is quantity x rate rounded to 0.01. The percentages are inputs, since departments and years differ.
113. **Abstract of cost.** Each item's amount is its quantity x rate rounded to 0.01. Percentage additions (contingencies, work-charged establishment, a cost index, a tax) are each taken on the cost of the items, not compounded, each rounded to 0.01; the total is the sum, and the figure carried ("say") is the total rounded to the rupee, half up. A department that compounds an addition (a tax on cost plus contingencies, say) enters the compounded percentage.
114. **Quantities from designs.** An item may take concrete (m3), formwork (m2) or reinforcement steel (kg) from a design of the same project, and from a footing its levelling course, excavation and backfill (m3, interpretation 121): the design's own take-off, as its report states it, not a re-measurement to IS 1200. The design's revision and value are recorded when the link is made or refreshed; a later revision of the design, or a change of its value, marks the item stale, and a stale estimate is not issued. Units convert by factor: m3 and m2 to themselves, kg to kg, tonne (0.001) or quintal (0.01), whatever the schedule's spelling (cum, sqm, MT, qtl); a unit that does not convert from the design's is refused. The quantity is rounded to 0.001 of the item's unit.
115. **Money** is worked in exact decimals (a rate entered as 96.75 is taken as exactly 96.75), and schedule rates, analysed rates and totals are stored in paise (integers). Amounts are not re-rounded once computed, so the workbook's live formulas (`ROUND(quantity * rate, 2)`) reproduce the PDF to the paisa.
116. **Issue.** An estimate is issued by someone other than its preparer (unless the organisation allows self-approval, as for designs); an issued estimate is not changed but revised, as R+1.
117. **Progress against the estimate** (measurement book, EST-004). An item's quantity measured to date is the sum of its entries; checked to date, of the entries checked. The balance is the estimated quantity less the quantity measured, not below zero; the excess is the quantity measured beyond the estimated, not below zero. The percentage done is to 0.1 and not given for an item estimated at nothing. Values are quantity x the item's rate in the estimate's current revision, to the paisa. Whether an excess is within a deviation limit is not judged: departments set their own limits.
118. **The measurement book.** Entries are recorded against an estimate once issued (issued now, or a revision of an issued one), on items of its current revision, dated no later than tomorrow (time zones), and measured by the rules of interpretation 111. An entry is checked by someone other than the one who measured it (unless self-approval is allowed); a checked entry is neither changed nor deleted, and an error in it is put right by a further entry, which may be a deduction. Entries are numbered in order within the estimate. An estimate with entries is not deleted. An item taken out of a later revision keeps its entries, shown apart and valued at nothing until it is put back.
119. **Bills** (running account and final, EST-005). A bill pays the entries of the measurement book checked on or before its date and not paid by an earlier bill. For each item, the quantity up to date is the sum of the entries paid by this bill and the earlier ones, and the amount up to date is that quantity at the rate of the estimate as now issued, to the paisa; what earlier bills paid is taken from the last bill passed, as it was passed, so a change of rate in a revision is settled in the next bill (the difference on the quantity already paid) rather than by rewriting a bill already paid. An item taken out of the estimate stays at the rate it was last billed at. The value up to date is the sum; the tender premium is a percentage of that value (positive above the estimate, negative below), to the paisa; this bill is the total up to date less the total of the last bill passed. Deductions (security deposit, income tax, labour cess and the like) are each a percentage of this bill, to the paisa, not compounded; the net is this bill less the deductions, paid rounded to the rupee and given in words by the Indian grouping (lakh, crore). Rounding is half up by size: a negative amount rounds as its positive would. A bill is prepared on an issued estimate (not while a revision is being made), one draft at a time, dated no later than tomorrow and not before the last bill passed; a draft follows the book until it is passed, by someone other than its preparer (unless self-approval is allowed), when its figures and the entries it pays are fixed. A bill that pays nothing (no new entries and no change of rate) is not passed. A final bill must pay every entry not yet paid; once it is passed the book is closed: no entry is recorded and no further bill prepared. Advances, secured advances, price variation, recoveries of materials issued and the withheld amounts of a deviation statement are not modelled.
120. **Basic rates from a schedule** (EST-006). A line of a rate analysis may take its rate from an item of a schedule of rates (a basic rate of a material, labour or carriage); it keeps the item's code and the schedule's title, and a rate typed over it keeps the code but drops the title. Repricing from another schedule (a new year's) matches each coded line to the item of the same code in that schedule, ignoring case and surrounding spaces, and takes its rate if the units agree: the same after lower case, without spaces and dots, and with common spellings read alike (cum and m3, MT and t, Nos and each, RMT and m, day and days, hour and hrs, litre and ltr); a blank unit on either side agrees. A code the schedule does not hold, or of a unit that does not agree, is reported and its line left as it is; no unit is converted, since a basic rate per bag is not a rate per tonne without the bag's weight. The analysis is then worked out again by interpretation 112, its quantities and percentages unchanged. The changes are shown before they are saved. An estimate's item priced from an analysis keeps the rate it was taken at until it takes the analysis's new one (interpretation 213); one priced from a schedule keeps its rate.
121. **Earthwork of footings** (EST-007). An isolated, combined or strap footing reports a levelling course of plain concrete under each pad, 75 mm thick and 150 mm wider all round than the pad. Given the founding depth (from the ground to the underside of the footing, which is the top of the levelling course), it also reports the excavation and the backfill. The excavation is each levelling course's plan taken from the ground to its underside, with vertical sides and no working space; a strap, between the levelling courses of its pads (and past a short pad 2), is dug as a trench of its own width down to the founding level. The backfill is the excavation less the levelling course, the footing's concrete, and each column below the ground, a column measured from the top of the concrete under it: the pad, or for both columns of a strap footing the strap where it is deeper. A founding depth less than the footing's depth (the deepest of the pads and the strap) is flagged as a warning, and the excavation and backfill are then not measured. Figures are to 0.001 m3. Not taken: working space, side slopes or shoring, dewatering, lift and lead, disposal of the surplus, the soil's classification, and the fill or gap that keeps a strap off the soil; they depend on the site and the department's schedule, and the estimator adds them as measured items. The 75 mm and 150 mm are common practice, not a clause; since EST-011 they are inputs, with a working space and side slopes (interpretation 214).
122. **Revisions and the comparative statement** (EST-008). Each revision of an estimate is recorded as it is issued: its document and the figures worked out from it, never worked out again, so it can be printed and compared as it was. An estimate issued before the history was kept has its current revision recorded when it is next revised; earlier ones are reported as not kept. Two revisions are compared item by item, items being matched by their identifier in the document, which an item keeps from revision to revision (as the measurement book relies on): the later revision's items in its order, then those it omits. An item's excess is the rise in its amount, its saving the fall; quantities and rates are compared only where the unit is the same (after the common spellings, cum and m3 alike), and a change of unit shows both without a difference. Additions are matched by label, ignoring case and spacing. The change of the figure carried is also given as a percentage of the earlier one, to 0.01, half away from zero. A draft is compared as it stands. Reasons for each deviation are not asked for: the notes of each revision carry them. An estimate that has been issued is not deleted, even as a revised draft.
213. **Rates offered from a changed rate analysis** (EST-010). An estimate item priced from a rate analysis (its rate source names the analysis) is offered the analysis's rate whenever it differs from the item's rate, to the paisa, and the units agree as in interpretation 120: the analysis may have been repriced from a new schedule, or edited. The item keeps the rate it shows, and the amount and abstract are worked out on it, until it takes the rate offered or the estimator types the rate to keep, which makes it an entered rate. A draft with a rate offered is not issued, as with a design quantity revised since (interpretation 114): the issuer must not issue a rate the organisation's own analysis no longer gives without someone having chosen it. Only the organisation's own analyses are looked at: one since deleted, or of another organisation (an estimate imported from another organisation's archive), leaves the rate as it is, offered nothing, as a deleted schedule does. An analysis whose unit no longer agrees with the item's is reported with its rate and unit and not offered, since no unit is converted. An issued estimate shows the rates offered but keeps its own; a revision opened from it is offered them. A revision recorded as issued keeps no offers. The rate offered is the analysis's rate as saved, to the paisa; nothing is worked out anew.

214. **The levelling course, working space and side slopes as inputs** (EST-011). Every element that reports earthwork (the isolated, combined, strap and trapezoidal footings, the pile caps on a rectangle or three piles, and the cantilever and counterfort walls) takes four inputs: the levelling course's thickness t (75 mm by default, 0 to 300, 0 for none), how far it reaches beyond the concrete all round m (150 mm, 0 to 1000; nil without a course), the working space w at the bottom of the excavation beyond the levelling course all round (0, up to 3000) and the slope s of the excavation's sides, horizontal to 1 vertical (0 for vertical, up to 3). The defaults give interpretation 121's figures unchanged. Each pit is the levelling course's plan (with none, the concrete's own plan) widened by w at its bottom, the underside of the course, f + t below the ground for a founding depth f, and by w + s y at y above that; a convex plan is widened with mitred corners, as a pit's sides are set out. A strap's trench is the strap's own plan widened by w at the founding level, sloping the same, from pad 1's face to pad 2's and past a short pad 2; where the trench and the pits meet or the pits' slopes cross, the ground is dug once: the excavation is the volume of their union, worked out exactly (the union's area is a quadratic in the depth between the depths where the union changes form, which are the bottoms and where two parts' sides meet, so Simpson's rule on each piece is exact). The backfill is the excavation less the levelling course, the concrete and the columns below the ground, as before. Kept as they were: the trapezoidal footing's course is the rectangle of its length by the mean width, each widened by m, so its pit is that rectangle too; a wall's pit runs all round the panel, its ends included. A wall's shear key passes through the levelling course: the course is left out where the key is, for min(a, t) of a key a deep, and its trench is dug the rest, max(a − t, 0), the key's width with vertical sides. Working space and slopes are given for the whole excavation; benching, shoring, stepped sides, sloped sides of a different slope on each face, and pits that share only part of a side by a trench of another depth are not modelled, and a site with these is measured as an item. The pit's widening by the side slope is the site's choice from the soil and depth (IS 3764 is commonly cited for safety in excavation); no slope is checked against the soil.

215. **A reason against each deviation of a revised estimate** (EST-012). A revision's document carries the reasons for its own deviations from the revision before it, by item: an item added, an item omitted, or an item whose quantity, rate, unit or amount changed (as interpretation 122 matches and compares them), each with at most 1000 characters of text. The deviations are worked out, as the estimate is edited, from the revision before as recorded when it was issued against the revision as it now stands, and listed with a field for each reason; a reason left blank is none, and one for an item that neither revision has is dropped when saved. A reason given for an item that is edited back to its earlier figures is kept but not shown, since the item no longer deviates. A revision opened from an issued one starts with no reasons: those recorded explained the revision before. The count of deviations without a reason is reported in the editor and when it is issued, but issue is not refused (D81): whether a change needs a written reason, and from whom, is the department's rule, not the estimate's. The comparative statement of revisions a and b shows against each line that deviates the reasons the revisions after the earlier one, up to and including the later one, gave for that item, in order: over one revision the reason alone; over more, each after its revision ("R2: ...; R3: ..."); a revision not kept (issued before the history was kept) gives none. A reason given in an intermediate revision for a change the later one undoes is still shown, if the line deviates between a and b for any reason. A deviating line with no reason prints "No reason recorded." Archives carry the reasons with each revision; an archive from before EST-012 has none.

### Estimation: to cross-check against a printed copy

* The IS 1200 clause numbers of the rounding rules in each part used (Parts 1, 2 and 5 at least), and whether any part asks for a different rounding of a quantity in kg or in numbers.
* IS 1200 (Part 1), earthwork: whether excavation for foundations is measured to the outline of the levelling course or with a working space beyond it, and its rule for a trench narrower than a footing (interpretation 121).
* IS 1200 (Part 1), earthwork: how a working space and side slopes are measured, whether as part of the excavation (as interpretation 214 now takes them when entered) or as separate items, and whether the department's schedule pays for the extra excavation and refill; IS 3764's guidance on the slopes and working space for a depth and soil (interpretation 214).
* The CPWD analysis's order of percentages (water on cost; overheads and profit on cost plus water) against the current Delhi Analysis of Rates, and whether 1 and 15 percent are still its figures.
* The CPWD Works Manual's form of the comparative statement of a revised estimate: whether the reasons for the deviations take a column of their own, and whether a reason is asked for every item or only for those above a share of the estimate (interpretation 215 asks for none and reports each without one).

## Standards library: how references are read (STD-001 to STD-003)

The library implements no clause of any code. It reads the references the engines write, files them, and holds the organisation's register; this section records how. The register's entries for the standards above are its built-in register (`app/modules/standards/domain/catalogue.py`), with the status recorded here: IS 456:2000 current, reaffirmed 2021, amendments 1 to 6; every other entry "not checked" until the organisation confirms it.

### Standards library: interpretations

123. **References and clauses.** A reference is a standard, then its clauses. The standard is a designation (`IS 456`, `SP 16`, a part in brackets: `IS 875 (Part 1)`, `IS 1893 (Part 1/Sec 2)`), a colon and the year of the edition; one written without a year (`IS 1200 (Part 2)`) is that entry of the register, whose edition is not yet confirmed, and is cited as a whole. Its clauses follow after a comma, separated by commas or "and": `Cl. N`, `Table N`, `Fig. N`, `Annex X` or `Annex X-n`, `Section N`. A bare number takes the kind before it (`Cl. 26.2.3.1, 26.2.1` cites two clauses; `Tables 12 and 13` two tables), and a bare annex clause (`D-1.7`) follows its annex. A sub-clause in brackets (`(b)`, `(c)(1)`) and a note (`Note 1`) are details of the clause, not clauses of their own: `Cl. 26.5.1.1(b)` is filed under Cl. 26.5.1.1, with (b) shown where it is cited. Labels (`Input`, `Selected`, `Statics`, `Practice`) and anything the parser cannot read in full cite nothing; nothing is guessed. A clause belongs to its edition: a note on IS 456:2000, Cl. 26.5.1.1 does not carry to another edition. Clauses sort in the code's order: clauses by number, then tables, figures, annexes and sections. The index of the clauses the engines cite is generated from the engines' source (every reference, and every bare clause, filed under the element whose file it is in) and from each element's default design (for clauses reached through another element's functions), with the titles of the steps and checks that cite them; a test fails when it is out of date, so it cannot fall behind the engines. A design cites a clause if its calculation as last saved does; a design saved by an earlier engine shows what that engine cited, not what the current one would. An edition the register marks superseded or withdrawn, while the engines still cite it, is warned of, not refused: which edition applies to a project is the engineer's decision.

## Document control: the register's rules of practice (PLAT-013)

The register implements no clause of any code. Its rules are those of common practice in Indian design offices and of the documented-information requirements of quality systems (ISO 9001, Cl. 7.5, as commonly published: documents identified, reviewed and approved, their changes and versions controlled, the obsolete kept from unintended use). None is a check on a structure; each is a rule the register keeps, and a refusal says why. The code text was not read (D53). Where the rules sit: `app/modules/documents/domain/register.py`, applied by `app/modules/documents/service.py`; module note 46.

### Document control: interpretations

242. **The number.** A document's number is unique in its project, ignoring case: `GA-01` and `ga-01` are one number. It holds letters, digits, spaces and . / _ - ( ), starts with a letter or a digit, is at most 60 characters, and white space in it is collapsed. Left blank, it is the number suggested: `<project code>-<kind's code>-<three digits>`, one after the highest number of that pattern the project has, the kinds' codes DWG (drawing), CAL (calculation), RPT (report), SPC (specification), SCH (schedule) and DOC (other); a project code with characters a number cannot hold has them replaced by dashes. Numbers sort as they read (DWG-2 before DWG-10). Once a revision of the document has gone out on an issued transmittal, its number does not change and the document is not deleted: the receiver holds it under that number. A transmittal's reference is `<project code>-TR-<three digits>`, numbered in the project from 1 in the order the transmittals are prepared, a deleted draft's number not given again while a later one exists.
243. **The revision code.** The first revision is R0 unless another code is entered. A later one, left blank, is the code that follows the last by its habit: the number at its end counted on with its width kept (R0 to R1, P09 to P10, C1.2 to C1.3), else the capitals at its end counted on (A to B, Z to AA, AZ to BA); a last code that ends in neither (A-, say) asks for the code to be entered. A code is kept in upper case, of letters, digits, dots and dashes, at most 12 characters, and is unique in its document. The latest revision recorded is current and every earlier one superseded, whatever their codes: the order is the order recorded, not the codes' (a P-series of preliminaries may be followed by a C-series for construction, C0 after P3). The latest revision may be deleted, if it has not gone out and is not the only one, and the one before becomes current again; an earlier revision is never deleted, since one recorded after it superseded it. A revision that has gone out is not changed; one that has not may have its status, date and note changed, not its code or file (another file is another revision).
244. **The transmittal.** A draft lists documents, not revisions: when it is issued, each document's revision current at that moment is the one sent, recorded against the transmittal with its file's name, size and SHA-256 digest, and the transmittal is from then kept as it went out: its recipient, purpose, remarks, the project's name and code, each document's number, title, revision, status and date, and who prepared and issued it, so its PDF prints the same however the register changes. It is issued only with a recipient (a name, an organisation or both), at least one document, each listed once, and a purpose. A transmittal for construction sends only revisions issued good for construction, and one for an as-built record only revisions issued as built; for any other purpose (for approval, comments, information or tender, or as requested) any status may be sent, the status printed against each. A draft shows the reasons it may not be issued as they stand; issue is refused while there is one. A receipt (who received it, and on what date, not before the day before it was issued, for the office's time zone) is recorded against an issued transmittal, and may be recorded again to correct it. A draft may be deleted; an issued transmittal may not.
245. **A design's calculation.** A revision may be a design's calculation report, rendered as a PDF from the design's current revision when the revision is recorded and kept as a file of the project, so it stays as it was however the design is revised later; it records the design, its revision, and whether it was approved then, and by whom. A calculation not approved at that moment is not recorded, nor later set, as good for construction or as built, and a transmittal does not send it so; it may be issued for approval, comments, information or tender, or as preliminary. Approval is the design's own review: by someone other than the designer, unless the organisation allows self-approval, as interpretation 116 says of estimates. A calculation approved after its revision was recorded is a new revision: the one recorded says it was not approved, as the file kept does.

### Document control: to cross-check

* The statuses and purposes a department or client uses (CPWD, the state PWDs, a railway or a private client may have their own list and codes, R-series or letters): these are common ones, and a list of the organisation's own is not yet configurable.
* ISO 9001, Cl. 7.5.3, as commonly published: whether the register's record (each revision kept, superseded marked, distribution recorded by transmittal with its receipt) meets an auditor's reading of "control of documented information", and whether the retention of superseded revisions needs a period stated.
* Whether a client or consultant's contract asks for a transmittal's acknowledgement within a time, or a format of its own (interpretation 244 records a receipt, not a deadline).

## CPHEEO Water Supply Manual:1999, Manual on water supply and treatment (third edition, revised and updated)

| | |
|---|---|
| Publisher | Central Public Health and Environmental Engineering Organisation, Ministry of Urban Development (now Housing and Urban Affairs), Government of India |
| Status | Not checked. The third edition of 1999 is the edition commonly cited for design; secondary sources report a revised manual issued later by the ministry, whose clause and table numbers may differ. The built-in register enters the 1999 edition "not checked" until the organisation confirms which edition its projects follow. |
| Designation | `CPHEEO Water Supply Manual:1999` (the library reads `CPHEEO Water Supply Manual` and `CPHEEO Sewerage Manual` as designations, with a year after a colon, like an IS code; tables may be numbered with a dot, `Table 2.1`) |
| Used by | population forecast engine 1.0.0 (WAT-001); water demand engine 1.0.0 (WAT-002); transmission main engine 1.0.0 (WAT-010); service reservoir engine 1.0.0 (WAT-020); intake well engine 1.0.0 (WAT-021); distribution network engine 1.1.0 (WAT-030; EPANET files, WAT-040); pump selection engine 1.0.0 (WAT-050); treatment plant engine 1.0.0 (WAT-060), with the kernel `app/engineering/unit_processes.py` and `hydraulics.dynamic_viscosity` |

The code text was not read (D53): the clause numbers and the values of Tables 2.1, 2.2 and 2.3 are as commonly published in textbooks and course notes of public health engineering, and are listed below to be cross-checked.

### Clauses taken

| Clause | Subject | Where |
|---|---|---|
| Table 2.1 | design periods of the components of a scheme, years: storage by dams 50; infiltration works 30; pump house (civil works) 30; electric motors and pumps 15; treatment units 15; pipe connections to service reservoirs and mains 30; raw and clear water conveying mains 30; service reservoirs (overhead and ground level) 15; distribution system 30 | `cpheeo.DESIGN_PERIODS`, the population's, the service reservoir's, the intake well's and the pump selection's checks `design_period` |
| Cl. 2.2.7.1 | arithmetical increase, P = P_c + n x_m | `cpheeo.arithmetic` |
| Cl. 2.2.7.2 | incremental increase, P = P_c + n x_m + n (n + 1) / 2 y_m | `cpheeo.incremental` |
| Cl. 2.2.7.3 | geometrical increase, P = P_c (1 + r_g)^n | `cpheeo.geometric`, `cpheeo.geometric_mean_rate` |
| Cl. 2.2.7.4 | decreasing rate of growth: the rate of the last interval falls by the mean fall in each later interval | `cpheeo.decreasing_rate_steps`, `cpheeo.decreasing_rate` |
| Cl. 2.2.7.8 | logistic curve through three census figures at equal intervals: P_s = (2 P_0 P_1 P_2 - P_1^2 (P_0 + P_2)) / (P_0 P_2 - P_1^2), m = (P_s - P_0) / P_0, n = (1 / t_1) ln[P_0 (P_s - P_1) / (P_1 (P_s - P_0))], P = P_s / (1 + m exp[n (t - t_0)]) | `cpheeo.logistic_fit`, `Logistic.at` |
| Table 2.2 | per capita supply for designing schemes, litres per head per day, losses excluded: towns supplied through public stand posts 40; towns with piped supply but no sewerage 70; cities with piped supply and sewerage, existing or planned, 135; metropolitan and mega cities with piped supply and sewerage 150 | `cpheeo.PER_CAPITA`, `cpheeo.per_capita`, demand check `per_capita` |
| Table 2.2, note | unaccounted-for water (losses) allowed in addition, up to 15 per cent | `cpheeo.LOSSES_ALLOWED`, demand notes |
| Cl. 2.2.8 | floating population: 45 lpcd with bathing facilities, 25 without, 15 using only public facilities; fire demand 100 sqrt(P) kL/d, P in thousands, for communities larger than 50,000 | `cpheeo.FLOATING`, `cpheeo.fire_demand`, `cpheeo.FIRE_POPULATION` |
| Table 2.3 | institutional demand, litres a day: hospitals with laundry, more than 100 beds 450 per bed, 100 beds or fewer 340 per bed; hotels 180 per bed; hostels, nurses' homes and medical quarters, boarding schools and colleges 135 per resident; restaurants 70 per seat; airports and seaports, junction stations and stations where mail or express trains or buses stop 70 per person; terminal and intermediate stations, day schools and colleges, offices and factories 45 per person; cinemas, concert halls and theatres 15 per seat | `cpheeo.INSTITUTIONS` |
| (the manual) | peak factors of the distribution system for the population served: 3.0 up to 50,000; 2.5 from 50,000 to 2,00,000; 2.0 above 2,00,000 (cited to the manual as a whole: the clause is not confirmed) | `cpheeo.peak_factor` |
| (the manual, transmission of water) | the Hazen-Williams formula for pressure mains, V = 0.849 C R^0.63 S^0.54 (R the hydraulic radius, D / 4 flowing full), and the C for design of new pipes: cast iron 100 (unlined, allowing for ageing); ductile iron, cement mortar lined, 140; mild steel, lined, 120; prestressed concrete 120; unplasticised PVC 145; high density polyethylene 140 (cited to the manual as a whole: the chapter's clause and table numbers are not confirmed) | `hydraulics.hazen_williams_slope`, `cpheeo.PIPES` |
| (the manual, transmission of water) | the Darcy-Weisbach formula, h_f = f L V^2 / (2 g D), with the friction factor of the Colebrook-White equation, 1 / sqrt(f) = -2 log10(k / (3.7 D) + 2.51 / (Re sqrt(f))) (cited to the manual as a whole) | `hydraulics.darcy_slope`, `hydraulics.colebrook` |
| (the manual, transmission of water) | velocities in a pressure main: not less than about 0.6 m/s, to keep it clear of deposits; not more than about 3 m/s in a lined main (as commonly taken from the manual; the figures differ by material in some texts) | `cpheeo.V_MIN`, `cpheeo.V_MAX`, main checks `v_min`, `v_max` |
| (the manual, transmission of water) | water hammer: the speed of the pressure wave a = 1425 / sqrt(1 + (K / E)(D / e)), the surge of an instantaneous stop dH = a V / g (Joukowsky) (cited to the manual as a whole) | `hydraulics.wave_speed`, `hydraulics.surge_head` |
| (the manual, storage) | the capacity of a service reservoir from the mass curve of the supply against the demand through the day: the balancing storage the greatest surplus less the greatest deficit (cited to the manual as a whole: the chapter's clause numbers are not confirmed) | reservoir sheet "Balancing storage" |
| (the manual, storage) | a part of the fire demand held in the service reservoirs, commonly a third of it (cited to the manual as a whole) | `cpheeo.FIRE_RESERVE_HOURS`, reservoir step "Fire reserve" |
| (the manual, intakes) | intakes drawing through ports at several levels between the lowest water level and the highest flood level, with screens on the ports and a low entrance velocity through them (cited to the manual as a whole: the chapter's clause numbers and its figures for the velocity are not confirmed) | intake sheet "Ports and screens" |
| (the manual, distribution) | the least residual pressure in the distribution system: 7 m for single-storey buildings, 12 m for two storeys, 17 m for three; taller buildings boost their own supply (as commonly published from the manual; its clause not confirmed) | `cpheeo.RESIDUAL_HEAD`, reservoir check `residual`, network check `residual` |
| (the manual, distribution) | the least size of a distribution pipe: 100 mm in towns of up to 50,000 persons, 150 mm in larger towns (as commonly published from the manual; its clause not confirmed) | `distribution.least_size`, network check `least_size` |
| (the manual, distribution) | the design of a distribution network for the peak flow, its heads and flows by Hazen-Williams, looped where it can be so that a junction is fed from more than one side (cited to the manual as a whole) | network sheet "Solution" |
| (the manual, pumping) | pumps selected to the system's curve, their operating points with all and with fewer pumps working, the net positive suction head available against that required, standby pumps, and a flooded suction preferred to a suction lift (cited to the manual as a whole: the chapter's clause numbers and its figures are not confirmed) | pump selection sheet "Operating points", "Net positive suction head" |
| (the manual, treatment) | a conventional plant's units and their criteria, as commonly published: a cascade aerator of 0.015 to 0.045 m² for each m³/h, its fall 1 to 3 m; a flash mixer's detention 30 to 60 s at a velocity gradient of 300 per second or more; flocculation for 10 to 40 minutes at G 10 to 75 per second, G t 10^4 to 10^5, paddles moving at 0.2 to 0.6 m/s with 10 to 25 per cent of the section; a clariflocculator's clarifier at a surface loading of not more than 30 m³/m²/day, a detention of not less than 2.5 hours and a weir loading of not more than 300 m³/m/day; rapid gravity filters, two at least, at not more than 100 m³/m²/day, their number about 1.22 sqrt(Q) (Q in MLD), sand at least 0.6 m deep of an effective size 0.45 to 0.70 mm and a uniformity coefficient of not more than 1.7; underdrains with perforations of 0.2 to 0.5 per cent of the bed, a lateral twice its perforations' area and not more than 60 bores long, the manifold 1.5 times the laterals'; wash troughs not more than 2.0 m apart; a residual of free chlorine of at least 0.2 mg/L after a contact of at least 30 minutes (cited to the manual as a whole: the chapters' clause numbers and figures are not confirmed) | `treatment.FALL_M` to `treatment.CONTACT_LEAST`, `unit_processes.filters_for_flow`, treatment plant sheet |

The manual's other methods (graphical extension, the ratio and correlation method, comparison with similar towns, the component or master plan method) need data outside a census series, and are not implemented: the forecast's limitations say so, and an engineer who uses one enters it as a figure where the demand is worked out.

### Population forecast: interpretations

246. **The census series.** The figures are the town's census populations at equal intervals (commonly ten years), oldest first, at least three and at most fifteen; a series with a missing or extra census (1991, 2001, 2016) is refused rather than interpolated, since every method of Cl. 2.2.7 takes its increases per interval. Each figure is a whole number of persons from 1 to 10^8. The base year (the year the scheme is expected to be commissioned) is not before the last census, and the intermediate stage, if any, is before the end of the design period. The forecast is of the resident population the census counts: a floating population (pilgrims, tourists, commuters) and institutions are added where the demand is worked out, and the sheet says so.
247. **Intervals from the last census.** A year t is n = (t - t_c) / T intervals after the last census t_c, T the interval; n need not be whole (2058 is 4.7 decades after 2011), and the formulas of the arithmetical, incremental and geometrical methods take it as it is. The decreasing rate method works interval by interval: for a part interval it compounds the next interval's rate over the part, P = P_j (1 + r_(j+1))^(n - j), so that its forecast is continuous in t and equals the interval-by-interval figure at whole intervals. The base year is forecast too (n = 0 when it is the year of the last census, the census figure itself).
248. **The geometrical rate.** The rate of growth of an interval is its increase over the population at its start; r_g is the geometric mean of the rates, the k-th root of their product, as commonly taught for Cl. 2.2.7.3 (some texts take the arithmetic mean, which gives a larger forecast; the sheet shows the rates, so either may be checked). A fall in any interval (a rate of nought or less) has no geometric mean: the method does not apply and the sheet says why.
249. **The decreasing rate.** The fall of the rate over each pair of intervals is averaged (d_m, the mean of the falls, rises counting as negative falls). The rate of each later interval is the one before less d_m, held at nought once it reaches nought: a population that stops growing by the method does not shrink. If d_m is nought or less (the rate has not fallen on the mean) the method's premise fails and it does not apply.
250. **The logistic curve's three figures.** The curve is fitted through the first, middle and last census figures, which are equally spaced when their count is odd; with an even count the earliest is dropped, so that the three are equally spaced and the latest data kept. A saturation exists only if P_1^2 > P_0 P_2 (growth slowing against a geometrical progression) and the saturation found is above the last figure; otherwise the method does not apply. The manual's form with natural logarithms is used; the hand check works it with common logarithms, an independent route to the same curve.
251. **The figure adopted.** The engineer adopts one method's forecast, or the mean of the methods that apply (the default, common practice where no method is preferred on the town's history). A method that gives no population (nought or less) by a year asked for does not apply, like one whose premise fails. If the method adopted does not apply the calculation stops and says why; if none applies it stops too. The spread of the methods at the design year, (P_max - P_min) / P_mean, is reported so the engineer sees how far the methods disagree; it is information, not a check. The design period entered is checked against Table 2.1 for the component the forecast is for: shorter than the table's period is not OK, longer is allowed.

### Population forecast: to cross-check against a printed copy

* The clause numbers 2.2.7.1 to 2.2.7.4 and 2.2.7.8 against the 1999 edition, and their numbers in the revised manual if the organisation follows it.
* Table 2.1's components and periods, and whether the revised manual changes any (the period for pumps and for service reservoirs in particular), and whether it asks for an intermediate stage of a stated length.
* Cl. 2.2.7.3: whether the manual takes the geometric or the arithmetic mean of the rates (interpretation 248).
* Cl. 2.2.7.4: whether the manual holds the rate at nought or lets it go negative, and how it treats a part interval (interpretations 247 and 249).
* Cl. 2.2.7.8: which three census figures the manual takes for the logistic curve with an even number of censuses (interpretation 250).
* Whether the manual recommends a method, or the mean, for a town of a given size or kind (interpretation 251).

### Water demand: interpretations

252. **The per capita supply.** Table 2.2's figure for the kind of town is the supply for designing the scheme, excluding losses; the engineer picks the kind of town, and may enter a larger figure (a city's own norm, a scheme's agreed level of service). A figure entered below the table's is not OK: the check compares it with the table's. The same figure applies at every stage of the design period (the table gives no rise of the norm with time).
253. **Losses.** Unaccounted-for water is added on the net demand, D = D_n (1 + u), with u = 15 per cent by default, the reading of the note to Table 2.2 in the common form "135 lpcd + 15 per cent". The alternative reading, D = D_n / (1 - u) (the losses as a share of the water supplied, which gives 31.12 rather than 30.42 MLD for the worked example), is on the cross-check list. Losses other than 15 per cent are allowed and noted: more is on the safe side but against the manual's aim of bringing losses down; less gives a smaller demand than the manual's.
254. **Floating population, institutions and bulk demand.** The floating population at each stage is entered beside the resident one and supplied at Cl. 2.2.8's rate for its kind. Institutions are entered once, as expected by the end of the design period, at Table 2.3's rate per unit or a rate entered (the table's notes allow less, for stations without bathing and factories without bathrooms); their demand, and the industrial and other bulk demand entered, are the same at every stage (on the safe side for the early stages). They are added to the per capita demand: the sheet says to enter only those the per capita supply does not cover, since Table 2.3 is commonly read as for institutions whose demand is beyond the town's norm. Net demand D_n = D_r + D_f + D_inst + D_b.
255. **Fire demand.** The manual's provision, 100 sqrt(P) kL/d with P the resident population in thousands, is given beside the average daily demand at each stage and as a flow at the design year, not added to the daily demand: it is a reserve held in the service reservoirs (a third of it, commonly) and a flow the distribution system must carry, not water consumed each day. The daily demand with the fire provision added is shown too, for an engineer who sizes the source and treatment on it. The provision may be entered instead, or left out; the manual makes it for communities larger than 50,000, and taking it for a smaller one is noted.
256. **Peak factor and intermittent supply.** The peak flow of the distribution system is the average flow times the peak factor for the population served at that stage: 3.0 up to 50,000, 2.5 to 2,00,000, 2.0 above, as commonly published from the manual (the factor for a population exactly at a boundary is the lower band's, the larger factor). A factor entered applies at every stage and is checked against the largest of the stages' factors: below it is not OK. Where water is supplied for h hours a day, the distribution system carries the day's demand in those hours, so the factor adopted is the larger of the peak factor and 24 / h (the common reading; some texts multiply the two, which the cross-check list asks about). The transmission main's and the treatment works' flows are not worked here: they follow from the average daily demand with their hours of working (WAT-010).
257. **The populations and where they come from.** The stages (one to six, in order of their years) are the years for which the demand is worked out, commonly the base year, an intermediate stage and the end of the design period, with the resident population served and any floating population. They are entered, or taken from a population forecast saved in the project: the client copies the forecast's years and figures adopted into the rows (rounded to whole persons), keeps the floating population entered, and records the forecast's name and revision in "Source of the populations", which the sheet prints first. The demand does not follow later revisions of the forecast: it keeps the figures as taken, and the engineer takes them again after a revision (D94).

### Water demand: to cross-check against a printed copy

* Table 2.2's kinds of town and figures, and whether the revised manual changes them (the 150 lpcd for metropolitan cities in particular), and whether its note allows 15 per cent losses in addition or as a share of the supply (interpretation 253).
* Cl. 2.2.8: its number, and the floating population's rates (45, 25, 15 lpcd) and their conditions.
* Table 2.3's institutions, units and rates, and its notes on stations and factories (interpretation 254).
* The fire demand formula and its population threshold, and whether the manual reads P as the population in thousands; whether it asks for the fire demand to be added to the daily demand or held in the reservoirs, and in what share (interpretation 255).
* The clause and table of the peak factors and their population bands, and how a population exactly at a boundary is placed (interpretation 256).
* How the manual combines the peak factor with intermittent supply: the larger of the two, or their product (interpretation 256).

### Transmission main: interpretations

258. **The design flow.** The main carries the average daily demand of each stage entered (one to six, in order of their years), times a maximum day factor (1.0 by default: CPHEEO's design for a city supplied 135 lpcd sizes the main on the average day; a factor entered, up to 3, covers a main designed for the maximum day). A pumped main delivers the day's demand in the hours of pumping entered, Q = k_d D 10^3 / (3600 h), D in MLD and Q in L/s; a gravity main flows all day (h = 24). The design flow is that of the last stage (the end of the design period), the least flow that of the first (the base year). The stages are entered, or taken from a water demand saved in the project: the client copies its years and average daily demand (in MLD to three decimals, a kilolitre a day) into the rows and records the demand's name and revision in "Source of the demand", which the sheet prints first; the main keeps the figures as taken (D94). The demand's average day is taken, not its peak: the peak is the distribution system's, which the service reservoir balances.
259. **Friction losses.** The friction loss of the length along the route (the last chainage) is worked at the design flow by Hazen-Williams, h_f = L [V / (0.849 C (D / 4)^0.63)]^(1/0.54), with the C of the material for design (a C entered may be lower, for an old or unlined main) or, at the engineer's choice, by Darcy-Weisbach with the Colebrook-White friction factor (solved by iteration from the Swamee-Jain estimate; 64 / Re below Re 2000), with the roughness k of the material (a common value for design; one may be entered) and the kinematic viscosity of water at about 20 degrees C, 1.0 x 10^-6 m^2/s. D is the pipe's internal diameter, taken as the nominal diameter where none is entered (ductile iron and steel pipes are commonly close to it; a plastic pipe's internal diameter should be entered). Minor losses (bends, valves, entry and exit) are a share of the friction loss, 10 per cent by default; h = h_f (1 + m).
260. **Velocity limits.** The velocity at the design flow is checked against its maximum (3 m/s by default, the figure commonly taken for a lined main: above it the lining erodes and the surge grows), and at the least flow, the first stage's, against its minimum (0.6 m/s by default, to keep the main clear of deposits). The minimum is a check, not OK when it fails, rather than a note: a main too large for its early flow is a design fault the engineer should see, and the engineer may lower the limit for a main of clear water where deposits are not expected. A diameter offered that fails either limit is still worked out and costed, so the comparison shows it, but it is adopted only if none passes.
261. **The gradient and the pressures.** The hydraulic gradient is taken as a straight line from the start to the delivery, falling by the losses at the design flow uniformly along the length (one diameter, one flow). A pumped main starts at the pump's delivery head, the sump's lowest water level plus the static lift (the delivery level plus the residual head entered less the sump's level) plus the losses, so that it ends at the delivery level plus the residual head. A gravity main starts at the source's lowest level, and the head to spare at the delivery (the head available less the losses) is taken up by a control valve; the check that the losses do not exceed the head available is a check of the main's capacity. The pipe's centre is the ground level at each point of the profile entered, less the cover to its top and half its diameter; the head above the pipe at each point is checked against a least head (1 m by default, no part of the main under a vacuum, as commonly taken) and against the pipe's working pressure entered (the pressure class of the pipe chosen: the engine does not choose the class). Only the points of the profile are checked: a high point between them is a point to be entered.
262. **Water hammer.** The speed of the pressure wave is a = 1425 / sqrt(1 + (K / E)(D / e)), K = 2.07 x 10^9 Pa the bulk modulus of water, E Young's modulus of the material (a common value for design), D and e the internal diameter and the wall thickness entered, the pipe free to move along its length (no correction for anchorage). The surge of a pump trip or a valve's closure in a time t_c is a V / g (Joukowsky) if t_c is no longer than the wave's return time 2 L / a, else 2 L V / (g t_c) (Michaud), with V the velocity at the design flow; the default, nought, is a pump trip without a flywheel or surge vessel, the worst case. Where surge protection is provided the surge used is the figure entered (15 m by default), to be confirmed by a surge analysis of the protection chosen (an air vessel, a surge tank, surge anticipating or non-return valves); the sheet notes the unprotected surge. The up-surge and down-surge envelopes are the working gradient plus and minus the surge used all along the main (on the safe side: the surge decays towards the reservoir). The greatest up-surge head is checked against the pipe's pressure in a surge entered (commonly the working pressure plus a surge allowance; not less than the working pressure), and the least absolute head in the down-surge, with the atmosphere at the pipe's height (10.33 m of water at sea level, by the standard atmosphere), against the vapour pressure of water, 0.24 m at about 20 degrees C: below it the column separates.
263. **The economical diameter.** Each diameter offered (one to ten, in ascending order, with its internal diameter, wall thickness and rate for supplying and laying a metre) is worked out. For a pumped main the present worth of each is the pipe's cost (rate times length) plus the pumping plant's (a rate per kW of the power at the design flow, P = rho g Q H / (1000 eta), eta the efficiency of pump and motor) plus the energy of the period: the energy of each year n = 1 to N of the period entered (N years from the first stage's year, which is year 1), at that year's flow (interpolated between the stages, held at the last stage's after it) and head, pumped for the hours entered, at the energy tariff, discounted by (1 + i)^n to the start. The main of least present worth is adopted among those that meet the velocity limits (among all if none does). The pumps' replacement within the period, their running costs other than energy, and the salvage values are not counted; the comparison is of diameters, not a full life cycle costing. A gravity main adopts the least diameter that meets the velocity limits and whose losses the head available covers (the largest offered if none does). Lea's formula, D = 0.97 to 1.22 sqrt(Q), is shown as a first estimate for a pumped main. A diameter entered is adopted instead, and the sheet notes which of those offered meet the limits. The rates of the worked example are illustrative: an organisation enters current ones.

### Transmission main: to cross-check against a printed copy

* The chapter, clause and table numbers of the transmission of water in the 1999 edition, and in the revised manual if the organisation follows it.
* The Hazen-Williams C values for design by material, and whether the manual reduces C for the main's age or for small diameters (interpretation 259).
* The velocity limits for pressure mains: the least velocity, and the greatest by material, and whether the manual checks them at the design flow, at the least flow, or both (interpretation 260).
* Whether the manual designs the transmission main for the average day or the maximum day, and the hours of pumping it recommends (interpretation 258).
* The wave speed formula and the moduli the manual gives, and the allowance for surge in the pipe's pressure class (interpretation 262).
* The manual's method for the economical diameter of a pumped main: the costs it counts, the period and rate of interest, and whether it discounts the energy year by year or at the mean flow (interpretation 263).

### Service reservoir: interpretations

264. **The day's demand and the design year.** The reservoir balances the day's demand of the design year: the average daily demand of the stages entered (one to six, in order of their years) at that year, straight between the stages either side, times a maximum day factor (1.0 by default, the average day; up to 3). The design year lies within the stages. Table 2.1 designs "clear water reservoirs at the head works, balancing tanks and service reservoirs" for 15 years, so the design year is checked to be at least 15 years after the first stage (the base year): sooner is not OK, later is allowed. With one stage there is no base year and nothing is checked, which the sheet notes. The stages are entered, or taken from a water demand saved in the project with its years, average daily demand (MLD to three decimals) and fire provision (kL/d to three decimals); the source is recorded and printed first, and the figures are kept as taken (D94).
265. **The mass curve.** The inflow fills the reservoir at a steady rate in the hours entered (the rising main pumping, or a gravity main all day; for a sump, the treatment works delivering): the day's demand over those hours. The outflow of a service reservoir is the demand through the day, entered as factors of the day's average rate over periods from 0 to 24 h; the factors are scaled so that their mean over the day is 1 and the day's outflow is the day's demand, and the sheet notes the scaling when the factors entered do not average 1. The outflow of a sump is the pumps drawing at a steady rate in the hours of pumping entered. Both are steady between the breakpoints (every start and end of a period), so the surplus S = I − O of the volumes since 00:00 is straight between them and its greatest and least values are at breakpoints: the balancing storage is V_b = S_max − S_min, exactly. The day is taken to repeat: the reservoir is as full at 24:00 as at 00:00. The demand through the day of the worked example is illustrative (low at night, a morning peak of 2.5 times the average at the water demand's peak factor, a lower evening peak), and the sheet says to enter the town's own.
266. **Hours of the day's demand.** Where no pattern of the demand is known, the balancing storage may be taken as hours of the day's demand, V_b = D t_b / 24, 8 hours (a third of the day) by default, the figure commonly taken; the sheet notes what the mass curve of the hours entered would give beside it.
267. **Reserves.** The fire reserve of a service reservoir is the fire flow of the design year (the water demand's fire provision F in kL/d, interpolated as the demand is) held for t_f hours, V_f = F t_f / 24: 8 hours by default, a third of the day's provision, as commonly taken from the manual's advice to hold part of the fire demand in the service reservoirs (interpretation 255). A sump holds no fire reserve. A reserve against a breakdown of the supply may be added as hours of the day's demand, V_e = D t_e / 24 (none by default: the manual's balancing storage is the capacity, and an emergency reserve is the engineer's choice). The capacity required between the lowest and full supply levels is V = V_b + V_f + V_e.
268. **The plan.** The capacity is held in n equal compartments (one to four; two by default for a ground reservoir, so that one can be emptied for cleaning while the other serves), each of a depth of water H from the lowest water level (the outlet) to the full supply level. A circular compartment's diameter is the least for the capacity, rounded up to 0.1 m; a rectangular compartment's width the least for a length to width ratio entered (1.5 by default), rounded up to 0.1 m, and its length the least for the area with that width, rounded up to 0.1 m. A diameter, or a length and width, may be entered instead, and the capacity provided is checked against the capacity required. The dead storage below the outlet (a dead depth entered, 0.3 m by default, for the outlet's bellmouth and silt) and the free board above the full supply level (0.3 m by default) are added to the depth overall, not to the capacity. The time the day's demand would take to draw the capacity provided is given as information on the water's turnover.
269. **Levels.** For a service reservoir the lowest water level must give the least residual head at the critical point of the zone served, the point that needs the highest level (high, far, or both): z_r = z_c + p_r + h_l, with z_c its ground, p_r the residual head for the storeys served (7, 12 or 17 m for one, two or three storeys, as commonly published from the manual; another figure may be entered) and h_l the losses in the distribution system to it at the peak, entered (from the network's analysis, WAT-030, or an estimate). The floor level is entered, or for an elevated reservoir left blank for the least floor that gives z_r (rounded up to 0.1 m), the staging being the floor above the ground at the site; where that floor is below the ground, it is taken at the ground and the sheet notes that a ground reservoir would serve. For a ground reservoir or a sump left blank, the floor is at the ground. The lowest water level is the floor plus the dead depth, the full supply level the lowest plus the depth of water, and the underside of the roof the full supply level plus the free board. The lowest water level is checked against z_r. A sump's levels are given for the pumps' suction (the transmission main's water level at the start); nothing is checked against them.

### Service reservoir: to cross-check against a printed copy

* The chapter and clause numbers of storage in the 1999 edition, and in the revised manual if the organisation follows it; whether the manual gives the capacity of service reservoirs as a share of the day's demand where no mass curve is drawn, and what share for the hours of pumping (interpretation 266).
* The share of the fire demand held in the service reservoirs, and whether the manual asks for it in hours of the fire flow (interpretation 267).
* Whether the manual asks for an emergency or breakdown reserve, and of what size (interpretation 267).
* The residual pressures by storeys, their clause, and whether they are at the peak or at the average flow (interpretation 269).
* Whether Table 2.1's 15 years for service reservoirs applies to the clear water sump, or the pump house's 30 years (interpretation 264).
* The manual's guidance on the depth of water, the dead storage and the free board, and on compartments (interpretation 268).

### Intake well: interpretations

270. **The design flow and the design year.** The intake well is the civil works of the raw water pump house, which Table 2.1 designs for 30 years: the design year is checked to be at least 30 years after the first stage of the demand entered (one to six stages, in order of their years), and lies within them. The raw water drawn in a day is the average daily demand of the design year (straight between the stages either side), times a maximum day factor (1.0 by default), with a share more for the water used in treatment, the filters' washing and the sludge (5 per cent by default, as commonly allowed). It is pumped in the hours entered (20 by default, those of the transmission main), so the design flow is Q = k_d D_t (1 + w) 10^3 / (3600 h). The demand is entered or taken from a water demand saved in the project, with its years and average daily demand; the source is recorded and printed first (D94).
271. **The ports in tiers.** The well draws through ports in its wall, in one to six tiers, so the water can be taken from near the surface at every level of the river or reservoir, where it is clearest. The lowest tier's top is the least depth of water s below the lowest water level (0.5 m by default, so floating matter and air are not drawn in), and its sill is checked to be clear of the bed by a height entered (1.0 m by default, so bed load and silt are not drawn in). The highest tier's top is the same depth below the highest flood level, and the tiers between are evenly spaced; they are checked to be apart by at least a port's height. Each tier is sized to pass the whole flow alone, as the lowest does at the lowest water level.
272. **The screens and the entrance velocity.** Each port is covered by a bar screen. Its open share is the clear spacing over the spacing and the bar's thickness, a / (a + t), less a share entered as blocked by debris (none by default). The velocity through the clear openings with one tier drawing, v = Q / (n_p b h_p c), is checked against a limit entered: 0.15 m/s by default, as commonly taken so that the screens do not draw in floating and suspended matter (the manual's figure is to be confirmed). A port's width is the least for the limit, rounded up to 0.1 m, or entered and checked. The velocity approaching the screens over the ports' whole area is given beside it.
273. **The well's diameter.** The inside diameter is the greatest, rounded up to 0.1 m, of three: the diameter whose area, over the depth between the floor and the lowest water level, holds the design flow for a detention entered (5 minutes by default; 3 to 5 as commonly taken), so the pumps draw steadily; the pumps' room across the well, the number of pumps working and standby times a room entered for each (2.0 m by default, from the pumps' maker); and the length round the well of a tier's ports with the walls between them (1.0 m by default), over pi. A diameter may be entered instead, and the three are checked against it.
274. **Levels.** The floor of the well is the lowest water level less the pumps' suction depth entered (3.0 m by default: the submergence of their bellmouths and their clearance off the floor, from the pumps' maker, WAT-050). It is checked to be below the lowest ports' sill. The deck, carrying the motors and switchgear, is the highest flood level plus a free board (1.5 m by default), and the height of the well is the floor to the deck. The bed, the lowest water level and the highest flood level are entered from the site's survey and gauge records (the lowest water level of the driest season on record, or an impounding reservoir's dead storage level); the worked example's are illustrative, and the sheet says so.
275. **The velocity as the river rises.** A tier draws once the water stands the least depth s over its top. At a level of the river with k tiers drawing, the velocity through the screens is Q / (k A_t c); the chart draws it from the lowest water level to the highest flood level, with the limit, and it only falls as the river rises.

### Intake well: to cross-check against a printed copy

* The chapter and clause numbers of intakes in the 1999 edition, and whether Table 2.1, or another clause, gives intakes a design period of their own (interpretation 270).
* The manual's entrance velocity through intake ports and screens, and whether it is taken through the clear openings or the gross area (interpretation 272).
* The manual's guidance on the depth of water over the lowest ports and their height above the bed, and on the tiers (interpretation 271).
* Whether the manual gives a detention time for a jack well, and the clearances it asks for the pumps' suction (interpretations 273, 274).
* The share allowed for the water used in treatment, and the free board of the deck above the highest flood level (interpretations 270, 274).

### Distribution network: interpretations

276. **The demand at the junctions.** Each junction draws its population's share of the network's peak flow, q_i = Q_p P_i / P, the populations those the junctions serve in the design year (from the zone's plan), at one demand per head entered (the water demand's figure for the design year, the losses included: 161.9 lpcd by default) times the peak factor for the network's population (3.0 up to 50,000, 2.5 to 2,00,000, 2.0 above, as commonly published from the manual; or entered). A bulk draw (an institution, an industry) is entered as the population that would draw as much at the peak, its draw over k r. A junction of no population only joins pipes. The distribution system's design period, 30 years in Table 2.1, is checked between the first year of the scheme and the design year. The ground levels and the populations of the worked example are illustrative, and a note says so on every sheet. *Engine 1.1.0 (WAT-040):* a junction's draw at the peak may be entered in L/s in place of its population's share, as an imported network's draws are (interpretation 281) or a bulk consumer's may be; a negative draw is an inflow (water put into the network at a set rate, a borewell's or another zone's). The junctions with a draw entered are left out of the population drawing by population: the peak factor is taken on the population of the rest, their peak flow shared among them, and the network's draw is that peak flow with the draws entered, less the inflows. Entering a bulk draw as the population that would draw as much is still accepted, and no longer needed.
277. **The solution.** One steady state: the peak of the design year, every reservoir at its lowest water level (the worst case for the heads, from the reservoir's own design, WAT-020). Each pipe loses its head by Hazen-Williams, V = 0.849 C R^0.63 S^0.54 with R = D / 4, on its internal diameter (its nominal where none is entered), one C for every pipe, by its material or entered (a lower C for an old or unlined network). The minor losses at bends, tees and valves and the velocity heads are neglected in the solution: a few per cent of the friction in a distribution system, allowed for by the C taken. The heads and the flows are solved together by the gradient method of Todini and Pilati (1988), the method EPANET uses: each iteration linearises every pipe's loss at its present flow and solves continuity at the junctions for their heads, worked from the highest reservoir's level so that their round-off is that of the falls of head; the new flows meet continuity at every junction, and the iterations stop when every pipe's loss at its flow is the fall of head along it within 10^-9 m. Below a small flow a pipe's loss is taken straight through nought, at a slope of at least 10^-6 m per m³/s, as EPANET bounds the gradient, so a short, wide pipe at rest does not make the equations so stiff that the heads' round-off becomes a flow; the loss this changes is far below a millimetre in any pipe of a metre or more. A pipe carrying less than a millilitre a second is at rest, reported in the direction it is entered. The sheet gives the iterations, the greatest error of continuity and of energy left, what each reservoir supplies (or takes in, a lower reservoir filling through the network), the loss of the fastest pipe worked in full, and the loops, n_l = n_p - n_n + 1 for a network joined into one, none in a branched network (a note says that a branched network cuts off everything beyond a break). The network is held as the design's inputs, at most 4 reservoirs, 100 junctions and 150 pipes, and solved in the request (D95). *Engine 1.1.0 (WAT-040):* any pipe may have a C of its own (an imported network's roughness, an old main among new pipes), the rest taking the network's; the nodes and pipes may be named by text IDs, a pipe without one by its row's number; and the network may have up to 20 reservoirs, 3,000 junctions and 4,000 pipes, solved in the request. The junctions are ordered by reverse Cuthill-McKee to keep the envelope of the equations narrow, and a network whose factorisation would take more than 8 million multiplications (about twice that of EPANET's largest example network, 3,323 junctions) is refused before it is solved, with the advice to divide it into zones each fed by its own reservoirs (D96): a network of that size whose pipes join distant nodes would take minutes.
278. **The residual heads.** The residual head at a junction is its head at the peak less its ground level, p_i = H_i - z_i. The least of them, at the critical junction, is checked against the least residual head for the storeys served (7, 12 or 17 m for 1, 2 or 3 storeys, as commonly published from the manual; or entered), and a note names every junction short of it; where the gradient falls below the ground the note says that, as entered, the network cannot deliver the peak there at all and the heads there are not physical (a real network would draw less). The greatest residual head at the peak, and the greatest head with nothing drawn (the highest reservoir's level over the lowest junction's ground), are given for the pipes' pressure class and for leakage; an upper limit is not checked (to cross-check).
279. **Least size and velocity.** The least size of a distribution pipe is 100 mm in a town of up to 50,000 persons and 150 mm in a larger town, as commonly published from the manual: the town's population in the design year is entered apart from the network's, as the zone may be a part of the town. The least bore (the internal diameter, or the nominal) is checked against it, and a note names every pipe smaller. The greatest velocity at the peak, in any pipe, is checked against a limit entered, 3.0 m/s by default as commonly taken for a lined pressure pipe (many designers keep distribution pipes slower: to cross-check), and a note names every pipe faster. A least velocity is not checked: at most hours many pipes of a distribution system run slowly, and the least size governs them.
280. **The route and the energy line.** The gradient is drawn along the route the most water takes to the critical junction: walked back from it by the pipe bringing the most water into each node in turn (a pipe at rest bringing none, equals going to the lower pipe), to a reservoir, searched depth first so that a dead end at rest is backed out of. Along the route a table gives each node's distance from the reservoir, its ground, the hydraulic gradient (its head), the energy line (the gradient plus the velocity head v^2 / 2g of the pipe arriving; at the reservoir, its water at rest, the level) and the residual head; the head lost is the reservoir's level less the critical junction's head. The chart draws the ground, the gradient and the least head needed (the ground plus p_r); at the velocities of a distribution system the energy line runs a few centimetres above the gradient, too close to draw apart, so the table gives it. *Engine 1.1.0 (WAT-040):* where the critical junction is fed by a junction taking in water (an inflow entered, interpretation 276), no pipe brings water into that junction, and the route passes on through it by a pipe that carries water away from it, the search taking such a pipe only where nothing else reaches a reservoir; along that pipe the gradient climbs towards the junction, and the head lost to the critical junction is still the reservoir's level less its head.

### Distribution network: to cross-check against a printed copy

* The manual's clause for the least size of a distribution pipe, and the population at which it changes from 100 mm to 150 mm (interpretation 279).
* The residual heads for one, two and three storeys, whether they hold at the peak, and whether the manual sets an upper limit on the residual head (interpretation 278).
* The velocities the manual allows in distribution pipes, the least and the greatest (interpretation 279).
* Whether the peak factor is taken on the population of the zone or of the town, and how the manual has bulk and fire demands drawn from the network (interpretation 276).
* The distribution system's design period in Table 2.1, and the level of the reservoirs the network is designed at, the lowest water level (interpretations 276, 277).

### Pump selection: interpretations

286. **The design flow and the design year.** Table 2.1 designs electric motors and pumps for 15 years: the design year is checked to be at least 15 years after the first stage of the demand entered (one to six stages, in order of their years), and lies within them. The water pumped in a day is the design year's average daily demand (straight between the stages either side) times a maximum day factor (1.0 by default), with a share more for the water used in treatment (none by default, for clear water pumps; about 5 per cent for raw water pumps feeding a treatment plant): V = k_d D_t (1 + w) 10^3 m³. It is pumped in the hours entered (20 by default, those of the transmission main), so the station's design flow is Q_d = V / (3600 h), and a pump's in parallel q_d = Q_d / n. The demand is entered or taken from a water demand saved in the project (D94), the source printed first. The pumps for the later stages are a selection of their own on the same main, which Table 2.1 designs for 30 years: a note says so.
287. **The system's curve.** The pumps lift from the water in the sump or well to the delivery. The static head is the delivery's water level (with a residual head there where one is entered; none for a reservoir filled over its top) less the water's level in the sump or well: at its lowest, the greatest lift, and at its highest. The rising main loses its head by Hazen-Williams (its C) or by Darcy-Weisbach with Colebrook-White's friction factor (its roughness k), as in the main's own design (WAT-010), at the station's flow, with its minor losses as a share of its friction (10 per cent by default): h_m(Q) = (1 + m) S(Q) L. The system's head is H_st + h_m(Q) at each level. The main's length, bore, formula, C or k, minor losses, delivery level, residual head, hours and maximum day factor are entered or taken from a transmission main saved in the project, the bore that of the diameter it adopted; the levels are entered or taken from a sump (a service reservoir of the kind sump: its lowest water level and full supply level) or an intake well (the river's lowest water level and highest flood level) saved in the project (D97). The losses in a pump's own pipework are not the system's: they are taken off the pump's curve (interpretation 289).
288. **The pump's curve.** The curve of the pump offered, at its rated speed and impeller, is entered as the points its maker publishes: the flow, the head, the efficiency and the NPSH required, three to twenty points from shut-off (a flow of nothing, its efficiency nought) out, in order of the flow, the head falling as the flow rises. A curve whose head droops towards shut-off, rising to a peak before it falls, is refused: pumps on such a curve may hunt in parallel. Between the points every figure is taken straight. Beyond the last point the curve is not known: an operating point found there, by the last segment carried on, is flagged; the check that the flow lies within the curve published fails; and its efficiency, power and NPSH required are not worked. The best efficiency point is the published point of the greatest efficiency (the first of equal ones), not interpolated between points. The worked example's curve is illustrative, and every sheet says to take the maker's tested curve.
289. **Pumps in parallel and in series.** The pumps working are alike. In parallel each draws through its own suction pipe and delivers through its own delivery pipe into a header and the common main. The losses of those pipes at a pump's flow, by the main's formula and roughness with their fittings' K (the bellmouth, the valves, the non-return valve, the bends), h_b(q) = S_s L_s + K_s v_s^2 / 2g + S_p L_p + K_p v_p^2 / 2g, are taken off the pump's curve; the header's own losses are neglected. With k pumps working each delivers q where H_p(q) - h_b(q) = H_st + h_m(k q). In series (the n pumps one after another, through one suction pipe and one delivery pipe), n H_p(q) - h_b(q) = H_st + h_m(q). The operating points are worked with all the working pumps and, in parallel, with fewer down to one, each with the water at its lowest and at its highest, solved by bisection to 10^-12 m³/s. The duty is all the working pumps with the water at its lowest: its flow is checked to be at least the design flow. One pump alone with the water at its highest runs out farthest. Where the pumps' head at shut-off does not clear the static head they cannot deliver: that case delivers nothing, an error says so, and the check that the head at shut-off clears the greatest static head fails.
290. **The preferred region.** A pump runs best near its best efficiency flow. At the duty, the flow of a pump with the water at its lowest (its least) is checked not to fall below 70 per cent of the best efficiency flow, and with the water at its highest (its greatest) not to rise above 120 per cent: the preferred operating region as commonly taken from the Hydraulic Institute's guideline for operating regions (both figures may be entered). The points with fewer pumps working are not checked against the region: they are spells of a breakdown, which the standby covers. Their flow within the curve published, their NPSH and their power are checked.
291. **The net positive suction head.** The NPSH available at each operating point is NPSH_a = H_a - h_v + (z_w - z_p) - h_s(q): the head of the atmosphere at the site, H_a = 10.33 (1 - 2.25577 x 10^-5 z)^5.25588 m, the standard atmosphere's at the elevation z (the pump's level unless one is entered); less the vapour head of the water at its temperature (30 °C by default), by Antoine's equation, log10 p = 8.07131 - 1730.63 / (233.426 + T), p in millimetres of mercury, fitted from 1 to 100 °C; plus the water's height over the pump's centreline (negative for a suction lift); less the suction pipe's loss at the pump's flow. It is checked against the NPSH required at the same flow, from the curve, with a margin (1.0 m by default; makers commonly ask 0.5 to 1.5 m, or a ratio of 1.1 to 1.5). A flooded suction, the pump below the lowest water level, is preferred; where the pump stands above it a note says that the suction lift needs priming.
292. **The motor.** The power at a pump's shaft at each operating point on its curve is P = rho g q H / eta (rho 1000 kg/m³, g 9.81 m/s²). The greatest of them, usually one pump alone running out with the water at its highest, sets the motor: with a margin (10 per cent by default, as commonly allowed for the variation of a pump's head and the wear of its parts), the rating is the least of those commonly made that covers it, or a rating entered and checked. The ratings are IEC 60072's series, which IS 325 and IS 12615 follow as commonly published, with 3.7 and 9.3 kW kept from the horsepower ratings in use in India, up to 1000 kW; a larger need takes the largest and the check fails.
293. **The standby.** The standby pumps are checked to be at least a share of the working (50 per cent by default), rounded up, and one at least: one standby for one or two working pumps, two for three or four. They are alike with the working pumps. The manual's own rule is to be confirmed (some texts ask for 100 per cent standby at a small station).
294. **The velocities in a pump's pipework.** The velocity in a pump's suction pipe at the duty with the water at its highest (the greatest flow of a pump at the duty) is checked against 1.5 m/s, and in its delivery pipe against 3.0 m/s, as commonly taken (both may be entered). The velocity in the main is given at the design flow; its limits are checked in the main's own design (WAT-010).
295. **The energy.** At the duty, the power the working pumps draw from the supply is P_in = n P / eta_m (the motor's efficiency 94 per cent by default), and the energy for a megalitre pumped E = P_in / (3.6 Q) kWh/ML, with the water at its lowest and at its highest. Their mean, the water's level taken as ranging evenly through the day, gives the energy for the day's water E_d = E_m V / 10^3, and its cost for a year at the design year's demand at the rate entered (₹ 7.5 a kWh by default, illustrative: enter the supply authority's tariff). The starters, the transformer and the station's other loads are not counted. Where a duty point lies beyond the curve or delivers nothing, its efficiency is not known: the energy is not worked, and a warning says so.

### Pump selection: to cross-check against a printed copy

* The design period of electric motors and pumps in Table 2.1, 15 years, and whether the pump house's civil works, at 30 years, bear on the pumps' selection (interpretation 286).
* The manual's rule for standby pumps: a share of the working, one of each size, or 100 per cent at a small station (interpretation 293).
* The manual's guidance on a flooded suction against a suction lift, and on the margin of the NPSH available over that required (interpretation 291).
* The ratings of three-phase induction motors in IS 325 and IS 12615, and whether 3.7 and 9.3 kW are still listed (interpretation 292).
* The preferred operating region, 70 to 120 per cent of the best efficiency flow, against the Hydraulic Institute's guideline (ANSI/HI 9.6.3) and the maker's allowable region (interpretation 290).
* The velocities the manual gives for a pump's suction and delivery pipes (interpretation 294).

### Treatment plant: interpretations

312. **The design flow and the design year.** Table 2.1 designs treatment units for 15 years: the design year is checked to be at least 15 years after the first stage of the demand entered (one to six stages, in order of their years), and lies within them. The water treated in a day is the design year's average daily demand (straight between the stages either side) times a maximum day factor (1.0 by default), with a share more for the water used in the plant itself, chiefly to wash the filters (5 per cent by default): Q_d = k_d D_t (1 + w) 10^3 m³. It is treated in the hours the plant runs (20 by default, those of the raw water pumps), so the design flow is Q = Q_d / (3600 h), and every unit is sized for it, those in parallel for their share. The demand is entered or taken from a water demand saved in the project (D94), the source printed first. The later stages' demand is met by extending the plant: its capacity and the extension are worked out (interpretation 323). One element designs the whole plant (D100).
313. **The water's viscosity and the power to stir it.** The dynamic viscosity of the water at its temperature (20 °C by default; enter the coldest, 10 to 40 °C, when it is the most viscous and needs the most power) is Vogel's equation, mu = 2.414 x 10^-5 x 10^(247.8 / (T - 140)) Pa s with T in kelvin, within 0.6 per cent of the tabulated values from 10 to 40 °C. The power into the water for a velocity gradient G through a volume V is Camp and Stein's P = G^2 mu V. The power at the motor is P_d = P / eta (the drive's efficiency, 0.75 by default: the motor, the gearbox and the shaft together), and the motor is the least of the ratings commonly made that covers it (IEC 60072's series, as the pump selection's, interpretation 292); a need beyond 1000 kW is made to order, and a note says so.
314. **The cascade aerator.** Its area for the flow is a loading as commonly published, 0.015 to 0.045 m² for each m³/h (0.03 by default): A_r = a Q_h. The area is taken as the circle of the lowest step, its diameter D_r = sqrt(4 A_r / pi) rounded up to 0.1 m, or a diameter entered and checked. The fall, n steps of a rise r (four of 0.3 m by default), H = n r, is checked within 1 to 3 m. The aerator is a switch: a raw water with no iron, manganese, taste or odour to remove leaves it out, with its checks and its part in the capacity.
315. **The alum.** The average dose (30 mg/L by default) gives the day's alum, M_a = Q_d c_a / 10^3 kg, and the store for the days entered (30 by default), S_a = M_a n_s / 10^3 t. The greatest dose (60 mg/L by default, in the monsoon's turbid water) sizes the dosing: a batch for the hours entered (8 by default), M_b = Q_h t_b c_m / 10^3 kg, dissolved to the strength entered (10 per cent by default, 100 kg in a cubic metre) in each of two solution tanks, one dosing while the other is made up, V_s = M_b / (10 s) m³; and the solution dosed, q_s = Q_h c_m / (10 s) L/h. The doses are illustrative: every sheet says that jar tests on the raw water through the seasons settle them.
316. **The flash mixer.** A square tank stirred by a mechanical mixer, one or more in parallel (one by default). The volume for the target detention (45 s by default) is V_r = q t; the side b = (V_r / k)^(1/3) for the depth over side entered (1.5 by default), rounded up to 0.1 m; the depth of water d = V_r / b^2, rounded up to 0.1 m; the volume V = b^2 d. The detention t = V / q is checked within 30 to 60 s, and the velocity gradient entered (300 per second by default) to be at least 300 per second, as commonly published. The power and the motor are as interpretation 313.
317. **The flocculator.** The central zone of a clariflocculator (two in parallel by default), a cylinder of the depth of water entered (3.5 m by default), its diameter for the target detention (30 minutes by default) rounded up to 0.1 m, or entered: V = pi D_f^2 h_f / 4 and t = V / (60 q) minutes, checked within 10 to 40 minutes. The velocity gradient entered (30 per second by default) is checked within 10 to 75 per second, and G t (t in seconds) within 10^4 to 10^5, as commonly published. The power into the water is as interpretation 313. The paddles' tip velocity (0.5 m/s by default) is checked within 0.2 to 0.6 m/s; their velocity relative to the water is v_r = k_r v_p, the water turning at a quarter of their speed (k_r = 0.75 by default), and their area follows from their drag, P = C_D A_p rho v_r^3 / 2, so A_p = 2 P / (C_D rho v_r^3), with C_D = 1.8 for flat blades long against their width (as commonly taken). It is checked to be 10 to 25 per cent of the flocculator's cross-section D_f h_f: more, and the water turns with the paddles.
318. **The clarifier.** The ring round the flocculator, from its wall (0.3 m by default; D_i = D_f + 2 t_w) to the outer wall. Its diameter is the greatest of three, rounded up to 0.1 m, or entered: the surface loading over the ring's area not more than 30 m³/m²/day; the detention in the ring at its side water depth (3.5 m by default) not less than 2.5 hours; and the weir loading on a weir round the outer wall, q_r / (pi D), not more than 300 m³/m/day (each limit may be entered). The three are checked at the diameter adopted. A diameter entered that leaves no ring round the flocculator stops the calculation with a message.
319. **The rapid gravity filters.** The area for the flow is A = Q_r / r_o at the rate entered (100 m³/m²/day by default, the most). The number as commonly taken from the flow, N = 1.22 sqrt(Q), Q the flow as a day's volume in MLD, is rounded up, made at least two (one may be washed while the rest filter) and even (in two rows either side of the pipe gallery), and raised by two until none exceeds the largest area entered (100 m² by default); or the number is entered. A filter's width for its share of the area at the length over width entered (1.25 by default) is rounded up to 0.1 m, then its length, rounded up to 0.1 m. The rate is checked with all the filters filtering; the rate with one filter out for washing is given, not checked. The sand is checked at least 0.6 m deep, of an effective size of 0.45 to 0.70 mm and a uniformity coefficient of not more than 1.7, as commonly published; the box's depth is the gravel, the sand, the water over the sand and the free board.
320. **The underdrains.** A manifold along the filter's middle with laterals either side, s_l apart (0.2 m by default): n_l = 2 floor(L / s_l), each B / 2 long. The perforations, of the diameter entered (12 mm by default), are enough in each lateral for their area to be at least the share of the bed entered (0.25 per cent by default), m = ceil(10^4 p a / (n_l a_o)), and their share is checked within 0.2 to 0.5 per cent. A lateral's bore is the next made covering twice its perforations' area, d_r = d_o sqrt(2 m), its length checked not more than 60 times its bore; the manifold's bore the next made covering 1.5 times the laterals' area, D_r = d_l sqrt(1.5 n_l). The bores are the nominal bores commonly made, to 3000 mm; a larger need is a channel or pipe made to order, and a note says so.
321. **The backwash.** A filter is washed at the rate entered (0.5 m/min by default) for the time entered (8 minutes by default): the flow Q_w = a r_w / 60 and the water for a wash V_w = a r_w t_w. Each filter is washed after the filter run entered (24 hours of filtering by default), so the washes in a day are n_w = N h / t_r and the day's wash water W = n_w V_w. It is checked to be within the water allowed for treatment in the design flow, as a share of the demand (interpretation 312): the wash water and the design flow are tied, which is why one element designs the plant (D100). The wash water tank holds the washes entered (two by default). The troughs run across the filter's width, at most 2.0 m apart, n_t = ceil(L / 2.0), or entered and checked; each carries Q_w / n_t, and the water at its upper end, the trough discharging freely, is h_t = (q_t / (1.38 b_t))^(2/3) (the common form, Q = 1.38 b h^1.5 in SI units); its depth has 0.1 m of free board and is rounded up to 0.05 m.
322. **Chlorination.** The dose is the chlorine demand of the filtered water and the residual leaving the plant (1.0 and 0.5 mg/L by default): c = c_d + c_r, the residual of free chlorine checked to be at least 0.2 mg/L, as commonly published. The day's chlorine is C = Q_d c / 10^3 kg. The chlorinators working cover the greatest dose entered (3 mg/L by default, in the monsoon or an outbreak) at the design flow, C_m = Q_h c_m / 10^3 kg/h, and at least one more stands by. The store holds the days entered (30 by default) in containers of the mass entered (900 kg tonners by default). The contact time before the first consumer is checked to be at least 30 minutes; the water held for it, V_k = 60 Q t_k, is the clear water sump's to hold (WAT-020). The doses are illustrative: tests on the filtered water settle them.
323. **The capacity.** Nine checks are bound by the flow through units of fixed size: the aerator's area, the flash mixer's detention (at least 30 s), the flocculator's detention (at least 10 minutes) and its G t (at least 10^4), the clarifier's surface loading and detention, the weir loading, the rate of filtration and the chlorinators' capacity. Each is reached at a multiple of the design flow, F_i = Q_i / Q: its limit over its value where the value grows with the flow, its value over its limit where it falls. The least is the plant's capacity, D_c = F D_t, the average day's demand it can treat with the same maximum day factor, water for treatment and hours. The year the demand reaches it is straight between the stages; the extension the last stage's demand needs is D_N - D_c, or none. The checks not bound by the flow (the gradients, the paddles, the media, the underdrains, the wash water's share, the residual and the contact) are not counted: the plant's capacity is at least the design flow exactly when every check bound by the flow passes. A chart draws the demand through the stages against the capacity.

### Treatment plant: to cross-check against a printed copy

* The design period of treatment units in Table 2.1, 15 years, and whether the plant's civil works are built for 30 years with its units added in stages (interpretation 312).
* The water allowed for use in the plant, commonly 3 to 5 per cent, and the wash water's share of it (interpretations 312, 321).
* The cascade aerator's loading, 0.015 to 0.045 m² for each m³/h, and its fall of 1 to 3 m (interpretation 314).
* The flash mixer's detention, 30 to 60 s, and its velocity gradient, 300 per second or more (interpretation 316).
* The flocculator's detention, 10 to 40 minutes (some texts give 20 to 30), its velocity gradient, 10 to 75 per second, G t, 10^4 to 10^5, the paddles' tip velocity, 0.2 to 0.6 m/s, their area, 10 to 25 per cent of the section, and the water's speed, a quarter of the paddles' (interpretation 317).
* The clariflocculator's surface loading, detention, weir loading and side water depth, against the figures for a flocculated water's clarifier (interpretation 318).
* The rate of rapid gravity filtration, the number of filters for the flow, the largest filter, and the sand's depth, effective size and uniformity coefficient (interpretation 319).
* The underdrains' ratios: the perforations' share of the bed, a lateral's area against its perforations', the manifold's against the laterals', and a lateral's length against its bore (interpretation 320).
* The rate and time of the backwash, and the troughs' spacing (interpretation 321).
* The residual of free chlorine leaving the plant and at the farthest tap, and the contact time (interpretation 322).

### Network simulation: interpretations

324. **The method.** The network is solved at each time by EPANET's method, in the kernel `engineering/extended_period.py`: each instant a steady state by the gradient method of Todini and Pilati, the reservoirs and tanks at known heads, the links' states checked as EPANET checks them and with its tolerances, each instant settled more tightly than EPANET settles it (the energy of every open link within 10^-9 m). The kernel is tested against EPANET 2.3's own results for three networks (`tests/fixtures/epanet_eps`, the toolkit built from its source and used only to write them): the times alike, the heads within 1 mm and the flows within 2 mL/s. Each pipe's loss is Hazen-Williams in the velocity form the distribution network uses (its constant 10.68 in SI against EPANET's 10.67: the heads within a few millimetres of EPANET's on the same file); minor losses are neglected, as in the distribution network, a valve's kept. A junction cut off from every reservoir and tank by closed links (a tank standing empty, a pump stopped, a pipe closed) draws nothing for the while: EPANET forces its demand through the closed links' slight conductance, the junction's head millions of metres below the rest; here that demand is dropped, the links that cut it off are kept shut as EPANET keeps them, and the junction is reported cut off, its head meaningless. The times are EPANET's: the hydraulic step, shortened to the next period of the patterns, the moment a tank fills or empties and the moment a control fires, each to the nearest second; the heads and flows are held from one time to the next. The simulation runs from 1 to 168 hours at a step no longer than the pattern step, in at most 1,500 steps; a network too large for its steps (the work of its matrix over them) is refused.
325. **The demand.** Each junction's base demand is its population's share of the average day's flow at the demand per head entered (the water demand's figure for the design year, the losses included), Q_a = P r / 86 400 and q_i = Q_a P_i / P, or a base demand entered; further demands at a junction are added, each with its own pattern. In each period a base demand is multiplied by its pattern's multiplier (the junction's own pattern, else the default pattern, else 1); a pattern of n periods repeats. The patterns carry the peaks: the peak factor for the network's population (as the distribution network takes it, interpretation 276) is shown beside the patterns' greatest multiplier, and patterns peaking below it are noted: the distribution network at the peak governs the pipes' sizes, and the simulation tests the storage, the pumps and the heads through the day. The worked example's pattern is illustrative: the zone's metered demand should replace it.
326. **The pumps.** A pump follows its curve at a relative speed (1 by default) by EPANET's rules: one point, a power curve through it with the shut-off head 4/3 of the point's and no head at twice its flow; three points from no flow, a power curve through them; otherwise straight between the points, the last segment extended; at a speed s, the head is s^2 h(q / s). A pump that cannot lift the head asked of it delivers nothing until it can (EPANET's XHEAD): its hours so are checked to be none. Its greatest flow while running is checked to be within its curve's last flow at its speed (EPANET warns beyond it). A running pump's power is P = rho g Q H / eta (rho g = 9.81 kN/m3; EPANET takes 9.80) at its own efficiency, else the pumps' (75 per cent by default), and its energy that power over the time it runs; the energy for a megalitre pumped is shown. A pump that never runs is reported as standing by, with no checks.
327. **The tanks.** A service reservoir is a cylinder of the diameter entered, its floor at the level entered, drawn between its least level (its outlets shut below it) and its full level (its inlets shut above it; no overflow). Its water changes by its net inflow over each step, and a link into a full tank or out of an empty one is shut for the while, as EPANET shuts it (a pump by its side, a pipe or valve by the heads either side). The hours a tank stands empty, its outlets shut, are checked to be none: the junctions it feeds are cut off. A tank standing full while pumps run is flagged (a control should stop them first); one filled by gravity alone standing full is noted, as a float valve holds it. A tank ending below its start is noted: over repeated days it may not recover.
328. **The valves and controls.** A PRV holds the pressure head at its outlet to its setting, a PSV that at its inlet, an FCV its flow, and a TCV throttles by its loss coefficient, each by EPANET's states (active, open or closed, from the heads either side) checked as the solution settles; a valve may be fixed open or closed. A PRV, PSV or FCV must join two junctions, and valves placed as EPANET refuses them (sharing an outlet or an inlet, in series, a PSV's inlet at a PRV's outlet) are refused. A control opens, closes or sets a link (a pump's speed, a valve's setting, a pipe opened or closed) when a tank's level or a junction's pressure head falls below or rises above a value, at a time after the start, or at a time of day, as EPANET's simple controls. The hours each valve stands active, open and closed are shown, and a PRV or PSV never active is noted.
329. **The checks.** At every time: the residual head at every junction not cut off, p = H - z, at least that for the storeys served (7, 12 and 17 m for one, two and three storeys, as the distribution network takes it) or the residual head entered; no junction cut off from every reservoir and tank while it would draw water; the velocity in every pipe within the most entered (3.0 m/s by default); with the tanks' and the pumps' checks (interpretations 326, 327). The pipes are no smaller than the least size for the town, and the design period is checked against Table 2.1's 30 years for the distribution system. The least and greatest residual heads and the greatest velocities are reported with when they occur; the network at each time is listed (every few steps past 400 rows), and the events (links changed, tanks filled or emptied) with the control that caused each (the first 100).

### Network simulation: to cross-check against a printed copy

* The manual's guidance on a service reservoir's operation through the day: the hours of pumping, the levels that start and stop the pumps, and whether the reservoir should recover its level each day (interpretation 327).
* The residual heads for one, two and three storeys, taken as the distribution network takes them (interpretation 329).
* A diurnal pattern of demand for an Indian town against the manual's peak factors (interpretation 325).
* The energy for a megalitre pumped against the figures of the manual or of a water board for a pumping station (interpretation 326).

## EPANET 2.2's network file (INP): how a file is read and written (WAT-040, WAT-041)

| | |
|---|---|
| Publisher | United States Environmental Protection Agency: EPANET 2.2, the open program and toolkit for water distribution networks |
| Status | The file's format is EPANET's own; it is not a code of practice, and the design does not cite it. The reader and the writer are tested against EPANET 2.2's own answers (the toolkit as the wntr package bundles it, used only to write the test fixtures). |
| Used by | `water/domain/epanet.py`: the distribution network's file format `epanet`, read and written through the registry (D96); the extended period simulation's, which takes pumps, valves, tanks, patterns and controls (D101). The simulation's reader and writer are tested against EPANET 2.3, built from its source (MIT licence) and used only to write the fixtures of `tests/fixtures/epanet_eps` and to check files written here. |

### EPANET file: interpretations

281. **The draws at the period of greatest demand.** The design solves one steady state, the peak; an EPANET model gives each junction base demands on patterns through a simulation. Each junction's draw is taken at the period at which the junctions together draw the most: each base demand (those of [DEMANDS] in place of the one in [JUNCTIONS] where given) by its pattern's multiplier at that period (its own pattern, else the file's default, the pattern its options name or else pattern 1, else a multiplier of 1) and by the DEMAND MULTIPLIER, in L/s. The periods are the simulation's, from its start to its DURATION, a period each PATTERN TIMESTEP counted from the PATTERN START, the patterns repeating (so the periods searched are at most one cycle of all of them, and at most 100,000); a duration of nought is one period. An inflow, a negative demand, counts against the draws; the first of equal periods is taken. The peak of a model built for today's demand is not the design year's: the sheet's flag asks for the draws to be checked against the zone's demand, and a draw may be replaced by the population served, the engine then sharing the design year's peak flow among the junctions (interpretation 276). The flow units are EPANET's (GPM where the file gives none); with US flow units the lengths and levels are in feet and the diameters in inches.
282. **Tanks as reservoirs at their lowest levels.** A tank (a service reservoir filled and drawn through the day) is taken as a reservoir at its lowest water level, its elevation plus its least level: the design holds each reservoir at one level, and the lowest is the worst for the heads, as the network's own design takes its reservoirs (interpretation 277). A tank that takes in water at the peak, filling through the network, is shown doing so. Its volume, diameter and curve are left out.
283. **The diameter as the bore.** EPANET has one diameter for a pipe, the bore the water flows through. It is read as the nominal diameter to the nearest millimetre, and as the internal diameter as well where it is not a whole millimetre (12 inches is 304.8 mm: nominal 305, internal 304.8), so the solution and the check of the least bore (interpretation 279) use the file's bore exactly, and the tables show a whole nominal size. A plastic pipe's nominal size is its outside diameter, which the file does not hold: the nominal read is its bore, which the user may correct, entering the outside size as the nominal and the bore as the internal diameter. The roughness is the pipe's Hazen-Williams C, kept for each pipe, or taken as the network's where every pipe has the same.
284. **What is refused and what is left out.** What would change the heads the design checks is refused, naming the items, so that a network is never designed as something it is not: pumps, valves, check valves (pipes of status CV, which shut against a reverse flow), a head loss other than Hazen-Williams, flow units that are none of EPANET's, more reservoirs, junctions or open pipes than the design takes, and any value beyond the design's limits. What the steady state at the peak does without is left out, each with a note naming it: closed pipes (in [PIPES] or [STATUS], the last word holding), minor losses (a few per cent of the friction, allowed for by the C, as in interpretation 277), emitters, controls and rules, the reservoirs' head patterns, the bends drawn in pipes, and the sections for water quality, energy and curves. The design keeps a summary of the import, up to 600 characters, shown as a flag on its sheet. Nothing is saved on import: the inputs read go into the editor, and the user checks and saves them as a revision.
285. **What is written.** The file holds the design as it is solved: each junction's elevation and its draw at the peak in L/s, with no pattern; each reservoir at its lowest water level; each pipe's ID (its row's number where it has none), ends, length, bore (the internal diameter, else the nominal), its C (its own, else the network's), a minor loss of nought, open; a duration of nought; Hazen-Williams; LPS. EPANET run on it gives the design's heads and flows (within about 0.1 per cent of the losses: EPANET's Hazen-Williams constant is 10.67 in SI units, the engine's 10.68, from V = 0.849 C R^0.63 S^0.54). The nodes' coordinates are those of the map kept from an import; a node without one is placed around its neighbours already placed, and a part of the network with none placed is laid out in rows by the pipes from its reservoirs, beside the rest, so that EPANET draws the network legibly.

330. **A file read into a simulation.** The simulation takes what the distribution network refuses: pumps on head curves (a speed from [STATUS] or its SPEED; a speed pattern, a constant power or a missing curve refused), PRVs, PSVs, FCVs and TCVs (GPVs, PBVs and PCVs refused), check valves and closed pipes, tanks as cylinders (a volume curve refused), the patterns and the default pattern, further demands, simple controls (rule-based controls refused; a control marked DISABLED left out with a note), the times (a duration of up to a week; the hydraulic step the least of the file's hydraulic, pattern and report steps; a pattern start in whole periods, the patterns turned to begin there; the start clock time) and the pumps' efficiencies (the global efficiency, and a pump's own efficiency curve of one point). Values are taken from the file's units, US or SI, the pressures from PSI, KPA, BAR, FEET or METERS at a specific gravity of 1. An OPEN control on a pump whose speed is not 1 sets its speed to 1, as EPANET opens a pump at its rated speed; a control setting a pump to its own speed opens it. Each junction's first demand, by the demand multiplier, becomes its base demand and its others further demands. Left out, each with a note: minor losses, emitters, a reservoir's head pattern, a tank's overflow, efficiency curves of more than one point, vertices, pressure-driven demand, the specific gravity, and a default pattern the file does not define. A file whose duration is nought runs for a day.
331. **A simulation written as a file.** The file holds the simulation as it is run: the junctions with their base demands (by population or entered) and patterns, the further demands, the reservoirs, the tanks (their least volume nought), the pipes (Open, Closed or CV; minor losses nought), the pumps on their curves with their speeds and states, the valves, the patterns six multipliers to a line, each pump's efficiency as a curve of one point where it has its own, the controls (OPEN on a pump not at speed 1 written as its speed, times of day as AM or PM), the times, LPS and H-W, and the map's coordinates. EPANET 2.3 run on the worked example written gives the engine's heads within 3.2 mm and its controls' times within ten seconds; the valves fixture read and written back runs in EPANET as the original to 10^-6.

### EPANET file: to cross-check

* Against EPANET's user manual, the defaults the reader takes where a file is silent: GPM as the flow units, a pattern of 1 where neither the demand nor the options give one, the default pattern's ID (interpretation 281).
* Whether a tank's least level is measured from its elevation (as read here), and how EPANET treats a tank's volume curve and its least volume (interpretation 282).
* Whether the period of greatest demand should be found from the junctions' demands alone, as here, or from the reservoirs' outflows of a full simulation, which also count the tanks' filling (interpretation 281).
* Against EPANET's user manual, the simple controls' forms, the pressure units and how the specific gravity enters them (interpretation 330).
* Whether EPANET's OPEN on a pump restores its rated speed or the speed the file gave it (interpretation 330: read from EPANET's source as the rated speed, 1).

## Sources consulted for status

Column clauses (secondary sources; the code text was not read):

* Long column notes and worked examples: https://www.scribd.com/document/511953450/Long-column, https://www.scribd.com/document/794122889/Long-Column-Example
* Bentley RAM / STAAD.Pro documentation of IS 456 slenderness: https://communities.bentley.com/products/ram-staad/w/structural_analysis_and_design__wiki/22926/concrete-design-as-per-is-456-2000-code-technical-details-for-the-bracing-parameter/revision/3, https://docs.bentley.com/LiveContent/web/STAAD.Pro%20Help-v2024/en/topics/Design_Codes/Indian_Codes/c-stpst_IS456_Slenderness_Effects.html
* Transverse reinforcement rules: https://civilengineeringweb.com/?p=3349, https://www.scribd.com/document/700539417/Columns
* Biaxial bending and P_uz: https://www.scribd.com/document/130508541/m10l26, https://infralens.in/term/biaxial-bending
* Effective length: https://infralens.in/handbook/effective-length-factors (one page there labels theoretical factors as Table 28: not relied on)

Flanged beam clauses (secondary sources; the code text was not read):

* Effective width and Annex G-2: https://engineeringhulk.com/civil/rcc-design/t-beam-l-beam/, https://limitstatelessons.blogspot.com/2015/09/Effective-flange-width-of-T-beams-and-L-beams.html, https://limitstatelessons.blogspot.com/2015/09/chapter-9-cont3.html, https://rcet.org.in/uploads/academics/rohini_65680000162.pdf, https://www.scribd.com/doc/316351967/m5l10
* Fig. 6 (conflicting): https://infralens.in/handbook/slab-span-depth-ratios
* Cl. 23.1.1: https://es.scribd.com/document/236237374/FLANGED-BEAMS, https://limitstatelessons.blogspot.com/2015/10/Deflection-control-preliminary-dimensions-of-flanged-beams-T-beams.html

Continuous beam clauses (secondary sources; the code text was not read):

* Cl. 22.2(b): https://www.pcepurnia.org/wp-content/uploads/2020/03/lec14-1.pdf, https://www.scribd.com/document/439952155/lec14-pdf, https://ce-deepanshu.github.io/RCC-Design.github.io/Continous_Beam.html
* Tables 12 and 13: https://limitstatelessons.blogspot.com/2015/08/chapter-7-cont3-analysis-of-continuous.html, https://cec.nic.in/webpath/curriculum/Module/Arch/Paper16/22/downloads/faq.pdf

Slab and footing clauses (secondary sources; the code text was not read):

* Tables 26 and 27 and Annex D: https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m8l19.pdf, https://limitstatelessons.blogspot.com/2015/04/chapter-17-cont7-coefficients-from-code.html, https://www.ktunotes.in/wp-content/uploads/2018/05/DCS-M5-Ktunotes.in_.pdf, https://engineeringhulk.com/civil/rcc-design/two-way-slab/, https://theconstructor.org/structural-engg/design-example-two-way-continuous-slab/239998/
* Tables 12 and 13: https://limitstatelessons.blogspot.com/2015/08/chapter-7-cont3-analysis-of-continuous.html, https://engineeringhulk.com/civil/rcc-design/formulas/
* Cl. 40.2.1.1 (k) and Annex D-1.8: https://cec.nic.in/webpath/curriculum/Module/Arch/Paper16/31/downloads/summary.pdf, https://engineeringhulk.com/civil/rcc-design/one-way-slab/
* Footings, Cl. 34: https://theconstructor.org/structural-engg/design-reinforced-concrete-footings/7325/, https://engineeringhulk.com/civil/rcc-design/isolated-footing/, https://www.ideastatica.com/support-center/support-center-knowledge-base/check-of-concrete-block-according-to-is

IS 456 status:

* BIS services portal, draft and amendment documents: https://services.bis.gov.in/tmp/CED19013804_03062024_1.pdf
* Listing of IS 456:2000 (R2021) and Amendment 6: https://shop.standards.ie/en-ie/standards/is-456-2000-r2021--184374_saig_bis_bis_3449967 and https://shop.standards.ie/en-ie/standards/is-456-amd-6-2024-184374_saig_bis_bis_3450013
* Report on the draft revision: https://pcci-website.pages.dev/insights/is-456-2025-revision-dam-engineers (secondary source; the BIS dashboard entry was not found)
