#!/usr/bin/env python3
"""Independent hand check of the pump selection (WAT-050), by other routes than the engine's:

  * the design year's demand as a weighted mean of the stages either side (the engine adds the share of the increase), and the design
    flow in litres a second from the litres of the day;
  * Hazen-Williams worked in logarithms from the flow (the engine works from the velocity); Darcy-Weisbach with the friction factor
    found by bisection on Colebrook-White's equation (the engine iterates on 1 / sqrt(f));
  * the pump's curve read by a binary search for the segment (the engine walks the points); the operating point by regula falsi
    (the Illinois method) within the segment of the curve where the balance of heads changes sign, or on the last segment carried on
    (the engine bisects the whole curve);
  * the atmosphere through the temperature lapse of the standard atmosphere; the vapour pressure by Antoine's equation in natural
    logarithms, with Tetens's formula as a second opinion to within 1.5 per cent;
  * the motor from a table of ratings searched from the top; the energy as the day's water over the mean of the two stations' flows
    for a kilowatt-hour;
  * the checks, the status, the key results and the notes.

Cases: the worked example; three pumps working with one standby, too few; a suction lift too high for NPSH; two pumps in series;
a main by Darcy-Weisbach; pumps too weak to reach the delivery; pumps running beyond their curve on a low lift; a small town's one pump
and its standby; raw water pumps in an intake well; a design year too soon for Table 2.1; a motor entered too small; warm water at a
high site; the maximum day pumped all day; one stage.

Run:  python tests/handcheck/check_pumps.py
"""

from __future__ import annotations

import bisect
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from app.modules.water.domain.pumps import PumpInput, design_pump_selection  # noqa: E402

G, NU = 9.81, 1.0e-6
PERIOD = 15  # Table 2.1, pumps and their motors
RATINGS = [0.37, 0.55, 0.75, 1.1, 1.5, 2.2, 3.7, 5.5, 7.5, 9.3, 11, 15, 18.5, 22, 30, 37, 45, 55, 75, 90, 110, 132, 160, 200, 250, 315,
           355, 400, 450, 500, 560, 630, 710, 800, 900, 1000]


def curve(*rows):
    return [{"flow_lps": q, "head_m": h, "efficiency_pct": e, "npshr_m": r} for q, h, e, r in rows]


def stages(*rows):
    return [{"year": y, "demand_mld": q} for y, q in rows]


SERIES_CURVE = curve((0, 60.0, 0, 2.0), (100, 59.0, 50.0, 2.6), (200, 56.0, 72.0, 3.4), (300, 51.5, 82.0, 4.6), (360, 47.5, 84.5, 5.6),
                     (400, 44.0, 83.0, 6.5), (450, 39.0, 78.0, 8.0))
SMALL_CURVE = curve((0, 70.0, 0, 1.5), (30, 69.0, 45.0, 1.7), (60, 66.0, 68.0, 2.2), (90, 60.0, 78.0, 3.0), (100, 57.5, 79.0, 3.4),
                    (120, 51.0, 75.0, 4.3), (140, 43.0, 66.0, 5.5))
RAW_CURVE = curve((0, 42.0, 0, 3.0), (80, 41.0, 52.0, 3.4), (160, 38.0, 74.0, 4.1), (220, 34.5, 82.0, 5.0), (260, 31.5, 81.0, 6.0),
                  (300, 27.5, 75.0, 7.4))

CASES = [
    ("worked example", {}),
    ("three working, one standby", {"working": 3, "standby": 1, "curve": curve((0, 76.0, 0, 2.0), (40, 74.8, 45.0, 2.2), (80, 71.5, 70.0, 2.9),
                                                                                (120, 65.5, 83.0, 3.9), (140, 61.5, 84.5, 4.6), (160, 57.0, 83.0, 5.4),
                                                                                (180, 51.5, 78.0, 6.5))}),
    ("a suction lift too high", {"pump_level_m": 562.0, "suction_k": 2.5}),
    ("two in series", {"arrangement": "series", "delivery_level_m": 650.0, "curve": SERIES_CURVE, "suction_mm": 600, "delivery_mm": 500}),
    ("Darcy-Weisbach", {"formula": "darcy_weisbach", "c_value": None, "roughness_mm": 0.25}),
    ("pumps too weak", {"delivery_level_m": 640.0}),
    ("beyond the curve on a low lift", {"delivery_level_m": 585.0}),
    ("a small town's one pump", {"stages": stages((2028, 5.0), (2043, 6.5), (2058, 8.0)), "working": 1, "standby": 1, "main_length_m": 2500,
                                 "bore_mm": 300, "c_value": 130, "delivery_level_m": 640.0, "low_level_m": 600.0, "high_level_m": 603.0,
                                 "pump_level_m": 599.0, "curve": SMALL_CURVE, "suction_mm": 300, "delivery_mm": 250, "motor_margin_pct": 15}),
    ("raw water pumps in an intake well", {"treatment_pct": 5.0, "main_length_m": 1200, "delivery_level_m": 582.0, "low_level_m": 551.5,
                                           "high_level_m": 559.0, "pump_level_m": 548.0, "curve": RAW_CURVE, "suction_mm": 500, "suction_k": 0.5,
                                           "levels_source": "Intake well Sahyadri Nagar intake R1", "main_source": ""}),
    ("a design year too soon", {"design_year": 2038}),
    ("a motor entered too small", {"motor_kw": 160.0}),
    ("warm water at a high site", {"temperature_c": 45.0, "elevation_m": 1500.0, "pump_level_m": 559.0}),
    ("the maximum day all day", {"max_day_factor": 1.25, "hours": 24.0}),
    ("one stage", {"stages": stages((2043, 24.803))}),
]


def colebrook_bisect(re: float, rel: float) -> float:
    if re < 2000:
        return 64 / re
    lo, hi = 0.004, 0.12

    def g(f):
        return 1 / math.sqrt(f) + 2 * math.log10(rel / 3.7 + 2.51 / (re * math.sqrt(f)))

    for _ in range(200):
        mid = (lo + hi) / 2
        if g(lo) * g(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def read(xs: list[float], ys: list[float], x: float) -> float:
    """Straight between the points; the end segments carried on beyond them."""
    i = min(max(bisect.bisect_right(xs, x) - 1, 0), len(xs) - 2)
    return ys[i] + (ys[i + 1] - ys[i]) * (x - xs[i]) / (xs[i + 1] - xs[i])


def illinois(f, a: float, b: float) -> float:
    fa, fb = f(a), f(b)
    c = b
    for _ in range(300):
        if fb == fa:
            break
        c = b - fb * (b - a) / (fb - fa)
        fc = f(c)
        if fc == 0 or abs(c - b) < 1e-15:
            return c
        if fc * fb < 0:
            a, fa = b, fb
        else:
            fa /= 2
        b, fb = c, fc
    return c


def check_case(name: str, given: dict, near, equal) -> None:
    """One pumping station, worked by hand and compared with the engine's."""
    inp = PumpInput.model_validate(given)
    res = design_pump_selection(inp)
    data = res["data"]
    parallel = inp.arrangement == "parallel"
    n = inp.working
    years = [s.year for s in inp.stages]
    t = inp.design_year

    # the demand as a weighted mean of the stages either side
    if t in years:
        mld = inp.stages[years.index(t)].demand_mld
    else:
        j = next(i for i, y in enumerate(years) if y > t)
        (y0, d0), (y1, d1) = (inp.stages[j - 1].year, inp.stages[j - 1].demand_mld), (inp.stages[j].year, inp.stages[j].demand_mld)
        mld = (d0 * (y1 - t) + d1 * (t - y0)) / (y1 - y0)
    litres = mld * 1e6 * inp.max_day_factor * (1 + inp.treatment_pct / 100)
    q_d = litres / (inp.hours * 3600) / 1000  # m3/s
    near(f"{name}: demand", data["demand_mld"], mld)
    near(f"{name}: flow", data["flow"], q_d)

    def friction(q: float, d: float, length: float) -> float:
        if q <= 0:
            return 0.0
        if inp.formula == "hazen_williams":
            ln_s = (math.log(q) - math.log(0.849) - math.log(inp.c_value) - math.log(math.pi / 4) - 2 * math.log(d)
                    - 0.63 * math.log(d / 4)) / 0.54
            return math.exp(ln_s) * length
        v = q / (math.pi / 4 * d * d)
        f = colebrook_bisect(v * d / NU, inp.roughness_mm / 1000 / d)
        return f * length / d * v * v / (2 * G)

    def fittings(q: float, d: float, k: float) -> float:
        v = q / (math.pi / 4 * d * d)
        return k * v * v / (2 * G)

    d_main, d_s, d_p = inp.bore_mm / 1000, inp.suction_mm / 1000, inp.delivery_mm / 1000

    def main(q: float) -> float:
        return friction(q, d_main, inp.main_length_m) * (1 + inp.main_minor_pct / 100)

    def suction(q: float) -> float:
        return friction(q, d_s, inp.suction_length_m) + fittings(q, d_s, inp.suction_k)

    def pipework(q: float) -> float:
        return suction(q) + friction(q, d_p, inp.delivery_length_m) + fittings(q, d_p, inp.delivery_k)

    top = inp.delivery_level_m + inp.residual_m
    levels = {"lowest": inp.low_level_m, "highest": inp.high_level_m}
    static = {lv: top - z for lv, z in levels.items()}
    near(f"{name}: static at the lowest", data["static_lowest"], static["lowest"])
    near(f"{name}: static at the highest", data["static_highest"], static["highest"])
    near(f"{name}: main's loss at the design flow", data["main_loss"], main(q_d))

    qs = [p.flow_lps / 1000 for p in inp.curve]
    hs = [p.head_m for p in inp.curve]
    es = [p.efficiency_pct / 100 for p in inp.curve]
    rs = [p.npshr_m for p in inp.curve]
    i_b = 0
    for i, e in enumerate(es):
        if e > es[i_b]:
            i_b = i
    near(f"{name}: best efficiency flow", data["best_flow"], qs[i_b])
    heads = 1 if parallel else n

    z = inp.pump_level_m if inp.elevation_m is None else inp.elevation_m
    atm = 10.33 * ((288.15 - 0.0065 * z) / 288.15) ** 5.25588
    vap = math.exp(math.log(10) * (8.07131 - 1730.63 / (233.426 + inp.temperature_c))) * 133.322 / (1000 * G)
    tetens = 610.78 * math.exp(17.27 * inp.temperature_c / (inp.temperature_c + 237.3)) / (1000 * G)
    near(f"{name}: atmosphere", data["atmosphere"], atm)
    near(f"{name}: vapour", data["vapour"], vap)
    near(f"{name}: vapour against Tetens", data["vapour"], tetens, rel=0.015)

    runs = [(k, lv) for k in range(n, 0, -1) for lv in ("lowest", "highest")] if parallel else [(n, lv) for lv in ("lowest", "highest")]
    want = []
    for k, lv in runs:
        share = k if parallel else 1

        def balance(q, share=share, lv=lv):
            return heads * read(qs, hs, q) - pipework(q) - static[lv] - main(share * q)

        if balance(0.0) <= 0:
            q, on, flows = 0.0, True, False
        else:
            flows = True
            q, on = None, False
            for a, b in zip(qs, qs[1:], strict=False):
                if balance(a) >= 0 >= balance(b):
                    q, on = illinois(balance, a, b), True
                    break
            if q is None:
                hi = 2 * qs[-1]
                while balance(hi) > 0:
                    hi *= 2
                q = illinois(balance, qs[-1], hi)
        h = read(qs, hs, q)
        eta = read(qs, es, q) if on and flows else None
        req = read(qs, rs, q) if on and flows else None
        power = 1000 * G * q * h / eta / 1000 if eta else None
        avail = atm - vap + levels[lv] - inp.pump_level_m - suction(q)
        want.append({"running": k, "level": lv, "flow": share * q, "pump_flow": q, "head": h, "efficiency": eta, "power": power,
                     "npsh_a": avail, "npsh_r": req, "on_curve": on, "flows": flows})

    got = data["points"]
    equal(f"{name}: operating points", [(p["running"], p["level"]) for p in got], [(p["running"], p["level"]) for p in want])
    for g, w in zip(got, want, strict=False):
        tag = f"{name}: {w['running']} at {w['level']}"
        equal(f"{tag}, flowing", g["flows"], w["flows"])
        equal(f"{tag}, on the curve", g["on_curve"], w["on_curve"])
        for key in ("flow", "pump_flow", "head", "npsh_a"):
            near(f"{tag}, {key}", g[key], w[key], rel=1e-6)
        for key in ("efficiency", "power", "npsh_r"):
            if w[key] is None:
                equal(f"{tag}, {key}", g[key], None)
            else:
                near(f"{tag}, {key}", g[key], w[key], rel=1e-6)

    # the motor: the greatest power, its margin, the next rating down the table from the top
    powers = [p["power"] for p in want if p["power"] is not None]
    p_max = max(powers) if powers else 0.0
    need = p_max * (1 + inp.motor_margin_pct / 100)
    if inp.motor_kw is not None:
        motor = inp.motor_kw
    else:
        motor = RATINGS[-1]
        for r in reversed(RATINGS):
            if r >= need * (1 - 1e-9):
                motor = r
    near(f"{name}: greatest power", data["greatest_power"], p_max, rel=1e-6)
    near(f"{name}: motor", data["motor_kw"], motor)

    duty = {lv: next(p for p in want if p["running"] == n and p["level"] == lv) for lv in ("lowest", "highest")}
    e_ml = None
    if duty["lowest"]["power"] is not None and duty["highest"]["power"] is not None:
        # kilowatt-hours for a megalitre: the stations' input power over the megalitres an hour, at each level
        per = [n * duty[lv]["power"] / (inp.motor_efficiency_pct / 100) / (duty[lv]["flow"] * 3600 / 1000) for lv in ("lowest", "highest")]
        e_ml = sum(per) / 2
        near(f"{name}: energy for a megalitre", data["energy_kwh_ml"], e_ml, rel=1e-6)
        near(f"{name}: energy for the day", data["energy_kwh_day"], e_ml * litres / 1e6, rel=1e-6)
        near(f"{name}: energy's cost", data["energy_cost"], e_ml * litres / 1e6 * 365 * inp.energy_rate, rel=1e-6)
    else:
        equal(f"{name}: no energy", data["energy_kwh_ml"], None)

    # the checks
    checks = {i["id"]: i for s in res["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"}
    expect: dict[str, bool] = {}
    if len(years) > 1:
        expect["design_period"] = t - years[0] >= PERIOD
    expect["standby"] = inp.standby >= max(1, math.ceil(inp.standby_pct * n / 100 - 1e-9))
    expect["shut_off"] = heads * hs[0] >= static["lowest"] - 1e-9
    for p in want:
        if p["flows"]:
            expect[f"curve_{p['running']}_{p['level']}"] = p["pump_flow"] <= qs[-1] + 1e-12
    expect["duty"] = duty["lowest"]["flow"] >= q_d * (1 - 1e-9)
    expect["region_low"] = duty["lowest"]["pump_flow"] >= inp.region_low_pct / 100 * qs[i_b] * (1 - 1e-9)
    expect["region_high"] = duty["highest"]["pump_flow"] <= inp.region_high_pct / 100 * qs[i_b] * (1 + 1e-9)
    q_top = duty["highest"]["pump_flow"]
    expect["suction_velocity"] = q_top / (math.pi / 4 * d_s ** 2) <= inp.suction_v_max * (1 + 1e-9)
    expect["delivery_velocity"] = q_top / (math.pi / 4 * d_p ** 2) <= inp.delivery_v_max * (1 + 1e-9)
    for p in want:
        if p["npsh_r"] is not None:
            expect[f"npsh_{p['running']}_{p['level']}"] = p["npsh_a"] >= (p["npsh_r"] + inp.npsh_margin_m) * (1 - 1e-9)
    expect["motor"] = motor >= need * (1 - 1e-9)
    equal(f"{name}: the checks", sorted(checks), sorted(expect))
    for cid, ok in expect.items():
        if cid in checks:
            equal(f"{name}: check {cid}", checks[cid]["ok"], ok)
    equal(f"{name}: status", res["status"], "ok" if all(expect.values()) else "not_ok")

    # key results
    keys = {k["label"]: k["value"] for k in res["key_results"]}
    near(f"{name}: key design flow", keys["Design flow"], round(q_d * 1000, 1))
    near(f"{name}: key duty flow", keys["Duty flow"], round(duty["lowest"]["flow"] * 1000, 1))
    near(f"{name}: key motor", keys["Motor"], motor)
    if e_ml is not None:
        near(f"{name}: key energy", keys["Energy"], round(e_ml))
    else:
        equal(f"{name}: no key energy", "Energy" in keys, False)
    margins = [p["npsh_a"] - p["npsh_r"] for p in want if p["npsh_r"] is not None]
    if margins:
        near(f"{name}: key NPSH margin", keys["Least NPSH margin"], round(min(margins), 2))

    # the notes
    flags = res["sheet"]["flags"]
    equal(f"{name}: notes of no flow", sum(1 for f in flags if f["level"] == "error"), sum(1 for p in want if not p["flows"]))
    equal(f"{name}: notes beyond the curve", sum(1 for f in flags if "runs beyond its curve published, to" in f["message"]),
          sum(1 for p in want if p["flows"] and not p["on_curve"]))
    equal(f"{name}: note of a suction lift", any("suction lift" in f["message"] for f in flags), inp.pump_level_m > inp.low_level_m)


def main() -> int:
    bad: list[str] = []
    n_values = 0

    def near(label: str, got: float, want: float, rel: float = 1e-7) -> None:
        nonlocal n_values
        n_values += 1
        if got is None or abs(got - want) > rel * max(abs(want), 1.0) + 1e-6:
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
    print(f"OK: {n_values} values of {len(CASES)} pumping stations (flow, the system, the operating points, NPSH, the motor, the energy) "
          "agree with the independent hand check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
