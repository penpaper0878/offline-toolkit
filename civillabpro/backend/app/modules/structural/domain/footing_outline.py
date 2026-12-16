"""The outline of an isolated footing: a flat, sloped or stepped top (IS 456:2000, Cl. 34.1.1).

Plan L x B centred on the column, x along L and y along B. A flat footing is D deep throughout. A sloped footing is D_e deep
at its edges and rises in four planes, which meet along the hips, to a level top L_t x B_t (the column with a margin round it
for its formwork) at the depth D. A stepped footing is a lower step D_e deep with an upper step L_t x B_t on it, D deep in
all. Heights are measured from the underside, in mm.

The section across the footing at any vertical plane widens downward from its top: the level top (or the upper step) is
narrowest, and the full width is reached at the depth where the slope (or the step) ends. ``across`` gives that section as an
``rc_section.Tiered`` outline. Pure geometry: no framework imports.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from app.engineering.rc_section import Tiered

Top = Literal["flat", "sloped", "stepped"]
STEEP_SLOPE = 0.5  # rise over run: a sloped face steeper than 1 vertical in 2 horizontal is cast against top formwork (practice)
FRUSTUM_SLOPE = 0.5  # Cl. 34.4, note: the frustum's sides slope at 1 vertical to 2 horizontal


@dataclass(frozen=True)
class Outline:
    top: Top
    L: float
    B: float
    D: float  # at the column
    De: float  # at the edges (sloped) or the lower step (stepped); D for a flat footing
    Lt: float  # level top or upper step, along L
    Bt: float  # along B

    @property
    def rise(self) -> float:
        return self.D - self.De

    def run(self, along: str) -> float:
        """Horizontal extent of the slope (or the lower step's tread) in the direction of L or B."""
        return (self.L - self.Lt) / 2.0 if along == "L" else (self.B - self.Bt) / 2.0

    def slope(self, along: str) -> float:
        """Rise over run of the sloped faces met moving along L or B; 0 unless sloped."""
        return self.rise / self.run(along) if self.top == "sloped" else 0.0

    def height(self, x: float, y: float) -> float:
        """Height of the top above the underside at the plan point (x, y) from the centre."""
        if self.top == "flat":
            return self.D
        if self.top == "stepped":
            return self.D if abs(x) < self.Lt / 2.0 - 1e-9 and abs(y) < self.Bt / 2.0 - 1e-9 else self.De
        fx = (self.L / 2.0 - abs(x)) / self.run("L")
        fy = (self.B / 2.0 - abs(y)) / self.run("B")
        return self.De + self.rise * max(min(1.0, fx, fy), 0.0)

    def across(self, along: str, u: float) -> Tiered:
        """The section cut by the vertical plane at the distance u from the centre, square to the direction ``along`` (the
        section that bars along L cross at x = u), as an outline widening down from its top."""
        width = self.B if along == "L" else self.L
        half = (self.L if along == "L" else self.B) / 2.0
        top_width = self.Bt if along == "L" else self.Lt
        if self.top == "flat":
            return Tiered(width, width, self.D, 0.0)
        if self.top == "stepped":
            if u < (self.Lt if along == "L" else self.Bt) / 2.0 - 1e-9:
                return Tiered(top_width, width, self.D, self.rise, stepped=True)
            return Tiered(width, width, self.De, 0.0)
        # the level part of the cut, at the fraction f of the rise, spans the width less a run of the other direction's
        # slope at that fraction on each side; it widens to the full width at the height D_e
        f = max(min(1.0, (half - u) / self.run(along)), 0.0)
        other = self.run("B" if along == "L" else "L")
        return Tiered(width - 2.0 * other * f, width, self.De + self.rise * f, self.rise * f)

    def least_height(self, hx: float, hy: float) -> float:
        """The least height of the top on the rectangle |x| = hx, |y| = hy (a perimeter round the column): at its corners."""
        return self.height(hx, hy)

    def volume(self) -> float:
        """mm3. The sloped top is a prismatoid between L x B and L_t x B_t, so h/6 (A_1 + A_2 + 4 A_m) is exact."""
        if self.top == "flat":
            return self.L * self.B * self.D
        if self.top == "stepped":
            return self.L * self.B * self.De + self.Lt * self.Bt * self.rise
        return self.L * self.B * self.De + self.rise / 6.0 * (self.L * self.B + self.Lt * self.Bt + (self.L + self.Lt) * (self.B + self.Bt))

    def sloped_faces(self) -> dict[str, float]:
        """Area of the two sloped faces met moving along L and of the two met moving along B, mm2 (each pair)."""
        if self.top != "sloped":
            return {"L": 0.0, "B": 0.0}
        return {"L": (self.B + self.Bt) * math.hypot(self.run("L"), self.rise), "B": (self.L + self.Lt) * math.hypot(self.run("B"), self.rise)}

    def formwork(self) -> float:
        """mm2: the vertical sides, and the sloped faces steeper than 1 in 2."""
        sides = 2.0 * (self.L + self.B) * self.De
        if self.top == "flat":
            return sides
        if self.top == "stepped":
            return sides + 2.0 * (self.Lt + self.Bt) * self.rise
        faces = self.sloped_faces()
        return sides + sum(faces[a] for a in ("L", "B") if self.slope(a) > STEEP_SLOPE + 1e-12)

    def frustum_reach(self, along: str, column: float) -> float:
        """Cl. 34.4, note: how far beyond the column's face, moving along L or B, the frustum of 1 in 2 may spread and stay
        within the concrete under the sloped or stepped top (mm; infinite where the top does not limit it). The frustum's side
        at the distance g beyond the face lies g/2 below the column's base, which must not be above the top there."""
        margin = ((self.Lt if along == "L" else self.Bt) - column) / 2.0
        if self.top == "sloped":
            s = self.slope(along)
            return math.inf if s <= FRUSTUM_SLOPE else s * margin / (s - FRUSTUM_SLOPE)
        if self.top == "stepped":
            return math.inf if margin * FRUSTUM_SLOPE >= self.rise - 1e-9 else margin
        return math.inf
