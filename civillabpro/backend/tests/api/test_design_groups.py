"""Design groups through the API (STR-028): one design saved for several members, revised, compared, exported and estimated."""

import io

import openpyxl
import pytest

FOOTING = {"element_type": "footing", "name": "F1", "inputs": {"members": 4, "member_marks": "A1, A2, B1, B2"}}


@pytest.fixture()
def group(client, team, project):
    r = client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"], json=FOOTING)
    assert r.status_code == 201, r.text
    return r.json()


def test_every_member_offers_the_members_with_its_defaults(client, owner):
    elements = client.get("/api/v1/structural/elements", headers=owner).json()
    for e in elements:
        props = e["input_schema"]["properties"]
        if not e["member"]:  # a calculation (a population forecast) is not grouped (D93)
            assert "members" not in props and "members" not in e["defaults"]
            continue
        assert (e["defaults"]["members"], e["defaults"]["member_marks"]) == (1, None) and list(props)[1:3] == ["members", "member_marks"]
        assert props["members"]["unit"] == "Nos" and props["members"]["maximum"] == 500 and props["member_marks"]["quiet_default"] is True
    assert sum(e["member"] for e in elements) == 19 and [e["type"] for e in elements if not e["member"]] == ["population_forecast", "water_demand", "transmission_main", "service_reservoir", "intake_well", "distribution_network", "network_simulation", "pump_selection", "treatment_plant",
                                                                                            "sewer_network", "sewer_manholes", "sewage_pumping_station",
                                                                                            "sewage_treatment_plant"]


def test_a_group_is_saved_with_its_schedule_and_quantities_for_all_members(client, team, project, group):
    assert group["inputs"]["members"] == 4 and group["inputs"]["member_marks"] == "A1, A2, B1, B2"
    one = client.post("/api/v1/structural/footing/calculate", headers=team["viewer"], json={}).json()
    bbs, q = group["result"]["bbs"], group["result"]["quantities"]
    assert bbs["members"] == 4 and bbs["member_marks"] == ["A1", "A2", "B1", "B2"] and bbs["member_weight_kg"] == one["bbs"]["total_weight_kg"]
    assert [it["total_count"] for it in bbs["items"]] == [4 * it["count"] for it in one["bbs"]["items"]]
    assert q["members"] == 4 and q["concrete_m3"] == pytest.approx(4 * one["quantities"]["concrete_m3"]) and q["per_member"]["concrete_m3"] == one["quantities"]["concrete_m3"]
    assert group["result"]["sheet"]["sections"] == one["sheet"]["sections"] and group["max_utilisation"] == one["max_utilisation"]

    # The estimate takes the group's quantities, and says how many members they are for.
    dq = client.get(f"/api/v1/projects/{project['id']}/design-quantities", headers=team["viewer"]).json()
    assert [(d["name"], d["members"]) for d in dq] == [("F1", 4)] and dq[0]["quantities"]["steel_kg"] == q["steel_kg"]
    est = client.post(f"/api/v1/projects/{project['id']}/estimates", headers=team["engineer"], json={"title": "Footings"}).json()
    item = {"id": "a", "description": "Concrete", "unit": "cum", "rate": 6000.0, "quantity_mode": "design", "design": {"design_id": group["id"], "key": "concrete_m3"}}
    e = client.put(f"/api/v1/estimates/{est['id']}", headers=team["engineer"], json={"title": "Footings", "doc": {"items": [item], "additions": []}}).json()
    assert e["doc"]["items"][0]["design"]["label"] == "RCC isolated footing F1 (4 Nos)"
    assert e["result"]["items"][0]["quantity"] == pytest.approx(round(q["concrete_m3"], 2))


def test_a_change_of_members_is_a_revision_the_comparison_shows(client, team, group):
    url = f"/api/v1/designs/{group['id']}"
    r = client.put(url, headers=team["engineer"], json={"inputs": {**group["inputs"], "members": 6, "member_marks": None}})
    assert r.status_code == 200 and r.json()["revision"] == 1 and r.json()["result"]["bbs"]["members"] == 6
    c = client.get(f"{url}/compare", headers=team["viewer"], params={"a": 0, "b": 1}).json()
    assert [(d["title"], d["a"], d["b"]) for d in c["inputs"]] == [("Number of members", ["4"], ["6"]), ("Marks of the members", ["A1, A2, B1, B2"], ["none"])]
    concrete = next(x for x in c["quantities"] if x["label"] == "Concrete")
    assert concrete["b"] == pytest.approx(concrete["a"] * 6 / 4) and [x["label"] for x in c["results"]][3] == "Members"


def test_the_schedule_workbook_counts_every_bar_of_every_member(client, team, group):
    ws = openpyxl.load_workbook(io.BytesIO(client.get(f"/api/v1/designs/{group['id']}/bbs.xlsx", headers=team["viewer"]).content))["BBS"]
    assert [ws.cell(7, c).value for c in range(5, 8)] == ["Nos. per member", "Members", "Total nos."]
    assert (ws["F8"].value, ws["G8"].value, ws["L8"].value, ws["N8"].value) == (4, "=E8*F8", "=ROUND(G8*K8/1000,3)", "=ROUND(L8*M8,2)")
    info = {ws.cell(r, c).value: ws.cell(r, c + 1).value for r in range(2, 7) for c in (1, 5)}
    assert info["Members"] == "4: A1, A2, B1, B2"


def test_marks_that_do_not_match_the_members_are_refused(client, team, project):
    r = client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"],
                    json={**FOOTING, "inputs": {"members": 3, "member_marks": "A1, A2"}})
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "member_marks"
    assert r.json()["error"]["message"] == "member_marks: 2 marks for 3 members: give one mark for each member, or none."
