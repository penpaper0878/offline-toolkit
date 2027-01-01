"""The extended period simulation (WAT-041): the worked example, the engine on EPANET files against EPANET 2.3's own results
(tests/fixtures/epanet_eps, written by generate.py there), the limits refused, tanks run empty, pumps short of head or beyond their
curves, long runs, the EPANET file read in its units and written back. The arithmetic is in the hand check
(tests/handcheck/check_simulation.py); the kernel's method against EPANET is in test_extended_period.py."""

import json
import pathlib

import pytest
from pydantic import ValidationError

from app.engineering import extended_period as kp
from app.modules.water.domain import epanet as ep
from app.modules.water.domain import simulation as sm

FIXTURES = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "epanet_eps"
BASE = sm.SimulationInput().model_dump(mode="json")


def _inp(**changes) -> sm.SimulationInput:
    return sm.SimulationInput.model_validate({**BASE, **changes})


def _tables(res: dict) -> dict[str, dict]:
    return {i["title"].split(":")[0]: i for s in res["sheet"]["sections"] for i in s["items"] if i["kind"] == "table"}


def _checks(res: dict) -> dict[str, dict]:
    return {i["id"]: i for s in res["sheet"]["sections"] for i in s["items"] if i["kind"] == "check"}


def test_the_worked_example_keeps_its_reservoir_between_the_pumps_controls():
    res = sm.design_network_simulation(sm.SimulationInput())
    assert res["status"] == "ok" and (res["checks_passed"], res["checks_total"]) == (8, 8)
    d = res["data"]
    assert d["critical"] == "11" and d["least_residual"] == pytest.approx(15.9208, abs=1e-4) and d["least_residual_at"] == 31031
    assert d["population"] == 10_000 and d["average_flow"] == pytest.approx(10_000 * 161.9 / 86_400 / 1000)
    assert d["volume"] == pytest.approx(1619.0, abs=0.05)  # the average day's water: P r, the pattern's mean 1
    assert d["times"][:5] == [0, 3600, 7200, 9360, 10800] and len(d["times"]) == 28
    tank = d["tanks"][0]
    assert tank["least"] == pytest.approx(1.4922, abs=1e-4) and tank["greatest"] == pytest.approx(4.5, abs=1e-4)
    assert tank["empty_hours"] == 0 and tank["full_hours"] == 0 and tank["end"] == pytest.approx(3.6972, abs=1e-4)
    p1, p2 = d["pumps"]
    assert p1["hours"] == pytest.approx((9360 + (73_249 - 31_031)) / 3600) and p1["starts"] == 1 and p2["hours"] == 0
    assert p1["energy"] == pytest.approx(249.2, abs=0.05) and p1["greatest_flow"] < p1["q_max"]
    tables = _tables(res)
    assert len(tables["Junctions through the simulation"]["rows"]) == 11 and len(tables["Pipes at their greatest flow"]["rows"]) == 15
    assert [r[2] for r in tables["What changed and when"]["rows"]] == [
        "Pump P1 closed: control 2, tank 1 at or above 4.5 m", "Pump P1 open: control 1, tank 1 at or below 1.5 m",
        "Pump P1 closed: control 2, tank 1 at or above 4.5 m"]
    assert len(tables["The network at each time"]["rows"]) == 28 and [c["id"] for c in res["charts"]] == ["tanks", "flows", "residual"]
    flags = [f["message"] for f in res["sheet"]["flags"]]
    assert any("illustrative" in f for f in flags) and any("peak at 2.30, below the peak factor 3" in f for f in flags)
    keys = {k["sym"]: k["value"] for k in res["key_results"]}
    assert keys == {"V_d": 1619.0, "p_min": 15.92, "V": 0.72, "h_min": 1.49, "E": 249.2}


@pytest.mark.parametrize("name", ["pumped", "valves"])
def test_an_epanet_file_simulated_against_epanet(name):
    """Within the difference of the Hazen-Williams forms (the engine's the velocity form, EPANET's 4.727 L / C^1.852 / d^4.871 in
    feet): a few millimetres of head, a few millilitres a second, the controls' times within seconds."""
    ref = json.loads((FIXTURES / f"{name}.json").read_text())
    got = ep.read_eps_inp((FIXTURES / f"{name}.inp").read_text(), f"{name}.inp")
    inp = sm.SimulationInput.model_validate({**BASE, **got["values"]})
    model, nodes, links = sm.build(inp)
    sim = kp.simulate(model)
    at = {i.time: i for i in sim.instants}
    times = [x["time"] for x in ref["instants"]]
    assert len(sim.instants) == len(times)
    assert all(abs(a.time - b) <= 12 for a, b in zip(sim.instants, times, strict=True))
    common = [x for x in ref["instants"] if x["time"] in at]
    assert len(common) >= len(times) - 2
    for x in common:
        i = at[x["time"]]
        for nid, h in x["heads"].items():
            assert i.heads[nodes.index(nid)] == pytest.approx(h, abs=0.005), (x["time"], nid)
        for lid, q in x["flows"].items():
            assert i.flows[links.index(lid)] * 1000 == pytest.approx(q, abs=0.005), (x["time"], lid)
            assert (i.status[links.index(lid)] > kp.CLOSED) == x["open"][lid], (x["time"], lid)
    res = sm.design_network_simulation(inp)
    assert res["status"] in ("ok", "not_ok") and res["data"]["times"] == [i.time for i in sim.instants]


@pytest.mark.parametrize(("changes", "message"), [
    ({"design_year": 2028}, "The design year must come after the first year of the scheme."),
    ({"sources": [], "tanks": []}, "Enter a reservoir or a tank to feed the network."),
    ({"step_min": 90.0}, "The hydraulic step must be no longer than the pattern step"),
    ({"tanks": [{**BASE["tanks"][0], "node": "20"}]}, "Node 20 is entered more than once"),
    ({"pumps": [BASE["pumps"][0], {**BASE["pumps"][1], "pump_id": "RM"}]}, "Link RM is entered more than once"),
    ({"tanks": [{**BASE["tanks"][0], "least_m": 5.0}]}, "Tank 1: its least level must be below its full level."),
    ({"tanks": [{**BASE["tanks"][0], "start_m": 6.0, "most_m": 5.5}]}, "Tank 1: its start level must lie between"),
    ({"pipes": [*BASE["pipes"], {**BASE["pipes"][0], "pipe_id": "X", "to_node": "1"}]}, "Pipe X runs from node 1 to itself."),
    ({"pipes": [*BASE["pipes"], {**BASE["pipes"][0], "pipe_id": "X", "to_node": "77"}]}, "Pipe X joins node 77, which is none of"),
    ({"pumps": [{**BASE["pumps"][0], "curve": "C9"}, BASE["pumps"][1]]}, "Pump P1 follows curve C9, which is not among the curves."),
    ({"curves": [{"curve": "C1", "flow_lps": 0, "head_m": 52}, {"curve": "C1", "flow_lps": 30, "head_m": 55},
                 {"curve": "C1", "flow_lps": 45, "head_m": 30}]}, "Curve C1: its heads must fall as its flows rise"),
    ({"junctions": [{**BASE["junctions"][0], "pattern": "NIGHT"}, *BASE["junctions"][1:]]}, "The pattern of junction 2, NIGHT, is not"),
    ({"demands": [{"node": "1", "base_lps": 1.0, "pattern": None}]}, "A further demand is entered at node 1, which is not a junction."),
    ({"controls": [{**BASE["controls"][0], "link": "P7"}]}, "Control 1 works link P7, which is none of the pipes, pumps and valves."),
    ({"controls": [{**BASE["controls"][0], "link": "RM", "action": "set", "setting": 1.0}]}, "Control 1: Set takes a setting"),
    ({"controls": [{**BASE["controls"][0], "node": "20"}]}, "Control 1: a level is a tank's or a junction's"),
    ({"controls": [{**BASE["controls"][0], "when": "clock", "value": 25.0}]}, "Control 1: a time of day is under 24 hours."),
    ({"pipes": [p for p in BASE["pipes"] if p["to_node"] != "11"]}, "Node 11 reaches no reservoir or tank"),
    ({"valves": [{"valve_id": "V1", "from_node": "1", "to_node": "2", "kind": "prv", "diameter_mm": 150, "setting": 20, "minor_k": 0,
                  "status": "active"}]}, "Valve V1: a PRV must join two junctions"),
    ({"valves": [{"valve_id": f"V{k}", "from_node": a, "to_node": b, "kind": "prv", "diameter_mm": 150, "setting": 20, "minor_k": 0,
                  "status": "active"} for k, (a, b) in enumerate((("2", "3"), ("5", "3")), 1)]},
     "The valves are placed as EPANET refuses: valve V1 and valve V2 share an outlet or run in series."),
    ({"duration_h": 168.0, "step_min": 5.0, "pattern_step_min": 60.0}, "The simulation takes 2,016 steps, beyond the 1,500 allowed"),
])
def test_what_the_simulation_cannot_take_is_refused(changes, message):
    with pytest.raises(ValidationError) as exc:
        _inp(**changes)
    assert message in str(exc.value), str(exc.value)


def test_a_simulation_too_long_for_the_request_is_refused(monkeypatch):
    monkeypatch.setattr(sm, "MOST_WORK", 5_000)  # the worked example takes some 9,000
    with pytest.raises(ValidationError) as exc:
        _inp()
    assert "The simulation is too long for the network to run here" in str(exc.value)


def _gravity_zone(**tank) -> dict:
    """A tank feeding two junctions by gravity, no pump: it runs empty in the morning."""
    return {"sources": [], "tanks": [{"node": "T", "floor_m": 120.0, "least_m": 0.5, "most_m": 4.0, "start_m": 1.5, "diameter_m": 6.0, **tank}],
            "junctions": [{"node": "A", "ground_m": 95.0, "population": 2000, "base_lps": None, "pattern": None},
                          {"node": "B", "ground_m": 93.0, "population": 1500, "base_lps": None, "pattern": None}],
            "pipes": [{"pipe_id": "1", "from_node": "T", "to_node": "A", "length_m": 600.0, "nominal_mm": 150},
                      {"pipe_id": "2", "from_node": "A", "to_node": "B", "length_m": 400.0, "nominal_mm": 150}],
            "pumps": [], "curves": [], "controls": [], "coordinates": []}


def test_a_tank_run_empty_cuts_off_the_junctions_it_feeds():
    res = sm.design_network_simulation(_inp(**_gravity_zone()))
    checks = _checks(res)
    assert res["status"] == "not_ok" and not checks["cut_off"]["ok"] and not checks["tank_1"]["ok"]
    d = res["data"]
    empty_at = next(t for t, lv in zip(d["times"], d["tanks"][0]["levels"], strict=True) if lv <= 0.5 + 1e-9)
    assert d["tanks"][0]["least"] == pytest.approx(0.5) and d["cut_hours"] == pytest.approx((86_400 - empty_at) / 3600)
    assert [j["cut_hours"] for j in d["junctions"]] == [pytest.approx(d["cut_hours"])] * 2
    events = [r[2] for r in _tables(res)["What changed and when"]["rows"]]
    assert events[:2] == ["Tank T empty", "Pipe 1 shut for the while: a tank it joins full or empty"]
    flags = [f["message"] for f in res["sheet"]["flags"]]
    assert any(f.startswith("Junctions A and B are cut off from every reservoir and tank for a while") for f in flags)
    assert any(f.startswith("Tank T ends 0.50 m above its floor, below the 1.50 m it started at") for f in flags)
    day = _tables(res)["The network at each time"]["rows"]
    assert day[-1][-2:] == [None, "all cut off"]


def test_a_pump_short_of_head_and_one_beyond_its_curve_fail_their_checks():
    # the tank 630 m up, above the pump's shut-off head of 624 m: the pump lifts nothing until the tank stands empty and the main
    # shuts, the network cut off from then (the times, states and heads outside the part cut off as EPANET gives them)
    short = sm.design_network_simulation(_inp(tanks=[{**BASE["tanks"][0], "floor_m": 630.0}], residual_m=0.0))
    checks, d = _checks(short), short["data"]
    empty = next(t for t, lv in zip(d["times"], d["tanks"][0]["levels"], strict=True) if lv <= 0.5 + 1e-9)
    assert not checks["pump_head_1"]["ok"] and d["pumps"][0]["xhead_hours"] == pytest.approx(empty / 3600)
    assert [r[2] for r in _tables(short)["What changed and when"]["rows"]] == [
        "Tank 1 empty", "Pipe 1 shut for the while: a tank it joins full or empty",
        "Pipe RM shut for the while: a tank it joins full or empty", "Pump P1 open: control 1, tank 1 at or below 1.5 m"]
    beyond = sm.design_network_simulation(_inp(curves=[{"curve": "C1", "flow_lps": q, "head_m": h} for q, h in ((5, 60), (10, 50), (15, 38))]))
    checks = _checks(beyond)
    assert not checks["pump_curve_1"]["ok"] and checks["pump_curve_1"]["lhs"] > 1


def test_a_simulation_that_does_not_settle_stops_saying_when(monkeypatch):
    monkeypatch.setattr(kp, "MAX_ITER", 1)
    res = sm.design_network_simulation(sm.SimulationInput())
    assert res["status"] == "stopped" and res["stop_message"].startswith("The network did not settle 0:00 into the simulation")


def test_a_long_run_lists_every_few_steps_and_the_events_are_capped():
    res = sm.design_network_simulation(_inp(duration_h=168.0, step_min=15.0, pattern_step_min=60.0,
                                            tanks=[{**BASE["tanks"][0], "diameter_m": 4.0}], residual_m=0.0))
    day = next(t for t in _tables(res).values() if t["title"].startswith("The network every"))
    assert day["title"].startswith("The network every 30 min") and len(day["rows"]) <= sm.MOST_ROWS
    assert day["rows"][-1][0] == "168:00" and day["rows"][1][0] == "0:30"
    events = _tables(res)["What changed and when"]
    assert res["data"]["events"] > sm.MOST_EVENTS and len(events["rows"]) == sm.MOST_EVENTS
    assert events["title"].endswith(f"the first {sm.MOST_EVENTS} of {res['data']['events']}")


def test_the_simulation_is_written_as_epanet_reads_it_and_read_back():
    inp = _inp(start_clock_h=6.5, default_pattern=None, efficiency_pct=72.0,
               junctions=[{**j, "pattern": "DAY" if j["node"] != "7" else None} for j in BASE["junctions"]],
               demands=[{"node": "6", "base_lps": 1.25, "pattern": "EVE"}],
               patterns=BASE["patterns"] + [{"pattern": "EVE", "multiplier": x} for x in (0.5, 1.5)],
               pumps=[{**BASE["pumps"][0], "speed": 0.95, "efficiency_pct": 68.0}, BASE["pumps"][1]],
               valves=[{"valve_id": "V1", "from_node": "4", "to_node": "7", "kind": "prv", "diameter_mm": 150, "setting": 18.5, "minor_k": 0.5,
                        "status": "active"}],
               pipes=[*BASE["pipes"][:13], {**BASE["pipes"][13], "status": "cv"}, BASE["pipes"][14]],
               controls=[*BASE["controls"], {"link": "P2", "action": "open", "setting": None, "when": "clock", "value": 7.25, "node": None},
                         {"link": "P2", "action": "closed", "setting": None, "when": "time", "value": 3.5, "node": None},
                         {"link": "V1", "action": "set", "setting": 15.0, "when": "below", "node": "9", "value": 14.0}])
    text = ep.write_eps_inp(inp, "Zone 1, revision R0")
    assert text.startswith("[TITLE]\nZone 1, revision R0\n") and "\n[END]\n" in text
    assert " P1               20               21               HEAD C1 SPEED 0.95" in text
    assert " LINK P2 OPEN AT CLOCKTIME 7:15 AM" in text and " LINK P1 0.95 IF NODE 1 BELOW 1.5" in text
    assert " Start ClockTime    6:30 AM" in text and " Pump P1 Efficiency P1-EFF" in text
    back = ep.read_eps_inp(text, "zone.inp")
    again = sm.SimulationInput.model_validate({**inp.model_dump(mode="json"), **back["values"]})
    a, b = inp.model_dump(mode="json"), again.model_dump(mode="json")
    for key in ("sources", "tanks", "demands", "curves", "valves", "patterns", "controls", "duration_h", "step_min", "pattern_step_min",
                "start_clock_h", "default_pattern", "efficiency_pct"):
        assert b[key] == a[key], key
    assert [(p["from_node"], p["to_node"], p["status"]) for p in b["pipes"]] == [(p["from_node"], p["to_node"], p["status"]) for p in a["pipes"]]
    assert [(p["pump_id"], p["speed"], p["status"]) for p in b["pumps"]] == [(p["pump_id"], p["speed"], p["status"]) for p in a["pumps"]]
    assert "Left out: the efficiency curves of pump P1, at the pumps' efficiency instead." in back["notes"]
    bases = sm.base_demands(inp)[2]
    assert [j["base_lps"] for j in b["junctions"]] == [round(q, 6) for q in bases]
    r1, r2 = sm.design_network_simulation(inp), sm.design_network_simulation(again.model_copy(update={"pumps": inp.pumps}))
    assert r2["data"]["least_residual"] == pytest.approx(r1["data"]["least_residual"], abs=1e-5)


US = """[TITLE]
A pumped zone in US units
[JUNCTIONS]
 J1 100 50 D
 J2 95 0
[DEMANDS]
 J2 30 D
 J2 10
[RESERVOIRS]
 R 50 HP
[TANKS]
 T 200 10 2 20 40 0 * YES
[PIPES]
 P1 J1 T 2000 8 120 0.5 Open
 P2 J1 J2 1000 6 120 0 Open
[PUMPS]
 PU R J1 HEAD C SPEED 1.1
[VALVES]
 V J2 J1 6 PRV 40 0
[CURVES]
 C 0 200
 C 500 150
 C 800 60
[PATTERNS]
 D 1.0 1.5 0.5
 HP 1 1
[STATUS]
 PU 1.0
[CONTROLS]
 LINK PU CLOSED IF NODE T ABOVE 18
 LINK PU OPEN IF NODE T BELOW 5
 LINK V 35 AT CLOCKTIME 7 PM
 LINK PU OPEN IF NODE J2 BELOW 20 DISABLED
[ENERGY]
 Global Effic 80
[TIMES]
 Duration 48:00
 Hydraulic Timestep 1:00
 Pattern Timestep 2:00
 Pattern Start 4:00
 Report Timestep 0:30
 Start ClockTime 6 am
[OPTIONS]
 Units GPM
 Headloss H-W
 Demand Multiplier 1.2
[END]
"""


def test_a_file_in_us_units_is_read_in_metres_and_litres():
    got = ep.read_eps_inp(US, "us.inp")
    v = got["values"]
    gpm, ft = 3.785411784 / 60, 0.3048
    assert v["junctions"][0] == {"node": "J1", "ground_m": 30.48, "population": 0, "base_lps": round(50 * 1.2 * gpm, 6), "pattern": "D"}
    assert v["junctions"][1]["base_lps"] == round(30 * 1.2 * gpm, 6) and v["demands"] == [{"node": "J2", "base_lps": round(10 * 1.2 * gpm, 6),
                                                                                              "pattern": None}]
    assert v["tanks"] == [{"node": "T", "floor_m": 60.96, "least_m": round(2 * ft, 4), "most_m": round(20 * ft, 4), "start_m": 3.048,
                           "diameter_m": round(40 * ft, 4)}]
    assert v["pumps"] == [{"pump_id": "PU", "from_node": "R", "to_node": "J1", "curve": "C", "speed": 1.0, "status": "open",
                           "efficiency_pct": None}]
    assert [(c["flow_lps"], c["head_m"]) for c in v["curves"]] == [(0.0, 60.96), (round(500 * gpm, 6), 45.72), (round(800 * gpm, 6), 18.288)]
    psi = ft / 0.4333
    assert v["valves"][0]["setting"] == round(40 * psi, 6) and v["valves"][0]["diameter_mm"] == 152.4
    assert [p["multiplier"] for p in v["patterns"]] == [0.5, 1.0, 1.5]  # started two periods on: 4 h at 2 h a period
    assert v["controls"] == [
        {"link": "PU", "action": "closed", "setting": None, "when": "above", "node": "T", "value": round(18 * ft, 6)},
        {"link": "PU", "action": "open", "setting": None, "when": "below", "node": "T", "value": round(5 * ft, 6)},
        {"link": "V", "action": "set", "setting": round(35 * psi, 6), "when": "clock", "node": None, "value": 19.0}]
    assert (v["duration_h"], v["step_min"], v["pattern_step_min"], v["start_clock_h"], v["efficiency_pct"]) == (48.0, 30.0, 120.0, 6.0, 80.0)
    assert v["imported"].startswith("us.inp, A pumped zone in US units, flows in GPM, the demands by the demand multiplier 1.2, the patterns "
                                    "started 2 periods on; left out: the minor losses of pipe P1")
    assert "Left out: the head pattern of reservoir R, held at its head." in got["notes"]
    assert "Left out: the overflow of tank T, shut when full instead." in got["notes"]
    assert "1 control marked DISABLED is left out." in got["notes"]
    assert any(n.startswith("The hydraulic step is 30 min, the least of the file's hydraulic, pattern and report timesteps") for n in got["notes"])
    assert any(n.startswith("The pressure valves' settings and the junctions' levels in controls are taken from PSI") for n in got["notes"])
    res = sm.design_network_simulation(sm.SimulationInput.model_validate({**BASE, **v}))
    assert res["status"] in ("ok", "not_ok") and res["data"]["times"][-1] == 48 * 3600


def _refused(text: str) -> list[str]:
    with pytest.raises(ep.ImportRefused) as exc:
        ep.read_eps_inp(text, "net.inp")
    return exc.value.messages


@pytest.mark.parametrize(("old", "new", "message"), [
    ("[ENERGY]", "[RULES]\n RULE 1\n IF TANK T LEVEL > 18\n THEN PUMP PU STATUS IS CLOSED\n[ENERGY]",
     "The file has rule-based controls ([RULES])"),
    (" PU R J1 HEAD C SPEED 1.1", " PU R J1 POWER 50", "Pump PU works at a constant power"),
    (" PU R J1 HEAD C SPEED 1.1", " PU R J1 HEAD C PATTERN D", "The speed of pump PU follows a pattern"),
    (" PU R J1 HEAD C SPEED 1.1", " PU R J1 HEAD C9", "Pump PU (C9) follows a curve the file does not define."),
    (" V J2 J1 6 PRV 40 0", " V J2 J1 6 GPV C 0", "The file has valve V (GPV) of a kind the simulation does not take"),
    (" T 200 10 2 20 40 0 * YES", " T 200 10 2 20 40 0 VC", "Tank T has a volume curve: the simulation takes each tank as a cylinder."),
    (" Pattern Start 4:00", " Pattern Start 3:00", "The file's pattern start, 3:00, is not a whole number of its pattern timesteps"),
    (" Duration 48:00", " Duration 200:00", "The file's duration, 200:00, is beyond the week"),
    (" LINK V 35 AT CLOCKTIME 7 PM", " LINK P9 OPEN AT TIME 3", "a control works link P9, which the file does not have."),
    (" LINK V 35 AT CLOCKTIME 7 PM", " LINK V 35 AT CLOCKTIME 13 PM", "a control's time, '13 PM', is not a time."),
    (" LINK V 35 AT CLOCKTIME 7 PM", " LINK PU OPEN IF NODE R BELOW 3", "a control on reservoir R's head"),
    (" P2 J1 J2 1000 6 120 0 Open", " P2 J1 J2 1000 6 120 0 CV\n[CONTROLS]\n LINK P2 CLOSED AT TIME 2", "a check valve, which EPANET does not control"),
    (" J1 100 50 D", " J1 100 50 Q", "The demands of junction J1 (Q) follow patterns the file does not define."),
])
def test_what_the_simulation_cannot_take_from_a_file_is_refused(old, new, message):
    assert US.count(old) == 1
    assert any(message in m for m in _refused(US.replace(old, new))), _refused(US.replace(old, new))


def test_a_pump_opened_by_a_control_runs_at_its_rated_speed_as_epanet_opens_it():
    v = ep.read_eps_inp(US.replace(" PU 1.0", " PU 0.9"), "us.inp")["values"]
    assert v["pumps"][0]["speed"] == 0.9
    assert v["controls"][1] == {"link": "PU", "action": "set", "setting": 1.0, "when": "below", "node": "T", "value": round(5 * 0.3048, 6)}
