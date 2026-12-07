"""Drawings and charts as PNG pictures, for a report format with no vector drawing of its own (the Word report).

Draws the drawing model's views and the chart data exactly as the PDF report does (``pdf_report.view_drawing`` and
``chart_drawing``: the same scale, line weights, colours, text sizes and positions), with Pillow. The pictures are
200 dots per inch, drawn at twice that and scaled down so lines are smooth. Reportlab cannot rasterise here: its
renderers need a C extension (or Cairo) with no build for current Python.

Coordinates are in points with y upwards, as in the PDF; ``_Canvas`` turns them into pixels.
"""

from __future__ import annotations

import io
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

DPI = 200
_SS = 2  # drawn at this multiple, then scaled down
Rgb = tuple[int, int, int]


def _hex(code: str) -> Rgb:
    return int(code[1:3], 16), int(code[3:5], 16), int(code[5:7], 16)


INK, MUTED, RULE = _hex("#1b2430"), _hex("#5b6675"), _hex("#c9d0d9")
WHITE: Rgb = (255, 255, 255)
LAYER_COLOURS = {"concrete": INK, "rebar": _hex("#b42318"), "stirrup": _hex("#1f5fbf"), "dimension": MUTED, "text": INK, "support": MUTED,
                 "centerline": MUTED}
SERIES_COLOURS = (_hex("#2a78d6"), _hex("#eb6834"))

_FONT = Path(__file__).resolve().parents[3] / "assets" / "fonts" / "DejaVuSans.ttf"


@lru_cache(maxsize=64)
def _font(px: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if _FONT.exists():
        return ImageFont.truetype(str(_FONT), px)
    return ImageFont.load_default(px)


class _Canvas:
    """A white picture ``w`` by ``h`` points, y upwards."""

    def __init__(self, w: float, h: float) -> None:
        self.k = DPI / 72 * _SS  # pixels per point while drawing
        self.h = h
        self.img = Image.new("RGB", (max(1, math.ceil(w * self.k)), max(1, math.ceil(h * self.k))), WHITE)
        self.draw = ImageDraw.Draw(self.img)

    def _p(self, x: float, y: float) -> tuple[float, float]:
        return x * self.k, (self.h - y) * self.k

    def _w(self, width: float) -> int:
        return max(1, round(width * self.k))

    def line(self, points: list[tuple[float, float]], colour: Rgb, width: float) -> None:
        self.draw.line([self._p(x, y) for x, y in points], fill=colour, width=self._w(width), joint="curve")

    def circle(self, x: float, y: float, r: float, colour: Rgb, width: float, fill: Rgb | None = None) -> None:
        cx, cy = self._p(x, y)
        rr = r * self.k
        self.draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=colour, fill=fill, width=self._w(width))

    def text(self, x: float, y: float, s: str, size: float, colour: Rgb, anchor: str = "start", rot: float = 0.0) -> None:
        """Text with its baseline at (x, y), aligned at its start, middle or end, turned ``rot`` degrees anticlockwise."""
        font = _font(max(1, round(size * self.k)))
        a = {"start": "ls", "middle": "ms", "end": "rs"}[anchor]
        px, py = self._p(x, y)
        if not rot:
            self.draw.text((px, py), s, font=font, fill=colour, anchor=a)
            return
        x0, y0, x1, y1 = font.getbbox(s, anchor=a)  # about the anchor point
        r = math.ceil(max(math.hypot(u, v) for u in (x0, x1) for v in (y0, y1))) + 2
        layer = Image.new("L", (2 * r, 2 * r), 0)
        ImageDraw.Draw(layer).text((r, r), s, font=font, fill=255, anchor=a)
        layer = layer.rotate(rot, resample=Image.Resampling.BICUBIC, center=(r, r))
        self.img.paste(Image.new("RGB", layer.size, colour), (round(px) - r, round(py) - r), layer)

    def png(self) -> bytes:
        out = self.img.resize((max(1, round(self.img.width / _SS)), max(1, round(self.img.height / _SS))), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        out.save(buf, "PNG", dpi=(DPI, DPI), optimize=True)
        return buf.getvalue()


def view_png(view: dict[str, Any], max_w: float, max_h: float) -> tuple[bytes, float, float]:
    """One drawing-model view to scale within a box (points): the picture and its width and height in points."""
    xmin, ymin, xmax, ymax = view["bounds"]
    scale = min(max_w / max(xmax - xmin, 1e-6), max_h / max(ymax - ymin, 1e-6))
    w, h = (xmax - xmin) * scale, (ymax - ymin) * scale
    c = _Canvas(w, h)

    def X(x: float) -> float:  # noqa: N802
        return (x - xmin) * scale

    def Y(y: float) -> float:  # noqa: N802
        return (y - ymin) * scale

    for it in view["items"]:
        colour = LAYER_COLOURS.get(it.get("layer", "text"), INK)
        t = it["t"]
        if t == "line":
            c.line([(X(it["x1"]), Y(it["y1"])), (X(it["x2"]), Y(it["y2"]))], colour, 0.9 if it["layer"] == "rebar" else 0.5)
        elif t == "polyline":
            pts = [(X(x), Y(y)) for x, y in it["points"]]
            c.line(pts + pts[:1] if it["closed"] else pts, colour, 0.9 if it["layer"] == "concrete" else 0.6)
        elif t == "circle":
            c.circle(X(it["cx"]), Y(it["cy"]), max(it["r"] * scale, 0.8), colour, 0.4, colour if it["filled"] else None)
        elif t == "text":
            c.text(X(it["x"]), Y(it["y"]), it["text"], max(it["h"] * scale, 5.5), colour, it["anchor"], it.get("rot") or 0.0)
        elif t == "leader":
            c.line([(X(it["x"]), Y(it["y"])), (X(it["tx"]), Y(it["ty"]) + 0.3 * it["h"] * scale)], MUTED, 0.4)
            left = it["tx"] < it["x"]  # a label placed to the left of its point reads towards it
            c.text(X(it["tx"]) + (-2 if left else 2), Y(it["ty"]), it["text"], max(it["h"] * scale, 5.5), INK, "end" if left else "start")
        elif t == "dim":
            fs = max(it["h"] * scale, 5.5)
            tick = 0.35 * it["h"] * scale
            if it["horizontal"]:
                yd = (max(it["y1"], it["y2"]) if it["offset"] >= 0 else min(it["y1"], it["y2"])) + it["offset"]
                c.line([(X(it["x1"]), Y(yd)), (X(it["x2"]), Y(yd))], colour, 0.4)
                for x, y in ((it["x1"], it["y1"]), (it["x2"], it["y2"])):
                    c.line([(X(x), Y(y)), (X(x), Y(yd))], colour, 0.25)
                    c.line([(X(x) - tick, Y(yd) - tick), (X(x) + tick, Y(yd) + tick)], colour, 0.6)
                c.text(X((it["x1"] + it["x2"]) / 2), Y(yd) + 0.25 * fs, it["text"], fs, colour, "middle")
            else:
                xd = (max(it["x1"], it["x2"]) if it["offset"] >= 0 else min(it["x1"], it["x2"])) + it["offset"]
                c.line([(X(xd), Y(it["y1"])), (X(xd), Y(it["y2"]))], colour, 0.4)
                for x, y in ((it["x1"], it["y1"]), (it["x2"], it["y2"])):
                    c.line([(X(x), Y(y)), (X(xd), Y(y))], colour, 0.25)
                    c.line([(X(xd) - tick, Y(y) - tick), (X(xd) + tick, Y(y) + tick)], colour, 0.6)
                c.text(X(xd) - 0.25 * fs, Y((it["y1"] + it["y2"]) / 2), it["text"], fs, colour, "middle", 90)
    return c.png(), w, h


def _nice_step(span: float) -> float:
    raw = span / 5.0 if span > 0 else 1.0
    mag = 10 ** math.floor(math.log10(raw))
    return next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)


def chart_png(chart: dict[str, Any], width: float, height: float) -> bytes:
    """A plain x-y chart (points): hairline grid, labelled axes, line series and marked points with their labels."""
    pts = [p for s_ in chart["series"] for p in s_["points"]]
    xmin, xmax = min(0.0, min(p[0] for p in pts)), max(p[0] for p in pts)
    ymin, ymax = min(0.0, min(p[1] for p in pts)), max(p[1] for p in pts)
    xs, ys = _nice_step(xmax - xmin), _nice_step(ymax - ymin)
    xmin, xmax = math.floor(xmin / xs) * xs, math.ceil(xmax * 1.05 / xs) * xs
    ymin, ymax = math.floor(ymin / ys) * ys, math.ceil(ymax * 1.05 / ys) * ys
    left, bottom, right, top = 46.0, 30.0, 10.0, 16.0
    pw, ph = width - left - right, height - bottom - top
    c = _Canvas(width, height)

    def X(v: float) -> float:  # noqa: N802
        return left + (v - xmin) / (xmax - xmin) * pw

    def Y(v: float) -> float:  # noqa: N802
        return bottom + (v - ymin) / (ymax - ymin) * ph

    v = xmin
    while v <= xmax + 1e-9:
        c.line([(X(v), bottom), (X(v), bottom + ph)], RULE, 0.3)
        c.text(X(v), bottom - 10, f"{v:g}", 6.5, MUTED, "middle")
        v += xs
    v = ymin
    while v <= ymax + 1e-9:
        c.line([(left, Y(v)), (left + pw, Y(v))], RULE, 0.3)
        c.text(left - 4, Y(v) - 2.2, f"{v:g}", 6.5, MUTED, "end")
        v += ys
    c.line([(left, bottom), (left + pw, bottom)], MUTED, 0.6)
    c.line([(left, bottom), (left, bottom + ph)], MUTED, 0.6)
    c.text(left + pw / 2, 4, f"{chart['x']['label']} ({chart['x']['unit']})", 7, INK, "middle")
    c.text(10, bottom + ph / 2, f"{chart['y']['label']} ({chart['y']['unit']})", 7, INK, "middle", 90)
    lx = left + 6
    for i, series in enumerate(chart["series"]):
        colour = SERIES_COLOURS[min(i, len(SERIES_COLOURS) - 1)]
        if series["kind"] == "line":
            c.line([(X(p[0]), Y(p[1])) for p in series["points"]], colour, 1.2)
            c.line([(lx, bottom + ph - 4), (lx + 12, bottom + ph - 4)], colour, 1.2)
        else:
            labels = series.get("labels") or []
            for j, p in enumerate(series["points"]):
                c.circle(X(p[0]), Y(p[1]), 2.6, WHITE, 0.6, colour)
                if j < len(labels):
                    c.text(X(p[0]) + 4, Y(p[1]) + 3 + 7 * j, labels[j], 6.5, INK)
            c.circle(lx + 6, bottom + ph - 4, 2.6, WHITE, 0.6, colour)
        c.text(lx + 16, bottom + ph - 6.3, series["name"], 7, INK)
        lx += 22 + 4.2 * len(series["name"])
    return c.png()
