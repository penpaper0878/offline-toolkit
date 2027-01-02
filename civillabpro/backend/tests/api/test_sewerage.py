"""Sewerage engineering through the element registry (SEW-001, D93, D97): the sewer network is calculated, saved, revised, reported and
filed in the standards library as any design is, with no member fields, schedule or drawing; it takes the supply per head, the years
and the first year's share of the population from a water demand saved in the project through the same endpoints; another organisation
cannot reach it."""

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
    assert [e["element_type"] for e in c["cited_by"]] == ["sewer_network"] and [d["name"] for d in c["designs"]] == ["Zone 1 sewers"]

    stranger = register(client, "owner@godavari.example", "Godavari Consultants", "Kiran Owner")
    assert client.get(f"{API}/designs/{res['id']}", headers=stranger).status_code == 404
    assert client.get(f"{API}/designs/{res['id']}/report.pdf", headers=stranger).status_code == 404
