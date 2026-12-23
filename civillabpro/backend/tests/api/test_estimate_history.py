"""An estimate's revision history and the comparative statement of two revisions (EST-008). Figures worked by hand.

R0: a  5.83 cum x 7240 = 42,209.20 (4 x 1.8 x 1.8 x 0.45 = 5.832); b 527.9 kg x 96.75 = 51,074.33 (51,074.325 half up);
    c 18.04 sqm x 45.50 = 820.82; sub-total 94,104.35; contingencies 3 % 2,823.13; total 96,927.48, say 96,927.
R1: a 7.29 cum (five footings) = 52,779.60; b at 98.35 = 51,918.97 (51,918.965); c omitted; d 40 cum x 250 = 10,000.00 added;
    sub-total 114,698.57; contingencies 3 % 3,440.96; work-charged establishment 2 % 2,293.97; total 120,433.50, say 120,434.
Items: excess 10,570.40 + 844.64 + 10,000.00 = 21,415.04, saving 820.82; net 20,594.22, the change of the sub-total.
The figure carried rises by 23,507: 24.25 percent of 96,927.
"""

import json

import pytest

from tests.conftest import register

MEASURE = {"description": "Footings", "nos": 4, "length": 1.8, "breadth": 1.8, "depth": 0.45}
R0 = {"items": [
    {"id": "a", "description": "Cement concrete M20 in footings", "unit": "cum", "rate": 7240.0, "quantity_mode": "measured", "measurements": [MEASURE]},
    {"id": "b", "description": "Steel reinforcement", "unit": "kg", "rate": 96.75, "quantity_mode": "direct", "quantity": 527.9},
    {"id": "c", "description": "Anti-termite treatment", "unit": "sqm", "rate": 45.5, "quantity_mode": "direct", "quantity": 18.04}],
    "additions": [{"label": "Contingencies", "pct": 3}]}
R1 = {"items": [
    {**R0["items"][0], "measurements": [{**MEASURE, "nos": 5}]},
    {**R0["items"][1], "rate": 98.35},
    {"id": "d", "description": "Excavation in foundations", "unit": "m3", "rate": 250.0, "quantity_mode": "direct", "quantity": 40}],
    "additions": [{"label": "Contingencies", "pct": 3}, {"label": "Work-charged establishment", "pct": 2}]}


def _put(client, headers, est, doc, notes=""):
    r = client.put(f"/api/v1/estimates/{est['id']}", headers=headers, json={"title": "Foundations", "notes": notes, "doc": doc})
    assert r.status_code == 200, r.text
    return r.json()


def _two_revisions(client, team, project):
    est = client.post(f"/api/v1/projects/{project['id']}/estimates", headers=team["engineer"], json={"title": "Foundations"}).json()
    r0 = _put(client, team["engineer"], est, R0, "Sanctioned estimate.")
    assert r0["result"]["abstract"]["rounded"] == 96927
    assert client.post(f"/api/v1/estimates/{est['id']}/issue", headers=team["reviewer"]).status_code == 200
    assert client.post(f"/api/v1/estimates/{est['id']}/revise", headers=team["engineer"]).status_code == 200
    r1 = _put(client, team["engineer"], est, R1, "Revised: a fifth footing; steel at the new rate.")
    assert r1["result"]["abstract"]["rounded"] == 120434
    return est


def test_history_and_comparative_statement(client, team, project):
    est = _two_revisions(client, team, project)
    url = f"/api/v1/estimates/{est['id']}"
    h = client.get(f"{url}/history", headers=team["viewer"]).json()
    assert [(r["revision"], r["status"], r["current"], r["total"], r["item_count"]) for r in h["revisions"]] == \
        [(1, "draft", True, 120434, 3), (0, "issued", False, 96927, 3)]
    assert h["revisions"][1]["issued_by_name"] == "Reviewer User" and h["revisions"][1]["notes"] == "Sanctioned estimate." and h["not_kept"] == []

    c = client.get(f"{url}/compare", headers=team["viewer"], params={"a": 0, "b": 1}).json()
    assert (c["status_a"], c["status_b"], c["counts"]) == ("issued", "draft", {"added": 1, "omitted": 1, "changed": 2, "unchanged": 0})
    got = {ln["item_id"]: ln for ln in c["lines"]}
    assert [ln["item_id"] for ln in c["lines"]] == ["a", "b", "d", "c"]  # the revision's order, then what it omits
    assert (got["a"]["kind"], got["a"]["quantity_change"], got["a"]["rate_change"], got["a"]["excess"]) == ("changed", pytest.approx(1.46), 0, 10570.4)
    assert (got["b"]["quantity_change"], got["b"]["rate_change"], got["b"]["excess"]) == (0, pytest.approx(1.6), 844.64)
    assert (got["d"]["kind"], got["d"]["a"], got["d"]["excess"]) == ("added", None, 10000)
    assert (got["c"]["kind"], got["c"]["b"], got["c"]["saving"], got["c"]["no"]) == ("omitted", None, 820.82, "3")
    assert (c["excess"], c["saving"]) == (21415.04, 820.82)
    ab = {x["label"]: x for x in c["abstract"]}
    assert (ab["Sub-total"]["a"], ab["Sub-total"]["b"], ab["Sub-total"]["excess"]) == (94104.35, 114698.57, 20594.22)
    assert (ab["Contingencies"]["a"], ab["Contingencies"]["b"], ab["Contingencies"]["excess"]) == (2823.13, 3440.96, 617.83)
    assert (ab["Work-charged establishment"]["a"], ab["Work-charged establishment"]["b"]) == (None, 2293.97)
    assert (ab["Total"]["a"], ab["Total"]["b"]) == (96927.48, 120433.5)
    assert (c["change"], c["change_pct"]) == (23507, 24.25)
    back = client.get(f"{url}/compare", headers=team["viewer"], params={"a": 1, "b": 0}).json()  # the other way: excess and saving swap
    assert (back["excess"], back["saving"], back["change"]) == (820.82, 21415.04, -23507)

    # issuing R1 records it; the comparison stands as it was
    assert client.post(f"{url}/issue", headers=team["reviewer"]).status_code == 200
    h = client.get(f"{url}/history", headers=team["viewer"]).json()
    assert [(r["revision"], r["status"], r["current"]) for r in h["revisions"]] == [(1, "issued", True), (0, "issued", False)]
    again = client.get(f"{url}/compare", headers=team["viewer"], params={"a": 0, "b": 1}).json()
    assert {k: again[k] for k in ("lines", "abstract", "change")} == {k: c[k] for k in ("lines", "abstract", "change")} and again["status_b"] == "issued"

    # documents: the comparative statement, and R0 printed as it was issued
    pdf = client.get(f"{url}/compare.pdf", headers=team["viewer"], params={"a": 0, "b": 1})
    assert pdf.content.startswith(b"%PDF-") and 'filename="comparison_Foundations_R0_R1.pdf"' in pdf.headers["content-disposition"]
    old = client.get(f"{url}/revisions/0/estimate.pdf", headers=team["viewer"])
    assert old.content.startswith(b"%PDF-") and 'filename="estimate_Foundations_R0.pdf"' in old.headers["content-disposition"]

    # what is refused
    assert client.get(f"{url}/compare", headers=team["viewer"], params={"a": 1, "b": 1}).status_code == 422
    assert client.get(f"{url}/compare", headers=team["viewer"], params={"a": 0, "b": 7}).status_code == 404
    assert client.get(f"{url}/revisions/5/estimate.pdf", headers=team["viewer"]).status_code == 404
    client.post(f"{url}/revise", headers=team["engineer"])
    assert client.delete(url, headers=team["engineer"]).status_code == 409  # a revised draft keeps its issued revisions
    other = register(client, "o@other.example", "Other", "Other Owner")
    for path in ("/history", "/compare?a=0&b=1", "/compare.pdf?a=0&b=1", "/revisions/0/estimate.pdf"):
        assert client.get(f"{url}{path}", headers=other).status_code == 404, path
    log = [x["action"] for x in client.get("/api/v1/users/audit", headers=team["owner"]).json()]
    assert log.count("estimate.issued") == 2


def test_an_estimate_issued_before_the_history_was_kept(client, team, project):
    """An archive from an earlier version carries no revisions: the current issued revision is recorded when it is revised; the
    earlier ones are reported as not kept."""
    est = _two_revisions(client, team, project)
    assert client.post(f"/api/v1/estimates/{est['id']}/issue", headers=team["reviewer"]).status_code == 200
    archive = client.get(f"/api/v1/projects/{project['id']}/export", headers=team["viewer"]).json()
    for e in archive["estimates"]:
        e.pop("revisions")
    other = register(client, "o@other.example", "Other", "Other Owner")
    pid = client.post("/api/v1/projects/import", headers=other, json=archive).json()["project"]["id"]
    (e,) = client.get(f"/api/v1/projects/{pid}/estimates", headers=other).json()
    url = f"/api/v1/estimates/{e['id']}"
    h = client.get(f"{url}/history", headers=other).json()
    assert [(r["revision"], r["status"], r["current"]) for r in h["revisions"]] == [(1, "issued", True)] and h["not_kept"] == [0]
    r = client.get(f"{url}/compare", headers=other, params={"a": 0, "b": 1})
    assert r.status_code == 404 and "before its history was kept" in r.json()["error"]["message"]
    assert client.post(f"{url}/revise", headers=other).status_code == 200
    h = client.get(f"{url}/history", headers=other).json()
    assert [(r["revision"], r["status"], r["total"]) for r in h["revisions"]] == [(2, "draft", 120434), (1, "issued", 120434)]
    c = client.get(f"{url}/compare", headers=other, params={"a": 1, "b": 2}).json()
    assert c["counts"] == {"added": 0, "omitted": 0, "changed": 0, "unchanged": 3} and c["change"] == 0 and c["change_pct"] == 0


def test_revisions_travel_with_the_project(client, team, project):
    est = _two_revisions(client, team, project)
    archive = client.get(f"/api/v1/projects/{project['id']}/export", headers=team["viewer"]).json()
    (rec,) = archive["estimates"][0]["revisions"]
    assert (rec["revision"], rec["issued_by_name"], rec["result"]["abstract"]["rounded"]) == (0, "Reviewer User", 96927)
    other = register(client, "o@other.example", "Other", "Other Owner")
    pid = client.post("/api/v1/projects/import", headers=other, json=archive).json()["project"]["id"]
    (e,) = client.get(f"/api/v1/projects/{pid}/estimates", headers=other).json()
    mine = client.get(f"/api/v1/estimates/{est['id']}/compare", headers=team["viewer"], params={"a": 0, "b": 1}).json()
    theirs = client.get(f"/api/v1/estimates/{e['id']}/compare", headers=other, params={"a": 0, "b": 1}).json()
    assert {k: theirs[k] for k in ("lines", "abstract", "change", "counts")} == {k: mine[k] for k in ("lines", "abstract", "change", "counts")}

    for tamper in ("from the future", "twice", "a figure missing", "unreadable items", "current draft recorded"):
        t = json.loads(json.dumps(archive))
        est_t = t["estimates"][0]
        revs = est_t["revisions"]
        if tamper == "from the future":
            revs[0]["revision"] = 3
        elif tamper == "twice":
            revs.append(dict(revs[0]))
        elif tamper == "a figure missing":
            revs[0]["result"]["items"].pop()
        elif tamper == "unreadable items":
            revs[0]["doc"]["items"][0]["rate"] = "a lot"
        else:
            revs[0]["revision"] = 1  # the current revision is a draft: it cannot have been recorded as issued
        r = client.post("/api/v1/projects/import", headers=other, json=t)
        assert r.status_code == 422 and "revisions do not hang together" in r.json()["error"]["message"], tamper


def test_a_reason_against_each_deviation(client, team, project):
    """EST-012 (interpretation 215): each revision records the reasons for its own deviations from the one before; the comparative
    statement shows them, named by their revision when it spans more than one."""
    est = _two_revisions(client, team, project)
    url = f"/api/v1/estimates/{est['id']}"
    r1 = client.get(url, headers=team["viewer"]).json()
    dev = r1["result"]["deviations"]
    assert (dev["against"], dev["without_reason"]) == (0, 4)
    assert [(x["item_id"], x["kind"], x["reason"]) for x in dev["lines"]] == [("a", "changed", None), ("b", "changed", None), ("d", "added", None),
                                                                            ("c", "omitted", None)]
    assert dev["lines"][3]["description"] == "Anti-termite treatment" and dev["lines"][3]["change"] == -820.82
    reasons = {"a": "  A fifth footing on grid C. ", "b": "   ", "c": "Termite treatment by the owner.", "zz": "for no item"}
    seen = client.post(f"{url}/preview", headers=team["engineer"], json={**R1, "reasons": reasons}).json()["deviations"]
    assert [x["reason"] for x in seen["lines"]] == ["A fifth footing on grid C.", None, None, "Termite treatment by the owner."]
    assert seen["without_reason"] == 2
    saved = _put(client, team["engineer"], est, {**R1, "reasons": reasons})
    assert saved["doc"]["reasons"] == {"a": "A fifth footing on grid C.", "c": "Termite treatment by the owner."}  # blank and stray dropped
    c = client.get(f"{url}/compare", headers=team["viewer"], params={"a": 0, "b": 1}).json()
    assert {ln["item_id"]: ln["reason"] for ln in c["lines"]} == {"a": "A fifth footing on grid C.", "b": None, "d": None,
                                                                  "c": "Termite treatment by the owner."}
    assert client.get(f"{url}/compare.pdf", headers=team["viewer"], params={"a": 0, "b": 1}).content.startswith(b"%PDF-")

    # issued without a reason for every change (they print as none recorded); R2 starts with none of its own
    assert client.post(f"{url}/issue", headers=team["reviewer"]).status_code == 200
    assert client.post(f"{url}/revise", headers=team["engineer"]).status_code == 200
    r2 = client.get(url, headers=team["viewer"]).json()
    assert r2["doc"]["reasons"] == {} and r2["result"]["deviations"] == {"against": 1, "lines": [], "without_reason": 0}
    deeper = {**R1, "items": [*R1["items"][:2], {**R1["items"][2], "quantity": 45}], "reasons": {"d": "Deeper excavation at grid C."}}
    assert _put(client, team["engineer"], est, deeper)["result"]["deviations"]["without_reason"] == 0
    one = client.get(f"{url}/compare", headers=team["viewer"], params={"a": 1, "b": 2}).json()
    assert {ln["item_id"]: ln["reason"] for ln in one["lines"]} == {"a": None, "b": None, "d": "Deeper excavation at grid C."}
    span = client.get(f"{url}/compare", headers=team["viewer"], params={"a": 0, "b": 2}).json()
    assert {ln["item_id"]: ln["reason"] for ln in span["lines"]} == {
        "a": "R1: A fifth footing on grid C.", "b": None, "d": "R2: Deeper excavation at grid C.", "c": "R1: Termite treatment by the owner."}
    back = client.get(f"{url}/compare", headers=team["viewer"], params={"a": 2, "b": 0}).json()
    assert {ln["item_id"]: ln["reason"] for ln in back["lines"]} == {ln["item_id"]: ln["reason"] for ln in span["lines"]}

    # the reasons travel with the project; one too long is refused
    archive = client.get(f"/api/v1/projects/{project['id']}/export", headers=team["viewer"]).json()
    other = register(client, "o@other.example", "Other", "Other Owner")
    pid = client.post("/api/v1/projects/import", headers=other, json=archive).json()["project"]["id"]
    (e,) = client.get(f"/api/v1/projects/{pid}/estimates", headers=other).json()
    theirs = client.get(f"/api/v1/estimates/{e['id']}/compare", headers=other, params={"a": 0, "b": 2}).json()
    assert [ln["reason"] for ln in theirs["lines"]] == [ln["reason"] for ln in span["lines"]]
    long = client.put(url, headers=team["engineer"], json={"title": "Foundations", "doc": {**R1, "reasons": {"a": "x" * 1001}}})
    assert long.status_code == 422
    fresh = client.post(f"/api/v1/projects/{project['id']}/estimates", headers=team["engineer"], json={"title": "New"}).json()
    assert "deviations" not in client.get(f"/api/v1/estimates/{fresh['id']}", headers=team["viewer"]).json()["result"]  # R0 deviates from nothing
