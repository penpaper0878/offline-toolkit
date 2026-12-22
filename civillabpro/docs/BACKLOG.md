# CivilLabPro OS: development backlog

Ordered within each epic. IDs are stable: refer to them in commits and in [PROJECT_MEMORY.md](PROJECT_MEMORY.md).
State: **done**, **next** (the item to start with), **ready** (can be started), **later** (needs something before it), **dropped** (not required, by the owner's decision).

## Done (versions 0.1 to 0.4)

| ID | Item |
|---|---|
| PLAT-001 | Monorepo layout, backend and frontend toolchains, lint, CI |
| PLAT-002 | Configuration with production guards |
| PLAT-003 | Portable schema on PostgreSQL and SQLite, Alembic history, schema drift test |
| IDN-001 | Organisation registration, login, rotating refresh tokens, lockout, password change |
| IDN-002 | Roles and permissions, user administration, last-owner protection |
| IDN-003 | Tenant isolation with tests on every endpoint |
| IDN-004 | Audit trail |
| PRJ-001 | Project register: create, search, filter, update, delete |
| ENG-001 | Calculation sheet model (steps, checks, flags) |
| ENG-002 | IS 456 rule functions with cross-checks |
| ENG-003 | Drawing model with SVG, DXF and PDF renderers |
| STR-001 | Beam engine 1.0.0 with independent hand check |
| STR-002 | Element registry, generic design storage, revisions, approval |
| STR-003 | PDF calculation report, Excel bar schedule, DXF drawing |
| UI-001 | Shell: ribbon, sidebar, document tabs, status bar, themes |
| UI-002 | Command palette with search, floating calculator, shortcuts |
| UI-003 | Design workspace with dockable panels and schema-driven property grid |
| UI-004 | Dashboard, projects, structural catalogue, users and roles |
| OPS-001 | Single-process serving of the client, Dockerfile, compose file |
| OPS-002 | Alembic ignores tables owned by PostgreSQL extensions (0.1.1) |
| STR-010 | Column engine 1.0.0: slenderness, minimum eccentricity, additional moments, biaxial bending, ties (0.2.0) |
| ENG-004 | Section analysis kernel `rc_section` (0.2.0) |
| UI-005 | Charts in the result contract, the workspace and the PDF (0.2.0) |
| ENG-005 | Slab rules kernel `is456_slabs`: Tables 12, 13, 26, 27, Annex D, slab shear factor (0.3.0) |
| STR-011 | One-way slab: simply supported and continuous strips (0.3.0) |
| STR-012 | Two-way slab, corners held down (Table 26) or free (Table 27), torsion steel (0.3.0) |
| STR-013 | Isolated footing: plan, depth, one-way and punching shear, central band, anchorage, bearing (0.3.0) |
| UI-006 | Drawing tabs follow each element's views; vertical text in drawings (0.3.0) |
| STR-014 | Beam engine 1.1.0: flanged sections (T and L), Annex G-2, Fig. 6, rib quantities and drawing (0.4.0) |
| UI-007 | Conditional property rows on a list of values (`show_if` with several values) (0.4.0) |
| PLAT-010 | Desktop app: Electron shell over the one-process server (`app/serve.py`: migrate, then serve, watching the shell), SQLite in the user's data folder, PyInstaller server bundle, Linux AppImage and Windows NSIS installers built and smoke-tested in CI (0.5.0) |
| PLAT-021 | Database sessions end before the response is sent (`Depends(get_db, scope="function")`), with a test over every route: with FastAPI's default scope a write was committed after its success response, so an immediate read could miss it (a defect since 0.1.0, found by the desktop smoke test) (0.5.0) |
| UI-008 | Table fields in the property grid: lists of records from the input schema, rows added and removed, validated cell by cell (0.5.0) |
| STR-015 | Continuous beam 1.0.0: equal spans by Tables 12 and 13, elastic placing of the points of inflection, schedule for the whole beam (0.4.0) |
| ENG-006 | Continuous beam analysis kernel `continuous.py` (three-moment equation, Cl. 22.4.1 arrangements, envelope) (0.4.0) |
| STR-016 | Curtailment (Cl. 26.2.3, with the three conditions of 26.2.3.2) and stirrup zones for the simple and the continuous beam (0.4.0) |
| STR-017 | Anchorage at simple supports and points of inflection, Cl. 26.2.3.3(c), enforced in bar selection, bends and curtailment (0.4.0) |
| STR-038 | Continuous beam 1.3.0: Cl. 26.2.3.3(c) in its bar selection, with its own stop message (0.5.0) |
| STR-042 | Continuous beam 1.6.0: cantilevers at either or both ends (elastic method): their moments in the analysis, each loaded and unloaded; the support designed with top bars to the tip; shear, deflection (ratio 7) and anchorage of the cantilever; bottom bars raised where a support needs compression steel; uplift warned (0.6.0) |
| STR-040 | Continuous beam 1.6.0: support sections designed for the moments at the faces of monolithic supports (Cl. 22.6.2), an option of the elastic method (0.6.0) |
| STR-041 | Continuous beam 1.7.0: a width for each support of the elastic method; Cl. 22.2 per span with its two supports, cantilever lengths, end anchorage, bar lengths, quantities and drawings per support; the section per span split to STR-048 (0.7.0) |
| STR-044 | Strap footing 1.0.0: an exterior column at a property line on an eccentric pad, tied by a rigid strap to an interior column on its own pad; reactions by statics; the strap's hogging, shear zones and stirrups; pad 1 across the strap; pad 2 by the isolated footing engine; bearing for the columns' whole loads (0.7.0) |
| STR-045 | Combined footing 1.1.0: service moments at the columns in the plane of the length; the plan centred on loads and moments, the moments couples in the statics, a flag that they are one load case (0.7.0) |
| STR-020 | Combined footing 1.0.0: two rectangular columns on a rectangular footing of uniform depth; plan centred on the loads or from a property line; bending and shear along and across, bands under the columns, punching (cut by the edges, merged where the perimeters overlap), development at the stress of each section, bearing; strap and trapezoidal footings split to STR-044 (0.6.0) |
| PLAT-018 | Backup and restore (`docs/OPERATIONS.md`): project archives exported and imported between installations as calculated; a backup of a single-organisation SQLite database from the client; restore from the desktop menu, the old database kept (0.6.0) |
| STR-036 | Continuous beam 1.5.0: elastic analysis of two to twelve spans of any length, uniform and point loads, redistribution by Cl. 37.1.1; every span and support designed, detailed, curtailed and drawn; table inputs in the property grid and the report; a view picker for drawings of many views (0.5.0) |
| STR-039 | Continuous beam 1.5.0: bottom bars are not curtailed where a support uses them as compression steel (a defect of 1.1.0 to 1.4.0) (0.5.0) |
| STR-037 | Beam 1.4.0, continuous beam 1.4.0: U-hooks (16 phi) where a 90 degree bend is not enough for Cl. 26.2.3.3(c); L_0 measured to the start of the bend or hook (correcting STR-017), and the footing's bend likewise (footing 1.1.0) (0.5.0) |
| EST-001 | Schedules of rates imported from CSV or Excel (headings prefixed to their items, chapters, a report of the rows skipped), searched by code and words; none shipped (0.8.0) |
| EST-002 | Rate analysis in the CPWD form: materials, labour, plant, sundries, water charges, overheads and profit, output quantity; the rate worked out live (0.8.0) |
| EST-004 | Measurement book: entries of work done against an issued estimate's items, numbered and dated, measured by the estimate's rules and checked by a second person; progress, balance and excess per item, valued at the estimate's rates; PDF; carried in project archives (0.8.0) |
| EST-003 | Estimates of a project: items from a schedule, an analysis or entered, quantities measured, taken from a design (revision recorded, stale flagged) or entered; percentage additions; abstract worked out by the server; four-eyes issue and revisions; Excel with live formulas and PDF; carried in project archives (0.8.0) |

## Epic STR: structural design

| ID | Item | State | Notes |
|---|---|---|---|
| STR-009 | Compare the column, slab and footing clauses with the printed code | dropped | not required (owner, 9 December 2026); the cross-check lists in CODE_REGISTER.md stay as the record of what rests on the text as commonly published |
| STR-033 | Slab: unequal support moments of adjacent panels (Annex D-1.1 distribution) | done | 0.11.0: a new element, RCC slab panels (`slab_panels` 1.0.0), interpretations 153 to 159; a floor of two-way panels on a rectangular grid of bays (tables of clear spans), the perimeter's edges entered; each panel by Table 26; at each common edge the difference of support moments distributed by stiffness, 1/l with three-quarters to a discontinuous far edge, once (Cl. 24.4.1), or the larger taken as an option; the span moments adjusted, a span left hogging stops; top bars past the parabola's point of contraflexure where a support moment rises; every panel checked; one schedule, take-off and plan for the floor; hand check; [note](modules/33-slab-panels.md) |
| STR-034 | Footing: sloped and stepped footings | done | 0.11.0: isolated footing 1.5.0, interpretations 148 to 152; a Top input (flat, sloped, stepped) with the edge depth; compression on the section's own width above the neutral axis (`rc_section.Tiered`, Cl. 34.1.1); bending, one-way shear and punching at every section; development beyond the step; the frustum of Cl. 34.4 kept under the top; the least concrete when the depths are blank; prismatoid volume, drawing to the shape, hand check; [note](modules/32-sloped-stepped-footings.md) |
| STR-035 | Footing: pressure distribution with moments for bending (instead of the uniform maximum) | done | 0.11.0: isolated footing 1.4.0; bending, one-way shear and punching from the linear pressure of a rigid footing (Cl. 34.2.3.1), the lighter face checked to be sagging; the uniform maximum kept as a choice; [note](modules/28-footing-pressure-under-moments.md) |
| STR-048 | Continuous beam: a section (width, depth) for each span | done | continuous beam 1.8.0, interpretation 94b: a table of the spans of another section (elastic method); stiffness b D^3/12 of each web in the three-moment equation; each span designed, detailed and drawn in its own section, each support in the section of each span beside it; the soffit steps at the supports; module note 10 |
| STR-043 | Continuous beam: the coefficient method on the per-span pipeline of the elastic method | done | continuous beam 2.0.0, interpretations 124 to 126: the tables' beam on the elastic method's pipeline; Tables 12 and 13 per span, support and face; the elastic envelope fitted exactly to them for the bars' extents, cut-offs and stirrups; outputs per span and per support; the 1.x detailing and curtailment removed; top bars over a span with no point of inflection lapped past mid-span (both methods); module note 11 |
| STR-046 | Moments across a combined footing and horizontal loads (sliding, the moment of the shear at the base) | done | combined footing 1.3.0, interpretations 127 to 133: moments across and horizontal shears at each column, dead loads and the friction at the base as inputs; the pressure at the corners with the shears' moment about the underside, the width found at the depth it takes; each band for its column's load and moment across, linear or a triangle, on its heavier side; sliding (Cl. 20.2) and overturning (Cl. 20.1); module note 12 |
| STR-047 | Trapezoidal combined footing, for a heavier column at a property line where a strap does not suit | done | trapezoidal footing 1.0.0, interpretations 134 to 140: the plan from the property line to column 2's outer face with its centroid on the resultant, the least widths in 50 mm steps; the combined footing's statics with a quadratic line load; sagging at the faces (a nib shorter than the cover as plain concrete), hogging at every section between the columns over its own width; fanned bars along, clear at the narrow end; bands across for the widest strip, each bar developed at its own strip's stress; widened up to 3 m for the bars, then a stop; module note 13 |
| STR-018 | Beam: calculated deflection and crack width | later | Annex C, Annex F |
| STR-019 | Ductile detailing | later | IS 13920:2016; needs frame context |
| STR-049 | Footings: the moment a column transfers by eccentric shear on the punching perimeter | done | isolated footing 1.3.0, combined footing 1.4.0, trapezoidal footing 1.1.0: the flat slab clauses (Cl. 31.3.3, 31.6.2.2) on each perimeter, the moment about its centroid (cut by an end, merged round two columns); clause text to confirm (interpretation 133, note 25) |
| STR-021 | Pile cap | done | 0.12.0: pile cap 1.0.0 (`pile_cap`), interpretations 160 to 165: a rectangular cap on 2 to 16 piles under one column (rows and columns at one spacing, or five); the fewest piles that carry the load; rigid-cap reactions with moments both ways against the safe load and uplift; bending at the column faces and, on two and four piles, the ties of a truss; one-way shear by Cl. 34.2.4.2, the shear at the faces within tau_c,max, punching round the column and each pile; development of the cap's bars with their legs, the column's and the piles' bars; IS 2911 (Part 1/Sec 2) cited as a whole and added to the catalogue |
| STR-050 | Pile cap: three piles in a triangle | done | 22 December 2026: pile cap 1.2.0, interpretation 206: three piles at the corners of an equilateral triangle, P3 on the B axis, under the practice outline (the triangle's sides t = D_p/2 + e beyond the piles, its corners cut square to the medians); tried after two piles under "fewest piles"; a band of bars over each pair of piles, alike and bent up, in three layers, with a mesh at the minimum for slabs above; the truss's thrust at each pile resolved onto its two bands; bending and one-way shear on sections every 30 degrees, a band counted at the cosine of its angle (for shear, the bands whose bars cross the section); punching round the column and each pile within the outline; a pile in tension refused; `app/engineering/polygon.py` for the outline; 2500 kN on 500 piles 2424 x 2099 x 900, 7-T20 @ 100 bands, 239.9 kg and 2.996 m3 against 279.4 kg and 4.232 m3 on four (note 34) |
| STR-065 | Pile cap: caps for two or more columns | later | split from STR-050: the columns' loads and the piles' reactions as a rigid body; bending between the columns as a beam on the piles, the hogging between them, and punching round each column |
| STR-051 | Pile cap: top bars where piles in tension bend the cap upward, and side-face bars in deep caps | done | pile cap 1.1.0, interpretations 191 and 192: where the lighter column face hogs, top bars for that moment across the whole width, one bar size (the smallest that passes), inside the bottom bars' legs and bent down at both ends, with the shear on that side against tau_c of the top bars and their development checked (check `sagging` and its warning gone); side-face bars on the four faces of a cap deeper than 750 mm, 0.0005 t D a face with the web t the cap's least side up to 500 mm, at most 300 apart; a strut only to a pile in compression beyond a quarter of the column (1.0.0 gave a pile in tension on the column's line a small tie) |
| STR-023 | Retaining wall (cantilever) | done | 0.12.0: retaining wall 1.0.0 (`retaining_wall`), interpretations 166 to 172: a cantilever wall per metre run, the earth face vertical and the front battered; Rankine's pressure for a level or sloping backfill with a surcharge; overturning and sliding by Cl. 20.1 and 20.2 on the plane through the heel's end; the pressure under the base in two cases, within the middle third and the safe bearing pressure; the stem with every other bar stopped (Cl. 26.2.3.1), the heel's top bars and the toe's bottom bars, shear, the bars developed with their bends and legs; the least base thickness, stem, width and toe that pass; Rankine's least founding depth; the counterfort wall moved to STR-052 |
| STR-052 | Retaining wall: the counterfort wall | later | the stem and the heel as slabs spanning between counterforts (two-way near the base), the counterfort as a T-beam |
| STR-053 | Retaining wall: a shear key and the passive pressure of the soil in front | done | retaining wall 1.1.0, interpretations 193 to 195: the resistance to sliding chosen, friction alone (the default, as 1.0.0), friction and Rankine's passive pressure on the base's front face, or friction and a shear key below the stem, 0.9 times the passive thrust counted (Cl. 20.2); the key's depth the least in 50 mm steps from 150 to 600 mm at the least base with a 600 mm key, none where friction suffices, or entered up to 1000 mm; the key a cantilever under 1.5 times the full passive pressure, its width the least from the stem's at which its U-bars pass (bending, shear with k, spacing, size, development straight into the base, the area also A_s L_d / room); the key's U-bars and bars along in the schedule, its concrete and trench in the take-off, the key in the section |
| STR-060 | Retaining wall: widen the base before thickening it where the width is not set by sliding | done | 22 December 2026: retaining wall 1.5.0, interpretation 205: from the least thickness at the least stable width, the search walks down in 50 mm steps widening the base as it thins (up to a quarter, the toe in order of the most even pressure) and takes the cheapest wall, the steel weighed against the concrete at a ratio of rates entered (default 10); the 6 m high-friction wall 4250 x 550 for 4050 x 950, the 7 m 5150 x 650 for 4600 x 1250; ordinary walls unchanged (note 35) |
| STR-054 | Retaining wall: a water table behind the wall | done | 22 December 2026: retaining wall 1.2.0, interpretations 199 and 200: a level water table h_w below the top of the backfill, or drained (the default); below it the soil saturated, its effective pressure on gamma' = gamma_sat - gamma_w and the water's full pressure added, on the stem and the heel's plane; the water in front at the same level but not above the ground there; the uplift linear between the heads at the heel's and the toe's ends, an overturning action and taken off the friction; the passive pressure and the key's load on gamma' below the water in front; a stop where the uplift exceeds the weight; the table drawn; the earthquake split to STR-061 and layered or cohesive soils to STR-062 (note 35) |
| STR-061 | Retaining wall: the earthquake's pressure (IS 1893 (Part 3)) | done | 22 December 2026: retaining wall 1.3.0, interpretations 201 to 203: the earthquake chosen, alpha_h entered and alpha_v entered or two-thirds of it; both senses of alpha_v; Mononobe and Okabe's C_a on the heel's plane (delta = beta) with the increments at H_v/2 and 2 H_v/3, and C_p in front; the inertia of the wall and the soil over the heel; overturning, sliding, the middle third and the bearing pressure (increased by an entered percentage) in each case; the stem with the increments and its inertia, the heel and the toe from all six cases, the key on the larger of K_p and C_p; a drained backfill only, the earthquake with a water table split to STR-063 (note 35) |
| STR-062 | Retaining wall: layered or cohesive soils | done | 22 December 2026: retaining wall 1.4.0, interpretation 204: one soil or two or three level layers, each with gamma, phi, c' and gamma_sat; Rankine's pressure with Bell's term for cohesion on the vertical effective stress, nought above the tension crack and not less than an equivalent fluid's 5 kN/m3 in a cohesive layer; the surcharge's share the thrust with it less that without; the deepest layer the soil in front and under the base, its cohesion left out of the passive pressure and the least depth; a level backfill and the static case only, the rest split to STR-064 (note 35) |
| STR-063 | Retaining wall: the earthquake with a water table behind the wall | later | from STR-061: the water's dynamic pressure (Westergaard's, or the free water in the pores), the saturated soil's inertia and the reduced effective stress in the Mononobe and Okabe thrust; refused now (interpretation 201) |
| STR-064 | Retaining wall: a sloping layered or cohesive backfill, and the earthquake with one | later | from STR-062: Rankine's pressure for a sloping cohesive backfill, layers parallel to a slope, and Mononobe and Okabe's pressure with cohesion or layers; refused now (interpretation 204) |
| STR-022 | Staircase | done | 0.12.0: staircase 1.0.0 (`staircase`), interpretations 173 to 179: one straight flight of a waist-slab stair spanning along its length, simply supported on beams at its risers, on landings spanning across it, or with its landings as one slab (Cl. 33.1(a), (b), (c)); the loads per square metre of plan, sides built into walls and the open well's landings (Cl. 33.2); the waist normal to the soffit (Cl. 33.3); flexure, the least steel, bar size and spacing, shear at d from the faces with k, deflection on the horizontal span; top bars at the supports by Annex D-1.6 as practice; the bars beyond the supports and crossing below the top landing, each L_d past the kink; the least waist that passes with the bars the area needs |
| STR-055 | Staircase: stairs spanning across, between stringer beams or walls, and cantilevered treads | done | stair spanning across 1.0.0 (`stair_across`), interpretations 196 to 198: each step with its share of the waist a slab across the flight, between walls or stringer beams (Cl. 22.2(a)) or cantilevered from one side (Cl. 22.2(c)); the load perpendicular to the flight bending it, the waist alone designed between walls and the step's mean depth for a cantilever; the bars a step limited by their clear spacing and added for the deflection (basic 20 or 7); the cantilever's bars bent down into the support for L_d at their stress; the distribution bars along the flight, bent to the steps for a cantilever; the reactions on the supports per metre; note 39 |
| STR-056 | Staircase: the landings that span across the flight (Cl. 33.1(b)), designed as slabs carrying its reactions | done | staircase 1.1.0, interpretations 184 and 185: each landing a one-way slab simply supported at its sides, its span by Cl. 22.2(a), carrying the flight's reaction spread over a strip e each side of the span's end with its own load beyond the span; bars across on the flight's bars along, top bars at its supports, shear, deflection and anchorage checked (13 checks each), counted in the waist search; the landings' bars in the schedule, their concrete and formwork in the take-off, and a section across each landing |
| STR-057 | Dog-legged stair | done | dog-legged stair 1.0.0 (`dog_legged_stair`), interpretations 180 to 183: a whole dog-legged stair from floor to floor, the riser H / n and the two flights' risers, each flight with its part of the mid landing as one slab (Cl. 33.1(c)) designed by the staircase engine, the landing over the well carried half by each flight, one waist for both flights and the landing, the landing's distribution bars across its whole breadth and bars along between the flights, the well's strip checked as a slab spanning across it; a plan of the stair, a section along each flight and one across the landing |
| STR-058 | Open-well stair | done | open-well stair 1.0.0 (`open_well_stair`), interpretations 186 to 189: a whole open-well stair from floor to floor, the riser H / n and three flights' risers round a well as wide as the middle flight's going, each flight with its quarter landings as one slab (Cl. 33.1(c)) designed by the staircase engine, each landing common to two flights at right angles carrying half its load on each (Cl. 33.2), one waist for the stair, the two flights' main bars crossing in each landing (the larger moment's outermost, the inner layer's moment of resistance at its smaller depth, each flight's mains as the other's distribution bars); a plan of the stair and a section along each flight showing the other flight's bars end on |
| STR-059 | Quarter-turn stair (two flights at right angles at one quarter landing) and four flights round a well | done | open-well stair 1.1.0, interpretation 190: the element's Flights, two, three (the default) or four; two at one quarter landing, no well, the hall G_1 + W by W + G_2; four round a well G_2 by G_1, flights 1 and 3 alike, the fourth back over the floor at the first's foot, its going at most the well's and a landing's; each flight between spanning across the hall between the walls beyond its landings; the crossing checks at each landing; a plan for each layout and a section along each flight, a short flight's labels under its bottom landing (the staircase's and dog-legged stair's sections too) |
| STR-024 | Water tanks to IS 3370: rectangular, circular, GSR, ESR | later | with phase 3 |
| STR-025 | Box culvert and pipe culvert | later | IRC loading; with phase 4 |
| STR-026 | Load combinations of IS 875 and IS 1893 | later | needed once frame forces are imported |
| STR-027 | Compare two revisions of a design side by side | done | 0.11.0: the inputs that differ, the results, every check matched by its identifier, the quantities and the steel by diameter, each revision as worked then; in the Revisions panel and as a PDF (note 26) |
| STR-028 | Design groups: one design applied to several members, schedule multiplied | done | 0.11.0: every element takes a number of members and their marks; the calculation is one member's, the schedule (number each and total number), the quantities and the steel and concrete in the key results are the group's, one member's beside them; the estimate takes the group's quantities (note 29) |
| STR-029 | Circular columns, and helical reinforcement (Cl. 39.4) | done | 0.11.0: a new element, `circular_column` (engine 1.0.0): a circle in `rc_section`; the resultant moment at the weaker of five orientations of the bars; a helix to Cl. 39.4.1 and 26.5.3.2(d) or circular ties; the 1.05 on the axial formula; schedule with the helix's developed length, drawing, hand check (note 31) |
| STR-030 | Effective length from storey stiffness (Annex E charts) | later | needs beam and column stiffnesses at both ends |
| STR-031 | Column stack: several lifts, lap positions, bar changes between storeys | later | |
| STR-032 | Column forces imported from an analysis file (STAAD, ETABS exports) | later | with STR-026 |

## Epic EST: estimation

| ID | Item | State | Notes |
|---|---|---|---|
| EST-005 | Running account and final bills from the measurement book's checked entries, with deviations from the estimate | done | interpretation 119: premium on the value up to date, deductions on this bill, four-eyes pass, the final bill closes the book; deviations are shown in the book's progress |
| EST-009 | Advances, secured advances and recoveries of materials issued in bills; price variation clauses | later | from EST-005; departments' forms differ |
| EST-006 | Rate analysis lines priced from a schedule's basic rates (materials, labour, carriage), so an analysis follows a new schedule | done | interpretation 120: lines keep the item's code; repricing by code where the units agree, the rest reported; shown before it is saved |
| EST-010 | Estimate items priced from a rate analysis offered its new rate after the analysis is repriced (as stale design quantities are) | later | from EST-006; today the item keeps its rate until taken again |
| EST-007 | More quantities from the designs: excavation and the levelling course from a footing's plan, shuttering by type | done | interpretation 121: the levelling course always, the excavation and backfill given the founding depth (a new input of the three footings); an estimate item takes any of them. Shuttering: each element's formwork is one type of a schedule (footings, columns, beams, slabs), so the per-design figure already maps to one item |
| EST-011 | The levelling course's thickness and margin, and a working space or side slopes for the excavation, as inputs | later | from EST-007; fixed at 75 mm, 150 mm and vertical sides today |
| EST-008 | Compare two revisions of an estimate; an estimate's history | done | interpretation 122: each revision recorded as issued (`estimate_revisions`, migration 0005); history page, comparative statement on screen and as a PDF, an earlier revision's PDF reprinted; carried in project archives |
| EST-012 | A reason recorded against each deviation of a revised estimate, printed in the comparative statement | later | from EST-008; today the revision's notes carry the reasons |

## Epic STD: standards library

| ID | Item | State | Notes |
|---|---|---|---|
| STD-001 | Register of standards: editions, status, amendments, the built-in register (the standards the engines and estimates rest on), import and export | done | `standards` (migration 0006); no code text shipped (D13); an edition out of force that the engines cite is warned of |
| STD-002 | Clause index and search: the engines' citations (generated from their source), the organisation's entries, references in calculations opening their clause, the designs citing a clause | done | interpretation 123, D41; `standard_clauses`; designs read through the structural service |
| STD-003 | Notes on clauses, signed; bookmarks with a private note | done | `standard_notes`, `standard_bookmarks`; a note edited by its author only |
| STD-004 | Hits from the library in Ctrl K search | done | 0.9.0: up to six lines under Standards library, and "Show all" opening the register's search |
| STD-005 | References of other publishers in the parser: IRC (`IRC:112-2020`, `IRC SP:16`), NBC parts, CPHEEO manual chapters | later | with the first engine that cites them (highway, water) |
| STD-006 | Amendments in the register's CSV import and export | done | 0.9.0: a file of their own, one row each, read by the same import; "Amendments CSV" exports it |
| STD-007 | A reminder when a standard's status was last checked more than a year ago | done | 0.9.0: a current or under-revision standard is due a year after its check, or at once when undated; on the register and its page, with "Record a check today"; the built-in register dates IS 456's check |

## Epic PLAT: platform

| ID | Item | State | Notes |
|---|---|---|---|
| PLAT-011 | Auto-update of the desktop app | later | installers exist (PLAT-010); needs a release channel |
| PLAT-022 | Code-signing of the desktop installers | dropped | not required (owner, 9 December 2026); the installers stay unsigned and SmartScreen warns on the first run |
| PLAT-023 | macOS build of the desktop app | later | the shell is platform-neutral; needs a Mac runner and notarisation |
| PLAT-012 | File storage port (S3-compatible and local folder), `files` table | done | 0.11.0; a project's files: upload, list, download checked against the digest, rename, delete; in the archive (format 4) and the backup (note 30) |
| PLAT-013 | Document control register and transmittals | later | after PLAT-012 |
| PLAT-014 | Job queue (Redis, Celery) and job status API | later | first needed by WAT-030 |
| PLAT-015 | WebSocket channel for notifications and job progress | later | with PLAT-014 |
| PLAT-016 | Word export of reports | done | 0.9.0: `report.docx` for every element and every revision, from the same generic result as the PDF (python-docx); the title block in the page header, page numbers as fields, the drawings and charts as pictures drawn by `raster.py` exactly as the PDF draws them; a Report Word button in the ribbon and the revision panel; module note 19 |
| PLAT-017 | Organisation branding on reports (logo, address, title block) | done | 0.9.0: the owner's Organisation page (name, type, address, contact line, logo, a preview of the title block); the logo in a panel of every PDF and Word title block, the address and contact at the foot of every page, the name, address and contact at the top right of the Excel schedules; the browser print too; module note 20 |
| PLAT-019 | Structured request logging, metrics, error tracking | done | 0.9.0: a request id on every answer; an access line per request (JSON in production, text on the desktop) with the route, status, time and the user's ids, nothing personal; an unexpected error logged with its traceback and answered with the id as a reference; Prometheus metrics behind `CLP_METRICS_TOKEN`; screens that fail show what failed and report it to the log; the desktop log rotated at 5 MB; module note 21 |
| PLAT-020 | Indian number formatting and optional Hindi / Gujarati interface | later | |

## Epic IDN: identity and access

| ID | Item | State | Notes |
|---|---|---|---|
| IDN-010 | Per-project membership | done | 0.9.0: a project may be restricted to its members (`project_members`); owners and administrators open every project and change access (`project:access`); to anyone else a restricted project and everything in it is not found, on every route and in every list, count, search and the audit trail (entries now record their project); members act with their organisation role; an Access card on the project settings page; module note 22 |
| IDN-011 | Custom roles per organisation | later | after IDN-010 |
| IDN-012 | Refresh token in an httpOnly cookie for the web deployment | done | 0.9.0: with `X-CLP-Session: cookie` the auth endpoints set the refresh token as an httpOnly, SameSite=Strict cookie for `/api/v1/auth` (Secure over HTTPS) and leave it out of the body; without the header, body mode as before for scripts; the client (the desktop's too, being same-origin) keeps only a hint, and moves a token an earlier version stored into the cookie once; module note 23 |
| IDN-013 | OIDC single sign-on (Google, Microsoft, government SSO) | later | |
| IDN-014 | Password reset by email; invitations | done | 0.9.0: a mail port (SMTP), one-time links, the link handed over where there is no mail ([note](modules/24-invitations.md)) |
| IDN-015 | Two-factor authentication (TOTP) | later | |
| IDN-016 | Rate limiting on auth endpoints | done | 0.11.0: per-address limits in the server, beside the account lockout: 20 failed sign-ins or link uses, 5 reset requests, 10 registrations per 15 minutes, then 429 with `Retry-After`; successful sign-ins and refreshes not counted; per process, in memory; off on the desktop; the proxy's trust list a deploy setting, with an nginx block in OPERATIONS.md; [note](modules/27-sign-in-limits.md) |
| IDN-017 | Digital signature (DSC) on issued reports | later | with LIMS |

## Epic UI: client

| ID | Item | State | Notes |
|---|---|---|---|
| UI-010 | Edit project details; project settings page | done | 0.9.0: every detail including the job number (unique, case-insensitive), sent as changed fields only; nulls for required fields refused, optional texts cleared; the audit records old -> new; delete moved to the settings page; module note 14 |
| UI-011 | Revision history panel in the workspace | done | 0.9.0: a Revisions panel beside the property grid; each revision's saver, checker and dates, its report, schedule and drawing as worked then, its inputs and results against the screen, and its inputs loaded back to save again; migration 0007 (the checker of a superseded revision, backfilled from the audit log); archive format 3; module note 15 |
| UI-012 | Print view of the calculation sheet from the browser | done | 0.9.0: Print on the ribbon or Ctrl P prints the calculation as a document (title block, summary, inputs, sheet, checks, schedule, quantities, drawings, charts) in the light palette; a saved revision as stored, a trial marked as not a revision of record, a notice while the results do not match the inputs; module note 16 |
| UI-013 | ESLint with the React hooks rules in CI | done | 0.9.0: `npm run lint` (the hooks plugin's recommended set with the compiler checks, JavaScript and typescript-eslint recommended; no warnings allowed) in the frontend CI job; the linter is a package of its own in `frontend/lint/` with TypeScript 6 for its parser; the 28 first findings fixed, none switched off: named dock panels, dialog contents that mount with the dialog, derived defaults and `useOnChange` instead of state set from effects; module note 17 |
| UI-014 | Walkthrough script in CI (Playwright) | done | 0.9.0: the `walkthrough` job builds the client, serves it from the API on a fresh SQLite database and runs `e2e/walkthrough.js` in Chromium (Playwright pinned in `e2e/package.json`); the run's screenshots, downloads and logs are an artifact, with `FAILED-<n>.png` of every open page on a failure; module note 18 |
| UI-015 | Measure and annotate tools on the drawing canvas | later | |
| UI-016 | 3D reinforcement view (Three.js) | later | from the same drawing data plus bar geometry |
| UI-017 | Tablet layout for site use | later | |

## Epics for later phases (broken down when the phase opens)

| Epic | First items |
|---|---|
| WAT: water | WAT-001 population forecast; WAT-002 demand and peak factors; WAT-010 transmission main; WAT-020 reservoirs; WAT-030 network solver; WAT-040 EPANET exchange |
| SEW: sewerage | SEW-001 sewer reach design; SEW-010 STP processes; SEW-020 pumping station |
| HWY: highway | HWY-001 flexible pavement IRC 37; HWY-002 rigid pavement IRC 58; HWY-010 curves and superelevation |
| LAB: laboratory | LAB-001 sample register; LAB-002 concrete cube test; LAB-010 NABL report and QR verification |
| GIS | GIS-001 map and layers; GIS-002 imports; GIS-010 network link to WAT and SEW |
| PM | PM-001 tasks and Gantt; PM-002 DPR; PM-003 RFI; PM-010 inspections |
| AI | AI-001 LLM gateway port; AI-002 retrieval with citations; AI-003 engines as tools; AI-010 evaluation sets |

## Definition of done (every item that adds or changes an engine)

1. Codes confirmed and entered in [CODE_REGISTER.md](CODE_REGISTER.md) with the clauses used and every interpretation.
2. Domain code pure; each formula line cites its clause; each limit is a check.
3. Defaults are a worked example with its expected values written in the module docstring.
4. Independent hand check in `tests/handcheck/`, by a different method, covering the base case, 10 to 20 alternative cases and every stop state.
5. Unit tests for each branch; a sweep proving no input in range breaks it.
6. API tests on SQLite and PostgreSQL; migration reversible; schema drift test green.
7. Report, schedule and drawing looked at page by page.
8. Browser walkthrough clean, in light and dark.
9. Module note, backlog and project memory updated; engine version bumped.
