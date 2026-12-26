#!/usr/bin/env python3
"""Independent hand check of the water demand (WAT-002), from the manual's figures typed afresh here, by other routes than the engine's:

  * the supply per head of each stage worked first, (q P + q_f F) / P, and the town's demand as that times the population, the
    institutions and bulk consumers added as one daily volume in kilolitres;
  * losses as a multiplier applied once to the total, in kilolitres;
  * the fire demand through logarithms, 10^(2 + 0.5 log10(P / 1000));
  * the peak factor from a list of (upper population, factor) pairs walked in order, the boundaries (50,000 and 2,00,000) tried on
    both sides; for intermittent supply the larger of it and 24 / h;
  * the peak flow from the average flow in m3/h, converted to L/s;
  * the checks (per capita supply, peak factor entered), the status, the notes for losses, fire and intermittent supply, the chart.

Cases: the worked example (the defaults), a town on stand posts at the boundary of 50,000, an intermittent supply of 6 hours, a per
capita supply entered below Table 2.2's, a peak factor entered below the manual's (and one between the factors of two stages), fire entered and none, losses of 0 and 25 per cent,
institutions at rates entered, one stage alone, and towns of 2,00,000 and 2,00,001.

Run:  python tests/handcheck/check_demand.py
"""

from __future__ import annotations

import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from app.modules.water.domain.demand import DemandInput, design_water_demand  # noqa: E402

TABLE_2_2 = {"stand_posts": 40, "piped_no_sewers": 70, "piped_sewers": 135, "metro_sewers": 150}
FLOATING = {"bathing": 45, "no_bathing": 25, "public_only": 15}
TABLE_2_3 = {"hospital_large": 450, "hospital_small": 340, "hotel": 180, "hostel": 135, "nurses_home": 135, "boarding_school": 135,
             "restaurant": 70, "airport": 70, "junction_station": 70, "terminal_station": 45, "intermediate_station": 45, "day_school": 45,
             "office": 45, "factory": 45, "cinema": 15}
PEAK = [(50_000, 3.0), (200_000, 2.5), (math.inf, 2.0)]


def st(*rows):
    return [{"year": y, "population": p, "floating": f} for y, p, f in rows]


CASES = [
    ("worked example", {}),
    ("stand posts at 50,000", {"town_kind": "stand_posts", "stages": st((2030, 42000, 0), (2045, 50000, 500)), "institutions": [],
                               "bulk_kld": 0, "floating_kind": "public_only"}),
    ("just over 50,000", {"town_kind": "piped_no_sewers", "stages": st((2030, 50001, 0)), "institutions": [], "bulk_kld": 120}),
    ("intermittent, 6 hours", {"supply_hours": 6, "town_kind": "piped_no_sewers"}),
    ("intermittent, 12 hours", {"supply_hours": 12, "stages": st((2030, 30000, 0), (2055, 60000, 0))}),
    ("per capita below the table", {"per_capita_lpcd": 120, "fire": "none"}),
    ("per capita above the table", {"per_capita_lpcd": 170, "town_kind": "metro_sewers", "losses_pct": 0}),
    ("peak factor entered below", {"peak_factor": 2.2}),
    ("peak factor entered above", {"peak_factor": 3.2, "fire": "entered", "fire_kld": 2400}),
    ("peak factor across a boundary", {"peak_factor": 2.7, "stages": st((2030, 45000, 0), (2055, 90000, 0)), "fire": "none"}),
    ("losses of 25 per cent", {"losses_pct": 25, "floating_kind": "bathing"}),
    ("institutions at rates entered", {"institutions": [{"kind": "intermediate_station", "number": 8000, "rate": 25},
                                                        {"kind": "factory", "number": 1200, "rate": 30},
                                                        {"kind": "cinema", "number": 900},
                                                        {"kind": "hostel", "number": 450}]}),
    ("2,00,000 and 2,00,001", {"stages": st((2030, 200000, 0), (2040, 200001, 0)), "town_kind": "metro_sewers"}),
]


def main() -> int:
    bad: list[str] = []
    n_values = 0

    def near(label: str, got: float, want: float, rel: float = 1e-9) -> None:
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
        inp = DemandInput.model_validate(given)
        res = design_water_demand(inp)
        data = res["data"]
        q_t = TABLE_2_2[inp.town_kind]
        q = inp.per_capita_lpcd if inp.per_capita_lpcd is not None else q_t
        q_f = FLOATING[inp.floating_kind]
        inst_kl = sum(r.number * (r.rate if r.rate is not None else TABLE_2_3[r.kind]) for r in inp.institutions) / 1000.0
        others_kl = inst_kl + inp.bulk_kld
        mult = 1 + inp.losses_pct / 100
        largest_k_t = 0.0
        finals = {}
        for s, got in zip(inp.stages, data["stages"], strict=True):
            per_head = (q * s.population + q_f * s.floating) / s.population  # litres a head of the resident population
            town_kl = per_head * s.population / 1000.0
            net_kl = town_kl + others_kl
            avg_kl = net_kl * mult
            near(f"{name}: net {s.year}", got["net"] / 1000.0, net_kl)
            near(f"{name}: losses {s.year}", got["losses"] / 1000.0, net_kl * (mult - 1))
            near(f"{name}: average {s.year}", got["average"] / 1000.0, avg_kl)
            near(f"{name}: institutional {s.year}", got["institutional"] / 1000.0, inst_kl)
            fire = {"cpheeo": 10 ** (2 + 0.5 * math.log10(s.population / 1000)), "entered": inp.fire_kld, "none": 0.0}[inp.fire]
            near(f"{name}: fire {s.year}", got["fire_kld"], fire)
            near(f"{name}: with fire {s.year}", got["with_fire"] / 1000.0, avg_kl + fire)
            k_t = next(f for upper, f in PEAK if s.population <= upper)
            largest_k_t = max(largest_k_t, k_t)
            equal(f"{name}: table factor {s.year}", got["peak_factor_table"], k_t)
            k = inp.peak_factor if inp.peak_factor is not None else k_t
            if inp.supply_hours < 24:
                k = max(k, 24 / inp.supply_hours)
            near(f"{name}: factor {s.year}", got["factor"], k)
            m3h = avg_kl / 24.0  # kilolitres are cubic metres
            near(f"{name}: peak {s.year}", got["peak_lps"], k * m3h * 1000 / 3600)
            finals = {"avg_kl": avg_kl, "peak": k * m3h * 1000 / 3600, "fire": fire, "k": k, "per_head": avg_kl * 1000 / s.population}

        keys = {k["label"]: k["value"] for k in res["key_results"]}
        t_end = inp.stages[-1].year
        near(f"{name}: key average", keys[f"Average daily demand in {t_end}"], round(finals["avg_kl"] / 1000, 3), 1e-12)
        near(f"{name}: key peak", keys[f"Peak flow in {t_end}"], round(finals["peak"], 1), 1e-12)
        near(f"{name}: key per head", keys["Supply per head with losses"], round(finals["per_head"], 1), 1e-12)
        equal(f"{name}: key fire shown", f"Fire demand in {t_end}" in keys, inp.fire != "none")

        checks = {c["id"]: c for s in res["sheet"]["sections"] for c in s["items"] if c["kind"] == "check"}
        equal(f"{name}: per capita check", (checks["per_capita"]["rhs"], checks["per_capita"]["ok"]), (q_t, q >= q_t))
        if inp.peak_factor is not None:
            equal(f"{name}: peak factor check", (checks["peak_factor"]["rhs"], checks["peak_factor"]["ok"]),
                  (largest_k_t, inp.peak_factor >= largest_k_t))
        else:
            equal(f"{name}: no peak factor check", "peak_factor" in checks, False)
        all_ok = q >= q_t and (inp.peak_factor is None or inp.peak_factor >= largest_k_t)
        equal(f"{name}: status", res["status"], "ok" if all_ok else "not_ok")

        flags = " ".join(f["message"] for f in res["sheet"]["flags"])
        equal(f"{name}: losses note", ("more than the 15 per cent" in flags, "less than the 15 per cent" in flags),
              (inp.losses_pct > 15, inp.losses_pct < 15))
        equal(f"{name}: fire note", "communities larger than 50,000" in flags, inp.fire == "cpheeo" and inp.stages[-1].population <= 50_000)
        equal(f"{name}: intermittent note", "supplied for" in flags, inp.supply_hours < 24)
        equal(f"{name}: chart", len(res["charts"]), 1 if len(inp.stages) > 1 else 0)

    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_values} values of {len(CASES)} water demands (Tables 2.2 and 2.3, losses, fire, peak factors, intermittent supply) agree "
          "with the independent hand check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
