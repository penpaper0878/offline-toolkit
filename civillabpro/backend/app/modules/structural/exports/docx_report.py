"""Calculation report as a Word document (.docx) for any structural design (PLAT-016).

The PDF report's content, in its order, from the same generic result:
* the title block, in the page header of every page;
* the basis and verdict;
* the summary and the input data;
* the notes for the designer;
* the calculation sheet with its clauses, checks and verdicts;
* the bar bending schedule and the quantities;
* the charts and the drawings.

It is for a document to edit, annotate or put in a submission; the PDF stays the issued record. The text is Arial, which
every office has, with Greek letters and maths signs as characters. Drawings and charts are pictures drawn by
``raster.py`` exactly as the PDF draws them.

The rows of the long tables (the inputs, the tables of results) are written as the document's XML in one piece under a table made
by python-docx, which builds each cell's formatting one element at a time: a network of thousands of pipes took minutes that way
(WAT-040, D96).
"""

from __future__ import annotations

import html
import io
import re
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Mm, Pt, RGBColor
from docx.table import Table, _Cell
from docx.text.paragraph import Paragraph

from app.modules.structural.domain.compare import LINE_DP, line_unit
from app.modules.structural.exports.letterhead import LOGO_PAD_MM, LOGO_PANEL_MM, address_line, logo_fit
from app.modules.structural.exports.pdf_report import fmt, fx, input_groups, results_widths, schedule_table
from app.modules.structural.exports.raster import chart_png, view_png

FONT = "Arial"
INK, MUTED, OK, BAD, AMBER = (RGBColor.from_string(c) for c in ("1B2430", "5B6675", "1A7F4B", "B42318", "9A6700"))
RULE, BAND = "C9D0D9", "EEF1F5"
TEXT_WIDTH = 180.0  # mm: A4 less 15 mm margins
PT_MM = 25.4 / 72

_TOKENS = re.compile(r"(</?sub>|</?super>|</?b>)")
_NOT_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")  # characters XML cannot hold


def _runs_xml(markup: str, *, size: float = 8.5, colour: RGBColor = INK, bold: bool = False, italic: bool = False) -> str:
    """``_runs`` as the document's XML: the same runs, for the rows written in one piece."""
    out = []
    sub = sup = b = False
    for token in _TOKENS.split(markup):
        if token in ("<sub>", "</sub>"):
            sub = token == "<sub>"
        elif token in ("<super>", "</super>"):
            sup = token == "<super>"
        elif token in ("<b>", "</b>"):
            b = token == "<b>"
        elif token:
            va = '<w:vertAlign w:val="subscript"/>' if sub else '<w:vertAlign w:val="superscript"/>' if sup else ""
            out.append(f'<w:r><w:rPr>{"<w:b/>" if bold or b else ""}{"<w:i/>" if italic else ""}<w:color w:val="{colour}"/>'
                       f'<w:sz w:val="{round(size * 2)}"/>{va}</w:rPr>'
                       f'<w:t xml:space="preserve">{xml_escape(_NOT_XML.sub("", html.unescape(token)))}</w:t></w:r>')
    return "".join(out)


def _p_xml(markup: str = "", *, align: str | None = None, **kw: Any) -> str:
    """A paragraph of a cell with no space before or after, as ``_cell`` and ``_para`` make one."""
    jc = f'<w:jc w:val="{align}"/>' if align else ""
    return f'<w:p><w:pPr><w:spacing w:before="0" w:after="0"/>{jc}</w:pPr>{_runs_xml(markup, **kw)}</w:p>'


def _rows_xml(widths: list[float], rows: list[list[str]]) -> str:
    """Rows that never split across pages, each cell its paragraphs' XML at its column's width."""
    tw = [int(Mm(TEXT_WIDTH * f).twips) for f in widths]
    return "".join("<w:tr><w:trPr><w:cantSplit/></w:trPr>" + "".join(
        f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/></w:tcPr>{cell or _p_xml()}</w:tc>' for w, cell in zip(tw, row, strict=True))
        + "</w:tr>" for row in rows)


def _append_rows(t: Table, widths: list[float], rows: list[list[str]]) -> None:
    """Add the rows to the table, parsed in one piece."""
    if rows:
        for tr in list(parse_xml(f"<w:tbl {nsdecls('w')}>{_rows_xml(widths, rows)}</w:tbl>")):
            t._tbl.append(tr)


def _runs(p: Paragraph, markup: str, *, size: float = 8.5, colour: RGBColor = INK, bold: bool = False, italic: bool = False) -> None:
    """Append ``fx`` markup (subscripts, powers, bold) to a paragraph as runs."""
    sub = sup = b = False
    for token in _TOKENS.split(markup):
        if token in ("<sub>", "</sub>"):
            sub = token == "<sub>"
        elif token in ("<super>", "</super>"):
            sup = token == "<super>"
        elif token in ("<b>", "</b>"):
            b = token == "<b>"
        elif token:
            r = p.add_run(html.unescape(token))
            r.font.size, r.font.color.rgb, r.font.bold, r.font.italic = Pt(size), colour, bold or b, italic
            if sub:  # one attribute (w:vertAlign) holds both: setting the other, even to None, would clear it
                r.font.subscript = True
            elif sup:
                r.font.superscript = True


def _md(text: str, prose: bool = True) -> str:
    """Calculation-sheet markup as runs' markup, with Unicode Greek letters and signs."""
    return fx(text, prose=prose, unicode=True)


def _para(container: Any, markup: str = "", *, size: float = 8.5, colour: RGBColor = INK, bold: bool = False, italic: bool = False,
          align: WD_ALIGN_PARAGRAPH | None = None, after: float = 0.0, keep: bool = False) -> Paragraph:
    p = container.add_paragraph()
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(0), Pt(after)
    if align is not None:
        p.alignment = align
    if keep:
        p.paragraph_format.keep_with_next = True
    _runs(p, markup, size=size, colour=colour, bold=bold, italic=italic)
    return p


def _cell(cell: _Cell, markup: str = "", *, align: WD_ALIGN_PARAGRAPH | None = None, **kw: Any) -> Paragraph:
    """Write into a table cell's first paragraph (a new cell has one, empty)."""
    p = cell.paragraphs[0]
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(0), Pt(0)
    if align is not None:
        p.alignment = align
    _runs(p, markup, **kw)
    return p


def _gap(container: Any, height: float = 4) -> None:
    """A thin paragraph: air between tables, which Word would otherwise join into one."""
    p = container.add_paragraph()
    p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = Pt(height)  # exact


def _set(el: Any, tag: str, **attrs: str) -> Any:
    child = el.find(qn(tag))
    if child is None:
        child = OxmlElement(tag)
        el.append(child)
    for k, v in attrs.items():
        child.set(qn(f"w:{k}"), v)
    return child


def _borders(table: Table, outer: bool) -> None:
    """Rules below each row (the PDF's look), or a full grid for the title block."""
    pr = table._tbl.tblPr
    b = _set(pr, "w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        on = outer or side in ("bottom", "insideH")
        _set(b, f"w:{side}", val="single" if on else "nil", sz="4", space="0", color=RULE)
    mar = _set(pr, "w:tblCellMar")
    for side, w in (("top", "40"), ("bottom", "40"), ("left", "70"), ("right", "70")):
        _set(mar, f"w:{side}", w=w, type="dxa")


def _table(container: Any, rows: int, widths: list[float], *, header: bool = True, outer: bool = False) -> Table:
    """A table of fixed column widths (fractions of the text width); the header row is shaded and repeats on each page,
    and no row splits across pages."""
    # A header's table needs its width; the body's takes the text width.
    t = container.add_table(rows, len(widths)) if hasattr(container, "sections") else container.add_table(rows, len(widths), Mm(TEXT_WIDTH))
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    t.autofit = False
    _borders(t, outer)
    for col, frac in zip(t.columns, widths, strict=True):  # the grid, which LibreOffice reads; Word reads the cells' own widths
        col.width = Mm(TEXT_WIDTH * frac)
    for row in t.rows:
        _set(row._tr.get_or_add_trPr(), "w:cantSplit")
        for cell, frac in zip(row.cells, widths, strict=True):
            cell.width = Mm(TEXT_WIDTH * frac)
    if header:
        _set(t.rows[0]._tr.get_or_add_trPr(), "w:tblHeader")
        for cell in t.rows[0].cells:
            _set(cell._tc.get_or_add_tcPr(), "w:shd", val="clear", color="auto", fill=BAND)
    return t


def _head_row(t: Table, markup: str) -> None:
    """A group or section title across the whole first row."""
    merged = t.rows[0].cells[0].merge(t.rows[0].cells[-1])
    for extra in merged.paragraphs[1:]:  # the merged cells' empty paragraphs
        extra._p.getparent().remove(extra._p)
    _cell(merged, markup, bold=True, size=8, colour=MUTED)


def _heading(doc: Any, text: str) -> Paragraph:
    p = doc.add_paragraph(style="Heading 2")
    _runs(p, html.escape(text), size=10.5, bold=True)
    return p


def _field(p: Paragraph, instr: str, size: float) -> None:
    """A field Word fills in (PAGE, NUMPAGES)."""
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), instr)
    run = OxmlElement("w:r")
    rpr = _set(run, "w:rPr")
    _set(rpr, "w:sz", val=str(round(size * 2)))
    _set(rpr, "w:color", val=str(MUTED))
    text = OxmlElement("w:t")
    text.text = "1"
    run.append(text)
    fld.append(run)
    p._p.append(fld)


def _arial(rpr: Any) -> None:
    """Arial for every script, and no theme font, which would win over it."""
    fonts = _set(rpr, "w:rFonts")
    for attr in list(fonts.attrib):
        if attr.endswith("Theme"):
            del fonts.attrib[attr]
    for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
        fonts.set(qn(f"w:{attr}"), FONT)


def _styles(doc: Any) -> None:
    defaults = doc.styles.element.find(qn("w:docDefaults"))
    if defaults is not None:
        _arial(_set(_set(defaults, "w:rPrDefault"), "w:rPr"))
    normal = doc.styles["Normal"]
    normal.font.size, normal.font.color.rgb = Pt(8.5), INK
    _arial(normal.element.get_or_add_rPr())
    normal.paragraph_format.space_after = Pt(3)
    h2 = doc.styles["Heading 2"]
    h2.font.size, h2.font.bold, h2.font.color.rgb, h2.font.italic = Pt(10.5), True, INK, False
    _arial(h2.element.get_or_add_rPr())
    h2.paragraph_format.space_before, h2.paragraph_format.space_after = Pt(8), Pt(4)
    h2.paragraph_format.keep_with_next = True


def _page(doc: Any, meta: dict[str, Any]) -> None:
    """A4, the title block in the header and the footer line with "Page n of m", on every page. The organisation's logo takes a
    panel at the left of the title block, and its address and contact a line above the footer (PLAT-017), as in the PDF."""
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin = sec.right_margin = Mm(15)
    sec.top_margin, sec.bottom_margin = Mm(36), Mm(16)
    sec.header_distance, sec.footer_distance = Mm(10), Mm(8)
    rows = [
        [("Organisation", meta["organization"]), ("Project", meta["project"]), ("Job no.", meta["job"])],
        [("Calculation", meta["calculation"]), ("Client", meta["client"]), ("Rev.", meta["revision"])],
        [("Designed", meta["designed"]), ("Checked", meta["checked"]), ("Date", meta["date"])],
    ]
    header = sec.header
    header.is_linked_to_previous = False
    logo = meta.get("logo")
    panel = LOGO_PANEL_MM / TEXT_WIDTH if logo else 0.0
    tb = _table(header, 3, ([panel] if logo else []) + [f * (1 - panel) for f in (0.40, 0.40, 0.20)], header=False, outer=True)
    first = 1 if logo else 0
    for r, row in enumerate(rows):
        for c, (label, value) in enumerate(row):
            cell = tb.cell(r, first + c)
            _cell(cell, html.escape(label.upper()), size=6, colour=MUTED)
            _para(cell, html.escape(value), size=8.5, bold=True)
    if logo:
        box = tb.cell(0, 0).merge(tb.cell(2, 0))
        for extra in box.paragraphs[1:]:  # the merged cells' empty paragraphs
            extra._p.getparent().remove(extra._p)
        box.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        w, h = logo_fit(logo, LOGO_PANEL_MM - 2 * LOGO_PAD_MM, 15.0)  # the three rows are about 19 mm high in Word
        p = _cell(box, align=WD_ALIGN_PARAGRAPH.CENTER)
        p.add_run().add_picture(io.BytesIO(logo), width=Mm(w), height=Mm(h))
    # The table goes before the header's own paragraph, which stays (a header ends with a paragraph) but takes no room.
    last = header.paragraphs[0]
    last._p.addprevious(tb._tbl)
    last.paragraph_format.space_before = last.paragraph_format.space_after = Pt(0)
    last.paragraph_format.line_spacing = Pt(2)
    footer = sec.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    p.style = doc.styles["Normal"]  # the template's footer style has centre and right tabs for Letter paper
    line = address_line(meta)
    if line:
        above = p.insert_paragraph_before(style=doc.styles["Normal"])
        above.paragraph_format.space_before = above.paragraph_format.space_after = Pt(0)
        _runs(above, html.escape(line), size=6.5, colour=MUTED)
    p.paragraph_format.tab_stops.add_tab_stop(Mm(TEXT_WIDTH), WD_TAB_ALIGNMENT.RIGHT)
    _runs(p, html.escape(meta["footer"]) + "\t", size=7, colour=MUTED)
    _runs(p, "Page ", size=7, colour=MUTED)
    _field(p, "PAGE", 7)
    _runs(p, " of ", size=7, colour=MUTED)
    _field(p, "NUMPAGES", 7)


def _picture(doc: Any, png: bytes, width_mm: float) -> None:
    doc.add_picture(io.BytesIO(png), width=Mm(width_mm))
    doc.paragraphs[-1].paragraph_format.space_after = Pt(6)


def _lines(doc: Any, items: list[dict[str, Any]], title: str | None) -> None:
    """Steps and checks of the calculation sheet, a row each, under the section's title where they begin it."""
    if title is None:
        _gap(doc, 2)  # after a table of results, which Word would otherwise join to this one
    widths = [0.20, 0.58, 0.22]
    t = _table(doc, 1 if title is not None else 0, widths, header=title is not None)
    if title is not None:
        _head_row(t, html.escape(title))
    rows = []
    for it in items:
        ref = _p_xml(html.escape(it["ref"]), size=7.5, colour=MUTED)
        if it["kind"] == "step":
            body = _p_xml(_md(it["title"]))
            if it["eq"]:
                body += _p_xml(_md(it["eq"], prose=False) + (f" = {_md(it['sub'], prose=False)}" if it["sub"] else ""), italic=True)
            elif it["sub"]:
                body += _p_xml(_md(it["sub"], prose=False), italic=True)
            value = _p_xml(f"<b>{html.escape(fmt(it['value'], it['dp']))}</b> {_md(it['unit'], prose=False)}", align="right")
        else:
            util = f" (utilisation {it['util']:.2f})" if it["util"] is not None else ""
            sign = "≤" if it["op"] == "<=" else "≥"
            line = (f"{_md(it['lhs_label'], prose=False)} = {fmt(it['lhs'], it['dp'])} {sign} "
                    f"{_md(it['rhs_label'], prose=False)} = {fmt(it['rhs'], it['dp'])} {_md(it['unit'], prose=False)}{util}")
            body = _p_xml(f"<b>Check:</b> {_md(it['title'])}") + _p_xml(line, italic=True)
            value = _p_xml("OK" if it["ok"] else "Not OK", bold=True, colour=OK if it["ok"] else BAD, align="right")
        rows.append([ref, body, value])
    _append_rows(t, widths, rows)


def _results(doc: Any, table: dict[str, Any]) -> None:
    """A table of results of the calculation sheet (the nodes or pipes of a network): its title with its clause, then a column for
    each figure, headed by its title and unit and repeated on each page; numbers to their decimals, a dash for none."""
    _gap(doc, 2)
    p = _para(doc, _md(table["title"]), keep=True, after=2)
    _runs(p, html.escape(f' [{table["ref"]}]'), colour=MUTED)
    cols = table["columns"]
    texts = [[fmt(v, col["dp"]) for v, col in zip(row, cols, strict=True)] for row in table["rows"]]
    across = TEXT_WIDTH * 72 / 25.4  # points
    widths = [w / across for w in results_widths(cols, texts, across)]  # the PDF's columns, measured in its larger type
    t = _table(doc, 1, widths)
    for cell, col in zip(t.rows[0].cells, cols, strict=True):
        _cell(cell, html.escape(col["title"]), bold=True, size=7.5, colour=MUTED, align=WD_ALIGN_PARAGRAPH.RIGHT)
        if col["unit"]:
            _para(cell, _md(col["unit"], prose=False), size=7.5, colour=MUTED, align=WD_ALIGN_PARAGRAPH.RIGHT)
    _append_rows(t, widths, [[_p_xml(html.escape(text), size=8, align="right") for text in row] for row in texts])


def build_docx(meta: dict[str, Any], inputs: dict[str, Any], input_schema: dict[str, Any], result: dict[str, Any]) -> bytes:
    """Render the report. ``meta`` holds the title-block strings, as for the PDF."""
    doc = Document()
    _styles(doc)
    _page(doc, meta)
    props = doc.core_properties
    props.title, props.author, props.subject = f"{meta['calculation']} - {meta['project']}", meta["designed"], "Structural design calculation"
    props.comments = meta["footer"]

    status, colour = {"ok": ("All checks OK", OK), "not_ok": ("Not OK: see the checks marked below", BAD), "stopped": ("Calculation stopped", BAD)}[
        result["status"]]
    _para(doc, html.escape(meta["calculation"]), size=13, bold=True, after=2)
    p = _para(doc, html.escape(f'Design basis: {", ".join(result["code_basis"])}. Engine {result["element_type"]} {result["engine_version"]}. '))
    _runs(p, status, bold=True, colour=colour)
    _runs(p, f' ({result["checks_passed"]} of {result["checks_total"]} checks).')
    if result.get("stop_message"):
        _para(doc, html.escape(result["stop_message"]), colour=BAD)

    if result["key_results"]:
        _heading(doc, "Summary")
        t = _table(doc, 1 + len(result["key_results"]), [0.45, 0.35, 0.20])
        for c, h in enumerate(("Result", "Value", "")):
            _cell(t.cell(0, c), h, bold=True, size=8, colour=MUTED)
        for r, k in enumerate(result["key_results"], 1):
            _cell(t.cell(r, 0), html.escape(k["label"]))
            _cell(t.cell(r, 1), html.escape(fmt(k["value"], k["dp"])), bold=True)
            _cell(t.cell(r, 2), _md(k["unit"], prose=False))

    _heading(doc, "Input data")
    for group, rows in input_groups(input_schema, inputs):
        widths = [0.45, 0.35, 0.20]
        t = _table(doc, 1, widths)
        _head_row(t, html.escape(group))
        _append_rows(t, widths, [[_p_xml(_md(title)), "".join(_p_xml(html.escape(line)) for line in lines),
                                  _p_xml(_md(unit, prose=False) if unit else "")] for title, lines, unit in rows])
        _gap(doc)

    flags = result["sheet"]["flags"]
    if flags:
        _heading(doc, "Notes for the designer")
        for flag in flags:
            p = _para(doc, f'<b>{flag["level"].capitalize()}:</b> ', colour={"error": BAD, "warning": AMBER, "info": MUTED}[flag["level"]])
            _runs(p, html.escape(flag["message"]))
            if flag["ref"]:
                _runs(p, html.escape(f' [{flag["ref"]}]'), colour=MUTED)

    _heading(doc, "Calculation")
    for section in result["sheet"]["sections"]:
        # the lines between the tables of results, each run a table of its own, the first under the section's title
        runs: list[Any] = []
        for it in section["items"]:
            if it["kind"] == "table":
                runs.append(it)
            elif runs and isinstance(runs[-1], list):
                runs[-1].append(it)
            else:
                runs.append([it])
        if not runs or not isinstance(runs[0], list):
            runs.insert(0, [])
        for n, run in enumerate(runs):
            if isinstance(run, dict):
                _results(doc, run)
            else:
                _lines(doc, run, section["title"] if n == 0 else None)
        _gap(doc)


    bbs = result.get("bbs")
    if bbs:
        heading, lines, heads, rows, widths = schedule_table(bbs)
        _heading(doc, heading)
        for line in lines:
            _para(doc, html.escape(line))
        dims = heads.index("Dimensions (mm)")
        t = _table(doc, 1 + len(rows), widths)
        for c, h in enumerate(heads):
            _cell(t.cell(0, c), h, bold=True, size=7.5, colour=MUTED, align=WD_ALIGN_PARAGRAPH.CENTER)
        for r, row in enumerate(rows[:-1], 1):
            for c, v in enumerate(row):
                _cell(t.cell(r, c), html.escape(v), size=7.5 if c in (2, dims) else 8.5,
                      align=WD_ALIGN_PARAGRAPH.RIGHT if c > dims else WD_ALIGN_PARAGRAPH.CENTER if 3 <= c < dims else None)
        last = len(rows)
        _cell(t.cell(last, 1), "Total", bold=True)
        _cell(t.cell(last, len(heads) - 1), rows[-1][-1], bold=True, align=WD_ALIGN_PARAGRAPH.RIGHT)
        for note in bbs["notes"]:
            _para(doc, html.escape(note), size=7.5, colour=MUTED)

    q = result.get("quantities")
    if q:
        _heading(doc, "Quantities")
        rows: list[tuple[str, str, str]] = []
        if q.get("concrete_m3") is not None:  # a member's
            rows += [("Concrete", f"{q['concrete_m3']:.3f}", "m3"), ("Formwork", f"{q['formwork_m2']:.2f}", "m2"), ("Reinforcement", f"{q['steel_kg']:.1f}", "kg"),
                     ("Steel per volume of concrete", fmt(q["steel_kg_per_m3"], 1), "kg/m3")]
        rows += [(label, f"{q[key]:.3f}", "m3") for key, label in (("pcc_m3", "Levelling course"), ("excavation_m3", "Excavation"), ("backfill_m3", "Backfill"))
                 if q.get(key) is not None]
        rows += [(html.escape(ln["label"]), fmt(ln["value"], LINE_DP.get(ln["unit"], 3)), line_unit(ln["unit"])) for ln in q.get("lines") or []]  # D104
        t = _table(doc, 1 + len(rows), [0.55, 0.27, 0.18])
        for c, h in enumerate(("Item", "Quantity", "Unit")):
            _cell(t.cell(0, c), h, bold=True, size=8, colour=MUTED)
        for r, (label, value, unit) in enumerate(rows, 1):
            _cell(t.cell(r, 0), label)
            _cell(t.cell(r, 1), value)
            _cell(t.cell(r, 2), _md(unit, prose=False))
        for b in q.get("basis", []):
            _para(doc, html.escape(b), size=7.5, colour=MUTED)

    for i, chart in enumerate(result.get("charts") or []):
        if i == 0:
            _heading(doc, "Charts")
        _para(doc, _md(chart["title"]), bold=True, keep=True, after=2)
        _picture(doc, chart_png(chart, TEXT_WIDTH * 0.75 / PT_MM, 70 / PT_MM), TEXT_WIDTH * 0.75)
        if chart.get("note"):
            _para(doc, html.escape(chart["note"]), size=7.5, colour=MUTED)

    drawing = result.get("drawing")
    if drawing:
        views = drawing["views"]
        for i, view in enumerate(views):
            if i == 0:
                _heading(doc, "Reinforcement details")
            x0, y0, x1, y1 = view["bounds"]
            aspect = (x1 - x0) / max(y1 - y0, 1e-9)
            # as the PDF: a section, a tall elevation, a near-square plan and a long elevation each get the height that suits them
            max_h = 95 if view["id"] == "section" else 120 if aspect < 1 else 110 if aspect < 2 else 60
            _para(doc, html.escape(view["title"]), bold=True, keep=True, after=2)
            png, w_pt, _ = view_png(view, TEXT_WIDTH * (0.55 if view["id"] == "section" else 1.0) / PT_MM, max_h / PT_MM)
            _picture(doc, png, w_pt * PT_MM)
        for note in drawing["notes"]:
            _para(doc, html.escape(note), size=7.5, colour=MUTED)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
