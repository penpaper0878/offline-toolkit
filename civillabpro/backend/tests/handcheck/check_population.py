#!/usr/bin/env python3
"""Independent hand check of the population forecast (WAT-001), by other routes than the engine's:

  * arithmetical increase: the mean increase as (P_last - P_first) / (k - 1), the sum of the increases telescoped;
  * incremental increase: the future intervals tabulated one by one, the j-th adding x_m + j y_m, for whole intervals; a part
    interval by Lagrange's quadratic through the whole intervals around it (the method's formula is a quadratic in n, so the two
    must agree: interpretation 247);
  * geometrical increase: the geometric mean as the product of the rates to the power 1/k, the forecast through logarithms;
  * decreasing rate of growth: the populations as a running product of (1 + r_last - i d_m), each rate not below nothing, a part
    interval compounded at its interval's rate;
  * the logistic curve: the curve must pass through its three census figures, and the forecast is worked in common logarithms as
    the manual writes it, n' = (1 / t_1) log10[...], P = P_s / (1 + m 10^(n' (t - t_0)));
  * the mean adopted and the spread, the design period's check against Table 2.1, and the methods that cannot apply.

Cases: the worked example (the defaults), a town whose census is every ten years from 1941 with whole intervals to the base year,
a town whose growth rose in one interval (no decreasing rate), a town that shrank in one interval (no geometrical mean), and a
town whose rate of growth falls below nothing by the decreasing rate (held at nothing), and a town growing faster than a
geometrical progression (no logistic curve).

Run:  python tests/handcheck/check_population.py
"""

from __future__ import annotations

import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from app.modules.water.domain.population import PopulationInput, design_population_forecast  # noqa: E402

TABLE_2_1 = {"dams": 50, "infiltration": 30, "pump_house": 30, "pumps": 15, "treatment": 15, "connections": 30, "mains": 30, "reservoirs": 15,
             "distribution": 30}
CASES = [
    ("worked example", {}),
    ("whole intervals", {"census": [{"year": y, "population": p} for y, p in
                                    ((1941, 8000), (1951, 12000), (1961, 17000), (1971, 22500), (1981, 29000))],
                         "base_year": 1991, "design_period_years": 30, "intermediate_years": 10, "component": "mains"}),
    ("rate rising", {"census": [{"year": y, "population": p} for y, p in ((1981, 50000), (1991, 55000), (2001, 62000), (2011, 72000))],
                     "base_year": 2027, "design_period_years": 15, "intermediate_years": 0, "component": "treatment"}),
    ("a fall", {"census": [{"year": y, "population": p} for y, p in ((1981, 30000), (1991, 29000), (2001, 33000), (2011, 37000))],
                "base_year": 2030, "design_period_years": 20, "intermediate_years": 10, "component": "distribution", "adopted": "incremental"}),
    ("rate falls to nothing", {"census": [{"year": y, "population": p} for y, p in ((1981, 40000), (1991, 50000), (2001, 57500), (2011, 60950))],
                               "base_year": 2026, "design_period_years": 30, "intermediate_years": 15, "component": "distribution",
                               "adopted": "decreasing_rate"}),
    ("faster than geometrical", {"census": [{"year": y, "population": p} for y, p in ((1991, 10000), (2001, 12000), (2011, 15000))],
                                 "base_year": 2026, "design_period_years": 30, "intermediate_years": 15, "component": "dams",
                                 "adopted": "arithmetic"}),
]


def lagrange(xs: list[float], ys: list[float], x: float) -> float:
    total = 0.0
    for i, (xi, yi) in enumerate(zip(xs, ys, strict=True)):
        term = yi
        for j, xj in enumerate(xs):
            if j != i:
                term *= (x - xj) / (xi - xj)
        total += term
    return total


def main() -> int:
    bad: list[str] = []
    n_values = 0

    def near(label: str, got: float | None, want: float | None, rel: float = 1e-9) -> None:
        nonlocal n_values
        n_values += 1
        if got is None or want is None:
            if got is not want:
                bad.append(f"{label}: {got} against {want}")
        elif abs(got - want) > rel * max(abs(want), 1.0) + 1e-3:  # the result keeps populations to 0.001
            bad.append(f"{label}: {got} against {want}")

    def equal(label: str, got: object, want: object) -> None:
        nonlocal n_values
        n_values += 1
        if got != want:
            bad.append(f"{label}: {got!r} against {want!r}")

    for name, given in CASES:
        inp = PopulationInput.model_validate(given)
        res = design_population_forecast(inp)
        data = res["data"]
        years = [float(c.year) for c in inp.census]
        pops = [float(c.population) for c in inp.census]
        k, T = len(pops), years[1] - years[0]
        targets = [float(inp.base_year)] + ([inp.base_year + inp.intermediate_years] if inp.intermediate_years else []) + [inp.base_year + inp.design_period_years]
        ns = [(t - years[-1]) / T for t in targets]
        equal(f"{name}: years", data["years"], targets)

        # arithmetical: the increases telescope
        xm = (pops[-1] - pops[0]) / (k - 1)
        want = {"arithmetic": [pops[-1] + n * xm for n in ns]}

        # incremental: a table of the future intervals; part intervals by the quadratic through whole ones
        incs = [b - a for a, b in zip(pops, pops[1:], strict=False)]
        ym = sum(b - a for a, b in zip(incs, incs[1:], strict=False)) / (k - 2)
        table = [pops[-1]]
        for j in range(1, math.ceil(max(ns)) + 3):
            table.append(table[-1] + xm + j * ym)
        inc = []
        for n in ns:
            if abs(n - round(n)) < 1e-9:
                inc.append(table[round(n)])
            else:
                j = math.floor(n)
                inc.append(lagrange([j, j + 1, j + 2], table[j:j + 3], n))
        want["incremental"] = inc

        # geometrical: the product of the rates, the forecast through logarithms
        rates = [x / p for x, p in zip(incs, pops, strict=False)]
        if all(r > 0 for r in rates):
            prod = 1.0
            for r in rates:
                prod *= r
            rg = prod ** (1 / len(rates))
            want["geometric"] = [math.exp(math.log(pops[-1]) + n * math.log(1 + rg)) for n in ns]
            near(f"{name}: geometric mean rate", data["geometric_rate"], rg)
        else:
            want["geometric"] = None

        # decreasing rate: a running product
        falls = [a - b for a, b in zip(rates, rates[1:], strict=False)]
        dm = sum(falls) / len(falls)
        if dm > 0:
            dec = []
            for n in ns:
                j = math.floor(n + 1e-9)
                p = pops[-1]
                for i in range(1, j + 1):
                    p *= 1 + max(rates[-1] - i * dm, 0.0)
                part = n - j
                if part > 1e-9:
                    p *= (1 + max(rates[-1] - (j + 1) * dm, 0.0)) ** part
                dec.append(p)
            want["decreasing_rate"] = dec
        else:
            want["decreasing_rate"] = None

        # logistic: three figures at equal intervals (drop the earliest when the count is even), common logarithms
        i0 = 0 if k % 2 else 1
        i1 = (i0 + k - 1) // 2
        p0, p1, p2, t0, t1 = pops[i0], pops[i1], pops[-1], years[i0], years[i1] - years[i0]
        if p1 * p1 > p0 * p2:
            ps = (2 * p0 * p1 * p2 - p1 ** 2 * (p0 + p2)) / (p0 * p2 - p1 ** 2)
            m = (ps - p0) / p0
            n10 = math.log10(p0 * (ps - p1) / (p1 * (ps - p0))) / t1

            def curve(t: float, ps: float = ps, m: float = m, n10: float = n10, t0: float = t0) -> float:
                return ps / (1 + m * 10 ** (n10 * (t - t0)))

            want["logistic"] = [curve(t) for t in targets]
            for t, p in ((t0, p0), (years[i1], p1), (years[-1], p2)):
                near(f"{name}: logistic through {t:.0f}", curve(t), p, 1e-9)
            near(f"{name}: saturation", data["logistic"]["saturation"], ps, 1e-8)
        else:
            want["logistic"] = None

        for method, values in want.items():
            got = data["forecasts"][method]
            if values is None or got is None:
                equal(f"{name}: {method} applies", got is None, values is None)
                continue
            for t, g, w in zip(targets, got, values, strict=True):
                near(f"{name}: {method} {t:.0f}", g, w, 1e-8)

        applying = [m for m, v in want.items() if v is not None]
        equal(f"{name}: methods that do not apply", sorted(data["not_applicable"]), sorted(set(want) - set(applying)))
        if inp.adopted == "mean":
            adopted = [sum(want[m][i] for m in applying) / len(applying) for i in range(len(targets))]  # type: ignore[index]
        else:
            adopted = want[inp.adopted]  # type: ignore[assignment]
        for t, g, w in zip(targets, data["adopted"], adopted, strict=True):
            near(f"{name}: adopted {t:.0f}", g, w, 1e-8)
        finals = [want[m][-1] for m in applying]  # type: ignore[index]
        near(f"{name}: spread", data["spread"], (max(finals) - min(finals)) / (sum(finals) / len(finals)), 1e-6)
        equal(f"{name}: key result", res["key_results"][0]["value"], round(adopted[-1]))

        period = TABLE_2_1[inp.component]
        check = next(c for s in res["sheet"]["sections"] for c in s["items"] if c["kind"] == "check")
        equal(f"{name}: Table 2.1 period", (check["rhs"], check["ok"]), (period, inp.design_period_years >= period))
        equal(f"{name}: status", res["status"], "ok" if inp.design_period_years >= period else "not_ok")

    for line in bad:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_values} values of {len(CASES)} population forecasts (five methods, the figure adopted, Table 2.1) agree with the "
          "independent hand check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
