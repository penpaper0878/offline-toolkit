"""The sewer network (SEW-001): the worked example and its tables, the refusals, the rules at their edges (the sewers at a manhole, a bore
entered, the greater of the two peaks, flushing), the checks that fail and their notes, text IDs and long lists, the water demand's
figures taken in (D97), a sweep of random networks held to the rules, a network at the limits and the report's inputs. The arithmetic
is in the hand check (tests/handcheck/check_sewer_network.py); the kernel's own tests are in test_sewers.py."""

import random
import time

import pytest
from pydantic import ValidationError

from app.engineering import sewers as sw
from app.modules.sewerage.domain import network
from app.modules.sewerage.domain.network import SewerNetworkInput, design_sewer_network
from app.modules.water.domain.demand import DemandInput, design_water_demand

BASE = SewerNetworkInput().model_dump()


def _given(**changes):
    return SewerNetworkInput.model_validate({**BASE, **changes})


def _checks(r):
    return {c["id"]: c for s in r["sheet"]["sections"] for c in s["items"] if c["kind"] == "check"}


def _tables(r):
    return {i["title"].split(":")[0]: i for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "table"}


def _steps(r):
    return [i for s in r["sheet"]["sections"] for i in s["items"] if i["kind"] == "step"]


def _flags(r, level=None):
    return [f["message"] for f in r["sheet"]["flags"] if level in (None, f["level"])]


def _reaches(rows):
    return [{"reach_id": None, "flow_lps": None, "bore_mm": None, **row} for row in rows]


def test_the_worked_example():
    r = design_sewer_network(SewerNetworkInput())
    assert r["status"] == "ok" and (r["checks_passed"], r["checks_total"]) == (10, 10) and r["max_utilisation"] is None
    assert {k["label"]: k["value"] for k in r["key_results"]} == {
        "Design peak flow at the outfall MH12, 2058": 33.22, "Present peak flow at the outfall, 2028": 21.42, "Largest bore": 250.0,
        "Greatest depth to an invert, MH8": 1.87, "Reaches flushed": "8 of 20", "Drop connections": 1}
    assert [s["title"] for s in r["sheet"]["sections"]] == ["Scheme", "Flows", "Sewers", "Levels", "Manholes", "Main sewer"]
    assert list(_checks(r)) == ["design_period", "depth_of_flow", "self_design", "self_present", "velocity", "least_bore", "bore_down",
                                "spacing", "cover", "depth"]
    d = r["data"]
    assert (d["outfall"], d["population"], d["length"], d["per_head"], d["n"]) == ("MH12", 8850, 600.0, 108.0, 0.013)
    assert d["average_lps"] == pytest.approx(8850 * 108 / 86_400) and d["design_peak_lps"] == pytest.approx(3 * 11.0625 + 5000 * 0.6 / 86_400)
    assert d["main"] == [str(k) for k in range(1, 12)] and d["flushed"] == ["1", "2", "3", "12", "13", "15", "19", "20"]
    assert [x[:2] for x in d["drops"]] == [["MH8", "18"]] and d["drops"][0][2] == pytest.approx(0.6599, abs=1e-4)
    assert (d["deepest"], round(d["greatest_depth"], 3)) == ("MH8", 1.867) and d["outfall_ground"] == 584.35
    assert [o["manhole"] for o in d["outfalls"]] == ["MH12"] and d["outfalls"][0]["population"] == 8850
    # the network as laid, rows the manhole schedule takes (SEW-002): the manholes' grounds, each reach's bore and inverts to 1 mm
    assert d["material"] == "rcc" and d["manhole_rows"][7] == {"manhole": "MH8", "ground_m": 585.42}
    assert d["reach_rows"][17] == {"reach_id": None, "from_mh": "MH19", "to_mh": "MH8", "length_m": 30.0, "bore_mm": 200.0,
                                   "invert_up_m": 584.748, "invert_down_m": 584.213}
    assert [row["bore_mm"] for row in d["reach_rows"]] == [a["bore"] for a in d["reaches"]]
    assert [c["id"] for c in r["charts"]] == ["section"] and r["bbs"] is None and r["drawing"] is None and r["quantities"] is None
    chart = r["charts"][0]
    assert chart["x"]["ticks"] == [0, 50, 100, 150, 200, 250, 300, 350]  # 330 m of main sewer
    assert [(s["name"], len(s["points"])) for s in chart["series"]] == [
        ("Ground", 12), ("Crown", 22), ("Water at the design peak (2058)", 22), ("Invert", 22)]
    assert chart["note"].startswith("The main sewer from its head at MH1 down to the outfall at MH12, through 10 manholes")
    assert _flags(r) == [
        "The ground levels and the populations of the worked example are illustrative: take them from the survey and the zone's plan "
        "before adopting the network (interpretation 332).",
        "Reaches 1, 2, 3, 12, 13, 15, 19 and 20 carry too little flow for the self-cleansing velocities at the slopes laid, the velocities "
        "sought no steeper than 1 in 100: they are to be flushed (interpretation 335).",
        "Drop connection: reach 18 into MH8 (0.66 m)."]
    assert network.ENGINE_VERSION == "1.0.0" and r["code_basis"] == ["CPHEEO Sewerage Manual:2013"]


def test_the_tables_of_results():
    r = design_sewer_network(SewerNetworkInput())
    t = _tables(r)
    assert [len(t[k]["rows"]) for k in ("Flows down the network", "Sewers", "Lengths of sewer by bore", "Levels", "Manholes")] == [20, 20, 2, 20, 21]
    first = t["Flows down the network"]["rows"][0]
    assert first[:5] == ["1", 30.0, 350, 350, 3.0] and first[5] == pytest.approx(350 * 108 / 86_400, abs=1e-6)
    assert first[8] == pytest.approx(3 * 350 * 108 / 86_400 + 5000 * 0.03 / 86_400, abs=1e-6)
    assert t["Flows down the network"]["rows"][10][3] == 8850  # the outfall's reach serves the whole zone
    sewers = t["Sewers"]["rows"]
    assert sewers[0][:3] == ["1", 200.0, 100.0] and sewers[0][10] == "flushed" and sewers[10][:3] == ["11", 250.0, 247.0]
    assert t["Lengths of sewer by bore"]["rows"] == [[200.0, 16, 480.0], [250.0, 4, 120.0]]
    levels = t["Levels"]["rows"]
    assert levels[0][:8] == ["1", "MH1", "MH2", 30.0, 586.4, 586.1, 585.2, 584.9]  # the head at the least cover: 586.4 - 1.0 - 0.2
    holes = {row[0]: row for row in t["Manholes"]["rows"]}
    assert (holes["MH8"][6], holes["MH12"][6], holes["MH1"][6], holes["MH4"][6], holes["MH2"][6]) == (
        "drop", "outfall", "head", "junction", "through")
    assert holes["MH12"][3] == holes["MH12"][2] and holes["MH12"][4] is None and holes["MH1"][3] is None
    along = t["Along the main sewer, from its head at MH1 to the outfall at MH12"]["rows"]
    assert len(along) == 12 and along[0][:2] == ["MH1", 0.0] and along[-1][:2] == ["MH12", 330.0] and along[-1][4] is None
    worked = {i["title"]: i for i in _steps(r)}
    assert worked["Reach 11: bore and slope"]["value"] == "250 mm, 1 in 247"
    assert worked["Design peak flow of reach 11"]["sub"] == "3 x 11.062 + 0.035"


REFUSALS = [
    ({"design_year": 2028}, "The design year must come after the first year of the scheme."),
    ({"v_design": 1.2, "v_max": 1.0}, "The self-cleansing velocities must be less than the greatest velocity."),
    ({"bores": [{"bore_mm": 300}, {"bore_mm": 200}]}, "Enter the bores offered smallest first, each once."),
    ({"bores": [{"bore_mm": 200}, {"bore_mm": 200}]}, "Enter the bores offered smallest first, each once."),
    ({"bores": [{"bore_mm": 150}], "least_bore_mm": 200}, "None of the bores offered is as large as the least bore, 200 mm."),
    ({"manholes": BASE["manholes"] + [{"manhole": "MH3", "ground_m": 585}]},
     "Manhole MH3 is entered more than once: name each manhole apart."),
    ({"reaches": [{**BASE["reaches"][0], "reach_id": "3"}] + BASE["reaches"][1:]},
     "Reach 3 is named more than once: give each reach an ID of its own, or leave it blank for the row's number."),
    ({"reaches": [{**BASE["reaches"][0], "to_mh": "MH1"}] + BASE["reaches"][1:]}, "Reach 1 runs from manhole MH1 to itself."),
    ({"reaches": [{**BASE["reaches"][0], "to_mh": "MH99"}] + BASE["reaches"][1:]}, "Reach 1 joins MH99, which is not a manhole entered."),
    ({"reaches": BASE["reaches"] + [{"from_mh": "MH1", "to_mh": "MH13", "length_m": 30, "population": 10}]},
     "Two reaches leave manhole MH1, 1 and 21: a manhole drains by one sewer."),
    ({"manholes": BASE["manholes"] + [{"manhole": "MH22", "ground_m": 585}, {"manhole": "MH23", "ground_m": 585}]},
     "Manholes MH22 and MH23 join no reach: join them to the network or take them out."),
    ({"manholes": [m for m in BASE["manholes"] if m["manhole"] != "MH12"],
      "reaches": BASE["reaches"][:10] + [{**BASE["reaches"][10], "to_mh": "MH1"}] + BASE["reaches"][11:]},
     "Reaches 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 and 11 form a loop: sewage must flow down to an outfall, a manhole no sewer leaves."),
    ({"reaches": [{**BASE["reaches"][0], "population": 0}] + BASE["reaches"][1:], "infiltration_lkmd": 0},
     "Reach 1 carries no sewage at the design peak: enter the population taken in above, another flow, or the infiltration."),
    ({"manholes": [{"manhole": "MH 1", "ground_m": 586}] + BASE["manholes"][1:]}, "String should match pattern"),
    ({"manholes": [{"manhole": "[MH1", "ground_m": 586}] + BASE["manholes"][1:]}, "String should match pattern"),
    ({"reaches": [{**BASE["reaches"][0], "reach_id": "R;1"}] + BASE["reaches"][1:]}, "String should match pattern"),
    ({"manholes": [{"manhole": f"M{k}", "ground_m": 500} for k in range(network.MOST_MANHOLES + 1)]}, "at most 600"),
    ({"reaches": [BASE["reaches"][0]] * (network.MOST_REACHES + 1)}, "at most 500"),
    ({"bores": [{"bore_mm": 100 + 10 * k} for k in range(network.MOST_BORES + 1)]}, "at most 40"),
    ({"reaches": [{**BASE["reaches"][0], "length_m": 0}] + BASE["reaches"][1:]}, "greater than 0"),
    ({"reaches": [{**BASE["reaches"][0], "bore_mm": 50}] + BASE["reaches"][1:]}, "greater than or equal to 100"),
    ({"depth_ratio": 0.95}, "less than or equal to 0.9"),
    ({"cover_m": 0.2}, "greater than or equal to 0.3"),
    ({"present_pct": 0}, "greater than 0"),
    ({"manning_n": 0.05}, "less than or equal to 0.03"),
    ({"mark": ""}, "at least 1 character"),
]


@pytest.mark.parametrize(("changes", "message"), REFUSALS)
def test_inputs_out_of_bounds_are_refused(changes, message):
    with pytest.raises(ValidationError) as exc:
        SewerNetworkInput.model_validate({**BASE, **changes})
    assert message in str(exc.value)


def test_the_sewers_at_a_manhole_crowns_or_inverts_and_a_fall():
    crowns = design_sewer_network(SewerNetworkInput())["data"]["reaches"]
    inverts = design_sewer_network(_given(match="inverts", fall_mm=20))["data"]["reaches"]
    # MH8: reach 7 (200 mm) arrives, reach 8 (250 mm) leaves; matched at the crowns the invert drops by the difference of the bores
    assert crowns[7]["invert_up"] == pytest.approx(crowns[6]["invert_down"] - 0.05)
    assert inverts[7]["invert_up"] == pytest.approx(inverts[6]["invert_down"] - 0.02)
    # a bore entered smaller than the one arriving: the invert leaving is never above the invert arriving, and the check fails
    r = design_sewer_network(SewerNetworkInput.model_validate(
        {**BASE, "reaches": BASE["reaches"][:8] + [{**BASE["reaches"][8], "bore_mm": 200}] + BASE["reaches"][9:]}))
    d = r["data"]["reaches"]
    assert d[8]["bore"] == 200 and d[7]["bore"] == 250 and d[8]["invert_up"] == pytest.approx(d[7]["invert_down"])
    assert not _checks(r)["bore_down"]["ok"] and _checks(r)["bore_down"]["lhs"] == -50 and "reach 9" in _checks(r)["bore_down"]["title"]
    worked = {i["title"]: i for i in _steps(r)}
    assert worked["Sewers at a manhole"]["value"] == "Crowns matched"


def test_a_bore_entered_too_small_is_steepened_and_fails():
    rows = BASE["reaches"][:10] + [{**BASE["reaches"][10], "bore_mm": 100}] + BASE["reaches"][11:]
    r = design_sewer_network(SewerNetworkInput.model_validate({**BASE, "reaches": rows}))
    c = _checks(r)
    assert r["status"] == "not_ok" and not c["velocity"]["ok"] and not c["least_bore"]["ok"] and not c["bore_down"]["ok"]
    assert c["depth_of_flow"]["ok"] and c["depth_of_flow"]["lhs"] == pytest.approx(0.8)  # laid where it carries its peak at 0.8
    assert any("Reach 11: the bore entered does not carry the design peak within the depth of flow" in f for f in _flags(r, "warning"))
    step = {i["title"]: i for i in _steps(r)}["Reach 11: bore and slope"]
    assert step["ref"] == "Input" and step["value"].startswith("100 mm, 1 in 2.3")


def test_checks_that_fail_are_noted():
    short = design_sewer_network(_given(design_year=2048))
    assert short["status"] == "not_ok" and not _checks(short)["design_period"]["ok"] and _checks(short)["design_period"]["lhs"] == 20
    shallow = design_sewer_network(_given(max_depth_m=1.5))
    assert not _checks(shallow)["depth"]["ok"]
    assert "Manholes MH7, MH8 and MH9 are deeper than 1.5 m: consider a pumping station to lift the sewage, or a route on lower ground." \
           in _flags(shallow, "warning")
    long = design_sewer_network(SewerNetworkInput.model_validate(
        {**BASE, "reaches": [{**x, "length_m": 45.0} if k < 2 else x for k, x in enumerate(BASE["reaches"])]}))
    assert not _checks(long)["spacing"]["ok"] and _checks(long)["spacing"]["rhs"] == 30
    assert "Reaches 1 and 2 are longer than the spacing of manholes for the bore: add manholes along them (interpretation 338)." \
           in _flags(long, "warning")


def test_a_small_zone_flushed_throughout():
    rows = [{**x, "population": max(1, x["population"] // 20)} for x in BASE["reaches"]]
    r = design_sewer_network(SewerNetworkInput.model_validate({**BASE, "reaches": rows}))
    assert r["status"] == "ok" and r["checks_total"] == 8 and "self_design" not in _checks(r) and "self_present" not in _checks(r)
    assert r["data"]["flushed"] == [str(k) for k in range(1, 21)]
    assert any(f.startswith("Reaches 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19 and 20 carry too little flow")
               for f in _flags(r, "warning"))


def test_the_present_peak_the_greater_past_a_step_of_the_peak_factor():
    """20,500 persons in the design year take a factor of 2.5; 96 per cent of them, 19,680 in the first year, take 3.0: that
    year's peak is the greater, and the sewers are sized for it."""
    scale = 20_500 / 8850
    rows = [{**x, "population": round(x["population"] * scale)} for x in BASE["reaches"]]
    r = design_sewer_network(SewerNetworkInput.model_validate({**BASE, "reaches": rows, "present_pct": 96.0}))
    d = r["data"]
    assert d["population"] == 20_502 and d["present_peak_lps"] > d["design_peak_lps"]
    flows = _tables(r)["Flows down the network"]["rows"][10]
    assert (flows[4], flows[9]) == (2.5, 3.0)
    assert _checks(r)["velocity"]["title"] == "Greatest velocity, reach 11 at the present peak"
    for k, row in enumerate(_tables(r)["Sewers"]["rows"]):
        assert max(row[6], row[8]) <= 0.8 + 1e-9, k  # within the depth of flow at both peaks


def test_entered_values_are_cited_as_inputs():
    r = design_sewer_network(_given(peak_factor=2.5, manning_n=0.015, infiltration="share", infiltration_pct=10))
    steps = {i["title"]: i for i in _steps(r)}
    assert steps["Peak factor for 8850 persons"]["ref"] == "Input" and steps["Manning's n for design"]["ref"] == "Input"
    assert steps["Infiltration"]["eq"] == "Q_i = i Q_a" and "Pipe material" not in steps
    base = {i["title"]: i for i in _steps(design_sewer_network(SewerNetworkInput()))}
    assert base["Peak factor for 8850 persons"]["ref"] == "CPHEEO Sewerage Manual:2013"
    assert base["Manning's n for design, by the material"]["value"] == 0.013


def test_two_outfalls_and_other_flows():
    manholes = BASE["manholes"] + [{"manhole": "MH22", "ground_m": 584.9}]
    rows = [dict(x) for x in BASE["reaches"]]
    rows[19]["to_mh"] = "MH22"  # branch C drains to an outfall of its own
    rows[4]["flow_lps"] = 4.0  # a hospital at MH5
    r = design_sewer_network(SewerNetworkInput.model_validate({**BASE, "manholes": manholes, "reaches": rows}))
    d = r["data"]
    assert [o["manhole"] for o in d["outfalls"]] == ["MH12", "MH22"] and d["outfall"] == "MH12"
    assert d["outfalls"][1]["population"] == 650 and d["population"] == 8200 and d["main"][-1] == "11"
    steps = {i["title"]: i for i in _steps(r)}
    assert steps["Outfalls, the manholes no sewer leaves"]["value"] == "MH12, MH22"
    assert steps["Other flows taken in at and above the reach"]["value"] == 4.0
    assert _tables(r)["Flows down the network"]["rows"][10][7] == 4.0


def test_text_ids_and_a_long_list_of_items_names_the_first_twenty():
    n = 30
    manholes = [{"manhole": f"S-{k:02d}", "ground_m": 600.0 - 0.3 * k} for k in range(n + 1)]
    rows = _reaches({"reach_id": f"R{k + 1}", "from_mh": f"S-{k:02d}", "to_mh": f"S-{k + 1:02d}", "length_m": 30.0, "population": 5}
                    for k in range(n))
    r = design_sewer_network(SewerNetworkInput.model_validate({**BASE, "manholes": manholes, "reaches": rows}))
    assert r["data"]["main"] == [f"R{k}" for k in range(1, n + 1)] and r["data"]["outfall"] == "S-30"
    note = next(f for f in _flags(r, "warning") if "flushed" in f)
    assert note.startswith("Reaches R1, R2, R3") and "R20 and 10 more carry too little flow" in note
    assert _tables(r)["Levels"]["rows"][0][:3] == ["R1", "S-00", "S-01"]


def test_the_water_demand_offers_its_figures():
    hint = SewerNetworkInput.model_json_schema()["properties"]["water_source"]["import_from"]
    assert hint == network.IMPORT_WATER and hint["element_type"] == "water_demand"
    data = design_water_demand(DemandInput())["data"]
    assert {k: data[k] for k in hint["fields"].values()} == {"per_capita": 135.0, "first_year": 2028, "last_year": 2058,
                                                              "first_share_pct": 64.44}
    # the figures taken give the worked example: its defaults are the demand's
    taken = {field: data[key] for field, key in hint["fields"].items()}
    assert design_sewer_network(_given(**taken))["data"] == design_sewer_network(SewerNetworkInput())["data"]


def _tree(rnd, n, steep=0.25):
    """A random tree of n reaches draining to M0: each manhole to one of the twelve before it, the ground rising away from the
    outfall, and populations of 50 to 400."""
    depth, rows = [0] * (n + 1), []
    for i in range(1, n + 1):
        p = rnd.randint(max(0, i - 12), i - 1)
        depth[i] = depth[p] + 1
        rows.append({"reach_id": f"R{i}", "from_mh": f"M{i}", "to_mh": f"M{p}", "length_m": rnd.choice([20.0, 30.0]),
                     "population": rnd.randint(50, 400), "flow_lps": None, "bore_mm": None})
    manholes = [{"manhole": f"M{i}", "ground_m": round(500 + steep * depth[i] + rnd.uniform(0, 0.6), 2)} for i in range(n + 1)]
    return {"manholes": manholes, "reaches": rows}


def test_a_sweep_of_random_networks_keeps_the_rules():
    rnd = random.Random(61)
    for trial in range(30):
        net = _tree(rnd, rnd.randint(5, 80), steep=rnd.choice([0.0, 0.1, 0.25, 1.0, 3.0]))
        extra = {"match": rnd.choice(["crowns", "inverts"]), "v_max": rnd.choice([2.0, 3.0]), "material": rnd.choice(["rcc", "plastic"])}
        inp = SewerNetworkInput.model_validate({**BASE, **net, **extra})
        r = design_sewer_network(inp)
        by = {x["reach"]: x for x in r["data"]["reaches"]}
        ground = {m["manhole"]: m["ground_m"] for m in net["manholes"]}
        n = 0.013 if extra["material"] == "rcc" else 0.011
        for row, x in zip(net["reaches"], r["data"]["reaches"], strict=True):
            d = x["bore"] / 1000
            assert ground[row["from_mh"]] - x["invert_up"] - d >= inp.cover_m - 1e-9, trial
            assert ground[row["to_mh"]] - x["invert_down"] - d >= inp.cover_m - 1e-9, trial
            for q in (x["design"], x["present"]):
                f = sw.flow(q / 1000, d, x["slope"], n)
                assert f is not None and f.y <= inp.depth_ratio + 1e-9 and f.v <= inp.v_max + 1e-9, trial
            if not x["flushed"]:
                assert sw.flow(x["design"] / 1000, d, x["slope"], n).v >= inp.v_design - 1e-9, trial
                assert sw.flow(x["present"] / 1000, d, x["slope"], n).v >= inp.v_present - 1e-9, trial
            down = next((y for y in net["reaches"] if y["from_mh"] == row["to_mh"]), None)
            if down is not None:
                below = by[down["reach_id"]]
                assert below["bore"] >= x["bore"] and below["invert_up"] <= x["invert_down"] + 1e-9, trial  # never narrower or uphill
        assert r["data"]["population"] == sum(x["population"] for x in net["reaches"])
        assert r["checks_passed"] == r["checks_total"] - (0 if _checks(r)["depth"]["ok"] else 1), trial


def test_a_network_at_the_limits_is_designed_in_the_request():
    net = _tree(random.Random(62), network.MOST_REACHES)  # 500 reaches and their 501 manholes
    start = time.perf_counter()
    r = design_sewer_network(SewerNetworkInput.model_validate({**BASE, **net}))
    took = time.perf_counter() - start
    assert r["status"] in ("ok", "not_ok") and len(_tables(r)["Sewers"]["rows"]) == network.MOST_REACHES
    assert took < 5.0  # about a tenth of a second here: no job queue is needed (D95)


def test_the_report_lists_the_inputs():
    from app.modules.structural.domain.compare import input_rows
    from app.modules.structural.domain.registry import ELEMENTS

    schema = ELEMENTS["sewer_network"].input_schema()
    given = {**BASE, "reaches": [{**BASE["reaches"][0], "reach_id": "R-1", "flow_lps": 4.0}] + BASE["reaches"][1:]}
    rows = {r.key: r.lines for r in input_rows(schema, given)}
    assert rows["manholes"][0] == "1. manhole MH1, ground 586.4 m"
    assert rows["reaches"][:2] == ["1. reach R-1, from MH1, to MH2, length 30 m, population 350, other flow 4 L/s, bore designed",
                                   "2. reach 2, from MH2, to MH3, length 30 m, population 400, other flow none, bore designed"]
    assert rows["material"] == ["Reinforced cement concrete (IS 458) (n 0.013)"] and rows["bores"][0] == "1. bore 150 mm"
