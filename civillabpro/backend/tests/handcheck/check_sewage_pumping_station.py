#!/usr/bin/env python3
"""Independent hand check of the sewage pumping station (SEW-020), by other routes than the engine's:

  * the pumps' design flow and average as weighted means of the first and design years' (the engine adds the share of the increase);
  * the levels counted up from the lowest water level (the engine steps down from the top water level);
  * Hazen-Williams worked in logarithms from the flow (the engine works from the velocity); Darcy-Weisbach with the friction factor
    found by bisection on Colebrook-White's equation (the engine iterates on 1 / sqrt(f));
  * the pump's curve read by a binary search for the segment; the operating point by regula falsi (the Illinois method) within the
    segment of the curve where the balance of heads changes sign, or on the last segment carried on (the engine bisects the curve);
  * the lead pump's cycle, the time its band takes to fill and to empty, minimised over the inflow by a golden-section search (the
    engine takes the least at half the pump's flow, V = T q / 4); the wet well's size stepped up by tenths of a metre;
  * the detention in litres over litres a second; the wave speed as 1425 sqrt(E e / (E e + K D)); the atmosphere through the
    temperature lapse of the standard atmosphere and the vapour pressure by Antoine's equation in natural logarithms;
  * the motor from a table of ratings searched from the top; the energy as the stations' input power over the megalitres an hour;
  * the checks, the status, the key results and the notes.

Cases: the worked example; two pumps working in a rectangular well; three working with one standby, too few; Darcy-Weisbach; pumps
too weak for the lift; a low lift that runs a pump beyond its curve; a wet well entered too small; one so large the sewage stands too
long; a main unprotected against the surge; the pumps' year too soon; a motor entered too small; a main too large to clean itself; a
residual head, a margin below the invert and frequent starts; an average inflow that two of three pumps carry; a larger pump, its
well sized by its cycle.

Run:  python tests/handcheck/check_sewage_pumping_station.py
"""

from __future__ import annotations

import bisect
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from app.modules.sewerage.domain.pumping_station import StationInput, design_sewage_pumping_station  # noqa: E402

G, NU, K = 9.81, 1.0e-6, 2.07e9
CIVIL, MACHINERY = 30, 15  # the manual's design periods, years: the civil works, the pumping machinery
RATINGS = [0.37, 0.55, 0.75, 1.1, 1.5, 2.2, 3.7, 5.5, 7.5, 9.3, 11, 15, 18.5, 22, 30, 37, 45, 55, 75, 90, 110, 132, 160, 200, 250, 315,
           355, 400, 450, 500, 560, 630, 710, 800, 900, 1000]
E_PIPE = {"di_cml": 1.7e11, "ci": 1.0e11, "ms_lined": 2.07e11, "psc": 3.5e10, "pvc": 3.0e9, "hdpe": 0.9e9}
LEVELS = ("lowest", "highest")


def curve(*rows):
    return [{"flow_lps": q, "head_m": h, "efficiency_pct": e} for q, h, e in rows]


BASE = ((0, 33.0, 0.0), (10, 32.0, 40.0), (20, 29.6, 62.0), (25, 27.6, 69.0), (30, 25.0, 72.0), (35, 21.8, 70.0), (40, 18.0, 63.0),
        (45, 13.6, 52.0))
HALF = curve(*[(q / 2, h, e) for q, h, e in BASE])
THIRD = curve(*[(q / 3, h, e) for q, h, e in BASE])
BIG = curve((0, 30.0, 0.0), (10, 29.5, 45.0), (20, 28.0, 66.0), (30, 25.5, 76.0), (35, 23.8, 78.0), (40, 21.5, 77.0), (50, 15.5, 68.0))

CASES = [
    ("worked example", {}),
    ("two working in a rectangular well", {"working": 2, "standby": 1, "curve": HALF, "shape": "rectangular", "breadth_m": 2.0,
                                           "least_size_m": 2.5, "delivery_mm": 100, "bore_mm": 150.0, "main_length_m": 400.0,
                                           "delivery_level_m": 594.0}),
    ("three working, one standby", {"working": 3, "standby": 1, "curve": THIRD, "delivery_mm": 100, "step_m": 0.2}),
    ("Darcy-Weisbach", {"formula": "darcy_weisbach", "c_value": None, "roughness_mm": 0.6}),
    ("pumps too weak", {"delivery_level_m": 620.0}),
    ("beyond the curve on a low lift", {"delivery_level_m": 586.0, "main_length_m": 300.0}),
    ("a wet well entered too small", {"size_m": 2.0}),
    ("a wet well so large the sewage stands", {"size_m": 5.5, "band_m": 1.2}),
    ("a main unprotected", {"protection": "none"}),
    ("the pumps' year too soon", {"pumps_year": 2036}),
    ("a motor entered too small", {"motor_kw": 11.0}),
    ("a main too large to clean itself", {"bore_mm": 300.0}),
    ("a residual head, a margin and frequent starts", {"residual_m": 1.5, "top_margin_m": 0.1, "starts_per_hour": 10.0, "submergence_m": 0.9,
                                                       "least_size_m": 2.0, "main_level_m": 584.0, "temperature_c": 38.0}),
    ("an average that two of three pumps carry", {"present_average_lps": 14.0, "present_peak_lps": 24.0, "design_average_lps": 18.0,
                                                  "design_peak_lps": 36.0, "working": 3, "standby": 2, "curve": THIRD, "delivery_mm": 100,
                                                  "step_m": 0.2}),
    ("a larger pump, the well sized by its cycle", {"curve": BIG, "least_size_m": 2.0, "band_m": 0.8, "starts_per_hour": 8.0,
                                                    "main_length_m": 1100.0, "c_value": 130.0, "delivery_mm": 200}),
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


def golden_min(f, a: float, b: float) -> float:
    """The least of f on [a, b], by the golden section."""
    r = (math.sqrt(5) - 1) / 2
    c, d = b - r * (b - a), a + r * (b - a)
    for _ in range(200):
        if f(c) < f(d):
            b = d
        else:
            a = c
        c, d = b - r * (b - a), a + r * (b - a)
    return f((a + b) / 2)


def check_case(name: str, given: dict, near, equal) -> None:
    """One pumping station, worked by hand and compared with the engine's."""
    inp = StationInput.model_validate(given)
    res = design_sewage_pumping_station(inp)
    data = res["data"]
    n = inp.working
    t0, td = inp.first_year, inp.design_year
    tp = inp.pumps_year if inp.pumps_year is not None else min(t0 + MACHINERY, td)

    # the flows of the pumps' year as weighted means of the two years'
    w0, w1 = (td - tp) / (td - t0), (tp - t0) / (td - t0)
    q_p = (inp.present_peak_lps * w0 + inp.design_peak_lps * w1) / 1000
    q_ap = (inp.present_average_lps * w0 + inp.design_average_lps * w1) / 1000
    equal(f"{name}: pumps' year", data["pumps_year"], tp)
    near(f"{name}: design flow", data["design_flow"], q_p)
    near(f"{name}: average flow", data["average_flow"], q_ap)
    near(f"{name}: a pump's design flow", data["pump_flow"], q_p / n)

    # the levels counted up from the lowest water level
    top = inp.invert_m - inp.top_margin_m
    low = top - (n - 1) * inp.step_m - inp.band_m
    starts = [low + inp.band_m + j * inp.step_m for j in range(n)]
    floor = low - inp.submergence_m
    near(f"{name}: top water level", data["top_level"], top)
    near(f"{name}: lowest water level", data["lowest_level"], low)
    equal(f"{name}: start levels", len(data["starts"]), n)
    for j, z in enumerate(starts):
        near(f"{name}: start level {j + 1}", data["starts"][j], z)
    near(f"{name}: floor", data["floor"], floor)
    near(f"{name}: depth", data["depth"], inp.ground_m - floor)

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

    d_main, d_p = inp.bore_mm / 1000, inp.delivery_mm / 1000
    a_main = math.pi / 4 * d_main ** 2

    def main(q: float) -> float:
        return friction(q, d_main, inp.main_length_m) * (1 + inp.main_minor_pct / 100)

    def pipework(q: float) -> float:
        v = q / (math.pi / 4 * d_p * d_p)
        return friction(q, d_p, inp.delivery_length_m) + inp.delivery_k * v * v / (2 * G)

    delivery = inp.delivery_level_m + inp.residual_m
    levels = {"lowest": low, "highest": top}
    static = {lv: delivery - z for lv, z in levels.items()}
    near(f"{name}: static at the lowest", data["static_lowest"], static["lowest"])
    near(f"{name}: static at the top", data["static_highest"], static["highest"])
    near(f"{name}: main's loss at the design flow", data["main_loss"], main(q_p), rel=1e-6)

    qs = [p.flow_lps / 1000 for p in inp.curve]
    hs = [p.head_m for p in inp.curve]
    es = [p.efficiency_pct / 100 for p in inp.curve]
    i_b = 0
    for i, e in enumerate(es):
        if e > es[i_b]:
            i_b = i
    near(f"{name}: best efficiency flow", data["best_flow"], qs[i_b])

    want = []
    for k, lv in [(k, lv) for k in range(n, 0, -1) for lv in LEVELS]:
        def balance(q, k=k, lv=lv):
            return read(qs, hs, q) - pipework(q) - static[lv] - main(k * q)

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
        power = 1000 * G * q * h / eta / 1000 if eta else None
        want.append({"running": k, "level": lv, "flow": k * q, "pump_flow": q, "head": h, "efficiency": eta, "power": power,
                     "velocity": k * q / a_main, "on_curve": on, "flows": flows})

    got = data["points"]
    equal(f"{name}: operating points", [(p["running"], p["level"]) for p in got], [(p["running"], p["level"]) for p in want])
    for g, w in zip(got, want, strict=False):
        tag = f"{name}: {w['running']} at {w['level']}"
        equal(f"{tag}, flowing", g["flows"], w["flows"])
        equal(f"{tag}, on the curve", g["on_curve"], w["on_curve"])
        for key in ("flow", "pump_flow", "head", "velocity"):
            near(f"{tag}, {key}", g[key], w[key], rel=1e-6)
        for key in ("efficiency", "power"):
            if w[key] is None:
                equal(f"{tag}, {key}", g[key], None)
            else:
                near(f"{tag}, {key}", g[key], w[key], rel=1e-6)

    def point(k: int, lv: str) -> dict:
        return next(p for p in want if p["running"] == k and p["level"] == lv)

    duty_low, duty_top = point(n, "lowest"), point(n, "highest")
    near(f"{name}: duty flow", data["duty_flow"], duty_low["flow"], rel=1e-6)

    # the wet well: the lead pump's cycle least over the inflow, by the golden section
    q_l = point(1, "highest")["pump_flow"]
    near(f"{name}: lead pump's flow", data["lead_flow"], q_l, rel=1e-6)
    t_least = 60 / inp.starts_per_hour * 60  # seconds
    if q_l > 0:
        worst = golden_min(lambda x: 1 / x + 1 / (q_l - x), q_l * 1e-6, q_l * (1 - 1e-6))  # seconds for a cubic metre of band
        v_c = t_least / worst
    else:
        v_c = 0.0
    near(f"{name}: cycle's volume", data["cycle_volume"], v_c, rel=1e-6)
    circular = inp.shape == "circular"
    need = 2 * math.sqrt(v_c / inp.band_m / math.pi) if circular else v_c / inp.band_m / inp.breadth_m
    if inp.size_m is not None:
        size = inp.size_m
    else:
        tenths = 0
        while tenths / 10 < max(need, inp.least_size_m) - 1e-9:
            tenths += 1
        size = tenths / 10
    near(f"{name}: size", data["size"], size)
    area = math.pi * size * size / 4 if circular else size * inp.breadth_m
    near(f"{name}: area", data["area"], area)
    band = area * inp.band_m
    near(f"{name}: band's volume", data["band_volume"], band)
    if q_l > 0:
        near(f"{name}: least cycle as built", data["cycle_min"], band * (1 / (q_l / 2) + 1 / (q_l / 2)) / 60, rel=1e-6)
    effective = area * (top - low)
    detention = effective * 1000 / inp.present_average_lps / 60
    near(f"{name}: detention", data["detention_min"], detention)

    # the motor: the greatest power, its margin, the next rating down the table from the top
    powers = [p["power"] for p in want if p["power"] is not None]
    p_max = max(powers) if powers else 0.0
    need_kw = p_max * (1 + inp.motor_margin_pct / 100)
    if inp.motor_kw is not None:
        motor = inp.motor_kw
    else:
        motor = RATINGS[-1]
        for r in reversed(RATINGS):
            if r >= need_kw * (1 - 1e-9):
                motor = r
    near(f"{name}: greatest power", data["greatest_power"], p_max, rel=1e-6)
    near(f"{name}: motor", data["motor_kw"], motor)

    # the surge of a power failure at the station
    modulus = E_PIPE[inp.material]
    a = 1425 * math.sqrt(modulus * inp.wall_mm / (modulus * inp.wall_mm + K * inp.bore_mm))
    near(f"{name}: wave speed", data["wave_speed"], a)
    surge = a * duty_top["velocity"] / G
    near(f"{name}: surge", data["surge"], surge, rel=1e-6)
    used = surge if inp.protection == "none" else min(surge, inp.surge_limit_m)
    near(f"{name}: surge used", data["surge_used"], used, rel=1e-6)
    working = delivery + main(duty_top["flow"]) - inp.main_level_m
    near(f"{name}: working head", data["working_head"], working, rel=1e-6)
    atm = 10.33 * ((288.15 - 0.0065 * inp.main_level_m) / 288.15) ** 5.25588
    vap = math.exp(math.log(10) * (8.07131 - 1730.63 / (233.426 + inp.temperature_c))) * 133.322 / (1000 * G)

    # the energy: the pumps that carry the average, their input power over the megalitres an hour
    k_e = n
    for k in range(n, 0, -1):
        if point(k, "lowest")["flow"] >= q_ap:
            k_e = k
    equal(f"{name}: pumps for the energy", data["energy_pumps"], k_e)
    run = [point(k_e, lv) for lv in LEVELS]
    if all(p["power"] is not None for p in run):
        per = [k_e * p["power"] / (inp.motor_efficiency_pct / 100) / (p["flow"] * 3600 / 1000) for p in run]
        e_ml = sum(per) / 2
        near(f"{name}: energy for a megalitre", data["energy_kwh_ml"], e_ml, rel=1e-6)
        near(f"{name}: energy for a day", data["energy_kwh_day"], e_ml * q_ap * 86.4, rel=1e-6)
        near(f"{name}: energy's cost", data["energy_cost"], e_ml * q_ap * 86.4 * 365 * inp.energy_rate, rel=1e-6)
    else:
        equal(f"{name}: no energy", data["energy_kwh_ml"], None)

    # the checks
    checks = {i["id"]: i for s in res["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"}
    expect: dict[str, bool] = {
        "design_period_civil": td - t0 >= CIVIL,
        "design_period_pumps": tp - t0 >= MACHINERY,
        "standby": inp.standby >= max(1, math.ceil(inp.standby_pct * n / 100 - 1e-9)),
        "shut_off": hs[0] >= static["lowest"] - 1e-9,
    }
    for p in want:
        if p["flows"]:
            expect[f"curve_{p['running']}_{p['level']}"] = p["pump_flow"] <= qs[-1] + 1e-12
    expect["duty"] = duty_low["flow"] >= q_p * (1 - 1e-9)
    expect["region_low"] = duty_low["pump_flow"] >= inp.region_low_pct / 100 * qs[i_b] * (1 - 1e-9)
    expect["region_high"] = duty_top["pump_flow"] <= inp.region_high_pct / 100 * qs[i_b] * (1 + 1e-9)
    expect["delivery_velocity"] = duty_top["pump_flow"] / (math.pi / 4 * d_p ** 2) <= inp.delivery_v_max * (1 + 1e-9)
    expect["main_least"] = point(1, "lowest")["velocity"] >= inp.v_min * (1 - 1e-9)
    expect["main_greatest"] = duty_top["velocity"] <= inp.v_max * (1 + 1e-9)
    expect["main_design"] = inp.design_peak_lps / 1000 / a_main <= inp.v_max * (1 + 1e-9)
    expect["cycle"] = band >= v_c * (1 - 1e-9)
    expect["detention"] = detention <= inp.detention_max_min * (1 + 1e-9)
    expect["motor"] = motor >= need_kw * (1 - 1e-9)
    expect["working_pressure"] = working <= inp.working_rating_m * (1 + 1e-9)
    expect["surge_pressure"] = working + used <= inp.surge_rating_m * (1 + 1e-9)
    expect["vapour"] = working - used + atm >= vap
    equal(f"{name}: the checks", sorted(checks), sorted(expect))
    for cid, ok in expect.items():
        if cid in checks:
            equal(f"{name}: check {cid}", checks[cid]["ok"], ok)
    equal(f"{name}: status", res["status"], "ok" if all(expect.values()) else "not_ok")

    # key results
    keys = {k["label"]: k["value"] for k in res["key_results"]}
    near(f"{name}: key design flow", keys[f"Design flow of the pumps, {tp}"], round(q_p * 1000, 2))
    near(f"{name}: key duty flow", keys["Duty flow"], round(duty_low["flow"] * 1000, 2))
    near(f"{name}: key motor", keys["Motor"], motor)
    near(f"{name}: key detention", keys[f"Detention at the average flow, {t0}"], round(detention, 1))
    near(f"{name}: key velocity", keys["Velocity in the main, one pump"], round(point(1, "lowest")["velocity"], 2))
    plan = f"{size:g} m dia" if circular else f"{size:g} x {inp.breadth_m:g} m"
    equal(f"{name}: key wet well", keys["Wet well"], f"{plan}, {inp.ground_m - floor:.2f} m deep")

    # the notes
    flags = res["sheet"]["flags"]
    text = " ".join(f["message"] for f in flags)
    equal(f"{name}: notes of no flow", sum(1 for f in flags if f["level"] == "error"), sum(1 for p in want if not p["flows"]))
    equal(f"{name}: notes beyond the curve", sum(1 for f in flags if "runs beyond its curve published, to" in f["message"]),
          sum(1 for p in want if p["flows"] and not p["on_curve"]))
    equal(f"{name}: note of the later pumps", "a selection of their own in the same wet well" in text,
          duty_low["flows"] and inp.design_peak_lps / 1000 > duty_low["flow"] + 1e-12)
    equal(f"{name}: note of the layout", "as large as the pumps' layout asks" in text, inp.size_m is None and inp.least_size_m >= need - 1e-9)
    equal(f"{name}: note of the protection", "Unprotected, the surge would be" in text, inp.protection == "limited" and inp.surge_limit_m < surge)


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
    print(f"OK: {n_values} values of {len(CASES)} sewage pumping stations (the flows, the wet well's levels and cycle, the operating points, "
          "the main's velocities, the motor, the surge, the energy) agree with the independent hand check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
