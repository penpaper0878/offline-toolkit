#!/usr/bin/env python3
"""Independent hand check of the water treatment plant (WAT-060), by other routes than the engine's:

  * the design year's demand as a weighted mean of the stages either side, and the design flow from the litres of the day over the
    seconds the plant runs (the engine divides cubic metres by hours);
  * the water's viscosity by Vogel's equation written with the natural exponential, itself held to the viscosity tabulated from 10 to
    40 degrees C;
  * every size the engine rounds up to 0.1 m (the aerator, the mixer's side and depth, the flocculator, the clariflocculator, the
    filters' width and length) by searching whole decimetres for the least that serves, and a trough's depth by steps of 0.05 m;
  * the powers as the power a cubic metre takes, mu G^2, times the volume; the paddles' area from the drag on them, F = P / v_r and
    A = 2 F / (C_D rho v_r^2);
  * the filters by counting up even numbers; the laterals counted along the manifold, the perforations by the least count that
    serves, the pipes and motors by scanning the sizes made (restated here);
  * the water at a trough's upper end by bisection on Q = 1.38 b h^1.5 (the engine takes the root);
  * the alum and chlorine in litres and milligrams;
  * the plant's capacity by bisection on the flow for each check bound by it, worked from the units' sizes, and the year the demand
    reaches it by bisection along the stages;
  * the checks, the status, the key results, the notes and the chart.

Cases: the worked example; no aerator; an aerator entered too small with too short a fall, and one too tall; a flash mixer held too
short at a low gradient, and one held too long; two mixers and warm water; flocculators entered too small and stirred too hard, held
too long and stirred too gently, with too small a G t and with too large a one; a clariflocculator entered too small; a shallow
clarifier; one clariflocculator whose weir governs; filters entered too few, and one filter alone; poor sand, and sand too fine;
perforations too few and too many; a hard wash; troughs entered too few; no water allowed for treatment; chlorination short in every
way; a design year too soon, and the last stage's; one stage; the maximum day all day; a large plant and a small one; stages unevenly
spaced; tighter limits for the clarifiers and filters, which wash more. Inputs refused, a clariflocculator too small to hold its flocculator, and
faulty engines the check must catch.

Run:  python tests/handcheck/check_treatment.py
"""

from __future__ import annotations

import dataclasses
import math
import pathlib
import sys
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from pydantic import ValidationError  # noqa: E402

from app.engineering import hydraulics  # noqa: E402
from app.modules.water.domain import treatment as tp  # noqa: E402
from app.modules.water.domain.treatment import TreatmentInput, design_treatment_plant  # noqa: E402

PERIOD = 15  # Table 2.1, treatment units
RHO = 1000.0
# The motors' ratings (kW) and pipes' bores (mm) made, restated
MOTORS = (0.37, 0.55, 0.75, 1.1, 1.5, 2.2, 3.7, 5.5, 7.5, 9.3, 11, 15, 18.5, 22, 30, 37, 45, 55, 75, 90, 110, 132, 160, 200, 250, 315, 355,
          400, 450, 500, 560, 630, 710, 800, 900, 1000)
BORES = (25, 32, 40, 50, 65, 80, 100, 125, 150, 200, 250, 300, 350, 400, 450, 500, 600, 700, 800, 900, 1000, 1100, 1200, 1400, 1600, 1800,
         2000, 2200, 2400, 2600, 2800, 3000)
# The dynamic viscosity of water, mPa s, as tabulated
TABLE_MU = {10: 1.3059, 15: 1.1375, 20: 1.0016, 25: 0.8900, 30: 0.7972, 35: 0.7191, 40: 0.6527}
# The criteria, as commonly published from the manual, restated
FALL = (1.0, 3.0)
MIX = (30.0, 60.0, 300.0)
FLOC = (10.0, 40.0, 10.0, 75.0, 1.0e4, 1.0e5, 0.2, 0.6, 0.10, 0.25)
SAND = (0.6, 0.45, 0.70, 1.7)
HOLES = (0.2, 0.5)
WHISKER = 1e-9


def stages(*rows):
    return [{"year": y, "demand_mld": q} for y, q in rows]


# (name, overrides, the checks that must fail)
CASES = [
    ("worked example", {}, set()),
    ("no aerator", {"aerator": False}, set()),
    ("an aerator too small with too short a fall", {"aerator_diameter_m": 5.0, "aerator_steps": 3, "aerator_rise_m": 0.25},
     {"aerator_area", "aerator_fall_low"}),
    ("an aerator too tall", {"aerator_steps": 8, "aerator_rise_m": 0.45}, {"aerator_fall_high"}),
    ("a mixer held too short at a low gradient", {"mixer_detention_s": 20.0, "mixer_g": 250.0}, {"mixer_detention_low", "mixer_gradient"}),
    ("a mixer held too long", {"mixer_detention_s": 90.0}, {"mixer_detention_high"}),
    ("two mixers, the water warm", {"mixers": 2, "temperature_c": 30.0}, set()),
    ("flocculators too small, stirred too hard", {"floc_diameter_m": 6.0, "floc_g": 90.0, "paddle_velocity": 0.7},
     {"floc_detention_low", "floc_gradient_high", "paddle_velocity_high", "paddle_share_high"}),
    ("flocculators held too long, stirred too gently", {"floc_detention_min": 45.0, "floc_g": 8.0, "paddle_velocity": 0.15},
     {"floc_detention_high", "floc_gradient_low", "paddle_velocity_low", "paddle_share_high"}),
    ("too small a G t", {"floc_detention_min": 10.0, "floc_g": 12.0}, {"floc_gt_low", "paddle_share_low"}),
    ("too large a G t", {"floc_detention_min": 39.0, "floc_g": 75.0, "paddle_velocity": 0.6}, {"floc_gt_high", "paddle_share_high"}),
    ("a clariflocculator too small", {"clar_diameter_m": 24.0}, {"surface_loading", "clarifier_detention"}),
    ("a shallow clarifier", {"clar_depth_m": 2.5}, set()),
    ("one clariflocculator, the weir governing", {"clariflocculators": 1, "weir_max": 200.0}, set()),
    ("filters too few", {"filters": 2}, {"filter_area"}),
    ("one filter", {"filters": 1, "filter_area_max": 200.0}, {"filters", "filter_area", "lateral_length"}),
    ("poor sand at a fast rate", {"filter_rate": 150.0, "sand_m": 0.5, "sand_es_mm": 0.8, "sand_uc": 1.9},
     {"sand_depth", "sand_size_high", "sand_uniformity"}),
    ("sand too fine", {"sand_es_mm": 0.35}, {"sand_size_low"}),
    ("perforations too few", {"perforation_pct": 0.15, "lateral_spacing_m": 0.3, "perforation_mm": 8.0}, {"perforations_low"}),
    ("perforations too many", {"perforation_pct": 0.6}, {"perforations_high"}),
    ("a hard wash", {"wash_rate": 0.8, "wash_min": 10.0}, {"wash_water"}),
    ("troughs too few", {"troughs": 3}, {"trough_spacing"}),
    ("no water allowed for treatment", {"treatment_pct": 0.0}, {"wash_water"}),
    ("chlorination short", {"chlorinator_kgh": 3.0, "chlorinators_standby": 0, "cl_residual_mgl": 0.1, "contact_min": 20.0},
     {"chlorinators", "chlorinator_standby", "residual", "contact"}),
    ("a design year too soon", {"design_year": 2035}, {"design_period"}),
    ("the last stage's year", {"design_year": 2058}, set()),
    ("one stage", {"stages": stages((2043, 24.803)), "design_year": 2043}, set()),
    ("the maximum day all day", {"max_day_factor": 1.2, "hours": 24.0, "treatment_pct": 3.0}, {"wash_water"}),
    ("a large plant", {"stages": stages((2028, 150.0), (2043, 200.0)), "mixers": 2, "clariflocculators": 4, "paddle_velocity": 0.6,
                       "chlorinators": 2, "chlorinator_kgh": 20.0}, set()),
    ("a small plant", {"stages": stages((2028, 0.8), (2043, 1.2)), "clariflocculators": 1, "paddle_velocity": 0.3, "chlorinator_kgh": 0.5,
                       "cl_container_kg": 100.0}, set()),
    ("stages unevenly spaced", {"stages": stages((2028, 20.018), (2040, 23.5), (2058, 30.423)), "design_year": 2045}, set()),
    ("tighter limits, more wash water", {"sor_max": 25.0, "clar_detention_h": 3.0, "weir_max": 150.0, "filter_rate": 80.0,
                                         "filter_area_max": 50.0}, {"wash_water"}),
]

STOPS = [
    ("stages out of order", {"stages": stages((2043, 24.8), (2028, 20.0))}, "in order of the years"),
    ("a design year beyond the stages", {"design_year": 2060}, "must lie within the stages"),
    ("the greatest alum dose below the average", {"alum_max_mgl": 20.0}, "greatest alum dose"),
    ("the greatest chlorine dose below the demand and residual", {"cl_max_mgl": 1.0}, "greatest chlorine dose"),
    ("no stages", {"stages": []}, "at least 1 item"),
    ("water too cold for the viscosity", {"temperature_c": 5.0}, "greater than or equal to 10"),
    ("an unknown input", {"colour": "blue"}, "Extra inputs are not permitted"),
]


def demand_in(rows: list[tuple[int, float]], t: float) -> float:
    """The demand in year t as the weighted mean of the stages either side."""
    for (ya, da), (yb, db) in zip(rows, rows[1:], strict=False):
        if ya <= t <= yb:
            return (da * (yb - t) + db * (t - ya)) / (yb - ya)
    return next(d for y, d in rows if y == t)


def viscosity(t: float) -> float:
    return 2.414e-5 * math.exp(math.log(10.0) * 247.8 / (t + 133.15))


def least(ok, step: float = 0.1, start: int = 1) -> float:
    """The least multiple of the step, from start steps up, that serves."""
    k = start
    while not ok(k * step):
        k += 1
    return round(k * step, 9)


def least_count(ok, start: int = 1) -> int:
    n = start
    while not ok(n):
        n += 1
    return n


def scan(sizes, ok):
    return next((s for s in sizes if ok(s)), None)


def bisect(f, lo: float, hi: float) -> float:
    """The root of an increasing f between lo and hi."""
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def largest(allows, hi: float = 1000.0) -> float:
    """The largest multiple of the flow a criterion allows."""
    lo = 0.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if allows(mid):
            lo = mid
        else:
            hi = mid
    return lo


def hand(inp: TreatmentInput) -> dict:
    """The whole plant worked by the routes above: the figures, the verdicts, the capacity."""
    rows = [(r.year, r.demand_mld) for r in inp.stages]
    t = inp.design_year
    h = {"rows": rows}
    dt = demand_in(rows, t)
    litres = dt * inp.max_day_factor * (1 + inp.treatment_pct / 100.0) * 1e6
    q = litres / (inp.hours * 3600.0) / 1000.0
    qh, qr = q * 3600.0, q * 86400.0
    mu = viscosity(inp.temperature_c)
    h.update(demand=dt, litres=litres, q=q, qh=qh, qr=qr, mu=mu)
    ok: dict[str, bool] = {}
    if len(rows) > 1:
        ok["design_period"] = t - rows[0][0] >= PERIOD
    bounds: dict[str, object] = {}  # each check bound by the flow: whether it allows a multiple of the flow

    # the aerator
    if inp.aerator:
        need = inp.aerator_area * qh
        dia = (least(lambda d: math.pi * d * d / 4.0 >= need * (1 - WHISKER)) if inp.aerator_diameter_m is None else inp.aerator_diameter_m)
        area = math.pi * dia * dia / 4.0
        fall = inp.aerator_steps * inp.aerator_rise_m
        h["aerator"] = {"need": need, "diameter": dia, "area": area, "fall": fall}
        ok.update(aerator_area=area >= need * (1 - WHISKER), aerator_fall_low=fall >= FALL[0] - WHISKER,
                  aerator_fall_high=fall <= FALL[1] + WHISKER)
        bounds["aerator's area"] = lambda f: area >= inp.aerator_area * f * qh
    # the alum, in litres and milligrams
    conc = inp.alum_strength_pct / 100.0 * 1000.0  # kg in a cubic metre: grams in a litre
    batch = qh * 1000.0 * inp.alum_batch_h * inp.alum_max_mgl / 1e6
    h["alum"] = {"daily": litres * inp.alum_avg_mgl / 1e6, "peak_daily": litres * inp.alum_max_mgl / 1e6,
                 "store": litres * inp.alum_avg_mgl / 1e6 * inp.alum_store_days / 1000.0, "batch": batch, "tank": batch / conc,
                 "doser": qh * 1000.0 * inp.alum_max_mgl / 1e6 / conc * 1000.0}
    # the flash mixer
    qm = q / inp.mixers
    need = qm * inp.mixer_detention_s
    side = least(lambda b: inp.mixer_depth_ratio * b ** 3 >= need * (1 - WHISKER))
    depth = least(lambda d: side * side * d >= need * (1 - WHISKER))
    vol = side * side * depth
    power = mu * inp.mixer_g ** 2 * vol
    kw = power / inp.drive_efficiency / 1000.0
    h["mixer"] = {"side": side, "depth": depth, "volume": vol, "detention": vol / qm, "power": power, "motor_need": kw,
                  "motor": scan(MOTORS, lambda m: m >= kw * (1 - WHISKER))}
    ok.update(mixer_detention_low=vol / qm >= MIX[0] - WHISKER, mixer_detention_high=vol / qm <= MIX[1] + WHISKER,
              mixer_gradient=inp.mixer_g >= MIX[2])
    bounds["flash mixer's detention, at least 30 s"] = lambda f: vol / (f * qm) >= MIX[0]
    # the flocculator
    qc = q / inp.clariflocculators
    hf = inp.floc_depth_m
    need = 60.0 * qc * inp.floc_detention_min
    dia_f = least(lambda d: math.pi * d * d * hf / 4.0 >= need * (1 - WHISKER)) if inp.floc_diameter_m is None else inp.floc_diameter_m
    vol_f = math.pi * dia_f * dia_f * hf / 4.0
    det_f = vol_f / qc / 60.0
    gt = inp.floc_g * vol_f / qc
    power_f = mu * inp.floc_g ** 2 * vol_f
    kw_f = power_f / inp.drive_efficiency / 1000.0
    v_r = inp.paddle_slip * inp.paddle_velocity
    force = power_f / v_r
    paddles = 2.0 * force / (inp.drag_coefficient * RHO * v_r * v_r)
    share = paddles / (dia_f * hf)
    h["flocculator"] = {"diameter": dia_f, "volume": vol_f, "detention": det_f, "gt": gt, "power": power_f, "motor_need": kw_f,
                        "motor": scan(MOTORS, lambda m: m >= kw_f * (1 - WHISKER)), "paddles": paddles, "share": share}
    ok.update(floc_detention_low=det_f >= FLOC[0] - WHISKER, floc_detention_high=det_f <= FLOC[1] + WHISKER,
              floc_gradient_low=inp.floc_g >= FLOC[2], floc_gradient_high=inp.floc_g <= FLOC[3], floc_gt_low=gt >= FLOC[4] * (1 - WHISKER),
              floc_gt_high=gt <= FLOC[5] * (1 + WHISKER), paddle_velocity_low=inp.paddle_velocity >= FLOC[6] - WHISKER,
              paddle_velocity_high=inp.paddle_velocity <= FLOC[7] + WHISKER, paddle_share_low=share >= FLOC[8] - WHISKER,
              paddle_share_high=share <= FLOC[9] + WHISKER)
    bounds["flocculator's detention, at least 10 minutes"] = lambda f: vol_f / (60.0 * f * qc) >= FLOC[0]
    bounds["flocculator's G t, at least 10^4"] = lambda f: inp.floc_g * vol_f / (f * qc) >= FLOC[4]
    # the clarifier round it
    inner = dia_f + 2.0 * inp.floc_wall_m
    qrc = 86400.0 * qc

    def ring(d: float) -> float:
        return math.pi * (d * d - inner * inner) / 4.0

    if inp.clar_diameter_m is None:
        dia_c = least(lambda d: d > inner and ring(d) >= qrc / inp.sor_max * (1 - WHISKER)
                      and ring(d) >= 3600.0 * qc * inp.clar_detention_h / inp.clar_depth_m * (1 - WHISKER)
                      and math.pi * d * inp.weir_max >= qrc * (1 - WHISKER), start=max(1, math.floor(inner * 10)))
    else:
        dia_c = inp.clar_diameter_m
    area_c = ring(dia_c)
    sor, det_c, weir = qrc / area_c, area_c * inp.clar_depth_m / (3600.0 * qc), qrc / (math.pi * dia_c)
    h["clarifier"] = {"inner": inner, "diameter": dia_c, "area": area_c, "sor": sor, "detention": det_c, "weir": weir}
    ok.update(surface_loading=sor <= inp.sor_max * (1 + WHISKER), clarifier_detention=det_c >= inp.clar_detention_h * (1 - WHISKER),
              weir_loading=weir <= inp.weir_max * (1 + WHISKER))
    bounds["clarifier's surface loading"] = lambda f: f * qrc / area_c <= inp.sor_max
    bounds["clarifier's detention"] = lambda f: area_c * inp.clar_depth_m / (3600.0 * f * qc) >= inp.clar_detention_h
    bounds["weir loading"] = lambda f: f * qrc / (math.pi * dia_c) <= inp.weir_max
    # the filters, counting up even numbers
    need_a = qr / inp.filter_rate
    n0 = 1.22 * math.sqrt(qr / 1000.0)

    def sizes(n: int) -> tuple[float, float]:
        each = need_a / n
        b = least(lambda x: inp.filter_ratio * x * x >= each * (1 - WHISKER))
        return b, least(lambda x: x * b >= each * (1 - WHISKER))

    if inp.filters is None:
        n = 2
        while n < n0 - WHISKER:
            n += 2
        while True:
            width, length = sizes(n)
            if width * length <= inp.filter_area_max * (1 + WHISKER):
                break
            n += 2
    else:
        n = inp.filters
        width, length = sizes(n)
    area_f = width * length
    rate = qr / (n * area_f)
    h["filters"] = {"number": n, "suggested": n0, "length": length, "width": width, "area": area_f, "rate": rate,
                    "rate_washing": qr / ((n - 1) * area_f) if n > 1 else None,
                    "depth": inp.gravel_m + inp.sand_m + inp.water_over_sand_m + inp.filter_freeboard_m}
    ok.update(filters=n >= 2, filter_area=area_f <= inp.filter_area_max * (1 + WHISKER), filtration_rate=rate <= inp.filter_rate * (1 + WHISKER),
              sand_depth=inp.sand_m >= SAND[0] - WHISKER, sand_size_low=inp.sand_es_mm >= SAND[1] - WHISKER,
              sand_size_high=inp.sand_es_mm <= SAND[2] + WHISKER, sand_uniformity=inp.sand_uc <= SAND[3] + WHISKER)
    bounds["rate of filtration"] = lambda f: f * qr / (n * area_f) <= inp.filter_rate
    # the underdrains: the laterals counted along the manifold
    per_side = sum(1 for k in range(1, 100_000) if k * inp.lateral_spacing_m <= length + WHISKER)
    n_l = 2 * per_side
    a_o = math.pi * (inp.perforation_mm / 1000.0) ** 2 / 4.0
    holes = least_count(lambda m: m * n_l * a_o >= inp.perforation_pct / 100.0 * area_f * (1 - WHISKER))
    hole_share = 100.0 * holes * n_l * a_o / area_f

    def bore(area: float) -> tuple[float, bool]:
        mm = scan(BORES, lambda b: math.pi * (b / 1000.0) ** 2 / 4.0 >= area * (1 - WHISKER))
        if mm is not None:
            return mm / 1000.0, False
        return least(lambda d: math.pi * d * d / 4.0 >= area * (1 - WHISKER)), True

    lateral, lat_order = bore(2.0 * holes * a_o)
    a_l = math.pi * lateral ** 2 / 4.0
    manifold, man_order = bore(1.5 * n_l * a_l)
    h["underdrain"] = {"laterals": n_l, "holes": holes, "share": hole_share, "lateral": lateral, "manifold": manifold}
    h["made_to_order"] = lat_order or man_order
    ok.update(perforations_low=hole_share >= HOLES[0] - WHISKER, perforations_high=hole_share <= HOLES[1] + WHISKER,
              lateral_area=a_l >= 2.0 * holes * a_o * (1 - WHISKER), lateral_length=(width / 2.0) / lateral <= 60.0 * (1 + WHISKER),
              manifold_area=math.pi * manifold ** 2 / 4.0 >= 1.5 * n_l * a_l * (1 - WHISKER))
    # the backwash and the troughs
    qw = area_f * inp.wash_rate / 60.0
    v_w = area_f * inp.wash_rate * inp.wash_min
    washes = n * inp.hours / inp.filter_run_h
    wash_share = 100.0 * washes * v_w / (dt * inp.max_day_factor * 1000.0)
    troughs = least_count(lambda k: length / k <= 2.0 * (1 + WHISKER)) if inp.troughs is None else inp.troughs
    q_t = qw / troughs
    water = bisect(lambda x: 1.38 * inp.trough_width_m * x ** 1.5 - q_t, 0.0, 10.0)
    h["backwash"] = {"flow": qw, "volume": v_w, "washes": washes, "daily": washes * v_w, "share": wash_share, "tank": inp.wash_tank_washes * v_w,
                     "troughs": troughs, "spacing": length / troughs, "trough_water": water,
                     "trough_depth": least(lambda x: x >= (water + 0.1) * (1 - WHISKER), 0.05)}
    ok.update(wash_water=wash_share <= inp.treatment_pct * (1 + WHISKER), trough_spacing=length / troughs <= 2.0 * (1 + WHISKER))
    # chlorination
    dose = inp.cl_demand_mgl + inp.cl_residual_mgl
    cl_daily = litres * dose / 1e6
    peak = qh * 1000.0 * inp.cl_max_mgl / 1e6
    capacity = inp.chlorinators * inp.chlorinator_kgh
    store = cl_daily * inp.cl_store_days
    h["chlorine"] = {"dose": dose, "daily": cl_daily, "peak": peak, "store": store,
                     "containers": 0 if store == 0 else least_count(lambda c: c * inp.cl_container_kg >= store * (1 - WHISKER)),
                     "contact": q * 60.0 * inp.contact_min}
    ok.update(residual=inp.cl_residual_mgl >= 0.2 - WHISKER, chlorinators=peak <= capacity * (1 + WHISKER),
              chlorinator_standby=inp.chlorinators_standby >= 1, contact=inp.contact_min >= 30.0)
    bounds["chlorinators' capacity"] = lambda f: f * peak <= capacity
    # the capacity, by bisection on the flow for each check bound by it
    each = {name: largest(allows) for name, allows in bounds.items()}
    governing = min(each, key=each.get)
    cap = each[governing] * dt
    year = None
    if len(rows) > 1:
        if rows[0][1] >= cap:
            year = float(rows[0][0])
        else:
            for (ya, da), (yb, db) in zip(rows, rows[1:], strict=False):
                if da < cap <= db:
                    year = bisect(lambda y: demand_in(rows, y) - cap, ya, yb)
                    break
    last_y, last_d = rows[-1]
    h["capacity"] = {"each": each, "factor": each[governing], "governing": governing, "demand": cap, "year": year,
                     "extension": max(0.0, last_d - cap) if last_y > t else None}
    h["ok"] = ok
    return h


def compare(name: str, inp: TreatmentInput, res: dict, near, equal) -> None:
    h = hand(inp)
    d = res["data"]
    equal(f"{name}: status", res["status"], "ok" if all(h["ok"].values()) else "not_ok")
    checks = {i["id"]: i["ok"] for s in res["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"}
    equal(f"{name}: the checks made", sorted(checks), sorted(h["ok"]))
    for cid, want in h["ok"].items():
        equal(f"{name}: check {cid}", checks.get(cid), want)
    for key in ("demand", "q", "qh", "qr"):
        near(f"{name}: {key}", d[{"demand": "demand_mld", "q": "flow", "qh": "flow_m3h", "qr": "rate_m3d"}[key]], h[key])
    near(f"{name}: water treated in the day", d["daily_m3"], h["litres"] / 1000.0)
    near(f"{name}: viscosity, mPa s", d["viscosity"] * 1000.0, h["mu"] * 1000.0)
    if inp.aerator:
        for key, want in h["aerator"].items():
            near(f"{name}: aerator {key}", d["aerator"][key], want)
    else:
        equal(f"{name}: no aerator", d["aerator"], None)
    for unit in ("alum", "mixer", "flocculator", "clarifier", "filters", "underdrain", "backwash", "chlorine"):
        for key, want in h[unit].items():
            got = d[unit][key]
            if want is None or isinstance(want, int) or got is None:
                equal(f"{name}: {unit} {key}", got, want)
            else:
                near(f"{name}: {unit} {key}", got, want)
    cap = h["capacity"]
    near(f"{name}: capacity factor", d["capacity"]["factor"], cap["factor"])
    equal(f"{name}: governing", d["capacity"]["governing"], cap["governing"])
    near(f"{name}: capacity", d["capacity"]["demand"], cap["demand"])
    for key in ("year", "extension"):
        if cap[key] is None or d["capacity"][key] is None:
            equal(f"{name}: capacity {key}", d["capacity"][key], cap[key])
        else:
            near(f"{name}: capacity {key}", d["capacity"][key], cap[key])
    allowed = {i["title"]: i["value"] for s in res["sheet"]["sections"] if s["title"] == "Capacity" for i in s["items"]
               if i["title"].startswith("Flow allowed by the ")}
    equal(f"{name}: the checks bound by the flow", list(allowed),
          [f"Flow allowed by the {k}, over the design flow" for k in cap["each"]])
    for k, f in cap["each"].items():
        near(f"{name}: multiple allowed by the {k}", allowed.get(f"Flow allowed by the {k}, over the design flow"), f, 1e-6)

    keys = {k["label"]: k["value"] for k in res["key_results"]}
    near(f"{name}: key flow", keys["Design flow"], round(h["q"] * 1000.0, 1), 1e-12)
    equal(f"{name}: key aerator", keys.get("Cascade aerator"), round(h["aerator"]["diameter"], 2) if inp.aerator else None)
    mx, fl = h["mixer"], h["filters"]
    equal(f"{name}: key mixer", keys["Flash mixer"], f"{inp.mixers} of {mx['side']:.1f} x {mx['side']:.1f} x {mx['depth']:.1f} m")
    equal(f"{name}: key clariflocculators", keys["Clariflocculators"], f"{inp.clariflocculators} of {h['clarifier']['diameter']:.1f} m")
    equal(f"{name}: key filters", keys["Filters"], f"{fl['number']} of {fl['length']:.1f} x {fl['width']:.1f} m")
    near(f"{name}: key chlorine", keys["Chlorine"], round(h["chlorine"]["daily"], 1), 1e-12)
    near(f"{name}: key capacity", keys["Capacity"], round(cap["demand"], 2), 1e-12)

    flags = " ".join(f["message"] for f in res["sheet"]["flags"])
    equal(f"{name}: doses note", "The doses are illustrative" in flags, True)
    equal(f"{name}: one stage note", "With one stage" in flags, len(h["rows"]) == 1)
    equal(f"{name}: made to order note", "made to order" in flags and "bore" in flags, h["made_to_order"])
    rows = h["rows"]
    if len(rows) > 1:
        equal(f"{name}: charts", [c["id"] for c in res["charts"]], ["capacity"])
        demand, capacity, design = res["charts"][0]["series"]
        equal(f"{name}: the demand drawn", demand["points"], [[y, q] for y, q in rows])
        equal(f"{name}: the capacity drawn", capacity["points"], [[rows[0][0], round(cap["demand"], 3)], [rows[-1][0], round(cap["demand"], 3)]])
        equal(f"{name}: the design year drawn", design["points"], [[inp.design_year, round(h["demand"], 3)]])
        note = res["charts"][0]["note"]
        equal(f"{name}: the note names the governing check", cap["governing"] in note, True)
    else:
        equal(f"{name}: no chart with one stage", res["charts"], [])


def main() -> int:
    bad: list[str] = []
    n_values = 0

    def near(label: str, got: float, want: float, rel: float = 1e-7) -> None:
        nonlocal n_values
        n_values += 1
        if not (isinstance(got, int | float) and abs(got - want) <= rel * abs(want) + 1e-9):
            bad.append(f"{label}: {got} against {want}")

    def equal(label: str, got: object, want: object) -> None:
        nonlocal n_values
        n_values += 1
        if got != want:
            bad.append(f"{label}: {got!r} against {want!r}")

    # Vogel's equation against the table
    for t, mpa in TABLE_MU.items():
        equal(f"Vogel at {t} degrees C within 0.6 per cent of the table", abs(viscosity(t) * 1000.0 / mpa - 1.0) <= 0.006, True)
        near(f"the kernel's viscosity at {t} degrees C", hydraulics.dynamic_viscosity(t) * 1000.0, viscosity(t) * 1000.0, 1e-12)

    base = TreatmentInput().model_dump()
    for name, given, must_fail in CASES:
        inp = TreatmentInput(**{**base, **given})
        res = design_treatment_plant(inp)
        compare(name, inp, res, near, equal)
        failed = {i["id"] for s in res["sheet"]["sections"] for i in s["items"] if i["kind"] == "check" and not i["ok"]}
        equal(f"{name}: the checks failing", sorted(failed), sorted(must_fail))

    refused = 0
    for name, given, want in STOPS:
        try:
            TreatmentInput(**{**base, **given})
            bad.append(f"refusal '{name}': accepted")
        except ValidationError as e:
            if want in str(e):
                refused += 1
            else:
                bad.append(f"refusal '{name}': {e}")
    res = design_treatment_plant(TreatmentInput(**{**base, "clar_diameter_m": 11.0}))
    equal("a clariflocculator within its flocculator: stopped", (res["status"], "leaves no room" in (res["stop_message"] or "")),
          ("stopped", True))

    # Faulty engines: each plants one mistake the check must catch
    orig = {n: getattr(tp, n) for n in ("design_flow", "design_aerator", "design_mixer", "design_flocculator", "design_clarifier",
                                        "design_filters", "design_underdrain", "design_backwash", "design_disinfection", "trough_depth")}
    faults = [
        ("the flow over 24 hours", "design_flow",
         lambda inp: dataclasses.replace(f := orig["design_flow"](inp), q=f.daily / 86400.0, qh=f.daily / 24.0, rate=f.daily)),
        ("the aerator not rounded up", "design_aerator",
         lambda inp, flow: dataclasses.replace(a := orig["design_aerator"](inp, flow), diameter=a.diameter_need,
                                               area=math.pi * a.diameter_need ** 2 / 4.0)),
        ("the mixer's volume on the depth needed", "design_mixer",
         lambda inp, flow, mu: dataclasses.replace(m := orig["design_mixer"](inp, flow, mu), volume=m.side ** 2 * m.depth_need)),
        ("the paddles' area on their own velocity", "design_flocculator",
         lambda inp, flow, mu: dataclasses.replace(f := orig["design_flocculator"](inp, flow, mu),
                                                   paddles=2.0 * f.power / (inp.drag_coefficient * RHO * inp.paddle_velocity ** 3))),
        ("the clarifier's area the whole circle", "design_clarifier",
         lambda inp, flow, floc: dataclasses.replace(c := orig["design_clarifier"](inp, flow, floc), area=math.pi * c.diameter ** 2 / 4.0)),
        ("the rate with one filter washing taken as the rate", "design_filters",
         lambda inp, flow: dataclasses.replace(f := orig["design_filters"](inp, flow), rate=f.rate_washing)),
        ("a perforation too few", "design_underdrain",
         lambda inp, fil: dataclasses.replace(u := orig["design_underdrain"](inp, fil), holes=u.holes - 1)),
        ("the wash water against the water treated", "design_backwash",
         lambda inp, flow, fil: dataclasses.replace(b := orig["design_backwash"](inp, flow, fil), share=100.0 * b.daily / flow.daily)),
        ("the dose without the residual", "design_disinfection",
         lambda inp, flow: dataclasses.replace(orig["design_disinfection"](inp, flow), dose=inp.cl_demand_mgl)),
        ("the trough's water the wrong way up", "trough_depth", lambda q, b: (q / (1.38 * b)) ** 1.5),
    ]
    faults.append(("the viscosity at 25 degrees C", None, lambda t: viscosity(25.0)))
    orig_mu = hydraulics.dynamic_viscosity
    caught = 0
    worked = TreatmentInput()
    for label, target, replacement in faults:
        found: list[str] = []

        def near_f(lab: str, g: float, w: float, rel: float = 1e-7, found: list[str] = found) -> None:
            if not (isinstance(g, int | float) and abs(g - w) <= rel * abs(w) + 1e-9):
                found.append(lab)

        def equal_f(lab: str, g: object, w: object, found: list[str] = found) -> None:
            if g != w:
                found.append(lab)

        patch = mock.patch.object(tp, target, replacement) if target else mock.patch.object(hydraulics, "dynamic_viscosity", replacement)
        with patch:
            res = design_treatment_plant(worked)
        compare(label, worked, res, near_f, equal_f)
        if found:
            caught += 1
        else:
            bad.append(f"faulty engine not caught: {label}")
    # the patches are undone
    assert all(getattr(tp, n) is f for n, f in orig.items()) and hydraulics.dynamic_viscosity is orig_mu

    for line in bad[:40]:
        print("BAD", line)
    if bad:
        print(f"{len(bad)} bad")
        return 1
    print(f"OK: {n_values} values of {len(CASES)} treatment plants (flow, aerator, alum, mixers, clariflocculators, filters, underdrains, "
          f"backwash, chlorination, capacity) agree with the independent hand check; Vogel's viscosity within 0.6 per cent of the table; "
          f"{refused} inputs refused and an impossible clariflocculator stopped; {caught} faulty engines caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
