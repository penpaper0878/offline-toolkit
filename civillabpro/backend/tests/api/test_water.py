"""Water engineering through the element registry (WAT-001 to WAT-060, D93, D94, D96, D97, D100, D101): the water calculations are
calculated, saved, revised, reported and filed in the standards library as any design is, with no member fields, schedule or drawing;
a calculation takes its figures from another saved in the project (the demand its populations from a forecast; the main, the reservoir,
the intake and the treatment plant their flows from a demand; the pumps their main and their levels from a main and a sump) through
the same endpoints; a distribution network, and a network simulated through the day, is read from an EPANET file and written as
one; another organisation cannot reach any of them."""

import pathlib
import re

from tests.conftest import register

API = "/api/v1"
CENSUS = [{"year": y, "population": p} for y, p in ((1971, 42350), (1981, 51870), (1991, 63410), (2001, 76920), (2011, 92180))]


def test_the_registry_lists_the_forecast_as_a_water_calculation(client, owner):
    elements = {e["type"]: e for e in client.get(f"{API}/structural/elements", headers=owner).json()}
    pf = elements["population_forecast"]
    assert (pf["discipline"], pf["member"], pf["title"]) == ("water", False, "Population forecast")
    assert pf["code_basis"] == ["CPHEEO Water Supply Manual:1999"]
    assert list(pf["input_schema"]["properties"])[:2] == ["mark", "census"] and "members" not in pf["defaults"]
    assert pf["input_schema"]["properties"]["census"]["items"]["properties"]["year"]["year"] is True
    assert (elements["beam"]["discipline"], elements["beam"]["member"]) == ("structural", True)


def test_calculating_a_forecast(client, owner):
    r = client.post(f"{API}/structural/population_forecast/calculate", headers=owner, json={"census": CENSUS, "adopted": "geometric"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "ok" and body["key_results"][0] == {"label": "Population in 2058", "sym": "P", "value": 229708, "unit": "persons", "dp": 0}
    assert body["bbs"] is None and body["drawing"] is None and body["charts"][0]["id"] == "forecast"
    bad = client.post(f"{API}/structural/population_forecast/calculate", headers=owner, json={"members": 2})
    assert bad.status_code == 422 and bad.json()["error"]["details"][0]["field"] == "members"
    uneven = client.post(f"{API}/structural/population_forecast/calculate", headers=owner,
                         json={"census": [*CENSUS[:4], {"year": 2016, "population": 90000}]})
    assert uneven.status_code == 422 and "equally spaced" in uneven.json()["error"]["message"]


def test_a_saved_forecast_is_revised_reported_and_filed_under_its_clauses(client, team, project):
    eng = team["engineer"]
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "population_forecast", "name": "Sahyadri Nagar", "inputs": {"census": CENSUS}})
    assert r.status_code == 201, r.text
    design = r.json()
    assert design["status"] == "ok" and design["max_utilisation"] is None and "members" not in design["inputs"]
    r = client.put(f"{API}/designs/{design['id']}", headers=eng, json={"inputs": {**design["inputs"], "adopted": "logistic"}})
    assert r.status_code == 200 and r.json()["revision"] == 1 and r.json()["result"]["key_results"][0]["value"] == 187663

    pdf = client.get(f"{API}/designs/{design['id']}/report.pdf", headers=team["viewer"])
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert client.get(f"{API}/designs/{design['id']}/report.docx", headers=team["viewer"]).status_code == 200
    for export, what in (("bbs.xlsx", "bar schedule"), ("drawing.dxf", "drawing")):
        r = client.get(f"{API}/designs/{design['id']}/{export}", headers=team["viewer"])
        assert r.status_code == 409 and r.json()["error"]["message"] == f"A population forecast has no {what}: it is a calculation, not a member."
    assert client.post(f"{API}/designs/{design['id']}/approve", headers=team["reviewer"]).json()["review_status"] == "approved"

    client.post(f"{API}/standards/load-built-in", headers=eng)
    ids = {s["key"]: s["id"] for s in client.get(f"{API}/standards", headers=eng).json()}
    manual = ids["CPHEEO Water Supply Manual:1999"]
    c = client.get(f"{API}/standards/{manual}/clause", headers=team["viewer"], params={"key": "Table 2.1"}).json()
    assert c["clause"] == "Table 2.1" and [e["element_type"] for e in c["cited_by"]] == ["population_forecast", "service_reservoir", "intake_well", "distribution_network",
                                                                                                   "network_simulation", "pump_selection", "treatment_plant"]
    assert [d["name"] for d in c["designs"]] == ["Sahyadri Nagar"]
    c = client.get(f"{API}/standards/{manual}/clause", headers=team["viewer"], params={"key": "cl 2.2.7.8"}).json()
    assert c["clause"] == "Cl. 2.2.7.8" and c["designs_total"] == 1

    stranger = register(client, "owner@narmada.example", "Narmada Engineers", "Ravi Owner")
    assert client.get(f"{API}/designs/{design['id']}", headers=stranger).status_code == 404
    assert client.get(f"{API}/designs/{design['id']}/report.pdf", headers=stranger).status_code == 404


def test_the_demand_is_listed_with_the_forecast_it_takes_its_populations_from(client, owner):
    elements = {e["type"]: e for e in client.get(f"{API}/structural/elements", headers=owner).json()}
    wd = elements["water_demand"]
    assert (wd["discipline"], wd["member"], wd["title"]) == ("water", False, "Water demand") and "members" not in wd["defaults"]
    stages = wd["input_schema"]["properties"]["stages"]
    assert stages["import_from"] == {"element_type": "population_forecast", "title": "Population forecast",
                                     "columns": {"year": "years", "population": "adopted"}, "note": "population_source"}
    rate = wd["input_schema"]["properties"]["institutions"]["items"]["properties"]["rate"]
    assert rate["blank"] == "Table 2.3" and {"type": "null"} in rate["anyOf"]


def test_a_demand_from_a_saved_forecast_is_saved_reported_and_kept_to_its_organisation(client, team, project):
    eng = team["engineer"]
    forecast = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                           json={"element_type": "population_forecast", "name": "Sahyadri Nagar", "inputs": {"census": CENSUS}}).json()
    # What the client does when "Take from a population forecast" is chosen (D94): list the project's forecasts, read the one chosen,
    # and zip its years and figures adopted into the rows; no endpoint of its own.
    listed = client.get(f"{API}/projects/{project['id']}/designs", headers=eng).json()
    assert [d["id"] for d in listed if d["element_type"] == "population_forecast"] == [forecast["id"]]
    data = client.get(f"{API}/designs/{forecast['id']}", headers=eng).json()["result"]["data"]
    stages = [{"year": y, "population": round(p), "floating": 0} for y, p in zip(data["years"], data["adopted"], strict=True)]
    assert [s["year"] for s in stages] == [2028, 2043, 2058]

    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "water_demand", "name": "Sahyadri Nagar demand",
                          "inputs": {"stages": stages, "population_source": "Population forecast Sahyadri Nagar R0"}})
    assert r.status_code == 201, r.text
    demand = r.json()
    assert demand["status"] == "ok" and demand["max_utilisation"] is None and "members" not in demand["inputs"]
    keys = {k["label"]: k for k in demand["result"]["key_results"]}
    assert keys["Peak factor in 2058"]["value"] == 2.5 and keys["Average daily demand in 2058"]["unit"] == "MLD"
    source = next(i for s in demand["result"]["sheet"]["sections"] for i in s["items"] if i["title"] == "Source of the populations")
    assert source["value"] == "Population forecast Sahyadri Nagar R0"

    bad = client.put(f"{API}/designs/{demand['id']}", headers=eng, json={"inputs": {**demand["inputs"], "per_capita_lpcd": 100}})
    assert bad.status_code == 200 and bad.json()["status"] == "not_ok" and bad.json()["revision"] == 1
    assert client.get(f"{API}/designs/{demand['id']}/report.pdf", headers=team["viewer"]).content.startswith(b"%PDF")
    assert client.get(f"{API}/designs/{demand['id']}/report.docx", headers=team["viewer"]).status_code == 200
    r = client.get(f"{API}/designs/{demand['id']}/drawing.dxf", headers=team["viewer"])
    assert r.status_code == 409 and r.json()["error"]["message"] == "A water demand has no drawing: it is a calculation, not a member."

    client.post(f"{API}/standards/load-built-in", headers=eng)
    ids = {s["key"]: s["id"] for s in client.get(f"{API}/standards", headers=eng).json()}
    c = client.get(f"{API}/standards/{ids['CPHEEO Water Supply Manual:1999']}/clause", headers=team["viewer"], params={"key": "Table 2.2"}).json()
    assert c["clause"] == "Table 2.2" and [e["element_type"] for e in c["cited_by"]] == ["water_demand"]
    assert [d["name"] for d in c["designs"]] == ["Sahyadri Nagar demand"]

    stranger = register(client, "owner@tapi.example", "Tapi Consultants", "Meera Owner")
    assert client.get(f"{API}/designs/{forecast['id']}", headers=stranger).status_code == 404
    assert client.get(f"{API}/designs/{demand['id']}", headers=stranger).status_code == 404


def test_a_main_takes_its_demand_from_a_saved_demand_and_is_kept_to_its_organisation(client, team, project):
    eng = team["engineer"]
    elements = {e["type"]: e for e in client.get(f"{API}/structural/elements", headers=eng).json()}
    tm = elements["transmission_main"]
    assert (tm["discipline"], tm["member"]) == ("water", False)
    assert tm["input_schema"]["properties"]["flows"]["import_from"]["element_type"] == "water_demand"

    demand = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                         json={"element_type": "water_demand", "name": "Sahyadri Nagar", "inputs": {}}).json()
    data = client.get(f"{API}/designs/{demand['id']}", headers=eng).json()["result"]["data"]
    flows = [{"year": y, "demand_mld": q} for y, q in zip(data["years"], data["average_mld"], strict=True)]
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "transmission_main", "name": "Rising main",
                          "inputs": {"flows": flows, "flow_source": "Water demand Sahyadri Nagar R0"}})
    assert r.status_code == 201, r.text
    main = r.json()
    keys = {k["label"]: k["value"] for k in main["result"]["key_results"]}
    assert main["status"] == "ok" and keys["Diameter adopted"] == 600 and keys["Design flow, 2058"] == 422.5
    assert [c["id"] for c in main["result"]["charts"]] == ["gradient", "cost"]

    r = client.put(f"{API}/designs/{main['id']}", headers=eng, json={"inputs": {**main["inputs"], "protection": "none"}})
    assert r.status_code == 200 and r.json()["status"] == "not_ok" and r.json()["revision"] == 1
    gravity = client.post(f"{API}/structural/transmission_main/calculate", headers=eng,
                          json={"kind": "gravity", "low_level_m": 600.0, "delivery_level_m": 610.0})
    assert gravity.status_code == 200 and gravity.json()["status"] == "stopped"
    bad = client.post(f"{API}/structural/transmission_main/calculate", headers=eng, json={"diameter_mm": 650})
    assert bad.status_code == 422 and "one of those offered" in bad.json()["error"]["message"]

    assert client.get(f"{API}/designs/{main['id']}/report.pdf", headers=team["viewer"]).content.startswith(b"%PDF")
    assert client.get(f"{API}/designs/{main['id']}/report.docx", headers=team["viewer"]).status_code == 200
    r = client.get(f"{API}/designs/{main['id']}/bbs.xlsx", headers=team["viewer"])
    assert r.status_code == 409 and r.json()["error"]["message"] == "A transmission main has no bar schedule: it is a calculation, not a member."

    stranger = register(client, "owner@krishna.example", "Krishna Consultants", "Asha Owner")
    assert client.get(f"{API}/designs/{main['id']}", headers=stranger).status_code == 404


def test_a_reservoir_takes_its_stages_from_a_saved_demand_and_is_kept_to_its_organisation(client, team, project):
    eng = team["engineer"]
    elements = {e["type"]: e for e in client.get(f"{API}/structural/elements", headers=eng).json()}
    sr = elements["service_reservoir"]
    assert (sr["discipline"], sr["member"]) == ("water", False)
    assert sr["input_schema"]["properties"]["stages"]["import_from"]["columns"] == {"year": "years", "demand_mld": "average_mld",
                                                                                  "fire_kld": "fire_kld"}

    demand = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                         json={"element_type": "water_demand", "name": "Sahyadri Nagar", "inputs": {}}).json()
    data = client.get(f"{API}/designs/{demand['id']}", headers=eng).json()["result"]["data"]
    stages = [{"year": y, "demand_mld": q, "fire_kld": f} for y, q, f in zip(data["years"], data["average_mld"], data["fire_kld"], strict=True)]
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "service_reservoir", "name": "MBR",
                          "inputs": {"stages": stages, "demand_source": "Water demand Sahyadri Nagar R0"}})
    assert r.status_code == 201, r.text
    res = r.json()
    keys = {k["label"]: k["value"] for k in res["result"]["key_results"]}
    assert res["status"] == "ok" and keys["Capacity required"] == 6405 and keys["Full supply level"] == 610.0
    assert [c["id"] for c in res["result"]["charts"]] == ["flows", "mass"]

    r = client.put(f"{API}/designs/{res['id']}", headers=eng, json={"inputs": {**res["inputs"], "length_m": 30.0, "width_m": 20.0}})
    assert r.status_code == 200 and r.json()["status"] == "not_ok" and r.json()["revision"] == 1
    esr = client.post(f"{API}/structural/service_reservoir/calculate", headers=eng,
                      json={"kind": "esr", "floor_m": None, "shape": "circular", "compartments": 1})
    assert esr.status_code == 200 and esr.json()["data"]["staging"] is not None
    bad = client.post(f"{API}/structural/service_reservoir/calculate", headers=eng, json={"design_year": 2070})
    assert bad.status_code == 422 and "must lie within the stages" in bad.json()["error"]["message"]

    assert client.get(f"{API}/designs/{res['id']}/report.pdf", headers=team["viewer"]).content.startswith(b"%PDF")
    assert client.get(f"{API}/designs/{res['id']}/report.docx", headers=team["viewer"]).status_code == 200
    r = client.get(f"{API}/designs/{res['id']}/drawing.dxf", headers=team["viewer"])
    assert r.status_code == 409 and r.json()["error"]["message"] == "A service reservoir has no drawing: it is a calculation, not a member."

    stranger = register(client, "owner@godavari.example", "Godavari Consultants", "Ravi Owner")
    assert client.get(f"{API}/designs/{res['id']}", headers=stranger).status_code == 404


def test_an_intake_takes_its_demand_from_a_saved_demand_and_is_kept_to_its_organisation(client, team, project):
    eng = team["engineer"]
    elements = {e["type"]: e for e in client.get(f"{API}/structural/elements", headers=eng).json()}
    iw = elements["intake_well"]
    assert (iw["discipline"], iw["member"]) == ("water", False)
    assert iw["input_schema"]["properties"]["stages"]["import_from"]["columns"] == {"year": "years", "demand_mld": "average_mld"}

    demand = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                         json={"element_type": "water_demand", "name": "Sahyadri Nagar", "inputs": {}}).json()
    data = client.get(f"{API}/designs/{demand['id']}", headers=eng).json()["result"]["data"]
    stages = [{"year": y, "demand_mld": q} for y, q in zip(data["years"], data["average_mld"], strict=True)]
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "intake_well", "name": "River intake",
                          "inputs": {"stages": stages, "demand_source": "Water demand Sahyadri Nagar R0"}})
    assert r.status_code == 201, r.text
    res = r.json()
    keys = {k["label"]: k["value"] for k in res["result"]["key_results"]}
    assert res["status"] == "ok" and keys["Design flow"] == 443.7 and keys["Inside diameter"] == 7.6
    assert [c["id"] for c in res["result"]["charts"]] == ["velocity"]

    r = client.put(f"{API}/designs/{res['id']}", headers=eng, json={"inputs": {**res["inputs"], "port_width_m": 0.8}})
    assert r.status_code == 200 and r.json()["status"] == "not_ok" and r.json()["revision"] == 1
    bad = client.post(f"{API}/structural/intake_well/calculate", headers=eng, json={"lwl_m": 540.0})
    assert bad.status_code == 422 and "rise from the bed to the lowest water level" in bad.json()["error"]["message"]

    assert client.get(f"{API}/designs/{res['id']}/report.pdf", headers=team["viewer"]).content.startswith(b"%PDF")
    assert client.get(f"{API}/designs/{res['id']}/report.docx", headers=team["viewer"]).status_code == 200
    r = client.get(f"{API}/designs/{res['id']}/bbs.xlsx", headers=team["viewer"])
    assert r.status_code == 409 and r.json()["error"]["message"] == "An intake well has no bar schedule: it is a calculation, not a member."

    stranger = register(client, "owner@krishna.example", "Krishna Consultants", "Meera Owner")
    assert client.get(f"{API}/designs/{res['id']}", headers=stranger).status_code == 404


def test_a_distribution_network_is_designed_reported_and_kept_to_its_organisation(client, team, project):
    eng = team["engineer"]
    elements = {e["type"]: e for e in client.get(f"{API}/structural/elements", headers=eng).json()}
    dn = elements["distribution_network"]
    assert (dn["discipline"], dn["member"], dn["title"]) == ("water", False, "Distribution network")
    props = dn["input_schema"]["properties"]
    assert props["pipes"]["maxItems"] == 4000 and props["junctions"]["maxItems"] == 3000 and props["sources"]["maxItems"] == 20
    assert props["pipes"]["items"]["properties"]["internal_mm"]["blank"] == "nominal"  # the rows' columns reach the property grid
    assert len(dn["defaults"]["pipes"]) == 14 and "import_from" not in props["pipes"]

    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "distribution_network", "name": "Zone 1", "inputs": {}})
    assert r.status_code == 201, r.text
    res = r.json()
    keys = {k["label"]: k["value"] for k in res["result"]["key_results"]}
    assert res["status"] == "ok" and keys["Least residual head, junction 11"] == 12.38 and keys["Peak flow"] == 56.22
    tables = [i for s in res["result"]["sheet"]["sections"] for i in s["items"] if i["kind"] == "table"]
    assert [len(t["rows"]) for t in tables] == [10, 14, 7] and [c["id"] for c in res["result"]["charts"]] == ["gradient"]

    r = client.put(f"{API}/designs/{res['id']}", headers=eng, json={"inputs": {**res["inputs"], "storeys": 3}})
    assert r.status_code == 200 and r.json()["status"] == "not_ok" and r.json()["revision"] == 1
    lost = [p for p in res["inputs"]["pipes"] if p["to_node"] != "11"]
    bad = client.post(f"{API}/structural/distribution_network/calculate", headers=eng, json={"pipes": lost})
    assert bad.status_code == 422 and "Node 11 reaches no reservoir: join it to the network by a pipe." in bad.json()["error"]["message"]
    bad = client.post(f"{API}/structural/distribution_network/calculate", headers=eng,
                      json={"pipes": [*res["inputs"]["pipes"], {"from_node": 3, "to_node": 77, "length_m": 100, "nominal_mm": 150}]})
    assert bad.status_code == 422 and "Pipe 15 joins node 77, which is neither a reservoir nor a junction." in bad.json()["error"]["message"]

    pdf = client.get(f"{API}/designs/{res['id']}/report.pdf", headers=team["viewer"])
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert client.get(f"{API}/designs/{res['id']}/report.docx", headers=team["viewer"]).status_code == 200
    r = client.get(f"{API}/designs/{res['id']}/bbs.xlsx", headers=team["viewer"])
    assert r.status_code == 409 and r.json()["error"]["message"] == "A distribution network has no bar schedule: it is a calculation, not a member."

    stranger = register(client, "owner@tapi.example", "Tapi Consultants", "Asha Owner")
    assert client.get(f"{API}/designs/{res['id']}", headers=stranger).status_code == 404
    assert client.get(f"{API}/designs/{res['id']}/report.pdf", headers=stranger).status_code == 404


US_FILE = (pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "epanet" / "us_patterns.inp").read_text()


def test_a_network_is_read_from_an_epanet_file_and_written_as_one(client, team, project):
    eng, viewer = team["engineer"], team["viewer"]
    elements = {e["type"]: e for e in client.get(f"{API}/structural/elements", headers=viewer).json()}
    assert elements["distribution_network"]["imports"] == [{"format": "epanet", "title": "EPANET network (INP)", "extensions": [".inp"], "suffix": ""}]
    assert elements["distribution_network"]["exports"] == [{"format": "epanet", "title": "EPANET network (INP)", "extensions": [], "suffix": ".inp"}]
    assert elements["beam"]["imports"] == [] and elements["population_forecast"]["exports"] == []
    props = elements["distribution_network"]["input_schema"]["properties"]
    assert props["coordinates"]["report"] is False and props["pipes"]["items"]["properties"]["pipe_id"]["row_label"] is True
    assert props["junctions"]["items"]["properties"]["node"]["pattern"] == "^[!#-:<-Z\\\\-~][!#-:<-~]{0,30}$"

    r = client.post(f"{API}/structural/distribution_network/import/epanet", headers=viewer, json={"name": "hill/us_patterns.inp", "text": US_FILE})
    assert r.status_code == 200, r.text
    got = r.json()
    assert got["summary"][0] == "us_patterns.inp: Hill zone in US units: patterns, a tank, demands by category"
    assert len(got["values"]["junctions"]) == 9 and got["values"]["sources"][1] == {"node": "T1", "level_m": 228.6}
    assert "Left out: pipes P-5 and P-7, closed." in got["notes"]

    bad = client.post(f"{API}/structural/distribution_network/import/epanet", headers=eng,
                      json={"name": "x.inp", "text": "[JUNCTIONS]\n J1 1 1\n[PUMPS]\n PU1 R J1 HEAD c\n[PIPES]\n P1 R J1 10 100 100 0 CV\n"})
    assert bad.status_code == 422
    err = bad.json()["error"]
    assert err["message"].startswith("The file has pump PU1:") and [d["field"] for d in err["details"]] == ["file"] * len(err["details"])
    assert any(d["message"].startswith("The file has check valves in pipe P1") for d in err["details"])
    assert client.post(f"{API}/structural/distribution_network/import/swmm", headers=eng, json={"text": ""}).status_code == 404
    r = client.post(f"{API}/structural/beam/import/epanet", headers=eng, json={"text": US_FILE})
    assert r.status_code == 404 and r.json()["error"]["message"] == "RCC beam reads no 'epanet' file."
    assert client.post(f"{API}/structural/no_such/import/epanet", headers=eng, json={"text": ""}).status_code == 404
    assert client.post(f"{API}/structural/distribution_network/import/epanet", json={"text": US_FILE}).status_code == 401

    # the network imported is saved as any design, and written back as a file EPANET opens
    defaults = elements["distribution_network"]["defaults"]
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "distribution_network", "name": "Hill zone", "inputs": {**defaults, **got["values"]}})
    assert r.status_code == 201, r.text
    design = r.json()
    flags = [f["message"] for f in design["result"]["sheet"]["flags"]]
    assert flags[0].startswith("The network was imported: us_patterns.inp, Hill zone in US units") and design["inputs"]["junctions"][0]["node"] == "J-1"
    r = client.get(f"{API}/designs/{design['id']}/export/epanet", headers=viewer)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    assert r.headers["content-disposition"] == 'attachment; filename="distribution_network_Hill_zone_R0.inp"'
    assert r.text.startswith("[TITLE]\nHill zone, revision R0\n") and "\n[END]\n" in r.text
    again = client.post(f"{API}/structural/distribution_network/import/epanet", headers=viewer, json={"name": "back.inp", "text": r.text}).json()
    assert [j["draw_lps"] for j in again["values"]["junctions"]] == [j["draw_lps"] for j in got["values"]["junctions"]]
    assert [p["pipe_id"] for p in again["values"]["pipes"]] == [p["pipe_id"] for p in got["values"]["pipes"]]
    assert {c["node"] for c in again["values"]["coordinates"]} == {s["node"] for s in got["values"]["sources"]} | {j["node"] for j in got["values"]["junctions"]}

    r = client.put(f"{API}/designs/{design['id']}", headers=eng,
                   json={"inputs": {**design["inputs"], "sources": [{**design["inputs"]["sources"][0], "level_m": 250.0}, design["inputs"]["sources"][1]]}})
    assert r.status_code == 200 and r.json()["revision"] == 1
    now = client.get(f"{API}/designs/{design['id']}/export/epanet", headers=viewer).text
    then = client.get(f"{API}/designs/{design['id']}/revisions/0/export/epanet", headers=viewer)
    assert re.search(r"^ R1 +250$", now, re.M) and re.search(r"^ R1 +243.84$", then.text, re.M)
    assert then.headers["content-disposition"] == 'attachment; filename="distribution_network_Hill_zone_R0.inp"'
    assert client.get(f"{API}/designs/{design['id']}/export/swmm", headers=viewer).status_code == 404
    assert client.get(f"{API}/designs/{design['id']}/revisions/9/export/epanet", headers=viewer).status_code == 404

    beam = client.post(f"{API}/projects/{project['id']}/designs", headers=eng, json={"element_type": "beam", "name": "B1", "inputs": {}}).json()
    r = client.get(f"{API}/designs/{beam['id']}/export/epanet", headers=viewer)
    assert r.status_code == 404 and r.json()["error"]["message"] == "RCC beam writes no 'epanet' file."

    stranger = register(client, "owner@krishna.example", "Krishna Consultants", "Ravi Owner")
    assert client.get(f"{API}/designs/{design['id']}/export/epanet", headers=stranger).status_code == 404
    assert client.get(f"{API}/designs/{design['id']}/revisions/0/export/epanet", headers=stranger).status_code == 404


PUMPED_FILE = (pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "epanet_eps" / "pumped.inp").read_text()


def test_a_network_is_simulated_through_the_day_read_from_an_epanet_file_and_kept_to_its_organisation(client, team, project):
    eng, viewer = team["engineer"], team["viewer"]
    elements = {e["type"]: e for e in client.get(f"{API}/structural/elements", headers=viewer).json()}
    sim = elements["network_simulation"]
    assert (sim["discipline"], sim["member"], sim["title"]) == ("water", False, "Extended period simulation")
    assert sim["imports"] == [{"format": "epanet", "title": "EPANET network (INP)", "extensions": [".inp"], "suffix": ""}]
    assert sim["exports"] == [{"format": "epanet", "title": "EPANET network (INP)", "extensions": [], "suffix": ".inp"}]
    props = sim["input_schema"]["properties"]
    assert props["pumps"]["maxItems"] == 20 and props["controls"]["maxItems"] == 100 and props["tanks"]["maxItems"] == 20
    assert props["controls"]["items"]["properties"]["when"]["enum"] == ["below", "above", "time", "clock"]
    assert len(sim["defaults"]["pipes"]) == 15 and len(sim["defaults"]["patterns"]) == 24

    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "network_simulation", "name": "Zone 1 through the day", "inputs": {}})
    assert r.status_code == 201, r.text
    res = r.json()
    keys = {k["label"]: k["value"] for k in res["result"]["key_results"]}
    assert res["status"] == "ok" and keys["Least residual head, junction 11 at 8:37 h"] == 15.92 and keys["Energy of the pumps"] == 249.2
    tables = [i for s in res["result"]["sheet"]["sections"] for i in s["items"] if i["kind"] == "table"]
    assert [len(t["rows"]) for t in tables] == [11, 15, 1, 2, 28, 3]
    assert [c["id"] for c in res["result"]["charts"]] == ["tanks", "flows", "residual"]

    r = client.put(f"{API}/designs/{res['id']}", headers=eng, json={"inputs": {**res["inputs"], "storeys": 3}})
    assert r.status_code == 200 and r.json()["status"] == "not_ok" and r.json()["revision"] == 1
    bad = client.post(f"{API}/structural/network_simulation/calculate", headers=eng,
                      json={"controls": [{"link": "P9", "action": "open", "when": "time", "value": 3}]})
    assert bad.status_code == 422 and "Control 1 works link P9, which is none of the pipes, pumps and valves." in bad.json()["error"]["message"]

    pdf = client.get(f"{API}/designs/{res['id']}/report.pdf", headers=viewer)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert client.get(f"{API}/designs/{res['id']}/report.docx", headers=viewer).status_code == 200
    r = client.get(f"{API}/designs/{res['id']}/bbs.xlsx", headers=viewer)
    assert r.status_code == 409 and r.json()["error"]["message"] == "An extended period simulation has no bar schedule: it is a calculation, not a member."

    # a network read from EPANET's file, saved as any design, and written back as a file EPANET opens
    r = client.post(f"{API}/structural/network_simulation/import/epanet", headers=viewer, json={"name": "zone/pumped.inp", "text": PUMPED_FILE})
    assert r.status_code == 200, r.text
    got = r.json()
    assert got["summary"][0] == "pumped.inp: Zone 1: elevated service reservoir filled from a sump"
    assert [p["pump_id"] for p in got["values"]["pumps"]] == ["P1", "P2"] and got["values"]["tanks"][0]["node"] == "1"
    bad = client.post(f"{API}/structural/network_simulation/import/epanet", headers=eng,
                      json={"name": "x.inp", "text": PUMPED_FILE.replace("[CONTROLS]", "[RULES]\n RULE 1\n[CONTROLS]")})
    assert bad.status_code == 422 and bad.json()["error"]["message"].startswith("The file has rule-based controls ([RULES])")
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "network_simulation", "name": "Imported zone", "inputs": {**sim["defaults"], **got["values"]}})
    assert r.status_code == 201, r.text
    design = r.json()
    flags = [f["message"] for f in design["result"]["sheet"]["flags"]]
    assert flags[0].startswith("The network was imported: pumped.inp, Zone 1") and design["status"] == "ok"
    r = client.get(f"{API}/designs/{design['id']}/export/epanet", headers=viewer)
    assert r.status_code == 200 and r.headers["content-disposition"] == 'attachment; filename="network_simulation_Imported_zone_R0.inp"'
    assert r.text.startswith("[TITLE]\nImported zone, revision R0\n") and " LINK P1 OPEN IF NODE 1 BELOW 1.5" in r.text
    again = client.post(f"{API}/structural/network_simulation/import/epanet", headers=viewer, json={"name": "back.inp", "text": r.text}).json()
    assert again["values"]["controls"] == got["values"]["controls"] and again["values"]["curves"] == got["values"]["curves"]

    stranger = register(client, "owner@godavari.example", "Godavari Consultants", "Meera Owner")
    assert client.get(f"{API}/designs/{res['id']}", headers=stranger).status_code == 404
    assert client.get(f"{API}/designs/{design['id']}/export/epanet", headers=stranger).status_code == 404
    assert client.get(f"{API}/designs/{res['id']}/report.pdf", headers=stranger).status_code == 404


def test_pumps_take_their_main_and_levels_from_saved_designs_and_are_kept_to_their_organisation(client, team, project):
    eng = team["engineer"]
    elements = {e["type"]: e for e in client.get(f"{API}/structural/elements", headers=eng).json()}
    ps = elements["pump_selection"]
    assert (ps["discipline"], ps["member"], ps["title"]) == ("water", False, "Pump selection")
    props = ps["input_schema"]["properties"]
    main_hint, level_hints = props["main_source"]["import_from"], props["levels_source"]["import_from"]
    assert main_hint["element_type"] == "transmission_main" and main_hint["fields"]["bore_mm"] == "bore_mm" and "note" not in main_hint
    assert [h["element_type"] for h in level_hints] == ["service_reservoir", "intake_well"]
    assert props["stages"]["import_from"]["columns"] == {"year": "years", "demand_mld": "average_mld"}
    assert props["curve"]["items"]["properties"]["npshr_m"]["title"] == "NPSH required"

    def saved(element_type, name, inputs):
        r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng, json={"element_type": element_type, "name": name, "inputs": inputs})
        assert r.status_code == 201, r.text
        return client.get(f"{API}/designs/{r.json()['id']}", headers=eng).json()

    main = saved("transmission_main", "Rising main", {})
    sump = saved("service_reservoir", "Clear water sump", {"kind": "sump", "inflow": [{"start_h": 0, "end_h": 24}], "floor_m": 557.2,
                                                           "depth_m": 3.5})
    # what the client's "Take from" does with the hints (D97): each field the figure of its name in the design's data, the text field
    # recording which design and revision
    inputs = {field: main["result"]["data"][key] for field, key in main_hint["fields"].items()}
    inputs |= {field: sump["result"]["data"][key] for field, key in level_hints[0]["fields"].items()}
    inputs |= {"main_source": f"Transmission main {main['name']} R{main['revision']}", "levels_source": f"Service reservoir {sump['name']} R0"}
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "pump_selection", "name": "Clear water pumps", "inputs": inputs})
    assert r.status_code == 201, r.text
    res = r.json()
    keys = {k["label"]: k["value"] for k in res["result"]["key_results"]}
    assert res["status"] == "ok" and keys["Duty flow"] == 355.0 and keys["Motor"] == 200.0 and keys["Least NPSH margin"] == 4.59
    assert [c["id"] for c in res["result"]["charts"]] == ["head", "efficiency", "npsh"]
    sources = [i["value"] for s in res["result"]["sheet"]["sections"] for i in s["items"] if i["title"] in ("Source of the main", "Source of the levels")]
    assert sources == ["Transmission main Rising main R0", "Service reservoir Clear water sump R0"]

    r = client.put(f"{API}/designs/{res['id']}", headers=eng, json={"inputs": {**res["inputs"], "pump_level_m": 562.0, "suction_k": 2.5}})
    assert r.status_code == 200 and r.json()["status"] == "not_ok" and r.json()["revision"] == 1
    bad = client.post(f"{API}/structural/pump_selection/calculate", headers=eng, json={"high_level_m": 550.0})
    assert bad.status_code == 422 and "cannot be below the lowest" in bad.json()["error"]["message"]

    assert client.get(f"{API}/designs/{res['id']}/report.pdf", headers=team["viewer"]).content.startswith(b"%PDF")
    assert client.get(f"{API}/designs/{res['id']}/report.docx", headers=team["viewer"]).status_code == 200
    r = client.get(f"{API}/designs/{res['id']}/bbs.xlsx", headers=team["viewer"])
    assert r.status_code == 409 and r.json()["error"]["message"] == "A pump selection has no bar schedule: it is a calculation, not a member."

    stranger = register(client, "owner@narmada.example", "Narmada Consultants", "Asha Owner")
    assert client.get(f"{API}/designs/{res['id']}", headers=stranger).status_code == 404


def test_a_treatment_plant_takes_its_demand_from_a_saved_demand_and_is_kept_to_its_organisation(client, team, project):
    eng = team["engineer"]
    elements = {e["type"]: e for e in client.get(f"{API}/structural/elements", headers=eng).json()}
    tp = elements["treatment_plant"]
    assert (tp["discipline"], tp["member"], tp["title"]) == ("water", False, "Water treatment plant")
    props = tp["input_schema"]["properties"]
    assert props["stages"]["import_from"]["columns"] == {"year": "years", "demand_mld": "average_mld"}
    assert props["aerator_area"]["show_if"] == {"aerator": True} and props["filters"]["blank"] == "sized"

    demand = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                         json={"element_type": "water_demand", "name": "Sahyadri Nagar", "inputs": {}}).json()
    data = client.get(f"{API}/designs/{demand['id']}", headers=eng).json()["result"]["data"]
    stages = [{"year": y, "demand_mld": q} for y, q in zip(data["years"], data["average_mld"], strict=True)]
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "treatment_plant", "name": "Treatment plant",
                          "inputs": {"stages": stages, "demand_source": "Water demand Sahyadri Nagar R0"}})
    assert r.status_code == 201, r.text
    res = r.json()
    keys = {k["label"]: k["value"] for k in res["result"]["key_results"]}
    assert res["status"] == "ok" and keys["Design flow"] == 361.7 and keys["Filters"] == "8 of 7.0 x 5.6 m"
    assert [c["id"] for c in res["result"]["charts"]] == ["capacity"]

    r = client.put(f"{API}/designs/{res['id']}", headers=eng, json={"inputs": {**res["inputs"], "clar_diameter_m": 24.0}})
    assert r.status_code == 200 and r.json()["status"] == "not_ok" and r.json()["revision"] == 1
    bad = client.post(f"{API}/structural/treatment_plant/calculate", headers=eng, json={"alum_max_mgl": 10.0})
    assert bad.status_code == 422 and "greatest alum dose must be at least the average" in bad.json()["error"]["message"]
    stop = client.post(f"{API}/structural/treatment_plant/calculate", headers=eng, json={"clar_diameter_m": 11.0})
    assert stop.status_code == 200 and stop.json()["status"] == "stopped"

    assert client.get(f"{API}/designs/{res['id']}/report.pdf", headers=team["viewer"]).content.startswith(b"%PDF")
    assert client.get(f"{API}/designs/{res['id']}/report.docx", headers=team["viewer"]).status_code == 200
    r = client.get(f"{API}/designs/{res['id']}/bbs.xlsx", headers=team["viewer"])
    assert r.status_code == 409 and r.json()["error"]["message"] == "A water treatment plant has no bar schedule: it is a calculation, not a member."

    stranger = register(client, "owner@krishna.example", "Krishna Consultants", "Meera Owner")
    assert client.get(f"{API}/designs/{res['id']}", headers=stranger).status_code == 404
