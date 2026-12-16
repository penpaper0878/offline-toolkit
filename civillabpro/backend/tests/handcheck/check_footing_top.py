#!/usr/bin/env python3
"""Independent hand check of the footing engine's sloped and stepped tops (IS 456:2000, Cl. 34.1.1; STR-034).

From the clauses, by another route where one exists:

  * the top as the lower envelope of the level top and the four sloping planes, or the upper step on the lower,
    h(x, y) (engine: each section built as an outline widening downward, rc_section.Tiered);
  * the concrete in compression (Cl. 34.1.1 and 38.1): vertical strips across the section, each strip's stress block integrated
    in closed form from the depth at which its own top lies below the section's top; the steel for a moment, and the
    limiting moment at xu,max (Cl. 38.1(f)), by bisection (engine: horizontal pieces by Gauss-Legendre, regula falsi);
  * the moments and shears beyond any section, and the punching load, as double integrals of the pressure by Simpson's rule
    (check_footing.py's route);
  * one-way shear on the strips' depth above the bars (interpretation 150), tau_c by the SP 16 closed form; punching on the
    least height found by sampling round the perimeter (interpretation 151), the moments' shares with the closed-form J_c;
  * every section (interpretation 149): the hand's own grid of sections and perimeters, set differently from the engine's,
    must pass with the steel provided;
  * development beyond the step for the stress the bars carry there (interpretation 152);
  * the frustum of Cl. 34.4 found by testing points of its sides against h(x, y) (engine: its reach in closed form);
  * the volume as a box, the level top's prism, two pairs of wedges and four corner pyramids (engine: the prismatoid formula);
  * the least concrete: the engine's depths pass, an edge 50 mm thinner does not, and 50 mm more or less at the column needs
    no less concrete (the engine's own checks, run on entered depths).

Run:  python tests/handcheck/check_footing_top.py
Last line on success:  OK: n values agree ... (exit code 0)
"""

from __future__ import annotations

import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from check_footing import BASE, integral, tau_c  # noqa: E402  (the flat footing's defaults, Simpson's rule, SP 16 tau_c)

from app.modules.structural.domain import footing_outline as outline_module  # noqa: E402
from app.modules.structural.domain.footing import FootingInput, design_footing  # noqa: E402

ES = 2e5
STRIPS = 240  # vertical strips over half the section's width
GRID = 30  # the hand's own sections across a slope


# ----------------------------------------------------------------------------- the top, h(x, y)

def top_of(s: dict, L: float, B: float, D: float, De: float) -> tuple[float, float, callable]:
    """(L_t, B_t, h): the level top or upper step and the height of the top above the underside at (x, y) from the centre."""
    bc, dc = s["column_width_mm"], s["column_depth_mm"]
    if s["top"] == "sloped":
        m = s["top_margin_mm"]
    else:
        a = min(L - dc, B - bc) / 2
        m = s["step_offset_mm"] if s["step_offset_mm"] is not None else max(50 * math.floor(a / 2 / 50 + 1e-9), 50)
    Lt, Bt = dc + 2 * m, bc + 2 * m

    if s["top"] == "sloped":
        def h(x: float, y: float) -> float:  # the lowest of the level top and the four planes through the edges at D_e
            planes = [D, De + (D - De) * (L / 2 - abs(x)) / ((L - Lt) / 2), De + (D - De) * (B / 2 - abs(y)) / ((B - Bt) / 2)]
            return max(min(planes), De)
    else:
        def h(x: float, y: float) -> float:
            return D if abs(x) < Lt / 2 - 1e-9 and abs(y) < Bt / 2 - 1e-9 else De
    return Lt, Bt, h


# ----------------------------------------------------------------------------- the stress block of Cl. 38.1, per unit width

def block(z: float, xu: float, fcd: float) -> tuple[float, float]:
    """The integrals of the stress, and of the stress times the depth, from the top down to the depth z (z <= xu): 0.0035 at the
    top, the parabola of Fig. 21 below 3 xu/7. In closed form, with u = xu - z and r = 7 u / (4 xu)."""
    a = 3 * xu / 7
    if z <= a:
        return fcd * z, fcd * z * z / 2
    k = 7 / (4 * xu)

    def f0(u: float) -> float:
        return k * u * u - k * k * u ** 3 / 3

    def f1(u: float) -> float:
        return xu * f0(u) - (2 * k * u ** 3 / 3 - k * k * u ** 4 / 4)

    ua, uz = xu - a, xu - z
    return fcd * (a + f0(ua) - f0(uz)), fcd * (a * a / 2 + f1(ua) - f1(uz))


def strips(h, along: str, u: float, L: float, B: float, inner: float) -> list[tuple[float, float]]:
    """(width, height) of vertical strips across the section at the plane u from the centre (x = u for bars along L), both
    halves, the strips' edges meeting at the level top's or upper step's side (``inner``, half its width), where a step
    changes the height at once; equal neighbours merged."""
    half = B / 2 if along == "L" else L / 2
    out: list[list[float]] = []
    for lo, hi in ((0.0, inner), (inner, half)):
        w = (hi - lo) / (STRIPS // 2)
        for i in range(STRIPS // 2):
            t = lo + (i + 0.5) * w
            height = h(u, t) if along == "L" else h(t, u)
            if out and abs(out[-1][1] - height) < 1e-9:
                out[-1][0] += 2 * w
            else:
                out.append([2 * w, height])
    return [(a, b) for a, b in out]


def flexure(cut: list[tuple[float, float]], d: float, m: float, fck: float, fy: float) -> tuple[float, float, float]:
    """(steel, neutral-axis depth, limiting moment) for the moment m (N mm); steel inf beyond the limiting moment."""
    fcd = 0.67 * fck / 1.5
    top = max(hh for _, hh in cut)

    def resist(xu: float) -> tuple[float, float]:
        force = moment = 0.0
        for w, hh in cut:
            z0 = top - hh
            if z0 < xu:
                f_hi, m_hi = block(xu, xu, fcd)
                f_lo, m_lo = block(z0, xu, fcd)
                force += w * (f_hi - f_lo)
                moment += w * (m_hi - m_lo)
        return force * d - moment, force

    xu_max = 0.0035 / (0.0055 + 0.87 * fy / ES) * d
    m_lim = resist(xu_max)[0]
    if m > m_lim:
        return math.inf, math.nan, m_lim
    lo, hi = 0.0, xu_max
    for _ in range(60):
        mid = (lo + hi) / 2
        if resist(mid)[0] < m:
            lo = mid
        else:
            hi = mid
    xu = (lo + hi) / 2
    return resist(xu)[1] / (0.87 * fy), xu, m_lim


# ----------------------------------------------------------------------------- the hand's footing

class Hand:
    def __init__(self, s: dict, d: dict):
        self.s, self.data = s, d
        self.fck, self.fy = float(s["fck"]), float(s["fy"])
        self.bc, self.dc = s["column_width_mm"], s["column_depth_mm"]
        self.L, self.B, self.D, self.De, self.dia = d["L"], d["B"], d["D"], d["D_edge"], d["dia"]
        self.cover = s["clear_cover_mm"] or max(50.0, {"mild": 20, "moderate": 30, "severe": 45, "very_severe": 50, "extreme": 75}[s["exposure"]])
        self.Lt, self.Bt, self.h = top_of(s, self.L, self.B, self.D, self.De)
        f = s["load_factor"]
        self.pu, self.mul, self.mub = f * s["p_service_kn"] * 1e3, f * s["m_l_service_knm"] * 1e6, f * s["m_b_service_knm"] * 1e6
        L, B = self.L, self.B
        il, ib = B * L ** 3 / 12, L * B ** 3 / 12
        corner = self.pu / (L * B) + self.mul * (L / 2) / il + self.mub * (B / 2) / ib
        if s["pressure_for_design"] == "uniform":
            self.q = lambda x, y: corner
        else:
            self.q = lambda x, y: self.pu / (L * B) + self.mul * x / il + self.mub * y / ib
        self.lay = {"L": self.dia / 2, "B": 1.5 * self.dia}
        self.face = {"L": self.dc / 2, "B": self.bc / 2}
        self.proj = {"L": (L - self.dc) / 2, "B": (B - self.bc) / 2}
        self.start = {"L": (self.Lt - self.dc) / 2, "B": (self.Bt - self.bc) / 2}
        self.inner = {"L": self.Bt / 2, "B": self.Lt / 2}  # across the section: the side of the level top or upper step

    # the forces beyond the plane at u from the centre, the larger side (N mm, N)
    def moment(self, along: str, u: float) -> float:
        L2, B2, q = self.L / 2, self.B / 2, self.q
        if along == "L":
            return max(integral(lambda x, y: q(x, y) * (x - u), u, L2, -B2, B2), integral(lambda x, y: q(x, y) * (-u - x), -L2, -u, -B2, B2))
        return max(integral(lambda x, y: q(x, y) * (y - u), -L2, L2, u, B2), integral(lambda x, y: q(x, y) * (-u - y), -L2, L2, -B2, -u))

    def shear_force(self, along: str, u: float) -> float:
        L2, B2, q = self.L / 2, self.B / 2, self.q
        if along == "L":
            return max(integral(q, u, L2, -B2, B2), integral(q, -L2, -u, -B2, B2)) if u < L2 else 0.0
        return max(integral(q, -L2, L2, u, B2), integral(q, -L2, L2, -B2, -u)) if u < B2 else 0.0

    def bending(self, along: str, s_: float) -> dict:
        u = self.face[along] + s_
        cut = strips(self.h, along, u, self.L, self.B, self.inner[along])
        top = max(hh for _, hh in cut)
        d = top - self.cover - self.lay[along]
        m = self.moment(along, u)
        as_, xu, m_lim = flexure(cut, d, m, self.fck, self.fy)
        return {"h": top, "d": d, "m": m / 1e6, "mu_lim": m_lim / 1e6, "as_flex": as_, "xu": xu}

    def gross(self, along: str) -> float:
        return sum(w * hh for w, hh in strips(self.h, along, self.face[along], self.L, self.B, self.inner[along]))

    def one_way(self, along: str, s_: float, as_prov: float) -> dict:
        u = self.face[along] + s_
        area = sum(w * (hh - self.cover - self.lay[along]) for w, hh in strips(self.h, along, u, self.L, self.B, self.inner[along]))
        v = self.shear_force(along, u)
        return {"v": v / 1e3, "area": area, "tau": v / area, "tc": tau_c(self.fck, 100 * as_prov / area)}

    def punch(self, around: str, t: float) -> dict:
        cx, cy = (self.dc, self.bc) if around == "column" else (self.Lt, self.Bt)
        a1, a2 = cx + 2 * t, cy + 2 * t
        n = 200
        ring = ([(-a1 / 2 + a1 * i / n, sy * a2 / 2) for i in range(n + 1) for sy in (-1, 1)]
                + [(sx * a1 / 2, -a2 / 2 + a2 * i / n) for i in range(n + 1) for sx in (-1, 1)])
        d = min(self.h(x, y) for x, y in ring) - self.cover - self.dia
        L2, B2 = self.L / 2, self.B / 2
        px, py = min(a1 / 2, L2), min(a2 / 2, B2)
        vp = integral(self.q, -L2, L2, -B2, B2) - integral(self.q, -px, px, -py, py)
        b0 = 2 * (a1 + a2)
        tau = vp / (b0 * d)
        if a1 < self.L and a2 < self.B:
            for m, p1, p2 in ((self.mul, a1, a2), (self.mub, a2, a1)):
                if m:
                    gamma = 1 - 1 / (1 + 2 / 3 * math.sqrt(p1 / p2))
                    jc = d * p1 ** 3 / 6 + p1 * d ** 3 / 6 + d * p2 * p1 ** 2 / 2
                    tau += gamma * m * (p1 / 2) / jc
        ks = min(0.5 + min(cx, cy) / max(cx, cy), 1.0)
        return {"d": d, "b0": b0, "vp": vp / 1e3, "tau": tau, "allow": ks * 0.25 * math.sqrt(self.fck)}

    def bearing_ratio(self) -> float:
        """The largest scale k of a frustum, similar to the column and its sides at no flatter than 1 in 2, with every sampled
        point of its sides under the top and within the plan and the depth."""
        L, B, D, dc, bc, h = self.L, self.B, self.D, self.dc, self.bc, self.h

        def fits(k: float) -> bool:
            gl, gb = (k - 1) * dc / 2, (k - 1) * bc / 2
            depth = max(gl, gb) / 2  # the larger growth at 1 vertical in 2 horizontal
            if k * dc > L + 1e-9 or k * bc > B + 1e-9 or depth > D + 1e-9:
                return False
            for i in range(1, 41):
                z = depth * i / 40
                hx, hy = dc / 2 + gl * z / depth, bc / 2 + gb * z / depth
                for j in range(41):
                    for x, y in ((hx, -hy + 2 * hy * j / 40), (-hx + 2 * hx * j / 40, hy)):
                        if D - z > h(x, y) + 1e-6:
                            return False
            return True

        lo, hi = 1.0, 2.0
        if fits(hi):
            return hi
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if fits(mid) else (lo, mid)
        return lo

    def volume(self) -> float:
        L, B, Lt, Bt, De, rise = self.L, self.B, self.Lt, self.Bt, self.De, self.D - self.De
        if self.s["top"] == "stepped":
            return L * B * De + Lt * Bt * rise
        rl, rb = (L - Lt) / 2, (B - Bt) / 2
        # box under D_e; the prism on the level top; wedges on the four sides; pyramids at the four corners
        return L * B * De + Lt * Bt * rise + 2 * (rl * rise / 2) * Bt + 2 * (rb * rise / 2) * Lt + 4 * (rl * rb * rise / 3)

    def formwork(self) -> float:
        L, B, Lt, Bt, De, rise = self.L, self.B, self.Lt, self.Bt, self.De, self.D - self.De
        area = 2 * (L + B) * De
        if self.s["top"] == "stepped":
            return area + 2 * (Lt + Bt) * rise
        for run, length_top, length_base in (((L - Lt) / 2, Bt, B), ((B - Bt) / 2, Lt, L)):
            if rise / run > 0.5 + 1e-12:  # steeper than 1 in 2: top formwork
                area += 2 * (length_top + length_base) / 2 * math.hypot(run, rise)
        return area


TOL = {"as_flex": 2e-3, "mu_lim": 2e-3, "xu": 3e-3, "tc": 0.03, "area": 5e-4, "tau": 5e-4, "v": 1e-4, "m": 1e-4, "h": 1e-6, "d": 1e-6, "b0": 1e-6,
       "vp": 1e-4, "allow": 1e-9}


def close(key: str, ev: float, hv: float) -> bool:
    if math.isinf(hv) or math.isinf(ev):
        return math.isinf(hv) and math.isinf(ev)
    return abs(ev - hv) <= TOL.get(key, 1e-4) * max(abs(hv), 1e-9) + 1e-6


def compare(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    d = res["data"]
    hd = Hand(s, d)
    bad: list[str] = []
    n = 0

    def same(what: str, key: str, ev: float, hv: float) -> None:
        nonlocal n
        n += 1
        if not close(key, ev, hv):
            bad.append(f"{name}: {what} {key} engine {ev} hand {hv:.6g}")

    same("top", "Lt", d["Lt"], hd.Lt)
    same("top", "Bt", d["Bt"], hd.Bt)
    ap = {"L": d["as_prov_l"], "B": d["as_prov_b"]}
    for along in ("L", "B"):
        cuts = d["bending"][along]
        if cuts[0]["s"] != 0.0:
            bad.append(f"{name}: bending {along} does not start at the column face")
        for cut in cuts:  # the engine's sections, recomputed at the same places
            hb = hd.bending(along, cut["s"])
            for key in ("h", "d", "m", "mu_lim", "as_flex", "xu"):
                if key == "xu" and cut["as_flex"] == 0:
                    continue
                same(f"bending {along} at s = {cut['s']:.0f}", key, cut[key], hb[key])
        # the steel required: the most demanding section, or the minimum of the gross section at the face
        rmin = 0.0015 if s["fy"] <= 250 else 0.0012
        want = max(max(c["as_flex"] for c in cuts), rmin * hd.gross(along))
        same(f"steel along {along}", "as_flex", d["as_l" if along == "L" else "as_b"], want)
        for cut in d["shear"][along]:
            ho = hd.one_way(along, cut["s"], ap[along])
            for key in ("v", "area", "tau", "tc"):
                same(f"one-way shear {along} at s = {cut['s']:.0f}", key, cut[key], ho[key])
    for pn in d["punches"]:
        hp = hd.punch(pn["around"], pn["t"])
        for key in ("d", "b0", "vp", "tau", "allow"):
            same(f"punching round the {pn['around']} at t = {pn['t']:.0f}", key, pn[key], hp[key])
    if s["top"] == "stepped":
        d1 = hd.De - hd.cover - hd.dia
        if not any(pn["around"] == "step" and abs(pn["t"] - d1 / 2) < 1e-6 for pn in d["punches"]):
            bad.append(f"{name}: no punching round the upper step at d_1/2")
        # Cl. 34.2.4.3: beyond the step, the bars develop the stress they carry there (L_d A_s(s) / A_s,prov)
        tbd = {20: 1.2, 25: 1.4, 30: 1.5, 35: 1.7, 40: 1.9}[min(int(hd.fck), 40)] * (1.6 if hd.fy >= 415 else 1.0)
        ld = hd.dia * 0.87 * hd.fy / (4 * tbd)
        for along in ("L", "B"):
            need = ld * hd.bending(along, hd.start[along])["as_flex"] / ap[along]
            room = hd.proj[along] - hd.start[along] - hd.cover
            if d["bent_ends"]:
                r_b = (2 if s["fy"] <= 250 else 4) * hd.dia
                room = room - (r_b + hd.dia) + 8 * hd.dia
            same(f"development beyond the step {along}", "need", d["step_anchorage"][along][0], need)
            same(f"development beyond the step {along}", "room", d["step_anchorage"][along][1], room)
    same("bearing", "ratio", d["bearing_ratio"], hd.bearing_ratio())
    same("bearing", "allow", d["bearing_allow"], 0.45 * hd.fck * hd.bearing_ratio())
    q = res["quantities"]
    n += 2
    if abs(q["concrete_m3"] - hd.volume() / 1e9) > 0.0005 + 1e-9:
        bad.append(f"{name}: concrete engine {q['concrete_m3']} hand {hd.volume() / 1e9:.4f}")
    if abs(q["formwork_m2"] - hd.formwork() / 1e6) > 0.0005 + 1e-9:
        bad.append(f"{name}: formwork engine {q['formwork_m2']} hand {hd.formwork() / 1e6:.4f}")
    if res["status"] == "ok":
        bad += every_section(name, s, hd, d)
    return n, bad


def every_section(name: str, s: dict, hd: Hand, d: dict) -> list[str]:
    """Cl. 34.1.1: the hand's own sections and perimeters, set apart from the engine's, all pass with the steel provided."""
    bad = []
    ap = {"L": d["as_prov_l"], "B": d["as_prov_b"]}
    for along in ("L", "B"):
        a, start, dd = hd.proj[along], hd.start[along], hd.D - hd.cover - hd.lay[along]
        d1 = hd.De - hd.cover - hd.lay[along]
        cuts = [0.0] + [start + (a - start) * (i + 0.37) / GRID for i in range(GRID)]
        for s_ in cuts:
            hb = hd.bending(along, s_)
            if hb["as_flex"] > ap[along] * (1 + 2e-3):
                bad.append(f"{name}: bars along {along} short at s = {s_:.0f}: need {hb['as_flex']:.0f}, have {ap[along]:.0f}")
        shears = [dd] + [dd + (a - dd) * (i + 0.37) / GRID for i in range(GRID)]
        if s["top"] == "stepped":  # within d_1 of the step's face, the step bears directly, as a column face
            shears = [x for x in shears if x <= dd or x < start or x >= start + d1]
        for s_ in shears:
            if s_ >= a:
                continue
            ho = hd.one_way(along, s_, ap[along])
            if ho["tau"] > ho["tc"] * 1.03:
                bad.append(f"{name}: one-way shear along {along} at s = {s_:.0f}: {ho['tau']:.3f} > {ho['tc']:.3f}")
        if hd.De - hd.cover - hd.lay[along] <= 0:
            bad.append(f"{name}: no depth over the bars at the edge")
        spacing = d["s_l"] if along == "L" else max(d["s_b_band"], d["s_b_outer"] if d["n_b_outer"] else 0)
        if spacing > min(300.0, 3 * dd) + 1e-9:
            bad.append(f"{name}: bars along {along} at {spacing:.0f} wider than 3 d at the column face")
    t0 = (hd.D - hd.cover - hd.dia) / 2
    perimeters = [("column", t0)]
    if s["top"] == "sloped":
        a_min = min(hd.proj.values())
        perimeters += [("column", t0 + (a_min - t0) * (i + 0.37) / GRID) for i in range(GRID)]
    else:
        perimeters.append(("step", (hd.De - hd.cover - hd.dia) / 2))
    for around, t in perimeters:
        hp = hd.punch(around, t)
        if hp["tau"] > hp["allow"] * (1 + 1e-3):
            bad.append(f"{name}: punching round the {around} at t = {t:.0f}: {hp['tau']:.3f} > {hp['allow']:.3f}")
    if d["bent_ends"] and 2 * hd.cover + 12 * hd.dia > hd.De + 1e-9:
        bad.append(f"{name}: the end bends do not fit within {hd.De:.0f}")
    if hd.De < 150:
        bad.append(f"{name}: edge {hd.De:.0f} thinner than 150 (Cl. 34.1.2)")
    return bad


def least(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    """The least concrete, by the engine's own checks on entered depths: the edge is the thinnest that passes at its depth, and
    50 mm more or less at the column needs no less concrete."""
    d, q = res["data"], res["quantities"]
    bad = []
    if d["D_edge"] - 50 >= 150:
        thinner = design_footing(FootingInput(**dict(s, depth_mm=d["D"], edge_depth_mm=d["D_edge"] - 50)))
        if thinner["status"] == "ok":
            bad.append(f"{name}: an edge of {d['D_edge'] - 50:.0f} also passes at {d['D']:.0f}")
    for other in (d["D"] - 50, d["D"] + 50):
        if other < 300:
            continue
        alt = design_footing(FootingInput(**dict(s, depth_mm=other)))
        if alt["status"] == "ok" and alt["quantities"]["concrete_m3"] < q["concrete_m3"] - 1e-9:
            bad.append(f"{name}: {other:.0f} with an edge of {alt['data']['D_edge']:.0f} needs less concrete "
                       f"({alt['quantities']['concrete_m3']} < {q['concrete_m3']})")
    return 3, bad


SLOPED = dict(BASE, top="sloped")
CASES: list[tuple[str, dict]] = [
    ("sloped, the flat footing's loads", dict(top="sloped")),
    ("stepped, the flat footing's loads", dict(top="stepped")),
    ("sloped, moments both ways", dict(top="sloped", m_l_service_knm=80, m_b_service_knm=30)),
    ("stepped, moments both ways", dict(top="stepped", m_l_service_knm=80, m_b_service_knm=30)),
    ("sloped, moments, the largest pressure uniform", dict(top="sloped", m_l_service_knm=80, m_b_service_knm=30, pressure_for_design="uniform")),
    ("sloped, square column, heavy", dict(top="sloped", column_width_mm=400, column_depth_mm=400, p_service_kn=1800, sbc_kn_m2=250)),
    ("stepped, square column, heavy", dict(top="stepped", column_width_mm=400, column_depth_mm=400, p_service_kn=1800, sbc_kn_m2=250)),
    # a short plan on strong soil: the slope is steeper than 1 in 2, so top formwork is measured and the frustum of Cl. 34.4
    # meets the sloped top
    ("sloped, strong soil, steep", dict(top="sloped", sbc_kn_m2=450)),
    ("stepped, weak soil", dict(top="stepped", sbc_kn_m2=80)),
    ("sloped, Fe 500 M30, wider level top", dict(top="sloped", fy=500, fck=30, top_margin_mm=150)),
    ("sloped, depth at the column entered", dict(top="sloped", depth_mm=600)),
    ("stepped, edge entered", dict(top="stepped", edge_depth_mm=250)),
    ("stepped, both depths and the step entered", dict(top="stepped", depth_mm=700, edge_depth_mm=350, step_offset_mm=300)),
    ("stepped, long plan entered, outer bars", dict(top="stepped", length_mm=4000, width_mm=2000, column_depth_mm=600, p_service_kn=1200)),
    ("sloped, long plan entered, moment in the plane of L", dict(top="sloped", length_mm=3600, width_mm=2200, column_depth_mm=600, p_service_kn=1100,
                                                                m_l_service_knm=150)),
    # light load on strong soil: short projections that the bars develop only with end bends, which must stand within the edge
    ("stepped, short projections, bent ends", dict(top="stepped", column_width_mm=230, column_depth_mm=230, p_service_kn=300, sbc_kn_m2=400, fck=20,
                                                   exposure="mild")),
    ("sloped, mild steel M20", dict(top="sloped", fy=250, fck=20, exposure="mild")),
]

# Both depths entered: shear beyond the step (the upper step only 300 beyond the column) or across the slope fails
NOT_OK: list[tuple[str, dict, set[str]]] = [
    ("stepped, narrow upper step", dict(top="stepped", depth_mm=1000, edge_depth_mm=400, step_offset_mm=300, column_width_mm=400, column_depth_mm=400,
                                        p_service_kn=1800, sbc_kn_m2=250), {"shear_step_L", "shear_step_B"}),
    ("sloped, thin", dict(top="sloped", depth_mm=600, edge_depth_mm=200, column_width_mm=400, column_depth_mm=400, p_service_kn=1800,
                          sbc_kn_m2=250), {"shear_slope_L", "shear_slope_B", "punching_slope"}),
]


def hand_ratio(check: str, hd: Hand, d: dict) -> float:
    """The hand's demand over capacity for a check beyond the faces, at the engine's sections."""
    ap = {"L": d["as_prov_l"], "B": d["as_prov_b"]}
    kind, along = check.split("_")[0], check.split("_")[-1]
    if kind == "shear":
        return max(o["tau"] / o["tc"] for o in (hd.one_way(along, c["s"], ap[along]) for c in d["shear"][along][1:]))
    return max(p["tau"] / p["allow"] for p in (hd.punch(pn["around"], pn["t"]) for pn in d["punches"][1:]))


STOPS: list[tuple[str, dict, str]] = [
    ("level top wider than the plan", dict(top="sloped", length_mm=1200, width_mm=1100, top_margin_mm=400), "The level top"),
    ("upper step wider than the plan", dict(top="stepped", length_mm=1200, width_mm=1100, step_offset_mm=400), "The upper step"),
]


def _full_width_compression():
    """A faulty engine: the section at every cut taken at its full width, as if the top were flat."""
    original = outline_module.Outline.across

    def across(self, along, u):
        t = original(self, along, u)
        return outline_module.Tiered(t.base, t.base, t.depth, 0.0)

    outline_module.Outline.across = across
    return lambda: setattr(outline_module.Outline, "across", original)


def _punching_on_full_depth():
    """A faulty engine: punching on the depth at the column, not the least on the perimeter."""
    original = outline_module.Outline.least_height
    outline_module.Outline.least_height = lambda self, hx, hy: self.D
    return lambda: setattr(outline_module.Outline, "least_height", original)


def _frustum_unlimited():
    """A faulty engine: the frustum of Cl. 34.4 spreading as if the top were flat."""
    original = outline_module.Outline.frustum_reach
    outline_module.Outline.frustum_reach = lambda self, along, column: math.inf
    return lambda: setattr(outline_module.Outline, "frustum_reach", original)


FAULTS = [("compression on the full width", _full_width_compression), ("punching on the depth at the column", _punching_on_full_depth),
          ("frustum not kept under the top", _frustum_unlimited)]


def main() -> int:
    bad: list[str] = []
    n_values = n_least = 0
    for name, ov in CASES:
        s = dict(BASE, **ov)
        res = design_footing(FootingInput(**s))
        if res["status"] != "ok":
            failed = [i["id"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check" and not i["ok"]]
            bad.append(f"{name}: engine reports {res['status']} {res['stop_message'] or failed}")
            continue
        n, b = compare(name, s, res)
        n_values += n
        bad += b
        if s["depth_mm"] is None and s["edge_depth_mm"] is None:
            n, b = least(name, s, res)
            n_least += n
            bad += b
    steep = design_footing(FootingInput(**dict(BASE, top="sloped", sbc_kn_m2=450)))
    if steep["data"]["bearing_ratio"] >= 2.0 - 1e-9:
        bad.append("sloped, strong soil, steep: the frustum is not limited by the slope")
    for name, ov, want in NOT_OK:
        s = dict(BASE, **ov)
        res = design_footing(FootingInput(**s))
        failed = {i["id"] for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check" and not i["ok"]}
        if res["status"] != "not_ok" or not want <= failed:
            bad.append(f"{name}: engine {res['status']}, failing {sorted(failed)}, expected {sorted(want)} among them")
            continue
        n, b = compare(name, s, res)
        n_values += n
        bad += b
        hd = Hand(s, res["data"])
        for check in sorted(want):
            if hand_ratio(check, hd, res["data"]) <= 1.0:
                bad.append(f"{name}: the hand finds {check} passes")
    for name, ov, want in STOPS:
        res = design_footing(FootingInput(**dict(BASE, **ov)))
        if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
            bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
    caught = 0
    for fault, patch in FAULTS:
        undo = patch()
        try:
            found = []
            for name, ov in [c for c in CASES if c[0] in ("sloped, the flat footing's loads", "stepped, the flat footing's loads",
                                                          "sloped, strong soil, steep")]:
                s = dict(BASE, **ov)
                res = design_footing(FootingInput(**s))
                if res["status"] != "stopped":
                    found += compare(name, s, res)[1]
        finally:
            undo()
        if found:
            caught += 1
        else:
            bad.append(f"faulty engine not caught: {fault}")
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_values} values of {len(CASES)} sloped and stepped footings and {len(NOT_OK)} failing ones agree with the independent hand "
          f"check, every section passing on the hand's own grid; {n_least} least-concrete comparisons, {len(STOPS)} stop states correct; "
          f"{caught} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
