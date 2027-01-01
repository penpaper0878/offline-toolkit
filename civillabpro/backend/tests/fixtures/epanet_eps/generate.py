"""EPANET's own extended period simulations for the kernel's tests (WAT-041), written beside this script: not run by the tests.

Each network is defined below in SI units (flows in L/s, levels and lengths in m, diameters in mm), written as an INP file in LPS,
and run by the EPANET 2.3 toolkit (the OWA EPANET library, MIT licence, built from its source: github.com/OpenWaterAnalytics/EPANET).
The JSON beside each INP holds the network as defined here and EPANET's results at each time of its simulation: the heads (m), the
flows (L/s), each link's state (open or not) and each pump's power (kW). To write them again, from civillabpro/backend, with the
library built:

    EPANET_LIB=/path/to/libepanet2.so PYTHONPATH=. python tests/fixtures/epanet_eps/generate.py

* pumped.json: the simulation's worked example, a zone's elevated service reservoir filled from a sump by two pumps, one standing by,
  through a rising main, the pump started and stopped by the reservoir's level, the ten junctions and fourteen pipes of the
  distribution network's worked example drawing their populations' demand through an illustrative day.
* valves.json: every kind of link the simulation takes: a PRV into a low zone, a PSV holding the head on a high branch, an FCV filling
  a tank and a check valve out of it, a TCV throttling a branch, a booster with a curve of five points and a pump with a curve of one
  point, a closed pipe; controls at times after the start, at times of day, on a tank's level and on a junction's pressure; a pump's
  speed and a valve's setting changed by controls; demands by two categories, an inflow, two patterns of two-hour periods stepped
  hourly, a start at 6 am and 30 hours.
* empty.json: a tank feeding two junctions by gravity run empty, and a sump under the pump of a zone pumped direct run dry, the
  junctions beyond each cut off until a pipe opened at a time refills its tank; the refilled tank then full, shutting its pipe in.
  EPANET forces the demand of the junctions cut off through the closed links' slight conductance, their heads millions of metres
  below the rest; the kernel drops that demand, and its tests compare the heads and flows outside the junctions cut off.
"""

from __future__ import annotations

import ctypes
import json
import os
import pathlib
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
EN_HEAD, EN_FLOW, EN_STATUS, EN_ENERGY, EN_PUMP_STATE = 10, 8, 11, 13, 16
EN_NODECOUNT, EN_LINKCOUNT, EN_PUMP = 0, 2, 2

DAY = [0.30, 0.25, 0.25, 0.30, 0.55, 1.30, 2.10, 2.30, 1.95, 1.40, 1.05, 0.95, 0.90, 0.85, 0.80, 0.85, 1.00, 1.30, 1.70, 1.45, 1.00,
       0.65, 0.45, 0.35]
RATE = 161.9  # lpcd
JUNCTIONS = ((2, 589.0, 600), (3, 588.0, 900), (4, 585.5, 1100), (5, 587.0, 1000), (6, 585.0, 1400), (7, 583.0, 1200), (8, 584.5, 900),
             (9, 582.5, 1300), (10, 580.0, 1000), (11, 588.5, 600))
PIPES = ((1, 2, 1500, 300), (2, 3, 450, 250), (3, 4, 400, 200), (2, 5, 380, 250), (3, 6, 380, 150), (4, 7, 380, 150), (5, 6, 450, 150),
         (6, 7, 400, 150), (5, 8, 350, 200), (6, 9, 350, 150), (7, 10, 350, 150), (8, 9, 450, 150), (9, 10, 400, 150), (10, 11, 600, 150))

PUMPED = {
    "title": "Zone 1: elevated service reservoir filled from a sump",
    "junctions": [["21", 574.0, 0.0, None]] + [[str(n), z, round(p * RATE / 86_400.0, 6), None] for n, z, p in JUNCTIONS],
    "demands": [],
    "reservoirs": [["20", 572.0]],
    "tanks": [["1", 605.0, 3.0, 0.5, 5.0, 15.0]],
    "pipes": [["RM", "21", "1", 1800.0, 250.0, 140.0, "OPEN"]] + [[str(k), str(a), str(b), float(L), float(d), 140.0, "OPEN"]
                                                                    for k, (a, b, L, d) in enumerate(PIPES, 1)],
    "pumps": [["P1", "20", "21", "C1", 1.0, "OPEN"], ["P2", "20", "21", "C1", 1.0, "CLOSED"]],
    "curves": {"C1": [[0.0, 52.0], [30.0, 42.0], [45.0, 30.0]]},
    "valves": [],
    "patterns": {"DAY": DAY},
    "default_pattern": "DAY",
    "controls": ["LINK P1 OPEN IF NODE 1 BELOW 1.5", "LINK P1 CLOSED IF NODE 1 ABOVE 4.5"],
    "times": {"duration": 24 * 3600, "step": 3600, "pattern_step": 3600, "start_clock": 0},
    "efficiency": 75.0,
}

VALVES = {
    "title": "Every kind of link and control",
    "junctions": [["J1", 60.0, 2.0, "DAY"], ["J2", 55.0, 0.0, None], ["J3", 50.0, 3.0, "DAY"], ["J4", 45.0, 2.5, "FLAT"],
                  ["J5", 20.0, 0.0, None], ["J6", 18.0, 4.0, "DAY"], ["J7", 50.0, 0.0, None], ["J8", 52.0, 3.5, "DAY"],
                  ["J9", 46.0, 0.0, None], ["J10", 58.0, 1.5, "FLAT"], ["J11", 75.0, 0.0, None], ["J12", 80.0, 2.0, "DAY"],
                  ["J13", 40.0, 0.0, None], ["J14", 44.0, -1.0, None]],
    "demands": [["J2", 1.5, "DAY"], ["J2", 0.8, "FLAT"]],
    "reservoirs": [["R1", 100.0], ["R2", 40.0]],
    "tanks": [["T1", 70.0, 2.0, 0.5, 6.0, 8.0], ["T2", 95.0, 3.0, 1.0, 5.0, 6.0]],
    "pipes": [["P1", "R1", "J1", 1200.0, 300.0, 130.0, "OPEN"], ["P2", "J1", "J2", 600.0, 250.0, 130.0, "OPEN"],
              ["P3", "J2", "J3", 500.0, 200.0, 120.0, "OPEN"], ["P4", "J3", "J4", 450.0, 200.0, 120.0, "OPEN"],
              ["P5", "J4", "J1", 700.0, 200.0, 120.0, "OPEN"], ["P10", "J5", "J6", 300.0, 150.0, 110.0, "OPEN"],
              ["P11", "J7", "J8", 400.0, 150.0, 110.0, "OPEN"], ["P12", "J9", "T1", 200.0, 150.0, 120.0, "OPEN"],
              ["P13", "T1", "J1", 800.0, 150.0, 120.0, "CV"], ["P15", "J11", "T2", 300.0, 150.0, 120.0, "OPEN"],
              ["P16", "T2", "J12", 250.0, 150.0, 120.0, "OPEN"], ["P17", "J3", "J14", 350.0, 100.0, 110.0, "OPEN"],
              ["P18", "J14", "J4", 300.0, 100.0, 110.0, "OPEN"], ["P19", "J13", "J3", 400.0, 150.0, 120.0, "OPEN"],
              ["P20", "J8", "J12", 500.0, 100.0, 110.0, "CLOSED"]],
    "pumps": [["PU1", "J10", "J11", "C5", 1.0, "OPEN"], ["PU2", "R2", "J13", "C1P", 1.0, "CLOSED"]],
    "curves": {"C5": [[0.0, 48.0], [2.0, 46.5], [4.0, 43.0], [6.0, 37.0], [8.0, 28.0]], "C1P": [[6.0, 45.0]]},
    "valves": [["V1", "J3", "J5", 150.0, "PRV", 30.0, 0.0, None], ["V2", "J2", "J7", 150.0, "PSV", 38.0, 2.0, None],
               ["V3", "J4", "J9", 100.0, "FCV", 4.0, 3.0, None], ["V4", "J1", "J10", 100.0, "TCV", 50.0, 0.0, None]],
    "patterns": {"DAY": [0.5, 0.6, 1.4, 1.8, 1.2, 0.9, 1.0, 1.3, 1.5, 1.1, 0.5, 0.3], "FLAT": [1.0, 1.2]},
    "default_pattern": None,
    "controls": ["LINK PU1 CLOSED AT CLOCKTIME 10 PM", "LINK PU1 OPEN AT CLOCKTIME 5 AM", "LINK PU1 0.9 AT TIME 10",
                 "LINK PU2 OPEN AT TIME 12", "LINK PU2 CLOSED AT TIME 16", "LINK V1 25 AT TIME 8", "LINK V2 OPEN AT TIME 20",
                 "LINK V3 CLOSED IF NODE T1 ABOVE 5.5", "LINK V3 4 IF NODE T1 BELOW 2", "LINK P18 CLOSED IF NODE J14 ABOVE 46",
                 "LINK P18 OPEN IF NODE J14 BELOW 40"],
    "times": {"duration": 30 * 3600, "step": 3600, "pattern_step": 7200, "start_clock": 6 * 3600},
    "efficiency": 70.0,
}

EMPTY = {
    "title": "A tank run empty and a sump run dry, both refilled",
    "junctions": [["A", 95.0, 3.0, None], ["B", 93.0, 2.0, None], ["C", 60.0, 2.5, None], ["D", 58.0, 1.5, None]],
    "demands": [],
    "reservoirs": [["R1", 50.0], ["R2", 130.0]],
    "tanks": [["T", 120.0, 1.5, 0.5, 4.0, 6.0], ["S", 45.0, 1.2, 0.3, 3.0, 4.0]],
    "pipes": [["G1", "T", "A", 600.0, 150.0, 130.0, "OPEN"], ["G2", "A", "B", 400.0, 150.0, 130.0, "OPEN"],
              ["F2", "R2", "T", 500.0, 100.0, 120.0, "CLOSED"], ["H1", "C", "D", 300.0, 100.0, 120.0, "OPEN"],
              ["F1", "R1", "S", 200.0, 150.0, 120.0, "CLOSED"]],
    "pumps": [["PU", "S", "C", "CP", 1.0, "OPEN"]],
    "curves": {"CP": [[0.0, 40.0], [8.0, 34.0], [12.0, 26.0]]},
    "valves": [],
    "patterns": {"DAY": DAY},
    "default_pattern": "DAY",
    "controls": ["LINK F1 OPEN AT TIME 10", "LINK F1 CLOSED AT TIME 20", "LINK F2 OPEN AT TIME 14"],
    "times": {"duration": 24 * 3600, "step": 3600, "pattern_step": 3600, "start_clock": 0},
    "efficiency": 70.0,
}


def _clock(s: int) -> str:
    return f"{s // 3600}:{s % 3600 // 60:02d}"


def inp(net: dict) -> str:
    """The network as an INP file in LPS."""
    out = ["[TITLE]", net["title"], "", "[JUNCTIONS]"]
    out += [f" {j} {z:g} {q:g} {pat or ''}" for j, z, q, pat in net["junctions"]]
    out += ["", "[DEMANDS]"] + [f" {j} {q:g} {pat or ''}" for j, q, pat in net["demands"]]
    out += ["", "[RESERVOIRS]"] + [f" {r} {h:g}" for r, h in net["reservoirs"]]
    out += ["", "[TANKS]"] + [f" {t} {z:g} {h0:g} {lo:g} {hi:g} {d:g} 0" for t, z, h0, lo, hi, d in net["tanks"]]
    out += ["", "[PIPES]"] + [f" {p} {a} {b} {L:g} {d:g} {c:g} 0 {st}" for p, a, b, L, d, c, st in net["pipes"]]
    out += ["", "[PUMPS]"] + [f" {p} {a} {b} HEAD {c} SPEED {s:g}" for p, a, b, c, s, _ in net["pumps"]]
    out += ["", "[CURVES]"] + [f" {c} {q:g} {h:g}" for c, pts in net["curves"].items() for q, h in pts]
    out += ["", "[VALVES]"] + [f" {v} {a} {b} {d:g} {kind} {s:g} {m:g}" for v, a, b, d, kind, s, m, _ in net["valves"]]
    out += ["", "[STATUS]"] + [f" {p[0]} {p[5]}" for p in net["pumps"] if p[5] != "OPEN"]
    out += [f" {v[0]} {v[7]}" for v in net["valves"] if v[7]]
    out += ["", "[PATTERNS]"] + [f" {p} " + " ".join(f"{x:g}" for x in vals) for p, vals in net["patterns"].items()]
    out += ["", "[CONTROLS]"] + [f" {c}" for c in net["controls"]]
    out += ["", "[ENERGY]", f" Global Efficiency {net['efficiency']:g}"]
    t = net["times"]
    start = t["start_clock"]
    out += ["", "[TIMES]", f" Duration {_clock(t['duration'])}", f" Hydraulic Timestep {_clock(t['step'])}",
            f" Pattern Timestep {_clock(t['pattern_step'])}", f" Report Timestep {_clock(t['step'])}",
            f" Start ClockTime {(start // 3600 - 1) % 12 + 1}:{start % 3600 // 60:02d} {'AM' if start < 43_200 else 'PM'}"]
    out += ["", "[OPTIONS]", " Units LPS", " Headloss H-W", " Trials 400", " Accuracy 0.00000001",
            f" Pattern {net['default_pattern'] or 'NONE'}", "", "[END]", ""]
    return "\n".join(out)


def run(text: str, lib: ctypes.CDLL) -> list[dict]:
    """EPANET's results at each time of the file's simulation."""
    d = tempfile.mkdtemp()
    path = os.path.join(d, "n.inp")
    pathlib.Path(path).write_text(text)
    ph = ctypes.c_void_p()
    lib.EN_createproject(ctypes.byref(ph))
    err = lib.EN_open(ph, path.encode(), os.path.join(d, "n.rpt").encode(), b"")
    if err > 100:
        raise RuntimeError(f"EPANET refused the file: error {err}")
    n, m = ctypes.c_int(), ctypes.c_int()
    lib.EN_getcount(ph, EN_NODECOUNT, ctypes.byref(n))
    lib.EN_getcount(ph, EN_LINKCOUNT, ctypes.byref(m))
    buf = ctypes.create_string_buffer(64)
    nodes, links, pumps = [], [], []
    for i in range(1, n.value + 1):
        lib.EN_getnodeid(ph, i, buf)
        nodes.append(buf.value.decode())
    for k in range(1, m.value + 1):
        lib.EN_getlinkid(ph, k, buf)
        links.append(buf.value.decode())
        kind = ctypes.c_int()
        lib.EN_getlinktype(ph, k, ctypes.byref(kind))
        if kind.value == EN_PUMP:
            pumps.append(k)
    lib.EN_openH(ph)
    lib.EN_initH(ph, 0)
    t, step, v = ctypes.c_long(), ctypes.c_long(), ctypes.c_double()
    out = []
    while True:
        err = lib.EN_runH(ph, ctypes.byref(t))
        if err > 100:
            raise RuntimeError(f"EPANET stopped at {t.value} s: error {err}")
        heads, flows, open_, power, state = {}, {}, {}, {}, {}
        for i, nid in enumerate(nodes, 1):
            lib.EN_getnodevalue(ph, i, EN_HEAD, ctypes.byref(v))
            heads[nid] = round(v.value, 6)
        for k, lid in enumerate(links, 1):
            lib.EN_getlinkvalue(ph, k, EN_FLOW, ctypes.byref(v))
            flows[lid] = round(v.value, 6)
            lib.EN_getlinkvalue(ph, k, EN_STATUS, ctypes.byref(v))
            open_[lid] = v.value > 0.5
        for k in pumps:
            lib.EN_getlinkvalue(ph, k, EN_ENERGY, ctypes.byref(v))
            power[links[k - 1]] = round(v.value, 6)
            lib.EN_getlinkvalue(ph, k, EN_PUMP_STATE, ctypes.byref(v))
            state[links[k - 1]] = int(v.value)
        out.append({"time": t.value, "heads": heads, "flows": flows, "open": open_, "power": power, "pump_state": state,
                    "warning": err})
        lib.EN_nextH(ph, ctypes.byref(step))
        if step.value <= 0:
            break
    lib.EN_closeH(ph)
    lib.EN_close(ph)
    lib.EN_deleteproject(ph)
    return out


def main() -> None:
    lib = ctypes.CDLL(os.environ["EPANET_LIB"])
    version = ctypes.c_int()
    lib.EN_getversion(ctypes.byref(version))
    for name, net in (("pumped", PUMPED), ("valves", VALVES), ("empty", EMPTY)):
        text = inp(net)
        (HERE / f"{name}.inp").write_text(text)
        results = run(text, lib)
        (HERE / f"{name}.json").write_text(json.dumps({"epanet": version.value, "network": net, "instants": results}, indent=1) + "\n")
        print(name, len(results), "instants; warnings at", [r["time"] for r in results if r["warning"]])


if __name__ == "__main__":
    main()
