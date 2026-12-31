#!/usr/bin/env python3
"""Independent hand check of EPANET's network file, read and written (WAT-040), by other routes than the module's:

  * the units of flow from their definitions: the US gallon 231 cubic inches, the inch 25.4 mm, the foot 12 inches, the imperial
    gallon 4.546 09 litres, the acre-foot 43 560 cubic feet (the module holds a table of factors);
  * the hand-written US file read line by line by its own reading (a regular expression for the sections, the comments cut at the
    semicolon): each junction's demand at every hour of the simulation, as EPANET reports it (the module searches the pattern periods),
    its [DEMANDS] in place of its [JUNCTIONS] demand, its pattern or the default, by the demand multiplier; the hour of the greatest
    total, inflows counted against draws, the first of equals; and those draws against EPANET 2.2's own (tests/fixtures/epanet);
  * the tank at its elevation and least level, the levels and lengths in feet, the bores in inches, the pipes closed in [PIPES] or
    by [STATUS], the last word holding;
  * the worked example written: each junction's demand as its share of the peak, its peak factor from the hand check's own table of
    bands, the reservoir's level, each pipe's length, bore and C from its own table of materials, the options, and each node placed
    in rows by its count of pipes from the reservoir, a hundred apart.

Run:  python tests/handcheck/check_epanet.py
"""

from __future__ import annotations

import json
import math
import pathlib
import re
import sys
from collections import deque

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from app.modules.water.domain import distribution as dn  # noqa: E402
from app.modules.water.domain import epanet as ep  # noqa: E402

FIXTURES = HERE.parent / "fixtures" / "epanet"
INCH = 0.0254  # m
FOOT = 12 * INCH
GALLON = 231 * INCH ** 3 * 1000  # L
UNITS = {"CFS": FOOT ** 3 * 1000, "GPM": GALLON / 60, "MGD": 1e6 * GALLON / 86_400, "IMGD": 1e6 * 4.54609 / 86_400,
         "AFD": 43_560 * FOOT ** 3 * 1000 / 86_400, "LPS": 1.0, "LPM": 1 / 60, "MLD": 1e6 / 86_400, "CMH": 1000 / 3600,
         "CMD": 1000 / 86_400, "CMS": 1000.0}
C_TABLE = {"di_cml": 140.0, "ci": 100.0, "ms_lined": 120.0, "psc": 120.0, "pvc": 145.0, "hdpe": 140.0}


def peak_factor(population: int) -> float:
    return 2.0 if population > 200_000 else 2.5 if population > 50_000 else 3.0


def read_sections(text: str) -> dict[str, list[list[str]]]:
    """Sections by a regular expression over the whole file, each line's words after its comment is cut."""
    out: dict[str, list[list[str]]] = {}
    body = text.split("[END]")[0]
    for m in re.finditer(r"^\s*\[([A-Za-z]+)\]\s*$(.*?)(?=^\s*\[|\Z)", body, flags=re.M | re.S):
        rows = []
        for line in m.group(2).splitlines():
            words = line.split(";")[0].split()
            if words:
                rows.append(words)
        out[m.group(1).upper()] = rows
    return out


def hours(word: str) -> float:
    h, m = word.split(":") if ":" in word else (word, "0")
    return float(h) + float(m) / 60


def check_units(near) -> None:
    for name, factor in UNITS.items():
        near(f"L/s in one {name}", ep.FLOW_UNITS[name], factor, rel=1e-12)
    near("metres in a foot", ep.FOOT, FOOT, rel=1e-15)
    near("millimetres in an inch", ep.INCH, INCH * 1000, rel=1e-15)


def check_us_file(near, equal) -> None:
    text = (FIXTURES / "us_patterns.inp").read_text()
    sec = read_sections(text)
    opts = {" ".join(w[:-1]).upper(): w[-1] for w in sec["OPTIONS"]}
    times = {" ".join(w[:-1]).upper(): w[-1] for w in sec["TIMES"] if len(w) >= 2}
    to_lps = UNITS[opts["UNITS"].upper()]
    multiplier = float(opts["DEMAND MULTIPLIER"])
    default = opts["PATTERN"]
    patterns: dict[str, list[float]] = {}
    for w in sec["PATTERNS"]:
        patterns.setdefault(w[0], []).extend(float(x) for x in w[1:])
    demands: dict[str, list[tuple[float, str]]] = {}
    for w in sec["JUNCTIONS"]:
        demands[w[0]] = [(float(w[2]), w[3] if len(w) > 3 else default)] if float(w[2]) else []
    by_category: dict[str, list[tuple[float, str]]] = {}
    for w in sec["DEMANDS"]:
        by_category.setdefault(w[0], []).append((float(w[1]), w[2] if len(w) > 2 else default))
    demands.update(by_category)  # a junction's [DEMANDS] in place of its [JUNCTIONS] demand
    step, start, duration = hours(times["PATTERN TIMESTEP"]), hours(times["PATTERN START"]), hours(times["DURATION"])

    def at(hour: float) -> dict[str, float]:
        period = math.floor((hour + start) / step + 1e-9)
        return {j: sum(b * patterns[p][period % len(patterns[p])] for b, p in ds) * multiplier * to_lps for j, ds in demands.items()}

    best_hour, best = 0.0, at(0.0)
    for h in range(1, int(duration) + 1):  # each hour EPANET reports, the first of equals kept
        d = at(float(h))
        if sum(d.values()) > sum(best.values()) + 1e-12:
            best_hour, best = float(h), d
    r = ep.read_inp(text, "us_patterns.inp")
    v = r["values"]
    equal("US file: the hour of the greatest demand", f"at {int(best_hour)}:00 into the 48:00 simulation" in v["imported"], True)
    reference = json.loads((FIXTURES / "us_patterns.json").read_text())["demands"]
    epanet = next(t["demands"] for t in reference if t["time"] == best_hour * 3600)
    for j in v["junctions"]:
        near(f"US file: draw at {j['node']}, L/s", j["draw_lps"], best[j["node"]], rel=0, abs_=5e-4)
        near(f"US file: draw at {j['node']} by EPANET 2.2, L/s", best[j["node"]], epanet[j["node"]], rel=0, abs_=1e-5)
    totals = {t["time"]: sum(t["demands"].values()) for t in reference}
    equal("US file: EPANET's greatest total at the same hour", max(totals, key=lambda t: (round(totals[t], 6), -t)), best_hour * 3600)

    elev = {w[0]: float(w[1]) for w in sec["JUNCTIONS"]}
    for j in v["junctions"]:
        near(f"US file: ground at {j['node']}, m", j["ground_m"], elev[j["node"]] * FOOT, rel=0, abs_=5e-4)
    levels = {w[0]: float(w[1]) * FOOT for w in sec["RESERVOIRS"]}
    levels |= {w[0]: (float(w[1]) + float(w[3])) * FOOT for w in sec["TANKS"]}  # a tank at its elevation and least level
    equal("US file: the reservoirs", [s["node"] for s in v["sources"]], list(levels))
    for s in v["sources"]:
        near(f"US file: level of {s['node']}, m", s["level_m"], levels[s["node"]], rel=0, abs_=5e-4)
    status = {}
    for w in sec["PIPES"]:
        status[w[0]] = w[7].upper() if len(w) > 7 else "OPEN"
    for w in sec["STATUS"]:
        status[w[0]] = w[1].upper()  # the last word holds
    open_pipes = [w for w in sec["PIPES"] if status[w[0]] != "CLOSED"]
    equal("US file: the open pipes", [p["pipe_id"] for p in v["pipes"]], [w[0] for w in open_pipes])
    for p, w in zip(v["pipes"], open_pipes, strict=False):
        bore = float(w[4]) * INCH * 1000
        near(f"US file: length of {w[0]}, m", p["length_m"], float(w[3]) * FOOT, rel=0, abs_=5e-4)
        near(f"US file: bore of {w[0]}, mm", p["internal_mm"] if p["internal_mm"] is not None else p["nominal_mm"], bore, rel=0, abs_=5e-3)
        equal(f"US file: nominal of {w[0]}, mm", p["nominal_mm"], round(bore))
        near(f"US file: C of {w[0]}", p["c"], float(w[5]))
        equal(f"US file: ends of {w[0]}", (p["from_node"], p["to_node"]), (w[1], w[2]))


def check_written(near, equal) -> None:
    inp = dn.NetworkInput()
    text = ep.write_inp(inp)
    sec = read_sections(text)
    opts = {" ".join(w[:-1]).upper(): w[-1] for w in sec["OPTIONS"]}
    equal("written: flows in L/s, Hazen-Williams", (opts["UNITS"], opts["HEADLOSS"]), ("LPS", "H-W"))
    equal("written: one period", {" ".join(w[:-1]).upper(): w[-1] for w in sec["TIMES"]}["DURATION"], "0:00")
    pop = sum(j.population for j in inp.junctions)
    k = peak_factor(pop)
    for w, j in zip(sec["JUNCTIONS"], inp.junctions, strict=True):
        equal(f"written: junction {j.node}", w[0], j.node)
        near(f"written: ground at {j.node}", float(w[1]), j.ground_m)
        near(f"written: demand at {j.node}, L/s", float(w[2]), k * j.population * inp.rate_lpcd / 86_400, rel=1e-6)
    equal("written: the reservoir", sec["RESERVOIRS"], [[s.node, f"{s.level_m:g}"] for s in inp.sources])
    for k_, (w, p) in enumerate(zip(sec["PIPES"], inp.pipes, strict=True), 1):
        equal(f"written: pipe {k_}'s ID and ends", w[:3], [str(k_), p.from_node, p.to_node])
        near(f"written: pipe {k_}'s length", float(w[3]), p.length_m)
        near(f"written: pipe {k_}'s bore", float(w[4]), p.internal_mm or p.nominal_mm)
        near(f"written: pipe {k_}'s C", float(w[5]), C_TABLE[inp.material])
        equal(f"written: pipe {k_} open, no minor loss", (w[6], w[7]), ("0", "Open"))
    # each node placed in rows by its count of pipes from the reservoir, a hundred apart
    nbrs: dict[str, list[str]] = {}
    for p in inp.pipes:
        nbrs.setdefault(p.from_node, []).append(p.to_node)
        nbrs.setdefault(p.to_node, []).append(p.from_node)
    hop = {s.node: 0 for s in inp.sources}
    queue = deque(hop)
    while queue:
        n = queue.popleft()
        for m in nbrs.get(n, []):
            if m not in hop:
                hop[m] = hop[n] + 1
                queue.append(m)
    xy = {w[0]: (float(w[1]), float(w[2])) for w in sec["COORDINATES"]}
    equal("written: a place for every node", sorted(xy), sorted(hop))
    for n, h in hop.items():
        near(f"written: node {n} in row {h}", xy[n][0], 100.0 * h)
    equal("written: no two nodes in one place", len(set(xy.values())), len(xy))


def main() -> int:
    bad: list[str] = []
    n_values = 0

    def near(label: str, got: float, want: float, rel: float = 1e-9, abs_: float = 1e-9) -> None:
        nonlocal n_values
        n_values += 1
        if got is None or abs(got - want) > rel * max(abs(want), 1.0) + abs_:
            bad.append(f"{label}: {got} against {want}")

    def equal(label: str, got: object, want: object) -> None:
        nonlocal n_values
        n_values += 1
        if got != want:
            bad.append(f"{label}: {got!r} against {want!r}")

    check_units(near)
    check_us_file(near, equal)
    check_written(near, equal)
    for line in bad[:40]:
        print("BAD", line)
    if bad:
        return 1
    print(f"OK: {n_values} values of EPANET's file (units of flow, the US file's draws at the greatest demand against EPANET 2.2, its "
          "levels, lengths, bores and closed pipes, and the worked example written) agree with the independent hand check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
