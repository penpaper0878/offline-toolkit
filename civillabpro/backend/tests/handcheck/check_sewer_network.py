#!/usr/bin/env python3
"""Independent hand check of the sewer network (SEW-001), by other routes than the engine's:

  * each reach's population, length of sewer and other flows summed over the set of reaches above it, found by walking up the
    network from the reach (the engine carries running sums down it in order); the peak factor from its own table of population
    bands; the average, the infiltration and the peaks of the design year and the first;
  * a pipe part full by the half angle from the vertical, phi = arccos(1 - 2y): the wet area (D^2/4)(phi - sin phi cos phi), the wet
    perimeter D phi, the velocity q / A and Manning's conveyance A R^(2/3) / n (the engine works in fractions of the full bore by the
    central angle); the depth of the greatest discharge from its condition 5 phi sin^2 phi = phi - sin phi cos phi; the depth that
    carries a flow and the depth of a wet area by a safeguarded Newton's method (the engine bisects);
  * whether a bore fits from the velocity at the greatest depth of flow, q / A(y_max) against the greatest velocity (the engine
    compares slopes); the slope that fills a bore to a depth and the slope that gives a velocity from the geometry;
  * the reaches designed by recursion up the network from each reach asked for (the engine designs them from the heads down in
    order), each by the rule in its own terms, the slope found by a search over whole numbers N for 1 in N (the engine rounds);
  * the design then shown to keep its rules: each reach's depth and velocity at its peaks, its self-cleansing velocities unless it
    is flushed, and the cover at both its ends;
  * the inverts, covers, drops and depths at the manholes, their kinds and the drop connections;
  * the main sewer walked up from the outfall of the greatest flow by the arriving reach of the greatest flow, the longer sewer
    above it and then the first entered; its distances and the longitudinal section's points;
  * the tables, the checks, the status, the key results, the offered figures and the notes.

Cases: the worked example; the inverts matched with a fall through each manhole; the infiltration as a share of the flow; a peak
factor entered; plastic pipes; Manning's n entered; a zone ten times as large (peak factors 2.5 and 2.25); a town of eight lakh (2.0,
large bores); reaches longer than the spacing of manholes; a bore entered larger than designed; a bore entered smaller than the one
arriving; a bore entered too small to carry the flow; flat ground, the sewers deeper than allowed; two outfalls; other flows; a
design period too short; steep ground, the velocity held to 2 m/s; text IDs and reaches entered from the outfall up; a small zone,
every reach flushed; a least bore of 150 mm; bores offered of a maker's own sizes; self-cleansing sought up to 1 in 50; the first
year's population the design year's; a reach carrying another flow only; a greater cover; higher self-cleansing velocities; a depth
of flow of half the bore; a zone just past a step of the peak factor, the present peak the greater.

Run:  python tests/handcheck/check_sewer_network.py
"""

from __future__ import annotations

import copy
import math
import pathlib
import sys
from functools import cache

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from app.modules.sewerage.domain.network import SewerNetworkInput, design_sewer_network  # noqa: E402

PERIOD = 30  # years, the sewers
N_BY_MATERIAL = {"rcc": 0.013, "vitrified_clay": 0.013, "plastic": 0.011}
BANDS = ((20_000, 3.0), (50_000, 2.5), (750_000, 2.25))  # the peak factor up to each population; 2.0 above
SPACING = ((300, 30.0), (600, 75.0), (900, 90.0), (1200, 120.0), (1500, 250.0))  # m, the greatest spacing of manholes; 300 above
DROP = 0.6  # m: a drop connection beyond it
DAY = 86_400.0
TOL = 1e-9


# ---- a pipe part full, by the half angle from the vertical ---------------------------------------------------------------------------


def wet_area(d: float, phi: float) -> float:
    return d * d / 4.0 * (phi - math.sin(phi) * math.cos(phi))


def wet_area_rate(d: float, phi: float) -> float:
    """dA / dphi = (D^2 / 2) sin^2 phi."""
    return d * d / 2.0 * math.sin(phi) ** 2


def conveyance(d: float, phi: float, n: float) -> float:
    """q / S^(1/2) = A R^(2/3) / n, R = A / (D phi)."""
    a = wet_area(d, phi)
    return a * (a / (d * phi)) ** (2.0 / 3.0) / n


def conveyance_rate(d: float, phi: float, n: float) -> float:
    """d(A^(5/3) P^(-2/3)) / dphi / n with P = D phi."""
    a, p = wet_area(d, phi), d * phi
    return ((5.0 / 3.0) * a ** (2.0 / 3.0) * wet_area_rate(d, phi) * p ** (-2.0 / 3.0)
            - (2.0 / 3.0) * a ** (5.0 / 3.0) * p ** (-5.0 / 3.0) * d) / n


def newton(f, df, lo: float, hi: float) -> float:
    """The root of a monotonic f between lo and hi by Newton's method, a bisection where a step leaves the bracket."""
    f_lo = f(lo)
    x = 0.5 * (lo + hi)
    for _ in range(300):
        fx = f(x)
        if fx == 0.0:
            return x
        if (fx < 0.0) == (f_lo < 0.0):
            lo, f_lo = x, fx
        else:
            hi = x
        slope = df(x)
        nx = x - fx / slope if slope != 0.0 else 0.5 * (lo + hi)
        if not lo < nx < hi:
            nx = 0.5 * (lo + hi)
        if abs(nx - x) <= 1e-16 * max(1.0, abs(x)) or hi - lo <= 1e-16:
            return nx
        x = nx
    return x


def half_angle(y: float) -> float:
    return math.acos(1.0 - 2.0 * y)


def depth_ratio(phi: float) -> float:
    return (1.0 - math.cos(phi)) / 2.0


# The discharge is greatest where d(A^(5/3) P^(-2/3)) = 0: 5 A' P = 2 A P', so 5 phi sin^2 phi = phi - sin phi cos phi
PHI_PEAK = newton(lambda p: 5 * p * math.sin(p) ** 2 - p + math.sin(p) * math.cos(p),
                  lambda p: 5 * math.sin(p) ** 2 + 5 * p * math.sin(2 * p) - 1 + math.cos(2 * p), math.pi / 2, math.pi)


def flow_at(q: float, d: float, s: float, n: float) -> tuple[float, float] | None:
    """The depth ratio and the velocity of a flow q at a slope s; None where it would surcharge."""
    k = q / math.sqrt(s)
    if k > conveyance(d, PHI_PEAK, n) * (1.0 + 1e-12):
        return None
    phi = newton(lambda p: conveyance(d, p, n) - k, lambda p: conveyance_rate(d, p, n), 1e-9, PHI_PEAK)
    return depth_ratio(phi), q / wet_area(d, phi)


def slope_filling(q: float, d: float, n: float, y: float) -> float:
    """The slope at which q fills the bore to the depth ratio y."""
    return (q / conveyance(d, half_angle(y), n)) ** 2


def slope_for_velocity(q: float, d: float, n: float, v: float) -> float | None:
    """The slope at which q runs at the velocity v: its wet area q / v gives the depth and the hydraulic radius; None where that
    area is beyond the one of the greatest discharge."""
    a = q / v
    if a > wet_area(d, PHI_PEAK):
        return None
    phi = newton(lambda p: wet_area(d, p) - a, lambda p: wet_area_rate(d, p), 1e-9, math.pi)
    r = a / (d * phi)
    return (v * n / r ** (2.0 / 3.0)) ** 2


def whole_slope(s: float, lo: float, hi: float) -> float:
    """1 in a whole number: the flattest at or steeper than s within hi, else the steepest at or flatter than s within lo, else s."""
    if s >= 0.5:
        return s
    big = int(1.0 / s) + 3
    for n_ in range(big, 0, -1):  # from flatter than s, the first 1 in N at or steeper than s
        if 1.0 / n_ >= s * (1.0 - 1e-9):
            if 1.0 / n_ <= hi * (1.0 + 1e-9):
                return 1.0 / n_
            break
    for n_ in range(1, big + 1):  # from the steepest, the first 1 in N at or flatter than s
        if 1.0 / n_ <= s * (1.0 + 1e-9):
            return 1.0 / n_ if 1.0 / n_ >= lo * (1.0 - 1e-9) else s
    return s


def factor(p: float, entered: float | None) -> float | None:
    if p <= 0:
        return None
    if entered is not None:
        return entered
    return next((f for upto, f in BANDS if p <= upto), 2.0)


def spacing(bore: float) -> float:
    return next((sp for upto, sp in SPACING if bore <= upto), 300.0)


# ---- the network by hand ----------------------------------------------------------------------------------------------------------


def hand(inp: SewerNetworkInput) -> dict:
    rs = inp.reaches
    labels = [r.reach_id or str(k) for k, r in enumerate(rs, 1)]
    ground = {m.manhole: m.ground_m for m in inp.manholes}
    into: dict[str, list[int]] = {m.manhole: [] for m in inp.manholes}
    out: dict[str, int] = {}
    for k, r in enumerate(rs):
        into[r.to_mh].append(k)
        out[r.from_mh] = k

    @cache
    def above(k: int) -> frozenset[int]:
        """The reach and every reach above it."""
        s = {k}
        for j in into[rs[k].from_mh]:
            s |= above(j)
        return frozenset(s)

    m_ = len(rs)
    served = [sum(rs[j].population for j in above(k)) for k in range(m_)]
    length_up = [sum(rs[j].length_m for j in above(k)) for k in range(m_)]
    other = [sum(rs[j].flow_lps or 0.0 for j in above(k)) for k in range(m_)]
    q = inp.water_supply_lpcd * inp.return_pct / 100.0
    pf = [factor(p, inp.peak_factor) for p in served]
    avg = [p * q / DAY for p in served]
    p0 = [p * inp.present_pct / 100.0 for p in served]
    pf0 = [factor(p, inp.peak_factor) for p in p0]
    avg0 = [p * q / DAY for p in p0]
    if inp.infiltration == "length":
        inf = [inp.infiltration_lkmd * L / 1000.0 / DAY for L in length_up]
    else:
        inf = [inp.infiltration_pct / 100.0 * a for a in avg]
    design = [(f or 0.0) * a + i + o for f, a, i, o in zip(pf, avg, inf, other, strict=True)]
    present = [(f or 0.0) * a + i + o for f, a, i, o in zip(pf0, avg0, inf, other, strict=True)]

    n = N_BY_MATERIAL[inp.material] if inp.manning_n is None else inp.manning_n
    offered = [b.bore_mm for b in inp.bores]
    laid: dict[int, dict] = {}

    def lay(k: int) -> dict:
        if k in laid:
            return laid[k]
        r = rs[k]
        arriving = [lay(j) for j in into[r.from_mh]]
        qd, q0 = design[k] / 1000.0, present[k] / 1000.0
        qt = max(qd, q0)
        if r.bore_mm is not None:
            allowed = [r.bore_mm]
        else:
            floor = max([inp.least_bore_mm] + [a["bore"] for a in arriving])
            allowed = [b for b in offered if b >= floor - 1e-9] or [offered[-1]]

        def trial(b: float) -> dict:
            d = b / 1000.0
            tops = [ground[r.from_mh] - inp.cover_m - d]
            for a in arriving:
                step = min(0.0, a["bore"] / 1000.0 - d) if inp.match == "crowns" else 0.0
                tops.append(a["invert_down"] + step - inp.fall_mm / 1000.0)
            top = min(tops)
            v_d = slope_for_velocity(qd, d, n, inp.v_design) or 0.0
            v_0 = slope_for_velocity(q0, d, n, inp.v_present) or 0.0
            s_self = max(v_d, v_0)
            return {"bore": b, "top": top, "s_cap": slope_filling(qt, d, n, inp.depth_ratio),
                    "s_hi": slope_for_velocity(qt, d, n, inp.v_max),
                    "fits": qt / wet_area(d, half_angle(inp.depth_ratio)) <= inp.v_max * (1.0 + 1e-9),
                    "s_cover": (top - (ground[r.to_mh] - inp.cover_m - d)) / r.length_m, "s_self": s_self,
                    "s_seek": min(s_self, 1.0 / inp.flush_one_in)}

        trials = [trial(b) for b in allowed]
        good = [t for t in trials if t["fits"]]
        pick = next((t for t in good if t["s_cap"] <= max(t["s_cover"], t["s_seek"]) * (1.0 + 1e-9)), None)
        if pick is None:
            pick = good[-1] if good else trials[-1]
        d = pick["bore"] / 1000.0
        hi = pick["s_hi"] if pick["fits"] else pick["s_cap"]
        want = max(pick["s_cover"], pick["s_seek"])
        s_star = min(max(pick["s_cap"], want), hi)
        s = whole_slope(s_star, max(pick["s_cap"], min(pick["s_seek"], hi)), hi)
        il_up = min(pick["top"], ground[r.to_mh] - inp.cover_m - d + s * r.length_m)
        fd, f0 = flow_at(qd, d, s, n), flow_at(q0, d, s, n)
        assert fd is not None and f0 is not None
        laid[k] = {"bore": pick["bore"], "slope": s, "invert_up": il_up, "invert_down": il_up - s * r.length_m,
                   "flushed": s < pick["s_self"] * (1.0 - 1e-9), "fits": pick["fits"], "y": fd[0], "v": fd[1], "y0": f0[0], "v0": f0[1]}
        return laid[k]

    for k in range(m_):
        lay(k)
    L = [laid[k] for k in range(m_)]

    names = [m.manhole for m in inp.manholes]
    holes = {}
    for m in names:
        arr = [L[j]["invert_down"] for j in into[m]]
        lv = out.get(m)
        inv = L[lv]["invert_up"] if lv is not None else min(arr)
        drop = max(x - inv for x in arr) if arr and lv is not None else None
        kind = ("outfall" if lv is None else "head" if not arr else "drop" if drop > DROP + TOL else
                "junction" if len(arr) > 1 else "through")
        holes[m] = {"invert": inv, "lowest": min(arr) if arr else None, "drop": drop, "depth": ground[m] - inv, "kind": kind}
    drops = [(m, j, L[j]["invert_down"] - holes[m]["invert"]) for m in names if m in out for j in into[m]
             if L[j]["invert_down"] - holes[m]["invert"] > DROP + TOL]

    outfalls = [m for m in names if m not in out]
    main_out = max(outfalls, key=lambda o: (sum(design[j] for j in into[o]), -outfalls.index(o)))
    route: list[int] = []
    m = main_out
    while into[m]:
        j = max(into[m], key=lambda i: (design[i], length_up[i], -i))
        route.append(j)
        m = rs[j].from_mh
    route.reverse()
    return {"labels": labels, "served": served, "length_up": length_up, "other": other, "pf": pf, "avg": avg, "pf0": pf0, "avg0": avg0,
            "inf": inf, "design": design, "present": present, "n": n, "laid": L, "holes": holes, "drops": drops, "outfalls": outfalls,
            "main_out": main_out, "route": route, "into": into, "ground": ground, "per_head": q, "p0": p0}


# ---- the cases -----------------------------------------------------------------------------------------------------------------------

BASE = SewerNetworkInput().model_dump()


def variant(**changes) -> dict:
    v = copy.deepcopy(BASE)
    v.update(changes)
    return v


def with_rows(fn) -> dict:
    v = copy.deepcopy(BASE)
    fn(v)
    return v


def scale_population(times: float, **changes):
    def f(v):
        for r in v["reaches"]:
            r["population"] = round(r["population"] * times)
        v.update(changes)
    return with_rows(f)


def set_reach(index: int, **fields):
    def f(v):
        v["reaches"][index].update(fields)
    return with_rows(f)


def lengths(metres: float):
    def f(v):
        for r in v["reaches"][:11]:
            r["length_m"] = metres
    return with_rows(f)


def flat(level: float, **changes):
    def f(v):
        for m in v["manholes"]:
            m["ground_m"] = level
        v.update(changes)
    return with_rows(f)


def steep(times: float, **changes):
    def f(v):
        base = next(m["ground_m"] for m in v["manholes"] if m["manhole"] == "MH12")
        for m in v["manholes"]:
            m["ground_m"] = round(base + (m["ground_m"] - base) * times, 3)
        v.update(changes)
    return with_rows(f)


def two_outfalls(v):
    v["manholes"].append({"manhole": "MH22", "ground_m": 584.90})
    v["reaches"][19]["to_mh"] = "MH22"


def others(v):
    v["reaches"][4]["flow_lps"] = 4.0  # a hospital at MH5
    v["reaches"][11]["flow_lps"] = 1.5  # a school at the head of branch A


def renamed(v):
    names = {m["manhole"]: f"S-{int(m['manhole'][2:]):02d}" for m in v["manholes"]}
    for m in v["manholes"]:
        m["manhole"] = names[m["manhole"]]
    for k, r in enumerate(v["reaches"], 1):
        r["reach_id"], r["from_mh"], r["to_mh"] = f"R{k}", names[r["from_mh"]], names[r["to_mh"]]
    v["reaches"].reverse()
    v["manholes"].reverse()


def other_only(v):
    v["reaches"][11]["population"] = 0
    v["reaches"][11]["flow_lps"] = 2.0  # a factory's treated effluent, no houses along the reach


CASES = [
    ("the worked example", variant()),
    ("inverts matched, a fall of 20 mm", variant(match="inverts", fall_mm=20.0)),
    ("infiltration 10 per cent of the average", variant(infiltration="share", infiltration_pct=10.0)),
    ("a peak factor of 2.5 entered", variant(peak_factor=2.5)),
    ("plastic pipes", variant(material="plastic")),
    ("Manning's n of 0.015 entered", variant(manning_n=0.015)),
    ("a zone ten times as large", scale_population(10)),
    ("a town of eight lakh", scale_population(100)),
    ("trunk reaches of 45 m", lengths(45.0)),
    ("a 400 mm bore entered at the outfall", set_reach(10, bore_mm=400.0)),
    ("a 200 mm bore entered below a 250 mm", set_reach(8, bore_mm=200.0)),
    ("a 100 mm bore entered at the outfall", set_reach(10, bore_mm=100.0)),
    ("flat ground, no deeper than 2.5 m", flat(585.0, max_depth_m=2.5)),
    ("two outfalls", with_rows(two_outfalls)),
    ("other flows at two reaches", with_rows(others)),
    ("a design period of 20 years", variant(design_year=2048)),
    ("steep ground, the velocity held to 2 m/s", steep(8.0, v_max=2.0)),
    ("text IDs, the reaches from the outfall up", with_rows(renamed)),
    ("a small zone, every reach flushed", scale_population(0.05)),
    ("a least bore of 150 mm", variant(least_bore_mm=150.0)),
    ("bores of 200, 300 and 450 mm offered", variant(bores=[{"bore_mm": 200.0}, {"bore_mm": 300.0}, {"bore_mm": 450.0}])),
    ("self-cleansing sought up to 1 in 50", variant(flush_one_in=50.0)),
    ("the first year's population the design year's", variant(present_pct=100.0)),
    ("a reach carrying another flow only", with_rows(other_only)),
    ("a cover of 1.5 m", variant(cover_m=1.5)),
    ("self-cleansing at 0.7 and 0.9 m/s", variant(v_present=0.7, v_design=0.9)),
    ("a depth of flow of half the bore", variant(depth_ratio=0.5)),
    ("just past a step of the peak factor", scale_population(20_500 / 8850, present_pct=96.0)),
]


# ---- the comparison --------------------------------------------------------------------------------------------------------------


def table(result: dict, prefix: str) -> dict:
    for sec in result["sheet"]["sections"]:
        for item in sec["items"]:
            if item["kind"] == "table" and item["title"].startswith(prefix):
                return item
    raise KeyError(prefix)


def check_case(name: str, given: dict, near, equal) -> None:
    inp = SewerNetworkInput.model_validate(given)
    got = design_sewer_network(inp)
    h = hand(inp)
    rs, lab, L = inp.reaches, h["labels"], h["laid"]
    m_ = len(rs)

    # the flows
    flows = table(got, "Flows down the network")["rows"]
    for k in range(m_):
        row = flows[k]
        equal(f"{name}: flows row {k + 1}'s reach", row[0], lab[k])
        for c, want in ((1, rs[k].length_m), (2, rs[k].population), (3, h["served"][k]), (5, h["avg"][k]), (6, h["inf"][k]),
                        (7, h["other"][k]), (8, h["design"][k]), (10, h["present"][k])):
            near(f"{name}: reach {lab[k]}, flows column {c}", row[c], want)
        equal(f"{name}: reach {lab[k]}'s peak factor", row[4], h["pf"][k])
        equal(f"{name}: reach {lab[k]}'s present peak factor", row[9], h["pf0"][k])

    # the sewers, and the rules kept
    sewers = table(got, "Sewers: each reach's bore")["rows"]
    for k in range(m_):
        a, row = L[k], sewers[k]
        d = a["bore"] / 1000.0
        v_full = (d / 4.0) ** (2.0 / 3.0) * math.sqrt(a["slope"]) / h["n"]
        equal(f"{name}: reach {lab[k]}'s bore", row[1], a["bore"])
        near(f"{name}: reach {lab[k]}'s slope, 1 in", row[2], 1.0 / a["slope"], rel=1e-6)
        near(f"{name}: reach {lab[k]}'s full velocity", row[3], v_full)
        near(f"{name}: reach {lab[k]}'s full discharge", row[4], v_full * math.pi * d * d / 4.0 * 1000.0)
        near(f"{name}: reach {lab[k]}'s share of the full discharge", row[5], h["design"][k] / 1000.0 / (v_full * math.pi * d * d / 4.0))
        near(f"{name}: reach {lab[k]}'s depth ratio", row[6], a["y"], rel=1e-6)
        near(f"{name}: reach {lab[k]}'s velocity", row[7], a["v"], rel=1e-6)
        near(f"{name}: reach {lab[k]}'s present depth ratio", row[8], a["y0"], rel=1e-6)
        near(f"{name}: reach {lab[k]}'s present velocity", row[9], a["v0"], rel=1e-6)
        equal(f"{name}: reach {lab[k]} flushed", row[10], "flushed" if a["flushed"] else "yes")
        y_top = a["y0"] if h["present"][k] > h["design"][k] else a["y"]
        equal(f"{name}: reach {lab[k]} within the depth of flow", y_top <= inp.depth_ratio + 1e-9, True)
        if a["fits"]:
            equal(f"{name}: reach {lab[k]} within the greatest velocity", max(a["v"], a["v0"]) <= inp.v_max * (1 + 1e-9), True)
        if not a["flushed"]:
            equal(f"{name}: reach {lab[k]} self-cleansing", a["v"] >= inp.v_design * (1 - 1e-9) and a["v0"] >= inp.v_present * (1 - 1e-9), True)

    # the levels
    levels = table(got, "Levels: each reach's inverts")["rows"]
    covers = []
    for k in range(m_):
        a, r, row = L[k], rs[k], levels[k]
        c_up = h["ground"][r.from_mh] - a["invert_up"] - a["bore"] / 1000.0
        c_dn = h["ground"][r.to_mh] - a["invert_down"] - a["bore"] / 1000.0
        covers += [(c_up, k, r.from_mh), (c_dn, k, r.to_mh)]
        equal(f"{name}: reach {lab[k]}'s ends", (row[1], row[2]), (r.from_mh, r.to_mh))
        for c, want in ((6, a["invert_up"]), (7, a["invert_down"]), (8, c_up), (9, c_dn)):
            near(f"{name}: reach {lab[k]}, levels column {c}", row[c], want)
        equal(f"{name}: reach {lab[k]}'s cover kept", min(c_up, c_dn) >= inp.cover_m - 1e-9, True)

    # the manholes
    names = [m.manhole for m in inp.manholes]
    holes = table(got, "Manholes: the invert")["rows"]
    for i, m in enumerate(names):
        row, w = holes[i], h["holes"][m]
        equal(f"{name}: manhole row {i + 1}", row[0], m)
        near(f"{name}: {m}'s invert", row[2], w["invert"])
        near(f"{name}: {m}'s depth", row[5], w["depth"])
        equal(f"{name}: {m}'s kind", row[6], w["kind"])
        for c, want in ((3, w["lowest"]), (4, w["drop"])):
            if want is None:
                equal(f"{name}: {m}, manholes column {c}", row[c], None)
            else:
                near(f"{name}: {m}, manholes column {c}", row[c], want)
    equal(f"{name}: the drop connections", [[m, lab[j]] for m, j, _ in h["drops"]], [[m, r] for m, r, _ in got["data"]["drops"]])
    for (m, _j, dr), g in zip(h["drops"], got["data"]["drops"], strict=False):
        near(f"{name}: the drop into {m}", g[2], dr)

    # the main sewer and its section
    route = h["route"]
    equal(f"{name}: the main sewer", got["data"]["main"], [lab[k] for k in route])
    dist = [0.0]
    for k in route:
        dist.append(dist[-1] + rs[k].length_m)
    along = table(got, "Along the main sewer")["rows"]
    equal(f"{name}: manholes along the main sewer", len(along), len(route) + 1)
    near(f"{name}: the main sewer's length", along[-1][1], dist[-1])
    chart = got["charts"][0]
    series = {s["name"].split(" (")[0]: s["points"] for s in chart["series"]}
    inv_pts = [p for i, k in enumerate(route) for p in ([dist[i], L[k]["invert_up"]], [dist[i + 1], L[k]["invert_down"]])]
    water = [p for i, k in enumerate(route) for p in ([dist[i], L[k]["invert_up"] + L[k]["y"] * L[k]["bore"] / 1000.0],
                                                      [dist[i + 1], L[k]["invert_down"] + L[k]["y"] * L[k]["bore"] / 1000.0])]
    equal(f"{name}: the section's invert points", len(series["Invert"]), len(inv_pts))
    for (gx, gy), (wx, wy) in zip(series["Invert"], inv_pts, strict=False):
        near(f"{name}: the section's invert at {wx:g} m", gy, wy, rel=1e-3)
        near(f"{name}: the section's distance", gx, wx, rel=1e-3)
    for (_, gy), (_, wy) in zip(series["Water at the design peak"], water, strict=False):
        near(f"{name}: the section's water level", gy, wy, rel=1e-3)
    ground_pts = [[0.0, h["ground"][rs[route[0]].from_mh]]] + [[dist[i + 1], h["ground"][rs[k].to_mh]] for i, k in enumerate(route)]
    equal(f"{name}: the section's ground", [[round(x, 3), round(z, 3)] for x, z in ground_pts], series["Ground"])

    # the checks
    checks = {c["id"]: c for sec in got["sheet"]["sections"] for c in sec["items"] if c["kind"] == "check"}
    want_ids = ["design_period", "depth_of_flow"]
    cleaning = [k for k in range(m_) if not L[k]["flushed"]]
    if cleaning:
        want_ids += ["self_design", "self_present"]
    want_ids += ["velocity", "least_bore"]
    joined = [k for k in range(m_) if h["into"][rs[k].from_mh]]
    if joined:
        want_ids.append("bore_down")
    want_ids += ["spacing", "cover", "depth"]
    equal(f"{name}: the checks made", list(checks), want_ids)

    def expect(cid: str, lhs: float, ok: bool, who: str | None = None) -> None:
        c = checks.get(cid)
        if c is None:
            equal(f"{name}: check {cid}", None, "made")
            return
        near(f"{name}: check {cid}'s value", c["lhs"], lhs, rel=1e-6)
        equal(f"{name}: check {cid}'s verdict", c["ok"], ok)
        if who is not None:
            equal(f"{name}: check {cid} names {who}", who in c["title"], True)

    span = inp.design_year - inp.first_year
    expect("design_period", span, span >= PERIOD)

    def top(k: int) -> tuple[float, float]:
        a = L[k]
        return (a["y0"], a["v0"]) if h["present"][k] > h["design"][k] else (a["y"], a["v"])

    ky = max(range(m_), key=lambda k: (top(k)[0], -k))
    expect("depth_of_flow", top(ky)[0], top(ky)[0] <= inp.depth_ratio + 1e-9, f"reach {lab[ky]} ")
    if cleaning:
        kd = min(cleaning, key=lambda k: (L[k]["v"], k))
        expect("self_design", L[kd]["v"], L[kd]["v"] >= inp.v_design - 1e-9, f"reach {lab[kd]}")
        k0 = min(cleaning, key=lambda k: (L[k]["v0"], k))
        expect("self_present", L[k0]["v0"], L[k0]["v0"] >= inp.v_present - 1e-9, f"reach {lab[k0]}")
    kv = max(range(m_), key=lambda k: (top(k)[1], -k))
    expect("velocity", top(kv)[1], top(kv)[1] <= inp.v_max + 1e-9, f"reach {lab[kv]} ")
    kb = min(range(m_), key=lambda k: (L[k]["bore"], k))
    expect("least_bore", L[kb]["bore"], L[kb]["bore"] >= inp.least_bore_mm - 1e-9)
    if joined:
        narrow = {k: L[k]["bore"] - max(L[j]["bore"] for j in h["into"][rs[k].from_mh]) for k in joined}
        kn = min(joined, key=lambda k: (narrow[k], k))
        expect("bore_down", narrow[kn], narrow[kn] >= -1e-9, f"reach {lab[kn]}")
    ks = max(range(m_), key=lambda k: (rs[k].length_m / spacing(L[k]["bore"]), -k))
    expect("spacing", rs[ks].length_m, rs[ks].length_m <= spacing(L[ks]["bore"]) + 1e-9, f"reach {lab[ks]},")
    near(f"{name}: the spacing allowed", checks["spacing"]["rhs"], spacing(L[ks]["bore"]))
    c_lo, kc, mc = min(covers, key=lambda e: (e[0], e[1]))
    expect("cover", c_lo, c_lo >= inp.cover_m - 1e-9, f"reach {lab[kc]} at {mc}")
    deep = max(names, key=lambda m: (h["holes"][m]["depth"], -names.index(m)))
    expect("depth", h["holes"][deep]["depth"], h["holes"][deep]["depth"] <= inp.max_depth_m + 1e-9, deep)

    oks = [c["ok"] for c in checks.values()]
    equal(f"{name}: status", got["status"], "ok" if all(oks) else "not_ok")
    equal(f"{name}: checks passed", got["checks_passed"], sum(oks))

    # the key results and the figures offered
    o = h["main_out"]
    q_out = sum(h["design"][j] for j in h["into"][o])
    q_out0 = sum(h["present"][j] for j in h["into"][o])
    keys = {k["label"].split(",")[0].split(" at the")[0]: k["value"] for k in got["key_results"]}
    near(f"{name}: key design peak", keys["Design peak flow"], round(q_out, 2))
    near(f"{name}: key present peak", keys["Present peak flow"], round(q_out0, 2))
    equal(f"{name}: key largest bore", keys["Largest bore"], max(a["bore"] for a in L))
    near(f"{name}: key greatest depth", keys["Greatest depth to an invert"], round(h["holes"][deep]["depth"], 2))
    flushed = [lab[k] for k in range(m_) if L[k]["flushed"]]
    equal(f"{name}: key reaches flushed", keys["Reaches flushed"], f"{len(flushed)} of {m_}")
    equal(f"{name}: key drop connections", keys["Drop connections"], len(h["drops"]))
    data = got["data"]
    equal(f"{name}: the outfall", data["outfall"], o)
    near(f"{name}: the outfall's design peak", data["design_peak_lps"], q_out)
    near(f"{name}: the outfall's present peak", data["present_peak_lps"], q_out0)
    near(f"{name}: the outfall's average", data["average_lps"], sum(h["avg"][j] for j in h["into"][o]))
    equal(f"{name}: the outfall's population", data["population"], sum(h["served"][j] for j in h["into"][o]))
    near(f"{name}: the outfall's invert", data["outfall_invert"], h["holes"][o]["invert"])
    equal(f"{name}: the outfalls", [x["manhole"] for x in data["outfalls"]], h["outfalls"])
    equal(f"{name}: the reaches flushed", data["flushed"], flushed)
    near(f"{name}: the sewage per head", data["per_head"], h["per_head"])

    # the notes
    flags = got["sheet"]["flags"]
    warned = [f["message"] for f in flags if f["level"] == "warning"]
    equal(f"{name}: a note on the reaches flushed", any("to be flushed" in w for w in warned), bool(flushed))
    if flushed:
        note = next(w for w in warned if "to be flushed" in w)
        equal(f"{name}: the note names the reaches flushed", all(f" {x}" in note for x in flushed[:20]), True)
    tight = [k for k in range(m_) if not L[k]["fits"]]
    equal(f"{name}: a note on a bore too small", any("within the greatest" in w for w in warned), bool(tight))
    deep_ms = [m for m in names if h["holes"][m]["depth"] > inp.max_depth_m + TOL]
    equal(f"{name}: a note on the depth", any("pumping station" in w for w in warned), bool(deep_ms))
    long_rs = [k for k in range(m_) if rs[k].length_m > spacing(L[k]["bore"]) + TOL]
    equal(f"{name}: a note on the spacing", any("add manholes" in w for w in warned), bool(long_rs))
    infos = [f["message"] for f in flags if f["level"] == "info"]
    equal(f"{name}: a note on the drop connections", any(i.startswith("Drop connection") for i in infos), bool(h["drops"]))

    # what each case is for
    if name == "the worked example":
        near(f"{name}: the outfall's design peak", q_out, 33.222, rel=1e-4)
        equal(f"{name}: the bores", sorted({a["bore"] for a in L}), [200.0, 250.0])
        equal(f"{name}: reaches flushed", len(flushed), 8)
        equal(f"{name}: drop connections", [(m, lab[j]) for m, j, _ in h["drops"]], [("MH8", "18")])
        equal(f"{name}: every check passes", got["status"], "ok")
    if name == "a zone ten times as large":
        equal(f"{name}: peak factors 2.5 and 2.25 used", {2.5, 2.25} <= set(h["pf"]), True)
    if name == "a town of eight lakh":
        equal(f"{name}: a peak factor of 2.0 used", 2.0 in h["pf"], True)
        equal(f"{name}: bores of 1,000 mm or more", max(a["bore"] for a in L) >= 1000, True)
    if name == "trunk reaches of 45 m":
        equal(f"{name}: the spacing fails", checks["spacing"]["ok"], False)
    if name == "a 200 mm bore entered below a 250 mm":
        equal(f"{name}: the bore down fails", checks["bore_down"]["ok"], False)
        near(f"{name}: the invert leaving MH9 at the one arriving", L[8]["invert_up"], L[7]["invert_down"])
    if name == "a 100 mm bore entered at the outfall":
        equal(f"{name}: the bore does not fit", L[10]["fits"], False)
        equal(f"{name}: the velocity fails", checks["velocity"]["ok"], False)
        equal(f"{name}: the least bore fails", checks["least_bore"]["ok"], False)
    if name == "flat ground, no deeper than 2.5 m":
        equal(f"{name}: the depth fails", checks["depth"]["ok"], False)
    if name == "two outfalls":
        equal(f"{name}: two outfalls", h["outfalls"], ["MH12", "MH22"])
    if name == "a design period of 20 years":
        equal(f"{name}: the design period fails", checks["design_period"]["ok"], False)
    if name == "steep ground, the velocity held to 2 m/s":
        equal(f"{name}: a slope held to the greatest velocity", any(L[k]["slope"] < (
            (h["ground"][rs[k].from_mh] - h["ground"][rs[k].to_mh]) / rs[k].length_m) * 0.99 for k in range(m_)), True)
        equal(f"{name}: drop connections made", bool(h["drops"]), True)
    if name == "a small zone, every reach flushed":
        equal(f"{name}: every reach flushed", len(flushed), m_)
    if name == "a least bore of 150 mm":
        equal(f"{name}: 150 mm sewers", min(a["bore"] for a in L), 150.0)
    if name == "a depth of flow of half the bore":
        equal(f"{name}: bores larger than the example's", max(a["bore"] for a in L) > 250.0, True)
    if name == "just past a step of the peak factor":
        equal(f"{name}: a present peak above the design peak", any(h["present"][k] > h["design"][k] for k in range(m_)), True)


def main() -> int:
    bad: list[str] = []
    n_values = 0

    def near(label: str, got, want, rel: float = 1e-7) -> None:
        nonlocal n_values
        n_values += 1
        if got is None or want is None or abs(got - want) > rel * max(abs(want), 1.0) + 2e-6:
            bad.append(f"{label}: {got} against {want}")

    def equal(label: str, got: object, want: object) -> None:
        nonlocal n_values
        n_values += 1
        if got != want:
            bad.append(f"{label}: {got!r} against {want!r}")

    if abs(depth_ratio(PHI_PEAK) - 0.938181) > 1e-6:
        bad.append(f"the depth of the greatest discharge: {depth_ratio(PHI_PEAK)}")
    for name, given in CASES:
        check_case(name, given, near, equal)

    for line in bad[:40]:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_values} values of {len(CASES)} sewer networks (flows, bores, slopes, depths and velocities part full, levels, "
          "manholes, drop connections, the main sewer) agree with the independent hand check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
