"""Rules of IS 4111 (Part 1):1986, Code of practice for ancillary structures in sewerage system, Part 1 Manholes, as commonly published.

This module holds what the manholes engine takes from the code: the internal sizes of manholes by their depth, circular and
rectangular, the least clear opening of the access, the spacing of the steps and the working chamber of a deep manhole. The drop
that calls for a drop connection, 600 mm, is the CPHEEO manual's as well (``app.engineering.cpheeo_sewerage.DROP_M``). The code's
clause numbers have not been confirmed against a printed copy, so its values are cited to the code as a whole (D53);
docs/CODE_REGISTER.md lists them to be cross-checked.

Pure Python: no framework imports are allowed in ``app.engineering``.
"""

from __future__ import annotations

from dataclasses import dataclass

CODE = "IS 4111 (Part 1):1986"

# Circular manholes, the internal diameter by the depth: 900 mm for depths above 0.9 m and up to 1.65 m; 1200 mm above 1.65 m up to
# 2.30 m; 1500 mm above 2.30 m up to 9.0 m; 1800 mm above 9.0 m up to 14.0 m. (internal diameter mm, greatest depth m)
CIRCULAR: tuple[tuple[float, float], ...] = ((900.0, 1.65), (1200.0, 2.30), (1500.0, 9.0), (1800.0, 14.0))
# Rectangular manholes, internal length along the sewer by width across it: 900 x 800 mm for depths less than 0.9 m; 1200 x 900 mm
# for depths from 0.9 m to 2.5 m. (length mm, width mm, greatest depth m, the depth less than the greatest)
RECTANGULAR: tuple[tuple[float, float, float, bool], ...] = ((900.0, 800.0, 0.9, True), (1200.0, 900.0, 2.5, False))
GREATEST_DEPTH_M = 14.0  # the deepest manhole the sizes serve

OPENING_MM = 560.0  # the least clear opening of a manhole's access, under its cover
STEP_SPACING_MM = 300.0  # the steps' vertical spacing, the greatest
WORKING_HEIGHT_M = 2.0  # the height of a deep manhole's working chamber above its benching, the least
TOL = 1e-9


@dataclass(frozen=True)
class Chamber:
    """A manhole's chamber: circular (its internal diameter) or rectangular (its internal length along the sewer and width across
    it), in mm, and the greatest depth, m, the code gives it for (strictly less, for the shallowest rectangular)."""

    shape: str  # "circular" or "rectangular"
    length: float  # along the sewer: the diameter of a circular chamber
    width: float  # across the sewer
    depth: float
    below: bool = False

    def serves(self, depth_m: float) -> bool:
        """Whether a manhole of this depth may have the chamber: a larger chamber serves every shallower depth."""
        return depth_m < self.depth - TOL if self.below else depth_m <= self.depth + TOL

    def name(self) -> str:
        return f"{self.length:g} mm dia" if self.shape == "circular" else f"{self.length:g} x {self.width:g} mm"


CIRCULAR_CHAMBERS: tuple[Chamber, ...] = tuple(Chamber("circular", d, d, h) for d, h in CIRCULAR)
RECTANGULAR_CHAMBERS: tuple[Chamber, ...] = tuple(Chamber("rectangular", a, b, h, below) for a, b, h, below in RECTANGULAR)


def chamber_for_depth(shape: str, depth_m: float) -> Chamber | None:
    """The size the code gives for a manhole of this depth: the smallest of its shape that serves the depth, a rectangular
    manhole deeper than 2.5 m being circular; None deeper than 14.0 m."""
    listed = RECTANGULAR_CHAMBERS if shape == "rectangular" else ()
    for c in listed + CIRCULAR_CHAMBERS:
        if c.serves(depth_m):
            return c
    return None


def chambers(shape: str) -> tuple[Chamber, ...]:
    """The chambers a manhole of this shape may have, smallest first: a rectangular manhole's two, then the circular ones wider
    than them (a manhole the rectangular ones do not serve is circular)."""
    if shape == "rectangular":
        widest = max(c.width for c in RECTANGULAR_CHAMBERS)
        return RECTANGULAR_CHAMBERS + tuple(c for c in CIRCULAR_CHAMBERS if c.width > widest)
    return CIRCULAR_CHAMBERS
