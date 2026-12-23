"""The continuous beam's deflection and crack width by calculation, IS 456:2000 Annex C and Annex F (STR-068).

Chosen with ``serviceability = "calculated"`` in place of the span/depth rule of Cl. 23.2.1 (D83), for both methods of
the element. From the service loads (Table 18, factor 1.0), each span and cantilever:

* the elastic analysis of the arrangements of Cl. 22.4.1 (the three-moment equation, the design's stiffnesses), without
  redistribution, the cantilevers' imposed load on and off;
* the sections at the middle of each span and at each support (as the section of the span beside it): gross I_gr and
  M_r, and the elastic cracked section with m and with m_ce (Annex C-4);
* for each span and load (total in its worst arrangement, dead, permanent), I_r, I_gr and M_r weighted between the
  supports and the middle by Annex C-2, X_e = k_1 (X_1 + X_2)/2 + (1 - k_1) X_0, k_1 by Table 25 at
  k_2 = (M_1 + M_2)/(M_F1 + M_F2); I_eff from them at the span's greatest sagging moment; the deflection of the span with
  its loads and support moments, I_eff constant along it, at the point of greatest short-term deflection under the total load;
* shrinkage (Annex C-3) with k_3 0.086 for a span continuous at one end, 0.063 at both; creep (Annex C-4) as the
  difference of the permanent load's deflection with E_ce and with E_c;
* a cantilever: its own deflection as fixed at the support, with the I_eff of the support section at its moment, plus the
  rotation of the span beside it carried to the tip; shrinkage with k_3 = 0.5;
* checks: Cl. 23.2(a) span/250 and (b) span/350 or 20 mm; the crack width of Annex F-1 at the bottom of each span and the
  top over each support, at the greatest service moments, against Cl. 35.3.2.

Interpretations 222 to 227. Pure: no framework imports.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol

from app.engineering import continuous as analysis
from app.engineering import is456
from app.engineering import serviceability as svc
from app.engineering.rebar import BarGroup
from app.engineering.trace import CalcSheet
from app.modules.structural.domain.beam import Flange
from app.modules.structural.domain.continuous_beam import ContinuousBeamInput, SpanSection, SupportSection

if TYPE_CHECKING:
    from app.modules.structural.domain.continuous_elastic import Cantilever, SpanGeom

REF = is456.CODE
AGE_LABELS = {7: "7 days", 28: "28 days", 365: "1 year"}
SCAN = 100  # stations per span for the search for the greatest deflection


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def _plus(x: float, dp: int = 2) -> str:
    """A term added in a sum: "+ 0.18" or "- 0.19"."""
    return f"- {_n(-x, dp)}" if x < 0 else f"+ {_n(x, dp)}"


def _minus(x: float, dp: int = 2) -> str:
    """A term subtracted: "- 0.52", or "+ 0.09" for a negative one."""
    return f"+ {_n(-x, dp)}" if x < 0 else f"- {_n(x, dp)}"


@dataclass(frozen=True)
class Props:
    """A section's properties for Annex C and F: the gross section and the cracked section, short and long term."""

    where: str
    b: float  # web width, mm
    bc: float  # breadth of the compression face, mm
    D: float
    d: float
    d_c: float
    tension: BarGroup
    other: BarGroup
    clear: float  # clear spacing of the outer tension layer, mm
    i_gr: float  # mm4
    y_t: float  # mm
    m_r: float  # N mm
    st: svc.Cracked  # with m
    lt: svc.Cracked  # with m_ce
    sagging: bool
    flanged: bool


def section_props(where: str, b: float, D: float, flange: Flange | None, sagging: bool, tension: BarGroup, other: BarGroup, d: float,
                  d_c: float, clear: float, m: float, m_ce: float, fcr: float) -> Props:
    """Sagging: the flange (if any) in compression. Hogging: the flange in tension, kept in the gross section and ignored in the
    cracked one (interpretation 222)."""
    bf, df = (flange.bf, flange.df) if flange else (b, 0.0)
    g = svc.gross_section(b, D, bf, df, sagging)
    bc, df_c = (bf, df) if sagging else (b, 0.0)
    st = svc.cracked_section(bc, b, df_c, d, tension.area, other.area, d_c, m)
    lt = svc.cracked_section(bc, b, df_c, d, tension.area, other.area, d_c, m_ce)
    return Props(where, b, bc, D, d, d_c, tension, other, clear, g.i_gr, g.y_t, svc.cracking_moment(fcr, g.i_gr, g.y_t), st, lt, sagging,
                 flange is not None)


class Section(Protocol):
    """What the weighting of Annex C-2 and I_eff read of a section: a beam's (Props) or a slab's metre strip."""

    @property
    def i_gr(self) -> float: ...
    @property
    def m_r(self) -> float: ...
    @property
    def st(self) -> svc.Cracked: ...
    @property
    def lt(self) -> svc.Cracked: ...
    @property
    def d(self) -> float: ...
    @property
    def b(self) -> float: ...
    @property
    def bc(self) -> float: ...


@dataclass(frozen=True)
class State:
    """One span under one load: the weighted properties, I_eff and the deflected shape's parameters."""

    load: analysis.SpanLoad
    m_left: float  # support moments, sagging positive, kN m
    m_right: float
    mf: tuple[float, float]  # fixed-end moments, kN m
    k2: float
    k1: float
    i_gr: float
    i_r: float
    m_r: float  # N mm
    m0: float  # greatest sagging, kN m
    i_eff: float
    den: float
    gov: str
    e: float  # modulus, N/mm2
    x0: float  # where the greatest sagging is, m
    long_term: bool


def span_state(load: analysis.SpanLoad, span: float, ml: float, mr: float, mid: Section, left: Section, right: Section, e: float,
               long_term: bool) -> State:
    """Annex C-2 for a continuous span: k_2, k_1 (Table 25), I_gr, I_r and M_r weighted, I_eff at the greatest sagging moment
    (z, x, d and the breadths of the middle section; interpretation 223)."""
    mf = svc.fixed_end_moments(load.udl, load.points, span)
    k2 = (-ml - mr) / (mf[0] + mf[1]) if mf[0] + mf[1] > 0 else 0.0
    k1 = svc.k1_coefficient(k2)

    def cr(p: Section) -> svc.Cracked:
        return p.lt if long_term else p.st
    i_gr = svc.weighted(k1, left.i_gr, right.i_gr, mid.i_gr)
    i_r = svc.weighted(k1, cr(left).i_r, cr(right).i_r, cr(mid).i_r)
    m_r = svc.weighted(k1, left.m_r, right.m_r, mid.m_r)
    x0, m0 = analysis.greatest_moment(ml, mr, load, span)
    c = cr(mid)
    i_eff, den, gov = svc.effective_inertia(i_r, i_gr, m_r, m0 * 1e6, c.z, mid.d, c.x, mid.b, mid.bc)
    return State(load, ml, mr, mf, k2, k1, i_gr, i_r, m_r, m0, i_eff, den, gov, e, x0, long_term)


def deflection_at(s: State, span: float, x: float) -> float:
    return svc.deflection_mm(svc.span_deflection(s.load.udl, s.load.points, span, s.m_left, s.m_right, x), s.e, s.i_eff)


def greatest(s: State, span: float) -> tuple[float, float]:
    ei_y, x = svc.greatest_span_deflection(s.load.udl, s.load.points, span, s.m_left, s.m_right, SCAN)
    return svc.deflection_mm(ei_y, s.e, s.i_eff), x


def end_slope(s: State, span: float, right: bool) -> float:
    """The span's slope at a support, radians (y down positive, x to the right; 1 kN m2 = 10^9 N mm2)."""
    left_s, right_s = svc.span_end_slopes(s.load.udl, s.load.points, span, s.m_left, s.m_right)
    return (right_s if right else left_s) * 1e9 / (s.e * s.i_eff)


def calculated(sheet: CalcSheet, inp: ContinuousBeamInput, *, n: int, geo: list[SpanGeom], bs: list[float], Ds: list[float],
               secs: list[SpanSection], sides: list[dict[int, SupportSection]], tops: list[int], dead: list[analysis.SpanLoad],
               imposed: list[analysis.SpanLoad], cant: dict[int, Cantilever], inertia: list[float] | None, cover: float,
               cant_label: dict[int, str]) -> dict[str, Any]:
    """Section 7 of the calculated route. ``dead``, ``imposed`` and ``cant`` are the service loads (factor 1.0)."""
    fck, fy = float(inp.fck), float(inp.fy)
    spans_m = [g.l_eff / 1000.0 for g in geo]
    e_c, fcr = svc.ec_short(fck), svc.flexural_strength(fck)
    m = svc.ES / e_c
    theta = svc.CREEP_COEFFICIENT[inp.age_at_loading_days]
    e_ce = e_c / (1.0 + theta)
    m_ce = svc.ES / e_ce
    psi = inp.sustained_live_share
    eps_cs = inp.shrinkage_microstrain * 1e-6
    dst = inp.stirrup_dia_mm

    sheet.step(f"{REF}, Cl. 6.2.3.1", "Short-term modulus of elasticity of concrete", "E_c = 5000 sqrt(f_ck)", f"5000 x sqrt({_n(fck, 0)})", e_c, "N/mm2", 0)
    sheet.step(f"{REF}, Cl. 6.2.2", "Flexural strength (modulus of rupture)", "f_cr = 0.7 sqrt(f_ck)", f"0.7 x sqrt({_n(fck, 0)})", fcr, "N/mm2", 3)
    sheet.step(f"{REF}, Cl. 5.6.3", "Modular ratio, short term", "m = E_s / E_c", f"200000 / {_n(e_c, 0)}", m, "", 3)
    sheet.step(f"{REF}, Cl. 6.2.5.1", f"Creep coefficient, loaded at {AGE_LABELS[inp.age_at_loading_days]}", "theta", "", theta, "", 1)
    sheet.step(f"{REF}, Annex C-4", "Effective modulus for creep", "E_ce = E_c / (1 + theta)", f"{_n(e_c, 0)} / (1 + {theta:g})", e_ce, "N/mm2", 0)
    sheet.step(f"{REF}, Annex C-4", "Modular ratio for creep", "m_ce = E_s / E_ce", f"200000 / {_n(e_ce, 0)}", m_ce, "", 3)

    # ------------------------------------------------------------------ service loads and arrangements
    perm = [analysis.SpanLoad(d_.udl + psi * q.udl, d_.points + tuple((a, psi * p) for a, p in q.points if p > 0))
            for d_, q in zip(dead, imposed, strict=True)]
    sheet.step(f"{REF}, Table 18", "Service loads on each span, factor 1.0: dead (with self-weight) and imposed, kN/m", "g + q",
               "; ".join(f"{_n(d_.udl, 2)} + {_n(q.udl, 2)}" for d_, q in zip(dead, imposed, strict=True)), "", "")
    for k, p in enumerate(inp.point_loads, 1):
        sheet.step(f"{REF}, Table 18", f"Point load {k} (span {p.span}): service dead and imposed", "P_g, P_q", "", f"{_n(p.dead_kn)}, {_n(p.live_kn)}", "kN")
    sheet.step("Input", f"Permanent load for creep: dead plus the sustained part of the imposed (psi = {_n(psi, 2)}), on every span and "
               "cantilever, kN/m", "w_p = g + psi q", "; ".join(_n(p_.udl, 2) for p_ in perm), "", "")
    for j, c in cant.items():
        sheet.step(f"{REF}, Table 18", f"The {cant_label[j]}: service dead (with self-weight) and imposed loads, and dead load at the tip",
                   "g, q, P", f"{_n(c.wd)} kN/m, {_n(c.wl)} kN/m, {_n(c.tip)} kN", "", "")

    def cant_moment(c: Cantilever, share: float) -> float:
        lm = c.length / 1000.0
        return (c.wd + share * c.wl) * lm * lm / 2.0 + c.tip * lm

    states_c = [(lo, ro) for lo in ((True, False) if 0 in cant else (False,)) for ro in ((True, False) if n in cant else (False,))]
    total_cases: list[tuple[str, list[analysis.SpanLoad], list[float], tuple[float, float]]] = []
    for name, loads in analysis.arrangements(dead, imposed):
        for lo, ro in states_c:
            share = (1.0 if lo else 0.0, 1.0 if ro else 0.0)
            ends = (-cant_moment(cant[0], share[0]) if 0 in cant else 0.0, -cant_moment(cant[n], share[1]) if n in cant else 0.0)
            label = f"imposed load on {name}" + "".join(f", the {cant_label[j]} {'loaded' if on else 'unloaded'}"
                                                         for j, on in ((0, lo), (n, ro)) if j in cant)
            total_cases.append((label, loads, analysis.support_moments_loads(spans_m, loads, ends, inertia), share))

    def ends_for(share: float) -> tuple[float, float]:
        return (-cant_moment(cant[0], share) if 0 in cant else 0.0, -cant_moment(cant[n], share) if n in cant else 0.0)
    ms_dead = analysis.support_moments_loads(spans_m, dead, ends_for(0.0), inertia)
    ms_perm = analysis.support_moments_loads(spans_m, perm, ends_for(psi), inertia)
    sheet.step(f"{REF}, Cl. 22.4.1", "Service arrangements: the imposed load on all spans, alternate spans and adjacent pairs"
               + (", each cantilever loaded and unloaded" if cant else "") + f" ({len(total_cases)}); the dead and the permanent load on every "
               "span; three-moment equation" + (" with each span's stiffness" if inertia is not None else "") + ", no redistribution",
               "", "", len(total_cases), "", 0)
    sheet.step("Elastic analysis", "Support moments under the dead load, left to right (hogging negative), kN m", "M_g",
               ", ".join(_n(x) for x in ms_dead), "", "")
    sheet.step("Elastic analysis", "Support moments under the permanent load, kN m", "M_p", ", ".join(_n(x) for x in ms_perm), "", "")

    # ------------------------------------------------------------------ sections
    mids: list[Props] = []
    for i, s in enumerate(secs):
        mids.append(section_props(f"span {i + 1}", bs[i], Ds[i], s.flange, True, s.bottom, s.top, s.d, s.d_c, s.clear, m, m_ce, fcr))
    sup_props: dict[tuple[int, int], Props] = {}
    for j in tops:
        # a section on each side where the spans beside it differ in section or in effective flange (l_0 = 0.7 l, Cl. 23.1.2)
        two = len({(bs[k], Ds[k], secs[k].flange.bf if secs[k].flange else 0.0) for k in sides[j]}) > 1
        for k, ss in sides[j].items():
            where = f"support {j + 1}" + (f" (span {k + 1} side)" if two else "")
            sup_props[(j, k)] = section_props(where, bs[k], Ds[k], secs[k].flange, False, ss.top, ss.compression, ss.d, ss.d_c, ss.clear,
                                              m, m_ce, fcr)
    shown: list[Props] = []
    for p in [*mids, *sup_props.values()]:
        if any(q.where == p.where for q in shown):
            continue
        shown.append(p)
        face = "bottom" if p.sagging else "top"
        sheet.step(f"{REF}, Annex C-2", f"{p.where.capitalize()} ({face} in tension: {p.tension.label()}, other face {p.other.label()}): gross section"
                   f"{' with the effective flange' if p.flanged else ''}, centroid to the {face} face, cracking moment", "M_r = f_cr I_gr / y_t",
                   f"{_n(fcr, 3)} x {_n(p.i_gr / 1e6, 1)} x 10^6 / {_n(p.y_t, 1)}", p.m_r / 1e6, "kN m")
        for c, sym, ref in ((p.st, "m", "Annex C-2"), (p.lt, "m_ce", "Annex C-4")):
            sheet.step(f"{REF}, {ref}", f"{p.where.capitalize()}: cracked section with {sym} (b = {_n(p.bc, 0)} mm at the compression face, "
                       f"d = {_n(p.d, 1)}, A_st = {_n(p.tension.area, 0)}, A_sc = {_n(p.other.area, 0)} mm2): neutral axis at {_n(c.x, 1)} mm, "
                       f"lever arm {_n(c.z, 1)} mm, and moment of inertia", f"I_r = I_c + ({sym} - 1) A_sc (x - d')^2 + {sym} A_st (d - x)^2", "",
                       c.i_r / 1e6, "x 10^6 mm4", 1)

    def ends_of(i: int) -> tuple[Props, Props]:
        left = sup_props.get((i, i), mids[i])
        right = sup_props.get((i + 1, i), mids[i])
        return left, right

    def state_steps(i: int, label: str, s: State, a: float, x: float, e_sym: str) -> None:
        left, right = ends_of(i)
        sheet.step(f"{REF}, Annex C-2, Table 25", f"Span {i + 1}, {label}: k_1 by Table 25 at k_2 = (M_1 + M_2)/(M_F1 + M_F2), the support "
                   "moments and the fixed-end moments; I_gr, I_r and M_r weighted between the supports (X_1, X_2) and the middle (X_0)", "",
                   f"k_2 = ({_n(0.0 - s.m_left)} + {_n(0.0 - s.m_right)}) / ({_n(s.mf[0])} + {_n(s.mf[1])}) = {_n(s.k2, 3)}; "
                   f"X_e = k_1 (X_1 + X_2)/2 + (1 - k_1) X_0: I_gr,e = {_n(s.i_gr / 1e6, 1)} x 10^6, I_r,e = {_n(s.i_r / 1e6, 1)} x 10^6 mm4, "
                   f"M_r,e = {_n(s.m_r / 1e6)} kN m", s.k1, "", 3)
        note = {"formula": "", "I_r": ": I_r governs (the least)", "I_gr": ": I_gr governs (the most)"}[s.gov]
        mid = mids[i]
        c = mid.lt if s.long_term else mid.st
        sub = (f"the greatest sagging, {_n(s.m0)} kN m at {_n(s.x0, 2)} m, is not positive: I_eff = I_gr,e" if s.m0 <= 0 else
               f"{_n(s.i_r / 1e6, 1)} x 10^6 / [1.2 - ({_n(s.m_r / 1e6)}/{_n(s.m0)})({_n(c.z, 1)}/{_n(mid.d, 1)})(1 - {_n(c.x, 1)}/{_n(mid.d, 1)})"
               f"({_n(mid.b, 0)}/{_n(mid.bc, 0)})]")
        sheet.step(f"{REF}, Annex C-2", f"Span {i + 1}, {label}: effective moment of inertia at the greatest sagging moment, not less than "
                   f"I_r,e nor more than I_gr,e{note}", "" if s.m0 <= 0 else "I_eff = I_r,e / [1.2 - (M_r,e/M)(z/d)(1 - x/d)(b_w/b)]", sub, s.i_eff / 1e6,
                   "x 10^6 mm4", 1)
        sheet.step(f"{REF}, Annex C-2", f"Span {i + 1}, {label}: deflection at {_n(x, 3)} m from the left support, the span under its loads and "
                   f"support moments ({_n(s.m_left)}, {_n(s.m_right)} kN m), I_eff along it", "",
                   f"a = y(x) with {e_sym} I_eff y'' = -M(x), {e_sym} = {_n(s.e, 0)} N/mm2", a, "mm", 2)

    # ------------------------------------------------------------------ spans
    span_out: list[dict[str, Any]] = []
    span_state_by_case: list[list[State]] = []  # [case][span], short term, for the cantilevers and crack widths
    for _, loads, ms, _ in total_cases:
        row = []
        for i in range(n):
            left, right = ends_of(i)
            row.append(span_state(loads[i], spans_m[i], ms[i], ms[i + 1], mids[i], left, right, e_c, False))
        span_state_by_case.append(row)
    dead_states = [span_state(dead[i], spans_m[i], ms_dead[i], ms_dead[i + 1], mids[i], *ends_of(i), e_c, False) for i in range(n)]
    perm_states = [span_state(perm[i], spans_m[i], ms_perm[i], ms_perm[i + 1], mids[i], *ends_of(i), e_c, False) for i in range(n)]
    perm_lt = [span_state(perm[i], spans_m[i], ms_perm[i], ms_perm[i + 1], mids[i], *ends_of(i), e_ce, True) for i in range(n)]
    for i in range(n):
        L = spans_m[i]
        sheet.step("Span", f"Span {i + 1}: effective span {_n(geo[i].l_eff, 0)} mm; its supports "
                   f"{'continuous' if i in tops else 'free'} at the left and {'continuous' if i + 1 in tops else 'free'} at the right "
                   "(a free end takes the middle's properties in the weighting)", "", "", "", "")
        worst = max(range(len(total_cases)), key=lambda c: greatest(span_state_by_case[c][i], L)[0])
        st = span_state_by_case[worst][i]
        a_i, x = greatest(st, L)
        state_steps(i, f"total service load ({total_cases[worst][0]}, the arrangement of greatest deflection)", st, a_i, x, "E_c")
        a_g = deflection_at(dead_states[i], L, x)
        state_steps(i, "dead load", dead_states[i], a_g, x, "E_c")
        a_ip = deflection_at(perm_states[i], L, x)
        state_steps(i, "permanent load", perm_states[i], a_ip, x, "E_c")
        a_icc = deflection_at(perm_lt[i], L, x)
        state_steps(i, "permanent load with E_ce (initial plus creep)", perm_lt[i], a_icc, x, "E_ce")
        a_cc = a_icc - a_ip
        sheet.step(f"{REF}, Annex C-4", f"Span {i + 1}: deflection from creep" + (" (upward: the permanent load lifts the span here)" if a_cc < 0 else ""),
                   "a_cc(perm) = a_i,cc(perm) - a_i(perm)", f"{_n(a_icc)} {_minus(a_ip)}", a_cc, "mm", 2)
        mid = mids[i]
        pt = 100.0 * mid.tension.area / (mid.b * mid.d)
        pc = 100.0 * mid.other.area / (mid.b * mid.d)
        k4 = svc.shrinkage_k4(pt, pc)
        cont = (i in tops) + (i + 1 in tops)
        k3 = svc.K3[("simply_supported", "one_end_continuous", "both_ends_continuous")[cont]]
        psi_cs, a_cs = svc.shrinkage_deflection(k3, k4, eps_cs, mid.D, geo[i].l_eff)
        sheet.step(f"{REF}, Annex C-3", f"Span {i + 1}: shrinkage factor from the steel at the middle, on the web "
                   f"(p_t = {_n(pt, 3)}, p_c = {_n(pc, 3)} %)", f"k_4 = {'0.72' if pt - pc < 1.0 else '0.65'} (p_t - p_c) / sqrt(p_t) <= 1.0",
                   f"{'0.72' if pt - pc < 1.0 else '0.65'} x ({_n(pt, 3)} - {_n(pc, 3)}) / sqrt({_n(pt, 3)})", k4, "", 4)
        sheet.step(f"{REF}, Annex C-3", f"Span {i + 1}: deflection from shrinkage (k_3 = {k3:g}, "
                   f"{('simply supported', 'continuous at one end', 'continuous at both ends')[cont]})", "a_cs = k_3 k_4 eps_cs l^2 / D",
                   f"{k3:g} x {_n(k4, 4)} x {inp.shrinkage_microstrain:g} x 10^-6 x {_n(geo[i].l_eff, 0)}^2 / {_n(mid.D, 0)}", a_cs, "mm", 2)
        a_total = a_i + a_cs + a_cc
        a_after = a_cs + a_cc + (a_i - a_g)
        lim_a, lim_b = geo[i].l_eff / 250.0, min(geo[i].l_eff / 350.0, 20.0)
        sheet.step(f"{REF}, Annex C-1", f"Span {i + 1}: final deflection, short-term, shrinkage and creep (temperature not included)",
                   "a = a_i + a_cs + a_cc", f"{_n(a_i)} {_plus(a_cs)} {_plus(a_cc)}", a_total, "mm", 2)
        sheet.check(f"deflection_{i + 1}", f"{REF}, Cl. 23.2(a)", f"Span {i + 1}: final deflection under all loads", "a", a_total, "<=", "l/250",
                    lim_a, "mm", 2)
        sheet.step(f"{REF}, Cl. 23.2(b)", f"Span {i + 1}: after the partitions and finishes, all shrinkage and creep and the imposed load's "
                   "short-term deflection", "a_2 = a_cs + a_cc + (a_i - a_i,g)", f"{_n(a_cs)} {_plus(a_cc)} + ({_n(a_i)} {_minus(a_g)})", a_after, "mm", 2)
        sheet.check(f"deflection_after_{i + 1}", f"{REF}, Cl. 23.2(b)", f"Span {i + 1}: deflection after the partitions and finishes", "a_2",
                    a_after, "<=", "min(l/350, 20)", lim_b, "mm", 2)

        def rec(s: State, a: float) -> dict[str, float]:
            return {"k2": round(s.k2, 6), "k1": round(s.k1, 6), "i_gr": round(s.i_gr, 1), "i_r": round(s.i_r, 1), "m_r": round(s.m_r / 1e6, 5),
                    "m0": round(s.m0, 5), "i_eff": round(s.i_eff, 1), "a": round(a, 5)}
        span_out.append({"case": total_cases[worst][0], "x": round(x, 5), "total": rec(st, a_i), "dead": rec(dead_states[i], a_g),
                         "perm": rec(perm_states[i], a_ip), "perm_lt": rec(perm_lt[i], a_icc), "a_cc": round(a_cc, 5), "pt": round(pt, 5),
                         "pc": round(pc, 5), "k4": round(k4, 6), "k3": k3, "a_cs": round(a_cs, 5), "a_total": round(a_total, 5),
                         "a_after": round(a_after, 5), "limit_total": round(lim_a, 4), "limit_after": round(lim_b, 4)})

    # ------------------------------------------------------------------ cantilevers
    cant_out: dict[str, dict[str, Any]] = {}
    for j, c in cant.items():
        adj = 0 if j == 0 else n - 1
        cp = sup_props.get((j, adj))
        if cp is None:
            continue
        right = j == n
        lc_m = c.length / 1000.0
        tag = "cl" if j == 0 else "cr"

        def tip(share: float, span_s: State, long_term: bool, e: float, cp: Props = cp, c: Cantilever = c, right: bool = right,
                lc_m: float = lc_m, span_m: float = spans_m[adj]) -> tuple[float, float, float, float]:
            """(tip deflection, its own part, the part from the span's rotation, the cantilever's I_eff)."""
            mc = cant_moment(c, share)
            cr = cp.lt if long_term else cp.st
            i_c, _, _ = svc.effective_inertia(cr.i_r, cp.i_gr, cp.m_r, mc * 1e6, cr.z, cp.d, cr.x, cp.b, cp.bc)
            own = svc.deflection_mm(svc.cantilever_tip_deflection(c.wd + share * c.wl, c.tip, lc_m), e, i_c)
            slope = end_slope(span_s, span_m, right)
            rot = (slope if right else -slope) * c.length
            return own + rot, own, rot, i_c

        def share_of(case_share: tuple[float, float], j: int = j) -> float:
            return case_share[0] if j == 0 else case_share[1]
        worst = max(range(len(total_cases)), key=lambda k: tip(share_of(total_cases[k][3]), span_state_by_case[k][adj], False, e_c)[0])
        a_i, own_t, rot_t, ic_t = tip(share_of(total_cases[worst][3]), span_state_by_case[worst][adj], False, e_c)
        a_g, own_g, rot_g, ic_g = tip(0.0, dead_states[adj], False, e_c)
        a_ip, own_p, rot_p, ic_p = tip(psi, perm_states[adj], False, e_c)
        a_icc, own_l, rot_l, ic_l = tip(psi, perm_lt[adj], True, e_ce)
        label = cant_label[j]
        sheet.step("Cantilever", f"The {label}: {_n(c.length, 0)} mm to the centre of the support; its own deflection as fixed there, with the "
                   f"I_eff of the support section at its moment (no weighting), plus span {adj + 1}'s rotation at the support times its length", "", "", "", "")
        for name, a, own, rot, ic, e_sym in (
                (f"total service load ({total_cases[worst][0]})", a_i, own_t, rot_t, ic_t, "E_c"), ("dead load", a_g, own_g, rot_g, ic_g, "E_c"),
                ("permanent load", a_ip, own_p, rot_p, ic_p, "E_c"), ("permanent load with E_ce", a_icc, own_l, rot_l, ic_l, "E_ce")):
            sheet.step(f"{REF}, Annex C-2", f"The {label}, {name}: tip deflection, its own (I_eff = {_n(ic / 1e6, 1)} x 10^6 mm4) and from the "
                       "rotation at the support", f"a = (w l^4/8 + P l^3/3)/({e_sym} I_eff) + theta l", f"{_n(own)} {_plus(rot)}", a, "mm", 2)
        a_cc = a_icc - a_ip
        sheet.step(f"{REF}, Annex C-4", f"The {label}: deflection from creep", "a_cc(perm) = a_i,cc(perm) - a_i(perm)", f"{_n(a_icc)} {_minus(a_ip)}",
                   a_cc, "mm", 2)
        pt = 100.0 * cp.tension.area / (cp.b * cp.d)
        pc = 100.0 * cp.other.area / (cp.b * cp.d)
        k4 = svc.shrinkage_k4(pt, pc)
        k3 = svc.K3["cantilever"]
        psi_cs, a_cs = svc.shrinkage_deflection(k3, k4, eps_cs, cp.D, c.length)
        sheet.step(f"{REF}, Annex C-3", f"The {label}: shrinkage factor from the steel at the support (p_t = {_n(pt, 3)}, p_c = {_n(pc, 3)} %), and "
                   "the deflection from shrinkage as fixed at the support (k_3 = 0.5)", "a_cs = k_3 k_4 eps_cs l^2 / D",
                   f"0.5 x {_n(k4, 4)} x {inp.shrinkage_microstrain:g} x 10^-6 x {_n(c.length, 0)}^2 / {_n(cp.D, 0)}", a_cs, "mm", 2)
        a_total = a_i + a_cs + a_cc
        a_after = a_cs + a_cc + (a_i - a_g)
        lim_a, lim_b = c.length / 250.0, min(c.length / 350.0, 20.0)
        sheet.step(f"{REF}, Annex C-1", f"The {label}: final deflection", "a = a_i + a_cs + a_cc", f"{_n(a_i)} {_plus(a_cs)} {_plus(a_cc)}", a_total, "mm", 2)
        sheet.check(f"deflection_{tag}", f"{REF}, Cl. 23.2(a)", f"The {label}: final deflection at the tip", "a", a_total, "<=", "l/250", lim_a, "mm", 2)
        sheet.step(f"{REF}, Cl. 23.2(b)", f"The {label}: after the partitions and finishes", "a_2 = a_cs + a_cc + (a_i - a_i,g)",
                   f"{_n(a_cs)} {_plus(a_cc)} + ({_n(a_i)} {_minus(a_g)})", a_after, "mm", 2)
        sheet.check(f"deflection_after_{tag}", f"{REF}, Cl. 23.2(b)", f"The {label}: deflection after the partitions and finishes", "a_2", a_after,
                    "<=", "min(l/350, 20)", lim_b, "mm", 2)
        cant_out["left" if j == 0 else "right"] = {
            "case": total_cases[worst][0], "a_i": round(a_i, 5), "own": round(own_t, 5), "rotation": round(rot_t, 5), "i_eff": round(ic_t, 1),
            "a_i_dead": round(a_g, 5), "a_i_perm": round(a_ip, 5), "a_icc": round(a_icc, 5), "a_cc": round(a_cc, 5), "pt": round(pt, 5),
            "pc": round(pc, 5), "k4": round(k4, 6), "a_cs": round(a_cs, 5), "a_total": round(a_total, 5), "a_after": round(a_after, 5),
            "limit_total": round(lim_a, 4), "limit_after": round(lim_b, 4)}

    # ------------------------------------------------------------------ crack widths
    sheet.step("Annex F", "Crack widths at the greatest service moments (factor 1.0, all arrangements), short-term cracked sections; the "
               "bottom face of each span and the top face over each support, at the corner (over a flanged support, the side of the web) "
               "and midway between bars of the outer layer", "", "", "", "")
    c_min = cover + dst
    w_lim, why = svc.crack_width_limit(inp.exposure, inp.cracks_harmful, c_min)
    cracks: list[dict[str, Any]] = []

    def crack(key: str, p: Props, moment: float, where: str) -> None:
        face = "bottom" if p.sagging else "top"
        cs = p.st
        fs = svc.steel_stress(m, moment * 1e6, p.d, cs.x, cs.i_r)
        eps_s = fs / svc.ES
        title = where.capitalize()
        sheet.step(f"{REF}, Annex F-1", f"{title}: stress in the tension steel at the greatest service moment", "f_s = m M (d - x) / I_r",
                   f"{_n(m, 3)} x {_n(moment)} x 10^6 x ({_n(p.d, 1)} - {_n(cs.x, 1)}) / ({_n(cs.i_r / 1e6, 1)} x 10^6)", fs, "N/mm2", 1)
        sheet.check(f"steel_strain_{key}", f"{REF}, Annex F-1", f"{title}: strain in the tension steel", "eps_s = f_s/E_s", eps_s, "<=",
                    "0.8 f_y / E_s", 0.8 * fy / svc.ES, "", 5)
        eps1 = eps_s * (p.D - cs.x) / (p.d - cs.x)
        eps_m = svc.mean_strain(eps1, p.b, p.D, cs.x, p.D, p.tension.area, p.d)
        sheet.step(f"{REF}, Annex F-1", f"{title}: average strain at the {face} face (eps_1 = {_n(eps1 * 1e3, 4)} x 10^-3; b the web)",
                   "eps_m = eps_1 - b (h - x)(a - x) / [3 E_s A_s (d - x)], a = h",
                   f"{_n(eps1 * 1e3, 4)} x 10^-3 - {_n(p.b, 0)} x ({_n(p.D - cs.x, 1)})^2 / (3 x 200000 x {_n(p.tension.area, 0)} x {_n(p.d - cs.x, 1)})",
                   eps_m * 1e3, "x 10^-3", 4)
        dia = p.tension.dia
        c_y = c_min + dia / 2.0
        s_c = p.clear + dia
        a_corner = (c_y * c_y * 2.0) ** 0.5 - dia / 2.0
        a_between = ((s_c / 2.0) ** 2 + c_y * c_y) ** 0.5 - dia / 2.0
        w_corner = svc.crack_width(a_corner, c_min, eps_m, p.D, cs.x)
        w_between = svc.crack_width(a_between, c_min, eps_m, p.D, cs.x)
        sheet.step(f"{REF}, Annex F-1", f"{title}: distance to the nearest bar's surface at the corner and midway between bars "
                   f"(C_min = {_n(c_min, 0)}, bars at {_n(c_y, 1)} from the faces, {_n(s_c, 1)} mm centres)",
                   "a_cr = sqrt(2 c_b^2) - d_b/2; sqrt((s/2)^2 + c_b^2) - d_b/2", "", f"{_n(a_corner, 1)}; {_n(a_between, 1)}", "mm")
        w = max(w_corner, w_between)
        if eps_m <= 0:
            sheet.step(f"{REF}, Annex F-1", f"{title}: the average strain is not positive, the section is uncracked", "W_cr", "", 0.0, "mm", 3)
        else:
            sheet.step(f"{REF}, Annex F-1", f"{title}: crack width at the corner and midway between bars",
                       "W_cr = 3 a_cr eps_m / [1 + 2 (a_cr - C_min)/(h - x)]",
                       f"3 x ({_n(a_corner, 1)}, {_n(a_between, 1)}) x {_n(eps_m * 1e3, 4)} x 10^-3 / [1 + 2 (a_cr - {_n(c_min, 0)})/{_n(p.D - cs.x, 1)}]",
                       f"{_n(w_corner, 3)}, {_n(w_between, 3)}", "mm")
        sheet.check(f"crack_width_{key}", f"{REF}, Cl. 35.3.2", f"{title}: surface crack width ({why})", "W_cr", w, "<=", "W_lim", w_lim, "mm", 3)
        cracks.append({"where": where, "moment": round(moment, 5), "fs": round(fs, 4), "eps_s": eps_s, "eps_m": eps_m,
                       "a_cr_corner": round(a_corner, 4), "a_cr_between": round(a_between, 4), "w_corner": round(w_corner, 5),
                       "w_between": round(w_between, 5), "w": round(w, 5)})

    for i in range(n):
        crack(f"span_{i + 1}", mids[i], max(row[i].m0 for row in span_state_by_case), f"span {i + 1}")

    def hogging(j: int, k: int) -> float:
        """The greatest service hogging at support j on the side of span k: at the centre line, or at that face (Cl. 22.6.2)."""
        out = 0.0
        for (_, loads, ms, share) in total_cases:
            if inp.support_moments_at == "faces":
                g = geo[k]
                x = (g.off + g.lc) / 1000.0 if k == j - 1 else g.off / 1000.0
                out = max(out, -analysis.moment_in(ms[k], ms[k + 1], loads[k], spans_m[k], x))
                if j in cant:
                    c = cant[j]
                    sh = share[0] if j == 0 else share[1]
                    out = max(out, (c.wd + sh * c.wl) * (c.lc / 1000.0) ** 2 / 2.0 + c.tip * c.lc / 1000.0)
            else:
                out = max(out, -ms[j])
        return out
    for j in tops:
        ks = list(sides[j])
        if len({(bs[k], Ds[k]) for k in ks}) > 1:  # the webs differ: each side's cracked section (the flange in tension is ignored)
            for k in ks:
                crack(f"s{j + 1}_span_{k + 1}", sup_props[(j, k)], hogging(j, k), f"support {j + 1} (span {k + 1} side)")
        else:
            crack(f"s{j + 1}", sup_props[(j, ks[0])], max(hogging(j, k) for k in ks), f"support {j + 1}")

    return {
        "method": "calculated", "e_c": round(e_c, 3), "m": round(m, 5), "fcr": round(fcr, 5), "theta": theta, "e_ce": round(e_ce, 3),
        "m_ce": round(m_ce, 5), "psi": psi, "cases": len(total_cases),
        "ms_dead": [round(x, 5) for x in ms_dead], "ms_perm": [round(x, 5) for x in ms_perm],
        "sections": {p.where: {"i_gr": round(p.i_gr, 1), "y_t": round(p.y_t, 4), "m_r": round(p.m_r / 1e6, 5), "x": round(p.st.x, 4),
                               "i_r": round(p.st.i_r, 1), "z": round(p.st.z, 4), "x_lt": round(p.lt.x, 4), "i_r_lt": round(p.lt.i_r, 1),
                               "z_lt": round(p.lt.z, 4)} for p in shown},
        "spans": span_out, "cantilevers": cant_out, "cracks": cracks, "w_limit": round(w_lim, 5),
        "a_total_max": max([s["a_total"] for s in span_out] + [c["a_total"] for c in cant_out.values()]),
        "w_max": max(c["w"] for c in cracks),
    }
