# Module note: the coefficient method on the per-span pipeline (STR-043)

Built 6 December 2026; released in 0.9.0 on 9 December 2026. Continuous beam 2.0.0 runs both methods through one engine. Tables 12 and 13 still size the sections. The bars' extents, cut-offs, anchorage, laps, stirrup bands, schedule and drawing now come from the elastic method's per-span detailing, for every span and every support. The coefficient method's own detailing and curtailment (`continuous_beam_detailing.py`, `continuous_curtailment.py`, about 1,400 lines) are gone.

| Item | State | Engine |
|---|---|---|
| STR-043 the coefficient method on the per-span pipeline of the elastic method | done | continuous beam 2.0.0 |

The rules are interpretations 124 to 126 in [CODE_REGISTER.md](../CODE_REGISTER.md). Interpretations 49, 51, 55, 65, 68 and 69 are superseded and marked there.

## How the coefficient method runs now

1. **The tables' beam** (`continuous_beam.tables_view`). The inputs of the coefficient method describe `spans` equal spans, one support width, one section and uniform loads. The engine turns them into the elastic method's input:
   * a row of the spans table for each span;
   * no support table, sections table, point loads or cantilevers;
   * no redistribution, and the support moments at the centre lines.

   The elastic method's own inputs (the spans table, point loads, redistribution, face moments, cantilevers, sections) are left out, and changing them changes nothing (a unit test).
2. **The effective spans** are those of Cl. 22.2(b), worked out with the greatest effective depth, one layer of T12 or of the bar size entered. This is the elastic method's rule, a little longer than with the bars chosen, on the safe side.
3. **Tables 12 and 13** (`table_forces`):
   * **Spans.** Each span takes Table 12 near its middle (end spans 1/12 and 1/10 of w l^2, dead and imposed; interior spans 1/16 and 1/12).
   * **Supports.** Each interior support takes its own value: next to an end support 1/10 and 1/9, the others 1/12 and 1/9. Each is the average of the values of the spans on either side (Cl. 22.5.1).
   * **Shear.** Each end of each span takes Table 13 on the total load over the effective span: 0.40 and 0.45 at an end support; 0.60 and 0.60 on the outer side of the support next to it; 0.55 and 0.60 on its inner side; 0.50 and 0.60 elsewhere.

   These are the design moments and shears. Nothing is redistributed (Cl. 22.5.1), so the sheet flags it, and Cl. 37.1.1(d) does not arise.
4. **The envelope fitted to the tables** (`continuous_elastic.fit_to_tables`, interpretation 125). The elastic analysis of every arrangement of Cl. 22.4.1 gives the envelope's shape: where the moments change sign, where the shear falls. The tables give its size:
   * the sagging of each span is scaled by k_s, so that its peak is the Table 12 moment;
   * the hogging of each half-span is scaled by k_h, so that at the support's centre line it is that support's Table 12 moment;
   * the shear of each half-span is moved by dV, so that at the face it is that of Table 13, never below nothing.

   Scaling moves no point of inflection, and the shear at d from the face is the table's value less the load over d, as before. The sheet gives k_s, k_h and dV for each span. The charts are titled "the shape of the elastic, the size of Table 12" and "the elastic, moved to Table 13 at the faces".
5. **From there**, the elastic method's pipeline does the rest, span by span and support by support:
   * bar selection with anchorage enforced;
   * the support sections with the bottom bars as compression steel;
   * tau_c at each end with the bars certain to reach that section;
   * the extents of the top bars (Cl. 26.2.3.4), cut-offs (Cl. 26.2.3.2), the anchorage of the bottom bars (Cl. 26.2.3.3(c)) with bends and U-hooks;
   * hangers lapped in compression, or support bars lapped in tension where they meet;
   * deflection, side face bars, the schedule (alike rows merged), quantities, an elevation of every span, and the cross-sections.

## What changed for a coefficient design

* **Outputs are per span and per support.** These replace the old groups (`end`, `interior`, `support_b`, `support_c`; `m_end`, `m_b`, `v_a` and the rest):
  * `reinforcement.span[i]`, `reinforcement.support[j]`, `reinforcement.layout[i]`;
  * `data.m_span`, `data.m_sup`, `data.ext`, `data.defl`;
  * `data.tables`, holding the table values, k_s, k_h and dV.

  `data.method` and `reinforcement.method` say which method designed the beam. The key results list each span's bottom bars and each support's top bars. The drawing has an elevation of every span, as for the elastic method. Designs saved before keep their stored results; they take the new outputs when next calculated.
* **The bars are those of 1.x** in all 16 cases of the hand check. The steel changes a little either way, since each span now has its own cut-offs and stirrup bands rather than one schedule for every interior span (kg):

  | Case | 1.x | 2.0.0 |
  |---|---|---|
  | default (4 spans of 5 m, M25, Fe 500) | 322.3 | 323.6 |
  | three spans | 237.3 | 239.1 |
  | five spans | 406.7 | 399.0 |
  | twelve spans | 617.7 | 598.0 |
  | wide supports | 799.1 | 762.4 |
  | heavy imposed load, compression steel | 627.9 | 644.8 |
  | Fe 415, M20, mild | 385.2 | 389.1 |
  | T-beam floor | 699.8 | 720.6 |
  | L-beam, l_0 entered | 246.4 | 246.6 |
  | no self-weight | 329.2 | 333.6 |
  | deep, side face bars, four legs | 2323.8 | 2317.1 |
  | fixed bar size | 368.5 | 369.9 |
  | light load | 133.8 | 133.2 |
  | narrow supports, T32 | 830.5 | 788.9 |
  | shallow, doubly reinforced supports | 405.2 | 410.4 |
  | narrow supports, T20, U-hooks | 209.6 | 213.8 |

* **Stirrups are closer.** tau_c now takes only the bars certain to reach each section (the first layer, or the continuing part of a single layer), not all of them: 125 and 150 mm against 150 and 175 mm in the default beam.
* **Stops** use the elastic method's wording:
  * "An effective span is less than 2.5 times the overall depth" (Cl. 29);
  * "No arrangement of up to two layers of bars carries the moment of span 1";
  * "The bottom bars that carry the moment of span 1 are too large to be anchored".

## What changed for both methods

**Top bars over a span with no point of inflection** (interpretation 126). Where a support's hogging runs the whole span, its bars used to run to the far support, and so did the far support's bars: two full sets along the span. Now each set is continued by the tension lap with the other and stops half a lap past mid-span. This holds as long as the far set's bars certain to run through carry at least a third of its steel (Cl. 26.2.3.4, 26.2.5.1(c)). The hogging at every section of the span is still checked against both sets, each counted in proportion to its embedment.

Four of the elastic hand check's 29 designs change, all to less steel (kg):

| Case | before | after |
|---|---|---|
| five unequal spans | 454.2 | 380.5 |
| short middle span | 389.9 | 364.2 |
| a cantilever at each end | 402.6 | 385.5 |
| a right cantilever on a shallower end span | 424.8 | 393.2 |

Without this rule, the coefficient method's three-span case would have gone from 237 to 305 kg on the new pipeline.

**The wide-supports case** first failed its lap checks on the new pipeline. The old rule only ever scaled the envelope up to the tables, so the elastic hogging at B (above Table 12 there) stayed above the moment the section was designed for. Fitting the envelope exactly (interpretation 125) settled it.

## Code

* `continuous_beam.py`: the input, Tables 12 and 13 (`span_moment`, `support_moment`, `support_shear`, `table_forces`), `tables_view`, and `design_continuous_beam`, which hands both methods to `continuous_elastic.design`.
* `continuous_elastic.py`: `fit_to_tables`; the sheet's sections 2 and 3 for the tables (the beam, Table 12 and 13 values, k_s, k_h, dV); `data.tables`.
* `continuous_elastic_detailing.py`: the "meet" layout of interpretation 126.
* `engineering/continuous.py`: the 1.x helpers (`support_moments`, `moment_at`, `hogging_extents`, `envelope`, `shear_envelope` and others) are removed; `support_moments_loads`, `envelopes` and the rest serve both methods.

## Validation

* **Hand check** (`tests/handcheck/check_continuous_beam.py`, rewritten):
  * Tables 12 and 13 are typed again and applied to the effective spans with d_max typed again.
  * The shapes come from the elastic method's hand check: Hardy Cross moment distribution of every arrangement, and statics along the spans. They are fitted to the tables by interpretation 125, worked out independently on the hand's own stations.
  * From there the elastic hand check's comparison runs: sections, bars, shear and every stirrup gap, extents, cut-offs, anchorage, laps and the resistance diagram, deflection. Its `compare` now takes the hand's envelopes as a parameter, and the stress block, SP 16 Table A and tau_c moved to `tests/handcheck/beam_by_hand.py`, which both checks import.
  * On top: the method, no redistribution, w_d and w_l, each Table 12 and 13 value, and k_s, k_h and dV for every span.
  * 189 results of the base case (7 of them worked by hand in the file) and 3182 values over 15 cases agree; 3 stop states.
  * Two faulty engines must be caught: the tables applied to the clear spans, and the shear left as the elastic analysis gives it (both caught).
* **The elastic hand check** checks interpretation 126 independently: a set may stop half a tension lap past mid-span only where its extent is the whole span and the far set's certain bars carry a third of its steel. 100 results of the base case and 2796 values over 28 cases agree; 3 stop states; 2 faulty engines caught.
* **Unit tests** (`tests/unit/test_continuous_beam.py`, rewritten, 28 tests):
  * the worked example, every table value by hand;
  * the positions of Tables 12 and 13 for five spans and for three;
  * the envelope's shape and size (points of inflection those of the elastic method without redistribution, k_s and k_h against the elastic peaks, the shear at the faces);
  * the elastic inputs ignored;
  * the three-span lap of interpretation 126;
  * Cl. 22.2(b) with wide supports;
  * compression steel at the supports, the extents, the meeting and hanger laps, the schedule's counts and weights, T-beams;
  * the drawing's views, validation, the three stops, references on every line;
  * a sweep of 108 beams;
  * curtailment, anchorage, bar selection with anchorage, U-hooks, and the compression steel kept at the supports.

  `tests/unit/test_continuous.py` tests the kernel that remains against classical results.
* **The browser walkthrough** designs the coefficient beam: span 1's elevation, then the sections chosen from the panel's picker. Its elastic beam CB2 now takes 432.5 kg of steel (484.1 before, interpretation 126). The estimate priced from it moves from Rs 91,717 to Rs 86,575, with the same increase of Rs 10,888 in its revision (12.58 percent). It passes with no console errors.

## Not yet

* Spans within 15 percent of each other (Cl. 22.5.1) are still entered as the longest (interpretation 49): the coefficient method's input has one clear span.
