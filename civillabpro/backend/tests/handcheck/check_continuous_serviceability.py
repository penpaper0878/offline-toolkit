#!/usr/bin/env python3
"""Independent hand check of the continuous beam's calculated deflection and crack width (STR-068).

Written from the text of IS 456:2000, Annex C and Annex F, as commonly published, not from the engine, and by a
different route wherever one exists:

  * the service moments by moment distribution (Hardy Cross, check_continuous_elastic.py's), the arrangements of
    Cl. 22.4.1 with each cantilever loaded and not (engine: the three-moment equation);
  * the gross and cracked sections by strips through the depth, the neutral axis by bisection and z from the resultant
    of the elastic compression (check_beam_serviceability.py's; engine: closed forms);
  * the fixed-end moments for k_2 as the moment distribution's (engine: its own closed forms);
  * the greatest sagging moment by statics on a fine grid refined by golden section (engine: the zero of the shear);
  * every deflection by virtual work, the integral of M m / (E I) along the span with m from a unit load at the point,
    by Simpson's rule between the kinks, and the point of greatest deflection by golden section (engine: the closed
    forms of a span with end moments, a scan and ternary search);
  * a cantilever's tip: its own deflection by virtual work, and the rotation of the span beside it from a unit couple
    at the support, carried to the tip (engine: closed forms);
  * the crack width at every point of the tension face in 0.25 mm steps, a_cr the least distance to any tension bar of
    either layer (engine: the corner and midway between bars of the outer layer);
  * the service loads, E_c, f_cr, theta, k_1, k_3, k_4 and the limits of Cl. 23.2 and 35.3.2 recomputed.

The bars are the engine's choice (the flexural hand check confirms them); everything after is recomputed.

Run:  python tests/handcheck/check_continuous_serviceability.py
Last line on success:  OK: n values of m cases agree ... (exit code 0)
"""

from __future__ import annotations

import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from check_beam_serviceability import ES, cracked, gross, i_eff, simpson  # noqa: E402  (strips and bisection, by hand)
from check_continuous_elastic import BASE, Hand, by_statics, distribute, fem, flange_width, spans  # noqa: E402  (Hardy Cross)

from app.modules.structural.domain.continuous_beam import ContinuousBeamInput, design_continuous_beam  # noqa: E402

CALC = dict(serviceability="calculated")
COVER = {"mild": 20, "moderate": 30, "severe": 45, "very_severe": 50, "extreme": 75}
K1 = ((0.5, 0.0), (0.6, 0.03), (0.7, 0.08), (0.8, 0.16), (0.9, 0.30), (1.0, 0.50), (1.1, 0.73), (1.2, 0.91), (1.3, 0.97), (1.4, 1.0))  # Table 25
CREEP = {7: 2.2, 28: 1.6, 365: 1.1}  # Cl. 6.2.5.1
K3 = {0: 0.125, 1: 0.086, 2: 0.063}  # Annex C-3, by the number of continuous ends
GOLD = (math.sqrt(5.0) - 1.0) / 2.0

CASES: list[tuple[str, dict]] = [
    ("the worked example", {}),
    ("Tables 12 and 13", dict(analysis="coefficients")),
    ("a right cantilever with a load at its tip", dict(cantilever_right_mm=1500.0, cantilever_right_tip_kn=15.0)),
    ("a left cantilever, imposed point loads", dict(cantilever_left_mm=1800.0, point_loads=[dict(span=1, distance_mm=2500.0, dead_kn=0.0, live_kn=50.0),
                                                                                              dict(span=3, distance_mm=1500.0, dead_kn=20.0, live_kn=30.0)])),
    ("both cantilevers, moments at the faces", dict(cantilever_left_mm=1200.0, cantilever_right_mm=1500.0, support_moments_at="faces")),
    ("T-beam floor", dict(section="t_beam", flange_thickness_mm=125, flange_width_mm=3000, span_table=spans(6000, 6500, 5500, dl=35, ll=20),
                          point_loads=[])),
    ("L-beam, l_0 entered", dict(section="l_beam", width_mm=250, depth_mm=450, flange_thickness_mm=120, flange_width_mm=1200, l0_mm=3500,
                                 span_table=spans(4500, 5000, 4500, dl=20, ll=10), point_loads=[])),
    ("a deeper middle span: a section each side of its supports", dict(section_table=[dict(span=2, width_mm=300, depth_mm=650)])),
    ("long spans that fail by calculation", dict(span_table=spans(8000, 9000, 8000, dl=30, ll=15), depth_mm=550, point_loads=[])),
    ("severe exposure, cracks harmful", dict(exposure="severe", fck=30, cracks_harmful=True)),
    ("loaded at 7 days, 60 percent sustained, no shrinkage", dict(age_at_loading_days=7, sustained_live_share=0.6, shrinkage_microstrain=0)),
    ("loaded at a year, nothing sustained", dict(age_at_loading_days=365, sustained_live_share=0.0)),
    ("two spans", dict(span_table=spans(5500, 4000), point_loads=[])),
    ("a short middle span between long ones", dict(span_table=spans(7000, 3000, 7000), point_loads=[], depth_mm=600)),
    ("five spans on wide supports", dict(span_table=spans(4000, 6000, 5000, 6000, 4000), support_width_mm=600, point_loads=[], depth_mm=600)),
    ("Fe 415, M30, a light T-beam", dict(fy=415, fy_stirrup=415, fck=30, section="t_beam", flange_thickness_mm=110, flange_width_mm=2000,
                                         span_table=spans(5000, 5000, 5000, dl=10, ll=5), point_loads=[])),
]


# ----------------------------------------------------------------------------- by hand


def table_k1(k2: float) -> float:
    if k2 <= K1[0][0]:
        return 0.0
    for (a, ya), (b, yb) in zip(K1, K1[1:], strict=False):
        if k2 <= b:
            return ya + (yb - ya) * (k2 - a) / (b - a)
    return 1.0


def golden_max(f, lo: float, hi: float, iters: int = 80) -> float:
    a, b = lo, hi
    c, d = b - GOLD * (b - a), a + GOLD * (b - a)
    fc, fd = f(c), f(d)
    for _ in range(iters):
        if fc < fd:
            a, c, fc = c, d, fd
            d = a + GOLD * (b - a)
            fd = f(d)
        else:
            b, d, fd = d, c, fc
            c = b - GOLD * (b - a)
            fc = f(c)
    return (a + b) / 2.0


def moment(L: float, w: float, pts: list, ml: float, mr: float, x: float) -> float:
    return by_statics(ml, mr, L, w, pts, x)[0]


def greatest_sag(L: float, w: float, pts: list, ml: float, mr: float) -> float:
    def f(x: float) -> float:
        return moment(L, w, pts, ml, mr, x)
    n = 2000
    xs = [L * k / n for k in range(n + 1)] + [a for a, _ in pts]
    xb = max(xs, key=f)
    xg = golden_max(f, max(0.0, xb - L / n), min(L, xb + L / n))
    return max(f(xb), f(xg))


def pieces(L: float, pts: list, *extra: float) -> list[tuple[float, float]]:
    cuts = sorted({0.0, L, *extra, *(a for a, _ in pts if 0.0 < a < L)})
    return [(a, b) for a, b in zip(cuts, cuts[1:], strict=False) if b > a]


def vw_deflection(L: float, w: float, pts: list, ml: float, mr: float, xi: float) -> float:
    """Virtual work: E I y at xi (kN m3, down positive), m from a unit load at xi on the span simply supported."""
    def mbar(x: float) -> float:
        return x * (L - xi) / L if x <= xi else xi * (L - x) / L
    return sum(simpson(lambda x: moment(L, w, pts, ml, mr, x) * mbar(x), a, b, 8) for a, b in pieces(L, pts, xi))


def vw_slope(L: float, w: float, pts: list, ml: float, mr: float, right: bool) -> float:
    """Virtual work with a unit couple at a support: E I dy/dx there (kN m2; y down, x to the right)."""
    if right:
        return -sum(simpson(lambda x: moment(L, w, pts, ml, mr, x) * x / L, a, b, 8) for a, b in pieces(L, pts))
    return sum(simpson(lambda x: moment(L, w, pts, ml, mr, x) * (1.0 - x / L), a, b, 8) for a, b in pieces(L, pts))


def ybar(g: dict, gap: float, cover: float, dst: float) -> float:
    y1 = cover + dst + g["dia"] / 2.0
    ys = [y1 + k * (g["dia"] + gap) for k in range(len(g["layers"]))]
    return sum(n * y for n, y in zip(g["layers"], ys, strict=True)) / sum(g["layers"])


def area(g: dict) -> float:
    return g["count"] * math.pi * g["dia"] ** 2 / 4.0


def props(b: float, D: float, bf: float | None, df: float, sagging: bool, ast: float, asc: float, d: float, dc: float, m: float, mce: float,
          fcr: float) -> dict:
    i_g, yc = gross(b, D, bf or b, df if bf else 0.0)
    y_t = D - yc if sagging else yc
    flange_comp = bool(bf) and sagging
    sec = dict(bw=b, bc=bf if flange_comp else b, dfc=df if flange_comp else 0.0, d=d, dc=dc, asc=asc, ast=ast)
    return dict(b=b, bc=sec["bc"], D=D, d=d, ast=ast, asc=asc, i_gr=i_g, y_t=y_t, m_r=fcr * i_g / y_t, st=cracked(sec, m), lt=cracked(sec, mce),
                sagging=sagging)


def elastic_view(s: dict) -> dict:
    """The coefficient method's beam as the per-span pipeline reads it: spans rows of the one span and loads."""
    if s["analysis"] != "coefficients":
        return s
    row = dict(clear_span_mm=s["clear_span_mm"], dead_load_kn_m=s["dead_load_kn_m"], live_load_kn_m=s["live_load_kn_m"])
    return dict(s, span_table=[row] * s["spans"], support_table=[], section_table=[], point_loads=[], redistribution_pct=0.0,
                support_moments_at="centre", cantilever_left_mm=0.0, cantilever_right_mm=0.0)


def hand(params: dict, res: dict) -> tuple[dict, list[tuple[str, bool]]]:
    s = elastic_view(dict(BASE, **CALC, **params))
    n = len(s["span_table"])
    h = Hand(dict(s, load_factor=1.0), [0.0] * (n + 1))  # the service loads: Table 18, factor 1.0
    rf = res["reinforcement"]
    cover = s["clear_cover_mm"] or COVER[s["exposure"]]
    dst = s["stirrup_dia_mm"]
    fck, fy = float(s["fck"]), float(s["fy"])
    ec, fcr = 5000.0 * math.sqrt(fck), 0.7 * math.sqrt(fck)
    m = ES / ec
    theta = CREEP[s["age_at_loading_days"]]
    ece = ec / (1.0 + theta)
    mce = ES / ece
    psi = s["sustained_live_share"]
    eps = s["shrinkage_microstrain"] * 1e-6
    out: dict[str, float] = {"e_c": ec, "m": m, "fcr": fcr, "theta": theta, "e_ce": ece, "m_ce": mce}
    verdicts: list[tuple[str, bool]] = []
    for i in range(n):
        out[f"l_{i + 1}"] = h.l[i]

    # ---------------------------------------------------------------- sections
    mids = []
    for i in range(n):
        sp = rf["span"][i]
        b, D = h.b[i], h.D[i]
        d = D - ybar(sp["bottom"], sp["gap"], cover, dst)
        out[f"d_span_{i + 1}"] = d
        dc = cover + dst + sp["top"]["dia"] / 2.0 if len(sp["top"]["layers"]) == 1 else res["data"]["span"][i]["d_c"]
        bf = flange_width(s, h.l[i], b)
        mids.append(props(b, D, bf, s["flange_thickness_mm"], True, area(sp["bottom"]), area(sp["top"]), d, dc, m, mce, fcr) | {
            "where": f"span {i + 1}", "group": sp["bottom"], "gap": sp["gap"]})
    tops = [j for j in range(n + 1) if 0 < j < n or j in h.cant]
    sup: dict[tuple[int, int], dict] = {}
    for j in tops:
        top = rf["support"][j]
        ks = [k for k in (j - 1, j) if 0 <= k < n]
        light = min(ks, key=lambda k: area(rf["span"][k]["bottom"]))  # the lighter bottom bars reach into the support from both sides
        comp = rf["span"][light]
        two = len({(h.b[k], h.D[k], flange_width(s, h.l[k], h.b[k])) for k in ks}) > 1  # the gross sections differ
        for k in ks:
            d = h.D[k] - ybar(top["top"], top["gap"], cover, dst)
            out[f"d_s{j + 1}_{k + 1}"] = d
            sup[(j, k)] = props(h.b[k], h.D[k], flange_width(s, h.l[k], h.b[k]), s["flange_thickness_mm"], False, area(top["top"]),
                                area(comp["bottom"]), d, ybar(comp["bottom"], comp["gap"], cover, dst), m, mce, fcr) | {
                "where": f"support {j + 1}" + (f" (span {k + 1} side)" if two else ""), "group": top["top"], "gap": top["gap"]}
    for p in [*mids, *sup.values()]:
        w = p["where"]
        out |= {f"{w}:i_gr": p["i_gr"], f"{w}:y_t": p["y_t"], f"{w}:m_r": p["m_r"] / 1e6, f"{w}:x": p["st"][0], f"{w}:i_r": p["st"][1],
                f"{w}:z": p["st"][2], f"{w}:x_lt": p["lt"][0], f"{w}:i_r_lt": p["lt"][1], f"{w}:z_lt": p["lt"][2]}

    # ---------------------------------------------------------------- loads and moments
    states = [(a, b) for a in ((True, False) if 0 in h.cant else (False,)) for b in ((True, False) if n in h.cant else (False,))]
    cases = [(loads, ms, states[k % len(states)]) for k, (loads, ms) in enumerate(h.cases)]

    def cant_m(j: int, share: float, x_mm: float | None = None) -> float:
        c = h.cant[j]
        x = (c["L"] if x_mm is None else x_mm) / 1000.0
        return (c["wd"] + share * c["wl"]) * x * x / 2.0 + c["P"] * x

    def ends(share: float) -> tuple[float, float]:
        return (-cant_m(0, share) if 0 in h.cant else 0.0, -cant_m(n, share) if n in h.cant else 0.0)
    dead = h.dead
    perm = [(dw + psi * lw, dp + [(a, psi * p) for a, p in lp]) for (dw, dp), (lw, lp) in zip(h.dead, h.live, strict=True)]
    ms_dead = distribute(h.Lm, dead, ends(0.0), h.I)
    ms_perm = distribute(h.Lm, perm, ends(psi), h.I)
    for j in range(n + 1):
        out[f"ms_dead_{j}"], out[f"ms_perm_{j}"] = ms_dead[j], ms_perm[j]

    def state(i: int, load: tuple, ml: float, mr: float, e: float, lt: bool) -> dict:
        L, (w, pts) = h.Lm[i], load
        fl, fr_ = fem(L, w, pts)
        mf = -fl + fr_
        k2 = (-ml - mr) / mf if mf > 0 else 0.0
        k1 = table_k1(k2)
        left, right = sup.get((i, i), mids[i]), sup.get((i + 1, i), mids[i])
        c = "lt" if lt else "st"

        def wt(key: str, idx: int | None = None) -> float:
            def val(p: dict) -> float:
                return p[key] if idx is None else p[key][idx]
            return k1 * (val(left) + val(right)) / 2.0 + (1.0 - k1) * val(mids[i])
        i_gr, i_r, m_r = wt("i_gr"), wt(c, 1), wt("m_r")
        m0 = greatest_sag(L, w, pts, ml, mr)
        x, _, z = mids[i][c]
        ie = i_gr if m0 <= 0 else i_eff(i_r, i_gr, m_r, m0 * 1e6, z, mids[i]["d"], x, mids[i]["b"], mids[i]["bc"])
        return dict(k2=k2, k1=k1, i_gr=i_gr, i_r=i_r, m_r=m_r / 1e6, m0=m0, i_eff=ie, e=e, L=L, w=w, pts=pts, ml=ml, mr=mr)

    def defl(st: dict, x: float) -> float:
        return vw_deflection(st["L"], st["w"], st["pts"], st["ml"], st["mr"], x) * 1e12 / (st["e"] * st["i_eff"])

    def greatest(st: dict) -> tuple[float, float]:
        L = st["L"]
        steps = 200
        xs = [L * k / steps for k in range(steps + 1)]
        xb = max(xs, key=lambda x: defl(st, x))
        xg = golden_max(lambda x: defl(st, x), max(0.0, xb - L / steps), min(L, xb + L / steps))
        return defl(st, xg), xg

    # ---------------------------------------------------------------- spans
    short = [[state(i, loads[i], ms[i], ms[i + 1], ec, False) for i in range(n)] for loads, ms, _ in cases]
    for i in range(n):
        tag = f"span_{i + 1}"
        g = [greatest(row[i]) for row in short]
        worst = max(range(len(cases)), key=lambda k: g[k][0])
        a_i, x = g[worst]
        st_t = short[worst][i]
        st_g = state(i, dead[i], ms_dead[i], ms_dead[i + 1], ec, False)
        st_p = state(i, perm[i], ms_perm[i], ms_perm[i + 1], ec, False)
        st_l = state(i, perm[i], ms_perm[i], ms_perm[i + 1], ece, True)
        a_g, a_ip, a_icc = defl(st_g, x), defl(st_p, x), defl(st_l, x)
        for name, st, a in (("total", st_t, a_i), ("dead", st_g, a_g), ("perm", st_p, a_ip), ("perm_lt", st_l, a_icc)):
            for k in ("k2", "k1", "i_gr", "i_r", "m_r", "m0", "i_eff"):
                out[f"{tag}:{name}:{k}"] = st[k]
            out[f"{tag}:{name}:a"] = a
        mid = mids[i]
        pt, pc = 100.0 * mid["ast"] / (mid["b"] * mid["d"]), 100.0 * mid["asc"] / (mid["b"] * mid["d"])
        p = pt - pc
        k4 = 0.0 if p <= 0 else min((0.72 if p < 1.0 else 0.65) * p / math.sqrt(pt), 1.0)
        k3 = K3[(i in tops) + (i + 1 in tops)]
        a_cs = k3 * k4 * eps / mid["D"] * h.l[i] ** 2
        a_cc = a_icc - a_ip
        a_total, a_after = a_i + a_cs + a_cc, a_cs + a_cc + a_i - a_g
        lim_a, lim_b = h.l[i] / 250.0, min(h.l[i] / 350.0, 20.0)
        out |= {f"{tag}:x": x, f"{tag}:pt": pt, f"{tag}:pc": pc, f"{tag}:k4": k4, f"{tag}:k3": k3, f"{tag}:a_cs": a_cs, f"{tag}:a_cc": a_cc,
                f"{tag}:a_total": a_total, f"{tag}:a_after": a_after, f"{tag}:limit_total": lim_a, f"{tag}:limit_after": lim_b}
        verdicts += [(f"deflection_{i + 1}", a_total <= lim_a), (f"deflection_after_{i + 1}", a_after <= lim_b)]

    # ---------------------------------------------------------------- cantilevers
    for j in h.cant:
        adj = 0 if j == 0 else n - 1
        cp = sup[(j, adj)]
        c = h.cant[j]
        right = j == n
        tag = "left" if j == 0 else "right"

        def tip(share: float, st: dict, lt: bool, e: float, cp: dict = cp, c: dict = c, right: bool = right, j: int = j) -> tuple[float, ...]:
            mc = cant_m(j, share)
            x, i_r, z = cp["lt" if lt else "st"]
            ic = i_eff(i_r, cp["i_gr"], cp["m_r"], mc * 1e6, z, cp["d"], x, cp["b"], cp["bc"])
            lm = c["L"] / 1000.0
            own = simpson(lambda t: ((c["wd"] + share * c["wl"]) * t * t / 2.0 + c["P"] * t) * t, 0.0, lm, 8) * 1e12 / (e * ic)
            slope = vw_slope(st["L"], st["w"], st["pts"], st["ml"], st["mr"], right) * 1e9 / (st["e"] * st["i_eff"])
            rot = (slope if right else -slope) * c["L"]
            return own + rot, own, rot, ic
        tips = [tip(1.0 if (cs[0] if j == 0 else cs[1]) else 0.0, short[k][adj], False, ec) for k, (_, _, cs) in enumerate(cases)]
        a_i, own, rot, ic = max(tips, key=lambda t: t[0])
        a_g = tip(0.0, state(adj, dead[adj], ms_dead[adj], ms_dead[adj + 1], ec, False), False, ec)[0]
        a_ip = tip(psi, state(adj, perm[adj], ms_perm[adj], ms_perm[adj + 1], ec, False), False, ec)[0]
        a_icc = tip(psi, state(adj, perm[adj], ms_perm[adj], ms_perm[adj + 1], ece, True), True, ece)[0]
        pt, pc = 100.0 * cp["ast"] / (cp["b"] * cp["d"]), 100.0 * cp["asc"] / (cp["b"] * cp["d"])
        p = pt - pc
        k4 = 0.0 if p <= 0 else min((0.72 if p < 1.0 else 0.65) * p / math.sqrt(pt), 1.0)
        a_cs = 0.5 * k4 * eps / cp["D"] * c["L"] ** 2
        a_cc = a_icc - a_ip
        a_total, a_after = a_i + a_cs + a_cc, a_cs + a_cc + a_i - a_g
        lim_a, lim_b = c["L"] / 250.0, min(c["L"] / 350.0, 20.0)
        out |= {f"{tag}:a_i": a_i, f"{tag}:own": own, f"{tag}:rotation": rot, f"{tag}:i_eff": ic, f"{tag}:a_i_dead": a_g, f"{tag}:a_i_perm": a_ip,
                f"{tag}:a_icc": a_icc, f"{tag}:a_cc": a_cc, f"{tag}:pt": pt, f"{tag}:pc": pc, f"{tag}:k4": k4, f"{tag}:a_cs": a_cs,
                f"{tag}:a_total": a_total, f"{tag}:a_after": a_after, f"{tag}:limit_total": lim_a, f"{tag}:limit_after": lim_b}
        key = "cl" if j == 0 else "cr"
        verdicts += [(f"deflection_{key}", a_total <= lim_a), (f"deflection_after_{key}", a_after <= lim_b)]

    # ---------------------------------------------------------------- crack widths
    cmin = cover + dst
    if s["exposure"] in ("severe", "very_severe", "extreme"):
        w_lim = min(0.004 * cmin, 0.2)
    else:
        w_lim = 0.2 if s["cracks_harmful"] else 0.3
    out["w_limit"] = w_lim

    def crack(key: str, p: dict, mom: float, w: str) -> None:
        x, i_r, _ = p["st"]
        fs = m * mom * 1e6 * (p["d"] - x) / i_r
        eps_s = fs / ES
        eps1 = eps_s * (p["D"] - x) / (p["d"] - x)
        eps_m = eps1 - p["b"] * (p["D"] - x) ** 2 / (3.0 * ES * p["ast"] * (p["d"] - x))
        g, dia = p["group"], p["group"]["dia"]
        cx = cmin + dia / 2.0
        bars = []
        for k, nb in enumerate(g["layers"]):
            y = cx + k * (dia + p["gap"])
            bars += [(p["b"] / 2.0, y)] if nb == 1 else [(cx + t * (p["b"] - 2.0 * cx) / (nb - 1), y) for t in range(nb)]
        best, a0 = 0.0, None
        for k in range(int(p["b"] / 0.25) + 1):
            px = min(k * 0.25, p["b"])
            acr = min(math.hypot(px - bx, by) for bx, by in bars) - dia / 2.0
            a0 = acr if a0 is None else a0
            if eps_m > 0:
                best = max(best, 3.0 * acr * eps_m / (1.0 + 2.0 * (acr - cmin) / (p["D"] - x)))
        out.update({f"{w}:moment": mom, f"{w}:fs": fs, f"{w}:eps_s": eps_s, f"{w}:eps_m": eps_m, f"{w}:a_cr_corner": a0, f"{w}:w": best})
        verdicts.extend([(f"steel_strain_{key}", eps_s <= 0.8 * fy / ES), (f"crack_width_{key}", best <= w_lim + 1e-9)])

    for i in range(n):
        crack(f"span_{i + 1}", mids[i], max(greatest_sag(h.Lm[i], *loads[i], ms[i], ms[i + 1]) for loads, ms, _ in cases), f"span {i + 1}")

    def hogging(j: int, k: int) -> float:
        best = 0.0
        for loads, ms, cs in cases:
            if s["support_moments_at"] == "faces":
                xf = (h.off[k] + h.lc[k]) / 1000.0 if k == j - 1 else h.off[k] / 1000.0
                best = max(best, -moment(h.Lm[k], *loads[k], ms[k], ms[k + 1], xf))
                if j in h.cant:
                    best = max(best, cant_m(j, 1.0 if (cs[0] if j == 0 else cs[1]) else 0.0, h.cant[j]["lc"]))
            else:
                best = max(best, -ms[j])
        return best
    for j in tops:
        ks = [k for k in (j - 1, j) if 0 <= k < n]
        if len({(h.b[k], h.D[k]) for k in ks}) > 1:
            for k in ks:
                crack(f"s{j + 1}_span_{k + 1}", sup[(j, k)], hogging(j, k), f"support {j + 1} (span {k + 1} side)")
        else:
            crack(f"s{j + 1}", sup[(j, ks[0])], max(hogging(j, k) for k in ks), f"support {j + 1}")
    return out, verdicts


def engine_values(res: dict) -> dict[str, float]:
    sv = res["data"]["serviceability"]
    out: dict[str, float] = {k: sv[k] for k in ("e_c", "m", "fcr", "theta", "e_ce", "m_ce", "w_limit")}
    rf = res["reinforcement"]
    for i, sp in enumerate(rf["span"]):
        out[f"l_{i + 1}"] = sp["l"]
        out[f"d_span_{i + 1}"] = sp["d"]
    for j, sp in enumerate(rf["support"]):
        if sp is None:
            continue
        if j > 0:
            out[f"d_s{j + 1}_{j}"] = sp["d_left"]
        if j < len(rf["span"]):
            out[f"d_s{j + 1}_{j + 1}"] = sp["d_right"]
    for j, (a, b) in enumerate(zip(sv["ms_dead"], sv["ms_perm"], strict=True)):
        out[f"ms_dead_{j}"], out[f"ms_perm_{j}"] = a, b
    for w, p in sv["sections"].items():
        for k, v in p.items():
            out[f"{w}:{k}"] = v
    for i, sp in enumerate(sv["spans"]):
        tag = f"span_{i + 1}"
        for name in ("total", "dead", "perm", "perm_lt"):
            for k, v in sp[name].items():
                out[f"{tag}:{name}:{k}"] = v
        for k in ("x", "pt", "pc", "k4", "k3", "a_cs", "a_cc", "a_total", "a_after", "limit_total", "limit_after"):
            out[f"{tag}:{k}"] = sp[k]
    for tag, c in sv["cantilevers"].items():
        for k, v in c.items():
            if k != "case":
                out[f"{tag}:{k}"] = v
    for c in sv["cracks"]:
        for k in ("moment", "fs", "eps_s", "eps_m", "a_cr_corner", "w"):
            out[f"{c['where']}:{k}"] = c[k]
    return out


# Relative tolerance by quantity: strips, Simpson's rule and golden section against closed forms; the face scan in 0.25 mm steps.
TOL = {"w": 2e-4}
DEFAULT_TOL = 2e-5


def main() -> int:
    bad: list[str] = []
    count = 0
    flavours: set[str] = set()
    for name, params in CASES:
        res = design_continuous_beam(ContinuousBeamInput(**dict(BASE, **CALC, **params)))
        if res["status"] == "stopped" or res["data"].get("serviceability") is None:
            bad.append(f"{name}: no serviceability data ({res.get('stop_message')})")
            continue
        h, verdicts = hand(params, res)
        e = engine_values(res)
        for k in sorted(set(h) | set(e)):
            if k not in e or k not in h:
                bad.append(f"{name}: {k} only in the {'hand check' if k in h else 'engine'}")
                continue
            q = k.rsplit(":", 1)[-1]
            if q == "x":
                ok = math.isclose(e[k], h[k], abs_tol=2e-5) if k.startswith("span_") else math.isclose(e[k], h[k], rel_tol=DEFAULT_TOL, abs_tol=6e-6)
            elif q in ("eps_s", "eps_m"):
                ok = math.isclose(e[k], h[k], rel_tol=DEFAULT_TOL, abs_tol=1e-10)
            else:
                # the engine keeps five decimals of most quantities: half a unit in the last place is allowed besides the relative tolerance
                ok = math.isclose(e[k], h[k], rel_tol=TOL.get(q, DEFAULT_TOL), abs_tol=6e-6)
            if not ok:
                bad.append(f"{name}: {k} engine {e[k]} hand {h[k]}")
            count += 1
        checks = {c["id"]: c for sec in res["sheet"]["sections"] for c in sec["items"] if "op" in c}
        for cid, ok in verdicts:
            if cid not in checks:
                bad.append(f"{name}: check {cid} missing")
            elif checks[cid]["ok"] != ok:
                bad.append(f"{name}: check {cid} engine {checks[cid]['ok']} hand {ok}")
            count += 1
        if any(c["ref"].endswith("23.2.1") for c in checks.values()):
            bad.append(f"{name}: the span/depth rule is still a check")
        flavours.add("fails" if not all(ok for _, ok in verdicts) else "passes")
        for k, v in h.items():
            if k.endswith(":k1"):
                flavours.add("k1 = 0" if v == 0 else "k1 = 1" if v == 1 else "0 < k1 < 1")
            if k.endswith(":i_eff") and ":span_" not in k and k.startswith("span_"):
                base = k.rsplit(":", 1)[0]
                flavours.add("I_gr,e governs" if math.isclose(v, h[f"{base}:i_gr"]) else "I_r,e governs" if math.isclose(v, h[f"{base}:i_r"])
                             else "the formula governs")
        flavours.update(f for f, c in (("a cantilever", "right:a_i" in h or "left:a_i" in h),
                                       ("a section each side", any("side)" in k for k in h))) if c)
    for f in ("fails", "passes", "k1 = 0", "0 < k1 < 1", "I_gr,e governs", "I_r,e governs", "the formula governs", "a cantilever",
              "a section each side"):
        if f not in flavours:
            bad.append(f"no case shows: {f}")
    if bad:
        for line in bad:
            print("BAD", line)
        return 1
    print(f"OK: {count} values and verdicts of {len(CASES)} cases agree with the independent hand check (continuous beam: Annex C "
          "deflection with the weighting of Table 25, Annex F crack width).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
