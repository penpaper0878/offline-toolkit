"""A4 calculation report (PDF) for any structural design.

Reads only the generic result structure (key results, calculation sheet, bar
schedule, quantities, drawing model), so every element type prints through the
same code. Each page carries the title block and "Page n of m".
"""

from __future__ import annotations

import html
import io
import re
from pathlib import Path
from typing import Any

from reportlab.graphics.shapes import Circle, Drawing, Group, Line, PolyLine, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Frame,
    KeepTogether,
    LongTable,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.modules.structural.domain.compare import LINE_DP, fmt, input_rows, line_unit
from app.modules.structural.exports import chart_layout as cl
from app.modules.structural.exports.letterhead import LOGO_PAD_MM, LOGO_PANEL_MM, address_line

INK = colors.HexColor("#1b2430")
MUTED = colors.HexColor("#5b6675")
RULE = colors.HexColor("#c9d0d9")
BAND = colors.HexColor("#eef1f5")
OK = colors.HexColor("#1a7f4b")
BAD = colors.HexColor("#b42318")
LAYER_COLOURS = {"concrete": INK, "rebar": colors.HexColor("#b42318"), "stirrup": colors.HexColor("#1f5fbf"),
                 "dimension": MUTED, "text": INK, "support": MUTED, "centerline": MUTED}

_FONT_DIR = Path(__file__).resolve().parents[3] / "assets" / "fonts"


def _register_fonts() -> tuple[str, str, str, bool]:
    """Embed the bundled DejaVu Sans (Greek letters and maths signs print the same on every machine).

    Falls back to the PDF base fonts, with Greek from the Symbol font, if the files are missing.
    """
    regular, bold = _FONT_DIR / "DejaVuSans.ttf", _FONT_DIR / "DejaVuSans-Bold.ttf"
    if regular.exists() and bold.exists():
        pdfmetrics.registerFont(TTFont("CLP-Sans", str(regular)))
        pdfmetrics.registerFont(TTFont("CLP-Sans-Bold", str(bold)))
        pdfmetrics.registerFontFamily("CLP-Sans", normal="CLP-Sans", bold="CLP-Sans-Bold", italic="CLP-Sans", boldItalic="CLP-Sans-Bold")
        return "CLP-Sans", "CLP-Sans-Bold", "CLP-Sans", True
    return "Helvetica", "Helvetica-Bold", "Helvetica-Oblique", False


REG, BOLD, ITAL, UNICODE_FONT = _register_fonts()

BODY = ParagraphStyle("body", fontName=REG, fontSize=8.5, leading=11, textColor=INK)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=7.5, leading=9.5, textColor=MUTED)
H2 = ParagraphStyle("h2", parent=BODY, fontName=BOLD, fontSize=10.5, leading=14, spaceBefore=8, spaceAfter=4, keepWithNext=1)
EQ = ParagraphStyle("eq", parent=BODY, fontName=ITAL, fontSize=8.5, leading=11.5)
EQ_WRAPPED = ParagraphStyle("eq_wrapped", parent=EQ, leading=14)  # room between lines for a subscript above a power
RIGHT = ParagraphStyle("right", parent=BODY, alignment=2)
RESULTS_TITLE = ParagraphStyle("results_title", parent=BODY, spaceBefore=3, spaceAfter=2, keepWithNext=1)  # kept with its table
RESULTS_HEAD = ParagraphStyle("results_head", parent=SMALL, fontName=BOLD, alignment=2)  # a column's title and unit

_GREEK = {"tau": "\u03c4", "gamma": "\u03b3", "eps": "\u03b5", "alpha": "\u03b1"}
_SYMBOL = {"tau": "t", "gamma": "g", "eps": "e", "alpha": "a"}  # the same letters in the PDF base font Symbol


def _greek(name: str, unicode: bool) -> str:
    return _GREEK[name] if unicode else f'<font face="Symbol">{_SYMBOL[name]}</font>'
_SUB = re.compile(r"\b(tau|gamma|eps|[A-Za-z]+)('?)_([A-Za-z0-9]+(?:,[A-Za-z0-9]+)*)('?)")


def fx(text: str, prose: bool = False, unicode: bool = UNICODE_FONT) -> str:
    """Calculation-sheet markup to reportlab paragraph markup (subscripts, powers, Greek letters).

    With ``prose`` (titles, notes) " x " and "sqrt" stay words: "about the x axis" is not a product. ``unicode`` writes
    Greek letters and maths signs as characters (the default when the bundled font is there; always for a Word report).
    """
    t = html.escape(str(text), quote=False)

    def sub(m: re.Match[str]) -> str:
        base = _greek(m.group(1), unicode) if m.group(1) in _GREEK else m.group(1)
        return f"{base}{m.group(2)}<sub>{m.group(3)}</sub>{m.group(4)}"

    t = _SUB.sub(sub, t)
    t = re.sub(r"\bgamma\b", _greek("gamma", unicode), t)
    t = re.sub(r"\^\((\d+/\d+)\)", r"<super>\1</super>", t)  # a root as a power: (V / k)^(1/3)
    t = re.sub(r"\^(-?\d+(?:\.\d+)?)", r"<super>\1</super>", t)  # 10^3, 10^-6
    t = re.sub(r"\^((?:<font[^>]*>[^<]*</font>|[^\s<^()]+)(?:<sub>[^<]*</sub>)?)", r"<super>\1</super>", t)  # ^alpha_n
    t = re.sub(r"\b(mm|m)(2|3)\b", r"\1<super>\2</super>", t)
    if not prose:
        t = t.replace(" x ", " \u00d7 ")
    if unicode:
        t = t.replace("&lt;=", "\u2264").replace("&gt;=", "\u2265")
        if not prose:
            t = t.replace("sqrt", "\u221a")
    return t


_LE, _GE = ("\u2264", "\u2265") if UNICODE_FONT else ("&lt;=", "&gt;=")


def _eq(markup: str, width: float) -> Paragraph:
    """A formula line; one that wraps within the width gets the wider leading, so that a power on its second line does not meet
    a subscript on its first."""
    p = Paragraph(markup, EQ)
    p.wrap(width, 1e6)
    return Paragraph(markup, EQ_WRAPPED) if len(p.blPara.lines) > 1 else p


def _clip(c: canvas.Canvas, text: str, font: str, size: float, width: float) -> str:
    """The text cut to a width, ending in a full stop where it was cut."""
    if c.stringWidth(text, font, size) <= width:
        return text
    while text and c.stringWidth(text + ".", font, size) > width:
        text = text[:-1]
    return text + "."


class _NumberedCanvas(canvas.Canvas):
    """Defers page output so the title block can print the total page count. The title block carries the organisation's
    letterhead (PLAT-017): its logo in a panel at the left, its address and contact on a line above the footer."""

    def __init__(self, *args: Any, title_block: dict[str, Any], labels: dict[str, str] | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._pages: list[dict[str, Any]] = []
        self._tb = title_block
        self._labels = labels or {}  # other names for the calculation, revision, designed and checked boxes (an estimate's, say)
        logo = title_block.get("logo")
        self._logo = ImageReader(io.BytesIO(logo)) if logo else None  # drawn on every page, stored in the file once

    def showPage(self) -> None:  # noqa: N802 (reportlab API)
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            self._title_block(total)
            super().showPage()
        super().save()

    def _title_block(self, total: int) -> None:
        w, h = A4
        x0, x1, top = 15 * mm, w - 15 * mm, h - 10 * mm
        lbl = {"calculation": "Calculation", "revision": "Rev.", "designed": "Designed", "checked": "Checked", **self._labels}
        rows = [
            [("Organisation", self._tb["organization"]), ("Project", self._tb["project"]), ("Job no.", self._tb["job"])],
            [(lbl["calculation"], self._tb["calculation"]), ("Client", self._tb["client"]), (lbl["revision"], self._tb["revision"])],
            [(lbl["designed"], self._tb["designed"]), (lbl["checked"], self._tb["checked"]), ("Date", self._tb["date"])],
        ]
        widths = [0.40, 0.40, 0.20]
        row_h = 7.2 * mm
        self.setStrokeColor(RULE)
        self.setLineWidth(0.6)
        self.rect(x0, top - 3 * row_h, x1 - x0, 3 * row_h)
        g0 = x0  # where the grid of boxes starts: after the logo panel, when there is a logo
        if self._logo is not None:
            g0 = x0 + LOGO_PANEL_MM * mm
            iw, ih = self._logo.getSize()
            k = min((g0 - x0 - 2 * LOGO_PAD_MM * mm) / iw, (3 * row_h - 2 * LOGO_PAD_MM * mm) / ih)
            self.drawImage(self._logo, x0 + (g0 - x0 - iw * k) / 2, top - 3 * row_h + (3 * row_h - ih * k) / 2, iw * k, ih * k, mask="auto")
            self.line(g0, top - 3 * row_h, g0, top)
        for r, row in enumerate(rows):
            y = top - (r + 1) * row_h
            if r:
                self.line(g0, y + row_h, x1, y + row_h)
            x = g0
            for (label, value), frac in zip(row, widths, strict=True):
                cw = frac * (x1 - g0)
                if x > g0:
                    self.line(x, y, x, y + row_h)
                self.setFillColor(MUTED)
                self.setFont(REG, 6)
                self.drawString(x + 1.5 * mm, y + row_h - 2.6 * mm, label.upper())
                self.setFillColor(INK)
                self.setFont(BOLD, 8.5)
                self.drawString(x + 1.5 * mm, y + 1.7 * mm, _clip(self, value, BOLD, 8.5, cw - 3 * mm))
                x += cw
        self.setFont(REG, 7)
        self.setFillColor(MUTED)
        line = address_line(self._tb)
        if line:
            self.setFont(REG, 6.5)
            self.drawString(x0, 12.4 * mm, _clip(self, line, REG, 6.5, x1 - x0))
            self.setFont(REG, 7)
        self.drawString(x0, 9 * mm, self._tb["footer"])
        self.drawRightString(x1, 9 * mm, f"Page {self._pageNumber} of {total}")


def _table(data: list[list[Any]], widths: list[float], header: bool = True, extra: list[tuple[Any, ...]] | None = None,
           long: bool = False) -> Table:
    """A table of the report's look. A ``long`` one (the inputs, the tables of results) is laid out a page at a time, so a table of
    thousands of rows does not have its every row measured again at each page it runs on to."""
    style = [
        ("FONT", (0, 0), (-1, -1), REG, 8.5),
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), BAND), ("FONT", (0, 0), (-1, 0), BOLD, 8), ("TEXTCOLOR", (0, 0), (-1, 0), MUTED)]
    t = (LongTable if long else Table)(data, colWidths=widths, repeatRows=1 if header else 0)
    t.setStyle(TableStyle(style + (extra or [])))
    return t


def _widest(texts: list[str], words: list[str]) -> float:
    """The width a column of plain text needs: its widest figure, or its heading's longest word, with the cell's padding. Only the
    longest texts are measured, so a table of thousands of rows is not measured row by row."""
    longest = sorted(set(texts), key=len, reverse=True)[:40]
    body = max((pdfmetrics.stringWidth(t, REG, 8.5) for t in longest), default=0.0)
    return max(body, *(pdfmetrics.stringWidth(w, RESULTS_HEAD.fontName, RESULTS_HEAD.fontSize) for w in words)) + 6


def column_widths(needs: list[float], width: float) -> list[float]:
    """Equal shares of the width, except that a column needing more than its share is widened to what it needs at the cost of the
    columns with room to spare, in proportion to their room, none narrowed below its own need; if the room is too little, the
    columns needing more share it in proportion to their excess; if no column has room, the width goes in proportion to the needs."""
    n = len(needs)
    share = width / n
    over = sum(max(0.0, w - share) for w in needs)
    spare = sum(max(0.0, share - w) for w in needs)
    if over <= 0:
        return [share] * n
    if spare <= 0:
        return [width * w / sum(needs) for w in needs]
    take = min(over, spare)
    return [share + (w - share) * take / over if w > share else share - (share - w) * take / spare for w in needs]


def results_widths(cols: list[dict[str, Any]], texts: list[list[str]], width: float) -> list[float]:
    """The widths, in points across ``width``, of the columns of a table of results whose rows read ``texts``: equal unless a figure
    or a heading's word would not fit its share (``column_widths``). The Word report's tables take the same."""
    return column_widths([_widest([r[i] for r in texts], [*c["title"].split(), c["unit"] or ""]) for i, c in enumerate(cols)], width)


def _results(table: dict[str, Any], width: float) -> list[Any]:
    """A table of results of the calculation sheet (the nodes or pipes of a network) across the page: its title with its clause, then
    a column for each figure, headed by its title and unit and repeated on each page; numbers to their decimals, a dash for none."""
    cols = table["columns"]
    texts = [[fmt(v, c["dp"]) for v, c in zip(row, cols, strict=True)] for row in table["rows"]]  # plain text, drawn as it is
    head = [Paragraph(html.escape(c["title"]) + (f"<br/>{fx(c['unit'])}" if c["unit"] else ""), RESULTS_HEAD) for c in cols]
    t = _table([head, *texts], results_widths(cols, texts, width), extra=[("ALIGN", (0, 1), (-1, -1), "RIGHT")], long=True)
    title = Paragraph(f'{fx(table["title"], prose=True)} <font color="#5b6675">[{html.escape(table["ref"])}]</font>', RESULTS_TITLE)
    return [title, t, Spacer(1, 3)]


def _verdict(ok: bool) -> Paragraph:
    colour = "#1a7f4b" if ok else "#b42318"
    return Paragraph(f'<font color="{colour}"><b>{"OK" if ok else "Not OK"}</b></font>', RIGHT)


def view_drawing(view: dict[str, Any], max_w: float, max_h: float) -> Drawing:
    """Render one drawing-model view to scale within a box (points)."""
    xmin, ymin, xmax, ymax = view["bounds"]
    scale = min(max_w / max(xmax - xmin, 1e-6), max_h / max(ymax - ymin, 1e-6))
    d = Drawing((xmax - xmin) * scale, (ymax - ymin) * scale)
    g = Group()

    def X(x: float) -> float:  # noqa: N802
        return (x - xmin) * scale

    def Y(y: float) -> float:  # noqa: N802
        return (y - ymin) * scale

    for it in view["items"]:
        colour = LAYER_COLOURS.get(it.get("layer", "text"), INK)
        t = it["t"]
        if t == "line":
            g.add(Line(X(it["x1"]), Y(it["y1"]), X(it["x2"]), Y(it["y2"]), strokeColor=colour, strokeWidth=0.9 if it["layer"] == "rebar" else 0.5))
        elif t == "polyline":
            pts = [c for x, y in it["points"] for c in (X(x), Y(y))]
            if it["closed"]:
                pts += pts[:2]
            g.add(PolyLine(pts, strokeColor=colour, strokeWidth=0.9 if it["layer"] == "concrete" else 0.6))
        elif t == "circle":
            g.add(Circle(X(it["cx"]), Y(it["cy"]), max(it["r"] * scale, 0.8), strokeColor=colour, strokeWidth=0.4, fillColor=colour if it["filled"] else None))
        elif t == "text":
            if it.get("rot"):
                label = Group(String(0, 0, it["text"], fontName=REG, fontSize=max(it["h"] * scale, 5.5), fillColor=colour, textAnchor=it["anchor"]))
                label.rotate(it["rot"])
                label.translate(Y(it["y"]), -X(it["x"]))  # in the turned frame: back to (X, Y) on the page
                g.add(label)
            else:
                g.add(String(X(it["x"]), Y(it["y"]), it["text"], fontName=REG, fontSize=max(it["h"] * scale, 5.5), fillColor=colour,
                             textAnchor=it["anchor"]))
        elif t == "leader":
            g.add(Line(X(it["x"]), Y(it["y"]), X(it["tx"]), Y(it["ty"]) + 0.3 * it["h"] * scale, strokeColor=MUTED, strokeWidth=0.4))
            left = it["tx"] < it["x"]  # a label placed to the left of its point reads towards it
            g.add(String(X(it["tx"]) + (-2 if left else 2), Y(it["ty"]), it["text"], fontName=REG, fontSize=max(it["h"] * scale, 5.5), fillColor=INK,
                         textAnchor="end" if left else "start"))
        elif t == "dim":
            fs = max(it["h"] * scale, 5.5)
            tick = 0.35 * it["h"] * scale
            if it["horizontal"]:
                yd = (max(it["y1"], it["y2"]) if it["offset"] >= 0 else min(it["y1"], it["y2"])) + it["offset"]
                g.add(Line(X(it["x1"]), Y(yd), X(it["x2"]), Y(yd), strokeColor=colour, strokeWidth=0.4))
                for x, y in ((it["x1"], it["y1"]), (it["x2"], it["y2"])):
                    g.add(Line(X(x), Y(y), X(x), Y(yd), strokeColor=colour, strokeWidth=0.25))
                    g.add(Line(X(x) - tick, Y(yd) - tick, X(x) + tick, Y(yd) + tick, strokeColor=colour, strokeWidth=0.6))
                g.add(String(X((it["x1"] + it["x2"]) / 2), Y(yd) + 0.25 * fs, it["text"], fontName=REG, fontSize=fs, fillColor=colour, textAnchor="middle"))
            else:
                xd = (max(it["x1"], it["x2"]) if it["offset"] >= 0 else min(it["x1"], it["x2"])) + it["offset"]
                g.add(Line(X(xd), Y(it["y1"]), X(xd), Y(it["y2"]), strokeColor=colour, strokeWidth=0.4))
                for x, y in ((it["x1"], it["y1"]), (it["x2"], it["y2"])):
                    g.add(Line(X(x), Y(y), X(xd), Y(y), strokeColor=colour, strokeWidth=0.25))
                    g.add(Line(X(xd) - tick, Y(y) - tick, X(xd) + tick, Y(y) + tick, strokeColor=colour, strokeWidth=0.6))
                label = Group(String(0, 0, it["text"], fontName=REG, fontSize=fs, fillColor=colour, textAnchor="middle"))
                label.rotate(90)
                label.translate(Y((it["y1"] + it["y2"]) / 2), -(X(xd) - 0.25 * fs))
                g.add(label)
    d.add(g)
    return d


def chart_drawing(chart: dict[str, Any], width: float, height: float) -> Drawing:
    """A plain x-y chart: hairline grid, labelled axes, line series and marked points with their labels (layout in ``chart_layout``)."""
    fr = cl.frame(chart, width, height)
    left, bottom, pw, ph = fr.left, fr.bottom, fr.pw, fr.ph
    d = Drawing(width, height)
    for v in fr.x_ticks():
        d.add(Line(fr.X(v), bottom, fr.X(v), bottom + ph, strokeColor=RULE, strokeWidth=0.3))
        d.add(String(fr.X(v), bottom - 10, cl.tick_text(v, chart["x"]), fontName=REG, fontSize=6.5, fillColor=MUTED, textAnchor="middle"))
    for v in fr.y_ticks():
        d.add(Line(left, fr.Y(v), left + pw, fr.Y(v), strokeColor=RULE, strokeWidth=0.3))
        d.add(String(left - 4, fr.Y(v) - 2.2, cl.tick_text(v, chart["y"]), fontName=REG, fontSize=6.5, fillColor=MUTED, textAnchor="end"))
    d.add(Line(left, bottom, left + pw, bottom, strokeColor=MUTED, strokeWidth=0.6))
    d.add(Line(left, bottom, left, bottom + ph, strokeColor=MUTED, strokeWidth=0.6))
    d.add(String(left + pw / 2, 4, cl.axis_label(chart["x"]), fontName=REG, fontSize=7, fillColor=INK, textAnchor="middle"))
    ylab = Group(String(0, 0, cl.axis_label(chart["y"]), fontName=REG, fontSize=7, fillColor=INK, textAnchor="middle"))
    ylab.rotate(90)
    ylab.translate(bottom + ph / 2, -10)
    d.add(ylab)
    for i, series in enumerate(chart["series"]):
        colour = colors.HexColor(cl.series_colour(i, series))
        dash = list(cl.DASH) if series.get("dashed") else None
        if series["kind"] == "line":
            coords = [c for p in series["points"] for c in (fr.X(p[0]), fr.Y(p[1]))]
            d.add(PolyLine(coords, strokeColor=colour, strokeWidth=1.2, strokeDashArray=dash))
        else:
            for j, (p, place) in enumerate(zip(series["points"], cl.label_places(fr, series), strict=True)):
                d.add(Circle(fr.X(p[0]), fr.Y(p[1]), 2.6, fillColor=colour, strokeColor=colors.white, strokeWidth=0.6))
                if place:
                    dx, rise, anchor = place
                    d.add(String(fr.X(p[0]) + dx, fr.Y(p[1]) + rise, series["labels"][j], fontName=REG, fontSize=6.5, fillColor=INK,
                                 textAnchor=anchor))
    for i, lx, ly in fr.legend:
        series = chart["series"][i]
        colour = colors.HexColor(cl.series_colour(i, series))
        if series["kind"] == "line":
            d.add(Line(lx, ly, lx + 12, ly, strokeColor=colour, strokeWidth=1.2, strokeDashArray=list(cl.DASH) if series.get("dashed") else None))
        else:
            d.add(Circle(lx + 6, ly, 2.6, fillColor=colour, strokeColor=colors.white, strokeWidth=0.6))
        d.add(String(lx + 16, ly - 2.3, series["name"], fontName=REG, fontSize=7, fillColor=INK))
    return d


INPUT_LINES = 12  # the most lines of one input in a row of the report's table: a longer table of records runs on in more rows


def input_groups(schema: dict[str, Any], inputs: dict[str, Any]) -> list[tuple[str, list[tuple[str, list[str], str]]]]:
    """The inputs grouped as the element's own schema groups them, hidden fields left out: per group, rows of
    (title, lines of the value, unit). A table of records is a line per row, each value with its column's title and unit; one of more
    than INPUT_LINES records runs on in rows without a title, so no row is taller than a page."""
    groups: dict[str, list[tuple[str, list[str], str]]] = {}
    for row in input_rows(schema, inputs):
        for start in range(0, max(len(row.lines), 1), INPUT_LINES):
            groups.setdefault(row.group, []).append((row.title if start == 0 else "", row.lines[start:start + INPUT_LINES], row.unit))
    return list(groups.items())


def _input_rows(schema: dict[str, Any], inputs: dict[str, Any], width: float) -> list[tuple[str, list[list[Any]], int]]:
    """The input groups as report table rows, with the lines each group takes. A value is plain text, each line wrapped to its
    column (``width``, less the cell's padding) by the body's font: a network's thousands of records are not set as paragraphs."""
    def lines_of(lines: list[str]) -> str:
        return "\n".join(part for line in lines for part in (simpleSplit(line, REG, BODY.fontSize, width - 6) or [""]))

    return [(group, [[Paragraph(fx(title, prose=True), BODY) if title else "", lines_of(lines), Paragraph(fx(unit), BODY) if unit else ""]
                     for title, lines, unit in rows], sum(max(len(lines), 1) for _, lines, _ in rows))
            for group, rows in input_groups(schema, inputs)]


def schedule_table(bbs: dict[str, Any]) -> tuple[str, list[str], list[str], list[list[str]], list[float]]:
    """The bar schedule as the reports print it: (heading, lines under it, column heads, rows of plain text with the total last,
    column widths as fractions). A design for several members (STR-028) gives each bar's number in one member and its total number,
    the lengths and masses for all members."""
    n, marks = bbs.get("members", 1), bbs.get("member_marks") or []
    heading = f"Bar bending schedule: member {bbs['member']}" + (f", {n} members" if n >= 2 else "")
    lines = [f"Members: {', '.join(marks)}."] if marks and n >= 2 else []
    grouped = n >= 2
    heads = ["Mark", "Description", "Shape", "Dia", *(["Nos. each", "Total nos."] if grouped else ["Nos."]), "Dimensions (mm)", "Cut length (mm)",
             "Total (m)", "Mass (kg)"]
    rows = []
    for it in bbs["items"]:
        counts = [str(it["count"]), str(it.get("total_count", it["count"] * n))] if grouped else [str(it["count"])]
        rows.append([it["mark"], it["description"], it["shape"], f"T{it['dia']}", *counts, ", ".join(f"{k} {v:.0f}" for k, v in it["dims"].items()),
                     f"{it['cutting_length_mm']:.0f}", f"{it['total_length_m']:.2f}", f"{it['weight_kg']:.2f}"])
    rows.append(["", "Total", *[""] * (len(heads) - 3), f"{bbs['total_weight_kg']:.2f}"])
    widths = ([0.06, 0.21, 0.14, 0.05, 0.06, 0.06, 0.14, 0.10, 0.08, 0.10] if grouped else [0.06, 0.23, 0.15, 0.06, 0.06, 0.15, 0.10, 0.09, 0.10])
    return heading, lines, heads, rows, widths


def build_pdf(meta: dict[str, Any], inputs: dict[str, Any], input_schema: dict[str, Any], result: dict[str, Any]) -> bytes:
    """Render the report. ``meta`` holds the title-block strings."""
    buf = io.BytesIO()
    width = A4[0] - 30 * mm
    doc = BaseDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=36 * mm, bottomMargin=16 * mm,
                          title=f"{meta['calculation']} - {meta['project']}", author=meta["designed"], subject="Structural design calculation")
    doc.addPageTemplates([PageTemplate(id="page", frames=[Frame(doc.leftMargin, doc.bottomMargin, width, A4[1] - 52 * mm, id="body", leftPadding=0,
                                                                rightPadding=0, topPadding=0, bottomPadding=0)])])
    s: list[Any] = []
    status = {"ok": ("All checks OK", "#1a7f4b"), "not_ok": ("Not OK: see the checks marked below", "#b42318"), "stopped": ("Calculation stopped", "#b42318")}[
        result["status"]]
    s.append(Paragraph(f'<b>{html.escape(meta["calculation"])}</b>', ParagraphStyle("title", parent=BODY, fontSize=13, leading=17)))
    s.append(Paragraph(f'Design basis: {", ".join(result["code_basis"])}. Engine {result["element_type"]} {result["engine_version"]}. '
                       f'<font color="{status[1]}"><b>{status[0]}</b></font> ({result["checks_passed"]} of {result["checks_total"]} checks).', BODY))
    if result.get("stop_message"):
        s.append(Paragraph(f'<font color="#b42318">{html.escape(result["stop_message"])}</font>', BODY))

    if result["key_results"]:
        s.append(Paragraph("Summary", H2))
        rows = [["Result", "Value", ""]] + [[k["label"], Paragraph(f"<b>{html.escape(fmt(k['value'], k['dp']))}</b>", BODY), Paragraph(fx(k["unit"]), BODY)]
                                            for k in result["key_results"]]
        s.append(_table(rows, [width * 0.45, width * 0.35, width * 0.20]))

    s.append(Paragraph("Input data", H2))
    for group, rows, lines in _input_rows(input_schema, inputs, width * 0.35):
        t = _table([[group, "", ""]] + rows, [width * 0.45, width * 0.35, width * 0.20], long=lines > INPUT_LINES,
                   extra=[("LEADING", (0, 1), (-1, -1), BODY.leading)])  # the values' lines spaced as the titles' paragraphs
        s.append(KeepTogether(t) if lines <= INPUT_LINES else t)  # a long group runs on to the next page between its rows

    for flag in result["sheet"]["flags"]:
        colour = {"error": "#b42318", "warning": "#9a6700", "info": "#5b6675"}[flag["level"]]
        ref = f' <font color="#5b6675">[{html.escape(flag["ref"])}]</font>' if flag["ref"] else ""
        if flag is result["sheet"]["flags"][0]:
            s.append(Paragraph("Notes for the designer", H2))
        s.append(Paragraph(f'<font color="{colour}"><b>{flag["level"].capitalize()}:</b></font> {html.escape(flag["message"])}{ref}', BODY))

    s.append(Paragraph("Calculation", H2))
    col = [width * 0.20, width * 0.58, width * 0.22]
    inner = col[1] - 6  # less the cell's padding
    for section in result["sheet"]["sections"]:
        rows: list[list[Any]] = [[section["title"], "", ""]]
        titled = True  # the rows begin with the section's title
        for it in section["items"]:
            if it["kind"] == "table":  # the lines so far, then the table across the page
                if rows == [[section["title"], "", ""]]:
                    s.append(CondPageBreak(90))  # a section's title alone at the foot of a page goes over with its table
                if rows:
                    s.append(_table(rows, col, header=titled, extra=[("SPAN", (0, 0), (-1, 0))] if titled else None))
                s += _results(it, width)
                rows, titled = [], False
                continue
            if it["kind"] == "step":
                body = [Paragraph(fx(it["title"], prose=True), BODY)]
                if it["eq"]:
                    body.append(_eq(fx(it["eq"]) + (f" = {fx(it['sub'])}" if it["sub"] and it["eq"] else ""), inner))
                elif it["sub"]:
                    body.append(_eq(fx(it["sub"]), inner))
                value = f"<b>{html.escape(fmt(it['value'], it['dp']))}</b> {fx(it['unit'])}"
                rows.append([Paragraph(html.escape(it["ref"]), SMALL), body, Paragraph(value, RIGHT)])
            else:
                util = f" (utilisation {it['util']:.2f})" if it["util"] is not None else ""
                line = (f"{fx(it['lhs_label'])} = {fmt(it['lhs'], it['dp'])} {_LE if it['op'] == '<=' else _GE} "
                        f"{fx(it['rhs_label'])} = {fmt(it['rhs'], it['dp'])} {fx(it['unit'])}{util}")
                rows.append([Paragraph(html.escape(it["ref"]), SMALL), [Paragraph(f"<b>Check:</b> {fx(it['title'], prose=True)}", BODY), _eq(line, inner)],
                             _verdict(it["ok"])])
        if rows:
            s.append(_table(rows, col, header=titled, extra=[("SPAN", (0, 0), (-1, 0))] if titled else None))
        s.append(Spacer(1, 4))

    bbs = result.get("bbs")
    if bbs:
        heading, lines, heads, body, fr = schedule_table(bbs)
        s.append(Paragraph(html.escape(heading), H2))
        s += [Paragraph(html.escape(line), BODY) for line in lines]
        head = ParagraphStyle("head", parent=SMALL, fontName=BOLD, alignment=1)
        dims = heads.index("Dimensions (mm)")
        wrapped = {1: BODY, 2: SMALL, dims: SMALL}  # description, shape and dimensions wrap in their cells
        rows = [[Paragraph(h, head) for h in heads]]
        rows += [[Paragraph(html.escape(v), wrapped[c]) if c in wrapped and i < len(body) - 1 else v for c, v in enumerate(row)]
                 for i, row in enumerate(body)]
        s.append(_table(rows, [width * f for f in fr], extra=[("FONT", (0, -1), (-1, -1), BOLD, 8.5), ("ALIGN", (3, 0), (dims - 1, -1), "CENTER"),
                                                              ("ALIGN", (dims + 1, 0), (-1, -1), "RIGHT")]))
        for note in bbs["notes"]:
            s.append(Paragraph(html.escape(note), SMALL))

    q = result.get("quantities")
    if q:
        rows: list[list[Any]] = [["Item", "Quantity", "Unit"]]
        if q.get("concrete_m3") is not None:  # a member's
            rows += [["Concrete", f"{q['concrete_m3']:.3f}", Paragraph(fx("m3"), BODY)], ["Formwork", f"{q['formwork_m2']:.2f}", Paragraph(fx("m2"), BODY)],
                     ["Reinforcement", f"{q['steel_kg']:.1f}", "kg"], ["Steel per volume of concrete", fmt(q["steel_kg_per_m3"], 1), Paragraph(fx("kg/m3"), BODY)]]
        rows += [[label, f"{q[key]:.3f}", Paragraph(fx("m3"), BODY)] for key, label in
                 (("pcc_m3", "Levelling course"), ("excavation_m3", "Excavation"), ("backfill_m3", "Backfill")) if q.get(key) is not None]
        rows += [[Paragraph(html.escape(ln["label"]), BODY), fmt(ln["value"], LINE_DP.get(ln["unit"], 3)), Paragraph(fx(line_unit(ln["unit"])), BODY)]
                 for ln in q.get("lines") or []]  # a design's own lines (D104)
        s.append(KeepTogether([Paragraph("Quantities", H2), _table(rows, [width * 0.55, width * 0.27, width * 0.18])]  # heading kept with its table
                              + [Paragraph(html.escape(b), SMALL) for b in q.get("basis", [])]))

    charts = result.get("charts") or []
    for i, chart in enumerate(charts):
        block = ([Paragraph("Charts", H2)] if i == 0 else []) + [Paragraph(f"<b>{fx(chart['title'], prose=True)}</b>", BODY), Spacer(1, 3),
                                                                 chart_drawing(chart, width * 0.75, 70 * mm)]
        if chart.get("note"):
            block.append(Paragraph(html.escape(chart["note"]), SMALL))
        s.append(KeepTogether(block + [Spacer(1, 6)]))

    drawing = result.get("drawing")
    if drawing:
        views = drawing["views"]
        for i, view in enumerate(views):
            x0, y0, x1, y1 = view["bounds"]
            aspect = (x1 - x0) / max(y1 - y0, 1e-9)
            # a section, a tall elevation, a near-square plan and a long elevation each get the height that suits them
            max_h = 95 * mm if view["id"] == "section" else 120 * mm if aspect < 1 else 110 * mm if aspect < 2 else 60 * mm
            block = [Paragraph(f"<b>{html.escape(view['title'])}</b>", BODY), Spacer(1, 3), view_drawing(view, width * (0.55 if view["id"] == "section" else 1.0), max_h),
                     Spacer(1, 6)]
            if i == len(views) - 1:  # the notes stay with the last view rather than starting a page of their own
                block += [Paragraph(html.escape(note), SMALL) for note in drawing["notes"]]
            # The heading travels with the first view, so it never sits alone at the foot of a page.
            s.append(KeepTogether(([Paragraph("Reinforcement details", H2)] if i == 0 else []) + block))

    doc.build(s, canvasmaker=lambda *a, **k: _NumberedCanvas(*a, title_block=meta, **k))
    return buf.getvalue()


def _approval(rev: dict[str, Any]) -> str:
    if rev["review_status"] != "approved":
        return "not approved"
    return f"approved by {rev['approved_by_name']}" if rev["approved_by_name"] else "approved, the checker not recorded"


def _signed(change: float | None, dp: int) -> str:
    if change is None:
        return "-"
    return "0" if round(change, dp) == 0 else f"{change:+,.{dp}f}"


def _side(side: dict[str, Any] | None) -> Paragraph:
    if side is None:
        return Paragraph('<font color="#5b6675">-</font>', RIGHT)
    colour = "#1a7f4b" if side["ok"] else "#b42318"
    return Paragraph(f'{html.escape(side["shown"])} <font color="{colour}"><b>{"OK" if side["ok"] else "Not OK"}</b></font>', RIGHT)


def build_comparison_pdf(meta: dict[str, Any], cmp: dict[str, Any]) -> bytes:
    """Two revisions of a design side by side (STR-027): the inputs that differ, the results, the checks that changed, the quantities
    and the steel by diameter, each revision as its engine worked it then."""
    buf = io.BytesIO()
    width = A4[0] - 30 * mm
    a, b = cmp["a"], cmp["b"]
    ra, rb = f"R{a['revision']}", f"R{b['revision']}"
    doc = BaseDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=36 * mm, bottomMargin=16 * mm,
                          title=f"Comparison of {ra} and {rb}: {meta['calculation']} - {meta['project']}", author=meta["designed"],
                          subject="Comparison of two revisions of a structural design")
    doc.addPageTemplates([PageTemplate(id="page", frames=[Frame(doc.leftMargin, doc.bottomMargin, width, A4[1] - 52 * mm, id="body", leftPadding=0,
                                                                rightPadding=0, topPadding=0, bottomPadding=0)])])
    c = cmp["counts"]
    s: list[Any] = [Paragraph(f"<b>Comparison of {ra} and {rb}: {html.escape(meta['calculation'])}</b>", ParagraphStyle("title", parent=BODY, fontSize=13, leading=17))]
    s.append(Paragraph(f"{ra}, {_approval(a)}, against {rb}, {_approval(b)}. {c['inputs']} input{'s' if c['inputs'] != 1 else ''} differ"
                       f"{'s' if c['inputs'] == 1 else ''}. Checks: {c['changed']} changed ({c['worse']} worse), {c['added']} added, "
                       f"{c['removed']} removed, {c['same']} the same.", BODY))
    if a["engine_version"] != b["engine_version"]:
        s.append(Paragraph(f"{ra} was worked by engine {html.escape(a['engine_version'])} and {rb} by {html.escape(b['engine_version'])}: each is shown "
                           "as worked then, not re-run.", BODY))
    cols = [width * 0.38, width * 0.25, width * 0.25, width * 0.12]

    s.append(Paragraph("Inputs that differ", H2))
    if cmp["inputs"]:
        rows: list[list[Any]] = [["Input", ra, rb, "Unit"]]
        for d in cmp["inputs"]:
            rows.append([Paragraph(f'<font color="#5b6675">{html.escape(d["group"])}:</font> {fx(d["title"], prose=True)}', BODY),
                         Paragraph("<br/>".join(html.escape(x) for x in d["a"]), BODY), Paragraph("<b>" + "<br/>".join(html.escape(x) for x in d["b"]) + "</b>", BODY),
                         Paragraph(fx(d["unit"]), BODY) if d["unit"] else ""])
        s.append(_table(rows, cols))
    else:
        s.append(Paragraph("The inputs are the same.", BODY))

    s.append(Paragraph("Results", H2))
    rows = [["Result", ra, rb, "Unit"]]
    for r in cmp["results"]:
        rows.append([Paragraph(html.escape(r["label"]), BODY), Paragraph(html.escape(r["a"]), BODY),
                     Paragraph(("<b>{}</b>" if r["changed"] else "{}").format(html.escape(r["b"])), BODY), Paragraph(fx(r["unit"]), BODY) if r["unit"] else ""])
    s.append(_table(rows, cols))

    s.append(Paragraph("Checks that differ", H2))
    changed = [x for x in cmp["checks"] if x["state"] != "same"]
    if changed:
        rows = [["Clause", "Check", ra, rb]]
        for x in changed:
            note = {"added": f" (added in {rb})", "removed": f" (not in {rb})"}.get(x["state"], "")
            rows.append([Paragraph(html.escape(x["ref"]), SMALL), Paragraph(fx(x["title"], prose=True) + f'<font color="#5b6675">{note}</font>', BODY),
                         _side(x["a"]), _side(x["b"])])
        s.append(_table(rows, [width * 0.2, width * 0.46, width * 0.17, width * 0.17], extra=[("ALIGN", (2, 0), (3, 0), "RIGHT")]))
    else:
        s.append(Paragraph("Every check is the same in both, as printed.", BODY))
    if c["same"] and changed:
        s.append(Paragraph(f"The other {c['same']} check{'s are' if c['same'] != 1 else ' is'} the same in both.", SMALL))

    for title, key in (("Quantities", "quantities"), ("Steel by diameter, from the bar schedules", "steel")):
        if not cmp[key]:
            continue
        rows = [["Item", ra, rb, "Change", "Unit"]]
        for q in cmp[key]:
            bold = q["label"] == "Total"
            cell = "<b>{}</b>" if bold else "{}"
            rows.append([Paragraph(cell.format(html.escape(q["label"])), BODY), *(Paragraph(cell.format(fmt(v, q["dp"])), RIGHT) for v in (q["a"], q["b"])),
                         Paragraph(cell.format(_signed(q["change"], q["dp"])), RIGHT), Paragraph(fx(q["unit"]), BODY)])
        s.append(KeepTogether([Paragraph(title, H2), _table(rows, [width * 0.36, width * 0.17, width * 0.17, width * 0.17, width * 0.13],
                                                           extra=[("ALIGN", (1, 0), (3, 0), "RIGHT")])]))

    s.append(Spacer(1, 4 * mm))
    s.append(Paragraph("Each revision is as its engine worked it then; nothing is re-run. Inputs are compared where a field shows for either "
                       "revision. Checks are matched by their identifier in the calculation; a utilisation is changed when it differs to two "
                       "decimals, and a check without one when its demand or capacity differs as printed. Steel is the bar schedule's mass.", SMALL))
    labels = {"calculation": "Calculation", "designed": "Compared by", "checked": "Checked"}
    doc.build(s, canvasmaker=lambda *a, **k: _NumberedCanvas(*a, title_block=meta, labels=labels, **k))
    return buf.getvalue()
