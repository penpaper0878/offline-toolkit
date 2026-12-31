"""EPANET's network file (WAT-040): reading it as EPANET reads it, the period of the greatest demand, units, what is refused and what is
left out with a note, the file written and read back, the nodes laid out, and the import and the engine against EPANET 2.2's own
results (tests/fixtures/epanet, written by generate.py there with the EPANET toolkit). The arithmetic is in the hand check
(tests/handcheck/check_epanet.py)."""

import json
import pathlib

import pytest

from app.modules.water.domain import distribution as dn
from app.modules.water.domain import epanet as ep

FIXTURES = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "epanet"
BASE = dn.NetworkInput().model_dump(mode="json")


def _network(values: dict) -> dn.NetworkInput:
    return dn.NetworkInput.model_validate({**BASE, **values})


def _inp(*sections: str, options: str = " Units LPS\n Headloss H-W") -> str:
    return "\n".join(sections) + f"\n[OPTIONS]\n{options}\n[END]\n"


SMALL = ("[JUNCTIONS]\n J1 100 2.5\n J2 98 4 \n[RESERVOIRS]\n R 130\n[PIPES]\n P1 R J1 500 200 130\n P2 J1 J2 300 150 130\n")


def _refused(text: str) -> list[str]:
    with pytest.raises(ep.ImportRefused) as exc:
        ep.read_inp(text, "net.inp")
    return exc.value.messages


def test_lines_are_read_as_epanet_reads_them():
    assert ep.tokens(' J-1 \t 10.5  "a name" 7 ; a comment "x"') == ["J-1", "10.5", "a name", "7"]
    assert ep.tokens('"unclosed text') == ["unclosed text"] and ep.tokens("   ; all comment") == []
    sec = ep.sections("before any section\n[junctions]\n J1 1\n\n; a note\n[Pipes] ; pipes\n P1 a b 1 1 1\n[END]\n[TANKS]\n T 1 2 3 4 5 6\n")
    assert list(sec) == ["JUNCTIONS", "PIPES"] and [x.fields for x in sec["JUNCTIONS"]] == [["J1", "1"]]
    assert sec["PIPES"][0].no == 7


@pytest.mark.parametrize(("fields", "seconds"), [
    (["55:00"], 198_000), (["1:30:15"], 5415), (["24"], 86_400), (["1.5"], 5400), (["30", "MIN"], 1800), (["2", "days"], 172_800),
    (["90", "seconds"], 90), (["3", "hours"], 10_800), (["x"], None), (["1:x"], None), ([], None),
])
def test_times_as_epanet_writes_them(fields, seconds):
    assert ep.seconds(fields) == seconds


def test_a_small_file_in_litres_a_second():
    r = ep.read_inp(_inp("[TITLE]\nA small zone\n", SMALL, "[COORDINATES]\n R 0 0\n J2 10 -5\n"), "C:\\work\\small.inp")
    v = r["values"]
    assert v["sources"] == [{"node": "R", "level_m": 130.0}]
    assert v["junctions"] == [{"node": "J1", "ground_m": 100.0, "population": 0, "draw_lps": 2.5},
                              {"node": "J2", "ground_m": 98.0, "population": 0, "draw_lps": 4.0}]
    assert [(p["pipe_id"], p["length_m"], p["nominal_mm"], p["internal_mm"], p["c"]) for p in v["pipes"]] == [
        ("P1", 500.0, 200, None, None), ("P2", 300.0, 150, None, None)]
    assert v["c_value"] == 130 and v["coordinates"] == [{"node": "R", "x": 0.0, "y": 0.0}, {"node": "J2", "x": 10.0, "y": -5.0}]
    assert v["imported"] == ("small.inp, A small zone, flows in LPS: each junction's draw at the start of the simulation, its only "
                             "period")
    assert r["summary"] == ["small.inp: A small zone", "2 junctions, 1 reservoir and 2 pipes",
                            "Flows in LPS, lengths and levels in metres, diameters in millimetres: taken in L/s, m and mm",
                            "Each junction's draw at the start of the simulation, its only period: 6.50 L/s together",
                            "Coordinates for 2 of the 3 nodes"]
    assert r["notes"] == ["Each pipe's diameter in the file is its bore: the nominal diameter is the bore to the millimetre, and the "
                          "internal diameter the bore where not a whole millimetre, in none of them (interpretation 283).",
                          "Every pipe has C = 130: taken as the network's C."]
    result = dn.design_distribution_network(_network(v))
    assert result["status"] in ("ok", "not_ok") and result["data"]["peak_flow"] == pytest.approx(0.0065)


@pytest.mark.parametrize(("units", "factor"), [
    ("CFS", 28.316846592), ("GPM", 0.0630901964), ("MGD", 43.812636), ("IMGD", 52.616782), ("AFD", 14.276410), ("LPS", 1.0),
    ("LPM", 1 / 60), ("MLD", 11.574074), ("CMH", 1 / 3.6), ("CMD", 1 / 86.4), ("CMS", 1000.0),
])
def test_each_unit_of_flow_and_its_lengths(units, factor):
    us = units in ("CFS", "GPM", "MGD", "IMGD", "AFD")
    small = SMALL.replace("500 200", "500 8").replace("300 150", "300 6") if us else SMALL  # inches, or millimetres
    r = ep.read_inp(_inp(small, options=f" Units {units}\n Headloss H-W"), "u.inp")
    v = r["values"]
    assert v["junctions"][0]["draw_lps"] == pytest.approx(round(2.5 * factor, 3), abs=1e-9)
    assert v["sources"][0]["level_m"] == pytest.approx(130 * (0.3048 if us else 1.0), abs=5e-4)
    assert v["pipes"][0]["length_m"] == pytest.approx(500 * (0.3048 if us else 1.0), abs=5e-4)
    assert (v["pipes"][1]["nominal_mm"], v["pipes"][1]["internal_mm"]) == ((152, 152.4) if us else (150, None))


def test_a_file_without_units_is_in_gallons_a_minute():
    r = ep.read_inp("[JUNCTIONS]\n J1 100 10\n[RESERVOIRS]\n R 200\n[PIPES]\n P1 R J1 1000 6 100\n", "old.inp")
    assert r["values"]["junctions"][0]["draw_lps"] == pytest.approx(0.631) and r["values"]["pipes"][0]["internal_mm"] == 152.4
    assert r["values"]["pipes"][0]["nominal_mm"] == 152 and r["values"]["sources"][0]["level_m"] == pytest.approx(60.96)


def test_the_period_of_greatest_demand_by_patterns_start_and_multiplier():
    text = _inp(
        "[JUNCTIONS]\n A 10 10 day\n B 10 5\n C 10 -6 well\n D 10 0\n[RESERVOIRS]\n R 50\n",
        "[PIPES]\n 1 R A 100 300 120\n 2 A B 100 300 120\n 3 B C 100 300 120\n 4 C D 100 300 120\n",
        "[PATTERNS]\n day 0.5 1.0 2.0\n day 1.5\n well 1 1 0 1\n flat 1.2\n",
        "[TIMES]\n Duration 6:00\n Pattern Timestep 1:00\n Pattern Start 2:00\n",
        options=" Units LPS\n Headloss H-W\n Pattern flat\n Demand Multiplier 2")
    r = ep.read_inp(text, "p.inp")
    # periods from 2 (the start) to 8: A by day [0.5, 1, 2, 1.5], B by flat 1.2, C by well [1, 1, 0, 1]; the totals before the
    # multiplier: 2: 20 + 6 + 0 = 26 is the greatest (day 2.0 at period 2, the well off); at 0:00 of the simulation
    draws = [j["draw_lps"] for j in r["values"]["junctions"]]
    assert draws == [40.0, 12.0, 0.0, 0.0]
    assert "at 0:00 into the 6:00 simulation" in r["values"]["imported"] and "by the demand multiplier 2" in r["values"]["imported"]
    later = ep.read_inp(text.replace("Pattern Start 2:00", "Pattern Start 0:00"), "p.inp")
    assert [j["draw_lps"] for j in later["values"]["junctions"]] == [40.0, 12.0, 0.0, 0.0]  # period 2 again, at 2:00
    assert "at 2:00 into the 6:00 simulation" in later["values"]["imported"]
    one = ep.read_inp(text.replace("Duration 6:00", "Duration 0"), "p.inp")  # the start alone: period 2
    assert [j["draw_lps"] for j in one["values"]["junctions"]] == [40.0, 12.0, 0.0, 0.0]
    assert "at the start of the simulation, its only period" in one["values"]["imported"]
    inflow = ep.read_inp(text.replace("Pattern Start 2:00", "Pattern Start 3:00").replace("Duration 6:00", "Duration 0:30"), "p.inp")
    assert [j["draw_lps"] for j in inflow["values"]["junctions"]] == [30.0, 12.0, -12.0, 0.0]  # period 3: the well on
    assert "Water flows in at junction C then, 12.00 L/s: taken as a negative draw." in inflow["notes"]


def test_demands_by_category_replace_the_junctions_and_a_default_pattern_one():
    text = _inp("[JUNCTIONS]\n A 10 999\n B 10 4\n[RESERVOIRS]\n R 50\n[PIPES]\n 1 R A 100 300 120\n 2 A B 100 300 120\n",
                "[DEMANDS]\n A 3\n A 2 two ; a school\n[PATTERNS]\n 1 2\n two 3\n")
    v = ep.read_inp(text, "d.inp")["values"]
    assert [j["draw_lps"] for j in v["junctions"]] == [3 * 2 + 2 * 3, 4 * 2]  # pattern 1 the default where no other is named


def test_a_tank_is_a_reservoir_at_its_lowest_water_level():
    text = _inp("[JUNCTIONS]\n A 10 5\n[TANKS]\n T 40 3 1.5 6 20 0\n S 45\n[PIPES]\n 1 T A 100 300 120\n 2 S A 100 300 120\n")
    r = ep.read_inp(text, "t.inp")
    assert r["values"]["sources"] == [{"node": "S", "level_m": 45.0}, {"node": "T", "level_m": 41.5}]  # a line of two fields: a reservoir
    assert any(n.startswith("Tank T is taken as a reservoir at its lowest water level") for n in r["notes"])
    assert "tank T taken as a reservoir at its lowest water level" in r["values"]["imported"]


def test_the_hand_written_us_file_against_epanet():
    r = ep.read_inp((FIXTURES / "us_patterns.inp").read_text(), "us_patterns.inp")
    ref = json.loads((FIXTURES / "us_patterns.json").read_text())
    totals = [(sum(t["demands"].values()), -t["time"], t["demands"]) for t in ref["demands"]]
    best = max(totals, key=lambda x: (round(x[0], 6), x[1]))
    assert -best[1] == 11 * 3600 and "at 11:00 into the 48:00 simulation" in r["values"]["imported"]
    for j in r["values"]["junctions"]:
        assert j["draw_lps"] == pytest.approx(best[2][j["node"]], abs=6e-4), j["node"]
    net = _network(r["values"])
    result = dn.design_distribution_network(net)
    heads = {j["node"]: j["head"] for j in result["data"]["junctions"]}
    flows = {p["pipe"]: p["flow"] * 1000 for p in result["data"]["pipes"]}
    exp = ref["export"]
    assert max(abs(heads[n] - exp["heads"][n]) for n in heads) < 0.01
    big = max(abs(q) for q in exp["flows"].values())
    assert max(abs(flows[k] - exp["flows"][k]) for k in flows) < 0.0005 * big + 0.02
    assert {s["node"]: s["level"] for s in result["data"]["sources"]} == {"R1": pytest.approx(243.84), "T1": pytest.approx(228.6)}


def test_what_the_us_file_leaves_out_is_noted():
    r = ep.read_inp((FIXTURES / "us_patterns.inp").read_text(), "us_patterns.inp")
    assert [p["pipe_id"] for p in r["values"]["pipes"]] == ["P-1", "P-2", "P-3", "P-4", "P-6", "P-8", "P-9", "P-10", "P-11", "P-12",
                                                            "P-13", "P-14"]  # P-5 closed by [STATUS], P-7 closed, P-14 opened
    left = [n for n in r["notes"] if n.startswith("Left out:")]
    assert left == ["Left out: pipes P-5 and P-7, closed.", "Left out: the minor losses of pipe P-2.",
                    "Left out: the emitters at junction J-9.", "Left out: the head pattern of reservoir R1.", "Left out: the controls.",
                    "Left out: the bends drawn in 1 pipe."]
    j7 = next(j for j in r["values"]["junctions"] if j["node"] == "J-7")
    assert j7["draw_lps"] == pytest.approx((25 * 1.6 + 15 * 1.6) * 1.2 * 0.0630901964, abs=6e-4)  # its [DEMANDS], not the 999
    assert r["values"]["c_value"] is None and {p["c"] for p in r["values"]["pipes"]} == {100.0, 110.0, 120.0, 130.0}
    assert "Each pipe keeps its own C, the file's roughness." in r["notes"]
    assert [(p["nominal_mm"], p["internal_mm"]) for p in r["values"]["pipes"][:3]] == [(305, 304.8), (254, None), (203, 203.2)]


def test_the_grid_against_epanet():
    r = ep.read_inp((FIXTURES / "grid.inp").read_text(), "grid.inp")
    ref = json.loads((FIXTURES / "grid.json").read_text())
    net = _network(r["values"])
    assert (len(net.junctions), len(net.pipes), len(net.sources)) == (144, 266, 2)
    result = dn.design_distribution_network(net)
    heads = {j["node"]: j["head"] for j in result["data"]["junctions"]}
    flows = {p["pipe"]: p["flow"] * 1000 for p in result["data"]["pipes"]}
    lost = max(s.level_m for s in net.sources) - min(heads.values())
    assert max(abs(heads[n] - ref["heads"][n]) for n in heads) < 0.002 * lost + 0.002  # EPANET's Hazen-Williams: 10.67, ours 10.68
    big = max(abs(q) for q in ref["flows"].values())
    assert max(abs(flows[k] - ref["flows"][k]) for k in flows) < 0.0005 * big + 0.02


def test_a_network_written_reads_back_the_same():
    worked = dn.NetworkInput()
    text = ep.write_inp(worked, "Worked example; zone [1]")
    assert text.startswith("[TITLE]\nWorked example, zone [1]\n") and text.rstrip().endswith("[END]")
    for section in ("[JUNCTIONS]", "[RESERVOIRS]", "[PIPES]", "[TIMES]", "[REPORT]", "[OPTIONS]", "[COORDINATES]"):
        assert f"\n{section}\n" in text
    assert " Units              LPS" in text and " Headloss           H-W" in text and " Duration           0:00" in text
    back = _network(ep.read_inp(text, "w.inp")["values"])
    want = dn.junction_draws(worked).draws
    assert [j.node for j in back.junctions] == [j.node for j in worked.junctions]
    assert [j.draw_lps for j in back.junctions] == pytest.approx([round(q, 3) for q in want])
    assert [(p.pipe_id, p.from_node, p.to_node, p.length_m, p.nominal_mm) for p in back.pipes] == [
        (str(k), p.from_node, p.to_node, p.length_m, p.nominal_mm) for k, p in enumerate(worked.pipes, 1)]
    assert back.c_value == 140 and [s.level_m for s in back.sources] == [605.5]
    a, b = dn.design_distribution_network(worked), dn.design_distribution_network(back)
    assert [x["head"] for x in b["data"]["junctions"]] == pytest.approx([x["head"] for x in a["data"]["junctions"]], abs=2e-3)
    # pipes of their own C and bores, text IDs, an inflow: kept
    net = _network({"sources": [{"node": "R-1", "level_m": 50}], "junctions": [
        {"node": "A", "ground_m": 10, "population": 0, "draw_lps": 3.25}, {"node": "B~2", "ground_m": 11, "population": 0, "draw_lps": -1.5}],
        "pipes": [{"pipe_id": "M1", "from_node": "R-1", "to_node": "A", "length_m": 120.5, "nominal_mm": 160, "internal_mm": 141.02, "c": 145},
                  {"from_node": "A", "to_node": "B~2", "length_m": 80, "nominal_mm": 100, "c": 110}]})
    again = _network(ep.read_inp(ep.write_inp(net), "x.inp")["values"])
    assert [(p.pipe_id, p.nominal_mm, p.internal_mm, p.c) for p in again.pipes] == [("M1", 141, 141.02, 145), ("2", 100, None, 110)]
    assert [(j.node, j.draw_lps) for j in again.junctions] == [("A", 3.25), ("B~2", -1.5)] and again.c_value is None


def test_nodes_are_laid_out_where_the_map_has_none():
    worked = dn.NetworkInput()
    bare = ep.layout(worked)  # no coordinates: in rows by the pipes from the reservoir
    assert bare["1"] == (0.0, 0.0) and bare["2"][0] == 100.0 and len(set(bare.values())) == len(bare)
    placed = ep.layout(worked.model_copy(update={"coordinates": [dn.CoordRow(node="1", x=1000, y=2000),
                                                                 dn.CoordRow(node="11", x=3000, y=1000)]}))
    assert placed["1"] == (1000.0, 2000.0) and placed["11"] == (3000.0, 1000.0) and len(set(placed.values())) == len(placed)
    xs, ys = [p[0] for p in placed.values()], [p[1] for p in placed.values()]
    assert max(xs) - min(xs) < 6000 and max(ys) - min(ys) < 6000  # near the nodes placed
    lines = ep.write_inp(worked).split("[COORDINATES]\n")[1].split("\n\n")[0].splitlines()
    assert len(lines) == 1 + 11 and lines[1].split()[0] == "1"


@pytest.mark.parametrize(("text", "message"), [
    ("just some text\n", "net.inp has no sections such as [JUNCTIONS] or [PIPES]: it is not an EPANET network file."),
    (_inp(SMALL, "[PUMPS]\n PU1 R J1 HEAD c1\n[VALVES]\n V1 J1 J2 150 PRV 30 0\n"),
     "The file has pump PU1 and valve V1: the network design takes a network fed by gravity"),
    (_inp(SMALL.replace("P2 J1 J2 300 150 130", "P2 J1 J2 300 150 130 0 CV")), "The file has check valves in pipe P2"),
    (_inp(SMALL, options=" Units LPS\n Headloss D-W"), "The file works the loss of head by Darcy-Weisbach"),
    (_inp(SMALL, options=" Units GALLONS"), "The file's flow units, GALLONS, are none of EPANET's"),
    (_inp(SMALL.replace("J1 100 2.5", "J1 100 2.5 peak")), "The demands of junction J1 (peak) follow patterns the file does not define."),
    (_inp(SMALL.replace("[RESERVOIRS]\n R 130\n", "")), "The file has no reservoir or tank to feed the network."),
    (_inp(SMALL.replace("J2 98 4", "J1 98 4")), "Line 3: node J1 is entered more than once."),
    (_inp(SMALL.replace("P2 J1", "P1 J1")), "Line 8: pipe P1 is entered more than once."),
    (_inp(SMALL.replace("J1 100 2.5", "J1 1o0 2.5")), "Line 2: junction J1's elevation, '1o0', is not a number."),
    (_inp(SMALL.replace("P1 R J1 500 200 130", "P1 R J1 500 200")), "Line 7: pipe P1 needs its two nodes, length, diameter and roughness."),
    (_inp(SMALL.replace("J2 98 4", "J2-" + "x" * 30 + " 98 4").replace("J1 J2", "J1 J2-" + "x" * 30)),
     "The node ID 'J2-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxx' is not one the design takes: up to 31 letters"),
    (_inp(SMALL.replace("P2 J1 J2 300 150 130", "P2 J1 J2 0 150 130")), "Pipe P2: its length, 0 m, must be more than 0 m."),
    (_inp(SMALL.replace("P2 J1 J2 300 150 130", "P2 J1 J2 300 9 130")), "Pipe P2: its diameter, 9 mm, is beyond the 15 to 2,200 mm"),
    (_inp(SMALL.replace("P2 J1 J2 300 150 130", "P2 J1 J2 300 2400 130")), "Pipe P2: its diameter, 2400 mm, is beyond the 15 to 2,200"),
    (_inp(SMALL.replace("J2 98 4", "J2 98 20000")), "Junction J2: its draw, 20000 L/s, must be at most 10000 L/s."),
    (_inp(SMALL.replace("P2 J1 J2", "P2 J1 J9")), "Pipe P2 joins node J9, which is neither a reservoir nor a junction."),
    (_inp(SMALL.replace("P2 J1 J2 300 150 130", "P2 J1 J2 300 150 130 0 Closed")), "Pipe P2, closed in the file, is left out."),
    (_inp(SMALL.replace("J1 100 2.5", "J1 100 0").replace("J2 98 4", "J2 98 0")), "as entered, the network draws no water"),
    (_inp(SMALL, "[TIMES]\n Duration 9000:00\n Pattern Timestep 0:01\n[PATTERNS]\n a 1 2 3 4 5 6 7\n b 1 2 3 4 5 6 7 8 9 10 11\n"
                 " c 1 2 3 4 5 6 7 8 9 10 11 12 13\n d 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17\n"
                 " e 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19\n").replace(
        "J1 100 2.5", "J1 100 2.5 a").replace("J2 98 4", "J2 98 4 b").replace(
        "[PIPES]", "[JUNCTIONS]\n J3 1 1 c\n J4 1 1 d\n J5 1 1 e\n[PIPES]\n P3 J2 J3 10 100 100\n P4 J3 J4 10 100 100\n P5 J4 J5 10 100 100"),
     "The file's demand patterns repeat only after 323,323 periods"),
])
def test_what_cannot_be_taken_is_refused_naming_it(text, message):
    assert any(message in m for m in _refused(text)), _refused(text)


def test_more_items_than_the_design_takes_are_refused():
    many = "[JUNCTIONS]\n" + "".join(f" J{k} 10 1\n" for k in range(dn.MOST_JUNCTIONS + 1))
    pipes = "[PIPES]\n" + "".join(f" P{k} {'R' if k == 0 else f'J{k - 1}'} J{k} 10 100 100\n" for k in range(dn.MOST_JUNCTIONS + 1))
    pipes += "".join(f" Q{k} J{k % dn.MOST_JUNCTIONS} J{k % dn.MOST_JUNCTIONS + 1} 10 100 100\n" for k in range(dn.MOST_PIPES - dn.MOST_JUNCTIONS))
    pipes += " Z1 J1 J2 10 100 100 0 Closed\n"  # a closed pipe is not counted
    messages = _refused(_inp(many, "[RESERVOIRS]\n" + "".join(f" R{k} 50\n" for k in range(21)), pipes))
    assert f"The file has 21 reservoirs and tanks: the network design takes at most {dn.MOST_SOURCES}." in messages
    assert f"The file has {dn.MOST_JUNCTIONS + 1:,} junctions: the network design takes at most {dn.MOST_JUNCTIONS:,}." in messages
    assert f"The file has {dn.MOST_PIPES + 1:,} open pipes: the network design takes at most {dn.MOST_PIPES:,}." in messages


def test_a_long_import_note_is_cut_to_the_inputs_limit():
    closed = "".join(f" CLOSED-PIPE-{k:04d} J1 J2 300 150 130 0 Closed\n" for k in range(30))
    minor = "".join(f" MINOR-LOSS-PIPE-{k:04d} J1 J2 300 150 130 2.5 Open\n" for k in range(30))
    r = ep.read_inp(_inp(SMALL + closed + minor), "n.inp")
    note = r["values"]["imported"]
    assert len(note) == ep.NOTE_LENGTH and note.endswith("\u2026") and "pipes CLOSED-PIPE-0000, CLOSED-PIPE-0001" in note
    assert "Left out: pipes CLOSED-PIPE-0000" in " ".join(r["notes"]) and "and 10 more, closed." in " ".join(r["notes"])
    _network(r["values"])
