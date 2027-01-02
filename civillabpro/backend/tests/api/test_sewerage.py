"""Sewerage engineering through the element registry (SEW-001, SEW-002, SEW-020, D93, D97, D104): the sewer network is calculated, saved,
revised, reported and filed in the standards library as any design is, with no member fields, schedule or drawing; it takes the supply
per head, the years and the first year's share of the population from a water demand saved in the project through the same endpoints;
the manhole schedule takes a saved network as laid and reports its quantities as lines of its own, which price an estimate's items and
mark them when the design is revised; the sewage pumping station takes a saved network's outfall, its flows, years and levels; another
organisation cannot reach any of them."""

import io

import openpyxl
import pytest

from tests.conftest import register

API = "/api/v1"


def test_the_registry_lists_the_sewer_network_as_a_sewerage_calculation(client, owner):
    elements = {e["type"]: e for e in client.get(f"{API}/structural/elements", headers=owner).json()}
    sn = elements["sewer_network"]
    assert (sn["discipline"], sn["member"], sn["title"]) == ("sewerage", False, "Sewer network")
    assert sn["code_basis"] == ["CPHEEO Sewerage Manual:2013"] and "members" not in sn["defaults"]
    props = sn["input_schema"]["properties"]
    assert props["manholes"]["maxItems"] == 600 and props["reaches"]["maxItems"] == 500 and props["bores"]["maxItems"] == 40
    assert props["reaches"]["items"]["properties"]["bore_mm"]["blank"] == "designed"
    assert props["reaches"]["items"]["properties"]["reach_id"]["row_label"] is True
    assert props["water_source"]["import_from"] == {
        "element_type": "water_demand", "title": "Water demand",
        "fields": {"water_supply_lpcd": "per_capita", "first_year": "first_year", "design_year": "last_year", "present_pct": "first_share_pct"}}
    assert props["infiltration_pct"]["show_if"] == {"infiltration": "share"} and props["first_year"]["year"] is True
    assert len(sn["limitations"]) == 5 and len(sn["defaults"]["reaches"]) == 20


def test_a_sewer_network_takes_its_supply_from_a_saved_demand_and_is_kept_to_its_organisation(client, team, project):
    eng = team["engineer"]
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "water_demand", "name": "Sahyadri Nagar demand", "inputs": {"per_capita_lpcd": 150}})
    assert r.status_code == 201, r.text
    demand = client.get(f"{API}/designs/{r.json()['id']}", headers=eng).json()
    # what the client's "Take from" does with the hint (D97): each field the figure of its name in the demand's data, the text field
    # recording which design and revision
    hint = next(e for e in client.get(f"{API}/structural/elements", headers=eng).json()
                if e["type"] == "sewer_network")["input_schema"]["properties"]["water_source"]["import_from"]
    inputs = {field: demand["result"]["data"][key] for field, key in hint["fields"].items()}
    assert inputs == {"water_supply_lpcd": 150.0, "first_year": 2028, "design_year": 2058, "present_pct": 64.44}
    inputs["water_source"] = f"Water demand {demand['name']} R{demand['revision']}"
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "sewer_network", "name": "Zone 1 sewers", "inputs": inputs})
    assert r.status_code == 201, r.text
    res = r.json()
    assert res["status"] == "ok" and res["max_utilisation"] is None and "members" not in res["inputs"]
    keys = {k["label"]: k["value"] for k in res["result"]["key_results"]}
    assert keys["Design peak flow at the outfall MH12, 2058"] == 36.91  # 3 x 8,850 x 0.8 x 150 / 86,400 + the infiltration
    source = next(i for s in res["result"]["sheet"]["sections"] for i in s["items"] if i["title"] == "The supply per head from")
    assert source["value"] == "Water demand Sahyadri Nagar demand R0"
    tables = [i for s in res["result"]["sheet"]["sections"] for i in s["items"] if i["kind"] == "table"]
    assert [len(t["rows"]) for t in tables] == [20, 20, 3, 20, 21, 12] and [c["id"] for c in res["result"]["charts"]] == ["section"]

    r = client.put(f"{API}/designs/{res['id']}", headers=eng, json={"inputs": {**res["inputs"], "max_depth_m": 1.5}})
    assert r.status_code == 200 and r.json()["status"] == "not_ok" and r.json()["revision"] == 1
    loop = [*res["inputs"]["reaches"], {"from_mh": "MH12", "to_mh": "MH1", "length_m": 30, "population": 10}]
    bad = client.post(f"{API}/structural/sewer_network/calculate", headers=eng, json={"reaches": loop})
    assert bad.status_code == 422 and "form a loop: sewage must flow down to an outfall" in bad.json()["error"]["message"]
    bad = client.post(f"{API}/structural/sewer_network/calculate", headers=eng,
                      json={"reaches": [*res["inputs"]["reaches"], {"from_mh": "MH12", "to_mh": "MH77", "length_m": 30, "population": 10}]})
    assert bad.status_code == 422 and "Reach 21 joins MH77, which is not a manhole entered." in bad.json()["error"]["message"]

    pdf = client.get(f"{API}/designs/{res['id']}/report.pdf", headers=team["viewer"])
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert client.get(f"{API}/designs/{res['id']}/report.docx", headers=team["viewer"]).status_code == 200
    for export, what in (("bbs.xlsx", "bar schedule"), ("drawing.dxf", "drawing")):
        r = client.get(f"{API}/designs/{res['id']}/{export}", headers=team["viewer"])
        assert r.status_code == 409 and r.json()["error"]["message"] == f"A sewer network has no {what}: it is a calculation, not a member."

    client.post(f"{API}/standards/load-built-in", headers=eng)
    ids = {s["key"]: s["id"] for s in client.get(f"{API}/standards", headers=eng).json()}
    c = client.get(f"{API}/standards/{ids['CPHEEO Sewerage Manual:2013']}/clause", headers=team["viewer"], params={"key": ""}).json()
    # the manholes cite its drop connections; the pumping station its design periods and the detention in its wet well; the treatment
    # plant its design period, velocities, loadings and the ranges of the activated sludge processes
    assert [e["element_type"] for e in c["cited_by"]] == ["sewer_network", "sewer_manholes", "sewage_pumping_station",
                                                          "sewage_treatment_plant"]
    assert [d["name"] for d in c["designs"]] == ["Zone 1 sewers"]

    stranger = register(client, "owner@godavari.example", "Godavari Consultants", "Kiran Owner")
    assert client.get(f"{API}/designs/{res['id']}", headers=stranger).status_code == 404
    assert client.get(f"{API}/designs/{res['id']}/report.pdf", headers=stranger).status_code == 404


def test_the_registry_lists_the_manhole_schedule_as_a_calculation_reporting_quantities(client, owner):
    elements = {e["type"]: e for e in client.get(f"{API}/structural/elements", headers=owner).json()}
    ms = elements["sewer_manholes"]
    assert (ms["discipline"], ms["member"], ms["takeoff"], ms["title"]) == ("sewerage", False, True, "Manhole schedule")
    assert ms["code_basis"] == ["IS 4111 (Part 1):1986", "CPHEEO Sewerage Manual:2013"] and len(ms["limitations"]) == 5
    assert elements["sewer_network"]["takeoff"] is False and elements["footing"]["takeoff"] is False  # a member reports its own
    props = ms["input_schema"]["properties"]
    assert props["network_source"]["import_from"] == {
        "element_type": "sewer_network", "title": "Sewer network",
        "fields": {"material": "material", "manholes": "manhole_rows", "reaches": "reach_rows"}}
    assert len(ms["defaults"]["manholes"]) == 21 and len(ms["defaults"]["reaches"]) == 20
    assert ms["defaults"]["walls"][:2] == [{"bore_mm": 150.0, "wall_mm": 25.0}, {"bore_mm": 200.0, "wall_mm": 30.0}]  # illustrative


def test_a_manhole_schedule_takes_a_saved_network_and_prices_an_estimate(client, team, project):
    eng = team["engineer"]
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "sewer_network", "name": "Zone 1 sewers", "inputs": {"material": "vitrified_clay"}})
    assert r.status_code == 201, r.text
    network = client.get(f"{API}/designs/{r.json()['id']}", headers=eng).json()
    # the client's "Take from" (D97): each field the network's figure of its name; the rows as laid fill the tables as they are
    hint = next(e for e in client.get(f"{API}/structural/elements", headers=eng).json()
                if e["type"] == "sewer_manholes")["input_schema"]["properties"]["network_source"]["import_from"]
    inputs = {field: network["result"]["data"][key] for field, key in hint["fields"].items()}
    assert inputs["material"] == "vitrified_clay" and len(inputs["manholes"]) == 21 and len(inputs["reaches"]) == 20
    inputs["network_source"] = f"Sewer network {network['name']} R{network['revision']}"
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "sewer_manholes", "name": "Zone 1 manholes", "inputs": inputs})
    assert r.status_code == 201, r.text
    ms = r.json()
    assert ms["status"] == "ok" and ms["max_utilisation"] is None and "members" not in ms["inputs"]
    lines = {ln["key"]: ln for ln in ms["result"]["quantities"]["lines"]}
    assert lines["pipe_200"]["label"] == "Stoneware pipes of 200 mm bore" and lines["manholes_c900"]["value"] == 19
    source = next(i for s in ms["result"]["sheet"]["sections"] for i in s["items"] if i["title"] == "Source of the manholes and reaches")
    assert source["value"] == "Sewer network Zone 1 sewers R0"
    bad = client.post(f"{API}/structural/sewer_manholes/calculate", headers=eng,
                      json={**inputs, "walls": [{"bore_mm": 200, "wall_mm": 30}]})
    assert bad.status_code == 422 and "Enter the wall of the 250 mm pipes" in bad.json()["error"]["message"]

    # the project's quantities: the schedule's own lines; the network reports none
    q = client.get(f"{API}/projects/{project['id']}/design-quantities", headers=team["viewer"]).json()
    assert [(x["name"], x["title"], x["quantities"]) for x in q] == [("Zone 1 manholes", "Manhole schedule", {})]
    assert [ln["key"] for ln in q[0]["lines"]] == list(lines)

    est = client.post(f"{API}/projects/{project['id']}/estimates", headers=eng, json={"title": "Zone 1 sewers"}).json()

    def item(i, key, unit, rate):
        return {"id": i, "description": lines[key]["label"], "unit": unit, "rate": rate, "quantity_mode": "design",
                "design": {"design_id": ms["id"], "key": key}}

    def save(items):
        return client.put(f"{API}/estimates/{est['id']}", headers=eng, json={"title": "Zone 1 sewers", "doc": {"items": items}})
    doc = [item("p", "pipe_200", "Rmt", 1250.0), item("m", "manholes_c900", "Nos", 18500.0), item("x", "trench_0_1500", "cum", 240.0)]
    r = save(doc)
    assert r.status_code == 200, r.text
    e = r.json()
    got = {i["id"]: i for i in e["result"]["items"]}
    assert got["p"]["quantity"] == lines["pipe_200"]["value"] and got["m"]["quantity"] == 19 and got["m"]["amount"] == 351500.0
    assert got["x"]["quantity"] == pytest.approx(lines["trench_0_1500"]["value"])
    link = e["doc"]["items"][1]["design"]
    assert (link["label"], link["what"], link["unit"], link["revision"]) == ("Manhole schedule Zone 1 manholes",
                                                                             "Manholes, circular 900 mm dia", "no", 0)
    r = save([item("p", "pipe_200", "cum", 1250.0)])  # a length does not convert to a volume
    assert r.status_code == 422 and r.json()["error"]["message"] == (
        "Item Stoneware pipes of 200 mm bore: the design's stoneware pipes of 200 mm bore is in m; the item's unit cum does not convert "
        "from it.")
    r = save([item("n", "manholes_c900", "kg", 1.0)])
    assert r.status_code == 422 and "the design's manholes, circular 900 mm dia is in Nos; the item's unit kg" in r.json()["error"]["message"]
    r = save([{**item("q", "pipe_200", "Rmt", 1.0), "design": {"design_id": ms["id"], "key": "pipe_300"}}])
    assert r.status_code == 422 and "reports no such quantity" in r.json()["error"]["message"]
    assert save(doc).status_code == 200

    wb = openpyxl.load_workbook(io.BytesIO(client.get(f"{API}/estimates/{est['id']}/estimate.xlsx", headers=team["viewer"]).content))
    texts = [c.value for row in wb["Measurements"].iter_rows() for c in row if isinstance(c.value, str)]
    assert "From Manhole schedule Zone 1 manholes, revision 0: manholes, circular 900 mm dia 19 Nos" in texts
    assert any(t.startswith("From Manhole schedule Zone 1 manholes, revision 0: stoneware pipes of 200 mm bore ") for t in texts)
    assert client.get(f"{API}/estimates/{est['id']}/estimate.pdf", headers=team["viewer"]).content.startswith(b"%PDF-")

    # the schedule revised to rectangular chambers, 1200 mm long along the sewers: shorter pipes, and no 900 mm chambers to count
    r = client.put(f"{API}/designs/{ms['id']}", headers=eng, json={"inputs": {**ms["inputs"], "shape": "rectangular"}})
    assert r.status_code == 200 and r.json()["revision"] == 1
    stale = client.get(f"{API}/estimates/{est['id']}", headers=team["viewer"]).json()["result"]
    now = {i["id"]: i for i in stale["items"]}
    assert stale["stale"] == 3 and now["m"]["design_now"] is None and now["p"]["design_now"]["revision"] == 1
    assert now["p"]["design_now"]["value"] == pytest.approx(got["p"]["quantity"] - 14 * 0.3 - 2 * 0.15)
    r = client.post(f"{API}/estimates/{est['id']}/refresh", headers=eng)
    assert r.status_code == 422 and "reports no such quantity" in r.json()["error"]["message"]

    for export in ("report.pdf", "report.docx"):
        assert client.get(f"{API}/designs/{ms['id']}/{export}", headers=team["viewer"]).status_code == 200
    for export, what in (("bbs.xlsx", "bar schedule"), ("drawing.dxf", "drawing")):
        r = client.get(f"{API}/designs/{ms['id']}/{export}", headers=team["viewer"])
        assert r.status_code == 409 and r.json()["error"]["message"] == f"A manhole schedule has no {what}: it is a calculation, not a member."

    client.post(f"{API}/standards/load-built-in", headers=eng)
    ids = {s["key"]: s["id"] for s in client.get(f"{API}/standards", headers=eng).json()}
    c = client.get(f"{API}/standards/{ids['IS 4111 (Part 1):1986']}/clause", headers=team["viewer"], params={"key": ""}).json()
    assert [e["element_type"] for e in c["cited_by"]] == ["sewer_manholes"] and [d["name"] for d in c["designs"]] == ["Zone 1 manholes"]

    stranger = register(client, "owner@narmada.example", "Narmada Consultants", "Asha Owner")
    assert client.get(f"{API}/designs/{ms['id']}", headers=stranger).status_code == 404
    assert client.get(f"{API}/projects/{project['id']}/design-quantities", headers=stranger).status_code == 404
    assert client.get(f"{API}/estimates/{est['id']}", headers=stranger).status_code == 404


def test_the_registry_lists_the_sewage_pumping_station_as_a_sewerage_calculation(client, owner):
    elements = {e["type"]: e for e in client.get(f"{API}/structural/elements", headers=owner).json()}
    ps = elements["sewage_pumping_station"]
    assert (ps["discipline"], ps["member"], ps["takeoff"], ps["title"]) == ("sewerage", False, False, "Sewage pumping station")
    assert ps["code_basis"] == ["CPHEEO Sewerage Manual:2013"] and len(ps["limitations"]) == 5 and "members" not in ps["defaults"]
    props = ps["input_schema"]["properties"]
    assert props["inflow_source"]["import_from"] == {
        "element_type": "sewer_network", "title": "Sewer network",
        "fields": {"first_year": "first_year", "design_year": "design_year", "present_average_lps": "inflow_present_average_lps",
                   "present_peak_lps": "inflow_present_peak_lps", "design_average_lps": "inflow_design_average_lps",
                   "design_peak_lps": "inflow_design_peak_lps", "ground_m": "outfall_ground", "invert_m": "outfall_invert_m"}}
    assert props["pumps_year"]["blank"] == "15 years on" and props["pumps_year"]["year"] is True
    assert props["breadth_m"]["show_if"] == {"shape": "rectangular"} and props["c_value"]["show_if"] == {"formula": "hazen_williams"}
    assert props["curve"]["maxItems"] == 20 and len(ps["defaults"]["curve"]) == 8 and ps["defaults"]["pumps_year"] is None


def test_a_sewage_pumping_station_takes_a_saved_networks_outfall_and_is_kept_to_its_organisation(client, team, project):
    eng = team["engineer"]
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "sewer_network", "name": "Zone 1 sewers", "inputs": {}})
    assert r.status_code == 201, r.text
    network = client.get(f"{API}/designs/{r.json()['id']}", headers=eng).json()
    # the client's "Take from" (D97): each field the network's figure of its name, the text field recording the design and revision
    hint = next(e for e in client.get(f"{API}/structural/elements", headers=eng).json()
                if e["type"] == "sewage_pumping_station")["input_schema"]["properties"]["inflow_source"]["import_from"]
    inputs = {field: network["result"]["data"][key] for field, key in hint["fields"].items()}
    assert inputs == {"first_year": 2028, "design_year": 2058, "present_average_lps": 7.163, "present_peak_lps": 21.421,
                      "design_average_lps": 11.097, "design_peak_lps": 33.222, "ground_m": 584.35, "invert_m": 583.1}
    inputs["inflow_source"] = f"Sewer network {network['name']} R{network['revision']}"
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "sewage_pumping_station", "name": "Zone 1 pumping station", "inputs": inputs})
    assert r.status_code == 201, r.text
    ps = r.json()
    assert ps["status"] == "ok" and ps["max_utilisation"] is None and "members" not in ps["inputs"] and ps["inputs"]["pumps_year"] is None
    keys = {k["label"]: k["value"] for k in ps["result"]["key_results"]}
    assert keys["Design flow of the pumps, 2043"] == 27.32 and keys["Motor"] == 15.0 and keys["Wet well"] == "3 m dia, 2.85 m deep"
    source = next(i for s in ps["result"]["sheet"]["sections"] for i in s["items"] if i["title"] == "Source of the inflow")
    assert source["value"] == "Sewer network Zone 1 sewers R0" and [c["id"] for c in ps["result"]["charts"]] == ["head", "cycle"]

    # two working pumps of half the flow: one alone runs too slow in the main to clean it
    half = [{**p, "flow_lps": p["flow_lps"] / 2} for p in ps["inputs"]["curve"]]
    r = client.put(f"{API}/designs/{ps['id']}", headers=eng,
                   json={"inputs": {**ps["inputs"], "working": 2, "curve": half, "delivery_mm": 100}})
    assert r.status_code == 200 and r.json()["status"] == "not_ok" and r.json()["revision"] == 1
    least = next(i for s in r.json()["result"]["sheet"]["sections"] for i in s["items"] if i.get("id") == "main_least")
    assert least["ok"] is False and least["lhs"] < 0.6
    bad = client.post(f"{API}/structural/sewage_pumping_station/calculate", headers=eng, json={"pumps_year": 2070})
    assert bad.status_code == 422 and "must lie within the first and design years, 2028 to 2058" in bad.json()["error"]["message"]

    pdf = client.get(f"{API}/designs/{ps['id']}/report.pdf", headers=team["viewer"])
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert client.get(f"{API}/designs/{ps['id']}/report.docx", headers=team["viewer"]).status_code == 200
    for export, what in (("bbs.xlsx", "bar schedule"), ("drawing.dxf", "drawing")):
        r = client.get(f"{API}/designs/{ps['id']}/{export}", headers=team["viewer"])
        assert r.status_code == 409 and r.json()["error"]["message"] == (
            f"A sewage pumping station has no {what}: it is a calculation, not a member.")

    client.post(f"{API}/standards/load-built-in", headers=eng)
    ids = {s["key"]: s["id"] for s in client.get(f"{API}/standards", headers=eng).json()}
    c = client.get(f"{API}/standards/{ids['CPHEEO Sewerage Manual:2013']}/clause", headers=team["viewer"], params={"key": ""}).json()
    assert sorted(d["name"] for d in c["designs"]) == ["Zone 1 pumping station", "Zone 1 sewers"]

    stranger = register(client, "owner@krishna.example", "Krishna Consultants", "Ravi Owner")
    assert client.get(f"{API}/designs/{ps['id']}", headers=stranger).status_code == 404
    assert client.get(f"{API}/designs/{ps['id']}/report.pdf", headers=stranger).status_code == 404


def test_the_registry_lists_the_sewage_treatment_plant_as_a_sewerage_calculation(client, owner):
    elements = {e["type"]: e for e in client.get(f"{API}/structural/elements", headers=owner).json()}
    tp = elements["sewage_treatment_plant"]
    assert (tp["discipline"], tp["member"], tp["takeoff"], tp["title"]) == ("sewerage", False, False, "Sewage treatment plant")
    assert tp["code_basis"] == ["CPHEEO Sewerage Manual:2013", "MoEFCC STP Standards:2017"] and len(tp["limitations"]) == 5
    props = tp["input_schema"]["properties"]
    assert props["inflow_source"]["import_from"]["fields"] == {
        "first_year": "first_year", "design_year": "design_year", "present_average_lps": "inflow_present_average_lps",
        "present_peak_lps": "inflow_present_peak_lps", "design_average_lps": "inflow_design_average_lps",
        "design_peak_lps": "inflow_design_peak_lps", "population_first": "first_population", "population_design": "population",
        "site_level_m": "outfall_ground"}
    assert props["plant_year"]["blank"] == "15 years on" and props["primary_tanks"]["show_if"] == {"process": "conventional"}
    assert props["process"]["labels"]["extended"] == "Extended aeration, without primary settling" and tp["defaults"]["process"] == "extended"
    assert props["tss_limit_mgl"]["show_if"] == {"standard": "consent"} and tp["defaults"]["aeration_width_m"] is None


def test_a_sewage_treatment_plant_takes_a_saved_networks_outfall_and_is_kept_to_its_organisation(client, team, project):
    eng = team["engineer"]
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "sewer_network", "name": "Zone 1 sewers", "inputs": {}})
    assert r.status_code == 201, r.text
    network = client.get(f"{API}/designs/{r.json()['id']}", headers=eng).json()
    # the client's "Take from" (D97): each field the network's figure of its name, the text field recording the design and revision
    hint = next(e for e in client.get(f"{API}/structural/elements", headers=eng).json()
                if e["type"] == "sewage_treatment_plant")["input_schema"]["properties"]["inflow_source"]["import_from"]
    inputs = {field: network["result"]["data"][key] for field, key in hint["fields"].items()}
    assert inputs == {"first_year": 2028, "design_year": 2058, "present_average_lps": 7.163, "present_peak_lps": 21.421,
                      "design_average_lps": 11.097, "design_peak_lps": 33.222, "population_first": 5703, "population_design": 8850,
                      "site_level_m": 584.35}
    inputs["inflow_source"] = f"Sewer network {network['name']} R{network['revision']}"
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "sewage_treatment_plant", "name": "Zone 1 treatment plant", "inputs": inputs})
    assert r.status_code == 201, r.text
    tp = r.json()
    assert tp["status"] == "ok" and tp["max_utilisation"] is None and "members" not in tp["inputs"] and tp["inputs"]["plant_year"] is None
    keys = {k["label"]: k["value"] for k in tp["result"]["key_results"]}
    assert keys["Design flow, 2043"] == 0.789 and keys["Aeration tanks"] == "2 of 10.8 x 5.4 x 4 m" and keys["Capacity"] == 0.793
    source = next(i for s in tp["result"]["sheet"]["sections"] for i in s["items"] if i["title"] == "Source of the inflow")
    assert source["value"] == "Sewer network Zone 1 sewers R0" and [c["id"] for c in tp["result"]["charts"]] == ["capacity", "weir"]
    # the notification's register entry finds the plant while its last calculation checks the effluent against it
    client.post(f"{API}/standards/load-built-in", headers=eng)
    ids = {s["key"]: s["id"] for s in client.get(f"{API}/standards", headers=eng).json()}
    c = client.get(f"{API}/standards/{ids['MoEFCC STP Standards:2017']}/clause", headers=team["viewer"], params={"key": ""}).json()
    assert [e["element_type"] for e in c["cited_by"]] == ["sewage_treatment_plant"]
    assert [d["name"] for d in c["designs"]] == ["Zone 1 treatment plant"]

    # the conventional process in a metro city: primary tanks, and the stricter standard
    r = client.put(f"{API}/designs/{tp['id']}", headers=eng, json={"inputs": {**tp["inputs"], "process": "conventional", "mlss_mgl": 2800,
                                                                             "srt_d": 6, "nitrified_mgl": 0, "standard": "metro"}})
    assert r.status_code == 200 and r.json()["status"] == "ok" and r.json()["revision"] == 1
    assert {k["label"]: k["value"] for k in r.json()["result"]["key_results"]}["Primary tanks"] == "2 of 3.6 m dia"
    r = client.put(f"{API}/designs/{tp['id']}", headers=eng, json={"inputs": {**tp["inputs"], "standard": "consent", "bod_limit_mgl": 10}})
    assert r.status_code == 200 and r.json()["status"] == "not_ok"
    bod = next(i for s in r.json()["result"]["sheet"]["sections"] for i in s["items"] if i.get("id") == "effluent_bod")
    assert bod["ok"] is False and bod["rhs"] == 10.0 and bod["ref"] == "Input"  # the board's consent, not the notification
    c = client.get(f"{API}/standards/{ids['MoEFCC STP Standards:2017']}/clause", headers=team["viewer"], params={"key": ""}).json()
    assert c["designs"] == []
    bad = client.post(f"{API}/structural/sewage_treatment_plant/calculate", headers=eng, json={"plant_year": 2070})
    assert bad.status_code == 422 and "must lie within the first and design years, 2028 to 2058" in bad.json()["error"]["message"]
    stopped = client.post(f"{API}/structural/sewage_treatment_plant/calculate", headers=eng, json={"effluent_tss_mgl": 100})
    assert stopped.status_code == 200 and stopped.json()["status"] == "stopped" and "no sludge is left" in stopped.json()["stop_message"]

    pdf = client.get(f"{API}/designs/{tp['id']}/report.pdf", headers=team["viewer"])
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert client.get(f"{API}/designs/{tp['id']}/report.docx", headers=team["viewer"]).status_code == 200
    for export, what in (("bbs.xlsx", "bar schedule"), ("drawing.dxf", "drawing")):
        r = client.get(f"{API}/designs/{tp['id']}/{export}", headers=team["viewer"])
        assert r.status_code == 409 and r.json()["error"]["message"] == (
            f"A sewage treatment plant has no {what}: it is a calculation, not a member.")

    stranger = register(client, "owner@kaveri.example", "Kaveri Consultants", "Meena Owner")
    assert client.get(f"{API}/designs/{tp['id']}", headers=stranger).status_code == 404
    assert client.get(f"{API}/designs/{tp['id']}/report.pdf", headers=stranger).status_code == 404
