#!/usr/bin/env python3
"""Independent hand check of the service reservoir (WAT-020), by other routes than the engine's:

  * the day's demand of the design year as a weighted mean of the stages either side (the engine adds the share of the increase);
  * the mass curve by a minute-by-minute account of the day, 1440 steps, the water in and out of each minute added to a running
    content (the engine integrates the steady rates between the breakpoints); the balancing storage the range of the content;
  * the fire reserve through the fire flow in litres a second held for its hours (the engine takes the share of the day's provision);
  * the plan sized from the volume in one step, D = sqrt(4 V / (pi n H)) and B = sqrt(V / (n H r)), rounded up in whole decimetres;
  * the levels from the floor up and the staging from the critical point down;
  * the checks, the status, the key results, the notes and the charts.

Cases: the worked example; an elevated reservoir sized for its staging; an elevated reservoir on a site high enough; a clear water sump
fed all day and pumped out for 20 hours, and one pumped out in three periods; the balancing storage as hours of the day's demand; a
breakdown reserve with a maximum day factor; factors that do not average 1; a design year between the stages, too soon for Table 2.1;
one stage; a plan entered too small; a circular plan entered; a residual head entered and not met; half hours; an elevated reservoir on
a floor entered too low; stages unevenly spaced.

Run:  python tests/handcheck/check_reservoir.py
"""

from __future__ import annotations

import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from app.modules.water.domain.reservoir import ReservoirInput, design_service_reservoir  # noqa: E402

RESIDUAL = {1: 7.0, 2: 12.0, 3: 17.0}


def periods(*pairs):
    return [{"start_h": a, "end_h": b} for a, b in pairs]


def pattern(*rows):
    return [{"start_h": a, "end_h": b, "factor": k} for a, b, k in rows]


def stages(*rows):
    return [{"year": y, "demand_mld": q, "fire_kld": f} for y, q, f in rows]


ESR = {"kind": "esr", "mark": "Ward 4 ESR", "stages": stages((2028, 1.8, 260.0), (2043, 2.4, 300.0), (2058, 3.0, 335.0)),
       "inflow": periods((6, 18)), "shape": "circular", "compartments": 1, "depth_m": 5.0, "dead_m": 0.2, "freeboard_m": 0.3,
       "ground_m": 588.0, "floor_m": None, "critical_ground_m": 590.0, "storeys": 3, "losses_m": 8.0}
SUMP = {"kind": "sump", "mark": "Clear water sump", "inflow": periods((0, 24)), "pumping": periods((0, 18), (22, 24)),
        "ground_m": 560.0, "floor_m": 557.2, "depth_m": 3.5}

CASES = [
    ("worked example", {}),
    ("ESR sized for its staging", ESR),
    ("ESR on a high site", {**ESR, "ground_m": 640.0}),
    ("sump fed all day", SUMP),
    ("sump pumped in three periods", {**SUMP, "pumping": periods((0, 6), (8, 16), (18, 22)), "compartments": 1, "shape": "circular"}),
    ("hours of the day's demand", {"method": "hours", "balancing_hours": 8.0}),
    ("breakdown and maximum day", {"breakdown_hours": 2.0, "max_day_factor": 1.3, "fire_hours": 4.0}),
    ("factors not averaging 1", {"pattern": pattern((0, 4, 0.6), (4, 6, 1.6), (6, 8, 5.0), (8, 10, 3.2), (10, 12, 2.2), (12, 17, 1.4),
                                                    (17, 20, 3.0), (20, 22, 1.8), (22, 24, 1.0))}),
    ("design year between stages", {"design_year": 2035}),
    ("one stage", {"stages": stages((2043, 24.803, 1232.14))}),
    ("plan entered too small", {"length_m": 30.0, "width_m": 20.0}),
    ("circular plan entered", {"shape": "circular", "diameter_m": 31.0, "compartments": 2}),
    ("residual entered, not met", {"residual_m": 22.0, "losses_m": 15.0, "critical_ground_m": 572.0}),
    ("half hours", {"inflow": periods((0, 5.5), (7.5, 23.5)), "pattern": pattern((0, 5.5, 0.4), (5.5, 9.5, 2.1), (9.5, 17.5, 0.9),
                                                                                   (17.5, 21, 1.6), (21, 24, 0.5))}),
    ("ESR on a floor entered too low", {**ESR, "floor_m": 600.0}),
    ("stages unevenly spaced", {"stages": stages((2028, 20.018, 1100.414), (2040, 23.9, 1208.0), (2058, 30.423, 1370.861)),
                                "design_year": 2040}),
]


def up(x: float) -> float:
    """Up to a whole decimetre."""
    dm = math.floor(x * 10)
    return (dm if abs(x * 10 - dm) < 1e-6 else dm + 1) / 10


def check_case(name: str, given: dict, near, equal) -> None:
    """One reservoir, worked by hand and compared with the engine's."""
    inp = ReservoirInput.model_validate(given)
    res = design_service_reservoir(inp)
    data = res["data"]
    service = inp.kind != "sump"
    esr = inp.kind == "esr"

    # The design year's demand, a weighted mean of the stages either side
    ys = [s.year for s in inp.stages]
    t = inp.design_year
    j = max(i for i, y in enumerate(ys) if y <= t)
    if ys[j] == t:
        mld, fire = inp.stages[j].demand_mld, inp.stages[j].fire_kld
    else:
        a, b = inp.stages[j], inp.stages[j + 1]
        w = (b.year - t) / (b.year - a.year)
        mld = w * a.demand_mld + (1 - w) * b.demand_mld
        fire = w * a.fire_kld + (1 - w) * b.fire_kld
    day = mld * 1000 * inp.max_day_factor
    near(f"{name}: day's demand", data["day_m3"], day)
    near(f"{name}: fire provision", data["fire_kld"], fire if service else 0.0)

    # The day, a minute at a time
    def on(rows, minute):
        mid = (minute + 0.5) / 60
        return any(r.start_h <= mid < r.end_h for r in rows)

    in_minutes = sum(1 for m in range(1440) if on(inp.inflow, m))
    near(f"{name}: hours of inflow", data["inflow_hours"], in_minutes / 60)
    if service:
        weight = sum(r.factor * (r.end_h - r.start_h) * 60 for r in inp.pattern)  # factor-minutes in the day
        near(f"{name}: mean factor", data["pattern_mean"], weight / 1440)

        def out_minute(m):
            mid = (m + 0.5) / 60
            k = next(r.factor for r in inp.pattern if r.start_h <= mid < r.end_h)
            return day * k / weight
    else:
        out_minutes = sum(1 for m in range(1440) if on(inp.pumping, m))
        near(f"{name}: hours of pumping out", data["outflow_hours"], out_minutes / 60)

        def out_minute(m):
            return day / out_minutes if on(inp.pumping, m) else 0.0

    content, cum_in, cum_out = [0.0], [0.0], [0.0]
    for m in range(1440):
        cum_in.append(cum_in[-1] + (day / in_minutes if on(inp.inflow, m) else 0.0))
        cum_out.append(cum_out[-1] + out_minute(m))
        content.append(cum_in[-1] - cum_out[-1])
    mass = max(content) - min(content)
    near(f"{name}: mass curve's storage", data["mass_curve_storage"], mass, 1e-6)
    for p in data["mass_curve"]:
        m = round(p["t"] * 60)
        near(f"{name}: inflow to {p['t']:g} h", p["inflow"], cum_in[m], 1e-6)
        near(f"{name}: outflow to {p['t']:g} h", p["outflow"], cum_out[m], 1e-6)
    balancing = mass if inp.method == "mass_curve" else day * inp.balancing_hours / 24
    near(f"{name}: balancing storage", data["balancing"], balancing, 1e-6)

    # Reserves: the fire flow in L/s held for its hours
    fire_lps = fire / 86.4
    v_fire = fire_lps * inp.fire_hours * 3600 / 1000 if service else 0.0
    v_break = day / 24 * inp.breakdown_hours
    need = balancing + v_fire + v_break
    near(f"{name}: fire reserve", data["fire_reserve"], v_fire, 1e-6)
    near(f"{name}: breakdown reserve", data["breakdown_reserve"], v_break, 1e-6)
    near(f"{name}: capacity required", data["required"], need, 1e-6)

    # The plan, from the volume in one step
    n, h = inp.compartments, inp.depth_m
    if inp.shape == "circular":
        dia = inp.diameter_m if inp.diameter_m is not None else up(math.sqrt(4 * need / (math.pi * n * h)))
        near(f"{name}: diameter", data["diameter"], dia, 1e-12)
        area = math.pi / 4 * dia ** 2
    else:
        if inp.length_m is None:
            width = up(math.sqrt(need / (n * h * inp.ratio)))
            length = up(need / (n * h * width))
        else:
            width, length = inp.width_m, inp.length_m
        near(f"{name}: width", data["width"], width, 1e-12)
        near(f"{name}: length", data["length"], length, 1e-12)
        area = width * length
    provided = area * h * n
    near(f"{name}: capacity provided", data["provided"], provided, 1e-6)
    near(f"{name}: dead storage", data["dead_storage"], area * inp.dead_m * n, 1e-6)

    # Levels: the staging from the critical point down, the levels from the floor up
    need_lwl = None
    if service:
        p_r = RESIDUAL[inp.storeys] if inp.residual_m is None else inp.residual_m
        need_lwl = inp.critical_ground_m + inp.losses_m + p_r
        near(f"{name}: level needed", data["lwl_required"], need_lwl, 1e-9)
    if inp.floor_m is not None:
        floor = inp.floor_m
    elif esr:
        floor = max(up(need_lwl - inp.dead_m), inp.ground_m)
    else:
        floor = inp.ground_m
    top = floor + inp.dead_m + h + inp.freeboard_m
    near(f"{name}: floor", data["floor"], floor, 1e-9)
    near(f"{name}: underside of the roof", data["top"], top, 1e-9)
    near(f"{name}: full supply level", data["fsl"], top - inp.freeboard_m, 1e-9)
    near(f"{name}: lowest water level", data["lwl"], top - inp.freeboard_m - h, 1e-9)
    if esr:
        near(f"{name}: staging", data["staging"], floor - inp.ground_m, 1e-9)
    else:
        equal(f"{name}: no staging", data["staging"], None)

    items = {ch["id"]: ch for s in res["sheet"]["sections"] for ch in s["items"] if ch["kind"] == "check"}
    checks = {k: ch["ok"] for k, ch in items.items()}
    if len(ys) > 1:
        near(f"{name}: design period", items["design_period"]["lhs"], t - ys[0], 1e-12)
    near(f"{name}: capacity check", items["capacity"]["lhs"], provided, 1e-6)
    want = {"capacity": provided >= need - 1e-6}
    if len(ys) > 1:
        want["design_period"] = t - ys[0] >= 15
    if service:
        want["residual"] = floor + inp.dead_m >= need_lwl - 1e-9
    equal(f"{name}: checks", checks, want)
    equal(f"{name}: status", res["status"], "ok" if all(want.values()) else "not_ok")

    keys = {k["label"]: k["value"] for k in res["key_results"]}
    equal(f"{name}: key capacity, to the cubic metre", abs(keys["Capacity required"] - need) <= 0.5 + 1e-6, True)
    equal(f"{name}: key provided, to the cubic metre", abs(keys["Capacity provided"] - provided) <= 0.5 + 1e-6, True)
    equal(f"{name}: key share, to 0.1 per cent", abs(keys["Balancing, of the day's demand"] - 100 * balancing / day) <= 0.05 + 1e-6, True)
    near(f"{name}: key full supply level", keys["Full supply level"], round(top - inp.freeboard_m, 2), 1e-12)
    equal(f"{name}: key staging", "Staging" in keys, esr)

    flags = " ".join(f["message"] for f in res["sheet"]["flags"])
    equal(f"{name}: scaled note", "they are scaled to average 1" in flags, service and abs(weight / 1440 - 1) > 1e-9)
    equal(f"{name}: hours note", "the mass curve of the hours entered gives" in flags, inp.method == "hours")
    equal(f"{name}: one stage note", "With one stage" in flags, len(ys) == 1)
    equal(f"{name}: high site note", "a ground service reservoir would serve" in flags,
          esr and inp.floor_m is None and up(need_lwl - inp.dead_m) < inp.ground_m)
    equal(f"{name}: sump note", "A sump holds no fire reserve" in flags, not service)

    equal(f"{name}: charts", [c["id"] for c in res["charts"]], ["flows", "mass"])
    flows = res["charts"][0]["series"]
    for k_, s in enumerate(flows):  # each step's rate against the minutes' account, at the step's middle
        for (x0, r0), (x1, r1) in zip(s["points"][::2], s["points"][1::2], strict=True):
            m = int((x0 + x1) / 2 * 60)
            want_rate = (cum_in[m + 1] - cum_in[m]) * 60 if k_ == 0 else (cum_out[m + 1] - cum_out[m]) * 60
            equal(f"{name}: rate {k_} at {x0:g} h, to the chart's 3 decimals", abs(r0 - want_rate) <= 5e-4 + 1e-9, True)
            equal(f"{name}: a step {k_} at {x0:g} h is level", r0, r1)


def main() -> int:
    bad: list[str] = []
    n_values = 0

    def near(label: str, got: float, want: float, rel: float = 1e-7) -> None:
        nonlocal n_values
        n_values += 1
        if abs(got - want) > rel * max(abs(want), 1.0) + 1e-5:
            bad.append(f"{label}: {got} against {want}")

    def equal(label: str, got: object, want: object) -> None:
        nonlocal n_values
        n_values += 1
        if got != want:
            bad.append(f"{label}: {got!r} against {want!r}")

    for name, given in CASES:
        check_case(name, given, near, equal)

    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_values} values of {len(CASES)} service reservoirs and sumps (mass curve, reserves, plan, levels) agree with the "
          "independent hand check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
