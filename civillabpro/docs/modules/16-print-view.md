# Module note: printing a calculation from the browser (UI-012)

Built 7 December 2026; released in 0.9.0 on 9 December 2026. The design workspace is a dock of panels, so printing the page printed the shell. The calculation now prints as a document of its own, from **Print** on the ribbon (Issue group) or Ctrl P. The server's PDF report stays the issued document; the print is for reading on paper and for trials.

| Item | State |
|---|---|
| UI-012 print view of the calculation sheet | done |

## What prints

In this order, on A4 with 12 mm margins, in the light palette whatever the theme:

1. **Title block**: organisation, project, job number, calculation, client, revision, designer, checker, date. This is the PDF report's block.
2. **For a trial**, a boxed line: "Trial calculation, not saved: these inputs are not a revision of record."
3. **Basis**: the design basis, the engine and its version, the verdict, the checks passed and the highest utilisation. A stopped calculation adds its stop message.
4. **Summary**: the key results.
5. **Input data**, grouped and worded as the property grid has them: hidden fields left out, a blank optional field with what blank means, a table one line per row.
6. **The calculation sheet**, with clauses, equations and checks.
7. **The checks**, worst first, from a new page.
8. **The bar bending schedule and the quantities**, where there are any.
9. **The drawings**, each view fitted to 95 mm high, from a new page, with the drawing notes.
10. **The charts** (a column's interaction diagrams, a continuous beam's envelopes) at a fixed width.
11. **A closing line**: who printed it and when, and the engine version, then either "R2 as saved" or "Trial: not a revision of record".

Headings, table rows, input groups and figures are not split across pages.

## Which calculation prints

| State on screen | Prints |
|---|---|
| A saved revision, unchanged | that revision as stored: its inputs, its result as the server saved it (not re-run, so an engine updated since does not change it), its designer, checker and date |
| A new design, or a saved one with changed inputs | a **trial**: the inputs and the live result, "Not saved" as the revision, the printing user as designer, today's date |
| A trial whose inputs are invalid, whose calculation failed, or is still updating | the title block and a notice saying why, instead of results that would not match the inputs |

## How it works

* The print version is rendered only while the browser prints. It is put in the page by the `beforeprint` event (rendered synchronously, so it is there when the page is laid out for print) and removed by `afterprint`.
* It is a portal on `<body>`. The print stylesheet hides everything else and shows it, and gives it the light set of colour tokens. The page margins are white in the dark theme too.
* Ctrl P is handled by the workspace, so the desktop app, which has no print menu, prints the same way.
* Drawings are drawn by `StaticDrawing`, the canvas's primitives without zoom and pan. Charts take a fixed width (`ChartView` with `width`), since a responsive chart has nothing to measure in a page that is not on screen.

## Tests

* Client (`src/components/PrintSheet.test.tsx`, 4):
  * the inputs grouped for print (labels, Yes or No, blanks with their meaning, tables row by row, hidden fields left out);
  * a saved revision's print;
  * a trial's marking;
  * the notice in place of results.
* Walkthrough: prints the saved revision R1 of beam B1 to PDF under print media, checks the title block, and checks the print version leaves the page afterwards.
* Read by eye:
  * a saved beam (9 pages);
  * a trial beam;
  * a trial with invalid inputs (one page, the notice);
  * a column printed from the dark theme (9 pages, with both interaction diagrams).

  Two faults found this way were fixed: black page margins in the dark theme, and a section heading left alone at the foot of a page.
