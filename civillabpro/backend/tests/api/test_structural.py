import io

import docx
import ezdxf
import openpyxl
import pytest

from tests.conftest import register

BEAM = {"element_type": "beam", "name": "B1", "inputs": {}}


@pytest.fixture()
def design(client, team, project):
    r = client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"], json=BEAM)
    assert r.status_code == 201, r.text
    return r.json()


def test_elements_registry_describes_the_beam(client, owner):
    elements = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=owner).json()}
    assert list(elements) == ["beam", "continuous_beam", "column", "circular_column", "slab", "slab_panels", "footing", "combined_footing", "trapezoidal_footing",
                              "strap_footing", "pile_cap", "combined_pile_cap", "retaining_wall", "staircase", "dog_legged_stair", "open_well_stair",
                              "stair_across", "rectangular_tank", "circular_tank", "population_forecast", "water_demand", "transmission_main", "service_reservoir", "intake_well", "distribution_network", "network_simulation", "pump_selection", "treatment_plant",
                              "sewer_network", "sewer_manholes", "sewage_pumping_station",
                              "sewage_treatment_plant"]
    beam = elements["beam"]
    assert beam["type"] == "beam" and beam["code_basis"][0] == "IS 456:2000" and beam["limitations"]
    assert beam["defaults"]["clear_span_mm"] == 4000
    props = beam["input_schema"]["properties"]
    assert props["clear_span_mm"]["title"] == "Clear span" and props["clear_span_mm"]["unit"] == "mm" and props["clear_span_mm"]["group"] == "Geometry"
    assert props["dead_load_kn_m"]["show_if"] == {"mode": "loads"} and props["fck"]["labels"]["25"] == "M25"


def test_calculate_runs_the_engine_without_saving(client, owner):
    r = client.post("/api/v1/structural/beam/calculate", headers=owner, json={})
    assert r.status_code == 200
    res = r.json()
    assert res["status"] == "ok" and res["data"]["mu"] == pytest.approx(75.78, abs=0.01) and res["reinforcement"]["bottom"]["label"] == "3-T16"
    assert res["sheet"]["sections"][0]["title"].startswith("1.") and res["drawing"]["views"][0]["id"] == "section"
    assert client.get("/api/v1/dashboard/summary", headers=owner).json()["designs"]["total"] == 0


def test_calculate_reports_input_errors_by_field(client, owner):
    r = client.post("/api/v1/structural/beam/calculate", headers=owner, json={"width_mm": 50, "fck": 15})
    assert r.status_code == 422
    fields = {d["field"] for d in r.json()["error"]["details"]}
    assert fields == {"width_mm", "fck"}
    r = client.post("/api/v1/structural/beam/calculate", headers=owner, json={"mode": "forces"})
    assert r.status_code == 422 and "Enter the factored moment and shear" in r.json()["error"]["message"]
    assert client.post("/api/v1/structural/spaceframe/calculate", headers=owner, json={}).status_code == 404
    assert client.post("/api/v1/structural/beam/calculate", json={}).status_code == 401


def test_saved_design_is_stored_with_inputs_and_result(client, team, project, design):
    assert design["status"] == "ok" and design["revision"] == 0 and design["review_status"] == "draft"
    assert design["designed_by_name"] == "Engineer User" and design["inputs"]["depth_mm"] == 450
    got = client.get(f"/api/v1/designs/{design['id']}", headers=team["viewer"]).json()
    assert got["result"]["key_results"] == design["result"]["key_results"]
    listed = client.get(f"/api/v1/projects/{project['id']}/designs", headers=team["viewer"]).json()
    assert [d["name"] for d in listed] == ["B1"] and "result" not in listed[0]
    assert client.get(f"/api/v1/projects/{project['id']}", headers=team["viewer"]).json()["design_count"] == 1
    assert client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["viewer"], json=BEAM).status_code == 403
    assert client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"], json={**BEAM, "inputs": {"depth_mm": 1}}).status_code == 422


def test_revising_a_design_archives_the_previous_state(client, team, design):
    r = client.put(f"/api/v1/designs/{design['id']}", headers=team["engineer"], json={"inputs": {**design["inputs"], "depth_mm": 500}})
    assert r.status_code == 200
    revised = r.json()
    assert revised["revision"] == 1 and revised["inputs"]["depth_mm"] == 500 and revised["result"]["data"]["d"] > design["result"]["data"]["d"]
    revs = client.get(f"/api/v1/designs/{design['id']}/revisions", headers=team["viewer"]).json()
    assert [(v["revision"], v["status"]) for v in revs] == [(0, "ok")]
    r = client.put(f"/api/v1/designs/{design['id']}", headers=team["engineer"], json={"name": "B1a"})
    assert r.json()["name"] == "B1a" and r.json()["revision"] == 1  # renaming is not a revision


def test_the_history_lists_every_revision_and_reissues_any_of_them(client, team, design):
    """UI-011: the current revision first, each with who saved and approved it and when; each one's inputs, result and documents."""
    url = f"/api/v1/designs/{design['id']}"
    assert client.post(f"{url}/approve", headers=team["reviewer"]).status_code == 200
    r1 = client.put(url, headers=team["engineer"], json={"inputs": {**design["inputs"], "depth_mm": 500}}).json()
    client.put(url, headers=team["engineer"], json={"name": "B1a"})  # a rename is not a revision

    h = client.get(f"{url}/history", headers=team["viewer"]).json()
    assert (h["design_id"], h["element_type"], h["name"]) == (design["id"], "beam", "B1a")
    now, was = h["revisions"]
    assert (now["revision"], now["current"], now["review_status"], now["approved_by_name"], now["superseded_at"]) == (1, True, "draft", "", None)
    assert (was["revision"], was["current"], was["review_status"], was["approved_by_name"]) == (0, False, "approved", "Reviewer User")
    assert was["approved_at"] is not None and was["saved_at"] == design["created_at"] and now["saved_at"] == was["superseded_at"]
    assert now["saved_at"] == r1["updated_at"] and was["saved_by_name"] == now["saved_by_name"] == "Engineer User"
    assert (was["status"], was["engine_version"], was["max_utilisation"]) == ("ok", design["engine_version"], design["max_utilisation"])
    assert (was["checks_passed"], was["checks_total"]) == (design["result"]["checks_passed"], design["result"]["checks_total"])
    assert now["max_utilisation"] == r1["max_utilisation"] and now["max_utilisation"] != was["max_utilisation"]

    old = client.get(f"{url}/revisions/0", headers=team["viewer"]).json()
    same = ("sheet", "key_results", "data", "bbs", "drawing")  # the result as stored; the design's own passes through DesignResult
    assert old["inputs"] == design["inputs"] and all(old["result"][k] == design["result"][k] for k in same) and not old["current"]
    cur = client.get(f"{url}/revisions/1", headers=team["viewer"]).json()
    assert cur["current"] and cur["inputs"]["depth_mm"] == 500 and all(cur["result"][k] == r1["result"][k] for k in same)
    r = client.get(f"{url}/revisions/7", headers=team["viewer"])
    assert r.status_code == 404 and "R7" in r.json()["error"]["message"]

    for file, start in (("report.pdf", b"%PDF-"), ("report.docx", b"PK"), ("bbs.xlsx", b"PK"), ("drawing.dxf", b"  0")):
        r = client.get(f"{url}/revisions/0/{file}", headers=team["viewer"])
        assert r.status_code == 200 and r.content.startswith(start) and "_R0" in r.headers["content-disposition"], file
    word = docx.Document(io.BytesIO(client.get(f"{url}/revisions/0/report.docx", headers=team["viewer"]).content))
    assert "R0 superseded by R1 on " in word.sections[0].footer.paragraphs[0].text
    assert word.sections[0].header.tables[0].cell(1, 2).text.split("\n")[1] in ("R0", "R0 (draft)")
    assert client.get(f"{url}/revisions/0/bbs.xlsx", headers=team["viewer"]).content != client.get(f"{url}/bbs.xlsx", headers=team["viewer"]).content
    wb = openpyxl.load_workbook(io.BytesIO(client.get(f"{url}/revisions/0/bbs.xlsx", headers=team["viewer"]).content))
    cells = " ".join(str(c.value) for row in wb.active.iter_rows(max_row=8) for c in row if c.value)
    assert "R0 superseded by R1 on " in cells and "Reviewer User" in cells and " R0 " in f" {cells} "


def test_two_revisions_are_compared_side_by_side(client, team, design):
    """STR-027: the inputs that differ, the results, every check matched by its identifier, the quantities and the steel, each
    revision as worked then; and the same as a PDF."""
    url = f"/api/v1/designs/{design['id']}"
    assert client.post(f"{url}/approve", headers=team["reviewer"]).status_code == 200
    r1 = client.put(url, headers=team["engineer"], json={"inputs": {**design["inputs"], "depth_mm": 500}}).json()

    c = client.get(f"{url}/compare", headers=team["viewer"], params={"a": 0, "b": 1}).json()
    assert (c["design_id"], c["element_type"], c["name"]) == (design["id"], "beam", "B1")
    assert (c["a"]["revision"], c["a"]["current"], c["a"]["approved_by_name"], c["b"]["revision"], c["b"]["current"]) == (0, False, "Reviewer User", 1, True)
    assert "inputs" not in c["a"] and "result" not in c["b"]
    assert [(d["key"], d["group"], d["title"], d["unit"], d["a"], d["b"]) for d in c["inputs"]] == [
        ("depth_mm", "Geometry", "Overall depth D", "mm", ["450"], ["500"])]
    assert c["results"][0] == {"label": "Result", "unit": "", "a": "All checks OK", "b": "All checks OK", "changed": False}
    util = next(r for r in c["results"] if r["label"] == "Highest utilisation")
    assert (util["a"], util["b"]) == (f"{design['max_utilisation']:.2f}", f"{r1['max_utilisation']:.2f}")

    def ids(r):
        return [it["id"] for s in r["result"]["sheet"]["sections"] for it in s["items"] if it["kind"] == "check"]

    gone = [i for i in ids(design) if i not in ids(r1)]  # a deeper beam needs no curtailment checks
    assert gone == ["curtail_shear", "curtail_third"]
    assert [x["id"] for x in c["checks"]] == ids(r1) + gone
    assert [(x["state"], x["b"]) for x in c["checks"][-2:]] == [("removed", None), ("removed", None)]
    n = c["counts"]
    assert n["changed"] + n["same"] == len(ids(r1)) and (n["added"], n["removed"], n["inputs"]) == (0, 2, 1) and n["changed"] > 0
    for x in c["checks"]:
        if x["state"] == "same":
            assert (x["a"]["ok"], x["a"]["shown"]) == (x["b"]["ok"], x["b"]["shown"])

    conc = next(q for q in c["quantities"] if q["label"] == "Concrete")
    qa, qb = design["result"]["quantities"]["concrete_m3"], r1["result"]["quantities"]["concrete_m3"]
    assert (conc["a"], conc["b"], conc["change"], conc["unit"]) == (qa, qb, round(qb - qa, 3), "m3") and conc["change"] > 0
    total = c["steel"][-1]
    assert (total["label"], total["a"], total["b"]) == ("Total", design["result"]["bbs"]["total_weight_kg"], r1["result"]["bbs"]["total_weight_kg"])
    assert sum(q["a"] for q in c["steel"][:-1]) == pytest.approx(total["a"], abs=0.02)

    back = client.get(f"{url}/compare", headers=team["viewer"], params={"a": 1, "b": 0}).json()
    assert back["inputs"][0]["a"] == ["500"] and back["inputs"][0]["b"] == ["450"] and back["steel"][-1]["change"] == -total["change"]

    pdf = client.get(f"{url}/compare.pdf", headers=team["viewer"], params={"a": 0, "b": 1})
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
    assert 'filename="beam_B1_R0_R1_comparison.pdf"' in pdf.headers["content-disposition"]

    same = client.get(f"{url}/compare", headers=team["viewer"], params={"a": 1, "b": 1})
    assert same.status_code == 422 and same.json()["error"]["message"] == "Choose two different revisions to compare."
    missing = client.get(f"{url}/compare.pdf", headers=team["viewer"], params={"a": 0, "b": 7})
    assert missing.status_code == 404 and "R7" in missing.json()["error"]["message"]
    assert client.get(f"{url}/compare", headers=team["viewer"]).status_code == 422  # both revisions are named


def test_approval_needs_a_second_person_and_lapses_on_revision(client, team, design):
    url = f"/api/v1/designs/{design['id']}"
    assert client.post(f"{url}/approve", headers=team["engineer"]).status_code == 403  # no permission
    r = client.post(f"{url}/approve", headers=team["reviewer"])
    assert r.status_code == 200 and r.json()["review_status"] == "approved" and r.json()["approved_by_name"] == "Reviewer User"
    r = client.put(url, headers=team["engineer"], json={"inputs": {**design["inputs"], "live_load_kn_m": 10}})
    assert r.json()["review_status"] == "draft" and r.json()["approved_by_name"] == ""
    assert client.get(f"{url}/revisions", headers=team["viewer"]).json()[0]["review_status"] == "approved"


def test_designer_cannot_approve_own_work_and_failed_designs_cannot_be_approved(client, team, project):
    own = client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["owner"], json=BEAM).json()
    r = client.post(f"/api/v1/designs/{own['id']}/approve", headers=team["owner"])
    assert r.status_code == 409 and "other than its designer" in r.json()["error"]["message"]
    bad = client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"],
                      json={"element_type": "beam", "name": "B9", "inputs": {"fck": 20, "exposure": "severe"}}).json()
    assert bad["status"] == "not_ok"
    r = client.post(f"/api/v1/designs/{bad['id']}/approve", headers=team["reviewer"])
    assert r.status_code == 409 and "every check OK" in r.json()["error"]["message"]


def test_exports_are_real_documents(client, team, design):
    url = f"/api/v1/designs/{design['id']}"
    pdf = client.get(f"{url}/report.pdf", headers=team["viewer"])
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf" and pdf.content.startswith(b"%PDF-")
    assert 'filename="beam_B1_R0_report.pdf"' in pdf.headers["content-disposition"] and len(pdf.content) > 20_000

    word = client.get(f"{url}/report.docx", headers=team["viewer"])
    assert word.status_code == 200 and word.headers["content-type"] == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    assert 'filename="beam_B1_R0_report.docx"' in word.headers["content-disposition"]
    doc = docx.Document(io.BytesIO(word.content))
    block = doc.sections[0].header.tables[0]
    assert block.cell(1, 0).text == "CALCULATION\nRCC beam B1" and block.cell(2, 0).text.startswith("DESIGNED\n")
    assert doc.paragraphs[0].text == "RCC beam B1" and "Summary" in [p.text for p in doc.paragraphs] and len(doc.inline_shapes) == 2

    xlsx = client.get(f"{url}/bbs.xlsx", headers=team["viewer"])
    wb = openpyxl.load_workbook(io.BytesIO(xlsx.content))
    ws = wb["BBS"]
    assert ws["A1"].value == "Bar bending schedule" and ws["B8"].value.startswith("Bottom bars (tension), 2-T16 continuing") and ws["B9"].value.startswith("Bottom bars (tension, curtailed), 1-T16")
    assert ws["I8"].value == 4630 and ws["J8"].value == "=ROUND(E8*I8/1000,3)" and wb["Summary"]["A2"].value == 8

    dxf = client.get(f"{url}/drawing.dxf", headers=team["viewer"])
    doc = ezdxf.read(io.StringIO(dxf.content.decode()))
    kinds = {e.dxftype() for e in doc.modelspace()}
    assert {"LINE", "LWPOLYLINE", "CIRCLE", "TEXT", "DIMENSION"} <= kinds and not doc.audit().errors
    assert {"CLP-CONCRETE", "CLP-REBAR", "CLP-STIRRUP"} <= {layer.dxf.name for layer in doc.layers}
    assert client.get(f"{url}/report.pdf").status_code == 401


def test_calculated_deflection_and_crack_width_reach_the_report(client, team, project, owner):
    props = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=owner).json()}["beam"]["input_schema"]["properties"]
    assert props["serviceability"]["show_if"] == {"mode": "loads"} and props["serviceability"]["group"] == "Serviceability"
    assert props["sustained_live_share"]["show_if"] == {"mode": "loads", "serviceability": "calculated"}
    assert props["shrinkage_microstrain"]["unit"] == "x 10^-6" and props["age_at_loading_days"]["labels"]["365"] == "1 year"
    r = client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"],
                    json={**BEAM, "name": "B2", "inputs": {"serviceability": "calculated", "cracks_harmful": True}})
    assert r.status_code == 201, r.text
    d = r.json()
    assert [s["title"] for s in d["result"]["sheet"]["sections"]][5:7] == ["6. Deflection by calculation (Annex C)", "7. Crack width (Annex F)"]
    assert {k["label"] for k in d["result"]["key_results"]} >= {"Final deflection", "Crack width"}
    word = docx.Document(io.BytesIO(client.get(f"/api/v1/designs/{d['id']}/report.docx", headers=team["viewer"]).content))
    text = "\n".join([p.text for p in word.paragraphs] + [c.text for t in word.tables for row in t.rows for c in row.cells])
    assert "Crack width (Annex F)" in text and "Deflection by calculation (Annex C)" in text and "Cl. 35.3.2" in text
    assert "Ultimate shrinkage strain" in text and "Calculated: deflection (Annex C) and crack width (Annex F)" in text
    pdf = client.get(f"/api/v1/designs/{d['id']}/report.pdf", headers=team["viewer"])
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")


def test_stopped_design_has_a_report_but_no_schedule_or_drawing(client, team, project):
    d = client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"],
                    json={"element_type": "beam", "name": "DB", "inputs": {"clear_span_mm": 1500, "depth_mm": 1000, "width_mm": 300}}).json()
    assert d["status"] == "stopped" and "deep beam" in d["result"]["stop_message"]
    assert client.get(f"/api/v1/designs/{d['id']}/report.pdf", headers=team["engineer"]).content.startswith(b"%PDF-")
    assert client.get(f"/api/v1/designs/{d['id']}/bbs.xlsx", headers=team["engineer"]).status_code == 409
    assert client.get(f"/api/v1/designs/{d['id']}/drawing.dxf", headers=team["engineer"]).status_code == 409


def test_delete_design_and_cascade_from_project(client, team, project, design):
    assert client.delete(f"/api/v1/designs/{design['id']}", headers=team["viewer"]).status_code == 403
    assert client.delete(f"/api/v1/designs/{design['id']}", headers=team["engineer"]).status_code == 204
    assert client.get(f"/api/v1/designs/{design['id']}", headers=team["engineer"]).status_code == 404
    d2 = client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"], json=BEAM).json()
    client.put(f"/api/v1/designs/{d2['id']}", headers=team["engineer"], json={"inputs": {**d2["inputs"], "depth_mm": 500}})
    assert client.delete(f"/api/v1/projects/{project['id']}", headers=team["owner"]).status_code == 204
    assert client.get(f"/api/v1/designs/{d2['id']}", headers=team["engineer"]).status_code == 404


def test_dashboard_and_search_reflect_saved_work(client, team, project, design):
    client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"],
                json={"element_type": "beam", "name": "Lintel L2", "inputs": {"fck": 20, "exposure": "severe"}})
    s = client.get("/api/v1/dashboard/summary", headers=team["viewer"]).json()
    assert s["projects"] == {"total": 1, "by_status": {"active": 1}}
    assert s["designs"]["total"] == 2 and s["designs"]["by_status"] == {"ok": 1, "not_ok": 1} and s["designs"]["awaiting_approval"] == 1
    assert s["designs"]["by_type"] == {"beam": 2} and len(s["recent_designs"]) == 2 and s["recent_designs"][0]["project_code"] == "SC-2026-014"
    assert len(s["design_activity"]) == 14 and s["design_activity"][-1]["count"] == 2 and s["activity"][0]["action"] == "design.created"
    hits = client.get("/api/v1/search", headers=team["viewer"], params={"q": "lintel"}).json()
    assert [(h["kind"], h["title"]) for h in hits] == [("design", "RCC beam Lintel L2")]
    hits = client.get("/api/v1/search", headers=team["viewer"], params={"q": "ward"}).json()
    assert hits[0]["kind"] == "project" and hits[0]["title"].startswith("SC-2026-014")
    other = register(client, email="o@other.example", org="Other", name="Other Owner")
    assert client.get("/api/v1/search", headers=other, params={"q": "lintel"}).json() == []


COLUMN = {"element_type": "column", "name": "C1", "inputs": {}}


def test_column_goes_through_the_same_life_cycle(client, team, project):
    elements = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}
    col = elements["column"]
    assert col["title"] == "RCC column" and col["defaults"]["pu_kn"] == 1200
    props = col["input_schema"]["properties"]
    assert props["end_x"]["labels"]["c"].startswith("1.00 l") and props["k_x"]["show_if"] == {"end_x": "custom"}

    calc = client.post("/api/v1/structural/column/calculate", headers=team["viewer"], json={}).json()
    assert calc["status"] == "ok" and calc["reinforcement"]["main"]["label"] == "12-T12"
    assert [c["id"] for c in calc["charts"]] == ["interaction_x", "interaction_y"]

    r = client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"], json=COLUMN)
    assert r.status_code == 201
    d = r.json()
    assert d["element_type"] == "column" and d["result"]["charts"][0]["series"][0]["kind"] == "line"
    url = f"/api/v1/designs/{d['id']}"
    r = client.put(url, headers=team["engineer"], json={"inputs": {**d["inputs"], "pu_kn": 1400}})
    assert r.json()["revision"] == 1 and r.json()["result"]["data"]["case1_mx"] == 90
    assert client.post(f"{url}/approve", headers=team["reviewer"]).json()["review_status"] == "approved"

    pdf = client.get(f"{url}/report.pdf", headers=team["viewer"])
    assert pdf.content.startswith(b"%PDF-") and 'filename="column_C1_R1_report.pdf"' in pdf.headers["content-disposition"]
    wb = openpyxl.load_workbook(io.BytesIO(client.get(f"{url}/bbs.xlsx", headers=team["viewer"]).content))
    assert wb["BBS"]["B8"].value.startswith("Main bars")
    doc = ezdxf.read(io.StringIO(client.get(f"{url}/drawing.dxf", headers=team["viewer"]).content.decode()))
    assert "CLP-CENTER" in {layer.dxf.name for layer in doc.layers} and not doc.audit().errors

    s = client.get("/api/v1/dashboard/summary", headers=team["viewer"]).json()
    assert s["designs"]["by_type"] == {"column": 1}


def test_column_input_errors_come_back_by_field(client, owner):
    r = client.post("/api/v1/structural/column/calculate", headers=owner, json={"width_mm": 200, "depth_mm": 900})
    assert r.status_code == 422 and "wall" in r.json()["error"]["message"]
    r = client.post("/api/v1/structural/column/calculate", headers=owner, json={"pu_kn": 0, "fck": 15})
    assert {d["field"] for d in r.json()["error"]["details"]} == {"pu_kn", "fck"}


def _life_cycle(client, team, project, element_type, name, change):
    """Calculate, save, revise, approve and export one element through the shared endpoints."""
    r = client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"], json={"element_type": element_type, "name": name, "inputs": {}})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["element_type"] == element_type and d["status"] == "ok"
    url = f"/api/v1/designs/{d['id']}"
    revised = client.put(url, headers=team["engineer"], json={"inputs": {**d["inputs"], **change}}).json()
    assert revised["revision"] == 1
    assert client.post(f"{url}/approve", headers=team["reviewer"]).json()["review_status"] == "approved"
    pdf = client.get(f"{url}/report.pdf", headers=team["viewer"])
    assert pdf.content.startswith(b"%PDF-") and f'filename="{element_type}_{name}_R1_report.pdf"' in pdf.headers["content-disposition"]
    wb = openpyxl.load_workbook(io.BytesIO(client.get(f"{url}/bbs.xlsx", headers=team["viewer"]).content))
    doc = ezdxf.read(io.StringIO(client.get(f"{url}/drawing.dxf", headers=team["viewer"]).content.decode()))
    assert not doc.audit().errors
    return d, revised, wb, doc


def test_circular_column_goes_through_the_same_life_cycle(client, team, project):
    elements = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}
    cc = elements["circular_column"]
    assert cc["title"] == "RCC circular column" and cc["defaults"]["diameter_mm"] == 450 and cc["defaults"]["lateral"] == "helix"
    props = cc["input_schema"]["properties"]
    assert props["helix_fy"]["show_if"] == {"lateral": "helix"} and props["lateral"]["labels"]["helix"] == "Helix (Cl. 39.4)"
    assert any("interpretation 142" in x for x in cc["limitations"])

    calc = client.post("/api/v1/structural/circular_column/calculate", headers=team["viewer"], json={}).json()
    assert calc["status"] == "ok" and calc["reinforcement"]["main"]["label"] == "14-T16"
    assert [c["id"] for c in calc["charts"]] == ["interaction"] and [v["id"] for v in calc["drawing"]["views"]] == ["section", "elevation"]
    ties = client.post("/api/v1/structural/circular_column/calculate", headers=team["viewer"], json={"lateral": "ties"}).json()
    assert ties["reinforcement"]["lateral"]["kind"] == "ties"
    bad = client.post("/api/v1/structural/circular_column/calculate", headers=team["viewer"], json={"muy_other_knm": 90})
    assert bad.status_code == 422 and "larger end moment about y" in bad.json()["error"]["message"]

    d, revised, wb, doc = _life_cycle(client, team, project, "circular_column", "C7", {"pu_kn": 1500})
    assert revised["result"]["data"]["case1_mu"] == d["result"]["data"]["case1_mu"] and revised["result"]["status"] == "ok"
    assert wb["BBS"]["B8"].value.startswith("Main bars") and wb["BBS"]["B9"].value.startswith("Helix, T8 at 60 pitch")
    assert {"CLP-REBAR", "CLP-STIRRUP", "CLP-CENTER"} <= {layer.dxf.name for layer in doc.layers}
    assert any(e.dxftype() == "CIRCLE" for e in doc.modelspace())


def test_slab_goes_through_the_same_life_cycle(client, team, project):
    elements = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}
    slab = elements["slab"]
    assert slab["title"] == "RCC slab" and slab["defaults"]["span_x_mm"] == 3300 and any("Table 26" in x for x in slab["limitations"])
    props = slab["input_schema"]["properties"]
    assert props["long_edge_1"]["group"] and props["span_y_mm"]["unit"] == "mm"

    calc = client.post("/api/v1/structural/slab/calculate", headers=team["viewer"], json={}).json()
    assert calc["key_results"][0]["value"] == "Two-way, Table 26 case 4" and calc["data"]["case"] == 4
    assert [v["id"] for v in calc["drawing"]["views"]] == ["plan", "elevation"]
    one_way = client.post("/api/v1/structural/slab/calculate", headers=team["viewer"], json={"span_y_mm": 7000}).json()
    assert one_way["data"]["one_way"] and one_way["key_results"][0]["value"] == "One-way"
    bad = client.post("/api/v1/structural/slab/calculate", headers=team["viewer"], json={"span_x_mm": 5000, "span_y_mm": 4000})
    assert bad.status_code == 422

    d, revised, wb, doc = _life_cycle(client, team, project, "slab", "S1", {"live_load_kn_m2": 4.0})
    assert revised["result"]["data"]["wu"] > d["result"]["data"]["wu"]
    assert wb["BBS"]["B8"].value.startswith("Short span bottom, middle strip")
    assert {"CLP-REBAR", "CLP-SUPPORT"} <= {layer.dxf.name for layer in doc.layers}


def test_slab_calculated_deflection_and_crack_width_reach_the_report(client, team, project):
    sl = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["slab"]
    props = sl["input_schema"]["properties"]
    assert props["serviceability"]["group"] == "Serviceability" and "show_if" not in props["serviceability"]
    assert props["cracks_harmful"]["show_if"] == {"serviceability": "calculated"} and props["shrinkage_microstrain"]["unit"] == "x 10^-6"
    assert sl["engine_version"] == "1.1.0" and any("middle strip" in x for x in sl["limitations"])
    r = client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"],
                    json={"element_type": "slab", "name": "S2", "inputs": {"serviceability": "calculated"}})
    assert r.status_code == 201, r.text
    d = r.json()
    assert "7. Deflection and crack width by calculation (Annex C, Annex F)" in [s["title"] for s in d["result"]["sheet"]["sections"]]
    assert {k["label"] for k in d["result"]["key_results"]} >= {"Final deflection", "Crack width"}
    word = docx.Document(io.BytesIO(client.get(f"/api/v1/designs/{d['id']}/report.docx", headers=team["viewer"]).content))
    text = "\n".join([p.text for p in word.paragraphs] + [c.text for t in word.tables for row in t.rows for c in row.cells])
    assert "middle strip" in text and "Table 25" in text and "Cl. 35.3.2" in text and "Sustained part of the imposed load" in text
    pdf = client.get(f"/api/v1/designs/{d['id']}/report.pdf", headers=team["viewer"])
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")


def test_slab_panels_calculated_deflection_and_crack_width_reach_the_report(client, team, project):
    el = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["slab_panels"]
    props = el["input_schema"]["properties"]
    assert props["serviceability"]["group"] == "Serviceability" and props["age_at_loading_days"]["show_if"] == {"serviceability": "calculated"}
    assert el["engine_version"] == "1.2.0" and any("middle strip" in x for x in el["limitations"])
    r = client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"],
                    json={"element_type": "slab_panels", "name": "SP3", "inputs": {"serviceability": "calculated"}})
    assert r.status_code == 201, r.text
    d = r.json()
    assert "8. Deflection and crack width by calculation (Annex C, Annex F)" in [s["title"] for s in d["result"]["sheet"]["sections"]]
    assert {k["label"] for k in d["result"]["key_results"]} >= {"Final deflection", "Crack width"}
    word = docx.Document(io.BytesIO(client.get(f"/api/v1/designs/{d['id']}/report.docx", headers=team["viewer"]).content))
    text = "\n".join([p.text for p in word.paragraphs] + [c.text for t in word.tables for row in t.rows for c in row.cells])
    assert "P6: strip" in text and "Table 25" in text and "Edge P1-P2: top over the beam" in text
    pdf = client.get(f"/api/v1/designs/{d['id']}/report.pdf", headers=team["viewer"])
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")


def test_slab_panels_go_through_the_same_life_cycle(client, team, project):
    sp = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["slab_panels"]
    assert sp["title"] == "RCC slab panels" and [r["clear_span_mm"] for r in sp["defaults"]["bays_x"]] == [3600, 4200, 3600]
    props = sp["input_schema"]["properties"]
    assert props["bays_x"]["items"]["properties"]["clear_span_mm"]["unit"] == "mm"
    assert props["support_moments"]["labels"]["distributed"] == "Distributed by stiffness (Cl. 24.4.1)"
    assert any("interpretation 153" in x for x in sp["limitations"])

    calc = client.post("/api/v1/structural/slab_panels/calculate", headers=team["viewer"], json={}).json()
    assert calc["status"] == "ok" and calc["key_results"][0]["value"] == "6 (3 x 2)"
    edge = calc["data"]["edges"]["P1-P2"]
    assert edge["m_b"] < edge["moment"] < edge["m_a"]
    assert [v["id"] for v in calc["drawing"]["views"]] == ["plan", "section_x", "section_y"]
    larger = client.post("/api/v1/structural/slab_panels/calculate", headers=team["viewer"], json={"support_moments": "larger"}).json()
    assert larger["data"]["edges"]["P1-P2"]["moment"] == larger["data"]["edges"]["P1-P2"]["m_a"]
    one = client.post("/api/v1/structural/slab_panels/calculate", headers=team["viewer"],
                      json={"bays_x": [{"clear_span_mm": 4000}], "bays_y": [{"clear_span_mm": 4000}]})
    assert one.status_code == 422 and "two bays or more" in one.json()["error"]["message"]

    d, revised, wb, doc = _life_cycle(client, team, project, "slab_panels", "SP2", {"bays_y": [{"clear_span_mm": 4800}]})
    assert d["result"]["key_results"][0]["value"] == "6 (3 x 2)"
    assert revised["result"]["key_results"][0]["value"] == "3 (3 x 1)" and revised["result"]["status"] == "ok"
    assert wb["BBS"]["B8"].value.startswith("P1: short span bottom")
    assert {"CLP-REBAR", "CLP-STIRRUP"} <= {layer.dxf.name for layer in doc.layers}


def test_footing_goes_through_the_same_life_cycle(client, team, project):
    elements = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}
    ft = elements["footing"]
    assert ft["title"] == "RCC isolated footing" and ft["defaults"]["p_service_kn"] == 800 and ft["defaults"]["length_mm"] is None

    calc = client.post("/api/v1/structural/footing/calculate", headers=team["viewer"], json={}).json()
    assert calc["key_results"][0]["value"] == "2200 x 2050 x 450" and calc["reinforcement"]["along_l"]["label"] == "8-T20 @ 270"
    r = client.post("/api/v1/structural/footing/calculate", headers=team["viewer"], json={"length_mm": 2000})
    assert r.status_code == 422 and "both" in r.json()["error"]["message"].lower()

    d, revised, wb, doc = _life_cycle(client, team, project, "footing", "F1", {"p_service_kn": 1000})
    assert revised["result"]["data"]["L"] > d["result"]["data"]["L"]
    assert wb["BBS"]["B8"].value.startswith("Bars along L, bottom, T20")
    assert "CLP-CONCRETE" in {layer.dxf.name for layer in doc.layers}

    s = client.get("/api/v1/dashboard/summary", headers=team["viewer"]).json()
    assert s["designs"]["by_type"] == {"footing": 1}


def test_a_sloped_or_stepped_footing_is_the_same_element(client, team, project):
    ft = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["footing"]
    props = ft["input_schema"]["properties"]
    assert ft["defaults"]["top"] == "flat" and props["top"]["labels"]["sloped"] == "Sloped"
    assert props["edge_depth_mm"]["show_if"] == {"top": ["sloped", "stepped"]} and props["step_offset_mm"]["show_if"] == {"top": "stepped"}
    sloped = client.post("/api/v1/structural/footing/calculate", headers=team["viewer"], json={"top": "sloped"}).json()
    assert sloped["status"] == "ok" and sloped["data"]["D_edge"] < sloped["data"]["D"]
    assert any(k["sym"] == "D_e" for k in sloped["key_results"])
    r = client.post("/api/v1/structural/footing/calculate", headers=team["viewer"], json={"top": "stepped", "depth_mm": 500, "edge_depth_mm": 600})
    assert r.status_code == 422 and "edge" in r.json()["error"]["message"]
    d, revised, wb, doc = _life_cycle(client, team, project, "footing", "F2", {"top": "stepped"})
    assert revised["result"]["data"]["top"] == "stepped" and revised["result"]["quantities"]["concrete_m3"] < d["result"]["quantities"]["concrete_m3"]
    assert "CLP-CONCRETE" in {layer.dxf.name for layer in doc.layers}


def test_combined_footing_goes_through_the_same_life_cycle(client, team, project):
    cf = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["combined_footing"]
    assert cf["title"] == "RCC combined footing" and cf["defaults"]["p2_service_kn"] == 1200 and cf["defaults"]["left_end_mm"] is None
    assert cf["input_schema"]["properties"]["column1_width_mm"]["group"] == "Column 1 (left)"

    calc = client.post("/api/v1/structural/combined_footing/calculate", headers=team["viewer"], json={}).json()
    assert calc["status"] == "ok" and calc["key_results"][0]["value"] == "6100 x 1950 x 900"
    assert [v["id"] for v in calc["drawing"]["views"]] == ["plan", "elevation", "section"] and [c["id"] for c in calc["charts"]] == ["moments", "shear"]
    r = client.post("/api/v1/structural/combined_footing/calculate", headers=team["viewer"], json={"left_end_mm": 300, "p1_service_kn": 2000})
    assert r.status_code == 422 and "strap" in r.json()["error"]["message"]
    # moments across and horizontal shears (STR-046): fields of the columns' groups; shears need the dead loads
    props = cf["input_schema"]["properties"]
    assert props["m2_across_knm"]["group"] == "Column 2 (right)" and props["friction"]["group"] == "Soil" and cf["defaults"]["pd1_service_kn"] is None
    r = client.post("/api/v1/structural/combined_footing/calculate", headers=team["viewer"], json={"h1_along_kn": 50})
    assert r.status_code == 422 and "dead load" in r.json()["error"]["message"]
    calc = client.post("/api/v1/structural/combined_footing/calculate", headers=team["viewer"],
                       json={"h1_along_kn": 50, "m2_across_knm": 100, "pd1_service_kn": 600, "pd2_service_kn": 800}).json()
    assert calc["status"] == "ok" and calc["data"]["stability"]["fs"] > 1.4
    assert any(s["title"] == "7. Sliding and overturning" for s in calc["sheet"]["sections"])

    d, revised, wb, doc = _life_cycle(client, team, project, "combined_footing", "CF1", {"left_end_mm": 200})
    assert revised["result"]["data"]["a"] == 200 and revised["result"]["data"]["L"] < d["result"]["data"]["L"]
    assert wb["BBS"]["B8"].value.startswith("Bars along, bottom")
    assert {"CLP-REBAR", "CLP-SUPPORT", "CLP-CONCRETE"} <= {layer.dxf.name for layer in doc.layers}


def test_trapezoidal_footing_goes_through_the_same_life_cycle(client, team, project):
    tf = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["trapezoidal_footing"]
    assert tf["title"] == "RCC trapezoidal footing" and tf["defaults"]["p1_service_kn"] == 1200 and tf["defaults"]["width_left_mm"] is None
    assert tf["input_schema"]["properties"]["width_right_mm"]["group"] == "Size" and any("middle third" in x for x in tf["limitations"])

    calc = client.post("/api/v1/structural/trapezoidal_footing/calculate", headers=team["viewer"], json={}).json()
    assert calc["status"] == "ok" and calc["key_results"][0]["value"] == "4925 x 3300/1500 x 1050"
    assert [v["id"] for v in calc["drawing"]["views"]] == ["plan", "elevation", "section"] and [c["id"] for c in calc["charts"]] == ["moments", "shear"]
    r = client.post("/api/v1/structural/trapezoidal_footing/calculate", headers=team["viewer"], json={"p1_service_kn": 900, "p2_service_kn": 1200})
    assert r.status_code == 422 and "combined footing" in r.json()["error"]["message"]
    r = client.post("/api/v1/structural/trapezoidal_footing/calculate", headers=team["viewer"], json={"width_left_mm": 3000})
    assert r.status_code == 422 and "both widths" in r.json()["error"]["message"]

    d, revised, wb, doc = _life_cycle(client, team, project, "trapezoidal_footing", "TF1", {"sbc_kn_m2": 250})
    assert revised["result"]["data"]["B1"] < d["result"]["data"]["B1"] and revised["result"]["data"]["L"] == d["result"]["data"]["L"]
    assert wb["BBS"]["B8"].value.startswith("Bars along, bottom, T16 fanned")
    assert {"CLP-REBAR", "CLP-SUPPORT", "CLP-CONCRETE"} <= {layer.dxf.name for layer in doc.layers}


def test_strap_footing_goes_through_the_same_life_cycle(client, team, project):
    sf = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["strap_footing"]
    assert sf["title"] == "RCC strap footing" and sf["defaults"]["spacing_mm"] == 4500 and sf["defaults"]["left_end_mm"] is None
    assert sf["input_schema"]["properties"]["strap_depth_mm"]["group"] == "Strap"

    calc = client.post("/api/v1/structural/strap_footing/calculate", headers=team["viewer"], json={}).json()
    assert calc["status"] == "ok" and calc["key_results"][0]["value"] == "1600 x 3200 x 700" and calc["key_results"][2]["value"] == "400 x 800"
    assert [v["id"] for v in calc["drawing"]["views"]] == ["plan", "elevation", "section"]
    assert any(s["title"].startswith("5. Pad 2:") for s in calc["sheet"]["sections"])
    r = client.post("/api/v1/structural/strap_footing/calculate", headers=team["viewer"], json={"pad1_length_mm": 1600})
    assert r.status_code == 422 and "both" in r.json()["error"]["message"]

    d, revised, wb, doc = _life_cycle(client, team, project, "strap_footing", "SF1", {"p1_service_kn": 900})
    assert revised["result"]["data"]["R1"] > d["result"]["data"]["R1"]
    assert wb["BBS"]["B8"].value.startswith("Strap, top bars")
    assert {"CLP-REBAR", "CLP-STIRRUP", "CLP-CONCRETE"} <= {layer.dxf.name for layer in doc.layers}


def test_pile_cap_goes_through_the_same_life_cycle(client, team, project):
    pc = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["pile_cap"]
    assert pc["title"] == "RCC pile cap" and pc["defaults"]["layout"] == "auto" and pc["defaults"]["pile_spacing_mm"] is None
    assert "IS 2911 (Part 1/Sec 2):2010" in pc["code_basis"] and any("interpretation 206" in x for x in pc["limitations"])
    assert any("top bars only where piles in tension" in x for x in pc["limitations"]) and pc["engine_version"] == "1.3.0"
    props = pc["input_schema"]["properties"]
    assert props["layout"]["group"] == "Piles" and props["layout"]["labels"]["five"] == "5 piles, 2 x 2 and one at the centre"
    assert props["layout"]["labels"]["triangle"] == "3 piles in a triangle" and "triangle" in props["layout"]["enum"]

    calc = client.post("/api/v1/structural/pile_cap/calculate", headers=team["viewer"], json={}).json()
    assert calc["status"] == "ok" and calc["key_results"][0]["value"] == "4 (2 x 2) at 1500" and calc["key_results"][1]["value"] == "2300 x 2300 x 800"
    assert [v["id"] for v in calc["drawing"]["views"]] == ["plan", "section_l", "section_b"]
    assert calc["key_results"][-1] == {"label": "Side-face bars", "sym": "", "value": "2-T12 each face", "unit": "", "dp": 0}
    two = client.post("/api/v1/structural/pile_cap/calculate", headers=team["viewer"], json={"p_service_kn": 1200}).json()
    assert two["data"]["layout"] == "2x1" and two["status"] == "ok"
    hog = client.post("/api/v1/structural/pile_cap/calculate", headers=team["viewer"],
                      json={"p_service_kn": 1200, "m_l_service_knm": 1200, "uplift_kn": 250, "layout": "2x2"}).json()
    assert hog["status"] == "ok" and hog["key_results"][5]["value"] == "9-T12 @ 260 along L"
    r = client.post("/api/v1/structural/pile_cap/calculate", headers=team["viewer"], json={"pile_spacing_mm": 600, "pile_dia_mm": 600})
    assert r.status_code == 422 and "more than the pile diameter" in r.json()["error"]["message"]

    d, revised, wb, doc = _life_cycle(client, team, project, "pile_cap", "PC1", {"p_service_kn": 3600})
    assert revised["result"]["data"]["r_max"] > d["result"]["data"]["r_max"]
    assert wb["BBS"]["B8"].value.startswith("Bars along L, bottom layer, T20")
    assert {"CLP-REBAR", "CLP-SUPPORT", "CLP-CONCRETE"} <= {layer.dxf.name for layer in doc.layers}
    assert any(e.dxftype() == "CIRCLE" for e in doc.modelspace())

    # three piles in a triangle (STR-050): the same endpoints, the same exports
    tri = client.post("/api/v1/structural/pile_cap/calculate", headers=team["viewer"], json={"p_service_kn": 2000}).json()
    assert tri["status"] == "ok" and tri["data"]["layout"] == "triangle" and tri["key_results"][0]["value"] == "3 (triangle) at 1500"
    assert [v["id"] for v in tri["drawing"]["views"]] == ["plan", "section_a", "section_b"]
    r = client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"],
                    json={"element_type": "pile_cap", "name": "PC2", "inputs": {"layout": "triangle", "p_service_kn": 2500}})
    assert r.status_code == 201 and r.json()["status"] == "ok"
    url = f"/api/v1/designs/{r.json()['id']}"
    assert client.get(f"{url}/report.pdf", headers=team["viewer"]).content.startswith(b"%PDF-")
    wb = openpyxl.load_workbook(io.BytesIO(client.get(f"{url}/bbs.xlsx", headers=team["viewer"]).content))
    assert wb["BBS"]["B8"].value.startswith("Band over P1-P2, the lowest layer, T20")
    doc = ezdxf.read(io.StringIO(client.get(f"{url}/drawing.dxf", headers=team["viewer"]).content.decode()))
    assert not doc.audit().errors and sum(e.dxftype() == "CIRCLE" for e in doc.modelspace()) >= 3


def test_combined_pile_cap_goes_through_the_same_life_cycle(client, team, project):
    cp = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["combined_pile_cap"]
    assert cp["title"] == "RCC pile cap for columns in a line" and cp["defaults"]["layout"] == "auto" and cp["defaults"]["p2_service_kn"] == 3500
    assert "IS 2911 (Part 1/Sec 2):2010" in cp["code_basis"] and any("interpretation 237" in x for x in cp["limitations"])
    assert any("interpretation 240" in x for x in cp["limitations"])
    assert cp["engine_version"] == "1.1.0" and cp["defaults"]["depth_mm"] is None and cp["defaults"]["columns"] == 2
    props = cp["input_schema"]["properties"]
    assert props["layout"]["group"] == "Piles" and props["layout"]["labels"]["4x2"] == "8 piles, 2 rows of 4 along L"
    assert props["layout"]["labels"]["8x2"] == "16 piles, 2 rows of 8 along L"
    assert props["p1_service_kn"]["group"] == "Column 1 (left)" and props["spacing_mm"]["group"] == "Columns"
    assert props["p3_service_kn"]["show_if"] == {"columns": [3, 4]} and props["spacing34_mm"]["show_if"] == {"columns": [4]}

    calc = client.post("/api/v1/structural/combined_pile_cap/calculate", headers=team["viewer"], json={}).json()
    assert calc["status"] == "ok" and calc["key_results"][0]["value"] == "8 (4 x 2) at 1500" and calc["key_results"][1]["value"] == "5300 x 2300 x 1100"
    assert [v["id"] for v in calc["drawing"]["views"]] == ["plan", "section_l", "section_b"] and [c["id"] for c in calc["charts"]] == ["moments", "shear"]
    light = client.post("/api/v1/structural/combined_pile_cap/calculate", headers=team["viewer"],
                        json={"p1_service_kn": 900, "p2_service_kn": 1100, "spacing_mm": 2400}).json()
    assert light["status"] == "ok" and light["data"]["layout"] == "3x1"
    stop = client.post("/api/v1/structural/combined_pile_cap/calculate", headers=team["viewer"], json={"layout": "4x1", "m1_across_knm": 50}).json()
    assert stop["status"] == "stopped" and "cannot resist a moment across" in stop["stop_message"]
    r = client.post("/api/v1/structural/combined_pile_cap/calculate", headers=team["viewer"], json={"spacing_mm": 800})
    assert r.status_code == 422 and "at least 300 mm apart" in r.json()["error"]["message"]
    three = client.post("/api/v1/structural/combined_pile_cap/calculate", headers=team["viewer"], json={"columns": 3}).json()
    assert three["status"] == "ok" and three["key_results"][0]["value"] == "10 (5 x 2) at 1500" and len(three["data"]["bands"]) == 3
    four = client.post("/api/v1/structural/combined_pile_cap/calculate", headers=team["viewer"], json={"columns": 4}).json()
    assert four["status"] == "ok" and four["key_results"][0]["value"] == "14 (7 x 2) at 1500"
    r = client.post("/api/v1/structural/combined_pile_cap/calculate", headers=team["viewer"], json={"columns": 3, "spacing23_mm": 700})
    assert r.status_code == 422 and "Columns 2 and 3 must stand at least 300 mm apart" in r.json()["error"]["message"]

    d, revised, wb, doc = _life_cycle(client, team, project, "combined_pile_cap", "CPC1", {"p2_service_kn": 3800})
    assert revised["result"]["data"]["r_max"] > d["result"]["data"]["r_max"]
    assert wb["BBS"]["B8"].value.startswith("Bars along, bottom layer, T16")
    assert {"CLP-REBAR", "CLP-SUPPORT", "CLP-CONCRETE"} <= {layer.dxf.name for layer in doc.layers}
    assert sum(e.dxftype() == "CIRCLE" for e in doc.modelspace()) >= 8


def test_retaining_wall_goes_through_the_same_life_cycle(client, team, project):
    rw = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["retaining_wall"]
    assert rw["title"] == "RCC retaining wall" and rw["defaults"]["retained_height_mm"] == 4000 and rw["defaults"]["base_thickness_mm"] is None
    assert "IS 456:2000" in rw["code_basis"] and any("shear key below the stem" in x and "(interpretations 193, 194)" in x for x in rw["limitations"])
    props = rw["input_schema"]["properties"]
    assert props["phi_deg"]["group"] == "Earth" and props["exposure"]["labels"]["very_severe"] == "Very severe"
    assert props["sliding_resistance"]["labels"]["key"] == "Friction and a shear key below the stem"
    assert props["key_depth_mm"]["show_if"] == {"sliding_resistance": ["key"]} and props["key_depth_mm"]["group"] == "Foundation"
    keyed = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"], json={"sliding_resistance": "key"}).json()
    assert keyed["status"] == "ok" and keyed["engine_version"] == "1.11.0" and keyed["key_results"][0]["value"] == "3050 x 350"
    assert keyed["key_results"][5] == {"label": "Shear key w x a", "sym": "", "value": "350 x 600, U-bars T10 @ 180", "unit": "mm", "dp": 0}
    assert keyed["sheet"]["sections"][-1]["title"] == "9. Shear key" and keyed["bbs"]["items"][-2]["shape"] == "U, legs up into the base"

    calc = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"], json={}).json()
    assert calc["status"] == "ok" and calc["key_results"][0]["value"] == "3500 x 350" and calc["key_results"][1]["value"] == "300 / 350 / 2850"
    assert [v["id"] for v in calc["drawing"]["views"]] == ["section", "elevation"] and [c["id"] for c in calc["charts"]] == ["stem", "pressure"]
    r = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"], json={"backfill_slope_deg": 35, "phi_deg": 30})
    assert r.status_code == 422 and "less than its angle of internal friction" in r.json()["error"]["message"]
    # a water table 2 m down (STR-054): its depth and the saturated soil shown only with it; a wider base
    assert props["water"]["labels"]["water_table"] == "A water table behind the wall" and props["water"]["group"] == "Earth"
    assert props["water_table_mm"]["show_if"] == {"water": ["water_table"]} == props["saturated_unit_weight_kn_m3"]["show_if"]
    wet = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"], json={"water": "water_table", "water_table_mm": 2000}).json()
    assert wet["status"] == "ok" and wet["key_results"][0]["value"] == "5850 x 450" and wet["data"]["water"]["h_heel"] == 3250
    r = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"],
                    json={"water": "water_table", "saturated_unit_weight_kn_m3": 17})
    assert r.status_code == 422 and "saturated unit weight" in r.json()["error"]["message"]
    # the earthquake (STR-061): its coefficients and the bearing pressure's increase shown only with it; IS 1893 in the code basis
    assert props["earthquake"]["group"] == "Earthquake" and props["earthquake"]["labels"]["none"] == "None: the static case alone"
    assert props["alpha_h"]["show_if"] == {"earthquake": ["seismic"]} == props["alpha_v"]["show_if"] == props["bearing_increase_pct"]["show_if"]
    assert {"IS 1893 (Part 1):2016", "IS 1893 (Part 3):2014"} <= set(rw["code_basis"])
    eq = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"], json={"earthquake": "seismic"}).json()
    assert eq["status"] == "ok" and eq["key_results"][0]["value"] == "6000 x 500" and eq["sheet"]["sections"][5]["title"] == "6. Earthquake"
    assert eq["key_results"][7] == {"label": "Sliding factor in the earthquake", "sym": "R/P_H,e", "value": 1.4, "unit": "", "dp": 2}
    # the earthquake with a water table (STR-063): the submerged soil's C_a', and a slope too steep for it refused
    wq = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"],
                     json={"earthquake": "seismic", "water": "water_table", "water_table_mm": 4500}).json()
    assert wq["status"] == "ok" and wq["key_results"][0]["value"] == "7450 x 500" and wq["data"]["quake"]["cases"][0]["ca_wet"] == 0.490549
    r = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"],
                    json={"earthquake": "seismic", "water": "water_table", "water_table_mm": 2000, "backfill_slope_deg": 21, "alpha_h": 0.08})
    assert r.status_code == 422 and "submerged soil's inclination" in r.json()["error"]["message"]
    # layered or cohesive soils (STR-062): the layers' fields shown by their number, the saturated weights only with water too
    assert props["layers"]["labels"]["three"] == "Three layers" and props["cohesion_kn_m2"]["group"] == "Earth"
    assert props["layer1_mm"]["show_if"] == {"layers": ["two", "three"]} and props["layer3_phi_deg"]["show_if"] == {"layers": ["three"]}
    assert props["layer2_saturated_unit_weight_kn_m3"]["show_if"] == {"layers": ["two", "three"], "water": ["water_table"]}
    two = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"], json={"layers": "two"}).json()
    assert two["status"] == "ok" and two["engine_version"] == "1.11.0" and two["key_results"][0]["value"] == "3100 x 300"
    assert [ly["top"] for ly in two["data"]["soil"]["layers"]] == [0.0, 2000.0]
    clay = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"], json={"cohesion_kn_m2": 5}).json()
    assert clay["status"] == "ok" and clay["key_results"][0]["value"] == "2600 x 350" and clay["data"]["soil"]["crack"] == 406.695
    # under a slope (STR-064): Rankine's pressure with cohesion for a sloping backfill
    slope = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"], json={"cohesion_kn_m2": 5, "backfill_slope_deg": 10}).json()
    assert slope["status"] == "ok" and slope["key_results"][0]["value"] == "2800 x 400" and slope["data"]["soil"]["crack"] == 406.695
    # a cohesive soil in the earthquake (STR-067): the static pressure raised as a cohesionless soil's, the crack shallower
    clay_eq = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"],
                          json={"cohesion_kn_m2": 5, "earthquake": "seismic"}).json()
    assert clay_eq["status"] == "ok" and clay_eq["engine_version"] == "1.11.0" and clay_eq["key_results"][0]["value"] == "4550 x 450"
    assert [x["crack"] for x in clay_eq["data"]["quake"]["cases"]] == [[211.052, 766.607], [300.311, 855.866]]
    assert any("(interpretation 241)" in x for x in rw["limitations"])
    # a thinner, wider base where it costs less (STR-060): the ratio of the rates in the Size group, and a high-friction tall wall
    assert props["steel_cost_ratio"]["group"] == "Size" and props["steel_cost_ratio"]["default"] == 10 and props["steel_cost_ratio"]["unit"] == "m3/t"
    tall = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"],
                       json={"friction": 0.7, "retained_height_mm": 6000}).json()
    assert tall["status"] == "ok" and tall["key_results"][0]["value"] == "4250 x 550"
    assert tall["data"]["widened"]["B0"] == 4050 and tall["data"]["widened"]["db0"] == 950

    d, revised, wb, doc = _life_cycle(client, team, project, "retaining_wall", "RW1", {"retained_height_mm": 5000})
    assert revised["result"]["data"]["B"] > d["result"]["data"]["B"]
    assert wb["BBS"]["B8"].value == "Stem, earth face, T25 at 240, to the top"  # the revision: 5 m retained
    assert {"CLP-REBAR", "CLP-CONCRETE", "CLP-SUPPORT"} <= {layer.dxf.name for layer in doc.layers}


def test_counterfort_wall_goes_through_the_same_life_cycle(client, team, project):
    rw = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["retaining_wall"]
    assert rw["defaults"]["wall"] == "cantilever" and any("(interpretations 207 to 210)" in x for x in rw["limitations"])
    props = rw["input_schema"]["properties"]
    assert props["wall"]["group"] == "Member" and props["wall"]["labels"]["counterfort"] == "Counterforts: the stem and the heel spanning between them"
    assert props["counterfort_spacing_mm"]["show_if"] == {"wall": ["counterfort"]} == props["counterfort_thickness_mm"]["show_if"]
    calc = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"], json={"wall": "counterfort", "retained_height_mm": 6000}).json()
    assert calc["status"] == "ok" and calc["engine_version"] == "1.11.0" and calc["checks_total"] == 52
    assert calc["key_results"][2] == {"label": "Counterforts", "sym": "", "value": "4 x 300 at 2620, 3-T32", "unit": "mm", "dp": 0}
    assert [v["id"] for v in calc["drawing"]["views"]] == ["section", "plan"] and calc["sheet"]["sections"][7]["title"] == "8. Counterforts"
    assert any("(interpretation 239)" in x for x in rw["limitations"])
    quake = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"], json={"wall": "counterfort", "retained_height_mm": 6000,
                                                                                                       "earthquake": "seismic"}).json()
    assert quake["status"] == "ok" and quake["checks_total"] == 56 and quake["key_results"][2]["value"] == "4 x 550 at 2620, 7-T32"
    r = client.post("/api/v1/structural/retaining_wall/calculate", headers=team["viewer"],
                    json={"wall": "counterfort", "stem_top_mm": 250, "stem_base_mm": 300})
    assert r.status_code == 422 and "uniform thickness" in r.json()["error"]["message"]

    d, revised, wb, doc = _life_cycle(client, team, project, "retaining_wall", "RW2", {"wall": "counterfort", "retained_height_mm": 6000})
    assert d["result"]["data"].get("wall") is None and revised["result"]["data"]["wall"] == "counterfort"
    assert wb["BBS"]["B8"].value == "Stem, horizontal, earth face, band 1, T10 at 300"  # the revision: counterforts
    assert {"CLP-REBAR", "CLP-CONCRETE", "CLP-STIRRUP"} <= {layer.dxf.name for layer in doc.layers}


def test_staircase_goes_through_the_same_life_cycle(client, team, project):
    sc = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["staircase"]
    assert sc["title"] == "RCC staircase" and sc["defaults"]["risers"] == 10 and sc["defaults"]["waist_mm"] is None
    assert "IS 456:2000" in sc["code_basis"] and any("Cl. 33" in x for x in sc["limitations"])
    props = sc["input_schema"]["properties"]
    assert props["support"]["group"] == "Supports" and props["support"]["labels"]["beams"] == "Beams at the bottom and top risers (Cl. 33.1(a))"
    assert props["landing_top_mm"]["show_if"] == {"support": ["landings_across", "landings_along"]}

    calc = client.post("/api/v1/structural/staircase/calculate", headers=team["viewer"], json={}).json()
    assert calc["status"] == "ok" and calc["key_results"][0]["value"] == 250 and calc["key_results"][3]["value"] == "T12 @ 120"
    assert [v["id"] for v in calc["drawing"]["views"]] == ["section", "across"]
    r = client.post("/api/v1/structural/staircase/calculate", headers=team["viewer"], json={"support": "landings_across", "landing_top_mm": 0})
    assert r.status_code == 422 and "a landing of at least 600 mm at each end" in r.json()["error"]["message"]
    across = client.post("/api/v1/structural/staircase/calculate", headers=team["viewer"], json={"support": "landings_across"}).json()
    assert across["engine_version"] == "1.1.0" and across["status"] == "ok" and across["checks_total"] == 42  # the landings as slabs (STR-056)
    assert [v["id"] for v in across["drawing"]["views"]] == ["section", "across", "landing_bottom", "landing_top"]
    assert {k["label"]: k["value"] for k in across["key_results"]}["Landings, bars across"] == "T8 @ 220, T8 @ 220"

    d, revised, wb, doc = _life_cycle(client, team, project, "staircase", "ST1", {"risers": 12})
    assert revised["result"]["data"]["t"] > d["result"]["data"]["t"] and revised["result"]["data"]["span"] == 5930
    assert wb["BBS"]["B8"].value == "Main bars, bottom, T12 at 100: bottom landing and flight, L_d past the kink into the top landing"
    assert {"CLP-REBAR", "CLP-CONCRETE", "CLP-SUPPORT"} <= {layer.dxf.name for layer in doc.layers}


def test_dog_legged_stair_goes_through_the_same_life_cycle(client, team, project):
    dl = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["dog_legged_stair"]
    assert dl["title"] == "RCC dog-legged stair" and dl["defaults"]["risers"] == 20 and dl["defaults"]["first_flight_risers"] is None
    assert "Cl. 33.1(c)" in dl["description"] and any("headroom" in x for x in dl["limitations"])
    props = dl["input_schema"]["properties"]
    assert props["sides_built_in"]["labels"]["outer"] == "The outer side of each flight" and props["gap_mm"]["group"] == "Member"
    assert props["first_flight_risers"]["anyOf"][0]["type"] == "integer"

    calc = client.post("/api/v1/structural/dog_legged_stair/calculate", headers=team["viewer"], json={}).json()
    assert calc["status"] == "ok" and calc["key_results"][2]["value"] == 190 and calc["key_results"][5]["value"] == "T10 @ 110"
    assert [v["id"] for v in calc["drawing"]["views"]] == ["plan", "section_1", "section_2", "across"]
    r = client.post("/api/v1/structural/dog_legged_stair/calculate", headers=team["viewer"], json={"risers": 10})
    assert r.status_code == 422 and "outside 100 to 250 mm" in r.json()["error"]["message"]

    d, revised, wb, doc = _life_cycle(client, team, project, "dog_legged_stair", "DL1", {"risers": 22})
    assert revised["result"]["data"]["t"] > d["result"]["data"]["t"] and revised["result"]["data"]["flights"][0]["span"] == 4430
    assert wb["BBS"]["B8"].value == "Flight 1: main bars, bottom, T10 at 100: flight, L_d past the kink into the mid landing"
    assert {"CLP-REBAR", "CLP-CONCRETE", "CLP-SUPPORT"} <= {layer.dxf.name for layer in doc.layers}


def test_open_well_stair_goes_through_the_same_life_cycle(client, team, project):
    ow = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["open_well_stair"]
    assert ow["title"] == "RCC quarter-turn or open-well stair" and ow["defaults"]["risers"] == 20 and ow["defaults"]["flights"] == 3
    assert "Cl. 33.2" in ow["description"] and ow["limitations"][0].startswith("Two, three or four straight flights")
    props = ow["input_schema"]["properties"]
    assert props["sides_built_in"]["labels"]["outer"] == "The outer side of each flight" and props["middle_flight_risers"]["group"] == "Steps"
    assert props["flights"]["labels"]["2"] == "Two at right angles (quarter-turn)" and props["middle_flight_risers"]["show_if"] == {"flights": [3, 4]}

    calc = client.post("/api/v1/structural/open_well_stair/calculate", headers=team["viewer"], json={}).json()
    assert calc["status"] == "ok" and calc["key_results"][2]["value"] == 160 and calc["key_results"][5]["value"] == "T8 @ 100, T8 @ 130, T8 @ 100"
    assert [v["id"] for v in calc["drawing"]["views"]] == ["plan", "section_1", "section_2", "section_3"]
    r = client.post("/api/v1/structural/open_well_stair/calculate", headers=team["viewer"], json={"first_flight_risers": 15})
    assert r.status_code == 422 and "third flight needs at least 2 risers" in r.json()["error"]["message"]
    quarter = client.post("/api/v1/structural/open_well_stair/calculate", headers=team["viewer"], json={"flights": 2}).json()
    assert quarter["status"] == "ok"
    assert (quarter["key_results"][5]["label"], quarter["key_results"][5]["value"]) == ("Main bars, flights 1 and 2", "T10 @ 130, T10 @ 130")
    assert [v["id"] for v in quarter["drawing"]["views"]] == ["plan", "section_1", "section_2"]
    r = client.post("/api/v1/structural/open_well_stair/calculate", headers=team["viewer"], json={"flights": 4, "risers": 24, "first_flight_risers": 5})
    assert r.status_code == 422 and "fourth flight's going, 2700 mm, runs past the stair hall's side" in r.json()["error"]["message"]

    d, revised, wb, doc = _life_cycle(client, team, project, "open_well_stair", "OW1", {"flights": 4})
    assert revised["result"]["data"]["t"] > d["result"]["data"]["t"] and revised["result"]["data"]["risers_of_flights"] == [6, 4, 6, 4]
    assert len(revised["result"]["drawing"]["views"]) == 5 and revised["result"]["data"]["length"] == 3900
    assert wb["BBS"]["B8"].value == "Flight 1: main bars, bottom, T8 at 190: flight, L_d past the kink into landing 1"
    assert {"CLP-REBAR", "CLP-CONCRETE", "CLP-SUPPORT"} <= {layer.dxf.name for layer in doc.layers}


def test_stair_across_goes_through_the_same_life_cycle(client, team, project):
    sa = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["stair_across"]
    assert sa["title"] == "RCC stair spanning across" and sa["defaults"]["support"] == "walls" and sa["defaults"]["width_mm"] == 1200
    assert any("(interpretation 196)" in x for x in sa["limitations"])
    props = sa["input_schema"]["properties"]
    assert props["support"]["labels"]["cantilever"] == "A wall or beam at one side: each step a cantilever" and props["waist_mm"]["group"] == "Size"

    calc = client.post("/api/v1/structural/stair_across/calculate", headers=team["viewer"], json={}).json()
    assert calc["status"] == "ok" and calc["key_results"][1]["value"] == "3-T8 a step" and calc["engine_version"] == "1.0.0"
    assert [v["id"] for v in calc["drawing"]["views"]] == ["along", "across"]
    cant = client.post("/api/v1/structural/stair_across/calculate", headers=team["viewer"], json={"support": "cantilever"}).json()
    assert cant["key_results"][1]["value"] == "2-T8 a step" and cant["key_results"][3]["label"] == "Cantilever"
    r = client.post("/api/v1/structural/stair_across/calculate", headers=team["viewer"], json={"support": "cantilever", "width_mm": 2400})
    assert r.status_code == 422 and "cantilevered step may be at most 2000 mm" in r.json()["error"]["message"]

    d, revised, wb, doc = _life_cycle(client, team, project, "stair_across", "SA1", {"support": "cantilever"})
    assert revised["result"]["data"]["support"] == "cantilever" and revised["result"]["data"]["leg"] == 100
    assert wb["BBS"]["B8"].value.startswith("Main bars, 2-T8 a step, under the tread")
    assert {"CLP-REBAR", "CLP-CONCRETE", "CLP-SUPPORT"} <= {layer.dxf.name for layer in doc.layers}


def test_flanged_beam_through_the_same_endpoint(client, owner):
    props = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=owner).json()}["beam"]["input_schema"]["properties"]
    assert props["flange_width_mm"]["show_if"] == {"section": ["t_beam", "l_beam"]}
    r = client.post("/api/v1/structural/beam/calculate", headers=owner,
                    json={"section": "t_beam", "width_mm": 300, "depth_mm": 550, "flange_thickness_mm": 120, "flange_width_mm": 3000,
                          "clear_span_mm": 6000, "support_width_mm": 300, "dead_load_kn_m": 30, "live_load_kn_m": 15})
    res = r.json()
    assert r.status_code == 200 and res["status"] == "ok" and res["data"]["bf"] == 2070 and res["data"]["na_in_flange"]
    r = client.post("/api/v1/structural/beam/calculate", headers=owner, json={"section": "l_beam", "flange_width_mm": 200})
    assert r.status_code == 422 and "more than the web width" in r.json()["error"]["message"]


def test_continuous_beam_goes_through_the_same_life_cycle(client, team, project):
    cb = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["continuous_beam"]
    assert cb["title"] == "RCC continuous beam" and cb["defaults"]["spans"] == 4 and any("Cl. 22.5.1" in x for x in cb["limitations"])
    calc = client.post("/api/v1/structural/continuous_beam/calculate", headers=team["viewer"], json={}).json()
    assert calc["status"] == "ok" and calc["key_results"][2]["value"] == "5-T16"
    assert [v["id"] for v in calc["drawing"]["views"]] == ["elevation_1", "elevation_2", "elevation_3", "elevation_4", "sections"]
    assert calc["data"]["method"] == "coefficients" and len(calc["charts"]) == 2  # the envelopes, fitted to Tables 12 and 13
    r = client.post("/api/v1/structural/continuous_beam/calculate", headers=team["viewer"], json={"spans": 2})
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "spans"

    d, revised, wb, doc = _life_cycle(client, team, project, "continuous_beam", "CB1", {"live_load_kn_m": 20})
    assert revised["result"]["data"]["m_sup"][1] > d["result"]["data"]["m_sup"][1]
    assert wb["BBS"]["B8"].value.startswith("Bottom bars, ") and wb["BBS"]["B8"].value.endswith("spans 1 and 4")
    assert "CLP-REBAR" in {layer.dxf.name for layer in doc.layers}


def test_continuous_beam_calculated_deflection_and_crack_width_reach_the_report(client, team, project):
    cb = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["continuous_beam"]
    props = cb["input_schema"]["properties"]
    assert props["serviceability"]["group"] == "Serviceability" and "show_if" not in props["serviceability"]  # both methods
    assert props["sustained_live_share"]["show_if"] == {"serviceability": "calculated"} and props["shrinkage_microstrain"]["unit"] == "x 10^-6"
    assert any("Table 25" in x for x in cb["limitations"])
    r = client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"],
                    json={"element_type": "continuous_beam", "name": "CB3",
                          "inputs": {"analysis": "elastic", "serviceability": "calculated", "cantilever_right_mm": 1500}})
    assert r.status_code == 201, r.text
    d = r.json()
    titles = [s["title"] for s in d["result"]["sheet"]["sections"]]
    assert "7. Deflection and crack width by calculation (Annex C, Annex F)" in titles
    assert {k["label"] for k in d["result"]["key_results"]} >= {"Greatest final deflection", "Greatest crack width"}
    assert "right" in d["result"]["data"]["serviceability"]["cantilevers"]
    word = docx.Document(io.BytesIO(client.get(f"/api/v1/designs/{d['id']}/report.docx", headers=team["viewer"]).content))
    text = "\n".join([p.text for p in word.paragraphs] + [c.text for t in word.tables for row in t.rows for c in row.cells])
    assert "Deflection and crack width by calculation (Annex C, Annex F)" in text and "Table 25" in text and "Cl. 35.3.2" in text
    assert "Sustained part of the imposed load" in text
    pdf = client.get(f"/api/v1/designs/{d['id']}/report.pdf", headers=team["viewer"])
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")


def test_continuous_beam_by_elastic_analysis_through_the_same_endpoints(client, team, project):
    cb = {e["type"]: e for e in client.get("/api/v1/structural/elements", headers=team["viewer"]).json()}["continuous_beam"]
    props = cb["input_schema"]["properties"]
    # list inputs reach the client with their rows' schema inlined
    assert props["span_table"]["type"] == "array" and props["span_table"]["items"]["properties"]["clear_span_mm"]["unit"] == "mm"
    assert props["point_loads"]["items"]["properties"]["span"]["type"] == "integer" and "$defs" not in cb["input_schema"]
    assert props["span_table"]["show_if"] == {"analysis": "elastic"} and props["spans"]["show_if"] == {"analysis": "coefficients"}
    calc = client.post("/api/v1/structural/continuous_beam/calculate", headers=team["viewer"], json={"analysis": "elastic"}).json()
    assert calc["status"] == "ok" and calc["data"]["method"] == "elastic" and len(calc["charts"]) == 2
    bad = client.post("/api/v1/structural/continuous_beam/calculate", headers=team["viewer"],
                      json={"analysis": "elastic", "span_table": [{"clear_span_mm": 5000}, {"clear_span_mm": 500}]})
    assert bad.status_code == 422 and bad.json()["error"]["details"][0]["field"] == "span_table.1.clear_span_mm"

    r = client.post(f"/api/v1/projects/{project['id']}/designs", headers=team["engineer"],
                    json={"element_type": "continuous_beam", "name": "CB2", "inputs": {"analysis": "elastic"}})
    assert r.status_code == 201, r.text
    d = r.json()
    url = f"/api/v1/designs/{d['id']}"
    revised = client.put(url, headers=team["engineer"], json={"inputs": {**d["inputs"], "redistribution_pct": 30}}).json()
    assert revised["result"]["data"]["m_sup"][1] < d["result"]["data"]["m_sup"][1]  # more redistribution, less hogging to design for
    pdf = client.get(f"{url}/report.pdf", headers=team["viewer"])
    assert pdf.content.startswith(b"%PDF-")
    wb = openpyxl.load_workbook(io.BytesIO(client.get(f"{url}/bbs.xlsx", headers=team["viewer"]).content))
    assert wb["BBS"]["B8"].value.startswith("Bottom bars")
    doc = ezdxf.read(io.StringIO(client.get(f"{url}/drawing.dxf", headers=team["viewer"]).content.decode()))
    assert not doc.audit().errors
