"""Slab panels: a floor of two-way panels on a grid of beams, to IS 456:2000 (limit state method).

The floor is a grid of clear bays along x (west to east) and along y (south to north). Each bay is a panel, numbered P1, P2, ...
along x from the south-west corner, row by row; the beams between them are of one width. Edges between panels are continuous;
each side of the floor is continuous or discontinuous, as entered. Every panel spans two ways (l_y/l_x not more than 2, Annex
D-1.11) and takes the moments of Table 26 for its own edges, its corners held down (Annex D-1.1).

Where two panels meet, their Table 26 support moments differ. Cl. 24.4.1 makes them equal:
  (a) each panel's span moment plus the average of its support moments (signs neglected) is kept;
  (b) the Table 26 support moments are taken as fixed-end moments;
  (c) at each common edge the difference is distributed by the panels' relative stiffness, giving one support moment;
  (d) each span moment is adjusted so that (a) holds with the new support moments.
Where a panel's support moment rises above its Table 26 value, its top bars extend beyond the point of contraflexure of a
parabolic moment between the supports (Cl. 24.4.1, steps 1 to 4). The alternative takes the larger of the two support
moments at each common edge and keeps the spans' Table 26 moments.

Each panel is then checked as one panel is (slab.py): flexure per metre width (Annex G), minimum steel, bar size and spacing,
shear (Cl. 40.2.1.1), deflection (Cl. 24.1 note 2 or Cl. 23.2.1), edge strips and torsion steel at corners (Annex D). The top
bars over a common edge are one set, designed for its moment. A side of the floor entered as continuous (the slab runs on
beyond it, designed separately) takes each panel's own Table 26 support moment there, undistributed, and top bars for it that run
0.3 of the span into the panel and as far beyond the beam, scheduled with this floor (STR-071, interpretation 233). One bar size
for the floor.

Worked example (the defaults): bays of 3.6, 4.2 and 3.6 m along x and 4.8 and 3.6 m along y on 230 mm beams, every side
discontinuous, D = 150, M25 / Fe 415, finishes 1.5 + imposed 3.0 kN/m2. tests/handcheck/check_slab_panels.py reproduces it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.engineering import is456
from app.engineering import is456_slabs as sl
from app.engineering import serviceability as svc
from app.engineering.trace import CalcSheet
from app.modules.structural.domain.slab import (
    _CALC,
    ABSOLUTE_MIN_SPACING,
    PRACTICAL_MIN_SPACING,
    SERVICEABILITY_LABELS,
    SLAB_BAR_DIAMETERS,
    Bars,
    Location,
    _f,
    spacing_for,
)

ELEMENT_TYPE = "slab_panels"
ENGINE_VERSION = "1.2.0"
CODE_BASIS = ("IS 456:2000", "IS 2502:1963")
REF = is456.CODE
MAX_BAYS = 6

Edge = Literal["continuous", "discontinuous"]
Side = Literal["W", "E", "S", "N"]
_EDGE_LABELS = {"continuous": "Continuous", "discontinuous": "Discontinuous"}
SIDE_NAMES = {"W": "west", "E": "east", "S": "south", "N": "north"}
OPPOSITE: dict[str, Side] = {"W": "E", "E": "W", "S": "N", "N": "S"}


class BayRow(BaseModel):
    """One bay of the grid: the clear span between the faces of its beams."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    clear_span_mm: float = _f(4000, "Clear span", "Bays", "mm", ge=500, le=12000)


class SlabPanelsInput(BaseModel):
    """Everything the slab panels engine reads. Lengths in mm, loads in kN/m2."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mark: str = _f("SP1", "Floor mark", "Member", min_length=1, max_length=40)
    bays_x: list[BayRow] = _f([BayRow(clear_span_mm=3600), BayRow(clear_span_mm=4200), BayRow(clear_span_mm=3600)], "Bays along x", "Geometry",
                              min_length=1, max_length=MAX_BAYS, description="Clear spans, west to east")
    bays_y: list[BayRow] = _f([BayRow(clear_span_mm=4800), BayRow(clear_span_mm=3600)], "Bays along y", "Geometry",
                              min_length=1, max_length=MAX_BAYS, description="Clear spans, south to north")
    support_width_mm: float = _f(230, "Beam width", "Geometry", "mm", ge=100, le=1000, description="Every beam of the grid")
    thickness_mm: float = _f(150, "Thickness D", "Geometry", "mm", ge=75, le=500)

    west_edge: Edge = _f("discontinuous", "West edge", "Edges", labels=_EDGE_LABELS,
                         description="The side of the floor at the start of x. Continuous: the slab runs on beyond it")
    east_edge: Edge = _f("discontinuous", "East edge", "Edges", labels=_EDGE_LABELS)
    south_edge: Edge = _f("discontinuous", "South edge", "Edges", labels=_EDGE_LABELS, description="The side of the floor at the start of y")
    north_edge: Edge = _f("discontinuous", "North edge", "Edges", labels=_EDGE_LABELS)
    support_moments: Literal["distributed", "larger"] = _f(
        "distributed", "Unequal support moments of adjacent panels", "Edges",
        labels={"distributed": "Distributed by stiffness (Cl. 24.4.1)", "larger": "The larger of the two, spans as Table 26"},
        description="Where two panels meet, their Table 26 moments differ")

    fck: Literal[20, 25, 30, 35, 40, 45, 50, 55] = _f(25, "Concrete grade", "Materials", "N/mm2", labels={str(g): f"M{g}" for g in is456.CONCRETE_GRADES})
    fy: Literal[250, 415, 500, 550] = _f(415, "Steel", "Materials", "N/mm2", labels={str(g): f"Fe {g}" for g in is456.STEEL_GRADES})
    exposure: Literal["mild", "moderate", "severe", "very_severe", "extreme"] = _f(
        "moderate", "Exposure", "Materials", labels={"mild": "Mild", "moderate": "Moderate", "severe": "Severe", "very_severe": "Very severe", "extreme": "Extreme"})
    clear_cover_mm: float | None = _f(None, "Clear cover", "Materials", "mm", ge=15, le=75, description="Blank: Table 16")
    max_aggregate_mm: float = _f(20, "Aggregate size", "Materials", "mm", ge=10, le=40)

    finishes_kn_m2: float = _f(1.5, "Finishes and partitions", "Loading", "kN/m2", ge=0, le=50, description="Characteristic, excluding self-weight")
    live_load_kn_m2: float = _f(3.0, "Imposed load", "Loading", "kN/m2", ge=0, le=50, description="Characteristic, IS 875 (Part 2), on every panel")
    include_self_weight: bool = _f(True, "Add self-weight", "Loading")
    unit_weight_kn_m3: float = _f(25, "Unit weight of concrete", "Loading", "kN/m3", ge=20, le=30)
    load_factor: float = _f(1.5, "Load factor", "Loading", "", ge=1.0, le=2.0, description="On dead and imposed load, Table 18")

    bar_dia_mm: Literal[8, 10, 12, 16] | None = _f(None, "Bar size", "Reinforcement", "mm", description="Blank lets the engine choose one size for the floor")

    serviceability: Literal["span_depth", "calculated"] = _f(
        "span_depth", "Deflection check", "Serviceability", "", labels=SERVICEABILITY_LABELS,
        description="The span/depth rule is deemed to satisfy Cl. 23.2; or calculate the deflection of each panel's middle strip across its "
                    "short span, and the crack widths")
    sustained_live_share: float = _f(0.3, "Sustained part of the imposed load", "Serviceability", "", _CALC, ge=0, le=1,
                                     description="A fraction, for creep: commonly 0.3 for homes and offices, 0.6 for shops and assembly, 0.8 for storage")
    age_at_loading_days: Literal[7, 28, 365] = _f(28, "Age when loaded", "Serviceability", "", _CALC,
                                                  labels={"7": "7 days", "28": "28 days", "365": "1 year"},
                                                  description="Sets the creep coefficient, Cl. 6.2.5.1")
    shrinkage_microstrain: float = _f(svc.SHRINKAGE_STRAIN * 1e6, "Ultimate shrinkage strain", "Serviceability", "x 10^-6", _CALC, ge=0, le=1000,
                                      description="Cl. 6.2.4.1: 300 x 10^-6 (0.0003) without test data")
    cracks_harmful: bool = _f(False, "Cracks harmful: weather, moisture or soil", "Serviceability", "", _CALC,
                              description="Cl. 35.3.2: a crack width of 0.2 mm, not 0.3 mm (severe exposure and above: 0.004 x cover, 0.2 mm at most)")

    @model_validator(mode="after")
    def _consistent(self) -> SlabPanelsInput:
        if len(self.bays_x) * len(self.bays_y) < 2:
            raise ValueError("A floor of panels needs two bays or more: design a single panel as an RCC slab.")
        if self.finishes_kn_m2 + self.live_load_kn_m2 <= 0 and not self.include_self_weight:
            raise ValueError("Enter a load, or include the self-weight.")
        return self


# ---------------------------------------------------------------------------------------------------------------- the grid


@dataclass(frozen=True)
class Panel:
    """One bay of the grid. a, b: clear spans along x and y."""

    mark: str
    i: int
    j: int
    a: float
    b: float
    edges: dict[str, str]  # side -> continuous / discontinuous
    shared: frozenset[str]  # the sides on another panel

    @property
    def short(self) -> Literal["x", "y"]:
        """The direction of the short span (x where the two are equal)."""
        return "x" if self.a <= self.b else "y"

    @property
    def lxc(self) -> float:
        return min(self.a, self.b)

    @property
    def lyc(self) -> float:
        return max(self.a, self.b)

    @property
    def long_edges(self) -> tuple[Side, Side]:
        """The edges of length l_y, which carry the short span: across x when the short span runs along x."""
        return ("W", "E") if self.short == "x" else ("S", "N")

    @property
    def short_edges(self) -> tuple[Side, Side]:
        return ("S", "N") if self.short == "x" else ("W", "E")

    @property
    def long_disc(self) -> int:
        return [self.edges[s] for s in self.long_edges].count("discontinuous")

    @property
    def short_disc(self) -> int:
        return [self.edges[s] for s in self.short_edges].count("discontinuous")

    def is_long(self, side: str) -> bool:
        return side in self.long_edges


@dataclass(frozen=True)
class Common:
    """An edge between two panels: a to the west or south, b to the east or north."""

    id: str
    a: Panel
    b: Panel
    along: Literal["x", "y"]  # the direction of the top bars across it
    length: float  # its clear length

    @property
    def side_a(self) -> Side:
        return "E" if self.along == "x" else "N"

    @property
    def side_b(self) -> Side:
        return "W" if self.along == "x" else "S"


def grid(inp: SlabPanelsInput) -> tuple[list[Panel], list[Common]]:
    xs = [r.clear_span_mm for r in inp.bays_x]
    ys = [r.clear_span_mm for r in inp.bays_y]
    nx, ny = len(xs), len(ys)
    perimeter = {"W": inp.west_edge, "E": inp.east_edge, "S": inp.south_edge, "N": inp.north_edge}
    panels: dict[tuple[int, int], Panel] = {}
    for j in range(ny):
        for i in range(nx):
            shared = {s for s, on in (("W", i > 0), ("E", i < nx - 1), ("S", j > 0), ("N", j < ny - 1)) if on}
            edges = {s: ("continuous" if s in shared else perimeter[s]) for s in ("W", "E", "S", "N")}
            panels[(i, j)] = Panel(f"P{j * nx + i + 1}", i, j, xs[i], ys[j], edges, frozenset(shared))
    commons: list[Common] = []
    for j in range(ny):
        for i in range(nx):
            p = panels[(i, j)]
            if i < nx - 1:
                q = panels[(i + 1, j)]
                commons.append(Common(f"{p.mark}-{q.mark}", p, q, "x", ys[j]))
            if j < ny - 1:
                q = panels[(i, j + 1)]
                commons.append(Common(f"{p.mark}-{q.mark}", p, q, "y", xs[i]))
    return list(panels.values()), commons


def effective_cover(inp: SlabPanelsInput) -> float:
    return inp.clear_cover_mm if inp.clear_cover_mm is not None else is456.nominal_cover(inp.exposure)


def outer_continuous(p: Panel, which: Literal["long", "short"]) -> list[Side]:
    """The panel's long or short edges on a side of the floor entered as continuous: no panel of this floor beyond them."""
    return [x for x in (p.long_edges if which == "long" else p.short_edges) if p.edges[x] == "continuous" and x not in p.shared]


def primary_direction(panels: list[Panel]) -> Literal["x", "y"]:
    """The direction of most panels' short spans: its top bars take the outer top layer (x where as many run each way)."""
    along_x = sum(1 for p in panels if p.short == "x")
    return "x" if along_x >= len(panels) - along_x else "y"


# ---------------------------------------------------------------------------------------------------------------- one bar size


@dataclass
class PanelState:
    """A panel's spans, Table 26 moments and the moments after Cl. 24.4.1, for one bar size."""

    panel: Panel
    lx: float
    ly: float
    case: int
    coeffs: sl.Coefficients
    table: dict[str, float | None]  # pos_x, neg_x, pos_y, neg_y (x: the short span)
    supports: dict[str, float]  # side -> Table 26 support moment (0 at a discontinuous edge)
    final: dict[str, float]  # side -> support moment after Cl. 24.4.1 (or the larger)
    s_short: float = 0.0  # (a): span plus average support moment, short span
    s_long: float = 0.0
    span_short: float = 0.0  # (d): the adjusted span moments
    span_long: float = 0.0

    @property
    def ratio(self) -> float:
        return self.ly / self.lx

    def span(self, along: str) -> float:
        """The effective span along x or y."""
        return self.lx if along == self.panel.short else self.ly

    def span_moment(self, along: str) -> float:
        return self.span_short if along == self.panel.short else self.span_long


@dataclass
class EdgeState:
    common: Common
    m_a: float
    m_b: float
    k_a: float
    k_b: float
    moment: float
    d: float


@dataclass
class Trial:
    dia: int
    d_out: float
    d_in: float
    states: dict[str, PanelState]
    edges: dict[str, EdgeState]
    locs: list[Location]
    torsion: dict[str, dict[str, Any]]
    bars: dict[str, Bars]


def panel_state(p: Panel, sw: float, d_out: float, d_in: float, wu: float) -> PanelState | str:
    """Spans and Table 26 moments; a message when the panel spans one way."""
    lx = min(p.lxc + d_out, p.lxc + sw)  # Cl. 22.2; short span bars in the outer layer
    ly = min(p.lyc + d_in, p.lyc + sw)
    if ly / lx > 2.0:
        return (f"Panel {p.mark} ({p.a:.0f} x {p.b:.0f}) spans one way (l_y/l_x = {ly / lx:.2f}, more than 2, Annex D-1.11): Table 26 "
                f"and Cl. 24.4.1 are for two-way panels. Design it as a one-way slab, or divide the bay.")
    case = sl.case_26(p.long_disc, p.short_disc)
    c = sl.coefficients_26(case, ly / lx)
    lxm = lx / 1000.0
    table: dict[str, float | None] = {k: (v * wu * lxm**2 if v is not None else None)
                                      for k, v in (("pos_x", c.pos_x), ("neg_x", c.neg_x), ("pos_y", c.pos_y), ("neg_y", c.neg_y))}
    supports: dict[str, float] = {}
    for side in ("W", "E", "S", "N"):
        if p.edges[side] == "discontinuous":
            supports[side] = 0.0
        else:
            m = table["neg_x"] if p.is_long(side) else table["neg_y"]
            assert m is not None  # a continuous edge has its coefficient in Table 26
            supports[side] = m
    return PanelState(p, lx, ly, case, c, table, supports, dict(supports))


def trial(inp: SlabPanelsInput, panels: list[Panel], commons: list[Common], dia: int, cover: float, wu: float) -> Trial | str | None:
    """Moments, distribution and steel for one bar size: None when a moment needs compression steel, a message when the floor
    cannot be designed by Table 26 and Cl. 24.4.1."""
    D, fck, fy, sw = inp.thickness_mm, float(inp.fck), float(inp.fy), inp.support_width_mm
    d_out = D - cover - dia / 2.0
    d_in = d_out - dia
    if d_in <= 0.4 * D:
        return None
    states: dict[str, PanelState] = {}
    for p in panels:
        st = panel_state(p, sw, d_out, d_in, wu)
        if isinstance(st, str):
            return st
        states[p.mark] = st
    primary = primary_direction(panels)

    def d_top(along: str) -> float:
        return d_out if along == primary else d_in

    edges: dict[str, EdgeState] = {}
    for c in commons:
        sa, sb = states[c.a.mark], states[c.b.mark]
        m_a, m_b = sa.supports[c.side_a], sb.supports[c.side_b]
        k_a = sl.panel_stiffness(sa.span(c.along), c.a.edges[OPPOSITE[c.side_a]] == "continuous")
        k_b = sl.panel_stiffness(sb.span(c.along), c.b.edges[OPPOSITE[c.side_b]] == "continuous")
        m = sl.distributed_support_moment(m_a, k_a, m_b, k_b) if inp.support_moments == "distributed" else max(m_a, m_b)
        sa.final[c.side_a] = m
        sb.final[c.side_b] = m
        edges[c.id] = EdgeState(c, m_a, m_b, k_a, k_b, m, d_top(c.along))
    for st in states.values():
        p = st.panel
        pos_x, pos_y = st.table["pos_x"], st.table["pos_y"]
        assert pos_x is not None and pos_y is not None
        le, se = p.long_edges, p.short_edges
        st.s_short = pos_x + (st.supports[le[0]] + st.supports[le[1]]) / 2.0
        st.s_long = pos_y + (st.supports[se[0]] + st.supports[se[1]]) / 2.0
        if inp.support_moments == "distributed":
            st.span_short = sl.adjusted_span_moment(pos_x, (st.supports[le[0]], st.supports[le[1]]), (st.final[le[0]], st.final[le[1]]))
            st.span_long = sl.adjusted_span_moment(pos_y, (st.supports[se[0]], st.supports[se[1]]), (st.final[se[0]], st.final[se[1]]))
        else:
            st.span_short, st.span_long = pos_x, pos_y
        for which, m in (("short", st.span_short), ("long", st.span_long)):
            if m <= 0:
                return (f"Panel {p.mark}: the support moments made equal with its neighbours leave no sagging moment across its {which} span "
                        f"(Cl. 24.4.1 (d)); its neighbours are much larger. Take the larger of the two support moments, or change the layout.")

    as_min = sl.min_steel(1000.0, D, fy)

    def steel(m: float, d: float) -> float | None:
        mu = m * 1e6
        if mu > is456.limiting_moment(fck, fy, 1000.0, d):
            return None
        return is456.design_rectangular(mu, fck, fy, 1000.0, d, 0.0).ast_req

    locs: list[Location] = []
    torsion: dict[str, dict[str, Any]] = {}
    for st in states.values():
        p = st.panel
        g_short: Literal["x", "y"] = p.short
        g_long: Literal["x", "y"] = "y" if g_short == "x" else "x"
        as_px, as_py = steel(st.span_short, d_out), steel(st.span_long, d_in)
        pos_x = st.table["pos_x"]
        assert pos_x is not None
        as_tor = steel(max(st.span_short, pos_x), d_out)
        if as_px is None or as_py is None or as_tor is None:
            return None
        s_out, s_in = sl.max_spacing_main(d_out), sl.max_spacing_main(d_in)
        m = p.mark
        locs.append(Location(f"{m}_bottom_x", f"{m}: short span bottom, middle strip", g_short, "bottom", st.span_short, d_out, as_px, as_min, s_out,
                             f"{REF}, Annex G"))
        locs.append(Location(f"{m}_bottom_y", f"{m}: long span bottom, middle strip", g_long, "bottom", st.span_long, d_in, as_py, as_min, s_in,
                             f"{REF}, Annex G"))
        locs.append(Location(f"{m}_bottom_x_edge", f"{m}: short span bottom, edge strips", g_short, "bottom", None, d_out, 0.0, as_min, s_out,
                             f"{REF}, Annex D-1.7"))
        locs.append(Location(f"{m}_bottom_y_edge", f"{m}: long span bottom, edge strips", g_long, "bottom", None, d_in, 0.0, as_min, s_in,
                             f"{REF}, Annex D-1.7"))
        if p.long_disc:
            d = d_top(g_short)
            locs.append(Location(f"{m}_top_x_disc", f"{m}: top bars at discontinuous long edges (half the mid-span steel)", g_short, "top", None, d,
                                 sl.DISCONTINUOUS_TOP_FRACTION * max(as_px, as_min), 0.0, sl.max_spacing_main(d), f"{REF}, Annex D-1.6"))
        if p.short_disc:
            d = d_top(g_long)
            locs.append(Location(f"{m}_top_y_disc", f"{m}: top bars at discontinuous short edges (half the mid-span steel)", g_long, "top", None, d,
                                 sl.DISCONTINUOUS_TOP_FRACTION * max(as_py, as_min), 0.0, sl.max_spacing_main(d), f"{REF}, Annex D-1.6"))
        corners = []
        for ew in ("W", "E"):
            for ns in ("S", "N"):
                n_disc = [p.edges[ew], p.edges[ns]].count("discontinuous")
                if n_disc:  # D-1.10: none where both edges are continuous
                    corners.append({"name": f"{ns}{ew}", "x": ew, "y": ns, "factor": 1.0 if n_disc == 2 else 0.5})
        torsion[m] = {"corners": corners, "as_full": sl.TORSION_FRACTION * as_tor, "extent": sl.TORSION_EXTENT * st.lx}
        if corners:
            locs.append(Location(f"{m}_torsion", f"{m}: torsion steel at corners (each of four layers, full corners)", g_short, "top", None, d_out,
                                 torsion[m]["as_full"], 0.0, s_out, f"{REF}, Annex D-1.8"))
        for key, along, moment, name in (("top_x_cont", g_short, st.table["neg_x"], "long"), ("top_y_cont", g_long, st.table["neg_y"], "short")):
            if not outer_continuous(p, name):
                continue
            assert moment is not None  # a continuous edge has its coefficient in Table 26
            d = d_top(along)
            a_top = steel(moment, d)
            if a_top is None:
                return None
            locs.append(Location(f"{m}_{key}", f"{m}: top bars over continuous {name} edges of the floor ({', '.join(SIDE_NAMES[x] for x in outer_continuous(p, name))})",
                                 along, "top", moment, d, a_top, 0.0, sl.max_spacing_main(d), f"{REF}, Annex G"))
    for e in edges.values():
        a = steel(e.moment, e.d)
        if a is None:
            return None
        locs.append(Location(f"{e.common.id}_top", f"Top bars over the edge {e.common.a.mark}-{e.common.b.mark}", e.common.along, "top", e.moment, e.d,
                             a, 0.0, sl.max_spacing_main(e.d), f"{REF}, Annex G"))
    bars = {loc.id: spacing_for(loc.as_req, dia, loc.s_max) for loc in locs}
    return Trial(dia, d_out, d_in, states, edges, locs, torsion, bars)


def extents(inp: SlabPanelsInput, t: Trial) -> dict[str, dict[str, dict[str, Any]]]:
    """How far the top bars over each common edge run into each panel, from the face of the beam (Annex D-1.5, Cl. 24.4.1)."""
    out: dict[str, dict[str, dict[str, Any]]] = {}
    for e in t.edges.values():
        c = e.common
        sides: dict[str, dict[str, Any]] = {}
        for p, side in ((c.a, c.side_a), (c.b, c.side_b)):
            st = t.states[p.mark]
            span = st.span(c.along)
            base = sl.TOP_EXTENT_FULL * span
            entry: dict[str, Any] = {"span": span, "base": base, "table": st.supports[side], "contraflexure": None, "beyond": None, "extent": base}
            if inp.support_moments == "distributed" and e.moment > st.supports[side] * (1.0 + 1e-9):
                far = OPPOSITE[side]
                _, t1, _ = sl.parabolic_span(e.moment, st.final[far], st.span_moment(c.along))
                beyond = max(e.d, 12.0 * t.dia)
                entry |= {"contraflexure": t1 * span, "beyond": beyond, "extent": max(base, t1 * span + beyond)}
            sides[p.mark] = entry
        out[c.id] = sides
    return out


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def design_slab_panels(inp: SlabPanelsInput) -> dict[str, Any]:
    from app.modules.structural.domain import slab_panels_detailing as det

    sheet = CalcSheet()
    D, fck, fy = inp.thickness_mm, float(inp.fck), float(inp.fy)
    cover = effective_cover(inp)
    panels, commons = grid(inp)
    nx, ny = len(inp.bays_x), len(inp.bays_y)

    # ------------------------------------------------------------------ materials
    sheet.section("1. Materials and durability")
    sheet.step("Input", "Concrete grade and steel", "f_ck, f_y", "", f"M{inp.fck}, Fe {inp.fy}", "")
    sheet.check("grade", f"{REF}, Table 5", f"Minimum grade for {inp.exposure.replace('_', ' ')} exposure",
                "f_ck", fck, ">=", "f_ck,min", is456.min_grade(inp.exposure), "N/mm2", 0, ratio=False)
    sheet.step(f"{REF}, Table 16" if inp.clear_cover_mm is None else "Input", "Clear cover", "c", "", cover, "mm", 0)
    sheet.check("cover", f"{REF}, Table 16", "Nominal cover", "c", cover, ">=", "c_nom", is456.nominal_cover(inp.exposure), "mm", 0, ratio=False)

    # ------------------------------------------------------------------ loads
    w_self = inp.unit_weight_kn_m3 * D / 1000.0 if inp.include_self_weight else 0.0
    gk, qk = inp.finishes_kn_m2 + w_self, inp.live_load_kn_m2
    wd, wl = inp.load_factor * gk, inp.load_factor * qk
    wu = wd + wl

    # ------------------------------------------------------------------ one bar size for the floor
    dias = [inp.bar_dia_mm] if inp.bar_dia_mm else [d for d in SLAB_BAR_DIAMETERS if d <= sl.max_bar_diameter(D)]
    if not dias:
        return _stopped(sheet, "The slab is too thin for 8 mm bars (one-eighth of the thickness, Cl. 26.5.2.2): increase the thickness.")
    chosen: Trial | None = None
    fallback: Trial | None = None
    for dia in dias:
        t = trial(inp, panels, commons, dia, cover, wu)
        if isinstance(t, str):
            _grid_section(sheet, inp, panels, None)
            return _stopped(sheet, t)
        if t is None:
            continue
        tightest = min(b.spacing for b in t.bars.values())
        if tightest >= PRACTICAL_MIN_SPACING:
            chosen = t
            break
        if tightest >= ABSOLUTE_MIN_SPACING and fallback is None:
            fallback = t
    if chosen is None:
        chosen = fallback
    if chosen is None:
        _grid_section(sheet, inp, panels, None)
        return _stopped(sheet, "No bar size up to one-eighth of the thickness carries the moments at 75 mm or more without "
                               "compression steel: increase the thickness or the concrete grade.")
    t = chosen
    dia, bars = t.dia, t.bars
    if min(b.spacing for b in bars.values()) < PRACTICAL_MIN_SPACING:
        sheet.flag("warning", "Bars are closer than 100 mm somewhere in the floor: consider a thicker slab.")
    primary = primary_direction(panels)
    ext = extents(inp, t)

    # ------------------------------------------------------------------ panels
    _grid_section(sheet, inp, panels, t)

    sheet.section("3. Loads")
    if inp.include_self_weight:
        sheet.step("IS 875 (Part 1):1987", "Self-weight", "g_sw = gamma D", f"{_n(inp.unit_weight_kn_m3, 0)} x {_n(D / 1000, 3)}", w_self, "kN/m2", 3)
    sheet.step("Input", "Characteristic dead and imposed load, on every panel", "g_k, q_k", "", f"{_n(gk, 3)}, {_n(qk, 3)}", "kN/m2")
    sheet.step(f"{REF}, Table 18", "Design load", "w_u = gamma_f (g_k + q_k)", f"{_n(inp.load_factor)} x ({_n(gk, 3)} + {_n(qk, 3)})", wu, "kN/m2", 3)

    # ------------------------------------------------------------------ Table 26 moments
    sheet.section("4. Moments of each panel (Table 26)")
    for st in t.states.values():
        p, c = st.panel, st.coeffs
        lxm = st.lx / 1000.0
        sheet.step(f"{REF}, Annex D-1.1, Table 26", f"{p.mark}: case {st.case}, {sl.TABLE_26[st.case].name.lower()}, l_y/l_x = {_n(st.ratio, 3)}",
                   "alpha_x-, alpha_x+, alpha_y-, alpha_y+", "", ", ".join("-" if v is None else f"{v:.4f}" for v in (c.neg_x, c.pos_x, c.neg_y, c.pos_y)), "")
        for key, label, sym in (("pos_x", "short span, mid-span", "M_x+"), ("neg_x", "short span, continuous long edges", "M_x-"),
                                ("pos_y", "long span, mid-span", "M_y+"), ("neg_y", "long span, continuous short edges", "M_y-")):
            m = st.table[key]
            coeff = getattr(c, key)
            if m is not None:
                sheet.step(f"{REF}, Annex D-1.1", f"{p.mark}: {label}", f"{sym} = alpha w_u l_x^2", f"{coeff:.4f} x {_n(wu, 3)} x {_n(lxm, 3)}^2", m, "kN m/m")

    # ------------------------------------------------------------------ adjacent panels
    sheet.section("5. Adjacent panels (Cl. 24.4.1)")
    if inp.support_moments == "distributed":
        sheet.step(f"{REF}, Cl. 24.4.1 (a)", "Each panel, each way: the span moment plus the average of the support moments (signs neglected; "
                   "0 at a discontinuous edge) is kept", "S = M+ + (M_1- + M_2-)/2", "", "", "")
        for st in t.states.values():
            p = st.panel
            le, se = p.long_edges, p.short_edges
            sheet.step(f"{REF}, Cl. 24.4.1 (a)", f"{p.mark}: short span (across the {SIDE_NAMES[le[0]]} and {SIDE_NAMES[le[1]]} edges), long span",
                       "S_x, S_y", f"{_n(st.table['pos_x'] or 0.0)} + ({_n(st.supports[le[0]])} + {_n(st.supports[le[1]])})/2; "
                       f"{_n(st.table['pos_y'] or 0.0)} + ({_n(st.supports[se[0]])} + {_n(st.supports[se[1]])})/2",
                       f"{_n(st.s_short, 3)}, {_n(st.s_long, 3)}", "kN m/m")
        sheet.step(f"{REF}, Cl. 24.4.1 (b), (c)", "At each common edge the Table 26 support moments are fixed-end moments, the difference "
                   "distributed by the panels' stiffness across it, 1/l of the span (three-quarters of it where the far edge is discontinuous)",
                   "M = M_a - k_a/(k_a + k_b) (M_a - M_b)", "", "", "")
    else:
        sheet.step("Practice", "At each common edge the larger of the two Table 26 support moments; the span moments as Table 26", "M = max(M_a, M_b)", "", "", "")
    for e in t.edges.values():
        c = e.common
        if inp.support_moments == "distributed":
            sa, sb = t.states[c.a.mark], t.states[c.b.mark]
            sheet.step(f"{REF}, Cl. 24.4.1 (c)", f"Edge {c.id} (top bars along {c.along}): M_a, M_b; k_a, k_b; distribution factor of {c.a.mark}",
                       "k = c / l", f"{_n(e.m_a, 3)}, {_n(e.m_b, 3)}; "
                       f"{'1' if c.a.edges[OPPOSITE[c.side_a]] == 'continuous' else '0.75'}/{_n(sa.span(c.along), 0)}, "
                       f"{'1' if c.b.edges[OPPOSITE[c.side_b]] == 'continuous' else '0.75'}/{_n(sb.span(c.along), 0)}",
                       _n(e.k_a / (e.k_a + e.k_b), 4), "")
            sheet.step(f"{REF}, Cl. 24.4.1 (c)", f"Edge {c.id}: the support moment both sides", "M",
                       f"{_n(e.m_a, 3)} - {_n(e.k_a / (e.k_a + e.k_b), 4)} x ({_n(e.m_a, 3)} - {_n(e.m_b, 3)})", e.moment, "kN m/m", 3)
        else:
            sheet.step("Practice", f"Edge {c.id}: the larger of {_n(e.m_a, 3)} ({c.a.mark}) and {_n(e.m_b, 3)} ({c.b.mark})", "M", "", e.moment, "kN m/m", 3)
    outer = [(st.panel, x) for st in t.states.values() for x in ("W", "E", "S", "N")
             if st.panel.edges[x] == "continuous" and x not in st.panel.shared]
    if outer:
        sheet.step("Practice", "At a side of the floor entered as continuous the slab beyond is designed separately: each panel's own Table 26 "
                   "support moment is taken there, not distributed (" + "; ".join(f"{p.mark} {SIDE_NAMES[x]} {_n(t.states[p.mark].supports[x], 3)}"
                                                                                    for p, x in outer) + " kN m/m)", "", "", "", "")
    if inp.support_moments == "distributed":
        for st in t.states.values():
            p = st.panel
            le, se = p.long_edges, p.short_edges
            sheet.step(f"{REF}, Cl. 24.4.1 (d)", f"{p.mark}: adjusted mid-span moments, short span and long span", "M+ = S - (M_1- + M_2-)/2",
                       f"{_n(st.s_short, 3)} - ({_n(st.final[le[0]], 3)} + {_n(st.final[le[1]], 3)})/2; "
                       f"{_n(st.s_long, 3)} - ({_n(st.final[se[0]], 3)} + {_n(st.final[se[1]], 3)})/2",
                       f"{_n(st.span_short, 3)}, {_n(st.span_long, 3)}", "kN m/m")

    # ------------------------------------------------------------------ flexure
    sheet.section("6. Flexure (per metre width)")
    sheet.step("Selected", "Bar size for the floor: the smallest that keeps every spacing at 100 mm or more", "d_b", "", dia, "mm", 0)
    sheet.check("dia_max", f"{REF}, Cl. 26.5.2.2", "Bar diameter not more than one-eighth of the thickness", "d_b", dia, "<=", "D/8", D / 8, "mm", 1)
    sheet.step("Geometry", "Effective depths: outer layer, inner layer", "d_1, d_2", f"{_n(D, 0)} - {_n(cover, 0)} - {dia}/2; d_1 - {dia}",
               f"{_n(t.d_out, 1)}, {_n(t.d_in, 1)}", "mm")
    sheet.step("Practice", f"Bottom: each panel's short span bars in the outer layer. Top: the bars along {primary}, the way most panels' short spans "
               f"run, in the outer layer, those along {'y' if primary == 'x' else 'x'} under them", "", "", "", "")
    as_min = sl.min_steel(1000.0, D, fy)
    sheet.step(f"{REF}, Cl. 26.5.2.1", f"Minimum steel ({'0.15' if fy <= 250 else '0.12'} percent of b D)", "A_s,min", "", as_min, "mm2/m", 0)
    for loc in t.locs:
        b = bars[loc.id]
        if loc.moment is not None:
            mu_lim = is456.limiting_moment(fck, fy, 1000.0, loc.d) / 1e6
            sheet.step(f"{REF}, Annex G-1.1(b)", f"{loc.label}: steel for M = {_n(loc.moment)} kN m/m (M_u,lim = {_n(mu_lim)})",
                       "A_s = 0.5 (f_ck/f_y) [1 - sqrt(1 - 4.6 M / (f_ck b d^2))] b d", f"d = {_n(loc.d, 1)}", loc.as_flex, "mm2/m", 0)
        else:
            rule = "minimum steel" if loc.as_flex == 0 else "rule"
            sheet.step(loc.ref, f"{loc.label}: steel by {rule}", "A_s", "", loc.as_req, "mm2/m", 0)
        sheet.step("Selected", f"{loc.label}: T{dia} at {b.spacing:.0f} mm", "A_s,prov", "", b.area, "mm2/m", 0)
        sheet.check(f"as_{loc.id}", loc.ref, f"{loc.label}: steel provided", "A_s,req", loc.as_req, "<=", "A_s,prov", b.area, "mm2/m", 0)
        sheet.check(f"s_{loc.id}", f"{REF}, Cl. 26.3.3(b)", f"{loc.label}: spacing", "s", b.spacing, "<=", "s_max", loc.s_max, "mm", 0)
    s_tight = min(b.spacing for b in bars.values())
    sheet.check("s_min", f"{REF}, Cl. 26.3.2(a)", "Clear distance between bars", "s - d_b", s_tight - dia, ">=", "s_min",
                is456.min_clear_bar_spacing_horizontal(dia, inp.max_aggregate_mm), "mm", 0, ratio=False)

    # ------------------------------------------------------------------ shear and deflection, each panel
    sheet.section("7. Shear")
    k = sl.shear_factor_k(D)
    sheet.step(f"{REF}, Cl. 40.2.1.1", "Factor for solid slabs by overall depth", "k", f"D = {_n(D, 0)} mm", k, "", 2)
    shear: dict[str, dict[str, float]] = {}
    for st in t.states.values():
        p = st.panel
        vu = wu * (p.lxc / 2000.0 - t.d_out / 1000.0)
        tau_v = vu * 1e3 / (1000.0 * t.d_out)
        pt = 100.0 * bars[f"{p.mark}_bottom_x"].area / (1000.0 * t.d_out)
        tc = is456.tau_c(fck, pt)
        sheet.step(f"{REF}, Cl. 22.6.2.1", f"{p.mark}: shear at d from the face of a long edge, as for a strip spanning the short way",
                   "V_u = w_u (l_xc/2 - d)", f"{_n(wu, 3)} x ({_n(p.lxc / 2000, 3)} - {_n(t.d_out / 1000, 3)})", vu, "kN/m", 2)
        sheet.step(f"{REF}, Cl. 40.1, Table 19", f"{p.mark}: tau_v = V_u/(b d); tau_c with the bottom steel of the short span", "tau_v, tau_c",
                   f"p_t = {_n(pt, 3)} %", f"{_n(tau_v, 3)}, {_n(tc, 3)}", "N/mm2")
        sheet.check(f"shear_{p.mark}", f"{REF}, Cl. 40.2.1.1", f"{p.mark}: shear without shear reinforcement", "tau_v", tau_v, "<=", "k tau_c", k * tc, "N/mm2", 3)
        sheet.check(f"shear_max_{p.mark}", f"{REF}, Cl. 40.2.3.1", f"{p.mark}: nominal shear stress not more than half of Table 20",
                    "tau_v", tau_v, "<=", "tau_c,max / 2", is456.tau_c_max(fck) / 2.0, "N/mm2", 3)
        shear[p.mark] = {"vu": vu, "tau_v": tau_v, "pt": pt, "tau_c": tc}

    calc = inp.serviceability == "calculated"
    sheet.section("8. Deflection and crack width by calculation (Annex C, Annex F)" if calc else "8. Deflection")
    defl: dict[str, dict[str, Any]] = {}
    for st in t.states.values():
        p = st.panel
        lx = st.lx
        all_disc = p.long_disc == 2 and p.short_disc == 2
        if lx <= 3500.0 + 1e-9 and inp.live_load_kn_m2 <= 3.0 + 1e-9 and fy <= 415:
            allow = sl.two_way_span_depth_note2(fy, simply_supported=all_disc)
            title = (f"{p.mark}: span to overall depth (short span up to 3.5 m, imposed load up to 3 kN/m2: {'35' if all_disc else '40'}"
                     f"{' x 0.8 for Fe 415' if fy > 250 else ''})")
            if calc:
                sheet.step(f"{REF}, Cl. 24.1, note 2", f"{title}, for comparison only", "l_x / D (allowable)", f"{_n(lx / D)} ({_n(allow)})", lx / D, "", 2)
            else:
                sheet.check(f"deflection_{p.mark}", f"{REF}, Cl. 24.1, note 2", title, "l_x / D", lx / D, "<=", "allowable", allow, "", 2)
            defl[p.mark] = {"method": "24.1 note 2", "ratio": lx / D, "allow": allow, "kt": None}
        else:
            basic = 20.0 if p.long_disc == 2 else 26.0
            span_factor = 10000.0 / lx if lx > 10000.0 else 1.0
            bx = bars[f"{p.mark}_bottom_x"]
            loc = next(x for x in t.locs if x.id == f"{p.mark}_bottom_x")
            pt = shear[p.mark]["pt"]
            fs = is456.service_steel_stress(fy, loc.as_req, bx.area)
            kt = is456.tension_modification_factor(fs, pt)
            allow = basic * span_factor * kt
            sheet.step(f"{REF}, Cl. 23.2.1, Fig. 4", f"{p.mark}: basic ratio ({'simply supported' if p.long_disc == 2 else 'continuous'} in the short span)"
                       + (", times 10/l" if span_factor != 1.0 else "") + ", times k_t", "basic, k_t", f"f_s = {_n(fs, 1)} N/mm2, p_t = {_n(pt, 3)} %",
                       f"{_n(basic, 0)}, {_n(kt, 3)}", "")
            if calc:
                sheet.step(f"{REF}, Cl. 23.2.1", f"{p.mark}: span to effective depth, for comparison only", "l_x / d (allowable)",
                           f"{_n(lx / t.d_out)} ({_n(allow)})", lx / t.d_out, "", 2)
            else:
                sheet.check(f"deflection_{p.mark}", f"{REF}, Cl. 23.2.1", f"{p.mark}: span to effective depth", "l_x / d", lx / t.d_out, "<=", "allowable",
                            allow, "", 2)
            defl[p.mark] = {"method": "23.2.1", "ratio": lx / t.d_out, "allow": allow, "kt": kt}
    service: dict[str, Any] | None = None
    if calc:
        from app.modules.structural.domain import slab_panels_serviceability

        service = slab_panels_serviceability.calculated(sheet, inp, t, cover=cover, primary=primary, gk=gk, qk=qk, wu=wu)

    # ------------------------------------------------------------------ detailing
    sheet.section("9. Detailing")
    sheet.step(f"{REF}, Annex D-1.2, D-1.7", "Edge strips of one-eighth of each side of a panel take the minimum steel; the moments above apply "
               "to the middle strips", "", "", "", "")
    sheet.step(f"{REF}, Annex D-1.5", "Top bars over a common edge extend 0.3 of each panel's span from the face of the beam", "", "", "", "")
    for cid, sides in ext.items():
        for mark, x in sides.items():
            if x["contraflexure"] is not None:
                e = t.edges[cid]
                sheet.step(f"{REF}, Cl. 24.4.1 (1), (2)", f"Edge {cid}, into {mark}: its support moment {_n(e.moment)} is above its Table 26 value "
                           f"{_n(x['table'])}; the point of contraflexure of the parabolic moment, from the support", "x_0", "", x["contraflexure"], "mm", 0)
                sheet.step(f"{REF}, Cl. 24.4.1 (3), (4)", f"Edge {cid}, into {mark}: the top bars, all of them, run d or 12 bar diameters beyond it, "
                           "and not less than 0.3 l", "a = max(x_0 + max(d, 12 d_b), 0.3 l)",
                           f"max({_n(x['contraflexure'], 0)} + {_n(x['beyond'], 0)}, {_n(x['base'], 0)})", x["extent"], "mm", 0)
    if outer:
        sheet.step(f"{REF}, Annex D-1.5", "Top bars over a continuous side of the floor extend 0.3 of the panel's span into it and as far beyond the "
                   "beam into the slab beyond; they are scheduled with this floor, so the schedule of the slab beyond must leave them out", "", "", "", "")
    if any(p.long_disc or p.short_disc for p in panels):
        sheet.step(f"{REF}, Annex D-1.6", "Top bars at discontinuous edges: half the mid-span steel, extending 0.1 of the span", "", "", "", "")
        sheet.step(f"{REF}, Annex D-1.8, D-1.9, D-1.10", "Torsion steel at corners with a discontinuous edge: in each of four layers, three-quarters of "
                   "the steel for the panel's short-span mid-span moment (the larger of Table 26's and the adjusted), half where one edge is "
                   "continuous, over one-fifth of the short span", "", "", "", "")

    # ------------------------------------------------------------------ flags
    sheet.flag("info", "Every panel carries the same load. Table 26 assumes uniform load on the whole floor; where the imposed load is large "
                       "or patterned, check the panels for it.", f"{REF}, Annex D-1.1")
    sheet.flag("info", "Shear is taken as for a strip spanning the short way, w_u (l_x/2 - d) per metre, which is on the safe side for two-way panels.")
    sheet.flag("info", "The beams are designed separately: each carries the load of the panels on either side of it (Cl. 24.5).", f"{REF}, Cl. 24.5")

    reinforcement = _reinforcement(inp, t, ext, panels, cover, primary)
    bbs = det.bar_schedule(inp, reinforcement)
    quantities = det.quantities(inp, bbs)
    drawing = det.drawing(inp, reinforcement)

    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    span_max = max(st.span_short for st in t.states.values())
    support_max = max(e.moment for e in t.edges.values())
    key_results = [
        {"label": "Panels", "sym": "", "value": f"{len(panels)} ({nx} x {ny})", "unit": "", "dp": 0},
        {"label": "Design load", "sym": "w_u", "value": round(wu, 2), "unit": "kN/m2", "dp": 2},
        {"label": "Largest span moment", "sym": "M+", "value": round(span_max, 2), "unit": "kN m/m", "dp": 2},
        {"label": "Largest support moment", "sym": "M-", "value": round(support_max, 2), "unit": "kN m/m", "dp": 2},
        {"label": "Bar size", "sym": "", "value": f"T{dia}", "unit": "", "dp": 0},
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
        {"label": "Concrete", "sym": "", "value": quantities["concrete_m3"], "unit": "m3", "dp": 3},
    ]
    if service is not None:
        key_results[4:4] = [
            {"label": "Final deflection", "sym": "a", "value": round(service["a_max"], 2), "unit": "mm", "dp": 2},
            {"label": "Crack width", "sym": "W_cr", "value": round(service["w_max"], 3), "unit": "mm", "dp": 3},
        ]
    return {
        "element_type": ELEMENT_TYPE,
        "engine_version": ENGINE_VERSION,
        "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok",
        "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok),
        "checks_total": len(checks),
        "max_utilisation": max(utils) if utils else None,
        "key_results": key_results,
        "data": {
            "cover": cover, "dia": dia, "d_out": round(t.d_out, 3), "d_in": round(t.d_in, 3), "primary": primary,
            "w_self": round(w_self, 6), "wd": round(wd, 6), "wl": round(wl, 6), "wu": round(wu, 6), "as_min": round(as_min, 4), "k": round(k, 6),
            "support_moments": inp.support_moments, "serviceability": service,
            "panels": {
                st.panel.mark: {
                    "i": st.panel.i, "j": st.panel.j, "a": st.panel.a, "b": st.panel.b, "short": st.panel.short, "edges": dict(st.panel.edges),
                    "lx": round(st.lx, 3), "ly": round(st.ly, 3), "ratio": round(st.ratio, 6), "case": st.case,
                    "coefficients": {"neg_x": st.coeffs.neg_x, "pos_x": st.coeffs.pos_x, "neg_y": st.coeffs.neg_y, "pos_y": st.coeffs.pos_y},
                    "table": {k_: (round(v, 6) if v is not None else None) for k_, v in st.table.items()},
                    "supports": {k_: round(v, 6) for k_, v in st.supports.items()},
                    "final": {k_: round(v, 6) for k_, v in st.final.items()},
                    "s_short": round(st.s_short, 6), "s_long": round(st.s_long, 6),
                    "span_short": round(st.span_short, 6), "span_long": round(st.span_long, 6),
                    "vu": round(shear[st.panel.mark]["vu"], 6), "tau_v": round(shear[st.panel.mark]["tau_v"], 6),
                    "pt": round(shear[st.panel.mark]["pt"], 6), "tau_c": round(shear[st.panel.mark]["tau_c"], 6),
                    "defl_method": defl[st.panel.mark]["method"], "defl_ratio": round(defl[st.panel.mark]["ratio"], 6),
                    "defl_allow": round(defl[st.panel.mark]["allow"], 6),
                    "torsion_as": round(t.torsion[st.panel.mark]["as_full"], 4) if t.torsion[st.panel.mark]["corners"] else None,
                }
                for st in t.states.values()
            },
            "edges": {
                e.common.id: {
                    "a": e.common.a.mark, "b": e.common.b.mark, "along": e.common.along, "length": e.common.length,
                    "m_a": round(e.m_a, 6), "m_b": round(e.m_b, 6), "k_a": round(e.k_a, 9), "k_b": round(e.k_b, 9), "moment": round(e.moment, 6),
                    "d": round(e.d, 3),
                    "extents": {m: {k_: (round(v, 3) if isinstance(v, float) else v) for k_, v in x.items()} for m, x in ext[e.common.id].items()},
                }
                for e in t.edges.values()
            },
            "moments": {loc.id: (round(loc.moment, 6) if loc.moment is not None else None) for loc in t.locs},
            "as_flex": {loc.id: round(loc.as_flex, 4) for loc in t.locs},
            "as_req": {loc.id: round(loc.as_req, 4) for loc in t.locs},
            "spacing": {loc.id: bars[loc.id].spacing for loc in t.locs},
        },
        "reinforcement": reinforcement,
        "sheet": sheet.to_dict(),
        "bbs": bbs,
        "quantities": quantities,
        "drawing": drawing,
        "charts": [],
    }


def _reinforcement(inp: SlabPanelsInput, t: Trial, ext: dict[str, dict[str, dict[str, Any]]], panels: list[Panel], cover: float,
                   primary: str) -> dict[str, Any]:
    """What the schedule and drawing read: the grid, each panel's bars and the bars over each common edge."""
    sp = {loc.id: t.bars[loc.id].spacing for loc in t.locs}
    return {
        "dia": t.dia, "cover": cover, "primary": primary,
        "bays_x": [r.clear_span_mm for r in inp.bays_x], "bays_y": [r.clear_span_mm for r in inp.bays_y],
        "panels": [
            {"mark": p.mark, "i": p.i, "j": p.j, "a": p.a, "b": p.b, "short": p.short, "edges": dict(p.edges),
             "outer_continuous": {"long": outer_continuous(p, "long"), "short": outer_continuous(p, "short")},
             "lx": t.states[p.mark].lx, "ly": t.states[p.mark].ly,
             "spacing": {k[len(p.mark) + 1:]: v for k, v in sp.items() if k.startswith(f"{p.mark}_")},
             "torsion": t.torsion[p.mark] | ({"spacing": sp[f"{p.mark}_torsion"]} if f"{p.mark}_torsion" in sp else {})}
            for p in panels
        ],
        "edges": [
            {"id": e.common.id, "a": e.common.a.mark, "b": e.common.b.mark, "along": e.common.along, "length": e.common.length,
             "ia": (e.common.a.i, e.common.a.j), "spacing": sp[f"{e.common.id}_top"], "moment": e.moment,
             "extent_a": ext[e.common.id][e.common.a.mark]["extent"], "extent_b": ext[e.common.id][e.common.b.mark]["extent"]}
            for e in t.edges.values()
        ],
    }


def _grid_section(sheet: CalcSheet, inp: SlabPanelsInput, panels: list[Panel], t: Trial | None) -> None:
    sheet.section("2. Panels")
    sheet.step("Input", "Clear bays along x (west to east) and along y (south to north); beam width",
               "", "", f"{', '.join(_n(r.clear_span_mm, 0) for r in inp.bays_x)}; {', '.join(_n(r.clear_span_mm, 0) for r in inp.bays_y)}; "
               f"{_n(inp.support_width_mm, 0)}", "mm")
    sheet.step("Input", "Sides of the floor: west, east, south, north", "", "",
               ", ".join(x for x in (inp.west_edge, inp.east_edge, inp.south_edge, inp.north_edge)), "")
    for p in panels:
        disc = [SIDE_NAMES[s] for s in ("W", "E", "S", "N") if p.edges[s] == "discontinuous"]
        text = (f"{p.mark}: {_n(p.a, 0)} x {_n(p.b, 0)}, short span along {p.short}; discontinuous edges: "
                f"{', '.join(disc) if disc else 'none'} ({p.long_disc} long, {p.short_disc} short)")
        if t is None:
            sheet.step("Input", text, "", "", "", "")
            continue
        st = t.states[p.mark]
        sheet.step(f"{REF}, Cl. 22.2, Annex D-1.11", text + "; effective spans, clear + d or centre to centre, whichever is less",
                   "l_x, l_y; l_y / l_x", "", f"{_n(st.lx, 0)}, {_n(st.ly, 0)}; {_n(st.ratio, 3)}", "mm")


def _stopped(sheet: CalcSheet, message: str) -> dict[str, Any]:
    sheet.flag("error", message)
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS), "status": "stopped", "stop_message": message,
        "checks_passed": sum(1 for c in sheet.checks() if c.ok), "checks_total": len(sheet.checks()), "max_utilisation": None, "key_results": [],
        "data": {}, "reinforcement": None, "sheet": sheet.to_dict(), "bbs": None, "quantities": None, "drawing": None, "charts": [],
    }
