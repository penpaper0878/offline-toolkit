#!/usr/bin/env python3
"""Independent hand check of the RCC quarter-turn and open-well stair engine: two, three or four flights.

Each flight is set up here from the stair's inputs and checked by the staircase hand check (check_staircase.py), so its own
derivations hold: the flight as coordinates, the loads from the shoelace areas of a step, the open well's half load on the landings,
the statics by 1 mm strips of load, the steel by bisection. Here, besides:

  * the riser, the flights' risers, the landings' levels, the well and the stair hall on plan written out from the height for each
    layout;
  * the moments over each quarter landing's level soffit from the 1 mm strips' moment curve, its largest point found by stepping
    along it (engine: the point of zero shear or the nearer end); the bars of the larger moment outermost; the inner bars' moment
    of resistance from the stress block's equilibrium by bisection (engine: the neutral axis in closed form);
  * the waist searched again: at the engine's waist the flights and the landings pass by hand, 10 mm thinner they do not;
    where nothing passes, no waist passes by hand;
  * the schedule from each flight's coordinates, its distribution bars stopping at the landings' level soffits; the concrete and
    formwork by the shoelace formula on each flight's clipped section, the landing at the bottom of each flight after the first
    taken off.

Run:  python tests/handcheck/check_open_well_stair.py
"""

from __future__ import annotations

import math
import pathlib
import sys
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import check_staircase as cs  # noqa: E402  (the flights by hand)

from app.engineering import is456  # noqa: E402  (only to plant a fault)
from app.modules.structural.domain import open_well_stair as ow  # noqa: E402  (only to plant a fault)
from app.modules.structural.domain.open_well_stair import OpenWellStairInput, design_open_well_stair  # noqa: E402

BASE = dict(
    mark="OW1", width_mm=1200, flights=3, floor_height_mm=3000, risers=20, middle_flight_risers=4, first_flight_risers=None, tread_mm=300,
    support_width_mm=230, sides_built_in="none", waist_mm=None, finishes_kn_m2=1.0, live_load_kn_m2=3.0, unit_weight_kn_m3=25,
    step_unit_weight_kn_m3=25, load_factor=1.5, fck=25, fy=415, exposure="moderate", clear_cover_mm=None, max_aggregate_mm=20, bar_dia_mm=None,
)

# By hand for the defaults at the 160 mm waist: R = 3000 / 20 = 150; flights of 8, 4 and 8 risers, goings 2100, 900 and 2100; the well
# 900 and the stair hall 2 x 1200 + 900 = 3300 across. cos(theta) = 2 / sqrt(5) = 0.8944, w_f = 1.5 (25 x 0.16 / 0.8944 + 25 x 0.15 / 2
# + 1.0 + 3.0) = 15.521 kN/m2 and the landings at half load w_l = 1.5 (25 x 0.16 + 1.0 + 3.0) x 0.5 = 6.000 kN/m2.
# Flight 1: L = 2100 + 1200 + 230 = 3530, the flight over 2.215 m and the landing over the last 1.315 m; R_A = (15.521 x 2.215 x 2.4225
# + 6.0 x 1.315 x 0.6575) / 3.53 = 25.06 kN/m, zero shear at 25.06 / 15.521 = 1.615 m, M_u = 25.06 x 1.615 / 2 = 20.23 kN m/m.
# Flight 2: L = 1200 + 900 + 1200 + 230 = 3530, symmetric: R = (2 x 6.0 x 1.315 + 15.521 x 0.9) / 2 = 14.87 kN/m and
# M_u = 14.87 x 1.765 - 6.0 x 1.315 x 1.1075 - 15.521 x 0.45 x 0.225 = 15.94 kN m/m.
# Landing 1: tan(theta / 2) = 0.2361, flight 1's level soffit from 2215 + 300 + 160 x 0.2361 = 2552.8, where
# M = 25.06 x 2.5528 - 15.521 x 2.215 x 1.4453 - 6.0 x 0.3378^2 / 2 = 13.95; flight 2's to 1315 + 37.8 = 1352.8, where
# M = 14.87 x 1.3528 - 6.0 x 1.315 x 0.6953 - 15.521 x 0.0378^2 / 2 = 14.62: flight 2's bars outermost, flight 1's T8 @ 100 on them at
# d = 160 - 30 - 8 - 4 = 118, M_R = 0.87 x 415 x 502.7 x (118 - 0.42 x 20.16) = 19.88 kN m/m.
BASE_FLIGHTS = [dict(t=160.0, dia=8, spacing=100.0, span=3530.0, mu=20.23), dict(t=160.0, dia=8, spacing=130.0, span=3530.0, mu=15.94),
                dict(t=160.0, dia=8, spacing=100.0, span=3530.0, mu=20.23)]
BASE_LANDING_1 = dict(m=(13.95, 14.62), outer=2, d_in=118.0, mr=19.88)

# A quarter-turn stair, the defaults with two flights, at the 190 mm waist: flights of 10 and 10 risers, goings 2700; the hall
# 2700 + 1200 = 3900 each way. w_f = 1.5 (25 x 0.19 / 0.8944 + 1.875 + 4.0) = 16.778 kN/m2, w_l = 1.5 (25 x 0.19 + 4.0) x 0.5 = 6.5625.
# Flight 1: L = 2700 + 1200 + 230 = 4130, the flight over 2.815 m; R_A = (16.778 x 2.815 x 2.7225 + 6.5625 x 1.315 x 0.6575) / 4.13
# = 32.51 kN/m, zero shear at 1.9376 m, M_u = 32.51 x 1.9376 / 2 = 31.49 kN m/m, R_B = 47.23 + 8.63 - 32.51 = 23.35; flight 2 its mirror.
# Landing 1: flight 1's level soffit from 2815 + 300 + 190 x 0.2361 = 3159.9, where M = 32.51 x 3.1599 - 47.23 x 1.7524 - 6.5625 x
# 0.3449^2 / 2 = 19.57; flight 2's to 1315 + 44.9 = 1359.9, where M = 23.35 x 1.3599 - 8.630 x 0.7024 - 16.778 x 0.0449^2 / 2 = 25.68:
# flight 2's bars outermost, flight 1's T10 @ 130 on them at d = 190 - 30 - 10 - 5 = 145, x_u = 0.87 x 415 x 604.2 / (0.36 x 25 x
# 1000) = 24.24, M_R = 0.87 x 415 x 604.2 x (145 - 0.42 x 24.24) = 29.41 kN m/m.
QUARTER_FLIGHTS = [dict(t=190.0, dia=10, spacing=130.0, span=4130.0, mu=31.49)] * 2
QUARTER_LANDING_1 = dict(m=(19.57, 25.68), outer=2, d_in=145.0, mr=29.41)
# Four flights round a well, the defaults with four, at the 190 mm waist: flights of 6, 4, 6 and 4 risers (n_1 = (20 - 8) / 2), goings
# 1500, 900, 1500 and 900; the well 900 by 1500, the hall 3300 by 2 x 1200 + 1500 = 3900. Flight 3, with a landing at each end:
# L = 1200 + 1500 + 1200 + 230 = 4130, R = (2 x 6.5625 x 1.315 + 16.778 x 1.5) / 2 = 21.21, M_u = 21.21 x 2.065 - 8.630 x 1.4075 -
# 16.778 x 0.75 x 0.375 = 26.94. Flight 4, from landing 3 to the beam: L = 1200 + 900 + 230 = 2330, R_B = (16.778 x 1.015 x 1.8225
# + 8.630 x 0.6575) / 2.33 = 15.76 at the beam, zero shear 15.76 / 16.778 = 0.939 m from it, M_u = 15.76 x 0.939 / 2 = 7.40.
# Landing 3: flight 3's bars outermost, flight 4's T8 @ 220 on them at d = 190 - 30 - 10 - 4 = 146.
FOUR_FLIGHTS = [dict(t=190.0, dia=8, spacing=190.0, span=2930.0, mu=13.86), dict(t=190.0, dia=8, spacing=150.0, span=3530.0, mu=17.30),
                dict(t=190.0, dia=10, spacing=150.0, span=4130.0, mu=26.94), dict(t=190.0, dia=8, spacing=220.0, span=2330.0, mu=7.40)]
FOUR_LANDING_3 = dict(outer=3, d_in=146.0)
WORKED = [("base", {}, BASE_FLIGHTS, 1, BASE_LANDING_1), ("quarter-turn", dict(flights=2), QUARTER_FLIGHTS, 1, QUARTER_LANDING_1),
          ("four flights", dict(flights=4), FOUR_FLIGHTS, 3, FOUR_LANDING_3)]

CASES: list[tuple[str, dict] | tuple[str, dict, set[str]]] = [
    ("outer sides built in", dict(sides_built_in="outer")),
    ("odd number of risers", dict(risers=21)),
    ("more risers in the first flight", dict(first_flight_risers=10)),
    ("the third flight longer", dict(first_flight_risers=6)),
    ("a narrow well", dict(middle_flight_risers=2, risers=22)),
    ("a wide well", dict(middle_flight_risers=7)),
    ("wide flights", dict(width_mm=1800)),
    ("narrow flights", dict(width_mm=900)),
    ("a tall storey", dict(floor_height_mm=4200, risers=26, middle_flight_risers=6)),
    ("a low stair", dict(floor_height_mm=1050, risers=7, middle_flight_risers=3)),
    ("steep stair", dict(floor_height_mm=3200, risers=18, tread_mm=250)),
    ("outside the comfort range", dict(floor_height_mm=2000, risers=20, tread_mm=250)),
    ("Fe500 M30", dict(fy=500, fck=30)),
    ("Fe250 M20, mild", dict(fy=250, fck=20, exposure="mild")),
    ("heavy loads", dict(live_load_kn_m2=5.0, finishes_kn_m2=1.5)),
    ("brick steps", dict(step_unit_weight_kn_m3=20)),
    ("waist entered", dict(waist_mm=200)),
    ("waist entered too thin", dict(waist_mm=130), {"f1_deflection", "f2_deflection", "f3_deflection"}),
    ("T12 bars entered", dict(bar_dia_mm=12)),
    ("T10 bars entered", dict(bar_dia_mm=10)),
    ("bars bent up at narrow supports", dict(bar_dia_mm=12, support_width_mm=180)),
    ("supports too narrow to anchor T12 bars", dict(bar_dia_mm=12, support_width_mm=150),
     {"f1_anchor_bottom", "f1_anchor_top", "f2_anchor_bottom", "f2_anchor_top", "f3_anchor_bottom", "f3_anchor_top"}),
    ("severe exposure, cover entered", dict(exposure="severe", fck=30, clear_cover_mm=50)),
    ("grade below the exposure's", dict(exposure="severe"), {"grade"}),
    ("a three-riser middle flight: landing 1's crossing sets the waist (200, the flights alone 180)", dict(middle_flight_risers=3)),
    ("T10 bars entered round a three-riser middle flight", dict(middle_flight_risers=3, bar_dia_mm=10)),
    ("the inner bars in landing 1 too weak at the waist entered", dict(middle_flight_risers=3, bar_dia_mm=10, waist_mm=170), {"l1_inner"}),
    # a quarter-turn stair: two flights at right angles at one quarter landing
    ("a quarter-turn stair", dict(flights=2)),
    ("a quarter-turn stair, the first flight longer", dict(flights=2, first_flight_risers=13)),
    ("a quarter-turn stair, the second flight longer", dict(flights=2, first_flight_risers=4)),
    ("a quarter-turn stair, its outer sides built in", dict(flights=2, sides_built_in="outer")),
    ("a quarter-turn stair, odd number of risers, Fe500", dict(flights=2, risers=19, fy=500)),
    ("a low quarter-turn stair", dict(flights=2, floor_height_mm=1050, risers=7)),
    ("a quarter-turn stair, T12 bars entered", dict(flights=2, bar_dia_mm=12)),
    ("a quarter-turn stair, the waist entered too thin", dict(flights=2, waist_mm=150), {"f1_deflection", "f2_deflection"}),
    # four flights round a well
    ("four flights round a well", dict(flights=4)),
    ("four flights, 24 risers", dict(flights=4, risers=24)),
    ("four flights round a narrow well", dict(flights=4, risers=22, middle_flight_risers=2)),
    ("four flights, the last as long as the hall allows", dict(flights=4, first_flight_risers=4)),
    ("four flights, their outer sides built in", dict(flights=4, sides_built_in="outer")),
    ("four narrow flights, M30", dict(flights=4, width_mm=900, fck=30)),
    ("four flights, heavy loads", dict(flights=4, risers=24, live_load_kn_m2=5.0, finishes_kn_m2=1.5)),
    ("four flights, T10 bars entered", dict(flights=4, bar_dia_mm=10)),
]

STOPS: list[tuple[str, dict, str]] = [
    ("the waist entered far too thin", dict(waist_mm=100, width_mm=2400, live_load_kn_m2=10), "Flight 1: at a waist of 100 mm no bar size"),
    ("a stair no waist can carry", dict(floor_height_mm=6000, risers=40, middle_flight_risers=2, width_mm=3000, live_load_kn_m2=20),
     "Flight 1: at a waist of 400 mm no bar size"),
    ("a middle flight no waist can carry", dict(floor_height_mm=6000, risers=40, middle_flight_risers=20, first_flight_risers=10, width_mm=3000,
                                               live_load_kn_m2=20), "Flight 2: at a waist of 400 mm no bar size"),
    ("a quarter-turn stair no waist can carry", dict(flights=2, floor_height_mm=6000, risers=40, width_mm=3000, live_load_kn_m2=20),
     "Flight 1: at a waist of 400 mm no bar size"),
    ("a third flight of four no waist can carry", dict(flights=4, floor_height_mm=6000, risers=40, middle_flight_risers=2, first_flight_risers=17,
                                                      width_mm=3000, live_load_kn_m2=20), "Flight 1: at a waist of 400 mm no bar size"),
]

FLIGHT_KEYS = ("width_mm", "tread_mm", "support_width_mm", "waist_mm", "finishes_kn_m2", "live_load_kn_m2", "unit_weight_kn_m3",
               "step_unit_weight_kn_m3", "load_factor", "fck", "fy", "exposure", "clear_cover_mm", "max_aggregate_mm", "bar_dia_mm")


def risers_of(s: dict) -> list[int]:
    """Two flights: the first half, the odd one in it, and the rest. Three: n_2 between the landings, the first half of the rest. Four:
    n_2 across the hall, the first and third alike, half of what n_2 twice leaves, and the rest the fourth."""
    n, n2, first = s["risers"], s["middle_flight_risers"], s["first_flight_risers"]
    if s["flights"] == 2:
        n1 = first if first is not None else (n + 1) // 2
        return [n1, n - n1]
    if s["flights"] == 3:
        n1 = first if first is not None else (n - n2 + 1) // 2
        return [n1, n2, n - n1 - n2]
    n1 = first if first is not None else (n - 2 * n2 + 1) // 2
    return [n1, n2, n1, n - 2 * n1 - n2]


def flights_of(s: dict) -> list[dict]:
    """The flights as the staircase hand check reads them: R = H / n; flight 1 from the beam at the floor with landing 1 at its top,
    each flight after it from the landing before it, to the next landing or, the last, to the beam at the upper floor; each landing
    W long, at half load."""
    W = s["width_mm"]
    common = dict({k: s[k] for k in FLIGHT_KEYS}, mark="", riser_mm=s["floor_height_mm"] / s["risers"], support="landings_along", open_well=True,
                  sides_built_in="one" if s["sides_built_in"] == "outer" else "none")
    ns = risers_of(s)
    last = len(ns)
    return [dict(common, risers=n, landing_bottom_mm=0.0 if k == 1 else W, landing_top_mm=0.0 if k == last else W) for k, n in enumerate(ns, 1)]


def hall(s: dict, goings: list[float]) -> tuple[float | None, float, float]:
    """The well's width and the stair hall's breadth and length on plan, as the flights turn: two at right angles, a landing and a
    going each way; three, two flights and the well across, the longer going and a landing along; four, two flights and the well
    across, two landings and flight 1's going along."""
    W = s["width_mm"]
    if s["flights"] == 2:
        return None, W + goings[1], goings[0] + W
    if s["flights"] == 3:
        return goings[1], 2 * W + goings[1], max(goings[0], goings[2]) + W
    return goings[1], 2 * W + goings[1], 2 * W + goings[0]


def moment_curve(h: dict) -> tuple[float, list[float]]:
    """The flight's moment at the ends of 1 mm strips (or a little more), from the area of the shear."""
    f = h["f"]
    L = f["L"]
    N = math.ceil(L - 1e-9)
    step = L / N
    M, V = [0.0], h["ra"]
    for i in range(N):
        xm = (i + 0.5) * step
        w = h["w_f"] if next(k for a, b, k in f["segs"] if a - 1e-9 <= xm <= b + 1e-9) == "f" else h["w_l"]
        V2 = V - w * step / 1000
        M.append(M[-1] + (V + V2) / 2 * step / 1000)
        V = V2
    return step, M


def largest(h: dict, lo: float, hi: float) -> float:
    """The largest moment over [lo, hi] mm, by stepping along the curve; the ends interpolated."""
    step, M = moment_curve(h)

    def at(x: float) -> float:
        i = min(int(x / step), len(M) - 2)
        return M[i] + (M[i + 1] - M[i]) * (x - i * step) / step

    inside = [M[i] for i in range(len(M)) if lo <= i * step <= hi]
    return max([at(lo), at(hi)] + inside)


def resistance(fck: float, fy: float, as_: float, d: float) -> float:
    """M_R of a singly reinforced metre strip: the neutral axis from 0.36 fck b x = 0.87 fy A_s by bisection, not deeper than where
    the steel's strain is 0.87 fy / E_s + 0.002 when the concrete's is 0.0035 (Cl. 38.1(f))."""
    lo, hi = 0.0, d
    for _ in range(200):
        x = (lo + hi) / 2
        lo, hi = (x, hi) if 0.36 * fck * 1000 * x < 0.87 * fy * as_ else (lo, x)
    x = min((lo + hi) / 2, 0.0035 / (0.0035 + 0.002 + 0.87 * fy / 200000) * d)
    return 0.36 * fck * 1000 * x * (d - 0.42 * x) / 1e6


def landing(s: dict, hs: list[dict], j: int) -> dict:
    """Quarter landing j: the moments of flights j and j + 1 over its level soffit; the larger's bars outermost (flight j + 1's on a
    tie); the inner bars' resistance at their depth; the mains as each other's distribution bars."""
    sks = flights_of(s)
    a, b = hs[j - 1], hs[j]
    t = a["f"]["t"]
    fa, fb = cs.flight(sks[j - 1], t), cs.flight(sks[j], t)
    m_a, m_b = largest(a, fa["sk2"], fa["L"]), largest(b, 0.0, fb["sk1"])
    outer = j + 1 if m_b >= m_a else j
    o, i = (b, a) if outer == j + 1 else (a, b)
    m_in = m_a if i is a else m_b
    d_in = t - a["c"] - o["dia"] - i["dia"] / 2
    mr = resistance(float(s["fck"]), float(s["fy"]), i["as_prov"], d_in)
    as_min = (0.0015 if s["fy"] <= 250 else 0.0012) * 1000 * t
    as_dist = min(a["as_prov"], b["as_prov"])
    s_dist = max(a["spacing"], b["spacing"])
    s_max_dist = min(5 * d_in, 450.0)
    return dict(m=(m_a, m_b), outer=outer, d_in=d_in, m_in=m_in, mr=mr, as_in=i["as_prov"], as_min=as_min, as_dist=as_dist, s_dist=s_dist,
                s_max_dist=s_max_dist, verdicts={f"l{j}_inner": m_in <= mr + 1e-9, f"l{j}_dist": as_min <= as_dist + 1e-6,
                                                  f"l{j}_s_dist": s_dist <= s_max_dist + 1e-9})


def joint(s: dict, t: float) -> list[dict | None]:
    return [cs.pass_a(sk, t) for sk in flights_of(s)]


def joint_passes(s: dict, hs: list[dict | None]) -> bool:
    if not all(cs.passes(h) for h in hs):
        return False
    full = [h for h in hs if h is not None]
    return all(all(landing(s, full, j)["verdicts"].values()) for j in range(1, len(full)))


# ---------------------------------------------------------------------------------------------------------------- comparison

def compare(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    d = res["data"]
    bad: list[str] = []
    n = 0

    def same(what: str, ev: float, hv: float, tol: float = 1e-4) -> None:
        nonlocal n
        n += 1
        if not (abs(ev - hv) <= tol * max(abs(hv), 1e-9) + 1e-6):
            bad.append(f"{name}: {what} engine {ev} hand {hv:.6g}")

    items = [i for sec in res["sheet"]["sections"] for i in sec["items"] if i["kind"] == "check"]
    flags = res["sheet"]["flags"]
    hs = []
    for k, (sk, dk) in enumerate(zip(flights_of(s), d["flights"], strict=True), 1):
        own = [dict(i, id=i["id"][3:]) for i in items if i["id"].startswith(f"f{k}_")] + [i for i in items if i["id"] in ("grade", "cover")]
        mine = [fl for fl in flags if not fl["message"].startswith("Flight ") or fl["message"].startswith(f"Flight {k}:")]
        m, b = cs.compare(f"{name}, flight {k}", sk, {"data": dk, "sheet": {"sections": [{"items": own}], "flags": mine}})
        n += m
        bad += b
        h = cs.hand(sk, dk["t"], dk["dia"], dk["spacing"])
        if h is None:
            return n, bad
        hs.append(h)
    sks = flights_of(s)
    t = d["t"]
    n += 1
    if not all(dk["t"] == t for dk in d["flights"]):
        bad.append(f"{name}: the flights' waists differ")
    same("riser", d["riser"], sks[0]["riser_mm"])
    n += 1
    if d["risers_of_flights"] != [sk["risers"] for sk in sks]:
        bad.append(f"{name}: flights engine {d['risers_of_flights']} hand {[sk['risers'] for sk in sks]}")
    R = sks[0]["riser_mm"]
    n += 1
    if len(d["levels"]) != len(sks) - 1 or len(d["landings"]) != len(sks) - 1:
        bad.append(f"{name}: {len(d['levels'])} levels and {len(d['landings'])} landings for {len(sks)} flights")
        return n, bad
    for j in range(1, len(sks)):
        same(f"landing {j}'s level", d["levels"][j - 1], sum(sk["risers"] for sk in sks[:j]) * R)
    goings = [(sk["risers"] - 1) * s["tread_mm"] for sk in sks]
    well, breadth, length = hall(s, goings)
    n += 1
    if (d["well"] is None) != (well is None) or (well is not None and abs(d["well"] - well) > 1e-6):
        bad.append(f"{name}: well engine {d['well']} hand {well}")
    same("breadth", d["breadth"], breadth)
    same("length", d["length"], length)
    checks = {i["id"]: i["ok"] for i in items}
    for j in range(1, len(sks)):
        x, e = landing(s, hs, j), d["landings"][j - 1]
        for key in ("d_in", "m_in", "mr", "as_in", "as_min", "as_dist", "s_dist", "s_max_dist"):
            same(f"landing {j} {key}", e[key], x[key])
        same(f"landing {j} M_a", e["m"][0], x["m"][0])
        same(f"landing {j} M_b", e["m"][1], x["m"][1])
        n += 1
        if e["outer"] != x["outer"]:
            bad.append(f"{name}: landing {j} outermost engine flight {e['outer']} hand flight {x['outer']}")
        for key, v in x["verdicts"].items():
            n += 1
            if checks.get(key) != v:
                bad.append(f"{name}: check {key} engine {checks.get(key)} hand {v}")
    # flags
    messages = [fl["message"] for fl in flags]
    n += 1
    beams = next((m for m in messages if m.startswith("Design the beams at the floors")), "")
    if not all(f"{v:.2f}" in beams for h in hs for v in (h["ra"], h["rb"])):
        bad.append(f"{name}: the reactions in the supports' flag: {beams}")
    return n, bad


def take_off(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    """The schedule and the quantities from the flights' coordinates."""
    d = res["data"]
    t = d["t"]
    sks = flights_of(s)
    hs = [cs.hand(sk, dk["t"], dk["dia"], dk["spacing"]) for sk, dk in zip(sks, d["flights"], strict=True)]
    want: list[tuple[int, int, float]] = []
    fs = [cs.flight(sk, t) for sk in sks]
    for sk, dk, h, f in zip(sks, d["flights"], hs, fs, strict=True):
        assert h is not None
        shared = ({"bottom": f["sk1"] - f["xs"]} if f["sk1"] is not None else {}) | ({"top": f["xe"] - f["sk2"]} if f["sk2"] is not None else {})
        want += cs.flight_bars(sk, dk, h, shared, shared_top=False)
    got = [(it["dia"], it["count"], it["cutting_length_mm"]) for it in res["bbs"]["items"]]
    bad: list[str] = []
    if got != want:
        bad.append(f"{name}: schedule engine {got} hand {want}")
    weight = sum(nb * length / 1000 * cs.STEEL * cs.area_of(db) * 1e-6 for db, nb, length in want)
    q = res["quantities"]
    figures = 0
    for what, ev, hv, tol, dp in (("steel", res["bbs"]["total_weight_kg"], weight, 1e-3, 0.005), ("steel kg", q["steel_kg"], weight, 1e-3, 0.05)):
        figures += 1
        if abs(ev - hv) > tol * hv + dp:
            bad.append(f"{name}: {what} engine {ev} hand {hv:.3f}")
    assert hs[0] is not None
    W, ns = s["width_mm"], hs[0]["ns"]
    B = W + 110 * ns
    concrete = formwork = 0.0
    last = len(fs)
    for k, f in enumerate(fs, 1):
        a0, a1 = f["faces"]
        concrete += cs.shoelace(cs.clip(f["outline"], a0, a1)) * B
        formwork += cs.length_on(f["soffit_line"], a0, a1) * W + f["n"] * f["R"] * W
        lo, hi = (a0 if k == 1 else f["x1"]), (a1 if k == last else f["x2"])
        formwork += (2 - ns) * cs.shoelace(cs.clip(f["outline"], lo, hi))
        if k > 1:  # the landing at its bottom, measured with the flight spanning on to it, and the built-in strip beside it
            concrete -= cs.shoelace(cs.clip(f["outline"], a0, f["x1"])) * B
            formwork -= (f["x1"] - a0) * W
        if k < last:  # the built-in strip beside the landing at its top lies over the wall carrying the next flight's end
            concrete -= cs.shoelace(cs.clip(f["outline"], f["x2"], a1)) * (B - W)
    for what, ev, hv in (("concrete", q["concrete_m3"], concrete * 1e-9), ("formwork", q["formwork_m2"], formwork * 1e-6)):
        figures += 1
        if abs(ev - hv) > 0.0006 + 1e-9:
            bad.append(f"{name}: {what} engine {ev} hand {hv:.4f}")
    return len(want) + figures, bad


def minimal(name: str, s: dict, res: dict) -> tuple[int, list[str]]:
    """The engine's waist is the one the rules give."""
    d = res["data"]
    t, bad = d["t"], []
    if s["waist_mm"] is not None:
        if d["how"] != "entered":
            bad.append(f"{name}: the waist entered, the engine says {d['how']}")
        return 1, bad
    if d["how"] == "least":
        hs = joint(s, t)
        if not joint_passes(s, hs):
            bad.append(f"{name}: at the engine's waist of {t} the stair does not pass by hand")
            return 1, bad
        for k, (h, dk) in enumerate(zip(hs, d["flights"], strict=True), 1):
            assert h is not None
            near = {cs.spacing_for(h["as_req"] * (1 + e), h["dia"], h["s_max"]) for e in (-cs.AS_TOL, 0.0, cs.AS_TOL)}
            if h["dia"] != dk["dia"] or dk["spacing"] not in near:
                bad.append(f"{name}: flight {k} at t = {t}: T{h['dia']} @ {h['s_area']} by hand, engine T{dk['dia']} @ {dk['spacing']}")
        thinner = joint(s, t - 10) if t - 10 >= 100 else None
        if thinner is not None and joint_passes(s, thinner) and not any(cs.borderline(h) for h in thinner if h is not None):
            bad.append(f"{name}: a waist of {t - 10} passes by hand")
    elif any(joint_passes(s, joint(s, 100 + 10 * i)) for i in range(31)):
        bad.append(f"{name}: a waist passes by hand, but the engine found none")
    return 2, bad


OW = "app.modules.structural.domain.open_well_stair"
_capacity = is456.moment_capacity
_crossing_of = ow.crossing_of


FAULTS = [
    ("the landings at full load", "app.modules.structural.domain.staircase.OPEN_WELL_SHARE", 1.0, "base"),
    ("the flight's largest moment taken for the landing's", f"{OW}.landing_moment", lambda an, lo, hi: (an.mu, an.x0 * 1000.0), "base"),
    ("the inner bars at the outer bars' depth", f"{OW}.is456.moment_capacity",
     lambda fck, fy, b, d, ast, asc, dc: _capacity(fck, fy, b, d + 8.0, ast, asc, dc), "base"),
    ("the other flight's bars left out of the distribution count", f"{OW}_detailing.level_soffits", lambda g: {}, "base"),
    ("the bars crossing in landings 1 and 2 only, as of three flights", f"{OW}.crossings",
     lambda inp, trials: [_crossing_of(inp, j, trials) for j in (1, 2)], "four flights round a well"),
]


def main() -> int:
    bad: list[str] = []
    defaults = OpenWellStairInput().model_dump()
    if defaults != BASE:
        bad.append(f"engine defaults differ from BASE: { {k: (defaults.get(k), BASE.get(k)) for k in set(defaults) | set(BASE) if defaults.get(k) != BASE.get(k)} }")
    worked = 0
    for label, ov, flights, j, want_landing in WORKED:
        res = design_open_well_stair(OpenWellStairInput(**dict(BASE, **ov)))
        for k, (fd, want) in enumerate(zip(res["data"]["flights"], flights, strict=True), 1):
            for key, v in want.items():
                worked += 1
                if abs(fd[key] - v) > (0.005 if key == "mu" else 1e-9):
                    bad.append(f"{label}: flight {k} {key} engine {fd[key]} worked {v}")
        lj = res["data"]["landings"][j - 1]
        for key, v in want_landing.items():
            worked += 1
            got = tuple(lj[key]) if key == "m" else lj[key]
            if (key == "m" and any(abs(a - b) > 0.006 for a, b in zip(got, v, strict=True))) or (key != "m" and abs(got - v) > 0.006):
                bad.append(f"{label}: landing {j} {key} engine {got} worked {v}")
    base = design_open_well_stair(OpenWellStairInput(**BASE))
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
        res = design_open_well_stair(OpenWellStairInput(**s))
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
        warned = any("does not pass every check" in fl["message"] or "passes every check in the flights" in fl["message"] for fl in res["sheet"]["flags"])
        if warned != bool(failed - {"grade", "cover"}):
            bad.append(f"{name}: the warning that the stair does not pass {'given' if warned else 'missing'}")
    for name, ov, want in STOPS:
        res = design_open_well_stair(OpenWellStairInput(**dict(BASE, **ov)))
        if res["status"] != "stopped" or not (res["stop_message"] or "").startswith(want):
            bad.append(f"stop '{name}': got {res['status']} / {res['stop_message']}")
    caught = 0
    for label, target, replacement, case in FAULTS:
        s = dict(BASE, **(next(c[1] for c in CASES if c[0] == case) if case != "base" else {}))
        with mock.patch(target, replacement):
            res = design_open_well_stair(OpenWellStairInput(**s))
        if res["status"] == "stopped":
            b = ["stopped"]
        else:
            b = compare(label, s, res)[1] + take_off(label, s, res)[1]
        if b:
            caught += 1
        else:
            bad.append(f"faulty engine not caught: {label}")
    from app.modules.structural.domain import staircase
    assert staircase.OPEN_WELL_SHARE == 0.5  # the patches are undone
    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_base + n_take + n_min + worked} results agree with the independent hand check; {n_cases} values of "
          f"{len(CASES)} alternative-input cases and {len(STOPS)} stop states correct; {caught} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
