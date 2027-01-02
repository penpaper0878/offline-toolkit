#!/usr/bin/env python3
"""Independent hand check of the manhole schedule of a sewer network (SEW-002), by other routes than the engine's:

  * the network's manholes found from the reaches by dictionaries of the sewers arriving and leaving (the engine builds the sewer
    network's tree); each manhole's invert, depth, kind and the drops into it;
  * each chamber chosen by walking its own table of the sizes IS 4111 (Part 1) gives, as commonly published: the size for the depth,
    then the next larger in turn while the benching beside the largest sewer does not fit (the engine takes the first that serves
    the depth and fits); a chamber beyond the sizes as wide as needed in whole 100 mm;
  * the steps counted one by one from the top step down to the benching (the engine divides); the working chamber and the shaft;
  * each trench cut into thin slices along the reach, the depth at each slice's middle, and the excavation in each stage of depth
    as the slice's length times the band's thickness times the trench's width at the band's mid-depth (the engine integrates the
    exact cross-section piece by piece by Simpson's rule); the bedding, the pipe and the backfill;
  * the drop connections' concrete, the quantities by their keys, the checks, the status and the notes.

Cases: the worked example; rectangular manholes; the network 2.5 m deeper (1500 mm chambers and their shafts), rectangular too;
trenches with sloping sides and stages of 1.0 m; a working space and a least width of their own; plastic pipes with their own walls
and no bedding; a large sewer (a chamber beyond the sizes); the covers' opening and the steps' spacing off the code; a manhole deeper
than the sizes serve; a reach that rises; a sewer arriving lower than the one leaving; text IDs and two outfalls; a drop just over and
one just under 0.6 m; and networks as the sewer network lays them (D97): its worked example, a zone ten times as large, flat ground,
steep ground, the inverts matched with a fall through the manholes.

Run:  python tests/handcheck/check_sewer_manholes.py
"""

from __future__ import annotations

import copy
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from app.modules.sewerage.domain.manholes import SewerManholesInput, design_sewer_manholes  # noqa: E402
from app.modules.sewerage.domain.network import SewerNetworkInput, design_sewer_network  # noqa: E402

CIRCULAR = [(900.0, 1.65), (1200.0, 2.30), (1500.0, 9.0), (1800.0, 14.0)]  # internal diameter mm, the deepest it serves m
RECT_SHALLOW = (900.0, 800.0)  # length along by width across, mm: less than 0.9 m deep
RECT_DEEPER = (1200.0, 900.0)  # from 0.9 m to 2.5 m
OPENING, SPACING, WORKING, DEEPEST = 560.0, 300.0, 2.0, 14.0
DROP = 0.6
SLICES = 2000  # per reach
NAMES = {"rcc": "RCC", "vitrified_clay": "Stoneware", "plastic": "Plastic"}


# ---- the chambers ------------------------------------------------------------------------------------------------------------------


def chamber_sizes(shape: str, depth: float) -> list[tuple[str, float, float]]:
    """The chambers a manhole of this depth may have, smallest first: (shape, along, across)."""
    out: list[tuple[str, float, float]] = []
    if shape == "rectangular":
        if depth < 0.9 - 1e-9:
            out.append(("rectangular", *RECT_SHALLOW))
        if depth <= 2.5 + 1e-9:
            out.append(("rectangular", *RECT_DEEPER))
        out += [("circular", d, d) for d, h in CIRCULAR if depth <= h + 1e-9 and d > RECT_DEEPER[1]]
    else:
        out += [("circular", d, d) for d, h in CIRCULAR if depth <= h + 1e-9]
    return out


def size_for_depth(shape: str, depth: float) -> tuple[str, float, float] | None:
    sizes = chamber_sizes(shape, depth)
    if shape == "rectangular" and depth > 2.5 + 1e-9:  # deeper, the circular size for the depth, of any width
        sizes = [("circular", d, d) for d, h in CIRCULAR if depth <= h + 1e-9]
    return sizes[0] if sizes else None


def chamber(shape: str, depth: float, largest: float, benching: float) -> tuple[tuple[str, float, float], bool]:
    for c in chamber_sizes(shape, depth):
        if (c[2] - largest) / 2.0 >= benching - 1e-9:
            return c, True
    d = 100.0 * math.ceil((largest + 2.0 * benching) / 100.0 - 1e-9)
    d = max(d, CIRCULAR[-1][0])
    return ("circular", d, d), False


def name(c: tuple[str, float, float]) -> str:
    return f"{c[1]:g} mm dia" if c[0] == "circular" else f"{c[1]:g} x {c[2]:g} mm"


def words(c: tuple[str, float, float]) -> str:
    return f"circular {c[1]:g} mm dia" if c[0] == "circular" else f"rectangular {c[1]:g} x {c[2]:g} mm"


def ckey(c: tuple[str, float, float]) -> str:
    return f"c{c[1]:g}" if c[0] == "circular" else f"r{c[1]:g}x{c[2]:g}"


def count_steps(bench: float, first: float, spacing: float) -> int:
    n, at = 0, first
    while at <= bench + 1e-9:
        n += 1
        at += spacing
    return n


# ---- the trenches, by slices ---------------------------------------------------------------------------------------------------


def band(width: float, slope: float, depth: float, top: float, bottom: float) -> float:
    """The cross-section between two depths below the ground: the band's thickness times the trench's width at its middle."""
    low = min(depth, bottom)
    if low <= top:
        return 0.0
    mid = (top + low) / 2.0
    return (low - top) * (width + 2.0 * slope * (depth - mid))


def hand(inp: dict) -> dict:
    ms = inp["manholes"]
    rs = inp["reaches"]
    ground = {m["manhole"]: m["ground_m"] for m in ms}
    label = [r["reach_id"] or str(i) for i, r in enumerate(rs, 1)]
    leaving: dict[str, int] = {}
    arriving: dict[str, list[int]] = {m["manhole"]: [] for m in ms}
    for k, r in enumerate(rs):
        leaving[r["from_mh"]] = k
        arriving[r["to_mh"]].append(k)
    order = [m["manhole"] for m in ms]
    wall = {w["bore_mm"]: w["wall_mm"] for w in inp["walls"]}

    invert, depth, kind, largest, bench_bore = {}, {}, {}, {}, {}
    drops = []  # (manhole, reach, drop)
    for m in order:
        arr = arriving[m]
        if m in leaving:
            lv = leaving[m]
            invert[m] = rs[lv]["invert_up_m"]
            bench_bore[m] = rs[lv]["bore_mm"]
            here = [(m, j, rs[j]["invert_down_m"] - invert[m]) for j in arr]
            drops += here
            if not arr:
                kind[m] = "head"
            elif max(d for _, _, d in here) > DROP + 1e-9:
                kind[m] = "drop"
            elif len(arr) > 1:
                kind[m] = "junction"
            else:
                kind[m] = "through"
        else:
            low = sorted(arr, key=lambda j: (rs[j]["invert_down_m"], j))[0]
            invert[m] = rs[low]["invert_down_m"]
            bench_bore[m] = rs[low]["bore_mm"]
            kind[m] = "outfall"
        depth[m] = ground[m] - invert[m]
        largest[m] = max([rs[j]["bore_mm"] for j in arr] + ([rs[leaving[m]]["bore_mm"]] if m in leaving else []))

    fit = {}
    for m in order:
        c, listed = chamber(inp["shape"], depth[m], largest[m], inp["benching_mm"])
        bench = depth[m] - bench_bore[m] / 1000.0
        steps = count_steps(bench, inp["first_step_mm"] / 1000.0, inp["step_spacing_mm"] / 1000.0)
        shaft = bench - inp["working_height_m"] if bench > inp["working_height_m"] + 1e-9 else 0.0
        fit[m] = {"chamber": c, "listed": listed, "bench": bench, "steps": steps, "height": min(bench, inp["working_height_m"]),
                  "shaft": shaft, "for_depth": size_for_depth(inp["shape"], depth[m])}

    # the stages: enough for the deepest end of any trench
    st = inp["stage_m"]
    deepest = max(max(ground[r["from_mh"]] - r["invert_up_m"], ground[r["to_mh"]] - r["invert_down_m"]) for r in rs)
    deepest += max(wall[r["bore_mm"]] for r in rs) / 1000.0 + inp["bed_mm"] / 1000.0
    n_st = max(1, math.ceil(deepest / st - 1e-9))

    trenches = []
    for r in rs:
        a_u, a_d = fit[r["from_mh"]]["chamber"][1] / 2000.0, fit[r["to_mh"]]["chamber"][1] / 2000.0
        length = r["length_m"]
        pipe = length - a_u - a_d
        od = (r["bore_mm"] + 2.0 * wall[r["bore_mm"]]) / 1000.0
        width = max(inp["least_width_mm"] / 1000.0, od + 2.0 * inp["working_space_mm"] / 1000.0)
        under = wall[r["bore_mm"]] / 1000.0 + inp["bed_mm"] / 1000.0
        g_u, g_d = ground[r["from_mh"]], ground[r["to_mh"]]
        stages = [0.0] * n_st
        total = 0.0
        dx = pipe / SLICES
        for i in range(SLICES):
            x = a_u + (i + 0.5) * dx
            t = x / length
            h = (g_u + (g_d - g_u) * t) - (r["invert_up_m"] + (r["invert_down_m"] - r["invert_up_m"]) * t) + under
            for s_ in range(n_st):
                stages[s_] += band(width, inp["side_slope"], h, s_ * st, (s_ + 1) * st) * dx
            total += (width + inp["side_slope"] * h) * h * dx  # the trapezium: the mean of its widths times its depth
        h_up = g_u - r["invert_up_m"] + under - (g_u - g_d - (r["invert_up_m"] - r["invert_down_m"])) * a_u / length
        h_dn = g_d - r["invert_down_m"] + under + (g_u - g_d - (r["invert_up_m"] - r["invert_down_m"])) * a_d / length
        bedding = width * inp["bed_mm"] / 1000.0 * pipe
        pipe_vol = math.pi / 4.0 * od * od * pipe
        trenches.append({"pipe": pipe, "od": od, "width": width, "up": h_up, "down": h_dn, "stages": stages, "total": total,
                         "bedding": bedding, "pipe_vol": pipe_vol, "backfill": total - bedding - pipe_vol})

    connections = [(m, j, d) for m, j, d in drops if d > DROP + 1e-9]

    def encased(j: int, d: float) -> float:
        od = rs[j]["bore_mm"] + 2.0 * wall[rs[j]["bore_mm"]]
        side = (od + 2.0 * inp["encasement_mm"]) / 1000.0
        return d * (side * side - math.pi * (od / 1000.0) ** 2 / 4.0)

    # the quantities, by their keys
    q: dict[str, tuple[str, str, float]] = {}
    pipe_name = NAMES[inp["material"]]
    for b in sorted({r["bore_mm"] for r in rs}):
        q[f"pipe_{b:g}"] = (f"{pipe_name} pipes of {b:g} mm bore", "m", sum(t["pipe"] for t, r in zip(trenches, rs, strict=True) if r["bore_mm"] == b))
    stage_totals = [sum(t["stages"][i] for t in trenches) for i in range(n_st)]
    for i, v in enumerate(stage_totals):
        if v > 0:
            q[f"trench_{i * st * 1000:g}_{(i + 1) * st * 1000:g}"] = (f"Excavation in trenches, {i * st:g} to {(i + 1) * st:g} m deep", "m3", v)
    q["trench"] = ("Excavation in trenches, in all", "m3", sum(t["total"] for t in trenches))
    if inp["bed_mm"] > 0:
        q["bedding"] = (f"Bedding under the pipes, {inp['bed_mm']:g} mm", "m3", sum(t["bedding"] for t in trenches))
    q["backfill"] = ("Backfill of the trenches", "m3", sum(t["backfill"] for t in trenches))
    groups: dict[tuple[str, float, float], list[str]] = {}
    for m in order:
        groups.setdefault(fit[m]["chamber"], []).append(m)
    for c in sorted(groups, key=lambda c: (c[0] != "rectangular", c[2], c[1])):
        q[f"manholes_{ckey(c)}"] = (f"Manholes, {words(c)}", "no", len(groups[c]))
        q[f"manhole_depth_{ckey(c)}"] = (f"Manholes, {words(c)}: depth in all", "m", sum(depth[m] for m in groups[c]))
    bores: dict[float, list[float]] = {}
    for _, j, d in connections:
        bores.setdefault(rs[j]["bore_mm"], []).append(d)
    for b in sorted(bores):
        q[f"drops_{b:g}"] = (f"Drop connections of {b:g} mm", "no", len(bores[b]))
        q[f"drop_height_{b:g}"] = (f"Drop connections of {b:g} mm: drop in all", "m", sum(bores[b]))
    if connections and inp["encasement_mm"] > 0:
        q["drop_concrete"] = ("Concrete round the drop pipes", "m3", sum(encased(j, d) for _, j, d in connections))
    q["covers"] = (f"Manhole covers and frames, {inp['cover_grade']}, {inp['opening_mm']:g} mm clear", "no", len(order))
    q["steps"] = ("Manhole steps", "no", sum(fit[m]["steps"] for m in order))
    if any(fit[m]["shaft"] > 0 for m in order):
        q["shafts"] = (f"Access shafts of {inp['shaft_mm']:g} mm: height in all", "m", sum(fit[m]["shaft"] for m in order))

    # the checks
    checks = {}
    checks["falls"] = min(r["invert_up_m"] - r["invert_down_m"] for r in rs) >= -1e-9
    if drops:
        checks["no_rise"] = min(d for _, _, d in drops) >= -1e-9
    margins = [min(fit[m]["chamber"][1] - fit[m]["for_depth"][1], fit[m]["chamber"][2] - fit[m]["for_depth"][2]) for m in order
               if fit[m]["for_depth"] is not None]
    if margins:
        checks["chamber_size"] = min(margins) >= -1e-9
    checks["benching"] = min((fit[m]["chamber"][2] - largest[m]) / 2.0 for m in order) >= inp["benching_mm"] - 1e-6
    checks["depth_listed"] = max(depth.values()) <= DEEPEST + 1e-9
    checks["benching_below"] = min(fit[m]["bench"] for m in order) >= -1e-9
    checks["opening"] = inp["opening_mm"] >= OPENING - 1e-9
    checks["step_spacing"] = inp["step_spacing_mm"] <= SPACING + 1e-9
    if any(fit[m]["shaft"] > 0 for m in order):
        checks["working_height"] = inp["working_height_m"] >= WORKING - 1e-9
        checks["shaft"] = inp["shaft_mm"] >= inp["opening_mm"] - 1e-9
    without = [d for _, _, d in drops if d <= DROP + 1e-9]
    if without:
        checks["drop_without"] = max(without) <= DROP + 1e-9
    return {"order": order, "label": label, "invert": invert, "depth": depth, "kind": kind, "largest": largest, "fit": fit,
            "trenches": trenches, "connections": connections, "q": q, "checks": checks, "stage_totals": stage_totals,
            "encased": encased}


# ---- the cases ---------------------------------------------------------------------------------------------------------------------


BASE = SewerManholesInput().model_dump()


def variant(**changes) -> dict:
    v = copy.deepcopy(BASE)
    v.update(changes)
    return v


def deeper(by: float, **changes) -> dict:
    v = variant(**changes)
    for r in v["reaches"]:
        r["invert_up_m"] -= by
        r["invert_down_m"] -= by
    return v


def from_network(**changes) -> dict:
    """A network as the sewer network lays it, its rows taken as a saved one offers them (D97)."""
    net = SewerNetworkInput.model_validate({**SewerNetworkInput().model_dump(), **changes})
    data = design_sewer_network(net)["data"]
    return variant(material=data["material"], manholes=data["manhole_rows"], reaches=data["reach_rows"])


def scaled_network(times: float) -> dict:
    base = SewerNetworkInput().model_dump()
    for r in base["reaches"]:
        r["population"] = int(r["population"] * times)
    return from_network(reaches=base["reaches"])


def flat_network() -> dict:
    base = SewerNetworkInput().model_dump()
    for m in base["manholes"]:
        m["ground_m"] = 585.0
    return from_network(manholes=base["manholes"])


def steep_network() -> dict:
    base = SewerNetworkInput().model_dump()
    for m in base["manholes"]:
        m["ground_m"] = 580.0 + (m["ground_m"] - 580.0) * 4.0
    return from_network(manholes=base["manholes"], v_max=3.0)


def big_sewer() -> dict:
    """The last two reaches of the trunk in 1600 mm pipes, 2 m lower: their manholes need chambers wider than the sizes given."""
    v = variant()
    for r in v["reaches"]:
        if r["from_mh"] in ("MH10", "MH11"):
            r["bore_mm"] = 1600.0
            r["invert_up_m"] -= 2.0
            r["invert_down_m"] -= 2.0
    return v


def rising() -> dict:
    v = variant()
    v["reaches"][4]["invert_down_m"] = v["reaches"][4]["invert_up_m"] + 0.02
    return v


def arriving_low() -> dict:
    v = variant()
    v["reaches"][19]["invert_down_m"] = 583.2  # MH21 to MH10, below the sewer leaving MH10 at 583.324
    return v


def too_deep() -> dict:
    v = deeper(12.5)
    return v


def text_ids_two_outfalls() -> dict:
    v = variant()
    for i, m in enumerate(v["manholes"]):
        m["manhole"] = f"N-{i + 1:02d}"
    names = {f"MH{i + 1}": f"N-{i + 1:02d}" for i in range(len(v["manholes"]))}
    for i, r in enumerate(v["reaches"]):
        r["from_mh"], r["to_mh"] = names[r["from_mh"]], names[r["to_mh"]]
        r["reach_id"] = f"S{i + 1}"
    v["reaches"] = [r for r in v["reaches"] if r["from_mh"] != names["MH21"]]  # branch C ends at N-21, its own outfall
    return v


def drops_at_the_edge() -> dict:
    v = variant()
    v["reaches"][17]["invert_down_m"] = 583.553 + 0.601  # reach 18 into MH8, just over
    v["reaches"][18]["invert_up_m"], v["reaches"][18]["invert_down_m"] = 584.5, 584.2  # branch C raised, to fall into MH10 from
    v["reaches"][19]["invert_up_m"], v["reaches"][19]["invert_down_m"] = 584.2, 583.324 + 0.599  # just under 0.6 m above it
    return v


def plastic_no_bed() -> dict:
    return variant(material="plastic", bed_mm=0.0,
                   walls=[{"bore_mm": 200.0, "wall_mm": 7.7}, {"bore_mm": 250.0, "wall_mm": 9.6}])


CASES = [
    ("the worked example", variant()),
    ("rectangular manholes", variant(shape="rectangular")),
    ("2.5 m deeper", deeper(2.5)),
    ("2.5 m deeper, rectangular", deeper(2.5, shape="rectangular")),
    ("sloping sides, stages of 1.0 m", variant(side_slope=0.5, stage_m=1.0)),
    ("a working space and least width of their own", variant(working_space_mm=200.0, least_width_mm=750.0, bed_mm=100.0)),
    ("plastic pipes, no bedding", plastic_no_bed()),
    ("a large sewer", big_sewer()),
    ("the opening and the steps off the code", variant(opening_mm=500.0, step_spacing_mm=350.0, first_step_mm=300.0)),
    ("deeper than the sizes serve", too_deep()),
    ("a reach that rises", rising()),
    ("a sewer arriving lower than the one leaving", arriving_low()),
    ("text IDs and two outfalls", text_ids_two_outfalls()),
    ("drops at the edge", drops_at_the_edge()),
    ("a wide benching and a shallow working chamber", deeper(1.0, benching_mm=450.0, working_height_m=1.5, shaft_mm=500.0)),
    ("the network's worked example", from_network()),
    ("a zone ten times as large", scaled_network(10.0)),
    ("flat ground", flat_network()),
    ("steep ground", steep_network()),
    ("inverts matched with a fall", from_network(match="inverts", fall_mm=30.0)),
]


def check_case(name_: str, given: dict, near, equal) -> None:
    inp = SewerManholesInput.model_validate(given)
    res = design_sewer_manholes(inp)
    h = hand(inp.model_dump())
    order, lab = h["order"], h["label"]

    sheet = res["sheet"]
    tables = {it["title"].split(":")[0]: it for s in sheet["sections"] for it in s["items"] if it["kind"] == "table"}
    levels = tables["Manholes"]["rows"]
    equal(f"{name_}: manholes in order", [row[0] for row in levels], order)
    for row in levels:
        m = row[0]
        near(f"{name_}: invert {m}", row[2], h["invert"][m])
        near(f"{name_}: depth {m}", row[3], h["depth"][m])
        equal(f"{name_}: largest bore {m}", row[4], h["largest"][m])
        equal(f"{name_}: kind {m}", row[5], h["kind"][m])
    sched = tables["Schedule of manholes"]["rows"]
    for row in sched:
        m, f = row[0], h["fit"][row[0]]
        equal(f"{name_}: chamber {m}", row[4], name(f["chamber"]) + ("" if f["listed"] else " *"))
        near(f"{name_}: to the benching {m}", row[5], f["bench"])
        near(f"{name_}: chamber's height {m}", row[6], f["height"])
        near(f"{name_}: shaft {m}", row[7] or 0.0, f["shaft"])
        equal(f"{name_}: steps {m}", row[8], f["steps"])
        drop_in = max((d for mm, _, d in h["connections"] if mm == m), default=None)
        if drop_in is None:
            equal(f"{name_}: no drop connection into {m}", row[9], None)
        else:
            near(f"{name_}: drop connection into {m}", row[9], drop_in)
    tr = tables["Trenches"]["rows"]
    for k, row in enumerate(tr):
        t = h["trenches"][k]
        equal(f"{name_}: reach {k + 1} named", row[0], lab[k])
        near(f"{name_}: pipe of reach {lab[k]}", row[2], t["pipe"])
        near(f"{name_}: trench width of reach {lab[k]}", row[3], t["width"])
        near(f"{name_}: depth up of reach {lab[k]}", row[4], t["up"])
        near(f"{name_}: depth down of reach {lab[k]}", row[5], t["down"])
        near(f"{name_}: excavation of reach {lab[k]}", row[6], t["total"], rel=2e-6)
        near(f"{name_}: bedding of reach {lab[k]}", row[7], t["bedding"])
        near(f"{name_}: backfill of reach {lab[k]}", row[8], t["backfill"], rel=2e-6)
    by_stage = {row[0]: row[1] for row in tables["Excavation by the stages of depth below the ground"]["rows"]}
    st = inp.stage_m
    for i, v in enumerate(h["stage_totals"]):
        if v > 0:
            near(f"{name_}: stage {i + 1}", by_stage.get(f"{i * st:g} to {(i + 1) * st:g} m deep"), v, rel=2e-6)
    if h["connections"]:
        drops = tables["Drop connections"]["rows"]
        equal(f"{name_}: drop connections", [(row[0], row[1]) for row in drops], [(m, lab[j]) for m, j, _ in h["connections"]])
        for row, (_, j, d) in zip(drops, h["connections"], strict=True):
            near(f"{name_}: drop of {row[1]}", row[5], d)
            near(f"{name_}: concrete of {row[1]}", row[6], h["encased"](j, d))
    else:
        equal(f"{name_}: no drop connections table", "Drop connections" in tables, False)

    # the quantities, by their keys, descriptions and units
    lines = {ln["key"]: ln for ln in res["quantities"]["lines"]}
    equal(f"{name_}: the quantities' keys", list(lines), list(h["q"]))
    for key, (label, unit, value) in h["q"].items():
        ln = lines.get(key)
        if ln is None:
            continue
        equal(f"{name_}: {key} described", (ln["label"], ln["unit"]), (label, unit))
        if unit == "no":
            equal(f"{name_}: {key}", ln["value"], value)
        else:  # to 0.001, as the design reports them
            near(f"{name_}: {key}", ln["value"], value, rel=1e-5 if key.startswith(("trench", "backfill")) else 1e-7, abs_=5.001e-4)

    # the checks and the status
    got = {c["id"]: c["ok"] for s in sheet["sections"] for c in s["items"] if c["kind"] == "check"}
    equal(f"{name_}: checks made", sorted(got), sorted(h["checks"]))
    for cid, ok in h["checks"].items():
        equal(f"{name_}: check {cid}", got.get(cid), ok)
    equal(f"{name_}: status", res["status"], "ok" if all(h["checks"].values()) else "not_ok")
    beyond = [m for m in order if not h["fit"][m]["listed"]]
    warned = any("beyond the sizes" in f["message"] for f in sheet["flags"])
    equal(f"{name_}: a chamber beyond the sizes noted", warned, bool(beyond))

    # what each case is for
    fits = h["fit"]
    if name_ == "the worked example":
        equal(f"{name_}: the chambers", sorted({m: name(fits[m]["chamber"]) for m in order}.items()) == sorted(
            {m: ("1200 mm dia" if m in ("MH8", "MH9") else "900 mm dia") for m in order}.items()), True)
        equal(f"{name_}: the drop connection", [(m, lab[j]) for m, j, _ in h["connections"]], [("MH8", "18")])
    if name_ == "rectangular manholes":
        equal(f"{name_}: rectangular chambers", all(fits[m]["chamber"][0] == "rectangular" for m in order), True)
    if name_.startswith("2.5 m deeper"):
        equal(f"{name_}: every manhole with a shaft", all(fits[m]["shaft"] > 0 for m in order), True)
        equal(f"{name_}: circular chambers of 1500 mm", {fits[m]["chamber"] for m in order}, {("circular", 1500.0, 1500.0)})
    if name_ == "a large sewer":
        equal(f"{name_}: chambers beyond the sizes", bool(beyond), True)
    if name_ in ("the opening and the steps off the code", "deeper than the sizes serve", "a reach that rises",
                 "a sewer arriving lower than the one leaving"):
        equal(f"{name_}: not OK", res["status"], "not_ok")
    if name_ == "text IDs and two outfalls":
        equal(f"{name_}: two outfalls", sum(1 for m in order if h["kind"][m] == "outfall"), 2)
    if name_ == "drops at the edge":
        equal(f"{name_}: one drop connection, the one just over", [lab[j] for _, j, _ in h["connections"]], ["18"])
    if name_ == "flat ground":
        equal(f"{name_}: a second stage of excavation", len([v for v in h["stage_totals"] if v > 0]) >= 2, True)


def main() -> int:
    bad: list[str] = []
    n_values = 0

    def near(label: str, got, want, rel: float = 1e-7, abs_: float = 2e-6) -> None:
        nonlocal n_values
        n_values += 1
        if got is None or want is None or abs(got - want) > rel * max(abs(want), 1.0) + abs_:
            bad.append(f"{label}: {got} against {want}")

    def equal(label: str, got: object, want: object) -> None:
        nonlocal n_values
        n_values += 1
        if got != want:
            bad.append(f"{label}: {got!r} against {want!r}")

    for name_, given in CASES:
        check_case(name_, given, near, equal)

    for line in bad[:40]:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_values} values of {len(CASES)} networks' manhole schedules and quantities (levels, chambers, benching, steps and shafts, "
          "drop connections, trenches by stages of depth, bedding, backfill, the quantities, the checks) agree with the independent "
          "hand check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
