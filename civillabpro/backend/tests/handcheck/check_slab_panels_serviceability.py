#!/usr/bin/env python3
"""Independent hand check of the slab panels' calculated deflection and crack widths (STR-070).

Written from the text of IS 456:2000, Annex C and Annex F, as commonly published, and from interpretations 228 to 235, not from
the engine, and by a different route wherever one exists:

  * the panels' moments after Cl. 24.4.1 from check_slab_panels.py's own working (Table 26 typed a second time, the joint
    moment by rotation equilibrium), times w / w_u for each service load;
  * each panel's middle strip load from its span and support moments; Table 25's k_1 typed here;
  * the gross and cracked sections of a metre strip by strips through the depth, the neutral axis by bisection and z from the
    resultant of the elastic compression (check_beam_serviceability.py's; engine: closed forms);
  * the greatest sagging by statics on a grid refined by golden section; every deflection by virtual work, the point of greatest
    deflection by golden section (check_continuous_serviceability.py's; engine: closed forms);
  * the crack width at every point of the face between two bars in 0.25 mm steps (engine: midway between bars);
  * the limits of Cl. 23.2 and 35.3.2 recomputed.

The bars are the engine's choice (check_slab_panels.py confirms them); everything after is recomputed.

Run:  python tests/handcheck/check_slab_panels_serviceability.py
Last line on success:  OK: n values of m floors agree ... (exit code 0)
"""

from __future__ import annotations

import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from check_beam_serviceability import ES  # noqa: E402
from check_continuous_serviceability import golden_max, greatest_sag, table_k1, vw_deflection  # noqa: E402
from check_slab import COVER  # noqa: E402
from check_slab_panels import BASE, bays, hand  # noqa: E402
from check_slab_serviceability import CREEP, K3, i_eff_of, section  # noqa: E402

from app.modules.structural.domain.slab_panels import SlabPanelsInput, design_slab_panels  # noqa: E402

CALC = dict(serviceability="calculated")
B = 1000.0

CASES: list[tuple[str, dict]] = [
    ("the worked example (six panels, every side discontinuous)", {}),
    ("the larger of the two", dict(support_moments="larger")),
    ("2 x 2, west and south continuous", dict(bays_x=bays(3600, 4200), bays_y=bays(4000, 3600), west_edge="continuous", south_edge="continuous")),
    ("3 x 3, every side continuous", dict(bays_x=bays(3600, 4200, 3300), bays_y=bays(4000, 4500, 3600), west_edge="continuous",
                                          east_edge="continuous", south_edge="continuous", north_edge="continuous")),
    ("a row of three, a slab beyond north and south", dict(bays_x=bays(3600, 4200, 3600), bays_y=bays(5000), south_edge="continuous",
                                                           north_edge="continuous", thickness_mm=160)),
    ("panels short along y", dict(bays_x=bays(4500, 4500), bays_y=bays(3000, 3200))),
    ("a narrow bay beside a square one", dict(bays_x=bays(2400, 4800), bays_y=bays(4800), thickness_mm=170)),
    ("large thin panels that fail", dict(bays_x=bays(5500, 6000), bays_y=bays(6500, 6000), thickness_mm=160, live_load_kn_m2=4.0, finishes_kn_m2=2.0)),
    ("Fe 500, M30, heavy, T10, severe", dict(fy=500, fck=30, live_load_kn_m2=5.0, finishes_kn_m2=2.0, bar_dia_mm=10, thickness_mm=170,
                                             exposure="severe")),
    ("mild steel, M20, loaded at 7 days, psi 0.6", dict(fy=250, fck=20, exposure="mild", thickness_mm=160, age_at_loading_days=7,
                                                       sustained_live_share=0.6)),
    ("no shrinkage, cracks harmful, a year to loading", dict(shrinkage_microstrain=0, cracks_harmful=True, age_at_loading_days=365)),
    ("wide beams, deep slab", dict(support_width_mm=450, thickness_mm=200, bays_x=bays(5000, 5500, 5000), bays_y=bays(6000, 5000))),
]


def hand_svc(s: dict, res: dict) -> tuple[dict, list[tuple[str, bool]]]:
    d = res["data"]
    dia, sp = d["dia"], d["spacing"]
    h = hand(s, dia, sp)
    D, fck, fy = s["thickness_mm"], float(s["fck"]), float(s["fy"])
    c = s["clear_cover_mm"] if s["clear_cover_mm"] is not None else COVER[s["exposure"]]
    d1, d2, wu, primary = h["d_out"], h["d_in"], h["wu"], h["primary"]
    gk = s["finishes_kn_m2"] + (s["unit_weight_kn_m3"] * D / 1000 if s["include_self_weight"] else 0.0)
    qk = s["live_load_kn_m2"]
    ec, fcr = 5000.0 * math.sqrt(fck), 0.7 * math.sqrt(fck)
    m = ES / ec
    theta = CREEP[s["age_at_loading_days"]]
    ece = ec / (1.0 + theta)
    mce = ES / ece
    psi = s["sustained_live_share"]
    wp = gk + psi * qk
    eps = s["shrinkage_microstrain"] * 1e-6
    out: dict[str, float] = {"e_c": ec, "m": m, "fcr": fcr, "theta": theta, "e_ce": ece, "m_ce": mce, "wp": wp}
    verdicts: list[tuple[str, bool]] = []

    def area(key: str) -> float:
        return B * math.pi * dia * dia / 4 / sp[key]

    def d_top(along: str) -> float:
        return d1 if along == primary else d2

    def c_top(along: str) -> float:
        return c if along == primary else c + dia

    edge_name = {}
    for name, e in h["edges"].items():
        for p, side in ((e["a"], e["sa"]), (e["b"], e["sb"])):
            edge_name[(id(p), side)] = name
    for mk, p in h["panels"].items():
        L = p["lx"] / 1000.0
        mid = section(D, d1, area(f"{mk}_bottom_x"), 0.0, 1.0, True, m, mce, fcr)
        ends = {}
        for side in p["long_e"]:
            if p["edges"][side] == "discontinuous":
                continue
            key = f"{edge_name[(id(p), side)]}_top" if (id(p), side) in edge_name else f"{mk}_top_x_cont"
            ends[side] = section(D, d_top(p["short"]), area(key), area(f"{mk}_bottom_x"), c + dia / 2, False, m, mce, fcr)
        for w_, sec in [("middle", mid)] + list(ends.items()):
            out |= {f"{mk}:{w_}:i_gr": sec["i_gr"], f"{mk}:{w_}:m_r": sec["m_r"] / 1e6, f"{mk}:{w_}:x": sec["st"][0], f"{mk}:{w_}:i_r": sec["st"][1],
                    f"{mk}:{w_}:z": sec["st"][2], f"{mk}:{w_}:x_lt": sec["lt"][0], f"{mk}:{w_}:i_r_lt": sec["lt"][1], f"{mk}:{w_}:z_lt": sec["lt"][2]}
        left, right = ends.get(p["long_e"][0], mid), ends.get(p["long_e"][1], mid)

        def state(w: float, e: float, lt: bool, p: dict = p, L: float = L, mid: dict = mid, left: dict = left, right: dict = right) -> dict:
            r = w / wu
            mp, m1, m2 = p["span_short"] * r, p["final"][p["long_e"][0]] * r, p["final"][p["long_e"][1]] * r
            wx = 8 * (mp + (m1 + m2) / 2) / (L * L)
            mf = wx * L * L / 6.0  # both fixed-end moments, w l^2/12 each
            k2 = (m1 + m2) / mf
            k1 = table_k1(k2)
            cr = "lt" if lt else "st"

            def wt(get) -> float:
                return k1 * (get(left) + get(right)) / 2.0 + (1.0 - k1) * get(mid)
            i_gr, i_r, m_r = wt(lambda q: q["i_gr"]), wt(lambda q: q[cr][1]), wt(lambda q: q["m_r"])
            m0 = greatest_sag(L, wx, [], -m1, -m2)
            x, _, z = mid[cr]
            ie = i_eff_of(i_r, i_gr, m_r, m0 * 1e6, z, d1, x)
            return dict(load=wx, m_left=-m1, m_right=-m2, k2=k2, k1=k1, i_gr=i_gr, i_r=i_r, m_r=m_r / 1e6, m0=m0, i_eff=ie, e=e)

        def defl(st: dict, x: float, L: float = L) -> float:
            return vw_deflection(L, st["load"], [], st["m_left"], st["m_right"], x) * 1e12 / (st["e"] * st["i_eff"])

        tot, dead, perm, perm_lt = state(gk + qk, ec, False), state(gk, ec, False), state(wp, ec, False), state(wp, ece, True)
        xs = [L * k / 200 for k in range(201)]
        xb = max(xs, key=lambda x, tot=tot: defl(tot, x))
        x = golden_max(lambda x, tot=tot: defl(tot, x), max(0.0, xb - L / 200), min(L, xb + L / 200))
        a_i, a_g, a_ip, a_icc = defl(tot, x), defl(dead, x), defl(perm, x), defl(perm_lt, x)
        for name, st, a in (("total", tot, a_i), ("dead", dead, a_g), ("perm", perm, a_ip), ("perm_lt", perm_lt, a_icc)):
            for k in ("load", "m_left", "m_right", "k2", "k1", "i_gr", "i_r", "m_r", "m0", "i_eff"):
                out[f"{mk}:{name}:{k}"] = st[k]
            out[f"{mk}:{name}:a"] = a
        pt = 100.0 * mid["ast"] / (B * d1)
        k4 = min((0.72 if pt < 1.0 else 0.65) * pt / math.sqrt(pt), 1.0)
        cont = 2 - p["ld"]
        a_cs = K3[cont] * k4 * eps / D * p["lx"] ** 2
        a_cc = a_icc - a_ip
        a_total, a_after = a_i + a_cs + a_cc, a_cs + a_cc + a_i - a_g
        lim_a, lim_b = p["lx"] / 250.0, min(p["lx"] / 350.0, 20.0)
        out |= {f"{mk}:x": x, f"{mk}:a_cc": a_cc, f"{mk}:pt": pt, f"{mk}:k4": k4, f"{mk}:k3": K3[cont], f"{mk}:a_cs": a_cs, f"{mk}:a_total": a_total,
                f"{mk}:a_after": a_after, f"{mk}:limit_total": lim_a, f"{mk}:limit_after": lim_b}
        verdicts += [(f"deflection_{mk}", a_total <= lim_a), (f"deflection_after_{mk}", a_after <= lim_b)]

    # ---------------------------------------------------------------- crack widths
    if s["exposure"] in ("severe", "very_severe", "extreme"):
        w_lim = min(0.004 * c, 0.2)
    else:
        w_lim = 0.2 if s["cracks_harmful"] else 0.3
    out["w_limit"] = w_lim
    r = (gk + qk) / wu

    def crack(key: str, mu: float, d: float, cmin: float, sagging: bool) -> None:
        sec = section(D, d, area(key), 0.0, 1.0, sagging, m, mce, fcr)
        x, i_r, _ = sec["st"]
        mom = mu * r
        fs = m * mom * 1e6 * (d - x) / i_r
        eps_s = fs / ES
        eps1 = eps_s * (D - x) / (d - x)
        eps_m = eps1 - B * (D - x) ** 2 / (3.0 * ES * sec["ast"] * (d - x))
        s_ = sp[key]
        cb = D - d
        wbest, abest = 0.0, 0.0
        for j in range(int(s_ / 0.25) + 1):
            px = j * 0.25
            acr = min(math.hypot(px - bx, cb) for bx in (0.0, s_)) - dia / 2.0
            abest = max(abest, acr)
            if eps_m > 0:
                wbest = max(wbest, 3.0 * acr * eps_m / (1.0 + 2.0 * (acr - cmin) / (D - x)))
        out.update({f"{key}:moment": mom, f"{key}:d": d, f"{key}:x": x, f"{key}:i_r": i_r, f"{key}:fs": fs, f"{key}:eps_m": eps_m,
                    f"{key}:a_cr": abest, f"{key}:w": wbest})
        verdicts.extend([(f"steel_strain_{key}", eps_s <= 0.8 * fy / ES), (f"crack_width_{key}", wbest <= w_lim + 1e-9)])

    for mk, p in h["panels"].items():
        g_long = "y" if p["short"] == "x" else "x"
        crack(f"{mk}_bottom_x", p["span_short"], d1, c, True)
        crack(f"{mk}_bottom_y", p["span_long"], d2, c + dia, True)
        for key, sides, along in (("top_x_cont", p["long_e"], p["short"]), ("top_y_cont", p["short_e"], g_long)):
            beyond = [k for k in sides if k in p["beyond"]]
            if beyond:
                crack(f"{mk}_{key}", p["sup"][beyond[0]], d_top(along), c_top(along), False)
    for name, e in h["edges"].items():
        crack(f"{name}_top", e["m"], e["d"], c_top(e["along"]), False)
    return out, verdicts


def engine_values(res: dict) -> dict[str, float]:
    sv = res["data"]["serviceability"]
    out: dict[str, float] = {k: sv[k] for k in ("e_c", "m", "fcr", "theta", "e_ce", "m_ce", "wp", "w_limit")}
    for mk, p in sv["panels"].items():
        for w_, sec in p["sections"].items():
            for k, v in sec.items():
                out[f"{mk}:{w_}:{k}"] = v
        for name in ("total", "dead", "perm", "perm_lt"):
            for k, v in p[name].items():
                out[f"{mk}:{name}:{k}"] = v
        for k in ("x", "a_cc", "pt", "k4", "k3", "a_cs", "a_total", "a_after", "limit_total", "limit_after"):
            out[f"{mk}:{k}"] = p[k]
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
        s = dict(BASE, **CALC, **params)
        res = design_slab_panels(SlabPanelsInput(**s))
        if res["status"] == "stopped" or res["data"].get("serviceability") is None:
            bad.append(f"{name}: no serviceability data ({res.get('stop_message')})")
            continue
        h, verdicts = hand_svc(s, res)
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
        for k, v in h.items():
            if k.endswith(":total:k1"):
                flavours.add("k1 = 0" if v == 0 else "k1 = 1" if v == 1 else "0 < k1 < 1")
            if k.endswith(":i_eff"):
                base = k.rsplit(":", 1)[0]
                flavours.add("I_gr governs" if math.isclose(v, h[f"{base}:i_gr"]) else "I_r governs" if math.isclose(v, h[f"{base}:i_r"])
                             else "the formula governs")
        if any(k.endswith("_cont:w") for k in h):
            flavours.add("a continuous side of the floor")
    for f in ("fails", "passes", "k1 = 0", "0 < k1 < 1", "I_gr governs", "the formula governs", "a continuous side of the floor"):
        if f not in flavours:
            bad.append(f"no case shows: {f}")
    if bad:
        for line in bad:
            print("BAD:", line)
        print(f"FAILED: {len(bad)} differences")
        return 1
    print(f"OK: {count} values and verdicts of {len(CASES)} floors agree with the independent hand check (slab panels: Annex C deflection of each "
          "panel's middle strip on the moments of Cl. 24.4.1, with the weighting of Table 25, Annex F crack width).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
