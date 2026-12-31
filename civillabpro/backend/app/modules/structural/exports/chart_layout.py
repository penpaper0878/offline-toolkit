"""The layout of a chart in a report, shared by the PDF's vector chart and the Word report's picture so the two cannot differ.

A chart of the result contract has an x and a y axis and series of points, drawn as a line or as marked points. Its options:

* an axis starts at nothing unless it says ``"from_zero": false`` (years, for one); ``"year": true`` prints its values as years;
* a series takes the colour of its fixed categorical slot (``"slot"``, 1 to 5), so an entity keeps its colour when another series is
  left out; ``"ink": "muted"`` or ``"strong"`` draws it in a neutral ink instead (data and the figure adopted); ``"dashed"`` dashes
  a line, and ``"labels_left"`` sets its points' labels to their left. A series with none of these takes slot 1 if it is the first,
  slot 2 otherwise;
* ``"label_sides"``, one for each point, draws its label to the ``"left"`` or the ``"right"`` of the point, or not at all
  (``"none"``), where labels of points close together would run into each other: the table of the series still names every point.

The five slots are validated together for colour-blind separation on the white page (light mode); three sit below 3:1 contrast, so a
chart using them carries its figures in a table too (the calculation sheet). The legend sits inside the plot's top edge where it fits
on one line, above the plot in as many lines as it needs where it does not.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

SLOTS = ("#2a78d6", "#eb6834", "#00b894", "#f2a600", "#ee7fac")  # blue, orange, aqua, yellow, magenta
INK_MUTED = "#7c8794"
INK_STRONG = "#17202b"
LEFT, BOTTOM, RIGHT, TOP = 46.0, 30.0, 10.0, 16.0
LEGEND_ROW = 10.0  # points between the lines of a legend above the plot
DASH = (3.0, 2.0)  # on, off


def series_colour(i: int, series: dict[str, Any]) -> str:
    ink = series.get("ink")
    if ink == "muted":
        return INK_MUTED
    if ink == "strong":
        return INK_STRONG
    slot = series.get("slot")
    if isinstance(slot, int) and 1 <= slot <= len(SLOTS):
        return SLOTS[slot - 1]
    return SLOTS[min(i, 1)]


def axis_label(axis: dict[str, Any]) -> str:
    return f"{axis['label']} ({axis['unit']})" if axis.get("unit") else str(axis["label"])


def tick_text(v: float, axis: dict[str, Any]) -> str:
    return f"{v:.0f}" if axis.get("year") else f"{v:g}"


def legend_width(series: dict[str, Any]) -> float:
    return 22 + 4.2 * len(series["name"])


def nice_step(span: float) -> float:
    raw = span / 5.0 if span > 0 else 1.0
    mag = 10 ** math.floor(math.log10(raw))
    return next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)


def _range(lo: float, hi: float, from_zero: bool) -> tuple[float, float, float]:
    if from_zero:
        lo = min(0.0, lo)
        step = nice_step(hi - lo)
        return math.floor(lo / step) * step, math.ceil(hi * 1.05 / step) * step, step
    span = (hi - lo) or abs(hi) or 1.0
    step = nice_step(span)
    return math.floor(lo / step) * step, math.ceil((hi + 0.03 * span) / step) * step, step


@dataclass(frozen=True)
class Frame:
    xmin: float
    xmax: float
    xs: float
    ymin: float
    ymax: float
    ys: float
    left: float
    bottom: float
    pw: float
    ph: float
    legend: list[tuple[int, float, float]] = field(default_factory=list)  # (series, x, y of its marker)
    xt: tuple[float, ...] = ()  # the x axis's own ticks, where the chart gives them (the diameters offered)

    def X(self, v: float) -> float:  # noqa: N802
        return self.left + (v - self.xmin) / (self.xmax - self.xmin) * self.pw

    def Y(self, v: float) -> float:  # noqa: N802
        return self.bottom + (v - self.ymin) / (self.ymax - self.ymin) * self.ph

    def x_ticks(self) -> list[float]:
        return list(self.xt) if self.xt else _ticks(self.xmin, self.xmax, self.xs)

    def y_ticks(self) -> list[float]:
        return _ticks(self.ymin, self.ymax, self.ys)


def _ticks(lo: float, hi: float, step: float) -> list[float]:
    out, v = [], lo
    while v <= hi + 1e-9:
        out.append(v)
        v += step
    return out


def frame(chart: dict[str, Any], width: float, height: float) -> Frame:
    pts = [p for s in chart["series"] for p in s["points"]]
    xmin, xmax, xs = _range(min(p[0] for p in pts), max(p[0] for p in pts), chart["x"].get("from_zero", True))
    xt = tuple(sorted(chart["x"].get("ticks") or ()))
    if xt:  # ticks of the chart's own, the axis from the first to the last
        xmin, xmax, xs = min(xt[0], *(p[0] for p in pts)), max(xt[-1], *(p[0] for p in pts)), xs
    ymin, ymax, ys = _range(min(p[1] for p in pts), max(p[1] for p in pts), chart["y"].get("from_zero", True))
    pw = width - LEFT - RIGHT
    widths = [legend_width(s) for s in chart["series"]]
    if sum(widths) <= pw - 6:  # one line inside the plot's top edge
        ph = height - BOTTOM - TOP
        legend, x = [], LEFT + 6
        for i, w in enumerate(widths):
            legend.append((i, x, BOTTOM + ph - 4))
            x += w
        return Frame(xmin, xmax, xs, ymin, ymax, ys, LEFT, BOTTOM, pw, ph, legend, xt)
    rows: list[list[int]] = [[]]
    used = 0.0
    for i, w in enumerate(widths):
        if rows[-1] and used + w > pw:
            rows.append([])
            used = 0.0
        rows[-1].append(i)
        used += w
    ph = height - BOTTOM - TOP - LEGEND_ROW * len(rows)
    legend = []
    for r, row in enumerate(rows):
        x, y = LEFT, BOTTOM + ph + 8 + LEGEND_ROW * (len(rows) - 1 - r)
        for i in row:
            legend.append((i, x, y))
            x += widths[i]
    return Frame(xmin, xmax, xs, ymin, ymax, ys, LEFT, BOTTOM, pw, ph, legend, xt)


LABEL_EM = 3.6  # the width of a character of a 6.5 point label, near enough to keep a label within the chart


def label_places(fr: Frame, series: dict[str, Any]) -> list[tuple[float, float, str] | None]:
    """Where each point's label is drawn, as how far across and up from its point it starts and its alignment, or None where it is
    not drawn: to the right of its point, or the left where the series says so (``"labels_left"``, or the point's side in
    ``"label_sides"``), and nowhere where its side is ``"none"``; on the other side where it would run off the chart and fits there,
    as on screen. A label sits 3 points above its point, and 7 more for each label drawn for a point before it within 12 points, so
    labels of points that coincide (two load cases) do not overprint."""
    points, labels, sides = series["points"], series.get("labels") or [], series.get("label_sides") or []
    out: list[tuple[float, float, str] | None] = []
    drawn: list[list[float]] = []
    for j, p in enumerate(points):
        side = sides[j] if j < len(sides) else "left" if series.get("labels_left") else "right"
        if j >= len(labels) or side == "none":
            out.append(None)
            continue
        wide, x = 4 + len(labels[j]) * LABEL_EM, fr.X(p[0])
        off_right, off_left = x + wide > fr.left + fr.pw + RIGHT, x - wide < fr.left
        if side == "right" and off_right and not off_left:
            side = "left"
        elif side == "left" and off_left and not off_right:
            side = "right"
        near = sum(1 for q in drawn if math.hypot(fr.X(q[0]) - fr.X(p[0]), fr.Y(q[1]) - fr.Y(p[1])) < 12)
        out.append((-4.0, 3 + 7 * near, "end") if side == "left" else (4.0, 3 + 7 * near, "start"))
        drawn.append(p)
    return out


def dashes(points: list[tuple[float, float]], on: float = DASH[0], off: float = DASH[1]) -> list[list[tuple[float, float]]]:
    """A polyline cut into its dashes, for a renderer with no dashed line of its own."""
    out: list[list[tuple[float, float]]] = []
    drawing, left = True, on
    cur: list[tuple[float, float]] = [points[0]] if points else []
    for (x0, y0), (x1, y1) in zip(points, points[1:], strict=False):
        seg = math.hypot(x1 - x0, y1 - y0)
        pos = 0.0
        while seg - pos > left:
            pos += left
            t = pos / seg
            pt = (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
            if drawing:
                out.append([*cur, pt])
            cur = [pt]
            drawing, left = not drawing, (on if not drawing else off)
        left -= seg - pos
        if drawing:
            cur.append((x1, y1))
        else:
            cur = [(x1, y1)]
    if drawing and len(cur) >= 2:
        out.append(cur)
    return out
