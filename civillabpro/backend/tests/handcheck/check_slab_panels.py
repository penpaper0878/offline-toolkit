#!/usr/bin/env python3
"""Independent hand check of the slab panels engine (a floor of two-way panels, IS 456:2000 Cl. 24.4.1).

Written from the clauses, not from the engine, and by a different route where one exists:

  * the grid, each panel's edges, its short span, case and effective spans: rebuilt here;
  * Table 26: the second typing in check_slab.py, with its own case mapping and interpolation;
  * Cl. 24.4.1 (c): the joint's rotation from its equilibrium, M_a - K_a theta = M_b + K_b theta, then the
    common moment (engine: M_a less the distribution factor times the difference);
  * Cl. 24.4.1 (1), (2): the parabola's free moment found by bisection on its peak, the points of
    contraflexure by bisection on M(t) = 0 (engine: closed forms);
  * steel: the stress block of Cl. 38.1 by bisection (engine: Annex G closed form); tau_c by the SP 16
    closed form (engine: Table 19);
  * the top bars over the common edges and the quantities from the bays.

Run:  python tests/handcheck/check_slab_panels.py
"""

from __future__ import annotations

import math
import pathlib
import sys
from contextlib import contextmanager
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from check_slab import COVER, R26, T26, interp, k_slab, kt, steel_by_stress_block, tau_c_closed, which_case  # noqa: E402

from app.engineering import is456_slabs  # noqa: E402
from app.modules.structural.domain.slab_panels import SlabPanelsInput, design_slab_panels  # noqa: E402


def bays(*spans: float) -> list[dict]:
    return [{"clear_span_mm": s} for s in spans]


BASE = dict(
    mark="SP1", bays_x=bays(3600, 4200, 3600), bays_y=bays(4800, 3600), support_width_mm=230, thickness_mm=150,
    west_edge="discontinuous", east_edge="discontinuous", south_edge="discontinuous", north_edge="discontinuous", support_moments="distributed",
    fck=25, fy=415, exposure="moderate", clear_cover_mm=None, max_aggregate_mm=20,
    finishes_kn_m2=1.5, live_load_kn_m2=3.0, include_self_weight=True, unit_weight_kn_m3=25, load_factor=1.5, bar_dia_mm=None,
    serviceability="span_depth", sustained_live_share=0.3, age_at_loading_days=28, shrinkage_microstrain=300, cracks_harmful=False,
)

# Worked by hand for the defaults: T8; d = 150 - 30 - 4 = 116 (outer), 108 (inner); w_u = 1.5 (1.5 + 3.75 + 3) = 12.375 kN/m2.
# P1 (3600 x 4800, case 4): l_x = 3716, l_y = 4908; M_x- = 0.0627 x 12.375 x 3.716^2 = 11.32. P2 (4200 x 4800, case 2): l_x = 4316,
# M_x- = 0.0449 x 12.375 x 4.316^2 = 10.34. Edge P1-P2: k = 0.75/3716 (P1's west edge is discontinuous) and 1/4316, M = 10.86.
BASE_EXPECTED = {("data", "d_out"): 116.0, ("data", "d_in"): 108.0, ("data", "wu"): 12.375, ("panels", "P1", "lx"): 3716.0, ("panels", "P1", "case"): 4,
                 ("panels", "P2", "case"): 2, ("panels", "P5", "case"): 3, ("panels", "P5", "short"): "y"}

CASES: list[tuple[str, dict]] = [
    ("the larger of the two", dict(support_moments="larger")),
    ("two panels along x", dict(bays_x=bays(3600, 4500), bays_y=bays(4200), thickness_mm=170)),
    ("three panels along y", dict(bays_x=bays(4000), bays_y=bays(3300, 4500, 3600))),
    ("2 x 2, west and south continuous", dict(bays_x=bays(3600, 4200), bays_y=bays(4000, 3600), west_edge="continuous", south_edge="continuous")),
    ("3 x 3, every side continuous", dict(bays_x=bays(3600, 4200, 3300), bays_y=bays(4000, 4500, 3600), west_edge="continuous",
                                          east_edge="continuous", south_edge="continuous", north_edge="continuous")),
    ("a narrow bay beside a square one", dict(bays_x=bays(2400, 4800), bays_y=bays(4800), thickness_mm=170)),
    ("a narrow bay beside a wide one", dict(bays_x=bays(1500, 6000), bays_y=bays(3000), thickness_mm=170)),
    ("panels short along y", dict(bays_x=bays(4500, 4500), bays_y=bays(3000, 3200))),
    ("small panels, Cl. 24.1 note 2", dict(bays_x=bays(3000, 3000), bays_y=bays(3000, 3300))),
    ("Fe 500, M30, heavy, T10", dict(fy=500, fck=30, live_load_kn_m2=5.0, finishes_kn_m2=2.0, bar_dia_mm=10, thickness_mm=170)),
    ("mild steel, M20", dict(fy=250, fck=20, exposure="mild", thickness_mm=160)),
    ("no self-weight, own cover", dict(include_self_weight=False, finishes_kn_m2=5.0, clear_cover_mm=25, exposure="mild")),
    ("wide beams, deep slab", dict(support_width_mm=450, thickness_mm=200, bays_x=bays(5000, 5500, 5000), bays_y=bays(6000, 5000))),
    ("larger, unequal bays", dict(support_moments="larger", bays_x=bays(2400, 4800), bays_y=bays(4800), thickness_mm=170)),
    ("a row of three, a slab beyond north and south", dict(bays_x=bays(3600, 4200, 3600), bays_y=bays(5000), south_edge="continuous",
                                                           north_edge="continuous", thickness_mm=160)),
]

STOPS: list[tuple[str, dict, str]] = [
    ("a one-way bay", dict(bays_x=bays(2000, 4500), bays_y=bays(5000)), "Panel P1"),
    ("too thin for the spans", dict(bays_x=bays(6000, 7000), bays_y=bays(7000), thickness_mm=100), "No bar size"),
]

TOL = {"moment": 1e-4, "steel": 3e-3, "tau_c": 0.03, "defl": 6e-3, "length": 1e-6}


def close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol * max(abs(b), 1e-9) + 1e-6


# ------------------------------------------------------------------------------------------------ Cl. 24.4.1 by hand


def parabola_peak(m1: float, m2: float, h: float) -> float:
    """The largest value of M(t) = -m1 (1 - t) - m2 t + 4 h t (1 - t), by a fine scan refined by golden section."""
    lo, hi = 0.0, 1.0
    g = (math.sqrt(5) - 1) / 2

    def m(t: float) -> float:
        return -m1 * (1 - t) - m2 * t + 4 * h * t * (1 - t)

    for _ in range(200):
        a, b = hi - g * (hi - lo), lo + g * (hi - lo)
        if m(a) < m(b):
            lo = a
        else:
            hi = b
    return m((lo + hi) / 2)


def contraflexure(m1: float, m2: float, ms: float) -> float:
    """From end 1 (moment m1), as a fraction of the span: the free moment h whose parabola peaks at ms, by bisection, then the root."""
    lo, hi = 0.0, 10.0 * (ms + m1 + m2) + 1.0
    for _ in range(200):
        h = (lo + hi) / 2
        if parabola_peak(m1, m2, h) < ms:
            lo = h
        else:
            hi = h
    h = (lo + hi) / 2
    if m1 <= 0:
        return 0.0

    def m(t: float) -> float:
        return -m1 * (1 - t) - m2 * t + 4 * h * t * (1 - t)

    a, b = 0.0, 0.5
    while m(b) < 0:  # the peak lies beyond the middle when m2 is the larger
        b = (b + 1.0) / 2
    for _ in range(200):
        t = (a + b) / 2
        if m(t) < 0:
            a = t
        else:
            b = t
    return (a + b) / 2


# ------------------------------------------------------------------------------------------------ the floor by hand


def hand(s: dict, dia: int, spacing: dict[str, float]) -> dict:
    D, fck, fy, sw = s["thickness_mm"], float(s["fck"]), float(s["fy"]), s["support_width_mm"]
    c = s["clear_cover_mm"] if s["clear_cover_mm"] is not None else COVER[s["exposure"]]
    d1, d2 = D - c - dia / 2, D - c - 1.5 * dia
    gk = s["finishes_kn_m2"] + (s["unit_weight_kn_m3"] * D / 1000 if s["include_self_weight"] else 0)
    wu = s["load_factor"] * (gk + s["live_load_kn_m2"])
    xs = [r["clear_span_mm"] for r in s["bays_x"]]
    ys = [r["clear_span_mm"] for r in s["bays_y"]]
    nx, ny = len(xs), len(ys)
    outer = {"W": s["west_edge"], "E": s["east_edge"], "S": s["south_edge"], "N": s["north_edge"]}
    asmin = (0.0015 if fy <= 250 else 0.0012) * 1000 * D
    P: dict[str, dict] = {}
    for j in range(ny):
        for i in range(nx):
            name = f"P{j * nx + i + 1}"
            a, b = xs[i], ys[j]
            on = {"W": i > 0, "E": i < nx - 1, "S": j > 0, "N": j < ny - 1}
            edges = {k: ("continuous" if on[k] else outer[k]) for k in on}
            short = "x" if a <= b else "y"
            long_e = ("W", "E") if short == "x" else ("S", "N")
            short_e = ("S", "N") if short == "x" else ("W", "E")
            lxc, lyc = min(a, b), max(a, b)
            lx, ly = min(lxc + d1, lxc + sw), min(lyc + d2, lyc + sw)
            r = ly / lx
            ld = sum(edges[k] == "discontinuous" for k in long_e)
            sd = sum(edges[k] == "discontinuous" for k in short_e)
            case = which_case(ld, sd)
            neg, pos, nyc, pyc = T26[case]
            L2 = (lx / 1000) ** 2
            mx_neg = interp(R26, neg, r) * wu * L2 if neg else None
            my_neg = nyc * wu * L2 if nyc is not None else None
            sup = {k: (0.0 if edges[k] == "discontinuous" else (mx_neg if k in long_e else my_neg)) for k in edges}
            P[name] = dict(i=i, j=j, a=a, b=b, edges=edges, short=short, long_e=long_e, short_e=short_e, lx=lx, ly=ly, ratio=r, case=case,
                           pos_x=interp(R26, pos, r) * wu * L2, pos_y=pyc * wu * L2, sup=sup, final=dict(sup), ld=ld, sd=sd, lxc=lxc, lyc=lyc,
                           beyond=[k for k in on if not on[k] and outer[k] == "continuous"])  # sides of the floor with a slab beyond
    opp = {"W": "E", "E": "W", "S": "N", "N": "S"}

    def span_along(p: dict, along: str) -> float:
        return p["lx"] if along == p["short"] else p["ly"]

    E: dict[str, dict] = {}
    for j in range(ny):
        for i in range(nx):
            pa = P[f"P{j * nx + i + 1}"]
            for di, dj, along, sa, sb, length in ((1, 0, "x", "E", "W", ys[j]), (0, 1, "y", "N", "S", xs[i])):
                if i + di >= nx or j + dj >= ny:
                    continue
                pb = P[f"P{(j + dj) * nx + i + di + 1}"]
                ka = (1.0 if pa["edges"][opp[sa]] == "continuous" else 0.75) / span_along(pa, along)
                kb = (1.0 if pb["edges"][opp[sb]] == "continuous" else 0.75) / span_along(pb, along)
                ma, mb = pa["sup"][sa], pb["sup"][sb]
                theta = (ma - mb) / (ka + kb)  # the rotation (times 4EI) that balances the joint: a rotation eases one side, loads the other
                m = ma - ka * theta if s["support_moments"] == "distributed" else max(ma, mb)
                if s["support_moments"] == "distributed" and not close(m, mb + kb * theta, 1e-12):
                    raise AssertionError("the joint is not balanced")
                pa["final"][sa] = pb["final"][sb] = m
                name = f"P{j * nx + i + 1}-P{(j + dj) * nx + i + di + 1}"
                E[name] = dict(a=pa, b=pb, sa=sa, sb=sb, along=along, length=length, ka=ka, kb=kb, ma=ma, mb=mb, m=m)
    for p in P.values():
        if s["support_moments"] == "distributed":
            p["span_short"] = p["pos_x"] + sum(p["sup"][k] for k in p["long_e"]) / 2 - sum(p["final"][k] for k in p["long_e"]) / 2
            p["span_long"] = p["pos_y"] + sum(p["sup"][k] for k in p["short_e"]) / 2 - sum(p["final"][k] for k in p["short_e"]) / 2
        else:
            p["span_short"], p["span_long"] = p["pos_x"], p["pos_y"]
    along_x = sum(1 for p in P.values() if p["short"] == "x")
    primary = "x" if 2 * along_x >= len(P) else "y"
    out = dict(d_out=d1, d_in=d2, wu=wu, primary=primary, panels=P, edges=E, as_min=asmin)

    need: dict[str, float] = {}
    for name, p in P.items():
        g_short, g_long = p["short"], ("y" if p["short"] == "x" else "x")
        need[f"{name}_bottom_x"] = steel_by_stress_block(p["span_short"], d1, fck, fy)
        need[f"{name}_bottom_y"] = steel_by_stress_block(p["span_long"], d2, fck, fy)
        if p["ld"]:
            need[f"{name}_top_x_disc"] = 0.5 * max(need[f"{name}_bottom_x"], asmin)
        if p["sd"]:
            need[f"{name}_top_y_disc"] = 0.5 * max(need[f"{name}_bottom_y"], asmin)
        if p["ld"] or p["sd"]:
            need[f"{name}_torsion"] = 0.75 * steel_by_stress_block(max(p["span_short"], p["pos_x"]), d1, fck, fy)
        p["d_top"] = {g: (d1 if g == primary else d2) for g in (g_short, g_long)}
        # a side of the floor with a slab beyond: the panel's own Table 26 moment, top bars across it (interpretation 233)
        for key, sides, g in (("top_x_cont", p["long_e"], g_short), ("top_y_cont", p["short_e"], g_long)):
            on_it = [k for k in sides if k in p["beyond"]]
            if on_it:
                need[f"{name}_{key}"] = steel_by_stress_block(p["sup"][on_it[0]], p["d_top"][g], fck, fy)
        # shear and deflection
        area_x = 1000 * math.pi * dia * dia / 4 / spacing[f"{name}_bottom_x"]
        pt = 100 * area_x / (1000 * d1)
        p["vu"] = wu * (p["lxc"] / 2000 - d1 / 1000)
        p["tau_v"] = p["vu"] * 1e3 / (1000 * d1)
        p["tau_c"] = tau_c_closed(fck, pt)
        if p["lx"] <= 3500 and s["live_load_kn_m2"] <= 3 and fy <= 415:
            p["defl_ratio"] = p["lx"] / D
            p["defl_allow"] = (35 if p["ld"] == 2 and p["sd"] == 2 else 40) * (0.8 if fy > 250 else 1.0)
        else:
            fs = 0.58 * fy * max(need[f"{name}_bottom_x"], asmin) / area_x
            p["defl_ratio"] = p["lx"] / d1
            p["defl_allow"] = (20 if p["ld"] == 2 else 26) * (10000 / p["lx"] if p["lx"] > 10000 else 1) * kt(fs, pt)
    for name, e in E.items():
        e["d"] = d1 if e["along"] == primary else d2
        need[f"{name}_top"] = steel_by_stress_block(e["m"], e["d"], fck, fy)
        e["extents"] = {}
        for p, side in ((e["a"], e["sa"]), (e["b"], e["sb"])):
            span = span_along(p, e["along"])
            ext = 0.3 * span
            x0 = None
            if s["support_moments"] == "distributed" and e["m"] > p["sup"][side] * (1 + 1e-9):
                ms = p["span_short"] if e["along"] == p["short"] else p["span_long"]
                x0 = contraflexure(e["m"], p["final"][opp[side]], ms) * span
                ext = max(ext, x0 + max(e["d"], 12 * dia))
            e["extents"][next(k for k, v in P.items() if v is p)] = dict(contraflexure=x0, extent=ext)
    out["need"] = need
    out["k"] = k_slab(D)
    out["concrete"] = sum(xs) * sum(ys) * D * 1e-9
    return out


def get(res: dict, path: tuple) -> object:
    node = res["data"]
    for k in path[1:] if path[0] == "data" else ("panels",) + path[1:]:
        node = node[k]
    return node


def compare(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    d = res["data"]
    h = hand(s, d["dia"], d["spacing"])
    bad: list[str] = []
    n = 0

    def chk(label: str, engine: float, want: float, tol: float) -> None:
        nonlocal n
        n += 1
        if engine is None or not close(engine, want, tol):
            bad.append(f"{name}: {label} engine {engine} hand {want:.6g}")

    for key in ("d_out", "d_in", "wu", "as_min"):
        chk(key, d[key], h[key], 1e-9)
    n += 1
    if d["primary"] != h["primary"]:
        bad.append(f"{name}: primary direction engine {d['primary']} hand {h['primary']}")
    if set(d["panels"]) != set(h["panels"]) or set(d["edges"]) != set(h["edges"]):
        return n, bad + [f"{name}: panels or edges differ: {sorted(d['panels'])} / {sorted(d['edges'])}"]
    for m, hp in h["panels"].items():
        ep = d["panels"][m]
        n += 2
        if ep["case"] != hp["case"] or ep["short"] != hp["short"]:
            bad.append(f"{name}: {m} case {ep['case']} / {hp['case']}, short {ep['short']} / {hp['short']}")
        for key in ("lx", "ly", "ratio"):
            chk(f"{m} {key}", ep[key], hp[key], 1e-6)
        chk(f"{m} M_x+ (Table 26)", ep["table"]["pos_x"], hp["pos_x"], TOL["moment"])
        chk(f"{m} M_y+ (Table 26)", ep["table"]["pos_y"], hp["pos_y"], TOL["moment"])
        for side in "WESN":
            chk(f"{m} support {side} (Table 26)", ep["supports"][side], hp["sup"][side], TOL["moment"])
            chk(f"{m} support {side} (final)", ep["final"][side], hp["final"][side], TOL["moment"])
        chk(f"{m} adjusted short span", ep["span_short"], hp["span_short"], TOL["moment"])
        chk(f"{m} adjusted long span", ep["span_long"], hp["span_long"], TOL["moment"])
        for key, tol in (("vu", 1e-6), ("tau_v", 1e-6), ("tau_c", TOL["tau_c"]), ("defl_ratio", 1e-6), ("defl_allow", TOL["defl"])):
            chk(f"{m} {key}", ep[key], hp[key], tol)
        if f"{m}_torsion" in h["need"]:
            chk(f"{m} torsion steel", ep["torsion_as"], h["need"][f"{m}_torsion"], TOL["steel"])
    for e_name, he in h["edges"].items():
        ee = d["edges"][e_name]
        chk(f"{e_name} k_a", ee["k_a"], he["ka"], 1e-6)
        chk(f"{e_name} k_b", ee["k_b"], he["kb"], 1e-6)
        chk(f"{e_name} moment", ee["moment"], he["m"], TOL["moment"])
        chk(f"{e_name} d", ee["d"], he["d"], 1e-9)
        for m, hx in he["extents"].items():
            ex = ee["extents"][m]
            n += 1
            if (ex["contraflexure"] is None) != (hx["contraflexure"] is None):
                bad.append(f"{name}: {e_name} into {m}: contraflexure engine {ex['contraflexure']} hand {hx['contraflexure']}")
                continue
            if hx["contraflexure"] is not None:
                chk(f"{e_name} into {m} contraflexure", ex["contraflexure"], hx["contraflexure"], 1e-5)
            chk(f"{e_name} into {m} extent", ex["extent"], hx["extent"], 1e-5)
    for key, want in h["need"].items():
        chk(f"steel {key}", d["as_flex"].get(key), want, TOL["steel"])
    # the bars provided carry the hand's requirement within the spacing rules
    area = 1000 * math.pi * d["dia"] ** 2 / 4
    for key, s_ in d["spacing"].items():
        want = h["need"].get(key, 0.0)
        if "_bottom" in key:
            want = max(want, h["as_min"])
        n += 1
        if area / s_ < want * (1 - TOL["steel"]):
            bad.append(f"{name}: {key} provides {area / s_:.0f} below the hand requirement {want:.0f}")
        n += 1
        if s_ > min(3 * h["d_out"], 300) + 1e-9:
            bad.append(f"{name}: {key} spacing {s_} above 3d / 300")
    # the schedule's top bars over each edge and the concrete
    items = {i["mark"]: i for i in res["bbs"]["items"]}
    for k, (e_name, he) in enumerate(h["edges"].items(), start=1):
        x = list(he["extents"].values())
        want = math.ceil((x[0]["extent"] + s["support_width_mm"] + x[1]["extent"]) / 5 - 1e-9) * 5
        chk(f"{e_name} top bar length", items[f"T{k}"]["cutting_length_mm"], want, 1e-9)
        n += 1
        if items[f"T{k}"]["count"] != int(math.floor(he["length"] / d["spacing"][f"{e_name}_top"] + 1e-9)) + 1:
            bad.append(f"{name}: {e_name} top bar count {items[f'T{k}']['count']}")
    # the top bars over the sides of the floor with a slab beyond: 0.3 l each side of the beam, as many as the edge's length takes
    for m, hp in h["panels"].items():
        for key, which, sides, span, edge_len in (("top_x_cont", "long", hp["long_e"], hp["lx"], hp["lyc"]),
                                                  ("top_y_cont", "short", hp["short_e"], hp["ly"], hp["lxc"])):
            k_out = sum(1 for k in sides if k in hp["beyond"])
            rows = [i for i in res["bbs"]["items"] if i["description"].startswith(f"{m}: top bars over continuous {which} edges")]
            n += 1
            if not k_out:
                if rows:
                    bad.append(f"{name}: {m} schedules top bars over continuous {which} edges it does not have")
                continue
            if len(rows) != 1:
                bad.append(f"{name}: {m} top bars over continuous {which} edges scheduled {len(rows)} times")
                continue
            chk(f"{m} {key} length", rows[0]["cutting_length_mm"], math.ceil((0.6 * span + s["support_width_mm"]) / 5 - 1e-9) * 5, 1e-9)
            n += 1
            if rows[0]["count"] != k_out * (int(math.floor(edge_len / d["spacing"][f"{m}_{key}"] + 1e-9)) + 1):
                bad.append(f"{name}: {m} {key} count {rows[0]['count']}")
    chk("concrete", res["quantities"]["concrete_m3"], round(h["concrete"], 3), 1e-9)
    return n, bad


@contextmanager
def faulty(target: str, replacement: object):
    with mock.patch(target, replacement):
        yield


FAULTS = [
    ("the far edge's 3/4 left out", "app.engineering.is456_slabs.FAR_EDGE_DISCONTINUOUS", 1.0, "BASE"),
    ("the spans not adjusted", "app.engineering.is456_slabs.adjusted_span_moment", lambda m, t, n: m, "BASE"),
    ("no point of contraflexure", "app.engineering.is456_slabs.parabolic_span", lambda m1, m2, ms: (1.0, 0.0, 0.0), "a narrow bay beside a square one"),
    ("no top bars over a continuous side of the floor", "app.modules.structural.domain.slab_panels.outer_continuous", lambda p, which: [],
     "2 x 2, west and south continuous"),
]


def main() -> int:
    bad: list[str] = []
    defaults = SlabPanelsInput().model_dump()
    if defaults != BASE:
        bad.append(f"engine defaults differ from BASE: { {k: (defaults.get(k), BASE.get(k)) for k in set(defaults) | set(BASE) if defaults.get(k) != BASE.get(k)} }")
    base = design_slab_panels(SlabPanelsInput(**BASE))
    for path, want in BASE_EXPECTED.items():
        got = get(base, path)
        if not (close(got, want, 1e-9) if isinstance(want, float) else got == want):  # type: ignore[arg-type]
            bad.append(f"base: {path} engine {got} expected {want}")
    if base["status"] != "ok":
        bad.append(f"base: engine reports {base['status']}")
    n_base, b0 = compare("base", BASE, base)
    bad += b0
    n_cases = 0
    contraflexures = 0
    for name, ov in CASES:
        s = dict(BASE, **ov)
        res = design_slab_panels(SlabPanelsInput(**s))
        if res["status"] == "stopped":
            bad.append(f"{name}: stopped unexpectedly: {res['stop_message']}")
            continue
        n, b1 = compare(name, s, res)
        n_cases += n
        bad += b1
        contraflexures += sum(1 for e in res["data"]["edges"].values() for x in e["extents"].values() if x["contraflexure"] is not None
                              and x["extent"] > x["base"] + 1e-6)
        if res["status"] != "ok":
            failed = [i["title"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check" and not i["ok"]]
            bad.append(f"{name}: engine reports Not OK: {failed}")
    if not contraflexures:
        bad.append("no case extends its top bars beyond 0.3 l by Cl. 24.4.1: the branch is not exercised")
    for name, ov, want in STOPS:
        res = design_slab_panels(SlabPanelsInput(**dict(BASE, **ov)))
        if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
            bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
    caught = 0
    for label, target, replacement, case in FAULTS:
        s = dict(BASE, **(dict(CASES)[case] if case != "BASE" else {}))
        with faulty(target, replacement):
            res = design_slab_panels(SlabPanelsInput(**s))
        _, b = compare(label, s, res) if res["status"] != "stopped" else (0, ["stopped"])
        if b:
            caught += 1
        else:
            bad.append(f"faulty engine not caught: {label}")
    assert is456_slabs.FAR_EDGE_DISCONTINUOUS == 0.75  # the patches are undone
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_base + len(BASE_EXPECTED)} results of the worked example and {n_cases} values of {len(CASES)} alternative-input cases agree "
          f"with the independent hand check ({contraflexures} top bars extended past a point of contraflexure); {len(STOPS)} stop states correct; "
          f"{caught} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
