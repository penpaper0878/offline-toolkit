"""Rows of a CSV file or of an Excel workbook's first sheet, as the client sends them: CSV as text, Excel as base64.

Shared by the imports (schedules of rates, the register of standards, clause indexes). Every cell comes back as stripped text; a
whole number held as a float by Excel ("12.0") comes back as "12".
"""

from __future__ import annotations

import base64
import binascii
import csv
import io
from typing import Any

from app.core.errors import Invalid


def _cell(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def read_rows(filename: str, content: str | None, content_base64: str | None) -> list[list[str]]:
    name = filename.lower()
    if name.endswith((".xlsx", ".xlsm")):
        import openpyxl

        if not content_base64:
            raise Invalid("An Excel file is sent as base64.")
        try:
            raw = base64.b64decode(content_base64, validate=True)
            wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        except (binascii.Error, ValueError, OSError, KeyError) as e:
            raise Invalid(f"The file could not be read as an Excel workbook: {e}") from e
        ws = wb.worksheets[0]
        return [[_cell(v) for v in row] for row in ws.iter_rows(values_only=True)]
    if name.endswith((".csv", ".txt")):
        if content is None:
            raise Invalid("A CSV file is sent as text.")
        return [[c.strip() for c in row] for row in csv.reader(io.StringIO(content))]
    raise Invalid("Import a CSV file or an Excel workbook (.xlsx).")


def csv_text(rows: list[list[Any]]) -> str:
    """Rows as CSV text, with a byte order mark so Excel reads it as UTF-8."""
    out = io.StringIO()
    out.write("﻿")
    csv.writer(out, lineterminator="\r\n").writerows([["" if v is None else v for v in row] for row in rows])
    return out.getvalue()
