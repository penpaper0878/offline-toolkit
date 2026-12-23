#!/usr/bin/env python3
"""Independent hand check of the pile cap on three piles in a triangle (STR-050; interpretation 206).

From the clauses of IS 456:2000 and IS 2911 (Part 1/Sec 2):2010, by a different route where one exists:

  * the piles at 90, 210 and 330 degrees on the circle through them, radius s / sqrt 3 (engine: from the triangle's height);
  * the cap's corners built from each pile outward: the cut's middle t beyond the pile along its radius, its ends t / sqrt 3 either
    side; the cap with every edge moved in by c is the same shape with t - c, and the levelling course with t + m (engine: the
    edges as half-planes, their corners where they meet); the area by the closed form 3 sqrt(3) (r + t)^2 - sqrt(3) t^2 and the
    perimeter 3 s + 4 sqrt(3) t (engine: the shoelace formula, the corners' distances); t for a large column by bisection on the
    column's corners lying within (engine: for each edge in closed form);
  * a point within by the cross products round the corners; a line's chord through the cap by intersecting it with each of the
    six edges (engine: the half-planes' intercepts); the arc round a pile by sampling the circle at 7200 points;
  * the reactions as the plane through the three piles that balances the load and both moments (Cramer's rule);
  * each pile's strut resolved onto its two sides by the sine rule, with signed angles (engine: Cramer's rule);
  * the moment on each section by integrating the shear diagram from the section outward; the bands crossing a section between
    their piles by sampling the line between the piles, and for shear the bands whose middle bar crosses it by sampling that bar;
  * steel by bisection on the stress block; tau_c from Table 19 written out, and by the SP 16 closed form within 3 percent;
  * the bars' runs, the mesh's bars and the room beyond the piles from the chord of the smaller cap; the side-face bars;
  * the depth and bar searched again: the engine's section passes by hand, 50 mm less fails with every bar, a smaller bar fails
    at its depth; under "fewest piles", two piles fail;
  * the take-off: the concrete, formwork, levelling course and earthwork, and the schedule's bars, by hand; the pit with a
    working space and sloping sides from the cap's area widened by d, 3 sqrt(3) (r + t + d)^2 - sqrt(3) (t + d)^2, a quadratic
    in the depth integrated by Simpson's rule on one interval, exact (engine: Simpson's rule over the mitred polygon, EST-011).

Run:  python tests/handcheck/check_pile_cap_triangle.py
"""

from __future__ import annotations

import math
import pathlib
import sys
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import check_pile_cap as rect  # noqa: E402
from earthwork_by_hand import dig, quadratic_pit  # noqa: E402  (earthwork by hand)

from app.modules.structural.domain.pile_cap import PileCapInput, design_pile_cap  # noqa: E402

SQ3 = math.sqrt(3)
BASE = dict(rect.BASE, layout="triangle", p_service_kn=2500)

# By hand for the base: s = 1500, the piles at (-750, -433.0), (750, -433.0) and (0, 866.0); t = 250 + 150 = 400; the cap's long
# sides 2 sqrt(3)(433.0 + 400) - 4 (400) / sqrt(3) = 1962 and the cut 2 (400) / sqrt(3) = 462; area 3 sqrt(3) 833.0^2 - sqrt(3)
# 400^2 = 3.3285 m2; R_u = 1.5 x 2500 / 3 = 1250 kN. At P3 the strut's arm is 866.0 - 500/4 = 741.0, so each side there takes
# 1250 x 741.0 / d / sqrt(3).
BASE_EXPECTED = dict(layout="triangle", n=3, D=900.0, dia=20, cover=75.0)

CASES: list[tuple[str, dict] | tuple[str, dict, set[str]]] = [
    ("fewest piles: three", dict(layout="auto", p_service_kn=2000)),
    ("a moment across only: three", dict(layout="auto", p_service_kn=1200, m_b_service_knm=50)),
    ("moments both ways", dict(p_service_kn=1800, m_l_service_knm=300, m_b_service_knm=200)),
    ("a moment loads P2", dict(p_service_kn=1800, m_l_service_knm=600, safe_load_kn=1300)),
    ("a moment loads P3", dict(p_service_kn=1800, m_b_service_knm=500, safe_load_kn=1300)),
    ("long column", dict(column_width_mm=400, column_depth_mm=800)),
    ("wide column", dict(column_width_mm=900, column_depth_mm=400)),
    ("large piles", dict(pile_dia_mm=600, safe_load_kn=1500)),
    ("a large column: the plan grows", dict(column_width_mm=1500, column_depth_mm=1500, p_service_kn=2000)),
    ("end bearing", dict(pile_action="end_bearing")),
    ("wide spacing", dict(pile_spacing_mm=2000, pile_dia_mm=400, safe_load_kn=900, p_service_kn=2400)),
    ("Fe500 M30", dict(fy=500, fck=30)),
    ("Fe250", dict(fy=250, p_service_kn=1500)),
    ("fixed T25", dict(bar_dia_mm=25)),
    ("small piles, light", dict(p_service_kn=700, pile_dia_mm=300, safe_load_kn=300)),
    ("severe exposure, cover entered", dict(exposure="severe", fck=30, clear_cover_mm=90, embedment_mm=60)),
    ("wide overhang", dict(overhang_mm=400)),
    ("heavy", dict(column_width_mm=600, column_depth_mm=600, p_service_kn=4200, pile_dia_mm=750, safe_load_kn=1600)),
    ("bars below the pile heads", dict(clear_cover_mm=60, embedment_mm=100), {"cover_piles"}),
    ("depth entered, deep: side-face bars", dict(depth_mm=1300)),
    ("depth entered, thin", dict(depth_mm=700)),
    ("too much for three piles", dict(safe_load_kn=800), {"pile_load"}),
]

STOPS: list[tuple[str, dict, str]] = [
    ("a pile in tension", dict(p_service_kn=1500, m_l_service_knm=900, uplift_kn=300), "Three piles in a triangle with a pile in tension"),
    ("depth entered, far too thin", dict(depth_mm=350, p_service_kn=3000), "The depth entered needs compression steel"),
]

DIRS = [30.0 * i for i in range(12)]
LAYER = ("P1-P2", "P2-P3", "P3-P1")
SIDES = ((0, 1), (1, 2), (2, 0))


def spacing(s: dict) -> float:
    return s["pile_spacing_mm"] or math.ceil((3.0 if s["pile_action"] == "friction" else 2.5) * s["pile_dia_mm"] / 50 - 1e-9) * 50


def piles(sp: float) -> list[tuple[float, float]]:
    rc = sp / SQ3
    return [(rc * math.cos(math.radians(a)), rc * math.sin(math.radians(a))) for a in (210.0, 330.0, 90.0)]


def corners(sp: float, t: float) -> list[tuple[float, float]]:
    """Counter-clockwise from the cut at P1: each cut's two ends, t / sqrt(3) either side of its middle, t beyond the pile."""
    rc = sp / SQ3
    out = []
    for a in (210.0, 330.0, 90.0):
        r = math.radians(a)
        cx, cy = (rc + t) * math.cos(r), (rc + t) * math.sin(r)
        px, py = -math.sin(r), math.cos(r)
        out += [(cx - t / SQ3 * px, cy - t / SQ3 * py), (cx + t / SQ3 * px, cy + t / SQ3 * py)]
    return out


def inside(cs: list[tuple[float, float]], x: float, y: float) -> bool:
    for i in range(len(cs)):
        (ax, ay), (bx, by) = cs[i], cs[(i + 1) % len(cs)]
        if (bx - ax) * (y - ay) - (by - ay) * (x - ax) < -1e-7:
            return False
    return True


def strictly_inside(cs: list[tuple[float, float]], x: float, y: float) -> bool:
    return all((cs[(i + 1) % len(cs)][0] - cs[i][0]) * (y - cs[i][1]) - (cs[(i + 1) % len(cs)][1] - cs[i][1]) * (x - cs[i][0]) > 1e-7
               for i in range(len(cs)))


def run(cs: list[tuple[float, float]], q: tuple[float, float], e: tuple[float, float]) -> tuple[float, float] | None:
    """Where the line q + l e meets the edges: the least and greatest l."""
    ls = []
    for i in range(len(cs)):
        (ax, ay), (bx, by) = cs[i], cs[(i + 1) % len(cs)]
        dx, dy = bx - ax, by - ay
        den = e[0] * dy - e[1] * dx
        if abs(den) < 1e-12:
            continue
        lam = ((ax - q[0]) * dy - (ay - q[1]) * dx) / den
        mu = ((ax - q[0]) * e[1] - (ay - q[1]) * e[0]) / den
        if -1e-9 <= mu <= 1 + 1e-9:
            ls.append(lam)
    if len(ls) < 2 or max(ls) - min(ls) < 1e-9:
        return None
    return min(ls), max(ls)


def chord(cs: list[tuple[float, float]], theta: float, at: float) -> float:
    u = (math.cos(math.radians(theta)), math.sin(math.radians(theta)))
    got = run(cs, (at * u[0], at * u[1]), (-u[1], u[0]))
    return 0.0 if got is None else got[1] - got[0]


def offset_t(s: dict, sp: float) -> float:
    t = s["pile_dia_mm"] / 2 + s["overhang_mm"]
    hx, hy = s["column_depth_mm"] / 2 + 100, s["column_width_mm"] / 2 + 100
    if all(inside(corners(sp, t), gx * hx, gy * hy) for gx in (-1, 1) for gy in (-1, 1)):
        return t
    lo, hi = t, t + 5000
    for _ in range(100):
        mid = (lo + hi) / 2
        if all(inside(corners(sp, mid), gx * hx, gy * hy) for gx in (-1, 1) for gy in (-1, 1)):
            hi = mid
        else:
            lo = mid
    return hi


def unit(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    ln = math.dist(a, b)
    return (b[0] - a[0]) / ln, (b[1] - a[1]) / ln


def geometry(s: dict) -> dict:
    sp = spacing(s)
    ps = piles(sp)
    t = offset_t(s, sp)
    cs = corners(sp, t)
    r_in = sp / (2 * SQ3)
    return {"s": sp, "ps": ps, "t": t, "cs": cs, "area": 3 * SQ3 * (r_in + t) ** 2 - SQ3 * t * t, "perimeter": 3 * sp + 4 * SQ3 * t,
            "L": max(x for x, _ in cs) - min(x for x, _ in cs), "B": max(y for _, y in cs) - min(y for _, y in cs)}


def ties_by_sines(ps: list[tuple[float, float]], i: int, h: tuple[float, float]) -> dict[int, float]:
    """F = -H resolved onto the two sides from pile i, by the sine rule with signed angles."""
    out = {}
    ks = [k for k in range(3) if i in SIDES[k]]
    gs = [unit(ps[i], ps[SIDES[k][1] if SIDES[k][0] == i else SIDES[k][0]]) for k in ks]
    f = (-h[0], -h[1])
    mag = math.hypot(*f)
    if mag == 0:
        return {ks[0]: 0.0, ks[1]: 0.0}
    pf, p1, p2 = math.atan2(f[1], f[0]), math.atan2(gs[0][1], gs[0][0]), math.atan2(gs[1][1], gs[1][0])
    out[ks[0]] = mag * math.sin(p2 - pf) / math.sin(p2 - p1)
    out[ks[1]] = mag * math.sin(pf - p1) / math.sin(p2 - p1)
    return out


def between(ps: list[tuple[float, float]], k: int, u: tuple[float, float], at: float) -> bool:
    """Whether the line between band k's piles crosses the section, by sampling it."""
    a, b = ps[SIDES[k][0]], ps[SIDES[k][1]]
    signs = {(a[0] + (b[0] - a[0]) * j / 2000) * u[0] + (a[1] + (b[1] - a[1]) * j / 2000) * u[1] > at for j in range(2001)}
    return len(signs) == 2


def hand_trial(s: dict, D: float, dia: int) -> dict:
    fck, fy = float(s["fck"]), float(s["fy"])
    bc, dc, dp = s["column_width_mm"], s["column_depth_mm"], s["pile_dia_mm"]
    c = rect.cover_of(s)
    g = geometry(s)
    ps, cs, sp, t = g["ps"], g["cs"], g["s"], g["t"]
    ru = [s["load_factor"] * r for r in rect.plane(ps, s["p_service_kn"], s["m_l_service_knm"], s["m_b_service_knm"])]
    a1 = math.pi * dia * dia / 4
    d = D - c - 2.5 * dia
    h: dict = {"D": D, "dia": dia, "d": d, "ok": True, "fail": [], "ru": ru, "g": g}

    def fail(why: str) -> None:
        h["ok"] = False
        h["fail"].append(why)

    w = min(1.5 * dp, t - c - dia / 2)
    h["w"] = w
    # the truss
    hs = []
    for (x, y), r in zip(ps, ru, strict=True):
        ax = math.copysign(max(abs(x) - dc / 4, 0.0), x)
        ay = math.copysign(max(abs(y) - bc / 4, 0.0), y)
        hs.append((r * 1e3 * ax / d, r * 1e3 * ay / d) if r > 0 else (0.0, 0.0))
    nodes = [ties_by_sines(ps, i, hs[i]) for i in range(3)]
    ties = [max(0.0, *(nd[k] for nd in nodes if k in nd)) for k in range(3)]
    h.update(thrusts=hs, nodes=nodes, ties=ties, as_tie=max(ties) / (0.87 * fy))
    # bending on every 30 degrees
    cuts = []
    for th in DIRS:
        u = (math.cos(math.radians(th)), math.sin(math.radians(th)))
        cu = abs(u[0]) * dc / 2 + abs(u[1]) * bc / 2
        m = rect.face_moment(ru, [x * u[0] + y * u[1] for x, y in ps], cu)
        if m <= 1e-9:
            continue
        ch = chord(cs, th, cu)
        o = {"theta": th, "c": cu, "m": m, "chord": ch, "mu_lim": rect.mu_lim(fck, fy, ch, d)}
        o["factor"] = sum(abs(unit(ps[a], ps[b])[0] * u[0] + unit(ps[a], ps[b])[1] * u[1]) for k, (a, b) in enumerate(SIDES) if between(ps, k, u, cu))
        if m > o["mu_lim"]:
            o["as_flex"] = o["need"] = math.inf
            fail(f"compression steel at {th}")
        else:
            o["as_flex"] = rect.steel(m, ch, d, fck, fy)
            o["need"] = o["as_flex"] / o["factor"]
        cuts.append(o)
    h["cuts"] = cuts
    if not h["ok"]:
        return h
    as_req = max([h["as_tie"]] + [o["need"] for o in cuts])
    s_max = min(3 * d, 300.0)
    n = max(math.ceil(as_req / a1 - 1e-9), 2)
    while 2 * w / (n - 1) > s_max:
        n += 1
    sb = math.floor(2 * w / (n - 1) / 10 + 1e-9) * 10
    area = n * a1
    h.update(as_req=as_req, n=n, s=sb, area=area)
    if sb < 100 - 1e-9 or sb - dia < max(dia, s["max_aggregate_mm"] + 5) - 1e-9 or sb > s_max + 1e-9:
        fail("bands' spacing")
    # the mesh: the smallest bar from 12 mm at the least steel that fits
    p_min = 0.0015 if fy <= 250 else 0.0012
    for md in rect.DIAS:
        d_m = D - c - 3 * dia - md / 2
        sm_max = min(3 * d_m, 300.0)
        sm = min(math.floor(math.pi * md * md / 4 / (p_min * D) / 10 + 1e-9) * 10, sm_max)
        ok_m = sm >= 100 - 1e-9 and sm - md >= max(md, s["max_aggregate_mm"] + 5) - 1e-9
        if ok_m:
            break
    h.update(mesh_dia=md, mesh_s=sm, mesh_s_max=sm_max, mesh_min=p_min * D * 1e3)
    if not ok_m:
        fail("mesh's spacing")
    # one-way shear; the bands whose middle bar crosses the section, sampled along it
    inner = corners(sp, t - c)
    mids = []
    for a, b in SIDES:
        e = unit(ps[a], ps[b])
        lo, hi = run(inner, ps[a], e)
        mids.append([(ps[a][0] + (lo + (hi - lo) * j / 4000) * e[0], ps[a][1] + (lo + (hi - lo) * j / 4000) * e[1]) for j in range(4001)])
    shear = []
    tc_max = rect._TC_MAX[int(fck)]
    for th in DIRS:
        u = (math.cos(math.radians(th)), math.sin(math.radians(th)))
        cu = abs(u[0]) * dc / 2 + abs(u[1]) * bc / 2
        at = cu + d
        v = max(0.0, sum(r * rect.k_share(x * u[0] + y * u[1] - at, dp) for (x, y), r in zip(ps, ru, strict=True)))
        vf = max(0.0, sum(r * rect.k_share(x * u[0] + y * u[1] - cu, dp) for (x, y), r in zip(ps, ru, strict=True)))
        ch, chf = chord(cs, th, at), chord(cs, th, cu)
        factor = sum(abs(unit(ps[a], ps[b])[0] * u[0] + unit(ps[a], ps[b])[1] * u[1]) for k, (a, b) in enumerate(SIDES)
                     if len({px * u[0] + py * u[1] > at for px, py in mids[k]}) == 2)
        o = {"theta": th, "at": at, "v": v, "chord": ch, "factor": factor, "tau": v * 1e3 / (ch * d) if ch > 0 else 0.0,
             "v_face": vf, "chord_face": chf, "tau_face": vf * 1e3 / (chf * d) if chf > 0 else 0.0}
        o["tc"] = rect.table19(fck, 100 * area * factor / (ch * d)) if ch > 0 else None
        o["tc_sp16"] = rect.sp16_tau_c(fck, 100 * area * factor / (ch * d)) if ch > 0 else None
        if v > 0 and o["tau"] > o["tc"] + 1e-12:
            fail(f"one-way shear at {th}")
        if o["tau_face"] > tc_max + 1e-12:
            fail(f"shear at the column at {th}")
        shear.append(o)
    h["shear"] = shear
    # punching round the column: the perimeter at d/2, the parts within the cap by sampling
    hx, hy = (dc + d) / 2, (bc + d) / 2
    inside_all = all(strictly_inside(cs, gx * hx, gy * hy) for gx in (-1, 1) for gy in (-1, 1))
    if inside_all:
        b0 = 4 * (hx + hy)
    else:
        b0 = 0.0
        for (x0, y0), (x1, y1) in (((hx, -hy), (hx, hy)), ((hx, hy), (-hx, hy)), ((-hx, hy), (-hx, -hy)), ((-hx, -hy), (hx, -hy))):
            ln = math.hypot(x1 - x0, y1 - y0)
            k = 20000
            b0 += ln * sum(1 for j in range(k) if inside(cs, x0 + (x1 - x0) * (j + 0.5) / k, y0 + (y1 - y0) * (j + 0.5) / k)) / k
    vp = max(0.0, sum(r * rect.k_share(rect.beyond(x, y, hx, hy), dp) for (x, y), r in zip(ps, ru, strict=True)))
    h.update(b0=b0, vp=vp, inside=inside_all)
    if b0:
        tau = vp * 1e3 / (b0 * d)
        if inside_all:
            for m_s, aa1, aa2 in ((s["m_l_service_knm"], dc + d, bc + d), (s["m_b_service_knm"], bc + d, dc + d)):
                if m_s:
                    gamma = 1 - 1 / (1 + (2 / 3) * math.sqrt(aa1 / aa2))
                    jc = d * aa1 ** 3 / 6 + aa1 * d ** 3 / 6 + d * aa2 * aa1 ** 2 / 2
                    tau += gamma * s["load_factor"] * m_s * 1e6 * (aa1 / 2) / jc
        h["tau_p"] = tau
        h["allow_p"] = min(0.5 + min(bc, dc) / max(bc, dc), 1.0) * 0.25 * math.sqrt(fck)
        if tau > h["allow_p"] + 1e-12:
            fail("punching round the column")
    rp = (dp + d) / 2
    taus = []
    for (x, y), r in zip(ps, ru, strict=True):
        inside_n = sum(1 for co, si in rect._TRIG if inside(cs, x + rp * co, y + rp * si))
        taus.append(r * 1e3 / (2 * math.pi * rp * inside_n / rect._N_ARC * d))
    h["pile_tau"] = max(taus)
    if h["pile_tau"] > 0.25 * math.sqrt(fck) + 1e-12:
        fail("punching round a pile")
    # development: each bar of each band, at both ends, from the chord of the cap less the cover
    rb = (2 if fy <= 250 else 4) * dia
    legs = [D - 2 * c - k * dia - (rb + dia) for k in range(3)]
    room = math.inf
    for k, (a, b) in enumerate(SIDES):
        e = unit(ps[a], ps[b])
        nrm = (e[1], -e[0])
        for j in range(n):
            o = (j - (n - 1) / 2) * sb
            got = run(inner, (ps[a][0] + o * nrm[0], ps[a][1] + o * nrm[1]), e)
            if got is not None:
                room = min(room, -got[0] - (rb + dia) + 8 * dia + legs[k], got[1] - sp - (rb + dia) + 8 * dia + legs[k])
    need = rect.ld(dia, fck, fy) * min(as_req / area, 1.0)
    h.update(legs=legs, room=room, need=need, room_col=D - c - 3 * dia - 2 * md, room_pile=D - s["embedment_mm"] - c)
    if need > room + 1e-9:
        fail("development of the bands")
    if rect.ld(s["column_bar_dia_mm"], fck, fy, True) > h["room_col"] + 1e-9:
        fail("column bars")
    if rect.ld(s["pile_bar_dia_mm"], fck, fy) > h["room_pile"] + 1e-9:
        fail("pile bars")
    if D - s["embedment_mm"] < 300 - 1e-9:
        fail("edge")
    # side-face bars: the least width across, from each edge to the far side
    width = min(abs((bx - ax) * (py - ay) - (by - ay) * (px - ax)) / math.dist((ax, ay), (bx, by))
                for i, ((ax, ay), (bx, by)) in enumerate(zip(cs, cs[1:] + cs[:1], strict=True))
                for px, py in [max(cs, key=lambda p, a=(ax, ay), b=(bx, by): abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])))])
    h["width"] = width
    h["side"] = None
    if D > 750:
        low, high = c + 3 * dia + 2 * md, D - c
        need_s = 0.0005 * min(500.0, width) * D
        options = []
        for sd in (10, 12, 16):
            a_s = math.pi * sd * sd / 4
            k = 1
            while k * a_s < need_s - 1e-9 or (high - low) / (k + 1) > 300 + 1e-9:
                k += 1
            options.append((k * a_s, sd, k))
        ar, sd, k = min(options, key=lambda o: (round(o[0], 6), o[1]))
        h["side"] = {"need": need_s, "dia": sd, "per_face": k, "area": ar, "s": (high - low) / (k + 1), "low": low, "high": high}
    return h


def hand_depth(s: dict) -> dict | None:
    dias = [s["bar_dia_mm"]] if s["bar_dia_mm"] else list(rect.DIAS)
    D = math.ceil((s["embedment_mm"] + 300) / 50 - 1e-9) * 50
    while D <= 3000:
        for dia in dias:
            h = hand_trial(s, D, dia)
            if h["ok"]:
                return h
        D += 50
    return None


def carries(s: dict, D: float) -> tuple[bool, list[float], float]:
    g = geometry(s)
    w = s["unit_weight_kn_m3"] * g["area"] * D / 1e9
    rs = rect.plane(g["ps"], s["p_service_kn"] + w, s["m_l_service_knm"], s["m_b_service_knm"])
    return max(rs) <= s["safe_load_kn"] + 1e-9 and min(rs) >= -s["uplift_kn"] - 1e-9, rs, w


def in_tension(s: dict) -> bool:
    return min(rect.plane(piles(spacing(s)), s["p_service_kn"], s["m_l_service_knm"], s["m_b_service_knm"])) < 0


def compare(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    d = res["data"]
    bad: list[str] = []
    n = 0

    def same(what: str, ev: float | None, hv: float | None, tol: float = 1e-4) -> None:
        nonlocal n
        n += 1
        if ev is None or hv is None:
            if ev != hv:
                bad.append(f"{name}: {what} engine {ev} hand {hv}")
            return
        if not (abs(ev - hv) <= tol * max(abs(hv), 1e-9) + 1e-6):
            bad.append(f"{name}: {what} engine {ev} hand {hv:.6g}")

    g = geometry(s)
    for k, v in (("spacing", g["s"]), ("offset", g["t"]), ("area", g["area"]), ("perimeter", g["perimeter"]), ("L", g["L"]), ("B", g["B"])):
        same(k, d[k], v, 1e-6)
    for p, (x, y) in zip(d["piles"], g["ps"], strict=True):
        same("pile x", p["x"], x)
        same("pile y", p["y"], y)
    for hx_, hy_ in g["cs"]:
        n += 1
        if min(math.hypot(ex - hx_, ey - hy_) for ex, ey in res["reinforcement"]["corners"]) > 2e-3:
            bad.append(f"{name}: corner ({hx_:.3f}, {hy_:.3f}) by hand is not among the engine's {res['reinforcement']['corners']}")
    ok, rs, w = carries(s, d["D"])
    same("own weight", d["own_weight"], w)
    for p, r in zip(d["piles"], rs, strict=True):
        same("service reaction", p["r"], r)
    h = hand_trial(s, d["D"], d["dia"])
    for p, r in zip(d["piles"], h["ru"], strict=True):
        same("factored reaction", p["r_u"], r)
    same("cover", d["cover"], rect.cover_of(s))
    same("d", d["d"], h["d"])
    same("w", d["w"], h["w"])
    tr = d["triangle"]
    for i in range(3):
        same("thrust x", tr["thrusts"][i][0], h["thrusts"][i][0] / 1e3)
        same("thrust y", tr["thrusts"][i][1], h["thrusts"][i][1] / 1e3)
        for k, v in h["nodes"][i].items():
            same(f"tie at P{i + 1} on {LAYER[k]}", tr["nodes"][i][LAYER[k]], v / 1e3)
    for k in range(3):
        same(f"tie {LAYER[k]}", tr["ties"][k], h["ties"][k] / 1e3)
    same("as_tie", tr["as_tie"], h["as_tie"])
    if [c["theta"] for c in tr["cuts"]] != [o["theta"] for o in h["cuts"]]:
        bad.append(f"{name}: sections engine {[c['theta'] for c in tr['cuts']]} hand {[o['theta'] for o in h['cuts']]}")
    else:
        for ec, hc in zip(tr["cuts"], h["cuts"], strict=True):
            for k, tol in (("c", 1e-6), ("m", 1e-4), ("chord", 1e-6), ("mu_lim", 1e-4), ("factor", 1e-6), ("as_flex", 3e-3), ("need", 3e-3)):
                same(f"{k} at {ec['theta']:.0f}", ec[k], hc[k], tol)
    if "as_req" not in h:
        return n, bad
    for k, tol in (("as_req", 3e-3), ("n", 0), ("s", 0), ("area", 1e-6)):
        same(k, tr[k], h[k], tol)
    same("mesh dia", tr["mesh"]["dia"], h["mesh_dia"], 0)
    same("mesh spacing", tr["mesh"]["s"], h["mesh_s"], 0)
    same("mesh least steel", tr["mesh"]["min"], h["mesh_min"])
    same("mesh s_max", tr["mesh"]["s_max"], h["mesh_s_max"])
    if len(tr["shear"]) != len(h["shear"]):
        bad.append(f"{name}: shear sections engine {len(tr['shear'])} hand {len(h['shear'])}")
    for es, hs in zip(tr["shear"], h["shear"], strict=False):
        for k, tol in (("v", 1e-4), ("chord", 1e-6), ("factor", 1e-6), ("tau", 1e-4), ("v_face", 1e-4), ("chord_face", 1e-6), ("tau_face", 1e-4)):
            same(f"shear {k} at {es['theta']:.0f}", es[k], hs[k], tol)
        same(f"shear tau_c at {es['theta']:.0f}", es["tc"], hs["tc"], 1e-3)
        if hs["tc_sp16"] is not None and es["tc"] is not None and abs(es["tc"] - hs["tc_sp16"]) > 0.03 * hs["tc_sp16"]:
            bad.append(f"{name}: tau_c at {es['theta']:.0f} engine {es['tc']} against SP 16 {hs['tc_sp16']:.4f}")
    same("punching inside", float(d["punching_inside"]), float(h["inside"]), 0)
    same("punching b0", d["b0"] or 0.0, h["b0"], 1e-3)
    same("punching load", d["vp"], h["vp"])
    if h["b0"]:
        same("punching tau", d["tau_p"], h["tau_p"], 1e-3)
        same("punching allowable", d["tau_p_allow"], h["allow_p"])
    same("pile punching tau", d["pile_punching"]["tau"], h["pile_tau"], 2e-3)
    for k in range(3):
        same(f"leg {k}", tr["legs"][k], h["legs"][k])
    same("room beyond the piles", tr["room"], h["room"], 1e-6)
    same("need beyond the piles", tr["need"], h["need"], 3e-3)
    same("room for the column bars", d["room_col"], h["room_col"])
    same("room for the pile bars", d["room_pile"], h["room_pile"])
    fck, fy = float(s["fck"]), float(s["fy"])
    same("L_d", d["ld"], rect.ld(d["dia"], fck, fy))
    # bearing: the largest rectangle like the column within the cap, by bisection
    lo, hi = 0.0, 20.0
    for _ in range(80):
        k = (lo + hi) / 2
        if all(inside(g["cs"], gx * k * s["column_depth_mm"] / 2, gy * k * s["column_width_mm"] / 2) for gx in (-1, 1) for gy in (-1, 1)):
            lo = k
        else:
            hi = k
    same("bearing", d["bearing_allow"], 0.45 * fck * min(lo, 1 + 4 * d["D"] / max(s["column_width_mm"], s["column_depth_mm"]), 2), 1e-5)
    es, hsd = d["side"], h["side"]
    if (es is None) != (hsd is None):
        bad.append(f"{name}: side-face bars engine {es} hand {hsd}")
    elif hsd is not None:
        for k, tol in (("need", 1e-4), ("dia", 0), ("per_face", 0), ("area", 1e-4), ("s", 1e-4), ("low", 1e-4), ("high", 1e-4)):
            same(f"side {k}", es[k], hsd[k], tol)

    if not s["depth_mm"]:
        if not h["ok"]:
            bad.append(f"{name}: the engine's section fails by hand: {h['fail']}")
        dias = [s["bar_dia_mm"]] if s["bar_dia_mm"] else list(rect.DIAS)
        least = math.ceil((s["embedment_mm"] + 300) / 50 - 1e-9) * 50
        if d["D"] - 50 >= least:
            for dia in dias:
                n += 1
                if hand_trial(s, d["D"] - 50, dia)["ok"]:
                    bad.append(f"{name}: {d['D'] - 50:.0f} deep with T{dia} passes by hand")
        for dia in dias:
            if dia < d["dia"]:
                n += 1
                if hand_trial(s, d["D"], dia)["ok"]:
                    bad.append(f"{name}: T{dia} passes by hand at {d['D']:.0f}")
        if s["layout"] == "auto":
            n += 1
            if not s["m_b_service_knm"]:
                h2 = rect.hand_depth(s, "2x1")
                if h2 is not None and rect.carries(s, "2x1", h2["D"])[0]:
                    bad.append(f"{name}: two piles carry the load by hand at {h2['D']:.0f}")
        if not ok and "pile_load" not in res.get("_must_fail", set()):
            bad.append(f"{name}: the piles do not carry the load by hand")
    return n, bad


def take_off(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    """The concrete, formwork, levelling course and earthwork; the schedule's bands, mesh and side-face bars by hand."""
    q, d = res["quantities"], res["data"]
    g = geometry(s)
    D, c, dia = d["D"], d["cover"], d["dia"]
    r_in = g["s"] / (2 * SQ3)
    t, m, w, slope = dig(s)

    def widened(by: float) -> float:  # the cap's plan widened by ``by``: the same shape with its cut at t + by (a quadratic in by)
        return 3 * SQ3 * (r_in + g["t"] + by) ** 2 - SQ3 * (g["t"] + by) ** 2

    pcc_plan = widened(m)
    want = {"concrete_m3": g["area"] * D / 1e9, "formwork_m2": g["perimeter"] * D / 1e6, "pcc_m3": pcc_plan * t / 1e9}
    Df = s.get("founding_depth_mm")
    if Df is not None and Df >= D:
        want["excavation_m3"] = quadratic_pit(widened, m + w, Df + t, slope) / 1e9
        want["backfill_m3"] = want["excavation_m3"] - want["pcc_m3"] - want["concrete_m3"] - s["column_width_mm"] * s["column_depth_mm"] * (Df - D) / 1e9
    bad = [f"{name}: {k} engine {q.get(k)} hand {v:.4f}" for k, v in want.items() if q.get(k) is None or abs(q[k] - v) > 0.0005 + 1e-9]
    # the schedule
    inner = corners(g["s"], g["t"] - c)
    ps = g["ps"]
    nb, sb = d["triangle"]["n"], d["triangle"]["s"]
    md, sm = d["triangle"]["mesh"]["dia"], d["triangle"]["mesh"]["s"]
    rows: list[tuple[list[float], float | None, int]] = []
    for k, (a, b) in enumerate(SIDES):
        e = unit(ps[a], ps[b])
        nrm = (e[1], -e[0])
        runs = []
        for j in range(nb):
            o = (j - (nb - 1) / 2) * sb
            got = run(inner, (ps[a][0] + o * nrm[0], ps[a][1] + o * nrm[1]), e)
            runs.append(got[1] - got[0])
        rows.append((runs, D - 2 * c - k * dia, dia))
    xs, ys = [x for x, _ in g["cs"]], [y for _, y in g["cs"]]
    for th, lo, hi in ((90.0, min(ys), max(ys)), (0.0, min(xs), max(xs))):
        usable = hi - lo - 2 * c - md
        count = math.floor(usable / sm + 1e-9) + 1
        first = lo + c + md / 2 + (usable - (count - 1) * sm) / 2
        runs = [chord(inner, th, first + i * sm) for i in range(count)]
        rows.append(([r for r in runs if r >= 300], None, md))
    if d["side"]:
        sd, per = d["side"]["dia"], d["side"]["per_face"]
        cs2 = corners(g["s"], g["t"] - c - dia)
        edges = [math.dist(cs2[i], cs2[(i + 1) % 6]) for i in range(6)]
        cuts_, longs = edges[0::2], edges[1::2]
        rows.append(([x for x in longs for _ in range(per)], None, sd))
        rows.append(([x for x in cuts_ for _ in range(per)], None, sd))
    items = res["bbs"]["items"]
    if len(items) != len(rows):
        bad.append(f"{name}: schedule has {len(items)} items, hand {len(rows)}")
    for item, (runs, leg, bar) in zip(items, rows, strict=False):
        cut = math.ceil(sum((r + 2 * leg - 4 * bar) if leg is not None else r for r in runs) / len(runs) / 5 - 1e-9) * 5
        if item["count"] != len(runs) or item["dia"] != bar or item["cutting_length_mm"] != cut:
            bad.append(f"{name}: schedule {item['mark']} engine {item['count']} T{item['dia']} x {item['cutting_length_mm']} hand {len(runs)} T{bar} x {cut}")
    weight = sum(item["count"] * item["cutting_length_mm"] / 1000 * math.pi * item["dia"] ** 2 / 4 * 7850e-6 for item in items)
    if abs(q["steel_kg"] - weight) > 0.06 + 1e-9:
        bad.append(f"{name}: steel engine {q['steel_kg']} hand {weight:.2f}")
    return len(want) + len(rows) + 1, bad


EARTH: list[tuple[str, dict]] = [
    ("the base founded at 1500", dict(founding_depth_mm=1500)),
    ("deep, side-face bars, founded at 2500", dict(depth_mm=1300, founding_depth_mm=2500)),
    ("a large column: the plan grows, founded", dict(column_width_mm=1500, column_depth_mm=1500, p_service_kn=2000, founding_depth_mm=1800)),
    ("working space 300, sides 1 in 2", dict(founding_depth_mm=1500, working_space_mm=300, side_slope=0.5)),
    ("no levelling course, sides 1 in 1", dict(founding_depth_mm=2000, pcc_thickness_mm=0, side_slope=1.0)),
    ("100 mm course 300 beyond, working space 600", dict(founding_depth_mm=2500, pcc_thickness_mm=100, pcc_margin_mm=300, working_space_mm=600,
                                                         side_slope=0.75)),
]

TR = "app.modules.structural.domain.pile_cap_triangle"


def _uncut(s: float, t: float):  # noqa: ANN202 - the corners left square
    from app.engineering import polygon as pg
    from app.modules.structural.domain import pile_cap_triangle as tri

    r_in = s / (2.0 * SQ3)
    return pg.regular(tri.OUTLINE_ANGLES, (r_in + t, 1e6) * 3)


def _between_piles(ps: list[tuple[float, float]], theta: float, at: float) -> float:
    from app.modules.structural.domain import pile_cap_triangle as tri

    return tri.crossing(ps, theta, at)


FAULTS = [
    ("the corners not cut", f"{TR}.outline", _uncut, "base"),
    ("every band counted on every section", f"{TR}.crossing", lambda ps, theta, at: 2.0, "base"),
    ("the strut from the column's centre", f"{TR}.thrust",
     lambda x, y, r, bc, dc, d: (r * 1e3 * x / d, r * 1e3 * y / d) if r > 0 else (0.0, 0.0), "base"),
    ("only the column's four faces", f"{TR}.DIRECTIONS", (0.0, 90.0, 180.0, 270.0), "a moment loads P2"),
    ("for shear, only the bands between piles either side", f"{TR}.bands_across", lambda ends, ps, theta, at: _between_piles(ps, theta, at), "base"),
]


def main() -> int:
    bad: list[str] = []
    base = design_pile_cap(PileCapInput(**BASE))
    for key, want in BASE_EXPECTED.items():
        if base["data"].get(key) != want:
            bad.append(f"base: {key} engine {base['data'].get(key)} expected {want}")
    n_base, b0 = compare("base", BASE, base)
    bad += b0
    if base["status"] != "ok":
        bad.append("base: engine reports Not OK")
    g = geometry(BASE)
    kr = {k["label"]: k["value"] for k in base["key_results"]}
    if abs(g["area"] / 1e6 - 3.3285) > 5e-5 or kr["Sides of the cap"] != "1962, cut 462 at the corners":
        bad.append(f"base: area {g['area'] / 1e6:.4f} m2 and sides {kr['Sides of the cap']}, worked 3.3285 and 1962, cut 462")
    n_cases = 0
    for name, ov, *expect in CASES:
        must_fail = expect[0] if expect else set()
        s = dict(BASE, **ov)
        res = design_pile_cap(PileCapInput(**s))
        if res["status"] == "stopped":
            bad.append(f"{name}: stopped unexpectedly: {res['stop_message']}")
            continue
        if res["data"]["layout"] != "triangle":
            bad.append(f"{name}: layout {res['data']['layout']}, not the triangle")
            continue
        res["_must_fail"] = must_fail
        n, b1 = compare(name, s, res)
        n_cases += n
        bad += b1
        failed = [i["id"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check" and not i["ok"]]
        if s["depth_mm"]:
            h = hand_trial(s, s["depth_mm"], res["data"]["dia"])
            if (res["status"] == "ok") != h["ok"]:
                bad.append(f"{name}: engine {res['status']} {failed}, hand {h['fail']}")
        elif set(failed) != must_fail:
            bad.append(f"{name}: engine fails {failed}, expected {sorted(must_fail)}")
    n_earth = 0
    for name, ov in EARTH:
        s = dict(BASE, **ov)
        n, b1 = take_off(name, s, design_pile_cap(PileCapInput(**s)))
        n_earth += n
        bad += b1
    for name, ov, want in STOPS:
        res = design_pile_cap(PileCapInput(**dict(BASE, **ov)))
        if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
            bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
    # under "fewest piles", a pile in tension passes the triangle by for four
    pulled = design_pile_cap(PileCapInput(**dict(BASE, layout="auto", p_service_kn=1500, m_l_service_knm=900, uplift_kn=300, safe_load_kn=1300)))
    if pulled["status"] == "stopped" or pulled["data"]["layout"] == "triangle":
        bad.append(f"fewest piles with a pile in tension: {pulled['status']} {pulled['data'].get('layout')}")
    caught = 0
    for label, target, replacement, case in FAULTS:
        s = dict(BASE, **(next(c[1] for c in CASES if c[0] == case) if case != "base" else {}))
        with mock.patch(target, replacement):
            res = design_pile_cap(PileCapInput(**s))
        _, b = compare(label, s, res) if res["status"] != "stopped" else (0, ["stopped"])
        if res["status"] != "stopped":
            b += take_off(label, s, res)[1]
        if b:
            caught += 1
        else:
            bad.append(f"faulty engine not caught: {label}")
    from app.modules.structural.domain import pile_cap_triangle as tri
    assert len(tri.DIRECTIONS) == 12  # the patches are undone
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_base + len(BASE_EXPECTED)} results agree with the independent hand check; {n_cases} values of {len(CASES)} alternative-input "
          f"cases, {n_earth} take-off values of {len(EARTH)} cases and {len(STOPS)} stop states correct; {caught} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
