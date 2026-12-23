#!/usr/bin/env python3
"""Independent hand check of the beam's calculated deflection and crack width (STR-018).

Written from the text of IS 456:2000, Annex C and Annex F, as commonly published, not from
the engine, and by a different route wherever one exists:

  * the gross section and the cracked section by strips through the depth (engine: closed forms);
  * the cracked neutral axis by bisection on the first moment of the transformed section
    (engine: the root of the quadratic in each case);
  * the lever arm z from the resultant of the elastic compressive stresses, taken about the
    tension steel (engine: z = I_r / [m A_st (d - x)]);
  * every deflection by virtual work, the integral of M m / (E I) along the span by Simpson's rule
    (engine: K M l^2 / (E I) with K = 5/48 or 1/4);
  * the shrinkage deflection by integrating its uniform curvature against the unit load's moment,
    which checks k_3 of Annex C-3 for the simple span (1/8) and the cantilever (1/2);
  * the crack width at every point of the tension face in 0.25 mm steps, a_cr the least distance to the
    surface of any tension bar of either layer, the greatest W_cr taken (engine: the corner and midway
    between bars of the outer layer only, so the scan also checks that those govern);
  * the service loads, E_c, f_cr, theta, k_4 and the limits of Cl. 23.2 and 35.3.2 recomputed.

The bars are the engine's choice (the flexural hand check confirms them); everything after is recomputed.

Run:  python tests/handcheck/check_beam_serviceability.py
Last line on success:  OK: n values of m cases agree ... (exit code 0)
"""

from __future__ import annotations

import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from app.modules.structural.domain.beam import BeamInput, design_beam  # noqa: E402

CALC = dict(serviceability="calculated")

CASES: list[tuple[str, dict]] = [
    ("the worked example", {}),
    ("long span, too flexible", dict(clear_span_mm=7500, width_mm=230, depth_mm=500, dead_load_kn_m=10, live_load_kn_m=6)),
    ("deep and lightly loaded: I_gr governs, uncracked", dict(clear_span_mm=3000, depth_mm=600, dead_load_kn_m=0, live_load_kn_m=0)),
    ("doubly reinforced", dict(width_mm=300, depth_mm=500, clear_span_mm=6000, support_width_mm=300, dead_load_kn_m=35, live_load_kn_m=22)),
    ("four legs, two layers", dict(width_mm=400, depth_mm=900, clear_span_mm=9000, support_width_mm=400, dead_load_kn_m=60, live_load_kn_m=40,
                                   fck=30, stirrup_legs=4)),
    ("cantilever", dict(support="cantilever", clear_span_mm=2000, width_mm=300, depth_mm=500, support_width_mm=300, dead_load_kn_m=15,
                        live_load_kn_m=10)),
    ("cantilever, loaded at 7 days, all imposed sustained", dict(support="cantilever", clear_span_mm=2500, width_mm=300, depth_mm=450,
                                                                support_width_mm=300, dead_load_kn_m=12, live_load_kn_m=8, age_at_loading_days=7,
                                                                sustained_live_share=1.0)),
    ("T-beam, neutral axis in the flange", dict(section="t_beam", width_mm=300, depth_mm=550, flange_thickness_mm=120, flange_width_mm=3000,
                                                clear_span_mm=6000, support_width_mm=300, dead_load_kn_m=30, live_load_kn_m=15)),
    ("isolated T, cracked axis in the web", dict(section="t_beam", width_mm=250, depth_mm=500, flange_thickness_mm=75, flange_width_mm=500,
                                                 isolated_flange=True, clear_span_mm=7000, support_width_mm=300, dead_load_kn_m=24,
                                                 live_load_kn_m=12, fck=20)),
    ("L-beam, a year to loading, no shrinkage", dict(section="l_beam", width_mm=230, depth_mm=500, flange_thickness_mm=125, flange_width_mm=1500,
                                                     clear_span_mm=5000, dead_load_kn_m=22, live_load_kn_m=10, age_at_loading_days=365,
                                                     shrinkage_microstrain=0)),
    ("T-beam cantilever (flange in tension)", dict(section="t_beam", support="cantilever", width_mm=300, depth_mm=500, flange_thickness_mm=120,
                                                   flange_width_mm=1200, clear_span_mm=2200, support_width_mm=300, dead_load_kn_m=20,
                                                   live_load_kn_m=10)),
    ("severe exposure (0.004 x cover)", dict(fy=550, fck=40, exposure="severe", width_mm=300, depth_mm=600, clear_span_mm=7000,
                                             dead_load_kn_m=25, live_load_kn_m=20)),
    ("cover entered, severe: 0.004 x cover below 0.2", dict(exposure="severe", clear_cover_mm=40, fck=30, width_mm=300, depth_mm=550,
                                                           clear_span_mm=6000, dead_load_kn_m=20, live_load_kn_m=12)),
    ("cracks harmful, 0.2 mm", dict(cracks_harmful=True, width_mm=250, depth_mm=450, clear_span_mm=5000, dead_load_kn_m=18, live_load_kn_m=10,
                                    fck=20, fy=415, fy_stirrup=415)),
    ("mild steel, nothing sustained", dict(fy=250, fy_stirrup=250, fck=20, exposure="mild", dead_load_kn_m=8, live_load_kn_m=5,
                                           sustained_live_share=0.0)),
    ("wide shallow", dict(width_mm=600, depth_mm=300, clear_span_mm=3000, dead_load_kn_m=20, live_load_kn_m=15)),
]

ES = 200_000.0  # Cl. 5.6.3
NSTRIP = 4000


def simpson(f, a: float, b: float, n: int = 2000) -> float:
    h = (b - a) / n
    s = f(a) + f(b)
    for i in range(1, n):
        s += (4 if i % 2 else 2) * f(a + i * h)
    return s * h / 3.0


def strips(y0: float, y1: float, n: int):
    """Midpoints and thickness of n strips from y0 to y1."""
    h = (y1 - y0) / n
    for i in range(n):
        yield y0 + (i + 0.5) * h, h


def width_at(y: float, bw: float, bf: float, df: float) -> float:
    """Width at depth y below the face that carries the flange (a rectangle: bf = bw)."""
    return bf if y < df else bw


def gross(bw: float, D: float, bf: float, df: float) -> tuple[float, float]:
    """(I about the centroid, centroid depth from the flange face) by strips, each part integrated alone."""
    parts = [(0.0, df, bf), (df, D, bw)] if df > 0 else [(0.0, D, bw)]
    a = q = 0.0
    for y0, y1, w in parts:
        for y, h in strips(y0, y1, NSTRIP):
            a += w * h
            q += w * h * y
    yc = q / a
    i = 0.0
    for y0, y1, w in parts:
        for y, h in strips(y0, y1, NSTRIP):
            i += w * h * ((y - yc) ** 2 + h * h / 12.0)
    return i, yc


def comp_width(y: float, s: dict) -> float:
    """Width of the compression zone at depth y below the compression face."""
    return width_at(y, s["bw"], s["bc"], s["dfc"])


def concrete_moments(x: float, s: dict) -> tuple[float, float, float]:
    """For concrete compressed over [0, x]: the area's first moment about the axis, its second moment, and
    the moment of the elastic compression (stress proportional to x - y) about the tension steel."""
    q = i = mc = 0.0
    cuts = sorted({0.0, min(s["dfc"], x), x}) if s["dfc"] > 0 else [0.0, x]
    for y0, y1 in zip(cuts, cuts[1:], strict=False):
        if y1 <= y0:
            continue
        for y, h in strips(y0, y1, NSTRIP):
            w = comp_width(y, s)
            q += w * h * (x - y)
            i += w * h * ((x - y) ** 2 + h * h / 12.0)
            mc += w * h * (x - y) * (s["d"] - y)
    return q, i, mc


def cracked(s: dict, m: float) -> tuple[float, float, float]:
    """(x, I_r, z) of the elastic cracked section: x by bisection on the transformed first moment."""
    def steel_k(x: float) -> float:
        return m - 1.0 if x > s["dc"] else m

    def unbalance(x: float) -> float:
        q, _, _ = concrete_moments(x, s)
        return q + steel_k(x) * s["asc"] * (x - s["dc"]) - m * s["ast"] * (s["d"] - x)

    lo, hi = 1e-6, s["d"] - 1e-6
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if unbalance(mid) > 0:
            hi = mid
        else:
            lo = mid
    x = (lo + hi) / 2.0
    _, ic, mc = concrete_moments(x, s)
    k = steel_k(x)
    i_r = ic + k * s["asc"] * (x - s["dc"]) ** 2 + m * s["ast"] * (s["d"] - x) ** 2
    c = concrete_moments(x, s)[0] + k * s["asc"] * (x - s["dc"])  # the compressive resultant, in units of stress / (E/curvature)
    z = (mc + k * s["asc"] * (x - s["dc"]) * (s["d"] - s["dc"])) / c
    return x, i_r, z


def i_eff(i_r: float, i_gr: float, m_r: float, mom: float, z: float, d: float, x: float, bw: float, b: float) -> float:
    den = 1.2 - (m_r / mom) * (z / d) * (1 - x / d) * (bw / b)
    v = i_gr if den <= 0 else i_r / den
    return min(max(v, i_r), i_gr)


def deflection_vw(cantilever: bool, w: float, span: float, ei: float) -> float:
    """Virtual work: the integral of M m / EI, w in N/mm, span in mm; M from the uniform load, m from a unit load
    at midspan (simple span) or the tip (cantilever)."""
    if cantilever:
        return simpson(lambda s: (w * s * s / 2.0) * s / ei, 0.0, span)  # s from the tip
    return 2.0 * simpson(lambda s: (w * s * (span - s) / 2.0) * (s / 2.0) / ei, 0.0, span / 2.0)


def curvature_vw(cantilever: bool, psi: float, span: float) -> float:
    """Deflection from a uniform curvature psi by virtual work."""
    if cantilever:
        return simpson(lambda s: psi * s, 0.0, span)
    return 2.0 * simpson(lambda s: psi * s / 2.0, 0.0, span / 2.0)


def bars(reinf: dict, inp: BeamInput) -> list[tuple[float, float, float]]:
    """(across, depth from the tension face, diameter) of every tension bar."""
    face = reinf[reinf["tension_face"]]
    dia, layers = face["dia"], face["layers"]
    cover, dst, b = reinf["cover"], inp.stirrup_dia_mm, inp.width_mm
    cx = cover + dst + dia / 2.0
    out = []
    for k, n in enumerate(layers):
        y = cx + k * (dia + reinf["layer_gap"])
        for j in range(n):
            out.append((cx + j * (b - 2 * cx) / (n - 1), y, dia))
    return out


def hand(params: dict, res: dict) -> dict:
    inp = BeamInput(**(CALC | params))
    reinf = res["reinforcement"]
    cant = inp.support == "cantilever"
    fck, b, D = float(inp.fck), inp.width_mm, inp.depth_mm
    tf, of = reinf["tension_face"], ("bottom" if reinf["tension_face"] == "top" else "top")
    ast, asc = (reinf[f]["count"] * math.pi * reinf[f]["dia"] ** 2 / 4.0 for f in (tf, of))  # from the bars, not the rounded areas
    tb = bars(reinf, inp)
    ybar = sum(y for _, y, _ in tb) / len(tb)
    d = D - ybar
    dc = reinf["cover"] + inp.stirrup_dia_mm + reinf[of]["dia"] / 2.0
    # effective span, Cl. 22.2
    span = inp.clear_span_mm + d / 2.0 if cant else min(inp.clear_span_mm + d, inp.clear_span_mm + inp.support_width_mm)
    flanged = inp.section != "rectangular"
    bf = res["data"]["bf"] if flanged else b
    df = inp.flange_thickness_mm if flanged else 0.0
    flange_comp = flanged and not cant
    rib = D - df if flanged else D
    w_self = 25.0 * b * rib * 1e-6 if inp.include_self_weight else 0.0
    w_g = inp.dead_load_kn_m + w_self
    w_t = w_g + inp.live_load_kn_m
    w_p = w_g + inp.sustained_live_share * inp.live_load_kn_m
    coef = 0.5 if cant else 0.125
    mt, mp, mg = (coef * w * span * span for w in (w_t, w_p, w_g))  # N mm (kN/m = N/mm)

    e_c = 5000.0 * math.sqrt(fck)  # Cl. 6.2.3.1
    fcr = 0.7 * math.sqrt(fck)  # Cl. 6.2.2
    m = ES / e_c
    i_gr, yc = gross(b, D, bf, df)
    y_t = (D - yc) if flange_comp or not flanged else yc  # a cantilever's flange is on the tension face
    m_r = fcr * i_gr / y_t
    s = dict(bw=b, bc=bf if flange_comp else b, dfc=df if flange_comp else 0.0, d=d, dc=dc, ast=ast, asc=asc)
    bcomp = s["bc"]
    x, i_r, z = cracked(s, m)
    it = i_eff(i_r, i_gr, m_r, mt, z, d, x, b, bcomp)
    ig = i_eff(i_r, i_gr, m_r, mg, z, d, x, b, bcomp)
    ip = i_eff(i_r, i_gr, m_r, mp, z, d, x, b, bcomp)
    a_i = deflection_vw(cant, w_t, span, e_c * it)
    a_g = deflection_vw(cant, w_g, span, e_c * ig)
    a_ip = deflection_vw(cant, w_p, span, e_c * ip)
    # shrinkage, Annex C-3 and Cl. 6.2.4.1
    pt, pc = 100 * ast / (b * d), 100 * asc / (b * d)
    p = pt - pc
    k4 = 0.0 if p <= 0 else min((0.72 if p < 1.0 else 0.65) * p / math.sqrt(pt), 1.0)
    a_cs = curvature_vw(cant, k4 * inp.shrinkage_microstrain * 1e-6 / D, span)
    # creep, Annex C-4 and Cl. 6.2.5.1
    theta = {7: 2.2, 28: 1.6, 365: 1.1}[inp.age_at_loading_days]
    e_ce = e_c / (1 + theta)
    xl, irl, zl = cracked(s, ES / e_ce)
    ipl = i_eff(irl, i_gr, m_r, mp, zl, d, xl, b, bcomp)
    a_icc = deflection_vw(cant, w_p, span, e_ce * ipl)
    a_cc = a_icc - a_ip
    a_total = a_i + a_cs + a_cc
    a_after = a_cs + a_cc + a_i - a_g
    # crack width, Annex F-1, at the total service moment, short term
    fs = m * mt * (d - x) / i_r
    eps_s = fs / ES
    eps1 = eps_s * (D - x) / (d - x)
    eps_m = eps1 - b * (D - x) * (D - x) / (3 * ES * ast * (d - x))
    c_min = reinf["cover"] + inp.stirrup_dia_mm
    w = 0.0
    if eps_m > 0:
        u = 0.0
        while u <= b / 2.0 + 1e-9:
            a_cr = min(math.hypot(u - bx, by) - bd / 2.0 for bx, by, bd in tb)
            w = max(w, 3 * a_cr * eps_m / (1 + 2 * (a_cr - c_min) / (D - x)))
            u += 0.25
    # Cl. 35.3.2
    if inp.exposure in ("severe", "very_severe", "extreme"):
        w_lim = min(0.004 * c_min, 0.2)
    else:
        w_lim = 0.2 if inp.cracks_harmful else 0.3
    return dict(e_c=e_c, m=m, fcr=fcr, i_gr=i_gr, y_t=y_t, m_r=m_r / 1e6, m_total=mt / 1e6, m_perm=mp / 1e6, m_dead=mg / 1e6, x=x, i_r=i_r, z=z,
                i_eff=it, i_eff_dead=ig, a_i=a_i, a_i_dead=a_g, pt=pt, pc=pc, k4=k4, a_cs=a_cs, theta=theta, e_ce=e_ce, x_lt=xl, i_r_lt=irl,
                i_eff_perm_lt=ipl, i_eff_perm=ip, a_icc=a_icc, a_i_perm=a_ip, a_cc=a_cc, a_total=a_total, a_after=a_after,
                limit_total=span / 250, limit_after=min(span / 350, 20.0), fs=fs, eps_s=eps_s, eps_m=eps_m, c_min=c_min, w=w, w_limit=w_lim)


# Relative tolerance by quantity: strips and Simpson's rule against closed forms; the face scan in 0.25 mm steps.
TOL = {"w": 2e-4, "x": 2e-5, "x_lt": 2e-5, "z": 2e-5}
DEFAULT_TOL = 2e-5


def main() -> int:
    bad: list[str] = []
    n = 0
    flavours: set[str] = set()
    for name, params in CASES:
        res = design_beam(BeamInput(**(CALC | params)))
        eng = res["data"]["serviceability"]
        if eng is None:
            bad.append(f"{name}: no serviceability data")
            continue
        h = hand(params, res)
        for k, v in h.items():
            e = eng[k]
            tol = TOL.get(k, DEFAULT_TOL)
            # the engine keeps five decimals of most quantities: half a unit in the last place is allowed besides the relative tolerance
            if not math.isclose(e, v, rel_tol=tol, abs_tol=6e-6 if k not in ("eps_s", "eps_m") else 1e-10):
                bad.append(f"{name}: {k} engine {e} hand {v}")
            n += 1
        checks = {c["id"]: c for sec in res["sheet"]["sections"] for c in sec["items"] if "op" in c}
        expect = {"deflection": h["a_total"] <= h["limit_total"], "deflection_after": h["a_after"] <= h["limit_after"],
                  "steel_strain": h["eps_s"] <= 0.8 * float(BeamInput(**(CALC | params)).fy) / ES, "crack_width": h["w"] <= h["w_limit"] + 1e-9}
        for cid, ok in expect.items():
            if cid not in checks:
                bad.append(f"{name}: check {cid} missing")
            elif checks[cid]["ok"] != ok:
                bad.append(f"{name}: check {cid} engine {checks[cid]['ok']} hand {ok}")
            n += 1
        if "span_depth" in checks or any(c == "deflection" and checks[c]["ref"].endswith("23.2.1") for c in checks):
            bad.append(f"{name}: the span/depth rule is still a check")
        flavours.add("cracked" if h["eps_m"] > 0 else "uncracked")
        flavours.add("fails" if not all(expect.values()) else "passes")
        flavours.add("I_gr" if math.isclose(h["i_eff"], h["i_gr"]) else "I_eff")
    for f in ("cracked", "uncracked", "fails", "passes", "I_gr", "I_eff"):
        if f not in flavours:
            bad.append(f"no case is {f}")
    if bad:
        for line in bad:
            print("BAD", line)
        return 1
    print(f"OK: {n} values and verdicts of {len(CASES)} cases agree with the independent hand check (Annex C deflection, Annex F crack width).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
