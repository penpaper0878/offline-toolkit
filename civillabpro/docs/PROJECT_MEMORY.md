# CivilLabPro OS: project memory

The living record of the project. Read this first in every new session, then the latest entry of the log, then NEXT STEPS. Update it at the end of every piece of work: status, log entry, next steps. It is what lets work resume after a break or a context reset without re-deriving decisions.

## What this is

CivilLabPro OS is an Indian civil engineering operating system: design to Indian codes, estimation, laboratory, GIS, project management and an AI assistant in one application, for web, PWA and desktop. Owner's brief: enterprise grade, production-ready code only, no placeholders, one complete module at a time, every module in the same codebase.

It lives in `civillabpro/` of the `offline-toolkit` repository. The rest of that repository is a separate project (Offline Toolkit); do not mix the two.

## Current status

Version 0.12.0. Phase 1 is done: beams (rectangular, T and L; simple, cantilever and continuous, with curtailment, stirrup zones and anchorage at supports), columns, slabs, and isolated, combined, trapezoidal and strap footings are designed, hand-checked and issued from one workspace. The desktop app runs on Windows and Linux, with backup and restore. 0.8.0 opened phase 2 with quantity estimation (schedules of rates, rate analysis, estimates priced with quantities from the designs and the footings' earthwork, the measurement book, running account and final bills, revisions compared item by item) and the standards library (register, the engines' clause index, references in calculations opening their clause, notes, bookmarks).

0.9.0 added the trapezoidal footing, the continuous beam's spans of their own sections on one pipeline (2.0.0), moments across combined footings, Word reports with the letterhead, the revision history panel, printing, the project settings page, projects restricted to their members, the session cookie, invitations and password resets by link, request logs and metrics, ESLint and the walkthrough in CI, and the standards library's search, amendments and reminders.

0.10.0 added punching with the moment's share carried by eccentric shear on the perimeter (STR-049): isolated footing 1.3.0, combined footing 1.4.0, trapezoidal footing 1.1.0. STR-009 and PLAT-022 were dropped by the owner (D53).

0.11.0 added RCC slab panels with the support moments of adjacent panels made equal (STR-033), circular columns with a helix or ties (STR-029), sloped and stepped isolated footings (STR-034), the isolated footing's bending and shear from the linear pressure under moments (STR-035; footing 1.5.0 with STR-034), one design for several members (STR-028), two revisions compared (STR-027), a project's files in a folder or a bucket (PLAT-012) and limits per address on sign-in (IDN-016).

0.12.0 added the last structural members of the roadmap: the RCC pile cap on 2 to 16 piles (STR-021, note 34), the cantilever retaining wall (STR-023, note 35) and the RCC staircase (STR-022, note 36).

Since 0.12.0: the RCC dog-legged stair, both flights and the mid landing as one design (STR-057, note 37); the staircase's landings across designed as slabs (STR-056, staircase 1.1.0); the RCC open-well stair, three flights round a well as one design (STR-058, note 38); the same element for a quarter-turn stair of two flights and for four flights round a well (STR-059, open-well stair 1.1.0, note 38); the pile cap's top bars where piles in tension bend it upward, and side-face bars in deep caps (STR-051, pile cap 1.1.0, note 34); the retaining wall's resistance to sliding with the passive pressure in front of the base or a shear key below the stem (STR-053, retaining wall 1.1.0, note 35); the RCC stair spanning across, each step between walls or stringer beams or cantilevered from one side (STR-055, note 39); the retaining wall with a water table behind it, its pressure and the uplift under the base (STR-054, retaining wall 1.2.0, note 35); the retaining wall in the earthquake, Mononobe and Okabe's pressure and the inertia of the wall and the soil over the heel (STR-061, retaining wall 1.3.0, note 35); the retaining wall in two or three level layers of soil or a cohesive soil, Bell's pressure with its tension crack and a least pressure (STR-062, retaining wall 1.4.0, note 35); the retaining wall's base widened as it is thinned where that costs less, the steel weighed against the concrete at a ratio of rates entered (STR-060, retaining wall 1.5.0, note 35).

| Area | State |
|---|---|
| Platform core (identity, roles, audit, projects with a settings page, UI-010; the organisation's letterhead, PLAT-017; projects restricted to their members, IDN-010; the refresh token in an httpOnly cookie, IDN-012; invitations and password resets by one-time link, mailed or handed over, IDN-014; limits per address on sign-in, IDN-016) | built, tested on SQLite and PostgreSQL 16 |
| Shell and client (a revision history panel in the design workspace, UI-011, comparing any two revisions, STR-027; printing a calculation from the browser, UI-012; ESLint with the React hooks rules in CI, UI-013; the browser walkthrough in CI, UI-014) | built, walked through in a browser in light and dark, by CI on every push; linted with no warnings |
| Structural: beam engine 1.4.0 (rectangular, T, L; curtailment, stirrup zones, anchorage with bends and U-hooks) | built, independent hand check passing; Fig. 6, Cl. 23.1.2(c), (d) and 26.2.3 not compared with a printed copy (D53) |
| Structural: continuous beam engine 2.0.0 (Tables 12 and 13, or elastic analysis of any spans, point loads and cantilever ends with redistribution, optional face moments, supports and spans of their own widths and sections; both methods on one per-span pipeline with curtailment, zones, anchorage, U-hooks) | built, independent hand check passing; Table 13 and Cl. 22.2(b), 22.3.1, 22.4.1, 26.2.3 not compared with a printed copy (D53) |
| Structural: column engine 1.0.0 | built, independent hand check passing; code text not compared (D53; see the code register) |
| Structural: circular column engine 1.0.0 (STR-029: a helix to Cl. 39.4.1 and 26.5.3.2(d), or circular ties; the resultant moment at the weaker of five orientations of the bars; the 1.05 of Cl. 39.4 on the axial formula) | built at 0.11.0, independent hand check passing; code text not compared (D53; interpretations 142 to 147) |
| Structural: slab engine 1.0.0 (one-way, two-way) | built, independent hand check passing; Table 26 rows and Annex D extents not compared with a printed copy (D53) |
| Structural: slab panels engine 1.0.0 (STR-033: a floor of two-way panels on a rectangular grid; each panel by Table 26; the difference of adjacent panels' support moments distributed by stiffness, Cl. 24.4.1, or the larger taken; the spans adjusted; top bars past the point of contraflexure) | built at 0.11.0, independent hand check passing; Cl. 24.4.1 as commonly published, not compared with a printed copy (D53) |
| Structural: isolated footing engine 1.5.0 (founding depth and earthwork, EST-007; punching with the moments' share carried by eccentric shear, STR-049; bending and shear from the linear pressure under moments, STR-035; sloped and stepped tops, every section checked, STR-034) | built, independent hand checks passing (`check_footing.py`, `check_footing_top.py`); Cl. 34 wording and Cl. 31.3.3, 31.6.2.2 for a footing not compared with a printed copy (D53; interpretations 148 to 152 for shaped tops) |
| Structural: combined footing engine 1.4.0 (two columns, rectangular, uniform depth; loads and moments along; moments across and horizontal shears, sliding and overturning; earthwork; punching with the moment about each perimeter's centroid, STR-049) | built (0.6.0, moments along 0.7.0, across 0.9.0, punching moments 0.10.0), independent hand check passing; the band width across and the bands under moments across are interpretations (no clause); Cl. 20.1, 20.2, 31.3.3 and 31.6.2.2 not compared with a printed copy (D53) |
| Structural: strap footing engine 1.1.0 (exterior column at a property line, strap to an interior column; pad 2 by the isolated footing engine; earthwork) | built (0.7.0), independent hand check passing; pad 1's proportion and the strap's critical shear are interpretations |
| Structural: trapezoidal footing engine 1.1.0 (two columns, the heavier at a property line; a trapezoid with its centroid on the resultant; fanned bars along, bands across; earthwork; punching with the moment about each perimeter's centroid, STR-049) | built (0.9.0; punching moments 0.10.0), independent hand check passing and cross-checked against the combined footing with equal ends; Cl. 6.2.2 for a nib, Cl. 26.3.2(a) at converging bars, the bands' development and Cl. 31.3.3, 31.6.2.2 not compared with a printed copy (D53) |
| Structural: pile cap engine 1.1.0 (STR-021: a rectangular cap on 2 to 16 piles under one column; the fewest piles that carry the load; rigid-cap reactions with moments both ways; bending at the column faces and, on two and four piles, the truss; STR-051: top bars where piles in tension bend the cap upward, side-face bars in a cap deeper than 750 mm; one-way shear by Cl. 34.2.4.2, the shear at the faces, punching round the column and each pile; the development of the cap's, the column's and the piles' bars) | built at 0.12.0, top and side-face bars since (1.1.0), independent hand check passing (`check_pile_cap.py`, 6 faulty engines caught); IS 2911 and the pile-cap clauses of IS 456 as commonly published (D53; interpretations 160 to 165, 191 and 192) |
| Structural: retaining wall engine 1.5.0 (STR-023: a cantilever wall per metre run, the earth face vertical; Rankine's pressure for a level or sloping backfill with a surcharge; overturning and sliding by Cl. 20 on the plane through the heel's end; STR-053: sliding resisted by friction alone, with the passive pressure in front of the base, or with a shear key below the stem, designed with its U-bars; STR-054: drained or with a level water table, the soil's effective pressure and the water's below it, the uplift between the heads behind and in front; STR-061: the earthquake, Mononobe and Okabe's pressure and the inertia in both senses of alpha_v (IS 1893 (Part 3)); STR-062: two or three level layers or a cohesive soil, Bell's pressure, the tension crack and a least pressure of 5 kN/m3, the deepest layer the soil in front; STR-060: the base widened as it is thinned where it costs less, at a ratio of rates entered; the pressure under the base in two cases, six with the earthquake; the stem with every other bar stopped, the heel and the toe, the bars developed; the least sizes that pass) | built at 0.12.0, the passive pressure and the key since (1.1.0), the water table (1.2.0), the earthquake (1.3.0), layered or cohesive soils (1.4.0), the thinner, wider base (1.5.0), independent hand check passing (`check_retaining_wall.py`, 25 faulty engines caught); Cl. 20, 26.2.3.1, 34.2.4.1 and IS 1893 as commonly published (D53; interpretations 166 to 172, 193 to 195, 199 to 205) |
| Structural: staircase engine 1.1.0 (STR-022: one flight of a waist-slab stair spanning along its length, simply supported on beams at its risers, on landings across it or with its landings (Cl. 33.1); the loads on plan, built-in sides and an open well's landings (Cl. 33.2); flexure, shear at d from the faces, deflection on the horizontal span; top bars at the supports as practice; the bars into the supports and crossing below the top landing; the least waist that passes. 1.1.0, STR-056: the landings spanning across designed as slabs carrying the flight's reaction, counted in the waist search) | 1.0.0 built at 0.12.0, 1.1.0 since; independent hand check passing (`check_staircase.py`, 7 faulty engines caught); Cl. 33 as commonly published (D53; interpretations 173 to 179, 184 and 185) |
| Structural: dog-legged stair engine 1.0.0 (STR-057: a whole dog-legged stair from floor to floor; the riser and the flights' risers from the height; each flight with its part of the mid landing as one slab (Cl. 33.1(c)), designed by the staircase engine; the landing over the well carried half by each flight; one waist for both and the landing; the landing's bars across its whole breadth and along over the well; the well's strip as a slab across it) | built, independent hand check passing (`check_dog_legged_stair.py`, 4 faulty engines caught); Cl. 33 and the well's share as commonly published or as practice (D53; interpretations 180 to 183) |
| Structural: open-well stair engine 1.1.0 (STR-058: three flights round a well, turning at two quarter landings W square; the riser and the flights' risers from the height, the well as wide as the middle flight's going; each flight with its landings as one slab (Cl. 33.1(c)), designed by the staircase engine, each landing at half its load (Cl. 33.2); one waist for the stair; in each landing the two flights' main bars crossing, the larger moment's outermost, the inner layer checked at its smaller depth, each flight's mains as the other's distribution bars. 1.1.0, STR-059: two flights at right angles at one quarter landing (a quarter-turn stair), or four round a well, the fourth's going within the hall) | built, independent hand check passing (`check_open_well_stair.py`, 5 faulty engines caught); Cl. 33 and the landings' half share as commonly published, a quarter-turn stair's landing at the half share listed to cross-check (D53; interpretations 186 to 190) |
| Structural: stair spanning across engine 1.0.0 (STR-055: each step with its share of the waist a slab across the flight, simply supported between walls or stringer beams or a cantilever from one side; the load perpendicular to the flight bending it; the waist alone designed between walls, the step's mean depth for a cantilever; the bars a step limited by their clear spacing and added for the deflection; the cantilever's bars bent down into the support; the distribution bars along the flight; the reactions on the supports per metre) | built, independent hand check passing (6 faulty engines caught); interpretations 196 to 198 and the code text not compared (D53) |
| Structural: design groups (STR-028): any design for several members of one size, with their marks; the calculation one member's, the bar schedule (number each, total number), the quantities and the key results' steel and concrete for all of them | built at 0.11.0, independent hand check passing over every element; in the reports, the workbook, the estimate and the comparison |
| Quantity estimation: schedules of rates (imported, none shipped), rate analysis (basic rates from a schedule, repriced by code), estimates with measured, entered and design quantities (a footing's earthwork among them), additions, four-eyes issue, revisions recorded as issued and compared item by item, Excel and PDF; measurement book with checked entries and progress; running account and final bills | built at 0.8.0 (EST-001 to EST-008), independent hand check passing |
| Project files (PLAT-012): a project's drawings, reports, letters and photographs behind one storage port, a folder (desktop, small server, a volume) or an S3-compatible bucket signed with Signature Version 4; read with the project's access, written with `file:write`; checked against their digest on every read; in the project archive (format 4) and inside the SQLite backup | built at 0.11.0; the signing reproduces botocore's signatures; API, unit, client, walkthrough and desktop smoke tests; not run against a real bucket (no network to one in the build session) |
| Exports: PDF, Word (PLAT-016), Excel, DXF; the organisation's logo, address and contact on every report and schedule (PLAT-017) | built, reviewed page by page (the Word report in LibreOffice) |
| Deployment | single-process mode verified; Dockerfile and compose file written, compose validated, image not built (no Docker daemon in the build session) |
| Observability (PLAT-019): request ids, the access log (JSON in production, text on the desktop), error references, Prometheus metrics behind a token, client error reports, the desktop log rotated | built at 0.9.0; API, unit, server-process, desktop and client tests; the walkthrough fails on any screen's error report |
| Desktop app (Electron) | built: shell, PyInstaller server bundle, Linux AppImage verified here (packaged smoke test, a killed shell's server stops itself); Windows NSIS built and smoke-tested by CI only (`civillabpro-desktop.yml`) |
| Backup, restore, project transfer | built (0.6.0): project archive export and import, backup from the client for a single-organisation SQLite database, restore from the desktop menu; procedures in OPERATIONS.md |
| Standards library: the register of standards (built-in entries loaded on request, CSV and Excel import), the clause index generated from the engines' source, references in calculations opening their clause with the designs citing it, search, the organisation's entries and notes, bookmarks; no code text shipped | built at 0.8.0 (STD-001 to STD-003); at 0.9.0 the library in Ctrl K search (STD-004), amendments in the import and export (STD-006) and reminders of status checks over a year old (STD-007); unit, API and client tests (no arithmetic, so no hand check) |
| Modules for water onward (phases 3 to 9) | designed in ARCHITECTURE.md and DATABASE_SCHEMA.md, not started |
| Cloud environment | personal environment `offline-toolkit` (allows law.resource.org; setup script installs the venv, npm packages and PostGIS). The script is unproven until a fresh session starts on it. |

Test counts at 0.12.0, with STR-057, STR-056, STR-058, STR-059, STR-051, STR-053, STR-055, STR-054, STR-061, STR-062 and STR-060 since:

* **Backend.** 1049 passed and 1 skipped (the PostgreSQL-only migration test), covering engineering, architecture, hand checks, the server entry and the API, run on SQLite and PostgreSQL 16.
* **Frontend** 97; **desktop launcher** 11.
* **Hand checks** (values over alternative-input cases):
  * beam 716 over 27; continuous beam 3182 over 15; by elastic analysis 2796 over 28;
  * column 471 over 17; circular column 698 over 19, and a failing helix;
  * slab 379 over 18; slab panels 356 of the worked example and 3432 over 14;
  * footing 602 over 21, and 11 of earthwork; sloped and stepped tops 5634 over 19, with 42 least-concrete comparisons;
  * combined footing 3974 over 39, and 11 of earthwork;
  * trapezoidal footing 3436 over 21, 46 of schedule and earthwork, and 59 against the combined footing with equal ends;
  * strap footing 868 over 14, and 11 of earthwork;
  * pile cap 111 of the worked example and 2445 over 24, and 36 of take-off; retaining wall 264 of the worked example and 17624 over 68; staircase 91 of the worked example and 3804 over 32; dog-legged stair 201 of the worked example and 4545 over 24; open-well stair 334 of the worked examples (three flights, two and four) and 11993 over 43; stair spanning across 74 of the worked example and 1658 over 24;
  * design groups 3380 values of schedules, quantities and key results, for groups of 2 to 40 members of 16 elements;
  * estimation 3573 (measurements, analyses, abstracts, progress, bills, comparisons);
  * 1 to 4 stop states for each engine, and faulty engines caught where a check plants them.
* **The standards library** has no arithmetic and so no hand check. Its parser, index and status checks have unit tests.
* **The browser walkthrough**, with 0 console errors, covers:
  * every element designed, the pile cap, the retaining wall, the staircase, the dog-legged stair, the open-well stair and the stair spanning across among them, each changed and changed back (fewer piles under a lighter column, a sloping backfill, a water table and the earthquake, the flight on beams and on landings across, a shorter first flight, a longer middle flight, then two flights and four, the steps cantilevered); an isolated footing turned sloped, then stepped; the strap footing as two members;
  * a design revised, its history, two revisions compared (and the comparison as a PDF), a report in Word and a print;
  * a project's files added, renamed, downloaded, and found in the archive and the backup;
  * the letterhead, an invitation and a password link, and a project restricted and opened again;
  * an estimate priced, measured, billed and compared across two sessions;
  * a clause opened from a calculation and found with Ctrl K, and the amendments downloaded;
  * a project exported and imported, and a backup downloaded.
* **The desktop smoke test** checks the packaged app, with backup and restore (Linux here; Linux and Windows in CI).

## NEXT STEPS

1. **0.12.0 is released** (21 December 2026): STR-021 the pile cap (note 34, D61, interpretations 160 to 165), STR-023 the cantilever retaining wall (note 35, D62, interpretations 166 to 172) and STR-022 the staircase (note 36, D63, interpretations 173 to 179). Every structural member of the roadmap now has an engine. **Since: STR-057 the dog-legged stair** (22 December 2026; note 37, D64, interpretations 180 to 183), the first of the new members' follow-ups, **STR-056 the landings across as slabs** (22 December 2026; staircase 1.1.0, note 36, D65, interpretations 184 and 185) **STR-058 the open-well stair** (22 December 2026; note 38, D66, interpretations 186 to 189) and **STR-059 the quarter-turn stair and four flights round a well** (22 December 2026; open-well stair 1.1.0, note 38, D67, interpretation 190) and **STR-051 the pile cap's top and side-face bars** (22 December 2026; pile cap 1.1.0, note 34, D68, interpretations 191 and 192) and **STR-053 the retaining wall's passive pressure in front and shear key** (22 December 2026; retaining wall 1.1.0, note 35, D69, interpretations 193 to 195) **STR-055 the stair spanning across** (22 December 2026; note 39, D70, interpretations 196 to 198) and **STR-054 the retaining wall's water table** (22 December 2026; retaining wall 1.2.0, note 35, D71, interpretations 199, 200) and **STR-061 the retaining wall in the earthquake** (22 December 2026; retaining wall 1.3.0, note 35, D72, interpretations 201 to 203) and **STR-062 the retaining wall's layered or cohesive soils** (22 December 2026; retaining wall 1.4.0, note 35, D73, interpretation 204) and **STR-060 the thinner, wider base** (22 December 2026; retaining wall 1.5.0, note 35, D74, interpretation 205). Nothing in BACKLOG.md is marked ready: every open item is "later". The owner chooses the next. The candidates, by the roadmap's phase 2: the follow-ups of the new members (STR-050 three piles in a triangle and caps for two or more columns; STR-052 the counterfort wall, STR-063 the earthquake with a water table, STR-064 a sloping layered or cohesive backfill and the earthquake with one), document control on the file store (PLAT-013), custom roles (IDN-011), single sign-on (IDN-013) and the job queue (PLAT-014). Estimation's later items are EST-009 advances and recoveries in bills, EST-010 estimate items following a repriced analysis, EST-011 the levelling course's sizes and a working space as inputs, EST-012 a reason against each deviation.
2. **The continuous beam** has no open item: STR-043 put the coefficient method on the per-span pipeline (2.0.0).
3. **Desktop**: PLAT-011 auto-update, PLAT-023 a macOS build. The installers stay unsigned (D53).
4. **Footings**: STR-034 is done (note 32, interpretations 148 to 152, decision D59): the isolated footing's top may be sloped or stepped, every section checked. STR-035 is done (note 28, interpretation 35 rewritten, decision D55): the isolated footing takes the linear pressure under moments, with the uniform maximum as a choice. STR-049 is done (note 25, interpretation 133, decision D52). The strap footing takes no column moments, so its pads' punching is unchanged. STR-046 (combined footing 1.3.0) and STR-047 (trapezoidal footing 1.0.0) are done. The trapezoid takes no moments across or horizontal shears; a steep taper that crowds its fanned bars stops (bars parallel to the axis, cut by the sloping sides, would be a later item if wanted).

## Decisions (do not reopen without a reason recorded here)

| # | Decision | Why |
|---|---|---|
| D1 | Modular monolith, clean layers per module, boundaries enforced by a test | one transactional record, small team, desktop must be one process |
| D2 | Engines are pure functions returning a calculation sheet | reproducible, auditable, testable without a server |
| D3 | Element registry: one endpoint, one table, one exporter, one screen for all structural elements | modules grow by adding domain code only |
| D4 | Property grid generated from the input model's JSON schema (`group`, `unit`, `show_if`, `labels`, `blank`: what an empty optional field means, "auto" when absent) | no per-element form code in the client |
| D5 | Drawing model of primitives rendered to SVG, DXF and PDF | one description, three outputs |
| D6 | Portable schema: UUID, UTC timestamps, JSON documents; one Alembic history for PostgreSQL and SQLite | offline desktop without a second code path |
| D7 | Synchronous SQLAlchemy sessions | calculations are CPU work; simpler and as fast here |
| D8 | Roles are code-defined permission sets; endpoints ask for a permission | custom roles later without touching endpoints |
| D9 | Four-eyes approval; revising withdraws approval; `CLP_ALLOW_SELF_APPROVAL` for one-person firms | what a design office expects |
| D10 | Single-process mode (`CLP_STATIC_DIR`) is the desktop and small-server deployment | one artefact to package |
| D11 | Redis, Celery and WebSockets are introduced with the first feature that needs them | no unused infrastructure |
| D12 | The AI assistant never produces design numbers; it calls the engines and cites clauses | engineering accountability |
| D13 | No code text is shipped; the library holds references and the organisation's notes | BIS copyright |
| D14 | Bundled DejaVu Sans in reports | Greek letters and maths signs identical on every machine |
| D15 | Bars are chosen for least total steel among arrangements that satisfy Annex G, Cl. 26.5.1, Table 15 spacing and Cl. 38.1(f), each judged at its own effective depth | consistent without iteration |
| D16 | The generic result contract carries optional `charts` (axes, series of `line` or `point`); the workspace and the PDF render any element's charts | interaction diagrams without a column-specific screen |
| D17 | Section analysis under axial load and bending lives in the kernel (`rc_section.py`), not in the column module | footings, walls and pile caps need it too |
| D18 | Column bars are chosen by least steel per metre including ties and cross-ties, each arrangement judged with its own P_b, P_uz and k | main steel alone picks many small bars that cost more ties |
| D19 | The workspace validates the debounced values it sends, not only the values on screen | a pause on an invalid entry otherwise sent a stale request |
| D20 | Titles and notes render in prose mode (no " x " to "×", no "sqrt" to "√"); formulas in maths mode | "about the x axis" printed as "about the × axis" |
| D21 | Slab tables live in the kernel (`is456_slabs.py`); Table 27 is generated from its expressions, not transcribed | one copy for slabs, footings, tanks and continuous beams; a derived table cannot carry a typing slip |
| D22 | The workspace's two drawing panels show an element's first and second views and take their titles; panel ids stay fixed | plans for slabs and footings, sections for members, and saved layouts keep working |
| D23 | Footing bars: straight at any depth before bent ends; an automatic plan grows to anchor the bars rather than stopping | site practice prefers straight bars; a stop for a small, lightly loaded footing told the user nothing useful |
| D24 | Top bars over a support shared with the next panel are scheduled whole with the panel being designed, and the schedule says so | one schedule per design, no half bars; the adjacent panel leaves them out |
| D25 | Flanged beams are an option of the beam element (`section`), not a separate element; flexure dispatches on whether the flange is in compression | one engine, one hand check and one schedule for every beam; continuous beams need both cases in one design |
| D26 | `show_if` may list several values | the flange rows serve both T and L sections without duplicating fields |
| D27 | A continuous beam is its own element designed whole (3 to 12 equal spans), reusing the beam's section routines | per-span designs would schedule the bars over a shared support twice or leave them undeveloped |
| D28 | Design moments of continuous beams from Table 12; points of inflection from an elastic analysis of the Cl. 22.4.1 arrangements | the coefficients give no moment diagram; combining Table 12 peaks with a span carrying dead load alone is not a real case and over-extends the bars |
| D29 | Curtailment diagrams of the continuous beam: the elastic envelope scaled up (never down) to the Table 12 and 13 values | consistent with the sections as designed and with the real arrangements of load |
| D30 | Cl. 26.2.3.2 is one shared function for both beams, trying (a), then (c), then (b) with closer stirrups; curtailment is skipped where it saves nothing | (a) alone rejected most practical cut-offs |
| D31 | Unequal spans and point loads are a second method of the continuous beam element (`analysis`), with its own per-span engine and detailing beside the coefficient method's (amended by D43: since 2.0.0 the coefficient method runs on that engine too) | one element and one workspace for continuous beams; the coefficient engine's outputs and hand check stay as released (porting it onto the per-span path is STR-043) |
| D32 | Lists of records (spans, point loads) are table fields of the input schema: the server inlines their rows' schema, the grid edits them as tables, the report prints a line per row | the registry pattern carries any element's tabular input; no element-specific form code |
| D34 | Every route takes its session as `Depends(get_db, scope="function")`; a test walks all routes | the commit, and any error it raises, must come before the client hears of success |
| D33 | The redistribution entered is a maximum: a support whose section cannot meet Cl. 37.1.1(d) with it takes 5 percent less, recorded on the sheet | the designer's intent survives a section that cannot take all of it, instead of a stop |
| D35 | A project travels as a JSON archive and is imported as calculated, never recalculated, by a `transfer` context that copies rows across the projects and structural tables (the second sanctioned exception after the dashboard); the client's backup is offered only for SQLite holding one organisation | an issued calculation must arrive with the numbers it was issued with; the structural service would recalculate and revise; no owner may download another tenant's rows |
| D36 | A combined footing with its plan left to the engine is centred on the resultant with the left end that balances the greatest sagging and hogging along it, among footings no wider than they are long, and the least width the bearing allows; its bands across are the column's depth plus 0.75 d each side | least concrete always pushed a column to the footing's end; balanced moments is the textbook economy and gives the least steel in the worked example; the band width is the middle of the published range (b + d to b + 2d) |
| D37 | A strap footing's pad 1 is the shortest no wider than twice its length; its strap takes column 1's width unless no depth suits it, then the least cross-section; pad 2 is the isolated footing engine's design for R_2 | the least eccentricity alone always wants the thinnest, widest pad, and the narrowest strap that works can be absurdly deep; reusing the isolated footing keeps one hand-checked path for every pad |
| D38 | An estimate is one JSON document (items, measurement lines, design links, additions) worked out whole by the server, also for the unsaved document being edited (`preview`); money in exact decimals and paise; a design link records the design's revision and value, is flagged stale when the design changes and is refreshed only on request; schedules of rates are imported by the organisation, none shipped | the client never repeats the arithmetic, so the screen, the PDF and the workbook agree to the paisa; an issued estimate must keep the quantities it was priced on; schedules are copyright and go out of date |
| D40 | An estimate's revision is recorded when it is issued (document and figures), and history, comparison and reprints read the record, never a recalculation; an estimate issued before is recorded at its next revision; an estimate once issued is not deleted | an issued estimate is a document others acted on, and a later change of the rules or of a design must not change what it said |
| D39 | A bill keeps no rows of its own: a draft is worked out from the measurement book whenever it is read, and passing it stores its figures and the entries it paid in its document and marks those entries; what earlier bills paid comes from the last bill passed, as passed | a draft follows checks and corrections without a recalculation step; a passed bill never changes, and a later change of rate is settled in the next bill, as departments do |
| D42 | A continuous beam's spans of another section are a short table of their own (span, width, depth), not columns of the spans table; the flange is common to all | most beams have one section, and the supports table set the pattern: list only what differs, so the common case stays one row per span |
| D41 | The standards library stores the organisation's register, entries, notes and bookmarks; the clauses the engines cite are a generated index in code (`standards/domain/cited.py`) that a test keeps equal to the engines' source; clauses are keys, not rows of a clause table; amendments are a JSON list on their standard; the designs citing a clause are read from the saved sheets through the structural service, never stored | the engines are the authority on what they cite, so their index cannot drift from them or be edited out of step; a note or bookmark can be made on any clause typed in; amendments are few and edited with their standard; a citation stored beside the design could disagree with the sheet that was issued |
| D44 | The client is linted by ESLint with the React hooks plugin's recommended set (the compiler's checks included) and no warnings allowed; the linter is a package of its own (`frontend/lint/`) with TypeScript 6 for its parser while the client compiles with TypeScript 7; state that follows a prop is never set from an effect: a dialog's form lives in contents that mount with the dialog, a default is derived on render, and a reset on a changed key uses `useOnChange` while rendering | the hooks rules catch the bugs TypeScript cannot (conditional hooks, stale closures, cascading renders); typescript-eslint cannot parse with TypeScript 7, which has no JavaScript API, and one `node_modules` cannot hold both; the three patterns are React's own and keep a refetch from overwriting what is being typed |
| D49 | The client keeps the refresh token in an httpOnly, SameSite=Strict cookie for `/api/v1/auth`, asked for and read only with `X-CLP-Session: cookie`; without the header the token stays in the body; the desktop app uses the cookie too; local storage holds only a hint that a session exists | a token in local storage is one injected script away from a two-week session elsewhere; a cookie script cannot read limits such a script to the open page; the header both opts in and blocks a cross-site request (a preflight CORS refuses); body mode keeps scripts and the API's documentation working; the desktop serves the client from its own origin, so one path serves both, and a cookie survives the app changing port where local storage did not |
| D55 | The isolated footing's bending, one-way shear and punching take the factored pressure as it varies linearly under the moments (a rigid footing in full contact), by default; the largest pressure over the whole footing, the earlier rule, stays as a choice (`pressure_for_design`); the lighter face is checked to be sagging | Cl. 34.2.3.1 asks for the moment of the forces on one side of the section, and the combined and trapezoidal footings already take the pressure so; the uniform maximum overstated bending and shear under large moments (650 mm against 550 mm for the worked example with 300 kN m); keeping the old rule lets an engineer stay on the safe side and gives the same footing without moments; bottom bars take only sagging, so an upward-bending lighter face, possible with a heavy own-weight allowance, must fail a check rather than pass unseen |
| D74 | A retaining wall's base (STR-060) is the cheapest of the least thickness at its least stable width and the walls found walking down from it in 50 mm steps, the base widened as it thins (from the width above, up to a quarter wider, the toe in order of the most even pressure, stopping at the first thickness with none); the cost a panel's concrete plus its steel in tonnes times a ratio entered, default 10 m3 of concrete to the tonne, a market figure the designer replaces with their own rates' ratio | the least thickness first made a long toe govern where the width was set by overturning or bearing, giving bases far thicker than practice (950 mm for 6 m, 1250 mm for 7 m, 1450 mm for 8 m with a key); weighing steel against concrete needs a ratio, which only the designer's rates give; at 10 ordinary walls are unchanged; the quarter bounds the walk and its time (interpretation 205) |
| D73 | A retaining wall's soil (STR-062) may be one soil or two or three level layers, each with gamma, phi, c' and gamma_sat, the deepest going on below the base and the others ending at or above the ground in front. The active pressure is Rankine's with Bell's term for cohesion on the vertical effective stress, nought above the tension crack and, in a cohesive layer, not less than an equivalent fluid's 5 kN/m3; the surcharge's share is the thrust with it less that without. The deepest layer is the soil in front: the passive pressure and the least depth use it without its cohesion. The backfill must then be level and the earthquake is not designed for (STR-064) | the common textbook method, exact for linear pieces; the floor keeps a design from resting on a cohesion a wet season can lose; cohesion in front is left out as the soil there is shallow and the first disturbed; a sloping cohesive backfill and Mononobe and Okabe with cohesion need forms the engine does not have (interpretation 204) |
| D72 | A retaining wall in the earthquake (STR-061) is designed by the pseudo-static method of IS 1893 (Part 3) as commonly published, for a drained backfill only: alpha_h entered, alpha_v entered or two-thirds of it, both senses checked; Mononobe and Okabe's C_a on the heel's plane with delta = beta, the increments at H_v/2 and 2 H_v/3, C_p in front; the inertia of the wall and the soil over the heel; Cl. 20's factors (1.2, 1.4 and 1.4) on the full thrust and the full inertia together, the middle third kept, the bearing pressure increased by an entered percentage; the members at 1.5 with the stem's increments spread and its inertia, the heel and the toe from all six cases, the key on the larger of K_p and C_p. The earthquake with a water table is split to STR-063. Interpretations 201 to 203 | the method designers in India use for a cantilever wall, and the one the code gives; the zone factor and the response factor are the designer's, so alpha_h is entered rather than derived. The full factors, the full sum and the middle third are the literal, conservative reading where the code text was not read (D53); the cross-check list asks whether lower factors or a partial combination are allowed. Both senses of alpha_v are cheap to check and either can govern | 22 December 2026 |
| D71 | A retaining wall's water table (STR-054) is a level table with hydrostatic pressures, the soil below it saturated: Rankine's pressure on the effective stress (gamma' = gamma_sat - gamma_w) and the water's full pressure added on the stem and the heel's plane. In front the water stands at the same level but not above the ground. The uplift is linear between the heads at the heel's and the toe's ends, an overturning action at 1.2 and taken off the normal force for friction; the water's pressure in front of the toe is left out, as the soil over the toe is. The passive pressure in front uses gamma' below the water there. The earthquake's pressure and layered or cohesive soils are split to STR-061 and STR-062. Interpretations 199, 200 | the backlog item held three changes, each a whole engine change; the water table is the commonest of them (drains that clog, a high ground water) and needs nothing from the others. Leaving out the water in front and taking the uplift off the friction are on the safe side; flow through the soil would need a flow net, beyond a design office's wall | 22 December 2026 |
| D70 | A stair whose steps span across the flight is its own element (`stair_across`), not an option of the staircase: its member is the step, not the flight, so its section, loads, checks, schedule and drawing share nothing with the flight spanning along but the bar helpers. Each step with its share of the waist is a slab across the flight, between walls or stringer beams or cantilevered from one side; the load perpendicular to the flight bends it about the slope and the part along the slope is left to the flight's own plane. Between walls the waist alone is designed, the steps' triangles carried as load; for a cantilever the step's mean depth, the bars' centroid mid-tread. Interpretations 196 to 198, listed to cross-check | the steps' triangles are in compression between walls and taper to nothing at the nosings, so counting them would need a stress block over a triangle; leaving them out is safe and the waist alone still comes out thin (80 mm at 1.2 m). For a cantilever the soffit is in compression over its whole width, so the mean depth is a fair section. The supports' design (a stringer beam is a beam element; torsion in a beam, a masonry wall's hold-down) is left to them, with the reactions given | 22 December 2026 |
| D69 | A retaining wall's resistance to sliding is the designer's choice, an input with three values: friction alone (the default, so a wall saved before is unchanged), friction and the passive pressure of the soil in front on the base's front face, or friction and a shear key below the stem. The passive thrust is Rankine's for level ground and counts at 0.9, like the dead loads of Cl. 20.2. A key's depth, unless entered, is the least in 50 mm steps that is safe at the least base that passes with a 600 mm key; none where friction suffices. The key is designed as a cantilever under the full passive pressure factored by 1.5, its U-bars' area also enough to develop them straight within the base. All are interpretations (193 to 195) listed to cross-check | counting the soil in front is a judgement about the site (will it be dug away?) that the engine cannot make, so it is asked, not assumed; friction alone stays the default because it is what 1.0.0 did and is safe. A deeper key lets the base narrow until the heel's shear makes it much thicker (the 7 m wall: 1250 mm thick with a 1000 mm key, 650 mm with 600), so the engine stops at 600 mm and the search's order itself is STR-060 |
| D68 | A pile cap's top bars, where piles in tension bend it upward, are designed rather than left to a warning: for the lighter face's moment of the same factored reactions, across the whole width, at one bar size, inside the bottom bars' legs and bent down at both ends, with the shear on that side against tau_c of the top bars. Side-face bars are given in every cap deeper than 750 mm, as Cl. 26.5.1.3 asks of a beam's web, with the web's thickness taken as the cap's least side up to 500 mm; both are interpretations (191, 192) listed to cross-check. The defaults' cap, 800 deep, gains 2-T12 on each face, so its steel rises from 297.4 to 312.4 kg | a cap with piles in tension was a dead end (a failing check and hand design); a literal web of the cap's whole width would ask several times the side steel practice gives a cap, and IS 456 has no limit for a wide section, so the limit is chosen and declared rather than hidden |
| D67 | A quarter-turn stair and four flights round a well are the open-well stair's element with a number of flights, two, three or four, not new elements: the flights, their landings at the half share, the one waist and the crossing check are the same, landing by landing; only the risers' split, the hall on plan and the drawing's plan differ with the number. Three stays the default, so a design saved before is unchanged; the data give the flights' risers as a list. Of four flights, flights 1 and 3 are alike and the fourth's going may be at most the well's and a landing's, so that it ends within the hall; anything else is refused at input. A quarter-turn stair's landing takes the half share each way, as an open well's, an interpretation listed to cross-check (interpretation 190) | the structural model is the same three pieces, flights spanning with their landings, the share and the crossing, whatever the number of turns, so a second element would duplicate the engine, the hand check and the screen for a plan that differs; one element keeps the stairs that turn at quarter landings together, with the dog-legged stair (half-space landing) beside them. A fourth flight longer than the hall's side would need a landing outside the hall, which is another layout |
| D66 | An open-well stair is its own element (`open_well_stair`), made of three of the staircase engine's flights, each with its quarter landings spanning with it (Cl. 33.1(c)) and its landings at the open well's half load (Cl. 33.2), unchanged. The stair adds only what belongs to the whole: the riser and the three flights' risers, the well and the hall on plan, one waist, and the check of the two flights' main bars crossing in each landing (the larger moment's outermost; the inner layer at its smaller depth; each flight's mains as the other's distribution bars). The flights' sections come from one routine, `stair_sections`, which the dog-legged stair shares; the schedule's shared regions are taken at either end of a flight. A quarter-turn stair and four flights round a well are later (STR-059) | the staircase engine already carried the open well's half load and the landings along; the only new structural question is the crossing of two flights' bars in a landing, which is what the stair checks. Reusing the flights unchanged keeps one hand-check route for every flight, and the dog-legged stair and the open-well stair now number their flights' sections the same way. Laying out two or four flights round the same landings is a different plan, not a different engine, so it waits for a need |
| D65 | A landing spanning across the flight (Cl. 33.1(b)) is designed by the staircase engine itself, as a one-way slab across the flight's width between the walls or beams at its sides, in the same sheet, not as a separate element or by the slab engine. Its load is the flight's reaction spread over a strip e each side of the end of the flight's span, with its own load beyond the span, taken uniform over its span (interpretation 184). Its bars across lie on the flight's bars along, which serve as its distribution bars (interpretation 185). Its checks join the flight's in the waist search, so the waist is the least at which the flight and both landings pass. | the landing is cast with the flight and as thick as it, its bars and the flight's bars are one mat, and its load comes from the flight's reaction, so a separate design would need the flight's result as an input and could not change the waist; one sheet keeps the reaction, the landing and the waist consistent and the schedule whole. The slab engine designs panels with uniform load on their own supports, not a slab whose distribution steel is another member's main steel |
| D64 | A dog-legged stair is its own element (`dog_legged_stair`), made of two of the staircase engine's flights, each with its part of the mid landing spanning with it (Cl. 33.1(c)). The staircase engine designs each flight unchanged but for one input, a further width of landing (half the well) on its landing's load. The stair adds only what belongs to the whole: the riser and the flights' risers from the height, one waist at which both flights and the well's strip pass, the landing's bars across its whole breadth and along over the well, the well's strip checked as a slab, and one schedule, take-off and drawing. The landing over the well is carried half by each flight, not by Cl. 33.2's half each way, which is for an open well's areas common to flights at right angles. | one flight's design stays in one place, so a fix to the staircase reaches both flights and the hand check reuses the staircase's own; two separate staircase designs could not give one waist, the landing's bars across both flights or the well, which is how a dog-legged stair is drawn and built. An open-well stair's landings span two ways and need their own treatment (STR-058) |
| D63 | A staircase is its own element (`staircase`): one straight flight spanning along its length, designed per metre of breadth as a simply supported slab on the horizontal span of Cl. 33.1, the three supports of Cl. 33.1 as one input. The flight is modelled in its vertical plane (the stepped top, the waist's line through the internal corners, the soffit with its kinks), and the loads, the concrete, the bars' lengths and the drawing all come from that one model. At the soffit's re-entrant kink below the top landing the bars cross, each developed by L_d past the crossing, and that is a check, not a note. With the waist blank, the least waist passes with the bars the area needs, 100 mm apart or more; bars are closed up for the deflection only for an entered waist or where nothing else passes. | the three supports of Cl. 33.1 differ only in the span and where the landings' load acts, so one engine with a geometry per support keeps them consistent; one model of the flight keeps the take-off, the schedule and the drawing in step with the statics. A bent bar at a re-entrant corner pulls out through the cover, which is the commonest error in stair detailing. Closing up bars to make a thin waist pass deflection gave the thinnest waist with the heaviest steel (145 kg against 90 kg for the default flight), not what a designer would choose |
| D62 | A retaining wall is its own element (`retaining_wall`), designed per metre run; the cantilever wall first, the counterfort wall a later item (STR-052). Rankine's pressure; the stem takes it on its own back, the stability on the vertical plane through the heel's end with the soil over the heel moving with the wall. Cl. 20.1 treats the earth's pressure as from a dead load and the surcharge's as from an imposed load; the surcharge's weight never resists. The base's thickness is searched for the structure (stem, bars, anchorage), its width for stability and bearing, its toe for the most even pressure. The search's inner loop uses `quick`, which shares `_statics` and `_verdict` with the reported `stability`/`stable`, so the two cannot drift. | 21 December 2026 |
| D61 | A pile cap is its own element (`pile_cap`), not an option of the isolated footing: the piles' reactions replace the soil's pressure in every check. One column at the centre; the piles in rows and columns at one spacing, or five; "fewest piles" searches the layouts in order of the number of piles. On two and four piles the bottom bars are the larger of bending and the ties of a truss; on five or more, bending alone. Bottom bars only, bent up at both ends; top bars are not designed and a warning says so where a pile is in tension. IS 2911 (Part 1/Sec 2) is cited to the standard as a whole (`PILES`) and entered in the catalogue as not checked. | the footing's checks hang on a pressure over the area, a pile cap's on point reactions at known places, so sharing the engine would bend both. Handbooks design two- and four-pile caps by the truss, which gives more steel than bending there; larger caps behave as slabs. Citing IS 2911 as a whole, not by clause numbers that were never compared with a printed copy, keeps the clause index honest (D53) |
| D60 | A floor of slab panels is its own element (`slab_panels`), not an option of the slab and not a group of saved slab designs. Its input is the grid: bays along x and y as tables of clear spans, one beam width, the perimeter's four edges; every internal edge is continuous. It reuses the slab's Table 26, locations and bar spacing; Cl. 24.4.1's functions go into the kernel (`is456_slabs`). The larger of the two support moments is offered beside the distribution, as practice. | adjacent panels need each other's moments in one calculation, so one design must hold them all; linking separate slab designs would need a new table and a recalculation across designs, against D3. A grid covers most floors of framed buildings and keeps the input to two short tables; a panel's own edges follow from its place in it |
| D59 | A sloped or stepped top is an option of the isolated footing (`top`, with the edge depth), not a new element. The shape is `footing_outline.Outline`; flexure on a section that widens downward is `rc_section.Tiered` with `flexure_tension_steel` (the exact stress block on the section's own width, Cl. 34.1.1), not Annex G's rectangle formulas; the bars are what the most demanding of the sections checked needs (the face and 19 beyond it on a slope; the face and the step's face on a step); with the depths blank, the engine finds the pair of depths with the least concrete, not the least depth | the plan sizing, pressures, punching with moments, earthwork, outputs and screen are all the isolated footing's, and a flat top is the shaped engine with D_e = D, so one element keeps one hand-checked path; Annex G's closed forms hold only for a rectangle, and a narrow level top needs a deeper neutral axis and more steel than the full width would; sampling every section is what Cl. 34.1.1 asks and is cheap (2.4 ms a trial); the least depth gave footings barely sloped (450/400), and the reason for a slope is the concrete it saves |
| D58 | A circular column is its own element (`circular_column`), not a shape option on the rectangular column. It shares the column's functions for effective length, slenderness and moments (`column.make_axis`, `column.combine_moments`), and the section kernel takes the outline as a `Shape` (`Rectangle`, `Circle`: a depth, an area and the concrete's force and its depth for a neutral axis); the rectangle's old functions call the shape functions | the inputs, rules, detailing and drawing of a circle differ throughout (a diameter, a helix, a ring of bars, the resultant moment); one input model per element keeps the registry pattern, and sharing functions rather than branching keeps both engines plain; a new outline (an octagon, a hollow section) is one more `Shape` |
| D57 | A project's files are kept behind one port (`app/core/storage.py`) with two adapters, a folder and an S3-compatible bucket (path-style, Signature Version 4 by the standard library, no SDK); the database keeps each file's key (`<organisation id>/<file id>`), size and SHA-256 digest, never its bytes, and every read is checked against the digest; the store follows the transaction (contents written by a failed request removed on rollback, contents of a deleted file or project removed only after the commit); every file belongs to a project and is read with its access, written with `file:write` (engineers, administrators, owners); always served as an attachment with nosniff and the media type of its extension; the SQLite backup stays one file with the contents in a table inside it, written back to the store when the server starts on it; the archive carries them in base64 (format 4) | the desktop must keep working with no network and no extra service, a server must be able to keep files off its disk; one port makes the two the same to the application; no SDK keeps the desktop bundle small and the signing is checked against botocore's own; bytes in the database would bloat every backup and dump and the PostgreSQL rows; following the transaction means a failed request never loses or orphans a file; reading with the project's access keeps D48's rule (a restricted project is not found, its files included) without a second access model; a one-file backup keeps the desktop's restore and its smoke test unchanged |
| D56 | A design is for one or more members alike in every input: two fields every element shares (the number of members, 1 to 500, and their marks, one each or none), added by the registry after the element's mark and kept from its engine; the result is stored with the schedule, the quantities and the key results' steel and concrete for all the members, one member's kept beside them; the calculation, checks and drawing stay one member's; the fields are quiet (`quiet_default`): left out they read as one member with no marks, and the reports print them only away from that | a building repeats members, and a schedule and estimate per member made the office multiply by hand; one design for the group keeps one calculation to check and approve; in the registry rather than in each engine, so every element and every later one has it with no engine change (the registry exists for this); stored totals mean the estimate, comparisons and exports read them as before; quiet fields keep every design saved before them opening, printing and comparing as it did |
| D54 | The sign-in endpoints are limited per client address in the server itself, beside the account lockout: failures of sign-in and of link checks and uses count together (20), reset requests and registrations count each attempt (5 and 10), in a fixed 15-minute window kept in the process's memory; refreshes are not limited; a refused request gets 429 with `Retry-After` before the endpoint runs; the desktop turns the limits off; the container's trust in forwarded addresses (`FORWARDED_ALLOW_IPS`) stays `*` by default and becomes a deploy setting | the desktop and small offices have no proxy, and a proxy cannot tell a failed sign-in from a good one, so only the server can let an office behind one address work while a guesser is stopped; memory, not the database, because the counts are worthless after a restart and a write per failed sign-in would load the database under attack; a loopback server has one address, so the limit would count its one user against themselves; `*` keeps the scheme of mailed links right for existing deployments, and OPERATIONS.md says how to make the forwarded address trustworthy |
| D53 | Two items are dropped at the owner's decision (9 December 2026): the comparison of the clauses with a printed copy of the code (STR-009) and the code-signing of the desktop installers (PLAT-022) | the owner does not require them; the code register keeps its cross-check lists as the record of what rests on the text as commonly published and secondary sources, and the slab's limitation on Table 26 stays in the catalogue, so users still see what was not compared; unsigned installers keep SmartScreen's first-run warning, which the desktop README explains |
| D52 | A footing's punching perimeter carries by eccentric shear the share 1 - alpha (Cl. 31.3.3, 31.6.2.2) of the moment about its own centroid, from the statics of the part within it: the columns' moments, their loads' offset from the centroid, less the pressure within taken at its mean; J_c is ACI 318's, summed face by face; the two planes' stresses are added at their greatest; a perimeter that runs from one edge of the footing to the opposite one carries none | the shear on the perimeter must balance that part, so a perimeter cut by an end (a column at a property line) is loaded by its column's load even without a moment, as ACI takes an edge column; the pressure's variation over a perimeter is small and nil for the isolated footing; one rule and one kernel serve closed, cut and merged perimeters alike; a perimeter from edge to edge is a one-way shear section |
| D51 | A standard whose status is in force (current or under revision) is due for a check a year after its last one, or at once when undated; the reminder is shown on the register and the standard's page, worked out as it is read, and never refuses anything | a status goes stale as amendments and revisions are issued, and a design office reviews its references about once a year; a reminder, not a block, because which edition applies to a project is the engineer's decision (interpretation 123); computed rather than stored, so it cannot fall out of step with the date |
| D50 | Invitations and password resets are one-time links (a SHA-256 digest stored, the token in the URL fragment), sent through a mail port with one SMTP adapter; without a mail server, or when the mail fails, the administrator is given the link to hand over, and the sign-in page offers no reset by mail; an invited account has no password until it joins; an anonymous reset request answers the same for any email and mails after the answer | the desktop and many small offices have no mail server, so mail cannot be the only way a link arrives; an administrator could already set a temporary password, so seeing the link gives them nothing new; the fragment never reaches a server's or proxy's log; one answer and a mail after it say nothing about which emails have accounts; a port keeps SMTP out of the identity service and lets tests capture mail |
| D48 | A project is open to its organisation unless restricted; a restricted project is opened by its members, who act with their organisation role, and by owners and administrators (`project:access`), who open every project; to anyone else it and everything in it is *not found* and counts nowhere, as another tenant's record is. Services take the viewer, not the organisation, and `projects/access.py` alone decides; audit entries record their project and follow it | opt-in keeps every existing installation as it was; a role per project (as the planned `project_members.role` had it) would make every permission check two-dimensional, and the five roles already say what a person may do; "forbidden" would tell a non-member the project exists; one deciding module keeps the rule from drifting between services, and the audit trail otherwise names a hidden project's work |
| D47 | The server's log and metrics are its own and plain: JSON or text lines on stderr, shipped by whatever runs the process; metrics kept in the process and served only to a configured bearer token; error tracking is the log itself, the reference shown to a user being the request id; no external error service; ids only, never names, emails, bodies, query strings, tokens or client addresses | the desktop app works offline and nothing about a user's work should leave an installation unless its operator ships the log; one id that is the header, the log key and the user's reference ties a complaint to its traceback with no other system; a dozen series need no client library, and an application of its own registry keeps tests apart |
| D46 | The letterhead (address, contact line, logo) is the organisation's current one, applied whenever a document is printed, an earlier revision's included; it is not part of a revision's record; the logo is stored once, normalised to a PNG, and only the owner changes it | a letterhead says who issues the paper, not what the calculation said, and a revision already printed the organisation's current name; a copy per revision would print an old address on every reissue; one normalised PNG means every report reads one format and no uploaded file's metadata or oddities reach a document |
| D45 | The Word report is a second rendering of the PDF report's content, from the same generic result and in the same order, with no content of its own; its drawings and charts are pictures drawn by `raster.py` to the PDF's own geometry; the PDF stays the issued record | an engineer edits or annotates a calculation for a submission, which a PDF does not allow, but two documents that could say different things would undermine the issued one; one geometry for both keeps the drawings equal, and Word has no vector drawing python-docx can write |
| D43 | The coefficient method runs on the elastic method's per-span pipeline: the beam Tables 12 and 13 describe is analysed elastically for the envelope's shape, which is fitted exactly to the tables' moments and shears; both methods give results per span and per support | one engine, one detailing and curtailment path and one hand-check route; bars over every span follow the same rules whichever method sized the sections; the 1.x outputs (end, interior, B and C groups) and its 1,400 lines of detailing are gone |

Engineering interpretations are in [CODE_REGISTER.md](CODE_REGISTER.md), not here.

## Conventions

* **Backend**: Python 3.11+, FastAPI, SQLAlchemy 2, Pydantic 2. Settings from `CLP_*` environment variables. Errors as `{"error": {"code", "message", "details"}}`. Every service function filters by `org_id`; another tenant's record is `NotFound`. A project's records are read for a viewer (`get_project(db, viewer, id)` and the like): one record through `projects.access.can_open`, a query with `visible(viewer, <project id column>)`, the audit with `audit_visible(viewer)`; an audit entry about a project's work passes `project_id` (D48). Bytes that are not records (uploaded files) go to the file store (`app/core/storage.py`), never into a column: write them with `files.service.put`, which removes them if the transaction is rolled back, and read them with `files.service.contents`, which checks the digest (D57).
* **Domain code**: N, mm, N/mm2 inside rule functions; kN, kN m, mm at engine inputs and in the sheet. Symbols in sheet text use the markup `f_ck`, `x_u,max`, `tau_c`, `gamma_f`, `eps_sc`, `^2`, `sqrt`, `<=`, ` x ` (rendered by `Fx.tsx` on screen and `fx()` in the PDF).
* **References**: `IS 456:2000, Cl. 26.5.1.1(a)`, also `Table`, `Fig.`, `Annex`. Inputs show `Input`; choices show `Selected`; pure statics show `Statics`.
* **Verdicts**: OK / Not OK with a utilisation where a ratio has meaning. Status on screen is always an icon and a word.
* **Writing in the product**: sentence case, plain verbs, errors say what to enter.
* **Frontend**: TypeScript strict and `npm run lint` clean (no warnings; a disable comment needs a reason beside it); Tailwind for layout, MUI for controls; colours only through the CSS tokens in `index.css`; no external requests. A dialog keeps its form in a body component inside `<Dialog>`, so it starts afresh on each opening; state that follows a prop is derived, or reset with `useOnChange`, never set from an effect (D44).
* **Tests**: a hand check per engine; API tests run on both databases; a schema drift test guards migrations.
* **Commits**: one concern each; no model names in commit messages or code.

## How to add a structural element (the checklist the registry exists for)

1. `backend/app/modules/structural/domain/<element>.py`: a frozen Pydantic input model using `_f(...)` field metadata, its first field the member's `mark` (the registry adds the number of members and their marks after it, D56), and `design_<element>(inp) -> dict` returning the generic result (see `DesignResult` in `structural/schemas.py`) for one member. Defaults are a worked example; expected values go in the module docstring.
2. Detailing (schedule, quantities, drawing) beside it.
3. `tests/handcheck/check_<element>.py` from the code text, by a different method. `tests/unit/test_<element>.py` for branches, stop states and a sweep.
4. One entry in `domain/registry.py`.
5. Look at the PDF, the Excel file and the DXF; run `e2e/walkthrough.js`.
6. Code register, backlog, this file, module note.

## How to add a module

`backend/app/modules/<name>/` with `domain/`, `models.py`, `schemas.py`, `service.py`, `router.py`; include the router in `app/main.py`; import the models in `modules/models_registry.py`; `alembic revision --autogenerate`, then replace app types with `sa.` types in the generated file; add the entry in `frontend/src/app/modules.ts`, the route in `App.tsx` and the sidebar icon.

## Environment notes

* Backend: `cd civillabpro/backend && python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"`; `pytest`; `uvicorn app.main:app --reload`.
* Frontend: `cd civillabpro/frontend && npm ci && npm run dev` (proxies `/api` to 127.0.0.1:8000). Lint: `npm run lint:install` once (the linter's own package in `frontend/lint/`), then `npm run lint`.
* PostgreSQL tests: `CLP_TEST_DATABASE_URL=postgresql+psycopg://... pytest tests/api`. Test against a database with the PostGIS extensions installed (as CI and the compose file do), not only plain PostgreSQL: see the 0.1.1 log entry.
* A throwaway local PostgreSQL cluster must not live in the scratchpad: its folder permissions get reset and the server aborts. Use the postgres user's home, `/var/lib/postgresql/`.
* The repository root `.gitignore` ignores `fonts/` and `models/` for the other project; `civillabpro/.gitignore` re-includes them.
* **SQLite migrations rebuild tables.** Alembic's batch mode copies, drops and renames a table for most changes (a column whose server default is an expression, such as `sa.false()`, among them). `alembic/env.py` turns SQLite's foreign keys off for a migration and refuses to commit one that leaves a dangling reference; without that, dropping the old `projects` deleted every design and estimate by cascade (the IDN-010 log entry). Prefer constant server defaults (`"0"`), and add a migration test with child rows for any change to a table others refer to.
* Run a change to the server bundle against the bundled binary, not only from the checkout: `desktop/build/clp-server/clp-server --port 8013` with `CLP_ENV=production CLP_ALLOW_SQLITE=1 CLP_DATABASE_URL=sqlite:///... CLP_JWT_SECRET=<64 characters>`. A package that reads files relative to its own code can work from the checkout and on Windows, and still fail in the Linux bundle.
* Library versions at 0.1.0 are recent majors (React 19, MUI 9, Vite 8, Tailwind 4, TypeScript 7, dockview-react 8, recharts 3, FastAPI 0.16x, SQLAlchemy 2.1). Check the installed typings before assuming an older API.

## Log

### Since 0.12.0 (22 December 2026): STR-060 the retaining wall's thinner, wider base

* Built (D74, note 35): retaining wall engine 1.5.0.
* New input under Size: the cost of a tonne of steel in m3 of concrete (default 10, 0 to 50). The toe's and the heel's limits raised from 10 m to 15 m, the search's widest base, so that every base it designs can be entered.
* The search (interpretation 205): the least thickness at the least stable width as before (`toe_at`, `complete` factored out of it unchanged); then `thinner` walks down in 50 mm steps, at each thickness from the width found above up to a quarter wider than the first, `passing_toe` trying the stable toes in order of the most even pressure; it stops at the first thickness with none, and takes the cheapest of the first wall and the walk's, the cost from `take_off` (the panel's schedule and quantities) and `wall_cost`. Bases entered are designed as they are.
* Results: the 6 m wall with mu 0.7 4250 x 550 for 4050 x 950 (84.989 against 96.449 m3 of concrete at 10); 7 m with mu 0.8 5150 x 650 for 4600 x 1250; 8 m with a key 6250 x 700 for 6150 x 1450; ordinary walls unchanged at 10. Two of STR-062's walls widen a little (two layers 3100 x 300; three layers below the water 3850 x 300), and the earthquake's extreme walls (12950 x 1000 at 15 degrees; 13600 x 750 at alpha_h 0.18).
* Outputs: two sheet steps (the first wall with its steel and concrete; the costs compared) and the base step's wording; data["widened"].
* Code register: interpretation 205 and a row for the search.
* Tests:
  * hand check `check_retaining_wall.py`: the first wall verified as the least thickness at its least width; the walk written apart (`walk`, `passes_with`), each wall's cost from the engine's take-off with that base entered; no wall on the walk cheaper, the engine's on it; 4 new cases (the high-friction key case moved to mu 0.7, as at 0.8 the widened base needs no key), 4 new faults (never widened, no width beyond the first, the steel left out of the cost, only the toe of the most even pressure), each caught. The base's actions now by Simpson's rule in pieces split at a lifted base's kink (exact), not 2000 strips, and the thrusts cached, so the run stays about a minute. 264 results, 17624 values of 68 cases, 4 stops, 25 faulty engines caught.
  * Unit: `test_retaining_wall.py` 44 (5 new).
  * API: the ratio's field; the high-friction 6 m wall widened; the two-layer wall now 3100 x 300.
  * The walkthrough enters mu 0.7 and 6 m ("4250 x 550") and back; the two layers now "3100 x 300".
* Backlog: STR-060 done.
* Checks: ruff clean; every hand check passing (the wall's in about a minute); pytest 1049 passed and 1 skipped; client typecheck, lint, 97 tests and build; the walkthrough with ERRORS 0; the report of the 6 m high-friction wall read (the first wall's step and the costs compared).

### Since 0.12.0 (22 December 2026): STR-062 the retaining wall's layered or cohesive soils

* Built (D73, note 35): retaining wall engine 1.4.0.
* New inputs under Earth: the effective cohesion c' (0) after phi; the layers, one (the default, as 1.3.0), two or three; the first layer's thickness (2000, with two or three) and the second's (1000, with three); each lower layer's gamma (19, 20), phi (33, 36), c' (0) and, with a water table too, gamma_sat (20, 21). Refused, citing interpretation 204: a slope with layers or cohesion, the earthquake with them, upper layers ending below the ground in front, and gamma_sat below gamma in any layer.
* The pressure (interpretation 204): Rankine's per layer with Bell's term, K_a (sigma'_v + q) - 2 c' sqrt(K_a), not less than nought (the tension crack, taken dry) and, in a cohesive layer, not less than 5 y; the diagram split at the boundaries, the water table and its crossings with nought and the floor, each found in closed form, and integrated exactly (`earth`), on the stem and on the heel's plane; the surcharge's share the thrust with it less that without; the soil over the heel at each layer's weight (`soil_weight`).
* The soil in front and under the base is the deepest layer (`founding_soil`): Rankine's least depth, K_p for the passive pressure and the key, and the key's coefficient, without its cohesion.
* Outputs: the sheet lists each layer and its K_a, Bell's formula, the tension crack where the top layer is cohesive, the pressure points on the heel's plane, and the thrusts as areas; data["soil"]; the reinforcement's "layers"; the section draws the boundaries and writes each layer's properties; the drawing's note and a flag.
* The defaults with layers or cohesion: c' 5 gives 2600 x 350 (the floor governs most of the plane; the crack 407 mm with the surcharge, 962 without); c' 15, the floor throughout, 2550 x 300; two layers 3000 x 350 (D_f 950 by the deeper layer's phi); three layers with a cohesive middle and water at 2.5 m 3800 x 400; a weak deep layer (17, 24 degrees from 3 m) 4650 x 500.
* Code register: interpretation 204; 167 amended; a clause row; two cross-check items (a least pressure where cohesion is counted, a crack full of water).
* Tests:
  * hand check `check_retaining_wall.py`: the vertical stress by summing each layer, Bell's pressure and its crossings by scanning and bisection, Simpson's rule between the breaks (cached per soil, the run back to about a minute), the soil over the heel by Simpson's rule, the crack by bisection, every listed point of the engine's diagram against the hand's pressure; 13 new cases (one failing sliding, the middle third and the bearing pressure), 5 new faults (no least pressure, the crack's negative pressure counted, the top layer's soil throughout, the top layer in front, the soil over the heel at the top layer's weight), each caught by its own quantities. 263 results, 18080 values of 64 cases, 4 stops, 21 faulty engines caught.
  * Unit: `test_retaining_wall.py` 39 (7 new): two equal layers equal to one soil to the last value, a cohesive soil and two layers by hand, three layers below a water table, validation, the outputs, a sweep of 20 walls checking the stem's moment by trapezoids on the listed diagram.
  * API: the layers' schema and two-key show_if, two layers and a cohesive soil, a cohesive slope refused.
  * The walkthrough chooses two layers ("3000 x 350") and back, a cohesion of 5 ("2600 x 350") and back.
* Backlog: STR-062 done; STR-064 (a sloping layered or cohesive backfill, and the earthquake with one) added.
* **CI green** on 0f4f6ca: backend (SQLite and PostgreSQL), frontend and the walkthrough.
* Checks: ruff clean; every hand check passing (the wall's back to about a minute); pytest 1044 passed and 1 skipped (after the clause index was regenerated); client typecheck, lint, 97 tests and build; the walkthrough with ERRORS 0; the report of three layers, two cohesive, below a water table with a key read (the layers' steps, the pressure points, the drawing's boundaries and labels).

### Since 0.12.0 (22 December 2026): STR-061 the retaining wall in the earthquake

* Built (D72, note 35): retaining wall engine 1.3.0, IS 1893 (Part 1):2016 and (Part 3):2014 added to the code basis and the standards library's built-in register (cited as a whole, not checked).
* New inputs under Earthquake: none (the default, as 1.2.0) or seismic; alpha_h (0.1), alpha_v (blank: two-thirds of alpha_h) and the increase in the safe bearing pressure (0 %), the last three shown only with it. Refused: the earthquake with a water table, and beta + lambda not less than phi.
* The pressures (interpretation 201): two cases, gravity times (1 + alpha_v) and (1 - alpha_v); Mononobe and Okabe's C_a on the heel's plane with delta = beta, the soil's increment at H_v/2 and the surcharge's at 2 H_v/3, both inclined at beta; C_p for level ground in front, for the passive pressure and the key.
* The checks (interpretation 202): the inertia alpha_h W of the stem, the base and the soil over the heel at their centroids; overturning at 1.2 on the earth's static moment and 1.4 on the surcharge's and the earthquake's; sliding at 1.4 on all the forces; the middle third and the bearing pressure in each case; the base searched over every case, the earthquake's first (the search 3 times faster), the toe by the least pressure scaled to each case's allowable; the key's depth over every case.
* The members (interpretation 203): the stem with dK (the larger case's) spread uniformly for the soil, as a triangle from the top for the surcharge, and its own inertia, in closed form; the heel and the toe from all six cases with the weights times (1 +- alpha_v); the key loaded by the larger of K_p and C_p (C_p of the (1 + alpha_v) case is 3.022 against 3 at the default).
* Outputs: the sheet's section "6. Earthquake" (the inertia per mass, then per case lambda, C_a, the increments, the moments, C_p and the resistance, the pressure under the base) with checks `overturning_eq`, `sliding_eq`, `middle_third_eq`, `bearing_eq`, later sections numbered on; two key results; data["quake"]; the drawing's note; the pressure chart's worst earthquake case and its bearing line.
* The defaults with the earthquake: 6000 x 500 (300 / 400 / 5300), sliding in the (1 - alpha_v) case 1.401, 4062.3 kg; with a key and 25 % more bearing 4600 x 450, key 400 x 600; alpha_h 0.18 with 50 % 12400 x 900 (10100 x 800 with a key). The soil over the heel's inertia grows with the heel, so friction alone gives wide bases; a sloping backfill gives a thick one (STR-060).
* Code register: interpretations 201 to 203; three clause rows; four cross-check items; sections for IS 1893 (Part 1) and (Part 3).
* Tests:
  * hand check `check_retaining_wall.py`: C_a and C_p by the trial wedge (agreeing with the closed forms to 1e-15); the inertia's moment from the outlines' centroids by the shoelace formula; the increments as the total less the static by Simpson's rule; the stem's increments and inertia by Simpson's rule; every case's statics, pressure, heel and toe strips; 9 new cases (one failing three earthquake checks), 5 new faults (Rankine's K_a in the earthquake, the static K_p in front, the stem without the earthquake, one sense only, the key on K_p), each caught by its own quantities. 263 results, 14507 values of 51 cases, 4 stops, 16 faulty engines caught.
  * Unit: `test_retaining_wall.py` 32 (7 new).
  * API: the earthquake's schema and show_if, IS 1893 in the code basis, a seismic wall, the earthquake with water refused.
  * The walkthrough chooses the earthquake, sees "6000 x 500" and the section, and returns to none.
* Backlog: STR-061 done; STR-063 (the earthquake with a water table) added.
* **CI green** on c4585c2: backend (SQLite and PostgreSQL), frontend and the walkthrough.
* Checks: ruff clean; every hand check passing; pytest 1037 passed and 1 skipped (after the clause index was regenerated for the new steps); client typecheck, lint, 97 tests and build; the walkthrough with ERRORS 0; the report of a seismic wall with a key and a 25 % bearing increase read (the earthquake's section over three pages, the key's coefficient step).

### Since 0.12.0 (22 December 2026): STR-054 the retaining wall's water table

* Built (D71, note 35): retaining wall engine 1.2.0. The backlog item's three parts were split: the water table here; the earthquake's pressure is STR-061, layered or cohesive soils STR-062.
* New inputs under Earth: the water behind the wall, drained (the default, as 1.1.0) or a water table; its depth h_w below the top of the backfill (0: to the top) and the soil's saturated unit weight, both shown only with a table; a saturated weight below the soil's is refused.
* The pressures (interpretation 199): below the table the soil's effective stress on gamma' = gamma_sat - 9.81 (IS 875 (Part 1)), and the water's full pressure, on the stem and on the heel's plane (the table level, so deeper below the surface there on a slope); the soil over the heel saturated below the table; factored by 1.5 in the members and taken at 1.2 in overturning, like the earth's.
* The water in front and the uplift (interpretation 200): the water in front at the same level but not above the ground; the uplift linear between the heads at the heel's and the toe's ends, its moment an overturning one and the friction mu (0.9 sum W_d - U); the contact pressure V = sum W - U; the water's pressure in front left out; the passive pressure and the key's load on gamma' below the water in front; the uplift in the heel's and the toe's actions. A stop where the uplift exceeds the weight.
* Outputs: the sheet's steps for the heads, the water's thrust, the uplift and the moments; the table drawn behind the wall and in front where below the ground, the base bars' labels lifted above it where it would cross them; the drawing's note and the flag say the design takes it.
* The defaults with the table 2 m down: 5850 x 450 (300 / 350 / 5200), P_w 51.81 kN, U 129.12 kN, 2961.0 kg; to the top 9200 x 450, 5348.7 kg (8400 x 450 with a key); 4.5 m down 3850 x 350; below the base, the drained wall to the last value.
* Code register: interpretations 199, 200; 167 amended; two clause rows; three cross-check items.
* Tests:
  * hand check `check_retaining_wall.py`: the pressures by Simpson's rule split at the water table; the soil over the heel as a dry and a wet polygon by the shoelace formula; the uplift by Simpson's rule, and in the heel's and toe's strips; the key's depth in wet soil by bisection; 10 new cases, 1 new stop, 4 new faults (the water left out, gamma_sat for gamma', the uplift uniform, the soil in front dry), each caught by its own quantities; a table below the base gives the drained wall exactly. 263 results, 11068 values of 42 cases, 4 stops, 11 faulty engines caught.
  * Unit: `test_retaining_wall.py` 25 (7 new).
  * API: the water's schema and show_if, a wall with the table 2 m down, the saturated weight refused.
  * The walkthrough chooses a table at the top, lowers it to 2 m and drains it again.
* Backlog: STR-054 done; STR-061 and STR-062 added.
* Checks: ruff clean; every hand check passing; pytest 1030 passed and 1 skipped (after the clause index was regenerated for the new steps); client typecheck, lint, 97 tests and build; the walkthrough with ERRORS 0; the sections of the table at the top, 2 m down and 4.5 m down looked at (the water's label moved to the line's end, and the base bars' labels lifted above a table that would cross them), and the report of a wall with the table 2 m down and a key read.
* **CI green** on f846ae8: backend (SQLite and PostgreSQL), frontend and the walkthrough.

### Since 0.12.0 (22 December 2026): STR-055 the stair spanning across

* Built (D70, note 39): a new element, the RCC stair spanning across (`stair_across`, engine 1.0.0). Each of the flight's n - 1 steps, with its share of the waist, spans across the flight: simply supported between walls or stringer beams (Cl. 22.2(a)), or a cantilever from a wall or beam at one side (Cl. 22.2(c)).
* The step (interpretation 196): its section s = sqrt(R^2 + T^2) wide along the slope; the load perpendicular to the flight, w cos(theta), bending it about the slope, the part along the slope left to the flight's own plane. Between walls the waist alone, s by t, its bars at the soffit; for a cantilever the step's mean depth t + R cos(theta) / 2, the bars under the treads with their centroid mid-tread.
* Loads, bars and checks (interpretation 197): the step and its waist, the finishes and imposed load on the tread; the fewest bars a step for the area and 3d, one more at a time for the deflection, at most four and fewer by the clear spacing of Cl. 26.3.2 (and, under a tread, the first bar clear of the riser below); ten checks: grade, cover, `mulim`, `as`, `spacing`, `bar_size`, `shear` (with k), `deflection` (basic 20 or 7), `anchorage`, `distribution`.
* The supports and the cantilever's bars (interpretation 198): the reactions per metre along the supports, and a cantilever's shear and moment; the cantilever's top bars to the support's far face and bent down with a leg of at least 12 phi in 50 mm steps, developed for their stress; the distribution bars along the flight, bent to the steps for a cantilever.
* The waist blank: the least from 80 mm in 10 mm steps at which the smallest bar passes. Stops where no waist up to 250 mm passes and where an entered waist needs compression steel.
* Outputs: the key results; the schedule (main bars across, bent up into narrow walls, or with the cantilever's leg; distribution bars along the slope, or bent to the steps, measured along their path); the take-off of the steps and waist between the supports' faces; a section along the flight and one across a step at mid-tread.
* The defaults, 10 risers of 150 by 300, 1200 mm between 230 mm walls: an 80 mm waist with 3-T8 a step and T8 @ 190, 24.1 kg and 0.533 m3, 7.30 kN/m on each wall. As a cantilever: 2-T8 a step with a 100 mm leg, 19.0 kg; 14.60 kN/m and 8.76 kN m/m on the wall.
* Wired in: the registry entry, the cited clauses regenerated, the desktop smoke test's list, the walkthrough (a cantilever and back), ARCHITECTURE.md. The README's module-note table also gains note 38, missing since STR-058.
* Code register: a clauses table, interpretations 196 to 198, four cross-check items.
* Tests:
  * hand check `check_stair_across.py`: the step as coordinates and the shoelace formula; the perpendicular load by projection on the soffit's normal; the cantilever's depth by the point-to-line distance; the moments by 1 mm strips, the shear by statics; steel by bisection; the bars a step counted up; the take-off from the flight's coordinates, the profile bars by their segments; the waist and bar searched again. 74 results, 1658 values of 24 cases, 2 stops, 6 faulty engines caught.
  * Unit: `test_stair_across.py` 11. The design-groups hand check now covers 16 elements (3380 values).
  * API: the schema, a calculation each way, a cantilever over 2 m refused, the shared life cycle.
* Backlog: STR-055 done.
* Checks: ruff clean (after three `zip` calls given `strict`); every hand check passing; pytest 1023 passed and 1 skipped (after the imposed load's step, first cited to IS 875 (Part 2), which the standards register does not hold, was cited as an input like the staircase's); client typecheck, lint, 97 tests and build; the walkthrough with ERRORS 0; the two views of both supports and the 5-page report of the cantilever looked at, and the labels moved off the steps and the supports.
* **CI green** on bbf800a: backend (SQLite and PostgreSQL), frontend, walkthrough, and the desktop installers on Linux and Windows.

### Since 0.12.0 (22 December 2026): STR-053 the retaining wall's passive pressure in front and a shear key

* Built (D69, note 35): retaining wall engine 1.1.0.
* A new input, the resistance to sliding: friction alone (default, as 1.0.0), the passive pressure in front of the base, or a shear key below the stem; and the key's depth (shown only with a key; blank: the least that makes the wall safe, up to 600 mm).
* The passive pressure (interpretation 193): Rankine's K_p for level ground; on the base's front face, or on the key's front face only; 0.9 times it added to the friction; left out of overturning and the pressure under the base.
* The key's size (interpretation 194): the base the least width that passes with a 600 mm key (or the depth entered), the toe as before; the depth then the least in 50 mm steps from 150 that is safe, none where friction suffices; the width the least from the stem's at which its bars pass. Its weight is left out of the stability.
* The key's design (interpretation 195): a cantilever under 1.5 times the full passive pressure; checks `mulim_key`, `as_key`, `spacing_key`, `bar_size_key`, `shear_key`, `anchorage_key`, `mesh_key` in a ninth section; U-bars developed straight into the base to below the top bars, their area at least A_s L_d / room, so the smallest bar is not pushed to a larger one at 300 mm.
* Outputs: the key result "Shear key w x a"; the schedule's U-bars and bars along; the key's concrete, its trench below the levelling course and the levelling course less by its width in the take-off; the key in the section with its depth; notes on keeping the soil in front.
* The defaults with a key: base 3050 x 350 (950 / 350 / 1750), key 350 x 600 with U-bars T10 @ 180, 34 checks, 1963.5 kg against 2152.5 with friction alone. With the passive pressure in front of the base: 3200 x 350, 27 checks, 2007.2 kg.
* Found on the way, not changed: the search takes the least base thickness and then the least width at it, so where the width is not set by sliding (mu 0.8 on the 7 m wall, or a 1000 mm key) the heel's shear makes the base much thicker. Logged as STR-060; a change would move the worked example.
* Code register: interpretations 193 to 195; 168 amended; the table's rows; two cross-check items (Cl. 20.2 and the passive pressure; a key's depth and place).
* Tests:
  * hand check `check_retaining_wall.py`: K_p by Coulomb's passive formula; the passive thrust by Simpson's rule; the key's least depth by solving the quadratic; its moment and shear by Simpson's rule; its bars, width and schedule searched again; 12 new cases (passive twice, the key least, entered, entered too shallow, not needed, at a toe and heel entered, a tall wall, Fe 250, poor soil founded deep, high friction); 3 new faults (K_a for K_p, the key's pressure from nought at the base, a factor of 1.3). 263 results, 7595 values of 32 cases, 3 stops, 7 faulty engines caught.
  * Unit: `test_retaining_wall.py` 18 (6 new).
  * API: the option's labels, the key's depth shown only with a key, a wall with a key.
* Backlog: STR-053 done; STR-060 added.
* Checks: ruff clean (after one unused variable in a new test); every hand check passing; pytest 1008 passed and 1 skipped; client typecheck, lint, 97 tests and build; the walkthrough with ERRORS 0; the sections of the defaults' key and the tall wall's, and the 11-page report of the wall with a key, looked at.
* **CI green** on b261b6c: backend (SQLite and PostgreSQL), frontend and walkthrough (the desktop workflow is not triggered: no desktop file changed).

### Since 0.12.0 (22 December 2026): STR-051 the pile cap's top and side-face bars

* Built (D68, note 34): pile cap engine 1.1.0.
* Top bars (interpretation 191):
  * where the lighter column face hogs (`hogging`, the least of the faces' moments turned upward), the top bars are designed for that moment across the whole width, the minimum for slabs already given by the bottom bars;
  * one bar size for both directions, the smallest that passes; the layers mirror the bottom ones, along L the outer; inside the bottom bars' legs and bent down at both ends to the bottom mats;
  * new checks `mulim_top_*`, `as_top_*`, `spacing_top`, `shear_top_*` (the shear on that side against tau_c of the top bars) and `anchorage_top_*`. Check `sagging` and its warning are gone; an info flag names the top bars.
* Side-face bars (interpretation 192): in a cap deeper than 750 mm, 0.0005 t D on each face, t the cap's least side up to 500 mm, at most 300 apart, of 10, 12 or 16 mm (the least area), straight along the four faces between the bottom bars' legs; checks `side_area` and `side_spacing`.
* A fix found by the new hand-check cases: a pile in tension on the column's line gave the truss a small tie (a negative reaction times a negative arm). A strut now goes only to a pile in compression beyond a quarter of the column (interpretation 161).
* Outputs:
  * key results "Top bars" (sixth, where there are any) and "Side-face bars" (last);
  * the schedule's top and side-face bars, summed by bar size;
  * both sections draw them; notes in the schedule and the drawing.
* The defaults: 800 deep, so 2-T12 on each face; 35 checks; 312.4 kg. With 1200 kN m and 250 kN of uplift: 9-T12 @ 260 top along L, 38 checks, 328.8 kg (engine 1.0.0 failed `sagging`).
* Code register: interpretations 191 and 192; 161 and 164 amended; the table's rows; two cross-check items (Cl. 26.5.1.3 for footings and a wide web's thickness; top bars in a cap).
* Tests:
  * hand check `check_pile_cap.py`: top bars by integrating the shear diagram from the lighter face, the bar searched again; side-face bars by trying each size; the schedule's new items and the steel; 6 new cases and a take-off case; 2 new faults (no top bars, as 1.0.0; the side-face bars from the whole width). 111 results, 2445 values of 24 cases, 36 take-off values, 3 stops, 6 faulty engines caught.
  * Unit: `test_pile_cap.py` 17 (top bars by hand, both ways, no tie from a pile in tension; side-face bars only in deep caps; the sweep checks top bars wherever a face hogs).
  * API: engine 1.1.0, the side-face bars' key result, a cap with top bars.
* Backlog: STR-051 done.
* Checks: ruff clean; every hand check passing; pytest 1002 passed and 1 skipped; client typecheck, lint, 97 tests and build; the walkthrough with ERRORS 0; the sections with top bars one way and both ways, and the 9-page report of the cap with top bars, looked at.
* **CI green** on 6d86276: backend (SQLite and PostgreSQL), frontend and walkthrough (the desktop workflow is not triggered: no desktop file changed).

### Since 0.12.0 (22 December 2026): STR-059 a quarter-turn stair and four flights round a well

* Built (D67, note 38): the open-well stair's element takes **Flights**, two, three or four (engine 1.1.0; the registry's "RCC quarter-turn or open-well stair"). Three is the default, so saved designs are unchanged.
* The engine (interpretation 190):
  * two flights, a quarter-turn stair: n_1 half of n unless entered, flight 2 the rest; one quarter landing, no well, the hall G_1 + W by W + G_2; n_2 is hidden (`show_if`);
  * four flights round a well: n_2 across the hall, flights 1 and 3 alike (half of n - 2 n_2 unless entered), the fourth the rest, back over the floor at flight 1's foot; its going at most the well's and a landing's, or refused; the well G_2 by G_1, the hall 2W + G_2 by 2W + G_1;
  * each flight between the first and the last spans across the hall between the walls beyond its landings; the waist, the half share, the crossing checks (`l1_` to `l3_`) and the take-off landing by landing; the reactions flag names the walls beyond each landing;
  * the data give `risers_of_flights` in place of `n1` to `n3`, `well` blank for two flights; the key results keep the main bars sixth.
* Outputs: a plan for each layout and a section along each flight; the notes and the sheet worded for one landing or several. The staircase's section (all three stairs) puts a short flight's labels under its bottom landing, reading towards their points, where they would run into the beam at its top.
* The defaults with two flights: 10 and 10, waist 190, T10 @ 130 each, flight 2 outermost, 35 checks, 82.7 kg, 2.171 m3, 11 items. With four: 6, 4, 6, 4, waist 190, T8 @ 190, T8 @ 150, T10 @ 150, T8 @ 220, 73 checks, 86.8 kg, 2.582 m3, 23 items; the report 18 pages.
* Code register: interpretation 190; a quarter-turn stair's landing at Cl. 33.2's half share added to cross-check.
* Tests: hand check `check_open_well_stair.py` generalised to N flights, with worked examples of two and four flights, 16 new cases, 2 new stops and a fault (the bars crossing in landings 1 and 2 only, as of three flights): 334 results, 11993 values of 43 cases, 5 stops, 5 faulty engines caught. Unit: `test_open_well_stair.py` 12 (a quarter-turn stair; four flights; a sweep of 32 more). API: the schema's flights and `show_if`, a quarter-turn calculation, the fourth flight past the hall refused, the life cycle revised to four flights. The walkthrough picks two flights, four and three again.
* Backlog: STR-059 done.
* Checks: ruff clean; every hand check passing; pytest 1001 passed and 1 skipped; client typecheck, lint, 97 tests and build; the walkthrough with ERRORS 0; the plans of two and four flights, the short last flights' sections (four flights of W 600 and 1200, a quarter-turn's 3-riser flight, the staircase's 3-riser flight on to a beam) and the four-flight report (18 pages) looked at; the dog-legged and three-flight sections unchanged.
* **CI green** on cc4c5f4: backend (SQLite and PostgreSQL), frontend and walkthrough (the desktop workflow is not triggered: no desktop file changed).

### Since 0.12.0 (22 December 2026): STR-058 an open-well stair

* Built (D66, note 38): a new element, the RCC open-well stair (`open_well_stair`, engine 1.0.0). Three flights round a well turn at two quarter landings W square; the well is as wide as the middle flight's going. The riser is H / n; the middle flight's risers are entered, the first's default to half the rest, and the third takes what remains.
* The engine (interpretations 186 to 189):
  * each flight is the staircase engine's, with its landings along (Cl. 33.1(c)) at the open well's half load (Cl. 33.2), unchanged: flight 1 from the floor's beam to the landings' end, flight 2 across the hall between the side walls, flight 3 from the landings' end to the upper floor;
  * one waist, the least at which the three flights and both landings pass; a three-riser middle flight puts it at 200, against 180 for the flights alone;
  * in each landing the two flights' main bars cross: each flight's largest moment over the landing's level soffit; the larger's bars outermost; the inner layer's moment of resistance at d_i = t - c - d_o - d_i / 2 (Cl. 38.1, not below x_u,max); each flight's mains as the other's distribution bars (Cl. 26.5.2.1, 26.3.3(b)(2)); checks `l1_` and `l2_`;
  * the sheet in 24 sections: the stair, the three flights' sections (now numbered by the staircase's `stair_sections`, which the dog-legged stair shares), the landings.
* Outputs: the schedule from the flights' (the staircase's `bar_schedule` now takes the shared regions at either end), with the landings named and the flights' distribution bars stopping at the landings' level soffits; the take-off with each landing once, a built-in strip beside a landing measured with the wall under it; a plan and a section along each flight showing the other flight's bars end on in its landings, labelled under the landing. Where a crossing label sits under the top landing, the staircase's labels below the flight start under it, kept off the soffit.
* The defaults: R = 150, flights 8, 4, 8, well 900, hall 3300 square; waist 160; T8 @ 100, T8 @ 130, T8 @ 100; flight 2 outermost in landing 1 and flight 3 in landing 2; 54 checks, 82.8 kg, 2.082 m3, 17 schedule items.
* The workspace shows the first six key results, so the main bars come sixth, as in the dog-legged stair; the well follows them.
* Code register: the open-well stair's clauses, interpretations 186 to 189 and items to cross-check.
* Tests: hand check `check_open_well_stair.py` (each flight by the staircase hand check's routes; the landings' moments by stepping along the 1 mm strips' moment curve, the inner bars' resistance by bisection; the waist searched again; the schedule and take-off from the flights' coordinates): 297 results of the worked example, 7503 values of 27 other stairs (five failing as expected), 3 stops, 4 faulty engines caught. Unit: `test_open_well_stair.py` 10. API: the open-well stair's life cycle. The walkthrough enters 6 risers in the middle flight for "T8 @ 150, T10 @ 150, T8 @ 150" and back, and picks flight 2's section from the view list. Design groups cover 15 elements. The desktop smoke test designs the new element.
* Backlog: STR-058 done; STR-059 (a quarter-turn stair, and four flights round a well) added.
* Checks: ruff clean; every hand check passing; pytest 999 passed and 1 skipped; client typecheck, lint, 97 tests and build; the walkthrough with ERRORS 0; the report (14 pages), the plan and the sections of middle flights of 2, 3, 4 and 7 risers looked at.
* **CI green** on ae1770a: backend (SQLite and PostgreSQL), frontend, walkthrough, and the desktop installers on Linux and Windows (the smoke test designs the open-well stair).

### Since 0.12.0 (22 December 2026): STR-056 the landings across as slabs

* Built (D65, note 36): staircase engine 1.1.0. Where the landings span across the flight (Cl. 33.1(b)), each is designed as a slab in the sheet's sections 9 and 10, with 13 checks each (prefixed `lb_` and `lt_`): the bar size, flexure, the steel and spacing, the distribution bars, the top bars at its supports, shear at d from the face and its upper limit, deflection, and the bars' anchorage into the supports. The supports' width is now shown for every support.
* The engine (interpretations 184, 185):
  * the flight's reaction per metre of the landing's span R' = R b_e / W, on a strip e = min(L_x / 2, 1 m) each side of the end of the flight's span, with the landing's own load beyond the span: p = R' + w_0 e, w_x = max(p / 2e, w_0);
  * a one-way slab across W, simply supported at its sides, span min(W + d, W + w) (Cl. 22.2(a)); its bars across on the flight's bars along, d = t - c - d_b - d_x / 2;
  * the smallest bar 100 mm apart or more that passes every check, closed up for the deflection; the checks counted in the waist search, so a wide landing can thicken the waist (a 4 m flight: 220, against 210 for the flight alone).
* Outputs: the key result "Landings, bars across" ("T8 @ 220, T8 @ 220" with the defaults); the flags give the line load on the walls or beams at the landings' sides; the schedule adds, for each landing, the bars across, the bars along over its supports, the top bars and their distribution bars (11 items with the defaults), the flight's distribution bars stopping at the soffit's kinks; the take-off adds the landings across their supports; a section across each landing.
* The defaults with landings across: waist 190, T10 @ 130 in the flight, T8 @ 220 across each landing, w_x 32.0 kN/m², span 1346, M 7.25 kN m/m, the side walls 21.54 kN/m; 42 checks, 58.5 kg, 1.737 m3.
* Code register: the staircase 1.1.0's clauses, interpretations 184 and 185 and items to cross-check.
* Tests: hand check `check_staircase.py` extends to the landings by its own routes (the reaction from the 1 mm strips, the moment as the reaction's moment less the half-span's load, the steel by bisection, every verdict at the engine's bars, the bar rule worked again, the landings' schedule rows from the flight's coordinates, their concrete by clipping the outline): 91 results of the worked example, 3804 values of 32 other flights (five failing as expected), 3 stops, 7 faulty engines caught (the reaction left off the landings, a landing spanning its clear width alone). Unit: `test_staircase.py` 15. API: the staircase's life cycle designs the landings across. The walkthrough puts the flight on landings across for "T8 @ 220, T8 @ 220" and back.
* Backlog: STR-056 done.
* Checks: ruff clean; every hand check passing; pytest 985 passed and 1 skipped; client typecheck, lint, 97 tests and build; the walkthrough with ERRORS 0; the report with the landings (10 pages) and the sections across each landing looked at.
* **CI green** on fbf9c93: backend (SQLite and PostgreSQL), frontend and walkthrough. The desktop workflow runs only on changes to the desktop app, the server's entry point or its dependencies, so it did not run; the engine's change reaches the packaged app unchanged in kind.

### Since 0.12.0 (22 December 2026): STR-057 a dog-legged stair

* Built (D64, note 37): the element `dog_legged_stair` (engine 1.0.0), **New RCC dog-legged stair**. A whole dog-legged stair from floor to floor: the flights' width and the gap between them (0 for no well); the floor-to-floor height, the risers in the stair, the first flight's (blank: half, the odd one first) and the tread; the mid landing's length, the supports' width and the outer sides built in or not; the waist (blank: the least that passes); loading, materials and the main bars as the staircase.
* The engine (interpretations 180 to 183):
  * R = H / n within 100 to 250; flight 1 of n_1 risers up to the mid landing, flight 2 of n - n_1, at least 2, each at most 25;
  * each flight a `StaircaseInput` with its landings spanning along, flight 1 with the landing at its top, flight 2 at its bottom, onto one wall or beam at the landing's end;
  * the staircase engine's `evaluate` and `select` take the landing's extra width e = g / 2: the landing's load multiplied by k_l = (W_l + e) / W_l, shown on its sheet as interpretation 180;
  * one waist: blank, the least at which both flights' smallest bars 100 mm apart pass and the well's strip passes; entered, each flight at it; neither passing, the thinner flight again at the thicker's waist, with a warning; a stop naming the flight where no bar carries its moment;
  * the landing's bars across its whole breadth over its level part, the denser of the flights', closed up to 3d / 300 over a well; bars along between the flights, bottom and top, at the denser flight's;
  * the well's strip simply supported across the well, span g + d (Cl. 22.2(a)), its moment within the bars' M_R (Cl. 38.1), shear within k tau_c, spacing within 3d and 300 (checks `well_flexure`, `well_shear`, `well_spacing`).
* The staircase engine, refactored without changing a result (its hand check unchanged): `first_fit`, `reinforcement_of` and `data_of` taken out of `design_staircase`; the detailing's `bar_schedule` takes a shared landing region to leave out, `section_view` is public, and the schedule's items come from `item`, `lettered` and `summary`.
* Outputs: the sheet in 17 sections (the stair; each flight's seven, checks prefixed `f1_`, `f2_`; the well's strip); key results ("20 x 150" risers, "T10 @ 110" for the default); one schedule for the whole stair (15 items for the default); concrete, formwork and steel; a plan, a section along each flight and one across the landing. The default stair: waist 190, T10 @ 110 in both flights, T8 @ 220 across, T10 @ 230 at the supports, M_u 34.56 kN m/m, 35 checks, 103.9 kg and 2.479 m3.
* Code register: the dog-legged stair's clauses, interpretations 180 to 183 and items to cross-check; IS 875 (Part 1) names both stairs.
* Tests: hand check `check_dog_legged_stair.py` (each flight set up from the stair's inputs and checked by the staircase hand check's routes; the riser, flights and plan written out; the waist searched again for both flights and the well; the well's M_R by bisection; the bars along over the well by stepping across; the landing's bars across from flight 1's coordinates; the take-off by the shoelace formula): 201 results of the worked example, 4545 values of 24 other stairs (three failing as expected), 3 stops, 4 faulty engines caught. The staircase hand check honours the landing's extra width. `check_groups.py` covers 14 elements (2974 values). Unit: `test_dog_legged_stair.py` 10. API: the life cycle, a riser outside 100 to 250 refused. The desktop smoke test designs the element; the walkthrough designs the default stair, enters a first flight of 7 for "T8 @ 150" and clears it, saves its exports and picks the section across the landing.
* Backlog: STR-057 done; STR-058 (an open-well stair as one design) added.
* Checks: ruff clean; every hand check passing; pytest 982 passed and 1 skipped; client typecheck, lint, 97 tests and build; the walkthrough with ERRORS 0, the stair's screen, plan, sections and its report (11 pages) looked at.
* **CI green** on 1068fa1: backend (SQLite and PostgreSQL), frontend, walkthrough, and the desktop workflow on Ubuntu and Windows, whose smoke test designs all fifteen designs with the dog-legged stair among them.

### 0.12.0 released (21 December 2026)

* Released: version 0.12.0 (backend, client, desktop and both lockfiles), with STR-021 the pile cap, STR-023 the cantilever retaining wall and STR-022 the staircase. Notes 34 to 36, their backlog rows, the README's documents table and the roadmap now say 0.12.0.
* **Samples.** Regenerated by the running application from the release walkthrough's database: each design's R0 through the revision exports, the estimation documents as the walkthrough downloaded them. New: the pile cap PC1 (9 pages), the retaining wall RW1 (10 pages) and the staircase ST1 (6 pages), their Word reports opened in LibreOffice (8, 9 and 5 pages). Every other report's text is unchanged apart from the job number, the dates and the design ids; no engine changed version.
* **Screenshots.** The 33 refreshed from the release walkthrough, each mapped to its shot by comparing the 0.11.0 images with the 0.11.0 walkthrough's shots (all 33 identical to one). Six new: the pile cap, the retaining wall and the staircase, each with its plan or section and its schedule. README: the 0.12.0 summary (0.11.0 folded into the opening), the new images and captions, the samples table with PC1, RW1 and ST1.
* **Validation.** Backend 968 passed and 1 skipped; frontend 97; desktop launcher 11; every hand check passing; the walkthrough at 0.12.0 with ERRORS 0.
* **CI green on the release commit** (7ef4aed): backend (SQLite and PostgreSQL), frontend, walkthrough, and the desktop workflow on Ubuntu and Windows. The packaged app passed the smoke test on both: server 0.12.0, all fourteen designs (the pile cap, the retaining wall and the staircase among them) with their 56 exports, then a backup restored with its one project, fourteen designs and the project's file. d623137 (STR-022) is green on all five jobs too.

### 0.12.0 in progress (21 December 2026): STR-022 a staircase

* Built (D63, note 36): the element `staircase` (engine 1.0.0), **New RCC staircase**. One straight flight of a waist-slab stair spanning along its length: the width, the risers, the riser and the tread; the support (beams at the risers, landings across, or landings spanning with the flight), the supports' width, the landings at each end (0 for none), the sides built into walls and the open well; the waist (blank: the least that passes); finishes, imposed load, the unit weights of the concrete and the steps; the materials and the main bars (blank: the smallest that passes).
* The engine (interpretations 173 to 179):
  * the flight in its vertical plane: the stepped top, the waist's line through the internal corners at theta = atan(R / T), the soffit t / cos theta below, the landings as thick, the soffit's kinks t tan(theta / 2) beyond the first riser and beyond the last tread;
  * the span of Cl. 33.1 for each support, with half of a landing across, at most 1 m, in the span; the loads on plan (the waist gamma t / cos theta, the steps gamma_s R / 2), the built-in sides' rho = (W - 150 n_s) / (W + 75 n_s) and the open well's half load on the landings (Cl. 33.2); the closed-form statics of a simple span under piecewise loads;
  * flexure at the point of zero shear (Annex G-1.1), the least steel, the bar size and spacing, distribution bars of 8 or 10 mm; top bars of half the mid-span steel at a beam or wall (Annex D-1.6 as practice);
  * shear at d from the faces of beams or walls, or the reaction on landings across, with k; deflection on the horizontal span by Cl. 23.2.1 and Fig. 4;
  * the bottom bars a third of L_d beyond a support's face (bent down where the straight run is short) or beyond the span's end in a landing; at the re-entrant kink the flight's bars and the top landing's cross, each L_d past the crossing (checks `kink_flight`, `kink_landing`);
  * the waist searched from 100 mm in 10 mm steps with the smallest bar 100 mm apart at the spacing its area needs; an entered waist with the bars closed up for the deflection; the fewest failures shown where nothing passes; a stop where no bar carries the moment at 75 mm.
* Outputs: the sheet in eight sections; key results ("T12 @ 120" for the default); a schedule of the main bars cranked at the kinks, the top landing's bars, the top L-bars at each support and the distribution bars; concrete, formwork and steel; a section along the flight with every bar and dimension, and a section across the waist with the built-in sides. The default flight: waist 250, T12 @ 120, T8 @ 160 across, T12 @ 240 at the walls, M_u 65.13 kN m/m, 18 checks, 89.7 kg and 1.906 m3.
* Code register: the staircase's clauses, interpretations 173 to 179 and items to cross-check; IS 875 (Part 1) lists the waist, the landings and the steps.
* Tests: hand check `check_staircase.py` (the flight from coordinates and line intersections, shoelace loads, 1 mm strips for the statics, Annex G-1.1(b) by bisection, Tables 19 and 20 written out, Sutherland-Hodgman clipping for the concrete, polylines for the bars, every verdict, the schedule and quantities, the waist searched again): 91 results of the worked example, 2034 values of 24 other flights (three failing as expected), 3 stops, 5 faulty engines caught. `check_groups.py` now covers 13 elements (2713 values). Unit: `test_staircase.py` 12. API: the life cycle, landings across without a top landing refused. The desktop smoke test designs the element; the walkthrough designs the default flight, puts it on beams for "T8 @ 120" and back, and saves its exports.
* Backlog: STR-022 done; STR-055 (stairs spanning across, cantilevered treads), STR-056 (the landings across as slabs) and STR-057 (a whole dog-legged stair) added.
* Checks: ruff clean; every hand check passing; pytest 968 passed and 1 skipped; client typecheck, lint, 97 tests and build; the walkthrough with ERRORS 0, the staircase's screen, both sections and its report (6 pages) looked at.

### 0.12.0 in progress (21 December 2026): STR-023 a cantilever retaining wall

* Built (D62, note 35): the element `retaining_wall` (engine 1.0.0), **New RCC retaining wall**. A cantilever wall per metre run, its earth face vertical and its front battered: the retained height, the soil (gamma, phi), the backfill's slope and a surcharge, the safe bearing pressure and friction, the founding depth (blank: Rankine's least depth), the stem's thickness at the top, and every other size blank for the engine or entered.
* The engine (interpretations 166 to 172):
  * Rankine's K_a for a level or sloping backfill, the surcharge as an equivalent height; the stem loaded on its own back, the stability on the vertical plane through the heel's end with the thrusts' vertical parts at the heel's end;
  * overturning (Cl. 20.1: 1.2 times the earth's moment and 1.4 times the surcharge's against 0.9 times the dead loads' restoring moment) and sliding (Cl. 20.2: friction on 0.9 times the dead loads, a factor of 1.4), the surcharge's weight never resisting, the passive pressure and a shear key left out;
  * the pressure under the base in two cases, with and without the surcharge's weight, within the middle third and the safe bearing pressure; the soil over the toe left out;
  * the stem at its base (Annex G-1.1, shear with k), every other bar stopped where the rest suffice plus d or 12 phi and its development, raised until the shear at the cut is two-thirds of the capacity; horizontal bars on both faces, vertical bars on the front face;
  * the heel's top bars and the toe's bottom bars across the whole base, bent at both ends, from the larger of the two cases; the heel's shear at the stem's face, the toe's at d; warnings where either bends the other way;
  * the stem's bars into the base with a bend and a leg towards the toe, the base's bars developed beyond the stem's faces;
  * the least base thickness from 300 mm for the structure, the least stem at it, the least width for stability and bearing, and the toe with the most even pressure; entered sizes checked as they are, with a warning when they fail.
* The search's inner loop (`quick`) shares the loads (`_statics`) and the verdict (`_verdict`) with the reported `stability` and `stable`. It cut the search of a wall that stops (no base wide enough) from 1.7 s to 0.2 s. An extreme wall, 6 m on a 20 degree slope with mu 0.45, still takes about 2 s: its base thickens to 1650 mm, each step sizing the base again.
* Outputs: the sheet in eight sections; key results ("3500 x 350", "300 / 350 / 2850"); charts of the stem's moment against the resistance of all the bars and of half, and of the pressure under the base; a schedule of nine items for one panel; concrete, formwork, steel, levelling course and earthwork from the ground in front; a section through the wall and an elevation of the earth face. The default wall: base 3500 x 350, stem T20 @ 110 with alternate bars to 1350, heel T20 @ 110, toe T10 @ 180, sliding 1.418, 27 checks, 2152.5 kg and 25.725 m3 for a 10 m panel.
* Code register: the retaining wall's clauses, interpretations 166 to 172 and items to cross-check; IS 875 (Part 1) lists the wall.
* Tests: hand check `check_retaining_wall.py` (Coulomb's K_a, Simpson's thrusts, shoelace weights, the pressure line by two equations, 2000 strips for the heel and toe, Annex G-1.1(b) by bisection with the stress block within 0.6 percent, the cut-off scanned, every verdict, the schedule and quantities, the sizes searched again): 262 results of the worked example, 4589 values of 20 other walls (four failing as expected), 3 stops, 4 faulty engines caught. `check_groups.py` now covers 12 elements (2560 values). Unit: `test_retaining_wall.py` 12. API: the life cycle, the slope refused. The desktop smoke test opens the element; the walkthrough designs the default wall, enters a 15 degree slope for "4300 x 450" and goes back, and saves its exports.
* Backlog: STR-023 done for the cantilever wall; STR-052 (the counterfort wall), STR-053 (a shear key and the passive pressure) and STR-054 (water and earthquake pressure, layered or cohesive soils) added.
* Checks: ruff clean; every hand check passing; pytest 952 passed and 1 skipped; client typecheck, lint, 97 tests and build; the walkthrough with ERRORS 0, the wall's screen, section (tall and low walls too) and its report (10 pages) looked at.

### 0.12.0 in progress (17 December 2026): STR-021 a pile cap

* Built (D61, note 34): the element `pile_cap` (engine 1.0.0), **New RCC pile cap**. A rectangular cap on 2 to 16 piles under one column: two or three in a row, 2 x 2, five, 3 x 2, 3 x 3, 4 x 3, 4 x 4, or "fewest piles that carry the load" (the default). The spacing defaults to 3 diameters for friction piles and 2.5 for end-bearing.
* The engine (interpretations 160 to 165):
  * the plan from the piles' extent, a pile diameter and twice the overhang; rigid-cap reactions with moments both ways, the cap's weight in service only, against the safe load and uplift;
  * bending at the column faces from the piles' reactions at their centres; on two and four piles the ties of a truss, T = R_u (|x| - a/4) / d, carried by the bars within 1.5 pile diameters of each row;
  * one-way shear at d with Cl. 34.2.4.2's sharing, the shear at the faces within tau_c,max, punching round the column (the perimeter cut at the cap's edges, the moment share only when closed) and round each pile on its arc within the cap;
  * the bottom bars bent up at both ends, developed by the straight run, bend and leg for the stress they carry; the column's bars in compression and the piles' in tension within the depth; 300 mm above the piles, cover, bearing and dowels;
  * the least depth in 50 mm steps, then the smallest bar; an entered depth is checked as it is. Under moments a pile in tension can bend the cap upward (check `sagging`), with a warning that top bars are not designed.
* Outputs: the sheet in eight sections; fixed key-result labels ("4 (2 x 2) at 1500"); the schedule of two bent-up layers; concrete, formwork, levelling course and, with a founding depth, earthwork (the piles not measured); a plan and two sections. The default cap: 2300 x 2300 x 800, 18-T20 @ 120 each way (the ties govern), 33 checks, 297.4 kg, 4.232 m3.
* Standards: IS 2911 (Part 1/Sec 2):2010 added to the catalogue (not checked) and cited to the standard as a whole through the constant `PILES`. The clause index (`test_standards_cited.scan_source`) now resolves a module's constants that name a standard, so those steps are indexed; `cited.py` regenerated. IS 456's entry lists pile caps.
* Code register: the pile cap's clauses, interpretations 160 to 165, items to cross-check, and a section for IS 2911.
* Tests: hand check `check_pile_cap.py` (Cramer's rule for the reactions, the shear diagram integrated for the moments, bisection for the steel, Table 19 written out, the ties from the strut's angle, the arcs sampled, the depth, bar and layout searched again): 104 results of the worked example, 1761 values of 19 other caps (two failing as expected), 17 take-off values of 3 caps, 3 stops, 4 faulty engines caught. `check_groups.py` now covers 11 elements (2339 values). Unit: `test_pile_cap.py` 16. API: the life cycle, two piles at 1200 kN, the spacing refused. `test_transfer.py` used `pile_cap` as its element with no designer and now uses `raft`. The desktop smoke test opens the element; the walkthrough designs the default cap, enters 1200 kN for two piles and goes back, and saves its exports.
* Backlog: STR-021 done; STR-050 (three piles in a triangle, caps for two or more columns) and STR-051 (top bars, side-face bars) added.
* Checks: ruff clean; every hand check passing; pytest 936 passed and 1 skipped; client typecheck, lint, 97 tests and build; the walkthrough with ERRORS 0, the cap's plan, section and schedule looked at, its report 9 pages.

### 0.11.0 released (16 December 2026)

* Released: version 0.11.0 (backend, client, desktop and both lockfiles), with STR-033, STR-029, STR-034, STR-035, STR-028, STR-027, PLAT-012 and IDN-016. Notes 26 to 33, their backlog rows, the README's documents table and the roadmap now say 0.11.0.
* **Samples.** Regenerated by the running application from the release walkthrough's database: each design's R0 through the revision exports, the estimation documents as the walkthrough downloaded them. New: the circular column C1 and the slab panels SP1 (22 pages, 62 schedule items). The strap footing SF1 is now two members, S1 and S2 (the walkthrough's STR-028 step): 720.0 kg of steel and 14.984 m3 of concrete, 360.0 and 7.492 for one. Every other report's text is unchanged apart from engine versions, the job number and the design ids; F1 gains its two new input rows (pressure for bending, top of the footing) and S1 its reworded flag. The slab panels' and circular column's Word reports opened in LibreOffice (21 and 6 pages).
* **Screenshots.** The 26 refreshed, each matched to its walkthrough shot by image comparison; revision history from the history shot, the strap footing's section from the two-member shot. Seven new: slab panels (plan; section and schedule), the circular column, the sloped and stepped footings, two revisions compared, the project's files. README: the 0.11.0 summary (0.10.0 folded into the opening), the new images and captions, the samples table with C1 circular and SP1 and SF1's two members.
* **Validation.** Backend 916 passed and 1 skipped; frontend 97; desktop launcher 11; every hand check passing; the walkthrough at 0.11.0 with ERRORS 0.
* **CI green on the release commit** (41258e4): backend (SQLite and PostgreSQL), frontend, walkthrough, and the desktop workflow on Ubuntu and Windows. The packaged app passed the smoke test on both: server 0.11.0, all eleven designs (the circular column and the slab panels among them) with their 44 exports, then a backup restored with its one project, eleven designs and the project's file. dd12f7a (STR-033) is green on all five jobs too.

### 0.11.0 in progress (16 December 2026): STR-033 a floor of slab panels

* Built (D60, note 33): the element `slab_panels` (engine 1.0.0), **New RCC slab panels**. Bays along x and y as tables of clear spans (two bays or more, up to 6 each way), one beam width, one thickness, the perimeter's four edges; the panels P1… along x from the south-west. Kernel: `is456_slabs.panel_stiffness`, `distributed_support_moment`, `adjusted_span_moment`, `parabolic_span`.
* The engine (interpretations 153 to 159):
  * each panel by Table 26 from its edges; a one-way bay stops the design;
  * at each common edge, the Table 26 support moments distributed once by 1/l, three-quarters to a discontinuous far edge (Cl. 24.4.1), or the larger taken (practice);
  * the span moments adjusted so that the span plus the average support moment is kept, a discontinuous edge counting 0; a span left hogging stops;
  * the top bars past the parabola's point of contraflexure, by d or 12 bar diameters, where a support moment rises; else 0.3 l;
  * bottom: each panel's short span outer; top: the way most short spans run outer; torsion steel from the larger of the adjusted and Table 26 short-span moment; one bar size for the floor.
* Outputs: the sheet in nine sections; fixed key-result labels; the schedule (each panel's bars lettered P1a…, each edge's top bars T1… with their distribution bars), concrete and formwork over the clear panels, a plan and two sections with the extents dimensioned. The default floor: 116 checks, P1-P2 at 10.86 kN m/m from 11.32 and 10.34, 702.1 kg (710.4 with the larger).
* The slab element's flag on unequal support moments now points to the new element (its engine version unchanged). Registry: the new entry, and the slab's limitation reworded. The clause index regenerated (Cl. 24.4.1).
* Code register: the slab panels' clauses, interpretations 153 to 159, items to cross-check.
* Tests: hand check `check_slab_panels.py` (rotation equilibrium at each edge, the span sums, bisection for the contraflexure, the slab hand check's helpers): 356 results of the worked example and 3432 values of 14 other floors, 2 stops, 3 faulty engines caught. Unit: `test_slab_panels.py` 107 (with the parametrised sweep), `test_is456_slabs.py` +6. API: the life cycle, both options, the one-bay refusal. The desktop smoke test opens the element; the walkthrough designs the default floor, switches to the larger and back, and saves its exports.
* Checks: ruff clean; every hand check passing; pytest 916 passed and 1 skipped (the PostgreSQL-only test on SQLite); client typecheck, lint, 97 tests and build; the walkthrough without errors, the floor's plan, section and schedule looked at.

### 0.11.0 in progress (16 December 2026): STR-034 sloped and stepped isolated footings

* Built (D59, note 32): the isolated footing engine 1.5.0 takes **Top** (flat, sloped, stepped), the edge depth, the level top's margin (75 mm) and the upper step's offset. `footing_outline.Outline` is the shape: the height at a point, the section across, the least height round a perimeter, the volume (prismatoid), the formwork and the frustum. `rc_section.Tiered`, `flexure_tension_steel` (Illinois regula falsi) and `flexure_limiting_moment` give the steel on the section's own width above the neutral axis.
* The engine (interpretations 148 to 152):
  * bending at the column face and 19 sections down a slope, or at the step's face, each within x_u,max;
  * one-way shear on the mean effective depth, at the same sections or at d_1 beyond the step;
  * punching on the least depth of each perimeter, 19 perimeters across a slope and one round the upper step;
  * development beyond the step, and the end bends' legs within the edge depth;
  * the edge check on D_e, and the frustum kept under the top;
  * the least concrete when both depths are blank (the sloped default comes out D 550 / D_e 150, 1.462 m3 against the flat 2.03).
* Flags: casting as a unit, top formwork for a slope steeper than 1 in 2. Drawing: the level top or upper step and the hips in plan, the shaped outline and both depths in section, a note. Quantities: the prismatoid or the two steps, formwork to the vertical sides and steep slopes.
* **Behaviour changed for flat footings.** With the depth entered, the engine reports a bar that passes every check where one exists, not the smallest that passes bending. Depth 500 under 1200 kN on 150 kN/m2 now gives T25 passing instead of T16 failing shear. End bends must stand within the depth. The defaults and `check_footing.py` are unchanged.
* Code register: footing 1.5.0 clauses (Cl. 34.1.1, 38.1, 34.1.2, 34.2.4.3, 34.4 note), interpretations 148 to 152, items to cross-check; notes on interpretations 37 and 39. The clause index regenerated. Registry description and limitation rewritten.
* Tests: hand check `check_footing_top.py`, by strips, bisection, Simpson, SP 16 tau_c, sampled perimeters and frustum: 5634 values of 17 shaped footings and 2 failing ones, every section passing on the hand's own grid, 42 least-concrete comparisons, 2 stops, 3 faulty engines caught. `check_footing.py` unchanged at 32 results and 602 values. Unit: `test_footing.py` +11, `test_rc_section.py` +4. API: a sloped or stepped footing through the shared endpoints and life cycle.
* The browser walkthrough turns a new isolated footing sloped, then stepped (the fields shown by Top, the least-concrete depths, the key result for D_e, the shaped section), without saving it, so the estimate's steps are unchanged.
* Checks: ruff clean; every hand check passing; pytest 792 passed and 1 skipped (the PostgreSQL-only test on SQLite); client typecheck, lint, 97 tests and build; the walkthrough without errors, the sloped and stepped screens looked at.

### 0.11.0 in progress (16 December 2026): STR-029 circular columns and helical reinforcement

* Built (D58, note 31): the element `circular_column` (engine 1.0.0), **New RCC circular column**. A circle in `rc_section` (the plateau a segment in closed form, the parabola by 24-point Gauss-Legendre in the angle) behind a `Shape` protocol; the rectangle's functions call the shape functions, so the other engines are unchanged. `column.make_axis` and `column.combine_moments` split out of the column's axis and moment functions, which call them.
* The engine: both axes with the diameter; each load case's moments combined into their resultant, checked against the capacity at the weaker of five orientations of the bars, P_b the largest (interpretation 142); the 1.05 of Cl. 39.4 on the axial formula only (143); a helix designed to Cl. 39.4.1 and 26.5.3.2(d), pitch rounded down to 5 mm, Not OK with advice where no allowed pitch meets it (144); circular ties to Cl. 26.5.3.2(c); rings of six or more bars in contact with the helix, spacing on the bars' circle and the chord (145). Detailing: the helix's developed length with 1.5 flat turns at each end (147), circular ties, pi D formwork, a section with the bars on their circle and an elevation with the helix's turns.
* Code register: clauses taken, interpretations 142 to 147, items to cross-check; interpretation 23 now points to the circular column. The clause index regenerated (Cl. 39.4, 39.4.1, 26.5.3.2(d) and the circular titles).
* Tests: hand check `check_circular_column.py` (concrete by strips of exact area, SP 16 Table A, 17 orientations, a grid scan for the neutral axis, the unrolled helix): 46 results, 698 values of 19 cases, a failing helix, a stop, 2 faulty engines caught (one orientation only; the helix's grade not capped). Unit: `test_circular_column.py` 24, `test_rc_section.py` +5. API: the circular column's life cycle; the registry's list. The walkthrough designs one and saves its exports; the desktop smoke test adds it.
* Checks: ruff clean; every hand check passing; pytest exit 0 with 767 collected (the PostgreSQL-only test skipped on SQLite); client typecheck, lint, 97 tests and build; the walkthrough without errors, the circular column's screen, PDF, workbook and DXF looked at.
* CI: cf6b3ec (PLAT-012) green on the backend, the client, the walkthrough and both desktop installers.

### 0.11.0 in progress (15 December 2026): PLAT-012 a project's files

* Built (D57, note 30): the storage port `app/core/storage.py` with `LocalFolderStore` and `S3Store` (path-style, Signature Version 4 through the standard library), chosen by `CLP_STORAGE`; settings `CLP_STORAGE_DIR`, `CLP_S3_*`, `CLP_FILE_MAX_MB`. The `files` module: table `files` (migration 0011), upload as the request body with the limit checked while it is read, list, download checked against size and digest, rename and describe, delete. Permission `file:write` for engineers, administrators and owners; reading goes with the project (`project:read`), so a restricted project's files are its members'.
* The store follows the transaction through session events: contents written by a failed request are removed on rollback; those of a deleted file, or of every file of a deleted project, after the commit. The architecture test names files reading the projects model for this.
* Names cleaned (path, white space, control characters, direction overrides; Indian joiners kept); media type from the extension; downloads always attachments with `filename*`, nosniff, no-store. The client reads `filename*` for every download now.
* The project archive is format 4, with the files in base64, checked on import; versions 1 to 3 still import; `?files=false` leaves them out. The SQLite backup embeds the contents in `clp_backup_files`; `app/serve.py` writes them back to the store after the migrations and drops the table. The health answer names the store. A new error, `Unavailable` (503), for a store that fails or contents that do not match.
* Client: the Files card on the project page (add by choosing or dropping, each file its own request, refused files named before sending; download; edit; delete), `lib/files.ts`.
* Deployment: the image keeps files in `/data/files` (`CLP_STORAGE_DIR`), the compose file mounts a `files` volume and passes the S3 settings; both `.env.example` files list them. OPERATIONS.md: what holds the data, the object store and its permissions, the proxy's body limit, backing up the folder or bucket after `pg_dump`, restoring them. The desktop keeps them in `civillabpro-files` beside its database, with no launcher change.
* Tests: the signing reproduces three signatures made by botocore 1.45 (PUT with headers, GET under a prefix, DELETE on a local endpoint); unit 24 (keys, folder, S3 against a stand-in server in the test, the settings); API 11, the files routes in the restricted-project walk, the start-up restore in `test_serve.py`; client 7. The walkthrough adds a soil report and a drawing, renames one, downloads it byte for byte, finds both in the archive and the import's message, and the contents in the backup. The desktop smoke test adds a file, backs up, deletes it, restores and downloads it whole.
* Checks: backend 727 passed and 1 skipped (728 collected), client 97, the walkthrough without errors. Not run against a real bucket: the build session reaches no object store.
* CI: eb84ac3 (STR-028) green on the backend, the client and the walkthrough.

### 0.11.0 in progress (15 December 2026): STR-028 one design for several members

* Built (D56, interpretation 141, note 29): `structural/domain/groups.py` and three methods of `ElementSpec`. `input_schema()` adds **Number of members** and **Marks of the members** to every element after its mark; `defaults()` adds their defaults; `run(inputs)` validates them, then the engine's input, designs one member and applies the group.
* The result for a group: each bar's number in one member and its total number, lengths and masses for all; the quantities for all with one member's beside them (reinforcement from the schedule's mass); Members first among the key results, Steel and Concrete for the group each followed by one member's; a note on the sheet. The calculation, checks, data and drawing are one member's.
* Everywhere it shows: the property grid (from the schema), the workspace's schedule and quantities, the PDF and Word reports (one schedule table shared by both, `schedule_table`), the schedule workbook (columns Nos. per member, Members, Total nos., live formulas), the estimate (the picker, the link's label and a new item's description say "4 Nos"), the comparison of revisions, the browser print.
* A field with `quiet_default` reads as its default when left out and prints only away from it; a design saved before groups is one member, unchanged in print and in comparisons. The property grid's optional text field now goes empty as null, with its blank meaning as placeholder.
* No table, endpoint, screen or migration added.
* Tests: hand check `check_groups.py` (1316 values over every element and 2, 3, 7 and 40 members); unit 22, API 5, client 4.
* The walkthrough makes its strap footing a group of two (S1, S2) and waits for the schedule's Total nos. and the quantities for both; checked in Chromium too: a footing saved before groups opens as one member with no alert, marks that do not match are reported on the field, a group of four saves as R1.
* Checks: backend 691 passed and 1 skipped, client 90, the walkthrough without errors.

### 0.11.0 in progress (15 December 2026): a saved design opens with the defaults of inputs added since

* Found while building STR-028: a footing saved before 1.4.0 has no `pressure_for_design`, and the property grid reads a missing value of a required field as "Enter a value.". The design opened with that error and was not worked until the field was set.
* Fixed in the workspace: a saved design's inputs pass through `loadable` (`lib/revisions.ts`), as a revision's inputs already did when loaded. Any input added since takes today's default, which is what the server takes when it works the design again.
* Checked in Chromium: a footing saved through the API, then the key removed from its stored inputs. Before the fix: "Enter a value." and no calculation. After: no alert, and it is worked.
* CI on d2fde38: backend, client and walkthrough green.

### 0.11.0 in progress (15 December 2026): STR-035 the isolated footing's pressure under moments

* Built: isolated footing 1.4.0 (D55, interpretation 35 rewritten, note 28). The factored net pressure varies linearly under the moments, as under a rigid footing in full contact (`FactoredPressure`):
  * bending at each face is the trapezoid beyond it on the side of the larger pressure, over the whole width (Cl. 34.2.3.1): width x a^2 (q_f + 2 q_e)/6;
  * one-way shear: width x (a - d)(q_d + q_e)/2;
  * punching: the load outside the perimeter, q_0 (A - A_in), with the moments' eccentric shear as before.
* A new input, **Pressure for bending and shear**, keeps the old uniform maximum as a choice. Without moments both give the same footing, line for line.
* A new check, `sagging`: the lighter face must bend the same way. It fails only in rare cases (a 40 percent own-weight allowance and a column large beside the footing), by fractions of a kN m.
* Corrected: a punching perimeter reaching beyond the footing carries no load. 1.3.0 took a negative one, which no verdict depended on.
* Results: the worked example with 80 and 30 kN m goes from 550 to 500 mm; with 300 kN m, from 650 to 550 mm. Plans do not change.
* Hand check: the pressure from the flexure formula, integrated by Simpson's rule each way on both sides of every section, the larger taken; 3 new cases, 21 in all, 602 values. The case where the moments' shear share sets the depth moved to a 1000 kN load (at 900 kN, one-way shear also failed 50 mm thinner). Unit tests: 4 new, 2 updated. The index of cited clauses regenerated (Cl. 34.2.3.1 now cited by the footing). Checks: backend 663 passed and 1 skipped, client 86, the walkthrough without errors.
* CI on 2b40324: backend, client and walkthrough green.

### 0.11.0 in progress (15 December 2026): IDN-016 limits per address on sign-in

* Built (D54, note 27): `app/core/ratelimit.py`, a plain ASGI middleware innermost in the stack, with fixed windows per (limit, client address) in the process's memory.
  * Failed sign-ins and refused link checks or uses count together: 20 per 15 minutes.
  * Reset requests count each attempt (5); registrations count each attempt (10).
  * At the limit, the request is answered 429 before the endpoint runs: the envelope code `rate_limited`, "… Try again in N minutes.", and `Retry-After`.
  * Successful sign-ins and token refreshes are not counted. The lockout per account is unchanged.
  * Logged once on `clp.security`, without the address; counted as `clp_auth_rate_limited_total{limit}`.
  * Each limit is a setting (`CLP_AUTH_*`); `CLP_AUTH_RATE_LIMITS=false` turns them off.
* The desktop turns the limits off: its server answers 127.0.0.1 only.
* The image's trust in forwarded addresses moved from uvicorn's command line to `ENV FORWARDED_ALLOW_IPS=*`, set in the compose file by `CLP_FORWARDED_ALLOW_IPS`. With `*`, uvicorn 0.54 believes the first address in `X-Forwarded-For`, which a client writes unless the proxy replaces the header. OPERATIONS.md, "Sign-in limits", gives the two safe setups (a proxy that replaces the header with only it reaching the port, or a trust list) and an nginx block with a loose `limit_req` of its own.
* The client needed no change: the sign-in, forgotten-password and set-password pages show the server's message as they show any refusal.
* Tests: 3 unit, 5 API, 1 desktop assertion; `tests/conftest.py` clears the counts before each test; the metrics exposition test counts eight families. Checks: backend 659 passed and 1 skipped, client 86, desktop launcher 11; the walkthrough, limits on, without errors.
* Docs: note 27, OPERATIONS.md, ARCHITECTURE.md §7 (the brute-force row; rate limiting dropped from its open items), README, ROADMAP, BACKLOG, `backend/.env.example`.
* CI on e03ab10: every job green, the desktop installers on Ubuntu and Windows included.

### 0.11.0 in progress (15 December 2026): STR-027 two revisions side by side

* Built: a design's revisions compared with each other (note 26). The rules are pure, in `structural/domain/compare.py`: the inputs that differ (in the report's words, a field shown for one revision only reading "not used"), the results by label, every check matched by its identifier (changed as printed, to two decimals; worse where it fails or its utilisation rose), the quantities and the steel by diameter with their change. Each revision as worked then; nothing re-run.
* The report's input rows now come from the same module (`input_rows`), so the comparison and the report print an input alike; `fmt` moved there too, and the report imports it.
* API: `GET /designs/{id}/compare?a=&b=` and `compare.pdf`, under `design:read`; the same revision twice is refused (422), as the estimate's comparison refuses it. The PDF lists only the checks that differ, with the rest counted, and names who compared and when.
* Client: **Compare with** in an opened revision: what is on screen (the default, as before) or another revision, whose comparison comes from the server, with the PDF.
* Tests: 7 unit, 1 API (and the isolation test's two new paths), 1 client; the walkthrough compares B1's R0 with R1 and downloads the PDF.
* CI on 3e28036: backend, client and walkthrough green.

### 0.10.0 released (15 December 2026)

* Released: version 0.10.0, with punching with the moment's share carried by eccentric shear on the perimeter (STR-049): isolated footing 1.3.0, combined footing 1.4.0, trapezoidal footing 1.1.0. STR-009 and PLAT-022 dropped by the owner (D53).
* **Samples.** Regenerated by the running application from the walkthrough's database, each design's R0 through the revision exports, as at 0.9.0. Of the worked examples only TF1's numbers changed: the same size, its punching utilisation rising from 0.35 to 0.65 (the perimeter round column 1 is cut by the property line). F1 and CF1 changed only in the wording of the punching lines; the rest in engine versions and the job number.
* **Screenshots.** All 26 refreshed, each matched to its walkthrough shot by image comparison (every match exact against the 0.9.0 shots).
* **README.** The 0.10.0 summary, 0.9.0's folded into the opening paragraph, note 25 marked released, the engineering-use note reworded for D53. Roadmap: STR-049 done at 0.10.0. Note 25 marked released; the status table's "to compare with the code" now reads "not compared with a printed copy (D53)".
* **Validation.**
  * Backend 643 passed and 1 skipped; frontend 85; desktop launcher 11.
  * Every hand check passing (the counts are under Current status).
  * Walkthrough ERRORS 0.
  * The trapezoidal footing's Word sample opened in LibreOffice (10 pages, with the moments' share on the punching checks).
* **CI green on the release commit** (daa637c): backend (SQLite and PostgreSQL), frontend, walkthrough, and the desktop workflow on Ubuntu and Windows. The packaged app passed the smoke test on both: server 0.10.0, all nine designs with their 36 exports, then a backup restored with its one project and nine designs. The drop of STR-009 and PLAT-022 (d3dd705) is green too.

### 0.10.0 in progress (9 December 2026): STR-009 and PLAT-022 dropped

* The owner does not require the comparison with the printed code (STR-009) or the code-signing of the installers (PLAT-022). Both are marked dropped in the backlog (a new state) and recorded as D53.
* Wording that called them pending is changed: the code register's opening, the slab's Table 26 limitation and the slab rules' docstring, the README, the roadmap, the desktop README (which now says how to get past SmartScreen) and note 25. Release notes of earlier versions are left as they were written.
* Next steps renumbered: STR-009's step is removed.

### 0.10.0 in progress (9 December 2026): STR-049 for the combined and trapezoidal footings

* Built: combined footing 1.4.0 and trapezoidal footing 1.1.0. Each punching perimeter carries the share 1 - alpha of the moment about its own centroid (interpretation 133 rewritten, decision D52):
  * **The perimeter.** `punching_zones` builds each perimeter, closed, cut by an end or merged round two columns, as pieces for `app/engineering/punching.py`. It finds whether the perimeter parts the footing (from side to side, or end to end); one that does carries no moment, and the sheet says so.
  * **The moment** along is the columns' moments (with H D), plus their loads about the centroid, less the pressure within at its mean. Across, it is the columns' moments across.
  * **What changes.** A perimeter cut by an end carries its column's load as a moment even without column moments. A closed, centred perimeter without moments carries nothing, so the worked examples of the combined footing are unchanged. Of the 59 hand-check cases, 19 are unchanged and 1 is deeper: the trapezoid with Fe 250 and M20, 900 mm against 850. The trapezoid's own example keeps its depth, but its punching stresses roughly double, both perimeters being cut by an end.
  * **The sheet.** `punching_lines`, `punching_flags` and `punching_data` serve both footings. They show tau_V, the moment and its parts, gamma_v, J_c, tau_M per plane, and the summed check.
  * **The report renderer.** A formula line that wraps gets the wider leading, so a power on its second line no longer runs into a subscript on its first. Lines that fit on one line are unchanged.
  * The clause index is regenerated. The trapezoid's docstring now quotes its example's plan as it is (4925 x 3300/1500 x 1050).
* Validation:
  * **Hand checks.** A shared `tests/handcheck/punching_by_hand.py` finds each perimeter another way: the rectangles' sides less what lies within another, J_c from its definition by Simpson's rule, and the area within by inclusion and exclusion. It compares the moment's parts, each plane's share and the total.
    * Combined footing: 102 results and 3974 values of 39 cases agree. Three cases are new: one where the share sets the depth at a property line (850 mm against 750), a merged perimeter with moments both ways, and perimeters from side to side. 5 faulty engines are caught, 2 of them new.
    * Trapezoidal footing: 179 results and 3436 values of 21 cases agree. 5 faulty engines are caught, 1 of them new.
    * One older comparison was tightened: the shear at a face on the footing's end is now taken 1e-12 m beside it, where the 1e-9 m offset had lost the zero on a heavy pressure.
  * **Unit tests.** 5 new: 4 for the combined footing, 1 for the trapezoid.
  * **Report.** The PDF was read for the property-line case with a moment across.
* Records: interpretation 133 rewritten; the combined and trapezoidal clause tables and cross-check lists; module note 25 rewritten; notes 12 and 13 point to it; BACKLOG (STR-049 done); README (engines 1.4.0 and 1.1.0).
* **Correction.** The report on STR-049 and next step 1 said no item was marked ready, as the 0.9.0 report had. Eight are (listed in next step 1). Read BACKLOG.md's State column before saying what is ready.
* CI green on both STR-049 commits (d9163a9, the isolated footing; 8f76cc1, these two): backend on SQLite and PostgreSQL with the hand checks, frontend, and the browser walkthrough.

### 0.10.0 in progress (9 December 2026): STR-049 punching with a column's moment, isolated footing

* Built:
  * **`app/engineering/punching.py`** (pure). A critical section as pieces parallel to the axes, with its b_0, centroid, extent and J_c summed piece by piece. Also alpha of Cl. 31.3.3, each moment's share carried by shear (Cl. 31.6.2.2), and the greatest stress. It is written for any outline, so the combined footing's cut and merged perimeters can use it next.
  * **Isolated footing 1.3.0.** Punching adds the share 1 - alpha of each factored column moment, at the perimeter's corner, whenever the perimeter lies within the footing. The depth search counts it, so a footing with moments may come out deeper. A footing without moments is unchanged.
  * **The sheet.** It shows the load's stress, gamma_v, J_c and each moment's stress, and the check sums them. An info line says the share is added, or that the perimeter reaches the edge.
  * The clause index is regenerated (Cl. 31.3.3 and 31.6.2.2 under the footing).
* **Interpretation 133** is rewritten as the STR-049 rule: the flat slab clauses read for a footing's perimeter, ACI's J_c, the two planes added at a corner, the flexure share left to the bending at the face, and nothing added beyond the footing. It is on the footing's cross-check list.
* Module note 25 (new), code register, BACKLOG (STR-049 in progress), README (engine 1.3.0, note 25).
* **Correction.** The 0.9.0 report and next step 1 said no item was marked ready. STR-049 was: it is the item now in progress.
* Validation:
  * **Kernel.** 8 tests: the textbook J_c of a rectangle and of an edge section, alpha, both moments, the side loaded.
  * **Hand check.** The shares are computed independently from the closed-form J_c. 30 results and 465 values of 18 cases agree. Two cases are new: one where the share sets the depth (600 mm against 550 on the load alone), and one whose perimeter reaches beyond the footing.
  * **Unit tests.** 3 more footing tests.
  * **Report.** The example's PDF was read: the steps' substitutions, once garbled, now read in order.

### 0.9.0 released (9 December 2026)

* Released: version 0.9.0. Its contents:
  * **Structural.** The trapezoidal footing (STR-047). The continuous beam's spans with their own sections (STR-048), and the coefficient method on the per-span pipeline (STR-043, 2.0.0). Moments across combined footings, with horizontal shears (STR-046).
  * **Client and reports.** The project settings page, the revision history panel and printing from the browser (UI-010 to UI-012). ESLint and the walkthrough in CI (UI-013, UI-014). Word reports and the letterhead (PLAT-016, PLAT-017).
  * **Platform.** Request logs and metrics (PLAT-019). Per-project membership, the session cookie, and invitations and password resets (IDN-010, IDN-012, IDN-014).
  * **Standards library.** STD-004, STD-006 and STD-007.
* **Samples.** Regenerated by the running application, from the walkthrough's database. Each design's R0 is taken through the revision exports, because the walkthrough revises B1 to R1.
  * The README's samples table has a Word column, and the trapezoidal footing TF1's row.
  * The estimate, measurement book, bill and comparative statement come from the walkthrough's downloads. The illustrative schedule is unchanged.
* **Screenshots.** Refreshed, each matched to its walkthrough shot by image comparison. The trapezoidal footing (plan, and section with the schedule) and the revision history panel are added.
* **README.** The 0.9.0 summary. The module table's engine versions had fallen behind and are corrected:
  * continuous beam 2.0.0, not 1.7.0;
  * isolated footing 1.2.0, not 1.1.0;
  * combined footing 1.3.0, not 1.1.0;
  * strap footing 1.1.0, not 1.0.0.
  * The documents table gains notes 10 to 24, and what works today covers the release.
  * Convention from now on: a change of engine version also updates the README's module table.
* **Other documents.** Roadmap (0.9.0 items done at 0.9.0; the continuous beam's two steps in phase 1), notes 09 to 24 marked released, this file.
* **Validation.**
  * Backend 627 passed and 1 skipped; frontend 85; desktop launcher 11.
  * Every hand check passing (the counts are under Current status).
  * Walkthrough ERRORS 0.
  * A Word sample opened in LibreOffice (the trapezoidal footing's, 9 pages, with the letterhead).
* **CI green on the release commit** (ee4e96f): backend (SQLite and PostgreSQL), frontend, walkthrough, and the desktop workflow on Ubuntu and Windows.
  * **Desktop smoke test.** The packaged app passed on both: server 0.9.0, all nine designs (the trapezoidal footing and the elastic continuous beam among them) with their 36 exports (the Word reports among them). A backup was then restored with its one project and nine designs.
  * The NSIS installer and the AppImage are kept as build artifacts for 14 days.
  * STD-007's commit (b98af8d) is green too.
  * **Notice.** GitHub warns that actions on Node.js 20 (`actions/checkout@v4`, `setup-node@v4`, `setup-python@v5`, `upload-artifact@v4`) are deprecated and now forced onto Node.js 24. Nothing fails yet. Move the workflows to the actions' next major versions when they are published.

### 0.9.0 in progress (7 December 2026): STD-007 reminders of status checks over a year old

* Built:
  * **When a check is due.** A standard whose status the register relies on, current or under revision, is due a year after its **Status checked on**, or at once when no date is recorded. A check on 29 February runs to 28 February. Not checked, superseded and withdrawn standards are never due. Pure: `catalogue.status_check_due`. D51.
  * **Worked out as read.** `StandardOut.check_due`, on the server's calendar day; no migration, nothing stored.
  * **The register** names the standards due, with when each was last checked, and colours their Checked cells.
  * **The standard's page** warns, with **Record a check today** for `standards:manage`, and its Status checked on adds "(over a year ago)".
  * **The built-in register** now carries the date of IS 456's confirmed status (16 November 2026), so a fresh load is not due until 17 November 2027.
* **Earlier registers.** A register loaded before 0.9.0 holds IS 456 undated, so it shows as due until the organisation records a check. That is intended: no check was recorded. The 0.9.0 release notes should say so.
* **Layout.** The register's table ran a few pixels past its card at 1440 px, clipping the Checked column: the title column's least width is now 200 px (was 240). The page's button no longer wraps.
* Module note 09 (status checks, code, validation; STD-007 off "Not yet"), BACKLOG.
* Validation:
  * **Tests.** 10 domain cases and 1 API test (on SQLite and PostgreSQL 16); 2 client tests (`src/lib/statusCheck.test.ts`, 85 client tests in all). Ruff, type-check, lint and build clean.
  * **Browser.** On a fresh server, with IS 456's check backdated to 1 October 2025: the reminder and the due date on the register; the page's warning; Record a check today set 7 December 2026 and cleared it; 0 console errors.
  * **Walkthrough.** ERRORS 0.
  * **CI.** Green on 0263642 (the palette test's lint fix) and a123e1f (STD-006): backend, frontend and walkthrough.

### 0.9.0 in progress (7 December 2026): STD-006 amendments in the register's import and export

* Built:
  * **A file of their own.** Amendments travel one row each: standard, amendment, date, changes, clauses. A standard has any number of them, so they cannot share the register's one row per standard.
  * **Import.** The register's Import reads this file too, marked by a header naming a standard and an amendment. It adds amendments to standards the register holds, or updates the ones listed; an empty cell keeps what is there. Amendments stay in the order of their numbers.
  * **What it accepts.** Numbers written 6, No. 6, Amd 6 or Amendment No. 6; clauses separated by ";" or ",". Rows it cannot read are reported with the reason.
  * **Export.** **Amendments CSV** on the register (`GET /standards/amendments/export.csv`), which reads back.
  * The parsing of the two cells is pure (`domain/citation.py`: `amendment_no`, `clause_list`).
* Module note 09 (the file's form, the API, validation), BACKLOG.
* Validation:
  * **Tests.** 16 domain tests (the two cells) and 1 API test. The API test covers: the export reading back; added, updated, each skip reason; an empty cell kept; nothing read refused; the viewer refused; another organisation untouched; the clause index showing an imported amendment.
  * **Walkthrough.** It downloads the amendments after loading the built-in register (ERRORS 0).
* **Found on the way.** A MUI Tooltip without `describeChild` replaces its button's accessible name with the tooltip's text. Screen readers and the walkthrough then could not find the button by its label. A tooltip on a labelled button takes `describeChild`, as the register's buttons now do.

### 0.9.0 in progress (7 December 2026): STD-004 the standards library in Ctrl K search

* Built:
  * **The palette** asks the library's search (`GET /standards/search`) beside the projects and designs, for roles with `standards:read`.
  * **The list.** Up to six lines under Standards library, in the library's order: a clause written out first, each standard or clause once, labelled where it was found. A line opens the clause or the standard.
  * **Show all.** "Show all N results in the standards library" opens the register with the search. The register now follows its `?q=` while open.
  * No backend change: the endpoint existed.
* **Palette rows.** A long title no longer squeezes the subtitle to a few letters: the subtitle keeps its width, up to 45 %.
* Module note 09 (Ctrl K, code, validation; STD-004 off "Not yet").
* Validation:
  * **Client.** 4 tests (`src/shell/palette.test.tsx`); 83 in all; type-check, lint, build.
  * **Walkthrough.** After writing the entry on Cl. 26.5.1.1, it finds that entry with Ctrl K and opens the clause from the palette (ERRORS 0). The palette step's placeholder match was updated.
  * **CI.** The frontend job failed on 3c405ac: two literal spaces in a test's regular expression broke the lint rule `no-regex-spaces`. The local lint had printed the error, but its output was cut to the last line, so the failure went unseen. Fixed in 0263642. Since then each check's exit code is read before a commit.

### 0.9.0 in progress (7 December 2026): IDN-014 invitations and password reset

* Built (D50):
  * **Invite.** An administrator invites a person by name, email and role. The account has no password until the invitation's link sets one (7 days). The person shows as Invited until they join.
  * **Send a link.** From the person's row: the invitation again, or a reset link (60 minutes). A newer link ends the older. Only an owner sends an owner a link or invites an owner.
  * **Forgot your password?** It mails a reset link. The answer is the same whether or not the account exists, and the mail goes after it. One mail in 2 minutes per account.
  * **Set-password page.** It says what the link is for, takes the password twice and signs in with the session cookie. Using a link ends every link and every session of the user, and clears a lockout.
  * **No mail server, or a failed mail.** The administrator gets the link with the reason, a Copy button and its expiry. The sign-in page then says to ask an administrator.
  * **Mail port.** `app/core/mail.py` with an SMTP adapter on the standard library, configured by `CLP_SMTP_*` and `CLP_PUBLIC_URL`. `GET /auth/options` tells the sign-in page what is on; it hides sign-up when self-registration is off.
  * **Database.** Migration 0010: `password_links` (digest, purpose, expiry, use, sender).
* **Found on the way.** Signing out cleared the session but not the client's query cache. The next person to sign in on the same tab within five minutes could be shown the previous profile until it was fetched again; the server always answered for the new token. Now any end of a session drops the cache (`forgetOnSignOut`), which the set-password page also needs when someone else is signed in.
* Module note `docs/modules/24-invitations.md`; DATABASE_SCHEMA (`password_links`, `users.password_hash` empty while invited), ARCHITECTURE (security), OPERATIONS (mail), both env examples and the compose file.
* Validation:
  * **API.** 11 tests (`tests/api/test_invitations.py`), with mail captured through the port. Plus 4 unit tests of the SMTP adapter against a stand-in `smtplib`, and the migration test (models and migrations agree).
  * **Backend.** ruff; 599 passed and 1 skipped (the PostgreSQL-only one). On PostgreSQL 16: upgrade, `alembic check`, downgrade to 0009 and up again, and the identity and migration tests (32 passed).
  * **Client.** 10 tests (`src/pages/passwordLinks.test.tsx`); 79 in all; type-check, lint with no warnings, build.
  * **Walkthrough.** The forgotten-password page without mail. The reviewer is now invited: the owner copies the link from the hand-over dialog and the reviewer joins from it in a separate browser context, with the token gone from the address bar (ERRORS 0).
  * **CI.** Green on all three jobs (033ca81).

### 0.9.0 in progress (7 December 2026): IDN-012 the refresh token in an httpOnly cookie

* Built (D49):
  * **Cookie mode.** With `X-CLP-Session: cookie`, register, login and refresh set `clp_refresh` and return `refresh_token: null`. The cookie is httpOnly and SameSite=Strict, for `/api/v1/auth` only, 14 days, and Secure over HTTPS.
  * **Reading it.** Refresh and logout read the cookie only with the header; sign out removes it.
  * **Body mode.** Without the header, everything is as before, for scripts and the API documentation page.
  * **Client.** It asks for cookie mode on every auth call and keeps only a hint (`clp.session`), so a first visit makes no failing refresh.
  * **Upgrade.** A token left in local storage by 0.8.0 is sent once and comes back as the cookie, so the upgrade signs no one out.
  * **Desktop.** It uses the cookie too: it is same-origin, and its default Electron session keeps cookies on disk, across a change of port.
* Module note `docs/modules/23-session-cookie.md`; ARCHITECTURE (sessions); ROADMAP.
* Validation:
  * **API.** 6 tests (`tests/api/test_session_cookie.py`): attributes, rotation and reuse, the header required, sign out, the legacy token moved, Secure over HTTPS and a foreign preflight refused. The body-mode tests pass unchanged.
  * **Client.** 5 tests (`src/api/session.test.ts`).
  * **Walkthrough.** It checks the context's cookie (httpOnly, Strict, `/api/v1/auth`) and that the page's script sees no token, then reloads into the session (ERRORS 0). CI green on all three jobs (3d46fd9).
  * **Full checks.** ruff; the backend suite, 584 passed with the PostgreSQL-only one skipped; the frontend's type-check, lint (no warnings), 69 tests and build.

### 0.9.0 in progress (7 December 2026): IDN-010 projects restricted to their members

* Built (D48):
  * **Opt-in.** A project is open to its organisation unless restricted; nothing changes for an installation that never restricts one.
  * **Who opens a restricted project.** Its members, each with their organisation role, and the owners and administrators, who open every project and alone change access (new permission `project:access`).
  * **Everyone else** gets "not found" on every route that reaches the project or anything in it. The project is left out of the projects and estimates lists, the dashboard, search, a clause's citing designs and the audit trail.
  * **Audit.** Entries about a project's work now record the project (`audit_log.project_id`). A change of access is entered with who was added and removed.
  * **API.** `GET`/`PUT /projects/{id}/access`. The project carries `restricted`.
  * **Client.** An Access card on the project settings page (everyone or members only, members ticked from the organisation's users, the managers listed). A lock in the projects list and "Members only" in the project's header.
  * **Database.** Migration 0009: `projects.restricted`, `project_members`, `audit_log.project_id`, the last filled in for earlier entries.
  * **Transfer.** An imported project arrives open; the members do not travel.
* How: `projects/access.py` is the one place that decides. The services that read a project's records take the viewer instead of the organisation (`get_project`, `get_design`, `get_estimate`, the measurement book's and bills' lookups, every list).
* **Found on the way, and serious.** The first migration gave the new column the default `sa.false()`. On SQLite that makes Alembic rebuild `projects`, and with foreign keys on, dropping the old table deleted every design, revision, estimate, measurement and bill by cascade. The migration test caught it. Fixed with a constant default. `alembic/env.py` now turns foreign keys off on SQLite while migrating and refuses to commit a migration that leaves a dangling reference. A regression test rebuilds `projects` under a design; it fails with the guard taken out. See the environment note.
* Module note `docs/modules/22-project-access.md`; DATABASE_SCHEMA (the two columns, the new table; the planned `project_members.role` dropped), ARCHITECTURE (security), OPERATIONS (import).
* Validation:
  * **API.** 7 new tests (`tests/api/test_project_access.py`). One walks every project-scoped route of the OpenAPI document as three non-members and asserts the answer is exactly that for random ids. It fails when the check is taken out of `get_design` or of the bill lookup, which was tried. Plus 2 migration tests and the role test.
  * **Backend.** 578 passed and 1 skipped. On PostgreSQL 16: upgrade, `alembic check`, downgrade, and the 107 API tests.
  * **Client.** 64 tests (6 new), type-check, lint with no warnings, build.
  * **Walkthrough.** The owner restricts the project, the reviewer's list goes empty, and the owner opens it again (ERRORS 0, here and in CI).
  * **CI.** All three jobs green on 0198cb1.

### 0.9.0 in progress (7 December 2026): PLAT-019 request logging, metrics and error references

* Built (D47):
  * **Request id** on every answer (`X-Request-ID`, exposed through CORS); a well-formed id from a proxy is kept, anything else replaced.
  * **Access log** (`clp.access`): method, route template, path, status, time, and the user's and organisation's ids. Health checks and scrapes are written only when they fail. Nothing personal is written, and uvicorn's own access log is off.
  * **Format:** JSON lines in production (the container), text otherwise (the desktop asks for it); uvicorn's lines go through the same handler. Set with `CLP_LOG_FORMAT` and `CLP_LOG_LEVEL`.
  * **Unexpected errors:** logged with the traceback under the request id (`clp.error`). The user gets `internal_error` with "Quote reference <id>", never the exception's text.
  * **Metrics:** `GET /api/v1/metrics` in Prometheus text, off unless `CLP_METRICS_TOKEN` (32+ characters) is set. Requests by route template and status, a duration histogram, in progress, unexpected and client errors, build and start time. No route is one `unmatched` label.
  * **Client:** an error boundary per screen (and one round the app) shows what failed with Try again and Reload. A signed-in user's errors go to `POST /api/v1/client-errors` (`clp.client`), each once and at most ten per page load; the server's own error answers are left out.
  * **Desktop:** text log; `server.log` over 5 MB becomes `server.log.1` at the next start.
  * **New modules:** `app/core/logs.py`, `telemetry.py`, `metrics.py`, `app/modules/system/router.py` (the health check moved there).
* Found on the way:
  * FastAPI 0.163 no longer copies an included router's routes into the application. A matched route knows its path only below its router's prefix, so the template is completed from the request path.
  * `alembic/env.py` read `alembic.ini` with `disable_existing_loggers` left on, which silently switched off the application's loggers whenever a migration ran in the same process. It now keeps them.
* Module note `docs/modules/21-request-logging-metrics.md`; OPERATIONS.md has a section on logs, references and metrics, with a scrape job.
* Validation:
  * backend 569 passed, 1 skipped (24 new: 13 API, 11 unit; the server-process test reads its JSON log);
  * frontend 58 (8 new); desktop launcher 11 (1 new; the real server's text log checked);
  * the browser walkthrough ERRORS 0, with a request id checked and any client error report failing the run; the API's log of the run read as text.

### 0.9.0 in progress (7 December 2026): PLAT-017 the organisation's letterhead on reports

* Built: the organisation's address, contact line and logo, kept on an Organisation page by the owner (D46).
  * **Reports:** every PDF (calculations, estimates, measurement books, bills, comparative statements) and the Word report have the logo in a 34 mm panel at the left of the title block, and the address and contact on a line above the footer, on every page.
  * **Schedules:** the Excel schedule and estimate have the name, address and contact at their top right, with no picture.
  * **Browser print:** the calculation printed from the browser shows the same panel and line.
  * **Logo:** checked and redrawn as a PNG on upload (`identity/logo.py`). PNG or JPEG up to 2 MB; scaled to 1200 pixels at most; a photograph turned upright; over 40 million pixels refused before decoding.
  * **API:** `GET`/`PATCH /organization`, `GET`/`PUT`/`DELETE /organization/logo` (an ETag of its digest). The profile from `/auth/me` carries the letterhead.
  * **Database:** migration 0008 adds `address`, `contact`, `logo` (deferred) and `logo_digest` to `organizations`.
  * **Client:** the Organisation page (details, logo, a preview of the title block, the record) in the sidebar and Ctrl K. The kinds of organisation are one list (`lib/organisation.ts`) for it and the sign-up form. A `clp-paper` class shows a piece of the printed page on screen in the light palette whatever the theme.
* Module note `docs/modules/20-letterhead.md`.
* Validation:
  * 14 unit tests (`tests/unit/test_letterhead.py`) and 3 API tests (`tests/api/test_organization.py`); 4 new client tests.
  * The browser walkthrough fills in the letterhead and uploads a logo the browser draws. The report and the browser print carry it (ERRORS 0).
  * The beam's PDF and Word reports with a logo and an address read in LibreOffice; the browser print read too.
  * The 0007 migration test now writes its organisation as the table was at 0006, since 0008 added columns.
  * **Full checks.** ruff; the backend suite, 545 passed with the PostgreSQL-only one skipped; the frontend's type-check, lint (no warnings), 50 tests and build.

### 0.9.0 in progress (7 December 2026): PLAT-016 the calculation report in Word

* Built: `report.docx` for every element and every revision, beside the PDF (D45).
  * **Content:** the PDF's, in its order, from the same generic result:
    * the title block, in the page header of every page;
    * the inputs in their groups, the notes, and the calculation with its clauses, checks and verdicts;
    * the bar schedule and the quantities;
    * the charts and the drawings.
  * **Formatting:** Arial throughout; subscripts and superscripts as Word formatting; page numbers as fields; header rows that repeat and rows that never split.
  * **Pictures:** `exports/raster.py` draws the drawings and charts with Pillow at 200 dpi, to the PDF's geometry. Reportlab's own raster renderer has no build for Python 3.13.
  * **Client:** a Report Word button in the ribbon and a Word button on each row of the revision panel.
  * **Desktop:** python-docx's templates are in the server bundle; the smoke test downloads the Word report and covers the trapezoidal footing.
  * **Found by CI:** the Linux packaged smoke test failed on the Word report. python-docx reads `docx/parts/../templates`, and in the bundle `docx/parts` was not a folder. A marker file now makes it one (`desktop/scripts/docx-parts.txt`).
* New dependencies: python-docx; Pillow, now direct (reportlab already needed it).
* Module note `docs/modules/19-word-report.md`.
* Validation:
  * 12 unit tests (`tests/unit/test_reports.py`) over every element, the markup, stopped and failing designs, and the pictures; the API, role and revision tests cover both new paths.
  * The beam, column and continuous beam reports read page by page in LibreOffice.
  * The desktop server bundle built here, with the templates in it. The smoke test, run here from the checkout, recognised the Word report of all nine designs.
  * The browser walkthrough downloads the Word report from the ribbon and from the revision panel (ERRORS 0).
  * **Full checks.** ruff; the backend suite, 528 passed with the PostgreSQL-only one skipped; the frontend's type-check, lint (no warnings), 46 tests and build.

### 0.9.0 in progress (7 December 2026): UI-014 the browser walkthrough in CI

* Built: the CI job `walkthrough`.
  * **Setup:** it builds the client, serves it from the API in one process on a fresh SQLite database, and runs `e2e/walkthrough.js` in Chromium.
  * **Playwright:** pinned to 1.63.0 in `e2e/package.json`.
  * **Fails on:** any failed step or browser console error.
  * **Artifact:** the run's screenshots, downloads and logs.
  * **On a failure:** the script now prints the console errors it had seen and saves every open page as `FAILED-<n>.png`.
* Module note `docs/modules/18-walkthrough-in-ci.md`.
* ARCHITECTURE's test table gains the lint row; CI now runs every level there.
* Validation: the walkthrough run here against the built client served by the API, as the job runs it (ERRORS 0, 84 s), and against Vite (ERRORS 0); its failure path checked against a closed port.

### 0.9.0 in progress (7 December 2026): UI-013 ESLint with the React hooks rules

* Built: `npm run lint` in the client, run by CI between the type-check and the tests.
  * **Rules:** the hooks plugin's recommended set with the compiler's checks, plus the JavaScript and typescript-eslint recommended sets.
  * **Strictness:** no warnings are allowed, and a stale disable comment is an error.
  * **Where it lives:** in its own package, `frontend/lint/`, because typescript-eslint needs TypeScript 6's API and the client compiles with TypeScript 7 (D44).
* The first run found 28 problems, all fixed and none switched off:
  * seven hooks in the dock panels, which are now named components;
  * nineteen states set from effects. Dialog contents now mount with their dialog, defaults are derived, and the new `useOnChange` resets state while rendering;
  * the settings form's `watch()`, now `useWatch`;
  * an unstable effect dependency.
* Module note `docs/modules/17-lint.md`.
* Validation:
  * 4 new client tests (`src/shell/state.test.tsx`).
  * The lint fails on a probe with a conditional hook, a state set from an effect and a missing dependency.
  * The browser walkthrough runs every refactored screen.
  * **Full checks.** ruff; the backend suite, 516 passed with the PostgreSQL-only one skipped; the frontend's type-check, lint (no warnings), 46 tests and build; the browser walkthrough (ERRORS 0).

### 0.9.0 in progress (7 December 2026): UI-012 printing a calculation from the browser

* Built: **Print** on the design ribbon (Issue group) and Ctrl P print the calculation as a document of its own.
  * **Contents:** the title block, the basis and verdict, the summary, the inputs, the calculation sheet, the checks, the schedule, the quantities, the drawings and the charts. They print on A4 in the light palette whatever the theme.
  * **Which calculation:** a saved, unchanged revision prints as stored. Anything else is a trial: it says so, prints "Not saved" as the revision, and while its results do not match its inputs prints a notice instead.
  * **How:** the print version is rendered on `beforeprint` (synchronously) as a portal on `<body>` and removed on `afterprint`; the print stylesheet shows only it.
  * **Desktop:** Ctrl P is handled in the workspace, so the desktop app prints the same way.
  * **New pieces:** `StaticDrawing` (the canvas without zoom and pan) and a fixed-width `ChartView` serve the print.
* Module note `docs/modules/16-print-view.md`.
* Validation:
  * 4 client tests.
  * The walkthrough prints beam B1's R1 to PDF under print media and checks the print version leaves the page.
  * Read by eye: a saved beam, a trial, an invalid trial and a column from the dark theme. That found black margins in the dark theme and an orphaned section heading, both fixed.
  * **Full checks.** ruff; the backend suite, 516 passed with the PostgreSQL-only one skipped; the frontend's type-check, 42 tests and build; the browser walkthrough (ERRORS 0).

### 0.9.0 in progress (7 December 2026): UI-011 design revision history

* Built: the **Revisions** panel in the design workspace, a tab beside Properties.
  * It lists every revision with its saver, checker and dates.
  * It reissues any revision's report, schedule and drawing as worked then.
  * It compares an opened revision's inputs and results with the screen, in the property grid's words.
  * It loads a superseded revision's inputs into the editor to save as the next revision.
  * Layouts saved before it gain the panel beside the property grid.
* Server:
  * `GET /designs/{id}/history`, `GET /designs/{id}/revisions/{rev}` and that revision's `report.pdf`, `bbs.xlsx` and `drawing.dxf`.
  * A superseded revision's title block names its own designer, checker and date. Its PDF footer and schedule header say it was superseded.
  * When a revision was saved is derived: when the one before it was superseded. Archiving and saving now share one timestamp.
* **Migration 0007:** a superseded revision keeps its checker. Earlier revisions take theirs from the audit log's approvals; where there is none the record says "not recorded".
* Project archives are format 3 (versions 1 and 2 still import). OPERATIONS.md and DATABASE_SCHEMA.md are updated. Module note `docs/modules/15-design-revision-history.md`.
* Validation:
  * API tests: the history, revisions, documents, tenant isolation on every new path, and the archive.
  * A migration test of the backfill.
  * 8 client tests.
  * The walkthrough revises beam B1, compares, downloads R0's report, loads R0's inputs and reverts.
  * Read by eye: the panel's screenshot and R0's report header and footer. The REV cell had clipped "R0 (draft), superseded by R1", so the superseded note moved to the footer.
  * **Full checks.** ruff; the backend suite, 516 passed with the PostgreSQL-only one skipped; the frontend's type-check, 38 tests and build; the browser walkthrough (ERRORS 0).

### 0.9.0 in progress (7 December 2026): UI-010 project settings

* Built: the project settings page (`/projects/{id}/settings`, from **Project settings** on the project page). It edits every detail, the job number and the dates and description among them, and sends only the fields that changed. The server's refusals show against their fields, and the form is read only without `project:write`. Its record card gives the dates and counts. Deleting a project moved here from the project page's header and says what goes with it. The project page shows the period and description under its header.
* The update endpoint:
  * The job number can be changed; it is unique in the organisation regardless of case.
  * A null for the job number, name, type or status is refused (it used to reach the database); a null for the other texts clears them.
  * The end date is checked against the stored start.
  * A save that changes nothing writes no audit entry; a change records each field as old -> new.
* Tidied: the project type, status and state lists moved to `src/lib/projects.ts`. The create dialog's hint that the state selects the schedule of rates was dropped: nothing does that.
* Module note `docs/modules/14-project-settings.md`.
* Validation:
  * API tests: the edit, conflicts and refusals, and the audit. A deletion is shown to remove the project's estimates, revisions, measurements and bills.
  * 6 client tests.
  * The walkthrough edits the settings and finds them on the project page.
  * Screenshots read: after a save, prefilled after a reload.
  * **Full checks.** ruff; the backend suite, 514 passed with the PostgreSQL-only one skipped; the frontend's type-check, 30 tests and build; the browser walkthrough (ERRORS 0).

### 0.9.0 in progress (7 December 2026): STR-047 trapezoidal combined footing

* Built: trapezoidal footing 1.0.0, a new element (`trapezoidal_footing`, "RCC trapezoidal footing"): a domain module, its detailing and a registry entry, with nothing new outside the domain.
  * **Plan** (interpretations 134, 135). The left end at the property line, the right end on column 2's outer face unless a length is entered, and widths whose centroid is on the resultant, B_1 = (2A/L)(2 - 3 x_R/L) and B_2 = (2A/L)(3 x_R/L - 1). The wider end is rounded up in 50 mm steps, the narrower in proportion, and the least passing the pressure with each column 50 mm inside each side is taken.
  * **Refused:** loads a centred rectangle would carry past column 2 (use the combined footing); a resultant outside the middle third (use the strap footing); one width only.
  * **Statics.** The combined footing's, with the line load q_u B(x) quadratic. Its `up_force` and `up_moment` became hooks, and its `punching_zones` takes the width as a function. Its results are unchanged: the hand check agrees on the same 86 and 2905 values.
  * **Along** (interpretations 136, 137).
    * Sagging is designed at the faces. A nib shorter than the cover is checked as plain concrete (Cl. 6.2.2).
    * Hogging is designed at every section between the columns over its own width, by a scan refined by golden sections. The greatest hogging over the least width, on the safe side, crowded steep tapers for nothing.
    * The fanned bars count A_s cos phi along the axis, at the least steel of the widest section. They are at most s_max apart at the wide end and clear by Cl. 26.3.2(a) at the narrow end.
  * **Across** (interpretation 138).
    * Each column's load is spread over its band's trapezoid, and the moment taken for the band's widest strip.
    * Each bar is developed at its own strip's stress, ending c/cos phi inside the side; the first or the last bar governs. Taking every bar at the band's narrowest section stopped steep tapers whose bars there carry almost nothing.
  * **Shear, punching, bearing** (interpretation 139): punching cut by the ends and the sloping sides, and merged.
  * **Widening and stops.** Where no depth designs, the plan widens in 50 mm steps up to 3000 mm, and the sheet says why: the bars across, the bars along at the narrow end, or both. Beyond that it stops with every reason seen. An entered depth is reported as needing compression steel only where that is why it fails.
  * **Outputs** (interpretation 140): the schedule of varying sets at their mean, the take-off, and a drawing of the plan, a section along and a section across.
  * **Records.** Interpretations 134 to 140 with their cross-check entries. Module note `docs/modules/13-trapezoidal-footing.md`. The client's planned list and the walkthrough include the footing.
* Validation:
  * **Hand check** (`check_trapezoidal_footing.py`), by its own routes:
    * the plan as a rectangle and a triangle;
    * point loads and Simpson's rule;
    * steel by bisection;
    * a 10 mm then 0.05 mm scan for the top steel;
    * every band bar by brute force;
    * punching by cases.

    It agrees on 149 results of the worked example and 2941 values over 21 cases, 46 schedule and earthwork values, 3 stop states and 5 refusals. A trapezoid of equal ends agrees with the combined footing on 59 values. Four faulty engines are caught every run: the mean width along, bands at their narrowest, fanned bars at their whole area, and the top at the greatest hogging only. The default is worked by hand in the file (4925 x 3300/1500, q_max = 195.65 kN/m2).
  * **Unit tests.** 14 new, including a sweep of 48 combinations. The API test covers the list, the schema, a design, two 422 refusals and the life cycle with the PDF, workbook and DXF. `cited.py` is regenerated.
  * **Drawings.** Rendered and read for the default, a steep taper and a footing wider at column 2.
  * **Full checks.** ruff; the backend suite, 513 tests on SQLite with the PostgreSQL-only one skipped; every hand check; the frontend's type-check, 24 tests and build. The browser walkthrough designs the footing (28 of 28 checks) and downloads its report, schedule and drawing (ERRORS 0).

### 0.9.0 in progress (6 December 2026): STR-046 moments across a combined footing and horizontal shears

* Built: combined footing 1.3.0.
  * **Inputs.** Each column takes a moment across, horizontal shears along and across at the top of the footing, and its dead load (both or neither, required with shears); the soil takes a coefficient of friction (0.5 by default).
  * **The shears' moment.** A shear's moment about the underside, H D, joins the moments along in the pressure and the statics, and the moments across about the long axis.
  * **Soil and width.** The service pressure is checked at the corners. The width is the least at the depth the design takes: since the depth follows the width, it is found again at each depth taken, and the narrowest that passes at its own depth is kept.
  * **Bands.** Each band carries its column's factored load and moment across as a pressure across the width: linear, or a triangle beyond B/6, the soil taking no tension. The face moment, the shear at d and the development are taken on the heavier side. A band that cannot bear widens an automatic width and stops an entered one.
  * **Stability.** New section 7: sliding (Cl. 20.2), friction on 0.9 times the dead loads and the footing's concrete against 1.4 times the shears; overturning (Cl. 20.1), 0.9 times the dead loads' restoring moment against 1.4 times the moments, all taken as imposed. Both are made only where the dead loads are given; without them, a design with moments says that overturning is not checked.
  * **Punching** is unchanged, and the sheet says the moment carried by eccentric shear is not added (STR-049, new).
  * **Records.** Interpretations 127 to 133; Cl. 20.1, 20.2 and the flat slab clauses go on the cross-check list. Module note `docs/modules/12-combined-footing-moments-across.md`.
* **Unchanged without the new inputs.** The hand check's 26 designs of 1.2.0 compared field by field (data, bars, schedule, quantities, key results): no difference. The code basis now lists IS 875 (Part 1), for the concrete's 25 kN/m3. A design with moments along gains the notes on punching and overturning.
* **The property grid** gained a schema hint, `blank`: what an empty optional field means, shown as its placeholder instead of "auto" (D4 extended). The dead loads and the three footings' founding depths say "none". The shear fields are titled "Column 1 shear along" and "Column 1 shear across", so that the grid's labels can be told apart.
* Validation:
  * **Hand check, extended by its own routes.** Corner pressures by the middle-third formula; each band's pressure as a trapezoid or triangle, worked by resultant and centroid (the engine integrates a line pressure); the width checked as the least at its own depth; overturning from the centroid of the dead weight. 86 results of the worked example and 2905 values over 36 cases (11 new) agree, with 2 stop states and 11 earthwork values. One new case is worked by hand in the file (B = 2200 mm, q_max = 199.3 kN/m2, band 2 M_t = 376.0 kN m). It now runs three faulty engines every time and catches each: bands without the moments across, the shears' moment left out along, sliding on the whole service load.
  * **Unit tests.** 9 new, 23 in all. The API test covers the new fields, the 422 for shears without dead loads, and a design with sliding. The frontend test covers the `blank` placeholder. `cited.py` is regenerated (Cl. 20.1, 20.2, IS 875 (Part 1) for the combined footing).
  * **Report and browser.** The report was rendered with every new input and read page by page. The workspace was driven in a browser: shears without dead loads give the validation message; with them, section 7, the band steps and the notes show. The browser walkthrough passes (ERRORS 0).

### 0.9.0 in progress (6 December 2026): STR-043 the coefficient method on the per-span pipeline

* Built: continuous beam 2.0.0. The coefficient method designs the beam Tables 12 and 13 describe (`tables_view`: n spans of the one clear span, one section, no point loads, cantilevers or redistribution) through the elastic method's pipeline. Each span and each interior support takes its own Table 12 moment, and each end of each span its Table 13 shear (`table_forces`). The elastic envelope of the Cl. 22.4.1 arrangements is fitted exactly to them (`fit_to_tables`, interpretation 125): k_s on each span's sagging, k_h on each half's hogging, dV on each half's shear, all stated on the sheet. Results are per span and per support for both methods (`data.tables` holds the table values and the fit). `continuous_beam_detailing.py`, `continuous_curtailment.py` and the 1.x helpers of `engineering/continuous.py` are removed (about 1,400 lines). Interpretations 124 to 126; 49, 51, 55, 65, 68 and 69 marked superseded; D43; D31 amended; module note `docs/modules/11-continuous-beam-one-pipeline.md`.
* Found on the way:
  * A support's bars over a span with no point of inflection ran to the far support, and so did the far support's: two full sets. This was true of the elastic method all along, and the coefficient method's three-span case went from 237 to 305 kg on the new pipeline. Now each set stops half a tension lap past mid-span where the far set's certain bars carry a third of its steel (interpretation 126). The three-span case is 239 kg. Four of the elastic hand check's 29 designs lose steel (five unequal spans 454.2 to 380.5 kg).
  * Fitting by scaling up only (as 1.x did) left the wide-supports case's envelope above Table 12 at an interior support, and its lap checks failed. The fit is now exact both ways.
  * tau_c from the certain bars (the elastic method's rule) makes the coefficient method's stirrups closer (125 and 150 mm against 150 and 175 mm in the default beam). The main bars of all 16 hand-check cases are those of 1.x, and the steel moves between -5 and +3 percent.
* Validation:
  * **Coefficient hand check, rewritten.** It reuses the elastic hand check's Hardy Cross envelopes, fitted to Tables 12 and 13 typed again, and the elastic check's whole comparison. Its `compare` takes the hand as a parameter, and the stress block and SP 16 moved to `tests/handcheck/beam_by_hand.py`. It agrees on 189 results of the base case and 3182 values over 15 cases, with 3 stop states, and catches two faulty engines (tables on the clear spans; shear not moved to Table 13).
  * **Elastic hand check.** It checks interpretation 126 independently: 100 results of the base case and 2796 values over 28 cases.
  * **Unit tests.** `test_continuous_beam.py` is rewritten (28 tests) and `test_continuous.py` is rewritten for the kernel that remains. The API test reads the per-span outputs. `cited.py` is regenerated.
  * **Browser walkthrough.** It now picks the coefficient beam's sections view from the panel's picker, since the beam has an elevation per span. Its elastic beam CB2 has a span with no point of inflection, so it takes 432.5 kg of steel (484.1 before, interpretation 126). The estimate takes that steel: R0 is Rs 86,575 and the revision's increase of Rs 10,888 is 12.58 percent of it (the expected figures are updated). It passes (ERRORS 0).

### 0.9.0 in progress (6 December 2026): STR-048 spans of their own sections

* Built: continuous beam 1.8.0. The elastic method takes **Spans of another section** (span, width, depth; empty for one section throughout, which gives exactly the 1.7.0 results). The three-moment kernel takes each span's second moment of area (`inertia`, flexibility l/I); the engine takes I = b D^3/12 of each web (Cl. 22.3.1(a), the flange left out, interpretation 94b). Each span: its own self-weight, d in Cl. 22.2, bars, shear, deflection, curtailment, anchorage and side face bars. Each support: bars chosen to fit the narrower web, spread across each web, checked as the section of each span beside it, the side of least resistance recorded (`select_support_sides`). Cantilevers take the section of the span next to them; lateral stability the most slender span. Detailing: stirrups per span, the soffit stepping at supports in the drawing (B-B at the face of the governing span), concrete and formwork per span with the step's face. Interpretation 94b, D42, module note `docs/modules/10-continuous-beam-sections.md`.
* Found on the way: the support's per-side checks needed the bars' clear spacing in a wider web against Table 15 (a bar group fitted to the narrower web can be too far apart in the wider one: such a group is passed over). A stiffer middle span holds its supports against rotation and their moments fall (the hand check corrected the name of its own case). The drawing's inner stirrups were read from the first schedule row for both sections; they are now worked out for each span.
* Validation: the elastic hand check distributes moments with stiffness 4I/l and 3I/l and checks every span and every side of every support in its own section; 2674 values over 28 cases (7 new) and 96 of the base case agree, 3 stop states (1 new), and it now runs two faulty engines (stiffness left out; a support designed for one side only) and requires that it catch both. The coefficient hand check is unchanged (897 over 15). Nine new unit tests, among them the two-span closed form with unequal I, the limit of an infinitely stiff span (w l^2/8), a span listed with the beam's own section changing no output, and a sweep of 30 random beams. The walkthrough makes span 2 of its elastic beam 650 mm deep and shows span 3's stepped elevation; it passes (ERRORS 0). The estimate in the walkthrough takes its steel from that beam, now 484.1 kg (a deeper span needs less), so R0 is Rs 91,717 and the revision's increase of Rs 10,888 is 11.87 percent of it (the walkthrough's expected figures updated).

### 0.8.0 released (6 December 2026)

* Released: version 0.8.0, with quantity estimation (EST-001 to EST-008) and the standards library (STD-001 to STD-003). Samples of every worked example were regenerated by the running application, with the estimate, measurement book, bill and comparative statement added (and the walkthrough's made-up schedule as an example of the import format); screenshots refreshed, with the estimate, the bill, the history, the register and a clause added. README, roadmap, module notes and this file updated.
* CI green on the release commit: backend (SQLite and PostgreSQL), frontend, and the desktop workflow on Ubuntu and Windows. The packaged app passed the smoke test on both: server 0.8.0, all eight designs (the elastic continuous beam among them) with their 24 exports, then a backup restored with its one project and eight designs. The NSIS installer and the AppImage are kept as build artifacts for 14 days.
* Found while releasing: the library's tooltip and toasts covered the screenshots (the walkthrough now moves the pointer away and closes them); the register's titles were squeezed into a narrow column (the kind now sits under the title); the footing hand checks' summaries read badly.

### 0.8.0 in progress (6 December 2026): STD-001 to STD-003 standards library

* Built: the `standards` context. Domain: `citation.py` (a reference parsed into standard, edition, clauses and details; clauses and designations normalised and sorted in the code's order), `catalogue.py` (the built-in register: IS 456:2000 with its six amendments, SP 16, SP 24, IS 2502, IS 1786, IS 875 (Part 1), IS 1200 Parts 1 and 2), `cited.py` (generated from the engines' source and default designs: 99 clauses of IS 456 with the titles they are cited under). Tables `standards`, `standard_clauses`, `standard_notes`, `standard_bookmarks` (migration 0006). Register, standard, clause and cite pages; references in calculation sheets are links; Alt 5 and the Standards ribbon action. Permissions `standards:read`, `standards:manage`, `standards:note`. `app/core/tabular.py` now reads CSV and Excel rows for both imports. Interpretation 123, D41, module note `docs/modules/09-standards-library.md`; STD-004 to STD-007 added.
* Found and fixed on the way: the clause index's titles were lost where a title was computed (now kept with "..." for the computed part, so "minimum tension steel" finds Cl. 26.5.1.1); a year-less "IS 875 (Part 1)" in a field description was indexed as a citation (year-less references are no longer indexed from source); the beam's choice between Annex G-2.2.1 and G-2.2.2 was one computed string (now both are written out, so both are indexed); the library read the structural and project tables directly, against the rule of 3.2 (now through `structural.service.designs_mentioning`, and a new architecture test fails on any such import outside the sanctioned exceptions); the clause page counted designs that might cite a clause, not those that do; a new note showed as edited; amendments without details showed blank rows.
* Validation: no hand check (no arithmetic; see the module note). 36 unit tests of the parser and the register, the index regenerated and compared on every run, 9 API tests on SQLite and PostgreSQL 16, the migration up, checked and down on both. The walkthrough loads the built-in register, searches "punching", opens Cl. 26.5.1.1 from a beam's sheet and finds the four designs citing it, writes an entry and a note and bookmarks it, with 0 console errors.

### 0.8.0 in progress (6 December 2026): EST-008 revision history and the comparative statement

* Built: `estimate_revisions` (migration 0005), a row written when an estimate is issued (and, for one issued before, when it is next revised); `domain/compare.py`, the comparative statement of two revisions (items by identifier, excess and saving, differences only in one unit, additions by label, the change in percent); `GET /estimates/{id}/history`, `compare`, `compare.pdf` and `revisions/{rev}/estimate.pdf`; the History page; revisions in project archives, a file whose revisions do not hang together refused. A revised draft is no longer deletable (it would take its issued revisions with it). Interpretation 122, D40; EST-012 (a reason per deviation) added as later.
* Hand check: 3573 values (40 random pairs of revisions and the worked one added). Four sabotages fail it; the rounding sabotage passed at first, for want of a case of exactly half a hundredth of a percent: added.
* The walkthrough revises the estimate after its bill for a fifth footing and finds Rs 10,888 more, 11.33 percent, on the History page, and downloads the PDF.

### 0.8.0 in progress (3 December 2026): EST-007 earthwork of footings

* Built: `structural/domain/earthwork.py`; a founding depth input on the isolated, combined and strap footings (engines 1.2.0, 1.2.0, 1.1.0); their quantities add the levelling course (75 mm, 150 mm all round each pad) always, and the excavation and backfill given the founding depth; a founding depth above the footing's top is a warning and leaves them out. Estimate items take them as design quantities (`pcc_m3`, `excavation_m3`, `backfill_m3`); the report's quantities table and the workspace panel show them. Interpretation 121; EST-011 (sizes and working space as inputs) added as later. Shuttering by type needed nothing: each element's formwork is one type of a schedule.
* Hand checks: each footing's check re-derives the three figures by another arrangement of the volumes, five cases each, one worked by hand (isolated 0.441, 9.253, 6.641; combined 1.08, 22.68, 10.677; strap 1.066, 23.330, 14.518 m3). Three sabotages (columns from the founding level, excavation without the levelling course's depth, the strap's trench through the margins) each fail.
* The walkthrough gives the isolated footing a founding depth of 1500, finds 9.253 m3 of excavation on screen, and finds the excavation offered to the estimate. A link whose design no longer reports the quantity reads "no longer in the project, or no longer reports this quantity".

### 0.8.0 in progress (3 December 2026): EST-006 basic rates from a schedule

* Built: an analysis line can take a basic rate from a schedule and keeps the item's code and the schedule's title; `POST /rate-analyses/reprice` matches coded lines to a new schedule by code where the units agree (more unit spellings read alike: nos and each, RMT and m, day and days), reports codes missing or of another unit, and saves only with `apply`; the Reprice dialog shows the changes first. Interpretation 120; EST-010 (estimate items offered the analysis's new rate) added as later.
* Validation: API test worked by hand (6030.11 to 6186.21, one line found and changed, one unchanged, one of another unit, one missing); the walkthrough takes cement from the schedule, imports the next year's and reprices (3071.01 to 3130.24). No new engine arithmetic: the analysis is worked out by the engine the hand check already covers.

### 0.8.0 in progress (3 December 2026): EST-005 running account and final bills

* Built: `bills` and `mb_entries.bill_id` (migration 0004); a bill from the checked entries up to its date (`domain/billing.py`), with the tender premium on the value up to date, this bill as the total up to date less the last bill passed, deductions on this bill and the net to the rupee in words (`money.rupees_in_words`, Indian grouping); one draft at a time, worked out live; passed by a second person, which fixes its figures and marks its entries; a change of rate in a revision settled in the next bill; the final bill pays every entry left and closes the book. Bills card on the measurement book (with the bill that paid each entry), the bill page, a PDF; bills and each entry's bill carried in project archives, a file whose bills do not hang together refused. Interpretation 119, D39; EST-009 (advances, recoveries, price variation) added to the backlog as later.
* Hand check: 2507 values (25 chains of bills, two worked bills, half a rupee each way); four sabotages fail it. A first sabotage of the net's rounding changed nothing in paise and passed, which showed the check had no case of exactly half a rupee: added.
* The walkthrough's new leg: the owner prepares a bill (5 percent above, security deposit 5 percent), the reviewer passes it in a second session, Rs 21,088 in words on screen as by hand; the PDF downloads; the archive carries the bill.

### 0.8.0 in progress (21 November 2026): EST-004 measurement book

* Built: `mb_entries` (migration 0003), entries recorded against an issued estimate's items and checked by a second person, a checked entry kept as it is; progress per item (`domain/progress.py`); the measurement book page; a PDF; the book carried in project archives. Interpretations 117 and 118.
* Hand check: 1185 values in all (progress added); two sabotages fail it. The walkthrough adds a reviewer, who issues the estimate and checks an entry in a second browser session.
* CI was green on EST-001 to EST-003 (backend on SQLite and PostgreSQL, frontend).

### 0.8.0 in progress (21 November 2026): EST-001 to EST-003 quantity estimation

* Built: the `estimation` context (domain: money, measurement, rate analysis, abstract; models and migration 0002; service, router, exports) and its client (Quantity estimation page, estimate editor, Estimates card on the project page, Alt 4). Schedules of rates imported from CSV or Excel with a report of the rows skipped; rate analyses in the CPWD form, worked out live; estimates with measured, entered and design-linked quantities, percentage additions, the abstract from the server (also while editing), four-eyes issue, revisions, Excel with live formulas and PDF. Permissions `estimate:read`, `estimate:write`, `estimate:issue`, `rates:manage`. Project archives at format version 2 carry the estimates, their design links remapped on import. Interpretations 111 to 116, D38, module note `docs/modules/08-estimation.md`.
* Found and fixed on the way: a unit spelled "cum" did not convert from the design's m3 (schedules' spellings are now normalised); the editor computed line amounts itself before the server returned them (now the server's); tooltips renamed the Excel and PDF buttons for screen readers (`describeChild`); an unsaved design link showed no quantity source (now says it is recorded on save).
* Hand check: 709 values (60 analyses, 200 measurement lines, 40 abstracts, two worked examples). The walkthrough's new leg agrees with a hand calculation on screen.

### 0.7.0 released (21 November 2026)

* Released: version 0.7.0, with the strap footing (STR-044), column moments on combined footings (STR-045) and supports of their own widths (STR-041). Samples of every worked example were regenerated by the running application, the strap footing's added; screenshots refreshed, with the strap footing added. README, roadmap and release note updated.
* CI green on the release commit: backend (SQLite and PostgreSQL), frontend, and the desktop workflow on Ubuntu and Windows; the packaged app passed its smoke test on both, every element designed (the strap footing among them) and its backup restored with all eight designs.

### 0.7.0 in progress (21 November 2026): STR-041 supports of their own widths

* Built: a supports table for the elastic method; Cl. 22.2 per span with its two supports, cantilever lengths, end anchorage, the schedule, quantities, charts and drawings per support. Continuous beam 1.7.0, interpretation 94a. The section per span is split to STR-048.
* Hand check: elastic 1493 values over 21 cases; two sabotages fail it.

### 0.7.0 in progress (21 November 2026): STR-044 strap footing

* Built: the `strap_footing` element (engine 1.0.0): reactions by statics, pad 1 sized and designed across the strap, the strap's hogging, shear zones, stirrups, bottom and side bars, pad 2 by the isolated footing engine, bearing for the columns' whole loads; charts, schedule, three views. Interpretations 105 to 110, D37.
* Found and fixed: the strap ending at a short pad 2 stopped its bars short past column 2; a narrow strap fell back to the narrowest width that worked (350 x 2600) before the least cross-section rule (550 x 1600).
* Hand check: 63 values of the worked example and 826 over 14 cases, 4 stops; five sabotages each fail it.

### 0.7.0 in progress (21 November 2026): STR-045 column moments on combined footings

* Built: service moments at the columns in the plane of the length; the plan centred on loads and moments; factored couples in the statics; one-load-case flag. Combined footing 1.1.0. Release note `docs/modules/07-footing-moments-strap-spans.md`.
* Hand check: 1746 values over 25 cases; three sabotages of the moments each fail it.

### 0.6.0 released (20 November 2026)

* Released: version 0.6.0, with the combined footing (STR-020), face moments (STR-040), cantilever ends (STR-042) and backup and restore (PLAT-018). Samples of every worked example were regenerated by the running application, the combined footing's added; screenshots refreshed, with the combined footing, an imported project and the backup page added. README, roadmap and release note updated.
* CI green on the release commit: backend (SQLite and PostgreSQL), frontend, and the desktop workflow on Ubuntu and Windows. The Windows packaged app passed the smoke test in CI: all seven designs (the combined footing among them), 21 exports recognised, then a backup and a restore that brought back the 7 designs. The NSIS installer and the AppImage are kept as build artifacts for 14 days.
* Found and fixed while releasing: the dashboard and the audit trail named elements by their type (`combined_footings`, `Continuous_beam CB2 saved`). They now use the registry's titles, and so does the search.

### 0.6.0 in progress (20 November 2026): STR-020 combined footing

* Built: the `combined_footing` element (engine 1.0.0, a domain module, detailing, hand check and registry entry). Two columns on a rectangular footing of uniform depth, centred on the loads or from a property line; bending along (sagging at the faces, hogging between) and across (bands under the columns); one-way shear along and across; punching cut by the edges or merged; development at the stress of each section; bearing; charts, schedule, three drawing views. Interpretations 95 to 103 (D36).
* Rejected on the way: choosing the left end for the least concrete always drove column 1 to the end of the footing; the left end now balances the sagging and hogging (D36).
* Hand check: 75 values of the worked example and 1467 over 21 cases, 1 stop; six sabotages each fail it.

### 0.6.0 in progress (20 November 2026): PLAT-018 backup, restore and project transfer

* Built: a `transfer` context (D35). Export project saves a `.clp.json` archive with the designs, revisions and review record; Import project makes a new project from it (free job number, names kept as text, refusals of unknown elements and inconsistent results, audit). Download a backup on the new Data and backup page (owner only; SQLite with one organisation; `VACUUM INTO`). Desktop File menu: Back up data, and Restore from backup (the old database kept as `before-restore`, undone if the server will not start). `docs/OPERATIONS.md` covers the desktop, SQLite servers and PostgreSQL (`pg_dump`, `pg_restore`).
* Verified: API tests on SQLite and PostgreSQL (the backup refuses PostgreSQL with the pg_dump pointer); launcher tests for the swap and undo; the desktop smoke test backs up, adds a project, restores and finds it gone with the designs back; the browser walkthrough exports, imports as `-2` and downloads a backup.

### 0.6.0 in progress (20 November 2026): STR-042 cantilever ends

* Built: cantilevers at either or both ends of a continuous beam (elastic method): known end moments in the analysis, each cantilever loaded and unloaded, the support designed with top bars to the tip, the cantilever's shear, deflection and anchorage, its schedule rows and drawing, uplift warnings. Continuous beam 1.6.0.
* Found and fixed: a support short of compression steel stopped the design (a left cantilever lightens span 1's bottom bars); the engine now raises the lighter span's bottom bars first, and redistributes less only where that cannot help.
* Hand check: elastic 1223 values over 17 cases; a sabotaged cantilever length fails it on 47 values.

### 0.6.0 in progress (20 November 2026): STR-040 face moments

* Built: the elastic method designs the supports for the moments at their faces where the construction is monolithic (Cl. 22.6.2), as an option; Cl. 37.1.1(d) judged at the same face. Continuous beam 1.6.0. Release note `docs/modules/06-faces-cantilevers-backup-combined-footing.md`.
* Hand check: elastic 1060 values over 15 cases.

### 0.5.0 released (20 November 2026)

* Released: version 0.5.0, samples and screenshots regenerated, README and roadmap updated. CI green on the release commit: backend (SQLite and PostgreSQL), frontend, and the desktop workflow on Ubuntu and Windows. The Windows packaged app passed the smoke test in CI: every element designed, 18 exports recognised. The NSIS installer and the AppImage are kept as build artifacts.
* Found and fixed: the first Windows run failed two launcher tests, which asked for Linux paths on a Windows host; `paths()` now uses the path rules of the platform asked about.

### 0.5.0 in progress (19 November 2026): PLAT-010 desktop app

* Built: `app/serve.py` (migrate with Alembic, then serve with uvicorn; `--parent-pid` stops the server when the shell is gone); `desktop/`: Electron shell (`main.js`: splash, single instance, window locked to the local origin, menu, `--smoke-test`), launcher (`launcher.js`: paths, environment, signing key, kept port, start, health wait, stop), PyInstaller bundle script, electron-builder config (AppImage, NSIS), README; CI workflow building and smoke-testing the packaged app on Ubuntu and Windows.
* Verified here: launcher tests (8); the shell from a checkout and the packaged app (unpacked and AppImage) pass the smoke test (sign up, every element designed, 18 exports fetched and recognised through the window); a SIGKILLed shell's server shuts down cleanly within seconds. Not verified here: the Windows installer (CI builds and smoke-tests it).
* Found and fixed (PLAT-021): every route's session committed after the response was sent (FastAPI's default dependency scope), so the smoke test's first read after a write could get "not found". Sessions are now scoped to the path operation, with a test over every route.

### 0.5.0 in progress (19 November 2026): STR-036 continuous beams by elastic analysis

* Built: the continuous beam's elastic method. Kernel: any spans with uniform and point loads (three-moment equation), the arrangements of Cl. 22.4.1, redistribution by Cl. 37.1.1 per support, envelopes with stations either side of every point load. Engine `continuous_elastic.py`: effective spans, per-span and per-support design with Cl. 37.1.1(b), (c), (d), shear at d (or at the face beside a point load), stirrup bands, curtailment, anchorage, laps of meeting top bars by developed resistance, charts. Detailing `continuous_elastic_detailing.py`: per-span layout, merged schedule, an elevation per span. Table fields in the property grid and the report (D32); a view picker in the drawing panels; charts draw negative values.
* Found and fixed while building it: the first lap check of meeting top bars took the weaker set without compression steel across the whole overlap and failed 141 of 400 random designs; it is now a check of the developed resistance at every section. The "Number of spans" field had its condition in the unit slot. A section that cannot take all the redistribution entered now takes less instead of stopping (D33).
* Hand check `check_continuous_elastic.py`: Hardy Cross with point-load fixed-end moments, statics from the left reaction, the resistance diagram against the design envelope (and so 0.7 of the elastic one), anchorage, extents, cut-offs, every stirrup gap; 936 values over 14 cases and 2 stops. Sabotage runs (a point-load term from the wrong end, no redistribution cap, anchorage at the points of inflection switched off, stirrups 10 percent wider) each fail it.

### 0.5.0 in progress (19 November 2026): STR-038 and STR-037 anchorage completed

* Built: STR-038, the continuous beam's bar selection passes over bottom bars that cannot be anchored at the end supports or the points of inflection (continuous beam 1.3.0). STR-037, U-hooks where a bend is not enough, chosen as the least end detail that passes, in both beams' selection, check, schedule and drawing (beam 1.4.0, continuous beam 1.4.0).
* Found and fixed: L_0 with a bend counted the r + phi of bar inside the bend twice (5 phi too much for deformed bars). STR-017's interpretation 73 and the footing's interpretation 37 are corrected (footing 1.1.0). `rebar.bend_radius` holds the IS 2502 radii for all three.
* Found and fixed (STR-039): the continuous beam's bottom-bar curtailment could stop bars that a support section relied on as compression steel (66 of 193 sampled designs). Curtailment is now withdrawn there (continuous beam 1.5.0), and the hand check recomputes each support with the bars that actually reach it; without the fix it fails the T-beam floor case.
* Hand checks: beam 716 values over 27 cases and 3 stops; continuous beam 897 over 15 cases and 3 stops; footing 384 over 16.

### 0.4.0 (19 November 2026): STR-017 anchorage, release; phase 1 closed

* Built: Cl. 26.2.3.3(c) for both beams (`anchorage_ok`, `anchorage_check`, `is456.moment_at_design_stress`): enforced in the simple beam's bar selection, by bends where straight bars fall short, and by withdrawing curtailment where the continuing bars alone would fail; the continuous beam checks its end supports and the points of inflection. Beam engine 1.3.0, continuous beam 1.2.0. Release 0.4.0: version, walkthrough leg for the continuous beam, samples, screenshots, README.
* Found and fixed: M_1 was first capped at x_u,max like the moment checks, which is not the clause's "all reinforcement stressed to f_d" and rejected beams that pass; the stop message when only anchorage rejects every arrangement now says so.
* Test counts at 0.4.0 are in the status section.

### 0.4.0 in progress (19 November 2026): STR-016 curtailment and stirrup zones

* Built: beam engine 1.2.0 and continuous beam engine 1.1.0 with curtailment (Cl. 26.2.3.1 to 26.2.3.4, the three conditions of 26.2.3.2) and stirrup zones; `continuous.shear_envelope`; `continuous_curtailment.py`; schedules split into continuing and curtailed bars; stirrups from their positions; drawings show both. Two commits: the simple beam, then the continuous beam.
* Worked examples: simple beam 36.3 to 32.8 kg; four-span continuous beam 388.6 to 322.3 kg, all checks OK.
* Found on the way: condition (a) alone rejected most cut-offs (condition (b) added); a cut-off 50 mm from a support saves nothing (rule: not within d); the hand check's own bisection was written wrong once (fixed in the check, not the engine); it needed the compression steel the engine counts; pattern loading flattens and moves the interior span's peak, and L_d from a single peak point left 8 mm of margin against the hand envelope (L_d now from both edges of the peak region).

### 0.4.0 in progress (19 November 2026): STR-015 continuous beams

* Built: `engineering/continuous.py` (three-moment equation, Cl. 22.4.1 arrangements, points of inflection, envelope); continuous beam element 1.0.0 (`continuous_beam.py`, `continuous_beam_detailing.py`, registry entry): Cl. 22.2(b) spans, Tables 12 and 13, four design sections, shear and deflection per span type, top bars to the elastic points of inflection plus Cl. 26.2.3.4, hangers lapped in compression, bars that meet lapped at mid-span with a check, schedule and quantities for the whole beam, elevation and two sections. Beam helpers made public and the cross-section drawing extracted for reuse (beam drawing output unchanged, verified). Quantities heading kept with its table in the PDF.
* Worked example: 4 spans of 5 m, 300 x 500, M25 / Fe 500, DL 25 + LL 15: 5-T16 / 4-T16 bottom, 6-T16 over B, 10-T12 over C, 37 of 37 checks, 388.6 kg.
* Hand check: 368 values over 12 cases; the points of inflection by Hardy Cross agree with the engine's three-moment solution to 0.1 mm.
* Found and fixed before committing: the first placing of the points of inflection (Table 12 peaks at both ends of a span carrying dead load alone) is not a real load case and ran the top bars through every interior span; support bars that met kept their full extents and doubled the steel (now lapped at mid-span); a dimension showed the distance to the drawing's break instead of the bars' extent; one hand-check case was set up too heavy for two-legged T8 stirrups (the engine rightly reported it Not OK).
* The session's worker restarted mid-way; the working tree was intact and the work resumed from it.

### 0.4.0 in progress (18 November 2026): STR-014 flanged beams

* Built: flanged-section rules in the kernel (`is456.py`: effective width, Annex G-2 compression, design and capacity, Fig. 6); beam engine 1.1.0 with `section` (rectangular, T, L) and the flange inputs; rib self-weight and quantities; section drawing with the flange and chained depth dimensions; `show_if` with a list of values (grid and PDF). Details in `docs/modules/04-beam-extensions.md`.
* Worked example: T-beam 300 x 550, slab 120, beams at 3 m, 6 m clear span, M25 / Fe 500, DL 30 + LL 15 kN/m: b_f 2070, axis in the flange, A_st,req 1732 mm2, 9-T16, 15 of 15 checks.
* Hand check: 8 flanged cases added (axis in flange and web, y_f < D_f, isolated T and L, doubly reinforced, entered l_0, cantilever with the flange in tension); 501 values over 25 cases agree.
* Code text: not read. Fig. 6 is the item most worth comparing (one secondary source tabulates different points).
* A comparison I first wrote into the module note (the rectangle needing about 4 percent more steel) was wrong; measured, it is 18 percent, and the note now gives the measured figures.

### 0.3.0 (18 November 2026): RCC slab and isolated footing

* Built: `is456_slabs` kernel (Tables 12, 13, 26, 27, Annex D, k); slab engine 1.0.0 with detailing (one-way and two-way, edge strips, top bars, torsion mats, distribution bars); footing engine 1.0.0 with detailing (plan, depth, one-way and punching shear, central band, anchorage with bends, plan growth for anchorage, bearing with the 1 in 2 frustum, dowels); two registry entries; drawing tabs that follow the element's views; vertical text in drawings (screen, PDF, DXF); slab and footing legs in the walkthrough and in the API tests. Details in `docs/modules/03-slab-and-footing.md`.
* Worked examples: slab 3.3 x 4.5 m corner panel, D 150, M25 / Fe 415: Table 26 case 4, M_x+ 7.36 kN m/m, T8 at 270 both ways, T8 at 200 and 280 top, 140.9 kg, 25 of 25 checks. Footing 300 x 450 column, 800 kN, 200 kN/m2: 2200 x 2050 x 450, 8-T20 at 270 and 290, punching 0.915 against 1.25 N/mm2, 79.9 kg, 16 of 16 checks.
* Code text: still not read (same reason as 0.2.0). Table 27 verified by derivation; Table 26 by structure tests, a double-entry hand check and the rows secondary sources reproduce. The code register lists the rest.
* Found and fixed during the build: footing moments 1000 times too small (a unit slip, caught by the hand check); outer parts of the short-direction steel narrower than a practical spacing (now spread uniformly); T25 chosen although it could not develop in the projection (anchorage added to the selection); short projections stopping the design (bent ends); bent ends chosen over straight bars at a greater depth (straight first); small footings on strong soil stopping (plan growth); the bearing area ignoring the footing depth (the frustum); slab top steel over short edges using the short-span depth; distribution bars sized for the longer edge in both directions; rule steps printing 0; the slab's short-edge labels over the l_x dimension (vertical text); a uniform spread labelled as a band; slab and footing plans missing from the workspace (the panel looked for a view named "section").
* Version 0.3.0 (backend and client).

### 0.2.0 (17 November 2026): RCC column

* Built: `rc_section` kernel; column engine 1.0.0 with detailing; registry entry; `charts` in the result contract; chart panel in the workspace and charts in the PDF; prose rendering of titles; leader labels anchored away from their points (screen, PDF, DXF); a column leg in the browser walkthrough. Details in `docs/modules/02-rcc-column.md`.
* Worked example: 300 x 450, l 3.6 m, M25 / Fe 500, P_u 1200 kN, M_ux 90 (-45), M_uy 30 (10): slender about y only, k_y 0.484, ratios 0.879 and 0.908, 12-T12 (5 + 3), T8 at 175 with two cross-ties, 66.1 kg.
* Code text: law.resource.org was blocked by the network policy. A personal environment `offline-toolkit` allowing it was created and this session moved onto it, but the page-fetching tool resolves names outside the proxy and still could not reach it, and the direct download through the proxy was declined by the permission check. The clauses were corroborated through secondary sources; the code register lists what remains to compare.
* Found and fixed during the build: cross-ties hidden under the axis lines in the section drawing; labels left of a leader running back across the drawing; notes orphaned on their own PDF page; "x axis" rendered as a product; coincident design points with overlapping labels; and, in the workspace, a stale invalid request sent after correcting an input (reproduced deterministically in the walkthrough before the fix, and gone after it).
* Hand check of the column: one disagreement, the balanced load of a 230 x 230 column (3.61 against 3.69 kN). Shown to be the rounding of SP 16 Table A acting on forces that cancel: the engine gives the hand value exactly when fed Table A's stresses. The comparison now measures P_b against the force scale.
* Version 0.2.0 (backend and client).

### 0.1.1 (17 November 2026): CI fix for PostGIS databases

* The first CI run failed at `alembic check` on the PostgreSQL job. The CI service (and the production compose file) use the PostGIS image, which installs `postgis`, `postgis_topology` and `postgis_tiger_geocoder`; these add their schemas to the database `search_path`, and SQLAlchemy reflects every table visible on it. Alembic therefore reported `spatial_ref_sys`, the topology tables and about forty geocoder tables as tables to drop. Local testing had used plain PostgreSQL, so it passed there.
* Fix: `app/core/migrations.py` gives Alembic an `include_name` hook that leaves out relations PostgreSQL records as extension members (`pg_depend`, `deptype = 'e'`) unless a model defines the same name. Real drift is still reported.
* The first version of the fix read the catalogue before Alembic opened its transaction, which made Alembic leave the commit to the caller: `upgrade` ran and was rolled back. The lookup is now lazy and happens only during comparison. Both mistakes are covered by `test_extension_tables_are_ignored_but_real_drift_is_not` (runs when `CLP_TEST_DATABASE_URL` is PostgreSQL), which upgrades, compares, and checks that only a deliberately stray table is reported.
* Verified locally on PostgreSQL 16 with PostGIS 3 and the same four extensions as the CI image, on plain PostgreSQL 16, and on SQLite.

### 0.1.0 (16 to 17 November 2026): platform core and beam engine

* Built: identity, projects, structural (beam), dashboard and search on the backend; shell, dashboard, projects, structural catalogue, design workspace and user administration on the client; PDF, Excel and DXF exports; single-process serving; Dockerfile, compose file, CI.
* Beam engine 1.0.0. Worked example: 230 x 450, 4.0 m clear span on 230 supports, M25 / Fe 500, moderate exposure, DL 12 + LL 8 kN/m gives wu 33.881 kN/m, l 4230 mm, Mu 75.78 kN m, Vu 54.07 kN at d from the face, Ast,req 481 mm2, 3-T16 bottom, 2-T12 top, T8 two-legged at 300, 36.3 kg steel, 15 of 15 checks OK.
* Found by tests and fixed during the build: non-converging iteration on effective depth (replaced by judging each bar arrangement at its own depth); rounded neutral-axis ratios disagreeing with SP 16 (now the unrounded strain condition); a slow bar search (sorted with early exit).
* Found in the browser and fixed: MUI Tooltip breaking NavLink class functions; calculator input swallowing global shortcuts; dock layout proportions; drawing caption overlapping the drawing.
* Codes confirmed: IS 456:2000 current, reaffirmed 2021, Amendments 1 to 6; revision in draft. Items to cross-check are listed in the code register.
* Not done, stated plainly: the Docker image was not built (no daemon); the Electron shell is not written; ten of the eleven modules have not been started.
