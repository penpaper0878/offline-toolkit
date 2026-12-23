#!/usr/bin/env python3
"""Independent hand check of the slab's calculated deflection and crack width (STR-069).

Written from the text of IS 456:2000, Annex C, Annex D and Annex F, as commonly published, and from interpretations 228 to
232, not from the engine, and by a different route wherever one exists:

  * Table 26 as typed a second time in check_slab.py; Table 27 from Rankine and Grashoff's expressions rounded to three
    places at its ratios, as printed; Table 12's coefficients typed here (engine: is456_slabs);
  * a continuous one-way strip's support moments by moment distribution (Hardy Cross, check_continuous_elastic.py's), the
    arrangements of Cl. 22.4.1 typed here (engine: the three-moment equation);
  * the gross and cracked sections of a metre strip by strips through the depth, the neutral axis by bisection and z from the
    resultant of the elastic compression (check_beam_serviceability.py's; engine: closed forms);
  * the greatest sagging by statics on a fine grid refined by golden section; every deflection by virtual work along the strip,
    and the point of greatest deflection by golden section (check_continuous_serviceability.py's; engine: closed forms);
  * the crack width at every point of the face between two bars in 0.25 mm steps, a_cr the least distance to a bar's surface
    (engine: midway between bars);
  * the service loads, E_c, f_cr, theta, k_1, k_3, k_4 and the limits of Cl. 23.2 and 35.3.2 recomputed.

The bars are the engine's choice (check_slab.py confirms them); everything after is recomputed.

Run:  python tests/handcheck/check_slab_serviceability.py
Last line on success:  OK: n values of m cases agree ... (exit code 0)
"""

from __future__ import annotations

import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from check_beam_serviceability import ES, cracked, gross  # noqa: E402  (strips and bisection, by hand)
from check_continuous_elastic import distribute  # noqa: E402  (Hardy Cross)
from check_continuous_serviceability import golden_max, greatest_sag, table_k1, vw_deflection  # noqa: E402
from check_slab import BASE, COVER, R26, T26, interp, which_case  # noqa: E402

from app.modules.structural.domain.slab import SlabInput, design_slab  # noqa: E402

CALC = dict(serviceability="calculated")
CREEP = {7: 2.2, 28: 1.6, 365: 1.1}  # Cl. 6.2.5.1
K3 = {0: 0.125, 1: 0.086, 2: 0.063}  # Annex C-3, by the number of continuous ends
TABLE_12 = {"end": (1 / 12, 1 / 10), "interior": (1 / 16, 1 / 12), "support": (1 / 10, 1 / 9)}  # (dead, imposed)
R27 = [1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.75, 2.0]
B = 1000.0

CASES: list[tuple[str, dict]] = [
    ("the worked example (corner panel, Table 26 case 4)", {}),
    ("interior panel, heavy load", dict(long_edge_1="continuous", short_edge_1="continuous", span_x_mm=4500, span_y_mm=5500,
                                                 thickness_mm=150, live_load_kn_m2=5.0, finishes_kn_m2=2.0)),
    ("two long edges discontinuous (case 6)", dict(long_edge_2="discontinuous", short_edge_1="continuous", span_x_mm=4000, span_y_mm=5000,
                                                   live_load_kn_m2=4.0)),
    ("two short edges discontinuous (case 5)", dict(long_edge_1="continuous", short_edge_2="discontinuous", span_x_mm=4200, span_y_mm=5600,
                                                    live_load_kn_m2=4.0)),
    ("four edges discontinuous, held down (case 9)", dict(long_edge_2="discontinuous", short_edge_2="discontinuous", span_x_mm=4200,
                                                         span_y_mm=4800, live_load_kn_m2=4.0, thickness_mm=160)),
    ("corners free to lift (Table 27)", dict(long_edge_2="discontinuous", short_edge_2="discontinuous", corners_held_down=False,
                                            span_x_mm=4000, span_y_mm=5200, live_load_kn_m2=3.0, thickness_mm=150)),
    ("ratio near 2", dict(span_x_mm=3000, span_y_mm=5800)),
    ("one-way simply supported", dict(span_x_mm=3500, span_y_mm=8000, long_edge_2="discontinuous", thickness_mm=140, live_load_kn_m2=4.0)),
    ("one-way end span", dict(span_x_mm=3600, span_y_mm=8000, thickness_mm=140, live_load_kn_m2=4.0)),
    ("one-way interior span", dict(span_x_mm=3600, span_y_mm=8000, long_edge_1="continuous", thickness_mm=130, live_load_kn_m2=5.0)),
    ("long thin one-way span that fails", dict(span_x_mm=4800, span_y_mm=10000, long_edge_2="discontinuous", thickness_mm=160,
                                               live_load_kn_m2=4.0, finishes_kn_m2=2.0)),
    ("large panel, M20 Fe 250, loaded at 7 days, psi 0.6, no shrinkage", dict(span_x_mm=5000, span_y_mm=6000, thickness_mm=180, fck=20, fy=250,
                                                                              exposure="mild", live_load_kn_m2=4, age_at_loading_days=7,
                                                                              sustained_live_share=0.6, shrinkage_microstrain=0)),
    ("Fe 500, a year to loading, nothing sustained", dict(fy=500, span_x_mm=4400, span_y_mm=5200, live_load_kn_m2=3.5,
                                                         age_at_loading_days=365, sustained_live_share=0.0)),
    ("severe exposure (0.004 x cover)", dict(exposure="severe", fck=30, span_x_mm=4000, span_y_mm=4600, thickness_mm=170,
                                             live_load_kn_m2=5.0)),
    ("cracks harmful, cover entered, T10", dict(cracks_harmful=True, clear_cover_mm=25, exposure="mild", bar_dia_mm=10, span_x_mm=4200,
                                                span_y_mm=5000, live_load_kn_m2=4.0)),
    ("square interior panel, no self-weight", dict(long_edge_1="continuous", short_edge_1="continuous", span_x_mm=4500, span_y_mm=4500,
                                                   include_self_weight=False, finishes_kn_m2=8.0, live_load_kn_m2=4.0, thickness_mm=160)),
]


def arrangements(n: int) -> list[tuple[str, list[bool]]]:
    """Cl. 22.4.1, typed here: the imposed load on all spans, on alternate spans (both sets), and on each pair of adjacent spans."""
    out = [("all spans", [True] * n), ("odd spans", [k % 2 == 0 for k in range(n)]), ("even spans", [k % 2 == 1 for k in range(n)])]
    return out + [(f"spans {k + 1} and {k + 2}", [j in (k, k + 1) for j in range(n)]) for k in range(n - 1)]


def table_27(r: float) -> tuple[float, float]:
    rows = [(round(x**4 / (8 * (1 + x**4)), 3), round(x * x / (8 * (1 + x**4)), 3)) for x in R27]
    return interp(R27, [a for a, _ in rows], r), interp(R27, [b for _, b in rows], r)


def section(D: float, d: float, ast: float, asc: float, dc: float, sagging: bool, m: float, mce: float, fcr: float) -> dict:
    i_g, yc = gross(B, D, B, 0.0)
    y_t = D - yc if sagging else yc
    sec = dict(bw=B, bc=B, dfc=0.0, d=d, dc=dc, asc=asc, ast=ast)
    return dict(D=D, d=d, ast=ast, asc=asc, i_gr=i_g, y_t=y_t, m_r=fcr * i_g / y_t, st=cracked(sec, m), lt=cracked(sec, mce))


def i_eff_of(i_r: float, i_gr: float, m_r: float, mom: float, z: float, d: float, x: float) -> float:
    if mom <= 0:
        return i_gr
    den = 1.2 - (m_r / mom) * (z / d) * (1 - x / d)
    v = i_gr if den <= 0 else i_r / den
    return min(max(v, i_r), i_gr)


def hand(params: dict, res: dict) -> tuple[dict, list[tuple[str, bool]]]:
    s = dict(BASE, **CALC, **params)
    rf = res["reinforcement"]
    dia = rf["dia"]
    D, fck, fy = s["thickness_mm"], float(s["fck"]), float(s["fy"])
    c = s["clear_cover_mm"] if s["clear_cover_mm"] is not None else COVER[s["exposure"]]
    d_x, d_y = D - c - dia / 2, D - c - 1.5 * dia
    lx, ly = min(s["span_x_mm"] + d_x, s["span_x_mm"] + s["support_width_mm"]), min(s["span_y_mm"] + d_y, s["span_y_mm"] + s["support_width_mm"])
    r = ly / lx
    L = lx / 1000.0
    gk = s["finishes_kn_m2"] + (s["unit_weight_kn_m3"] * D / 1000 if s["include_self_weight"] else 0.0)
    qk = s["live_load_kn_m2"]
    long_disc = [s["long_edge_1"], s["long_edge_2"]].count("discontinuous")
    short_disc = [s["short_edge_1"], s["short_edge_2"]].count("discontinuous")
    cont = 2 - long_disc
    e1, e2 = s["long_edge_1"] == "continuous", s["long_edge_2"] == "continuous"
    ec, fcr = 5000.0 * math.sqrt(fck), 0.7 * math.sqrt(fck)
    m = ES / ec
    theta = CREEP[s["age_at_loading_days"]]
    ece = ec / (1.0 + theta)
    mce = ES / ece
    psi = s["sustained_live_share"]
    wp = gk + psi * qk
    eps = s["shrinkage_microstrain"] * 1e-6
    out: dict[str, float] = {"e_c": ec, "m": m, "fcr": fcr, "theta": theta, "e_ce": ece, "m_ce": mce, "wp": wp, "d_x": d_x, "lx": lx}
    verdicts: list[tuple[str, bool]] = []

    def area(loc: str) -> float:
        return B * math.pi * dia * dia / 4 / rf["locations"][loc]["spacing"]

    # ---------------------------------------------------------------- sections
    locs = rf["locations"]
    mid = section(D, d_x, area("bottom_x"), 0.0, 1.0, True, m, mce, fcr)
    sup = section(D, d_x, area("top_x_cont"), area("bottom_x"), c + dia / 2, False, m, mce, fcr) if "top_x_cont" in locs else None
    named = {"middle of the short span": mid} | ({"continuous long edge": sup} if sup else {})
    for w, p in named.items():
        out |= {f"{w}:i_gr": p["i_gr"], f"{w}:m_r": p["m_r"] / 1e6, f"{w}:x": p["st"][0], f"{w}:i_r": p["st"][1], f"{w}:z": p["st"][2],
                f"{w}:x_lt": p["lt"][0], f"{w}:i_r_lt": p["lt"][1], f"{w}:z_lt": p["lt"][2]}

    def state(w: float, ml: float, mr: float, left: dict, right: dict, e: float, lt: bool) -> dict:
        mf = w * L * L / 6.0  # both fixed-end moments of a uniform load, w l^2/12 each
        k2 = (-ml - mr) / mf if mf > 0 else 0.0
        k1 = table_k1(k2)
        cr = "lt" if lt else "st"

        def wt(get) -> float:
            return k1 * (get(left) + get(right)) / 2.0 + (1.0 - k1) * get(mid)
        i_gr, i_r, m_r = wt(lambda p: p["i_gr"]), wt(lambda p: p[cr][1]), wt(lambda p: p["m_r"])
        m0 = greatest_sag(L, w, [], ml, mr)
        x, _, z = mid[cr]
        ie = i_eff_of(i_r, i_gr, m_r, m0 * 1e6, z, d_x, x)
        return dict(load=w, m_left=ml, m_right=mr, k2=k2, k1=k1, i_gr=i_gr, i_r=i_r, m_r=m_r / 1e6, m0=m0, i_eff=ie, e=e)

    def defl(st: dict, x: float) -> float:
        return vw_deflection(L, st["load"], [], st["m_left"], st["m_right"], x) * 1e12 / (st["e"] * st["i_eff"])

    def greatest(st: dict) -> tuple[float, float]:
        xs = [L * k / 200 for k in range(201)]
        xb = max(xs, key=lambda x: defl(st, x))
        xg = golden_max(lambda x: defl(st, x), max(0.0, xb - L / 200), min(L, xb + L / 200))
        return defl(st, xg), xg

    # ---------------------------------------------------------------- the strip
    if r > 2.0:  # one-way: an equal-span strip
        n, idx = {0: (1, 0), 1: (3, 0), 2: (5, 2)}[cont]
        left = mid if idx == 0 else sup
        right = mid if n == 1 else sup

        def strip(ws: list[float], e: float, lt: bool) -> dict:
            ms = distribute([L] * n, [(w, []) for w in ws]) if n > 1 else [0.0, 0.0]
            return state(ws[idx], ms[idx], ms[idx + 1], left, right, e, lt)
        if n == 1:
            totals = [strip([gk + qk], ec, False)]
        else:
            totals = [strip([gk + qk if on[k] else gk for k in range(n)], ec, False) for _, on in arrangements(n)]
        dead, perm, perm_lt = strip([gk] * n, ec, False), strip([wp] * n, ec, False), strip([wp] * n, ece, True)
    else:  # two-way: the short span's middle strip
        if long_disc == 2 and short_disc == 2 and not s["corners_held_down"]:
            ax, nx = table_27(r)[0], None
        else:
            neg, pos, _, _ = T26[which_case(long_disc, short_disc)]
            ax, nx = interp(R26, pos, r), (interp(R26, neg, r) if neg else None)

        def panel(w: float, e: float, lt: bool) -> dict:
            mp = ax * w * L * L
            m1 = nx * w * L * L if (e1 and nx) else 0.0
            m2 = nx * w * L * L if (e2 and nx) else 0.0
            wx = 8 * (mp + (m1 + m2) / 2) / (L * L)
            return state(wx, -m1, -m2, sup if e1 and sup else mid, sup if e2 and sup else mid, e, lt)
        totals = [panel(gk + qk, ec, False)]
        dead, perm, perm_lt = panel(gk, ec, False), panel(wp, ec, False), panel(wp, ece, True)

    best = [greatest(t) for t in totals]
    k = max(range(len(totals)), key=lambda j: best[j][0])
    a_i, x = best[k]
    tot = totals[k]
    a_g, a_ip, a_icc = defl(dead, x), defl(perm, x), defl(perm_lt, x)
    for name, st, a in (("total", tot, a_i), ("dead", dead, a_g), ("perm", perm, a_ip), ("perm_lt", perm_lt, a_icc)):
        for key in ("load", "m_left", "m_right", "k2", "k1", "i_gr", "i_r", "m_r", "m0", "i_eff"):
            out[f"{name}:{key}"] = st[key]
        out[f"{name}:a"] = a
    pt = 100.0 * mid["ast"] / (B * d_x)
    k4 = min((0.72 if pt < 1.0 else 0.65) * pt / math.sqrt(pt), 1.0)
    a_cs = K3[cont] * k4 * eps / D * lx**2
    a_cc = a_icc - a_ip
    a_total, a_after = a_i + a_cs + a_cc, a_cs + a_cc + a_i - a_g
    lim_a, lim_b = lx / 250.0, min(lx / 350.0, 20.0)
    out |= {"point:x": x, "a_cc": a_cc, "pt": pt, "k4": k4, "k3": K3[cont], "a_cs": a_cs, "a_total": a_total, "a_after": a_after,
            "limit_total": lim_a, "limit_after": lim_b}
    verdicts += [("deflection", a_total <= lim_a), ("deflection_after", a_after <= lim_b)]

    # ---------------------------------------------------------------- crack widths
    w = gk + qk
    moments: dict[str, float] = {}
    if r > 2.0 and cont == 0:
        moments["bottom_x"] = w * L * L / 8
    elif r > 2.0:
        cd, cl = TABLE_12["end" if cont == 1 else "interior"]
        nd, nl = TABLE_12["support"]
        moments |= {"bottom_x": (cd * gk + cl * qk) * L * L, "top_x_cont": (nd * gk + nl * qk) * L * L}
    else:
        if long_disc == 2 and short_disc == 2 and not s["corners_held_down"]:
            ax, ay = table_27(r)
            coeffs = {"bottom_x": ax, "bottom_y": ay}
        else:
            neg, pos, ny, ay = T26[which_case(long_disc, short_disc)]
            coeffs = {"bottom_x": interp(R26, pos, r), "bottom_y": ay}
            if neg:
                coeffs["top_x_cont"] = interp(R26, neg, r)
            if ny:
                coeffs["top_y_cont"] = ny
        moments = {key: a * w * L * L for key, a in coeffs.items() if key in locs}
    if s["exposure"] in ("severe", "very_severe", "extreme"):
        w_lim = min(0.004 * c, 0.2)
    else:
        w_lim = 0.2 if s["cracks_harmful"] else 0.3
    out["w_limit"] = w_lim
    for key, mom in moments.items():
        along_y = key.endswith("y") or key.endswith("y_cont")
        d = d_y if along_y else d_x
        cmin = c + dia if along_y else c
        other = {"top_x_cont": ("bottom_x", c + dia / 2), "top_y_cont": ("bottom_y", c + 1.5 * dia)}.get(key)
        p = section(D, d, area(key), area(other[0]) if other else 0.0, other[1] if other else 1.0, key.startswith("bottom"), m, mce, fcr)
        x, i_r, _ = p["st"]
        fs = m * mom * 1e6 * (d - x) / i_r
        eps_s = fs / ES
        eps1 = eps_s * (D - x) / (d - x)
        eps_m = eps1 - B * (D - x) ** 2 / (3.0 * ES * p["ast"] * (d - x))
        sp = locs[key]["spacing"]
        cb = D - d
        wbest, abest = 0.0, 0.0
        for j in range(int(sp / 0.25) + 1):
            px = j * 0.25
            acr = min(math.hypot(px - bx, cb) for bx in (0.0, sp)) - dia / 2.0
            abest = max(abest, acr)
            if eps_m > 0:
                wbest = max(wbest, 3.0 * acr * eps_m / (1.0 + 2.0 * (acr - cmin) / (D - x)))
        out |= {f"{key}:moment": mom, f"{key}:d": d, f"{key}:x": x, f"{key}:i_r": i_r, f"{key}:fs": fs, f"{key}:eps_m": eps_m,
                f"{key}:a_cr": abest, f"{key}:w": wbest}
        verdicts += [(f"steel_strain_{key}", eps_s <= 0.8 * fy / ES), (f"crack_width_{key}", wbest <= w_lim + 1e-9)]
    return out, verdicts


def engine_values(res: dict) -> dict[str, float]:
    sv = res["data"]["serviceability"]
    out: dict[str, float] = {k: sv[k] for k in ("e_c", "m", "fcr", "theta", "e_ce", "m_ce", "wp", "a_cc", "pt", "k4", "k3", "a_cs", "a_total",
                                                "a_after", "limit_total", "limit_after", "w_limit")}
    out |= {"d_x": res["data"]["d_x"], "lx": res["data"]["lx"], "point:x": sv["x"]}
    for w, p in sv["sections"].items():
        for k, v in p.items():
            out[f"{w}:{k}"] = v
    for name in ("total", "dead", "perm", "perm_lt"):
        for k, v in sv[name].items():
            out[f"{name}:{k}"] = v
    for cr in sv["cracks"]:
        for k in ("moment", "d", "x", "i_r", "fs", "eps_m", "a_cr", "w"):
            out[f"{cr['where']}:{k}"] = cr[k]
    return out


# Relative tolerance by quantity: strips, Simpson's rule and golden section against closed forms; the face scan in 0.25 mm steps.
TOL = {"w": 2e-4, "a_cr": 2e-4}
DEFAULT_TOL = 2e-5


def main() -> int:
    bad: list[str] = []
    count = 0
    flavours: set[str] = set()
    for name, params in CASES:
        res = design_slab(SlabInput(**dict(BASE, **CALC, **params)))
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
            if q == "eps_m":
                ok = math.isclose(e[k], h[k], rel_tol=DEFAULT_TOL, abs_tol=1e-10)
            else:
                # the engine keeps five or six decimals of most quantities: half a unit in the last place is allowed besides the relative tolerance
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
        if any(c["ref"].endswith(("23.2.1", "note 2")) for c in checks.values()):
            bad.append(f"{name}: the span/depth rule is still a check")
        flavours.add("fails" if not all(ok for _, ok in verdicts) else "passes")
        flavours.add("one-way" if res["data"]["one_way"] else f"Table {res['data']['table']}")
        k1 = h["total:k1"]
        flavours.add("k1 = 0" if k1 == 0 else "k1 = 1" if k1 == 1 else "0 < k1 < 1")
        for load in ("total", "dead", "perm", "perm_lt"):
            v = h[f"{load}:i_eff"]
            flavours.add("I_gr governs" if math.isclose(v, h[f"{load}:i_gr"]) else "I_r governs" if math.isclose(v, h[f"{load}:i_r"])
                         else "the formula governs")
        if any(k.endswith(":w") and v == 0 for k, v in h.items()):
            flavours.add("an uncracked face")
    for f in ("fails", "passes", "one-way", "Table 26", "Table 27", "k1 = 0", "0 < k1 < 1", "I_gr governs", "the formula governs",
              "an uncracked face"):
        if f not in flavours:
            bad.append(f"no case shows: {f}")
    if bad:
        for line in bad:
            print("BAD:", line)
        print(f"FAILED: {len(bad)} differences")
        return 1
    print(f"OK: {count} values and verdicts of {len(CASES)} cases agree with the independent hand check (slab: Annex C deflection of a "
          "metre strip, with the weighting of Table 25, Annex F crack width).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
