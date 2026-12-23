#!/usr/bin/env python3
"""Independent hand check of the counterfort retaining wall (STR-052, interpretations 207 to 210).

From the clauses of IS 456:2000, with the cantilever wall's hand check (``check_retaining_wall``) for what the two walls share
(Coulomb's K_a, the soil's pressure, the statics by the shoelace formula, the pressure under the base as the line that balances the
loads, the toe by strips, the bars across the base, the shear key, Table 19, k, L_d and the steel by bisection), by a different
route where one exists:

  * the panel by trying n = 2, 3, ... counterforts until L / (n - 1 + 2/sqrt 6) is within the spacing entered (engine: the
    ceiling in closed form); the ends a from a^2/2 = s^2/12, the overhang's moment equal to an interior support's;
  * the counterforts' weight: each a triangle heel x h by the shoelace formula, its concrete less the soil it displaces at the mean
    unit weight of the soil's column over the heel by Simpson's rule (engine: heel h / 2 at heel/3 and the soil's weight over the
    heel divided by its area), added to the cantilever wall's statics, the pressure under the base balanced again;
  * the stem's bands: the pressure scanned at 61 points of each band and on both sides of each layer's boundary and the water
    table for the greatest moment over the counterforts, the coefficients of Table 12 and Table 13 written out here (engine: the
    band's ends and the boundaries, where the pressure is linear between);
  * the stem's bottom as a cantilever: Simpson's rule on the pressure within a_v = s/2 of the base times its arm (engine:
    differences of the closed-form moment and shear of the pressure from the top);
  * the heel: its net load at 41 points across it, where the pressure under the base meets nought and, for layers parallel to a
    slope, where a boundary meets the base's top or the water table (engine: at the stem's face, the heel's end and those points,
    linear between), the soil's column by Simpson's rule on its unit weight, under a slope the column at each point;
  * the counterfort: its moment and shear by Simpson's rule on the pressure over the stem's height times the spacing; its depth at
    the base as the distance from the stem's front foot to the back edge's line by the cross product, tan theta = heel / h (engine:
    (t + heel) cos theta and atan); the flange b_f = h/6 + b_w + 6 t within a spacing; its steel by bisection on Annex G-1.1(b)
    with b = b_f where the neutral axis is in the flange, else on the force of Annex G-2.2.2; M_u,lim of G-2.2 written out;
    tau_c,max from Table 20 written out; its bars in one layer by their clear distance;
  * the ties: two-legged, for the stem's reaction at the band's greatest pressure on a spacing plus the shear reinforcement, and
    for the heel's greatest net load down on a spacing, each at the smallest size whose spacing is 100 mm or more;
  * the schedule and the take-off from the bars' geometry: the counterforts' bars along the back edge by similar triangles (engine:
    (h - c) / cos theta), their concrete below the ground in front by Simpson's rule on their length (engine: the closed form);
  * the search: the engine's wall passes by hand; a base 50 mm thinner fails at its least width; where the base widened, the least
    thickness's base by hand and the walk down from it; a stem 50 mm thinner fails; a smaller bar fails in each band, in the
    vertical bars, the counterfort, its ties and the base's bars; a counterfort 50 mm thinner fails.

Worked example (the defaults with counterforts and 6 m of earth retained, s = 2620, a = 1070): band 3 of the stem at its foot,
6700 mm down: p_d = (1/3)(18)(6.7) = 40.20, p_q = (1/3)(10) = 3.33 kN/m2; M_s = 1.5 (40.20 x 2.62^2/12 + 3.33 x 2.62^2/9) = 38.31
kN m; V = 1.5 (43.53)(0.6 x 2.62) = 102.65 kN.

Run:  python tests/handcheck/check_counterfort_wall.py
"""

from __future__ import annotations

import functools
import math
import pathlib
import sys
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import check_retaining_wall as cw  # noqa: E402  (the cantilever wall by hand)
from earthwork_by_hand import dig, prismoid  # noqa: E402  (earthwork by hand)

from app.modules.structural.domain.retaining_wall import RetainingWallInput, design_retaining_wall  # noqa: E402

BASE = dict(cw.BASE, wall="counterfort", retained_height_mm=6000)
BASE_EXPECTED = dict(db=550.0, B=5350.0, toe=1400.0, tb=250.0, heel=3700.0)

# name, inputs, and the checks the engine must fail (and the hand check with it)
CASES: list[tuple[str, dict] | tuple[str, dict, set[str]]] = [
    ("4 m of earth", dict(retained_height_mm=4000)),
    ("8 m of earth", dict(retained_height_mm=8000)),
    ("a short panel: two counterforts", dict(retained_height_mm=3000, length_mm=4000)),
    ("counterforts far apart", dict(counterfort_spacing_mm=4500)),
    ("counterforts close, thick ones entered", dict(counterfort_spacing_mm=2000, counterfort_thickness_mm=450)),
    ("water table", dict(water="water_table", water_table_mm=3000)),
    ("sloping backfill", dict(retained_height_mm=5000, backfill_slope_deg=15)),
    ("two layers, cohesive on top", dict(layers="two", cohesion_kn_m2=5)),
    ("two layers under a slope", dict(layers="two", backfill_slope_deg=10)),
    ("cohesive soil under a slope, water table", dict(cohesion_kn_m2=6, backfill_slope_deg=10, water="water_table", water_table_mm=3000)),
    ("shear key", dict(sliding_resistance="key")),
    ("shear key, thick levelling course, working space and sloping sides", dict(sliding_resistance="key", founding_depth_mm=2000, pcc_thickness_mm=150,
                                                                                 pcc_margin_mm=300, working_space_mm=600, side_slope=0.5)),
    ("no levelling course, sides 1 in 1", dict(pcc_thickness_mm=0, side_slope=1.0)),
    ("passive pressure in front", dict(sliding_resistance="passive")),
    ("Fe500 M30", dict(fy=500, fck=30)),
    ("Fe250 M20, mild", dict(fy=250, fck=20, exposure="mild")),
    ("fixed T16 stem bars", dict(stem_bar_dia_mm=16)),
    ("stem entered", dict(stem_top_mm=300, stem_base_mm=300)),
    ("base entered", dict(base_thickness_mm=600, toe_mm=1400, heel_mm=3700)),
    ("base entered too narrow", dict(base_thickness_mm=550, toe_mm=600, heel_mm=2500), {"sliding", "middle_third", "bearing", "shear_heel"}),
    # the earthquake (STR-066, interpretation 239)
    ("earthquake", dict(earthquake="seismic")),
    ("earthquake, 4 m of earth", dict(earthquake="seismic", retained_height_mm=4000)),
    ("earthquake, shear key", dict(earthquake="seismic", sliding_resistance="key")),
    ("earthquake, passive pressure, alpha_v nought, bearing increased", dict(earthquake="seismic", sliding_resistance="passive", alpha_v=0.0,
                                                                               bearing_increase_pct=25)),
    ("earthquake, sloping backfill", dict(earthquake="seismic", alpha_h=0.08, retained_height_mm=5000, backfill_slope_deg=10)),
    ("earthquake, two layers", dict(earthquake="seismic", layers="two")),
    ("earthquake, water below the base, a key", dict(earthquake="seismic", water="water_table", water_table_mm=7000, sliding_resistance="key")),
    ("earthquake, strong shaking, strong soil, a key", dict(earthquake="seismic", alpha_h=0.16, phi_deg=36, soil_unit_weight_kn_m3=20,
                                                           sliding_resistance="key")),
    ("earthquake, counterforts close, Fe500 M30", dict(earthquake="seismic", counterfort_spacing_mm=2200, fy=500, fck=30)),
    ("earthquake, strong shaking, 5 m, a key: the base sized again with thicker counterforts", dict(earthquake="seismic", alpha_h=0.16,
                                                                                                retained_height_mm=5000, sliding_resistance="key")),
    ("earthquake, the static wall's base entered", dict(earthquake="seismic", base_thickness_mm=550, toe_mm=1400, heel_mm=3700),
     {"sliding_eq", "bearing_eq", "shear_heel", "shear_toe"}),
    # a cohesive soil in the earthquake (STR-067, interpretation 241)
    ("earthquake, cohesive soil", dict(earthquake="seismic", cohesion_kn_m2=8)),
    ("earthquake, two layers cohesive on top, a key", dict(earthquake="seismic", layers="two", cohesion_kn_m2=5, sliding_resistance="key")),
    ("earthquake, cohesive soil under a slope, water table", dict(earthquake="seismic", cohesion_kn_m2=6, backfill_slope_deg=10, water="water_table",
                                                                water_table_mm=3000, alpha_h=0.06, friction=0.6)),
]

STOPS: list[tuple[str, dict, str]] = [
    ("the stem entered far too thin", dict(retained_height_mm=8000, stem_top_mm=150, stem_base_mm=150), "The stem's thickness entered needs"),
    ("soil too weak for any base", dict(retained_height_mm=8000, sbc_kn_m2=60), "No base up to 15 m wide"),
    ("8 m in the earthquake: no counterfort up to 1 m thick", dict(retained_height_mm=8000, earthquake="seismic", sliding_resistance="key"),
     "No counterfort up to 1 m thick"),
]

RIB_BARS = (16, 20, 25, 32)
LINKS = (8, 10, 12)
TABLE20 = {15: 2.5, 20: 2.8, 25: 3.1, 30: 3.5, 35: 3.7, 40: 4.0}  # tau_c,max, N/mm2, as commonly published
TABLE12 = {"dead_support": 1 / 12, "dead_span": 1 / 16, "imposed_support": 1 / 9, "imposed_span": 1 / 12}  # interior supports and spans
TABLE13 = 0.6  # the largest shear coefficient at an interior support, dead and imposed
STEEL_PER_M3 = 7850e-6  # kg per mm2 per m

_STATICS = cw.statics


def items_of(s: dict) -> tuple:
    return tuple(sorted(s.items()))


# ------------------------------------------------------------------------------------------------------------ the panel

def panel(s: dict) -> tuple[int, float, float]:
    """(n, s, a): the fewest counterforts at the greatest spacing entered or less, the ends a = s/sqrt 6 beyond the end ones."""
    L, smax = float(s["length_mm"]), float(s["counterfort_spacing_mm"])
    n = 2
    while L / (n - 1 + 2 / math.sqrt(6)) > smax + 1e-9:
        n += 1
    sp = cw.floor_to(L / (n - 1 + 2 / math.sqrt(6)), 10)
    return n, sp, (L - (n - 1) * sp) / 2


# ------------------------------------------------------------------------------------------------------------ statics

def rib_weight(s: dict, st: dict, db: float, tb: float, toe: float, heel: float) -> tuple[float, float, float]:
    """(W per metre of wall, its x from the toe, its height above the base's underside): the counterforts' concrete less the soil they
    displace."""
    _, sp, _ = panel(s)
    bw = s.get("_bw", s["counterfort_thickness_mm"])
    m = 1e-3
    x0, Db, H = (toe + tb) * m, db * m, st["H"] * m
    area, xc, yc = cw.centroid([(x0, Db), (x0 + heel * m, Db), (x0, H)])
    h = H - Db
    mean = cw._column(items_of(s), h) / h
    if cw.profiled_h(s):  # the mean over the soil above the heel, to its sloping surface (interpretation 212)
        mean = st["w_soil"] / (heel * m * (h + (st["hv"] - st["H"]) * m / 2))
    return (s["concrete_unit_weight_kn_m3"] - mean) * area * bw / sp, xc, yc


def cf_statics(s: dict, df: float, db: float, tb: float, toe: float, heel: float, key: float = 0.0, sign: int = 0, quakes: bool = True) -> dict:
    """The cantilever wall's statics with the stem uniform and the counterforts' weight added, the pressure balanced again; in an
    earthquake's case their weight times (1 + sign alpha_v) and their inertia alpha_h W at their centroid (interpretation 239). The
    earthquake's cases come back here through the patched ``cw.statics``."""
    if s.get("wall") != "counterfort":
        return _STATICS(s, df, db, tb, toe, heel, key, sign, quakes)
    st = _STATICS(dict(s, stem_top_mm=tb), df, db, tb, toe, heel, key, sign, quakes)
    dw, xc, yc = rib_weight(s, st, db, tb, toe, heel)
    B = st["B"] / 1000
    gv, fe = st["gv"], (s["alpha_h"] * dw if sign else 0.0)
    w_d, mr_d = st["w_d"] + gv * dw, st["mr_d"] + gv * dw * xc
    ph, mo_e = st["ph"] + fe, st["mo_e"] + fe * yc
    resistance = s["friction"] * max(0.9 * w_d - st["u"], 0.0) + 0.9 * st["pp"]
    return st | dict(w_d=w_d, mr_d=mr_d, restoring=0.9 * mr_d, resistance=resistance, fs=resistance / ph if ph > 0 else math.inf, ph=ph,
                     pe=st["pe"] + fe, mo_e=mo_e, overturning=st["overturning"] + 1.4 * fe * yc, w_cf=dw, fe_cf=fe, y_cf=yc,
                     cases=tuple(cw.pressure(c["v"] + gv * dw, c["m"] + gv * dw * xc - fe * yc, B) for c in st["cases"]))


# ------------------------------------------------------------------------------------------------------------ the stem

def p_at(s: dict, z: float, q: float) -> float:
    """The horizontal service pressure on the stem z mm below its top, kN/m2 (the lower layer's at a boundary)."""
    u, zw = max(z, 0.0) / 1000, cw.hw_of(s)
    if cw.profiled_h(s):  # inclined at the slope: its horizontal part
        return cw.pa(s, u, zw, q) * math.cos(math.radians(s["backfill_slope_deg"])) + cw.u_water(u, zw)
    ka = cw.ka_coulomb(s["phi_deg"], s["backfill_slope_deg"])
    return ka * math.cos(math.radians(s["backfill_slope_deg"])) * (cw.sigma(s, u, zw) + q) + cw.u_water(u, zw)


def increments(s: dict, h: float) -> list[tuple[float, float]]:
    """(dP_s, dP_q) of each of the earthquake's cases on the stem h mm high, by the cantilever wall's hand check (the trial wedges)."""
    return cw.stem_increments(s, h / 1000) if s["earthquake"] == "seismic" else []


def p_quake(s: dict, h: float, t: float, z: float, dps: float, dpq: float) -> tuple[float, float]:
    """(dead, imposed) the earthquake's pressure z mm below the top: the soil's increment uniform over h with the stem's inertia, the
    surcharge's a triangle from 2 dP_q / h at the top (interpretations 203, 239)."""
    cb, hs = math.cos(math.radians(s["backfill_slope_deg"])), h / 1000
    return cb * dps / hs + s["alpha_h"] * s["concrete_unit_weight_kn_m3"] * t / 1000, 2 * cb * dpq / hs * (1 - z / h)


def p_cases(s: dict, h: float, t: float, z: float) -> list[tuple[int, float, float]]:
    """(case, p_d, p_q) z mm below the top: the static, and each earthquake's case with its pressure added."""
    q = s["surcharge_kn_m2"]
    pd = p_at(s, z, 0.0)
    pq = p_at(s, z, q) - pd
    out = [(0, pd, pq)]
    for g, (dps, dpq) in zip((1, -1), increments(s, h), strict=False):
        ed, eq = p_quake(s, h, t, z, dps, dpq)
        out.append((g, pd + ed, pq + eq))
    return out


def quake_over(s: dict, h: float, t: float, a: float, b: float) -> tuple[float, float]:
    """(moment about the level b, force) of the earthquake's pressure between a and b mm below the top, the larger case's each, by
    Simpson's rule (the pressure is linear)."""
    am, bm = a / 1000, b / 1000
    mm = vv = 0.0
    for dps, dpq in increments(s, h):
        def pe(u: float, dps: float = dps, dpq: float = dpq) -> float:
            return sum(p_quake(s, h, t, u * 1000, dps, dpq))
        mm, vv = max(mm, cw.simpson(lambda u, pe=pe: pe(u) * (bm - u), am, bm, 2)), max(vv, cw.simpson(pe, am, bm, 2))
    return mm, vv


@functools.cache
def over(items: tuple, a: float, b: float) -> tuple[float, float]:
    """(moment about the level b, force) of the pressure with the surcharge between a and b mm below the stem's top, kN m and kN per
    metre, by Simpson's rule between the breaks."""
    s = dict(items)
    q, zw = s["surcharge_kn_m2"], cw.hw_of(s)
    am, bm = a / 1000, b / 1000

    def p(u: float) -> float:
        return p_at(s, u * 1000, q)
    if cw.profiled_h(s):
        pts = cw.breaks(s, zw, q, am, bm)
        return cw.integ(lambda u: p(u) * (bm - u), pts), cw.integ(p, pts)
    return cw.simpson2(lambda u: p(u) * (bm - u), am, bm, zw, 8), cw.simpson2(p, am, bm, zw, 8)


def cuts(s: dict) -> list[float]:
    """The layers' boundaries and the water table, mm below the stem's top."""
    zw = cw.hw_of(s) * 1000
    return [ly[0] * 1000 for ly in cw.layers_of(s)[1:]] + ([zw] if math.isfinite(zw) else [])


@functools.cache
def band_actions(items: tuple, h: float, sp: float, a: float, i: int, t: float) -> dict:
    """The band's greatest support moment (and its case), span moment, shear and pressure, scanning it in every case."""
    s = dict(items)
    gf = s["load_factor"]
    z1, z2 = h * i / 3, h * (i + 1) / 3
    S, A = sp / 1000, a / 1000
    zs = [z1 + (z2 - z1) * j / 60 for j in range(61)] + [c + e for c in cuts(s) if z1 < c < z2 for e in (-1e-6, 1e-6)]
    m_sup = m_span = v = p_max = 0.0
    case = 0
    for z in zs:
        for g, pd, pq in p_cases(s, h, t, z):
            ms = gf * max(pd * S * S * TABLE12["dead_support"] + pq * S * S * TABLE12["imposed_support"], (pd + pq) * A * A / 2)
            if ms > m_sup + 1e-9:
                m_sup, case = ms, g
            m_span = max(m_span, gf * (pd * S * S * TABLE12["dead_span"] + pq * S * S * TABLE12["imposed_span"]))
            v = max(v, gf * (pd + pq) * max(TABLE13 * S, A))
            p_max = max(p_max, pd + pq)
    return dict(z1=z1, z2=z2, m_sup=m_sup, m_span=m_span, v=v, p_max=p_max, case=case)


def fits(s: dict, sp: float, dia: float, D: float) -> bool:
    return sp >= 100 and sp - dia >= max(dia, s["max_aggregate_mm"] + 5) and dia <= D / 8


def band(s: dict, h: float, sp: float, a: float, i: int, t: float, dia: int, cover: float) -> dict:
    fck, fy = float(s["fck"]), float(s["fy"])
    out = dict(band_actions(items_of(s), h, sp, a, i, t))
    d = t - cover - dia / 2
    lim = cw.mu_lim(fck, fy, 1000, d)
    out |= dict(dia=dia, d=d, mu_lim=lim, as_min=cw.pct(fy) * 1000 * t / 2, k=cw.k_slab(t), flex=out["m_sup"] <= lim, ok=False)
    if not out["flex"]:
        return out
    as_sup, as_span = cw.steel(out["m_sup"], 1000, d, fck, fy), cw.steel(out["m_span"], 1000, d, fck, fy)
    smax = min(3 * d, 300)
    back, back_area = cw.bars(max(as_sup, out["as_min"]), dia, smax)
    front, front_area = cw.bars(max(as_span, out["as_min"]), dia, smax)
    tau = out["v"] * 1e3 / (1000 * d)
    tc = out["k"] * cw.table19(fck, 100 * back_area / (1000 * d))
    fit = fits(s, back, dia, t) and fits(s, front, dia, t)
    return out | dict(as_sup=as_sup, as_span=as_span, back=back, back_area=back_area, front=front, front_area=front_area, tau=tau, tc=tc,
                      fit=fit, ok=fit and tau <= tc)


def vertical(s: dict, h: float, sp: float, t: float, dia_h: int, dia: int, cover: float) -> dict:
    fck, fy, gf = float(s["fck"]), float(s["fy"]), s["load_factor"]
    av = min(sp / 2, h)
    mm, vv = over(items_of(s), h - av, h)
    me, ve = quake_over(s, h, t, h - av, h)
    mm, vv = mm + me, vv + ve
    d = t - cover - dia_h - dia / 2
    lim = cw.mu_lim(fck, fy, 1000, d)
    out = dict(av=av, dia=dia, d=d, mu=gf * mm, vu=gf * vv, mu_lim=lim, as_min=cw.pct(fy) * 1000 * t / 2, k=cw.k_slab(t), ld=cw.ld(dia, fck, fy),
               ok=False)
    out["flex"] = out["mu"] <= lim
    if not out["flex"]:
        return out
    as_flex = cw.steel(out["mu"], 1000, d, fck, fy)
    sv, area = cw.bars(max(as_flex, out["as_min"]), dia, min(3 * d, 300))
    tau = out["vu"] * 1e3 / (1000 * d)
    tc = out["k"] * cw.table19(fck, 100 * area / (1000 * d))
    fit = fits(s, sv, dia, t)
    return out | dict(as_flex=as_flex, s=sv, area=area, tau=tau, tc=tc, fit=fit, ok=fit and tau <= tc)


def first(trials: list[dict]) -> dict:
    return next((x for x in trials if x["ok"]), None) or next((x for x in trials if x["flex"] and x.get("fit")), trials[0])


def stem_at(s: dict, h: float, t: float, cover: float, band_dias: list[list[int]]) -> dict:
    """The stem at thickness t: each band's first passing bar of its list, and the smallest vertical bar that passes."""
    _, sp, a = panel(s)
    bands = [first([band(s, h, sp, a, i, t, dia, cover) for dia in band_dias[i]]) for i in range(3)]
    v = first([vertical(s, h, sp, t, bands[-1]["dia"], dv, cover) for dv in cw.DIAS])
    dh = max(b["dia"] for b in bands)
    req, smax = 0.5 * cw.pct(float(s["fy"])) * 1000 * t, min(5 * (t - cover - dh), 450)
    fdia = next((m for m in cw.MESH if cw.bars(req, m, smax)[0] >= 100), cw.MESH[-1])
    return dict(t=t, bands=bands, vertical=v, front=dict(dia=fdia, s=cw.bars(req, fdia, smax)[0], req=req),
                ok=all(b["ok"] for b in bands) and v["ok"])


def stem_dias(s: dict) -> list[int]:
    return [s["stem_bar_dia_mm"]] if s["stem_bar_dia_mm"] else list(cw.DIAS)


def select_stem(s: dict, h: float, cover: float) -> dict | None:
    dias = stem_dias(s)
    ts = [float(s["stem_top_mm"])] if s["stem_base_mm"] is not None else [cw.ceil_to(s["stem_top_mm"], 50) + 50 * i for i in range(40)]
    for t in ts:
        if t > 2000:
            break
        x = stem_at(s, h, t, cover, [dias] * 3)
        if x["ok"]:
            return x
    return None


# ------------------------------------------------------------------------------------------------------------ the heel

def heel_w(s: dict, st: dict, db: float, tb: float, toe: float, heel: float, i: int, x: float) -> float:
    """The heel's net factored load x m from the toe's end in case i of a situation (the static or an earthquake's), kN/m2, down positive:
    the weights times (1 + sign alpha_v) in the earthquake (interpretation 239)."""
    gc, gf, q, gs = s["concrete_unit_weight_kn_m3"], s["load_factor"], s["surcharge_kn_m2"], s["soil_unit_weight_kn_m3"]
    m = 1e-3
    x0, Lh, h = (toe + tb) * m, heel * m, st["h"] * m
    c = st["cases"][i]
    tanb = math.tan(math.radians(s["backfill_slope_deg"]))
    col = (cw.column(s, h + (x - x0) * tanb, cw.hw_of(s) + (x - x0) * tanb) if cw.profiled_h(s)  # the layers parallel to the slope
           else cw._column(items_of(s), h) + gs * tanb * (x - x0))
    down = (st["gv"] * (col + (q if i == 0 else 0.0) + gc * db * m)
            + (st["pv_s"] + (st["pv_q"] if i == 0 else 0.0)) / Lh)
    return gf * (down - c["f"](x) - st["up"](x))


def along(s: dict, db: float, m: float, across: int, dia: int, cover: float) -> dict:
    fck, fy = float(s["fck"]), float(s["fy"])
    d = db - cover - across - dia / 2
    lim = cw.mu_lim(fck, fy, 1000, d)
    out = dict(dia=dia, d=d, m=m, mu_lim=lim, as_min=cw.pct(fy) * 1000 * db / 2, ld=cw.ld(dia, fck, fy), flex=m <= lim, ok=False)
    if not out["flex"]:
        return out
    as_flex = cw.steel(m, 1000, d, fck, fy)
    sp, area = cw.bars(max(as_flex, out["as_min"]), dia, min(3 * d, 300))
    fit = fits(s, sp, dia, db)
    return out | dict(as_flex=as_flex, s=sp, area=area, fit=fit, ok=fit)


def heel_slab(s: dict, st: dict, db: float, tb: float, toe: float, heel: float, cover: float, top_across: int, bottom_across: int,
              dias: tuple[int, int] | None = None) -> dict:
    """The heel spanning between the counterforts: the greatest net loads by scanning, Table 12 and 13, each face's smallest bar that
    passes (or the bars given), the shear on the face in tension at the counterforts."""
    _, sp, a = panel(s)
    S, A = sp / 1000, a / 1000
    x0, B = (toe + tb) / 1000, st["B"] / 1000
    tanb, h = math.tan(math.radians(s["backfill_slope_deg"])), st["h"] / 1000
    bends = [x for ly in cw.layers_of(s)[1:] for d in (h, cw.hw_of(s)) if cw.profiled_h(s) and tanb > 0 and math.isfinite(d)
             and x0 < (x := x0 + (ly[0] - d) / tanb) < B]  # where a layer's boundary meets the base's top or the water table
    ws = []
    for sit in (st, *st["quakes"]):
        for i, c in enumerate(sit["cases"]):
            xs = [x0 + (B - x0) * j / 40 for j in range(41)] + ([c["kink"]] if c["kink"] is not None and x0 < c["kink"] < B else []) + bends
            ws += [heel_w(s, sit, db, tb, toe, heel, i, x) for x in xs]
    w_down, w_up = max(max(ws), 0.0), max(-min(ws), 0.0)
    sup = max(S * S * TABLE12["dead_support"], A * A / 2)
    m_top, m_bot = max(w_down * sup, w_up * S * S * TABLE12["dead_span"]), max(w_down * S * S * TABLE12["dead_span"], w_up * sup)
    base = [s["base_bar_dia_mm"]] if s["base_bar_dia_mm"] else list(cw.DIAS)

    def pick(m: float, across: int, given: int | None) -> dict:
        trials = [along(s, db, m, across, dia, cover) for dia in ([given] if given else base)]
        return next((x for x in trials if x["ok"]), None) or next((x for x in trials if x["flex"]), trials[0])
    top, bot = pick(m_top, top_across, dias[0] if dias else None), pick(m_bot, bottom_across, dias[1] if dias else None)
    v = max(w_down, w_up) * max(TABLE13 * S, A)
    at = top if w_down >= w_up else bot
    k = cw.k_slab(db)
    tau = v * 1e3 / (1000 * at["d"])
    tc = k * cw.table19(float(s["fck"]), 100 * at["area"] / (1000 * at["d"])) if at["flex"] else math.nan
    return dict(w_down=w_down, w_up=w_up, m_top=m_top, m_bottom=m_bot, v=v, k=k, tau=tau, tc=tc, top=top, bottom=bot,
                ok=top["ok"] and bot["ok"] and top["flex"] and bot["flex"] and tau <= tc)


def w_at(s: dict, st: dict, db: float, tb: float, toe: float, heel: float, x_mm: float) -> list[float]:
    """The heel's net load at a line, in each case of each situation."""
    return [heel_w(s, sit, db, tb, toe, heel, i, x_mm / 1000) for sit in (st, *st["quakes"]) for i in range(len(sit["cases"]))]


# ------------------------------------------------------------------------------------------------------------ the counterfort

def xu_ratio(fy: float) -> float:
    return 0.0035 / (0.0055 + 0.87 * fy / 2e5)


def flange_force(fck: float, bf: float, bw: float, df: float, d: float, xu: float) -> tuple[float, float]:
    """(C N, its moment about the steel N mm): a rectangle b_f wide in the flange, else Annex G-2.2.2 with y_f = 0.15 x_u + 0.65 D_f."""
    if xu <= df:
        return 0.36 * fck * bf * xu, 0.36 * fck * bf * xu * (d - 0.42 * xu)
    yf = min(0.15 * xu + 0.65 * df, df)
    web, fl = 0.36 * fck * bw * xu, 0.45 * fck * (bf - bw) * yf
    return web + fl, web * (d - 0.42 * xu) + fl * (d - yf / 2)


def flanged(mu: float, fck: float, fy: float, bf: float, bw: float, df: float, d: float) -> tuple[float, float]:
    """(M_u,lim kN m, A_s mm2): with the neutral axis in the flange the rectangle's steel by bisection on G-1.1(b), else by bisection on
    x_u for the moment of G-2.2.2; infinite above the limit."""
    lim = flange_force(fck, bf, bw, df, d, xu_ratio(fy) * d)[1] / 1e6
    if mu > lim:
        return lim, math.inf
    a = cw.steel(mu, bf, d, fck, fy)
    if 0.87 * fy * a / (0.36 * fck * bf) <= df:
        return lim, a
    lo, hi = df, xu_ratio(fy) * d
    for _ in range(200):
        x = (lo + hi) / 2
        lo, hi = (x, hi) if flange_force(fck, bf, bw, df, d, x)[1] / 1e6 < mu else (lo, x)
    return lim, flange_force(fck, bf, bw, df, d, hi)[0] / (0.87 * fy)


def tie_bars(req: float, dia: int, smax: float) -> tuple[float, float]:
    """(spacing in 10 mm steps, area per metre) of two-legged ties for an area, within the maximum."""
    a2 = 2 * math.pi * dia * dia / 4
    sp = min(cw.floor_to(1000 * a2 / req, 10), cw.floor_to(smax, 10)) if req > 0 else cw.floor_to(smax, 10)
    return sp, 1000 * a2 / sp


def rib(s: dict, h: float, t: float, heel: float, bands: list[dict], bw: float, link: int, cover: float) -> dict:
    fck, fy, gf = float(s["fck"]), float(s["fy"]), s["load_factor"]
    fys = min(fy, 415.0)
    _, sp, _ = panel(s)
    S = sp / 1000
    m0, v0 = over(items_of(s), 0.0, h)
    me, ve = quake_over(s, h, t, 0.0, h)
    # its own inertia in the earthquake: alpha_h gamma_c b_w times its triangle's area at its centroid, by the shoelace formula
    area, _, yc = cw.centroid([(0.0, 0.0), (heel / 1000, 0.0), (0.0, h / 1000)])
    fe = s["alpha_h"] * s["concrete_unit_weight_kn_m3"] * bw / 1000 * area if s["earthquake"] == "seismic" else 0.0
    mu, vu = gf * (S * (m0 + me) + fe * yc), gf * (S * (v0 + ve) + fe)
    L = math.hypot(heel, h)
    # the distance from the stem's front foot (0, 0) to the back edge through (t + heel, 0) and (t, h): |cross| / L
    D = abs((t + heel) * h - 0.0) / L
    tan_t, cos_t = heel / h, h / L
    bf = min(h / 6 + bw + 6 * t, sp)
    for dia in RIB_BARS:
        d = D - cover - link - dia / 2
        lim, as_flex = flanged(mu, fck, fy, bf, bw, t, d)
        as_min = 0.85 * bw * d / fy
        as_req = max(as_flex, as_min)
        count = max(2, math.ceil(as_req / (math.pi * dia * dia / 4) - 1e-9)) if math.isfinite(as_req) else 2
        clear = (bw - 2 * cover - 2 * link - count * dia) / (count - 1)
        clear_min = max(dia, s["max_aggregate_mm"] + 5)
        if not math.isfinite(as_flex) or clear >= clear_min - 1e-9:
            break
    as_prov = count * math.pi * dia * dia / 4
    out = dict(bw=bw, mu=mu, vu=vu, m_e=fe * yc, v_e=fe, theta=math.degrees(math.atan(tan_t)), D=D, d=d, bf=bf, mu_lim=lim, as_flex=as_flex, as_min=as_min,
               as_max=0.04 * bw * D, dia=dia, count=count, link=link, clear=clear, clear_min=clear_min, ld=cw.ld(dia, fck, fy), as_prov=as_prov,
               flex=math.isfinite(as_flex))
    vu_net = max(vu - mu / (d / 1000) * tan_t, 0.0)
    tau = vu_net * 1e3 / (bw * d)
    tc = cw.table19(fck, 100 * as_prov / (bw * d))
    asv_need = max(vu_net * 1e3 - tc * bw * d, 0.0) / (0.87 * fys * d) * 1000
    asv_min = 0.4 * bw / (0.87 * fys) * 1000
    ties = []
    for b in bands:
        req = gf * b["p_max"] * S * 1e3 / (0.87 * fy) + max(asv_need, asv_min)
        d_band = (t + heel * b["z2"] / h) * cos_t - cover - link - dia / 2
        smax = min(0.75 * d_band, 300.0)
        sv, area = tie_bars(req, link, smax)
        ties.append(dict(req=req, dia=link, s=sv, s_max=smax, area=area, ok=sv >= 100 and area >= req - 1e-6))
    out |= dict(vu_net=vu_net, tau=tau, tc=tc, tc_max=TABLE20[int(fck)], asv_need=asv_need, asv_min=asv_min, ties=ties)
    out["fit"] = out["flex"] and clear >= clear_min - 1e-9 and as_prov <= out["as_max"] + 1e-9
    out["ok"] = out["fit"] and tau <= out["tc_max"] and all(x["ok"] for x in ties)
    return out


def rib_at(s: dict, h: float, t: float, heel: float, bands: list[dict], bw: float, cover: float) -> dict:
    trials = [rib(s, h, t, heel, bands, bw, link, cover) for link in LINKS]
    return next((r for r in trials if all(x["ok"] for x in r["ties"])), trials[-1])


def select_rib(s: dict, h: float, t: float, heel: float, bands: list[dict], cover: float) -> tuple[dict | None, dict]:
    bw = float(s["counterfort_thickness_mm"])
    while True:
        r = rib_at(s, h, t, heel, bands, bw, cover)
        if r["ok"]:
            return r, r
        if bw + 50 > 1000 + 1e-9:
            return None, r
        bw += 50


def vties(s: dict, w_down: float, asv_min: float) -> dict:
    _, sp, _ = panel(s)
    req = max(w_down * sp / 1000 * 1e3 / (0.87 * float(s["fy"])), asv_min)
    for dia in LINKS:
        sv, area = tie_bars(req, dia, 300.0)
        x = dict(req=req, dia=dia, s=sv, s_max=300.0, area=area, ok=sv >= 100 and area >= req - 1e-6)
        if x["ok"]:
            return x
    return x


def l_anchor(s: dict, dia: int, ld: float, as_flex: float, area: float, db: float, run: float, cover: float) -> dict:
    """A bar down into the base, the bend and a leg along the bottom: the leg at least 12 phi, in 50 mm steps, within the run."""
    r = (2 if s["fy"] <= 250 else 4) * dia
    need = ld * min(as_flex / area, 1.0)
    down = db - cover - (r + dia) + 8 * dia
    leg_max = run - 2 * cover - (r + dia)
    leg = min(cw.ceil_to(max(need - down, 12 * dia), 50), cw.floor_to(leg_max, 5))
    return dict(need=need, down=down, leg=leg, leg_max=leg_max, raw=max(need - down, 12 * dia), ok=need <= down + leg + 1e-9)


# ------------------------------------------------------------------------------------------------------------ the wall by hand

def complete(s: dict, db: float, df: float, stem: dict, toe: float, heel: float, cover: float, rib_given: tuple[float, int] | None = None,
             across: tuple[int, int] | None = None, along_dias: tuple[int, int] | None = None) -> dict:
    """The wall with this stem, toe and heel: the counterfort, the statics with its weight, the bars across the base, the heel, the
    ties, the development of the bars and the key; the engine's choices given where they are compared."""
    h = s["retained_height_mm"] + df - db
    tb = stem["t"]
    _, _, a = panel(s)
    if rib_given is None:
        rib_ok, rb = select_rib(s, h, tb, heel, stem["bands"], cover)
    else:
        rb = rib(s, h, tb, heel, stem["bands"], rib_given[0], rib_given[1], cover)
        rib_ok = rb if rb["ok"] else None
    sb = dict(s, _bw=rb["bw"])
    key = cw.key_depth(sb, df, db, tb, toe, heel)[0] if s["sliding_resistance"] == "key" else 0.0
    st = cw.statics(sb, df, db, tb, toe, heel, key)
    act = cw.base_actions(sb, st, db, tb, toe, heel)
    act0 = dict(act, heel_hog=0.0, heel_sag=0.0, heel_v=0.0)
    base = [s["base_bar_dia_mm"]] if s["base_bar_dia_mm"] else list(cw.DIAS)

    def lay(name: str, given: int | None) -> tuple[dict | None, dict]:
        trials = [cw.layer(sb, st, act0, db, toe, heel, cover, name, dia) for dia in ([given] if given else base)]
        ok = next((x for x in trials if x["ok"]), None)
        return ok, ok or next((x for x in trials if x["flex"] and x.get("fit")), trials[0])
    top_ok, top = lay("top", across[0] if across else None)
    bot_ok, bot = lay("bottom", across[1] if across else None)
    hs = heel_slab(sb, st, db, tb, toe, heel, cover, top["dia"], bot["dia"], along_dias)
    v = stem["vertical"]
    an_s = l_anchor(s, v["dia"], v["ld"], v.get("as_flex", math.inf), v.get("area", 1.0), db, toe + tb, cover)
    an_r = l_anchor(s, rb["dia"], rb["ld"], rb["as_flex"], rb["as_prov"], db, st["B"], cover)
    room = a - rb["bw"] / 2 - cover
    fck, fy = float(s["fck"]), float(s["fy"])
    need_s = max(cw.ld(b["dia"], fck, fy) * (min(b["as_sup"] / b["back_area"], 1.0) if b["flex"] else 1.0) for b in stem["bands"])
    need_h = max(f["ld"] * (min(f["as_flex"] / f["area"], 1.0) if f["flex"] else 1.0) for f in (hs["top"], hs["bottom"]))
    vt = vties(s, hs["w_down"], rb["asv_min"])
    hk = cw.select_key(sb, df, db, key, tb, top["dia"], cover) if key > 0 else None
    passes = (stem["ok"] and top_ok is not None and bot_ok is not None and hs["ok"] and rib_ok is not None and vt["ok"] and an_s["ok"]
              and an_r["ok"] and need_s <= room + 1e-9 and need_h <= room + 1e-9 and (key == 0 or hk is not None) and cw.stable(sb, st))
    return dict(rib=rb, rib_ok=rib_ok, sb=sb, key=key, st=st, act=act, top=top, bottom=bot, top_ok=top_ok, bot_ok=bot_ok, heel=hs, an_s=an_s,
                an_r=an_r, ends=dict(stem=(need_s, room), heel=(need_h, room)), vt=vt, hk=hk, passes=passes)


def size_base(s: dict, df: float, db: float, tb: float) -> tuple[float, float] | None:
    """The least width and the toe of the least pressure, the counterforts at the thickness entered."""
    return cw.size_base(dict(s, _bw=s["counterfort_thickness_mm"]), df, db, tb)


def sized_wall(s: dict, db: float, df: float, t: dict, cover: float) -> tuple[tuple[float, float] | None, dict | None, float]:
    """(toe and heel, the wall, the counterforts' thickness the base was sized with): sized with the thickness entered, then, while the
    wall is not stable with the counterforts it needs, sized again with theirs until their thickness repeats (interpretation 239)."""
    bw, tried = float(s["counterfort_thickness_mm"]), set()
    while True:
        sized = cw.size_base(dict(s, _bw=bw), df, db, t["t"])
        if sized is None:
            return None, None, bw
        w = complete(s, db, df, t, *sized, cover)
        tried.add(bw)
        if w["rib_ok"] is None or cw.stable(s, w["st"]) or w["rib"]["bw"] in tried:
            return sized, w, bw
        bw = w["rib"]["bw"]


def passes_at(s: dict, db: float) -> bool:
    cover = cw.cover_of(s)
    df = cw.founding(s, db)
    if df < db:
        return False
    t = select_stem(s, s["retained_height_mm"] + df - db, cover)
    if t is None:
        return False
    if s["toe_mm"] is not None:
        return complete(s, db, df, t, s["toe_mm"], s["heel_mm"], cover)["passes"]
    sized, w, _ = sized_wall(s, db, df, t, cover)
    return sized is not None and w is not None and w["passes"]


def walk(s: dict, db0: float, B0: float) -> list[tuple[float, float, float, float]]:
    """The engine's walk (interpretation 205) with the counterforts, written apart: each (D_b, B, toe, t)."""
    cover, out = cw.cover_of(s), []
    B, widest, db = B0, min(15000, B0 * 1.25), db0 - 50
    se = dict(s, _bw=s["counterfort_thickness_mm"])
    while db >= 300:
        df = cw.founding(s, db)
        t = select_stem(s, s["retained_height_mm"] + df - db, cover) if df >= db else None
        if t is None:
            break
        tb, a_t, hit = t["t"], cw.trial_key(s), None
        while B <= widest + 1e-9:
            ranked = sorted((round(cw.rank(st), 9), tq) for tq in (300 + 50 * i for i in range(int((B - tb - 600) / 50 + 1e-9) + 1))
                            if (st := cw.stable_at(se, df, db, tb, tq, B - tb - tq, a_t)) is not None)
            hit = next((tq for _, tq in ranked if complete(s, db, df, t, tq, B - tb - tq, cover)["passes"]), None)
            if hit is not None:
                break
            B += 50
        if hit is None:
            break
        out.append((db, B, hit, tb))
        db -= 50
    return out


def entered_cost(s: dict, db: float, toe: float, heel: float) -> tuple[float, float, float]:
    q = design_retaining_wall(RetainingWallInput(**(s | {"base_thickness_mm": db, "toe_mm": toe, "heel_mm": heel})))["quantities"]
    return q["steel_kg"], q["concrete_m3"], q["concrete_m3"] + s["steel_cost_ratio"] * q["steel_kg"] / 1000


# ------------------------------------------------------------------------------------------------------------ comparison

def compare(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    d = res["data"]
    bad: list[str] = []
    n = 0
    fck, fy = float(s["fck"]), float(s["fy"])

    def same(what: str, ev: float, hv: float, tol: float = 1e-4) -> None:
        nonlocal n
        n += 1
        if ev is None or not (abs(ev - hv) <= tol * max(abs(hv), 1e-9) + 1e-6):
            bad.append(f"{name}: {what} engine {ev} hand {hv:.6g}")

    def step(what: str, ev: float, raw: float, stp: float = 50, slack: float = 3.0) -> None:
        nonlocal n
        n += 1
        if ev != cw.ceil_to(raw, stp) and not any(ev == cw.ceil_to(raw + e, stp) for e in (-slack, slack)):
            bad.append(f"{name}: {what} engine {ev} hand {cw.ceil_to(raw, stp)} (from {raw:.2f})")

    def eq(what: str, ev: object, hv: object) -> None:
        nonlocal n
        n += 1
        if ev != hv:
            bad.append(f"{name}: {what} engine {ev} hand {hv}")

    if d.get("wall") != "counterfort":
        return 1, [f"{name}: not a counterfort wall"]
    cover = cw.cover_of(s)
    db, tb, toe, heel, B, df = d["db"], d["tb"], d["toe"], d["heel"], d["B"], d["df"]
    h = s["retained_height_mm"] + df - db
    same("cover", d["cover"], cover)
    same("K_a", d["ka"], cw.ka_coulomb(s["phi_deg"], s["backfill_slope_deg"]))
    same("D_f,min", d["df_min"], cw.df_min(s))
    same("D_f", df, cw.founding(s, db))
    same("h", d["h"], h)
    eq("the stem uniform", d["tt"], tb)
    pn, sp, a = panel(s)
    eq("counterforts in the panel", d["panel"]["n"], pn)
    same("their spacing", d["panel"]["s"], sp)
    same("the panel's ends", d["panel"]["a"], a)

    # the stem at the engine's thickness and bars
    es = d["stem"]
    if len(es["bands"]) != 3:
        return n + 1, bad + [f"{name}: {len(es['bands'])} bands of the stem, hand 3"]
    stem = stem_at(s, h, tb, cover, [[b["dia"]] for b in es["bands"]])
    for i, (eb, hb) in enumerate(zip(es["bands"], stem["bands"], strict=False), start=1):
        for k in ("z1", "z2", "p_max", "m_sup", "m_span", "v", "d", "mu_lim", "as_min", "k"):
            same(f"band {i} {k}", eb[k], hb[k], 1e-5)
        eq(f"band {i}: the case that governs", eb["case"], hb["case"])
        if hb["flex"]:
            same(f"band {i} A_s,s", eb["as_sup"], hb["as_sup"], cw.AS_TOL)
            same(f"band {i} A_s,m", eb["as_span"], hb["as_span"], cw.AS_TOL)
            same(f"band {i} A_s,s by the stress block", eb["as_sup"], cw.steel_block(hb["m_sup"], 1000, hb["d"], fck, fy), 6e-3)
            for k in ("back", "front", "back_area", "front_area", "tau"):
                same(f"band {i} {k}", eb[k], hb[k])
            same(f"band {i} tau_c", eb["tc"], hb["tc"], 1e-3)
    ev, hv = es["vertical"], stem["vertical"]
    eq("vertical bar", ev["dia"], hv["dia"])
    for k in ("av", "d", "mu", "vu", "mu_lim", "as_min", "ld"):
        same(f"vertical {k}", ev[k], hv[k], 1e-5)
    if hv["flex"]:
        same("vertical A_s", ev["as_flex"], hv["as_flex"], cw.AS_TOL)
        for k in ("s", "area", "tau"):
            same(f"vertical {k}", ev[k], hv[k])
        same("vertical tau_c", ev["tc"], hv["tc"], 1e-3)
    for k in ("dia", "s", "req"):
        same(f"front {k}", es["front"][k], stem["front"][k])

    # the wall with the engine's counterfort and bars
    ec = d["counterfort"]
    w = complete(s, db, df, stem, toe, heel, cover, rib_given=(ec["bw"], ec["link"]), across=(d["top"]["dia"], d["bottom"]["dia"]),
                 along_dias=(d["heel_slab"]["top"]["dia"], d["heel_slab"]["bottom"]["dia"]))
    st, rb, hs = w["st"], w["rib"], w["heel"]
    ek = d["key"]
    a_key = ek["a"] if ek is not None else 0.0
    if s["sliding_resistance"] == "key":
        n += 1
        want, raw = cw.key_depth(w["sb"], df, db, tb, toe, heel)
        near = {min(max(cw.ceil_to(raw + e, 50), 150.0), 600.0) if raw > 0 else 0.0 for e in (-3.0, 0.0, 3.0)}
        if s["key_depth_mm"] is None and a_key not in near:
            bad.append(f"{name}: key depth engine {a_key} hand {want} (from {raw:.2f})")
        if abs(a_key - w["key"]) > 1e-6:
            st = cw.statics(w["sb"], df, db, tb, toe, heel, a_key)
    elif ek is not None:
        bad.append(f"{name}: a key without the key's option")
    for k in ("H", "B", "hv", "p_s", "p_q", "ph", "mo_d", "mo_q", "mr_d", "w_d", "overturning", "restoring", "resistance", "fs", "pp"):
        same(k, d[k], st[k])
    weights = {ld_["key"]: ld_["w"] for ld_ in d["loads"]}
    same("the counterforts' weight", weights.get("counterfort", 0.0), st["w_cf"])
    same("concrete's weight", sum(weights.get(k, 0.0) for k in ("stem", "stem_taper", "base")), st["w_c"])
    if s["water"] == "water_table":
        for k in ("pw", "mo_w", "u", "mo_u", "h_heel", "h_toe"):
            same(f"water {k}", d["water"][k], st[k])
    for i, (ecs, hc) in enumerate(zip(d["cases"], st["cases"], strict=True)):
        for k in ("v", "m", "q_toe", "q_heel", "q_max"):
            same(f"case {i} {k}", ecs[k], hc[k])
    if s["earthquake"] == "seismic":  # the earthquake's cases with the counterforts' weight and inertia (interpretation 239)
        eqd = d["quake"]
        if len(eqd["cases"]) != len(st["quakes"]):
            bad.append(f"{name}: {len(eqd['cases'])} earthquake cases, hand {len(st['quakes'])}")
        same("the inertia", sum(x["f"] for x in eqd["inertia"]), st["quakes"][0]["pe"])
        same("the counterforts' inertia", next((x["f"] for x in eqd["inertia"] if x["key"] == "counterfort"), 0.0), st["quakes"][0]["fe_cf"])
        same("its height", next((x["y"] for x in eqd["inertia"] if x["key"] == "counterfort"), 0.0), st["quakes"][0]["y_cf"])
        for g_, (ec_, hq) in enumerate(zip(eqd["cases"], st["quakes"], strict=False)):
            for k in ("ca", "dp_s", "dp_q", "pe", "mo_e", "ph", "mr_d", "w_d", "pp", "overturning", "restoring", "resistance", "fs"):
                same(f"earthquake {g_} {k}", ec_[k], hq[k])
            for i, (ep, hp) in enumerate(zip(ec_["pressure"], hq["cases"], strict=True)):
                for k in ("v", "m", "q_toe", "q_heel", "q_max", "e"):
                    same(f"earthquake {g_} case {i} {k}", ep[k], hp[k])
        incs = increments(s, h)
        for g_, (ei, hi) in enumerate(zip(eqd["stem"], incs, strict=False)):
            same(f"the stem's increments, case {g_}", ei[0], hi[0])
            same(f"the stem's surcharge increment, case {g_}", ei[1], hi[1])
    elif d["quake"] is not None:
        bad.append(f"{name}: an earthquake without the earthquake's option")
    # the heel
    eh = d["heel_slab"]
    for ld_ in eh["loads"]:
        hand = w_at(w["sb"], st, db, tb, toe, heel, ld_["x"])
        n += 1
        if min(abs(ld_["w"] - x) for x in hand) > 1e-4 * max(1.0, abs(ld_["w"])):
            bad.append(f"{name}: heel load at {ld_['x']} engine {ld_['w']} hand {hand}")
    for k in ("w_down", "w_up", "m_top", "m_bottom", "v", "k", "tau"):
        same(f"heel {k}", eh[k], hs[k], 1e-5)
    same("heel tau_c", eh["tc"], hs["tc"], 1e-3)
    for face in ("top", "bottom"):
        e, x = eh[face], hs[face]
        for k in ("dia", "d", "m", "mu_lim", "as_min", "ld"):
            same(f"heel {face} {k}", e[k], x[k], 1e-5)
        if x["flex"]:
            same(f"heel {face} A_s", e["as_flex"], x["as_flex"], cw.AS_TOL)
            same(f"heel {face} spacing", e["s"], x["s"])
            same(f"heel {face} area", e["area"], x["area"])
    # the toe and the bars across
    for i, mt in enumerate(d["toe_actions"]["m"]):
        same(f"toe moment {i}", mt, w["act"]["toe_m"][i], 1e-5)
    for face, lay in (("top", w["top"]), ("bottom", w["bottom"])):
        e = d[face]
        for k in ("d", "m", "mu_lim", "as_min", "ld"):
            same(f"{face} {k}", e[k], lay[k], 1e-5)
        if lay["flex"]:
            same(f"{face} A_s", e["as_flex"], lay["as_flex"], cw.AS_TOL)
            for k in ("s", "area"):
                same(f"{face} {k}", e[k], lay[k])
            same(f"{face} tau", e["tau"], lay["tau"], 1e-4)
            same(f"{face} tau_c", e["tc"], lay["tc"], 1e-3)
            same(f"{face} development", e["need"], lay["need"], cw.AS_TOL)
            same(f"{face} room", e["room"], lay["room"])
    same("toe shear", d["toe_actions"]["v"], w["bottom"].get("v", 0.0), 1e-4)
    # the counterfort and its ties
    for k in ("mu", "vu", "theta", "D", "d", "bf", "mu_lim", "as_min", "as_max", "ld", "clear", "m_e", "v_e"):
        same(f"counterfort {k}", ec[k], rb[k], 1e-5)
    eq("counterfort bars", (ec["count"], ec["dia"]), (rb["count"], rb["dia"]))
    if rb["flex"]:
        same("counterfort A_s", ec["as_flex"], rb["as_flex"], cw.AS_TOL)
        for k in ("vu_net", "tau", "asv_need", "asv_min"):
            same(f"counterfort {k}", ec[k], rb[k], 1e-4)
        same("counterfort tau_c", ec["tc"], rb["tc"], 1e-3)
    eq("tie bands", len(ec["ties"]), len(rb["ties"]))
    for i, (et, ht) in enumerate(zip(ec["ties"], rb["ties"], strict=False), start=1):
        for k in ("req", "s", "s_max", "area"):
            same(f"ties band {i} {k}", et[k], ht[k], 1e-4)
        eq(f"ties band {i} size", et["dia"], ht["dia"])
    vt = w["vt"]
    for k in ("req", "s", "area"):
        same(f"vertical ties {k}", ec["vties"][k], vt[k], 1e-4)
    eq("vertical ties size", ec["vties"]["dia"], vt["dia"])
    # development
    for key_, an in (("anchorage_stem", w["an_s"]), ("anchorage_counterfort", w["an_r"])):
        e = d[key_]
        same(f"{key_} need", e["need"], an["need"], cw.AS_TOL)
        same(f"{key_} down", e["down"], an["down"])
        same(f"{key_} room for the leg", e["leg_max"], an["leg_max"])
        if an["leg"] < an["leg_max"] - 5:
            step(f"{key_} leg", e["leg"], an["raw"])
    for k in ("stem", "heel"):
        same(f"end {k}: development", d["ends"][k][0], w["ends"][k][0], cw.AS_TOL)
        same(f"end {k}: room", d["ends"][k][1], w["ends"][k][1])
    hk = None
    if ek is not None:
        hk = cw.key_trial(w["sb"], df, db, a_key, ek["w"], ek["dia"], d["top"]["dia"], cover)
        for k in ("d", "mu", "vu", "mu_lim", "k", "ld", "as_min", "room"):
            same(f"key {k}", ek[k], hk[k], 1e-5)
        if hk["flex"]:
            same("key A_s", ek["as_flex"], hk["as_flex"], cw.AS_TOL)
            same("key spacing", ek["s"], hk["s"])

    # every check's verdict
    c0, c1 = st["cases"]
    top, bot = w["top"], w["bottom"]
    bands = stem["bands"]
    verdict = {
        "grade": fck >= cw._GRADE[s["exposure"]], "cover": cover >= max(50.0, cw._COVER[s["exposure"]]), "founding": df >= cw.df_min(s) - 1e-9,
        "overturning": st["overturning"] <= st["restoring"], "sliding": st["fs"] >= 1.4, "middle_third": c0["full"] and c1["full"],
        "bearing": max(c0["q_max"], c1["q_max"]) <= s["sbc_kn_m2"],
        "spacing_stem": all(b["flex"] for b in bands), "bar_size_stem": max(max(b["dia"] for b in bands), hv["dia"]) <= tb / 8,
        "mulim_vertical": hv["flex"], "as_vertical": hv["flex"], "spacing_vertical": hv["flex"], "shear_vertical": hv["flex"] and hv["tau"] <= hv["tc"],
        "mulim_heel_top": hs["top"]["flex"], "as_heel_top": hs["top"]["flex"], "mulim_heel_bottom": hs["bottom"]["flex"],
        "as_heel_bottom": hs["bottom"]["flex"], "spacing_heel": hs["top"]["flex"] and hs["bottom"]["flex"],
        "shear_heel": hs["top"]["flex"] and hs["bottom"]["flex"] and hs["tau"] <= hs["tc"],
        "mulim_toe": bot["flex"], "as_bottom": bot["flex"], "mulim_top": top["flex"], "as_top": top["flex"], "spacing_base": True,
        "bar_size_base": max(top["dia"], bot["dia"], hs["top"]["dia"], hs["bottom"]["dia"]) <= db / 8,
        "shear_toe": bot["flex"] and bot["tau"] <= bot["tc"],
        "mulim_counterfort": rb["flex"], "as_counterfort": rb["flex"], "as_max_counterfort": rb["as_prov"] <= rb["as_max"],
        "fit_counterfort": rb["clear"] >= rb["clear_min"] - 1e-9, "shear_max_counterfort": rb["flex"] and rb["tau"] <= rb["tc_max"],
        "ties_horizontal": all(x["area"] >= x["req"] - 1e-6 for x in rb["ties"]), "ties_spacing": min(x["s"] for x in rb["ties"]) >= 100,
        "ties_vertical": vt["area"] >= vt["req"] - 1e-6,
        "anchorage_stem": w["an_s"]["ok"], "anchorage_heel": top["flex"] and top["need"] <= top["room"] + 1e-9,
        "anchorage_toe": bot["flex"] and bot["need"] <= bot["room"] + 1e-9, "anchorage_counterfort": w["an_r"]["ok"],
        "anchorage_end_stem": w["ends"]["stem"][0] <= w["ends"]["stem"][1] + 1e-9, "anchorage_end_heel": w["ends"]["heel"][0] <= w["ends"]["heel"][1] + 1e-9,
    }
    for i, b in enumerate(bands, start=1):
        verdict |= {f"mulim_band{i}": b["flex"], f"as_back{i}": b["flex"], f"as_front{i}": b["flex"], f"shear_band{i}": b["flex"] and b["tau"] <= b["tc"]}
    if st["quakes"]:
        qs = st["quakes"]
        eqc = [c for x in qs for c in x["cases"]]
        verdict |= {"overturning_eq": all(x["overturning"] <= x["restoring"] for x in qs), "sliding_eq": min(x["fs"] for x in qs) >= 1.4 - 1e-9,
                    "middle_third_eq": all(c["full"] for c in eqc), "bearing_eq": max(c["q_max"] for c in eqc) <= qs[0]["allow"] + 1e-9}
    if hk is not None:
        verdict |= {"mulim_key": hk["flex"], "as_key": hk["flex"], "spacing_key": True, "bar_size_key": hk["dia"] <= hk["w"] / 8,
                    "shear_key": hk["flex"] and hk["tau"] <= hk["tc"], "anchorage_key": hk["flex"] and hk["need"] <= hk["room"] + 1e-9,
                    "mesh_key": True}
    for item in (i for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check"):
        n += 1
        if item["id"] not in verdict:
            bad.append(f"{name}: check {item['id']} not in the hand check")
        elif item["ok"] != verdict[item["id"]]:
            bad.append(f"{name}: check {item['id']} engine {item['ok']} hand {verdict[item['id']]}")

    # the search, unless the dimensions were entered
    entered = any(s[k] is not None for k in ("stem_base_mm", "base_thickness_mm", "toe_mm"))
    if not entered:
        fails = [k for k, v in verdict.items() if not v and k not in ("grade", "cover", "founding")]
        if fails:
            bad.append(f"{name}: the engine's wall fails by hand: {fails}")
        wd, qt = d["widened"], res["quantities"]
        cost = qt["concrete_m3"] + s["steel_cost_ratio"] * qt["steel_kg"] / 1000
        db0 = db if wd is None else wd["db0"]
        n += 1
        if db0 - 50 >= 300 and passes_at(s, db0 - 50):
            bad.append(f"{name}: a base {db0 - 50:.0f} thick passes by hand at its least width")
        if wd is not None:
            n += 1
            df0 = cw.founding(s, db0)
            t0 = select_stem(s, s["retained_height_mm"] + df0 - db0, cover)
            sized0 = sized_wall(s, db0, df0, t0, cover)[0] if t0 is not None else None
            if sized0 is None or not passes_at(s, db0) or (sized0[0], sum(sized0) + t0["t"]) != (wd["toe0"], wd["B0"]):
                bad.append(f"{name}: the least thickness's base {wd['B0']} x {db0} toe {wd['toe0']}, hand {sized0}")
            else:
                s0, c0_, k0 = entered_cost(s, db0, wd["toe0"], wd["B0"] - t0["t"] - wd["toe0"])
                same("steel of the least thickness", wd["steel0"], s0)
                same("concrete of the least thickness", wd["concrete0"], c0_)
                same("steel of the widened", wd["steel"], qt["steel_kg"])
                same("concrete of the widened", wd["concrete"], qt["concrete_m3"])
                if not cost < k0 - 1e-9:
                    bad.append(f"{name}: the widened base costs {cost:.3f}, the least thickness's {k0:.3f}")
        on = False
        for wdb, wB, wt, _ in walk(s, db0, B if wd is None else wd["B0"]):
            n += 1
            if wd is not None and abs(wdb - db) < 1e-6:
                on = abs(wB - B) < 1e-6 and abs(wt - toe) < 1e-6
                if not on:
                    bad.append(f"{name}: the walk at {db:.0f}: engine {B:.0f} toe {toe:.0f}, hand {wB:.0f} toe {wt:.0f}")
                continue
            kw = entered_cost(s, wdb, wt, wB - tb - wt)[2]
            if kw < cost - 1e-9:
                bad.append(f"{name}: a base {wB:.0f} x {wdb:.0f} with a toe of {wt:.0f} costs {kw:.3f}, less than {cost:.3f}")
        if wd is not None and not on:
            bad.append(f"{name}: the walk does not reach the engine's base {B:.0f} x {db:.0f}")
        dias = stem_dias(s)
        hand_stem = select_stem(s, h, cover)
        if hand_stem is None or hand_stem["t"] != tb:
            bad.append(f"{name}: the stem engine {tb} hand {None if hand_stem is None else hand_stem['t']}")
        else:
            for i, (eb, hb) in enumerate(zip(es["bands"], hand_stem["bands"], strict=True), start=1):
                eq(f"band {i}: the smallest bar that passes", eb["dia"], hb["dia"])
        for i in range(3):
            for dia in (x for x in dias if x < es["bands"][i]["dia"]):
                n += 1
                if band(s, h, sp, a, i, tb, dia, cover)["ok"]:
                    bad.append(f"{name}: T{dia} in band {i + 1} passes by hand")
        for dv in (x for x in cw.DIAS if x < ev["dia"]):
            n += 1
            if vertical(s, h, sp, tb, es["bands"][-1]["dia"], dv, cover)["ok"]:
                bad.append(f"{name}: T{dv} as the vertical bars passes by hand")
        hb_ok, _ = select_rib(s, h, tb, heel, stem["bands"], cover)
        if hb_ok is None or (hb_ok["bw"], hb_ok["link"], hb_ok["dia"], hb_ok["count"]) != (ec["bw"], ec["link"], ec["dia"], ec["count"]):
            bad.append(f"{name}: the counterfort engine {ec['bw']} T{ec['link']} {ec['count']}-T{ec['dia']}, hand "
                       f"{None if hb_ok is None else (hb_ok['bw'], hb_ok['link'], hb_ok['count'], hb_ok['dia'])}")
        if ec["bw"] - 50 >= s["counterfort_thickness_mm"]:
            for link in LINKS:
                n += 1
                if rib(s, h, tb, heel, stem["bands"], ec["bw"] - 50, link, cover)["ok"]:
                    bad.append(f"{name}: a counterfort {ec['bw'] - 50:.0f} thick passes by hand")
        # the base as the engine sized it: with the counterforts' thickness it was sized with (interpretation 239)
        B_, se = B, dict(s, _bw=sized_wall(s, db, df, stem, cover)[2] if wd is None else s["counterfort_thickness_mm"])
        a_t = cw.trial_key(s)
        if wd is None and B_ - 50 >= tb + 600:
            for tq in range(300, int(B_ - 50 - tb - 300) + 1, 50):
                n += 1
                if cw.stable_at(se, df, db, tb, tq, B_ - 50 - tb - tq, a_t) is not None:
                    bad.append(f"{name}: a base {B_ - 50:.0f} wide with a toe of {tq} passes by hand")
        q_here = cw.rank(cw.statics(se, df, db, tb, toe, heel, a_t))
        for tq in range(300, int(B_ - tb - 300) + 1, 50) if wd is None else ():
            sq = cw.stable_at(se, df, db, tb, tq, B_ - tb - tq, a_t)
            n += 1
            if sq is not None and cw.rank(sq) < q_here - 1e-6:
                bad.append(f"{name}: a toe of {tq} gives a smaller pressure by hand")
        base = [s["base_bar_dia_mm"]] if s["base_bar_dia_mm"] else list(cw.DIAS)
        act0 = dict(w["act"], heel_hog=0.0, heel_sag=0.0, heel_v=0.0)
        for face in ("top", "bottom"):
            for dia in (x for x in base if x < d[face]["dia"]):
                n += 1
                if cw.layer(w["sb"], st, act0, db, toe, heel, cover, face, dia)["ok"]:
                    bad.append(f"{name}: T{dia} as the {face} bars across passes by hand")
            m_ = hs["m_top"] if face == "top" else hs["m_bottom"]
            across = top["dia"] if face == "top" else bot["dia"]
            for dia in (x for x in base if x < eh[face]["dia"]):
                n += 1
                if along(s, db, m_, across, dia, cover)["ok"]:
                    bad.append(f"{name}: T{dia} along the heel's {face} passes by hand")
    return n, bad


def take_off(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    """The schedule's counts and cutting lengths, the steel, the concrete, the formwork and the earthwork, by hand."""
    d, q = res["data"], res["quantities"]
    c, Lw, db, t, B, df, heel = d["cover"], s["length_mm"], d["db"], d["tb"], d["B"], d["df"], d["heel"]
    h = d["h"]
    fck, fy = float(s["fck"]), float(s["fy"])
    rb = 2 if fy <= 250 else 4
    ncf = d["panel"]["n"]
    es, cf = d["stem"], d["counterfort"]

    def count(length: float, dia: float, sp: float) -> int:
        return int((length - 2 * c - dia) // sp + 1e-9) + 1

    def rows(z1: float, z2: float, sp: float) -> int:
        return max(1, math.ceil((z2 - z1) / sp - 1e-9))

    def c5(x: float) -> float:
        return cw.ceil_to(x, 5)

    want: list[tuple[int, int, float]] = []
    for face in ("back", "front"):
        for b in es["bands"]:
            want.append((b["dia"], rows(b["z1"], b["z2"], b[face]), c5(Lw - 2 * c)))
    v = es["vertical"]
    want.append((v["dia"], count(Lw, v["dia"], v["s"]), c5(db + h - 2 * c + d["anchorage_stem"]["leg"] + (rb + 1) * v["dia"] - 2 * v["dia"])))
    fr = es["front"]
    want.append((fr["dia"], count(Lw, fr["dia"], fr["s"]), c5(db - 2 * c - d["bottom"]["dia"] + h)))
    for face in ("bottom", "top"):
        dia, sp = d[face]["dia"], d[face]["s"]
        want.append((dia, count(Lw, dia, sp), c5(B - 2 * c + 2 * (db - 2 * c) - 4 * dia)))
    for face in ("top", "bottom"):
        x = d["heel_slab"][face]
        want.append((x["dia"], count(B, x["dia"], x["s"]), c5(Lw - 2 * c)))
    dia = cf["dia"]
    slope = (h - c) * math.hypot(h, heel) / h  # along the back edge for a rise of h - c, by similar triangles
    bend = (1 if heel <= h else 2) * dia + 2 * dia  # the bend at the base's top: theta = 45 degrees where heel = h
    want.append((dia, ncf * cf["count"], c5(slope + db - 2 * c + d["anchorage_counterfort"]["leg"] + (rb + 1) * dia - bend)))
    lk = cf["link"]
    for i, (b, tie) in enumerate(zip(es["bands"], cf["ties"], strict=True)):
        legs = t + heel * (2 * i + 1) / 6 - 2 * c  # at the band's middle, h (2 i + 1) / 6 down, by similar triangles
        want.append((lk, ncf * rows(b["z1"], b["z2"], tie["s"]), c5(2 * legs + cf["bw"] - 2 * c - 4 * lk)))
    vt = cf["vties"]
    height = db - 2 * c + cw.ceil_to(cw.ld(vt["dia"], fck, fy), 50)
    want.append((vt["dia"], ncf * count(heel, vt["dia"], vt["s"]), c5(2 * height + cf["bw"] - 2 * c - 4 * vt["dia"])))
    ky = d["key"]
    kw = ka = 0.0
    if ky is not None:
        kw, ka, kd = ky["w"], ky["a"], ky["dia"]
        want.append((kd, count(Lw, kd, ky["s"]), c5(2 * (ka + db - 2 * c - d["top"]["dia"]) + kw - 2 * c - 4 * kd)))
        al = res["reinforcement"]["key"]["along"]
        want.append((al["dia"], 2 * max(2, int((ka - c) // al["spacing"]) + 1), c5(Lw - 2 * c)))
    bad = []
    items = res["bbs"]["items"]
    if len(items) != len(want):
        return 1, [f"{name}: schedule has {len(items)} items, hand {len(want)}"]
    for it, (dia_, n_, cl) in zip(items, want, strict=True):
        if (it["dia"], it["count"], it["cutting_length_mm"]) != (dia_, n_, cl):
            bad.append(f"{name}: schedule {it['mark']} engine T{it['dia']} {it['count']} x {it['cutting_length_mm']} hand T{dia_} {n_} x {cl}")
    steel = sum(n_ * cl / 1000 * math.pi * dia_ * dia_ / 4 * STEEL_PER_M3 for dia_, n_, cl in want)
    section = t * h + B * db + kw * ka
    ribs = ncf * cf["bw"] * cw.simpson(lambda y: heel * (1 - y / h), 0, h, 2)  # each counterfort's area by Simpson on its length
    g = min(max(df - db, 0.0), h)
    pt, pm, pw, slope = dig(s)
    plan = (B + 2 * pm) * (Lw + 2 * pm)
    exc = (prismoid(B + 2 * pm + 2 * pw, Lw + 2 * pm + 2 * pw, df + pt, slope) + kw * Lw * max(ka - pt, 0.0)) / 1e9
    pcc = (plan * pt - kw * Lw * min(ka, pt)) / 1e9
    below = (B * db + kw * ka + t * (df - db)) * Lw / 1e9 + ncf * cf["bw"] * cw.simpson(lambda y: heel * (1 - y / h), 0, g, 2) / 1e9
    figures = {
        "steel_kg": (steel, 0.05 + 1e-3 * steel),
        "concrete_m3": ((section * Lw + ribs) / 1e9, 0.0006),
        "formwork_m2": (((2 * h + 2 * db) * Lw - ncf * cf["bw"] * h + 2 * section + ncf * (heel * h + cf["bw"] * math.hypot(h, heel))) / 1e6, 0.0006),
        "pcc_m3": (pcc, 0.0006),
        "excavation_m3": (exc, 0.0006),
        "backfill_m3": (exc - pcc - below, 0.0006),
    }
    for k, (val, tol) in figures.items():
        if q.get(k) is None or abs(q[k] - val) > tol:
            bad.append(f"{name}: {k} engine {q.get(k)} hand {val:.4f}")
    return len(want) + len(figures), bad


CF = "app.modules.structural.domain.retaining_wall_counterfort"
RW = "app.modules.structural.domain.retaining_wall"
FAULTS = [
    ("the panel's ends 0.3 s beyond the end counterforts, not s / sqrt 6", f"{CF}.ALPHA", 0.3, "base"),
    ("Table 13's coefficient 0.5 for the shear", f"{CF}.SHEAR_COEFFICIENT", 0.5, "base"),
    ("the stem in two bands", f"{CF}.BANDS", 2, "base"),
    ("the stem's bottom carried as a cantilever over a whole spacing", f"{CF}.CANTILEVER_SPAN", 1.0, "base"),
    ("the counterfort a rectangle, the stem not its flange", "app.engineering.is456.effective_flange_width",
     lambda kind, l0, bw, df, b, isolated: bw, "base"),
    ("the counterfort's shear without the inclined compression's share", f"{CF}.net_shear", lambda vu, mu, d, theta: vu, "base"),
    ("the counterforts' concrete left out of the stability", f"{RW}.counterfort_weight", lambda inp, geo, w_soil, area: 0.0, "base"),
    ("the stem's shear without the slab factor k", "app.engineering.is456_slabs.shear_factor_k", lambda D: 1.0, "base"),
    ("the shear reinforcement at f_y above 415", "app.engineering.is456.shear_fy", lambda fy: fy, "Fe500 M30"),
    ("ties of T10 and up only", f"{CF}.LINK_BARS", (10, 12), "base"),
    ("the counterforts' bars T32 only", f"{CF}.RIB_BARS", (32,), "4 m of earth"),
    ("the earthquake left out of the stem's bands and bottom", f"{CF}.quake_pressure", lambda inp, h, t, z, dp, dq: (0.0, 0.0), "earthquake"),
    ("the counterforts' own inertia left out of their design", f"{CF}.rib_inertia", lambda inp, geo, bw: (0.0, 0.0), "earthquake"),
    ("the heel in the static cases only", f"{CF}.heel_cases", lambda st, B: [(st, i, c) for i, c in enumerate(st.cases(B))], "earthquake"),
    ("the base never sized again with the counterforts' own thickness", f"{RW}.with_ribs", lambda inp, bw: inp,
     "earthquake, strong shaking, 5 m, a key: the base sized again with thicker counterforts"),
    ("no earthquake's increment with cohesion", f"{RW}.quake_raise", lambda inp, ly, sign, wet: (0.0, 1.0), "earthquake, cohesive soil"),
]


def main() -> int:
    bad: list[str] = []
    with mock.patch.object(cw, "statics", cf_statics):
        base = design_retaining_wall(RetainingWallInput(**BASE))
        for key, want in BASE_EXPECTED.items():
            if base["data"].get(key) != want:
                bad.append(f"base: {key} engine {base['data'].get(key)} expected {want}")
        b3 = base["data"]["stem"]["bands"][2]
        if abs(b3["m_sup"] - 38.31) > 0.005 or abs(b3["v"] - 102.65) > 0.005:
            bad.append(f"base: band 3 engine M_s {b3['m_sup']} V {b3['v']}, worked 38.31 and 102.65")
        n_base, b0 = compare("base", BASE, base)
        n_take, bt = take_off("base", BASE, base)
        bad += b0 + bt
        if base["status"] != "ok":
            bad.append("base: engine reports Not OK")
        n_cases = 0
        for name, ov, *expect in CASES:
            must_fail = expect[0] if expect else set()
            s = dict(BASE, **ov)
            res = design_retaining_wall(RetainingWallInput(**s))
            if res["status"] == "stopped":
                bad.append(f"{name}: stopped unexpectedly: {res['stop_message']}")
                continue
            n1, b1 = compare(name, s, res)
            n2, b2 = take_off(name, s, res)
            n_cases += n1 + n2
            bad += b1 + b2
            failed = {i["id"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check" and not i["ok"]}
            if failed != must_fail:
                bad.append(f"{name}: engine fails {sorted(failed)}, expected {sorted(must_fail)}")
        for name, ov, want in STOPS:
            res = design_retaining_wall(RetainingWallInput(**dict(BASE, **ov)))
            if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
                bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
        caught = 0
        for label, target, replacement, case in FAULTS:
            s = dict(BASE, **(next(c[1] for c in CASES if c[0] == case) if case != "base" else {}))
            with mock.patch(target, replacement):
                res = design_retaining_wall(RetainingWallInput(**s))
            _, b = compare(label, s, res) if res["status"] != "stopped" else (0, ["stopped"])
            if b:
                caught += 1
            else:
                bad.append(f"faulty engine not caught: {label}")
    from app.modules.structural.domain import retaining_wall_counterfort as cfw
    assert abs(cfw.ALPHA - 1 / math.sqrt(6)) < 1e-12 and cfw.BANDS == 3  # the patches are undone
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_base + n_take + len(BASE_EXPECTED) + 1} results agree with the independent hand check; {n_cases} values of {len(CASES)} "
          f"alternative-input cases and {len(STOPS)} stop states correct; {caught} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
