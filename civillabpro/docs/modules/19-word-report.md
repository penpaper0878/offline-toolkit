# Module note: the calculation report in Word (PLAT-016)

Built 7 December 2026; released in 0.9.0 on 9 December 2026. Every structural design can now be downloaded as a Word document as well as a PDF. The Word file is for a document to edit, annotate or put into a submission. The PDF stays the issued record.

| Item | State |
|---|---|
| PLAT-016 Word export of reports (python-docx, same generic result) | done |

## Where it is

* **Workspace:** the ribbon's **Report Word** button, beside Report PDF. Like the other exports, it is enabled once the design is issued.
* **Revision history panel:** a Word button on every revision row, beside its PDF.
* **API:**
  * `GET /api/structural/designs/{id}/report.docx`;
  * `GET /api/structural/designs/{id}/revisions/{rev}/report.docx`.

  These use the same permissions, revision snapshots and file names as the PDF, for example `beam_B1_R0_report.docx`. A superseded revision's footer says so, as the PDF's does.

## What it holds

The PDF report's content, in the same order, built from the same generic result (`build_docx(meta, inputs, input_schema, result)`). An element needs nothing of its own: a new element in the registry gets a Word report with no change here.

1. **Page header, on every page:** the title block as a table (organisation, project, job number, calculation, client, revision, designed, checked, date).
2. **Footer, on every page:** the engine and its version, the design's reference and "Page n of m". The page numbers are Word fields, so they stay right after editing.
3. **Basis and verdict.**
4. **Summary:** the key results.
5. **Input data:** in the input schema's groups, with units. The PDF and the Word file share one function, `input_groups`.
6. **Notes for the designer.**
7. **Calculation:**
   * one table per section, with the clause, the working and the result;
   * every check with its verdict, OK in green and Not OK in red;
   * subscripts and superscripts as real Word formatting, and Greek letters and ≤, ≥, × as characters.
8. **Bar bending schedule, with its total, and the quantities.**
9. **Charts and drawings.**

## How it is built

* `exports/docx_report.py` writes the document with python-docx.
  * **Page:** A4, Arial throughout (the theme fonts are removed, so nothing falls back to Calibri).
  * **Tables:**
    * fixed column widths, set on both the cells and the table grid. LibreOffice reads the grid, Word the cells.
    * the header row repeats on a new page, and a row is never split across pages.
* `exports/raster.py` draws the drawings and charts as PNG pictures with Pillow.
  * It follows the PDF's `view_drawing` and `chart_drawing` line for line: the same scale, line weights, colours, text sizes and positions, with the PDF's DejaVu font.
  * Pictures are 200 dots per inch. They are drawn at twice that size and scaled down, so lines are smooth.
  * Reportlab cannot make the pictures itself here. Its raster renderer needs a C extension with no build for Python 3.13, or Cairo.
* **Shared with the PDF:** `pdf_report.fx` turns the result's markup into text. It now takes a `unicode` flag, which the Word report always sets because Arial has the characters. `input_groups` is also shared.

## Dependencies

* **New packages:**
  * `python-docx` 1.2;
  * Pillow, which reportlab already depended on and is now a direct requirement.
* **Desktop bundle:** the PyInstaller spec collects python-docx's template files (`--collect-data docx`).
  * It also places a marker file, `desktop/scripts/docx-parts.txt`, in `docx/parts`. python-docx reads its templates at `docx/parts/../templates`. In the bundle its code is inside the archive, so without the marker `docx/parts` is not a folder on disk.
  * Linux cannot resolve `..` through a folder that does not exist, so the first CI build's Linux smoke test got a 500 for every Word report. Windows resolves the path as text and passed.
  * The bundled server was rebuilt and checked here before the fix went in.
* **Desktop smoke test:** it downloads `report.docx` for every element and checks the file is a zip. Its list of elements now includes the trapezoidal footing.

## Tests

* **Unit, `tests/unit/test_reports.py` (12 tests).** For every element in the registry:
  * the header's title block;
  * the footer's page fields;
  * the verdicts, in the calculation's order;
  * the sections, key results and bar schedule;
  * one picture per chart and drawing.

  Further tests check:
  * the markup (a subscript "ck", a superscript "2", τ, ≤ and ×);
  * a stopped design and a design that is not OK;
  * the picture size and resolution against the PDF's;
  * the drawing's red bars, turned text that is taller than it is wide, and a chart's two series colours.
* **API:**
  * the current and revision downloads, their content type and file name;
  * the header cell, and the pictures in the file;
  * a superseded revision's footer;
  * both paths in the role checks.
* **Client:** the revision panel's Word button.
* **Browser walkthrough:**
  * it downloads the beam's Word report from the ribbon and checks that it holds a document, a page header and pictures;
  * it downloads R0's PDF and Word reports from the revision panel and checks their file names.
* **Desktop smoke test:** run here from the checkout. It made all nine designs (every element, the continuous beam by both methods) and recognised every Word report, 115 to 470 kB each.
* **Reviewed by eye:** the beam, column and continuous beam reports were opened in LibreOffice and read page by page. The title block, subscripts, page numbers, column widths, drawings and charts were all correct.
