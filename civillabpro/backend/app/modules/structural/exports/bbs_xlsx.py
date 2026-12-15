"""Bar bending schedule as an Excel workbook (schedule sheet and a summary by diameter)."""

from __future__ import annotations

import io
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.modules.structural.exports.letterhead import xlsx_letterhead

_THIN = Side(style="thin", color="C9D0D9")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_HEAD = PatternFill("solid", fgColor="EEF1F5")


def build_bbs_xlsx(meta: dict[str, Any], bbs: dict[str, Any]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "BBS"
    ws["A1"] = "Bar bending schedule"
    ws["A1"].font = Font(bold=True, size=14)
    info = [("Project", meta["project"]), ("Job no.", meta["job"]), ("Member", bbs["member"]), ("Calculation", meta["calculation"]),
            ("Revision", meta["revision"]), ("Designed", meta["designed"]), ("Checked", meta["checked"]), ("Date", meta["date"])]
    if bbs.get("members", 1) >= 2:  # one design for several members (STR-028)
        marks = bbs.get("member_marks") or []
        info.append(("Members", f"{bbs['members']}" + (f": {', '.join(marks)}" if marks else "")))
    if meta.get("superseded"):  # a superseded revision reissued from the record
        info.append(("Status", meta["superseded"][:1].upper() + meta["superseded"][1:]))
    for i, (k, v) in enumerate(info):
        r, c = 2 + i // 2, 1 + (i % 2) * 4
        ws.cell(r, c, k).font = Font(color="5B6675")
        ws.cell(r, c + 1, v).font = Font(bold=True)
    xlsx_letterhead(ws, meta, 9)  # top right, over the cutting length and later columns

    # A design for several members (STR-028) adds the number of members and each bar's total number after its number in one member.
    grouped = bbs.get("members", 1) >= 2
    cols = [("mark", "Mark", 7), ("description", "Description", 38), ("shape", "Shape", 26), ("dia", "Dia (mm)", 9),
            ("count", "Nos. per member" if grouped else "Nos.", 9 if grouped else 7)]
    if grouped:
        cols += [("members", "Members", 9), ("total_count", "Total nos.", 8)]
    cols += [("A", "A (mm)", 10), ("B", "B (mm)", 10), ("hook", "Hook (mm)", 10), ("cut", "Cutting length (mm)", 13), ("length", "Total length (m)", 12),
             ("unit", "Unit mass (kg/m)", 11), ("mass", "Mass (kg)", 11), ("formula", "Cutting length formula", 60)]
    at = {key: i for i, (key, _, _) in enumerate(cols, 1)}
    col = {key: get_column_letter(i) for key, i in at.items()}  # the column letters, as a formula names them
    top = 7
    for c, (_, h, _) in enumerate(cols, 1):
        cell = ws.cell(top, c, h)
        cell.font, cell.fill, cell.border = Font(bold=True), _HEAD, _BORDER
        cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    r = top
    for it in bbs["items"]:
        r += 1
        d = it["dims"]
        values = {"mark": it["mark"], "description": it["description"], "shape": it["shape"], "dia": it["dia"], "count": it["count"],
                  "members": bbs.get("members", 1), "A": d.get("A"), "B": d.get("B"), "hook": d.get("hook"), "cut": it["cutting_length_mm"],
                  "unit": it["unit_weight_kg_m"], "formula": it["formula"]}
        for key, c in at.items():
            ws.cell(r, c, values.get(key)).border = _BORDER
        # Totals are live formulas so an edited count or length re-prices the schedule.
        bars = f"{col['total_count']}{r}" if grouped else f"{col['count']}{r}"
        if grouped:
            ws.cell(r, at["total_count"], f"={col['count']}{r}*{col['members']}{r}")
        ws.cell(r, at["length"], f"=ROUND({bars}*{col['cut']}{r}/1000,3)")
        ws.cell(r, at["mass"], f"=ROUND({col['length']}{r}*{col['unit']}{r},2)")
        ws.cell(r, at["unit"]).number_format = "0.0000"
    first, last = top + 1, r
    r += 1
    ws.cell(r, 2, "Total").font = Font(bold=True)
    for key in ("length", "mass"):
        ws.cell(r, at[key], f"=SUM({col[key]}{first}:{col[key]}{last})").font = Font(bold=True)
    for c in range(1, len(cols) + 1):
        ws.cell(r, c).border = _BORDER
    r += 2
    for note in bbs["notes"]:
        ws.cell(r, 1, note).font = Font(color="5B6675", italic=True)
        r += 1
    for c, (_, _, w) in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.freeze_panes = ws.cell(top + 1, 1)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    sm = wb.create_sheet("Summary")
    for c, h in enumerate(["Dia (mm)", "Total length (m)", "Mass (kg)"], 1):
        cell = sm.cell(1, c, h)
        cell.font, cell.fill, cell.border = Font(bold=True), _HEAD, _BORDER
    for i, row in enumerate(bbs["summary"], 2):
        for c, v in enumerate([row["dia"], row["length_m"], row["weight_kg"]], 1):
            sm.cell(i, c, v).border = _BORDER
    end = 1 + len(bbs["summary"])
    sm.cell(end + 1, 1, "Total").font = Font(bold=True)
    sm.cell(end + 1, 3, f"=SUM(C2:C{end})").font = Font(bold=True)
    for c, w in enumerate([12, 18, 14], 1):
        sm.column_dimensions[get_column_letter(c)].width = w

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
