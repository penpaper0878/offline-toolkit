#!/usr/bin/env python3
"""Independent hand check of the RCC stair spanning across.

From the clauses of IS 456:2000, by a different route where one exists:

  * the step drawn as coordinates: its riser and tread, the line through the internal corners and the soffit a waist's thickness
    off it along the normal; its section by the shoelace formula (engine: R T / 2 + t s);
  * the load perpendicular to the flight by projecting the vertical load on the soffit's unit normal (engine: w cos(theta));
  * the cantilever's depth to the bars as the distance of the bars' centroid, mid-tread, from the soffit's line, by the point-to-line
    formula (engine: t + R cos / 2 - (c + phi/2) cos);
  * the moment and the shear by summing 1 mm strips of load (engine: w L^2 / 8, w L^2 / 2 and closed-form shears);
  * steel by bisection on Annex G-1.1(b) (engine: its closed-form root, within 0.1 percent); tau_c, k, k_t and L_d as the staircase
    hand check writes them;
  * the bars a step by counting up from one, the most a step from the clear spacing written out bar by bar;
  * the concrete by the shoelace formula on the whole flight, the soffit as the distance between its ends, the profile bars as the
    lengths of their vertices' segments, the distribution bars counted by stepping across;
  * the choice searched again: at the engine's waist its bar is the smallest that passes by hand; 10 mm thinner no bar passes.

Run:  python tests/handcheck/check_stair_across.py
"""

from __future__ import annotations

import math
import pathlib
import sys
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import check_staircase as cs  # noqa: E402  (Table 19, k, k_t and L_d by hand)

from app.modules.structural.domain.stair_across import StairAcrossInput, design_stair_across  # noqa: E402

BASE = dict(
    mark="ST1", width_mm=1200, risers=10, riser_mm=150, tread_mm=300, support="walls", support_width_mm=230, waist_mm=None,
    finishes_kn_m2=1.0, live_load_kn_m2=3.0, unit_weight_kn_m3=25, load_factor=1.5, fck=25, fy=415, exposure="moderate",
    clear_cover_mm=None, max_aggregate_mm=20, bar_dia_mm=None,
)

# By hand for the defaults at the 80 mm waist: s = sqrt(150^2 + 300^2) = 335.41, cos = 0.8944; A = 150 x 300 / 2 + 80 x 335.41
# = 49 333 mm2; w_u = 1.5 (25 x 0.049333 + 1.0 x 0.3 + 3.0 x 0.3) = 3.6500 kN/m and w_p = 3.6500 x 0.8944 = 3.2647 kN/m; cover 30,
# d = 80 - 30 - 4 = 46, L = min(1200 + 46, 1200 + 230) = 1246; M_u = 3.2647 x 1.246^2 / 8 = 0.6336 kN m a step; three T8 a step,
# 335.41 / 3 = 111.8 apart, within 3 x 46 = 138.
BASE_EXPECTED = dict(t=80.0, dia=8, n=3, L=1246.0)
BASE_MU = 0.6336

DIAS = (8, 10, 12, 16)
AS_TOL = 1e-3  # the engine's closed form uses 4.6 for 4 / 0.87

# name, inputs, and the checks the engine must fail (and the hand check with it)
CASES: list[tuple[str, dict] | tuple[str, dict, set[str]]] = [
    ("cantilever", dict(support="cantilever")),
    ("cantilever 1.8 m", dict(support="cantilever", width_mm=1800)),
    ("cantilever 2 m, imposed 5", dict(support="cantilever", width_mm=2000, live_load_kn_m2=5)),
    ("cantilever governed by deflection", dict(support="cantilever", width_mm=2000, riser_mm=100)),
    ("cantilever, heavy loads", dict(support="cantilever", width_mm=2000, live_load_kn_m2=20, finishes_kn_m2=10)),
    ("cantilever from a narrow wall", dict(support="cantilever", support_width_mm=150, width_mm=1500)),
    ("cantilever, short treads and coarse aggregate", dict(support="cantilever", tread_mm=200, riser_mm=175, max_aggregate_mm=40, width_mm=1800,
                                                            live_load_kn_m2=5)),
    ("walls 2.5 m apart", dict(width_mm=2500)),
    ("walls 2.5 m apart, coarse aggregate", dict(width_mm=2500, max_aggregate_mm=40)),
    ("walls 3 m apart, imposed 5", dict(width_mm=3000, live_load_kn_m2=5)),
    ("walls 3 m apart, heavy loads", dict(width_mm=3000, live_load_kn_m2=20, finishes_kn_m2=10)),
    ("narrow walls: bars bent up", dict(support_width_mm=120)),
    ("steep", dict(riser_mm=190, tread_mm=250)),
    ("shallow", dict(riser_mm=120, tread_mm=350)),
    ("one step", dict(risers=2)),
    ("Fe 250", dict(fy=250)),
    ("Fe 500, M30, 2 m", dict(fy=500, fck=30, width_mm=2000)),
    ("bars entered T12", dict(bar_dia_mm=12)),
    ("waist entered 120", dict(waist_mm=120)),
    ("cantilever, waist entered 150", dict(support="cantilever", waist_mm=150, width_mm=1500)),
    ("cover entered, mild", dict(exposure="mild", clear_cover_mm=20)),
    ("severe exposure in M25", dict(exposure="severe"), {"grade"}),
    ("waist entered too thin", dict(waist_mm=60), {"spacing", "bar_size", "deflection"}),
    ("cantilever, waist entered too thin", dict(support="cantilever", waist_mm=80, width_mm=2000, live_load_kn_m2=5), {"as", "deflection"}),
]

STOPS: list[tuple[str, dict, str]] = [
    ("supports too narrow for the bars", dict(support_width_mm=100), "No waist up to 250 mm passes"),
    ("waist entered needs compression steel", dict(support="cantilever", waist_mm=60, width_mm=2000, live_load_kn_m2=20),
     "The waist entered needs compression steel"),
]


# ---------------------------------------------------------------------------------------------------------------- by hand

def area_of(dia: float) -> float:
    return math.pi * dia * dia / 4


def shoelace(pts: list[tuple[float, float]]) -> float:
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1], strict=True))) / 2


def cover_of(s: dict) -> float:
    if s["clear_cover_mm"] is not None:
        return s["clear_cover_mm"]
    return {"mild": 20, "moderate": 30, "severe": 45, "very_severe": 50, "extreme": 75}[s["exposure"]]


def min_grade(exposure: str) -> int:
    return {"mild": 20, "moderate": 25, "severe": 30, "very_severe": 35, "extreme": 40}[exposure]


def step_of(s: dict, t: float) -> dict:
    """One step as coordinates, its internal corners at (0, 0) and (T, R): the unit normal to the soffit, the soffit's offset, the
    section by the shoelace formula."""
    R, T = s["riser_mm"], s["tread_mm"]
    length = math.sqrt(R * R + T * T)
    ux, uy = T / length, R / length  # along the slope
    nx, ny = -uy, ux  # the normal, upward
    soffit = [(0 - t * nx, 0 - t * ny), (T - t * nx, R - t * ny)]
    pts = [(0.0, 0.0), (0.0, R), (T, R), soffit[1], soffit[0]]
    # the step's own triangle and the waist strip below the corners' line, the strip cut square to the slope at both ends
    tri = shoelace([(0.0, 0.0), (0.0, R), (T, R)])
    strip = shoelace([(0.0, 0.0), (T, R), soffit[1], soffit[0]])
    return {"R": R, "T": T, "t": t, "s": length, "n": (nx, ny), "u": (ux, uy), "area": tri + strip, "pts": pts}


def distance_to_soffit(st: dict, x: float, y: float) -> float:
    """Distance of a point from the soffit's line: from the corners' line along the normal, plus t."""
    nx, ny = st["n"]
    return x * nx + y * ny + st["t"]


def moment_of(as_: float, d: float, fck: float, fy: float, b: float) -> float:
    return 0.87 * fy * as_ * d * (1 - as_ * fy / (b * d * fck)) / 1e6


def steel(m_knm: float, d: float, fck: float, fy: float, b: float) -> float:
    lo, hi = 0.0, 0.5 * fck * b * d / fy
    for _ in range(200):
        a = (lo + hi) / 2
        if moment_of(a, d, fck, fy, b) < m_knm:
            lo = a
        else:
            hi = a
    return (lo + hi) / 2


def mu_lim(fck: float, fy: float, b: float, d: float) -> float:
    xm = 0.0035 / (0.0055 + 0.87 * fy / 2e5) * d
    return 0.36 * fck * b * xm * (d - 0.42 * xm) / 1e6


def strip_moment(w: float, L: float, cantilever: bool) -> float:
    """The largest moment (kN m) by 1 mm strips of the load w (kN/m): about the root of a cantilever L, or at mid-span of a simply
    supported span L, the reaction's moment less the strips' over the half-span. Midpoint strips are exact for these linear lever arms."""
    if cantilever:
        n = int(round(L))
        dx = L / n
        return sum(w * dx / 1000 * ((i + 0.5) * dx / 1000) for i in range(n))
    half = L / 2
    n = int(round(half))
    dx = half / n
    reaction = w * L / 1000 / 2
    return reaction * half / 1000 - sum(w * dx / 1000 * (half - (i + 0.5) * dx) / 1000 for i in range(n))


def most_bars(s: dict, st: dict, cover: float, dia: int) -> int:
    """Bars a step, one at a time while their clear spacing is at least max(phi, a_g + 5) (Cl. 26.3.2) and, under a tread, the first
    (half a pitch from the riser below) is clear of it by the cover; at most four."""
    clear = max(dia, s["max_aggregate_mm"] + 5)
    run = st["s"] if s["support"] == "walls" else st["T"]
    n = 1
    while n < 4:
        m = n + 1
        if run / m - dia < clear - 1e-9:
            break
        if s["support"] == "cantilever" and run / m / 2 < cover + dia / 2 - 1e-9:
            break
        n = m
    return n


def hand(s: dict, t: float, dia: int) -> dict | None:
    """The step at waist t with bars of dia, by hand; None where it needs compression steel."""
    fck, fy = s["fck"], s["fy"]
    st = step_of(s, t)
    c = cover_of(s)
    W, w = s["width_mm"], s["support_width_mm"]
    cant = s["support"] == "cantilever"
    b = st["s"]
    if cant:
        D = st["area"] / b
        d = distance_to_soffit(st, st["T"] / 2, st["R"] - c - dia / 2)
        L = W + d / 2
    else:
        D = t
        d = t - c - dia / 2
        L = min(W + d, W + w)
    g = s["unit_weight_kn_m3"] * st["area"] / 1e6
    fin = s["finishes_kn_m2"] * st["T"] / 1000
    imp = s["live_load_kn_m2"] * st["T"] / 1000
    wu = s["load_factor"] * (g + fin + imp)
    wp = -(0.0 * st["n"][0] - wu * st["n"][1])  # the vertical load (0, -w_u) on the inward normal -n
    mu = strip_moment(wp, L, cant)
    if cant:
        vu = wp * W / 1000  # all the load beyond the support's face
    else:
        vu = wp * L / 2000 - wp * ((L - W) / 2 + d) / 1000  # the reaction less the load up to d past the face
    ml = mu_lim(fck, fy, b, d)
    if mu > ml:
        return None
    as_f = steel(mu, d, fck, fy, b)
    as_m = (0.0015 if fy <= 250 else 0.0012) * b * D
    as_r = max(as_f, as_m)
    s_max = min(3 * d, 300)
    n_max = most_bars(s, st, c, dia)
    basic = 7 if cant else 20
    n = 1
    while n < n_max and (n * area_of(dia) < as_r or b / n > s_max):
        n += 1
    while True:
        area = n * area_of(dia)
        fs = 0.58 * fy * as_r / area
        pt = 100 * area / (b * d)
        ktv = cs.kt(fs, pt)
        if L / d <= basic * ktv or n >= n_max:
            break
        n += 1
    k = cs.k_slab(D)
    tc = k * cs.table19(fck, pt)
    tau = vu * 1000 / (b * d)
    ldv = cs.ld(dia, fck, fy)
    r = (2 if fy <= 250 else 4) * dia
    if cant:
        need = ldv * min(as_f / area, 1)
        straight = w - c - (r + dia)
        leg = math.ceil(max(need - straight - 8 * dia, 12 * dia) / 50 - 1e-9) * 50
        anchor = straight + 8 * dia + leg
        bend = True
    else:
        need = ldv / 3
        straight = w - c
        bend = straight < need
        anchor = straight - (r + dia) + 8 * dia if bend else straight
        leg = 0.0
    # the distribution bars, 0.12 (0.15) percent of the waist per metre
    req = (0.0015 if fy <= 250 else 0.0012) * 1000 * t
    for dd in (8, 10):
        d_dist = t - c - dia - dd / 2
        sd_max = min(5 * d_dist, 450)
        sd = math.floor(min(1000 * area_of(dd) / req, sd_max) / 10 + 1e-9) * 10
        if sd >= 100 or dd == 10:
            break
    verdicts = {
        "grade": fck >= min_grade(s["exposure"]),
        "cover": c >= cover_of(dict(s, clear_cover_mm=None)),
        "mulim": True,
        "as": area >= as_r * (1 - AS_TOL),
        "spacing": b / n <= s_max,
        "bar_size": dia <= D / 8,
        "shear": tau <= tc,
        "deflection": L / d <= basic * ktv,
        "anchorage": need <= anchor,
        "distribution": sd <= sd_max,
    }
    return {"st": st, "dia": dia, "D": D, "d": d, "L": L, "own": g, "fin": fin, "imp": imp, "wu": wu, "wp": wp, "mu": mu, "vu": vu,
            "mu_lim": ml, "as_flex": as_f, "as_min": as_m, "as_req": as_r, "n_max": n_max, "n": n, "area": area, "spacing": b / n,
            "s_max": s_max, "tau": tau, "k": k, "tc": tc, "fs": fs, "pt": pt, "kt": ktv, "allow": basic * ktv, "ld": ldv, "need": need,
            "straight": straight, "bend": bend, "leg": leg, "anchor": anchor, "dist": {"dia": dd, "s": sd, "req": req, "d": d_dist, "s_max": sd_max},
            "verdicts": verdicts, "cover": c}


def passes(h: dict | None) -> bool:
    return h is not None and all(v for k, v in h["verdicts"].items() if k not in ("grade", "cover"))


def borderline(h: dict) -> bool:
    """A verdict within the closed form's rounding of the area (AS_TOL), so either is right."""
    return abs(h["allow"] * h["d"] / h["L"] - 1) < AS_TOL or abs(h["as_req"] / h["area"] - 1) < AS_TOL


def first_passing(s: dict, t: float) -> dict | None:
    for dia in ([s["bar_dia_mm"]] if s["bar_dia_mm"] else DIAS):
        h = hand(s, t, dia)
        if passes(h):
            return h
    return None


# ---------------------------------------------------------------------------------------------------------------- comparison

REL = {"as_flex": AS_TOL, "as_req": AS_TOL, "fs": AS_TOL, "kt": AS_TOL, "allow": AS_TOL, "need": AS_TOL}


def compare(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    d = res["data"]
    bad: list[str] = []
    h = hand(s, d["t"], d["dia"])
    if h is None:
        return 1, [f"{name}: needs compression steel by hand at t = {d['t']}, T{d['dia']}"]
    n = 0

    def near(key: str, got: float, want: float, rel: float = 1e-6, abs_: float = 1e-6) -> None:
        nonlocal n
        n += 1
        if isinstance(want, bool) or isinstance(got, bool):
            if got != want:
                bad.append(f"{name}: {key} engine {got} hand {want}")
            return
        if not math.isclose(got, want, rel_tol=rel, abs_tol=abs_):
            bad.append(f"{name}: {key} engine {got} hand {want}")

    st = h["st"]
    near("s", d["s"], st["s"])
    near("area_step", d["area_step"], st["area"], abs_=1e-3)
    near("cos", d["cos"], st["T"] / st["s"])
    for key in ("D", "d", "L", "own", "fin", "imp", "wu", "wp", "mu", "vu", "mu_lim", "as_flex", "as_min", "as_req", "area", "spacing", "s_max",
                "tau", "k", "tc", "fs", "pt", "kt", "allow", "ld", "need", "straight", "anchor"):
        near(key, d[key], h[key], rel=REL.get(key, 1e-5), abs_=1e-5)
    for key in ("n_max", "n", "bend", "leg"):
        near(key, d[key], h[key])
    for key in ("dia", "s", "req", "d", "s_max"):
        near(f"dist.{key}", d["dist"][key], h["dist"][key], abs_=1e-3)
    near("cover", d["cover"], h["cover"])
    # the reactions, per metre along the supports: the steps a metre times each step's share
    per = 1000 / st["T"]
    w_s = h["own"] + h["fin"] + h["imp"]
    W = s["width_mm"] / 1000
    if s["support"] == "walls":
        want = {"v": w_s * W / 2 * per, "vu": h["wu"] * W / 2 * per, "m": 0.0, "mu": 0.0}
    else:
        want = {"v": w_s * W * per, "vu": h["wu"] * W * per, "m": w_s * W * W / 2 * per, "mu": h["wu"] * W * W / 2 * per}
    for key, val in want.items():
        near(f"reactions.{key}", d["reactions"][key], val, abs_=1e-5)
    # the verdicts
    sheet_ok = {i["id"]: i["ok"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check"}
    for key, ok in h["verdicts"].items():
        n += 1
        if sheet_ok.get(key) != ok and not borderline(h):
            bad.append(f"{name}: check {key} engine {sheet_ok.get(key)} hand {ok}")
    return n, bad


def take_off(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    """The schedule and the quantities from the flight's coordinates."""
    d, q, rf = res["data"], res["quantities"], res["reinforcement"]
    bad: list[str] = []
    R, T, t, c, W, w = s["riser_mm"], s["tread_mm"], d["t"], d["cover"], s["width_mm"], s["support_width_mm"]
    k = s["risers"] - 1
    st = step_of(s, t)
    nx, ny = st["n"]
    # the whole flight: the steps, then the soffit back from the top end to the foot
    pts = [(0.0, 0.0)]
    for i in range(k):
        pts += [(i * T, (i + 1) * R), ((i + 1) * T, (i + 1) * R)]
    foot, head = (0 - t * nx, 0 - t * ny), (k * T - t * nx, k * R - t * ny)
    pts += [head, foot]
    section = shoelace(pts)
    # the soffit cut square at the ends: the polygon above has its ends square to the slope, as the steps' strips are
    concrete = section * W * 1e-9
    soffit = math.dist(foot, head)
    formwork = (soffit * W + k * R * W + (section if s["support"] == "cantilever" else 0.0)) * 1e-6
    dia, nb, dd, sd = d["dia"], d["n"], d["dist"]["dia"], d["dist"]["s"]
    n_dist, x = 0, c + dd / 2
    while x <= W - c - dd / 2 + 1e-9:
        n_dist += 1
        x += sd

    def ceil5(v: float) -> float:
        return math.ceil(v / 5 - 1e-9) * 5

    rows: list[tuple[int, int, float]] = []
    if s["support"] == "walls":
        a = W + 2 * (w - c)
        main = a + (2 * (t - 2 * c) - 4 * dia if d["bend"] else 0.0)
        rows.append((dia, nb * k, ceil5(main)))
        rows.append((dd, n_dist, ceil5(soffit - 2 * c)))
    else:
        rows.append((dia, nb * k, ceil5(W + w - 2 * c + d["leg"] - 2 * dia)))
        e, x0 = c + dia + dd / 2, c + dd / 2
        path = [(x0, 0.0)]
        for i in range(k):
            path += [(i * T + x0, (i + 1) * R - e), ((i + 1) * T + x0 if i < k - 1 else k * T - c, (i + 1) * R - e)]
        length = sum(math.dist(p, p2) for p, p2 in zip(path, path[1:], strict=False))
        rows.append((dd, n_dist, ceil5(length - 2 * dd * (len(path) - 2))))
    items = res["bbs"]["items"]
    n = 0
    if len(items) != len(rows):
        return 1, [f"{name}: schedule has {len(items)} rows, hand {len(rows)}"]
    total = 0.0
    for it, (dia_, cnt, cut) in zip(items, rows, strict=True):
        n += 3
        if (it["dia"], it["count"], it["cutting_length_mm"]) != (dia_, cnt, cut):
            bad.append(f"{name}: row {it['mark']} engine T{it['dia']} x {it['count']} @ {it['cutting_length_mm']}, hand T{dia_} x {cnt} @ {cut}")
        total += round(cnt * cut / 1000 * area_of(dia_) * 7850e-6, 2)
    for key, got, want, tol in (("concrete", q["concrete_m3"], round(concrete, 3), 1e-9), ("formwork", q["formwork_m2"], round(formwork, 3), 1e-9),
                                ("schedule's weight", res["bbs"]["total_weight_kg"], round(total, 2), 0.0051),
                                ("steel", q["steel_kg"], round(total, 2), 0.051), ("length", q["length_m"], round(k * T / 1000, 3), 1e-9)):
        n += 1
        if abs(got - want) > tol:
            bad.append(f"{name}: {key} engine {got} hand {want}")
    n += 1
    if rf["main"]["label"] != f"{nb}-T{dia} a step" or rf["distribution"]["label"] != f"T{dd} @ {sd:.0f}":
        bad.append(f"{name}: labels {rf['main']['label']} / {rf['distribution']['label']}")
    return n, bad


def minimal(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    """The engine's choice is the one the rules give: its bar the smallest passing at its waist, no bar passing 10 mm thinner."""
    d, bad = res["data"], []
    if s["waist_mm"] is None and res["status"] == "ok":
        h = first_passing(s, d["t"])
        if h is None or h["dia"] != d["dia"]:
            bad.append(f"{name}: at t = {d['t']} the smallest bar passing by hand is {h and h['dia']}, engine T{d['dia']}")
        if d["t"] - 10 >= 80:
            thinner = first_passing(s, d["t"] - 10)
            if thinner is not None and not borderline(thinner):
                bad.append(f"{name}: a waist of {d['t'] - 10} passes by hand with T{thinner['dia']}")
    return 2, bad


SA = "app.modules.structural.domain.stair_across"
FAULTS = [
    ("the whole vertical load bending the step", f"{SA}.loads",
     lambda inp, st: (lambda o, f, i: (o, f, i, inp.load_factor * (o + f + i), inp.load_factor * (o + f + i)))(
         inp.unit_weight_kn_m3 * st.area * 1e-6, inp.finishes_kn_m2 * st.T / 1000, inp.live_load_kn_m2 * st.T / 1000), "base"),
    ("the cantilever's cover measured square to the slope", f"{SA}.effective_depth",
     lambda inp, st, cover, dia: st.t - cover - dia / 2 if inp.support == "walls" else st.mean - cover - dia / 2, "cantilever"),
    ("the steps' triangles counted between walls", f"{SA}.depth_of", lambda inp, st: st.mean, "walls 2.5 m apart"),
    ("the cantilever's basic ratio taken as 20", f"{SA}.BASIC", {"walls": 20.0, "cantilever": 20.0}, "cantilever governed by deflection"),
    ("shear without the slab factor k", "app.engineering.is456_slabs.shear_factor_k", lambda D: 1.0, "base"),
    ("the bars' clear spacing not limited", f"{SA}.bar_limit", lambda inp, st, cover, dia: 4, "cantilever, short treads and coarse aggregate"),
]


def main() -> int:
    bad: list[str] = []
    defaults = StairAcrossInput().model_dump()
    if defaults != BASE:
        bad.append(f"engine defaults differ from BASE: { {k: (defaults.get(k), BASE.get(k)) for k in set(defaults) | set(BASE) if defaults.get(k) != BASE.get(k)} }")
    base = design_stair_across(StairAcrossInput(**BASE))
    for key, want in BASE_EXPECTED.items():
        if base["data"].get(key) != want:
            bad.append(f"base: {key} engine {base['data'].get(key)} expected {want}")
    if abs(base["data"]["mu"] - BASE_MU) > 0.0005:
        bad.append(f"base: M_u engine {base['data']['mu']} worked {BASE_MU}")
    n_base, b0 = compare("base", BASE, base)
    n_take, bt = take_off("base", BASE, base)
    n_min, bm = minimal("base", BASE, base)
    bad += b0 + bt + bm
    if base["status"] != "ok":
        bad.append("base: engine reports Not OK")
    n_cases = 0
    for name, ov, *expect in CASES:
        must_fail = expect[0] if expect else set()
        s = dict(BASE, **ov)
        res = design_stair_across(StairAcrossInput(**s))
        if res["status"] == "stopped":
            bad.append(f"{name}: stopped unexpectedly: {res['stop_message']}")
            continue
        n1, b1 = compare(name, s, res)
        n2, b2 = take_off(name, s, res)
        n3, b3 = minimal(name, s, res)
        n_cases += n1 + n2 + n3
        bad += b1 + b2 + b3
        failed = {i["id"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check" and not i["ok"]}
        if failed != must_fail:
            bad.append(f"{name}: engine fails {sorted(failed)}, expected {sorted(must_fail)}")
        warned = any("waist entered fails" in fl["message"] for fl in res["sheet"]["flags"])
        if warned != (s["waist_mm"] is not None and bool(failed - {"grade", "cover"})):
            bad.append(f"{name}: the warning on the waist entered {'given' if warned else 'missing'}")
    for name, ov, want in STOPS:
        s = dict(BASE, **ov)
        res = design_stair_across(StairAcrossInput(**s))
        if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
            bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
            continue
        n_cases += 1
        if s["waist_mm"] is None:
            if any(first_passing(s, 80 + 10 * i) for i in range(18)):
                bad.append(f"stop '{name}': a waist passes by hand")
        elif any(hand(s, s["waist_mm"], dia) is not None for dia in DIAS):
            bad.append(f"stop '{name}': a bar needs no compression steel by hand")
    caught = 0
    for label, target, replacement, case in FAULTS:
        s = dict(BASE, **(next(c[1] for c in CASES if c[0] == case) if case != "base" else {}))
        with mock.patch(target, replacement):
            res = design_stair_across(StairAcrossInput(**s))
        _, b = compare(label, s, res) if res["status"] != "stopped" else (0, ["stopped"])
        if b:
            caught += 1
        else:
            bad.append(f"faulty engine not caught: {label}")
    from app.modules.structural.domain import stair_across
    assert stair_across.BASIC["cantilever"] == 7.0  # the patches are undone
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_base + n_take + n_min + len(BASE_EXPECTED) + 1} results agree with the independent hand check; {n_cases} values of "
          f"{len(CASES)} alternative-input cases and {len(STOPS)} stop states correct; {caught} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
