"""Document control (PLAT-013): the register of a project's documents with their revisions, and transmittals prepared, issued and
received; what went out stays as it went out; another organisation finds nothing; the register's papers; a project's deletion."""

import io
import json
from datetime import date, timedelta

from openpyxl import load_workbook
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.modules.documents.models import Document, DocumentRevision, Transmittal, TransmittalItem
from app.modules.identity.models import AuditLog
from tests.conftest import PASSWORD, login, register

PDF = b"%PDF-1.7\n% general arrangement, ground floor\n" * 20


def _file(client, headers, project, name="GA ground floor.pdf", data=PDF):
    r = client.post(f"/api/v1/projects/{project['id']}/files", headers=headers, params={"name": name}, content=data)
    assert r.status_code == 201, r.text
    return r.json()


def _register(client, headers, project, file_id=None, design_id=None, status="for_approval", **doc):
    body = {"title": "General arrangement, ground floor", "kind": "drawing", **doc,
            "revision": {"status": status, **({"file_id": file_id} if file_id else {}), **({"design_id": design_id} if design_id else {})}}
    return client.post(f"/api/v1/projects/{project['id']}/documents", headers=headers, json=body)


def _revise(client, headers, document, file_id=None, design_id=None, status="for_approval", **more):
    body = {"status": status, **({"file_id": file_id} if file_id else {}), **({"design_id": design_id} if design_id else {}), **more}
    return client.post(f"/api/v1/documents/{document['id']}/revisions", headers=headers, json=body)


def _beam(client, headers, project, name="B1"):
    r = client.post(f"/api/v1/projects/{project['id']}/designs", headers=headers, json={"element_type": "beam", "name": name, "inputs": {}})
    assert r.status_code == 201, r.text
    return r.json()


def _actions() -> list[str]:
    with Session(get_engine()) as s:
        return list(s.scalars(select(AuditLog.action).order_by(AuditLog.created_at)))


def test_a_document_is_registered_from_a_file_and_revised(client, team, project):
    f0 = _file(client, team["engineer"], project)
    r = _register(client, team["engineer"], project, f0["id"])
    assert r.status_code == 201, r.text
    doc = r.json()
    assert (doc["number"], doc["title"], doc["kind"], doc["created_by_name"]) == ("SC-2026-014-DWG-001", "General arrangement, ground floor", "drawing",
                                                                                 "Engineer User")
    cur = doc["current"]
    assert (cur["code"], cur["status"], cur["seq"], cur["current"], cur["sent"], cur["source"]) == ("R0", "for_approval", 0, True, [], {"kind": "file"})
    assert cur["file"] == {k: f0[k] for k in ("id", "name", "media_type", "size", "sha256")} and cur["revised_on"] == date.today().isoformat()
    assert doc["next_code"] == "R1" and doc["sent"] is False and [x["code"] for x in doc["revisions"]] == ["R0"]

    f1 = _file(client, team["engineer"], project, name="GA ground floor R1.pdf", data=PDF + b"% grid C moved")
    r = _revise(client, team["engineer"], doc, f1["id"], note="  Grid C moved 300 mm east  ", revised_on="2026-12-20")
    assert r.status_code == 201, r.text
    doc = r.json()
    assert [(x["code"], x["current"], x["note"]) for x in doc["revisions"]] == [("R1", True, "Grid C moved 300 mm east"), ("R0", False, "")]
    assert doc["current"]["revised_on"] == "2026-12-20" and doc["next_code"] == "R2"

    # the register in number order, with the next free number of each kind
    _register(client, team["engineer"], project, _file(client, team["engineer"], project, name="Beam schedule.pdf")["id"], number="SC-2026-014-DWG-010",
              title="Beam schedule")
    _register(client, team["engineer"], project, _file(client, team["engineer"], project, name="Foundation plan.pdf")["id"], number="SC-2026-014-DWG-2",
              title="Foundation plan")
    listing = client.get(f"/api/v1/projects/{project['id']}/documents", headers=team["viewer"]).json()
    assert [d["number"] for d in listing["items"]] == ["SC-2026-014-DWG-001", "SC-2026-014-DWG-2", "SC-2026-014-DWG-010"]
    assert listing["suggested"]["drawing"] == "SC-2026-014-DWG-011" and listing["suggested"]["calculation"] == "SC-2026-014-CAL-001"
    assert client.get(f"/api/v1/documents/{doc['id']}", headers=team["reviewer"]).json() == doc

    # who may: viewers and reviewers read; registering and revising need document:write
    f2 = _file(client, team["engineer"], project, name="Sections.pdf")
    for who in ("viewer", "reviewer"):
        assert _register(client, team[who], project, f2["id"]).status_code == 403
        assert _revise(client, team[who], doc, f2["id"]).status_code == 403
    assert _register(client, team["admin"], project, f2["id"], title="Sections").status_code == 201
    assert {"document.registered", "document.revised"} <= set(_actions())


def test_numbers_codes_and_files_are_checked(client, team, project):
    eng = team["engineer"]
    doc = _register(client, eng, project, _file(client, eng, project)["id"], number="  A-101 ").json()
    assert doc["number"] == "A-101"
    fresh = _file(client, eng, project, name="Other.pdf", data=PDF + b"% other")
    r = _register(client, eng, project, fresh["id"], number="a-101")
    assert r.status_code == 409 and "has A-101 already" in r.json()["error"]["message"]
    assert _register(client, eng, project, fresh["id"], number="A#101").status_code == 422
    assert "kind of document" in _register(client, eng, project, fresh["id"], kind="poster").json()["error"]["message"]
    assert _register(client, eng, project, fresh["id"], status="final").status_code == 422
    assert _register(client, eng, project, fresh["id"], title="   ").status_code == 422
    r = _register(client, eng, project, fresh["id"], design_id=fresh["id"])  # both a file and a design
    assert r.status_code == 422 and "either a file" in r.text
    assert _register(client, eng, project).status_code == 422  # neither
    # a file is one revision of one document
    r = _revise(client, eng, doc, doc["current"]["file"]["id"])
    assert r.status_code == 409 and "is revision R0 of A-101 already" in r.json()["error"]["message"]
    # a file of another project of the organisation
    other = client.post("/api/v1/projects", headers=team["owner"], json={"code": "SC-2026-015", "name": "Library", "client": "", "state": "Gujarat",
                                                                         "project_type": "building"}).json()
    r = _revise(client, eng, doc, _file(client, eng, other, name="Library.pdf")["id"])
    assert r.status_code == 422 and "another project" in r.json()["error"]["message"]
    # codes: entered in capitals, never twice; counted on from the last when not entered
    assert _revise(client, eng, doc, fresh["id"], code=" r0 ").status_code == 409
    assert _revise(client, eng, doc, fresh["id"], code="p1").json()["current"]["code"] == "P1"
    later = _file(client, eng, project, name="Later.pdf", data=PDF + b"% later")
    assert _revise(client, eng, doc, later["id"]).json()["current"]["code"] == "P2"
    odd = _file(client, eng, project, name="Odd.pdf", data=PDF + b"% odd")
    assert _revise(client, eng, doc, odd["id"], code="P2.").json()["next_code"] == ""
    r = _revise(client, eng, doc, _file(client, eng, project, name="Odder.pdf", data=PDF + b"% odder")["id"])
    assert r.status_code == 422 and "enter the new revision's code" in r.json()["error"]["message"]


def test_a_design_calculation_is_kept_as_a_file_as_it_was(client, team, project):
    eng = team["engineer"]
    beam = _beam(client, eng, project)
    r = _register(client, eng, project, design_id=beam["id"], status="for_construction", kind="calculation", title="Beam B1")
    assert r.status_code == 422 and "not yet approved" in r.json()["error"]["message"]
    assert client.get(f"/api/v1/projects/{project['id']}/files", headers=eng).json()["items"] == []  # nothing kept for a refused revision
    doc = _register(client, eng, project, design_id=beam["id"], status="for_approval", kind="calculation", title="Beam B1").json()
    assert doc["number"] == "SC-2026-014-CAL-001"
    src = doc["current"]["source"]
    assert (src["kind"], src["design_id"], src["label"], src["revision"], src["review_status"]) == ("design", beam["id"], "RCC beam B1", 0, "draft")
    f = doc["current"]["file"]
    assert f["name"] == "SC-2026-014-CAL-001 R0 RCC beam B1.pdf" and f["media_type"] == "application/pdf"
    pdf = client.get(f"/api/v1/files/{f['id']}/content", headers=team["viewer"]).content
    assert pdf.startswith(b"%PDF") and len(pdf) == f["size"]
    # a calculation not approved is not released by a change of status either
    r = client.patch(f"/api/v1/document-revisions/{doc['current']['id']}", headers=eng, json={"status": "for_construction"})
    assert r.status_code == 422 and "not yet approved" in r.json()["error"]["message"]
    # approved, it is issued good for construction; revising the design afterwards leaves the issued calculation as it was
    assert client.post(f"/api/v1/designs/{beam['id']}/approve", headers=team["reviewer"]).status_code == 200
    doc = _revise(client, eng, doc, design_id=beam["id"], status="for_construction", note="Approved by the checker").json()
    rel = doc["current"]
    assert (rel["code"], rel["source"]["review_status"], rel["source"]["approved_by_name"]) == ("R1", "approved", "Reviewer User")
    kept = client.get(f"/api/v1/files/{rel['file']['id']}/content", headers=eng).content
    assert client.put(f"/api/v1/designs/{beam['id']}", headers=eng, json={"inputs": {**beam["inputs"], "depth_mm": 600}}).json()["revision"] == 1
    assert client.get(f"/api/v1/files/{rel['file']['id']}/content", headers=eng).content == kept
    # a design of another project is refused
    other = client.post("/api/v1/projects", headers=team["owner"], json={"code": "SC-2026-015", "name": "Library", "client": "", "state": "Gujarat",
                                                                         "project_type": "building"}).json()
    r = _revise(client, eng, doc, design_id=_beam(client, eng, other, "B9")["id"])
    assert r.status_code == 422 and "another project" in r.json()["error"]["message"]


def _transmittal(client, headers, project, items, purpose="for_approval", **more):
    body = {"to_name": "A. Rao, Executive Engineer", "to_organisation": "Municipal Corporation", "address": "Ward office\nNear the bus stand",
            "purpose": purpose, "items": items, **more}
    return client.post(f"/api/v1/projects/{project['id']}/transmittals", headers=headers, json=body)


def test_a_transmittal_is_prepared_issued_and_received(client, team, project):
    eng = team["engineer"]
    ga = _register(client, eng, project, _file(client, eng, project)["id"]).json()
    fdn = _register(client, eng, project, _file(client, eng, project, name="Foundation.pdf", data=PDF + b"% fdn")["id"], title="Foundation plan",
                    status="for_construction").json()
    r = _transmittal(client, eng, project, [{"document_id": ga["id"], "copies": 2}, {"document_id": fdn["id"]}], purpose="for_construction",
                     remarks="Please return one copy signed.")
    assert r.status_code == 201, r.text
    t = r.json()
    assert (t["number"], t["reference"], t["status"], t["prepared_by_name"]) == (1, "SC-2026-014-TR-001", "draft", "Engineer User")
    assert [(i["number"], i["code"], i["copies"]) for i in t["items"]] == [("SC-2026-014-DWG-001", "R0", 2), ("SC-2026-014-DWG-002", "R0", 0)]
    assert t["problems"] == ["SC-2026-014-DWG-001 R0 is for approval; a transmittal for construction sends only revisions issued good for construction."]
    url = f"/api/v1/transmittals/{t['id']}"
    r = client.post(f"{url}/issue", headers=team["reviewer"])
    assert r.status_code == 409 and r.json()["error"]["message"] == t["problems"][0]
    # the draft is changed: sent for approval instead; the list replaced, its order and copies kept as given
    r = client.patch(url, headers=eng, json={"purpose": "for_approval", "items": [{"document_id": fdn["id"], "copies": 1}, {"document_id": ga["id"], "copies": 3}]})
    assert r.status_code == 200 and r.json()["problems"] == []
    assert [(i["number"], i["copies"]) for i in r.json()["items"]] == [("SC-2026-014-DWG-002", 1), ("SC-2026-014-DWG-001", 3)]
    assert client.patch(url, headers=eng, json={"items": [{"document_id": ga["id"]}, {"document_id": ga["id"]}]}).status_code == 422
    draft_pdf = client.get(f"{url}/transmittal.pdf", headers=team["viewer"])
    assert draft_pdf.status_code == 200 and draft_pdf.content.startswith(b"%PDF")
    # a revision added before it is issued is what goes
    ga = _revise(client, eng, ga, _file(client, eng, project, name="GA R1.pdf", data=PDF + b"% r1")["id"]).json()
    assert [i["code"] for i in client.get(url, headers=eng).json()["items"]] == ["R0", "R1"]

    assert client.post(f"{url}/issue", headers=team["viewer"]).status_code == 403
    r = client.post(f"{url}/issue", headers=team["reviewer"])
    assert r.status_code == 200, r.text
    t = r.json()
    assert (t["status"], t["issued_by_name"], t["problems"]) == ("issued", "Reviewer User", [])
    assert [(i["number"], i["code"], i["status"], i["copies"]) for i in t["items"]] == [("SC-2026-014-DWG-002", "R0", "for_construction", 1),
                                                                                       ("SC-2026-014-DWG-001", "R1", "for_approval", 3)]
    assert client.post(f"{url}/issue", headers=team["reviewer"]).status_code == 409
    # the register shows where each revision went
    ga = client.get(f"/api/v1/documents/{ga['id']}", headers=eng).json()
    assert ga["sent"] is True and [x["reference"] for x in ga["current"]["sent"]] == ["SC-2026-014-TR-001"] and ga["revisions"][1]["sent"] == []
    summary = client.get(f"/api/v1/projects/{project['id']}/transmittals", headers=team["viewer"]).json()
    assert [(x["reference"], x["to"], x["documents"], x["status"]) for x in summary] == [
        ("SC-2026-014-TR-001", "A. Rao, Executive Engineer, Municipal Corporation", 2, "issued")]
    issued_pdf = client.get(f"{url}/transmittal.pdf", headers=team["viewer"])
    assert issued_pdf.status_code == 200 and "SC-2026-014-TR-001.pdf" in issued_pdf.headers["content-disposition"]

    # the receipt, recorded by whoever may issue, and corrected by recording it again
    assert client.post(f"{url}/receipt", headers=eng, json={"received_by": "x", "received_on": "2026-01-01"}).status_code == 422
    assert client.post(f"{url}/receipt", headers=team["viewer"], json={"received_by": "S. Patel", "received_on": date.today().isoformat()}).status_code == 403
    r = client.post(f"{url}/receipt", headers=team["reviewer"], json={"received_by": "  S.  Patel ", "received_on": date.today().isoformat()})
    assert r.status_code == 200 and (r.json()["received_by"], r.json()["receipt_recorded_by_name"]) == ("S. Patel", "Reviewer User")
    later = (date.today() + timedelta(days=2)).isoformat()
    assert client.post(f"{url}/receipt", headers=eng, json={"received_by": "S. Patel", "received_on": later}).json()["received_on"] == later
    # a second transmittal is numbered on; a draft's receipt is not recorded
    t2 = _transmittal(client, eng, project, []).json()
    assert t2["reference"] == "SC-2026-014-TR-002" and "at least one document" in t2["problems"][-1]
    assert client.post(f"/api/v1/transmittals/{t2['id']}/receipt", headers=eng, json={"received_by": "x", "received_on": later}).status_code == 409
    assert {"transmittal.created", "transmittal.issued", "transmittal.received"} <= set(_actions())


def test_what_went_out_stays_as_it_went_out(client, team, project):
    eng = team["engineer"]
    ga = _register(client, eng, project, _file(client, eng, project)["id"]).json()
    spare = _register(client, eng, project, _file(client, eng, project, name="Spare.pdf", data=PDF + b"% spare")["id"], title="Spare").json()
    t = _transmittal(client, eng, project, [{"document_id": ga["id"]}]).json()
    draft = _transmittal(client, eng, project, [{"document_id": ga["id"]}, {"document_id": spare["id"]}]).json()
    assert client.post(f"/api/v1/transmittals/{t['id']}/issue", headers=eng).status_code == 200
    url = f"/api/v1/transmittals/{t['id']}"
    rev = ga["current"]

    r = client.patch(f"/api/v1/document-revisions/{rev['id']}", headers=eng, json={"note": "changed"})
    assert r.status_code == 409 and "went out on SC-2026-014-TR-001" in r.json()["error"]["message"]
    assert client.patch(f"/api/v1/documents/{ga['id']}", headers=eng, json={"number": "GA-1"}).status_code == 409
    assert client.delete(f"/api/v1/documents/{ga['id']}", headers=eng).status_code == 409
    r = client.delete(f"/api/v1/files/{rev['file']['id']}", headers=eng)
    assert r.status_code == 409 and "revision R0 of SC-2026-014-DWG-001" in r.json()["error"]["message"]
    assert client.patch(url, headers=eng, json={"remarks": "x"}).status_code == 409
    assert client.delete(url, headers=eng).status_code == 409
    # a new revision, then a retitled document: the issued transmittal keeps what it sent
    ga = _revise(client, eng, ga, _file(client, eng, project, name="GA R1.pdf", data=PDF + b"% r1")["id"]).json()
    assert client.patch(f"/api/v1/documents/{ga['id']}", headers=eng, json={"title": "GA, ground floor, revised"}).status_code == 200
    sent = client.get(url, headers=eng).json()["items"][0]
    assert (sent["code"], sent["title"]) == ("R0", "General arrangement, ground floor")
    r = client.delete(f"/api/v1/document-revisions/{rev['id']}", headers=eng)
    assert r.status_code == 409 and "Only the latest revision" in r.json()["error"]["message"]
    # what never went out may go: the unsent revision, then a document, which leaves the draft that listed it; files stay
    r = client.delete(f"/api/v1/document-revisions/{ga['current']['id']}", headers=eng)
    assert r.status_code == 200 and [x["code"] for x in r.json()["revisions"]] == ["R0"]
    assert client.delete(f"/api/v1/document-revisions/{rev['id']}", headers=eng).status_code == 409  # the last one stays with its document
    assert client.patch(f"/api/v1/document-revisions/{spare['current']['id']}", headers=eng, json={"note": "Not needed"}).status_code == 200
    assert client.delete(f"/api/v1/documents/{spare['id']}", headers=team["viewer"]).status_code == 403
    assert client.delete(f"/api/v1/documents/{spare['id']}", headers=eng).status_code == 204
    assert [i["number"] for i in client.get(f"/api/v1/transmittals/{draft['id']}", headers=eng).json()["items"]] == ["SC-2026-014-DWG-001"]
    names = {f["name"] for f in client.get(f"/api/v1/projects/{project['id']}/files", headers=eng).json()["items"]}
    assert {"Spare.pdf", "GA R1.pdf"} <= names
    # a file no revision keeps any longer may be deleted; a draft transmittal may be deleted
    spare_file = next(f for f in client.get(f"/api/v1/projects/{project['id']}/files", headers=eng).json()["items"] if f["name"] == "Spare.pdf")
    assert client.delete(f"/api/v1/files/{spare_file['id']}", headers=eng).status_code == 204
    assert client.delete(f"/api/v1/transmittals/{draft['id']}", headers=eng).status_code == 204


def test_another_organisation_finds_nothing(client, team, project):
    eng = team["engineer"]
    doc = _register(client, eng, project, _file(client, eng, project)["id"]).json()
    t = _transmittal(client, eng, project, [{"document_id": doc["id"]}]).json()
    other = register(client, "owner@konkan.example", "Konkan Structures", "Kiran Owner")
    mine = client.post("/api/v1/projects", headers=other, json={"code": "KS-1", "name": "Godown", "client": "", "state": "Maharashtra",
                                                                "project_type": "building"}).json()
    for method, url, body in [("GET", f"/api/v1/documents/{doc['id']}", None), ("PATCH", f"/api/v1/documents/{doc['id']}", {"title": "x"}),
                              ("DELETE", f"/api/v1/documents/{doc['id']}", None),
                              ("PATCH", f"/api/v1/document-revisions/{doc['current']['id']}", {"note": "x"}),
                              ("DELETE", f"/api/v1/document-revisions/{doc['current']['id']}", None),
                              ("GET", f"/api/v1/transmittals/{t['id']}", None), ("POST", f"/api/v1/transmittals/{t['id']}/issue", None),
                              ("GET", f"/api/v1/transmittals/{t['id']}/transmittal.pdf", None),
                              ("GET", f"/api/v1/projects/{project['id']}/documents", None),
                              ("GET", f"/api/v1/projects/{project['id']}/documents/register.pdf", None)]:
        r = client.request(method, url, headers=other, json=body)
        assert r.status_code == 404, (method, url, r.status_code)
    # their own register cannot take this organisation's file, design or documents
    assert _register(client, other, mine, doc["current"]["file"]["id"]).json()["error"]["message"] == "File not found."
    r = _transmittal(client, other, mine, [{"document_id": doc["id"]}])
    assert r.status_code == 422 and "not in this project's register" in r.json()["error"]["message"]


def test_the_register_prints_and_opens_as_a_workbook(client, team, project):
    eng = team["engineer"]
    ga = _register(client, eng, project, _file(client, eng, project)["id"]).json()
    ga = _revise(client, eng, ga, _file(client, eng, project, name="GA R1.pdf", data=PDF + b"% r1")["id"], note="Grid C moved").json()
    t = _transmittal(client, eng, project, [{"document_id": ga["id"], "copies": 2}]).json()
    client.post(f"/api/v1/transmittals/{t['id']}/issue", headers=eng)
    pdf = client.get(f"/api/v1/projects/{project['id']}/documents/register.pdf", headers=team["viewer"])
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF") and "SC-2026-014_document_register.pdf" in pdf.headers["content-disposition"]
    xlsx = client.get(f"/api/v1/projects/{project['id']}/documents/register.xlsx", headers=team["viewer"])
    wb = load_workbook(io.BytesIO(xlsx.content))
    assert wb.sheetnames == ["Register", "Revisions", "Transmittals"]
    reg = [[c.value for c in row] for row in wb["Register"].iter_rows(min_row=6, max_col=7)]
    assert reg == [["SC-2026-014-DWG-001", "General arrangement, ground floor", "Drawing", "R1", "For approval", reg[0][5], "SC-2026-014-TR-001"]]
    revs = [[c.value for c in row] for row in wb["Revisions"].iter_rows(min_row=2, max_col=7)]
    assert [(r[2], r[3], r[6]) for r in revs] == [("R0", "superseded", None), ("R1", "yes", "Grid C moved")]
    trs = [[c.value for c in row] for row in wb["Transmittals"].iter_rows(min_row=2)]
    assert trs[0][0] == "SC-2026-014-TR-001" and trs[0][6] == "SC-2026-014-DWG-001 R1"
    # an empty register prints too
    empty = client.post("/api/v1/projects", headers=team["owner"], json={"code": "SC-2026-016", "name": "Shed", "client": "", "state": "Gujarat",
                                                                         "project_type": "building"}).json()
    assert client.get(f"/api/v1/projects/{empty['id']}/documents/register.pdf", headers=eng).status_code == 200
    assert client.get(f"/api/v1/projects/{empty['id']}/documents/register.xlsx", headers=eng).status_code == 200


def test_a_deleted_project_takes_its_register_and_transmittals(client, team, project, file_store):
    eng = team["engineer"]
    ga = _register(client, eng, project, _file(client, eng, project)["id"]).json()
    _revise(client, eng, ga, design_id=_beam(client, eng, project)["id"])
    t = _transmittal(client, eng, project, [{"document_id": ga["id"]}]).json()
    client.post(f"/api/v1/transmittals/{t['id']}/issue", headers=eng)
    _transmittal(client, eng, project, [{"document_id": ga["id"]}])
    assert client.delete(f"/api/v1/projects/{project['id']}", headers=team["owner"]).status_code == 204
    with Session(get_engine()) as s:
        for model in (Document, DocumentRevision, Transmittal, TransmittalItem):
            assert s.scalar(select(func.count()).select_from(model)) == 0, model.__tablename__
    assert not [p for p in file_store.root.rglob("*") if p.is_file()]  # the revisions' files left the store with the project


def test_the_register_travels_in_the_project_archive(client, team, project):
    eng = team["engineer"]
    beam = _beam(client, eng, project)
    ga = _register(client, eng, project, _file(client, eng, project)["id"]).json()
    ga = _revise(client, eng, ga, _file(client, eng, project, name="GA R1.pdf", data=PDF + b"% r1")["id"], note="Grid C moved").json()
    cal = _register(client, eng, project, design_id=beam["id"], kind="calculation", title="Beam B1").json()
    t = _transmittal(client, eng, project, [{"document_id": ga["id"], "copies": 2}, {"document_id": cal["id"]}]).json()
    client.post(f"/api/v1/transmittals/{t['id']}/issue", headers=eng)
    client.post(f"/api/v1/transmittals/{t['id']}/receipt", headers=eng, json={"received_by": "S. Patel", "received_on": date.today().isoformat()})
    _transmittal(client, eng, project, [{"document_id": cal["id"]}], purpose="for_comments")
    archive = client.get(f"/api/v1/projects/{project['id']}/export", headers=team["viewer"]).json()
    assert [(d["number"], [r["code"] for r in d["revisions"]]) for d in archive["documents"]] == [("SC-2026-014-DWG-001", ["R0", "R1"]),
                                                                                                    ("SC-2026-014-CAL-001", ["R0"])]
    assert [(x["reference"], x["status"]) for x in archive["transmittals"]] == [("SC-2026-014-TR-001", "issued"), ("SC-2026-014-TR-002", "draft")]
    # without the files, the register stays behind with them
    bare = client.get(f"/api/v1/projects/{project['id']}/export", headers=team["viewer"], params={"files": "false"}).json()
    assert bare["files"] == bare["documents"] == bare["transmittals"] == []

    other = register(client, "owner@konkan.example", "Konkan Structures", "Kiran Owner")
    r = client.post("/api/v1/projects/import", headers=other, json=archive)
    assert r.status_code == 201, r.text
    assert (r.json()["documents"], r.json()["transmittals"]) == (2, 2)
    pid = r.json()["project"]["id"]
    reg = client.get(f"/api/v1/projects/{pid}/documents", headers=other).json()["items"]
    assert [(d["number"], d["current"]["code"], d["sent"]) for d in reg] == [("SC-2026-014-CAL-001", "R0", True), ("SC-2026-014-DWG-001", "R1", True)]
    new_files = {f["id"]: f for f in client.get(f"/api/v1/projects/{pid}/files", headers=other).json()["items"]}
    for d in reg:  # each revision keeps its file, now the new project's, whole
        for rev in d["revisions"]:
            assert rev["file"]["id"] in new_files and new_files[rev["file"]["id"]]["sha256"] == rev["file"]["sha256"]
    new_beam = client.get(f"/api/v1/projects/{pid}/designs", headers=other).json()[0]
    assert reg[0]["current"]["source"]["design_id"] == new_beam["id"]  # the calculation follows its design
    ts = client.get(f"/api/v1/projects/{pid}/transmittals", headers=other).json()
    issued = client.get(f"/api/v1/transmittals/{ts[1]['id']}", headers=other).json()
    assert (issued["reference"], issued["status"], issued["received_by"]) == ("SC-2026-014-TR-001", "issued", "S. Patel")
    assert [(i["number"], i["code"], i["copies"]) for i in issued["items"]] == [("SC-2026-014-DWG-001", "R1", 2), ("SC-2026-014-CAL-001", "R0", 0)]
    assert {i["file"]["id"] for i in issued["items"]} <= set(new_files) and {i["document_id"] for i in issued["items"]} == {d["id"] for d in reg}
    assert client.get(f"/api/v1/transmittals/{ts[1]['id']}/transmittal.pdf", headers=other).status_code == 200
    # what went out stays as it went out there too
    assert client.delete(f"/api/v1/documents/{reg[1]['id']}", headers=other).status_code == 409

    # an archive whose register does not hold together is refused whole
    for damage in (lambda a: a["documents"][0]["revisions"][0].update(file_ref="nowhere"),
                   lambda a: a["documents"][1].update(number="SC-2026-014-dwg-001"),
                   lambda a: a["documents"][0]["revisions"][1].update(code="R0"),
                   lambda a: a["transmittals"][0]["items"][0].update(revision="R7"),
                   lambda a: a["transmittals"][1]["items"][0].update(document="DWG-404"),
                   lambda a: a["transmittals"][0].update(sent={})):
        bad = json.loads(json.dumps(archive))
        damage(bad)
        r = client.post("/api/v1/projects/import", headers=other, json=bad)
        assert r.status_code == 422 and "altered or damaged" in r.json()["error"]["message"], r.text
    # a register needs document:write to come in
    client.post("/api/v1/users", headers=other, json={"full_name": "Kiran Viewer", "email": "viewer@konkan.example", "role": "viewer", "password": PASSWORD})
    assert client.post("/api/v1/projects/import", headers=login(client, "viewer@konkan.example"), json=archive).status_code == 403
