"""The Word report and its pictures (PLAT-016): for every element, the content the PDF report has, read back from the file; and the PDF
report's tables of results laid out so that none of their figures runs out of its cell."""

import io

import pytest
from docx import Document
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth

from app.modules.structural.domain.registry import ELEMENTS
from app.modules.structural.exports import pdf_report
from app.modules.structural.exports.docx_report import build_docx
from app.modules.structural.exports.raster import DPI, chart_png, view_png
from app.modules.structural.service import calculate

META = {"organization": "Sahyadri Consultants", "project": "Ward 12 Community Hall", "job": "SC-1201", "client": "Rajkot Municipal Corporation",
        "calculation": "RCC element X1", "revision": "R2", "designed": "Asha Kulkarni", "checked": "Vikram Rao", "date": "07 Dec 2026",
        "footer": "CivilLabPro OS  |  engine  |  design 0123abcd  |  R2 superseded by R3 on 08 Dec 2026"}


def _report(element_type: str, inputs: dict | None = None):
    spec = ELEMENTS[element_type]
    normalised, result = calculate(element_type, inputs or {})
    return Document(io.BytesIO(build_docx(META, normalised, spec.input_schema(), result))), result


@pytest.mark.parametrize("element_type", sorted(ELEMENTS))
def test_every_element_reports_in_word_what_the_pdf_has(element_type):
    doc, result = _report(element_type)
    sec = doc.sections[0]
    assert (round(sec.page_width.mm), round(sec.page_height.mm), round(sec.left_margin.mm)) == (210, 297, 15)
    block = sec.header.tables[0]
    assert [block.cell(r, c).text.split("\n") for r, c in ((0, 0), (1, 2), (2, 1))] == [
        ["ORGANISATION", "Sahyadri Consultants"], ["REV.", "R2"], ["CHECKED", "Vikram Rao"]]
    footer = sec.footer.paragraphs[0]
    assert footer.text.startswith(META["footer"] + "\tPage ") and footer._p.xml.count("<w:fldSimple ") == 2  # Page n of m, filled by Word

    body = "\n".join(p.text for p in doc.paragraphs)
    assert body.startswith("RCC element X1\nDesign basis: ") and f"({result['checks_passed']} of {result['checks_total']} checks)" in body
    cells = [c.text for t in doc.tables for row in t.rows for c in row.cells]
    items = [it for s in result["sheet"]["sections"] for it in s["items"]]
    checks = [it for it in items if it["kind"] == "check"]
    assert [c for c in cells if c in ("OK", "Not OK")] == ["OK" if it["ok"] else "Not OK" for it in checks]  # every verdict, in order
    assert all(s["title"] in cells for s in result["sheet"]["sections"]) and all(k["label"] in cells for k in result["key_results"])
    codes = ("IS ", "CPHEEO ")
    assert sum(1 for c in cells if c.startswith(codes)) >= sum(1 for it in items if it["ref"].startswith(codes))  # every clause reference
    if result.get("bbs"):
        assert f"{result['bbs']['total_weight_kg']:.2f}" in cells and all(it["mark"] in cells for it in result["bbs"]["items"])
    assert all(ln["label"] in cells for ln in (result.get("quantities") or {}).get("lines") or [])  # a design's own lines (D104)
    pictures = len((result.get("drawing") or {}).get("views", [])) + len(result.get("charts") or [])  # a calculation has no drawing
    assert len(doc.inline_shapes) == pictures > 0


def test_calculation_markup_becomes_subscripts_powers_and_signs():
    doc, _ = _report("beam")
    runs = [r for t in doc.tables for row in t.rows for c in row.cells for p in c.paragraphs for r in p.runs]
    assert any(r.font.subscript and r.text == "ck" for r in runs)  # f_ck
    assert any(r.font.superscript and r.text == "2" for r in runs)  # mm^2
    text = "".join(r.text for r in runs)
    assert "τ" in text and "≤" in text and "×" in text  # tau, <=, x as a product
    assert "f_ck" not in text and "<=" not in text and "tau_" not in text
    doc, _ = _report("treatment_plant")
    runs = [r for t in doc.tables for row in t.rows for c in row.cells for p in c.paragraphs for r in p.runs]
    assert any(r.font.superscript and r.text == "1/3" for r in runs) and "^(1/3)" not in "".join(r.text for r in runs)  # a root as a power


def test_a_stopped_calculation_still_reports_its_stop_and_the_checks_it_reached():
    doc, result = _report("beam", {"width_mm": 150, "depth_mm": 200, "dead_load_kn_m": 80})
    assert result["status"] in ("stopped", "not_ok")
    body = "\n".join(p.text for p in doc.paragraphs)
    assert ("Calculation stopped" if result["status"] == "stopped" else "Not OK: see the checks marked below") in body
    if result.get("stop_message"):
        assert result["stop_message"] in body


def test_pictures_are_to_scale_at_200_dpi():
    _, result = calculate("beam", {})
    view = result["drawing"]["views"][0]
    png, w, h = view_png(view, 200, 300)
    img = Image.open(io.BytesIO(png))
    assert [round(d) for d in img.info["dpi"]] == [DPI, DPI]
    assert abs(img.width - w * DPI / 72) <= 1 and abs(img.height - h * DPI / 72) <= 1
    x0, y0, x1, y1 = view["bounds"]
    assert w / h == pytest.approx((x1 - x0) / (y1 - y0), rel=1e-6) and (w == pytest.approx(200) or h == pytest.approx(300))
    reds = sum(n for n, (r, g, b) in img.convert("RGB").getcolors(1 << 24) if r > 150 and g < 90 and b < 90)
    assert reds > 100  # the bars, in the rebar layer's red


def test_turned_text_reads_upwards_and_charts_draw_their_series():
    view = {"bounds": [0, 0, 100, 100], "items": [{"t": "text", "layer": "text", "x": 50, "y": 50, "h": 8, "anchor": "middle", "rot": 90,
                                                   "text": "3600 clear span"}]}
    img = Image.open(io.BytesIO(view_png(view, 100, 100)[0])).convert("L")
    left, top, right, bottom = Image.eval(img, lambda v: 255 if v < 128 else 0).getbbox()
    assert bottom - top > 3 * (right - left)  # taller than wide: turned, not written across

    _, result = calculate("column", {})
    chart = result["charts"][0]
    img = Image.open(io.BytesIO(chart_png(chart, 400, 220))).convert("RGB")
    assert abs(img.width - 400 * DPI / 72) <= 1 and abs(img.height - 220 * DPI / 72) <= 1
    blues = sum(n for n, (r, g, b) in img.getcolors(1 << 24) if b > 180 and r < 90)
    oranges = sum(n for n, (r, g, b) in img.getcolors(1 << 24) if r > 200 and 80 < g < 130 and b < 80)
    assert blues > 200 and oranges > 20  # the capacity curve and the design points


def test_a_chart_against_the_years_keeps_each_methods_colour_and_wraps_its_legend():
    from app.modules.structural.exports import chart_layout as cl

    _, result = calculate("population_forecast", {})
    chart = result["charts"][0]
    f = cl.frame(chart, 480, 260)
    assert f.x_ticks()[0] >= 1960 and all(t == round(t) for t in f.x_ticks())  # the year axis starts near the census, not at nought
    assert cl.tick_text(1980.0, chart["x"]) == "1980" and cl.tick_text(0.25, chart["y"]) == "0.25" and cl.axis_label(chart["x"]) == "Year"
    rows = {y for _, _, y in f.legend}
    assert len(f.legend) == len(chart["series"]) and len(rows) > 1  # eight entries do not fit on one line: they wrap
    assert min(rows) > f.bottom + f.ph  # above the plot's top (y counts upwards)
    colours = [cl.series_colour(i, s) for i, s in enumerate(chart["series"])]
    assert colours[0] == cl.INK_MUTED and colours[1:6] == list(cl.SLOTS) and colours[6] == colours[7] == cl.INK_STRONG
    assert cl.dashes([(0, 0), (10, 0)]) and all(len(seg) == 2 for seg in cl.dashes([(0, 0), (10, 0)]))
    img = Image.open(io.BytesIO(chart_png(chart, 480, 260))).convert("RGB")
    greens = sum(n for n, (r, g, b) in img.getcolors(1 << 24) if g > 150 and r < 60 and 120 < b < 220)
    assert greens > 50  # the geometrical increase, in the third slot'


def test_labels_of_points_close_together_are_drawn_on_the_side_given_or_not_at_all():
    from app.modules.structural.exports import chart_layout as cl

    _, result = calculate("pump_selection", {})
    head, efficiency = result["charts"][0], result["charts"][1]
    points = next(s for s in head["series"] if s.get("labels"))
    assert [p and p[2] for p in cl.label_places(cl.frame(head, 480, 260), points)] == ["end", "start", "end", "start"]  # each level
    points = efficiency["series"][-1]
    assert [p and p[2] for p in cl.label_places(cl.frame(efficiency, 480, 260), points)] == ["end", None, None, "start"]  # the ends
    two = {"name": "Design forces", "kind": "point", "points": [[90, 1200], [90, 1200]], "labels": ["Case 1", "Case 2"]}
    assert [p and p[:2] for p in cl.label_places(cl.frame({**head, "series": [two]}, 480, 260), two)] == [(4.0, 3), (4.0, 10)]  # stacked
    assert chart_png(efficiency, 480, 260)[:4] == b"\x89PNG"
    edge = {**two, "points": [[10, 1200], [90, 1200]], "labels": ["Case 1", "Case 2"]}  # Case 2 at the axis's end, on a narrow chart
    assert [p and p[2] for p in cl.label_places(cl.frame({**head, "series": [edge]}, 160, 120), edge)] == ["start", "end"]


def test_an_axis_with_ticks_of_its_own_ticks_there():
    from app.modules.structural.exports import chart_layout as cl

    _, result = calculate("transmission_main", {})
    cost = next(c for c in result["charts"] if c["id"] == "cost")
    f = cl.frame(cost, 480, 260)
    assert f.x_ticks() == [500, 600, 700, 800] and (f.xmin, f.xmax) == (500, 800)  # the diameters offered, not 480 to 800 in eighties
    gradient = cl.frame(result["charts"][0], 480, 260)
    assert gradient.x_ticks() == [0, 800, 1600, 2400, 3200, 4200] and gradient.xmax == 4200  # the points of the route
    many = {**result["charts"][0], "x": {"label": "Chainage", "unit": "m"}}
    assert cl.frame(many, 480, 260).xt == () and cl.frame(many, 480, 260).x_ticks()[0] == 0  # none of its own: round steps from nought
    assert chart_png(cost, 480, 260)[:4] == b"\x89PNG"  # the Word picture draws it


def test_a_reports_columns_are_equal_unless_one_needs_more_of_the_page():
    widths = pdf_report.column_widths
    assert widths([10, 20, 30], 90) == [30, 30, 30]  # all fit their shares: equal, as before
    got = widths([60, 20, 20, 20], 200)
    assert got[0] == 60 and got[1:] == pytest.approx([140 / 3] * 3)  # the wide one as it needs, the rest share what is left
    assert widths([100, 100, 40], 180) == [70, 70, 40]  # too little room: the narrow one at its need, the wide ones share the rest
    assert widths([100, 100, 100], 180) == [60, 60, 60]  # no room anywhere: in proportion to the needs
    for needs in ([5, 80, 5, 5, 5, 60], [45, 45, 45, 1], [30] * 7):
        got = widths(needs, 200)
        assert sum(got) == pytest.approx(200) and all(g >= min(n, 200 / len(needs)) - 1e-9 for g, n in zip(got, needs, strict=True))


@pytest.mark.parametrize("element_type", sorted(ELEMENTS))
def test_no_figure_of_a_table_of_results_runs_out_of_its_cell_in_the_pdf(element_type):
    """Each text of the sheet's tables of results (measured every one, where the report measures only the longest) and each heading's
    word within its column of the PDF's table, for every element's worked example, when the table's texts fit the page at all."""
    _, result = calculate(element_type, {})
    width = A4[0] - 30 * mm
    for it in (it for s in result["sheet"]["sections"] for it in s["items"] if it["kind"] == "table"):
        table = pdf_report._results(it, width)[1]
        body = table._cellvalues[1:]
        words = [[*c["title"].split(), c["unit"] or ""] for c in it["columns"]]  # a heading wraps between its words, not within one
        needs = [max([stringWidth(row[i], pdf_report.REG, 8.5) for row in body] + [stringWidth(w, pdf_report.BOLD, 7.5) for w in words[i]]) + 6
                 for i in range(len(it["columns"]))]
        if sum(needs) <= width:
            assert all(w >= n - 1e-6 for w, n in zip(table._colWidths, needs, strict=True)), it["title"]



def test_the_word_reports_tables_of_results_have_the_pdfs_columns():
    doc, result = _report("sewer_manholes")
    schedule = next(it for s in result["sheet"]["sections"] for it in s["items"] if it["kind"] == "table" and it["title"].startswith("Schedule"))
    table = next(t for t in doc.tables if [c.text.split("\n")[0] for c in t.rows[0].cells] == [c["title"] for c in schedule["columns"]])
    words = [c.width.mm for c in table.rows[1].cells]
    width = A4[0] - 30 * mm
    pdf = [w / width * 180 for w in pdf_report._results(schedule, width)[1]._colWidths]
    assert words == pytest.approx(pdf, abs=0.01) and words[4] > 180 / len(words) + 2  # the chambers wider than an equal share
