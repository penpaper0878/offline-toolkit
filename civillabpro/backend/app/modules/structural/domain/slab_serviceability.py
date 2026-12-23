"""The slab's deflection and crack width by calculation, IS 456:2000 Annex C and Annex F (STR-069, STR-070).

Chosen with ``serviceability = "calculated"`` in place of the span/depth rule (Cl. 23.2.1, or Cl. 24.1 note 2; D83). A metre
strip across the short span, from the service loads (Table 18, factor 1.0):

* one-way, simply supported: the strip as a simply supported beam;
* one-way, continuous (Tables 12 and 13): the strip as the end span of three equal spans or the middle span of five, analysed
  elastically under the arrangements of Cl. 22.4.1 without redistribution (interpretation 229);
* two-way: the short span's middle strip carrying the load w_x that, with the panel's support moments, gives its span moment,
  w_x l_x^2 / 8 = M_x+ + (M_1 + M_2)/2 (Table 26; Table 27's panel simply supported); D84, interpretation 230;
* the sections at mid-span (the bottom bars) and over a continuous edge (the top bars, the bottom bars in compression); I_r, I_gr
  and M_r weighted by Annex C-2 and Table 25 where an end is continuous; I_eff at the greatest sagging; the deflection of the strip
  under its load and end moments, at its greatest (as for the continuous beam: ``continuous_serviceability.span_state``);
* shrinkage (Annex C-3) with k_3 0.125, 0.086 or 0.063, creep (Annex C-4) with E_ce;
* checks: Cl. 23.2(a) l_x/250 and (b) l_x/350 or 20 mm; the crack width of Annex F-1 midway between the bars of each reinforced
  face, at the design moments under the service loads, against Cl. 35.3.2.

The pieces (materials, sections, the deflection of a strip, the crack width of a face) serve one panel (``calculated``) and each
panel of a floor (``slab_panels_serviceability``). Interpretations 228 to 232. Pure: no framework imports.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from app.engineering import continuous as analysis
from app.engineering import is456
from app.engineering import serviceability as svc
from app.engineering.trace import CalcSheet
from app.modules.structural.domain.continuous_serviceability import AGE_LABELS, State, deflection_at, greatest, span_state

if TYPE_CHECKING:
    from app.modules.structural.domain.slab import Bars, SlabInput

REF = is456.CODE
B = 1000.0  # a metre strip, mm
K3_BY_CONTINUITY = ("simply_supported", "one_end_continuous", "both_ends_continuous")
CONTINUITY = ("simply supported", "continuous at one end", "continuous at both ends")


def _n(x: float, dp: int = 2) -> str:
    return f"{x:.{dp}f}"


def _plus(x: float, dp: int = 2) -> str:
    return f"- {_n(-x, dp)}" if x < 0 else f"+ {_n(x, dp)}"


def _minus(x: float, dp: int = 2) -> str:
    return f"+ {_n(-x, dp)}" if x < 0 else f"- {_n(x, dp)}"


@dataclass(frozen=True)
class Strip:
    """A metre strip's section for Annex C and F (interpretation 228)."""

    where: str
    D: float
    d: float
    d_c: float
    ast: float  # mm2/m in tension
    asc: float  # mm2/m on the other face (0 at mid-span)
    dia: float
    spacing: float  # of the tension bars, mm
    c_min: float  # the cover to the tension bars, C_min of Annex F
    i_gr: float
    y_t: float
    m_r: float  # N mm
    st: svc.Cracked
    lt: svc.Cracked
    sagging: bool
    b: float = B
    bc: float = B


@dataclass(frozen=True)
class Materials:
    """The moduli, the modular ratios and the service loads of the calculated route."""

    e_c: float
    fcr: float
    m: float
    theta: float
    e_ce: float
    m_ce: float
    psi: float
    g: float  # kN/m2, characteristic dead load with the self-weight
    q: float  # kN/m2, characteristic imposed load
    wp: float  # kN/m2, the permanent load g + psi q
    microstrain: float  # the ultimate shrinkage strain, x 10^-6

    def record(self) -> dict[str, Any]:
        return {"e_c": round(self.e_c, 3), "m": round(self.m, 5), "fcr": round(self.fcr, 5), "theta": self.theta, "e_ce": round(self.e_ce, 3),
                "m_ce": round(self.m_ce, 5), "psi": self.psi, "wp": round(self.wp, 6)}


def strip(where: str, D: float, d: float, ast: float, dia: float, spacing: float, asc: float, d_c: float, c_min: float, m: float,
          m_ce: float, fcr: float, sagging: bool) -> Strip:
    g = svc.gross_section(B, D, B, 0.0, sagging)
    st = svc.cracked_section(B, B, 0.0, d, ast, asc, d_c, m)
    lt = svc.cracked_section(B, B, 0.0, d, ast, asc, d_c, m_ce)
    return Strip(where, D, d, d_c, ast, asc, dia, spacing, c_min, g.i_gr, g.y_t, svc.cracking_moment(fcr, g.i_gr, g.y_t), st, lt, sagging)


def materials(sheet: CalcSheet, fck: float, age: int, psi: float, microstrain: float, g: float, q: float) -> Materials:
    """The material steps of the calculated route; ``g`` and ``q`` the characteristic loads, kN/m2."""
    e_c, fcr = svc.ec_short(fck), svc.flexural_strength(fck)
    m = svc.ES / e_c
    theta = svc.CREEP_COEFFICIENT[age]
    e_ce = e_c / (1.0 + theta)
    m_ce = svc.ES / e_ce
    wp = g + psi * q
    sheet.step(f"{REF}, Cl. 6.2.3.1", "Short-term modulus of elasticity of concrete", "E_c = 5000 sqrt(f_ck)", f"5000 x sqrt({_n(fck, 0)})", e_c, "N/mm2", 0)
    sheet.step(f"{REF}, Cl. 6.2.2", "Flexural strength (modulus of rupture)", "f_cr = 0.7 sqrt(f_ck)", f"0.7 x sqrt({_n(fck, 0)})", fcr, "N/mm2", 3)
    sheet.step(f"{REF}, Cl. 5.6.3", "Modular ratio, short term", "m = E_s / E_c", f"200000 / {_n(e_c, 0)}", m, "", 3)
    sheet.step(f"{REF}, Cl. 6.2.5.1", f"Creep coefficient, loaded at {AGE_LABELS[age]}", "theta", "", theta, "", 1)
    sheet.step(f"{REF}, Annex C-4", "Effective modulus for creep", "E_ce = E_c / (1 + theta)", f"{_n(e_c, 0)} / (1 + {theta:g})", e_ce, "N/mm2", 0)
    sheet.step(f"{REF}, Annex C-4", "Modular ratio for creep", "m_ce = E_s / E_ce", f"200000 / {_n(e_ce, 0)}", m_ce, "", 3)
    sheet.step(f"{REF}, Table 18", "Service loads, factor 1.0: dead (with self-weight) and imposed, kN/m2", "g_k + q_k", f"{_n(g, 3)} + {_n(q, 3)}",
               "", "")
    sheet.step("Input", f"Permanent load for creep: dead plus the sustained part of the imposed (psi = {_n(psi, 2)})", "w_p = g_k + psi q_k",
               f"{_n(g, 3)} + {_n(psi, 2)} x {_n(q, 3)}", wp, "kN/m2", 3)
    return Materials(e_c, fcr, m, theta, e_ce, m_ce, psi, g, q, wp, microstrain)


def gross_step(sheet: CalcSheet, D: float, fcr: float) -> None:
    g = svc.gross_section(B, D, B, 0.0, True)
    sheet.step(f"{REF}, Annex C-2", "Gross section of a metre strip, centroid at mid-depth, cracking moment", "M_r = f_cr I_gr / y_t; I_gr = b D^3/12",
               f"{_n(fcr, 3)} x ({_n(B, 0)} x {_n(D, 0)}^3/12) / {_n(D / 2.0, 1)}", svc.cracking_moment(fcr, g.i_gr, g.y_t) / 1e6, "kN m/m", 2)


def section_steps(sheet: CalcSheet, p: Strip, dia: int, who: str = "") -> None:
    """The cracked section with m and with m_ce; ``who`` prefixes the title (a panel's mark)."""
    face = "bottom" if p.sagging else "top"
    for c, sym, ref in ((p.st, "m", "Annex C-2"), (p.lt, "m_ce", "Annex C-4")):
        other = f", A_sc = {_n(p.asc, 0)} mm2/m at {_n(p.d_c, 1)} mm" if p.asc > 0 else ""
        where = f"{who}: {p.where}" if who else p.where.capitalize()
        sheet.step(f"{REF}, {ref}", f"{where} ({face} bars T{dia} at {_n(p.spacing, 0)}): cracked section with {sym} "
                   f"(d = {_n(p.d, 1)}, A_st = {_n(p.ast, 0)} mm2/m{other}): neutral axis at {_n(c.x, 1)} mm, lever arm {_n(c.z, 1)} mm, and "
                   "moment of inertia", f"I_r = b x^3/3 + ({sym} - 1) A_sc (x - d')^2 + {sym} A_st (d - x)^2", "", c.i_r / 1e6, "x 10^6 mm4/m", 1)


def rec(s: State, a: float) -> dict[str, float]:
    return {"load": round(s.load.udl, 6), "m_left": round(s.m_left, 6), "m_right": round(s.m_right, 6), "k2": round(s.k2, 6),
            "k1": round(s.k1, 6), "i_gr": round(s.i_gr, 1), "i_r": round(s.i_r, 1), "m_r": round(s.m_r / 1e6, 6), "m0": round(s.m0, 6),
            "i_eff": round(s.i_eff, 1), "a": round(a, 5)}


def deflection(sheet: CalcSheet, mat: Materials, *, who: str, L: float, mid: Strip, cont: int, total_cases: list[tuple[str, State]],
               dead_s: State, perm_s: State, perm_lt: State, suffix: str = "", title_prefix: str = "") -> dict[str, Any]:
    """Annex C for a strip of span L (m): the states' steps, creep, shrinkage, the total and the checks of Cl. 23.2 (ids
    ``deflection{suffix}``, ``deflection_after{suffix}``). ``who`` names the strip in the titles."""
    lx, D = L * 1000.0, mid.D

    def state_steps(label: str, s: State, a: float, x: float, e_sym: str) -> None:
        if s.k2 > 0:
            sheet.step(f"{REF}, Annex C-2, Table 25", f"{who}, {label}: k_1 by Table 25 at k_2 = (M_1 + M_2)/(M_F1 + M_F2), the support moments and "
                       "the fixed-end moments; I_gr, I_r and M_r weighted between the supports (X_1, X_2) and the middle (X_0)", "",
                       f"k_2 = ({_n(0.0 - s.m_left)} + {_n(0.0 - s.m_right)}) / ({_n(s.mf[0])} + {_n(s.mf[1])}) = {_n(s.k2, 3)}; "
                       f"X_e = k_1 (X_1 + X_2)/2 + (1 - k_1) X_0: I_gr,e = {_n(s.i_gr / 1e6, 1)} x 10^6, I_r,e = {_n(s.i_r / 1e6, 1)} x 10^6 mm4/m, "
                       f"M_r,e = {_n(s.m_r / 1e6)} kN m/m", s.k1, "", 3)
        note = {"formula": "", "I_r": ": I_r governs (the least)", "I_gr": ": I_gr governs (the most)"}[s.gov]
        c = mid.lt if s.long_term else mid.st
        sub = (f"the greatest sagging, {_n(s.m0)} kN m/m, is not positive: I_eff = I_gr" if s.m0 <= 0 else
               f"{_n(s.i_r / 1e6, 1)} x 10^6 / [1.2 - ({_n(s.m_r / 1e6)}/{_n(s.m0)})({_n(c.z, 1)}/{_n(mid.d, 1)})(1 - {_n(c.x, 1)}/{_n(mid.d, 1)})]")
        sheet.step(f"{REF}, Annex C-2", f"{who}, {label}: effective moment of inertia at the greatest sagging moment (b_w = b), not less than I_r "
                   f"nor more than I_gr{note}", "" if s.m0 <= 0 else "I_eff = I_r / [1.2 - (M_r/M)(z/d)(1 - x/d)]", sub, s.i_eff / 1e6, "x 10^6 mm4/m", 1)
        ends = f" and support moments ({_n(s.m_left + 0.0)}, {_n(s.m_right + 0.0)} kN m/m)" if s.k2 > 0 else ""
        sheet.step(f"{REF}, Annex C-2", f"{who}, {label}: deflection at {_n(x, 3)} m from the left support, under {_n(s.load.udl, 3)} kN/m{ends}, "
                   "I_eff along it", "", f"a = y(x) with {e_sym} I_eff y'' = -M(x), {e_sym} = {_n(s.e, 0)} N/mm2", a, "mm", 2)

    worst = max(range(len(total_cases)), key=lambda k: greatest(total_cases[k][1], L)[0])
    case, st_total = total_cases[worst]
    a_i, x = greatest(st_total, L)
    state_steps(f"total service load ({case}, the arrangement of greatest deflection)" if len(total_cases) > 1 else "total service load",
                st_total, a_i, x, "E_c")
    a_g = deflection_at(dead_s, L, x)
    state_steps("dead load", dead_s, a_g, x, "E_c")
    a_ip = deflection_at(perm_s, L, x)
    state_steps("permanent load", perm_s, a_ip, x, "E_c")
    a_icc = deflection_at(perm_lt, L, x)
    state_steps("permanent load with E_ce (initial plus creep)", perm_lt, a_icc, x, "E_ce")
    a_cc = a_icc - a_ip
    tp = title_prefix
    sheet.step(f"{REF}, Annex C-4", f"{tp}Deflection from creep", "a_cc(perm) = a_i,cc(perm) - a_i(perm)", f"{_n(a_icc)} {_minus(a_ip)}", a_cc, "mm", 2)
    pt = 100.0 * mid.ast / (B * mid.d)
    k4 = svc.shrinkage_k4(pt, 0.0)
    k3 = svc.K3[K3_BY_CONTINUITY[cont]]
    _, a_cs = svc.shrinkage_deflection(k3, k4, mat.microstrain * 1e-6, D, lx)
    sheet.step(f"{REF}, Annex C-3", f"{tp}Shrinkage factor from the bottom bars at mid-span (p_t = {_n(pt, 3)} %, no compression steel)",
               f"k_4 = {'0.72' if pt < 1.0 else '0.65'} p_t / sqrt(p_t) <= 1.0", f"{'0.72' if pt < 1.0 else '0.65'} x {_n(pt, 3)} / sqrt({_n(pt, 3)})",
               k4, "", 4)
    sheet.step(f"{REF}, Annex C-3", f"{tp}Deflection from shrinkage (k_3 = {k3:g}, {CONTINUITY[cont]})", "a_cs = k_3 k_4 eps_cs l^2 / D",
               f"{k3:g} x {_n(k4, 4)} x {mat.microstrain:g} x 10^-6 x {_n(lx, 0)}^2 / {_n(D, 0)}", a_cs, "mm", 2)
    a_total = a_i + a_cs + a_cc
    a_after = a_cs + a_cc + (a_i - a_g)
    lim_a, lim_b = lx / 250.0, min(lx / 350.0, 20.0)
    sheet.step(f"{REF}, Annex C-1", f"{tp}Final deflection, short-term, shrinkage and creep (temperature not included)", "a = a_i + a_cs + a_cc",
               f"{_n(a_i)} {_plus(a_cs)} {_plus(a_cc)}", a_total, "mm", 2)
    sheet.check(f"deflection{suffix}", f"{REF}, Cl. 23.2(a)", f"{tp}Final deflection under all loads", "a", a_total, "<=", "l_x/250", lim_a, "mm", 2)
    sheet.step(f"{REF}, Cl. 23.2(b)", f"{tp}After the partitions and finishes, all shrinkage and creep and the imposed load's short-term deflection",
               "a_2 = a_cs + a_cc + (a_i - a_i,g)", f"{_n(a_cs)} {_plus(a_cc)} + ({_n(a_i)} {_minus(a_g)})", a_after, "mm", 2)
    sheet.check(f"deflection_after{suffix}", f"{REF}, Cl. 23.2(b)", f"{tp}Deflection after the partitions and finishes", "a_2", a_after, "<=",
                "min(l_x/350, 20)", lim_b, "mm", 2)
    return {"case": case, "x": round(x, 5), "total": rec(st_total, a_i), "dead": rec(dead_s, a_g), "perm": rec(perm_s, a_ip),
            "perm_lt": rec(perm_lt, a_icc), "a_cc": round(a_cc, 5), "pt": round(pt, 5), "k4": round(k4, 6), "k3": k3, "a_cs": round(a_cs, 5),
            "a_total": round(a_total, 5), "a_after": round(a_after, 5), "limit_total": round(lim_a, 4), "limit_after": round(lim_b, 4)}


def crack(sheet: CalcSheet, mat: Materials, *, key: str, title: str, p: Strip, moment: float, eq: str, sub: str, ref: str, fy: float,
          w_lim: float, why: str) -> dict[str, Any]:
    """The crack width of Annex F-1 midway between the bars of one face (interpretation 232), with the checks ``steel_strain_{key}``
    and ``crack_width_{key}``."""
    D, m = p.D, mat.m
    cs = p.st
    sheet.step(ref, f"{title}: moment under the service loads", f"M = {eq}", sub, moment, "kN m/m", 3)
    fs = svc.steel_stress(m, moment * 1e6, p.d, cs.x, cs.i_r)
    eps_s = fs / svc.ES
    sheet.step(f"{REF}, Annex F-1", f"{title}: stress in the tension steel (d = {_n(p.d, 1)}, x = {_n(cs.x, 1)} mm)", "f_s = m M (d - x) / I_r",
               f"{_n(m, 3)} x {_n(moment, 3)} x 10^6 x ({_n(p.d, 1)} - {_n(cs.x, 1)}) / ({_n(cs.i_r / 1e6, 1)} x 10^6)", fs, "N/mm2", 1)
    sheet.check(f"steel_strain_{key}", f"{REF}, Annex F-1", f"{title}: strain in the tension steel", "eps_s = f_s/E_s", eps_s, "<=",
                "0.8 f_y / E_s", 0.8 * fy / svc.ES, "", 5)
    eps1 = eps_s * (D - cs.x) / (p.d - cs.x)
    eps_m = svc.mean_strain(eps1, B, D, cs.x, D, p.ast, p.d)
    sheet.step(f"{REF}, Annex F-1", f"{title}: average strain at the face (eps_1 = {_n(eps1 * 1e3, 4)} x 10^-3)",
               "eps_m = eps_1 - b (h - x)(a - x) / [3 E_s A_s (d - x)], a = h",
               f"{_n(eps1 * 1e3, 4)} x 10^-3 - {_n(B, 0)} x ({_n(D - cs.x, 1)})^2 / (3 x 200000 x {_n(p.ast, 0)} x {_n(p.d - cs.x, 1)})",
               eps_m * 1e3, "x 10^-3", 4)
    c_b = D - p.d
    a_cr = math.hypot(p.spacing / 2.0, c_b) - p.dia / 2.0
    sheet.step(f"{REF}, Annex F-1", f"{title}: distance from the point midway between bars to the nearest bar's surface (bars at "
               f"{_n(c_b, 1)} mm from the face, {_n(p.spacing, 0)} mm apart, C_min = {_n(p.c_min, 0)} mm)", "a_cr = sqrt((s/2)^2 + c_b^2) - d_b/2",
               f"sqrt({_n(p.spacing / 2.0, 1)}^2 + {_n(c_b, 1)}^2) - {_n(p.dia / 2.0, 1)}", a_cr, "mm", 1)
    if eps_m <= 0:
        wcr = 0.0
        sheet.step(f"{REF}, Annex F-1", f"{title}: the average strain is not positive, the section is uncracked", "W_cr", "", 0.0, "mm", 3)
    else:
        wcr = svc.crack_width(a_cr, p.c_min, eps_m, D, cs.x)
        sheet.step(f"{REF}, Annex F-1", f"{title}: crack width", "W_cr = 3 a_cr eps_m / [1 + 2 (a_cr - C_min)/(h - x)]",
                   f"3 x {_n(a_cr, 1)} x {_n(eps_m * 1e3, 4)} x 10^-3 / [1 + 2 ({_n(a_cr, 1)} - {_n(p.c_min, 0)})/{_n(D - cs.x, 1)}]", wcr, "mm", 3)
    sheet.check(f"crack_width_{key}", f"{REF}, Cl. 35.3.2", f"{title}: surface crack width ({why})", "W_cr", wcr, "<=", "W_lim", w_lim, "mm", 3)
    return {"where": key, "moment": round(moment, 6), "d": round(p.d, 4), "x": round(cs.x, 4), "i_r": round(cs.i_r, 1),
            "fs": round(fs, 4), "eps_m": eps_m, "a_cr": round(a_cr, 4), "w": round(wcr, 5)}


def section_record(p: Strip) -> dict[str, float]:
    return {"i_gr": round(p.i_gr, 1), "m_r": round(p.m_r / 1e6, 6), "x": round(p.st.x, 4), "i_r": round(p.st.i_r, 1), "z": round(p.st.z, 4),
            "x_lt": round(p.lt.x, 4), "i_r_lt": round(p.lt.i_r, 1), "z_lt": round(p.lt.z, 4)}


def calculated(sheet: CalcSheet, inp: SlabInput, *, geo: dict[str, Any], bars: dict[str, Bars], dia: int, cover: float, long_disc: int,
               gk: float, qk: float) -> dict[str, Any]:
    """Section 7 of the calculated route for one panel. ``gk`` and ``qk`` are the characteristic loads, kN/m2 (the service loads)."""
    fck, fy, D = float(inp.fck), float(inp.fy), inp.thickness_mm
    lx = geo["lx"]
    L = lx / 1000.0
    mat = materials(sheet, fck, inp.age_at_loading_days, inp.sustained_live_share, inp.shrinkage_microstrain, gk, qk)
    m, m_ce, fcr, e_c, e_ce = mat.m, mat.m_ce, mat.fcr, mat.e_c, mat.e_ce
    g, q, wp = mat.g, mat.q, mat.wp

    # ------------------------------------------------------------------ sections of a metre strip
    bx = bars["bottom_x"]
    d_x, d_y = geo["d_x"], geo["d_y"]
    mid = strip("middle of the short span", D, d_x, bx.area, dia, bx.spacing, 0.0, 0.0, cover, m, m_ce, fcr, True)
    tx = bars.get("top_x_cont")
    sup = (strip("continuous long edge", D, d_x, tx.area, dia, tx.spacing, bx.area, cover + dia / 2.0, cover, m, m_ce, fcr, False)
           if tx is not None else None)
    gross_step(sheet, D, fcr)
    shown = [mid] + ([sup] if sup is not None else [])
    for p in shown:
        section_steps(sheet, p, dia)

    # ------------------------------------------------------------------ the strip and its loads
    one_way = bool(geo["one_way"])
    cont = 2 - long_disc  # continuous ends of the strip across the short span
    e1, e2 = inp.long_edge_1 == "continuous", inp.long_edge_2 == "continuous"
    coeffs = geo["coefficients"]

    def end(c: bool) -> Strip:
        return sup if c and sup is not None else mid  # a free end takes the middle's values (interpretation 223)

    def two_way_load(w: float) -> tuple[analysis.SpanLoad, float, float, float]:
        """The middle strip's load w_x and support moments (sagging positive) for a panel load w (interpretation 230)."""
        mp = coeffs["pos_x"] * w * L * L
        mn = (coeffs["neg_x"] or 0.0) * w * L * L
        m1, m2 = (mn if e1 else 0.0), (mn if e2 else 0.0)
        wx = 8.0 * (mp + (m1 + m2) / 2.0) / (L * L)
        return analysis.SpanLoad(wx), 0.0 - m1, 0.0 - m2, mp

    total_cases: list[tuple[str, State]]
    if one_way:
        n, idx = {0: (1, 0), 1: (3, 0), 2: (5, 2)}[cont]
        left, right = (mid, mid) if n == 1 else ((mid, end(True)) if idx == 0 else (end(True), end(True)))
        spans_m = [L] * n
        strip_name = ("a simply supported span", "the end span of three equal spans", "the middle span of five equal spans")[cont]
        sheet.step(f"{REF}, Cl. 22.4.1, Cl. 22.5", f"One-way strip, {CONTINUITY[cont]}: analysed as {strip_name}, effective span {_n(lx, 0)} mm"
                   + (", under the imposed load on all spans, alternate spans and adjacent pairs; three-moment equation, no redistribution"
                      if n > 1 else ""), "", "", "", "")

        def analyse(w_on: list[float], e: float, lt: bool) -> tuple[State, list[float]]:
            loads = [analysis.SpanLoad(w) for w in w_on]
            ms = analysis.support_moments_loads(spans_m, loads) if n > 1 else [0.0, 0.0]
            return span_state(loads[idx], L, ms[idx], ms[idx + 1], mid, left, right, e, lt), ms

        if n == 1:
            total_cases = [("the whole load", analyse([g + q], e_c, False)[0])]
        else:
            total_cases = [(name, analyse([ld.udl for ld in loads], e_c, False)[0])
                           for name, loads in analysis.arrangements([analysis.SpanLoad(g)] * n, [analysis.SpanLoad(q)] * n)]
        dead_s, ms_dead = analyse([g] * n, e_c, False)
        perm_s, ms_perm = analyse([wp] * n, e_c, False)
        perm_lt, _ = analyse([wp] * n, e_ce, True)
        if n > 1:
            sheet.step("Elastic analysis", "Support moments under the dead load, left to right (hogging negative), kN m/m", "M_g",
                       ", ".join(_n(x) for x in ms_dead), "", "")
            sheet.step("Elastic analysis", "Support moments under the permanent load, kN m/m", "M_p", ", ".join(_n(x) for x in ms_perm), "", "")
    else:
        strip_name = "the short span's middle strip"
        table = geo["table"]
        coef = (f"alpha_x+ = {coeffs['pos_x']:.4f}" + (f", alpha_x- = {coeffs['neg_x']:.4f} at {cont} continuous long edge{'s' if cont > 1 else ''}"
                                                       if cont and coeffs["neg_x"] is not None else ""))
        sheet.step(f"{REF}, Annex D, Table {table}", "Two-way panel: the short span's middle strip, carrying the load w_x that with the "
                   f"panel's support moments gives its span moment ({coef}); the long span is not calculated",
                   "w_x l_x^2 / 8 = M_x+ + (M_1 + M_2)/2", "", "", "")
        for label, w in (("total service load", g + q), ("dead load", g), ("permanent load", wp)):
            ld, ml, mr, mp = two_way_load(w)
            sheet.step(f"{REF}, Annex D, Table {table}", f"Middle strip, {label} (w = {_n(w, 3)} kN/m2): span moment {_n(mp, 3)} and support moments "
                       f"({_n(0.0 - ml, 3)}, {_n(0.0 - mr, 3)}) kN m/m", "w_x = 8 (M_x+ + (M_1 + M_2)/2) / l_x^2",
                       f"8 x ({_n(mp, 3)} + ({_n(0.0 - ml, 3)} + {_n(0.0 - mr, 3)})/2) / {_n(L, 3)}^2", ld.udl, "kN/m", 3)
        ld, ml, mr, _ = two_way_load(g + q)
        total_cases = [("the whole load on the panel", span_state(ld, L, ml, mr, mid, end(e1), end(e2), e_c, False))]
        ld, ml, mr, _ = two_way_load(g)
        dead_s = span_state(ld, L, ml, mr, mid, end(e1), end(e2), e_c, False)
        ld, ml, mr, _ = two_way_load(wp)
        perm_s = span_state(ld, L, ml, mr, mid, end(e1), end(e2), e_c, False)
        perm_lt = span_state(ld, L, ml, mr, mid, end(e1), end(e2), e_ce, True)

    out = deflection(sheet, mat, who="Strip", L=L, mid=mid, cont=cont, total_cases=total_cases, dead_s=dead_s, perm_s=perm_s, perm_lt=perm_lt)

    # ------------------------------------------------------------------ crack widths (interpretation 232)
    w = g + q
    if one_way and cont == 0:
        moments = {"bottom_x": (w * L * L / 8.0, "w l_x^2 / 8", f"{_n(w, 3)} x {_n(L, 3)}^2 / 8")}
    elif one_way:
        (cd, cl), (nd, nl) = coeffs["pos"], coeffs["neg"]
        moments = {"bottom_x": ((cd * g + cl * q) * L * L, "(c_d g_k + c_l q_k) l_x^2", f"({cd:.4f} x {_n(g, 3)} + {cl:.4f} x {_n(q, 3)}) x {_n(L, 3)}^2"),
                   "top_x_cont": ((nd * g + nl * q) * L * L, "(c_d g_k + c_l q_k) l_x^2", f"({nd:.4f} x {_n(g, 3)} + {nl:.4f} x {_n(q, 3)}) x {_n(L, 3)}^2")}
    else:
        moments = {}
        for key, ck in (("bottom_x", "pos_x"), ("top_x_cont", "neg_x"), ("bottom_y", "pos_y"), ("top_y_cont", "neg_y")):
            if coeffs[ck] is not None and key in bars:
                moments[key] = (coeffs[ck] * w * L * L, "alpha w l_x^2", f"{coeffs[ck]:.4f} x {_n(w, 3)} x {_n(L, 3)}^2")
    sections: dict[str, Strip] = {"bottom_x": mid}
    if sup is not None:
        sections["top_x_cont"] = sup
    if "bottom_y" in moments:
        by = bars["bottom_y"]
        sections["bottom_y"] = strip("middle of the long span", D, d_y, by.area, dia, by.spacing, 0.0, 0.0, cover + dia, m, m_ce, fcr, True)
        ty = bars.get("top_y_cont")
        if ty is not None and "top_y_cont" in moments:
            sections["top_y_cont"] = strip("continuous short edge", D, d_y, ty.area, dia, ty.spacing, by.area, cover + 1.5 * dia, cover + dia,
                                           m, m_ce, fcr, False)
    labels = {"bottom_x": "Short span, bottom at mid-span", "top_x_cont": "Short span, top over the continuous long edges",
              "bottom_y": "Long span, bottom at mid-span", "top_y_cont": "Long span, top over the continuous short edges"}
    w_lim, why = svc.crack_width_limit(inp.exposure, inp.cracks_harmful, cover)
    sheet.step("Annex F", "Crack widths at the design moments under the service loads (factor 1.0), short-term cracked sections of a metre "
               "strip, midway between the bars of the outer layer of each face (the farthest point of the face from a bar)", "", "", "", "")
    ref = f"{REF}, Table 12" if one_way and cont else f"{REF}, Annex D" if not one_way else "Statics"
    cracks = [crack(sheet, mat, key=key, title=labels[key], p=sections[key], moment=moment, eq=eq, sub=sub, ref=ref, fy=fy, w_lim=w_lim, why=why)
              for key, (moment, eq, sub) in moments.items()]
    return {
        "method": "calculated", "strip": strip_name, **mat.record(),
        "sections": {p.where: section_record(p) for p in shown}, **out,
        "cracks": cracks, "w_limit": round(w_lim, 5), "w_max": max(c["w"] for c in cracks),
    }
