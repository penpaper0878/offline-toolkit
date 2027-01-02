# Module note: manhole schedule (SEW-002)

Built 2 January 2027, for 0.14.0. The second element of sewerage engineering (phase 4, note 61), the **Manhole schedule** (`sewer_manholes`, engine 1.0.0). It takes a saved sewer network as laid (note 62) and gives:
* the manholes: each one's invert, depth and the drops into it, its chamber by the depth and the largest sewer at it, the benching, the steps and, in a deep manhole, the access shaft;
* the drop connections and their concrete;
* the schedule of manholes;
* the network's quantities for its estimate: the pipes by bore, the trenches' excavation in stages of depth, the bedding and the backfill, the manholes by chamber with their depths, the covers, the steps, the shafts and the drop connections.

The checks: the reaches fall, no sewer arrives lower than the one leaving, each chamber at least the code's size for its depth, the benching beside the largest sewer, the deepest manhole within the sizes given, every benching below the ground, the covers' opening, the steps' spacing, the greatest drop without a drop connection, and where there are shafts, the working chamber's height and the shaft's width.

It follows IS 4111 (Part 1):1986 for the manholes and the CPHEEO Manual on Sewerage and Sewage Treatment Systems (2013) for the drop connections, their values cited to them as a whole, as commonly published (D53). Interpretations 340 to 345 and the items to cross-check are in the code register.

**It is an element of the design registry (D93), a calculation that reports quantities (D104).** No endpoint, table or screen of its own: it is on the **Sewerage engineering** screen beside the sewer network. It is saved, revised, approved, reported, compared and archived as any design is. It has no bar schedule or drawing: asking for them answers 409 "A manhole schedule has no bar schedule: it is a calculation, not a member." Its quantities are lines of its own, which an estimate's items take as they take a member's concrete or steel.

| Item | State |
|---|---|
| SEW-002 manhole schedule | done |
| D104: a design's own quantity lines, taken by estimate items | done |
| The kernel: IS 4111 (Part 1)'s values (`engineering/is4111.py`) | done |
| The network taken as laid from a saved sewer network (D97) | done: the network's data gained `material`, `manhole_rows` and `reach_rows` |
| IS 4111 (Part 1) in the standards library | done: the built-in register and the clause index |
| The sewerage screen and the walkthrough | done |
| A manhole's structure (walls, roof slab, the covers' loads) | not designed (limits) |

## What it does

* **Inputs.**
  * **Scheme**: the network's name and the source of the network, filled when it is taken from a sewer network.
  * **Network**: the pipe material (for the pipes' names), the manholes (each an ID and its ground level) and the reaches (each its ID, the manholes it runs from and to, its length, its bore and its inverts at both ends), as the sewer network laid them.
  * **Manholes**: the shape (circular at every depth, or rectangular to 2.5 m deep), the least benching each side of the largest sewer (300 mm), the covers' clear opening (560 mm) and grade (HD-20, by IS 1726's grades), the steps' spacing (300 mm) and the top step below the cover (450 mm), the working chamber's height (2.0 m) and the access shaft's diameter (900 mm).
  * **Drop connections**: the concrete round a drop pipe (150 mm).
  * **Trenches**: the walls of the pipes by bore (illustrative, one-tenth of the bore and 10 mm), the working space each side of the pipe (300 mm), the least width (600 mm), the side slope (vertical), the bedding (150 mm) and the stages of depth for the excavation (1.5 m).
  * Refused, with the reason: a network the sewer network would not take (a manhole named twice, a reach to a manhole not entered, two reaches leaving a manhole, a loop), a bore whose wall is not entered, a wall entered twice, a reach no longer than the manholes at its ends are wide.
* **Network.** The source, the material, the manholes and reaches and the length of sewer. Checked: the least fall along a reach and the least drop from a sewer arriving to the one leaving (interpretation 340). A table of every manhole's ground, invert, depth, largest sewer, kind and the drop into it.
* **Manholes.** The shape, the code's sizes by the depth, the least benching, and for the deepest manhole its depth, the chamber for the depth, the width its largest sewer asks, the chamber adopted, the depth to the benching, the steps and the shaft (interpretations 341, 342). Checked: the least margin of a chamber over the code's size for its depth, the least benching, the deepest manhole within the sizes, the least depth to a benching, the opening and the steps' spacing; with shafts, the working chamber's height and the shaft's width. The schedule of manholes: each one's kind, depth, largest sewer, chamber (a chamber beyond the sizes marked *), depth to the benching, the working chamber's height, the shaft, the steps and the drop connection into it.
* **Drop connections.** The drop beyond which one is made (0.6 m); the greatest drop without one, checked; the connections, and for the greatest its drop and its concrete (interpretation 343). A table of each: the manhole, the reach, its bore, the inverts, the drop and the concrete.
* **Trenches.** The walls, the working space, least width and bedding, the side slope; for the deepest trench its pipe, the pipe's outside diameter, the trench's width and depths and its excavation by stage, bedding and backfill (interpretations 344, 345). A table of every reach's pipe, width, depths, excavation, bedding and backfill, and one of the excavation by the stages of depth.
* **Quantities (D104).** Lines of the design's own, each with a key, a description and a unit, and the basis of measurement:
  * `pipe_200`: "RCC pipes of 200 mm bore", m, and one for each bore;
  * `trench_0_1500`: "Excavation in trenches, 0 to 1.5 m deep", m3, and one for each stage; `trench`, the excavation in all;
  * `bedding` and `backfill`, m3;
  * `manholes_c900`: "Manholes, circular 900 mm dia", a number, and `manhole_depth_c900`, their depth in all, m, for each chamber (`r1200x900` for a rectangular one);
  * `drops_200` and `drop_height_200`, for each bore arriving by a drop connection, and `drop_concrete`, m3;
  * `covers` and `steps`, numbers; `shafts`, the shafts' height in all, m.
* **Notes.** The code's values as commonly published; the walls illustrative while they are the defaults; each drop connection; a chamber beyond the sizes, to be designed for the sewer.
* **Key results.** The manholes by chamber, the deepest manhole's depth, the drop connections, the pipes laid, the excavation and the steps.
* **Chart.** "Chambers of the manholes by their depths": the code's width for the depth as a step line, and each manhole's chamber width against its depth to the invert, the deepest and any beyond the sizes labelled; one axis, the width in millimetres against the depth in metres.
* **Outputs.** The calculation sheet, the checks, the chart, the quantities panel, and the PDF and Word reports with the quantity lines. No bar schedule or drawing.

## Worked example (the defaults)

The sewers of zone 1 of Sahyadri Nagar as the sewer network lays them (note 62): 21 manholes and 20 reaches of 30 m in 200 and 250 mm RCC pipes.

* **The manholes:** nineteen, 1.20 to 1.59 m deep, are circular chambers of **900 mm**; MH8, the deepest at **1.87 m**, and MH9, 1.66 m, are of **1200 mm**, the depth asking it. The least benching is 325 mm, at MH10 beside the 250 mm trunk. No manhole is deeper than 2.0 m to its benching: there are no shafts. 53 steps.
* **The drop connection:** branch B's reach 18 enters MH8 **0.66 m** above the sewer leaving, by a 200 mm drop pipe in 0.172 m3 of concrete; reach 20's 0.176 m into MH10 is the greatest drop without one.
* **The trenches:** 0.86 m wide at the bottom for the 200 mm pipes (0.26 m outside and 0.3 m each side) and 0.92 m for the 250 mm. **763.4 m3** of excavation, 725.6 m3 of it within 1.5 m of the ground and 37.8 m3 from 1.5 to 3 m; 76.0 m3 of bedding and 653.4 m3 of backfill.
* **The pipes:** **465.3 m** of 200 mm (fourteen reaches of 29.10 m between 900 mm chambers, two of 28.95 m into MH8) and **116.0 m** of 250 mm, between the inner faces.

OK, 9 of 9 checks. Notes: the code's values; the walls illustrative; the drop connection at MH8.

Changes that fail checks:
* A cover with a 500 mm opening: less than the code's 560 mm. Not OK, 8 of 9.
* Steps at 350 mm: more than 300 mm apart. Not OK, 8 of 9.
* A reach laid rising, or a sewer arriving below the one leaving: the levels are to be corrected in the network. Not OK.
* A working chamber of 1.5 m in the network 2.5 m deeper: lower than 2.0 m. Not OK, 10 of 11.

Other choices: rectangular manholes, every chamber 1200 x 900 mm; the network 2.5 m deeper, every chamber 1500 mm with a shaft above its working chamber (33.7 m of shafts, 236 steps), excavation in four stages to 6 m and 11 of 11 checks; the trunk's last two reaches in 1600 mm pipes laid 2 m lower, MH10 to MH12 in chambers of 2200 mm beyond the sizes, marked and warned of.

## How it extends the platform

* **D104: a design's own quantity lines.** A design's quantities may carry `lines`, each a key, a description, a unit (m3, m2, kg, m or a number) and a value, and the basis of measurement. The estimate's project quantities list them after a member's fixed quantities; an item takes one as it takes concrete or steel. The link records the line's description and unit, so the item keeps them when the design changes, and the units convert as for a member's quantities, a length to m, rm or Rmt and a number to Nos or each. A revised design marks the item, as before; a line the revision no longer reports marks it too, and refreshing asks for another. The comparison of revisions, the reports' quantities, the quantities panel and the estimate's exports read the lines; a count is shown as Nos.
* **A calculation that reports quantities** (`takeoff` in the registry): a non-member with its own lines has the quantities panel in its workspace, beside its calculation; a member always has it.
* **The kernel for IS 4111 (Part 1)** (`engineering/is4111.py`, pure): the chambers by the depth, the chambers of a shape smallest first, the opening, the steps and the working chamber.
* **The sewer network's data** gained the material, the manholes and the reaches as laid, rows a table takes as they are (D97); its tree check is shared. Figures it already held, so no new engine version.
* **The estimate's wording:** a linked line's description read on in a refusal or an export keeps a name in capitals ("RCC pipes") and a count is shown as Nos, in whole numbers.
* **The reports' tables of results** (PDF and Word): a column widens to its widest figure or its heading's longest word at the cost of the columns with room to spare, the rest equal as before. The schedule's chambers had run into the bores beside them, as had the simulation's events, the pump selection's water levels and the sewer network's heading "Self-cleansing" in reports already made.
* **The standards library:** IS 4111 (Part 1) in the built-in register, "not checked", and the clause index's scan of the new engine; the CPHEEO sewerage manual is cited by both sewerage elements.

## Validation

* **Hand check** (`tests/handcheck/check_sewer_manholes.py`), by other routes than the engine's: the manholes' levels from dictionaries of the sewers arriving and leaving; each chamber by walking its own table of the code's sizes; the steps counted one by one; each trench cut into 2,000 slices and each stage's excavation as the slices' bands at their mid-depths; the bedding, pipes and backfill; the drop connections' concrete; the quantities by their keys, the checks and the notes. 20 networks, among them rectangular manholes, the network 2.5 m deeper (circular and rectangular), sloping sides and stages of 1.0 m, plastic pipes without bedding, a large sewer beyond the sizes, a manhole deeper than 14 m, a reach that rises, a sewer arriving low, text IDs and two outfalls, drops just over and just under 0.6 m, and networks as the sewer network lays them (its worked example, a zone ten times as large, flat ground, steep ground, inverts matched): 8,485 values agree.
* **Unit tests:** the kernel (`tests/unit/test_is4111.py`, 19: the chambers at the edges of their depths, circular and rectangular, the depths beyond the sizes, the chambers of each shape, the values); the engine (`tests/unit/test_sewer_manholes.py`, 21: the worked example and its quantities, the defaults as the network lays them, a saved network's rows, each refusal, the chambers at the edges of the sizes and the benching, the steps and shafts, a trench of one depth and one deepening against closed forms, the checks that fail, the lines an estimate takes, the chart, a network at the limits).
* **Estimation tests:** the lines read, a member's and a line's quantity by key, the units that convert, the wording (`tests/unit/test_estimation_domain.py`); the lines compared between revisions (`tests/unit/test_structural_compare.py`); every element's Word report prints its lines (`tests/unit/test_reports.py`).
* **Report tests** (`tests/unit/test_reports.py`): the columns' widths; no figure or heading word of any element's tables of results out of its cell in the PDF, every text measured (with equal columns the test fails the schedule, the simulation, the pump selection and the sewer network); the Word report's columns the PDF's.
* **API tests** (`tests/api/test_sewerage.py`): the registry lists the element, its hint and `takeoff`; a schedule taken from a saved network, refused with its reason, its lines in the project's quantities, an estimate priced from them in metres, numbers and cubic metres, refused a unit that does not convert or a line not reported, its workbook and PDF, marked when the schedule is revised and refused a refresh of a line gone, the reports, refused a schedule and a drawing, filed under IS 4111 (Part 1) in the standards library, and kept from another organisation; run on SQLite and PostgreSQL.
* **Client tests:** the sewerage screen offers the manhole schedule under its codes and no longer lists it next; a calculation's lines in the quantities panel; the estimate's options from a design's lines.
* **Walkthrough:** the schedule is taken from the network saved, its quantities shown and saved, its PDF downloaded, and the estimate offers its pipes and manholes. The PDF and the Word report were read page by page.

## Limits

* The levels are the network's as laid: the schedule checks them, it does not lay them.
* The chambers are the code's sizes as commonly published; a chamber beyond them is named, not designed; arch-type and special manholes, the walls, the roof slab and the covers' loads are not designed.
* A manhole's own construction is left to the estimate's manhole items, priced by the manhole and its depth.
* The trenches: the ground straight between the manholes, no shoring, dewatering, rock or reinstatement of roads; the walls of the pipes as entered.
* The code's and the manual's values are as commonly published, cited to them as a whole (D53).

## Files

* `backend/app/engineering/is4111.py`
* `backend/app/modules/sewerage/domain/manholes.py`, `network.py` (the rows offered)
* `backend/app/modules/estimation/domain/abstract.py`, `schemas.py`, `service.py`, `exports.py` (D104)
* `backend/app/modules/structural/domain/registry.py` (the entry, `takeoff`), `compare.py`, `exports/pdf_report.py`, `exports/docx_report.py`, `schemas.py`, `router.py`
* `backend/app/modules/standards/domain/catalogue.py` and `cited.py`
* `backend/tests/handcheck/check_sewer_manholes.py`, `tests/unit/test_is4111.py`, `tests/unit/test_sewer_manholes.py`, `tests/unit/test_reports.py`, `tests/api/test_sewerage.py`
* `frontend/src/pages/SeweragePage.tsx`, `DesignWorkspacePage.tsx`, `EstimatePage.tsx`, `components/Schedule.tsx`, `lib/estimate.ts`, `api/types.ts`
