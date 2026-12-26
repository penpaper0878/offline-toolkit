"""Water engineering through the element registry (WAT-001, D93): the population forecast is calculated, saved, revised, reported and
filed in the standards library as any design is, with no member fields, schedule or drawing; another organisation cannot reach it."""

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
    assert c["clause"] == "Table 2.1" and [e["element_type"] for e in c["cited_by"]] == ["population_forecast"]
    assert [d["name"] for d in c["designs"]] == ["Sahyadri Nagar"]
    c = client.get(f"{API}/standards/{manual}/clause", headers=team["viewer"], params={"key": "cl 2.2.7.8"}).json()
    assert c["clause"] == "Cl. 2.2.7.8" and c["designs_total"] == 1

    stranger = register(client, "owner@narmada.example", "Narmada Engineers", "Ravi Owner")
    assert client.get(f"{API}/designs/{design['id']}", headers=stranger).status_code == 404
    assert client.get(f"{API}/designs/{design['id']}/report.pdf", headers=stranger).status_code == 404
