"""Continuous beam of any spans, uniform and point loads, by elastic analysis with redistribution (STR-036).

The continuous beam element's second method (``analysis = "elastic"``). Two to twelve spans of their own clear
span, section and uniform loads, point loads on any span, supports of their own widths:

* effective spans by Cl. 22.2(b), with the greatest effective depth the bars allow (on the safe side);
* the three-moment equation for every arrangement of imposed load of Cl. 22.4.1, the end supports free, each
  span's stiffness from the gross section of its web (Cl. 22.3.1(a)) where the sections differ (STR-048);
* redistribution of the support moments by Cl. 37.1.1 (allowed with an elastic analysis by Cl. 22.7): in
  every arrangement the hogging at a support is held to (1 - r) of its greatest elastic value, the span
  moments following by statics (a); the design envelope is the larger of the redistributed one and 70 percent
  of the elastic one (b); no moment falls by more than 30 percent of the largest in the member (c); and the
  sections where the resistance is below the elastic moment satisfy x_u/d + dM/100 <= 0.6 (d);
* each span and each support designed for its own moment, a support as the section of each span beside it;
  shear at d from the face (Cl. 22.6.2.1) from the
  envelope; deflection by Cl. 23.2.1, or calculated by Annex C with the crack widths of Annex F (STR-068,
  ``continuous_serviceability``); the extents and curtailment of the bars, the stirrup bands and the
  anchorage of the bottom bars (Cl. 26.2.3) from the same envelope.

Worked example (the defaults of the span table): spans of 5.0, 6.5 and 4.5 m clear on 300 mm supports,
300 x 500, M25 / Fe 500, DL 25 + LL 15 kN/m on each span plus self-weight, a point load of 40 + 30 kN at 3.0 m
in span 2, 15 percent redistribution. tests/handcheck/check_continuous_elastic.py reproduces it by moment
distribution. Pure: no framework imports.
"""

from __future__ import annotations

import bisect
import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.engineering import continuous as analysis
from app.engineering import is456
from app.engineering.rebar import BarGroup, bar_area, bar_unit_weight, bend_radius
from app.engineering.trace import CalcSheet
from app.modules.structural.domain.beam import (
    SECTION_LABELS,
    SETTING_OUT,
    Flange,
    anchorage_check,
    anchorage_ok,
    cutoff_condition,
    effective_cover,
    end_detail,
    end_l0,
    flexure_capacity,
    flexure_design,
    other_candidates,
    practical_spacing,
    split_for_curtailment,
    stirrup_positions,
    tension_candidates,
)
from app.modules.structural.domain.continuous_beam import (
    CODE_BASIS,
    ELEMENT_TYPE,
    ENGINE_VERSION,
    ContinuousBeamInput,
    SpanSection,
    SupportSection,
    _grp,
    _span_steps,
    _stopped,
    _support_steps,
    design_loads,
    make_flange,
    span_views,
    support_widths,
    table_forces,
    tables_view,
)

REF = is456.CODE
STEPS = 400  # stations per span for the envelopes
FIRST_STIRRUP = 50.0  # mm from the face
ELASTIC_FLOOR = 0.7  # Cl. 37.1.1(b)


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


# ----------------------------------------------------------------------------- the analysed beam


@dataclass(frozen=True)
class SpanGeom:
    lc: float  # clear span, mm
    l_eff: float  # effective span, mm (the analysis span)
    off: float  # from the analysis support to the face, mm
    rule: str  # Cl. 22.2: "a", "b1" or "b2"


class Beam:
    """Design envelopes along every span: x in mm from the face of the span's left support, moments in kN m, shear in kN.

    Sagging and hogging are the larger of the redistributed envelope and 70 percent of the elastic one (Cl. 37.1.1(b)).
    """

    def __init__(self, geo: list[SpanGeom], envs: list[analysis.SpanEnvelope]) -> None:
        self.geo, self.envs, self.n = geo, envs, len(geo)
        self.xs = [[x * 1000.0 - g.off for x in e.x] for g, e in zip(geo, envs, strict=True)]
        self.cols = {
            "sag": [[max(r, ELASTIC_FLOOR * e) for r, e in zip(v.sag, v.sag_elastic, strict=True)] for v in envs],
            "hog": [[max(r, ELASTIC_FLOOR * e) for r, e in zip(v.hog, v.hog_elastic, strict=True)] for v in envs],
            "sag_e": [list(v.sag_elastic) for v in envs],
            "hog_e": [list(v.hog_elastic) for v in envs],
            "shear": [list(v.shear) for v in envs],
        }

    def at(self, col: str, i: int, xf: float) -> float:
        xs, ys = self.xs[i], self.cols[col][i]
        if xf <= xs[0]:
            return ys[0]
        if xf >= xs[-1]:
            return ys[-1]
        k = bisect.bisect_right(xs, xf) - 1
        t = (xf - xs[k]) / (xs[k + 1] - xs[k])
        return ys[k] + t * (ys[k + 1] - ys[k])

    def sag(self, i: int, xf: float) -> float:
        return self.at("sag", i, xf)

    def hog(self, i: int, xf: float) -> float:
        return self.at("hog", i, xf)

    def shear(self, i: int, xf: float) -> float:
        return self.at("shear", i, xf)

    def scan(self, i: int, f: Callable[[float], float], x0: float, x1: float, steps: int = STEPS) -> list[tuple[float, float]]:
        """f at evenly spaced points from x0 to x1 and at every station between."""
        pts = {x0 + (x1 - x0) * k / steps for k in range(steps + 1)} | {x for x in self.xs[i] if x0 < x < x1}
        return [(x, f(x)) for x in sorted(pts)]

    def sag_peak(self, i: int) -> float:
        lc = self.geo[i].lc
        return max(m for _, m in self.scan(i, lambda x: self.sag(i, x), 0.0, lc))

    def inflection(self, i: int, from_left: bool) -> float | None:
        """Distance from the face to where the greatest sagging moment begins: the point of inflection of the bottom bars."""
        lc = self.geo[i].lc
        prof = self.scan(i, (lambda x: self.sag(i, x)) if from_left else (lambda x: self.sag(i, lc - x)), 0.0, lc)
        return next((x for x, m in prof if m > 1e-9), None)

    def hog_extent(self, i: int, at_left: bool) -> float:
        """Distance from the face of a support to where its hogging first ends: the point of inflection of the top bars."""
        lc = self.geo[i].lc
        prof = self.scan(i, (lambda x: self.hog(i, x)) if at_left else (lambda x: self.hog(i, lc - x)), 0.0, lc)
        return next((x for x, m in prof if m <= 1e-9), lc)


def fit_to_tables(beam: Beam, m_span: list[float], m_sup: list[float], v_face: list[tuple[float, float]]) -> dict[str, list[Any]]:
    """Interpretation 125 (STR-043): for the coefficient method, the elastic envelope fitted to Tables 12 and 13, in place: the tables
    fix the size, the analysis the shape (where the moments change sign, where the shear falls). In each span the sagging is scaled so
    that its peak is the span's Table 12 moment; the hogging of each half so that at the support's centre line it is that support's
    Table 12 moment; the shear of each half moved by a constant so that at that face it is Table 13 (and so, d from the face, the
    table's value less the load over d), never below nothing. Returns the factors and the shifts of shear (kN)."""
    k_sag, k_hog, dv = [], [], []
    for i, g in enumerate(beam.geo):
        xs, half = beam.xs[i], g.lc / 2.0
        sag, hog, shear = beam.cols["sag"][i], beam.cols["hog"][i], beam.cols["shear"][i]
        ks = m_span[i] / max(sag) if max(sag) > 1e-9 else 1.0
        kl = m_sup[i] / hog[0] if m_sup[i] > 0 and hog[0] > 1e-9 else 1.0  # hog[0]: the left support's centre line
        kr = m_sup[i + 1] / hog[-1] if m_sup[i + 1] > 0 and hog[-1] > 1e-9 else 1.0
        dl = v_face[i][0] - beam.shear(i, 0.0)
        dr = v_face[i][1] - beam.shear(i, g.lc)
        beam.cols["sag"][i] = [ks * m for m in sag]
        beam.cols["hog"][i] = [(kl if x <= half else kr) * m for x, m in zip(xs, hog, strict=True)]
        beam.cols["shear"][i] = [max(v + (dl if x <= half else dr), 0.0) for x, v in zip(xs, shear, strict=True)]
        k_sag.append(ks)
        k_hog.append((kl, kr))
        dv.append((dl, dr))
    return {"k_sag": k_sag, "k_hog": k_hog, "dv": dv}


def effective_spans(inp: ContinuousBeamInput, d: float | list[float]) -> list[SpanGeom]:
    """Cl. 22.2(b) for every span; a span whose two supports are both narrower than l_c/12 and 600 mm follows 22.2(a), its centre to
    centre distance from the two widths; an end span's allowance takes the width of its discontinuous support. ``d``: one effective
    depth, or one per span."""
    rows, ws = inp.span_table, support_widths(inp)
    n, out = len(rows), []
    ds = d if isinstance(d, list) else [d] * n
    for i, row in enumerate(rows):
        lc, d = row.clear_span_mm, ds[i]
        sw_l, sw_r = ws[i], ws[i + 1]
        if max(sw_l, sw_r) <= min(lc / 12.0, 600.0):
            le, rule = min(lc + d, lc + (sw_l + sw_r) / 2.0), "a"
        elif i in (0, n - 1):
            sw = sw_l if i == 0 else sw_r
            le, rule = lc + min(d / 2.0, sw / 2.0), "b2"
        else:
            le, rule = lc, "b1"
        out.append(SpanGeom(lc, le, (le - lc) / 2.0, rule))
    return out


def factored_loads(inp: ContinuousBeamInput, geo: list[SpanGeom], w_self: float | list[float]) -> tuple[list[analysis.SpanLoad], list[analysis.SpanLoad]]:
    """(dead, imposed) on every span, factored, point loads placed on the analysis span (kN/m, kN, m). ``w_self``: the self-weight, one
    for every span or one per span."""
    g = inp.load_factor
    ws_ = w_self if isinstance(w_self, list) else [w_self] * len(geo)
    dead, imposed = [], []
    for i, (row, sg) in enumerate(zip(inp.span_table, geo, strict=True)):
        pts = [p for p in inp.point_loads if p.span == i + 1]
        dead.append(analysis.SpanLoad(g * (row.dead_load_kn_m + ws_[i]),
                                      tuple(((sg.off + p.distance_mm) / 1000.0, g * p.dead_kn) for p in pts if p.dead_kn > 0)))
        imposed.append(analysis.SpanLoad(g * row.live_load_kn_m,
                                         tuple(((sg.off + p.distance_mm) / 1000.0, g * p.live_kn) for p in pts if p.live_kn > 0)))
    return dead, imposed


@dataclass(frozen=True)
class Cantilever:
    """An overhang beyond an end support (Cl. 22.2(c)): clear projection, length to the centre of the support, factored loads."""

    j: int  # the support it springs from: 0 or n
    lc: float  # clear projection, mm
    length: float  # to the centre of the support, mm (Cl. 22.2(c), the end of a continuous beam)
    wd: float  # factored dead load with self-weight, kN/m
    wl: float  # factored imposed load, kN/m
    tip: float  # factored dead load at the tip, kN

    def moment(self, x: float, loaded: bool = True) -> float:
        """Hogging at x mm from the tip, kN m."""
        w = self.wd + (self.wl if loaded else 0.0)
        return w * (x / 1000.0) ** 2 / 2.0 + self.tip * x / 1000.0

    def shear(self, x: float) -> float:
        """Greatest shear at x mm from the tip, kN."""
        return (self.wd + self.wl) * x / 1000.0 + self.tip


def cantilevers(inp: ContinuousBeamInput, n: int, w_self: float | list[float]) -> dict[int, Cantilever]:
    """The overhangs, each of the section of the span beside it (``w_self`` one per span, or one for all)."""
    g, ws = inp.load_factor, support_widths(inp)
    ws_ = w_self if isinstance(w_self, list) else [w_self] * n
    out = {}
    for j, lc, dl, ll, tip in ((0, inp.cantilever_left_mm, inp.cantilever_left_dead_kn_m, inp.cantilever_left_live_kn_m, inp.cantilever_left_tip_kn),
                               (n, inp.cantilever_right_mm, inp.cantilever_right_dead_kn_m, inp.cantilever_right_live_kn_m, inp.cantilever_right_tip_kn)):
        if lc > 0:
            out[j] = Cantilever(j, lc, lc + ws[j] / 2.0, g * (dl + ws_[0 if j == 0 else n - 1]), g * ll, g * tip)
    return out


# ----------------------------------------------------------------------------- sections


def select_span_bars(inp: ContinuousBeamInput, cover: float, kind: str, mu: float, l_eff: float, m_elastic: float,
                     ok_anchor: Callable[[BarGroup, float, Flange | None], bool] | None, min_area: float = 0.0) -> SpanSection | None:
    """Least steel at the section of greatest sagging, judged at the bars' own depth; bars that fail Cl. 37.1.1(d) or could not be
    anchored (Cl. 26.2.3.3(c)) are passed over, and so are bars below ``min_area`` (a support needs them as compression steel)."""
    b, D, fy, dst = inp.width_mm, inp.depth_mm, float(inp.fy), inp.stirrup_dia_mm
    as_max = is456.max_steel(b, D)
    others = sorted(other_candidates(inp, cover), key=lambda g: g.area)  # type: ignore[arg-type]
    flg = make_flange(inp, l_eff)
    red = max(0.0, 1.0 - mu / m_elastic) if m_elastic > 0 else 0.0  # reduction of the span moment, Cl. 37.1.1(d)
    best: tuple[tuple[float, int, int], SpanSection] | None = None
    for ten, ybar, clear, gap in sorted(tension_candidates(inp, cover), key=lambda c: c[0].area):  # type: ignore[arg-type]
        if best is not None and ten.area + others[0].area > best[0][0] + 1e-6:
            break
        d = D - ybar
        if ten.area > as_max or ten.area < is456.min_tension_steel(b, d, fy) or ten.area < min_area:
            continue
        for oth in others:
            if best is not None and ten.area + oth.area > best[0][0] + 1e-6:
                break
            d_c = cover + dst + oth.dia / 2.0
            fl = flexure_design(inp, flg, mu * 1e6, d, d_c)  # type: ignore[arg-type]
            if ten.area < fl.ast_req or oth.area < fl.asc_req:
                continue
            cap = flexure_capacity(inp, flg, d, ten.area, oth.area, d_c)  # type: ignore[arg-type]
            if cap.limited or cap.mu < mu * 1e6:
                continue
            if red > 0 and cap.mu < m_elastic * 1e6 and cap.xu / d + red > 0.6 + 1e-9:
                continue
            if ok_anchor is not None and not ok_anchor(ten, d, flg):
                continue
            key = (round(ten.area + oth.area, 3), len(ten.layers), ten.count + oth.count)
            if best is None or key < best[0]:
                best = (key, SpanSection(kind, ten, oth, d, d_c, ybar, clear, gap, l_eff, mu, flg, fl, cap))
    return best[1] if best else None


def select_support_bars(inp: ContinuousBeamInput, cover: float, kind: str, mu: float, comp: BarGroup, comp_y: float, m_elastic: float,
                        ok_bar: Callable[[BarGroup], bool] | None = None) -> SupportSection | None:
    """Least top steel over a support (the web as a rectangle, the bottom bars as compression steel), with Cl. 37.1.1(d); ``ok_bar``
    passes over bars that could not be developed (a cantilever's top bars within its projection)."""
    found = select_support_sides([inp], cover, [kind], mu, comp, comp_y, m_elastic, ok_bar)
    return found[0] if found else None


def _side_section(v: ContinuousBeamInput, cover: float, kind: str, mu: float, comp: BarGroup, comp_y: float, red: float, m_elastic: float,
                  top: BarGroup, ybar: float, clear: float, gap: float) -> SupportSection | None:
    """The top bars ``top`` over a support, as the section of one span beside it (``v``) carries them; None where they do not suffice."""
    b, D, fck, fy = v.width_mm, v.depth_mm, float(v.fck), float(v.fy)
    d = D - ybar
    if top.area > is456.max_steel(b, D) or top.area < is456.min_tension_steel(b, d, fy) or d <= comp_y:
        return None
    if clear > is456.max_clear_bar_spacing(fy) + 1e-9:  # spread across a wider web than the bars were chosen in (Cl. 26.3.3)
        return None
    fl = is456.design_rectangular(mu * 1e6, fck, fy, b, d, comp_y)
    if top.area < fl.ast_req or comp.area < fl.asc_req:
        return None
    cap = is456.moment_capacity(fck, fy, b, d, top.area, comp.area, comp_y)
    if cap.limited or cap.mu < mu * 1e6:
        return None
    if red > 0 and cap.mu < m_elastic * 1e6 and cap.xu / d + red > 0.6 + 1e-9:
        return None
    return SupportSection(kind, top, ybar, d, clear, gap, mu, comp, comp_y, fl, cap)


def select_support_sides(views: list[ContinuousBeamInput], cover: float, kinds: list[str], mu: float, comp: BarGroup, comp_y: float,
                         m_elastic: float, ok_bar: Callable[[BarGroup], bool] | None = None) -> list[SupportSection] | None:
    """Least top steel over a support that every section beside it carries (STR-048): the bars are chosen to fit the narrowest web, spread
    across each web, and checked as each span's section with the support's design moment. Returns one section per view, in order."""
    narrow = min(views, key=lambda v: v.width_mm)
    red = max(0.0, 1.0 - mu / m_elastic) if m_elastic > 0 else 0.0
    cands = sorted(tension_candidates(narrow, cover), key=lambda c: (round(c[0].area, 3), len(c[0].layers), c[0].count))  # type: ignore[arg-type]
    dst = narrow.stirrup_dia_mm
    for top, ybar, clear, gap in cands:
        out: list[SupportSection] = []
        for v, kind in zip(views, kinds, strict=True):
            c = clear if v.width_mm == narrow.width_mm else (v.width_mm - 2.0 * (cover + dst) - top.layers[0] * top.dia) / (top.layers[0] - 1)
            same = next((o for o, w in zip(out, views, strict=False) if (w.width_mm, w.depth_mm) == (v.width_mm, v.depth_mm)), None)
            sec = same if same is not None else _side_section(v, cover, kind, mu, comp, comp_y, red, m_elastic, top, ybar, c, gap)
            if sec is None:
                break
            out.append(sec)
        else:
            if ok_bar is not None and not ok_bar(top):
                continue
            return out
    return None


# ------------------------------------------------------------------------------ design


def design(inp: ContinuousBeamInput) -> dict[str, Any]:
    from app.modules.structural.domain import continuous_elastic_detailing as detailing

    tables = inp.analysis == "coefficients"  # Tables 12 and 13 (STR-043): this pipeline, the forces from the tables
    if tables:
        inp = tables_view(inp)
    sheet = CalcSheet()
    rows = inp.span_table
    n = len(rows)
    fck, fy = float(inp.fck), float(inp.fy)
    ws, dst, legs = support_widths(inp), inp.stirrup_dia_mm, inp.stirrup_legs
    frac = inp.redistribution_pct / 100.0
    cover = effective_cover(inp)  # type: ignore[arg-type]
    fyv = is456.shear_fy(inp.fy_stirrup)
    flanged = inp.section != "rectangular"
    bw = "b_w" if flanged else "b"
    views = span_views(inp)  # each span's section (STR-048); a cantilever takes the section of the span beside it
    uniform = all(v is inp for v in views)
    bs, Ds = [v.width_mm for v in views], [v.depth_mm for v in views]

    sheet.section("1. Materials and durability")
    sheet.step("Input", "Concrete grade and steel", "f_ck, f_y", "", f"M{inp.fck}, Fe {inp.fy}", "")
    sheet.step(f"{REF}, Cl. 40.4", "Steel strength taken for stirrups (not above 415)", "f_yv", f"min({inp.fy_stirrup}, 415)", fyv, "N/mm2", 0)
    sheet.check("grade", f"{REF}, Table 5", f"Minimum grade for {inp.exposure.replace('_', ' ')} exposure",
                "f_ck", fck, ">=", "f_ck,min", is456.min_grade(inp.exposure), "N/mm2", 0, ratio=False)
    sheet.check("cover", f"{REF}, Table 16", "Nominal cover to all reinforcement", "c", cover, ">=", "c_nom", is456.nominal_cover(inp.exposure), "mm", 0,
                ratio=False)

    # ------------------------------------------------------------------ spans, loads and analysis
    w_selfs = [design_loads(v)[0] for v in views]
    w_self = w_selfs[0]
    d_maxs = [Di - cover - dst - (inp.main_bar_dia_mm or 12) / 2.0 for Di in Ds]  # one layer of the smallest bar: the longest effective spans
    d_max = d_maxs[0]
    geo = effective_spans(inp, d_maxs)
    if min(g.l_eff / Di for g, Di in zip(geo, Ds, strict=True)) < 2.5:
        return _stopped(sheet, "An effective span is less than 2.5 times the overall depth: that span is a continuous deep beam "
                               "(IS 456:2000, Cl. 29), which this engine does not design.")
    dead, imposed = factored_loads(inp, geo, w_selfs)
    spans_m = [g.l_eff / 1000.0 for g in geo]
    # Cl. 22.3.1(a): relative stiffness from the gross section of each span's web, b D^3/12, the same definition for every span
    inertia = None if uniform else [bi * Di**3 / 12.0 for bi, Di in zip(bs, Ds, strict=True)]
    cant = cantilevers(inp, n, w_selfs)
    tops = [j for j in range(n + 1) if 0 < j < n or j in cant]  # supports with top bars: the interior ones and those of cantilevers
    # Cl. 22.4.1, with each cantilever's imposed load on or off in every arrangement: its moment at the support is known (statics)
    states = [(lo, ro) for lo in ((True, False) if 0 in cant else (False,)) for ro in ((True, False) if n in cant else (False,))]
    cases = [(name, loads, (-cant[0].moment(cant[0].length, lo) if 0 in cant else 0.0, -cant[n].moment(cant[n].length, ro) if n in cant else 0.0))
             for name, loads in analysis.arrangements(dead, imposed) for lo, ro in states]
    cover_ = cover

    def tip_detail(j: int, g: BarGroup) -> bool:
        """A cantilever's top bars develop L_d between the face and the tip, bent down there (90 degrees, 8 phi; Cl. 26.2.1, 26.2.2.1(b))."""
        return is456.development_length(g.dia, fck, fy) <= cant_available(j, g.dia) + 1e-9

    def cant_available(j: int, dia: float) -> float:
        return cant[j].lc - cover_ - (bend_radius(dia, fy) + dia) + 8.0 * dia
    # the redistribution entered is the most applied: where a support's section cannot meet Cl. 37.1.1(d) with it, that support
    # takes 5 percent less, and the envelope is worked out again
    fr = [0.0] + [frac] * (n - 1) + [0.0]
    stepped: list[tuple[int, float]] = []
    min_bottom = [0.0] * n  # raised where a support needs more of a span's bottom bars as compression steel
    grown: dict[int, int] = {}  # span: the support it was raised for
    if tables:  # Table 12 near the middle of each span and at each support, Table 13 at each face (Cl. 22.5.1, 22.5.2)
        t_span, t_sup, t_v = table_forces(n, [g.l_eff for g in geo], dead[0].udl, imposed[0].udl)
    fit: dict[str, list[Any]] = {}
    while True:
        envs, hog_e, caps = analysis.envelopes(spans_m, [loads for _, loads, _ in cases], fr, STEPS, [e for _, _, e in cases], inertia)
        beam = Beam(geo, envs)
        if tables:  # the design moments are the tables'; the envelope, fitted to them, places the bars (interpretation 125)
            fit = fit_to_tables(beam, t_span, t_sup, t_v)
            m_span = m_span_e = list(t_span)
            m_node = list(t_sup)
        else:
            m_span = [beam.sag_peak(i) for i in range(n)]
            m_span_e = [max(e.sag_elastic) for e in envs]
            m_node = [max(caps[j], ELASTIC_FLOOR * hog_e[j]) for j in range(n + 1)]
        if tables:
            m_sup = m_sup_e = m_node
        elif inp.support_moments_at == "faces":  # Cl. 22.6.2: monolithic construction, the greater of the two faces
            def face(j: int, col: str, beam: Beam = beam) -> float:
                sides = ([beam.at(col, j - 1, geo[j - 1].lc)] if j > 0 else []) + ([beam.at(col, j, 0.0)] if j < n else [])
                if j in cant:
                    sides.append(cant[j].moment(cant[j].lc))  # the cantilever's own face, statically determinate
                return max(sides)
            m_sup = [face(j, "hog") if j in tops else 0.0 for j in range(n + 1)]
            m_sup_e = [face(j, "hog_e") if j in tops else 0.0 for j in range(n + 1)]
        else:
            m_sup, m_sup_e = m_node, hog_e

        def shear_at_end(i: int, left: bool, beam: Beam = beam) -> float:
            return beam.shear(i, 0.0 if left else geo[i].lc)

        def anchor_fn(i: int, beam: Beam = beam) -> Callable[[BarGroup, float, Flange | None], bool]:
            sides = ([True] if i in tops else []) + ([False] if i + 1 in tops else [])  # hogging there: a point of inflection
            infl = [(x, beam.shear(i, x if left else geo[i].lc - x)) for left in sides if (x := beam.inflection(i, left)) is not None]
            ends = ([(ws[0], beam.shear(i, 0.0))] if i == 0 and 0 not in tops else []) + (
                [(ws[n], beam.shear(i, geo[i].lc))] if i == n - 1 and n not in tops else [])

            def ok(g: BarGroup, d: float, flg: Flange | None) -> bool:
                m1 = is456.moment_at_design_stress(fck, fy, bs[i], d, g.area, flg.bf if flg else None, flg.df if flg else 0.0) / 1e6
                if any(end_detail(w, cover, g.dia, fck, fy, m1, v, "straight") is None for w, v in ends):
                    return False
                return all(anchorage_ok(g.dia, fck, fy, m1, v, max(d, 12.0 * g.dia), False)[0] for _, v in infl)
            return ok

        secs: list[SpanSection] = []
        for i in range(n):
            sec = select_span_bars(views[i], cover, f"span_{i + 1}", m_span[i], geo[i].l_eff, m_span_e[i], anchor_fn(i), min_bottom[i])
            if sec is None:
                if select_span_bars(views[i], cover, f"span_{i + 1}", m_span[i], geo[i].l_eff, m_span_e[i], None) is not None:
                    return _stopped(sheet, f"The bottom bars that carry the moment of span {i + 1} are too large to be anchored at the end supports "
                                           "or the points of inflection (Cl. 26.2.3.3(c)): use a smaller bar size, wider supports or a deeper section.")
                return _stopped(sheet, f"No arrangement of up to two layers of bars carries the moment of span {i + 1} within the steel limits of "
                                       "Cl. 26.5.1 and Cl. 37.1.1(d): increase the section, the concrete grade or the bar size, or redistribute less.")
            secs.append(sec)
        sups: list[SupportSection | None] = [None] * (n + 1)
        sides: list[dict[int, SupportSection]] = [{} for _ in range(n + 1)]  # each support as the section of each span beside it
        short = []
        for j in tops:
            ks = [k for k in (j - 1, j) if 0 <= k < n]
            comp_sec = min((secs[k] for k in ks), key=lambda x: x.bottom.area)  # the lighter bars reach from both sides
            two = len({(bs[k], Ds[k]) for k in ks}) > 1
            found = select_support_sides([views[k] for k in ks], cover, [f"s{j + 1}" + (f"_span_{k + 1}" if two else "") for k in ks], m_sup[j],
                                         comp_sec.bottom, comp_sec.ybar, m_sup_e[j], (lambda g, j=j: tip_detail(j, g)) if j in cant else None)
            if found is None:
                short.append(j)
                continue
            sides[j] = dict(zip(ks, found, strict=True))
            sups[j] = min(found, key=lambda x: x.cap.mu)  # the side that governs: the least resistance
        if not short:
            break
        # first give the support more compression steel: the next heavier bottom bars of the lighter span beside it
        raised = False
        for j in short:
            k = min((k for k in (j - 1, j) if 0 <= k < n), key=lambda k: secs[k].bottom.area)
            more = select_span_bars(views[k], cover, f"span_{k + 1}", m_span[k], geo[k].l_eff, m_span_e[k], anchor_fn(k), secs[k].bottom.area + 1e-6)
            if more is not None:
                min_bottom[k] = more.bottom.area
                grown[k] = j
                raised = True
        if raised:
            continue
        if all(fr[j] <= 1e-9 for j in short):
            j = short[0]
            if j in cant:
                return _stopped(sheet, f"No arrangement of top bars carries the cantilever's moment at support {j + 1} and develops within its "
                                       f"{cant[j].lc:.0f} mm projection (Cl. 26.2.1): deepen the section, use a smaller bar size or a higher grade.")
            return _stopped(sheet, f"No arrangement of top bars carries the moment at support {j + 1} with the bottom bars as compression steel "
                                   "within Cl. 26.5.1" + (" and Cl. 37.1.1(d)" if frac > 0 else "") + ": deepen the section or raise the concrete grade.")
        for j in short:
            if fr[j] > 1e-9:
                fr[j] = max(0.0, round(fr[j] - 0.05, 6))
                stepped.append((j, fr[j]))
    inner_sups = [s for s in sups if s is not None]
    cant_label = {0: "left cantilever", n: "right cantilever"}

    # ------------------------------------------------------------------ sheet: geometry, loads, analysis
    sheet.section("2. Section, spans and loads")
    if uniform and flanged:
        sheet.step("Input", f"{SECTION_LABELS[inp.section]}: web width, overall depth, flange thickness", "b_w x D, D_f", "",
                   f"{_n(inp.width_mm, 0)} x {_n(inp.depth_mm, 0)}, {_n(inp.flange_thickness_mm, 0)}", "mm")
    elif uniform:
        sheet.step("Input", "Width and overall depth", "b x D", "", f"{_n(inp.width_mm, 0)} x {_n(inp.depth_mm, 0)}", "mm")
    else:
        sheet.step("Input", (f"{SECTION_LABELS[inp.section]}, flange {_n(inp.flange_thickness_mm, 0)} mm thick: web" if flanged else "Section")
                   + " of each span, left to right (the top flush, the soffit stepping at the supports)", f"{bw} x D", "",
                   ", ".join(f"{_n(bi, 0)} x {_n(Di, 0)}" for bi, Di in zip(bs, Ds, strict=True)), "mm")
    if tables:
        sheet.step("Input", f"{n} spans of equal clear span on supports {_n(ws[0], 0)} mm wide", "n x l_c", "", f"{n} x {_n(rows[0].clear_span_mm, 0)}",
                   "mm")
        sheet.step(f"{REF}, Cl. 22.5.1", "Three or more spans, differing by not more than 15 percent, uniform load: Tables 12 and 13 apply",
                   "n", "", n, "", 0)
    elif len(set(ws)) == 1:
        sheet.step("Input", f"{n} spans on supports {_n(ws[0], 0)} mm wide: clear spans, left to right", "l_c", "",
                   ", ".join(_n(r.clear_span_mm, 0) for r in rows), "mm")
    else:
        sheet.step("Input", f"{n} spans: clear spans, left to right", "l_c", "", ", ".join(_n(r.clear_span_mm, 0) for r in rows), "mm")
        sheet.step("Input", f"Widths of the {n + 1} supports, left to right", "w_s", "", ", ".join(_n(w, 0) for w in ws), "mm")
    sheet.step(f"{REF}, Cl. 22.2(b)", "Effective spans, with the greatest effective depth the bars allow (one layer of "
               f"T{inp.main_bar_dia_mm or 12}), on the safe side: both supports narrow l_c + d, not more than centre to centre; wide supports "
               "the clear span, or for an end span l_c + min(d/2, w_s/2) with its end support", "l",
               f"d = {_n(d_max, 1)}" if uniform else "d = " + ", ".join(_n(x, 1) for x in d_maxs),
               f"{_n(geo[0].l_eff, 0)} (end spans), {_n(geo[1].l_eff, 0)} (interior spans)" if tables else ", ".join(_n(g.l_eff, 0) for g in geo), "mm")
    if inp.include_self_weight and uniform:
        if flanged:
            sheet.step("IS 875 (Part 1):1987", "Self-weight of the rib below the slab", "w_sw = gamma b_w (D - D_f)", "", w_self, "kN/m", 3)
        else:
            sheet.step("IS 875 (Part 1):1987", "Self-weight", "w_sw = gamma b D",
                       f"{_n(inp.unit_weight_kn_m3, 0)} x {_n(inp.width_mm / 1000, 3)} x {_n(inp.depth_mm / 1000, 3)}", w_self, "kN/m", 3)
    elif inp.include_self_weight:
        sheet.step("IS 875 (Part 1):1987", "Self-weight of each span" + (", the rib below the slab" if flanged else ""),
                   "w_sw = gamma b_w (D - D_f)" if flanged else "w_sw = gamma b D", f"gamma = {_n(inp.unit_weight_kn_m3, 0)} kN/m3",
                   ", ".join(_n(w, 3) for w in w_selfs), "kN/m")
    if tables:
        sheet.step(f"{REF}, Table 18", "Factored dead load (fixed)", "w_d = gamma_f (DL + w_sw)",
                   f"{_n(inp.load_factor)} x ({_n(rows[0].dead_load_kn_m)} + {_n(w_self, 3)})", dead[0].udl, "kN/m", 3)
        sheet.step(f"{REF}, Table 18", "Factored imposed load (not fixed)", "w_l = gamma_f LL", f"{_n(inp.load_factor)} x {_n(rows[0].live_load_kn_m)}",
                   imposed[0].udl, "kN/m", 3)
    else:
        sheet.step(f"{REF}, Table 18", "Factored uniform loads on each span, dead (with self-weight, fixed) and imposed (not fixed)",
                   "w_d = gamma_f (DL + w_sw), w_l = gamma_f LL", f"gamma_f = {_n(inp.load_factor)}",
                   "; ".join(f"{_n(dl.udl, 2)} + {_n(il.udl, 2)}" for dl, il in zip(dead, imposed, strict=True)), "kN/m")
    for k, p in enumerate(inp.point_loads, 1):
        sheet.step(f"{REF}, Table 18", f"Point load {k}: span {p.span}, {_n(p.distance_mm, 0)} mm from the left face; factored dead and imposed",
                   "P_d, P_l", "", f"{_n(inp.load_factor * p.dead_kn)}, {_n(inp.load_factor * p.live_kn)}", "kN")
    for j, c in cant.items():
        sheet.step(f"{REF}, Cl. 22.2(c)", f"The {cant_label[j]} at support {j + 1}: clear projection, and its length to the centre of the support "
                   "(the end of a continuous beam)", "l_c, l", "", f"{_n(c.lc, 0)}, {_n(c.length, 0)}", "mm")
        sheet.step(f"{REF}, Table 18", f"The {cant_label[j]}: factored dead load with self-weight, imposed load, and dead load at the tip",
                   "w_d, w_l, P", "", f"{_n(c.wd)} kN/m, {_n(c.wl)} kN/m, {_n(c.tip)} kN", "")

    if tables:
        _table_steps(sheet, n, geo, dead[0].udl, imposed[0].udl, t_span, t_sup, t_v, fit)
    else:
        sheet.section("3. Elastic analysis and redistribution of moments")
        if inertia is not None:
            sheet.step(f"{REF}, Cl. 22.3.1(a)", "Relative stiffness of each span: the gross section of its web, constant along the span, the same "
                       "definition for every span (the flange, common to all, left out); as a ratio to span 1", "I/I_1 = b D^3 / (b_1 D_1^3)", "",
                       ", ".join(_n(x / inertia[0], 3) for x in inertia), "")
        sheet.step(f"{REF}, Cl. 22.4.1", "Arrangements: dead load on every span with the imposed load on all spans, on alternate spans and on each "
                   "pair of adjacent spans" + (", each with every cantilever loaded and unloaded" if cant else "") + f" ({len(cases)} arrangements); "
                   "three-moment equation" + (" with each span's stiffness" if inertia is not None else "") + ", the end supports free"
                   + (" but for the cantilevers' moments" if cant else ""), "", "", len(cases), "", 0)
        for j, c in cant.items():
            sheet.step("Statics", f"Support {j + 1}: the {cant_label[j]}'s moment, loaded (statically determinate: not redistributed)",
                       "M = (w_d + w_l) l^2/2 + P l", f"l = {_n(c.length / 1000, 3)} m", c.moment(c.length), "kN m")
        sheet.step(f"{REF}, Cl. 22.7, 37.1.1", "Redistribution: in every arrangement the hogging at each support is held to (1 - r) of its greatest "
                   "elastic value; the span moments follow from statics, so equilibrium holds (37.1.1(a))", "r", "", frac * 100.0, "%", 1)
        for j in sorted({j for j, _ in stepped}):
            sheet.step(f"{REF}, Cl. 37.1.1(d)", f"Support {j + 1}: no arrangement of top bars meets x_u/d + dM/100 <= 0.6 with the redistribution "
                       "entered, so less is applied there", "r", "", fr[j] * 100.0, "%", 1)
        m_member = max([*hog_e, *m_span_e])
        for j in range(1, n):
            sheet.step(f"{REF}, Cl. 37.1.1", f"Support {j + 1}: greatest elastic hogging, and after redistribution", "M_e, (1 - r) M_e", "",
                       f"{_n(hog_e[j])}, {_n(caps[j])}", "kN m")
            sheet.check(f"redistribution_{j + 1}", f"{REF}, Cl. 37.1.1(c)", f"Support {j + 1}: reduction not more than 30 percent of the largest "
                        "elastic moment in the member", "dM", hog_e[j] - caps[j], "<=", "0.3 M_max", 0.3 * m_member, "kN m")
        sheet.step(f"{REF}, Cl. 37.1.1(b)", "Design envelope: the larger of the redistributed envelope and 70 percent of the elastic one, so that the "
                   "resistance provided is nowhere below 70 percent of the elastic moment", "M_d = max(M_r, 0.7 M_e)", "", "", "")
        sheet.step("Design moments", "Greatest sagging in each span (design envelope), and in the elastic envelope", "M_span", "",
                   "; ".join(f"{_n(m)} ({_n(e)})" for m, e in zip(m_span, m_span_e, strict=True)), "kN m")
        if inp.support_moments_at == "faces":
            sheet.step(f"{REF}, Cl. 22.6.2", "Monolithic construction: the support sections are designed for the moment at the faces of the "
                       "supports, the greater of the two faces (design envelope; elastic envelope in brackets)", "M_face", "",
                       "; ".join(f"{_n(m_sup[j])} ({_n(m_sup_e[j])})" for j in tops), "kN m")
        else:
            sheet.step("Design moments", "Hogging at the supports with top bars (design), at their centre lines", "M_sup", "",
                       ", ".join(f"{j + 1}: {_n(m_sup[j])}" for j in tops), "kN m")
    for k, j in sorted(grown.items()):
        sheet.step(f"{REF}, Annex G-1.2", f"Span {k + 1}: its bottom bars are increased beyond what its own moment needs, to give support {j + 1} "
                   "the compression steel it needs", "A_st", "", secs[k].bottom.area, "mm2", 0)

    # ------------------------------------------------------------------ flexure
    sheet.section("4. Flexure at the sections of greatest sagging")
    for i, sec in enumerate(secs):
        _span_steps(sheet, views[i], sec, f"Span {i + 1}", fck, fy, bs[i], is456.max_steel(bs[i], Ds[i]), bw)
        _redistribution_d(sheet, f"span_{i + 1}", f"Span {i + 1}", sec.mu, m_span_e[i], sec.cap.mu / 1e6, sec.cap.xu, sec.d)
    sheet.section("5. Flexure at the supports (top in tension: the web as a rectangle)")
    for j in tops:
        sup = sups[j]
        assert sup is not None
        label = f"Support {j + 1}" + (f" ({cant_label[j]})" if j in cant else "")
        distinct = {id(x): (k, x) for k, x in sides[j].items()}
        if len(distinct) == 1:
            k = next(iter(sides[j]))
            _support_steps(sheet, sup, label, fck, fy, bs[k], is456.max_steel(bs[k], Ds[k]), bw)
            _redistribution_d(sheet, f"s{j + 1}", f"Support {j + 1}", sup.mu, m_sup_e[j], sup.cap.mu / 1e6, sup.cap.xu, sup.d)
            continue
        sheet.step("Practice", f"{label}: the spans beside it differ in section; the same top bars, spread across each web, are checked as "
                   "the section of each span with the support's design moment", "", "", "", "")
        for k, x in distinct.values():
            _support_steps(sheet, x, f"{label}, as span {k + 1} ({_n(bs[k], 0)} x {_n(Ds[k], 0)})", fck, fy, bs[k], is456.max_steel(bs[k], Ds[k]), bw)
            _redistribution_d(sheet, f"s{j + 1}_span_{k + 1}", f"Support {j + 1}, as span {k + 1}", x.mu, m_sup_e[j], x.cap.mu / 1e6, x.cap.xu, x.d)

    # ------------------------------------------------------------------ shear
    sheet.section("6. Shear (critical section at d from the face of the support)")
    asv = legs * bar_area(dst)
    tc_max = is456.tau_c_max(fck)
    stirrups: list[dict[str, Any]] = []
    for i, sec in enumerate(secs):
        lc = geo[i].lc
        pts = [p.distance_mm for p in inp.point_loads if p.span == i + 1]
        ends: dict[str, float] = {}
        worst = 0.0
        limits_all: dict[str, float] = {}
        b = bs[i]
        for left in (True, False):
            sup = sides[i].get(i) if left else sides[i + 1].get(i)  # the support as this span's section
            at = "left" if left else "right"
            d = sup.d if sup is not None else sec.d
            if sup is not None:  # top steel in tension: the bars that certainly reach d from the face
                grp = (split_for_curtailment(sup.top) or (sup.top, None))[0]
            else:  # end support: the bottom bars that certainly run into it
                grp = (split_for_curtailment(sec.bottom) or (sec.bottom, None))[0]
            near = any((a if left else lc - a) < d for a in pts)
            x = 0.0 if near else d
            v = beam.shear(i, x if left else lc - x)
            tau = v * 1e3 / (b * d)
            pt = 100.0 * grp.area / (b * d)
            tc = is456.tau_c(fck, pt)
            worst = max(worst, tau)
            sheet.step(f"{REF}, Cl. 22.6.2.1 and 40.1", f"Span {i + 1}, {at} end: shear at " + ("the face (a point load lies within d)" if near else "d from the face")
                       + ", nominal stress", f"tau_v = V/({bw} d)", f"{_n(v)} x 10^3 / ({_n(b, 0)} x {_n(d, 1)})", tau, "N/mm2", 3)
            sheet.step(f"{REF}, Table 19", f"Span {i + 1}, {at} end: tension steel ({grp.label()}) and tau_c", "p_t, tau_c", "",
                       f"{_n(pt, 3)} %, {_n(tc, 3)}", "N/mm2")
            limits = {"0.75 d, Cl. 26.5.1.5": 0.75 * d, "minimum shear steel, Cl. 26.5.1.6": is456.stirrup_spacing_minimum_steel(fyv, asv, b),
                      "300 mm, Cl. 26.5.1.5": 300.0}
            vus = v - tc * b * d / 1e3
            if vus > 0:
                limits["shear strength, Cl. 40.4(a)"] = is456.stirrup_spacing_for_shear(vus * 1e3, fyv, asv, d)
            gov = min(limits, key=lambda k: limits[k])
            ends[at] = practical_spacing(limits[gov])
            limits_all[at] = limits[gov]
            sheet.step("Selected", f"Span {i + 1}, {at} end: {legs}-legged T{dst} stirrups (governed by {gov})", "s_v", "", ends[at], "mm", 0)
            sheet.check(f"sv_{i + 1}_{at}", f"{REF}, Cl. 26.5.1.5 and 40.4", f"Span {i + 1}, {at} end: stirrup spacing", "s_v", ends[at], "<=",
                        "s_v,allow", limits[gov], "mm", 0, ratio=False)
            sheet.check(f"sv_min_{i + 1}_{at}", "Practice", f"Span {i + 1}, {at} end: stirrup spacing workable (75 mm or more)", "s_v", ends[at], ">=",
                        "s_v,min", 75.0, "mm", 0, ratio=False)
        sheet.check(f"tau_max_{i + 1}", f"{REF}, Table 20", f"Span {i + 1}: maximum shear stress", "tau_v", worst, "<=", "tau_c,max", tc_max, "N/mm2", 3)
        s_min = min(ends.values())
        stirrups.append({"dia": dst, "legs": legs, "left": ends["left"], "right": ends["right"], "spacing": s_min,
                         "allow": min(limits_all.values()), "label": f"T{dst} {legs}-legged @ {_n(s_min, 0)} c/c"})
    cant_stirrups: dict[int, dict[str, Any]] = {}
    for j, c in cant.items():
        sup = sups[j]
        assert sup is not None
        d, b = sup.d, bs[0 if j == 0 else n - 1]
        x = max(c.lc - d, 0.0)  # d from the face, measured from the tip
        v = c.shear(x)
        tau = v * 1e3 / (b * d)
        pt = 100.0 * sup.top.area / (b * d)
        tc = is456.tau_c(fck, pt)
        label = f"The {cant_label[j]}"
        sheet.step(f"{REF}, Cl. 22.6.2.1 and 40.1", f"{label}: shear at d from the face of support {j + 1}, nominal stress",
                   f"tau_v = V/({bw} d)", f"{_n(v)} x 10^3 / ({_n(b, 0)} x {_n(d, 1)})", tau, "N/mm2", 3)
        sheet.step(f"{REF}, Table 19", f"{label}: tension steel ({sup.top.label()}, all of it to the tip) and tau_c", "p_t, tau_c", "",
                   f"{_n(pt, 3)} %, {_n(tc, 3)}", "N/mm2")
        limits = {"0.75 d, Cl. 26.5.1.5": 0.75 * d, "minimum shear steel, Cl. 26.5.1.6": is456.stirrup_spacing_minimum_steel(fyv, asv, b),
                  "300 mm, Cl. 26.5.1.5": 300.0}
        vus = v - tc * b * d / 1e3
        if vus > 0:
            limits["shear strength, Cl. 40.4(a)"] = is456.stirrup_spacing_for_shear(vus * 1e3, fyv, asv, d)
        gov = min(limits, key=lambda k: limits[k])
        sv = practical_spacing(limits[gov])
        key = "cl" if j == 0 else "cr"
        sheet.step("Selected", f"{label}: {legs}-legged T{dst} stirrups (governed by {gov})", "s_v", "", sv, "mm", 0)
        sheet.check(f"tau_max_{key}", f"{REF}, Table 20", f"{label}: maximum shear stress", "tau_v", tau, "<=", "tau_c,max", tc_max, "N/mm2", 3)
        sheet.check(f"sv_{key}", f"{REF}, Cl. 26.5.1.5 and 40.4", f"{label}: stirrup spacing", "s_v", sv, "<=", "s_v,allow", limits[gov], "mm", 0,
                    ratio=False)
        sheet.check(f"sv_min_{key}", "Practice", f"{label}: stirrup spacing workable (75 mm or more)", "s_v", sv, ">=", "s_v,min", 75.0, "mm", 0,
                    ratio=False)
        positions = [FIRST_STIRRUP + k * sv for k in range(int(math.floor(max(c.lc - FIRST_STIRRUP - cover, 0.0) / sv + 1e-9)) + 1)]
        cant_stirrups[j] = {"spacing": sv, "allow": limits[gov], "v": v, "tau": tau, "tc": tc, "positions": positions}

    # ------------------------------------------------------------------ deflection
    calc = inp.serviceability == "calculated"
    sheet.section("7. Deflection and crack width by calculation (Annex C, Annex F)" if calc else "7. Deflection control (span to effective depth)")
    basic = is456.BASIC_SPAN_DEPTH["continuous"]
    defl: list[dict[str, float]] = []
    for i, sec in enumerate(secs):
        b = bs[i]
        span_factor = 10000.0 / sec.l_eff if sec.l_eff > 10000.0 else 1.0
        fs = is456.service_steel_stress(fy, max(sec.fl.ast_req, 1e-9), sec.bottom.area)
        b_d = sec.flange.bf if sec.flange else b
        pt = 100.0 * sec.bottom.area / (b_d * sec.d)
        kt = is456.tension_modification_factor(fs, pt)
        kc = is456.compression_modification_factor(100.0 * sec.top.area / (b_d * sec.d)) if sec.fl.doubly else 1.0
        kf = is456.flanged_reduction_factor(b / sec.flange.bf) if sec.flange else 1.0
        allow = basic * span_factor * kt * kc * kf
        sub = f"{_n(basic, 0)}" + (f" x {_n(span_factor, 3)}" if span_factor != 1 else "") + f" x {_n(kt, 3)} x {_n(kc, 3)}" + (
            f" x {_n(kf, 3)}" if sec.flange else "")
        sheet.step(f"{REF}, Cl. 23.2.1, Fig. 4" + (", 5" if sec.fl.doubly else "") + (", Fig. 6" if sec.flange else ""),
                   f"Span {i + 1}: allowable ratio, continuous (f_s = {_n(fs, 1)} N/mm2, p_t = {_n(pt, 3)} % on {'b_f' if sec.flange else bw} d)",
                   "26 k_t k_c" + (" k_f" if sec.flange else ""), sub, allow, "", 2)
        if calc:
            sheet.step(f"{REF}, Cl. 23.2.1", f"Span {i + 1}: span to effective depth ratio, for comparison only: Cl. 23.2 is checked by calculation "
                       "here, in place of the deemed-to-satisfy rule", "l/d (allowable)", f"{_n(sec.l_eff / sec.d)} ({_n(allow)})", sec.l_eff / sec.d, "", 2)
        else:
            sheet.check(f"deflection_{i + 1}", f"{REF}, Cl. 23.2.1", f"Span {i + 1}: span to effective depth ratio", "l/d", sec.l_eff / sec.d, "<=",
                        "allowable", allow, "", 2)
        defl.append({"ratio": sec.l_eff / sec.d, "allow": allow, "kt": kt, "kc": kc, "kf": kf, "fs": fs, "pt": pt})
    cant_defl: dict[int, dict[str, float]] = {}
    for j, c in cant.items():
        sup = sups[j]
        assert sup is not None
        b = bs[0 if j == 0 else n - 1]
        fs = is456.service_steel_stress(fy, max(sup.fl.ast_req, 1e-9), sup.top.area)
        pt = 100.0 * sup.top.area / (b * sup.d)
        kt = is456.tension_modification_factor(fs, pt)
        kc = is456.compression_modification_factor(100.0 * sup.compression.area / (b * sup.d)) if sup.fl.doubly else 1.0
        allow = is456.BASIC_SPAN_DEPTH["cantilever"] * kt * kc
        sheet.step(f"{REF}, Cl. 23.2.1, Fig. 4" + (", 5" if sup.fl.doubly else ""), f"The {cant_label[j]}: allowable ratio, cantilever "
                   f"(f_s = {_n(fs, 1)} N/mm2, p_t = {_n(pt, 3)} % on {bw} d; the flange in tension adds nothing)", "7 k_t k_c",
                   f"7 x {_n(kt, 3)} x {_n(kc, 3)}", allow, "", 2)
        if calc:
            sheet.step(f"{REF}, Cl. 23.2.1", f"The {cant_label[j]}: length to the centre of the support over effective depth, for comparison only",
                       "l/d (allowable)", f"{_n(c.length / sup.d)} ({_n(allow)})", c.length / sup.d, "", 2)
        else:
            sheet.check(f"deflection_{'cl' if j == 0 else 'cr'}", f"{REF}, Cl. 23.2.1", f"The {cant_label[j]}: length to the centre of the support "
                        "over effective depth", "l/d", c.length / sup.d, "<=", "allowable", allow, "", 2)
        cant_defl[j] = {"ratio": c.length / sup.d, "allow": allow, "kt": kt, "kc": kc, "fs": fs, "pt": pt}
    service: dict[str, Any] | None = None
    if calc:
        from app.modules.structural.domain import continuous_serviceability as serviceability

        unit = inp.model_copy(update={"load_factor": 1.0})  # the service loads: Table 18, factor 1.0
        dead_s, imposed_s = factored_loads(unit, geo, w_selfs)
        service = serviceability.calculated(sheet, inp, n=n, geo=geo, bs=bs, Ds=Ds, secs=secs, sides=sides, tops=tops, dead=dead_s,
                                            imposed=imposed_s, cant=cantilevers(unit, n, w_selfs), inertia=inertia, cover=cover,
                                            cant_label=cant_label)

    # ------------------------------------------------------------------ detailing checks
    sheet.section("8. Detailing")
    groups = [(f"span {i + 1} bottom", s.bottom, s.clear) for i, s in enumerate(secs)] + [
        (f"top over support {j + 1}", s.top, s.clear) for j, s in enumerate(sups) if s is not None]
    s_max = is456.max_clear_bar_spacing(fy)
    for name, grp, clear in groups:
        key = name.replace(" ", "_")
        sheet.check(f"spacing_min_{key}", f"{REF}, Cl. 26.3.2(a)", f"Minimum clear distance, {name} bars", "s", clear, ">=", "s_min",
                    is456.min_clear_bar_spacing_horizontal(grp.dia, inp.max_aggregate_mm), "mm", 0, ratio=False)
        sheet.check(f"spacing_max_{key}", f"{REF}, Cl. 26.3.3(a), Table 15", f"Maximum clear distance, {name} bars", "s", clear, "<=", "s_max",
                    s_max, "mm", 0)
    big = max(g.dia for _, g, _ in groups)
    sheet.check("cover_bar", f"{REF}, Cl. 26.4.1", "Cover to main bars not less than the bar diameter", "c + d_st", cover + dst, ">=", "d_b",
                float(big), "mm", 0, ratio=False)
    def lateral_limit(k: int) -> float:
        bc = secs[k].flange.bf if secs[k].flange else bs[k]
        return min(60.0 * bc, 250.0 * bc * bc / secs[k].d)

    if uniform:
        i_long = max(range(n), key=lambda k: geo[k].lc)
        where = f"the longest span ({i_long + 1})"
    else:  # each span has its own section: the most slender governs
        i_long = max(range(n), key=lambda k: geo[k].lc / lateral_limit(k))
        where = f"the most slender span ({i_long + 1}, {_n(bs[i_long], 0)} x {_n(Ds[i_long], 0)})"
    sheet.check("lateral", f"{REF}, Cl. 23.3(a)", f"Lateral stability, {where}: clear span not above 60 b or 250 b^2/d"
                + (" (b: the flange)" if flanged else ""), "l", geo[i_long].lc, "<=", "limit", lateral_limit(i_long), "mm", 0)

    # extents of the top bars: beyond the point of inflection by the greatest of d, 12 phi and l_c/16, at least L_d (Cl. 26.2.3.4)
    ext: list[dict[str, float]] = [{} for _ in range(n + 1)]
    for j in tops:
        sup = sups[j]
        assert sup is not None
        ld = is456.development_length(sup.top.dia, fck, fy)
        if j in cant:
            c = cant[j]
            ext[j]["left" if j == 0 else "right"] = c.lc - cover  # to the tip less cover, bent down there
            avail = cant_available(j, sup.top.dia)
            sheet.step(f"{REF}, Cl. 26.2.1, 26.2.2.1(b)", f"The {cant_label[j]}: every top bar runs to the tip and is bent down there; length to "
                       "develop it beyond the face: straight to the start of the bend, plus 8 phi", "l_c - c - (r + phi) + 8 phi", "", avail, "mm", 0)
            if not sheet.check(f"anchorage_{'cl' if j == 0 else 'cr'}", f"{REF}, Cl. 26.2.1", f"The {cant_label[j]}: top bars ({sup.top.label()}) "
                               "developed between the face and the tip", "L_d", ld, "<=", "available", avail, "mm", 0):
                sheet.flag("error", f"The {cant_label[j]} is too short to develop its top bars: use smaller bars.", f"{REF}, Cl. 26.2.1")
        for side, i, at_left in [t for t in (("left", j - 1, False), ("right", j, True)) if 0 <= t[1] < n]:
            lc = geo[i].lc
            x0 = beam.hog_extent(i, at_left)
            a = min(max(x0 + max(sides[j][i].d, 12.0 * sup.top.dia, lc / 16.0), ld), lc)
            ext[j][side], ext[j][f"x0_{side}"] = a, x0
            sheet.step(f"{REF}, Cl. 26.2.3.4", f"Top bars over support {j + 1} into span {i + 1}: beyond the point of inflection by the greatest "
                       "of d, 12 phi and l_c/16; not less than L_d from the face", "a = max(x_0 + max(d, 12 phi, l_c/16), L_d)",
                       f"x_0 = {_n(x0, 0)}, L_d = {_n(ld, 0)}", a, "mm", 0)

    # side face bars (Cl. 26.5.1.3) for each section deeper than 750 mm, from the heaviest bars of the spans of that section and of the
    # supports beside them
    side_faces: list[dict[str, Any] | None] = [None] * n
    from app.modules.structural.domain.beam_detailing import side_face_bars
    for key in dict.fromkeys(zip(bs, Ds, strict=True)):
        if key[1] <= 750.0:
            continue
        ks = [k for k in range(n) if (bs[k], Ds[k]) == key]
        near = [x for j in sorted({j for k in ks for j in (k, k + 1)}) for x in [sides[j].get(k) for k in ks] if x is not None]
        found = side_face_bars(views[ks[0]], cover, max((secs[k].bottom for k in ks), key=lambda g: g.area),  # type: ignore[arg-type]
                               max((x.top for x in near), key=lambda g: g.area) if near else secs[ks[0]].top, torsion=False)
        for k in ks:
            side_faces[k] = found
        if found:
            sheet.step(f"{REF}, Cl. 26.5.1.3", "Side face reinforcement: 0.1 % of the web area, half on each face"
                       + ("" if uniform else f" (span{'s' if len(ks) > 1 else ''} {', '.join(str(k + 1) for k in ks)})"), "A_s = 0.001 b D", "",
                       0.001 * key[0] * key[1], "mm2", 0)
    side = next((x for x in side_faces if x), None)

    reinforcement: dict[str, Any] = {
        "method": inp.analysis, "spans": n, "cover": cover,
        "span": [{"bottom": _grp(s.bottom), "top": _grp(s.top), "gap": s.gap, "doubly": s.fl.doubly, "lc": geo[i].lc, "l": geo[i].l_eff,
                  "d": s.d, "ybar": s.ybar, "b": bs[i], "D": Ds[i], "side_face": side_faces[i]} for i, s in enumerate(secs)],
        "support": [({"top": _grp(s.top), "gap": s.gap, "doubly": s.fl.doubly, "d": s.d, "into_left": ext[j].get("left", 0.0),
                      "into_right": ext[j].get("right", 0.0), "governs": next(k for k, x in sides[j].items() if x is s),
                      "d_left": sides[j][j - 1].d if j - 1 in sides[j] else None, "d_right": sides[j][j].d if j in sides[j] else None}
                     if s is not None else None) for j, s in enumerate(sups)],
        "cantilever": {("left" if j == 0 else "right"): {"lc": c.lc, "length": c.length, "spacing": cant_stirrups[j]["spacing"],
                                                         "positions": cant_stirrups[j]["positions"]} for j, c in cant.items()},
        "stirrups": stirrups,
        "side_face": side,
        "section": {"kind": inp.section, "bw": inp.width_mm, "D": inp.depth_mm} | (
            {"df": inp.flange_thickness_mm, "bf": round(min(s.flange.bf for s in secs if s.flange), 1), "b_actual": inp.flange_width_mm}
            if flanged else {}),
    }
    lay = detailing.layout(inp, reinforcement)
    reinforcement["layout"] = lay
    for i, s_ in enumerate(lay):
        if s_["kind"] == "run_on":
            sheet.step(f"{REF}, Cl. 26.2.3.4", f"Span {i + 1}: no room for a lapped hanger, so the top bars over the interior support run on to the "
                       "end support", "", "", "", "")

    cut_plan = plan(sheet, inp, cover, beam, geo, secs, sups, lay, stirrups, tops, set(cant), views, sides)
    reinforcement["curtailment"] = cut_plan["record"]
    meets = [i for i, s_ in enumerate(lay) if s_["kind"] == "meet"]
    if meets:
        sheet.section("11. Top bars lapped within a span")
    for i in meets:
        s_, left, right = lay[i], sups[i], sups[i + 1]
        assert left is not None and right is not None
        bottom = cut_plan["record"]["bottom"][i]
        reach = BarGroup(bottom["continuing"]["dia"], tuple(bottom["continuing"]["layers"])) if bottom else secs[i].bottom
        sheet.step(f"{REF}, Cl. 26.2.5.1(c)", f"Span {i + 1}: the top bars from both supports meet; each runs past mid-span and they lap in tension "
                   f"by at least {_n(s_['lap'], 0)} mm", "a_left, a_right", "", f"{_n(s_['a_left'], 0)}, {_n(s_['a_right'], 0)}", "mm")
        x_w, m_w, r_w = meet_resistance(views[i], cover, beam, i, geo[i].lc, sides[i][i], sides[i + 1][i], s_["a_left"], s_["a_right"], reach)
        sheet.check(f"lap_hogging_{i + 1}", f"{REF}, Cl. 26.2.1, 26.2.5.1(c)", f"Span {i + 1}: hogging within the resistance of the top bars "
                    f"developed at each section (each set in proportion to its embedment, up to L_d; worst at {_n(x_w, 0)} from the left face)",
                    "M_u", m_w, "<=", "M_u,R", r_w, "kN m")
    bbs = detailing.bar_schedule(inp, reinforcement, sheet)
    quantities = detailing.quantities(inp, bbs)
    drawing = detailing.drawing(inp, reinforcement, bbs)
    charts = _charts(inp, beam, geo, cant, tables)
    # uplift: a support whose reaction turns downward in some arrangement must be held down (the analysis assumes it is)
    lifts = set()
    for _, loads, e in cases:
        ms = analysis.support_moments_loads(spans_m, loads, e, inertia)
        for j in range(n + 1):
            r = (analysis.shear_in(ms[j], ms[j + 1], loads[j], spans_m[j], 0.0) if j < n else 0.0) - (
                analysis.shear_in(ms[j - 1], ms[j], loads[j - 1], spans_m[j - 1], spans_m[j - 1]) if j > 0 else 0.0)
            if j in cant:
                r += cant[j].shear(cant[j].length)
            if r < -1e-6:
                lifts.add(j)
    for j in sorted(lifts):
        sheet.flag("warning", f"Support {j + 1} is pulled upward in some arrangement of the imposed load: the beam must be held down there "
                              "(the analysis assumes it is).", f"{REF}, Cl. 22.4.1")

    if frac > 0:
        applied = ", ".join(f"{100 * fr[j]:.0f}" for j in range(1, n))
        sheet.flag("info", f"Support moments redistributed (Cl. 37.1.1) by {applied} percent at supports 2 to {n}"
                           + (f" ({inp.redistribution_pct:.0f} entered; less where Cl. 37.1.1(d) allows no more)" if stepped else "")
                           + "; the span moments rise to keep equilibrium, and nowhere is the resistance below 70 percent of the elastic moment.",
                   f"{REF}, Cl. 37.1.1")
    if tables:
        sheet.flag("info", "The coefficients of Table 12 do not allow redistribution of moments (Cl. 22.5.1).", f"{REF}, Cl. 22.5.1")
    elif inp.support_moments_at == "faces":
        sheet.flag("info", "Support sections are designed for the moments at the faces of the supports (Cl. 22.6.2): the beam must be cast "
                           "monolithically with its supports.", f"{REF}, Cl. 22.6.2")
    else:
        sheet.flag("info", "Support moments are taken at the centre line of each support, on the safe side; the face moments of Cl. 22.6.2 "
                           "would be smaller where the beam is monolithic with its supports.", f"{REF}, Cl. 22.6.2")
    if flanged:
        sheet.flag("info", "Where the slab spans parallel to this beam, provide transverse bars over the beam, at least 60 percent of the "
                           "slab's mid-span steel, so that the slab acts as the flange.", f"{REF}, Cl. 23.1.1(b)")
    if any(s.fl.doubly for s in inner_sups):
        sheet.flag("info", "A support section uses the bottom bars as compression steel; they are continued past the face of the support by "
                           "the development length in compression.", f"{REF}, Cl. 26.2.1")

    checks = sheet.checks()
    utils = [c.util for c in checks if c.util is not None]
    ok = sheet.all_ok() and not any(f.level == "error" for f in sheet.flags)
    j_max = max(tops, key=lambda j: m_sup[j])
    i_max = max(range(n), key=lambda i: m_span[i])
    key_results = [
        {"label": f"Greatest span moment (span {i_max + 1})", "sym": "M_span", "value": round(m_span[i_max], 2), "unit": "kN m", "dp": 2},
        {"label": f"Greatest support moment (support {j_max + 1})", "sym": "M_sup", "value": round(m_sup[j_max], 2), "unit": "kN m", "dp": 2},
        *([] if tables else [{"label": "Redistribution, least at a support" if stepped else "Redistribution", "sym": "r",
                              "value": round(100.0 * min(fr[1:n]), 1), "unit": "%", "dp": 1}]),
        *({"label": f"Span {i + 1} bottom", "sym": "", "value": s.bottom.label(), "unit": "", "dp": 0} for i, s in enumerate(secs)),
        *({"label": f"Top over support {j + 1}", "sym": "", "value": s.top.label(), "unit": "", "dp": 0} for j, s in enumerate(sups) if s),
        {"label": "Steel", "sym": "", "value": quantities["steel_kg"], "unit": "kg", "dp": 1},
    ]
    if service is not None:
        key_results[-1:-1] = [
            {"label": "Greatest final deflection", "sym": "a", "value": round(service["a_total_max"], 2), "unit": "mm", "dp": 2},
            {"label": "Greatest crack width", "sym": "W_cr", "value": round(service["w_max"], 3), "unit": "mm", "dp": 3}]
    data: dict[str, Any] = {
        "method": inp.analysis, "cover": cover, "w_self": round(w_self, 4), "d_max": round(d_max, 2), "redistribution": frac,
        "redistribution_applied": [round(x, 6) for x in fr],
        "l_eff": [round(g.l_eff, 2) for g in geo], "rules": [g.rule for g in geo],
        "m_span": [round(m, 4) for m in m_span], "m_span_elastic": [round(m, 4) for m in m_span_e],
        "support_moments_at": inp.support_moments_at,
        "m_sup": [round(m, 4) for m in m_sup], "m_sup_elastic": [round(m, 4) for m in m_sup_e],
        "m_sup_node": [round(m, 4) for m in m_node], "m_sup_elastic_node": [round(m, 4) for m in hog_e],
        "v_end": [round(shear_at_end(0, True), 4), round(shear_at_end(n - 1, False), 4)],
        "cantilever": {("left" if j == 0 else "right"): {"lc": c.lc, "length": c.length, "wd": round(c.wd, 4), "wl": round(c.wl, 4),
                                                         "tip": round(c.tip, 4), "m_node": round(c.moment(c.length), 4),
                                                         "m_face": round(c.moment(c.lc), 4), "available": round(cant_available(j, sups[j].top.dia), 2),
                                                         "defl": {k: round(v, 5) for k, v in cant_defl[j].items()},
                                                         "shear": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in cant_stirrups[j].items()
                                                                   if k != "positions"}}
                       for j, c in cant.items() if sups[j] is not None},
        "ext": [{k: round(v, 1) for k, v in e.items()} for e in ext],
        "defl": [{k: round(v, 5) for k, v in x.items()} for x in defl],
        "span": [{"d": round(s.d, 2), "d_c": round(s.d_c, 2), "ast_req": round(s.fl.ast_req, 2), "asc_req": round(s.fl.asc_req, 2),
                  "ast_prov": round(s.bottom.area, 2), "asc_prov": round(s.top.area, 2), "capacity": round(s.cap.mu / 1e6, 4),
                  "xu": round(s.cap.xu, 3), "xu_max": round(s.fl.xu_max, 3), "doubly": s.fl.doubly,
                  "bf": round(s.flange.bf, 2) if s.flange else None} for s in secs],
        "support": [({"d": round(s.d, 2), "d_c": round(s.d_c, 2), "ast_req": round(s.fl.ast_req, 2), "asc_req": round(s.fl.asc_req, 2),
                      "ast_prov": round(s.top.area, 2), "asc_prov": round(s.compression.area, 2), "capacity": round(s.cap.mu / 1e6, 4),
                      "xu": round(s.cap.xu, 3), "xu_max": round(s.fl.xu_max, 3), "doubly": s.fl.doubly,
                      "sides": [{"span": k + 1, "d": round(x.d, 2), "clear": round(x.clear, 2), "ast_req": round(x.fl.ast_req, 2),
                                 "asc_req": round(x.fl.asc_req, 2), "capacity": round(x.cap.mu / 1e6, 4), "xu": round(x.cap.xu, 3)}
                                for k, x in sides[j].items()]}
                     if s is not None else None) for j, s in enumerate(sups)],
        "sections": [{"b": bs[i], "D": Ds[i], "w_self": round(w_selfs[i], 4), "d_max": round(d_maxs[i], 2),
                      "i_rel": round(inertia[i] / inertia[0], 6) if inertia else 1.0} for i in range(n)],
        "stirrups": [{"left": s["left"], "right": s["right"]} for s in stirrups],
        "curtailment": cut_plan["summary"],
        "serviceability": service,
    }
    if tables:
        data["tables"] = {"wd": round(dead[0].udl, 4), "wl": round(imposed[0].udl, 4), "m_span": [round(m, 4) for m in t_span],
                          "m_sup": [round(m, 4) for m in t_sup], "v_face": [[round(a, 4), round(b, 4)] for a, b in t_v],
                          "k_sag": [round(k, 6) for k in fit["k_sag"]], "k_hog": [[round(a, 6), round(b, 6)] for a, b in fit["k_hog"]],
                          "dv": [[round(a, 4), round(b, 4)] for a, b in fit["dv"]]}
    return {
        "element_type": ELEMENT_TYPE, "engine_version": ENGINE_VERSION, "code_basis": list(CODE_BASIS),
        "status": "ok" if ok else "not_ok", "stop_message": None,
        "checks_passed": sum(1 for c in checks if c.ok), "checks_total": len(checks),
        "max_utilisation": max(utils) if utils else None,
        "key_results": key_results, "data": data, "reinforcement": reinforcement, "sheet": sheet.to_dict(),
        "bbs": bbs, "quantities": quantities, "drawing": drawing, "charts": charts,
    }


def _table_steps(sheet: CalcSheet, n: int, geo: list[SpanGeom], wd: float, wl: float, m_span: list[float], m_sup: list[float],
                 v: list[tuple[float, float]], fit: dict[str, list[Any]]) -> None:
    """Section 3 of the coefficient method: the moments and shears of Tables 12 and 13, and the envelope fitted to them."""
    l1, l2 = geo[0].l_eff / 1000.0, geo[1].l_eff / 1000.0
    sheet.section("3. Moments and shears (Tables 12 and 13)")
    sheet.step(f"{REF}, Table 12", f"Near the middle of the end spans (1 and {n})", "M_1 = (w_d/12 + w_l/10) l_1^2",
               f"({_n(wd, 3)}/12 + {_n(wl, 3)}/10) x {_n(l1, 3)}^2", m_span[0], "kN m")
    sheet.step(f"{REF}, Table 12", f"At the supports next to the end supports (2 and {n}), hogging: the average over the two spans",
               "M_B = (w_d/10 + w_l/9)(l_1^2 + l_2^2)/2", f"({_n(wd, 3)}/10 + {_n(wl, 3)}/9) x ({_n(l1, 3)}^2 + {_n(l2, 3)}^2)/2", m_sup[1], "kN m")
    sheet.step(f"{REF}, Table 12", "At the middle of the interior spans" + (f" (2 to {n - 1})" if n > 4 else " (2 and 3)" if n == 4 else " (2)"),
               "M_2 = (w_d/16 + w_l/12) l_2^2",
               f"({_n(wd, 3)}/16 + {_n(wl, 3)}/12) x {_n(l2, 3)}^2", m_span[1], "kN m")
    if n >= 4:
        sheet.step(f"{REF}, Table 12", f"At the other interior supports (3 to {n - 1}), hogging" if n > 4 else "At the middle support (3), hogging",
                   "M_C = (w_d/12 + w_l/9) l_2^2", f"({_n(wd, 3)}/12 + {_n(wl, 3)}/9) x {_n(l2, 3)}^2", m_sup[2], "kN m")
    sheet.step(f"{REF}, Table 13", "At the end supports", "V_A = (0.40 w_d + 0.45 w_l) l_1", "", v[0][0], "kN")
    sheet.step(f"{REF}, Table 13", "At the supports next to the end supports, outer side", "V_B1 = (0.60 w_d + 0.60 w_l) l_1", "", v[0][1], "kN")
    sheet.step(f"{REF}, Table 13", "At the supports next to the end supports, inner side", "V_B2 = (0.55 w_d + 0.60 w_l) l_2", "", v[1][0], "kN")
    if n >= 4:
        sheet.step(f"{REF}, Table 13", "At the other interior supports", "V_C = (0.50 w_d + 0.60 w_l) l_2", "", v[1][1], "kN")
    half = (n + 1) // 2  # the beam is symmetrical
    which = f"spans 1 to {half}, the others by symmetry" if half > 1 else "span 1"
    sheet.step(f"{REF}, Cl. 22.4.1", "Moments along the spans, for the extents and curtailment of the bars and their anchorage: the elastic envelope "
               "of dead load on every span with the imposed load on all spans, on alternate spans and on each pair of adjacent spans (three-moment "
               "equation), the sagging scaled by k_s and the hogging of each half by k_h so that the peaks are those of Table 12 "
               f"({which})", "k_s; k_h,left, k_h,right", "",
               "; ".join(f"{_n(fit['k_sag'][i], 3)}; {_n(fit['k_hog'][i][0], 3)}, {_n(fit['k_hog'][i][1], 3)}" for i in range(half)), "")
    sheet.step(f"{REF}, Table 13, Cl. 22.6.2.1", "Shear along the spans, for the critical sections and the stirrups: the elastic envelope moved in "
               f"each half by dV so that at the face it is that of Table 13 ({which})", "dV_left, dV_right", "",
               "; ".join(f"{_n(fit['dv'][i][0])}, {_n(fit['dv'][i][1])}" for i in range(half)), "kN")


def meet_resistance(inp: ContinuousBeamInput, cover: float, beam: Beam, i: int, lc: float, left: SupportSection, right: SupportSection,
                    a_left: float, a_right: float, comp: BarGroup) -> tuple[float, float, float]:
    """Where the top bars of a span's two supports lap with each other: the section where the hogging comes closest to the resistance of
    the bars developed there. Each set counts in proportion to its embedment beyond the section, up to L_d (Cl. 26.2.1), at its own depth;
    the bottom bars that run the length of the span (``comp``) act as compression steel. Returns (x from the left face, hogging,
    resistance), kN m."""
    b, fck, fy, dst = inp.width_mm, float(inp.fck), float(inp.fy), inp.stirrup_dia_mm
    ld_l, ld_r = is456.development_length(left.top.dia, fck, fy), is456.development_length(right.top.dia, fck, fy)
    worst = (lc / 2.0, 0.0, math.inf)
    for x, m in beam.scan(i, lambda x: beam.hog(i, x), 0.0, lc):
        a_l = left.top.area * min(1.0, max(a_left - x, 0.0) / ld_l)
        a_r = right.top.area * min(1.0, max(x - (lc - a_right), 0.0) / ld_r)
        a_eff = a_l + a_r
        if m <= 1e-9:
            continue
        r = 0.0
        if a_eff > 0:
            d = (a_l * left.d + a_r * right.d) / a_eff  # the centroid of the developed bars
            r = is456.moment_capacity(fck, fy, b, d, a_eff, comp.area, cover + dst + comp.dia / 2.0).mu / 1e6
        if worst[2] == math.inf or m * worst[2] > worst[1] * r:
            worst = (x, m, r)
    return worst if worst[2] != math.inf else (lc / 2.0, 0.0, 0.0)


def _redistribution_d(sheet: CalcSheet, key: str, label: str, md: float, me: float, mr: float, xu: float, d: float) -> None:
    """Cl. 37.1.1(d) where the resistance provided is below the elastic moment and the moment was reduced."""
    red = max(0.0, 1.0 - md / me) if me > 0 else 0.0
    if red <= 0 or mr >= me:
        return
    sheet.check(f"xu_redistribution_{key}", f"{REF}, Cl. 37.1.1(d)", f"{label}: resistance below the elastic moment ({_n(mr)} < {_n(me)} kN m), "
                f"moment reduced by {_n(100 * red, 1)} percent", "x_u/d + dM/100", xu / d + red, "<=", "0.6", 0.6, "", 3)


# ----------------------------------------------------------------------------- curtailment, stirrups, anchorage


def plan(sheet: CalcSheet, inp: ContinuousBeamInput, cover: float, beam: Beam, geo: list[SpanGeom], secs: list[SpanSection],
         sups: list[SupportSection | None], lay: list[dict[str, Any]], stirrups: list[dict[str, Any]], tops: list[int] | None = None,
         cant: set[int] | None = None, views: list[ContinuousBeamInput] | None = None,
         sides: list[dict[int, SupportSection]] | None = None) -> dict[str, Any]:
    """Stirrup bands, cut-offs of the top and bottom bars, and the anchorage of the bottom bars, from the design envelope. ``tops``: the
    supports with top bars; ``cant``: those a cantilever springs from (for the bottom bars, interior supports). ``views``: each span's
    section (the beam's when omitted); ``sides``: each support as the section of each span beside it (``sups`` when omitted)."""
    n, dst = len(geo), inp.stirrup_dia_mm
    fck, fy, fyv = float(inp.fck), float(inp.fy), is456.shear_fy(inp.fy_stirrup)
    asv = inp.stirrup_legs * bar_area(dst)
    tops = list(range(1, n)) if tops is None else tops
    cant = cant or set()
    views = views or [inp] * n
    bs, Ds = [v.width_mm for v in views], [v.depth_mm for v in views]
    if sides is None:
        sides = [{k: s for k in (j - 1, j) if 0 <= k < n} if s is not None else {} for j, s in enumerate(sups)]

    def sup_as(j: int, i: int) -> SupportSection | None:
        """Support j as the section of span i."""
        return sides[j].get(i)

    def tc_of(area: float, d: float, b: float) -> float:
        return is456.tau_c(fck, 100.0 * area / (b * d))

    def certain(g: BarGroup) -> BarGroup:  # the bars that reach the supports whatever the curtailment
        return (split_for_curtailment(g) or (g, None))[0]

    # ---------------------------------------------------------------- stirrup bands from the shear envelope
    sheet.section("9. Stirrup bands and curtailment")
    zones: list[dict[str, Any]] = []
    for i, sec in enumerate(secs):
        lc, b = geo[i].lc, bs[i]
        adj = [s for s in (sup_as(i, i), sup_as(i + 1, i)) if s is not None]
        d_min = min(sec.d, *(s.d for s in adj))
        a_min = min(certain(sec.bottom).area, *(certain(s.top).area for s in adj))
        tc = tc_of(a_min, d_min, b)
        s_mid = practical_spacing(min(is456.stirrup_spacing_minimum_steel(fyv, asv, b), 0.75 * d_min, 300.0))
        pts = [p.distance_mm for p in inp.point_loads if p.span == i + 1]
        x_lo = 0.0 if any(a < d_min for a in pts) else d_min  # the critical sections (Cl. 22.6.2.1)
        x_hi = lc if any(lc - a < d_min for a in pts) else lc - d_min

        def s_req(x: float, i: int = i, tc: float = tc, d_min: float = d_min, x_lo: float = x_lo, x_hi: float = x_hi, b: float = b) -> float:
            vus = beam.shear(i, min(max(x, x_lo), x_hi)) - tc * b * d_min / 1e3
            return math.inf if vus <= 0 else 0.87 * fyv * asv * d_min / (vus * 1e3)

        prof = beam.scan(i, s_req, 0.0, lc)
        bands: list[tuple[float, float, float]] = []
        run: list[tuple[float, float]] = []
        for x, s in [*prof, (lc + 1.0, math.inf)]:
            if s < s_mid:
                run.append((x, s))
            elif run:
                x0, x1 = run[0][0], run[-1][0]
                sp = practical_spacing(min(s for _, s in run))
                if x0 <= 1e-6:
                    sp, x0 = min(sp, stirrups[i]["left"]), 0.0
                if x1 >= lc - 1e-6:
                    sp, x1 = min(sp, stirrups[i]["right"]), lc
                bands.append((round(x0, 1), round(x1, 1), sp))
                run = []
        zones.append({"s_mid": s_mid, "shear_bands": bands, "tc": tc, "d": d_min})
        if bands:
            sheet.step(f"{REF}, Cl. 40.4, 26.5.1.6", f"Span {i + 1}: closer stirrups where the shear exceeds the resistance at {s_mid:.0f} c/c "
                       f"(minimum shear steel; tau_c = {tc:.3f} with the least tension steel and d along the span)", "from - to @ s", "",
                       "; ".join(f"{x0:.0f} - {x1:.0f} @ {s:.0f}" for x0, x1, s in bands), "mm")
        else:
            sheet.step(f"{REF}, Cl. 40.4, 26.5.1.6", f"Span {i + 1}: minimum shear steel suffices throughout", "s_v", "", s_mid, "mm", 0)

    def spacing_at(i: int, x: float) -> float:
        z = zones[i]
        return min([s for x0, x1, s in z["shear_bands"] + z.get("cut_bands", []) if x0 - 1e-6 <= x <= x1 + 1e-6], default=z["s_mid"])

    hoop_kg = [(2.0 * ((bi - 2.0 * cover) + (Di - 2.0 * cover)) + 2.0 * max(10.0 * dst, 75.0) - 12.0 * dst) / 1000.0 * bar_unit_weight(dst)
               * (2 if inp.stirrup_legs == 4 else 1) for bi, Di in zip(bs, Ds, strict=True)]  # each span's stirrups

    # ---------------------------------------------------------------- anchorage helpers (Cl. 26.2.3.3(c))
    def m1_of(i: int, d: float, area: float) -> float:
        sec = secs[i]
        bf = sec.flange.bf if sec.flange is not None else None
        return is456.moment_at_design_stress(fck, fy, bs[i], d, area, bf, sec.flange.df if bf else 0.0) / 1e6

    def end_shear(i: int, left: bool) -> float:
        return beam.shear(i, 0.0 if left else geo[i].lc)

    def end_sides(i: int) -> list[bool]:  # simple supports at the beam's ends (not those of cantilevers)
        return ([True] if i == 0 and 0 not in tops else []) + ([False] if i == n - 1 and n not in tops else [])

    def infl_sides(i: int) -> list[tuple[bool, float, float]]:
        lc, out = geo[i].lc, []
        for left in ([True] if i in tops else []) + ([False] if i + 1 in tops else []):
            x = beam.inflection(i, left)
            if x is not None:
                out.append((left, x, beam.shear(i, x if left else lc - x)))
        return out

    ws = support_widths(inp)

    def end_width(left: bool) -> float:
        return ws[0] if left else ws[n]

    def bars_anchor(i: int, grp: BarGroup, d: float) -> bool:
        m1 = m1_of(i, d, grp.area)
        if any(end_detail(end_width(left), cover, grp.dia, fck, fy, m1, end_shear(i, left), "straight") is None for left in end_sides(i)):
            return False
        return all(anchorage_ok(grp.dia, fck, fy, m1, v, max(d, 12.0 * grp.dia), False)[0] for _, _, v in infl_sides(i))

    # ---------------------------------------------------------------- bottom bars in each span
    def bottom_cut(i: int) -> dict[str, Any] | None:
        sec, lc, b = secs[i], geo[i].lc, bs[i]
        label = f"Span {i + 1} bottom bars"
        split = split_for_curtailment(sec.bottom)
        if split is None:
            sheet.step(f"{REF}, Cl. 26.2.3.3", f"{label}: {sec.bottom.label()}, too few bars to curtail", "", "", "", "")
            return None
        cont, cut = split
        for j in (i, i + 1):  # their compression steel: only the continuing bars reach the supports
            sup = sup_as(j, i)
            if sup is None:
                continue
            cap = is456.moment_capacity(fck, fy, b, sup.d, sup.top.area, cont.area, cover + dst + cont.dia / 2.0)
            if cont.area < sup.fl.asc_req or cap.limited or cap.mu < sup.mu * 1e6:
                sheet.step(f"{REF}, Cl. 38.1, Annex G-1.2", f"{label}: support {j + 1} needs these bars as compression steel; {cont.label()} alone "
                           "would not do: no curtailment", "A_sc,req", "", sup.fl.asc_req, "mm2", 0)
                return None
        d_c = Ds[i] - (cover + dst + cont.dia / 2.0)
        if sec.flange is not None:
            m_cont = is456.moment_capacity_flanged(fck, fy, sec.flange.bf, b, sec.flange.df, d_c, cont.area, sec.top.area, sec.d_c).mu / 1e6
        else:
            m_cont = is456.moment_capacity(fck, fy, b, d_c, cont.area, sec.top.area, sec.d_c).mu / 1e6
        ld = is456.development_length(cut.dia, fck, fy)
        beyond = max(sec.d, 12.0 * cut.dia)
        sheet.step(f"{REF}, Cl. 26.2.3.3", f"{label}: {cont.label()} of {sec.bottom.label()} run into the supports; moment of resistance", "M_R,cont",
                   f"d = {d_c:.1f}", m_cont, "kN m")
        prof = beam.scan(i, lambda x: beam.sag(i, x), 0.0, lc)
        peak = max(m for _, m in prof)
        if peak <= 1e-9:
            sheet.step(f"{REF}, Cl. 26.2.3.3", f"{label}: no sagging in this span: no curtailment", "", "", "", "")
            return None
        plateau = [x for x, m in prof if m >= 0.995 * peak]
        p1, p2 = min(plateau), max(plateau)
        need = [x for x, m in prof if m > m_cont]
        tl, tr = (min(need), lc - max(need)) if need else (p1, lc - p2)
        xl = math.floor(min(tl - beyond, p1 - ld) / SETTING_OUT + 1e-9) * SETTING_OUT
        xr = math.floor(min(tr - beyond, lc - p2 - ld) / SETTING_OUT + 1e-9) * SETTING_OUT
        sheet.step(f"{REF}, Cl. 26.2.3.1, 26.2.1", f"{label}: the other bars stop the greater of d and 12 phi short of where the continuing bars "
                   "suffice, and at least L_d from the section of greatest moment", "x_left, x_right", "", f"{xl:.0f}, {xr:.0f}", "mm")
        if min(xl, xr) < sec.d:
            sheet.step(f"{REF}, Cl. 26.2.3.1", f"{label}: a cut-off would fall within d of a support: no curtailment", "", "", "", "")
            return None
        res: dict[str, Any] = {"cont": cont, "cut": cut, "left": xl, "right": xr, "bands": [], "conditions": [], "d_cont": d_c, "m_cont": m_cont}
        for side, xs in (("left", xl), ("right", lc - xr)):
            a_req = is456.design_rectangular(beam.sag(i, xs) * 1e6, fck, fy, b, d_c, sec.d_c).ast_req
            cond, s_b = cutoff_condition(sheet, f"cut_{i + 1}_{side}", f"{label}, {side} cut-off", beam.shear(i, xs), tc_of(cont.area, d_c, b), b,
                                         d_c, fyv, asv, spacing_at(i, xs), cont, cut, a_req)
            if cond is None:
                return None
            res["conditions"].append({"side": side, "condition": cond, "s_b": s_b})
            if cond == "b":
                z = (xs, xs + 0.75 * d_c) if side == "left" else (xs - 0.75 * d_c, xs)
                res["bands"].append((max(z[0], 0.0), min(z[1], lc), s_b))
        if res["bands"]:
            saved = (xl + xr) * cut.count / 1000.0 * bar_unit_weight(cut.dia)
            extra = sum(max(1, math.ceil((z[1] - z[0]) / z[2])) for z in res["bands"]) * hoop_kg[i]
            if extra >= saved:
                sheet.step("Practice", f"{label}: the closer stirrups would weigh as much as the steel saved: no curtailment", "", "", "", "")
                return None
        if not bars_anchor(i, cont, d_c):
            sheet.step(f"{REF}, Cl. 26.2.3.3(c)", f"{label}: the continuing bars alone could not be anchored at the supports or the points of "
                       "inflection: no curtailment", "", "", "", "")
            return None
        sheet.check(f"cut_{i + 1}_third", f"{REF}, Cl. 26.2.3.3", f"{label}: at least a third of the bottom steel runs into the supports",
                    "A_st,cont", cont.area, ">=", "A_st/3", sec.bottom.area / 3.0, "mm2", 0, ratio=False)
        return res

    bottoms = [bottom_cut(i) for i in range(n)]
    for i, res in enumerate(bottoms):
        zones[i]["cut_bands"] = list((res or {}).get("bands", []))

    def reaching(i: int) -> BarGroup:
        return bottoms[i]["cont"] if bottoms[i] else secs[i].bottom

    # ---------------------------------------------------------------- top bars over each interior support
    def top_cut(j: int) -> dict[str, Any] | None:
        sup = sups[j]
        assert sup is not None
        label = f"Top bars over support {j + 1}"
        if j in cant:
            sheet.step(f"{REF}, Cl. 26.2.3.4", f"{label}: the cantilever's moment falls to nothing only at the tip, so every bar runs to the tip "
                       "and into the span beyond the point of inflection: no curtailment", "", "", "", "")
            return None
        split = split_for_curtailment(sup.top)
        if split is None:
            sheet.step(f"{REF}, Cl. 26.2.3.4", f"{label}: {sup.top.label()}, too few bars to curtail; all run to the point of inflection", "", "", "", "")
            return None
        long_, short = split
        comp = min((reaching(j - 1), reaching(j)), key=lambda g: g.area)
        comp_y = cover + dst + comp.dia / 2.0
        long_as: dict[int, tuple[float, float]] = {}  # span beside the support: (d, moment of resistance) of the long bars in its section
        for i in (j - 1, j):
            d_i = Ds[i] - (cover + dst + long_.dia / 2.0)
            long_as[i] = (d_i, is456.moment_capacity(fck, fy, bs[i], d_i, long_.area, comp.area, comp_y).mu / 1e6)
        ld = is456.development_length(short.dia, fck, fy)
        one = len(set(long_as.values())) == 1
        for i, (d_i, m_i) in long_as.items():
            if one and i == j:
                break
            sheet.step(f"{REF}, Cl. 26.2.3.4", f"{label}" + ("" if one else f", as span {i + 1}") + f": {long_.label()} of {sup.top.label()} run to "
                       f"the point of inflection; moment of resistance with {comp.label()} as compression steel", "M_R,long", f"d = {d_i:.1f}", m_i, "kN m")
        d_l, m_long = min(long_as.values(), key=lambda t: t[1])
        res: dict[str, Any] = {"long": long_, "short": short, "cut": {}, "bands": [], "conditions": [], "d_long": d_l, "m_long": m_long}
        for side, i, at_left in (("left", j - 1, False), ("right", j, True)):
            lc, b = geo[i].lc, bs[i]
            d_l, m_long = long_as[i]
            here = sup_as(j, i)
            beyond = max(here.d if here is not None else sup.d, 12.0 * short.dia)
            ext = lay[i]["a_left" if at_left else "a_right"]

            def hog(x: float, i: int = i, at_left: bool = at_left, lc: float = lc) -> float:
                return beam.hog(i, x if at_left else lc - x)

            x_t = max((x for x, m in beam.scan(i, hog, 0.0, min(ext, lc)) if m > m_long), default=0.0)
            x_cut = math.ceil(max(x_t + beyond, ld) / SETTING_OUT - 1e-9) * SETTING_OUT
            sheet.step(f"{REF}, Cl. 26.2.3.1, 26.2.1", f"{label}, into span {i + 1}: the other bars stop beyond the point where the long ones suffice "
                       "by the greater of d and 12 phi, and at least L_d from the face", "x_cut = max(x_t + max(d, 12 phi), L_d)", f"x_t = {x_t:.0f}",
                       x_cut, "mm", 0)
            if x_cut >= ext - SETTING_OUT:
                sheet.step(f"{REF}, Cl. 26.2.3.4", f"{label}: that is as far as the long bars go: no curtailment", "", "", "", "")
                return None
            xs = x_cut if at_left else lc - x_cut
            a_req = is456.design_rectangular(hog(x_cut) * 1e6, fck, fy, b, d_l, comp_y).ast_req
            cond, s_b = cutoff_condition(sheet, f"cut_s{j + 1}_{side}", f"{label}, into span {i + 1}", beam.shear(i, xs), tc_of(long_.area, d_l, b), b,
                                         d_l, fyv, asv, spacing_at(i, xs), long_, short, a_req)
            if cond is None:
                return None
            res["conditions"].append({"span": i + 1, "side": side, "x_cut": x_cut, "condition": cond, "s_b": s_b})
            if cond == "b":
                z = (xs - 0.75 * d_l, xs) if at_left else (xs, xs + 0.75 * d_l)
                res["bands"].append((i, (max(z[0], 0.0), min(z[1], lc), s_b)))
            res["cut"][side] = x_cut
        if res["bands"]:
            saved = sum(lay[i]["a_left" if side == "right" else "a_right"] - res["cut"][side] for side, i in (("left", j - 1), ("right", j))) * \
                short.count / 1000.0 * bar_unit_weight(short.dia)
            extra = sum(max(1, math.ceil((z[1] - z[0]) / z[2])) * hoop_kg[i] for i, z in res["bands"])
            if extra >= saved:
                sheet.step("Practice", f"{label}: the closer stirrups would weigh as much as the steel saved: no curtailment", "", "", "", "")
                return None
        sheet.check(f"cut_s{j + 1}_third", f"{REF}, Cl. 26.2.3.4", f"{label}: at least a third of the top steel runs beyond the point of inflection",
                    "A_st,long", long_.area, ">=", "A_st/3", sup.top.area / 3.0, "mm2", 0, ratio=False)
        return res

    cuts: list[dict[str, Any] | None] = [top_cut(j) if j in tops else None for j in range(n + 1)]
    for res in cuts:
        for i, z in (res or {}).get("bands", []):
            zones[i]["cut_bands"].append(z)

    # ---------------------------------------------------------------- Cl. 26.2.3.3(c) with the bars that reach each point
    sheet.section("10. Anchorage of the bottom bars")
    end_details = {"left": "straight", "right": "straight"}
    for i, sec in enumerate(secs):
        res = bottoms[i]
        grp = res["cont"] if res else sec.bottom
        d = res["d_cont"] if res else sec.d
        m1 = m1_of(i, d, grp.area)
        for left in end_sides(i):
            side = "left" if left else "right"
            v = end_shear(i, left)
            embed = end_width(left) - cover
            start = "bend" if embed < is456.development_length(grp.dia, fck, fy) / 3.0 else "straight"  # Cl. 26.2.3.3(a) bends them already
            detail = end_details[side] = end_detail(end_width(left), cover, grp.dia, fck, fy, m1, v, start) or "hook"
            if detail != start:
                sheet.step(f"{REF}, Cl. 26.2.2.1(b)", f"Support {1 if left else n + 1}: a {'straight bar' if start == 'straight' else '90 degree bend'} "
                           "does not meet Cl. 26.2.3.3(c): " + ("bent up, a 90 degree bend worth 8 diameters" if detail == "bend"
                                                                 else "a standard U-hook, worth 16 diameters"), "", "", "", "")
            l0 = end_l0(end_width(left), cover, grp.dia, fy, detail)
            text = {"straight": "beyond the centre of the support", "bend": "to the start of the bend, plus 8 phi",
                    "hook": "to the start of the hook, plus 16 phi"}[detail]
            if not anchorage_check(sheet, f"anchorage_end_{side}", f"End support {1 if left else n + 1}: {grp.label()} of span {i + 1}", grp.dia, fck,
                                   fy, m1, v, l0, True, text):
                sheet.flag("error", f"The bottom bars of span {i + 1} are too large to develop their stress at the end support (Cl. 26.2.3.3(c)): "
                                    "use smaller bars or wider supports.", f"{REF}, Cl. 26.2.3.3(c)")
        sides = infl_sides(i)
        if not sides:
            if i in tops or i + 1 in tops:
                sheet.step(f"{REF}, Cl. 26.2.3.3(c)", f"Span {i + 1}: no sagging, so no point of inflection for the bottom bars", "", "", "", "")
            continue
        left, x, v = max(sides, key=lambda t: t[2])
        if not anchorage_check(sheet, f"anchorage_inflection_{i + 1}", f"Span {i + 1}, point of inflection near support "
                               f"{i + 1 if left else i + 2} ({x:.0f} from the face): {grp.label()}", grp.dia, fck, fy, m1, v, max(d, 12.0 * grp.dia),
                               False, "the greater of d and 12 phi"):
            sheet.flag("error", f"The bottom bars of span {i + 1} are too large to develop their stress at the point of inflection "
                                "(Cl. 26.2.3.3(c)): use smaller bars.", f"{REF}, Cl. 26.2.3.3(c)")

    # ---------------------------------------------------------------- stirrup positions
    for i in range(n):
        z = zones[i]
        z["bands"] = sorted(set(z["shear_bands"] + [(round(a, 1), round(c, 1), s) for a, c, s in z["cut_bands"]]))
        z["positions"] = list(stirrup_positions(geo[i].lc, cover, False, z["s_mid"], z["bands"], symmetric=False))

    def grp_label(g: BarGroup | None) -> str | None:
        return g.label() if g else None

    record = {
        "top": [({"long": _grp(t["long"]), "short": _grp(t["short"]), "cut": t["cut"]} if t else None) for t in cuts],
        "bottom": [({"continuing": _grp(r["cont"]), "curtailed": _grp(r["cut"]), "left": r["left"], "right": r["right"]} if r else None)
                   for r in bottoms],
        "zones": [{"s_mid": z["s_mid"], "bands": z["bands"], "positions": z["positions"]} for z in zones],
        "end_detail": end_details,
    }
    summary = {
        "top": [({"long": grp_label(t["long"]), "short": grp_label(t["short"]), "cut": t["cut"], "conditions": t["conditions"],
                  "d_long": round(t["d_long"], 2), "m_long": round(t["m_long"], 4)} if t else None) for t in cuts],
        "bottom": [({"continuing": grp_label(r["cont"]), "curtailed": grp_label(r["cut"]), "left": r["left"], "right": r["right"],
                     "conditions": r["conditions"], "d_cont": round(r["d_cont"], 2), "m_cont": round(r["m_cont"], 4)} if r else None)
                   for r in bottoms],
        "zones": [{"s_mid": z["s_mid"], "bands": z["bands"], "count": len(z["positions"]), "tc": round(z["tc"], 4), "d": round(z["d"], 2)}
                  for z in zones],
        "end_detail": end_details,
    }
    return {"record": record, "summary": summary}


# ------------------------------------------------------------------------------ charts


def _charts(inp: ContinuousBeamInput, beam: Beam, geo: list[SpanGeom], cant: dict[int, Cantilever] | None = None,
            tables: bool = False) -> list[dict[str, Any]]:
    """Design envelopes along the beam, x from the face of the first support (or the tip of a left cantilever)."""
    ws, n = support_widths(inp), len(geo)
    cant = cant or {}
    sag: list[list[float]] = []
    hog: list[list[float]] = []
    shear: list[list[float]] = []

    def cantilever(c: Cantilever, x0: float, left: bool) -> None:
        for k in range(21):
            t = c.lc * k / 20.0  # from the tip
            x = round((x0 + (t if left else c.lc - t)) / 1000.0, 3)
            row = (x, round(-c.moment(t), 2), round(c.shear(t), 2))
            sag.append([x, 0.0])
            hog.append([x, row[1]])
            shear.append([x, row[2]])
        if not left:
            sag.sort()
            hog.sort()
            shear.sort()

    x0 = 0.0
    if 0 in cant:
        cantilever(cant[0], 0.0, True)
        x0 = cant[0].lc + ws[0]
    for i, g in enumerate(geo):
        for k in range(41):
            xf = g.lc * k / 40.0
            x = round((x0 + xf) / 1000.0, 3)
            sag.append([x, round(beam.sag(i, xf), 2)])
            hog.append([x, round(-beam.hog(i, xf), 2)])
            shear.append([x, round(beam.shear(i, xf), 2)])
        x0 += g.lc + ws[i + 1]
    if n in cant:
        cantilever(cant[n], x0, False)
    where = "x from the tip of the left cantilever" if 0 in cant else "x from the face of the first support"
    return [
        {"id": "moments", "title": "Moment envelope: the shape of the elastic, the size of Table 12" if tables else
         "Design moment envelope (after redistribution, not below 0.7 of the elastic)",
         "x": {"label": "x", "unit": "m"}, "y": {"label": "M_u", "unit": "kN m"},
         "series": [{"name": "Greatest sagging", "kind": "line", "points": sag}, {"name": "Greatest hogging", "kind": "line", "points": hog}],
         "note": f"Clear spans and cantilevers only, {where}; hogging drawn negative. The supports lie between them."},
        {"id": "shear", "title": "Shear envelope: the elastic, moved to Table 13 at the faces" if tables else "Design shear envelope", "x": {"label": "x", "unit": "m"},
         "y": {"label": "V_u", "unit": "kN"}, "series": [{"name": "Greatest shear", "kind": "line", "points": shear}],
         "note": "Greatest shear in any arrangement, " + ("that of Table 13 at the faces, clear spans only." if tables else
                                                          "after redistribution, clear spans and cantilevers only.")},
    ]
