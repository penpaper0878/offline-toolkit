"""The circular water tank through the element registry (STR-073, D97, D98): its diameter and levels taken from a circular sump saved
in the project, its compartments the members of one design; saved, revised, reported, scheduled, drawn and kept to its
organisation."""

from tests.conftest import register

API = "/api/v1"


def test_a_tank_takes_its_plan_from_a_saved_sump_and_is_kept_to_its_organisation(client, team, project):
    eng = team["engineer"]
    elements = {e["type"]: e for e in client.get(f"{API}/structural/elements", headers=eng).json()}
    tank = elements["circular_tank"]
    assert (tank["discipline"], tank["member"], tank["title"]) == ("structural", True, "RCC circular water tank")
    assert tank["code_basis"][:3] == ["IS 3370 (Part 1):2009", "IS 3370 (Part 2):2009", "IS 3370 (Part 4):1967"]
    hint = tank["input_schema"]["properties"]["plan_source"]["import_from"]
    assert hint["element_type"] == "service_reservoir" and hint["fields"]["diameter_m"] == "diameter"
    assert hint["fields"]["members"] == "compartments" and "members" in tank["input_schema"]["properties"]
    assert hint["only"] == {"shape": ["circular"], "kind": ["gsr", "sump"]} and "circular tank resting on the ground" in hint["only_why"]

    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "service_reservoir", "name": "Clear water sump",
                          "inputs": {"kind": "sump", "shape": "circular", "inflow": [{"start_h": 0, "end_h": 24}], "breakdown_hours": 4,
                                     "floor_m": 557.2, "depth_m": 3.5, "ground_m": 561.3}})
    assert r.status_code == 201, r.text
    sump = client.get(f"{API}/designs/{r.json()['id']}", headers=eng).json()
    data = sump["result"]["data"]
    # what the client's "Take from" does (D97, D98): the design is of a kind the hint takes, and each field takes the figure of its
    # name in the design's data, the text field recording which design and revision; the sump's two compartments are two tanks
    assert all(data[key] in words for key, words in hint["only"].items())
    inputs = {field: data[key] for field, key in hint["fields"].items()} | {"mark": "CWS", "plan_source": "Service reservoir Clear water sump R0"}
    assert (inputs["members"], inputs["diameter_m"], inputs["floor_level_m"], inputs["top_level_m"], inputs["ground_m"]) == (
        2, 38.8, 557.2, 561.3, 561.3)
    r = client.post(f"{API}/projects/{project['id']}/designs", headers=eng,
                    json={"element_type": "circular_tank", "name": "CWS", "inputs": inputs})
    assert r.status_code == 201, r.text
    res = r.json()
    keys = {k["label"]: k["value"] for k in res["result"]["key_results"]}
    assert res["status"] == "ok" and (res["result"]["checks_passed"], res["result"]["checks_total"]) == (78, 78)
    assert keys["Members"] == 2 and keys["Diameter inside"] == 38.8 and keys["Liquid held"] == 4493.0
    assert keys["Net pressure on the ground"] < 0  # buried to its top: the full sump weighs less than the earth dug out
    one = res["result"]["quantities"]["per_member"]
    assert keys["Steel"] == res["result"]["quantities"]["steel_kg"] and keys["Steel, one member"] == one["steel_kg"]
    assert res["result"]["quantities"]["concrete_m3"] == round(2 * one["concrete_m3"], 3)
    sources = [i["value"] for s in res["result"]["sheet"]["sections"] for i in s["items"] if i["title"] == "The diameter and levels taken from"]
    assert sources == ["Service reservoir Clear water sump R0"]
    assert [c["id"] for c in res["result"]["charts"]] == ["hoop", "vertical"]
    assert [v["id"] for v in res["result"]["drawing"]["views"]] == ["plan", "section_aa", "wall_foot", "ring_beam"]

    # the groundwater near the ground: the floor's weight does not hold the uplift, and the empty sump would float
    r = client.put(f"{API}/designs/{res['id']}", headers=eng, json={"inputs": {**res["inputs"], "groundwater_m": 561.0}})
    assert r.status_code == 200 and r.json()["status"] == "not_ok" and r.json()["revision"] == 1
    failed = [i["id"] for s in r.json()["result"]["sheet"]["sections"] for i in s["items"] if i.get("kind") == "check" and not i["ok"]]
    assert failed == ["floor_uplift", "flotation"]
    bad = client.post(f"{API}/structural/circular_tank/calculate", headers=eng, json={"fsl_m": 611.0})
    assert bad.status_code == 422 and "full supply level must lie above the floor" in bad.json()["error"]["message"]

    viewer = team["viewer"]
    assert client.get(f"{API}/designs/{res['id']}/report.pdf", headers=viewer).content.startswith(b"%PDF")
    assert client.get(f"{API}/designs/{res['id']}/report.docx", headers=viewer).status_code == 200
    assert client.get(f"{API}/designs/{res['id']}/bbs.xlsx", headers=viewer).status_code == 200
    dxf = client.get(f"{API}/designs/{res['id']}/drawing.dxf", headers=viewer)
    assert dxf.status_code == 200 and b"ENTITIES" in dxf.content and b"CIRCLE" in dxf.content
    dq = client.get(f"{API}/projects/{project['id']}/design-quantities", headers=viewer).json()
    row, own = next(d for d in dq if d["name"] == "CWS"), r.json()["result"]["quantities"]
    q = row["quantities"]
    assert row["members"] == 2 and (q["concrete_m3"], q["steel_kg"], q["excavation_m3"]) == (own["concrete_m3"], own["steel_kg"], own["excavation_m3"])
    assert own["length_m"] == 39.6  # the member's length: the diameter outside the wall

    stranger = register(client, "owner@krishna.example", "Krishna Consultants", "Meera Owner")
    assert client.get(f"{API}/designs/{res['id']}", headers=stranger).status_code == 404
    assert client.get(f"{API}/designs/{res['id']}/drawing.dxf", headers=stranger).status_code == 404
