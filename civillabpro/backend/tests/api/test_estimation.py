"""Quantity estimation (EST-001 to EST-003): schedules of rates, rate analyses, estimates with design-linked quantities."""

import base64
import copy
import io

import openpyxl
import pytest

from tests.conftest import register

# an excerpt in the shape of a published schedule: a chapter row, a heading with sub-items, a bad row; the rates are illustrative
CSV = """Code,Description,Unit,Rate
,Chapter 5: Concrete work,,
5.1,"Providing and laying in position cement concrete of specified grade excluding the cost of centering and shuttering, all work up to plinth level",,
5.1.1,1:1.5:3 (1 cement : 1.5 coarse sand : 3 graded stone aggregate 20 mm nominal size),cum,"7,105.40"
5.1.2,1:2:4 (1 cement : 2 coarse sand : 4 graded stone aggregate 20 mm nominal size),cum,6544.15
5.3,Centering and shuttering including strutting and removal of form for foundations and footings,sqm,312.80
5.22,"Steel reinforcement for R.C.C. work including straightening, cutting, bending, placing in position and binding all complete",kg,98.35
5.99,Item with no rate,cum,
"""


def _import(client, headers, title="Illustrative schedule 2026", **kw):
    body = {"title": title, "authority": "Illustrative", "state": "Gujarat", "year": 2026, "filename": "dsr.csv", "content": CSV, **kw}
    return client.post("/api/v1/sor-books/import", headers=headers, json=body)


def test_import_and_search_a_schedule(client, team):
    r = _import(client, team["engineer"])
    assert r.status_code == 201, r.text
    out = r.json()
    assert out["imported"] == 4 and out["headings"] == 1 and out["skipped"] == ["row 8: no rate"]  # the file's eighth line
    book = out["book"]
    assert book["item_count"] == 4 and book["source_name"] == "dsr.csv"
    items = client.get(f"/api/v1/sor-books/{book['id']}/items", headers=team["viewer"], params={"q": "1:2:4"}).json()
    assert items["total"] == 1
    it = items["items"][0]
    assert it["item_code"] == "5.1.2" and it["rate"] == 6544.15 and it["unit"] == "cum" and it["chapter"] == "Chapter 5: Concrete work"
    assert it["description"].startswith("Providing and laying in position cement concrete") and it["description"].endswith("20 mm nominal size)")
    assert client.get(f"/api/v1/sor-books/{book['id']}/items", headers=team["viewer"], params={"q": "steel reinforcement"}).json()["items"][0]["rate"] == 98.35
    assert client.get(f"/api/v1/sor-books/{book['id']}/items", headers=team["viewer"], params={"q": "5.1.1"}).json()["items"][0]["rate"] == 7105.40
    assert _import(client, team["engineer"]).status_code == 409  # the same title twice
    assert _import(client, team["viewer"], title="Another").status_code == 403
    bad = _import(client, team["engineer"], title="No header", content="a,b\n1,2\n")
    assert bad.status_code == 422 and "header row" in bad.json()["error"]["message"]
    # another organisation sees nothing of it
    other = register(client, "o@other.example", "Other", "Other Owner")
    assert client.get(f"/api/v1/sor-books/{book['id']}/items", headers=other).status_code == 404
    assert client.get("/api/v1/sor-books", headers=other).json() == []
    assert client.delete(f"/api/v1/sor-books/{book['id']}", headers=other).status_code == 404
    assert client.delete(f"/api/v1/sor-books/{book['id']}", headers=team["engineer"]).status_code == 204


def test_import_an_excel_schedule(client, team):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Schedule of rates (illustrative)"])
    ws.append([])
    ws.append(["Item No.", "Description of item", "Unit", "Rate (Rs.)", "Chapter"])
    ws.append(["2.8", "Earth work in excavation by mechanical means in foundation trenches", "cum", 186.0, "Earth work"])
    ws.append(["2.25", "Filling available excavated earth in trenches, plinth, sides of foundations", "cum", 155.5, "Earth work"])
    buf = io.BytesIO()
    wb.save(buf)
    r = client.post("/api/v1/sor-books/import", headers=team["engineer"], json={
        "title": "Earth work", "filename": "earth.xlsx", "content_base64": base64.b64encode(buf.getvalue()).decode()})
    assert r.status_code == 201, r.text
    assert r.json()["imported"] == 2
    items = client.get(f"/api/v1/sor-books/{r.json()['book']['id']}/items", headers=team["viewer"]).json()["items"]
    assert [(i["item_code"], i["rate"], i["chapter"]) for i in items] == [("2.8", 186.0, "Earth work"), ("2.25", 155.5, "Earth work")]
    assert client.post("/api/v1/sor-books/import", headers=team["engineer"], json={"title": "x", "filename": "a.pdf", "content": "x"}).status_code == 422


ANALYSIS = {"title": "RCC M25 in footings, illustrative", "unit": "cum", "output_qty": 1.0, "water_pct": 1.0, "overheads_profit_pct": 15.0,
            "lines": [{"kind": "material", "description": "Cement", "unit": "t", "quantity": 0.384, "rate": 7100.0},
                      {"kind": "material", "description": "Coarse sand", "unit": "cum", "quantity": 0.445, "rate": 2150.0},
                      {"kind": "labour", "description": "Beldar", "unit": "day", "quantity": 2.0, "rate": 707.0},
                      {"kind": "plant", "description": "Mixer", "unit": "day", "quantity": 0.07, "rate": 1350.0}]}


def test_rate_analyses(client, team):
    r = client.post("/api/v1/rate-analyses", headers=team["engineer"], json=ANALYSIS)
    assert r.status_code == 201, r.text
    a = r.json()
    # 2726.40 + 956.75 + 1414.00 + 94.50 = 5191.65; water 51.92; 15 % of 5243.57 = 786.54; rate 6030.11
    assert a["result"]["material"] == 3683.15 and a["result"]["cost"] == 5191.65 and a["result"]["water"] == 51.92
    assert a["result"]["overheads_profit"] == 786.54 and a["rate"] == 6030.11
    calc = client.post("/api/v1/rate-analyses/calculate", headers=team["viewer"], json={**ANALYSIS, "output_qty": 2.0}).json()
    assert calc["rate"] == 3015.06  # 6030.11 / 2, from the unrounded total 6030.11
    upd = client.put(f"/api/v1/rate-analyses/{a['id']}", headers=team["engineer"], json={**ANALYSIS, "overheads_profit_pct": 10.0}).json()
    assert upd["result"]["overheads_profit"] == 524.36 and upd["rate"] == 5767.93
    assert client.post("/api/v1/rate-analyses", headers=team["viewer"], json=ANALYSIS).status_code == 403
    assert client.post("/api/v1/rate-analyses", headers=team["engineer"], json={**ANALYSIS, "output_qty": 0}).status_code == 422
    assert [x["title"] for x in client.get("/api/v1/rate-analyses", headers=team["viewer"]).json()] == [ANALYSIS["title"]]
    assert client.delete(f"/api/v1/rate-analyses/{a['id']}", headers=team["engineer"]).status_code == 204


def _design(client, headers, project, element_type, name, inputs=None):
    r = client.post(f"/api/v1/projects/{project['id']}/designs", headers=headers, json={"element_type": element_type, "name": name, "inputs": inputs or {}})
    assert r.status_code == 201, r.text
    return r.json()


def test_an_estimate_priced_from_a_schedule_with_quantities_measured_and_from_designs(client, team, project):
    book = _import(client, team["engineer"]).json()["book"]
    conc = client.get(f"/api/v1/sor-books/{book['id']}/items", headers=team["engineer"], params={"q": "5.1.2"}).json()["items"][0]
    steel = client.get(f"/api/v1/sor-books/{book['id']}/items", headers=team["engineer"], params={"q": "5.22"}).json()["items"][0]
    footing = _design(client, team["engineer"], project, "footing", "F1")
    q = client.get(f"/api/v1/projects/{project['id']}/design-quantities", headers=team["viewer"]).json()
    assert [(x["name"], x["title"]) for x in q] == [("F1", "RCC isolated footing")] and set(q[0]["quantities"]) == {"concrete_m3", "formwork_m2", "steel_kg", "pcc_m3"}
    steel_kg = q[0]["quantities"]["steel_kg"]

    est = client.post(f"/api/v1/projects/{project['id']}/estimates", headers=team["engineer"], json={"title": "Footings"}).json()
    assert est["status"] == "draft" and est["result"]["abstract"]["rounded"] == 0
    doc = {"items": [
        {"id": "a", "description": conc["description"], "unit": "cum", "rate": conc["rate"],
         "rate_source": {"kind": "sor", "sor_item_id": conc["id"], "book_title": book["title"], "item_code": conc["item_code"]},
         "quantity_mode": "measured", "measurements": [
             {"description": "Footings F1", "nos": 4, "length": 2.2, "breadth": 2.05, "depth": 0.45},
             {"description": "Pipe sleeve", "nos": 2, "length": 0.5, "breadth": 0.5, "depth": 0.45, "deduct": True}]},
        {"id": "b", "description": steel["description"], "unit": "t", "rate": 98350.0, "quantity_mode": "design",
         "design": {"design_id": footing["id"], "key": "steel_kg"}},
        {"id": "c", "item_no": "NS-1", "description": "Anti-termite treatment (non-scheduled)", "unit": "sqm", "rate": 45.5, "quantity_mode": "direct",
         "quantity": 18.04}],
        "additions": [{"label": "Cost index", "pct": 12.5}, {"label": "Contingencies", "pct": 3.0}]}
    r = client.put(f"/api/v1/estimates/{est['id']}", headers=team["engineer"], json={"title": "Footings", "notes": "Rates illustrative.", "doc": doc})
    assert r.status_code == 200, r.text
    e = r.json()
    items = {i["id"]: i for i in e["result"]["items"]}
    # 4 x 2.2 x 2.05 x 0.45 = 8.118 -> 8.12; less 2 x 0.5 x 0.5 x 0.45 = 0.225 -> 0.23; 7.89 cum at 6544.15 = 51633.34
    assert items["a"]["lines"] == [8.12, -0.23] and items["a"]["quantity"] == 7.89 and items["a"]["amount"] == 51633.34
    t = round(steel_kg / 1000, 3)
    assert items["b"]["quantity"] == pytest.approx(t) and items["b"]["amount"] == pytest.approx(round(t * 98350, 2)) and not items["b"]["stale"]
    assert e["doc"]["items"][1]["design"]["revision"] == 0 and e["doc"]["items"][1]["design"]["label"] == "RCC isolated footing F1"
    assert items["c"]["no"] == "NS-1" and items["c"]["amount"] == 820.82 and items["a"]["no"] == "1"
    ab = e["result"]["abstract"]
    sub = round(51633.34 + items["b"]["amount"] + 820.82, 2)
    assert ab["subtotal"] == pytest.approx(sub)
    assert ab["additions"][0]["amount"] == pytest.approx(round(sub * 0.125, 2)) and ab["additions"][1]["amount"] == pytest.approx(round(sub * 0.03, 2))
    assert ab["rounded"] == round(ab["total"]) and e["total"] == ab["rounded"]

    # a preview works out an unsaved document and keeps nothing
    pv = client.post(f"/api/v1/estimates/{est['id']}/preview", headers=team["viewer"], json={**doc, "additions": []}).json()
    assert pv["abstract"]["subtotal"] == ab["subtotal"] and pv["abstract"]["additions"] == []
    assert client.get(f"/api/v1/estimates/{est['id']}", headers=team["viewer"]).json()["doc"]["additions"] == doc["additions"]

    # the design is revised: the item shows it, until the estimate is refreshed
    url = f"/api/v1/designs/{footing['id']}"
    client.put(url, headers=team["engineer"], json={"inputs": {**footing["inputs"], "p_service_kn": 1200}})
    stale = client.get(f"/api/v1/estimates/{est['id']}", headers=team["viewer"]).json()
    assert stale["result"]["stale"] == 1 and stale["result"]["items"][1]["design_now"]["revision"] == 1
    assert client.post(f"/api/v1/estimates/{est['id']}/issue", headers=team["reviewer"]).status_code == 409  # stale quantities
    fresh = client.post(f"/api/v1/estimates/{est['id']}/refresh", headers=team["engineer"]).json()
    assert fresh["result"]["stale"] == 0 and fresh["doc"]["items"][1]["design"]["revision"] == 1
    assert fresh["result"]["items"][1]["quantity"] > items["b"]["quantity"]
    # an unchanged link keeps what it took, whatever the client sends
    tampered = copy.deepcopy(fresh["doc"])
    tampered["items"][1]["design"]["value"] = 1.0
    kept = client.put(f"/api/v1/estimates/{est['id']}", headers=team["engineer"], json={"title": "Footings", "doc": tampered}).json()
    assert kept["doc"]["items"][1]["design"]["value"] == fresh["doc"]["items"][1]["design"]["value"]

    # issue: by someone other than the one who prepared it
    assert client.post(f"/api/v1/estimates/{est['id']}/issue", headers=team["engineer"]).status_code == 403  # engineers do not issue
    issued = client.post(f"/api/v1/estimates/{est['id']}/issue", headers=team["reviewer"]).json()
    assert issued["status"] == "issued" and issued["issued_by_name"] == "Reviewer User"
    assert client.put(f"/api/v1/estimates/{est['id']}", headers=team["engineer"], json={"title": "x", "doc": doc}).status_code == 409
    assert client.delete(f"/api/v1/estimates/{est['id']}", headers=team["engineer"]).status_code == 409

    # exports
    wb = openpyxl.load_workbook(io.BytesIO(client.get(f"/api/v1/estimates/{est['id']}/estimate.xlsx", headers=team["viewer"]).content))
    abs_ = wb["Abstract"]
    assert abs_["F7"].value == "=ROUND(C7*E7,2)" and abs_["C7"].value == 7.89 and abs_["B7"].value.startswith("Providing and laying")
    assert wb["Measurements"]["B5"].value == "Footings F1"
    pdf = client.get(f"/api/v1/estimates/{est['id']}/estimate.pdf", headers=team["viewer"])
    assert pdf.content.startswith(b"%PDF-") and 'filename="estimate_Footings_R0.pdf"' in pdf.headers["content-disposition"]

    revised = client.post(f"/api/v1/estimates/{est['id']}/revise", headers=team["engineer"]).json()
    assert revised["status"] == "draft" and revised["revision"] == 1
    listed = client.get(f"/api/v1/projects/{project['id']}/estimates", headers=team["viewer"]).json()
    assert [(x["title"], x["item_count"], x["revision"]) for x in listed] == [("Footings", 3, 1)]
    assert client.get("/api/v1/estimates", headers=team["viewer"]).json()[0]["id"] == est["id"]
    log = [x["action"] for x in client.get("/api/v1/users/audit", headers=team["owner"]).json()]
    assert {"estimate.created", "estimate.saved", "estimate.issued", "estimate.revised", "sor_book.imported"} <= set(log)

    # another organisation sees nothing
    other = register(client, "o@other.example", "Other", "Other Owner")
    assert client.get(f"/api/v1/estimates/{est['id']}", headers=other).status_code == 404
    assert client.get(f"/api/v1/projects/{project['id']}/estimates", headers=other).status_code == 404


def test_design_links_are_checked(client, team, project):
    beam = _design(client, team["engineer"], project, "beam", "B1")
    other_project = client.post("/api/v1/projects", headers=team["owner"], json={"code": "P2", "name": "Other", "project_type": "building"}).json()
    elsewhere = _design(client, team["engineer"], other_project, "beam", "B9")
    est = client.post(f"/api/v1/projects/{project['id']}/estimates", headers=team["engineer"], json={"title": "Beams"}).json()

    def save(item):
        return client.put(f"/api/v1/estimates/{est['id']}", headers=team["engineer"], json={"title": "Beams", "doc": {"items": [item]}})
    base = {"id": "x", "description": "Concrete", "unit": "cum", "rate": 6000.0, "quantity_mode": "design"}
    assert "choose the design" in save(base).json()["error"]["message"]
    r = save({**base, "unit": "kg", "design": {"design_id": beam["id"], "key": "concrete_m3"}})  # 'cum' converts from m3, kg does not
    assert r.status_code == 422 and "does not convert" in r.json()["error"]["message"]
    r = save({**base, "design": {"design_id": elsewhere["id"], "key": "concrete_m3"}})
    assert r.status_code == 422 and "not in this project" in r.json()["error"]["message"]
    ok = save({**base, "design": {"design_id": beam["id"], "key": "concrete_m3"}})
    assert ok.status_code == 200 and ok.json()["result"]["items"][0]["quantity"] == pytest.approx(beam["result"]["quantities"]["concrete_m3"], abs=5e-4)
    # deleting the design leaves the item standing, marked
    client.delete(f"/api/v1/designs/{beam['id']}", headers=team["owner"])
    gone = client.get(f"/api/v1/estimates/{est['id']}", headers=team["viewer"]).json()
    assert gone["result"]["stale"] == 1 and gone["result"]["items"][0]["design_now"] is None
    dup = client.put(f"/api/v1/estimates/{est['id']}", headers=team["engineer"], json={"title": "Beams", "doc": {"items": [
        {**base, "quantity_mode": "direct", "quantity": 1}, {**base, "quantity_mode": "direct", "quantity": 2}]}})
    assert dup.status_code == 422 and "share an identifier" in dup.json()["error"]["message"]


def test_earthwork_taken_from_a_footing_design(client, team, project):
    footing = _design(client, team["engineer"], project, "footing", "F2", {"founding_depth_mm": 1500})
    q = client.get(f"/api/v1/projects/{project['id']}/design-quantities", headers=team["viewer"]).json()[0]["quantities"]
    assert (q["pcc_m3"], q["excavation_m3"], q["backfill_m3"]) == (0.441, 9.253, 6.641)
    est = client.post(f"/api/v1/projects/{project['id']}/estimates", headers=team["engineer"], json={"title": "Earthwork"}).json()
    items = [{"id": k, "description": k.capitalize(), "unit": "cum", "rate": rate, "quantity_mode": "design",
              "design": {"design_id": footing["id"], "key": f"{k}_m3"}} for k, rate in (("excavation", 250.0), ("backfill", 120.0), ("pcc", 5200.0))]
    r = client.put(f"/api/v1/estimates/{est['id']}", headers=team["engineer"], json={"title": "Earthwork", "doc": {"items": items}})
    assert r.status_code == 200, r.text
    got = {i["id"]: i for i in r.json()["result"]["items"]}
    # 9.253 x 250 = 2313.25; 6.641 x 120 = 796.92; 0.441 x 5200 = 2293.20
    assert [(got[k]["quantity"], got[k]["amount"]) for k in ("excavation", "backfill", "pcc")] == [(9.253, 2313.25), (6.641, 796.92), (0.441, 2293.2)]
    assert r.json()["doc"]["items"][0]["design"]["label"] == "RCC isolated footing F2"
    # the founding depth taken out: the design no longer reports excavation or backfill, so those links stand stale; the levelling course is current
    client.put(f"/api/v1/designs/{footing['id']}", headers=team["engineer"], json={"inputs": {**footing["inputs"], "founding_depth_mm": None}})
    now = {i["id"]: i for i in client.get(f"/api/v1/estimates/{est['id']}", headers=team["viewer"]).json()["result"]["items"]}
    assert now["excavation"]["stale"] and now["excavation"]["design_now"] is None and now["backfill"]["stale"]
    assert now["pcc"]["stale"] and now["pcc"]["design_now"]["value"] == 0.441  # a new revision, the same figure
    refresh = client.post(f"/api/v1/estimates/{est['id']}/refresh", headers=team["engineer"])
    assert refresh.status_code == 422 and "reports no such quantity" in refresh.json()["error"]["message"]
    # the founding depth back, with a working space of 300 mm and the sides at 1 in 2 (EST-011): the pit and the backfill grow,
    # the levelling course stays
    client.put(f"/api/v1/designs/{footing['id']}", headers=team["engineer"],
               json={"inputs": {**footing["inputs"], "working_space_mm": 300, "side_slope": 0.5}})
    now = {i["id"]: i for i in client.get(f"/api/v1/estimates/{est['id']}", headers=team["viewer"]).json()["result"]["items"]}
    assert now["excavation"]["design_now"]["value"] == 23.21 and now["backfill"]["design_now"]["value"] == 20.598
    fresh = client.post(f"/api/v1/estimates/{est['id']}/refresh", headers=team["engineer"])
    assert fresh.status_code == 200, fresh.text
    got = {i["id"]: i for i in fresh.json()["result"]["items"]}
    # 23.21 x 250 = 5802.50; 20.598 x 120 = 2471.76; 0.441 x 5200 = 2293.20
    assert [(got[k]["quantity"], got[k]["amount"]) for k in ("excavation", "backfill", "pcc")] == [(23.21, 5802.5), (20.598, 2471.76), (0.441, 2293.2)]
    basis = client.get(f"/api/v1/designs/{footing['id']}", headers=team["viewer"]).json()["result"]["quantities"]["basis"]
    assert any("working space of 300 mm all round and its sides sloping 0.5 horizontal to 1 vertical" in b for b in basis)


BASIC_2026 ="""Code,Description,Unit,Rate
B.1,Cement (ordinary Portland 43 grade),MT,7100
B.2,Coarse sand,cum,2150
L.4,Beldar,day,707
P.2,Concrete mixer with hopper,Day,1350
"""
# the next year's: cement dearer, sand the same, beldar now per "each" (a unit that does not agree), the mixer gone
BASIC_2027 = """Code,Description,Unit,Rate
B.1,Cement (ordinary Portland 43 grade),t,"7,450.00"
B.2,Coarse sand,cum,2150
L.4,Beldar,Each,744
"""


def test_rate_analyses_follow_a_new_schedule_of_basic_rates(client, team):
    b26 = _import(client, team["engineer"], title="Basic rates 2026", content=BASIC_2026).json()["book"]
    coded = copy.deepcopy(ANALYSIS)
    for ln, code in zip(coded["lines"], ["B.1", "B.2", "L.4", "P.2"], strict=True):
        ln.update(item_code=code, book_title="Basic rates 2026")
    a = client.post("/api/v1/rate-analyses", headers=team["engineer"], json=coded).json()
    assert a["rate"] == 6030.11 and a["lines"][0]["item_code"] == "B.1"
    plain = client.post("/api/v1/rate-analyses", headers=team["engineer"], json={**ANALYSIS, "title": "Not from a schedule"}).json()
    b27 = _import(client, team["engineer"], title="Basic rates 2027", content=BASIC_2027).json()["book"]

    # what would change: cement 0.384 x 7450 = 2860.80; sand as it was 956.75; beldar 1414.00 and mixer 94.50 left as they are;
    # cost 5326.05, water 53.26 (53.2605), overheads and profit 15 % of 5379.31 = 806.90 (806.8965); rate 6186.21
    url = "/api/v1/rate-analyses/reprice"
    seen = client.post(url, headers=team["engineer"], json={"book_id": b27["id"]})
    assert seen.status_code == 200, seen.text
    seen = seen.json()
    assert (seen["book_title"], seen["applied"], seen["not_linked"]) == ("Basic rates 2027", False, 1)
    (r,) = seen["analyses"]
    assert (r["id"], r["old_rate"], r["new_rate"]) == (a["id"], 6030.11, 6186.21)
    assert [(ln["item_code"], ln["old_rate"], ln["new_rate"], ln["schedule_unit"], ln["status"]) for ln in r["lines"]] == [
        ("B.1", 7100.0, 7450.0, "t", "repriced"), ("B.2", 2150.0, 2150.0, "cum", "same"), ("L.4", 707.0, None, "Each", "unit"),
        ("P.2", 1350.0, None, "", "missing")]
    assert client.get(f"/api/v1/rate-analyses/{a['id']}", headers=team["viewer"]).json()["rate"] == 6030.11  # nothing saved

    done = client.post(url, headers=team["engineer"], json={"book_id": b27["id"], "apply": True}).json()
    assert done["applied"] is True and done["analyses"][0]["new_rate"] == 6186.21
    got = client.get(f"/api/v1/rate-analyses/{a['id']}", headers=team["viewer"]).json()
    assert got["rate"] == 6186.21 and got["result"]["cost"] == 5326.05 and got["result"]["overheads_profit"] == 806.9
    assert [(ln["rate"], ln["book_title"]) for ln in got["lines"]] == [
        (7450.0, "Basic rates 2027"), (2150.0, "Basic rates 2027"), (707.0, "Basic rates 2026"), (1350.0, "Basic rates 2026")]
    assert client.get(f"/api/v1/rate-analyses/{plain['id']}", headers=team["viewer"]).json()["rate"] == 6030.11
    # back to the 2026 schedule, this one analysis only: every line is found again
    back = client.post(url, headers=team["engineer"], json={"book_id": b26["id"], "analysis_ids": [a["id"]], "apply": True}).json()
    assert [ln["status"] for ln in back["analyses"][0]["lines"]] == ["repriced", "same", "same", "same"] and back["analyses"][0]["new_rate"] == 6030.11
    assert client.post(url, headers=team["engineer"], json={"book_id": b26["id"], "analysis_ids": [plain["id"]]}).json()["analyses"] == []
    log = [x for x in client.get("/api/v1/users/audit", headers=team["owner"]).json() if x["action"] == "rate_analysis.repriced"]
    assert len(log) == 2 and "6030.11 to 6186.21" in log[-1]["summary"] + log[0]["summary"]

    assert client.post(url, headers=team["viewer"], json={"book_id": b27["id"]}).status_code == 403
    other = register(client, "o@other.example", "Other", "Other Owner")
    assert client.post(url, headers=other, json={"book_id": b27["id"]}).status_code == 404
    own = _import(client, other, title="Theirs", content=BASIC_2027).json()["book"]
    assert client.post(url, headers=other, json={"book_id": own["id"], "analysis_ids": [a["id"]]}).status_code == 404
    assert client.post(url, headers=other, json={"book_id": own["id"]}).json() == {
        "book_id": own["id"], "book_title": "Theirs", "applied": False, "analyses": [], "not_linked": 0}


def test_items_priced_from_a_rate_analysis_are_offered_its_new_rate(client, team, project):
    """EST-010: an item priced from a rate analysis is offered the analysis's rate once it changes, and the estimate is not issued
    until the item takes it or has its rate entered; an analysis of another unit is reported, one deleted leaves the rate as it is."""
    _import(client, team["engineer"], title="Basic rates 2026", content=BASIC_2026)
    coded = copy.deepcopy(ANALYSIS)
    for ln, code in zip(coded["lines"], ["B.1", "B.2", "L.4", "P.2"], strict=True):
        ln.update(item_code=code, book_title="Basic rates 2026")
    a = client.post("/api/v1/rate-analyses", headers=team["engineer"], json=coded).json()
    c = client.post("/api/v1/rate-analyses", headers=team["engineer"], json={**ANALYSIS, "title": "Unit to change"}).json()
    d = client.post("/api/v1/rate-analyses", headers=team["engineer"], json={**ANALYSIS, "title": "To be deleted"}).json()
    other = register(client, "o@other.example", "Other", "Other Owner")
    x = client.post("/api/v1/rate-analyses", headers=other, json={**ANALYSIS, "title": "Theirs"}).json()
    assert a["rate"] == c["rate"] == d["rate"] == x["rate"] == 6030.11

    def item(key, analysis, qty, rate=6030.11):
        return {"id": key, "description": analysis["title"], "unit": "cum", "rate": rate, "quantity_mode": "direct", "quantity": qty,
                "rate_source": {"kind": "analysis", "analysis_id": analysis["id"]}}

    est = client.post(f"/api/v1/projects/{project['id']}/estimates", headers=team["engineer"], json={"title": "From analyses"}).json()
    url = f"/api/v1/estimates/{est['id']}"
    doc = {"items": [item("a", a, 10), item("c", c, 2), item("d", d, 1), item("x", x, 1, rate=100.0)], "additions": []}
    e = client.put(url, headers=team["engineer"], json={"title": "From analyses", "doc": doc}).json()
    res = {i["id"]: i for i in e["result"]["items"]}
    assert e["result"]["stale_rates"] == 0 and not any(i["rate_stale"] for i in res.values())
    assert res["a"]["analysis_now"] == {"title": a["title"], "unit": "cum", "rate": 6030.11, "same_unit": True, "changed": False}
    assert "analysis_now" not in res["x"]  # another organisation's analysis is not looked at, nor its rate shown

    # the analysis is repriced from the next year's schedule (6030.11 to 6186.21); another is now per sqm; another deleted
    b27 = _import(client, team["engineer"], title="Basic rates 2027", content=BASIC_2027).json()["book"]
    client.post("/api/v1/rate-analyses/reprice", headers=team["engineer"], json={"book_id": b27["id"], "analysis_ids": [a["id"]], "apply": True})
    client.put(f"/api/v1/rate-analyses/{c['id']}", headers=team["engineer"], json={**ANALYSIS, "title": "Unit to change", "unit": "sqm", "output_qty": 2.0})
    assert client.delete(f"/api/v1/rate-analyses/{d['id']}", headers=team["engineer"]).status_code == 204
    client.put(f"/api/v1/rate-analyses/{x['id']}", headers=other, json={**ANALYSIS, "title": "Theirs", "output_qty": 2.0})
    e = client.get(url, headers=team["viewer"]).json()
    res = {i["id"]: i for i in e["result"]["items"]}
    assert e["result"]["stale_rates"] == 1 and e["result"]["stale"] == 0
    assert res["a"]["rate_stale"] and res["a"]["analysis_now"]["rate"] == 6186.21 and res["a"]["analysis_now"]["changed"]
    assert res["a"]["amount"] == 60301.10  # the rate taken, until the new one is
    # per sqm now, at half the rate: reported, not offered
    assert not res["c"]["rate_stale"] and res["c"]["analysis_now"] == {"title": "Unit to change", "unit": "sqm", "rate": 3015.06, "same_unit": False, "changed": False}
    assert not res["d"]["rate_stale"] and "analysis_now" not in res["d"] and res["d"]["amount"] == 6030.11
    assert not res["x"]["rate_stale"] and "analysis_now" not in res["x"]
    issue = client.post(f"{url}/issue", headers=team["reviewer"])
    assert issue.status_code == 409 and "1 item(s) take rates from rate analyses changed since" in issue.json()["error"]["message"]
    wb = openpyxl.load_workbook(io.BytesIO(client.get(f"{url}/estimate.xlsx", headers=team["viewer"]).content))
    assert [wb["Abstract"].cell(r, 7).value for r in range(7, 11)] == ["rate analysis (since changed to 6,186.21)", "rate analysis", "rate analysis", "rate analysis"]
    assert client.get(f"{url}/estimate.pdf", headers=team["viewer"]).content.startswith(b"%PDF-")

    # a preview with the rate taken: 10 x 6186.21 = 61862.10, nothing stale
    taken = copy.deepcopy(e["doc"])
    taken["items"][0]["rate"] = 6186.21
    pv = client.post(f"{url}/preview", headers=team["viewer"], json=taken).json()
    assert pv["stale_rates"] == 0 and pv["items"][0]["amount"] == 61862.10 and pv["items"][0]["analysis_now"]["changed"] is False
    # or the old rate kept, entered: no longer from the analysis
    kept = copy.deepcopy(e["doc"])
    kept["items"][0]["rate_source"] = {"kind": "manual"}
    pv = client.post(f"{url}/preview", headers=team["viewer"], json=kept).json()
    assert pv["stale_rates"] == 0 and "analysis_now" not in pv["items"][0] and pv["items"][0]["amount"] == 60301.10
    # a rate sent that is not the analysis's is not taken for it
    wrong = copy.deepcopy(taken)
    wrong["items"][0]["rate"] = 6186.20
    assert client.post(f"{url}/preview", headers=team["viewer"], json=wrong).json()["stale_rates"] == 1

    e = client.put(url, headers=team["engineer"], json={"title": "From analyses", "doc": taken}).json()
    assert e["result"]["stale_rates"] == 0 and e["total"] == round(61862.10 + 2 * 6030.11 + 6030.11 + 100.0)
    issued = client.post(f"{url}/issue", headers=team["reviewer"])
    assert issued.status_code == 200, issued.text
    # repriced back after issue: the issued estimate keeps its rates and says so; the revision recorded carries no marks
    b26 = [b for b in client.get("/api/v1/sor-books", headers=team["viewer"]).json() if b["title"] == "Basic rates 2026"][0]
    client.post("/api/v1/rate-analyses/reprice", headers=team["engineer"], json={"book_id": b26["id"], "analysis_ids": [a["id"]], "apply": True})
    e = client.get(url, headers=team["viewer"]).json()
    assert e["status"] == "issued" and e["result"]["stale_rates"] == 1 and e["result"]["items"][0]["amount"] == 61862.10
    rec = client.get(f"{url}/history", headers=team["viewer"]).json()
    assert rec["revisions"][0]["total"] == e["total"]
    assert client.get(f"{url}/revisions/0/estimate.pdf", headers=team["viewer"]).content.startswith(b"%PDF-")
    # a revision opened is offered the rate again, and not issued until it is taken
    r1 = client.post(f"{url}/revise", headers=team["engineer"]).json()
    assert r1["revision"] == 1 and r1["result"]["stale_rates"] == 1 and r1["result"]["items"][0]["analysis_now"]["rate"] == 6030.11
    assert client.post(f"{url}/issue", headers=team["reviewer"]).status_code == 409
