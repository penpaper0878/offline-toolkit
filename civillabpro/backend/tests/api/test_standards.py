"""Standards library: register, built-in load, clause index, notes, bookmarks, search, resolve, imports, permissions, tenancy."""

from __future__ import annotations

import base64
import io
from datetime import date, timedelta

from app.modules.standards.domain.catalogue import BUILT_IN, status_check_due
from app.modules.standards.domain.cited import CITED
from tests.conftest import register

API = "/api/v1/standards"


def _load(client, headers) -> dict[str, str]:
    r = client.post(f"{API}/load-built-in", headers=headers)
    assert r.status_code == 200, r.text
    return {s["key"]: s["id"] for s in client.get(API, headers=headers).json()}


def _design(client, project, headers, element_type="beam", name="B1"):
    r = client.post(f"/api/v1/projects/{project['id']}/designs", headers=headers, json={"element_type": element_type, "name": name, "inputs": {}})
    assert r.status_code == 201, r.text
    return r.json()


def test_the_built_in_register_loads_once_and_keeps_what_the_organisation_changed(client, team):
    assert client.get(API, headers=team["viewer"]).json() == []
    r = client.post(f"{API}/load-built-in", headers=team["engineer"]).json()
    assert r["added"] == [b.key for b in BUILT_IN] and r["present"] == []
    listed = client.get(API, headers=team["viewer"]).json()
    by_key = {s["key"]: s for s in listed}
    is456 = by_key["IS 456:2000"]
    assert is456["status"] == "current" and is456["reaffirmed"] == 2021 and is456["built_in"] and is456["committee"] == "CED 2"
    assert is456["cited_clauses"] == sum(1 for c in CITED["IS 456:2000"] if c) > 90
    assert [a["no"] for a in is456["amendments"]] == ["1", "2", "3", "4", "5", "6"]
    assert is456["amendments"][-1]["clauses"] == ["Cl. 5.1", "Cl. 17.5", "Cl. 17.6"]
    assert by_key["IS 1200 (Part 2)"]["year"] is None and by_key["IS 875 (Part 1):1987"]["cited_clauses"] == 0
    # in the order of the designations: IS 456 after IS 1200 would be wrong
    assert [s["key"] for s in listed].index("IS 456:2000") < [s["key"] for s in listed].index("IS 875 (Part 1):1987")
    # an edited entry is kept when the register is loaded again
    assert client.patch(f"{API}/{is456['id']}", headers=team["engineer"], json={"notes": "Our copy: library shelf 3."}).status_code == 200
    again = client.post(f"{API}/load-built-in", headers=team["admin"]).json()
    assert again["added"] == [] and len(again["present"]) == len(BUILT_IN)
    assert client.get(f"{API}/{is456['id']}", headers=team["viewer"]).json()["notes"] == "Our copy: library shelf 3."


def test_a_standard_is_added_edited_and_removed(client, team):
    eng = team["engineer"]
    body = {"designation": "is 1893 part 1", "year": 2016, "title": "Criteria for earthquake resistant design of structures, Part 1",
            "status": "current", "amendments": [{"no": "1", "date": "2017", "clauses": ["cl 7.6.2", "Table 9", " "]}]}
    r = client.post(API, headers=eng, json=body)
    assert r.status_code == 201, r.text
    s = r.json()
    assert s["designation"] == "IS 1893 (Part 1)" and s["key"] == "IS 1893 (Part 1):2016" and not s["built_in"]
    assert s["amendments"][0]["clauses"] == ["Cl. 7.6.2", "Table 9"]
    dup = client.post(API, headers=eng, json={**body, "designation": "IS 1893 (Part 1)"})
    assert dup.status_code == 409 and "already in the register" in dup.json()["error"]["message"]
    bad = client.post(API, headers=eng, json={**body, "year": 2002, "amendments": [{"no": "1", "clauses": ["nonsense"]}]})
    assert bad.status_code == 422 and "is not a clause" in bad.text
    r = client.patch(f"{API}/{s['id']}", headers=eng, json={"status": "superseded", "superseded_by": "IS 1893 (Part 1):2025", "checked_on": "2026-12-06"})
    assert r.status_code == 200 and r.json()["status"] == "superseded" and r.json()["checked_on"] == "2026-12-06"
    assert client.patch(f"{API}/{s['id']}", headers=eng, json={"title": None}).status_code == 422
    # another edition of the same designation is its own entry
    assert client.post(API, headers=eng, json={**body, "year": 2025, "amendments": []}).status_code == 201
    assert client.delete(f"{API}/{s['id']}", headers=eng).status_code == 204
    assert client.get(f"{API}/{s['id']}", headers=eng).status_code == 404
    assert [x["key"] for x in client.get(API, headers=eng).json()] == ["IS 1893 (Part 1):2025"]


def test_a_clause_shows_the_engines_and_the_designs_citing_it(client, team, project):
    ids = _load(client, team["engineer"])
    is456 = ids["IS 456:2000"]
    _design(client, project, team["engineer"], "beam", "B1")
    _design(client, project, team["engineer"], "footing", "F1")
    c = client.get(f"{API}/{is456}/clause", headers=team["viewer"], params={"key": "cl 26.5.1.1"}).json()
    assert c["clause"] == "Cl. 26.5.1.1" and c["standard"]["key"] == "IS 456:2000"
    assert {"beam", "continuous_beam", "strap_footing"} <= {e["element_type"] for e in c["cited_by"]}
    assert any(e["element_title"] == "RCC beam" for e in c["cited_by"]) and c["uses"]
    assert [d["name"] for d in c["designs"]] == ["B1"] and c["designs_total"] == 1
    beam = c["designs"][0]
    assert beam["project_code"] == "SC-2026-014" and beam["element_title"] == "RCC beam"
    assert {"(a)", "(b)"} <= set(beam["details"]) and any("tension steel" in t.lower() for t in beam["titles"])
    # punching shear is the footing's alone
    c = client.get(f"{API}/{is456}/clause", headers=team["viewer"], params={"key": "Cl. 31.6.3.1"}).json()
    assert [d["name"] for d in c["designs"]] == ["F1"]
    # Cl. 26.2.1 is also cited without its "Cl." ("Cl. 26.2.3.1, 26.2.1"), and Cl. 26.2.1.1 is another clause
    c = client.get(f"{API}/{is456}/clause", headers=team["viewer"], params={"key": "Cl. 26.2.1"}).json()
    assert {d["name"] for d in c["designs"]} == {"B1", "F1"}
    # the standard as a whole: every design
    c = client.get(f"{API}/{is456}/clause", headers=team["viewer"]).json()
    assert c["clause"] == "" and c["designs_total"] == 2
    # a clause no engine cites, amended by No. 6
    c = client.get(f"{API}/{is456}/clause", headers=team["viewer"], params={"key": "Cl. 17.5"}).json()
    assert c["cited_by"] == [] and c["designs"] == [] and [a["no"] for a in c["amended_by"]] == ["6"]
    assert client.get(f"{API}/{is456}/clause", headers=team["viewer"], params={"key": "the lot"}).status_code == 422
    detail = client.get(f"{API}/{is456}", headers=team["viewer"]).json()
    rows = {r["clause"]: r for r in detail["clauses"]}
    assert rows["Cl. 26.5.1.1"]["elements"][:2] == ["beam", "continuous_beam"] and rows["Cl. 17.5"]["amended_by"] == ["6"]
    keys = [r["clause"] for r in detail["clauses"]]
    assert keys.index("Cl. 26.2.1") < keys.index("Cl. 26.10.1") if "Cl. 26.10.1" in keys else True
    assert keys.index("Cl. 40.4") < keys.index("Table 5") < keys.index("Annex G-1.1")


def test_clause_entries_notes_and_bookmarks(client, team):
    ids = _load(client, team["engineer"])
    is456 = ids["IS 456:2000"]
    url = f"{API}/{is456}/clause"
    entry = {"title": "Minimum and maximum tension steel in beams", "summary": "Our design guide: see section 4.2."}
    assert client.put(url, headers=team["reviewer"], params={"key": "Cl. 26.5.1.1"}, json=entry).status_code == 403
    r = client.put(url, headers=team["engineer"], params={"key": "Cl. 26.5.1.1"}, json=entry)
    assert r.status_code == 200 and r.json()["title"] == entry["title"] and r.json()["updated_by_name"] == "Engineer User"
    # notes: reviewers and engineers write them; viewers read them
    note = {"clause": "Cl. 26.5.1.1", "body": "Check the web width, not the flange, for T beams."}
    assert client.post(f"{API}/{is456}/notes", headers=team["viewer"], json=note).status_code == 403
    r = client.post(f"{API}/{is456}/notes", headers=team["reviewer"], json=note)
    assert r.status_code == 201 and r.json()["mine"] and r.json()["author_name"] == "Reviewer User"
    nid = r.json()["id"]
    seen = client.get(url, headers=team["viewer"], params={"key": "Cl. 26.5.1.1"}).json()
    assert [n["body"] for n in seen["notes"]] == [note["body"]] and not seen["notes"][0]["mine"]
    assert client.patch(f"{API}/notes/{nid}", headers=team["engineer"], json={"body": "Changed"}).status_code == 403
    assert client.patch(f"{API}/notes/{nid}", headers=team["reviewer"], json={"body": "Web width for T and L beams."}).json()["body"] == \
        "Web width for T and L beams."
    other = client.post(f"{API}/{is456}/notes", headers=team["engineer"], json={"body": "On the whole code: amendment 6 checked."}).json()
    assert other["clause"] == ""
    assert client.delete(f"{API}/notes/{other['id']}", headers=team["reviewer"]).status_code == 403  # not the author, not a keeper
    assert client.delete(f"{API}/notes/{nid}", headers=team["engineer"]).status_code == 204  # one who keeps the register may
    rows = {r["clause"]: r for r in client.get(f"{API}/{is456}", headers=team["viewer"]).json()["clauses"]}
    assert rows["Cl. 26.5.1.1"]["title"] == entry["title"] and rows["Cl. 26.5.1.1"]["has_summary"] and rows["Cl. 26.5.1.1"]["note_count"] == 0
    # bookmarks are each reader's own
    r = client.put(f"{API}/{is456}/bookmark", headers=team["viewer"], params={"key": "cl 26.5.1.1"}, json={"note": "for the hall beams"})
    assert r.status_code == 200 and r.json()["clause"] == "Cl. 26.5.1.1" and r.json()["clause_title"] == entry["title"]
    client.put(f"{API}/{is456}/bookmark", headers=team["viewer"], json={})  # the standard itself
    client.put(f"{API}/{ids['SP 16:1980']}/bookmark", headers=team["viewer"], params={"key": "Cl. 2.3.2"}, json={})
    mine = client.get(f"{API}/bookmarks", headers=team["viewer"]).json()
    assert [(b["standard"], b["clause"]) for b in mine] == [("IS 456:2000", ""), ("IS 456:2000", "Cl. 26.5.1.1"), ("SP 16:1980", "Cl. 2.3.2")]
    assert client.get(f"{API}/bookmarks", headers=team["engineer"]).json() == []
    detail = client.get(f"{API}/{is456}", headers=team["viewer"]).json()
    assert detail["bookmarked"] and {r["clause"]: r for r in detail["clauses"]}["Cl. 26.5.1.1"]["bookmarked"]
    assert client.get(url, headers=team["viewer"], params={"key": "Cl. 26.5.1.1"}).json()["bookmark"]["note"] == "for the hall beams"
    assert client.delete(f"{API}/{is456}/bookmark", headers=team["viewer"], params={"key": "Cl. 26.5.1.1"}).status_code == 204
    assert len(client.get(f"{API}/bookmarks", headers=team["viewer"]).json()) == 2
    # an empty entry removes it
    client.put(url, headers=team["engineer"], params={"key": "Cl. 26.5.1.1"}, json={"title": "", "summary": " "})
    assert client.get(url, headers=team["viewer"], params={"key": "Cl. 26.5.1.1"}).json()["title"] == ""
    # removing a standard removes its notes and everyone's bookmarks of it
    assert client.delete(f"{API}/{is456}", headers=team["engineer"]).status_code == 204
    assert [b["standard"] for b in client.get(f"{API}/bookmarks", headers=team["viewer"]).json()] == ["SP 16:1980"]


def test_search_finds_standards_entries_notes_and_the_engines_uses(client, team):
    ids = _load(client, team["engineer"])
    is456 = ids["IS 456:2000"]
    client.put(f"{API}/{is456}/clause", headers=team["engineer"], params={"key": "Cl. 26.4.2.2"},
               json={"title": "Nominal cover to footings", "summary": "Office practice: 75 mm on blinding."})
    client.post(f"{API}/{is456}/notes", headers=team["reviewer"], json={"clause": "Cl. 34.4", "body": "Bearing: confirm the pedestal grade."})

    def search(q):
        r = client.get(f"{API}/search", headers=team["viewer"], params={"q": q})
        assert r.status_code == 200, r.text
        return [(h["standard"], h["clause"], h["found_in"]) for h in r.json()["hits"]]

    assert search("Cl. 26.5.1.1")[0] == ("IS 456:2000", "Cl. 26.5.1.1", "clause")
    assert search("IS 456:2000, Cl. 17.5")[0] == ("IS 456:2000", "Cl. 17.5", "clause")
    assert ("IS 456:2000", "Cl. 26.4.2.2", "clause") in search("blinding")
    assert ("IS 456:2000", "Cl. 34.4", "note") in search("pedestal grade")
    assert ("IS 875 (Part 1):1987", "", "standard") in search("dead loads")
    assert ("IS 456:2000", "Cl. 26.5.1.1", "engines") in search("minimum tension steel")
    assert ("IS 456:2000", "Cl. 31.6.3.1", "engines") in search("punching")
    assert search("zzzz nothing") == []


def test_resolve_finds_the_cited_clauses_in_the_register(client, team):
    ids = _load(client, team["engineer"])
    r = client.get(f"{API}/resolve", headers=team["viewer"], params={"ref": "IS 456:2000, Table 16 and Cl. 26.4.2.1(b)"}).json()
    assert [(c["standard"], c["clause"], c["detail"], c["standard_id"]) for c in r["citations"]] == [
        ("IS 456:2000", "Table 16", "", ids["IS 456:2000"]), ("IS 456:2000", "Cl. 26.4.2.1", "(b)", ids["IS 456:2000"])]
    r = client.get(f"{API}/resolve", headers=team["viewer"], params={"ref": "IS 13920:2016, Cl. 6.2.1"}).json()
    assert r["citations"][0]["standard_id"] is None and not r["citations"][0]["built_in"]
    assert client.get(f"{API}/resolve", headers=team["viewer"], params={"ref": "Input"}).json()["citations"] == []
    client.delete(f"{API}/{ids['SP 16:1980']}", headers=team["engineer"])
    r = client.get(f"{API}/resolve", headers=team["viewer"], params={"ref": "SP 16:1980, Cl. 2.3.2"}).json()
    assert r["citations"][0]["standard_id"] is None and r["citations"][0]["built_in"]  # loading the built-in register would add it


def test_the_register_and_a_clause_index_import_from_files_and_export(client, team):
    ids = _load(client, team["engineer"])
    csv = ("Register of standards held in the office\n"
           "Standard,Title,Status,Checked on,Reaffirmed,Notes\n"
           "IS 800:2007,General construction in steel: code of practice,Current,06-12-2026,2017,\n"
           "IS 456:2000,,current,2026-12-01,,\n"
           "IS 1343:2012,Prestressed concrete,Obsolete,,,\n"
           "IS 383:2016,,Current,,,\n"
           "IS 2062:2011,Hot rolled steel,Current,31-02-2026,,\n"
           ",,,,,\n"
           "IS 800:2007,Again,Current,,,\n")
    r = client.post(f"{API}/import", headers=team["engineer"], json={"filename": "register.csv", "content": csv})
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["added"] == ["IS 800:2007"] and res["updated"] == ["IS 456:2000"]
    assert len(res["skipped"]) == 4 and "row 5" in res["skipped"][0] and "Obsolete" in res["skipped"][0]
    assert "IS 383:2016 has no title" in res["skipped"][1] and "is not a date" in res["skipped"][2] and "repeated" in res["skipped"][3]
    by_key = {s["key"]: s for s in client.get(API, headers=team["viewer"]).json()}
    assert by_key["IS 800:2007"]["checked_on"] == "2026-12-06" and by_key["IS 800:2007"]["reaffirmed"] == 2017
    assert by_key["IS 456:2000"]["checked_on"] == "2026-12-01" and by_key["IS 456:2000"]["title"].startswith("Plain and reinforced")
    exported = client.get(f"{API}/export.csv", headers=team["viewer"])
    assert exported.status_code == 200 and "attachment" in exported.headers["content-disposition"]
    text = exported.content.decode("utf-8-sig")
    assert text.splitlines()[0].startswith("Standard,Designation,Year,Title") and "IS 800:2007,IS 800,2007," in text
    # the export reads back: every row updates, none is added
    again = client.post(f"{API}/import", headers=team["engineer"], json={"filename": "register.csv", "content": text}).json()
    assert again["added"] == [] and len(again["updated"]) == len(by_key) and again["skipped"] == []

    # an Excel workbook with designation and year in their own columns
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Designation", "Year", "Title", "Kind"])
    ws.append(["IS 13920", 2016, "Ductile design and detailing of reinforced concrete structures", "Code of practice"])
    ws.append(["IS 10262", 2019.0, "Concrete mix proportioning: guidelines", "Handbook"])
    buf = io.BytesIO()
    wb.save(buf)
    r = client.post(f"{API}/import", headers=team["engineer"], json={"filename": "r.xlsx", "content_base64": base64.b64encode(buf.getvalue()).decode()})
    assert r.json()["added"] == ["IS 13920:2016", "IS 10262:2019"]
    assert client.post(f"{API}/import", headers=team["viewer"], json={"filename": "r.csv", "content": csv}).status_code == 403
    assert client.post(f"{API}/import", headers=team["engineer"], json={"filename": "r.csv", "content": "a,b\n1,2\n"}).status_code == 422

    # the clause index of a standard
    clauses = ("Clause,Title,Summary\n"
               "26.5.1.1,Tension reinforcement in beams,\n"
               "cl 26.5.1.2,Compression reinforcement in beams,Our note on 0.04 b D.\n"
               "Table 19,Design shear strength of concrete,\n"
               "nonsense,Title,\n"
               "Cl. 26.5.1.1,Again,\n"
               "Cl. 40.1,,\n")
    r = client.post(f"{API}/{ids['IS 456:2000']}/clauses/import", headers=team["engineer"], json={"filename": "c.csv", "content": clauses}).json()
    assert r["added"] == ["Cl. 26.5.1.1", "Cl. 26.5.1.2", "Table 19"] and len(r["skipped"]) == 3
    rows = {x["clause"]: x for x in client.get(f"{API}/{ids['IS 456:2000']}", headers=team["viewer"]).json()["clauses"]}
    assert rows["Cl. 26.5.1.2"]["title"] == "Compression reinforcement in beams" and rows["Cl. 26.5.1.2"]["elements"] == []
    out = client.get(f"{API}/{ids['IS 456:2000']}/clauses/export.csv", headers=team["viewer"])
    assert 'filename="clauses-IS-456-2000.csv"' in out.headers["content-disposition"]
    assert out.content.decode("utf-8-sig").splitlines()[1:] == [
        "Cl. 26.5.1.1,Tension reinforcement in beams,", "Cl. 26.5.1.2,Compression reinforcement in beams,Our note on 0.04 b D.",
        "Table 19,Design shear strength of concrete,"]


def test_amendments_import_and_export_one_a_row(client, team):
    """STD-006: the amendments of the register's standards in a file of their own, read by the same import."""
    ids = _load(client, team["engineer"])
    exported = client.get(f"{API}/amendments/export.csv", headers=team["viewer"])
    assert exported.status_code == 200 and 'filename="amendments-of-standards.csv"' in exported.headers["content-disposition"]
    lines = exported.content.decode("utf-8-sig").splitlines()
    assert lines[0] == "Standard,Amendment,Date,Changes,Clauses"
    assert lines[1] == "IS 456:2000,1,,," and lines[6].startswith('IS 456:2000,6,April 2024 (published August 2024),"Cement references')
    assert lines[6].endswith(',Cl. 5.1; Cl. 17.5; Cl. 17.6') and len(lines) == 7
    # the export reads back: every amendment updates, none is added
    again = client.post(f"{API}/import", headers=team["engineer"], json={"filename": "a.csv", "content": "\n".join(lines)}).json()
    assert again["added"] == [] and again["updated"] == [f"IS 456:2000 Amendment {n}" for n in range(1, 7)] and again["skipped"] == []

    csv = ("Amendments to the codes we hold\n"
           "Standard,Amd No.,Dated,What it changes,Clauses affected\n"
           "IS 456:2000,Amendment No. 7,January 2027,Our note on a later amendment,\"Cl. 26.5.1.1; Table 19, 40.1\"\n"
           "IS 456:2000,No. 2,,Second amendment: our summary,\n"
           "IS 456:2000,Amd 10,,,\n"
           "IS 1786:2008,1,March 2012,,\n"
           "IS 800:2007,1,,,\n"
           "IS 456:2000,the latest,,,\n"
           "IS 456:2000,8,,,the cement clause\n"
           "IS 456:2000,7,,Again,\n"
           ",,,,\n"
           ",3,,,\n")
    r = client.post(f"{API}/import", headers=team["engineer"], json={"filename": "amendments.csv", "content": csv})
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["added"] == ["IS 456:2000 Amendment 7", "IS 456:2000 Amendment 10", "IS 1786:2008 Amendment 1"]
    assert res["updated"] == ["IS 456:2000 Amendment 2"]
    assert res["skipped"] == [
        "row 7: IS 800:2007 is not in the register; import or add it first",
        "row 8: the amendment 'the latest' is not a number (6, No. 6, Amd 6)",
        "row 9: 'the cement clause' is not a clause (Cl. 17.5, Table 19, Annex D)",
        "row 10: IS 456:2000 Amendment 7 repeated",
        "row 12: no standard",
    ]
    is456 = client.get(f"{API}/{ids['IS 456:2000']}", headers=team["viewer"]).json()
    amendments = {a["no"]: a for a in is456["amendments"]}
    assert list(amendments) == ["1", "2", "3", "4", "5", "6", "7", "10"]  # in the order of their numbers
    assert amendments["7"] == {"no": "7", "date": "January 2027", "note": "Our note on a later amendment", "clauses": ["Cl. 26.5.1.1", "Table 19", "Cl. 40.1"]}
    assert amendments["2"]["note"] == "Second amendment: our summary"
    assert amendments["6"]["clauses"] == ["Cl. 5.1", "Cl. 17.5", "Cl. 17.6"]  # untouched
    # the clause index shows the amendment touching a clause
    clause = client.get(f"{API}/{ids['IS 456:2000']}/clause", params={"key": "Cl. 26.5.1.1"}, headers=team["viewer"]).json()
    assert [a["no"] for a in clause["amended_by"]] == ["7"]
    log = client.get("/api/v1/users/audit", headers=team["owner"]).json()
    assert any(e["summary"] == "Amendments imported from amendments.csv: 3 added, 1 updated" for e in log)

    # an empty cell keeps what is there; nothing read is an error
    keep = client.post(f"{API}/import", headers=team["engineer"], json={"filename": "a.csv", "content": "Standard,Amendment,Date\nIS 456:2000,7,\n"})
    assert keep.json()["updated"] == ["IS 456:2000 Amendment 7"]
    assert {a["no"]: a for a in client.get(f"{API}/{ids['IS 456:2000']}", headers=team["viewer"]).json()["amendments"]}["7"]["date"] == "January 2027"
    bad = client.post(f"{API}/import", headers=team["engineer"], json={"filename": "a.csv", "content": "Standard,Amendment\nIS 9999:2001,1\n"})
    assert bad.status_code == 422 and "No amendment was read from the file (row 2: IS 9999:2001 is not in the register" in bad.json()["error"]["message"]
    assert client.post(f"{API}/import", headers=team["viewer"], json={"filename": "a.csv", "content": csv}).status_code == 403

    # another organisation's register is its own: the same file finds none of these standards there
    other = register(client, email="owner@other.example", org="Other Consultants")
    assert client.post(f"{API}/import", headers=other, json={"filename": "a.csv", "content": csv}).status_code == 422
    assert client.get(f"{API}/amendments/export.csv", headers=other).content.decode("utf-8-sig").splitlines() == ["Standard,Amendment,Date,Changes,Clauses"]


def test_a_status_checked_over_a_year_ago_is_due_again(client, team):
    """STD-007: each standard says whether its status wants checking again, on the register and on its page."""
    ids = _load(client, team["engineer"])
    by_key = {s["key"]: s for s in client.get(API, headers=team["viewer"]).json()}
    is456 = by_key["IS 456:2000"]
    assert is456["checked_on"] == "2026-11-16"  # the built-in register's one confirmed status, dated
    assert is456["check_due"] is status_check_due("current", date(2026, 11, 16), date.today())
    assert not any(s["check_due"] for k, s in by_key.items() if k != "IS 456:2000")  # the rest say "not checked"

    url = f"{API}/{ids['IS 456:2000']}"
    today = date.today()
    for checked_on, due in ((today - timedelta(days=400), True), (today, False), (None, True)):
        r = client.patch(url, headers=team["engineer"], json={"checked_on": checked_on.isoformat() if checked_on else None})
        assert r.status_code == 200 and r.json()["check_due"] is due, (checked_on, r.json())
        assert client.get(url, headers=team["viewer"]).json()["check_due"] is due
    r = client.patch(url, headers=team["engineer"], json={"status": "superseded", "superseded_by": "IS 456:2026"})
    assert r.json()["check_due"] is False  # a superseded edition is not checked again


def test_permissions_on_the_register(client, team):
    assert client.post(f"{API}/load-built-in", headers=team["viewer"]).status_code == 403
    assert client.post(f"{API}/load-built-in", headers=team["reviewer"]).status_code == 403
    body = {"designation": "IS 800", "year": 2007, "title": "General construction in steel"}
    assert client.post(API, headers=team["reviewer"], json=body).status_code == 403
    sid = client.post(API, headers=team["admin"], json=body).json()["id"]
    assert client.patch(f"{API}/{sid}", headers=team["viewer"], json={"status": "current"}).status_code == 403
    assert client.delete(f"{API}/{sid}", headers=team["reviewer"]).status_code == 403
    assert client.get(f"{API}/{sid}", headers=team["viewer"]).status_code == 200


def test_another_organisation_sees_nothing_of_the_library(client, team, project):
    ids = _load(client, team["engineer"])
    is456 = ids["IS 456:2000"]
    _design(client, project, team["engineer"])
    note = client.post(f"{API}/{is456}/notes", headers=team["reviewer"], json={"clause": "Cl. 26.5.1.1", "body": "Sahyadri practice."}).json()
    other = register(client, email="owner@kaveri.example", org="Kaveri Associates", name="Kiran Owner")
    assert client.get(API, headers=other).json() == []
    assert client.get(f"{API}/{is456}", headers=other).status_code == 404
    assert client.get(f"{API}/{is456}/clause", headers=other, params={"key": "Cl. 26.5.1.1"}).status_code == 404
    assert client.post(f"{API}/{is456}/notes", headers=other, json={"body": "x"}).status_code == 404
    assert client.put(f"{API}/{is456}/bookmark", headers=other, json={}).status_code == 404
    assert client.patch(f"{API}/notes/{note['id']}", headers=other, json={"body": "x"}).status_code == 404
    assert client.delete(f"{API}/notes/{note['id']}", headers=other).status_code == 404
    assert client.get(f"{API}/search", headers=other, params={"q": "Sahyadri"}).json()["hits"] == []
    assert client.get(f"{API}/resolve", headers=other, params={"ref": "IS 456:2000, Cl. 26.5.1.1"}).json()["citations"][0]["standard_id"] is None
    # their own copy of the register sees only their own designs (none)
    theirs = _load(client, other)
    c = client.get(f"{API}/{theirs['IS 456:2000']}/clause", headers=other, params={"key": "Cl. 26.5.1.1"}).json()
    assert c["designs"] == [] and c["designs_total"] == 0 and c["notes"] == []
