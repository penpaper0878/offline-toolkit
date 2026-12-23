"""Earthwork and levelling course of a footing, for its take-off (interpretations 121 and 214).

The levelling course is plain concrete t thick, m wider all round than each pad it carries (75 mm and 150 mm unless entered).
Given the founding depth (from the ground to the underside of the footing, the top of the levelling course), each pit is the
plan of its levelling course, widened all round by the working space w (none unless entered), at the levelling course's
underside, its sides rising to the ground vertically or sloping s horizontal to 1 vertical (vertical unless entered). A trench
dug only for a member that has no levelling course of its own (a strap between its pads) is that member's plan widened the
same way, from the founding level. Where pits and trenches meet the ground is dug once: the excavation is the volume of their
union, integrated exactly over the depth. The backfill is the excavation less what is built in it: the levelling course, the
footing, and each column from the top of the concrete under it up to the ground. Volumes in m3; lengths in mm.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic import Field

from app.engineering import polygon as pg
from app.engineering.polygon import Polygon

PCC_THICKNESS_MM = 75.0
PCC_MARGIN_MM = 150.0  # all round each pad


def _field(default: float, title: str, unit: str, description: str, **kw: Any) -> Any:
    return Field(default, title=title, description=description, json_schema_extra={"group": "Earthwork", "unit": unit}, **kw)


def pcc_thickness_field(what: str = "the footing") -> Any:
    return _field(PCC_THICKNESS_MM, "Levelling course", "mm", f"The thickness of the plain concrete under {what}; 0 for none", ge=0, le=300)


def pcc_margin_field(what: str = "the footing") -> Any:
    return _field(PCC_MARGIN_MM, "Levelling course margin", "mm", f"How far the levelling course reaches beyond {what} all round", ge=0, le=1000)


def working_space_field() -> Any:
    return _field(0.0, "Working space", "mm", "At the bottom of the excavation, beyond the levelling course all round. With a founding depth", ge=0, le=3000)


def side_slope_field() -> Any:
    return _field(0.0, "Side slope", "H : 1 V", "Of the excavation, horizontal to 1 vertical; 0 for vertical sides. With a founding depth", ge=0, le=3)


@dataclass(frozen=True)
class Dig:
    """How the footing is set and dug: the levelling course's thickness and margin, the working space beyond it at the bottom
    of the excavation, and the slope of its sides (horizontal to 1 vertical)."""

    pcc_thickness: float = PCC_THICKNESS_MM
    pcc_margin: float = PCC_MARGIN_MM
    working_space: float = 0.0
    side_slope: float = 0.0


def dig_of(inp: Any) -> Dig:
    """The element's inputs read as a Dig."""
    return Dig(inp.pcc_thickness_mm, inp.pcc_margin_mm, inp.working_space_mm, inp.side_slope)


def box(x0: float, x1: float, y0: float, y1: float) -> Polygon:
    """A rectangle with its sides on x0, x1 and y0, y1, as half-planes."""
    return ((1.0, 0.0, x1), (0.0, 1.0, y1), (-1.0, 0.0, -x0), (0.0, -1.0, -y0))


@dataclass(frozen=True)
class Earthwork:
    pcc_m3: float
    excavation_m3: float | None  # None without a founding depth
    backfill_m3: float | None

    def quantities(self) -> dict[str, float]:
        """The figures for the take-off, to 0.001 m3; excavation and backfill only when measured."""
        out = {"pcc_m3": round(self.pcc_m3, 3)}
        if self.excavation_m3 is not None and self.backfill_m3 is not None:
            out |= {"excavation_m3": round(self.excavation_m3, 3), "backfill_m3": round(self.backfill_m3, 3)}
        return out


def _simpson(f: Any, a: float, b: float) -> float:
    return (b - a) / 6.0 * (f(a) + 4.0 * f((a + b) / 2.0) + f(b))


def _axis_box(poly: Polygon) -> tuple[float, float, float, float] | None:
    """(x0, x1, y0, y1) of a polygon that is a rectangle with its sides along the axes, else None."""
    sides = {(round(nx, 12), round(ny, 12)): d for nx, ny, d in poly}
    if len(poly) != 4 or set(sides) != {(1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0)}:
        return None
    return -sides[(-1.0, 0.0)], sides[(1.0, 0.0)], -sides[(0.0, -1.0)], sides[(0.0, 1.0)]


def _union_area(boxes: list[tuple[float, float, float, float]]) -> float:
    """The area covered by rectangles along the axes: the grid of their sides, each cell counted once if any covers it."""
    xs = sorted({v for b in boxes for v in b[:2]})
    ys = sorted({v for b in boxes for v in b[2:]})
    total = 0.0
    for x0, x1 in zip(xs, xs[1:], strict=False):
        xm = (x0 + x1) / 2.0
        for y0, y1 in zip(ys, ys[1:], strict=False):
            ym = (y0 + y1) / 2.0
            if any(b[0] <= xm <= b[1] and b[2] <= ym <= b[3] for b in boxes):
                total += (x1 - x0) * (y1 - y0)
    return total


def dug_volume(parts: list[tuple[Polygon, float]], working_space: float, slope: float) -> float:
    """The volume (mm3) of the union of pits, each (its plan at the bottom before the working space, the depth of its bottom
    below the ground). At a depth y a pit is its plan widened by w + s (bottom - y). One pit: Simpson's rule over the depth,
    exact as the area of a convex plan widened with mitred corners is a quadratic in the widening. Several: rectangles along
    the axes, their union's area taken cell by cell, exact by Simpson's rule between the depths where the order of their
    sides changes (a pit's bottom, or two sides passing each other)."""
    parts = [(p, b) for p, b in parts if b > 0]
    if not parts:
        return 0.0
    w, s = working_space, slope
    if len(parts) == 1:
        poly, bottom = parts[0]
        return _simpson(lambda y: pg.area(pg.inset(poly, -(w + s * (bottom - y)))), 0.0, bottom)
    boxes = [_axis_box(p) for p, _ in parts]
    if any(b is None for b in boxes):
        raise ValueError("Pits that meet are measured only as rectangles along the axes.")
    placed = [(bx, b) for bx, (_, b) in zip(boxes, parts, strict=True) if bx is not None]
    deepest = max(b for _, b in placed)
    # each side is c + sign (w + s (bottom - y)) = (c + sign (w + s bottom)) - sign s y, for y up to its pit's bottom
    sides: list[tuple[int, float, float]] = []  # (axis, value at y = 0, rate per unit depth)
    for bx, b in placed:
        for axis, (lo, hi) in enumerate(((bx[0], bx[1]), (bx[2], bx[3]))):
            sides += [(axis, lo - (w + s * b), s), (axis, hi + (w + s * b), -s)]
    cuts = {0.0, deepest, *(b for _, b in placed)}
    for i, (ai, ci, ri) in enumerate(sides):
        for aj, cj, rj in sides[i + 1:]:
            if ai == aj and ri != rj:
                y = (cj - ci) / (ri - rj)
                if 0.0 < y < deepest:
                    cuts.add(y)

    def piece(top: float, bottom: float) -> float:  # the pits reaching below this layer, their sides in one order through it
        here = [(bx, b) for bx, b in placed if b >= bottom]

        def area(y: float) -> float:
            rects = []
            for bx, b in here:
                d = w + s * (b - y)
                rects.append((bx[0] - d, bx[1] + d, bx[2] - d, bx[3] + d))
            return _union_area(rects)

        return _simpson(area, top, bottom)

    levels = sorted(cuts)
    return sum(piece(a, b) for a, b in zip(levels, levels[1:], strict=False))


def earthwork(pads: list[Polygon], trenches: list[Polygon], concrete_m3: float, columns: list[tuple[float, float, float]],
              founding_mm: float | None, dig: Dig | None = None) -> Earthwork:
    """pads: the plan of each pad that stands on a levelling course (the course is dig.pcc_margin wider all round, with mitred
    corners; with none, the pit starts from the pad's plan); trenches: the plan of each member dug to the founding level
    without one; concrete_m3: the footing's concrete, all below the ground; columns: (width, depth, height of the concrete
    under it above the founding level)."""
    dig = dig or Dig()
    t = dig.pcc_thickness
    beds = [pg.inset(p, -(dig.pcc_margin if t > 0 else 0.0)) for p in pads]  # without a levelling course, the pads' own plans
    pcc = sum(pg.area(b) for b in beds) * t * 1e-9
    if founding_mm is None:
        return Earthwork(pcc, None, None)
    parts = [(b, founding_mm + t) for b in beds] + [(tr, founding_mm) for tr in trenches]
    excavation = dug_volume(parts, dig.working_space, dig.side_slope) * 1e-9
    stubs = sum(b * d * max(founding_mm - top, 0.0) for b, d, top in columns) * 1e-9
    return Earthwork(pcc, excavation, excavation - pcc - concrete_m3 - stubs)


def basis(e: Earthwork, founding_mm: float | None, what: str = "the footing", columns: str = "the column", concrete: str = "",
          dig: Dig | None = None) -> list[str]:
    """The lines of the take-off's basis that describe the earthwork."""
    dig = dig or Dig()
    t, m, w, s = dig.pcc_thickness, dig.pcc_margin, dig.working_space, dig.side_slope
    reach = f"{m:.0f} mm wider all round" if m > 0 else f"no wider than {what}"
    lines = [f"Levelling course of plain concrete under {what}, {t:.0f} mm thick and {reach}." if t > 0 else f"No levelling course under {what}."]
    if e.excavation_m3 is None:
        lines.append("Excavation and backfill: enter the founding depth to measure them.")
    else:
        bottom = "the underside of the levelling course" if t > 0 else "the founding level"
        plan = "its plan" if t > 0 else "the plan of " + what
        room = f"with a working space of {w:.0f} mm all round" if w > 0 else "with no working space"
        sides = f"its sides sloping {s:g} horizontal to 1 vertical" if s > 0 else "with vertical sides"
        less = "the levelling course, " if t > 0 else ""
        lines.append(f"Excavation from the ground to {bottom}, {founding_mm + t:.0f} mm deep, to {plan} {room} and {sides}; backfill: the "
                     f"excavation less {less}the concrete of {concrete or what} and {columns} below the ground.")
    return lines
