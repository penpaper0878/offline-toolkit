# Module note: EPANET import and export (WAT-040)

Built 31 December 2026; released in 0.13.0 on 1 January 2027. The distribution network (WAT-030, note 54) can now be read from an EPANET file and written as one. EPANET, the open program of the United States Environmental Protection Agency for water distribution networks, keeps a network as a text file in sections, the INP. With WAT-040:
* a network modelled in EPANET is read into a distribution network design, checked against the manual and saved as a revision;
* a design is written as an INP file that EPANET opens, to run what the design does not: a day's simulation, pumps and valves, water quality;
* a design holds up to 20 reservoirs, 3,000 junctions and 4,000 pipes (engine 1.1.0), a town's zone as an EPANET model holds it.

It follows decision D96:
* the registry declares the file formats an element reads and writes, served by two generic endpoints;
* nothing is saved on import: the inputs read go into the editor, to be checked and saved as a revision;
* a network is still held as its design's inputs (D95), with no table or migration;
* the job queue is still not needed.

Interpretations 281 to 285, the additions to 276, 277 and 280, and the items to cross-check are in the code register.

| Item | State |
|---|---|
| WAT-040 EPANET import and export (INP) | done |
| Distribution network engine 1.1.0 | text IDs for the nodes and pipes; a draw entered at any junction, an inflow when negative; a C for any pipe; the map's coordinates; up to 20 reservoirs, 3,000 junctions and 4,000 pipes; a network of many long loops refused before it is solved |
| The registry's file formats | new: `FileImport` and `FileExport` on an element; two generic endpoints; an Import button in the workspace ribbon's File group and an EPANET file button in its Issue group |
| The property grid | new: text cells for IDs, checked as the server checks them; a table paged 50 rows at a time; a button to the first faulty row on another page |
| The calculation sheet's tables of results | paged 100 rows at a time on the screen; printed whole |
| The Word report of a large network | fixed: long tables written as XML in one piece (1,000 junctions and 1,200 pipes went from 32 s to under 2 s) |
| The PDF report of a large network | fixed: long tables laid out a page at a time, with the input groups' values wrapped as plain text (the largest network takes about 6 s); IDs containing `&`, `<` or `>` now print as entered |

## What it does

* **Reading a file** (`POST /api/v1/structural/distribution_network/import/epanet`, the file's name and text in; interpretations 281 to 284). The file is read as EPANET reads it: in sections, with a semicolon starting a comment, fields separated by blanks, and text in double quotes taken as one field.
  * **Units.** The file's UNITS give its flow units: CFS, GPM, MGD, IMGD, AFD, LPS, LPM, MLD, CMH, CMD or CMS, and GPM where it gives none. Flows are converted to L/s. With US flow units, lengths and levels are read in feet and diameters in inches; with the rest, in metres and millimetres.
  * **Junctions**, with their IDs, elevations and draws. Each junction draws its demand at the period of greatest demand in the simulation (interpretation 281):
    * each base demand is multiplied by its pattern's multiplier at that period, and by the DEMAND MULTIPLIER. The pattern is the demand's own, else the file's default, else 1. The [DEMANDS] section, where it is given, replaces the demand in [JUNCTIONS];
    * the periods run from the simulation's start to its DURATION, one each PATTERN TIMESTEP counted from the PATTERN START, with the patterns repeating. A duration of nought gives one period;
    * the period of greatest demand is the one whose draws together are greatest, with an inflow (a negative demand) counted against them, and the first of equal periods taken.
  * **Reservoirs** are taken at their heads. A **tank** is taken as a reservoir at its lowest water level: its elevation plus its least level (interpretation 282).
  * **Pipes**, with their IDs, ends, lengths, diameters and roughness. The diameter is the bore: the nominal diameter is the bore to the millimetre, and the internal diameter is the bore where it is not a whole millimetre (interpretation 283). Where every pipe has the same C, it becomes the network's C; otherwise each pipe keeps its own.
  * **Coordinates** are kept as the map, for the export only.
  * **Refused**, with a message naming the items (interpretation 284):
    * pumps and valves; check valves (pipes of status CV);
    * a head loss other than Hazen-Williams; flow units that are none of EPANET's;
    * patterns the file does not define; more than 100,000 periods to search for the greatest demand (the simulation's periods, up to one cycle of all its patterns);
    * a node or pipe entered twice; a value that is not a number; a line with fields missing;
    * an ID the design does not take: up to 31 letters, digits or signs, with no space, double quote or semicolon, and not starting with "[";
    * a length, diameter or draw beyond the design's limits; a pipe to a node that is neither a reservoir nor a junction;
    * no reservoir or tank; no water drawn;
    * more reservoirs and tanks, junctions or open pipes than the design takes;
    * a file larger than 20 MB, or text with no sections.
  * **Left out**, each with a note:
    * closed pipes, closed in [PIPES] or in [STATUS] (the last word holding);
    * minor losses; emitters; controls and rules; the reservoirs' head patterns; the bends drawn in pipes;
    * water quality, energy, curves and the other sections the design has no use for.

    A pipe left out is named by its ID.
  * **What comes back.** The response holds what was read, the notes and the inputs. The design's **Imported from** input keeps a summary of up to 600 characters, which the sheet shows as a flag: check the reservoirs' levels against their designs, and the draws against the zone's demand, before relying on the results.
  * **Nothing is saved.** The inputs the file holds replace those in the editor. The others (the scheme, the demand per head, the limits) stay as they were. The user checks the inputs and saves a revision.
* **Writing a file** (`GET /api/v1/designs/{id}/export/epanet`, and `/revisions/{rev}/export/epanet` for a revision; interpretation 285):
  * [TITLE]: the design's name and revision;
  * [JUNCTIONS]: each junction's elevation and its draw at the peak in L/s, with no pattern;
  * [RESERVOIRS]: each reservoir at its lowest water level;
  * [PIPES]: each pipe's ID (its row number where it has none), its ends, length, bore (the internal diameter, else the nominal), its C (its own, else the network's), a minor loss of nought, and Open;
  * [TIMES]: a duration of nought, one period. [REPORT]. [OPTIONS]: Units LPS, Headloss H-W;
  * [COORDINATES]: the map's. A node without coordinates is placed around its neighbours already placed. A part of the network with none placed is laid out in rows by the pipes from its reservoirs, beside the rest;
  * the file is named after the element, the design and its revision: `distribution_network_<name>_R<n>.inp`.
* **The screen.**
  * The ribbon's File group has **Import INP**. The file chosen is read as UTF-8, or as Windows-1252 where it is not UTF-8, and sent. A dialog then lists what was read and the notes, or why the file was not read. A file larger than 20 MB is refused before it is sent.
  * The Issue group has **EPANET file**, beside the PDF and Word reports, for the saved revision.
  * The property grid shows IDs in text cells, which flag a bad ID as it is typed. Tables are paged 50 rows at a time. Where the first faulty row is on another page, a button shows it. A new row goes to the last page.
  * The calculation sheet pages a table of results 100 rows at a time. A print shows every row.
* **Reports.** The map's coordinates are kept with the design but not printed (`report: false`). A blank row label prints as the row's number. An ID prints as entered.

## Worked example

**A zone read from a file** (the walkthrough's file, illustrative). Zone 2 of Sahyadri Nagar as an EPANET model holds it:
* nine junctions, J-1 to J-9, with base demands of 1.4 to 2.8 L/s (18.8 L/s together) on a pattern DAY of 24 hourly multipliers, the highest 2.2 at 6:00;
* reservoir ESR-1 at 614.0 m, and tank ESR-2 with its floor at 597.0 m and a least level of 1.5 m;
* thirteen pipes of C 130, P-1 to P-13: P-11 closed, and P-13 with a minor loss of 0.5;
* a 24-hour simulation in LPS, by Hazen-Williams, with coordinates for all eleven nodes.

Read:
* 9 junctions, 2 reservoirs (1 tank among them) and 12 pipes;
* each junction's draw taken at 6:00 into the 24:00 simulation, the period of greatest demand: 41.36 L/s together, 18.8 x 2.2;
* tank ESR-2 taken as a reservoir at 598.5 m, its lowest water level;
* every pipe has C 130, taken as the network's C;
* left out: pipe P-11, closed, and the minor losses of pipe P-13.

Designed as read, it is **Not OK**: pipes P-10 and P-12 are DN 100, smaller than the least size of 150 mm for the town. The least residual head is 20.21 m, at junction J-7. The greatest velocity is 1.41 m/s, in P-10.

With both pipes made DN 150 it is **OK**, 4 of 4 checks:
* the least residual head is 21.02 m, at J-7, 14.48 m of head lost on the way from ESR-1;
* the greatest velocity is 1.17 m/s, in P-1;
* ESR-1 supplies 57.45 L/s, of which 16.09 L/s fills ESR-2 through P-13. At its lowest level the tank takes in water at the peak.

**The worked example written.** Zone 1 (note 54) written as an INP file gives:
* ten junctions with their draws at the peak, 56.22 L/s together;
* node 1 at 605.5 m;
* fourteen pipes of C 140, with their coordinates laid out in rows from the reservoir.

Read back, the network solves to the same heads within 2 mm, the draws rounded to the millilitre a second.

## How it extends the platform

* **The registry (D96).** An element may declare `imports` and `exports`: its file formats (`FileImport`, `FileExport`). Each has the format's key, title, file extensions or suffix, and its reader or writer, a pure function in the element's domain.
  * `GET /structural/elements` lists the formats.
  * `POST /structural/{type}/import/{format}` reads a file's text into a summary, notes and inputs. A file it cannot take is refused with 422, giving each reason as a detail. An element without that format is not found.
  * `GET /designs/{id}/export/{format}` and `GET /designs/{id}/revisions/{rev}/export/{format}` write a saved revision, read with the project's access. Another organisation's design is not found.
  * The next element with a file format (a sewer network's, a survey's points, a bar schedule's) is a registry entry, not an endpoint.
* **The schema's hints to the property grid.** A property may carry:
  * a `pattern` and an `invalid` message, which the grid checks as the server does;
  * `row_label`, for the column that names a row; left blank, it shows the row's number;
  * `report: false`, for an input kept but not printed.
* **The reports.** The PDF and Word reports leave out inputs marked `report: false`, print an ID as entered, and print a blank row label as the row's number.
  * The PDF lays out a long table with ReportLab's LongTable and wraps the input groups' values as plain text, not paragraphs.
  * The Word report builds a table's rows as XML in one piece and appends them.
* **The network kernel.** `network.envelope` orders the junctions by reverse Cuthill-McKee, keeping the envelope of the network's equations narrow, and `solve` factorises them in that order. `network.envelope_work` counts the multiplications that factorisation takes. The engine's validator refuses a network whose work exceeds 8 million (D96): this is about twice the work of EPANET's largest example network.
* No table, migration or new screen was needed.

## Limits

* Pumps, valves and check valves are refused. A network with them is designed without them (a pumping main as a transmission main, WAT-010), or in EPANET. They wait for an extended period simulation (WAT-041), which can take pumps with their curves from the pump selection's kernel (WAT-050, note 56).
* The design solves one steady state, at the period of greatest demand. Tanks are taken at their lowest levels, not filled and drawn through the day. Patterns are read only to find the peak.
* Only Hazen-Williams is taken. A file worked by Darcy-Weisbach or Chezy-Manning is refused (a later item).
* Minor losses, emitters, controls and rules, water quality and energy are left out, each with a note. The export writes none of them.
* Limits: 20 reservoirs, 3,000 junctions, 4,000 pipes, and 8 million multiplications to solve. A larger network, or one of many long loops, is divided into zones, each fed by its own reservoirs, and each zone designed as a network of its own.
* The export writes the draws at the peak. EPANET runs that one state; patterns for the day are the user's to add.
* EPANET's Hazen-Williams constant is 10.67 in SI units; the engine's, from V = 0.849 C R^0.63 S^0.54, is 10.68. EPANET's losses are therefore about 0.1 per cent lower, and the comparisons allow for it.

## Tests

* Hand check `tests/handcheck/check_epanet.py` (222 values), by other routes than the module's:
  * the units of flow from their definitions: the US gallon is 231 cubic inches, the inch 25.4 mm, the imperial gallon 4.546 09 litres, the acre-foot 43,560 cubic feet;
  * the hand-written US file, read by the check's own reader (sections found by a regular expression):
    * each junction's demand at every hour of the 48-hour simulation;
    * the hour of the greatest total;
    * those draws against EPANET 2.2's own;
  * the tank's level, the levels and lengths in feet, the bores in inches, and the closed pipes, with the last word holding;
  * the worked example written: each junction's draw from the check's own table of peak factors, the reservoir, each pipe's length, bore and C, the options, and each node's place.
* Hand check `tests/handcheck/check_distribution.py`, extended to engine 1.1.0: 24 networks, 9,932 values. The new cases are:
  * draws entered at three junctions, one of them an inflow;
  * every draw entered;
  * draws that move the population drawing by population into another band of the peak factor;
  * pipes of their own C;
  * text IDs.
* `tests/unit/test_epanet.py` (55 tests):
  * lines and times read as EPANET reads them; each unit of flow; a file without units;
  * the period of greatest demand, by the pattern's start and the multiplier; demands by category; a tank;
  * the hand-written US file against EPANET 2.2: draws within 0.6 mL/s, heads within a centimetre; and what it leaves out;
  * a grid of 144 junctions and 266 pipes against EPANET 2.2: heads within 0.2 per cent of the head lost;
  * a network written reads back the same; nodes laid out where the map has none;
  * each refusal; more items than the design takes; a long import note cut to its limit.
* `tests/unit/test_distribution.py` (50 tests):
  * draws entered and an inflow; pipes of their own C, and IDs that name them throughout;
  * text IDs and an import shown as entered; a long list naming its first twenty;
  * a town at the limits (20 reservoirs, 3,000 junctions, 4,000 pipes) solved in the request, in about 2 s here;
  * a network of many long loops refused;
  * the envelope's work for a chain, a ring and a star;
  * the report's inputs, without the map.
* `tests/api/test_water.py`: a network is read from an EPANET file and written as one through the endpoints, on SQLite and PostgreSQL. The test covers:
  * the formats listed;
  * refusals as 422 with their reasons;
  * a format or element that has none, not found;
  * a design saved from the inputs read, written, read back, revised, and a revision written;
  * another organisation's design not found.
* Client `src/components/network.test.tsx` (9 tests):
  * text cells and their validation; old numbered nodes;
  * paging, the Show row button and Add row;
  * results paged and printed whole; the print's inputs;
  * a file's text read; an import accepted, refused or too large; the dialog.
* Fixtures in `tests/fixtures/epanet/`: EPANET 2.2's results, written by `generate.py` with the toolkit bundled in the wntr package (a tool used to write them, not a dependency of the project).
* The walkthrough:
  * writes the network as an EPANET file and checks its sections;
  * reads zone 2 from a file and checks the dialog;
  * makes its two small pipes DN 150 and saves it as R1.

  Screenshot: `docs/screenshots/epanet-import.png`.
