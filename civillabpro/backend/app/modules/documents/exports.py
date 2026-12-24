"""Document control's papers (PLAT-013): a transmittal as an A4 PDF with a receipt to sign, and the document register as an A4 PDF
and an Excel workbook. Each carries the organisation's letterhead (PLAT-017)."""

from __future__ import annotations

import html
import io
from datetime import date, datetime
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import BaseDocTemplate, Frame, KeepTogether, PageTemplate, Paragraph, Spacer

from app.modules.documents.domain.register import KINDS, PURPOSES, STATUSES
from app.modules.structural.exports.letterhead import xlsx_letterhead
from app.modules.structural.exports.pdf_report import BODY, H2, SMALL, _NumberedCanvas, _table  # the shared report style

_TITLE = ParagraphStyle("t", parent=BODY, fontSize=13, leading=17)
_TINY = ParagraphStyle("tiny", parent=BODY, fontSize=6.5, leading=8)
_THIN = Side(style="thin", color="C9D0D9")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_HEAD = PatternFill("solid", fgColor="EEF1F5")


def size_text(n: int) -> str:
    """A size as people read it, in binary units: 512 bytes, 34.5 KB, 2.1 MB."""
    if n < 1024:
        return f"{n} bytes"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / 1048576:.1f} MB"


def _day(d: date | datetime | str | None) -> str:
    if d is None or d == "":
        return "-"
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    return d.strftime("%d %b %Y")


def _p(text: str, style: ParagraphStyle = BODY) -> Paragraph:
    return Paragraph(html.escape(text).replace("\n", "<br/>"), style)


def _doc(buf: io.BytesIO, meta: dict[str, Any], subject: str) -> tuple[BaseDocTemplate, float]:
    width = A4[0] - 30 * mm
    pdf = BaseDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=36 * mm, bottomMargin=16 * mm,
                          title=f"{meta['calculation']} - {meta['project']}", author=meta["designed"], subject=subject)
    pdf.addPageTemplates([PageTemplate(id="page", frames=[Frame(pdf.leftMargin, pdf.bottomMargin, width, A4[1] - 52 * mm, id="body", leftPadding=0,
                                                                rightPadding=0, topPadding=0, bottomPadding=0)])])
    return pdf, width


def build_transmittal_pdf(meta: dict[str, Any], t: dict[str, Any]) -> bytes:
    """A transmittal: to whom and why, the documents with their revisions and printed copies, the electronic copies with their
    SHA-256 digests (so the receiver can tell each file is the one sent), the remarks, and a receipt to sign and return."""
    buf = io.BytesIO()
    pdf, width = _doc(buf, meta, "Transmittal")
    issued = t["status"] == "issued"
    s: list[Any] = [Paragraph(f"<b>Transmittal {html.escape(t['reference'])}</b>", _TITLE),
                    _p(f"Issued {PURPOSES[t['purpose']].lower()} on {_day(t['issued_at'])} by {t['issued_by_name'] or '-'}." if issued else
                       "Draft, not issued: the documents are listed at their current revisions, which may change before it is issued.")]
    to = [x for x in (t["to_name"], t["to_organisation"], t["address"]) if x.strip()]
    s.append(Spacer(1, 3 * mm))
    s.append(_table([[_p("To", SMALL), _p("\n".join(to) or "-")], [_p("Purpose", SMALL), _p(PURPOSES[t["purpose"]])],
                     [_p("From", SMALL), _p(f"{meta['organization']}\nPrepared by {t['prepared_by_name'] or '-'}")]],
                    [width * 0.16, width * 0.84], header=False))
    s.append(Paragraph("Documents", H2))
    rows: list[list[Any]] = [["No.", "Document no.", "Title", "Rev.", "Status", "Date", "Copies"]]
    for n, it in enumerate(t["items"], 1):
        rows.append([str(n), _p(it["number"]), _p(it["title"]), it["code"], _p(STATUSES[it["status"]]), _day(it["revised_on"]),
                     str(it["copies"]) if it["copies"] else "Electronic"])
    s.append(_table(rows, [width * x for x in (0.05, 0.2, 0.29, 0.07, 0.13, 0.13, 0.13)]))
    s.append(Spacer(1, 1.5 * mm))
    s.append(_p("Copies: printed copies sent; every document also goes as the electronic copy listed below.", SMALL))
    s.append(Paragraph("Electronic copies", H2))
    files: list[list[Any]] = [["No.", "File", "Size", "SHA-256"]]
    for n, it in enumerate(t["items"], 1):
        f = it["file"]
        files.append([str(n), _p(f["name"]), size_text(f["size"]), Paragraph(f'<font face="Courier">{f["sha256"]}</font>', _TINY)])
    s.append(_table(files, [width * x for x in (0.05, 0.37, 0.1, 0.48)]))
    s.append(_p("The SHA-256 digest of a file changes with any change to it: a file whose digest matches the one printed here is the one sent.", SMALL))
    if t["remarks"].strip():
        s.append(Paragraph("Remarks", H2))
        s.append(_p(t["remarks"]))
    receipt: list[Any] = [Paragraph("Receipt", H2), _p("Received the documents listed above. Please sign and return a copy of this transmittal.")]
    if t["received_by"]:
        receipt.append(_table([[_p("Received by", SMALL), _p(t["received_by"])], [_p("On", SMALL), _p(_day(t["received_on"]))],
                               [_p("Recorded by", SMALL), _p(t["receipt_recorded_by_name"] or "-")]], [width * 0.16, width * 0.84], header=False))
    else:
        line = "_" * 34
        receipt.append(Spacer(1, 6 * mm))
        receipt.append(_table([[_p("Name", SMALL), line, _p("Signature", SMALL), line], [_p("Organisation", SMALL), line, _p("Date", SMALL), line]],
                              [width * 0.14, width * 0.36, width * 0.14, width * 0.36], header=False,
                              extra=[("LINEBELOW", (0, 0), (-1, -1), 0, "white"), ("TOPPADDING", (0, 0), (-1, -1), 8)]))
    s.append(KeepTogether(receipt))
    labels = {"calculation": "Transmittal", "revision": "Status", "designed": "Prepared", "checked": "Issued"}
    pdf.build(s, canvasmaker=lambda *a, **k: _NumberedCanvas(*a, title_block=meta, labels=labels, **k))
    return buf.getvalue()


def _sent(refs: list[dict[str, Any]]) -> str:
    return ", ".join(x["reference"] for x in refs) or "-"


def build_register_pdf(meta: dict[str, Any], docs: list[dict[str, Any]], transmittals: list[dict[str, Any]]) -> bytes:
    """The register: each document at its current revision, then every revision with its note, then the transmittals issued."""
    buf = io.BytesIO()
    pdf, width = _doc(buf, meta, "Document register")
    n_revs = sum(len(d["revisions"]) for d in docs)
    s: list[Any] = [Paragraph("<b>Document register</b>", _TITLE),
                    _p(f"{len(docs)} document(s), {n_revs} revision(s); {len(transmittals)} transmittal(s) issued.")]
    s.append(Paragraph("Documents at their current revision", H2))
    rows: list[list[Any]] = [["Document no.", "Title", "Kind", "Rev.", "Status", "Date", "Sent on"]]
    for d in docs:
        c = d["current"]
        rows.append([_p(d["number"]), _p(d["title"]), KINDS[d["kind"]][0], c["code"], _p(STATUSES[c["status"]]), _day(c["revised_on"]), _p(_sent(c["sent"]))])
    s.append(_table(rows, [width * x for x in (0.19, 0.21, 0.11, 0.05, 0.13, 0.13, 0.18)]) if docs else _p("No documents are registered."))
    if docs:
        s.append(Paragraph("Revisions", H2))
        rows = [["Document no.", "Rev.", "Status", "Date", "What changed", "File", "Sent on"]]
        for d in docs:
            for r in reversed(d["revisions"]):
                rows.append([_p(d["number"]), r["code"] + ("" if r["current"] else "*"), _p(STATUSES[r["status"]]), _day(r["revised_on"]), _p(r["note"] or "-"),
                             _p(r["file"]["name"], SMALL), _p(_sent(r["sent"]))])
        s.append(_table(rows, [width * x for x in (0.19, 0.05, 0.13, 0.13, 0.14, 0.18, 0.18)]))
        s.append(_p("* superseded by a later revision.", SMALL))
    if transmittals:
        s.append(Paragraph("Transmittals issued", H2))
        rows = [["Reference", "Issued", "To", "Purpose", "Documents", "Received"]]
        for t in transmittals:
            to = ", ".join(x for x in (t["to_name"], t["to_organisation"]) if x.strip())
            rows.append([_p(t["reference"]), _day(t["issued_at"]), _p(to), _p(PURPOSES[t["purpose"]]),
                         _p(", ".join(f"{i['number']} {i['code']}" for i in t["items"])),
                         _p(f"{_day(t['received_on'])}, {t['received_by']}" if t["received_by"] else "Not recorded")])
        s.append(_table(rows, [width * x for x in (0.17, 0.13, 0.2, 0.12, 0.23, 0.15)]))
    labels = {"calculation": "Register", "revision": "Documents", "designed": "Printed by", "checked": "Checked"}
    pdf.build(s, canvasmaker=lambda *a, **k: _NumberedCanvas(*a, title_block=meta, labels=labels, **k))
    return buf.getvalue()


def _sheet(ws: Any, top: int, head: list[str], rows: list[list[Any]], widths: list[int]) -> None:
    for c, h in enumerate(head, 1):
        cell = ws.cell(top, c, h)
        cell.font, cell.fill, cell.border = Font(bold=True), _HEAD, _BORDER
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    for r, row in enumerate(rows, top + 1):
        for c, v in enumerate(row, 1):
            cell = ws.cell(r, c, v)
            cell.border = _BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=isinstance(v, str) and len(v) > 30)
            if isinstance(v, date):
                cell.number_format = "dd mmm yyyy"
    for c, w in enumerate(widths, 1):
        ws.column_dimensions[ws.cell(top, c).column_letter].width = w
    ws.freeze_panes = ws.cell(top + 1, 1)
    ws.auto_filter.ref = f"A{top}:{ws.cell(top + len(rows), len(head)).coordinate}"


def _as_date(d: date | datetime | str | None) -> date | None:
    if d is None or d == "":
        return None
    if isinstance(d, datetime):
        return d.date()
    if isinstance(d, str):
        return date.fromisoformat(d[:10])
    return d


def build_register_xlsx(meta: dict[str, Any], docs: list[dict[str, Any]], transmittals: list[dict[str, Any]]) -> bytes:
    """The register as a workbook to sort and filter: the documents, every revision with its file and digest, the transmittals."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Register"
    ws["A1"] = f"Document register: {meta['project']}"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"Job no. {meta['job']}, printed {meta['date']} by {meta['designed']}"
    ws["A2"].font = Font(color="5B6675")
    xlsx_letterhead(ws, meta, 8)
    _sheet(ws, 5, ["Document no.", "Title", "Kind", "Rev.", "Status", "Date", "Sent on"],
           [[d["number"], d["title"], KINDS[d["kind"]][0], d["current"]["code"], STATUSES[d["current"]["status"]], _as_date(d["current"]["revised_on"]),
             _sent(d["current"]["sent"])] for d in docs], [22, 44, 14, 7, 20, 13, 24])
    rv = wb.create_sheet("Revisions")
    _sheet(rv, 1, ["Document no.", "Title", "Rev.", "Current", "Status", "Date", "What changed", "File", "Size (bytes)", "SHA-256", "From", "Recorded by", "Sent on"],
           [[d["number"], d["title"], r["code"], "yes" if r["current"] else "superseded", STATUSES[r["status"]], _as_date(r["revised_on"]), r["note"],
             r["file"]["name"], r["file"]["size"], r["file"]["sha256"],
             f"{r['source']['label']}, R{r['source']['revision']}" if r["source"].get("kind") == "design" else "a project file", r["created_by_name"],
             _sent(r["sent"])] for d in docs for r in reversed(d["revisions"])],
           [22, 36, 7, 11, 20, 13, 36, 36, 12, 66, 28, 20, 24])
    tr = wb.create_sheet("Transmittals")
    _sheet(tr, 1, ["Reference", "Issued", "Issued by", "To", "Organisation", "Purpose", "Documents", "Received by", "Received on"],
           [[t["reference"], _as_date(t["issued_at"]), t["issued_by_name"], t["to_name"], t["to_organisation"], PURPOSES[t["purpose"]],
             ", ".join(f"{i['number']} {i['code']}" for i in t["items"]), t["received_by"], _as_date(t["received_on"])] for t in transmittals],
           [24, 13, 20, 24, 28, 18, 50, 22, 13])
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
