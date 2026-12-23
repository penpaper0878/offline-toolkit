"""Slab panels: each panel's deflection and the floor's crack widths by calculation, IS 456:2000 Annex C and Annex F (STR-070).

Chosen with ``serviceability = "calculated"`` in place of the span/depth rule (D83). Each panel is calculated as one panel is
(``slab_serviceability``, D84), on the moments the floor was designed for:

* the service moments are the design moments after Cl. 24.4.1 (or the larger of the two) times w / w_u, w the service load
  (Table 18, factor 1.0): every moment of Table 26 and of the distribution is proportional to the load;
* each panel's short span middle strip carries the load w_x that, with its final support moments at its long edges, gives its
  adjusted span moment, w_x l_x^2/8 = M_x+ + (M_1 + M_2)/2 (interpretation 234);
* its sections: the middle with its own short-span bottom bars; at each continuous long edge the top bars over it (over a common
  edge, or over a continuous side of the floor) with the panel's bottom bars in compression; a discontinuous edge takes the
  middle's values;
* the crack widths at the design moments under service load: each panel's bottom bars both ways, the top bars over each common
  edge and over each continuous side of the floor (interpretation 235).

Pure: no framework imports.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.engineering import continuous as analysis
from app.engineering import is456
from app.engineering import serviceability as svc
from app.engineering.trace import CalcSheet
from app.modules.structural.domain.continuous_serviceability import State, span_state
from app.modules.structural.domain.slab_serviceability import (
    Strip,
    crack,
    deflection,
    gross_step,
    materials,
    section_record,
    section_steps,
    strip,
)

if TYPE_CHECKING:
    from app.modules.structural.domain.slab_panels import EdgeState, SlabPanelsInput, Trial

REF = is456.CODE
SIDE_NAMES = {"W": "west", "E": "east", "S": "south", "N": "north"}


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def calculated(sheet: CalcSheet, inp: SlabPanelsInput, t: Trial, *, cover: float, primary: str, gk: float, qk: float, wu: float) -> dict[str, Any]:
    """Section 8 of the calculated route for a floor of panels; ``gk``, ``qk`` the characteristic loads, ``wu`` the design load, kN/m2."""
    fck, fy, D = float(inp.fck), float(inp.fy), inp.thickness_mm
    dia, bars = t.dia, t.bars
    mat = materials(sheet, fck, inp.age_at_loading_days, inp.sustained_live_share, inp.shrinkage_microstrain, gk, qk)
    m, m_ce, fcr = mat.m, mat.m_ce, mat.fcr
    loads = (("total service load", mat.g + mat.q), ("dead load", mat.g), ("permanent load", mat.wp))

    def d_top(along: str) -> float:
        return t.d_out if along == primary else t.d_in

    def c_top(along: str) -> float:
        return cover if along == primary else cover + dia  # the inner top layer's bars lie under the outer layer's

    edge_at: dict[tuple[str, str], EdgeState] = {}
    for e in t.edges.values():
        edge_at[(e.common.a.mark, e.common.side_a)] = e
        edge_at[(e.common.b.mark, e.common.side_b)] = e

    gross_step(sheet, D, fcr)
    sheet.step("Practice", "Each panel's moments under a service load w are its design moments (after Cl. 24.4.1) times w / w_u: Table 26 and "
               "the distribution are proportional to the load", "M = M_u w / w_u", f"w_u = {_n(wu, 3)} kN/m2", "", "")
    panels: dict[str, dict[str, Any]] = {}
    for st in t.states.values():
        p = st.panel
        mk = p.mark
        L = st.lx / 1000.0
        bx = bars[f"{mk}_bottom_x"]
        mid = strip("middle of the short span", D, t.d_out, bx.area, dia, bx.spacing, 0.0, 0.0, cover, m, m_ce, fcr, True)
        ends: dict[str, Strip | None] = {}
        for side in p.long_edges:
            if p.edges[side] == "discontinuous":
                ends[side] = None
                continue
            e = edge_at.get((mk, side))
            loc, where = ((f"{e.common.id}_top", f"{SIDE_NAMES[side]} edge, over {e.common.id}") if e is not None
                          else (f"{mk}_top_x_cont", f"{SIDE_NAMES[side]} side of the floor, continuous"))
            tb = bars[loc]
            ends[side] = strip(where, D, d_top(p.short), tb.area, dia, tb.spacing, bx.area, cover + dia / 2.0, c_top(p.short), m, m_ce, fcr, False)
        shown = [mid] + [s for s in ends.values() if s is not None]
        for s in shown:
            section_steps(sheet, s, dia, mk)
        le = p.long_edges
        left, right = ends[le[0]] or mid, ends[le[1]] or mid
        cont = 2 - p.long_disc

        def strip_load(w: float, st_: Any = st, le_: tuple[str, str] = le, L_: float = L) -> tuple[analysis.SpanLoad, float, float, float]:
            r = w / wu
            mp, m1, m2 = st_.span_short * r, st_.final[le_[0]] * r, st_.final[le_[1]] * r
            return analysis.SpanLoad(8.0 * (mp + (m1 + m2) / 2.0) / (L_ * L_)), 0.0 - m1, 0.0 - m2, mp

        sheet.step("Practice, D84", f"{mk}: the short span's middle strip (along {p.short}, l_x = {_n(st.lx, 0)} mm, from the {SIDE_NAMES[le[0]]} to the "
                   f"{SIDE_NAMES[le[1]]} edge), carrying the load w_x that with its support moments gives its adjusted span moment",
                   "w_x l_x^2 / 8 = M_x+ + (M_1 + M_2)/2", "", "", "")
        states: dict[str, tuple[analysis.SpanLoad, float, float]] = {}
        for label, w in loads:
            ld, ml, mr, mp = strip_load(w)
            states[label] = (ld, ml, mr)
            sheet.step(f"{REF}, Cl. 24.4.1", f"{mk}: strip, {label} (w = {_n(w, 3)} kN/m2): span moment {_n(mp, 3)} and support moments "
                       f"({_n(0.0 - ml, 3)}, {_n(0.0 - mr, 3)}) kN m/m", "w_x = 8 (M_x+ + (M_1 + M_2)/2) / l_x^2",
                       f"8 x ({_n(mp, 3)} + ({_n(0.0 - ml, 3)} + {_n(0.0 - mr, 3)})/2) / {_n(L, 3)}^2", ld.udl, "kN/m", 3)

        def state(label: str, e_: float, lt: bool, states_: dict[str, tuple[analysis.SpanLoad, float, float]] = states, L_: float = L,
                  mid_: Strip = mid, left_: Strip = left, right_: Strip = right) -> State:
            ld, ml, mr = states_[label]
            return span_state(ld, L_, ml, mr, mid_, left_, right_, e_, lt)

        out = deflection(sheet, mat, who=f"{mk}: strip", L=L, mid=mid, cont=cont,
                         total_cases=[("the whole load on the floor", state("total service load", mat.e_c, False))],
                         dead_s=state("dead load", mat.e_c, False), perm_s=state("permanent load", mat.e_c, False),
                         perm_lt=state("permanent load", mat.e_ce, True), suffix=f"_{mk}", title_prefix=f"{mk}: ")
        panels[mk] = {"sections": {"middle": section_record(mid)} | {side: section_record(s) for side, s in ends.items() if s is not None}, **out}

    # ------------------------------------------------------------------ crack widths (interpretation 235)
    w = mat.g + mat.q
    r = w / wu
    w_lim, why = svc.crack_width_limit(inp.exposure, inp.cracks_harmful, cover)
    sheet.step("Annex F", "Crack widths at the design moments under the service loads, M = M_u w / w_u with w = g_k + q_k: each panel's bottom bars "
               "both ways, the top bars over each edge between panels and over each continuous side of the floor; short-term cracked sections of a "
               "metre strip, midway between the bars of each face, no compression steel over the beams", "", "", "", "")
    cracks: list[dict[str, Any]] = []

    def one(key: str, title: str, p: Strip, mu: float, ref: str) -> None:
        cracks.append(crack(sheet, mat, key=key, title=title, p=p, moment=mu * r, eq="M_u w / w_u", sub=f"{_n(mu, 3)} x {_n(w, 3)} / {_n(wu, 3)}",
                            ref=ref, fy=fy, w_lim=w_lim, why=why))

    for st in t.states.values():
        p = st.panel
        mk = p.mark
        g_long = "y" if p.short == "x" else "x"
        bx, by = bars[f"{mk}_bottom_x"], bars[f"{mk}_bottom_y"]
        one(f"{mk}_bottom_x", f"{mk}: short span, bottom at mid-span", strip("bottom along the short span", D, t.d_out, bx.area, dia, bx.spacing, 0.0,
                                                                              0.0, cover, m, m_ce, fcr, True), st.span_short, f"{REF}, Cl. 24.4.1")
        one(f"{mk}_bottom_y", f"{mk}: long span, bottom at mid-span", strip("bottom along the long span", D, t.d_in, by.area, dia, by.spacing, 0.0,
                                                                             0.0, cover + dia, m, m_ce, fcr, True), st.span_long, f"{REF}, Cl. 24.4.1")
        for key, along, mu, name in (("top_x_cont", p.short, st.table["neg_x"], "long"), ("top_y_cont", g_long, st.table["neg_y"], "short")):
            loc = f"{mk}_{key}"
            if loc in bars and mu is not None:
                tb = bars[loc]
                one(loc, f"{mk}: top over the continuous {name} edges of the floor", strip("top over a side of the floor", D, d_top(along), tb.area, dia,
                                                                                         tb.spacing, 0.0, 0.0, c_top(along), m, m_ce, fcr, False),
                    mu, f"{REF}, Annex D-1.1")
    for e in t.edges.values():
        c = e.common
        tb = bars[f"{c.id}_top"]
        one(f"{c.id}_top", f"Edge {c.id}: top over the beam", strip("top over an edge", D, e.d, tb.area, dia, tb.spacing, 0.0, 0.0, c_top(c.along),
                                                                    m, m_ce, fcr, False), e.moment, f"{REF}, Cl. 24.4.1")
    worst = max(panels, key=lambda k: panels[k]["a_total"] / panels[k]["limit_total"])
    return {
        "method": "calculated", **mat.record(), "panels": panels, "cracks": cracks, "w_limit": round(w_lim, 5),
        "w_max": max(c["w"] for c in cracks), "a_max": panels[max(panels, key=lambda k: panels[k]["a_total"])]["a_total"], "worst": worst,
    }
