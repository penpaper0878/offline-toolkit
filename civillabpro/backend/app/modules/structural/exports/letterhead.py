"""The organisation's letterhead on its documents (PLAT-017), shared by every report and schedule.

* A logo, when there is one, takes a panel at the left of the title block, across its three rows.
* The address and contact details make one line at the foot of every page, above the footer: "address lines, joined  |  contact".
* A schedule (Excel) has no page furniture, so it carries the name, address and contact as cells at the top right. It has no
  logo: a picture floating over cells that people edit and re-sort gets in the way.

``meta`` is a report's title block: ``organization``, ``address``, ``contact`` and ``logo`` (PNG bytes or none) come from
``identity.service.letterhead``.
"""

from __future__ import annotations

import io
from typing import Any

from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet
from PIL import Image

LOGO_PANEL_MM = 34.0  # the title block's logo panel: a logo prints within 30 by 17.6 mm, best about twice as wide as tall
LOGO_PAD_MM = 2.0
SEP = "  |  "


def address_line(meta: dict[str, Any]) -> str:
    """The foot-of-page line: the address's lines joined with commas, then the contact details; empty when neither is set."""
    address = ", ".join(line.strip() for line in str(meta.get("address") or "").splitlines() if line.strip())
    return SEP.join(part for part in (address, str(meta.get("contact") or "").strip()) if part)


def logo_fit(png: bytes, box_w: float, box_h: float) -> tuple[float, float]:
    """The logo's size inside a box, its proportions kept (any unit, the box's)."""
    with Image.open(io.BytesIO(png)) as im:
        w, h = im.size
    k = min(box_w / w, box_h / h)
    return w * k, h * k


def xlsx_letterhead(ws: Worksheet, meta: dict[str, Any], col: int) -> None:
    """The organisation's name, address and contact as the first rows of column ``col``. The cells to its right must be empty
    in those rows, so a long line runs on into them."""
    rows = [(meta.get("organization") or "", Font(bold=True, size=12)), (address_line({"address": meta.get("address")}), Font(color="5B6675")),
            (str(meta.get("contact") or ""), Font(color="5B6675"))]
    r = 1
    for text, font in rows:
        if text:
            ws.cell(r, col, text).font = font
            r += 1
