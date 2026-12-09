# Module note: spans of their own sections (STR-048)

Built 6 December 2026; released in 0.9.0 on 9 December 2026. The elastic method of the continuous beam now takes a section for each span. A longer span is often made deeper, or wider, than the rest; each span's stiffness then enters the analysis, and each span and support is designed, detailed and drawn in its own section.

| Item | State | Engine |
|---|---|---|
| STR-048 a section (width, depth) for each span of a continuous beam | done | continuous beam 1.8.0 |

The rules are interpretation 94b in [CODE_REGISTER.md](../CODE_REGISTER.md).

## Input

**Spans of another section** (Geometry, elastic method only) lists the spans whose web width or overall depth differs from the beam's: span number, width b (the web b_w of a T or L beam), overall depth D. Left empty, every span has the beam's section, and the results are exactly those of 1.7.0. A span listed with the beam's own section changes nothing.

The flange (slab thickness and available width), the materials, the cover and the bar sizes are common to the whole beam. The table is checked:

* every span listed exists;
* no span is listed twice;
* for a T or L beam, each listed span's depth is at least 100 mm more than the flange thickness;
* each listed span's web is narrower than the flange width available.

The coefficient method (Tables 12 and 13) has one section by definition and does not read the table.

## What a span's section changes

* **Stiffness** (Cl. 22.3.1(a)). Each span's relative stiffness is the gross section of its web, I = b D^3/12, constant along the span. In the three-moment equation each span's flexibility is l/I; the sheet gives each I as a ratio to span 1. The flange is left out of I: it is common to all spans, and its effective width (Cl. 23.1.2) varies with each span's l_0, which would make a beam of one section look non-uniform.
* **Loads and spans**: each span's self-weight from its own section; each span's effective span (Cl. 22.2) with its own d.
* **Spans**: flexure, Cl. 37.1.1(d), the flange width (from its own web), shear and stirrups, deflection (k_f from its own b_w/b_f), curtailment and the anchorage of the bottom bars, all in the span's own section.
* **Supports**: the top bars are chosen to fit the narrower web beside the support and spread across each web. They are checked as the section of each span beside it, for the support's design moment: steel limits, the resistance, Cl. 37.1.1(d), and the clear spacing (Cl. 26.3.2, Table 15) in each web. Where the sections differ, the sheet gives the steps for each side ("Support 2, as span 1 (300 x 500)"), and the side of least resistance is recorded as the support's section.
* **Each side of a support**: the extents and cut-offs of the top bars into a span, and the shear at that end, use d in that span's section.
* **Cantilevers**: a cantilever has the section of the span next to it, for its self-weight, top bars, shear, deflection, stirrups and the bend at its tip.
* **Lateral stability** (Cl. 23.3) is checked for the most slender span.
* **Side face bars** (Cl. 26.5.1.3) go in the spans deeper than 750 mm only.

## Detailing and outputs

The top is flush and the soffit steps at the supports: over a support, the deeper section beside it runs through.

* **Schedule**: stirrups of each span's own size, and those of a cantilever of its span's; side face bars only where a span needs them. A note gives the sections and says how the top bars spread where the webs differ in width.
* **Quantities**: concrete for each span in its own section, each support in the larger section beside it, each cantilever in its span's. Formwork for each span, plus the face of the step at a support where the section changes.
* **Drawing**: each span's elevation at its own depth, the soffit stepping down over a support of a deeper span, with that depth dimensioned. Section B-B is drawn at the face of the span that governs. A note gives the sections.
* **Data**: each span's section, self-weight and relative stiffness; each support's result as each span beside it (d, clear spacing, required steel, resistance, x_u).

## Validation

* **Hand check** (`tests/handcheck/check_continuous_elastic.py`). The moment distribution by Hardy Cross now takes each span's stiffness 4I/l (3I/l for an end span). Every comparison is in each span's own section: d typed again from the bars' centroid, and support bars checked in each adjacent web for steel, resistance, 0.04 b D, the clear spacing and Cl. 37.1.1(d). There are seven new cases:
  * a deeper middle span;
  * a wider and deeper long span with a left cantilever;
  * a shallower end span with 30 percent redistribution;
  * a T-beam with one span deeper than 750 mm and four-legged stirrups;
  * face moments with supports and sections of their own;
  * a right cantilever on a shallower end span in Fe 415;
  * every span listed, one with the beam's own section.

  There is also a new stop state: one span listed so deep that it is a deep beam. In all, 2674 values over 28 cases and 96 results of the base case agree. The coefficient method's hand check is unchanged at 897 values over 15 cases.
* **Faulty engines.** The hand check now runs two faulty engines on the deeper-middle-span case and requires that it report each:
  * the stiffness left out: the support moments are 317.2 kN m against 295.9 by hand;
  * a support's bars chosen for the right-hand span alone: support 2 has too little steel as span 1's section and resists 198.6 kN m against 251.5.
* **What a stiffer span does.** A deeper middle span holds its supports against rotation. Their moments fall and its own sagging rises, though it is heavier. In the limit of an infinitely stiff middle span, the end spans become propped cantilevers, w l^2/8 (a unit test).
* **Unit tests** (`tests/unit/test_continuous_elastic.py`, nine new):
  * the three-moment equation with stiffness against the closed form for two spans;
  * stiffness ratios only matter, and equal stiffness gives the uniform result;
  * the table's validation;
  * a span listed with the beam's own section changes nothing in any output;
  * the deeper middle span's moments, sides and sheet;
  * a wider span's spread bars, stirrups, concrete, formwork and stepped elevation;
  * side face bars in the deep span only;
  * the deep-beam stop;
  * a random sweep of thirty beams with sections, cantilevers, four legs and face moments.
* **The browser walkthrough** makes span 2 of the elastic beam 650 mm deep and shows the elevation of span 3, stepped over support 3.

## Not yet

* A haunch, or a change of section within a span: the section is constant along each span.
* A flange that differs from span to span.
* A section per span for the coefficient method: it keeps one section, as Tables 12 and 13 require. (Its move onto the per-span pipeline, STR-043, is done: module note 11.)
