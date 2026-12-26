#!/usr/bin/env python3
"""Independent hand check of the transmission main (WAT-010), by other routes than the engine's:

  * the flow as cubic metres a day over the seconds of pumping;
  * Hazen-Williams worked in logarithms from the flow (the engine works from the velocity); Darcy-Weisbach with the friction factor found
    by bisection on Colebrook-White's equation (the engine iterates on 1 / sqrt(f) from Swamee and Jain's start);
  * the present worth of the energy with each year's flow stepped through the stages segment by segment and the discount kept as a
    running product (the engine interpolates each year and raises (1 + i) to the year);
  * the hydraulic gradient of a pumped main worked back from the delivery (the engine works forward from the pump);
  * the wave speed as 1425 sqrt(E e / (E e + K D)); the atmosphere through the temperature lapse of the standard atmosphere;
  * the diameter adopted, the checks, the status, the notes and the charts.

Cases: the worked example; Darcy-Weisbach in PVC for a small town; a diameter entered; no surge protection; a valve closed slowly
(Michaud); gravity mains by Hazen-Williams and by Darcy-Weisbach, one of them over a hill above its gradient; none of the diameters
passing; a source below the delivery (a stop); a maximum day factor; none meeting the velocity limits; cast iron with C entered; one
stage and one diameter.

Run:  python tests/handcheck/check_transmission.py
"""

from __future__ import annotations

import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from app.modules.water.domain.transmission import MainInput, design_transmission_main  # noqa: E402

PIPES = {"di_cml": (140, 0.1, 1.7e11), "ci": (100, 0.5, 1.0e11), "ms_lined": (120, 0.1, 2.07e11), "psc": (120, 0.3, 3.5e10),
         "pvc": (145, 0.003, 3.0e9), "hdpe": (140, 0.003, 0.9e9)}
G, NU, K = 9.81, 1.0e-6, 2.07e9


def prof(*pts):
    return [{"chainage_m": c, "ground_m": z} for c, z in pts]


def pipes(*rows):
    return [{"nominal_mm": d, "wall_mm": e, "rate": r} for d, e, r in rows]


def flows(*rows):
    return [{"year": y, "demand_mld": q} for y, q in rows]


SMALL = {"flows": flows((2030, 2.0), (2045, 2.8), (2055, 3.5)), "hours": 16, "profile": prof((0, 401), (600, 409), (1500, 432)),
         "low_level_m": 398.0, "delivery_level_m": 445.0, "pipes": pipes((150, 7.0, 1800), (200, 9.6, 2900), (250, 11.9, 4300), (300, 14.2, 6100)),
         "material": "pvc", "formula": "darcy_weisbach", "surge_limit_m": 20, "working_rating_m": 100, "surge_rating_m": 120}
GRAVITY = {"kind": "gravity", "flows": flows((2030, 6.0), (2060, 9.0)), "low_level_m": 655.0, "delivery_level_m": 612.0,
           "profile": prof((0, 650), (1500, 640), (3000, 628), (4500, 615), (6000, 607)),
           "pipes": pipes((300, 7.2, 7000), (350, 7.65, 8800), (400, 8.1, 10500), (450, 8.55, 12500)), "protection": "none", "closure_s": 120}

CASES = [
    ("worked example", {}),
    ("Darcy-Weisbach in PVC", SMALL),
    ("diameter entered", {"diameter_mm": 700}),
    ("no surge protection", {"protection": "none"}),
    ("valve closed slowly (Michaud)", {"protection": "none", "closure_s": 60}),
    ("gravity, Hazen-Williams", GRAVITY),
    ("gravity, Darcy-Weisbach, residual head", {**GRAVITY, "formula": "darcy_weisbach", "residual_m": 3, "material": "ms_lined"}),
    ("gravity over a hill", {**GRAVITY, "profile": prof((0, 650), (2000, 652), (6000, 607))}),
    ("gravity, none passing", {**GRAVITY, "pipes": pipes((200, 6.3, 4000), (250, 6.75, 5200))}),
    ("source below the delivery", {**GRAVITY, "low_level_m": 600.0}),
    ("maximum day factor, 23 hours", {"max_day_factor": 1.5, "hours": 23}),
    ("none meeting the velocity limits", {"pipes": pipes((900, 12.6, 31000), (1000, 13.5, 36000))}),
    ("cast iron, C entered", {"material": "ci", "c_value": 110, "minor_pct": 15}),
    ("one stage, one diameter", {"flows": flows((2058, 30.423)), "pipes": pipes((600, 9.9, 16500))}),
]


def colebrook_bisect(re: float, rel: float) -> float:
    if re < 2000:
        return 64 / re
    lo, hi = 0.004, 0.12
    def g(f): return 1 / math.sqrt(f) + 2 * math.log10(rel / 3.7 + 2.51 / (re * math.sqrt(f)))
    for _ in range(200):
        mid = (lo + hi) / 2
        if g(lo) * g(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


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
        inp = MainInput.model_validate(given)
        res = design_transmission_main(inp)
        pumped = inp.kind == "pumped"
        hours = inp.hours if pumped else 24
        c_tab, k_tab, modulus = PIPES[inp.material]
        c = inp.c_value or c_tab
        k = (inp.roughness_mm if inp.roughness_mm is not None else k_tab) / 1000
        length = inp.profile[-1].chainage_m - inp.profile[0].chainage_m
        avail = inp.low_level_m - inp.delivery_level_m - inp.residual_m
        if not pumped and avail <= 0:
            equal(f"{name}: stopped", res["status"], "stopped")
            continue
        static = inp.delivery_level_m + inp.residual_m - inp.low_level_m if pumped else avail

        def q_of(mld):
            return mld * inp.max_day_factor * 1000 / (hours * 3600)

        def loss(q, d):
            if inp.formula == "hazen_williams":
                ln_s = (math.log(q) - math.log(0.849) - math.log(c) - math.log(math.pi / 4) - 2 * math.log(d) - 0.63 * math.log(d / 4)) / 0.54
                hf = math.exp(ln_s) * length
            else:
                v = q / (math.pi / 4 * d * d)
                f = colebrook_bisect(v * d / NU, k / d)
                hf = f * length / d * v * v / (2 * G)
            return hf * (1 + inp.minor_pct / 100)

        q, q0 = q_of(inp.flows[-1].demand_mld), q_of(inp.flows[0].demand_mld)
        data = res["data"]
        near(f"{name}: flow", data["flow"], q)

        # each year's flow, segment by segment
        yearly = []
        t0 = inp.flows[0].year
        for n in range(inp.period_years):
            t = t0 + n
            seg = None
            for a, b in zip(inp.flows, inp.flows[1:], strict=False):
                if a.year <= t <= b.year:
                    seg = (a, b)
                    break
            if seg is None:
                yearly.append(inp.flows[-1].demand_mld if t > inp.flows[-1].year else inp.flows[0].demand_mld)
            else:
                a, b = seg
                w = (t - a.year) / (b.year - a.year)
                yearly.append((1 - w) * a.demand_mld + w * b.demand_mld)

        rows = []
        for p, got in zip(inp.pipes, data["candidates"], strict=True):
            d = (p.internal_mm or p.nominal_mm) / 1000
            bore = math.pi * d * d / 4
            v, v0, h = q / bore, q0 / bore, loss(q, d)
            near(f"{name}: DN {p.nominal_mm} velocity", got["v"], v)
            near(f"{name}: DN {p.nominal_mm} least velocity", got["v0"], v0)
            near(f"{name}: DN {p.nominal_mm} losses", got["h"], h, 1e-6)
            row = {"nominal": p.nominal_mm, "d": d, "wall": p.wall_mm, "v": v, "v0": v0, "h": h}
            ok_v = v <= inp.v_max + 1e-9 and v0 >= inp.v_min - 1e-9
            if pumped:
                head = static + h
                power = 9.81 * q * head / inp.pump_efficiency  # kW: rho g Q H / 1000 eta with rho 1000
                disc, pw = 1.0, 0.0
                for mld in yearly:
                    disc /= 1 + inp.interest_pct / 100
                    qq = q_of(mld)
                    pw += 9.81 * qq * (static + loss(qq, d)) / inp.pump_efficiency * hours * 365 * inp.energy_rate * disc
                total = p.rate * length + inp.plant_rate * power + pw
                near(f"{name}: DN {p.nominal_mm} head", got["head"], head, 1e-6)
                near(f"{name}: DN {p.nominal_mm} power", got["power"], power, 1e-6)
                near(f"{name}: DN {p.nominal_mm} energy", got["energy_pw"], pw, 1e-6)
                near(f"{name}: DN {p.nominal_mm} total", got["total"], total, 1e-6)
                row.update(head=head, power=power, total=total, ok=ok_v)
            else:
                row.update(ok=ok_v and h <= avail + 1e-9)
            equal(f"{name}: DN {p.nominal_mm} passes", got["ok"], row["ok"])
            rows.append(row)

        passing = [r for r in rows if r["ok"]]
        if inp.diameter_mm is not None:
            best = next(r for r in rows if r["nominal"] == inp.diameter_mm)
        elif pumped:
            best = sorted(passing or rows, key=lambda r: (r["total"], r["nominal"]))[0]
        else:
            best = passing[0] if passing else rows[-1]
        equal(f"{name}: adopted", data["adopted"], best["nominal"])

        # the gradient: a pumped main worked back from the delivery, a gravity main forward from the source
        heads, absolutes = [], []
        x0, x_end = inp.profile[0].chainage_m, inp.profile[-1].chainage_m
        a = 1425 * math.sqrt(modulus * best["wall"] / (modulus * best["wall"] + K * best["d"] * 1000))
        near(f"{name}: wave speed", data["wave_speed"], a)
        if inp.closure_s <= 2 * length / a:
            surge = a * best["v"] / G
        else:
            surge = 2 * length * best["v"] / (G * inp.closure_s)
        near(f"{name}: surge", data["surge"], surge, 1e-6)
        used = surge if inp.protection == "none" else min(surge, inp.surge_limit_m)
        for pt, got in zip(inp.profile, data["profile"], strict=True):
            if pumped:
                hgl = inp.delivery_level_m + inp.residual_m + best["h"] * (x_end - pt.chainage_m) / length
            else:
                hgl = inp.low_level_m - best["h"] * (pt.chainage_m - x0) / length
            z = pt.ground_m - inp.cover_m - best["d"] / 2
            head = hgl - z
            atm = 10.33 * ((288.15 - 0.0065 * z) / 288.15) ** 5.25588
            near(f"{name}: head at {pt.chainage_m:g}", got["head"], head, 1e-6)
            near(f"{name}: absolute at {pt.chainage_m:g}", got["absolute"], head - used + atm, 1e-6)
            heads.append(head)
            absolutes.append(head - used + atm)

        checks = {ch["id"]: ch for s in res["sheet"]["sections"] for ch in s["items"] if ch["kind"] == "check"}
        want = {
            "v_max": best["v"] <= inp.v_max, "v_min": best["v0"] >= inp.v_min, "min_head": min(heads) >= inp.min_head_m,
            "working_pressure": max(heads) <= inp.working_rating_m, "surge_pressure": max(heads) + used <= inp.surge_rating_m,
            "vapour": min(absolutes) >= 0.24,
        }
        if not pumped:
            want["head_available"] = best["h"] <= avail
        equal(f"{name}: checks", {k_: ch["ok"] for k_, ch in checks.items()}, want)
        equal(f"{name}: status", res["status"], "ok" if all(want.values()) else "not_ok")

        keys = {kr["label"]: kr["value"] for kr in res["key_results"]}
        near(f"{name}: key flow", keys[f"Design flow, {inp.flows[-1].year}"], round(q * 1000, 1), 1e-12)
        near(f"{name}: key surge", keys["Surge"], round(used, 1), 1e-12)
        if pumped:
            near(f"{name}: key present worth", keys["Present worth"], round(best["total"] / 1e5, 2), 1e-12)
        flags = " ".join(f["message"] for f in res["sheet"]["flags"])
        equal(f"{name}: protection note", "Unprotected, the surge would be" in flags, inp.protection == "limited" and inp.surge_limit_m < surge)
        equal(f"{name}: illustrative note", "illustrative" in flags, pumped)
        equal(f"{name}: charts", [ch["id"] for ch in res["charts"]], ["gradient"] + (["cost"] if pumped and len(rows) > 1 else []))

    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_values} values of {len(CASES)} transmission mains (Hazen-Williams and Colebrook-White, present worth, gradient, surge, "
          "pressures) agree with the independent hand check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
