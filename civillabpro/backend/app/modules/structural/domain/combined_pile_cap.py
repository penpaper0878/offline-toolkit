"""Pile cap for columns in a line: a rectangular RCC cap of uniform depth on a group of piles, under two, three or four rectangular
columns on its long axis (STR-065; three and four, STR-072), to IS 456:2000 and IS 2911 (Part 1/Sec 2):2010.

The piles stand in rows along L, the line of the columns: two to eight piles in a row, in one, two or three rows across B, at one
spacing; "fewest piles" tries rows of up to six, or up to eight where the line of columns is long enough to need them
(interpretation 240). The group is centred on the resultant of the columns' service loads, set out to 25 mm from column 1, and the cap is
symmetric about it: the piles' extent with one diameter and twice the overhang, and at least 100 mm beyond each column
(interpretation 236). "Fewest piles" tries the layouts in order of their number of piles and, among those of one number, takes the
one whose cap passes with the least concrete.

The cap is rigid (interpretations 160, 236): each pile takes (sum P + W)/n and its share of the moments about the group's centroid,
those of the columns' loads at their offsets and the columns' own moments. The factored reactions come from the columns only. The
cap is designed as a combined footing on piles (interpretation 237):

* along, a beam on the piles: the columns' loads and moments spread over their depths, each line of piles across a point
  reaction. Bending at the faces of the columns (Cl. 34.2.3.2) and at each line of piles outside them; the greatest sagging gives
  the bottom bars along, uniform across the width (Cl. 34.3.1), and any hogging (over piles between the columns, or beyond them
  where piles pull) top bars along, bent down at both ends; each at least the minimum for slabs (Cl. 26.5.2.1);
* across, each column's load and moment across carried in a band under it, the column's depth and 0.75 d each side (as
  interpretation 96) but not past the middle of the gap to its neighbours, to the rows of piles, shared as by a rigid cross beam; the moment at the column's face on the heavier side;
  the minimum steel across outside the bands;
* one-way shear at d from each face of each column, along over the whole width and across in the bands, the piles' reactions
  shared by Cl. 34.2.4.2 on the side away from the column, the other columns' loads with them where they stand on that side; the
  shear at the faces within tau_c,max (interpretation 162);
* punching round each column at d/2 (Cl. 31.6.1), or round neighbouring columns together where their perimeters meet: the loads
  less the piles within,
  shared by Cl. 34.2.4.2 on their distance beyond it (interpretation 163), with the moments' share on a closed perimeter (Cl. 31.3.3,
  31.6.2.2; interpretation 133, the piles within in place of the pressure); punching round the most stressed pile, on the arc of its
  perimeter within the cap;
* every bottom bar bent up at both ends to the top cover and developed beyond its critical sections; the columns' bars in
  compression and the piles' in tension within the depth (interpretation 164); bearing under each column (Cl. 34.4); side-face bars
  in a cap deeper than 750 mm (Cl. 26.5.1.3; interpretation 192); IS 2911's spacing, overhang, embedment and cover (interpretation
  165).

Directions: L, the length, runs along the line of the columns, column 1 to the left; B, the width, across it. x runs along L and y
along B from the group's centroid, which is the cap's centre.

Worked example (the defaults): columns 500 x 500 (2500 kN) and 600 x 600 (3500 kN) at 3600, piles 500 mm in diameter carrying
1000 kN each, friction piles at 1500, overhang 150, M25 / Fe 415. tests/handcheck/check_combined_pile_cap.py reproduces the results
independently.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.engineering import is456, punching
from app.engineering import is456_slabs as sl
from app.engineering.rebar import bar_area, bend_radius
from app.engineering.trace import CalcSheet
from app.modules.structural.domain import earthwork as ew
from app.modules.structural.domain import footing as iso
from app.modules.structural.domain import pile_cap as pc
from app.modules.structural.domain.footing import BEND_90_VALUE, FOOTING_MIN_COVER, PRACTICAL_MIN_SPACING, bars_across

_f, _n = iso._f, iso._n

ELEMENT_TYPE = "combined_pile_cap"
ENGINE_VERSION = "1.1.0"
PILES = pc.PILES
CODE_BASIS = pc.CODE_BASIS
REF = is456.CODE

CAP_BAR_DIAMETERS = pc.CAP_BAR_DIAMETERS
STEP = pc.STEP
GRID = 25.0  # the group is set out from column 1 in 25 mm steps (interpretation 236)
MAX_DEPTH = pc.MAX_DEPTH
EDGE_ABOVE_PILES = pc.EDGE_ABOVE_PILES
MIN_GAP = 300.0  # clear distance between the columns
BAND_SPREAD = 0.75  # the band under a column reaches 0.75 d beyond each face (as interpretation 96)

ROWS = ((2, 1), (3, 1), (4, 1), (2, 2), (5, 1), (6, 1), (3, 2), (4, 2), (3, 3), (5, 2), (6, 2), (4, 3), (5, 3), (6, 3),
        (7, 1), (8, 1), (7, 2), (8, 2), (7, 3), (8, 3))
ALONG = (6, 8)  # the most piles along that "fewest piles" tries: at least 6, and up to 8 for a long line of columns (interpretation 240)
LAYOUTS = tuple(f"{a}x{b}" for a, b in ROWS)
LAYOUT_NAMES = {f"{a}x{b}": (f"{a} piles in a row along L" if b == 1 else f"{a * b} piles, {b} rows of {a} along L") for a, b in ROWS}
LAYOUT_SHORT = {f"{a}x{b}": f"{a} x {b}" for a, b in ROWS}
LayoutKey = Literal["auto", "2x1", "3x1", "4x1", "2x2", "5x1", "6x1", "3x2", "4x2", "3x3", "5x2", "6x2", "4x3", "5x3", "6x3", "7x1", "8x1", "7x2",
                    "8x2", "7x3", "8x3"]
_COLUMN = "Column 1 (left)", "Column 2", "Column 3", "Column 4"
COLUMN_COUNTS = (2, 3, 4)


class CombinedPileCapInput(BaseModel):
    """Everything the engine reads. Lengths in mm, loads in kN, moments in kN m."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("CPC1", "Pile cap mark", "Member", min_length=1, max_length=40)
    columns: Literal[2, 3, 4] = _f(2, "Columns on the cap", "Columns", labels={"2": "Two", "3": "Three", "4": "Four"},
                                   description="In a line on the cap's long axis, column 1 to the left (interpretation 240)")
    column1_width_mm: float = _f(500, "Column 1 width b_1", _COLUMN[0], "mm", ge=150, le=2000, description="Across the cap, in the plane of B")
    column1_depth_mm: float = _f(500, "Column 1 depth D_1", _COLUMN[0], "mm", ge=150, le=3000, description="Along the cap, in the plane of L")
    column1_bar_dia_mm: Literal[12, 16, 20, 25, 28, 32] = _f(20, "Column 1 bars", _COLUMN[0], "mm",
                                                             description="Developed in compression within the cap's depth")
    p1_service_kn: float = _f(2500, "Column 1 service load", _COLUMN[0], "kN", gt=0, le=1e5, description="Dead + imposed, unfactored")
    m1_along_knm: float = _f(0, "Column 1 moment along", _COLUMN[0], "kN m", ge=-1e5, le=1e5,
                             description="Service, in the plane of L; positive clockwise with column 1 on the left (pushes the right side down)")
    m1_across_knm: float = _f(0, "Column 1 moment across", _COLUMN[0], "kN m", ge=-1e5, le=1e5,
                              description="Service, in the plane of B; positive pushes the top edge of the plan down")
    column2_width_mm: float = _f(600, "Column 2 width b_2", _COLUMN[1], "mm", ge=150, le=2000, description="Across the cap, in the plane of B")
    column2_depth_mm: float = _f(600, "Column 2 depth D_2", _COLUMN[1], "mm", ge=150, le=3000, description="Along the cap, in the plane of L")
    column2_bar_dia_mm: Literal[12, 16, 20, 25, 28, 32] = _f(20, "Column 2 bars", _COLUMN[1], "mm",
                                                             description="Developed in compression within the cap's depth")
    p2_service_kn: float = _f(3500, "Column 2 service load", _COLUMN[1], "kN", gt=0, le=1e5, description="Dead + imposed, unfactored")
    m2_along_knm: float = _f(0, "Column 2 moment along", _COLUMN[1], "kN m", ge=-1e5, le=1e5,
                             description="Service, in the plane of L; positive clockwise with column 1 on the left (pushes the right side down)")
    m2_across_knm: float = _f(0, "Column 2 moment across", _COLUMN[1], "kN m", ge=-1e5, le=1e5,
                              description="Service, in the plane of B; positive pushes the top edge of the plan down")
    column3_width_mm: float = _f(500, "Column 3 width b_3", _COLUMN[2], "mm", ge=150, le=2000, show_if={"columns": [3, 4]},
                                   description="Across the cap, in the plane of B")
    column3_depth_mm: float = _f(500, "Column 3 depth D_3", _COLUMN[2], "mm", ge=150, le=3000, show_if={"columns": [3, 4]},
                                   description="Along the cap, in the plane of L")
    column3_bar_dia_mm: Literal[12, 16, 20, 25, 28, 32] = _f(20, "Column 3 bars", _COLUMN[2], "mm", show_if={"columns": [3, 4]},
                                                             description="Developed in compression within the cap's depth")
    p3_service_kn: float = _f(2500, "Column 3 service load", _COLUMN[2], "kN", gt=0, le=1e5, show_if={"columns": [3, 4]}, description="Dead + imposed, unfactored")
    m3_along_knm: float = _f(0, "Column 3 moment along", _COLUMN[2], "kN m", ge=-1e5, le=1e5, show_if={"columns": [3, 4]},
                             description="Service, in the plane of L; positive clockwise with column 1 on the left (pushes the right side down)")
    m3_across_knm: float = _f(0, "Column 3 moment across", _COLUMN[2], "kN m", ge=-1e5, le=1e5, show_if={"columns": [3, 4]},
                              description="Service, in the plane of B; positive pushes the top edge of the plan down")
    column4_width_mm: float = _f(500, "Column 4 width b_4", _COLUMN[3], "mm", ge=150, le=2000, show_if={"columns": [4]},
                                   description="Across the cap, in the plane of B")
    column4_depth_mm: float = _f(500, "Column 4 depth D_4", _COLUMN[3], "mm", ge=150, le=3000, show_if={"columns": [4]},
                                   description="Along the cap, in the plane of L")
    column4_bar_dia_mm: Literal[12, 16, 20, 25, 28, 32] = _f(20, "Column 4 bars", _COLUMN[3], "mm", show_if={"columns": [4]},
                                                             description="Developed in compression within the cap's depth")
    p4_service_kn: float = _f(2500, "Column 4 service load", _COLUMN[3], "kN", gt=0, le=1e5, show_if={"columns": [4]}, description="Dead + imposed, unfactored")
    m4_along_knm: float = _f(0, "Column 4 moment along", _COLUMN[3], "kN m", ge=-1e5, le=1e5, show_if={"columns": [4]},
                             description="Service, in the plane of L; positive clockwise with column 1 on the left (pushes the right side down)")
    m4_across_knm: float = _f(0, "Column 4 moment across", _COLUMN[3], "kN m", ge=-1e5, le=1e5, show_if={"columns": [4]},
                              description="Service, in the plane of B; positive pushes the top edge of the plan down")
    spacing_mm: float = _f(3600, "Spacing, column 1 to column 2", "Columns", "mm", ge=600, le=15000, description="Centre to centre, along the cap")
    spacing23_mm: float = _f(3600, "Spacing, column 2 to column 3", "Columns", "mm", ge=600, le=15000, show_if={"columns": [3, 4]},
                             description="Centre to centre, along the cap")
    spacing34_mm: float = _f(3600, "Spacing, column 3 to column 4", "Columns", "mm", ge=600, le=15000, show_if={"columns": [4]},
                             description="Centre to centre, along the cap")

    load_factor: float = _f(1.5, "Load factor", "Loading", "", ge=1.0, le=2.0, description="For design of the concrete, Table 18")
    unit_weight_kn_m3: float = _f(25, "Unit weight of concrete", "Loading", "kN/m3", ge=20, le=30,
                                  description="IS 875 (Part 1); the cap's own weight is added to the service loads on the piles")

    layout: LayoutKey = _f("auto", "Pile layout", "Piles", labels={"auto": "Fewest piles that carry the load", **LAYOUT_NAMES},
                           description="Rows along L, the line of the columns. Fewest piles tries 2 to 18 piles in turn (to 24 under a long line of "
                                       "columns) and, of one number, "
                                       "the layout with the least concrete")
    pile_dia_mm: float = _f(500, "Pile diameter", "Piles", "mm", ge=250, le=2000)
    pile_action: Literal["friction", "end_bearing"] = _f(
        "friction", "Piles carry their load", "Piles", labels={"friction": "Mainly by friction", "end_bearing": "Mainly in end bearing"},
        description="Sets the least spacing: 3 diameters for friction piles, 2.5 in end bearing")
    pile_spacing_mm: float | None = _f(None, "Pile spacing", "Piles", "mm", ge=500, le=10000,
                                       description="Centre to centre, along and across. Blank: the least for the piles' action, up to a 50 mm step")
    safe_load_kn: float = _f(1000, "Safe load on a pile", "Piles", "kN", gt=0, le=1e5, description="In compression, from the pile's design or load test")
    uplift_kn: float = _f(0, "Safe uplift on a pile", "Piles", "kN", ge=0, le=1e5, description="Nought: no pile may be in tension")
    embedment_mm: float = _f(75, "Pile embedded in the cap", "Piles", "mm", ge=25, le=300)
    pile_bar_dia_mm: Literal[10, 12, 16, 20, 25] = _f(16, "Pile bars", "Piles", "mm", description="Developed in tension within the cap's depth")

    overhang_mm: float = _f(150, "Overhang beyond the outer piles", "Size", "mm", ge=50, le=1000, description="From the piles' faces to the cap's edges")
    depth_mm: float | None = _f(None, "Depth D", "Size", "mm", ge=300, le=3000, description="Blank: the least depth that passes")
    founding_depth_mm: float | None = _f(None, "Founding depth", "Size", "mm", blank="none", ge=300, le=10000,
                                         description="Ground to the underside of the cap, for the excavation and backfill. Blank: not measured")
    pcc_thickness_mm: float = ew.pcc_thickness_field("the cap")
    pcc_margin_mm: float = ew.pcc_margin_field("the cap")
    working_space_mm: float = ew.working_space_field()
    side_slope: float = ew.side_slope_field()

    fck: Literal[20, 25, 30, 35, 40] = _f(25, "Concrete grade", "Materials", "N/mm2", labels={str(g): f"M{g}" for g in (20, 25, 30, 35, 40)})
    fy: Literal[250, 415, 500, 550] = _f(415, "Steel", "Materials", "N/mm2", labels={str(g): f"Fe {g}" for g in is456.STEEL_GRADES})
    exposure: Literal["mild", "moderate", "severe", "very_severe", "extreme"] = _f(
        "moderate", "Exposure", "Materials", labels={"mild": "Mild", "moderate": "Moderate", "severe": "Severe", "very_severe": "Very severe", "extreme": "Extreme"})
    clear_cover_mm: float | None = _f(None, "Clear cover", "Materials", "mm", ge=40, le=150,
                                      description="Blank: the pile heads' embedment, and not less than 60 mm or Table 16")
    max_aggregate_mm: float = _f(20, "Aggregate size", "Materials", "mm", ge=10, le=40)
    bar_dia_mm: Literal[12, 16, 20, 25, 32] | None = _f(None, "Bar size", "Reinforcement", "mm",
                                                        description="Of the bottom bars, along and across. Blank lets the engine choose")

    def column(self, k: int) -> tuple[float, float, int, float, float, float]:
        """Column k's (width, depth, bar, service load, moment along, moment across)."""
        g = self.__getattribute__
        return (g(f"column{k}_width_mm"), g(f"column{k}_depth_mm"), g(f"column{k}_bar_dia_mm"), g(f"p{k}_service_kn"), g(f"m{k}_along_knm"),
                g(f"m{k}_across_knm"))

    def offsets(self) -> list[float]:
        """Each column's centre from column 1's, mm."""
        return [0.0, *itertools.accumulate((self.spacing_mm, self.spacing23_mm, self.spacing34_mm)[:self.columns - 1])]

    def resultant(self) -> float:
        """From the centre of column 1 to the resultant of the columns' service loads, mm."""
        ps = [self.column(k)[3] for k in range(1, self.columns + 1)]
        return sum(p * x for p, x in zip(ps, self.offsets(), strict=True)) / sum(ps)

    @model_validator(mode="after")
    def _consistent(self) -> CombinedPileCapInput:
        if self.pile_spacing_mm is not None and self.pile_spacing_mm <= self.pile_dia_mm:
            raise ValueError("The pile spacing must be more than the pile diameter.")
        xs = self.offsets()
        for k in range(1, self.columns):
            if xs[k] - xs[k - 1] - (self.column(k)[1] + self.column(k + 1)[1]) / 2.0 < MIN_GAP - 1e-9:
                raise ValueError(f"Columns {k} and {k + 1} must stand at least {MIN_GAP:.0f} mm apart, face to face: increase the spacing.")
        return self


@dataclass(frozen=True)
class Col:
    """A column: its centre from the group's centroid, its size and its service loads."""

    k: int  # 1 to 4, from the left
    x: float  # mm, along L from the centroid
    b: float  # across, mm
    D: float  # along, mm
    p: float  # kN
    m: float  # kN m along, clockwise positive (loads the right side)
    mb: float  # kN m across, positive loads the +y side
    bar: int

    @property
    def lo(self) -> float:
        return self.x - self.D / 2.0

    @property
    def hi(self) -> float:
        return self.x + self.D / 2.0


@dataclass(frozen=True)
class Layout:
    """The piles' centres (mm from the group's centroid, x along L, y along B), the cap's plan and the columns."""

    key: str
    nx: int
    ny: int
    s: float
    xs: tuple[float, ...]
    ys: tuple[float, ...]
    L: float
    B: float
    cols: tuple[Col, ...]
    setout: float  # from column 1 to the group's centroid, mm

    @property
    def n(self) -> int:
        return len(self.xs)

    @property
    def sum_x2(self) -> float:
        return sum(x * x for x in self.xs)

    @property
    def sum_y2(self) -> float:
        return sum(y * y for y in self.ys)

    @property
    def rows(self) -> list[float]:
        """The rows' positions across, y."""
        return sorted({round(y, 6) for y in self.ys})

    @property
    def least_spacing(self) -> float:
        return min(math.hypot(self.xs[i] - self.xs[j], self.ys[i] - self.ys[j]) for i in range(self.n) for j in range(i + 1, self.n))

    def label(self) -> str:
        return LAYOUT_NAMES[self.key]


def _row(n: int, s: float) -> list[float]:
    return [(i - (n - 1) / 2.0) * s for i in range(n)]


def pile_spacing(inp: CombinedPileCapInput) -> float:
    """The piles' spacing: that entered, or the least for their action."""
    return float(inp.pile_spacing_mm) if inp.pile_spacing_mm is not None else default_spacing(inp)


def most_along(inp: CombinedPileCapInput) -> int:
    """The most piles in a row along that "fewest piles" tries: as many as fit at the spacing between the outer columns' centres, and
    one more, so that the row can reach under them; not fewer than 6 nor more than 8 (interpretation 240)."""
    return min(max(math.floor(inp.offsets()[-1] / pile_spacing(inp) + 1e-9) + 2, ALONG[0]), ALONG[1])


def default_spacing(inp: CombinedPileCapInput) -> float:
    """The least spacing for the piles' action, rounded up to a 50 mm step."""
    return math.ceil(pc.SPACING_FACTOR[inp.pile_action] * inp.pile_dia_mm / STEP - 1e-9) * STEP


def setout(inp: CombinedPileCapInput) -> float:
    """From column 1 to the group's centroid: the resultant of the service loads, to the nearest 25 mm (interpretation 236)."""
    return math.floor(inp.resultant() / GRID + 0.5) * GRID


def make_layout(inp: CombinedPileCapInput, key: str) -> Layout:
    """The piles of a layout at the spacing, centred on the loads' resultant, and the cap symmetric about them: the piles' extent
    plus a diameter and twice the overhang, and reaching COLUMN_MARGIN beyond each column's faces, rounded up to 50 mm."""
    s = pile_spacing(inp)
    nx, ny = (int(v) for v in key.split("x"))
    a = setout(inp)
    cols = tuple(Col(k, x - a, b, D, p, m, mb, bar) for k, x in zip(range(1, inp.columns + 1), inp.offsets(), strict=True)
                 for b, D, bar, p, m, mb in (inp.column(k),))
    pts = [(x, y) for y in _row(ny, s) for x in _row(nx, s)]
    xs, ys = tuple(p[0] for p in pts), tuple(p[1] for p in pts)
    rim = inp.pile_dia_mm + 2.0 * inp.overhang_mm
    half = max((nx - 1) * s / 2.0 + rim / 2.0, max(abs(c.x) + c.D / 2.0 for c in cols) + pc.COLUMN_MARGIN)
    L = math.ceil(2.0 * half / STEP - 1e-9) * STEP
    B = math.ceil(max((ny - 1) * s + rim, max(c.b for c in cols) + 2.0 * pc.COLUMN_MARGIN) / STEP - 1e-9) * STEP
    return Layout(key, nx, ny, s, xs, ys, L, B, cols, a)


def load_moments(lay: Layout) -> tuple[float, float]:
    """The service moments about the group's centroid, kN m: along, the columns' loads at their offsets and their moments along;
    across, their moments across."""
    return sum(c.p * c.x / 1000.0 + c.m for c in lay.cols), sum(c.mb for c in lay.cols)


def reactions(lay: Layout, w: float = 0.0) -> list[float]:
    """The piles' service reactions under a rigid cap, kN: (P_1 + P_2 + W)/n + M_x x_i / sum x^2 + M_y y_i / sum y^2."""
    p = sum(c.p for c in lay.cols) + w
    mx, my = load_moments(lay)
    out = []
    for x, y in zip(lay.xs, lay.ys, strict=True):
        r = p / lay.n + mx * 1e3 * x / lay.sum_x2
        if lay.sum_y2:
            r += my * 1e3 * y / lay.sum_y2
        out.append(r)
    return out


def row_shares(lay: Layout, c: Col, gf: float) -> list[tuple[float, float]]:
    """A column's factored load and moment across shared to the rows of piles as by a rigid cross beam, (y, kN) per row
    (interpretation 237)."""
    rows = lay.rows
    sy2 = sum(y * y for y in rows)
    return [(y, gf * (c.p / len(rows) + (c.mb * 1e3 * y / sy2 if sy2 else 0.0))) for y in rows]


def band_limits(lay: Layout, d: float, reach: float) -> list[tuple[float, float]]:
    """The band under each column: its depth plus 0.75 d each side, not past the middle of the gap to the next column either side,
    and within the bars' reach from the centre (half the length less the cover and half a bar), so that a band at the cap's end keeps
    its spacing (interpretation 240)."""
    cs = lay.cols
    mids = [(cs[i].hi + cs[i + 1].lo) / 2.0 for i in range(len(cs) - 1)]
    return [(max(c.lo - BAND_SPREAD * d, mids[i - 1] if i > 0 else -reach), min(c.hi + BAND_SPREAD * d, mids[i] if i < len(mids) else reach))
            for i, c in enumerate(cs)]


class Beam:
    """The cap along as a beam on the piles (interpretation 237): each line of piles across a point reaction at its centre, each
    column's factored load and moment spread over its depth. Moments sagging (tension at the bottom) positive, kN m; shear the net
    upward force left of a section, kN."""

    def __init__(self, lay: Layout, ru: list[float], gf: float) -> None:
        totals: dict[float, float] = {}
        for x, r in zip(lay.xs, ru, strict=True):
            totals[round(x, 6)] = totals.get(round(x, 6), 0.0) + r
        self.lines = sorted(totals.items())
        self.cols = lay.cols
        self.pu = [gf * c.p for c in lay.cols]
        self.mu = [gf * c.m for c in lay.cols]
        self.L = lay.L

    def moment(self, x: float) -> float:
        m = sum(r * (x - xk) for xk, r in self.lines if xk < x) / 1000.0
        for c, pu, mu in zip(self.cols, self.pu, self.mu, strict=True):
            if x >= c.hi:
                m -= pu * (x - c.x) / 1000.0
            elif x > c.lo:
                m -= pu * (x - c.lo) ** 2 / (2.0 * c.D) / 1000.0
            m += mu * min(max((x - c.lo) / c.D, 0.0), 1.0)  # a clockwise couple on the left part sags the section
        return m

    def shear(self, x: float) -> float:
        v = sum(r for xk, r in self.lines if xk < x)
        return v - sum(pu * min(max((x - c.lo) / c.D, 0.0), 1.0) for c, pu in zip(self.cols, self.pu, strict=True))

    def sections(self) -> list[tuple[float, str]]:
        """The critical sections for bending: the faces of the columns (Cl. 34.2.3.2) and each line of piles outside them."""
        out = [(c.lo, f"left face of column {c.k}") for c in self.cols] + [(c.hi, f"right face of column {c.k}") for c in self.cols]
        for xk, _ in self.lines:
            if not any(c.lo - 1e-6 <= xk <= c.hi + 1e-6 for c in self.cols):
                out.append((xk, f"line of piles at x = {xk:.0f}"))
        return sorted(out)

    def far_shear(self, x_s: float, sg: float, dp: float) -> float:
        """The shear on a section at x_s from the side beyond it (sg = +1: the right), kN: the piles' reactions there shared by
        Cl. 34.2.4.2, less the load of a column standing wholly there (interpretation 238)."""
        v = sum(r * pc.share(sg * (xk - x_s), dp) for xk, r in self.lines)
        return v - sum(pu for c, pu in zip(self.cols, self.pu, strict=True) if sg * (c.x - x_s) > 0 and (c.lo >= x_s or c.hi <= x_s))


@dataclass(frozen=True)
class Anchor:
    """A section where a set of bars must develop the stress it carries."""

    x: float
    m: float  # kN m
    need: float  # mm
    room: float  # mm


@dataclass(frozen=True)
class Along:
    """The bars along, at the bottom (the greatest sagging) or the top (the greatest hogging), uniform across the width."""

    dia: int
    d: float
    m: float  # kN m, the greatest of its sign, as a positive number
    x: float  # where
    where: str
    mu_lim: float
    as_flex: float  # mm2; inf where the section would need compression steel
    as_min: float
    as_req: float
    n: int
    s: float
    area: float
    anchors: tuple[Anchor, ...]
    leg: float  # straight leg beyond the end bends, mm

    @property
    def worst(self) -> Anchor | None:
        return max(self.anchors, key=lambda a: a.need - a.room) if self.anchors else None


@dataclass(frozen=True)
class Band:
    """The bars across under one column (interpretation 237)."""

    k: int  # the column
    lo: float
    hi: float
    d: float
    shares: tuple[tuple[float, float], ...]  # (y, kN) per row
    m: float  # kN m at the column face, the heavier side
    mu_lim: float
    as_flex: float
    as_min: float
    as_req: float
    n: int
    s: float
    area: float
    need: float
    room: float
    v: float  # kN at d from the face
    tau: float
    tc: float
    v_face: float
    tau_face: float

    @property
    def w(self) -> float:
        return self.hi - self.lo


@dataclass(frozen=True)
class OneWay:
    """One-way shear along on a section at d from a column face, or at the face itself."""

    x: float
    where: str
    v: float
    m: float
    steel: str  # "bottom" or "top"
    d: float
    tau: float
    tc: float


@dataclass(frozen=True)
class Punch:
    """Punching round one column, or round neighbouring columns together where their perimeters meet, and the stresses on it."""

    cols: tuple[int, ...]
    section: punching.Section | None
    closed: bool
    vp: float  # kN
    within: float  # kN: the piles' reactions within the perimeter, shared
    tau_v: float
    tau: float
    ks: float
    allow: float
    x_bar: float = math.nan
    m_cols: float = 0.0  # the columns' factored moments along, kN m clockwise
    m_load: float = 0.0  # their loads about the centroid, sum P_u (x - x_bar)
    m_piles: float = 0.0  # the piles within about the centroid, sum R_u (1 - k) (x - x_bar)
    m_cols_b: float = 0.0  # the columns' factored moments across
    m_piles_b: float = 0.0  # the piles within about the long axis, sum R_u (1 - k) y
    tr_l: punching.Transfer | None = None
    tr_b: punching.Transfer | None = None

    @property
    def b0(self) -> float:
        return self.section.length if self.section is not None else 0.0

    @property
    def moments(self) -> list[tuple[str, punching.Transfer]]:
        return [(name, tr) for name, tr in (("L", self.tr_l), ("B", self.tr_b)) if tr is not None and tr.m]

    def who(self) -> str:
        names = [f"column {k}" for k in self.cols]
        return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


@dataclass(frozen=True)
class Trial:
    """Everything that depends on the depth and the bar size."""

    D: float
    dia: int
    d_l: float
    d_t: float
    bottom: Along
    top: Along | None
    bands: tuple[Band, ...]
    dist_s: float  # spacing of the bars across outside the bands, mm
    dist_area: float  # mm2 per m
    one_way: tuple[OneWay, ...]
    faces: tuple[OneWay, ...]
    skipped: tuple[str, ...]  # sections at d that reach the cap's end or the next column
    d_p: float
    punches: tuple[Punch, ...]
    pile: int
    pile_r: float
    pile_b0: float
    pile_tau: float
    pile_allow: float
    ld: float
    ld_col: float
    room_col: float
    ld_pile: float
    room_pile: float
    ok_edge: bool
    ok_flexure: bool
    ok_spacing: bool
    ok_shear: bool
    ok_anchorage: bool

    @property
    def passes(self) -> bool:
        return self.ok_edge and self.ok_flexure and self.ok_spacing and self.ok_shear and self.ok_anchorage


def effective_cover(inp: CombinedPileCapInput) -> float:
    if inp.clear_cover_mm is not None:
        return inp.clear_cover_mm
    return max(inp.embedment_mm, pc.PILE_CAP_COVER, FOOTING_MIN_COVER, is456.nominal_cover(inp.exposure))


def least_depth(inp: CombinedPileCapInput) -> float:
    """Cl. 34.1.2: 300 mm above the pile tops, in 50 mm steps."""
    return math.ceil((inp.embedment_mm + EDGE_ABOVE_PILES) / STEP - 1e-9) * STEP


def _steel(m: float, fck: float, fy: float, b: float, d: float) -> tuple[float, float]:
    """(A_s for the moment, M_u,lim), the area infinite where the section would need compression steel."""
    mu_lim = is456.limiting_moment(fck, fy, b, d) / 1e6
    if m > mu_lim + 1e-9:
        return math.inf, mu_lim
    return (is456.design_rectangular(m * 1e6, fck, fy, b, d, 0).ast_req if m > 1e-9 else 0.0), mu_lim


def _spaced(inp: CombinedPileCapInput, s: float, d: float, bar: int) -> bool:
    return s >= PRACTICAL_MIN_SPACING - 1e-9 and s - bar >= is456.min_clear_bar_spacing_horizontal(bar, inp.max_aggregate_mm) - 1e-9 and \
        s <= sl.max_spacing_main(d) + 1e-9


def _along(inp: CombinedPileCapInput, lay: Layout, beam: Beam, D: float, cover: float, dia: int, d: float, sign: float, run: float,
           leg: float) -> Along:
    """The bars along for the sections of one sign (+1 sagging, at the bottom; -1 hogging, at the top): the greatest moment, the
    steel uniform across the width, at least the minimum for slabs, and their development beyond each section of that sign, with
    ``run`` the straight length from a section to the end's bend lost to the cover and the bars inside them."""
    fck, fy, B = float(inp.fck), float(inp.fy), lay.B
    ms = [(x, name, sign * beam.moment(x)) for x, name in beam.sections()]
    x, where, m = max(ms, key=lambda t: t[2])
    m = max(m, 0.0)
    as_flex, mu_lim = _steel(m, fck, fy, B, d)
    as_min = sl.min_steel(B, D, fy)
    as_req = max(as_flex, as_min)
    if math.isfinite(as_req):
        s, n, area = bars_across(as_req, B, dia, sl.max_spacing_main(d), cover)
    else:
        s, n, area = math.nan, 0, math.nan
    ld = is456.development_length(dia, fck, fy)
    r_b = bend_radius(dia, fy)
    anchors = []
    for xs, _, mx in ms:
        if mx <= 1e-9:
            continue
        a_f = _steel(mx, fck, fy, B, d)[0]
        need = ld * min(a_f / area, 1.0) if math.isfinite(a_f) and math.isfinite(area) else ld
        room = lay.L / 2.0 - abs(xs) - run - (r_b + dia) + BEND_90_VALUE * dia + leg
        anchors.append(Anchor(xs, mx, need, room))
    return Along(dia, d, m, x, where, mu_lim, as_flex, as_min, as_req, n, s, area, tuple(anchors), leg)


def trial(inp: CombinedPileCapInput, lay: Layout, D: float, dia: int, cover: float, ru: list[float]) -> Trial:
    fck, fy, gf = float(inp.fck), float(inp.fy), inp.load_factor
    dp, L, B = inp.pile_dia_mm, lay.L, lay.B
    beam = Beam(lay, ru, gf)
    r_b = bend_radius(dia, fy)
    ld = is456.development_length(dia, fck, fy)
    d_l, d_t = D - cover - dia / 2.0, D - cover - 1.5 * dia

    # along: the bottom bars bent up at both ends to the top cover; the top bars inside their legs, bent down to the bottom mats
    bottom = _along(inp, lay, beam, D, cover, dia, d_l, 1.0, cover, D - 2.0 * cover - (r_b + dia))
    top = None
    if any(beam.moment(x) < -1e-9 for x, _ in beam.sections()):
        first = None
        for td in ([inp.bar_dia_mm] if inp.bar_dia_mm else list(CAP_BAR_DIAMETERS)):
            leg_t = D - 2.0 * cover - 2.0 * dia - (bend_radius(td, fy) + td)
            got = _along(inp, lay, beam, D, cover, td, D - cover - td / 2.0, -1.0, cover + dia, leg_t)
            first = first or got
            if math.isfinite(got.as_flex) and _spaced(inp, got.s, got.d, td) and all(a.need <= a.room + 1e-9 for a in got.anchors):
                top = got
                break
        top = top or first

    # across: a band under each column carrying its load to the rows of piles; the minimum steel outside the bands
    bands = []
    leg_b = D - 2.0 * cover - dia - (r_b + dia)
    for c, (lo, hi) in zip(lay.cols, band_limits(lay, d_t, L / 2.0 - cover - dia / 2.0), strict=True):
        shares = row_shares(lay, c, gf)
        sides = [sum(q * (sg * y - c.b / 2.0) for y, q in shares if sg * y > c.b / 2.0) / 1e3 for sg in (1.0, -1.0)]
        m = max(max(sides), 0.0)
        w = hi - lo
        as_flex, mu_lim = _steel(m, fck, fy, w, d_t)
        as_min = sl.min_steel(w, D, fy)
        as_req = max(as_flex, as_min)
        if math.isfinite(as_req):
            s_max = sl.max_spacing_main(d_t)
            s = max(math.floor(min(s_max, bar_area(dia) * w / as_req) / 10.0 + 1e-9) * 10.0, 10.0)
            n = max(math.ceil(w / s - 1e-9), 2)
            area = n * bar_area(dia)
        else:
            s, n, area = math.nan, 0, math.nan
        need = ld * min(as_flex / area, 1.0) if math.isfinite(as_flex) and math.isfinite(area) else ld
        room = (B - c.b) / 2.0 - cover - (r_b + dia) + BEND_90_VALUE * dia + leg_b
        v = max(sum(q * pc.share(sg * y - (c.b / 2.0 + d_t), dp) for y, q in shares) for sg in (1.0, -1.0))
        v_face = max(sum(q * pc.share(sg * y - c.b / 2.0, dp) for y, q in shares) for sg in (1.0, -1.0))
        tc = is456.tau_c(fck, 100.0 * area / (w * d_t)) if math.isfinite(area) else math.nan
        bands.append(Band(c.k, lo, hi, d_t, tuple(shares), m, mu_lim, as_flex, as_min, as_req, n, s, area, need, room, max(v, 0.0),
                          max(v, 0.0) * 1e3 / (w * d_t), tc, max(v_face, 0.0), max(v_face, 0.0) * 1e3 / (w * d_t)))
    dist_s = math.floor(min(sl.max_spacing_main(d_t), bar_area(dia) * 1000.0 / sl.min_steel(1000.0, D, fy)) / 10.0 + 1e-9) * 10.0
    dist_area = bar_area(dia) * 1000.0 / dist_s

    # one-way shear along at d from each face, from the side away from the column (Cl. 34.2.4.1(a), 34.2.4.2); and at the faces
    def steel_at(m: float) -> tuple[str, float, float]:
        if m < 0 and top is not None:
            return "top", top.d, top.area
        return "bottom", bottom.d, bottom.area

    one_way: list[OneWay] = []
    faces: list[OneWay] = []
    skipped: list[str] = []
    for c in lay.cols:
        for sg, x_f, side in ((-1.0, c.lo, "left"), (1.0, c.hi, "right")):
            m_f = beam.moment(x_f)
            steel, d, area = steel_at(m_f)
            v_f = abs(beam.far_shear(x_f, sg, dp))
            faces.append(OneWay(x_f, f"{side} face of column {c.k}", v_f, m_f, steel, d, v_f * 1e3 / (B * d), is456.tau_c_max(fck)))
            x_s = x_f + sg * (bottom.d if beam.moment(x_f + sg * bottom.d) >= 0 or top is None else top.d)
            where = f"{side} of column {c.k}"
            other = sorted((o for o in lay.cols if o is not c and sg * (o.x - c.x) > 0), key=lambda o: sg * (o.x - c.x))  # the nearest first
            if abs(x_s) >= L / 2.0 - 1e-9:
                skipped.append(f"{where}: within d of the end")
                continue
            if any(sg * (x_s - (o.lo if sg > 0 else o.hi)) >= -1e-9 for o in other):
                skipped.append(f"{where}: within d of column {other[0].k}")
                continue
            m_s = beam.moment(x_s)
            steel, d, area = steel_at(m_s)
            v = abs(beam.far_shear(x_s, sg, dp))
            tc = is456.tau_c(fck, 100.0 * area / (B * d)) if math.isfinite(area) else math.nan
            one_way.append(OneWay(x_s, where, v, m_s, steel, d, v * 1e3 / (B * d), tc))

    # punching round each column at d/2, or both together where the perimeters meet (Cl. 31.6.1; interpretations 163, 238)
    d_p = (d_l + d_t) / 2.0
    punches = tuple(punch_zones(inp, lay, ru, d_p))
    # punching round each pile on the arc of its perimeter within the cap, k_s = 1 for a round pile
    r_p = (dp + d_p) / 2.0
    pile_allow = 0.25 * math.sqrt(fck)
    best = (0, 0.0, -math.inf)
    for i, (r, x, y) in enumerate(zip(ru, lay.xs, lay.ys, strict=True)):
        b0 = pc.arc_within(x, y, r_p, L / 2.0, B / 2.0)
        tau = r * 1e3 / (b0 * d_p) if b0 > 0 else math.inf
        if tau > best[2]:
            best = (i, b0, tau)
    # the columns' bars in compression on the bottom mats, the piles' in tension above the pile heads (interpretation 164)
    ld_col = max(is456.development_length(c.bar, fck, fy, compression=True) for c in lay.cols)
    room_col = D - cover - 2.0 * dia
    ld_pile = is456.development_length(inp.pile_bar_dia_mm, fck, fy)
    room_pile = D - inp.embedment_mm - cover

    alongs = [a for a in (bottom, top) if a is not None]
    ok_flexure = all(math.isfinite(a.as_flex) for a in alongs) and all(math.isfinite(b.as_flex) for b in bands)
    ok_spacing = ok_flexure and all(_spaced(inp, a.s, a.d, a.dia) for a in alongs) and all(_spaced(inp, b.s, b.d, dia) for b in bands) and \
        _spaced(inp, dist_s, d_t, dia)
    tc_max = is456.tau_c_max(fck)
    ok_shear = ok_flexure and all(s.tau <= s.tc + 1e-12 for s in one_way) and all(f.tau <= tc_max + 1e-12 for f in faces) and \
        all(b.tau <= b.tc + 1e-12 and b.tau_face <= tc_max + 1e-12 for b in bands) and \
        all(p.tau <= p.allow + 1e-12 for p in punches if p.section is not None) and best[2] <= pile_allow + 1e-12
    ok_anchorage = ok_flexure and all(a.need <= a.room + 1e-9 for al in alongs for a in al.anchors) and \
        all(b.need <= b.room + 1e-9 for b in bands) and ld_col <= room_col + 1e-9 and ld_pile <= room_pile + 1e-9
    return Trial(D, dia, d_l, d_t, bottom, top, tuple(bands), dist_s, dist_area, tuple(one_way), tuple(faces), tuple(skipped), d_p, punches,
                 best[0], r_p, best[1], best[2], pile_allow, ld, ld_col, room_col, ld_pile, room_pile, D - inp.embedment_mm >= EDGE_ABOVE_PILES - 1e-9,
                 ok_flexure, ok_spacing, ok_shear, ok_anchorage)


def outline(rects: list[tuple[float, float, float]], half_l: float, half_b: float) -> tuple[tuple[punching.Piece, ...], bool]:
    """The outline of the union of rectangles (lo, hi along x; half-height across) centred on the long axis, cut where it would leave
    the cap: the pieces, and whether it is closed (within the cap all round)."""
    xs = sorted({min(max(v, -half_l), half_l) for lo, hi, _ in rects for v in (lo, hi)})

    def height(a: float, b: float) -> float:
        mid = (a + b) / 2.0
        return min(max((h for lo, hi, h in rects if lo - 1e-9 <= mid <= hi + 1e-9), default=0.0), half_b)

    hs = [height(xs[i], xs[i + 1]) for i in range(len(xs) - 1)]
    pieces: list[punching.Piece] = []
    for i, h in enumerate(hs):
        if 0 < h < half_b - 1e-9:
            pieces += [punching.Piece(xs[i], -h, xs[i + 1], -h), punching.Piece(xs[i], h, xs[i + 1], h)]
    for j, x in enumerate(xs):
        left = hs[j - 1] if j > 0 else 0.0
        right = hs[j] if j < len(hs) else 0.0
        if -half_l + 1e-9 < x < half_l - 1e-9 and abs(left - right) > 1e-9:
            lo, hi = sorted((left, right))
            pieces += [punching.Piece(x, lo, x, hi), punching.Piece(x, -hi, x, -lo)]
    closed = all(h < half_b - 1e-9 for h in hs) and xs[0] > -half_l + 1e-9 and xs[-1] < half_l - 1e-9
    return tuple(p for p in pieces if p.length > 1e-9), closed


def punch_zones(inp: CombinedPileCapInput, lay: Layout, ru: list[float], d: float) -> list[Punch]:
    """Punching at d/2 from the faces of each column, neighbouring perimeters taken as one where they meet (interpretation 240). The punching load is the
    columns' factored loads less the reactions of the piles within, each shared by Cl. 34.2.4.2 on its distance beyond the
    perimeter (interpretations 163, 238). A closed perimeter carries by shear the share of the moment about its centroid
    (Cl. 31.3.3, 31.6.2.2, interpretation 133): the columns' moments, their loads' offsets and the piles within; a perimeter cut by
    the cap's edges carries none."""
    gf, fck, dp = inp.load_factor, float(inp.fck), inp.pile_dia_mm
    rects = sorted(((c, c.x - (c.D + d) / 2.0, c.x + (c.D + d) / 2.0, (c.b + d) / 2.0) for c in lay.cols), key=lambda r: r[1])
    groups: list[list[tuple[Col, float, float, float]]] = []
    for r in rects:
        if groups and r[1] < groups[-1][-1][2] - 1e-9:
            groups[-1].append(r)
        else:
            groups.append([r])
    out = []
    for g in groups:
        cs = [r[0] for r in g]
        pieces, closed = outline([(lo, hi, h) for _, lo, hi, h in g], lay.L / 2.0, lay.B / 2.0)
        section = punching.Section(pieces, d) if pieces else None
        ks = min(min(0.5 + min(c.b, c.D) / max(c.b, c.D), 1.0) for c in cs)
        allow = ks * 0.25 * math.sqrt(fck)
        kept = []  # (R_u (1 - k), x, y) of the piles within
        for r, x, y in zip(ru, lay.xs, lay.ys, strict=True):
            u = min(pc.beyond_rectangle(x - (lo + hi) / 2.0, y, (hi - lo) / 2.0, h) for _, lo, hi, h in g)
            kept.append((r * (1.0 - pc.share(u, dp)), x, y))
        within = sum(k for k, _, _ in kept)
        vp = sum(gf * c.p for c in cs) - within
        if section is None:
            out.append(Punch(tuple(c.k for c in cs), None, False, vp, within, math.nan, math.nan, ks, allow))
            continue
        tau_v = vp * 1e3 / section.area
        if not closed:
            out.append(Punch(tuple(c.k for c in cs), section, False, vp, within, tau_v, tau_v, ks, allow))
            continue
        xb = section.centroid("x")
        m_cols = sum(gf * c.m for c in cs)
        m_load = sum(gf * c.p * (c.x - xb) for c in cs) / 1000.0
        m_piles = sum(k * (x - xb) for k, x, _ in kept) / 1000.0
        m_cols_b = sum(gf * c.mb for c in cs)
        m_piles_b = sum(k * y for k, _, y in kept) / 1000.0
        m_l, m_b = m_cols + m_load - m_piles, m_cols_b - m_piles_b
        m_l, m_b = (m if abs(m) > 1e-6 else 0.0 for m in (m_l, m_b))  # drop the rounding of the centroids
        tau, tr_l, tr_b = punching.stress(section, vp * 1e3, m_l * 1e6, m_b * 1e6)
        out.append(Punch(tuple(c.k for c in cs), section, True, vp, within, tau_v, tau, ks, allow, xb, m_cols, m_load, m_piles, m_cols_b, m_piles_b,
                         tr_l, tr_b))
    return out


def select_section(inp: CombinedPileCapInput, lay: Layout, cover: float, ru: list[float]) -> tuple[Trial | None, Trial | None]:
    """The least depth in 50 mm steps, then the smallest bar, that passes; an entered depth is checked as it is: the smallest bar
    that passes, or else (as the second value) the first that needs no compression steel and whose bars fit, to report."""
    dias = [inp.bar_dia_mm] if inp.bar_dia_mm else list(CAP_BAR_DIAMETERS)
    if inp.depth_mm:
        report = None
        for dia in dias:
            t = trial(inp, lay, float(inp.depth_mm), dia, cover, ru)
            if t.passes:
                return t, None
            if report is None and t.ok_flexure and t.ok_spacing:
                report = t
        return None, report
    D = least_depth(inp)
    while D <= MAX_DEPTH + 1e-9:
        for dia in dias:
            t = trial(inp, lay, D, dia, cover, ru)
            if t.passes:
                return t, None
        D += STEP
    return None, None


def own_weight(inp: CombinedPileCapInput, lay: Layout, D: float) -> float:
    """IS 875 (Part 1): the cap's own weight, kN."""
    return inp.unit_weight_kn_m3 * lay.L * lay.B * D * 1e-9


def _carries(inp: CombinedPileCapInput, rs: list[float]) -> bool:
    return max(rs) <= inp.safe_load_kn + 1e-9 and min(rs) >= -inp.uplift_kn - 1e-9


def refusal(inp: CombinedPileCapInput, lay: Layout) -> str | None:
    """Why a layout cannot be designed here, or None."""
    if lay.ny == 1 and any(c.mb for c in lay.cols):
        return "Piles in one row along L cannot resist a moment across: choose a layout with two or three rows."
    for c in lay.cols:
        if any(q < -1e-9 for _, q in row_shares(lay, c, 1.0)):
            return (f"Column {c.k}'s moment across puts a row of piles under it in tension: the bars across are designed for sagging only. "
                    "Reduce the moment across, or space the rows wider.")
    return None


Entry = tuple[Layout, Trial | None, Trial | None, list[float], list[float], float]


def choose(inp: CombinedPileCapInput, cover: float) -> Entry | str:
    """The layout: the one entered, or the fewest piles that carry the service loads with a cap that passes, the least concrete
    among layouts of one number of piles (interpretation 236). A message where none is found."""
    gf = inp.load_factor
    keys = tuple(k for k in LAYOUTS if int(k.split("x")[0]) <= most_along(inp)) if inp.layout == "auto" else (inp.layout,)
    most = 3 * most_along(inp)
    fallback: Entry | None = None
    found = tried = 0
    for n in sorted({a * b for a, b in ROWS}):
        passing: list[Entry] = []
        for key in keys:
            nx, ny = (int(v) for v in key.split("x"))
            if nx * ny != n:
                continue
            lay = make_layout(inp, key)
            why = refusal(inp, lay)
            if why:
                if inp.layout != "auto":
                    return why
                continue
            if inp.layout == "auto" and max(reactions(lay)) > inp.safe_load_kn + 1e-9:
                continue  # the piles cannot carry the loads, the cap's weight aside
            tried += 1
            ru = [gf * r for r in reactions(lay)]
            t, report = select_section(inp, lay, cover, ru)
            got = t or report
            if got is None:
                if inp.layout != "auto":
                    return _no_section(inp)
                continue
            found += 1
            w = own_weight(inp, lay, got.D)
            rs = reactions(lay, w)
            entry: Entry = (lay, t, report, ru, rs, w)
            if inp.layout != "auto":
                return entry
            if t is not None and _carries(inp, rs):
                passing.append(entry)
            elif fallback is None and _carries(inp, rs):
                fallback = entry
        if passing:
            return min(passing, key=_volume)
    if fallback is not None:
        return fallback
    if not tried:
        return f"No layout up to {most} piles carries the loads: check the loads and the safe load on a pile, or use larger piles."
    if not found:
        return _no_section(inp)
    return f"No layout up to {most} piles carries the loads with a cap that passes: check the loads and the safe load on a pile, or use larger piles."


def _volume(e: Entry) -> float:
    t = e[1] or e[2]
    return e[0].L * e[0].B * (t.D if t is not None else math.inf)


def design_combined_pile_cap(inp: CombinedPileCapInput) -> dict[str, Any]:
    from app.modules.structural.domain import combined_pile_cap_detailing as det

    sheet = CalcSheet()
    fck, fy = float(inp.fck), float(inp.fy)
    dp = inp.pile_dia_mm
    cover = effective_cover(inp)
    gf = inp.load_factor

    sheet.section("1. Materials and durability")
    sheet.step("Input", "Concrete grade and steel", "f_ck, f_y", "", f"M{inp.fck}, Fe {inp.fy}", "")
    sheet.check("grade", f"{REF}, Table 5", f"Minimum grade for {inp.exposure.replace('_', ' ')} exposure",
                "f_ck", fck, ">=", "f_ck,min", is456.min_grade(inp.exposure), "N/mm2", 0, ratio=False)
    sheet.step(PILES if inp.clear_cover_mm is None else "Input", "Clear cover to the cap's bars: the pile heads' embedment, so that the bottom bars "
               "pass above them, and not less than 60 mm, 50 mm for footings or Table 16 (interpretation 165)", "c", "", cover, "mm", 0)
    sheet.check("cover", f"{REF}, Cl. 26.4.2.2", "Cover in a footing, and not less than Table 16", "c", cover, ">=", "c_min",
                max(FOOTING_MIN_COVER, is456.nominal_cover(inp.exposure)), "mm", 0, ratio=False)
    sheet.check("cover_piles", PILES, "Clear cover to the cap's main bars, not less than 60 mm, and the bottom bars above the pile heads",
                "c", cover, ">=", "max(60, e_p)", max(pc.PILE_CAP_COVER, inp.embedment_mm), "mm", 0, ratio=False)

    sheet.section("2. Piles and plan")
    s_code = pc.SPACING_FACTOR[inp.pile_action] * dp
    action = "friction" if inp.pile_action == "friction" else "end bearing"
    if inp.pile_spacing_mm is None:
        sheet.step(PILES, f"Spacing: the least for piles in {action}, {pc.SPACING_FACTOR[inp.pile_action]:g} diameters, up to a 50 mm step", "s",
                   f"{pc.SPACING_FACTOR[inp.pile_action]:g} x {_n(dp, 0)} = {_n(s_code, 0)}", default_spacing(inp), "mm", 0)
    else:
        sheet.step("Input", "Pile spacing, centre to centre, along and across", "s", "", inp.pile_spacing_mm, "mm", 0)
    ps, offs = [inp.column(k)[3] for k in range(1, inp.columns + 1)], inp.offsets()
    if inp.columns == 2:
        sheet.step("Statics", "The resultant of the columns' service loads, from column 1 (interpretation 236)", "e = s_c P_2 / (P_1 + P_2)",
                   f"{_n(inp.spacing_mm, 0)} x {_n(inp.p2_service_kn, 1)} / ({_n(inp.p1_service_kn, 1)} + {_n(inp.p2_service_kn, 1)})", inp.resultant(),
                   "mm", 1)
    else:
        sheet.step("Statics", "The resultant of the columns' service loads, from column 1, X_k being column k's centre from column 1's "
                   "(interpretations 236, 240)", "e = sum P_k X_k / sum P_k",
                   f"({' + '.join(f'{_n(q, 1)} x {_n(x, 0)}' for q, x in zip(ps, offs, strict=True))}) / {_n(sum(ps), 1)}", inp.resultant(), "mm", 1)
    sheet.step("Geometry", "The piles' centroid and the cap's centre on it, set out from column 1 to the nearest 25 mm", "a", "", setout(inp), "mm", 0)
    if inp.layout == "auto":
        sheet.step("Geometry", "The most piles in a row along that fewest piles tries: as many as fit at the spacing between the outer columns' "
                   "centres and one more, not fewer than 6 nor more than 8 (interpretation 240)", "n_x,max = min(max(floor(X / s) + 2, 6), 8)",
                   f"X = {_n(offs[-1], 0)}, s = {_n(pile_spacing(inp), 0)}", most_along(inp), "", 0)
    got = choose(inp, cover)
    if isinstance(got, str):
        return _stopped(sheet, got)
    lay, t_ok, report, ru, rs, w = got
    t = t_ok or report
    assert t is not None
    L, B, D = lay.L, lay.B, t.D
    if inp.layout == "auto":
        sheet.step("Selected", f"Layout: the fewest piles, 2 to {3 * most_along(inp)} in turn, whose piles carry the service loads and whose cap passes; of one number of "
                   "piles, the layout with the least concrete (interpretation 236)", "n", lay.label(), lay.n, "", 0)
    else:
        sheet.step("Input", f"Layout: {lay.label()}", "n", "", lay.n, "", 0)
    sheet.check("spacing_piles", PILES, f"Least spacing of the piles, centre to centre, for piles in {action}", "s_min", lay.least_spacing, ">=",
                f"{pc.SPACING_FACTOR[inp.pile_action]:g} D_p", s_code, "mm", 0, ratio=False)
    sheet.check("overhang", PILES, "Overhang of the cap beyond the outer piles' faces, normally 100 to 150 mm", "e", inp.overhang_mm, ">=", "e_min",
                pc.MIN_OVERHANG, "mm", 0, ratio=False)
    sheet.check("embedment", PILES, "Pile heads embedded in the cap", "e_p", inp.embedment_mm, ">=", "e_p,min", pc.MIN_EMBEDMENT, "mm", 0, ratio=False)
    ext_x, ext_y = (lay.nx - 1) * lay.s, (lay.ny - 1) * lay.s
    reach = max(abs(c.x) + c.D / 2.0 for c in lay.cols)
    sheet.step("Geometry", f"Plan, symmetric about the piles: their extent, one diameter and the overhang each side, and not less than {pc.COLUMN_MARGIN:.0f} mm "
               "beyond each column; rounded up to 50 mm (interpretation 236)",
               "L = max(x_ext + D_p + 2 e, 2 (max |x_c| + D_c/2 + 100)), B = max(y_ext + D_p + 2 e, max b_c + 200)",
               f"x_ext = {_n(ext_x, 0)}, y_ext = {_n(ext_y, 0)}, max |x_c| + D_c/2 = {_n(reach, 0)}", f"{_n(L, 0)} x {_n(B, 0)}", "mm")
    sheet.step("Geometry", "The columns' centres from the cap's centre, along L", ", ".join(f"x_{c.k}" for c in lay.cols), "",
               ", ".join(_n(c.x, 0) for c in lay.cols), "mm")

    sheet.section("3. Loads on the piles")
    mx, my = load_moments(lay)
    sheet.step("IS 875 (Part 1):1987", "Own weight of the cap", "W = gamma L B D",
               f"{_n(inp.unit_weight_kn_m3, 0)} x {_n(L / 1000, 3)} x {_n(B / 1000, 3)} x {_n(D / 1000, 3)}", w, "kN", 1)
    sheet.step("Statics", "Service moment along about the piles' centroid: the columns' loads at their offsets and their moments along",
               "M_x = sum (P_c x_c + M_c)", " + ".join([f"{_n(c.p, 1)} x {_n(c.x / 1000, 3)}" for c in lay.cols] + [_n(c.m, 1) for c in lay.cols]),
               mx, "kN m", 2)
    if my:
        sheet.step("Statics", "Service moment across: the columns' moments across", "M_y = sum M_b,c", " + ".join(_n(c.mb, 1) for c in lay.cols), my,
                   "kN m", 2)
    sheet.step("Statics", "Rigid cap (interpretations 160, 236): the service load on each pile", "R_i = (sum P_c + W)/n + M_x x_i / sum x^2 + M_y y_i / sum y^2",
               f"sum x^2 = {_n(lay.sum_x2 / 1e6, 3)} m2, sum y^2 = {_n(lay.sum_y2 / 1e6, 3)} m2", f"{_n(max(rs), 1)}, {_n(min(rs), 1)}", "kN")
    sheet.check("pile_load", PILES, "Largest load on a pile within its safe load", "R_max", max(rs), "<=", "Q_safe", inp.safe_load_kn, "kN", 1)
    if inp.uplift_kn:
        sheet.check("uplift", PILES, "Least load on a pile: any tension within its safe uplift", "R_min", min(rs), ">=", "-Q_up", -inp.uplift_kn, "kN", 1,
                    ratio=False)
    else:
        sheet.check("uplift", PILES, "No pile in tension", "R_min", min(rs), ">=", "0", 0.0, "kN", 1, ratio=False)
    sheet.step(f"{REF}, Table 18", "Factored reactions from the columns' loads and moments only, the cap's own weight bearing on the piles directly",
               "R_u,i = gamma_f (R_i - W/n)", f"gamma_f = {_n(gf)}", f"{_n(max(ru), 1)}, {_n(min(ru), 1)}", "kN")
    beam = Beam(lay, ru, gf)
    sheet.step("Statics", "Each line of piles across as one reaction on the beam along (interpretation 237)", "R_u,x = sum R_u,i at x",
               ", ".join(f"x = {_n(x, 0)}" for x, _ in beam.lines), ", ".join(_n(r, 1) for _, r in beam.lines), "kN")

    sheet.section("4. Bending along the cap")
    sheet.step("Selected" if not inp.depth_mm else "Input",
               "Depth: the least in 50 mm steps from 300 mm above the pile tops that passes every check, then the smallest bar (interpretation 164)"
               if not inp.depth_mm else "Depth", "D", "", D, "mm", 0)
    sheet.check("edge", f"{REF}, Cl. 34.1.2", "Thickness above the tops of the piles", "D - e_p", D - inp.embedment_mm, ">=", "300", EDGE_ABOVE_PILES, "mm", 0,
                ratio=False)
    sheet.step("Geometry", f"Effective depths with T{t.dia}: bars along (lower layer), bars across (upper)", "d_L, d_B",
               f"{_n(D, 0)} - {_n(cover, 0)} - {t.dia}/2; d_L - {t.dia}", f"{_n(t.d_l, 1)}, {_n(t.d_t, 1)}", "mm")
    for x, name in beam.sections():
        sheet.step(f"{REF}, Cl. 34.2.3.1, 34.2.3.2(a)", f"Moment along at the {name}, x = {_n(x, 0)}: the piles' reactions and the columns' loads and "
                   "moments on its left (sagging positive)", "M_u(x)", "", beam.moment(x), "kN m", 2)
    bt, tp = t.bottom, t.top
    pct = "0.15" if fy <= 250 else "0.12"
    sheet.step(f"{REF}, Cl. 34.2.3.2(a)", f"Greatest sagging, at the {bt.where}", "M_u,+", "", bt.m, "kN m", 2)
    sheet.check("mulim_bottom", f"{REF}, Annex G-1.1(c)", "Bottom bars along: no compression steel needed", "M_u,+", bt.m, "<=", "M_u,lim", bt.mu_lim, "kN m", 2)
    sheet.step(f"{REF}, Annex G-1.1(b), Cl. 26.5.2.1", f"Bottom bars along: steel for the moment over the width {_n(B, 0)}, and not less than {pct} percent "
               f"of {_n(B, 0)} x {_n(D, 0)}", "A_s = max(A_s,M, A_s,min)", f"d = {_n(bt.d, 1)}: {_n(bt.as_flex, 0)}, {_n(bt.as_min, 0)}", bt.as_req, "mm2", 0)
    if tp is not None:
        sheet.step(f"{REF}, Cl. 34.2.3.2(a)", f"Greatest hogging, at the {tp.where}: piles between the columns, or piles pulling beyond them, bend the cap "
                   "upward (interpretation 237)", "M_u,-", "", tp.m, "kN m", 2)
        sheet.check("mulim_top", f"{REF}, Annex G-1.1(c)", "Top bars along: no compression steel needed", "M_u,-", tp.m, "<=", "M_u,lim", tp.mu_lim, "kN m", 2)
        sheet.step(f"{REF}, Annex G-1.1(b), Cl. 26.5.2.1", f"Top bars along, T{tp.dia}: steel for the moment over the width, and not less than {pct} percent",
                   "A_s,top = max(A_s,M, A_s,min)", f"d = {_n(tp.d, 1)}: {_n(tp.as_flex, 0)}, {_n(tp.as_min, 0)}", tp.as_req, "mm2", 0)
    else:
        sheet.step(f"{REF}, Cl. 34.2.3.1", "No section hogs: the piles stand under or beyond the columns, so no top bars along are needed", "M_u,-", "", 0.0,
                   "kN m", 2)

    sheet.section("5. Bending across, under the columns")
    for bd, c in zip(t.bands, lay.cols, strict=True):
        sheet.step("Interpretation 237", f"Band under column {c.k}: its depth and 0.75 d each side, within the cap and not past the middle of the gap",
                   "w", f"from x = {_n(bd.lo, 0)} to {_n(bd.hi, 0)}, d = {_n(bd.d, 1)}", bd.w, "mm", 0)
        sheet.step("Interpretation 237", f"Column {c.k}'s factored load and moment across shared to the rows of piles as by a rigid cross beam",
                   "Q_r = gamma_f (P/n_rows + M_b y_r / sum y_r^2)", ", ".join(f"y = {_n(y, 0)}" for y, _ in bd.shares),
                   ", ".join(_n(q, 1) for _, q in bd.shares), "kN")
        sheet.step(f"{REF}, Cl. 34.2.3.1, 34.2.3.2(a)", f"Band under column {c.k}: moment at the column's face, the heavier side", "M_u = sum Q_r (|y_r| - b/2)",
                   f"b/2 = {_n(c.b / 2, 0)}", bd.m, "kN m", 2)
        sheet.check(f"mulim_band_{c.k}", f"{REF}, Annex G-1.1(c)", f"Band under column {c.k}: no compression steel needed", "M_u", bd.m, "<=", "M_u,lim",
                    bd.mu_lim, "kN m", 2)
        sheet.step(f"{REF}, Annex G-1.1(b), Cl. 26.5.2.1", f"Band under column {c.k}: steel for the moment, and not less than {pct} percent of {_n(bd.w, 0)} x "
                   f"{_n(D, 0)}", "A_s = max(A_s,M, A_s,min)", f"{_n(bd.as_flex, 0)}, {_n(bd.as_min, 0)}", bd.as_req, "mm2", 0)
    sheet.step(f"{REF}, Cl. 26.5.2.1", f"Bars across outside the bands: {pct} percent of the depth", "A_s,min", f"per m, D = {_n(D, 0)}",
               sl.min_steel(1000.0, D, fy), "mm2/m", 0)

    sheet.section("6. Reinforcement")
    sheet.step("Selected", f"Bottom bars along, uniform across the cap: {bt.n} T{bt.dia} at {bt.s:.0f}, the lower layer, bent up at both ends to the top",
               "A_s,prov", "", bt.area, "mm2", 0)
    sheet.check("as_bottom", f"{REF}, Cl. 34.3.1(a)", "Bottom bars along: steel provided", "A_s,req", bt.as_req, "<=", "A_s,prov", bt.area, "mm2", 0)
    sheet.check("spacing_bottom", f"{REF}, Cl. 26.3.3(b)", "Spacing of the bottom bars along", "s", bt.s, "<=", "s_max", sl.max_spacing_main(bt.d), "mm", 0)
    if tp is not None:
        sheet.step("Selected", f"Top bars along, uniform across the cap: {tp.n} T{tp.dia} at {tp.s:.0f}, inside the bottom bars' legs and bent down at both "
                   "ends to the bottom mats", "A_s,top,prov", "", tp.area, "mm2", 0)
        sheet.check("as_top", f"{REF}, Cl. 34.3.1(a)", "Top bars along: steel provided", "A_s,top", tp.as_req, "<=", "A_s,top,prov", tp.area, "mm2", 0)
        sheet.check("spacing_top", f"{REF}, Cl. 26.3.3(b)", "Spacing of the top bars along", "s_top", tp.s, "<=", "s_max", sl.max_spacing_main(tp.d), "mm", 0)
    for bd in t.bands:
        sheet.step("Selected", f"Band under column {bd.k}: {bd.n} T{t.dia} at {bd.s:.0f} across, on the bars along, bent up at both ends", "A_s,prov", "",
                   bd.area, "mm2", 0)
        sheet.check(f"as_band_{bd.k}", f"{REF}, Cl. 34.3.1", f"Band under column {bd.k}: steel provided", "A_s,req", bd.as_req, "<=", "A_s,prov", bd.area,
                    "mm2", 0)
        sheet.check(f"spacing_band_{bd.k}", f"{REF}, Cl. 26.3.3(b)", f"Spacing of the bars in the band under column {bd.k}", "s", bd.s, "<=", "s_max",
                    sl.max_spacing_main(bd.d), "mm", 0)
    sheet.step("Selected", f"Bars across outside the bands: T{t.dia} at {t.dist_s:.0f}", "A_s,prov", "", t.dist_area, "mm2/m", 0)
    sheet.check("as_across", f"{REF}, Cl. 26.5.2.1", "Bars across outside the bands: the minimum steel", "A_s,min", sl.min_steel(1000.0, D, fy), "<=",
                "A_s,prov", t.dist_area, "mm2/m", 0)
    top_mats = float(tp.dia) if tp is not None else 0.0
    side = pc.side_face_bars(L, B, D, cover, t.dia, top_mats)
    if side is None:
        sheet.step(f"{REF}, Cl. 26.5.1.3", f"Side-face bars: none, the cap being not more than {pc.SIDE_DEPTH:.0f} mm deep", "D", "", D, "mm", 0)
    else:
        sheet.step(f"{REF}, Cl. 26.5.1.3", f"Side-face bars, the cap being deeper than {pc.SIDE_DEPTH:.0f} mm: 0.1 percent of the web's area, half on each "
                   f"face, the web's thickness taken as the cap's least side up to {pc.SIDE_STRIP:.0f} mm (interpretation 192)", "A_s,side = 0.0005 t D",
                   f"t = min({pc.SIDE_STRIP:.0f}, L, B) = {_n(side.t, 0)}", side.need, "mm2", 0)
        sheet.step("Selected", f"Side-face bars: {side.per_face} T{side.dia} on each of the four faces, spaced {side.s:.0f} up the face from the bottom "
                   "mats to the top " + ("bars" if top_mats else "cover"), "A_s,side,prov", "", side.area, "mm2", 0)
        sheet.check("side_area", f"{REF}, Cl. 26.5.1.3", "Side-face bars on each face", "A_s,side", side.need, "<=", "A_s,side,prov", side.area, "mm2", 0)
        sheet.check("side_spacing", f"{REF}, Cl. 26.5.1.3", "Spacing of the side-face bars, not more than 300 mm or the web's thickness", "s_side", side.s,
                    "<=", "300", pc.SIDE_SPACING, "mm", 0)

    sheet.section("7. Shear")
    tc_max = is456.tau_c_max(fck)
    for s in t.one_way:
        sheet.step(f"{REF}, Cl. 34.2.4.1(a), 34.2.4.2", f"One-way shear along, at d from the {s.where.split(' of ')[0]} face of column "
                   f"{s.where.split()[-1]}, x = {_n(s.x, 0)}: the piles beyond it, all of a pile whose centre is D_p/2 or more beyond and none of one "
                   "D_p/2 or more within, straight-line between, less a column standing there (interpretation 238)", "V_u", f"over B = {_n(B, 0)}",
                   s.v, "kN", 1)
        key = s.where.replace(" of column ", "_").replace(" ", "_")
        sheet.check(f"shear_{key}", f"{REF}, Cl. 34.2.4.1(a), Table 19", f"One-way shear {s.where}, tau_c of the {s.steel} bars", "tau_v", s.tau, "<=",
                    "tau_c", s.tc, "N/mm2", 3)
    for note in t.skipped:
        sheet.flag("info", f"One-way shear {note}: that section is not taken; the shear at the face is held within tau_c,max.", f"{REF}, Cl. 34.2.4.1(a)")
    worst_face = max(t.faces, key=lambda f: f.tau)
    sheet.step(f"{REF}, Cl. 34.2.4.2", f"Shear along at the column faces, the piles shared the same way: the greatest, at the {worst_face.where}", "V_u,face",
               "", worst_face.v, "kN", 1)
    sheet.check("shear_face", f"{REF}, Cl. 40.2.3, Table 20", "Shear at the column faces within the most any section may carry (interpretation 162)",
                "tau_v,face", worst_face.tau, "<=", "tau_c,max", tc_max, "N/mm2", 3)
    for bd in t.bands:
        sheet.step(f"{REF}, Cl. 34.2.4.1(a), 34.2.4.2", f"One-way shear across in the band under column {bd.k}, at d from the column's face: its rows' "
                   "shares beyond, shared the same way", "V_u", f"over w = {_n(bd.w, 0)}", bd.v, "kN", 1)
        sheet.check(f"shear_band_{bd.k}", f"{REF}, Cl. 34.2.4.1(a), Table 19", f"One-way shear across, band under column {bd.k}", "tau_v", bd.tau, "<=",
                    "tau_c", bd.tc, "N/mm2", 3)
        sheet.check(f"shear_band_face_{bd.k}", f"{REF}, Cl. 40.2.3, Table 20", f"Shear across at the face of column {bd.k} within tau_c,max",
                    "tau_v,face", bd.tau_face, "<=", "tau_c,max", tc_max, "N/mm2", 3)
    for pz in t.punches:
        who = pz.who()
        cid = "punching_" + "_".join(str(k) for k in pz.cols)
        if pz.section is None:
            sheet.flag("info", f"The punching perimeter round {who} lies beyond the cap's edges: one-way shear governs.", f"{REF}, Cl. 31.6.1")
            continue
        cut = "" if pz.closed else ", cut at the cap's edges"
        sheet.step(f"{REF}, Cl. 31.6.1", f"Punching round {who}: perimeter at d/2 from the faces{cut}" + (", the two perimeters meeting, taken as one"
                   if len(pz.cols) > 1 else ""), "b_0", f"d = {_n(t.d_p, 1)}", pz.b0, "mm", 0)
        sheet.step(f"{REF}, Cl. 31.6.1, 34.2.4.2", f"Punching load round {who}: the factored load less the reactions of the piles within, each shared on its "
                   "distance beyond the perimeter (interpretations 163, 238)", "V_p = sum P_u - sum R_u,i (1 - k_i)",
                   f"piles within: {_n(pz.within, 1)} kN", pz.vp, "kN", 1)
        if pz.moments:
            sheet.step(f"{REF}, Cl. 31.6.2.2", "Punching stress of the load", "tau_V = V_p / (b_0 d)", "", pz.tau_v, "N/mm2", 3)
            for name, tr in pz.moments:
                if name == "L":
                    sheet.step("Interpretation 133", f"Moment along about the perimeter's centroid, x_bar = {_n(pz.x_bar, 0)}: the columns' moments, their "
                               "loads' offsets and the piles within (clockwise positive)", "M_u = sum M_u + sum P_u (x - x_bar) - sum R_u (1 - k)(x_i - x_bar)",
                               f"{_n(pz.m_cols, 1)} + ({_n(pz.m_load, 1)}) - ({_n(pz.m_piles, 1)})", tr.m / 1e6, "kN m", 1)
                else:
                    sheet.step("Interpretation 133", "Moment across: the columns' moments across less the piles within about the long axis", "M_u = "
                               "sum M_ub - sum R_u (1 - k) y_i", f"{_n(pz.m_cols_b, 1)} - ({_n(pz.m_piles_b, 1)})", tr.m / 1e6, "kN m", 1)
                sheet.step(f"{REF}, Cl. 31.3.3, 31.6.2.2", f"The share of the moment in the plane of {name} carried by shear on the perimeter, varying "
                           "linearly", f"tau_M,{name} = gamma_v |M_u| c / J_c", f"gamma_v = {_n(tr.gamma, 3)}, c = {_n(tr.c, 1)}, J_c = "
                           f"{_n(tr.j / 1e9, 3)} x 10^9 mm4", tr.tau, "N/mm2", 3)
        sheet.step(f"{REF}, Cl. 31.6.3.1", "Allowable punching stress", "k_s 0.25 sqrt(f_ck), k_s = 0.5 + beta_c <= 1", "", pz.allow, "N/mm2", 3)
        sheet.check(cid, f"{REF}, Cl. 31.6.2.2, 31.6.3" if pz.moments else f"{REF}, Cl. 31.6.3", f"Punching shear round {who}", "tau_v", pz.tau, "<=",
                    "k_s tau_c", pz.allow, "N/mm2", 3)
    px, py = lay.xs[t.pile], lay.ys[t.pile]
    sheet.step(f"{REF}, Cl. 31.6.1", f"Punching round pile P{t.pile + 1} at ({_n(px, 0)}, {_n(py, 0)}), the most heavily stressed: the circle at d/2 from "
               "its face, the arc within the cap (interpretation 163)", "b_0", f"radius (D_p + d)/2 = {_n(t.pile_r, 1)}", t.pile_b0, "mm", 0)
    sheet.check("punching_pile", f"{REF}, Cl. 31.6.3.1", f"Punching shear round pile P{t.pile + 1}, k_s = 1 for a round pile", "tau_v = R_u / (b_0 d)",
                t.pile_tau, "<=", "0.25 sqrt(f_ck)", t.pile_allow, "N/mm2", 3)

    sheet.section("8. Development of the bars")
    sheet.step(f"{REF}, Cl. 26.2.1", f"Development length of T{t.dia}", "L_d", "", t.ld, "mm", 0)
    for name, al, room_f in (("Bottom bars along", bt, "L/2 - |x| - c - (r + phi) + 8 phi + leg"),
                             ("Top bars along", tp, "L/2 - |x| - c - phi - (r + phi) + 8 phi + leg")):
        if al is None or al.worst is None:
            continue
        a = al.worst
        sheet.check("anchorage_" + name.split()[0].lower(), f"{REF}, Cl. 34.2.4.3, 26.2.2.1(b)", f"{name} developed beyond the section at x = {_n(a.x, 0)} "
                    f"for the stress they carry there, the least margin of the {len(al.anchors)} sections of that sign: the straight run to the end, the "
                    "bend's 8 diameters and the leg (interpretation 164)", "L_d A_s / A_s,prov", a.need, "<=", room_f, a.room, "mm", 0)
    for bd in t.bands:
        sheet.check(f"anchorage_band_{bd.k}", f"{REF}, Cl. 34.2.4.3, 26.2.2.1(b)", f"Band under column {bd.k} developed beyond the column's face: the straight "
                    "run, the bend's 8 diameters and the leg up (interpretation 164)", "L_d A_s / A_s,prov", bd.need, "<=",
                    "(B - b)/2 - c - (r + phi) + 8 phi + leg", bd.room, "mm", 0)
    sheet.step("IS 2502:1963", f"Bend radius of T{t.dia}, and the straight leg beyond the bend of the bars along, up to the top cover", "r, D - 2 c - (r + phi)",
               "", f"{_n(bend_radius(t.dia, fy), 0)}, {_n(bt.leg, 0)}", "mm")
    bar_c = max(c.bar for c in lay.cols)
    sheet.step(f"{REF}, Cl. 26.2.1, 26.2.1.1", f"Development length of the columns' T{bar_c} in compression", "L_d,c", "", t.ld_col, "mm", 0)
    sheet.step(f"{REF}, Cl. 26.2.1", f"Development length of the piles' T{inp.pile_bar_dia_mm} in tension", "L_d,p", "", t.ld_pile, "mm", 0)
    sheet.check("anchorage_column", f"{REF}, Cl. 26.2.1", "Column bars developed straight within the cap, standing on the bottom mats",
                "L_d,c", t.ld_col, "<=", "D - c - 2 phi", t.room_col, "mm", 0)
    sheet.check("anchorage_pile", f"{REF}, Cl. 26.2.1", "Pile bars developed straight within the cap, above the pile heads and below the top cover",
                "L_d,p", t.ld_pile, "<=", "D - e_p - c", t.room_pile, "mm", 0)

    sheet.section("9. Transfer of load at the base of the columns")
    bearing = []
    for c in lay.cols:
        pu = gf * c.p
        ratio = min(L / c.D, B / c.b, 1.0 + 4.0 * D / max(c.b, c.D), 2.0)
        allow = 0.45 * fck * ratio
        sigma = pu * 1e3 / (c.b * c.D)
        bearing.append((sigma, allow, ratio))
        sheet.step(f"{REF}, Cl. 34.4", f"Bearing stress under column {c.k}", "sigma = P_u / (b D)", f"{_n(pu, 1)} x 10^3 / ({_n(c.b, 0)} x {_n(c.D, 0)})",
                   sigma, "N/mm2", 2)
        sheet.step(f"{REF}, Cl. 34.4", "Allowable bearing stress; A_1 within the cap at a slope of 1 in 2, sqrt(A_1/A_2) not more than 2",
                   "0.45 f_ck sqrt(A_1/A_2)", f"sqrt(A_1/A_2) = min(L/D, B/b, 1 + 4 D/max(b, D), 2) = {_n(ratio, 3)}", allow, "N/mm2", 2)
        sheet.check(f"bearing_{c.k}", f"{REF}, Cl. 34.4", f"Bearing at the base of column {c.k}", "sigma", sigma, "<=", "sigma_allow", allow, "N/mm2", 2)
        if sigma > allow:
            sheet.flag("warning", f"Bearing under column {c.k} exceeds the allowable by {(sigma - allow) * c.b * c.D / 1e3:.0f} kN: carry the excess on "
                                  "column bars or dowels continued into the cap, or raise the concrete grade.", f"{REF}, Cl. 34.4")
        sheet.step(f"{REF}, Cl. 34.4.3", f"Column {c.k}'s bars or dowels continued into the cap, at least 0.5 percent of the column", "A_s,dowel,min", "",
                   0.005 * c.b * c.D, "mm2", 0)

    sheet.flag("info", "The cap is rigid: each pile takes its share of the loads and of their moment about the piles' centroid (interpretations 160, 236). The "
                       "factored reactions are of the columns' loads and moments only; lateral loads on the piles are not covered.")
    sheet.flag("info", "Along, the cap is a beam on the lines of piles, bent at the columns' faces and over the piles outside them; across, each column's "
                       "load is carried in a band under it to the rows of piles, as on a rigid cross beam (interpretation 237).")
    sheet.flag("info", "One-way shear uses tau_c of Table 19 without the enhancement for slabs or near supports, which is on the safe side; the shear "
                       "at the column faces is held within tau_c,max (interpretation 162).")
    if min(rs) < 0:
        sheet.flag("info", "A pile is in tension: the pile bars are developed in tension in the cap (checked); the pile itself must be designed for it.")
    if inp.depth_mm and not t.passes:
        sheet.flag("warning", "The depth entered fails a check: increase it, or leave it blank for the engine to choose.")
    if inp.layout == "auto" and t_ok is None:
        sheet.flag("warning", "No layout carries the loads with a cap that passes at the depth entered: the first whose piles carry the loads is reported.")
    founding = inp.founding_depth_mm
    if founding is not None and founding < D:
        sheet.flag("warning", f"The founding depth {founding:.0f} mm is less than the cap's depth {D:.0f} mm: the cap would stand above the ground, so the "
                              "excavation and backfill are not measured.")
        founding = None

    reinforcement = det.reinforcement(inp, lay, t, cover, side)
    bbs = det.bar_schedule(inp, reinforcement)
    quantities = det.quantities(inp, reinforcement, bbs, founding)
    drawing = det.drawing(inp, reinforcement)
    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    punch_ratio = max([pz.tau / pz.allow for pz in t.punches if pz.section is not None] + [t.pile_tau / t.pile_allow])
    key_results = [
        {"label": "Piles", "sym": "n", "value": f"{lay.n} ({LAYOUT_SHORT[lay.key]}) at {lay.s:.0f}", "unit": "", "dp": 0},
        {"label": "Size L x B x D", "sym": "", "value": f"{L:.0f} x {B:.0f} x {D:.0f}", "unit": "mm", "dp": 0},
        {"label": "Largest pile load", "sym": "R_max", "value": round(max(rs), 1), "unit": "kN", "dp": 1},
        {"label": "Bars along, bottom", "sym": "", "value": reinforcement["bottom"]["label"], "unit": "", "dp": 0},
        *([{"label": "Bars along, top", "sym": "", "value": reinforcement["top"]["label"], "unit": "", "dp": 0}] if tp is not None else []),
        {"label": "Bars across", "sym": "", "value": ", ".join(f"{b['label']} under column {b['column']}" for b in reinforcement["bands"]), "unit": "", "dp": 0},
        {"label": "Punching ratio", "sym": "", "value": round(punch_ratio, 3), "unit": "", "dp": 3},
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
        {"label": "Concrete", "sym": "", "value": quantities["concrete_m3"], "unit": "m3", "dp": 3},
        *([{"label": "Side-face bars", "sym": "", "value": reinforcement["side"]["label"], "unit": "", "dp": 0}] if side is not None else []),
    ]

    def along_data(a: Along | None) -> dict[str, Any] | None:
        if a is None:
            return None
        return {"dia": a.dia, "d": round(a.d, 3), "m": round(a.m, 6), "x": round(a.x, 3), "where": a.where, "mu_lim": round(a.mu_lim, 6),
                "as_flex": round(a.as_flex, 4), "as_min": round(a.as_min, 4), "as_req": round(a.as_req, 4), "n": a.n, "s": a.s, "area": round(a.area, 4),
                "leg": round(a.leg, 3), "anchors": [{"x": round(n.x, 3), "m": round(n.m, 6), "need": round(n.need, 3), "room": round(n.room, 3)}
                                                    for n in a.anchors]}

    def punch_data(pz: Punch) -> dict[str, Any]:
        return {"cols": list(pz.cols), "closed": pz.closed, "b0": round(pz.b0, 3), "vp": round(pz.vp, 6), "within": round(pz.within, 6),
                "tau_v": round(pz.tau_v, 6) if pz.section is not None else None, "tau": round(pz.tau, 6) if pz.section is not None else None,
                "ks": round(pz.ks, 6), "allow": round(pz.allow, 6), "x_bar": round(pz.x_bar, 3) if pz.closed else None,
                "moments": {name: {"m": round(tr.m / 1e6, 6), "gamma": round(tr.gamma, 6), "j": round(tr.j, 0), "c": round(tr.c, 3), "tau": round(tr.tau, 6)}
                            for name, tr in pz.moments}}

    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok), "checks_total": len(checks), "max_utilisation": max(utils) if utils else None,
        "key_results": key_results,
        "data": {
            "layout": lay.key, "n": lay.n, "spacing": lay.s, "least_spacing": round(lay.least_spacing, 3), "setout": lay.setout, "L": L, "B": B, "D": D,
            "dia": t.dia, "cover": cover, "d_l": round(t.d_l, 3), "d_t": round(t.d_t, 3), "own_weight": round(w, 6),
            "columns": [{"x": c.x, "lo": c.lo, "hi": c.hi} for c in lay.cols],
            "m_x": round(mx, 6), "m_y": round(my, 6),
            "piles": [{"x": round(x, 3), "y": round(y, 3), "r": round(r, 6), "r_u": round(q, 6)} for x, y, r, q in zip(lay.xs, lay.ys, rs, ru, strict=True)],
            "r_max": round(max(rs), 6), "r_min": round(min(rs), 6), "r_u_max": round(max(ru), 6),
            "sections": [{"x": round(x, 3), "name": name, "m": round(beam.moment(x), 6)} for x, name in beam.sections()],
            "bottom": along_data(bt), "top": along_data(tp),
            "bands": [{"column": bd.k, "lo": round(bd.lo, 3), "hi": round(bd.hi, 3), "w": round(bd.w, 3), "d": round(bd.d, 3),
                       "shares": [[round(y, 3), round(q, 6)] for y, q in bd.shares], "m": round(bd.m, 6), "mu_lim": round(bd.mu_lim, 6),
                       "as_flex": round(bd.as_flex, 4), "as_min": round(bd.as_min, 4), "as_req": round(bd.as_req, 4), "n": bd.n, "s": bd.s,
                       "area": round(bd.area, 4), "need": round(bd.need, 3), "room": round(bd.room, 3), "v": round(bd.v, 6), "tau": round(bd.tau, 6),
                       "tc": round(bd.tc, 6), "v_face": round(bd.v_face, 6), "tau_face": round(bd.tau_face, 6)} for bd in t.bands],
            "dist": {"s": t.dist_s, "area": round(t.dist_area, 4)},
            "one_way": [{"x": round(s.x, 3), "where": s.where, "v": round(s.v, 6), "m": round(s.m, 6), "steel": s.steel, "d": round(s.d, 3),
                         "tau": round(s.tau, 6), "tc": round(s.tc, 6)} for s in t.one_way],
            "faces": [{"x": round(f.x, 3), "where": f.where, "v": round(f.v, 6), "tau": round(f.tau, 6)} for f in t.faces],
            "skipped": list(t.skipped), "tau_c_max": tc_max, "d_p": round(t.d_p, 3),
            "punching": [punch_data(pz) for pz in t.punches],
            "pile_punching": {"pile": t.pile + 1, "r": round(t.pile_r, 3), "b0": round(t.pile_b0, 3), "tau": round(t.pile_tau, 6),
                              "allow": round(t.pile_allow, 6)},
            "ld": round(t.ld, 3), "ld_col": round(t.ld_col, 3), "room_col": round(t.room_col, 3), "ld_pile": round(t.ld_pile, 3),
            "room_pile": round(t.room_pile, 3),
            "bearing": [{"column": c.k, "sigma": round(s, 6), "allow": round(a, 6), "ratio": round(r, 6)} for c, (s, a, r) in zip(lay.cols, bearing, strict=True)],
            "side": ({"t": side.t, "need": round(side.need, 4), "dia": side.dia, "per_face": side.per_face, "area": round(side.area, 4),
                      "s": round(side.s, 4), "low": round(side.low, 3), "high": round(side.high, 3)} if side is not None else None),
        },
        "reinforcement": reinforcement, "sheet": sheet.to_dict(), "bbs": bbs, "quantities": quantities, "drawing": drawing, "charts": _charts(lay, beam),
    }


def _charts(lay: Layout, beam: Beam) -> list[dict[str, Any]]:
    half = lay.L / 2.0
    xs = sorted({*(-half + lay.L * i / 120.0 for i in range(121)), *(x for x, _ in beam.sections()), *(x for x, _ in beam.lines)})
    m = [[round((x + half) / 1000.0, 4), round(beam.moment(x), 2)] for x in xs]
    v = []
    for x in xs:
        v.append([round((x + half) / 1000.0, 4), round(beam.shear(x), 2)])
        if any(abs(x - xk) < 1e-6 for xk, _ in beam.lines):
            v.append([round((x + half) / 1000.0, 4), round(beam.shear(x + 1e-6), 2)])
    cols = [[round((c.x + half) / 1000.0, 4), 0.0] for c in lay.cols]
    piles = [[round((xk + half) / 1000.0, 4), 0.0] for xk, _ in beam.lines]
    return [
        {"id": "moments", "title": "Bending moment along the cap (factored)", "x": {"label": "x", "unit": "m"}, "y": {"label": "M_u", "unit": "kN m"},
         "series": [{"name": "Bending moment", "kind": "line", "points": m}, {"name": "Column centre lines", "kind": "point", "points": cols},
                    {"name": "Lines of piles", "kind": "point", "points": piles}],
         "note": "x from the left end. Sagging (tension at the bottom) positive, hogging negative. Each column's load is spread over its depth and "
                 "each line of piles is one reaction at its centre; the design takes the columns' faces and the lines of piles outside them."},
        {"id": "shear", "title": "Shear force along the cap (factored)", "x": {"label": "x", "unit": "m"}, "y": {"label": "V_u", "unit": "kN"},
         "series": [{"name": "Shear force", "kind": "line", "points": v}, {"name": "Column centre lines", "kind": "point", "points": cols},
                    {"name": "Lines of piles", "kind": "point", "points": piles}],
         "note": "x from the left end: the piles' reactions up, the columns' loads down. The one-way shear checks share the piles near a section by "
                 "Cl. 34.2.4.2."},
    ]


def _no_section(inp: CombinedPileCapInput) -> str:
    if inp.depth_mm:
        return "The depth entered needs compression steel, or its bars do not fit: increase it or leave it blank."
    return "No depth up to 3 m with bars of 12 to 32 mm passes: check the loads, the columns' and piles' bars, and the layout."


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped", "stop_message": message,
        "checks_passed": sum(1 for c in sheet.checks() if c.ok), "checks_total": len(sheet.checks()), "max_utilisation": None, "key_results": [],
        "data": {}, "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }
