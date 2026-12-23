"""A QR code as SVG, for an authenticator app to read a two-factor key from the screen (IDN-015).

ReportLab's encoder (already used for the reports) chooses the smallest version that holds the text at error correction level M;
the dark modules are drawn as one path, on white with the four-module quiet zone the standard asks for, so it scans on the dark
theme too.
"""

from __future__ import annotations

from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel

QUIET = 4  # modules of white all round (ISO/IEC 18004 quiet zone)


def matrix(text: str) -> list[list[bool]]:
    """The modules, row by row, dark as True."""
    qr = QRCode(None, QRErrorCorrectLevel.M)
    qr.addData(text)
    qr.make()
    n = qr.getModuleCount()
    return [[bool(qr.isDark(r, c)) for c in range(n)] for r in range(n)]


def svg(text: str, module_px: int = 5) -> str:
    """An SVG of the code, ``module_px`` pixels a module as drawn by default (it scales)."""
    m = matrix(text)
    size = len(m) + 2 * QUIET
    runs = []
    for r, row in enumerate(m):
        c = 0
        while c < len(row):
            if row[c]:
                start = c
                while c < len(row) and row[c]:
                    c += 1
                runs.append(f"M{start + QUIET} {r + QUIET}h{c - start}v1h-{c - start}z")
            else:
                c += 1
    px = size * module_px
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="{px}" height="{px}" shape-rendering="crispEdges">'
            f'<rect width="{size}" height="{size}" fill="#fff"/><path fill="#000" d="{"".join(runs)}"/></svg>')
