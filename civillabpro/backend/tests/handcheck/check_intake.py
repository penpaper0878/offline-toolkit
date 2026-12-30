#!/usr/bin/env python3
"""Independent hand check of the intake well (WAT-021), by other routes than the engine's:

  * the design year's demand as a weighted mean of the stages either side (the engine adds the share of the increase), and the design
    flow in litres a second from the litres of the day (the engine divides cubic metres by the seconds of pumping);
  * the lowest ports against the depth of the river at its lowest water level, s + h_p + h_b (the engine sets the sill and compares
    levels); the tiers' sills by interpolation between the lowest and the highest;
  * the screens' open share from the bars and gaps in a metre of screen;
  * the width of a port by searching whole decimetres for the least that keeps the velocity within the limit, and the well's
    diameter by searching whole decimetres for the least that holds the detention and has room for the pumps and the ports (the
    engine takes each requirement's root and rounds the greatest up);
  * the detention as the water in the well at the lowest water level over the flow in a minute;
  * the velocity through the screens at every centimetre of the river between the lowest water level and the highest flood level,
    from the count of tiers with the least depth of water over their top, against the engine's chart;
  * the checks, the status, the key results and the notes.

Cases: the worked example; one tier; a river too shallow for the ports; tiers too close for the range of the river; a port entered too
narrow; a well entered too small; screens of fine bars partly blocked; a large intake whose ports govern the diameter; a small one
whose pumps govern it; a design year between the stages, too soon for Table 2.1; one stage; the maximum day pumped all day with no
water used in treatment; a reservoir's intake tower with six tiers; stages unevenly spaced; deeper water over the ports and less
clearance off the bed; a floor too shallow for the lowest ports.

Run:  python tests/handcheck/check_intake.py
"""

from __future__ import annotations

import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from app.modules.water.domain.intake import IntakeInput, design_intake_well  # noqa: E402

PERIOD = 30  # Table 2.1, the pump house's civil works


def stages(*rows):
    return [{"year": y, "demand_mld": q} for y, q in rows]


CASES = [
    ("worked example", {}),
    ("one tier", {"tiers": 1}),
    ("a river too shallow for the ports", {"bed_m": 549.5}),
    ("tiers too close", {"hfl_m": 553.0}),
    ("a port entered too narrow", {"port_width_m": 0.8}),
    ("a well entered too small", {"diameter_m": 5.0}),
    ("fine bars partly blocked", {"bar_mm": 6.0, "gap_mm": 12.0, "blocked_pct": 30.0}),
    ("a large intake, the ports governing", {"stages": stages((2028, 150.0), (2058, 200.0)), "hours": 24.0, "ports": 8, "port_height_m": 1.5,
                                             "detention_min": 1.0, "suction_m": 6.0, "pumps": 4, "pump_room_m": 1.5}),
    ("a small intake, the pumps governing", {"stages": stages((2028, 1.2), (2058, 2.0)), "pumps": 6, "pump_room_m": 2.5, "ports": 2}),
    ("a design year too soon", {"design_year": 2043}),
    ("one stage", {"stages": stages((2058, 30.423)), "design_year": 2058}),
    ("the maximum day all day", {"max_day_factor": 1.2, "hours": 24.0, "treatment_pct": 0.0}),
    ("a reservoir's intake tower", {"bed_m": 610.0, "lwl_m": 618.0, "hfl_m": 641.0, "tiers": 6, "ports": 3, "suction_m": 4.0,
                                    "freeboard_m": 1.0}),
    ("stages unevenly spaced", {"stages": stages((2028, 20.018), (2050, 27.9), (2058, 30.423)), "design_year": 2055}),
    ("deep cover and little clearance", {"submergence_m": 1.0, "bed_clear_m": 0.5, "port_height_m": 0.8}),
    ("a floor too shallow", {"suction_m": 1.2}),
]


def least_decimetres(ok) -> float:
    """The least whole number of decimetres, as metres, for which ok(x) holds."""
    k = 1
    while not ok(k / 10):
        k += 1
    return k / 10


def check_case(name: str, given: dict, near, equal) -> None:
    """One intake, worked by hand and compared with the engine's."""
    inp = IntakeInput.model_validate(given)
    res = design_intake_well(inp)
    data = res["data"]

    # The design year's demand, a weighted mean of the stages either side
    ys = [s.year for s in inp.stages]
    t = inp.design_year
    j = max(i for i, y in enumerate(ys) if y <= t)
    if ys[j] == t:
        mld = inp.stages[j].demand_mld
    else:
        a, b = inp.stages[j], inp.stages[j + 1]
        w_a = (b.year - t) / (b.year - a.year)
        mld = w_a * a.demand_mld + (1 - w_a) * b.demand_mld
    near(f"{name}: demand", data["demand_mld"], mld)

    # The flow in litres a second, from the litres of the day
    litres = mld * 1e6 * inp.max_day_factor + mld * 1e6 * inp.max_day_factor * inp.treatment_pct / 100
    lps = litres / (inp.hours * 60 * 60)
    q = lps / 1000
    near(f"{name}: raw water in the day", data["raw_m3"], litres / 1000)
    near(f"{name}: flow", data["flow"], q)

    # The ports: the depth of the river at its lowest against what the lowest ports need; the tiers by interpolation
    depth_low = inp.lwl_m - inp.bed_m
    port_bed_ok = depth_low >= inp.submergence_m + inp.port_height_m + inp.bed_clear_m - 1e-9
    lowest_top = inp.lwl_m - inp.submergence_m
    highest_top = inp.hfl_m - inp.submergence_m
    n_t = inp.tiers
    tops = [lowest_top + (highest_top - lowest_top) * k / (n_t - 1) for k in range(n_t)] if n_t > 1 else [lowest_top]
    sills = [z - inp.port_height_m for z in tops]
    equal(f"{name}: tiers", len(data["sills"]), n_t)
    for k, (got, want) in enumerate(zip(data["sills"], sills, strict=True)):
        near(f"{name}: sill of tier {k + 1}", got, want)
    apart_ok = None
    if n_t > 1:
        gap_between = (highest_top - lowest_top) / (n_t - 1)
        near(f"{name}: spacing", data["spacing"], gap_between)
        apart_ok = gap_between >= inp.port_height_m - 1e-9
    else:
        equal(f"{name}: no spacing", data["spacing"], None)

    # The screens' open share from a metre of screen: (1000 / (t + a)) bars and gaps, each gap a millimetres open
    units = 1000 / (inp.bar_mm + inp.gap_mm)
    open_share = units * inp.gap_mm / 1000 * (1 - inp.blocked_pct / 100)
    near(f"{name}: open share", data["open_share"], open_share)
    near(f"{name}: clear area", data["clear_area"], q / inp.v_max)
    near(f"{name}: gross area", data["gross_area"], q / inp.v_max / open_share)

    def velocity(width: float, tiers_drawing: int = 1) -> float:
        return q / (tiers_drawing * inp.ports * width * inp.port_height_m * open_share)

    if inp.port_width_m is None:
        width = least_decimetres(lambda b: velocity(b) <= inp.v_max * (1 + 1e-9))
    else:
        width = inp.port_width_m
    near(f"{name}: port width", data["port_width"], width)
    v = velocity(width)
    near(f"{name}: velocity", data["velocity"], v)
    near(f"{name}: approach velocity", data["approach_velocity"], q / (inp.ports * width * inp.port_height_m))

    # The well: the detention from the water held at the lowest water level, the pumps across it, the ports round it
    per_minute = q * 60

    def detention(d: float) -> float:
        return math.pi / 4 * d * d * inp.suction_m / per_minute

    ring = inp.ports * (width + inp.pier_m)
    if inp.diameter_m is None:
        dia = least_decimetres(lambda d: detention(d) >= inp.detention_min * (1 - 1e-9) and inp.pumps * inp.pump_room_m <= d + 1e-9
                               and ring <= math.pi * d + 1e-9)
    else:
        dia = inp.diameter_m
    near(f"{name}: diameter", data["diameter"], dia)
    near(f"{name}: detention volume", data["detention_volume"], per_minute * inp.detention_min)
    near(f"{name}: diameter for the detention", data["diameter_detention"], math.sqrt(per_minute * inp.detention_min / inp.suction_m / (math.pi / 4)))
    near(f"{name}: diameter for the pumps", data["diameter_pumps"], inp.pumps * inp.pump_room_m)
    near(f"{name}: diameter for the ports", data["diameter_ports"], ring / math.pi)
    near(f"{name}: detention", data["detention"], detention(dia))

    # The levels
    floor = inp.lwl_m - inp.suction_m
    deck = inp.hfl_m + inp.freeboard_m
    near(f"{name}: floor", data["floor"], floor)
    near(f"{name}: deck", data["deck"], deck)
    near(f"{name}: height", data["height"], deck - floor)

    # The checks and the status
    items = {c["id"]: c for s in res["sheet"]["sections"] for c in s["items"] if c["kind"] == "check"}
    want = {"port_bed": port_bed_ok, "velocity": v <= inp.v_max * (1 + 1e-9), "detention": detention(dia) >= inp.detention_min * (1 - 1e-9),
            "pumps": inp.pumps * inp.pump_room_m <= dia + 1e-9, "ports_fit": ring <= math.pi * dia + 1e-9, "floor": floor <= sills[0] + 1e-9}
    if len(ys) > 1:
        want["design_period"] = t - ys[0] >= PERIOD
        near(f"{name}: design period", items["design_period"]["lhs"], t - ys[0], 1e-12)
    if apart_ok is not None:
        want["tiers_apart"] = apart_ok
    equal(f"{name}: checks", {k: c["ok"] for k, c in items.items()}, want)
    equal(f"{name}: status", res["status"], "ok" if all(want.values()) else "not_ok")
    near(f"{name}: velocity check", items["velocity"]["lhs"], v, 1e-5)
    near(f"{name}: detention check", items["detention"]["lhs"], detention(dia), 1e-5)

    keys = {k["label"]: k["value"] for k in res["key_results"]}
    near(f"{name}: key flow", keys["Design flow"], round(lps, 1), 1e-12)
    near(f"{name}: key width", keys["Width of a port"], round(width, 2), 1e-12)
    near(f"{name}: key velocity", keys["Entrance velocity"], round(v, 3), 1e-12)
    near(f"{name}: key diameter", keys["Inside diameter"], round(dia, 2), 1e-12)
    near(f"{name}: key floor", keys["Floor of the well"], round(floor, 2), 1e-12)
    near(f"{name}: key deck", keys["Deck"], round(deck, 2), 1e-12)

    flags = " ".join(f["message"] for f in res["sheet"]["flags"])
    equal(f"{name}: levels note", "The river's levels of the worked example are illustrative" in flags, True)
    equal(f"{name}: one stage note", "With one stage" in flags, len(ys) == 1)
    equal(f"{name}: one tier note", "One tier of ports draws from near the bed" in flags, n_t == 1)

    # The velocity at every centimetre of the river, from the tiers with the least depth over their top, against the chart
    equal(f"{name}: charts", [c["id"] for c in res["charts"]], ["velocity"])
    through, limit = res["charts"][0]["series"]
    equal(f"{name}: the limit", [p[1] for p in limit["points"]], [inp.v_max, inp.v_max])
    pts = through["points"]
    equal(f"{name}: the chart spans the river", (pts[0][0], pts[-1][0]), (round(inp.lwl_m, 3), round(inp.hfl_m, 3)))
    ticks = res["charts"][0]["x"]["ticks"]
    gaps = {round(b - a, 6) for a, b in zip(ticks, ticks[1:], strict=False)}
    equal(f"{name}: the level ticks span the river evenly, no more than eight intervals",
          (ticks[0] <= inp.lwl_m + 1e-9, ticks[-1] >= inp.hfl_m - 1e-9, len(gaps), len(ticks) <= 9), (True, True, 1, True))
    cm = round((inp.hfl_m - inp.lwl_m) * 100)
    for i in range(cm + 1):
        z = inp.lwl_m + i / 100
        drawing = sum(1 for top in tops if top + inp.submergence_m <= z + 1e-9)
        drawing = max(drawing, 1)
        got = next((p[1] for p in reversed(pts) if p[0] <= z + 1e-9), None)  # the chart read as steps: the last point at or below z
        equal(f"{name}: velocity at {z:.2f} m, to the chart's 4 decimals", got is not None and abs(got - velocity(width, drawing)) <= 5e-5 + 1e-12,
              True)


def main() -> int:
    bad: list[str] = []
    n_values = 0

    def near(label: str, got: float, want: float, rel: float = 1e-7) -> None:
        nonlocal n_values
        n_values += 1
        if abs(got - want) > rel * max(abs(want), 1.0) + 1e-6:
            bad.append(f"{label}: {got} against {want}")

    def equal(label: str, got: object, want: object) -> None:
        nonlocal n_values
        n_values += 1
        if got != want:
            bad.append(f"{label}: {got!r} against {want!r}")

    for name, given in CASES:
        check_case(name, given, near, equal)

    for line in bad[:40]:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_values} values of {len(CASES)} intake wells (flow, ports, screens, well, levels, the velocity as the river rises) agree "
          "with the independent hand check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
